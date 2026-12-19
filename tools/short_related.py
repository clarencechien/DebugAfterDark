"""Short 的「相關影片」有沒有設好：讀 Short 公開頁面，看相關影片按鈕連去哪一支（API 讀不到這個欄位）。

  python3 tools/short_related.py                 # 檢查 youtube/todo.json 裡到期、還開著的 short-related 待辦，印結果
  python3 tools/short_related.py --write         # 設好的直接在 todo.json 標 done（done_by: "auto"）

factory_status.py 每次算 repo.json 時也會呼叫 related_of()，設好的待辦在儀表板上就不再顯示（不改 todo.json）。
Short 還沒公開、頁面抓不到時回 None，等下次再查。按鈕在頁面 JSON 的 reelCarouselButtonViewModel 裡（2026-12-07 確認）。
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def related_of(short_id, timeout=20):
    """Short 頁面上相關影片按鈕連去的影片 id 集合；抓不到（還沒公開、網路）回 None。"""
    try:   # 還沒公開（私人／排程中）的 oEmbed 回 401/404：當成還不能查，不是「沒設」
        urllib.request.urlopen(f"https://www.youtube.com/oembed?format=json&url=https://youtu.be/{short_id}", timeout=timeout).read()
    except Exception:
        return None
    req = urllib.request.Request(f"https://www.youtube.com/shorts/{short_id}",
                                 headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "zh-TW,zh;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            html = r.read().decode("utf-8", "ignore")
    except Exception:
        return None
    if f'"videoId":"{short_id}"' not in html:
        return None
    out = set()
    for m in re.finditer(r'"reelCarouselButtonViewModel"', html):
        w = re.search(r'"url":"/watch\?v=([\w-]{11})', html[m.end():m.end() + 3000])
        if w and w.group(1) != short_id:   # 沒設相關影片時只有「AI」標籤按鈕，往後 3000 字會撈到 Short 自己（EP23，12/19）
            out.add(w.group(1))
    return out


def target_of(item, uploads):
    """待辦要連去的影片版 id：uploads.json 的 epNN.video 優先（重傳過會換 id），沒有才用待辦文字裡的 id。"""
    m = re.search(r"EP(\d+)", item.get("text", ""))
    if m:
        v = (uploads.get(f"ep{int(m.group(1)):02d}") or {}).get("video")
        if v:
            return v
    m = re.search(r"(?:youtu\.be/|影片版\s+)([\w-]{11})", item.get("text", ""))
    return m.group(1) if m else None


def short_of(item):
    m = re.search(r"/video/([\w-]{11})/", item.get("url", ""))
    return m.group(1) if m else None


def check(todo, uploads, today):
    """回傳 [(item, 狀態)]，狀態：done／wrong:<id>／not_set／unknown。只查到期、還開著的。"""
    res = []
    for i in todo:
        if i.get("kind") != "short-related" or i.get("status") != "open" or not i.get("due") or i["due"] > today:
            continue
        s, t = short_of(i), target_of(i, uploads)
        if not s or not t:
            continue
        rel = related_of(s)
        st = "unknown" if rel is None else "done" if t in rel else f"wrong:{','.join(sorted(rel))}" if rel else "not_set"
        res.append((i, st))
    return res


if __name__ == "__main__":
    import datetime as dt
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%d")
    p = ROOT / "youtube" / "todo.json"
    todo = json.loads(p.read_text(encoding="utf-8")).get("todo", [])
    uploads = json.loads((ROOT / "youtube" / "uploads.json").read_text(encoding="utf-8"))
    res = check(todo, uploads, today)
    for i, st in res:
        print(f"{st:12} {i['text'][:40]}")
    if "--write" in sys.argv:
        lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
        for i, st in res:
            if st != "done":
                continue
            for k, ln in enumerate(lines):   # 一行一筆的格式，只改那一行
                if json.dumps(i["text"], ensure_ascii=False) in ln and '"status": "open"' in ln:
                    lines[k] = ln.replace('"status": "open"', f'"status": "done", "done_on": "{today}", "done_by": "auto"')
        p.write_text("".join(lines), encoding="utf-8")
        json.loads(p.read_text(encoding="utf-8"))
