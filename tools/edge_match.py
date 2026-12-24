#!/usr/bin/env python3
"""Even out the first and last seconds of a TTS segment (make_podcast.py master --match-edges).

Each segment is a separate TTS request, and the voice moves inside a request: it starts about 1 dB louder and 2-3 dB
duller above 2.5 kHz than the segment's own average, and ends quieter and brighter. --seg-lufs and --match-eq work on
whole segments, so they cannot see it, and every seam becomes a small jump (Clarence 2026-12-24, EP92; the same shape
measured in EP87, EP90 and EP91). This moves the level and tone of the two edges toward the segment's own average with a
slow gain that fades out over EDGE_FADE seconds; the middle is untouched.

  python3 tools/edge_match.py report <folder of segment wavs, in name order>   # seam jumps, compared with inside a segment
"""
import json, sys
from pathlib import Path

import numpy as np
import soundfile as sf

BANDS = [(80, 300), (300, 1000), (1000, 2500), (2500, 6000), (6000, 11500)]
WIN_S = 8.0        # how much speech is measured at each edge
HOLD_S = 5.0       # full correction this long
EDGE_FADE = 14.0   # and none from here on
STRENGTH = 0.75    # words differ too, so do not chase the full difference
MAX_DB = 6.0
N, HOP = 2048, 512


def _stft(x):
    pad = np.pad(x, (N, N + HOP))
    k = 1 + (len(pad) - N) // HOP
    idx = np.arange(N)[None, :] + HOP * np.arange(k)[:, None]
    w = np.hanning(N + 1)[:-1]
    return np.fft.rfft(pad[idx] * w, axis=1), w


def _istft(S, w, n):
    k = len(S); out = np.zeros(HOP * (k - 1) + N); norm = np.zeros_like(out)
    fr = np.fft.irfft(S, N, axis=1) * w
    for i in range(k):
        out[i * HOP:i * HOP + N] += fr[i]; norm[i * HOP:i * HOP + N] += w * w
    return (out / np.maximum(norm, 1e-8))[N:N + n]


def band_levels(P, fq):
    """dB per band over the frames that hold speech."""
    tot = 10 * np.log10(P.sum(1) + 1e-12); v = tot > tot.max() - 25
    m = P[v].mean(0)
    return np.array([10 * np.log10(m[(fq >= lo) & (fq < hi)].sum() + 1e-12) for lo, hi in BANDS])


def edge_gains(P, fq, sr):
    """Correction in dB per band for the start and the end of one segment."""
    whole = band_levels(P, fq); k = min(int(WIN_S * sr / HOP), len(P) // 2)
    return [np.clip(STRENGTH * (whole - band_levels(E, fq)), -MAX_DB, MAX_DB) for E in (P[:k], P[-k:])]


def match_edges(src, dst):
    x, sr = sf.read(src, dtype="float64")
    S, w = _stft(x); fq = np.fft.rfftfreq(N, 1 / sr); P = np.abs(S) ** 2
    g0, g1 = edge_gains(P, fq, sr)
    centres = np.log2([np.sqrt(lo * hi) for lo, hi in BANDS]); lf = np.log2(np.maximum(fq, 20))
    c0, c1 = np.interp(lf, centres, g0), np.interp(lf, centres, g1)
    t = np.arange(len(S)) * HOP / sr; end = t[-1]
    fade = min(EDGE_FADE, end / 2); hold = min(HOLD_S, fade / 2)
    ramp = lambda d: 0.5 + 0.5 * np.cos(np.pi * np.clip((d - hold) / (fade - hold), 0, 1))
    G = ramp(t)[:, None] * c0 + ramp(end - t)[:, None] * c1
    y = _istft(S * 10 ** (G / 20), w, len(x))
    sf.write(dst, np.clip(y, -1, 1), sr, subtype="PCM_16")
    return {"start_db": [round(float(v), 1) for v in g0], "end_db": [round(float(v), 1) for v in g1]}


def report(folder):
    """Mean and typical size of the jump at each seam; `inside` is the same measure at points within a segment."""
    fs = sorted(Path(folder).glob("s[0-9]*.wav")); D = []
    for f in fs:
        x, sr = sf.read(f, dtype="float64"); D.append(np.abs(_stft(x)[0]) ** 2)
    fq = np.fft.rfftfreq(N, 1 / sr); k = int(WIN_S * sr / HOP)
    F = lambda P: band_levels(P, fq)
    seam = np.array([F(b[:k]) - F(a[-k:]) for a, b in zip(D, D[1:])])
    inside = np.array([F(P[j:j + k]) - F(P[j - k:j]) for P in D for j in range(k, len(P) - k, int(2 * sr / HOP))])
    r = lambda a: [round(float(v), 2) for v in a]
    return {"bands_hz": BANDS, "seam_mean_db": r(seam.mean(0)), "seam_abs_db": r(abs(seam).mean(0)),
            "inside_abs_db": r(abs(inside).mean(0)),
            "seams": {f"{a.stem[:3]}>{b.stem[:3]}": r(s) for a, b, s in zip(fs, fs[1:], seam)}}


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "report":
        sys.exit(__doc__)
    print(json.dumps(report(sys.argv[2]), ensure_ascii=False, indent=1))
