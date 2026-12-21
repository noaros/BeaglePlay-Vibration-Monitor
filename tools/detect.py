#!/usr/bin/env python3
"""Blocked-intake detector for the fan, on record.sh recordings (PC version).

    detect.py [--threshold T] [--window 5] rec.bin [rec.bin ...]
    detect.py --evaluate --normal a.bin b.bin ... --blocked c.bin d.bin ...

Every window (5 s by default) of 3-axis data gets one verdict:

  fan off   no rotation line: the strongest peak in 40-60 Hz is less than
            RUN_RATIO times the median level of that band.
  blocked   the airflow noise, the median PSD over 300-420 Hz (x+y+z), is
            below the threshold. Blocking the intake cuts the air through
            the fan and with it this broadband noise (LOG.md S50).
  normal    otherwise.

The median ignores the few fan orders that fall in the band (6x-8x), so the
feature follows the broadband level, not the orders, which move with the
mounting. PSD units are (m/s^2)^2/Hz, so they don't depend on FFT size.

--evaluate picks the threshold from the given recordings (geometric mean of
the lowest normal window and the highest blocked window) and checks it by
leaving out one recording of each state at a time: the threshold comes from
the rest and is tested on the two left out. Pass normal and blocked files
in matching order, so recording i of each forms pair i.

Written to be ported to C on the board: per window it needs only a 1024-point
FFT per axis, a sum, a median and a max.
"""
import argparse

import numpy as np

FS = 1617.8          # the sensor's measured rate (LOG.md S33)
SCALE = 0.000598     # m/s^2 per LSB at the default +-2 g range
NFFT = 1024          # 1.58 Hz bins
BAND = (300.0, 420.0)
ROT = (40.0, 60.0)
RUN_RATIO = 30.0
THRESHOLD = 1.77e-5  # (m/s^2)^2/Hz, from S51 (--evaluate on the S50 session)


def load(path):
    a = np.fromfile(path, '<i2').reshape(-1, 3) * SCALE
    return a - a.mean(0)


def psd(x):
    """Welch PSD, Hann, 50% overlap, one-sided, (m/s^2)^2/Hz; x+y+z."""
    w = np.hanning(NFFT)
    norm = FS * (w ** 2).sum()
    segs = range(0, len(x) - NFFT + 1, NFFT // 2)
    p = np.mean([np.abs(np.fft.rfft((x[i:i + NFFT] - x[i:i + NFFT].mean(0))
                                    * w[:, None], axis=0)) ** 2
                 for i in segs], 0) * 2 / norm
    return np.fft.rfftfreq(NFFT, 1 / FS), p.sum(1)


def features(path, window):
    """(noise, rotation peak ratio, rotation Hz) per window."""
    a = load(path)
    n = int(round(window * FS))
    out = []
    for i in range(0, len(a) - n + 1, n):
        f, p = psd(a[i:i + n])
        band = (f >= BAND[0]) & (f <= BAND[1])
        rot = (f >= ROT[0]) & (f <= ROT[1])
        j = np.argmax(p[rot])
        out.append((np.median(p[band]),
                    p[rot][j] / np.median(p[rot]),
                    f[rot][j]))
    return out


def verdict(noise, ratio, threshold):
    if ratio < RUN_RATIO:
        return 'fan off'
    return 'blocked' if noise < threshold else 'normal'


def pick_threshold(normal, blocked):
    return float(np.sqrt(min(normal) * max(blocked)))


def evaluate(normal_files, blocked_files, window):
    fn = {p: features(p, window) for p in normal_files}
    fb = {p: features(p, window) for p in blocked_files}
    nz = lambda d, ps: [w[0] for p in ps for w in d[p]]
    for p, ws in list(fn.items()) + list(fb.items()):
        noise = [w[0] for w in ws]
        print(f'{p}: {len(ws)} windows, noise {min(noise):.2e} to '
              f'{max(noise):.2e}, rotation ratio min {min(w[1] for w in ws):.0f}')
    lo_n, hi_b = min(nz(fn, normal_files)), max(nz(fb, blocked_files))
    t = pick_threshold(nz(fn, normal_files), nz(fb, blocked_files))
    print(f'\nall: lowest normal {lo_n:.2e}, highest blocked {hi_b:.2e}, '
          f'ratio {lo_n / hi_b:.2f}; threshold {t:.2e}')

    print('\nleave one pair out:')
    wrong = total = 0
    for k, (pn, pb) in enumerate(zip(normal_files, blocked_files)):
        rest_n = [p for p in normal_files if p != pn]
        rest_b = [p for p in blocked_files if p != pb]
        tk = pick_threshold(nz(fn, rest_n), nz(fb, rest_b))
        bad = sum(verdict(w[0], w[1], tk) != 'normal' for w in fn[pn])
        bad += sum(verdict(w[0], w[1], tk) != 'blocked' for w in fb[pb])
        n = len(fn[pn]) + len(fb[pb])
        wrong += bad
        total += n
        print(f'  pair {k + 1} ({pn}, {pb}): threshold {tk:.2e}, '
              f'{n - bad}/{n} windows right')
    print(f'  total {total - wrong}/{total} windows right')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='*')
    ap.add_argument('--threshold', type=float, default=THRESHOLD)
    ap.add_argument('--window', type=float, default=5.0)
    ap.add_argument('--evaluate', action='store_true')
    ap.add_argument('--normal', nargs='*', default=[])
    ap.add_argument('--blocked', nargs='*', default=[])
    args = ap.parse_args()

    if args.evaluate:
        evaluate(args.normal, args.blocked, args.window)
        return
    for path in args.files:
        for k, (noise, ratio, fr) in enumerate(features(path, args.window)):
            t0 = k * args.window
            print(f'{path} {t0:5.0f}-{t0 + args.window:3.0f} s  '
                  f'rotation {fr:5.1f} Hz (x{ratio:5.0f})  '
                  f'noise {noise:.2e}  {verdict(noise, ratio, args.threshold)}')


if __name__ == '__main__':
    main()
