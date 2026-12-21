#!/usr/bin/env python3
"""PC check: does a small autoencoder trained only on normal data flag the
blocked intake? (LOG.md, after S51)

    ae_check.py [--window 5] [--bands 16] [--normals all|session] [--seed 0]

Input per window: Welch PSD (1024-point Hann, 50% overlap, x+y+z, as in
detect.py), reduced to equal-width bands over 5-809 Hz by the median within each band
(--stat mean to average; the median skips the fan's order lines), then log10, then
centered on the training mean per band and expressed in dB (--scale sd
divides by each band's training std instead).

Model: dense autoencoder bands -> 16 -> 4 -> 16 -> bands, tanh, trained with
Adam on mean squared reconstruction error, written in numpy (no ML libraries
needed for this check). Anomaly score: the window's reconstruction error.

Evaluation, leave one normal recording out: train on the settled normal
windows of the other recordings, set the alarm threshold at the highest
score that a model trained on the rest gives each training recording
(inner leave-one-out) times MARGIN, and score the left-out recording, the blocked
recordings, the fan-off recording and the spin-ups after switch-on (P25),
and the windows after a restart (S52, S54), none of which the model saw. The rotation-peak baseline (README) gets the
same treatment: its score is the PSD peak in 40-60 Hz, with the threshold at
the highest training value times MARGIN.
"""
import argparse
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit('/', 1)[0])
import detect as D  # noqa: E402

REC = 'data/rec/'
MARGIN = 1.0
FMIN, FMAX = 5.0, 809.0

# Settled normal running: (file, first second, last second). The switch-on
# recordings are settled after about 190 s (cold, S48) and 100 s (warm, S49).
NORMAL = [('s2-eve-normal-1', 0, None), ('s2-eve-normal-2', 0, None),
          ('s2-eve-normal-3', 0, None), ('s2-eve-normal-4', 0, None),
          ('s2-normal-cold-long', 190, None),
          ('s2-normal-warm-start', 100, None)]
SPINUP = [('s2-normal-cold-long', 5, 190), ('s2-normal-warm-start', 15, 100)]
BLOCKED = [('s2-eve-blocked-1', 0, None), ('s2-eve-blocked-2', 0, None),
           ('s2-eve-blocked-3', 0, None)]
FANOFF = [('s2-eve-fan-off', 0, None)]
# After restarts (S52, S54): the 30 s slices of the run after 1 h off from
# 7 min on, the check 62 min after that switch-on, and 30 s from 2.5 min
# after each of three quick restarts. The rotation peak there is 1-4x that
# of the normal recordings above (P26).
RESTART = ([(f's2-eve-cold-long-{t:04d}s', 0, None)
            for t in (420, 600, 900, 1200, 1500, 1750)]
           + [('s2-eve-check-1', 0, None)]
           + [(f's2-eve-restart-{k}', 0, None) for k in (1, 2, 3)])


STAT = np.median


def windows(name, t0, t1, window, bands):
    """(log band features, rotation peak) for each window in [t0, t1)."""
    a = D.load(REC + name + '.bin')
    n = int(round(window * D.FS))
    i0 = int(t0 * D.FS)
    i1 = len(a) if t1 is None else int(t1 * D.FS)
    edges = np.linspace(FMIN, FMAX, bands + 1)
    feats, peaks = [], []
    for i in range(i0, i1 - n + 1, n):
        f, p = D.psd(a[i:i + n])
        idx = np.digitize(f, edges) - 1
        feats.append(np.log10([STAT(p[idx == b]) for b in range(bands)]))
        rot = (f >= D.ROT[0]) & (f <= D.ROT[1])
        peaks.append(p[rot].max())
    return np.array(feats), np.array(peaks)


class AE:
    def __init__(self, sizes, rng):
        self.W = [rng.normal(0, np.sqrt(1 / a), (a, b))
                  for a, b in zip(sizes[:-1], sizes[1:])]
        self.b = [np.zeros(b) for b in sizes[1:]]

    def forward(self, x):
        hs = [x]
        for k, (W, b) in enumerate(zip(self.W, self.b)):
            z = hs[-1] @ W + b
            hs.append(z if k == len(self.W) - 1 else np.tanh(z))
        return hs

    def score(self, x):
        return ((self.forward(x)[-1] - x) ** 2).mean(1)

    def fit(self, x, epochs=3000, lr=3e-3, wd=1e-4):
        params = self.W + self.b
        m = [np.zeros_like(p) for p in params]
        v = [np.zeros_like(p) for p in params]
        for t in range(1, epochs + 1):
            hs = self.forward(x)
            g = 2 * (hs[-1] - x) / x.size
            gW, gb = [], []
            for k in range(len(self.W) - 1, -1, -1):
                gW.insert(0, hs[k].T @ g + wd * self.W[k])
                gb.insert(0, g.sum(0))
                if k:
                    g = (g @ self.W[k].T) * (1 - hs[k] ** 2)
            for j, (p, gr) in enumerate(zip(params, gW + gb)):
                m[j] = 0.9 * m[j] + 0.1 * gr
                v[j] = 0.999 * v[j] + 0.001 * gr ** 2
                p -= lr * (m[j] / (1 - 0.9 ** t)) / (
                    np.sqrt(v[j] / (1 - 0.999 ** t)) + 1e-8)


def train(recs, args):
    """Autoencoder on the windows of recs; returns its scoring function."""
    x = np.vstack([f for f, _ in recs])
    mu = x.mean(0)
    sd = x.std(0) + 1e-6 if args.scale == 'sd' else 0.1  # 0.1 = 1 dB
    ae = AE([args.bands, 16, 4, 16, args.bands],
            np.random.default_rng(args.seed))
    ae.fit((x - mu) / sd)
    return lambda f: ae.score((f - mu) / sd)


def main():
    global STAT, FMIN, NORMAL, MARGIN
    ap = argparse.ArgumentParser()
    ap.add_argument('--window', type=float, default=5.0)
    ap.add_argument('--bands', type=int, default=16)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--margin', type=float, default=MARGIN,
                    help='alarm threshold = margin x the normal-only rule')
    ap.add_argument('--stat', choices=['median', 'mean'], default='median')
    ap.add_argument('--fmin', type=float, default=FMIN)
    ap.add_argument('--scale', choices=['db', 'sd'], default='db')
    ap.add_argument('--normals', choices=['all', 'session'], default='all',
                    help='session: only the normal recordings made with the '
                         'blocked ones, in the same session')
    args = ap.parse_args()
    STAT = np.median if args.stat == 'median' else np.mean
    FMIN = args.fmin
    MARGIN = args.margin
    if args.normals == 'session':
        NORMAL = NORMAL[:4]

    def load(spec):
        return [windows(n, t0, t1, args.window, args.bands)
                for n, t0, t1 in spec]

    normal, spinup = load(NORMAL), load(SPINUP)
    blocked, fanoff = load(BLOCKED), load(FANOFF)
    xr = np.vstack([f for f, _ in load(RESTART)])
    pr = np.concatenate([p for _, p in load(RESTART)])
    xb = np.vstack([f for f, _ in blocked])
    pb = np.concatenate([p for _, p in blocked])

    print(f'window {args.window:g} s, {args.bands} bands ({args.stat}, '
          f'from {FMIN:g} Hz, scale {args.scale}), normals {args.normals}, '
          f'seed {args.seed}; flagged windows / total')
    print(f'{"left out":22s} {"thr":>6s} {"normal":>8s} {"blocked":>8s} '
          f'{"spinup-c":>8s} {"spinup-w":>8s} {"fan off":>8s} | '
          f'{"rot thr":>7s} {"normal":>8s} {"blocked":>8s}')
    tot = np.zeros((2, 2, 2), int)
    for k, (name, _, _) in enumerate(NORMAL):
        tr = [normal[j] for j in range(len(NORMAL)) if j != k]
        s = train(tr, args)
        # Threshold from normal data only: score each training recording
        # with a model trained on the other training recordings, take the
        # highest score. The highest score on the model's own training
        # windows is far too low.
        thr = MARGIN * max(train(tr[:i] + tr[i + 1:], args)(tr[i][0]).max()
                           for i in range(len(tr)))
        ptr = np.concatenate([p for _, p in tr]).max() * MARGIN

        def cnt(f):
            return f'{(s(f) > thr).sum():3d}/{len(f):<4d}'

        fn, pn = normal[k]
        print(f'{name:22s} {thr:6.3f} {cnt(fn)} {cnt(xb)} '
              f'{cnt(spinup[0][0])} {cnt(spinup[1][0])} '
              f'{cnt(fanoff[0][0])} | {ptr:7.1e} '
              f'{(pn > ptr).sum():3d}/{len(pn):<4d} '
              f'{(pb > ptr).sum():3d}/{len(pb):<4d}')
        tot[0] += [[(s(fn) > thr).sum(), len(fn)],
                   [(s(xb) > thr).sum(), len(xb)]]
        tot[1] += [[(pn > ptr).sum(), len(pn)], [(pb > ptr).sum(), len(pb)]]
        print(f'{"":22s} scores: held-out normal max {s(fn).max():.3f}, '
              f'blocked min {s(xb).min():.3f} median {np.median(s(xb)):.3f}; '
              f'after restart: flagged {cnt(xr)}, max {s(xr).max():.3f}; '
              f'rotation peak flags {(pr > ptr).sum()}/{len(pr)}')
    for j, lbl in enumerate(['autoencoder', 'rotation peak']):
        print(f'{lbl}: false alarms {tot[j, 0, 0]}/{tot[j, 0, 1]} '
              f'held-out normal windows, blocked caught '
              f'{tot[j, 1, 0]}/{tot[j, 1, 1]} (blocked counted once per fold)')


if __name__ == '__main__':
    main()
