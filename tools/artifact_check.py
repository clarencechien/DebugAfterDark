#!/usr/bin/env python3
"""TTS 怪音檢查（Clarence 12/2：「口哨聲、金屬聲、嘶嘶聲這些怪音應該是配方中要檢查的」）。

    python3 tools/artifact_check.py out/segments/D1_<ep> --out episodes/<ep>/qa/artifacts.json

逐段量「選中的那次」（<段>.wav，沒加任何後製），有問題的段可以換 take 或重念，比事後修音自然。
四種怪音，都是 Gemini TTS 論壇上有人回報過的（見 docs/ambience.md「怪音」）：

1. 口哨：ㄕ、ㄙ 裡的窄頻單音（偵測同 tools/dewhistle.py）。只記格數、不標：master --dewhistle 每次都削，不用為它換 take 或重念（Clarence 12/2）。
2. 金屬聲／持續單音：整段平均頻譜裡，某個頻率比左右 ±150 Hz 的中位數高出很多，而且一半以上的時間都在
   （人聲的泛音會跟著音高移動，平均起來是平的；固定不動的單音才會留下一根尖刺）。
3. 嘶嘶聲：段內停頓（說話主體低 35 dB 以下的格子）裡 4–12 kHz 的底噪，比說話主體低多少 dB。越接近 0 越吵。
4. 段尾雜音：最後一個字念完、安靜下來之後，又冒出比底噪高 15 dB 以上的短聲音（靜電、刮擦、喀一聲）。

門檻是 12/2 用 EP62–67 的 77 段定的，列在 LIMITS；超過的段列在 "flags"，到那一段聽。
"""
import argparse, json, subprocess, sys
from pathlib import Path

import numpy as np

SR = 44100
LIMITS = {"tone_db": 12.0, "hiss_db": -45.0, "tail_db": 15.0}   # 口哨不列：master --dewhistle 每次都削，不用換 take（Clarence 12/2）


def read(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def db(a):
    return 10 * np.log10(a + 1e-20)


def segment(path):
    from scipy.ndimage import median_filter
    from scipy.signal import stft
    sys.path.insert(0, str(Path(__file__).parent)); import dewhistle
    x = read(path)
    f, t, Z = stft(x, SR, nperseg=2048, noverlap=1536, boundary=None)
    P = np.abs(Z) ** 2
    body = db(P[(f >= 100) & (f < 4000)].sum(0))
    speech = body > np.percentile(body, 40); ref = np.median(body[speech])
    # 1 口哨
    hit = dewhistle.detect(f, t, P)[0]
    # 2 持續單音：平均頻譜減掉 ±150 Hz 的中位數；再看那個頻點有多少比例的格子也突出
    mean = db(P.mean(1)); bins150 = int(150 / (f[1] - f[0]))
    prom = mean - median_filter(mean, size=2 * bins150 + 1, mode="nearest")
    band = (f >= 150) & (f < 12000)
    k = np.where(band)[0][np.argmax(prom[band])]
    loc = db(P[k]) - db(np.median(P[max(0, k - bins150):k + bins150 + 1], 0))
    persist = float(np.mean(loc > 6))
    tone_db = float(prom[k]) if persist >= 0.5 else 0.0
    # 3 嘶嘶聲：段內停頓的高頻底噪（去掉頭尾 0.3 秒）
    inner = (t > 0.3) & (t < t[-1] - 0.3)
    quiet = inner & (body < ref - 35)
    hiss = float(db(P[(f >= 4000) & (f < 12000)][:, quiet].sum(0)).mean() - ref) if quiet.sum() >= 5 else None
    # 4 段尾雜音：最後一個字念完、安靜下來（≥ 90 ms 接近底噪）之後，又冒出比底噪高 15 dB 的東西。
    #   要先安靜過，字尾的自然衰減和最後一個輕聲字才不會被算進去。
    full = db(P.sum(0)); floor = np.percentile(full, 10)
    end = np.where(body > ref - 20)[0][-1]
    tail, tail_at, run = 0.0, None, 0
    for i in range(end + 1, len(full)):
        if run < 8:
            run = run + 1 if full[i] < floor + 6 else 0
        elif full[i] - floor > tail:
            tail, tail_at = float(full[i] - floor), float(t[i])
    r = {"segment": Path(path).stem, "dur": round(len(x) / SR, 2), "whistle_frames": int(hit.sum()),
         "tone_db": round(tone_db, 1), "tone_hz": int(f[k]) if tone_db else None, "tone_persist": round(persist, 2),
         "hiss_db": None if hiss is None else round(hiss, 1), "tail_db": round(tail, 1), "tail_at": tail_at and round(tail_at, 2)}
    r["flags"] = [k for k, lim in LIMITS.items() if r[k] is not None and r[k] > lim]
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("segments", help="out/segments/D1_<ep>"); ap.add_argument("--out")
    a = ap.parse_args()
    segs = sorted(p for p in Path(a.segments).glob("s*.wav") if ".take" not in p.name)
    rows = [segment(p) for p in segs]
    names = {"tone_db": "持續單音", "hiss_db": "嘶嘶聲", "tail_db": "段尾雜音"}
    for r in rows:
        print(f"{r['segment']:18} 口哨 {r['whistle_frames']:3} 格  持續單音 {r['tone_db']:5}{'' if not r['tone_hz'] else ' @' + str(r['tone_hz'])}  "
              f"嘶嘶 {r['hiss_db']}  段尾 {r['tail_db']:5}" + (f" @{r['tail_at']}s" if r['tail_db'] > LIMITS['tail_db'] else "") +
              ("  ← " + "、".join(names[k] for k in r["flags"]) if r["flags"] else ""))
    out = {"limits": LIMITS, "segments": rows, "flagged": [r["segment"] for r in rows if r["flags"]]}
    print("有怪音的段:", ", ".join(out["flagged"]) or "無")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1))
