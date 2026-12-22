#!/usr/bin/env python3
"""Train the board's autoencoder, export it to ONNX, quantize it to int8.

    .venv/bin/python tools/train.py [--seed 0] [--margin 3] [--out model]

Features and model as in ae_check.py: per 5 s window, Welch PSD (1024-point
Hann, 50% overlap, x+y+z), 16 equal-width bands over 5-809 Hz, the median
within each band, log10. The autoencoder 16 -> 16 -> 4 -> 16 -> 16 (tanh)
sees those centered on the training mean and divided by 0.1 (1 dB = 1 unit);
its score is the mean squared reconstruction error. Five such models, trained
from different seeds, are averaged: one alone gives a threshold that moves
with the seed (0.50-0.89), five agree within about 10%.

Training data: settled normal running on two days, recordings without
known table bursts (P27): S50's four and S57's four. Threshold: each
training recording is scored by a model trained on the other seven; the
highest of those scores times MARGIN.

The ONNX graph takes the log10 band medians, float32 [N, 16], and returns
the score, float32 [N]: centering, scaling and the error are inside it, so
the board computes only the PSD, the band medians and log10. Outputs in
--out: ae.onnx (float), ae_int8.onnx (static int8, QDQ, calibrated on the
training windows), ae.json (threshold, band edges, feature settings).

Everything else is scored with the final model as unseen test data, next to
the rotation-peak baseline (threshold: highest training peak in 40-60 Hz
times MARGIN), with the float and int8 ONNX models checked against numpy.
"""
import argparse
import json
import os
import sys

import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper
from onnxruntime.quantization import (CalibrationDataReader, QuantFormat,
                                      QuantType, quantize_static)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ae_check as A  # noqa: E402
import detect as D  # noqa: E402

WINDOW, BANDS, SCALE = 5.0, 16, 0.1
TRAIN = [f's2-eve-normal-{k}' for k in (1, 2, 3, 4)] + \
        [f's2-kboff-normal-{k}' for k in (1, 2, 3, 4)]
# Unseen test sets: (label, expected verdict, [(file, t0, t1), ...]).
TESTS = [
    ('normal, other day (S55)', 'normal',
     [('s2-rub-trial-normal', 0, None)] +
     [(f's2-rub-normal-{k}', 0, None) for k in (1, 2, 3)]),
    ('normal, settled after switch-on (S48, S49)', 'normal',
     A.NORMAL[4:]),
    ('normal, after restarts (S52, S54)', 'normal', A.RESTART),
    ('spin-up after switch-on (S48, S49)', 'normal', A.SPINUP),
    ('blocked intake (S50)', 'fault', A.BLOCKED),
    ('blade rub (S55)', 'fault',
     [('s2-rub-trial-rub', 0, None)] +
     [(f's2-rub-{k}', 0, None) for k in (1, 2, 3)]),
    ('fan off (S50)', 'fan off', A.FANOFF),
]


def fit(feats, seeds):
    """Returns (mu, [AE per seed]) trained on the stacked windows of feats."""
    x = np.vstack(feats)
    mu = x.mean(0)
    aes = []
    for seed in seeds:
        ae = A.AE([BANDS, 16, 4, 16, BANDS], np.random.default_rng(seed))
        ae.fit((x - mu) / SCALE)
        aes.append(ae)
    return mu, aes


def score(mu, aes, f):
    """The models' mean reconstruction error."""
    return np.mean([ae.score((f - mu) / SCALE) for ae in aes], 0)


def to_onnx(mu, aes, path):
    inits = [numpy_helper.from_array(mu.astype(np.float32), 'mu'),
             numpy_helper.from_array(np.float32(1 / SCALE), 'inv_scale'),
             numpy_helper.from_array(np.float32(1 / len(aes)), 'inv_n')]
    # The error uses its own copy of the scaled input (x_ref): int8
    # quantization clips the MatMul input x to the range seen in calibration
    # (normal data), and comparing against that clipped copy would hide the
    # anomaly.
    nodes = [helper.make_node('Sub', ['bands', 'mu'], ['c']),
             helper.make_node('Mul', ['c', 'inv_scale'], ['x']),
             helper.make_node('Sub', ['bands', 'mu'], ['c_ref']),
             helper.make_node('Mul', ['c_ref', 'inv_scale'], ['x_ref'])]
    scores = []
    for a, ae in enumerate(aes):
        h = 'x'
        for k, (W, b) in enumerate(zip(ae.W, ae.b)):
            p = f'a{a}_'
            inits += [numpy_helper.from_array(W.astype(np.float32),
                                              f'{p}W{k}'),
                      numpy_helper.from_array(b.astype(np.float32),
                                              f'{p}b{k}')]
            nodes += [helper.make_node('MatMul', [h, f'{p}W{k}'],
                                       [f'{p}m{k}']),
                      helper.make_node('Add', [f'{p}m{k}', f'{p}b{k}'],
                                       [f'{p}z{k}'])]
            h = f'{p}z{k}'
            if k < len(ae.W) - 1:
                nodes.append(helper.make_node('Tanh', [h], [f'{p}h{k}']))
                h = f'{p}h{k}'
        nodes += [helper.make_node('Sub', [h, 'x_ref'], [f'{p}e']),
                  helper.make_node('Mul', [f'{p}e', f'{p}e'], [f'{p}e2']),
                  helper.make_node('ReduceMean', [f'{p}e2'], [f'{p}s'],
                                   axes=[1], keepdims=0)]
        scores.append(f'{p}s')
    nodes += [helper.make_node('Sum', scores, ['ssum']),
              helper.make_node('Mul', ['ssum', 'inv_n'], ['score'])]
    g = helper.make_graph(
        nodes, 'vibmon_ae',
        [helper.make_tensor_value_info('bands', TensorProto.FLOAT,
                                       ['N', BANDS])],
        [helper.make_tensor_value_info('score', TensorProto.FLOAT, ['N'])],
        inits)
    # Opset 13 and IR 7 so that older ONNX Runtime builds load it too.
    m = helper.make_model(g, opset_imports=[helper.make_opsetid('', 13)],
                          producer_name='vibmon train.py')
    m.ir_version = 7
    onnx.checker.check_model(m)
    onnx.save(m, path)


class Calib(CalibrationDataReader):
    def __init__(self, x):
        self.it = iter([{'bands': r[None].astype(np.float32)} for r in x])

    def get_next(self):
        return next(self.it, None)


def run(path, f):
    s = ort.InferenceSession(path, providers=['CPUExecutionProvider'])
    return s.run(None, {'bands': f.astype(np.float32)})[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0,
                    help='first seed; the models use seed .. seed+models-1')
    ap.add_argument('--models', type=int, default=5,
                    help='autoencoders averaged (one alone gives a '
                         'threshold that changes 0.50-0.89 with the seed)')
    ap.add_argument('--margin', type=float, default=3.0)
    ap.add_argument('--out', default='model')
    args = ap.parse_args()
    A.REC = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         '..', 'data', 'rec') + '/'

    tr = [A.windows(n, 0, None, WINDOW, BANDS) for n in TRAIN]
    feats = [f for f, _ in tr]
    seeds = range(args.seed, args.seed + args.models)
    held = []
    for k in range(len(TRAIN)):
        mu_k, ae_k = fit(feats[:k] + feats[k + 1:], seeds)
        held.append(score(mu_k, ae_k, feats[k]).max())
    thr = args.margin * max(held)
    pthr = args.margin * max(p.max() for _, p in tr)
    mu, ae = fit(feats, seeds)
    print(f'{args.models} models, seeds {seeds.start}-{seeds.stop - 1}, margin {args.margin:g}; {len(TRAIN)} training '
          f'recordings, {sum(len(f) for f in feats)} windows')
    print('held-out max score per training recording: ' +
          ' '.join(f'{s:.3f}' for s in held))
    print(f'threshold {thr:.3f}; rotation-peak threshold {pthr:.2e}')

    os.makedirs(args.out, exist_ok=True)
    fp = os.path.join(args.out, 'ae.onnx')
    qp = os.path.join(args.out, 'ae_int8.onnx')
    to_onnx(mu, ae, fp)
    xall = np.vstack(feats)
    quantize_static(fp, qp, Calib(xall), quant_format=QuantFormat.QDQ,
                    activation_type=QuantType.QInt8,
                    weight_type=QuantType.QInt8, per_channel=False,
                    op_types_to_quantize=['MatMul'])
    json.dump({'threshold': float(thr), 'margin': args.margin,
               'seeds': list(seeds), 'window_s': WINDOW, 'fs_hz': D.FS,
               'nfft': D.NFFT, 'overlap': 0.5, 'window_fn': 'hann',
               'band_edges_hz': np.linspace(A.FMIN, A.FMAX,
                                            BANDS + 1).tolist(),
               'band_stat': 'median of x+y+z PSD bins, then log10',
               'psd_units': '(m/s^2)^2/Hz', 'accel_scale_m_s2': D.SCALE,
               'rotation_band_hz': list(D.ROT),
               'rotation_peak_threshold': float(pthr),
               'train': TRAIN},
              open(os.path.join(args.out, 'ae.json'), 'w'), indent=1)

    sn, sf, sq = score(mu, ae, xall), run(fp, xall), run(qp, xall)
    print(f'training windows: numpy max {sn.max():.3f}; float ONNX max '
          f'|diff| {np.abs(sf - sn).max():.1e}; int8 max |diff| '
          f'{np.abs(sq - sn).max():.3f}')
    print(f'\n{"test set":44s} {"expect":>7s} {"windows":>7s} '
          f'{"AE flag":>7s} {"int8":>5s} {"rot":>5s}  AE score range')
    agree, dq = True, 0.0
    for label, expect, spec in TESTS:
        w = [A.windows(n, t0, t1, WINDOW, BANDS) for n, t0, t1 in spec]
        f = np.vstack([x for x, _ in w])
        p = np.concatenate([q for _, q in w])
        s, q = score(mu, ae, f), run(qp, f)
        assert np.abs(run(fp, f) - s).max() < 1e-3 * max(1, s.max())
        agree &= bool(((s > thr) == (q > thr)).all())
        dq = max(dq, (np.abs(q - s) / s).max())
        print(f'{label:44s} {expect:>7s} {len(f):7d} {(s > thr).sum():7d} '
              f'{(q > thr).sum():5d} {(p > pthr).sum():5d}  '
              f'{s.min():.3f}-{s.max():.1f}')
    print(f'\nint8 vs numpy: largest relative score difference {dq:.1%}; '
          f'verdicts agree on every test window: {agree}')


if __name__ == '__main__':
    main()
