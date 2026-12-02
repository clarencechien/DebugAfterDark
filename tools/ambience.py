#!/usr/bin/env python3
"""環境音（Clarence 12/2 選 B 版）：整集鋪一層很小聲的房間底噪，再在幾個停頓裡放一下鍵盤或杯子聲。

    python3 tools/ambience.py <raw.wav> <out.wav> --seed <ep> [--log episodes/<ep>/qa/ambience.json]

make_podcast.py master --ambience show/ambience 會在整集 loudnorm 之前呼叫 mix()，所以這裡的音量是
「混音前」的值：段落是 -20 LUFS，整集最後會被拉到 -16，底噪和事件也會一起被拉高約 4 dB。
素材與授權見 show/ambience/README.md；作法與試聽見 docs/ambience.md。

規則：
- 底噪：room.flac 循環（2 秒交叉淡化），RMS -60 dBFS（成品約 -56）。
- 事件：一集 4 個（--events）。整集（扣掉開頭 60 秒的 cold open、固定開場與最後 25 秒）平均切成 4 段，
  每段挑一個 ≥0.9 秒、放得下的停頓，從停頓開始後 0.12 秒起放；兩個事件至少隔 60 秒，找不到就那段不放。
  種類輪流（鍵盤、杯子交替，第一個隨機），同種隨機挑一個素材，峰值鍵盤 -40、杯子 -37 dBFS（成品約 -36／-33）。
- 同一集 --seed 一樣，重跑結果一樣。
"""
import argparse, json, random, re, subprocess, sys, wave
from pathlib import Path

import numpy as np

SR = 44100
ROOM_RMS_DB = -60.0
PEAK_DB = {"keyboard": -40.0, "cup": -37.0}
MIN_PAUSE, HEAD, TAIL, SPACING = 0.9, 60.0, 25.0, 60.0


def read(path):
    """任何格式 → 44.1 kHz 單聲道 float32。"""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


def write(path, x):
    with wave.open(str(path), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def pauses(path):
    out = subprocess.run(["ffmpeg", "-i", str(path), "-af", f"silencedetect=noise=-40dB:d={MIN_PAUSE}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    starts = [float(v) for v in re.findall(r"silence_start: ([\d.]+)", out)]
    ends = [float(v) for v in re.findall(r"silence_end: ([\d.]+)", out)]
    return list(zip(starts, ends))


def bed(room, n):
    xf = 2 * SR; L = len(room); out = np.zeros(n + L); pos = 0
    while pos < n:
        s = room.copy()
        if pos:
            s[:xf] *= np.linspace(0, 1, xf)
        s[-xf:] *= np.linspace(1, 0, xf)
        out[pos:pos + L] += s; pos += L - xf
    out = out[:n]
    return out / np.sqrt(np.mean(out ** 2)) * 10 ** (ROOM_RMS_DB / 20)


def room(src, dst, wet_db=-20.0, rt60=0.28, seed=1):
    """很小的書房：幾個早期反射＋0.28 秒衰減的尾巴，低通後以 wet_db 混回乾聲。用合成的脈衝響應，沒有外部素材。"""
    from scipy.signal import butter, fftconvolve, lfilter
    x = read(src); rng = np.random.default_rng(seed); L = int(rt60 * 1.5 * SR); t = np.arange(L) / SR
    ir = rng.standard_normal(L) * 10 ** (-3 * t / rt60)          # -60 dB at rt60
    ir[:int(0.004 * SR)] = 0                                    # 4 ms 之後才有反射
    for d, g in [(0.006, 0.6), (0.011, 0.45), (0.017, 0.35), (0.023, 0.25)]:
        ir[int(d * SR)] += g * np.max(np.abs(ir))
    ir = lfilter(*butter(2, 4500 / (SR / 2)), ir); ir = lfilter(*butter(1, 200 / (SR / 2), "high"), ir)
    tail = fftconvolve(x, ir)[:len(x)]
    tail *= np.sqrt(np.mean(x ** 2)) / (np.sqrt(np.mean(tail ** 2)) + 1e-12) * 10 ** (wet_db / 20)
    write(dst, x + tail)


def mix(src, dst, assets="show/ambience", seed="", events=4, log=None):
    assets = Path(assets); x = read(src); n = len(x); dur = n / SR
    lib = {k: sorted(assets.glob(f"{k}-*.flac")) for k in PEAK_DB}
    y = x + bed(read(assets / "room.flac"), n)
    rnd = random.Random(seed)
    cand = [(s, e) for s, e in pauses(src) if s >= HEAD and e <= dur - TAIL]
    # 整集平均切成 events 段，每段挑一個放得下的停頓，避免擠在一起
    span = (dur - TAIL - HEAD) / max(events, 1); placed = []; kinds = ["keyboard", "cup"]; first = rnd.randrange(2)
    for k in range(events):
        lo, hi = HEAD + k * span, HEAD + (k + 1) * span
        win = [(s, e) for s, e in cand if lo <= s < hi and all(abs(s - p["at"]) >= SPACING for p in placed)]
        rnd.shuffle(win)
        kind = kinds[(k + first) % 2]
        for s, e in win:
            f = rnd.choice(lib[kind]); sig = read(f)
            if len(sig) / SR > (e - s) - 0.2:
                continue
            at = s + 0.12; i = int(at * SR)
            y[i:i + len(sig)] += sig / np.max(np.abs(sig)) * 10 ** (PEAK_DB[kind] / 20)
            placed.append({"at": round(at, 2), "kind": kind, "file": f.name, "pause": round(e - s, 2)})
            break
    placed.sort(key=lambda p: p["at"])
    write(dst, y)
    info = {"room_rms_dbfs_premaster": ROOM_RMS_DB, "events": placed, "seed": seed}
    if log:
        Path(log).parent.mkdir(parents=True, exist_ok=True)
        Path(log).write_text(json.dumps(info, ensure_ascii=False, indent=1))
    print("ambience:", ", ".join(f"{p['at']:.0f}s {p['kind']}" for p in placed) or "no events (no pause fits)")
    return info


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--assets", default="show/ambience"); ap.add_argument("--seed", default="")
    ap.add_argument("--events", type=int, default=4); ap.add_argument("--log")
    a = ap.parse_args()
    mix(a.src, a.dst, a.assets, a.seed, a.events, a.log)
