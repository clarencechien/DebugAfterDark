#!/usr/bin/env python3
"""工廠儀表板的 repo 區塊：把 main 上的現況算成一份 JSON，寫進專案資料夾給儀表板 Artifact 讀。

儀表板是專案裡的 Artifact（只有專案成員看得到），它打開時直接讀專案資料夾：
  factory/repo.json            這支腳本寫的：上架排程、製作中、下一批（推薦表）、重製池、實驗、待辦、開著的 PR
  research/                    自動研究的題庫、每週的稿、cost.log（Artifact 自己解析，永遠是最新的）
  yt-report/summary.json       每週 YouTube 報表的摘要（Artifact 只取自然流量的數字）

Artifact 讀不到 GitHub，所以 repo 的現況要有人寫進來：每集 thread 開 PR、合併後，或任何改了 main 的 thread，
最後跑一次就好（只用標準函式庫，不呼叫 LLM，幾秒鐘）：

  python3 tools/factory_status.py              # 讀 origin/main，寫 /mnt/project-files/factory/repo.json
  python3 tools/factory_status.py --print      # 只印出，不寫
  python3 tools/factory_status.py --worktree   # 讀目前的工作目錄（測試用；分支上還沒合併的集數也會算進去）

GitHub Action（.github/workflows/factory-state.yml）在每次合併到 main、PR 開關和每 4 小時跑 --worktree，
把結果推到 dashboard-data 分支的 repo.json；儀表板經 Clarence 的 GitHub 連接器讀它，所以不用靠人記得跑。
這支腳本照樣可以手動跑，寫進專案資料夾的 repo.json 是讀不到 GitHub 時的備援。

每集的 stage（Podcast 線的狀態機，全部由檔案推出來，不手填）：
  製作中 → 等試聽 → 已排程 → 已上線（7 天內）→ 成效（上線滿 7 天）
  製作中：還沒有音檔（episode.json 沒有 audio.sha256）
  等試聽：有音檔，status 還不是 final
  已排程：final，published 還沒到
  已上線／成效：published 已過，以 7 天為界
「待製作」是 docs/report-candidates.md 推薦表裡還沒開工的報告（next）。

預設先 `git fetch origin main` 再讀 origin/main，所以在哪個分支上跑都一樣，還沒合併的集數不會被當成已排程。
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import progress  # noqa: E402  同一份「製作中」邏輯，跟 progress.py、yt_report 一致

TPE = dt.timezone(dt.timedelta(hours=8))
REPO = "clarencechien/debugafterdark"
OUT = "/mnt/project-files/factory/repo.json"
SCHEDULE_PAST_DAYS = 8   # 也列最近 8 天已上架的（儀表板「上線 7 天內」那格用）
PATHS = [":(glob)episodes/*/episode.json", ":(glob)episodes/*/progress.json", "docs", "youtube",
         ":(glob)episodes/*/short.json", ":(glob)episodes/*/video/visuals.json", ":(glob)episodes/*/video/render_log.json"]
VIDEO_EXP = "video-version-old-nonai"   # 影片版線的實驗（youtube/experiments.json）：播出順序、開場 A/B、上傳後的 videoId


def now_iso():
    return dt.datetime.now(TPE).isoformat(timespec="seconds")


def md_table_after(md, heading_re):
    """`heading_re` 標題底下第一張 Markdown 表 → (表頭, 列, 該節內文)。標題層級不限；heading_re 不要用跨行的 .*。"""
    m = re.search(rf"^#+ {heading_re}\s*$(.*?)(?=^#+ |\Z)", md, re.M | re.S)
    if not m:
        return [], [], ""
    body, lines = m.group(1), []
    for line in body.splitlines():
        if line.startswith("|"):
            lines.append(line)
        elif lines:
            break
    rows = [[c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))] for line in lines]
    rows = [r for r in rows if not all(re.fullmatch(r":?-+:?", c) for c in r)]
    return (rows[0] if rows else []), rows[1:], body


def links(cell):
    """儲存格裡的 Markdown 連結 → [{text, url}]。"""
    return [{"text": t.strip("`* "), "url": u} for t, u in re.findall(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", cell)]


def plain(cell):
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cell)
    s = re.sub(r"<br\s*/?>", "；", s)
    return re.sub(r"[`*]", "", s).strip()


def stage(m, now):
    """Podcast 線的狀態機（見檔頭）。"""
    pub = progress._published(m)
    if m.get("status") == "final":
        if pub and pub <= now:
            return "已上線" if now - pub < dt.timedelta(days=7) else "成效"
        return "已排程" if pub else "等試聽"
    return "等試聽" if (m.get("audio") or {}).get("sha256") else "製作中"


def episodes(root, now):
    eps = progress.load(root)
    active = {r[0] for r in progress.active_rows(eps, now)}
    out = []
    for name, m, prog in eps:
        num = m.get("number")
        if num is None:
            continue
        ep = f"EP{num:02d}"
        pub = progress._published(m)
        recent = pub and m.get("status") == "final" and pub >= now - dt.timedelta(days=SCHEDULE_PAST_DAYS)
        if ep not in active and not recent:
            continue
        title = m.get("title", "")
        if title.startswith(ep + " "):
            title = title[len(ep) + 1:]
        out.append({
            "ep": ep, "title": title.removesuffix("｜" + ep),
            "report": (m.get("report_slug") or "").replace("_", "-"),
            "status": m.get("status", ""), "published": pub.isoformat() if pub else None,
            "audio": bool((m.get("audio") or {}).get("sha256")),
            "review": prog.get("review") or ("✅" if m.get("status") == "final" else "⬜"),
            "video": prog.get("video", "⬜"), "short": prog.get("short", "⬜"),
            "note": prog.get("note", ""), "active": ep in active, "stage": stage(m, now),
        })
    return out


def next_batch(root, made):
    """docs/report-candidates.md 的推薦表：還沒開工的列，附預排集數（「#n → EPxx」）。"""
    md = (root / "docs" / "report-candidates.md").read_text(encoding="utf-8")
    head, rows, body = md_table_after(md, re.escape("推薦的下一批"))
    plan = {}
    for a, b, e1, _ in re.findall(r"#(\d+)(?:–(\d+))?\s*→\s*EP(\d+)(?:–EP(\d+))?", body):
        for k, n in enumerate(range(int(a), int(b or a) + 1)):
            plan[n] = int(e1) + k
    out = []
    for r in rows:
        if not r or not r[0].isdigit():
            continue
        col = dict(zip(head, r))
        ln = links(col.get("報告", ""))
        slug = re.search(r"/r/([\w-]+)", ln[0]["url"]).group(1) if ln else ""
        if slug in made:
            continue
        n = int(r[0])
        out.append({"n": n, "ep": f"EP{plan[n]}" if n in plan else None, "kind": plain(col.get("類別", "")),
                    "report": ln[0] if ln else None, "angle": plain(col.get("標題方向", "")),
                    "time": plain(col.get("製作時間（估）", ""))})
    return out


def tentative(root, year):
    """docs/report-candidates.md「暫定排檔」表：每列一天（12/4 以前兩集、12/5 起一集；日期、集數、類別、報告、狀態），隨時會變。"""
    md = (root / "docs" / "report-candidates.md").read_text(encoding="utf-8")
    head, rows, _ = md_table_after(md, r"暫定排檔[^\n]*")
    out = []
    for r in rows:
        col = dict(zip(head, r))
        d = re.match(r"(\d{1,2})/(\d{1,2})", plain(col.get("日期", "")))
        e = re.match(r"EP(\d+)(?:[–-](?:EP)?(\d+))?", plain(col.get("集數", "")))
        if not d or not e:
            continue
        a = int(e.group(1))
        b = int(e.group(2)) if e.group(2) else a
        if b < a:   # 「EP60–61」寫法
            b = int(str(a)[:-len(e.group(2))] + e.group(2))
        report = col.get("報告", "")
        y = year + 1 if int(d.group(1)) < dt.date.today().month - 6 else year   # 12 月排到隔年 1 月
        out.append({"date": f"{y}-{int(d.group(1)):02d}-{int(d.group(2)):02d}", "eps": [f"EP{n}" for n in range(a, b + 1)],
                    "kind": plain(col.get("類別", "")), "text": plain(report), "links": links(report),
                    "qids": sorted(set(re.findall(r"\b([QR]\d+)\b", plain(report)))),
                    "status": plain(col.get("狀態", ""))})
    return out


def remake_pool(root):
    """docs/remake-candidates.md 的「首選」兩張表（AI／硬、錢）。"""
    path = root / "docs" / "remake-candidates.md"
    if not path.exists():
        return []
    md = path.read_text(encoding="utf-8")
    out = []
    for heading in (r"首選：AI 與硬題目[^\n]*", r"首選：錢[^\n]*"):
        head, rows, _ = md_table_after(md, heading)
        for r in rows:
            col = dict(zip(head, r))
            out.append({"n": plain(col.get("#", "")), "kind": plain(col.get("類別", "")),
                        "angle": plain(col.get("標題方向", "")), "sources": links(col.get("原報告", ""))[:3]})
    return out


def video_line(root, year):
    """影片版線：照實驗的播出順序（錢、其他輪流），每集從檔案推出走到哪一步。
    製作中＝有 video/visuals.json；已錄好＝有 video/render_log.json（還沒 commit 的，儀表板另外看專案檔案 video/ 裡的 mp4）；
    已上傳＝實驗的 videos 有 videoId；Short＝有 short.json（12/2 起每支影片版都做；11/29–12/1 只有錢的題目做）。日期＝開始日＋第幾集（一天一集）。"""
    exp = next((x for x in load_json(root, "youtube/experiments.json", "experiments") if x.get("id") == VIDEO_EXP), None)
    if not exp:
        return None
    arms = exp.get("arms") or {}
    money, other = arms.get("money", []), arms.get("other", [])
    # 後來加進來的集數（11/30 接上的保留集）照 held.dates 的先後接在輪流之後；
    # inserts（12/1 起錢的新集）佔掉的日子，舊集往後順延一天
    fixed = [int(n) for _, n in sorted(((exp.get("held") or {}).get("dates") or {}).items())]
    money = [x for x in money if x[0] not in fixed]
    other = [x for x in other if x[0] not in fixed]
    order = []
    for i in range(max(len(money), len(other))):
        order += [(*money[i], "錢")] if i < len(money) else []
        order += [(*other[i], "其他")] if i < len(other) else []
    arm_of = {x[0]: (x[1], k) for k, xs in (("錢", arms.get("money", [])), ("其他", arms.get("other", []))) for x in xs}
    order += [(n, *arm_of[n]) for n in fixed if n in arm_of]
    m = re.search(r"(\d{1,2})/(\d{1,2})\s*起每天\s*(\d{1,2}:\d\d)", exp.get("schedule") or "")
    start = dt.date(year, int(m.group(1)), int(m.group(2))) if m else None
    inserts = {dt.date.fromisoformat(k): v for k, v in (exp.get("inserts") or {}).items()}
    dates, merged, day = [], [], start
    for x in order:
        while day and day in inserts:
            merged.append((inserts[day][0], inserts[day][1], "錢・新集"))
            dates.append(day.isoformat())
            day += dt.timedelta(days=1)
        merged.append(x)
        dates.append(day.isoformat() if day else None)
        day = day + dt.timedelta(days=1) if day else None
    for k in sorted(inserts):
        if not day or k >= day:
            merged.append((inserts[k][0], inserts[k][1], "錢・新集"))
            dates.append(k.isoformat())
    order = merged
    vids = {**(exp.get("videos") or {}), **(exp.get("inserts_videos") or {})}
    ups_open = {}
    try:   # 新集的影片版 id 有時只寫在 youtube/uploads.json（"epNN": {"video": ...}），沒進實驗檔（EP72，12/7）
        ups = json.loads((root / "youtube" / "uploads.json").read_text(encoding="utf-8"))
        for k, u in ups.items():
            m2 = re.fullmatch(r"ep(\d+)", k)
            if m2 and isinstance(u, dict) and u.get("video"):
                vids.setdefault(str(int(m2.group(1))), u["video"])
            if m2 and isinstance(u, dict) and u.get("opening") in ("A", "B"):
                ups_open[int(m2.group(1))] = u["opening"]
    except (OSError, ValueError):
        pass
    rows = []
    for i, (n, arm, kind) in enumerate(order):
        d = next(iter(sorted(root.glob(f"episodes/ep{n:02d}-*"))), None)
        v = d / "video" if d else None
        try:
            title = json.loads((d / "episode.json").read_text(encoding="utf-8")).get("title") if d else None
        except (OSError, ValueError):
            title = None
        # 實際上傳用的開場（12/7：EP72 排 B、上傳 A）。依序看 render_log.json 的 "opening"、
        # uploads.json 的 "epNN".opening、progress.json 寫的「開場 A/B」；都沒有才用排程的輪替
        actual = None
        try:
            actual = json.loads((v / "render_log.json").read_text(encoding="utf-8")).get("opening") if v else None
        except (OSError, ValueError):
            pass
        actual = actual or ups_open.get(n)
        if not actual and d:
            try:
                m3 = re.search(r"開場\s*([AB])", json.dumps(json.loads((d / "progress.json").read_text(encoding="utf-8")).get("video", ""), ensure_ascii=False))
                actual = m3.group(1) if m3 else None
            except (OSError, ValueError):
                pass
        rows.append({"ep": f"EP{n:02d}", "n": n, "opening": actual or arm, "opening_plan": arm, "kind": kind, "slug": d.name if d else None, "title": title,
                     "date": dates[i],
                     "visuals": bool(v and (v / "visuals.json").exists()), "rendered": bool(v and (v / "render_log.json").exists()),
                     "short": bool(d and (d / "short.json").exists()), "videoId": vids.get(str(n)) or vids.get(f"EP{n:02d}")})
    return {"name": exp.get("name"), "status": exp.get("status"), "time": m.group(3) if m else None, "next_review": exp.get("next_review"),
            "held": (exp.get("held") or {}).get("eps", []), "order": rows}


def open_prs():
    """公開 repo，不用 token；抓不到就回 None（儀表板顯示「這次沒抓到」），不讓整支失敗。"""
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/pulls?state=open&per_page=50",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "factory-status",
                                          **({"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"} if os.environ.get("GITHUB_TOKEN") else {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            prs = json.load(r)
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        print(f"PR 清單抓不到（{e}），這次不放", file=sys.stderr)
        return None
    return [{"n": p["number"], "title": p["title"], "url": p["html_url"], "draft": p.get("draft", False),
             "branch": p["head"]["ref"], "updated": p["updated_at"]} for p in prs]


def load_json(root, rel, key):
    p = root / rel
    return json.loads(p.read_text(encoding="utf-8")).get(key, []) if p.exists() else []


def repo_section(root, source, with_prs=True):
    now = dt.datetime.now(TPE)
    all_eps = progress.load(root)
    made = {(m.get("report_slug") or "").replace("_", "-") for _, m, _ in all_eps}
    for _, _, prog in all_eps:
        made.update(prog.get("also_reports", []))
    exps = [{k: x.get(k) for k in ("id", "name", "status", "change_date", "next_review")}
            for x in load_json(root, "youtube/experiments.json", "experiments")]
    todo = [{k: t.get(k) for k in ("text", "owner", "due", "status", "done_on", "kind", "url")}
            for t in load_json(root, "youtube/todo.json", "todo")]
    try:   # Short 的相關影片：到期還開著的，去公開頁面看有沒有設好，設好了就當完成（todo.json 本身不改；tools/short_related.py --write 才改）
        import short_related as SR
        ups = json.loads((root / "youtube" / "uploads.json").read_text(encoding="utf-8"))
        raw = load_json(root, "youtube/todo.json", "todo")
        for t, (item, st) in ((t, x) for x in SR.check(raw, ups, now.strftime("%Y-%m-%d")) for t in todo if t["text"] == x[0]["text"]):
            if st == "done":
                t.update(status="done", done_on=now.strftime("%Y-%m-%d"), done_by="auto")
            elif st.startswith("wrong:"):
                t["note"] = "相關影片目前連到 " + st[6:]
    except Exception as e:
        print(f"  short_related: skipped ({e})", file=sys.stderr)
    return {"generated": now_iso(), "source": source, "episodes": episodes(root, now), "next": next_batch(root, made),
            "tentative": tentative(root, now.year), "video": video_line(root, now.year),
            "remake": remake_pool(root), "experiments": exps, "todo": todo, "prs": open_prs() if with_prs else None}


def main_snapshot(tmp):
    """origin/main 上儀表板要的檔案 → tmp，回傳 (路徑, 'main@<sha>')。"""
    subprocess.run(["git", "-C", str(ROOT), "fetch", "-q", "origin", "main"], check=True)
    sha = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "origin/main"],
                         check=True, capture_output=True, text=True).stdout.strip()
    tar = subprocess.run(["git", "-C", str(ROOT), "archive", "origin/main", "--", *PATHS], check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", tmp], input=tar, check=True)
    return Path(tmp), f"main@{sha}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=OUT, help=f"寫到哪裡（預設 {OUT}）")
    ap.add_argument("--print", action="store_true", help="只印出，不寫檔")
    ap.add_argument("--worktree", action="store_true", help="讀目前的工作目錄，不讀 origin/main")
    ap.add_argument("--no-prs", action="store_true", help="不抓 GitHub 的 PR 清單")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        if a.worktree:
            branch = subprocess.run(["git", "-C", str(ROOT), "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
            sha = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
            root, source = ROOT, f"{branch or 'HEAD'}@{sha}"
        else:
            root, source = main_snapshot(tmp)
        data = repo_section(root, source, with_prs=not a.no_prs)
    text = json.dumps(data, ensure_ascii=False, indent=1)
    if a.print:
        print(text)
        return
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = out.with_suffix(".tmp")
    tmp_out.write_text(text, encoding="utf-8")
    os.replace(tmp_out, out)   # 先寫暫存再換名，儀表板不會讀到寫一半的檔
    print(f"寫好 {out}（{source}，{len(data['episodes'])} 集、推薦 {len(data['next'])} 份、PR {len(data['prs'] or [])} 個）")


if __name__ == "__main__":
    main()
