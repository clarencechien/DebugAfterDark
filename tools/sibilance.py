#!/usr/bin/env python3
"""尖音（齒音）檢查（Clarence 12/2）：ㄙ、ㄘ、ㄕ、ㄒ 那類高頻在爛一點的喇叭、耳機上會像爆音。

    python3 tools/sibilance.py episodes/<ep>/<ep>.mp3 --out episodes/<ep>/qa/sibilance.json

量法：切成每格 1024 點（44.1 kHz 下約 11.6 ms、一半重疊）。每格算 4.5–10 kHz 的能量，
跟這集「一般說話主體」（說話格子的 100–4000 Hz 能量中位數）比，差幾 dB 就是那一格的尖度。
+6 dB 大約是兩倍能量，聽起來明顯比較刺。

門檻（12/2 量 EP00–67 定的，見 docs/ambience.md「尖音」）：
- 尖度 > +3 dB 的格數超過 200（約 2.3 秒）→ 警告。EP00–67 原版中位數 158（52–410）；EP66 起 master 有 deesser，EP64–67 試算 29–84。
- 最尖那一格 > +9 dB → 警告。原版中位數 +7.4（5.6–9.8）；加 deesser 後 4.5–6.7。
- 削峰（取樣值 ≥ -0.1 dBFS）或 true peak > -1.0 dBFS → 警告。master 的 loudnorm 壓在 -1.5，EP00–67 全部 0 個削峰。
- 口哨音（ㄕ、ㄙ 裡 2.5–6 kHz 的窄頻單音，偵測條件見 tools/dewhistle.py）> 10 格（每格 11.6 ms）→ 警告。
  EP60–67 原版每集 37–79 處；EP66 加 --dewhistle 後 112 格 → 2 格。這是 Clarence 聽到「像吹口哨」的那種，跟上面的尖度是兩回事。
有警告就到 top 的時間點聽一下；結束碼 0（不擋流程），QA 檔裡 "warnings" 不是空的就要處理或寫進備註。
"""
import argparse, json, subprocess, sys
from pathlib import Path

import numpy as np

SR = 44100
N = 1024
MAX_FRAMES_OVER3, MAX_PEAK_DB, MAX_TRUE_PEAK, MAX_WHISTLE = 200, 9.0, -1.0, 10


def read(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def measure(path, top=8):
    from scipy.signal import resample_poly, stft
    x = read(path)
    true_peak = float(20 * np.log10(np.max(np.abs(resample_poly(x, 4, 1))) + 1e-12))
    clipped = int(np.sum(np.abs(x) >= 0.989))
    f, t, Z = stft(x, SR, nperseg=N, noverlap=N // 2, boundary=None)
    P = np.abs(Z) ** 2
    band = lambda lo, hi: 10 * np.log10(P[(f >= lo) & (f < hi)].sum(0) + 1e-20)
    sib, body = band(4500, 10000), band(100, 4000)
    speech = body > np.percentile(body, 40)
    sharp = sib - np.median(body[speech])
    spots = []
    for i in np.argsort(-sharp):
        if len(spots) >= top:
            break
        if all(abs(t[i] - s["t"]) > 1.0 for s in spots):
            spots.append({"t": round(float(t[i]), 2), "at": f"{int(t[i] // 60)}:{t[i] % 60:04.1f}", "sharp_db": round(float(sharp[i]), 1)})
    r = {"file": str(path), "frames_over3": int(np.sum(sharp > 3)), "frame_ms": round(N / 2 / SR * 1000, 1),
         "max_db": round(float(sharp.max()), 1), "p99_db": round(float(np.percentile(sharp[speech], 99)), 1),
         "true_peak_dbfs": round(true_peak, 2), "clipped_samples": clipped,
         "top": sorted(spots, key=lambda s: s["t"])}
    sys.path.insert(0, str(Path(__file__).parent)); import dewhistle
    wh = dewhistle.scan(x)
    r["whistle_frames"] = wh["whistle_frames"]
    r["whistle_top"] = sorted(sorted(wh["events"], key=lambda e: -e["over_db"])[:8], key=lambda e: e["t"])
    w = []
    if r["frames_over3"] > MAX_FRAMES_OVER3:
        w.append(f"尖音格數 {r['frames_over3']} > {MAX_FRAMES_OVER3}")
    if r["max_db"] > MAX_PEAK_DB:
        w.append(f"最尖 +{r['max_db']} dB > +{MAX_PEAK_DB}")
    if r["whistle_frames"] > MAX_WHISTLE:
        w.append(f"口哨音 {r['whistle_frames']} 格 > {MAX_WHISTLE}")
    if clipped:
        w.append(f"削峰 {clipped} 個取樣")
    if true_peak > MAX_TRUE_PEAK:
        w.append(f"true peak {true_peak:.2f} dBFS > {MAX_TRUE_PEAK}")
    r["warnings"] = w
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+"); ap.add_argument("--out", help="寫 JSON（只給一個檔時）")
    a = ap.parse_args()
    for p in a.files:
        r = measure(p)
        print(f"{Path(p).name}: 尖音格數 {r['frames_over3']}（每格 {r['frame_ms']} ms）, 最尖 +{r['max_db']} dB, "
              f"true peak {r['true_peak_dbfs']} dBFS, 削峰 {r['clipped_samples']}")
        print(f"  口哨音 {r['whistle_frames']} 格；最明顯:", ", ".join(f"{e['at']} {e['hz']/1000:.1f}k +{e['over_db']:.0f}" for e in sorted(r["whistle_top"], key=lambda e: -e["over_db"])[:5]) or "無")
        print("  最尖幾處:", ", ".join(f"{s['at']} +{s['sharp_db']}" for s in sorted(r["top"], key=lambda s: -s["sharp_db"])[:5]))
        print("  " + ("警告: " + "；".join(r["warnings"]) if r["warnings"] else "通過"))
        if a.out and len(a.files) == 1:
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            Path(a.out).write_text(json.dumps(r, ensure_ascii=False, indent=1))
