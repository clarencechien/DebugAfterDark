"""深夜 Debug: speech generation and mastering on Gemini 3.8 TTS (ported from ttspoc podcast/make_podcast.py, 799872e).

  python3 tools/make_podcast.py episode --voice D1 --script episodes/<ep>/script.json --tag <ep> --takes 3
  python3 tools/make_podcast.py master  --voice D1 --script episodes/<ep>/script.json --tag <ep> --match-eq \
          [--ident show/ident/ident.flac] [--out episodes/<ep>/<ep>.mp3]
  python3 tools/make_podcast.py design | audition | judge ...   # voice design and auditions (POC; voices are in voices/registry.json)
  python3 tools/make_podcast.py voices                          # refresh expire_time of the designed voices (docs/voice.md)

Text is spoken verbatim by 3.8 TTS; delivery goes in speech_metadata.style.
Every segment is checked against the duration the text implies, because 3.8 TTS can
stop early without returning an error (see experiments/pilot/latency_pilot.jsonl).
"""
import argparse, base64, json, math, os, re, shutil, struct, subprocess, sys, time, wave
from pathlib import Path

from google import genai
from google.genai import types
import usage_log   # 用量記錄給工廠儀表板（Gemini 花費估算）
usage_log.patch_gemini("make_podcast")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
SCRIPT = ROOT / "episodes" / "ep01-fifth-move" / "draft.json"   # only audition/judge fall back to this (audition_text)
STYLES = ROOT / "prompts" / "styles.json"
TTS_MODEL = "gemini-3.8-flash-tts"
JUDGE_MODEL = "gemini-3.8-flash"
SR = 24000
CHARS_PER_SEC = 4.5
OK_RATIO = (0.6, 1.6)

DESIGNS = {
    "D1": ("磁性深夜",
           "三十五歲左右的台灣男生，講標準台灣國語，聲音低沉、有磁性，帶一點點沙啞和氣音，"
           "慵懶放鬆，像深夜電台主持人在跟朋友聊天，偶爾自嘲、帶點痞痞的幽默。"
           "沒有中國大陸的捲舌腔和兒化音。"),
    "D2": ("工程師學長",
           "三十歲左右的台灣男工程師，講標準台灣國語，聲音低沉、溫暖、有磁性，咬字清楚，"
           "講到技術時自信又帶點興奮，像科技 podcast 主持人，中英夾雜很自然，英文技術名詞發音標準。"
           "沒有中國大陸的捲舌腔和兒化音。"),
}
STUDIO = {"S1": "Algieba", "S2": "Charon", "S3": "Enceladus", "S4": "Umbriel"}


def client():
    # 3.8 TTS and the voices endpoint exist only on v1beta. google-genai 3.x defaults to v1, where the TTS call
    # fails with 404 "model not found" (2026-11-20, google-genai 3.6.1), so ask for v1beta explicitly.
    return genai.Client(api_key=os.environ.get("GEMINI_API_KEY") or os.environ["gemini_key"],
                        http_options={"api_version": "v1beta"})


def load_script(path=None):
    return json.loads(Path(path or SCRIPT).read_text(encoding="utf-8"))


def seg_dir(a):
    """Output folder for one voice + script version, e.g. segments/D1 or segments/D1_tw."""
    return OUT / "segments" / (f"{a.voice}_{a.tag}" if getattr(a, "tag", "") else a.voice)


def long_pauses(path, min_len=0.6):
    """Count pauses of at least min_len seconds (ignoring leading and trailing silence)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", f"silencedetect=noise=-35dB:d={min_len}", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", r)]
    dur = wav_duration(path)
    return sum(1 for t in starts if 0.2 < t < dur - 0.8)


def spoken_chars(text):
    return len(re.sub(r"<[^>]+>|[\s，。、！？「」〈〉：；.,!?:;]", "", text))


def registry():
    """Designed-voice IDs: a freshly designed out/voices.json first, else the committed voices/registry.json."""
    for p in (OUT / "voices.json", ROOT / "voices" / "registry.json"):
        if p.exists():
            return json.loads(p.read_text())
    return {}


def style_text(sc, version):
    """Base delivery style: the script's own base_style_<v> if present, else prompts/styles.json."""
    if version == "v1":
        return sc.get("base_style") or json.loads(STYLES.read_text(encoding="utf-8"))["v1"]
    return sc.get(f"base_style_{version}") or json.loads(STYLES.read_text(encoding="utf-8"))[version]


def voice_id(key):
    reg = registry()
    if key in reg:
        return reg[key]["id"]
    if key in STUDIO:
        return STUDIO[key]
    return key  # raw voice name or voice_... id


def wav_duration(path):
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def tts(c, text, style, voice, path):
    t0 = time.perf_counter()
    r = c.interactions.create(
        model=TTS_MODEL,
        input=[{"type": "user_input", "content": [{"type": "text", "text": text,
                "annotations": [{"type": "speech_metadata", "style": style}]}]}],
        response_format={"type": "audio"},
        generation_config={"speech_config": [{"voice": voice}]})
    d = r.model_dump()
    path.write_bytes(base64.b64decode(d["output_audio"]["data"]))
    # The model that actually answered, next to the audio: if Google reroutes TTS_MODEL, the log shows it (2026-11-20).
    path.with_suffix(".meta.json").write_text(json.dumps({"model_requested": TTS_MODEL, "model_served": (d.get("model") or "").removeprefix("models/") or None,
        "interaction_id": d.get("id"), "voice": voice, "style": style, "text": text,
        "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, ensure_ascii=False, indent=1), encoding="utf-8")
    u = d.get("usage") or {}
    usage_log.log_gemini("make_podcast", d.get("model") or TTS_MODEL, u.get("total_input_tokens") or 0, u.get("total_output_tokens") or 0)
    return time.perf_counter() - t0, u.get("total_output_tokens")


def tts_batch(c, items, poll_s=15, max_wait_s=6 * 3600):
    """Batch API path (2026-11-26 cost experiment, docs/cost.md): send every take as one batch job, write the wavs and
    sidecars like tts() does, and return. Same model and designed voice; Google bills Batch at a discount, but it is
    asynchronous (a one-line probe took 160 s). items = [(text, style, voice, path)]. Takes that fail here are simply
    not written, so the normal per-take loop afterwards regenerates them synchronously."""
    reqs = [{"contents": [{"role": "user", "parts": [{"text": t, "speech_metadata": {"style": st}}]}],
             "config": {"response_modalities": ["AUDIO"], "speech_config": {"voice_config": {"voice": v}}}}
            for t, st, v, _ in items]
    job = c.batches.create(model=TTS_MODEL, src=reqs)
    print(f"batch {job.name}: {len(reqs)} takes submitted to {TTS_MODEL}", flush=True)
    t0 = time.time()
    while True:
        job = c.batches.get(name=job.name)
        state = str(job.state)
        if state.endswith(("SUCCEEDED", "FAILED", "CANCELLED", "EXPIRED")):
            break
        if time.time() - t0 > max_wait_s:
            sys.exit(f"batch {job.name} still {state} after {max_wait_s}s; rerun later with the same command (takes on disk are reused)")
        time.sleep(poll_s)
    print(f"batch {job.name}: {state} after {time.time() - t0:.0f}s", flush=True)
    if not state.endswith("SUCCEEDED"):
        return
    tin = tout = n = 0
    for (text, style, voice, path), r in zip(items, job.dest.inlined_responses or []):
        if r.error or not r.response or not r.response.candidates:
            print(f"  {path.name}: batch error {r.error}"); continue
        part = r.response.candidates[0].content.parts[0]
        data = part.inline_data.data
        if "wav" in (part.inline_data.mime_type or ""):
            path.write_bytes(data)
        else:   # raw PCM (audio/L16;rate=24000)
            with wave.open(str(path), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(data)
        um = r.response.usage_metadata
        tin += um.prompt_token_count or 0; tout += um.candidates_token_count or 0; n += 1
        path.with_suffix(".meta.json").write_text(json.dumps({"model_requested": TTS_MODEL,
            "model_served": (r.response.model_version or TTS_MODEL).removeprefix("models/"), "batch": job.name,
            "voice": voice, "style": style, "text": text, "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
            ensure_ascii=False, indent=1), encoding="utf-8")
    usage_log.log_gemini("make_podcast", TTS_MODEL, tin, tout, calls=n, batch=True, batch_job=job.name)


def served_model(wav):
    """model_served from the sidecar tts() wrote next to a take; None for takes made before 2026-11-20."""
    m = Path(wav).with_suffix(".meta.json")
    return json.loads(m.read_text(encoding="utf-8")).get("model_served") if m.exists() else None


def cmd_voices(a):
    """Refresh expire_time and model of every designed voice in voices/registry.json (read-only API call, no audio).

    Stored voices expire after a year without use; synthesis with the voice pushes expire_time back."""
    c = client(); p = ROOT / "voices" / "registry.json"; reg = json.loads(p.read_text(encoding="utf-8"))
    for key, v in reg.items():
        try:
            g = c.voices.get(v["id"]).model_dump(mode="json")
        except Exception as e:
            print(f"{key:5s} {v['id']}  NOT FOUND ({type(e).__name__}: {e})"); continue
        v["expire_time"] = str(g.get("expire_time")); v["model"] = g.get("model"); v["checked"] = time.strftime("%Y-%m-%d")
        print(f"{key:5s} {v['id']}  expires {v['expire_time']}  model {v['model']}")
    if not a.dry_run:
        p.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def cmd_design(a):
    c = client(); OUT.mkdir(parents=True, exist_ok=True)
    reg = registry()
    for key, (name, prompt) in DESIGNS.items():
        if key in reg:
            print("exists", key, reg[key]["id"]); continue
        v = c.voices.create(store=True, voice={
            "model": TTS_MODEL, "type": "prompted", "display_name": f"podcast-{key}-{name}",
            "gender": "male", "language_code": "zh-TW", "prompted": {"input": prompt}}).model_dump()
        (OUT / f"design_sample_{key}.wav").write_bytes(base64.b64decode(v["sample_audio"]["data"]))
        reg[key] = {"id": v["id"], "name": name, "prompt": prompt, "expire_time": str(v.get("expire_time"))}
        (OUT / "voices.json").write_text(json.dumps(reg, ensure_ascii=False, indent=1))
        print("created", key, v["id"])


def cmd_audition(a):
    c = client(); sc = load_script(); d = OUT / "audition"; d.mkdir(parents=True, exist_ok=True)
    keys = a.voices.split(",") if a.voices else list(DESIGNS) + list(STUDIO)
    for k in keys:
        p = d / f"{k}_{STUDIO.get(k, registry().get(k, {}).get('name', k))}.wav"
        wall, tok = tts(c, sc["audition_text"], sc["base_style"], voice_id(k), p)
        print(f"{k:4s} {p.name:28s} wall={wall:5.1f}s audio={wav_duration(p):5.1f}s tokens={tok}")


JUDGE_PROMPT = """你是台灣 podcast 製作人，正在幫一個「深夜科技 podcast」挑男主持人的聲音。
目標聲音：台灣國語口音、低沉有磁性、慵懶放鬆、像跟朋友聊天、會自嘲，英文技術名詞唸得自然。
請聽音檔並對照原文，只輸出 JSON：
{"transcript": "逐字稿", "taiwan_accent_1to5": n, "magnetic_low_1to5": n, "relaxed_conversational_1to5": n,
 "english_terms_1to5": n, "naturalness_1to5": n, "mispronunciations": ["詞：聽到的唸法"],
 "tags_read_aloud": true或false, "truncated": true或false, "voice_drift": true或false, "verdict": "一句話評語"}
原文：{text}"""


def judge(c, path, text):
    r = c.models.generate_content(
        model=JUDGE_MODEL,
        contents=[types.Part.from_bytes(data=Path(path).read_bytes(), mime_type="audio/wav"),
                  JUDGE_PROMPT.replace("{text}", text)],
        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0))
    try:
        j = json.loads(r.text)
    except Exception:
        j = {"raw": r.text}
    return {**j, "model_version": r.model_version} if isinstance(j, dict) else {"result": j, "model_version": r.model_version}


def cmd_judge(a):
    c = client(); sc = load_script(); rows = []
    for f in a.files:
        text = a.text or sc["audition_text"]
        j = judge(c, f, text)
        keys = ["taiwan_accent_1to5", "magnetic_low_1to5", "relaxed_conversational_1to5", "english_terms_1to5", "naturalness_1to5"]
        score = sum(j.get(k, 0) or 0 for k in keys)
        rows.append({"file": Path(f).name, "score": score, **j})
        print(f"{Path(f).name:30s} total={score:2d}/25 " + " ".join(f"{k.split('_')[0]}={j.get(k)}" for k in keys) + f" | {j.get('verdict')}")
    out = Path(a.out) if a.out else OUT / "audition_judged.json"
    out.write_text(json.dumps(sorted(rows, key=lambda r: -r["score"]), ensure_ascii=False, indent=1))


def cmd_episode(a):
    global TTS_MODEL
    TTS_MODEL = a.model or TTS_MODEL
    c = client(); sc = load_script(a.script); d = seg_dir(a); d.mkdir(parents=True, exist_ok=True)
    vid = voice_id(a.voice); log = []
    # Selection runs Breeze on Modal next; start its container now (2026-11-10). Since 2026-11-22 Colab goes first
    # (--asr breeze-cloud) and Modal is only the fallback, so don't pay for an idle Modal container when Colab is set up.
    if os.environ.get("modal") and not os.environ.get("COLAB_ADC_JSON"):
        try:
            from modal_breeze import warm_remote
            warm_remote()
        except ImportError:
            pass
    log_path = d / "log.json"
    old = {r["id"]: r for r in json.loads(log_path.read_text())} if log_path.exists() else {}
    only = set(a.only.split(",")) if a.only else None
    # Every take is an independent API call, so they run in parallel (2026-11-07: 30 takes ~10 min -> ~3 min).
    # Each take keeps its own retry loop: a cached file that fails the duration check is regenerated.
    jobs, plan = [], []
    for s in sc["segments"]:
        if only and s["id"] not in only:
            if s["id"] in old: plan.append(("old", old[s["id"]]))
            continue
        p = d / f"{s['id']}.wav"
        # other languages set their own speaking rate and joiner in script.json (en/ja editions)
        expected = spoken_chars(s["text"]) / sc.get("chars_per_sec", CHARS_PER_SEC)
        style = f"{style_text(sc, a.style)}{sc.get('mood_joiner', '。這一段：')}{s['mood']}"
        first = len(list(d.glob(f"{s['id']}.take*.wav"))) if a.add_takes else 0   # keep existing takes, add new ones after them
        force = a.force or bool(only and not a.add_takes)
        ks = list(range(first, first + (a.add_takes or a.takes)))
        for k in ks:
            tp = p if (a.takes == 1 and not a.add_takes) else d / f"{s['id']}.take{k}.wav"
            jobs.append((s, k, tp, expected, style, force))
        plan.append(("new", (s, p, expected, ks)))

    if a.batch:
        todo = [(s["text"], style, vid, tp) for s, k, tp, expected, style, force in jobs if force or not tp.exists()]
        if todo:
            tts_batch(c, todo)
        jobs = [(s, k, tp, expected, style, False) for s, k, tp, expected, style, force in jobs]   # reuse the batch output

    def run(job):
        s, k, tp, expected, style, force = job
        for attempt in range(1, a.retries + 2):
            if tp.exists() and not force and attempt == 1:
                wall, tok = 0.0, None
            else:
                for net in range(3):
                    try:
                        wall, tok = tts(c, s["text"], style, vid, tp); break
                    except Exception as e:
                        if net == 2:
                            raise
                        print(f"{s['id']:16s} take{k} network retry after {type(e).__name__}")
            dur = wav_duration(tp); ratio = dur / expected
            ok = OK_RATIO[0] <= ratio <= OK_RATIO[1]
            lp = long_pauses(tp)
            print(f"{s['id']:16s} take{k} try{attempt} wall={wall:5.1f}s audio={dur:5.1f}s expected~{expected:5.1f}s ratio={ratio:4.2f} pauses>=0.6s={lp} {'OK' if ok else 'RETRY'}", flush=True)
            if ok:
                break
            force = True  # cached file failed the check; regenerate
        return (s["id"], k), {"path": tp, "ok": ok, "dur": dur, "ratio": ratio, "pauses": lp, "wall": wall, "tok": tok, "attempt": attempt,
                              "model_served": served_model(tp)}

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max(1, a.parallel)) as pool:
        done = dict(pool.map(run, jobs))
    for kind, item in plan:
        if kind == "old":
            log.append(item); continue
        s, p, expected, ks = item
        takes = [done[(s["id"], k)] for k in ks]
        # pick: passes the duration check, then fewest long pauses per minute, then shorter
        best = min(takes, key=lambda t: (not t["ok"], t["pauses"] / max(t["dur"], 1) * 60, t["dur"]))
        if best["path"] != p:
            shutil.copyfile(best["path"], p)
        dur, ratio, ok, wall, tok, attempt = best["dur"], best["ratio"], best["ok"], best["wall"], best["tok"], best["attempt"]
        log.append({"id": s["id"], "attempts": attempt, "audio_s": round(dur, 2), "expected_s": round(expected, 1),
                    "ratio": round(ratio, 2), "ok": ok, "wall_s": round(wall, 1), "tokens": tok,
                    "takes": [{"file": t["path"].name, "audio_s": round(t["dur"], 1), "pauses_ge_0_6s": t["pauses"], "ok": t["ok"],
                               "model_served": t["model_served"]} for t in takes],
                    "chosen": best["path"].name, "model_requested": TTS_MODEL, "model_served": best["model_served"], "voice": vid})
    (d / "log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
    bad = [r["id"] for r in log if not r["ok"]]
    served = sorted({str(r.get("model_served")) for r in log})
    print(f"TTS model served: {', '.join(served)}" + ("" if served == [TTS_MODEL] else f"  <-- requested {TTS_MODEL}; check before mastering"))
    print("all segments OK" if not bad else f"FAILED after retries: {bad}")


def synth_sting(path, seconds=3.2, rising=True):
    """Short synth 'boot' sting: arpeggiated sine pluck over a low pad, generated in code (no samples)."""
    notes = [220.0, 277.18, 329.63, 440.0] if rising else [440.0, 329.63, 277.18, 220.0]
    n = int(SR * seconds); frames = bytearray()
    for i in range(n):
        t = i / SR
        pad = 0.10 * math.sin(2 * math.pi * 110 * t) * min(1, t / 0.4) * max(0.0, 1 - t / seconds)
        pad += 0.05 * math.sin(2 * math.pi * 164.81 * t) * min(1, t / 0.6) * max(0.0, 1 - t / seconds)
        pl = 0.0
        for k, f in enumerate(notes):
            t0 = 0.18 * k
            if t >= t0:
                dt = t - t0
                pl += 0.22 * math.exp(-4.5 * dt) * (math.sin(2 * math.pi * f * dt) + 0.3 * math.sin(4 * math.pi * f * dt))
        v = max(-1.0, min(1.0, pad + pl))
        frames += struct.pack("<h", int(v * 32767 * 0.8))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(frames))


def silence(path, seconds):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(b"\x00\x00" * int(SR * seconds))


BANDS = [100 * 2 ** (k / 3) for k in range(0, 21)]   # 1/3-octave band edges, 100 Hz to ~10 kHz


def segment_f0(path):
    """Median F0 in Hz over voiced 10 ms frames (tools/measures.py tracker); 0 if none."""
    import measures
    f = measures.f0_frames(measures.read(path)); f = f[f > 0]
    return float(measures.np.median(f)) if len(f) else 0.0


def band_spectrum(path):
    """Long-term average spectrum in 1/3-octave bands (dB, mean-removed), voiced/active frames only."""
    import numpy as np
    with wave.open(str(path)) as w:
        sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    n = 4096; win = np.hanning(n); acc = np.zeros(n // 2 + 1); k = 0
    for i in range(0, len(x) - n, n // 2):
        fr = x[i:i + n]
        if np.sqrt(np.mean(fr ** 2)) < 0.01:
            continue
        acc += np.abs(np.fft.rfft(fr * win)) ** 2; k += 1
    f = np.fft.rfftfreq(n, 1 / sr)
    db = np.array([10 * np.log10(acc[(f >= lo) & (f < hi)].mean() / max(k, 1) + 1e-12) for lo, hi in zip(BANDS[:-1], BANDS[1:])])
    return db - db.mean()


def apply_band_eq(src, dst, gains_db):
    """Linear-phase EQ through the 1/3-octave band centres (ffmpeg firequalizer)."""
    centres = [(lo * hi) ** 0.5 for lo, hi in zip(BANDS[:-1], BANDS[1:])]
    entries = ";".join(f"entry({c:.0f},{g:.2f})" for c, g in zip(centres, gains_db))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", f"firequalizer=gain_entry='{entries}':zero_phase=on",
                    "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(dst)], check=True)


def measure_lufs(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[0-9.]+) LUFS", r)[-1])


def cmd_master(a):
    sc = load_script(a.script); d = seg_dir(a); m = OUT / "master"; m.mkdir(parents=True, exist_ok=True)
    synth_sting(m / "intro.wav", rising=True); synth_sting(m / "outro.wav", rising=False)
    silence(m / "gap.wav", 0.6); silence(m / "lead.wav", 0.4)
    seq = [m / "intro.wav", m / "lead.wav"]
    name = f"{a.voice}_{a.tag}" if a.tag else a.voice
    norm_dir = m / f"norm_{name}"; norm_dir.mkdir(exist_ok=True); levels = []
    for i, s in enumerate(sc["segments"]):
        src = d / f"{s['id']}.wav"
        if a.seg_lufs == a.seg_lufs:   # NaN disables per-segment normalization
            # Per-segment loudness: segments come from separate TTS requests and differ by several dB; the
            # whole-episode loudnorm below cannot fix that, so bring each one to the same level first.
            before = measure_lufs(src); out = norm_dir / src.name
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", f"volume={a.seg_lufs - before:.2f}dB",
                            "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(out)], check=True)
            levels.append({"id": s["id"], "lufs_before": round(before, 1), "gain_db": round(a.seg_lufs - before, 1), "lufs_after": round(measure_lufs(out), 1)})
            src = out
        seq.append(src)
    if a.pitch_align and a.seg_lufs == a.seg_lufs:
        # Pitch alignment (Clarence 12/18, EP83 blind A/B): segments come from separate TTS requests and their average
        # pitch differs by up to ~8 Hz, heard as a jump at the seam. Move each segment's median F0 toward the episode
        # median by resampling (asetrate + atempo keeps the length). Rubberband with formant preservation left an
        # audible resonance (共鳴聲) at +4.5 Hz; resampling did not. Runs before --match-eq, which evens out the small
        # brightness change that resampling brings. Only the normalised copies in norm_dir are touched.
        import numpy as np
        seg_files = [x for x in seq if x.parent == norm_dir]
        meds = [segment_f0(x) for x in seg_files]; target = float(np.median([f for f in meds if f > 0])); pa_log = []
        for x, f0 in zip(seg_files, meds):
            # Dead band (Clarence 12/28, EP94/EP98 A/B: 不推比較好): resampling drags the formants along, so a 3 Hz move can
            # sound like another person. Leave segments within pitch_dead_hz alone and only remove the excess beyond it.
            d_hz = target - f0 if f0 > 0 else 0.0
            shift = float(np.clip(np.sign(d_hz) * max(0.0, abs(d_hz) - a.pitch_dead_hz), -a.pitch_max_hz, a.pitch_max_hz))
            if abs(shift) >= 0.3:
                ratio = (f0 + shift) / f0; tmp = x.with_suffix(".pa.wav")
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(x), "-af",
                                f"asetrate={SR * ratio:.2f},aresample={SR},atempo={1 / ratio:.6f}",
                                "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(tmp)], check=True)
                tmp.replace(x)
            pa_log.append({"id": x.stem, "f0_before_hz": round(f0, 1), "shift_hz": round(shift, 1) if abs(shift) >= 0.3 else 0.0,
                           "f0_after_hz": round(segment_f0(x), 1)})
        (norm_dir / "pitch_align.json").write_text(json.dumps({"target_hz": round(target, 1), "max_hz": a.pitch_max_hz, "dead_hz": a.pitch_dead_hz,
                                                               "segments": pa_log}, ensure_ascii=False, indent=1))
        print(f"pitch align to {target:.1f} Hz:", " ".join(f"{e['f0_before_hz']}->{e['f0_after_hz']}" for e in pa_log))
    if a.match_eq and a.seg_lufs == a.seg_lufs:
        # Tonal matching: pull every segment's long-term spectrum toward the episode median, then re-level.
        import numpy as np
        seg_files = [x for x in seq if x.parent == norm_dir]
        specs = np.array([band_spectrum(x) for x in seg_files]); target = np.median(specs, axis=0); eq_log = []
        for x, sp in zip(seg_files, specs):
            g = np.clip((target - sp) * a.match_strength, -a.match_max_db, a.match_max_db)
            g = np.convolve(np.pad(g, 1, mode="edge"), [0.25, 0.5, 0.25], mode="valid")     # smooth across neighbouring bands
            tmp = x.with_suffix(".eq.wav"); apply_band_eq(x, tmp, g)
            lv = measure_lufs(tmp)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-af", f"volume={a.seg_lufs - lv:.2f}dB",
                            "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(x)], check=True)
            tmp.unlink()
            eq_log.append({"id": x.stem, "gains_db": [round(float(v), 2) for v in g],
                           "deviation_before_db": round(float(np.sqrt(np.mean((sp - target) ** 2))), 2),
                           "deviation_after_db": round(float(np.sqrt(np.mean((band_spectrum(x) - target) ** 2))), 2)})
        (norm_dir / "match_eq.json").write_text(json.dumps(eq_log, ensure_ascii=False, indent=1))
        print("tonal match, spectral deviation dB:", " ".join(f"{e['deviation_before_db']}->{e['deviation_after_db']}" for e in eq_log))
    if a.match_edges and a.seg_lufs == a.seg_lufs:
        # Edges (Clarence 12/24, EP92): a TTS request starts louder and duller than it ends, so even with matched
        # segments every seam jumps. Pull both edges toward the segment's own average; tools/edge_match.py.
        sys.path.insert(0, str(Path(__file__).parent)); import edge_match
        seg_files = [x for x in seq if x.parent == norm_dir]; before = edge_match.report(norm_dir)
        em_log = [dict(id=x.stem, **edge_match.match_edges(x, x)) for x in seg_files]; after = edge_match.report(norm_dir)
        (norm_dir / "edge_match.json").write_text(json.dumps({"segments": em_log, "before": before, "after": after}, ensure_ascii=False, indent=1))
        print("edge match, mean seam jump dB per band:", before["seam_mean_db"], "->", after["seam_mean_db"])
    # 0.6 s gap between segments. In ttspoc these two lines sat inside the match-eq block, after the loop, so no gap
    # was ever inserted (found 2026-11-04, episodes/ep00-intro/review/README.md).
    body = seq[2:]; seq = seq[:2]
    stem = Path(a.script).parent.name if a.script else "ep01"
    gap_log = []
    def gap():
        # --gap-range（Clarence 12/2）：段落之間的停頓不要每次都 0.6 秒，照集數固定亂數，重跑一樣
        if not a.gap_range:
            gap_log.append(0.6); return m / "gap.wav"
        lo, hi = (float(v) for v in a.gap_range.split(","))
        sec = round(gap_rnd.uniform(lo, hi), 2); gap_log.append(sec)
        g = m / f"gap_{sec:.2f}.wav"
        if not g.exists():
            silence(g, sec)
        return g
    import random as _random; gap_rnd = _random.Random(stem)
    for k, x in enumerate(body):
        seq.append(x)
        if k == 0 and a.ident:
            # Fixed ident after the cold open: the same take every episode, levelled but never tonal-matched (it is the anchor).
            ident = norm_dir / "ident.wav"; lv = measure_lufs(Path(a.ident))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(a.ident), "-af", f"volume={a.seg_lufs - lv:.2f}dB",
                            "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(ident)], check=True)
            seq += [m / "gap.wav", ident]
        if k < len(body) - 1: seq.append(gap())
    seq += [m / "lead.wav", m / "outro.wav"]
    if levels:
        (norm_dir / "levels.json").write_text(json.dumps(levels, ensure_ascii=False, indent=1))
        print("segment loudness before:", " ".join(f"{x['lufs_before']}" for x in levels), f"-> all {a.seg_lufs} LUFS")
    lst = m / f"concat_{name}.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in seq))
    raw = m / f"{stem}_{name}_raw.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(raw)], check=True)
    # chapters.py 讀這份重建時間軸（換段停頓不固定之後就不能再假設 0.6 秒）；每次都寫，避免留下上一次的
    (norm_dir / "gaps.json").write_text(json.dumps(gap_log))
    if a.gap_range:
        print("gaps between segments (s):", " ".join(f"{g:.2f}" for g in gap_log))
    dry = raw
    if a.room_wet == a.room_wet:   # 小房間空間感（Clarence 12/2）：在環境音之前加，環境音本身就是房間錄音
        sys.path.insert(0, str(Path(__file__).parent)); import ambience
        wet = m / f"{stem}_{name}_room.wav"; ambience.room(raw, wet, a.room_wet); raw = wet
    if a.ambience:   # 環境音（Clarence 12/2）：底噪＋停頓裡偶爾的鍵盤、杯子聲，在整集 loudnorm 之前混進去，見 docs/ambience.md
        sys.path.insert(0, str(Path(__file__).parent)); import ambience
        amb = m / f"{stem}_{name}_amb.wav"
        ambience.mix(raw, amb, a.ambience, seed=stem, log=Path(a.script).parent / "qa" / "ambience.json" if a.script else None)
        raw = amb
    # --deess（Clarence 12/2 選 B 版）：ㄙㄘㄕ 的尖音在爛喇叭上像爆音，成品上輕輕去齒音；檢查用 tools/sibilance.py。
    # deesser 的頻率是照取樣率算的比例，loudnorm 會輸出 192 kHz，所以先轉回 44.1 kHz，跟試聽的 B 版同樣條件（不轉幾乎沒作用）。
    chain = "highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=10:release=200,loudnorm=I=-16:TP=-1.5:LRA=11" + \
            (f",aresample=44100,deesser=i={a.deess}" if a.deess else "")
    mp3 = Path(a.out) if a.out else OUT / f"{stem}_{name}.mp3"; mp3.parent.mkdir(parents=True, exist_ok=True)
    tags = ["-metadata", f"title={sc['episode']}", "-metadata", f"artist={sc['show']}", "-metadata", f"album={sc['show']}",
            "-metadata", "comment=Synthetic voice generated by TTS (Gemini 3.8 Flash TTS)" + (f"; source {sc['source']}" if sc.get("source") else "")]

    def finish(src, dst, meta, log=None):
        if not a.dewhistle:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", chain, "-ar", "44100", "-ac", "1",
                            "-c:a", "libmp3lame", "-b:a", "128k", *meta, str(dst)], check=True)
            return
        # 削口哨音（Clarence 12/2）：ㄕ、ㄙ 裡的窄頻單音，放在最後（loudnorm、去齒音之後，編 mp3 之前）。
        # 放在殘響或 loudnorm 之前，EP66 成品還留 30 格；放最後剩 1–2 格。見 tools/dewhistle.py、docs/ambience.md「尖音」
        sys.path.insert(0, str(Path(__file__).parent)); import dewhistle
        wav = m / f"{Path(dst).stem}_master.wav"; dw = m / f"{Path(dst).stem}_dewhistle.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", chain, "-ar", "44100", "-ac", "1",
                        "-c:a", "pcm_s16le", str(wav)], check=True)
        dewhistle.process(wav, dw, log=log)
        if a.tame:
            # 壓齒音（Clarence 12/3，EP70）：子音的高頻跟母音一樣大聲時壓下來，削口哨之後做。見 tools/tame.py
            import tame
            tm = m / f"{Path(dst).stem}_tame.wav"
            tame.process(dw, tm, log=Path(log).with_name("tame.json") if log else None); dw = tm
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(dw), "-c:a", "libmp3lame", "-b:a", "128k", *meta, str(dst)], check=True)

    finish(raw, mp3, tags, Path(a.script).parent / "qa" / "dewhistle.json" if a.script and a.dewhistle else None)
    if raw != dry:
        # 殘響和環境音會讓聲紋相似度掉約 0.03（EP67 0.895 → 0.863），match_voice.py track 改量這份同樣後製、但沒加效果的版本
        finish(dry, m / f"{stem}_{name}_dry.mp3", [])
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)],
                               capture_output=True, text=True).stdout)
    print(f"{mp3}  {dur/60:.1f} min  {mp3.stat().st_size/1e6:.1f} MB")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("design")
    p = sub.add_parser("voices", help="refresh expire_time/model of designed voices in voices/registry.json"); p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("audition"); p.add_argument("--voices", default="")
    p = sub.add_parser("judge"); p.add_argument("files", nargs="+"); p.add_argument("--text"); p.add_argument("--out")
    p = sub.add_parser("episode"); p.add_argument("--voice", required=True); p.add_argument("--retries", type=int, default=2); p.add_argument("--force", action="store_true"); p.add_argument("--only", default="", help="comma-separated segment ids to regenerate"); p.add_argument("--script", required=True, help="episodes/<ep>/script.json"); p.add_argument("--tag", default="", help="suffix for the segments folder and output, e.g. tw"); p.add_argument("--takes", type=int, default=1, help="takes per segment; keeps the one with fewest long pauses"); p.add_argument("--parallel", type=int, default=6, help="TTS calls in flight at once"); p.add_argument("--model", default="", help="TTS model for this run, e.g. gemini-3.8-flash-lite-tts (cost experiment, docs/cost.md); default TTS_MODEL"); p.add_argument("--batch", action=argparse.BooleanOptionalAction, default=True, help="first pass through the Batch API (half price, asynchronous; default on since 2026-12-19, Clarence); failed takes are redone synchronously. --no-batch for the old synchronous path"); p.add_argument("--add-takes", type=int, default=0, help="with --only: render N more takes after the existing ones, leaving them untouched"); p.add_argument("--style", choices=["v1", "v2", "v3", "v4", "v5"], default="v5", help="v5 (default) = Taiwan Mandarin traits, amateur feel, clear tones; v2 = confident and rhythmic but drifts toward a broadcast accent; v3 = rhythmic and Taiwanese-leaning; v4 = v3 plus explicit Taiwan Mandarin phonetic traits and an amateur feel; v5 = v4 plus clear tones (in ep01_tw.json)")
    p = sub.add_parser("master"); p.add_argument("--voice", required=True); p.add_argument("--script", required=True); p.add_argument("--tag", default="")
    p.add_argument("--ident", help="fixed ident audio inserted after the first segment (show/ident/ident.flac)")
    p.add_argument("--gap-range", default="", help="random pause between segments, e.g. 0.4,1.2 (default fixed 0.6 s); seeded by episode")
    p.add_argument("--room-wet", type=float, default=float("nan"), help="small-room reverb level in dB relative to dry, e.g. -20 (default off); docs/ambience.md")
    p.add_argument("--dewhistle", action="store_true", help="cut narrow whistle tones in ㄕ/ㄙ (2.5-6 kHz) before reverb/ambience; tools/dewhistle.py, docs/ambience.md")
    p.add_argument("--tame", action="store_true", help="with --dewhistle: lower 2.5 kHz+ in unvoiced frames where sibilants are as loud as vowels (max 8 dB); tools/tame.py, docs/ambience.md")
    p.add_argument("--deess", type=float, default=0.0, help="de-esser intensity for ffmpeg deesser, e.g. 0.25 (default off); docs/ambience.md")
    p.add_argument("--ambience", default="", help="ambience asset folder (show/ambience): room tone + a few keyboard/cup sounds in pauses; docs/ambience.md")
    p.add_argument("--out", help="output mp3, default out/<episode>_<voice>_<tag>.mp3")
    p.add_argument("--seg-lufs", type=float, default=-20.0, help="bring every segment to this loudness before joining; pass nan to skip")
    p.add_argument("--match-edges", action="store_true", help="even out the first and last seconds of each segment (level and tone) toward its own average; tools/edge_match.py")
    p.add_argument("--match-eq", action="store_true", help="tonal matching: EQ each segment toward the episode's median spectrum")
    p.add_argument("--match-strength", type=float, default=0.8); p.add_argument("--match-max-db", type=float, default=6.0)
    p.add_argument("--pitch-align", action="store_true", help="move each segment's median pitch toward the episode median by resampling (needs --seg-lufs); docs/recipe.md step 6")
    p.add_argument("--pitch-max-hz", type=float, default=6.0, help="largest pitch move per segment for --pitch-align, in Hz")
    p.add_argument("--pitch-dead-hz", type=float, default=2.5, help="--pitch-align leaves segments within this distance of the episode median alone and moves the others only by the excess (0 = align everything)")
    a = ap.parse_args()
    {"design": cmd_design, "voices": cmd_voices, "audition": cmd_audition, "judge": cmd_judge, "episode": cmd_episode, "master": cmd_master}[a.cmd](a)
