#!/usr/bin/env python3
"""畫面檢查（Clarence 12/18：「先考慮在 video short 的流程中用來加入檢查」）。

    python3 tools/visual_check.py <mp4> [<mp4> ...] [--chunk 60] [--out qa.json] [--episode ep82-...]

把影片切成一段一段（預設 60 秒；Short 整支一段），**拿掉聲音**、每秒一格，丟給 Gemini Decision 2
（gemini-decision-2，只回機率、不寫字），每段問下面 QUESTIONS 的是非題。機率超過門檻的段落列在 "flags"，
到那幾秒用 `ffmpeg -ss <秒> -i <mp4> -frames:v 1` 看一張就好。有任何 flag 時結束碼是 1。

為什麼拿掉聲音：12/18 試的時候，題目問「畫面上有沒有國字數字」，它會把旁白念的「零零五零」也算進去，
原版 Short 被判 0.88；拿掉聲音、題目寫「只看畫面」之後是 0.02。

國字數字不問模型（抓不準），改成直接查 mp4 旁邊同名的 .srt，和 --text 給的 visuals.json、short.json。

只檢查畫面上看得到的硬規則。聲音的齒音、口哨音、破音、念錯它完全分不出來（12/18 用人工加瑕疵的 take 和
EP72/EP75 真的念錯的 take 試過，好壞的機率一樣），那些照舊用 artifact_check.py、tame.py、stt_check.py。
試驗紀錄在專案檔案 decision2-eval/README.md。

每段用兩種解析度各問一次。一支 6 分鐘的影片版約 12 萬 token（約 US$0.012），40 秒的 Short 約 1.5 萬 token。用量記在 usage_log。
"""
import argparse, base64, json, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path

MODEL = "gemini-decision-2"
RESOLUTIONS = ("medium", "high")
URL = "https://generativelanguage.googleapis.com/v1beta/decisions"

ONLY = "只看畫面上印出來的字和圖，沒有聲音。"
# 門檻是 12/18 用現有 4 支影片版、22 支 Short 和人工弄壞的版本定的（見 docs/video-web.md「畫面檢查」）。
QUESTIONS = {
    "production_trace": (ONLY + "畫面上有沒有出現製作過程的痕跡，例如審稿人或模型的名字（Fable、Claude、GPT）、"
                         "版本號（v1、v2）、TODO、FIXME、檔名或路徑？", 0.5),
    "text_overlap": (ONLY + "畫面上有沒有文字互相重疊、文字被別的東西蓋住，或文字超出畫面邊緣被切掉？", 0.8),   # 換卡淡入淡出會到 0.7 左右
    "tofu": (ONLY + "畫面上有沒有缺字的方框（□、豆腐字）、亂碼，或顯示不出來的破圖示？", 0.5),
    "simplified": (ONLY + "畫面上的中文有沒有簡體字（例如 这、们、经、钱、时、发）？", 0.5),
    "advice": (ONLY + "畫面上有沒有出現「買進」「賣出」「現在就買」「快買」這類叫觀眾買賣的字？", 0.5),
}


# 國字數字不問模型：12/18 拿 22 支 Short 比對 srt，模型只抓到 17 支裡的 10 支，還誤報 1 支（「同一把尺」）。
# 字幕和字卡的文字本來就在檔案裡，直接比對文字比較準。規則見 docs/video-web.md 第 1 步（12/15 所有數字都用阿拉伯數字）。
NUM = "零〇一二三四五六七八九十百千萬億兆兩"
UNIT = "個位張檔成月年歲塊元號點倍天週次集家筆題道萬千百億兆分"
NUMERAL_RE = re.compile(rf"[{NUM}]{{2,}}|[零〇二三四五六七八九十兩](?=[{UNIT}])|一(?=[成月號倍億兆])")
SKIP_KEYS = {"anchor", "display", "id", "type", "image"}   # anchor 是腳本原句（念法），display 是「念法 → 畫面寫法」對照表
IDIOMS = ("一一", "萬一", "十足", "十分", "一五一十", "三不五時", "千萬別", "千萬不", "千萬要", "千千萬萬", "一千零一")


def numeral_lint(path):
    """回傳 [(行號, 詞, 那一行)]。srt 看字幕行，json 看所有字串值。"""
    p = Path(path)
    if p.suffix == ".json":
        lines = []
        def walk(v):
            if isinstance(v, str): lines.append(v)
            elif isinstance(v, dict): [walk(x) for k, x in v.items() if k not in SKIP_KEYS]
            elif isinstance(v, list): [walk(x) for x in v]
        walk(json.loads(p.read_text(encoding="utf-8")))
    else:
        lines = p.read_text(encoding="utf-8").splitlines()
    hits = []
    for i, line in enumerate(lines, 1):
        if "-->" in line or line.strip().isdigit():
            continue
        clean = line
        for w in IDIOMS:
            clean = clean.replace(w, "　" * len(w))
        for m in NUMERAL_RE.finditer(clean):
            hits.append((i, m.group(), line.strip()))
    return hits


def key():
    return os.environ.get("GEMINI_API_KEY") or os.environ["gemini_key"]


def duration(mp4):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)],
                         capture_output=True, text=True, check=True).stdout
    return float(out)


def cut(mp4, start, length, out):
    """沒有聲音、每秒一格、原尺寸（Decision API 用 resolution=high 才看得清楚簡體字這種細節）。"""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.2f}", "-t", f"{length:.2f}", "-i", str(mp4), "-an",
                    "-vf", "fps=1",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", str(out)], check=True)


def ask(path, resolution):
    body = {"model": MODEL,
            "input": [{"type": "video", "mime_type": "video/mp4", "data": base64.b64encode(Path(path).read_bytes()).decode(),
                       "resolution": resolution}],
            "questions": {k: {"type": "noul", "instructions": q} for k, (q, _) in QUESTIONS.items()}}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"x-goog-api-key": key(), "Content-Type": "application/json"})
    for attempt in range(4):
        try:
            return json.load(urllib.request.urlopen(req, timeout=300))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 3:
                raise SystemExit(f"Decision API {e.code}: {e.read()[:300]!r}")
            time.sleep(5 * (attempt + 1))


def check(mp4, chunk, episode):
    total = duration(mp4)
    if total <= chunk * 1.5:   # Short 或很短的片子整支一段
        spans = [(0.0, total)]
    else:
        n = int(-(-total // chunk))
        spans = [(i * chunk, min(chunk, total - i * chunk)) for i in range(n)]
    rows, flags, tokens = [], [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for i, (s, l) in enumerate(spans):
            part = Path(tmp) / f"c{i}.mp4"
            cut(mp4, s, l, part)
            # 兩種解析度各問一次取最大值：12/18 試的時候，high 才看得出長片裡的簡體字，
            # 但直式 Short 的豆腐字反而只有預設（medium）看得出來。兩次加起來一段 60 秒約 2 萬 token。
            p = {}
            for res in RESOLUTIONS:
                r = ask(part, res)
                tokens += r.get("usage", {}).get("total_input_tokens", 0)
                for k, a in r["answers"].items():
                    p[k] = max(p.get(k, 0.0), round(a["noul"], 3))
            rows.append({"start": round(s, 1), "end": round(s + l, 1), "p": p})
            for k, v in p.items():
                if v >= QUESTIONS[k][1]:
                    flags.append({"check": k, "start": round(s, 1), "end": round(s + l, 1), "p": v})
            print(f"  {s:7.1f}–{s + l:7.1f}s  " + "  ".join(f"{k}={p[k]:.2f}{'!' if p[k] >= QUESTIONS[k][1] else ''}"
                                                       for k in QUESTIONS), flush=True)
    try:
        sys.path.insert(0, str(Path(__file__).parent))
        import usage_log
        usage_log.log_gemini("visual_check", MODEL, tokens, 0, calls=len(spans) * len(RESOLUTIONS),
                             episode=episode or Path(mp4).stem)
    except Exception as e:
        print(f"  usage_log: skipped ({e})", file=sys.stderr)
    return {"file": str(mp4), "duration": round(total, 1), "model": MODEL, "input_tokens": tokens,
            "chunks": rows, "flags": flags}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mp4", nargs="+")
    ap.add_argument("--chunk", type=float, default=60.0, help="每段秒數（預設 60）")
    ap.add_argument("--out", help="結果寫成 JSON")
    ap.add_argument("--episode", help="記在用量紀錄裡的集數")
    ap.add_argument("--text", nargs="*", default=[], help="另外要查國字數字的檔案（visuals.json、short.json、srt），"
                    "結果記在第一支 mp4 底下；mp4 旁邊同名的 .srt 會自動查")
    a = ap.parse_args()
    results = []
    for f in a.mp4:
        print(f)
        res = check(f, a.chunk, a.episode)
        srt = Path(f).with_suffix(".srt")
        texts = ([srt] if srt.exists() else []) + ([Path(x) for x in a.text] if f == a.mp4[0] else [])
        for t in texts:
            seen = set()
            for line_no, word, line in numeral_lint(t):
                if (word, line) in seen:   # 同一句引用出現好幾次只列一次
                    continue
                seen.add((word, line))
                res["flags"].append({"check": "chinese_numerals", "file": str(t), "line": line_no, "word": word,
                                     "text": line.replace("\n", " ")})
        results.append(res)
        for fl in res["flags"]:
            if "word" in fl:
                print(f"  FLAG chinese_numerals {Path(fl['file']).name}:{fl['line']} 「{fl['word']}」 {fl['text']}")
            else:
                print(f"  FLAG {fl['check']} {fl['start']}–{fl['end']}s p={fl['p']:.2f}")
        print("  PASS" if not res["flags"] else f"  {len(res['flags'])} flag(s)")
    if a.out:
        Path(a.out).write_text(json.dumps(results if len(results) > 1 else results[0], ensure_ascii=False, indent=1) + "\n",
                               encoding="utf-8")
    sys.exit(1 if any(r["flags"] for r in results) else 0)


if __name__ == "__main__":
    main()
