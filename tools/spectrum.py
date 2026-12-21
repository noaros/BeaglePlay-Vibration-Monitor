#!/usr/bin/env python3
"""Spectrum of record.sh recordings, and the fan's rotation orders.

    spectrum.py [--ref ref.bin] [--blades 11] [--png out.png] rec.bin [rec.bin ...]

Reads the raw s16le x y z files from tools/record.sh. For each one it prints
the RMS per axis, the rotation frequency in 2 s windows (strongest peak in
--fmin..--fmax, so a fan still speeding up shows as a drift), and the power
at each multiple of the median rotation frequency, with the ratio to --ref
(a fan-off recording) and how the power splits between X, Y and Z.
With --png it plots all files' spectra (sum of the three axes), the
reference included, on one log-scale chart.
"""
import argparse

import numpy as np

FS = 1617.8          # the sensor's measured rate (LOG.md S33), not 1600
SCALE = 0.000598     # m/s^2 per LSB at the default +-2 g range


def load(path):
    a = np.fromfile(path, '<i2').reshape(-1, 3) * SCALE
    return a - a.mean(0)


def psd(a, n=16384):
    """Welch average, Hann window, 75% overlap; per axis."""
    w = np.hanning(n)
    segs = range(0, len(a) - n, n // 4)
    p = np.mean([np.abs(np.fft.rfft(a[i:i + n] * w[:, None], axis=0)) ** 2
                 for i in segs], 0)
    return np.fft.rfftfreq(n, 1 / FS), p


def rotation_track(a, fmin, fmax, win=2.0):
    n = int(win * FS)
    w = np.hanning(n)
    f = np.fft.rfftfreq(4 * n, 1 / FS)
    band = (f > fmin) & (f < fmax)
    out = []
    for i in range(0, len(a) - n + 1, n):
        s = (np.abs(np.fft.rfft(a[i:i + n] * w[:, None], 4 * n, axis=0)) ** 2).sum(1)
        out.append(f[band][s[band].argmax()])
    return np.array(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='+')
    ap.add_argument('--ref')
    ap.add_argument('--blades', type=int, default=11)
    ap.add_argument('--fmin', type=float, default=20)
    ap.add_argument('--fmax', type=float, default=60)
    ap.add_argument('--orders', type=int, default=16)
    ap.add_argument('--png')
    args = ap.parse_args()

    pref = None
    if args.ref:
        f, pref = psd(load(args.ref))
        pref = pref.sum(1)

    curves = []
    for path in args.files:
        a = load(path)
        f, p3 = psd(a)
        p = p3.sum(1)
        curves.append((path, f, p))
        track = rotation_track(a, args.fmin, args.fmax)
        fr = float(np.median(track))
        print(f'{path}: {len(a)} samples, rms xyz {a.std(0).round(3)} m/s^2')
        print(f'  rotation per 2 s (Hz): {np.round(track, 2)}')
        print(f'  median {fr:.2f} Hz = {fr * 60:.0f} rpm, '
              f'blade-pass {args.blades}x = {args.blades * fr:.1f} Hz')
        for k in range(1, args.orders + 1):
            band = np.where((f > k * fr - 1) & (f < k * fr + 1))[0]
            if len(band) == 0:
                break
            j = band[p[band].argmax()]
            ratio = f'{p[j] / pref[j]:9.1f}' if pref is not None else ''
            mark = '  <- blade-pass' if k == args.blades else ''
            print(f'  {k:2d}x {f[j]:7.2f} Hz  power {p[j]:9.3g}  vs ref {ratio}'
                  f'  xyz {(p3[j] / p[j]).round(2)}{mark}')

    if args.png:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(10, 4.5))
        if pref is not None:
            ax.semilogy(f, pref, color='0.6', lw=0.8, label=f'{args.ref} (reference)')
        for path, f, p in curves:
            ax.semilogy(f, p, lw=0.8, label=path)
        ax.set_xlabel('Frequency (Hz)')
        ax.set_ylabel('Power, x+y+z (arbitrary units)')
        ax.set_xlim(0, FS / 2)
        ax.grid(True, which='major', alpha=0.3)
        ax.legend(loc='upper right', fontsize=8)
        fig.tight_layout()
        fig.savefig(args.png, dpi=130)


if __name__ == '__main__':
    main()
