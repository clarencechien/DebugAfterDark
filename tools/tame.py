#!/usr/bin/env python3
"""壓齒音（Clarence 12/3，EP70）：ㄑ、ㄙ、ㄕ、ㄐ 這些子音的 2.5 kHz 以上，有時跟母音一樣大聲，小喇叭上聽起來特別「響」。
它的頻帶比較寬，不是削口哨（tools/dewhistle.py）處理的那種窄頻單音，去齒音（--deess 0.25）也只壓一點點；
去齒音加到 0.4 又會讓整集口齒不清（docs/ambience.md）。

    python3 tools/tame.py <in.wav> <out.wav> [--log qa.json]   # 單獨跑
    make_podcast.py master --dewhistle --tame                  # 放在削口哨之後、編 mp3 之前

作法（STFT 2048 點、hop 512，跟 dewhistle 同一套判斷）：
- 只看「沒有聲帶振動」的格子：80–1000 Hz 能量比這集說話主體低 12 dB 以上。
- 那一格 2.5–10 kHz 的能量比說話主體低不到 6 dB（也就是齒音快跟母音一樣大聲），就把 2.5 kHz 以上壓下來，
  壓的量 = 超過的 dB 數，最多 8 dB；2.5 到 3.5 kHz 之間漸進，前後一格淡入淡出。母音和 2.5 kHz 以下都不動。
- EP70：動到約 4,000 格（約 47 秒），平均壓 3 dB，sibilance.py 最尖 +3.9 → +1.2 dB；Clarence 用喇叭聽 s07 選這版。
"""
import argparse, json, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import dewhistle as dw

TH, MAX_CUT, F0, F1 = -6.0, 8.0, 2500, 3500


def process(src, dst, log=None):
    from scipy.ndimage import uniform_filter1d
    from scipy.signal import istft, stft
    x = dw.read(src)
    f, t, Z = stft(x, dw.SR, nperseg=dw.N, noverlap=dw.N - dw.H, boundary="even")
    P = np.abs(Z) ** 2
    low = dw._db(P[(f >= 80) & (f < 1000)].sum(0)); body = dw._db(P[(f >= 100) & (f < 4000)].sum(0))
    ref = np.median(body[body > np.percentile(body, 40)])
    hb = dw._db(P[(f >= F0) & (f < 10000)].sum(0)) - ref
    g = np.where(low - ref < dw.UNVOICED, np.clip(hb - TH, 0, MAX_CUT), 0.0)
    g = np.maximum(g, np.maximum(np.roll(g, 1), np.roll(g, -1)) * 0.7)
    g = uniform_filter1d(g, 3)
    G = np.outer(np.clip((f - F0) / (F1 - F0), 0, 1), g)
    _, y = istft(Z * 10 ** (-G / 20), dw.SR, nperseg=dw.N, noverlap=dw.N - dw.H, boundary=True)
    dw.write(dst, y[:len(x)])
    n = int((g > 0.5).sum())
    info = {"frames_cut": n, "seconds": round(n * dw.H / dw.SR, 1), "mean_cut_db": round(float(g[g > 0.5].mean()), 1) if n else 0.0,
            "max_cut_db": round(float(g.max()), 1), "threshold_db": TH, "max_db": MAX_CUT}
    if log:
        Path(log).parent.mkdir(parents=True, exist_ok=True)
        Path(log).write_text(json.dumps(info, ensure_ascii=False, indent=1))
    print(f"tame: {n} 格（約 {info['seconds']} 秒）壓齒音，平均 {info['mean_cut_db']} dB")
    return info


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("--log")
    a = ap.parse_args()
    process(a.src, a.dst, a.log)
