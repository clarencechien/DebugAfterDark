#!/usr/bin/env python3
"""削口哨音（Clarence 12/2）：TTS 念 ㄕ、ㄙ 時偶爾冒出一條很窄的單音（EP66 0:08.7「會說」的「說」：4.0 → 3.3 kHz 往下滑），
在爛一點的喇叭上像口哨。它不是齒音太大聲，頻率也比齒音低，所以去齒音（--deess）壓不到。

    python3 tools/dewhistle.py <in> <out.wav> [--log qa.json]       # 單獨跑
    make_podcast.py master --dewhistle                               # 整集接好之後、殘響與環境音之前

作法（STFT 2048 點、hop 512）：
- 只看「沒有聲帶振動」的格子：80–1000 Hz 能量比這集說話主體低 12 dB 以上（ㄕ、ㄙ 的瞬間）。
- 在 2.5–6 kHz 裡，最高那個頻點比這個頻段的中位數高 20 dB 以上（EP70 起；原本 25 dB，EP70 6:36「線索」差 0.7 dB 沒削到，Clarence 用喇叭聽得到）、而且不比說話主體小 10 dB 以上，就算口哨。
- 那一格裡每個比中位數高出 12 dB 以上的頻點，左右 150 Hz 一起壓回「中位數 + 12 dB」，最多壓 30 dB；前後各一格淡入淡出。
  其他頻率、其他時間不動。EP66：被動到的地方加起來約 1.3 秒，最明顯 8 處降 10 到 57 dB，口哨格數 112 → 2。
"""
import argparse, json, subprocess, sys, wave
from pathlib import Path

import numpy as np

SR = 44100
N, H = 2048, 512
LO, HI, TON_MIN, LVL_MIN, UNVOICED, KEEP, BW, MAX_CUT = 2500, 6000, 20.0, -10.0, -12.0, 12.0, 300, 30.0


def read(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def write(path, x):
    with wave.open(str(path), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def _db(a):
    return 10 * np.log10(a + 1e-20)


def detect(f, t, P):
    """每一格是不是口哨；回傳 (hit, 頻段內的功率, 頻段中位數, 最高頻點的頻率, 比中位數高幾 dB, 比說話主體差幾 dB)。"""
    low = _db(P[(f >= 80) & (f < 1000)].sum(0)); body = _db(P[(f >= 100) & (f < 4000)].sum(0))
    ref = np.median(body[body > np.percentile(body, 40)])
    m = (f >= LO) & (f < HI); Pm = P[m]; med = np.median(Pm, 0)
    ton = _db(Pm.max(0)) - _db(med); lvl = _db(Pm.max(0)) - ref
    hit = (low - ref < UNVOICED) & (ton >= TON_MIN) & (lvl > LVL_MIN)
    return hit, m, Pm, med, f[m][Pm.argmax(0)], ton, lvl


def events(t, hit, peak_hz, ton, gap=0.4):
    """把相鄰的口哨格合成一處，給 QA 列時間點。"""
    out = []
    for k in np.where(hit)[0]:
        if out and t[k] - out[-1]["end"] <= gap:
            e = out[-1]; e["end"] = float(t[k]); e["frames"] += 1
            if ton[k] > e["over_db"]: e.update(over_db=round(float(ton[k]), 1), hz=int(peak_hz[k]), t=round(float(t[k]), 2))
        else:
            out.append({"t": round(float(t[k]), 2), "end": float(t[k]), "frames": 1, "over_db": round(float(ton[k]), 1), "hz": int(peak_hz[k])})
    for e in out:
        e["at"] = f"{int(e['t'] // 60)}:{e['t'] % 60:04.1f}"; del e["end"]
    return out


def scan(x):
    from scipy.signal import stft
    f, t, Z = stft(x, SR, nperseg=N, noverlap=N - H, boundary=None)
    hit, m, Pm, med, pk, ton, lvl = detect(f, t, np.abs(Z) ** 2)
    return {"whistle_frames": int(hit.sum()), "frame_ms": round(H / SR * 1000, 1), "events": events(t, hit, pk, ton)}


def process(src, dst, log=None):
    from scipy.ndimage import uniform_filter1d
    from scipy.signal import istft, stft
    x = read(src)
    f, t, Z = stft(x, SR, nperseg=N, noverlap=N - H, boundary="even")
    P = np.abs(Z) ** 2
    hit, m, Pm, med, pk, ton, lvl = detect(f, t, P)
    fm = f[m]; G = np.zeros_like(P)   # 每個頻點要壓幾 dB
    for k in np.where(hit)[0]:
        exc = _db(Pm[:, k]) - _db(med[k]) - KEEP
        for b in np.where(exc > 0)[0]:
            sel = np.abs(f - fm[b]) <= BW / 2
            G[sel, k] = np.maximum(G[sel, k], min(exc[b], MAX_CUT))
    G = np.maximum(G, np.maximum(np.roll(G, 1, 1), np.roll(G, -1, 1)) * 0.7)
    G = uniform_filter1d(G, 3, axis=1)
    _, y = istft(Z * 10 ** (-G / 20), SR, nperseg=N, noverlap=N - H, boundary=True)
    write(dst, y[:len(x)])
    ev = events(t, hit, pk, ton)
    info = {"whistle_frames_before": int(hit.sum()), "events": ev}
    if log:
        Path(log).parent.mkdir(parents=True, exist_ok=True)
        Path(log).write_text(json.dumps(info, ensure_ascii=False, indent=1))
    print(f"dewhistle: {len(ev)} 處、{int(hit.sum())} 格（約 {hit.sum() * H / SR:.1f} 秒）壓掉窄頻口哨音")
    return info


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("--log")
    a = ap.parse_args()
    process(a.src, a.dst, a.log)
