#!/usr/bin/env python3
"""一次性：用現在 factory_status.py 的推測，產生第一份 state.json（podcast 集數、影片版、Short）。

  python3 tools/state_bootstrap.py --out /tmp/state.json      # 只寫本機，給人抽查
  python3 tools/state_bootstrap.py --push                     # 寫進 state 分支（分支已存在且有內容時拒絕，免得蓋掉）

之後就不再推測：各工具與 thread 用 tools/state.py set 寫轉換。研究題（Qnn）在遷移第 5 步才進來。
只用標準函式庫，讀目前的工作目錄（請在最新的 main 上跑）。
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import factory_status as FS  # noqa: E402
import progress  # noqa: E402
import state as S  # noqa: E402

TPE = S.TPE
STUDIO = "https://studio.youtube.com/video/{}/edit"


def episode_stage(m, now):
    st = FS.stage(m, now)
    return {"製作中": "錄製", "等試聽": "等試聽", "已排程": "已排程", "已上線": "已上線", "成效": "已上線"}[st]


def build(root, now):
    items = {}
    by = "state_bootstrap.py"
    stamp = now.isoformat(timespec="seconds")
    for name, m, prog in progress.load(root):
        n = m.get("number")
        if n is None:
            continue
        pub = progress._published(m)
        title = re.sub(rf"^EP{n:02d}\s+|｜EP{n:02d}$", "", m.get("title", ""))
        it = {"kind": "episode", "title": title, "stage": episode_stage(m, now),
              "files": {"dir": f"episodes/{name}"}, "updatedAt": stamp, "updatedBy": by}
        if pub:
            it["publishAt"] = pub.isoformat(timespec="minutes")
        if m.get("report_slug"):
            it["report"] = m["report_slug"].replace("_", "-")
        items[f"ep{n:02d}"] = it

    uploads = json.loads((root / "youtube" / "uploads.json").read_text(encoding="utf-8"))
    todo = FS.load_json(root, "youtube/todo.json", "todo")
    related = {}
    for t in todo:
        if t.get("kind") == "short-related":
            mm = re.search(r"EP(\d+)", t.get("text", ""))
            if mm:
                related[int(mm.group(1))] = t
    line = FS.video_line(root, now.year) or {"order": []}
    for r in line["order"]:
        n, key = r["n"], f"ep{r['n']:02d}"
        date = r.get("date")
        vpub = dt.datetime.fromisoformat(f"{date}T12:00:00+08:00") if date else None
        vid = (uploads.get(key) or {}).get("video") or r.get("videoId")
        if vid and vpub and vpub <= now:
            st = "已上線"
        elif vid and vpub:
            st = "已排程"
        elif vid:
            st = "已上傳"
        elif r["rendered"]:
            st = "已渲染"
        elif r["visuals"]:
            st = "做畫面"
        else:
            st = "排隊"
        it = {"kind": "video", "parent": key, "title": items.get(key, {}).get("title") or r.get("title") or "", "stage": st,
              "line": r["kind"], "opening": {"planned": r["opening_plan"], "actual": r["opening"] if r["opening"] != r["opening_plan"] or r["rendered"] or vid else None},
              "updatedAt": stamp, "updatedBy": by}
        if it["opening"]["actual"] is None:
            it["opening"].pop("actual")
        if vpub:
            it["publishAt"] = vpub.isoformat(timespec="minutes")
        if vid:
            it["youtube"] = {"id": vid}
        if r.get("slug"):
            it["files"] = {"dir": f"episodes/{r['slug']}/video"}
        items[f"{key}-video"] = it

        sid = (uploads.get(key) or {}).get("short")
        t = related.get(n)
        if not (sid or r["short"] or t):
            continue
        if not sid and t:
            mm = re.search(r"/video/([\w-]{11})/", t.get("url", ""))
            sid = mm.group(1) if mm else None
        spub = dt.datetime.fromisoformat(f"{date}T20:00:00+08:00") if date else None
        if t and t.get("status") == "done":
            sst = "已設相關影片"
        elif sid and spub and spub <= now:
            sst = "已上線"
        elif sid and spub:
            sst = "已排程"
        elif sid:
            sst = "已上傳"
        else:
            sst = "製作中"
        s = {"kind": "short", "parent": key, "title": it["title"], "stage": sst, "updatedAt": stamp, "updatedBy": by}
        if spub:
            s["publishAt"] = spub.isoformat(timespec="minutes")
        if sid:
            s["youtube"] = {"id": sid}
        if sst == "已上線" and vid and t and t.get("status") != "done":
            s["waitingOn"] = {"who": "clarence", "what": f"在 YouTube Studio 把這支 Short 的相關影片設成 EP{n:02d} 影片版（{vid}）",
                              "where": "YouTube Studio", "say": "設好會自動清掉，不用回報", "link": STUDIO.format(sid),
                              "due": t.get("due")}
        items[f"{key}-short"] = s
    return {"schema": 1, "_說明": "工廠狀態正本。只用 tools/state.py 寫；格式見 docs/state.md。", "generatedFrom": "state_bootstrap.py", "items": items}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    ap.add_argument("--push", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(TPE)
    state = build(ROOT, now)
    errs = S.check_all(state)
    if errs:
        print("\n".join(errs), file=sys.stderr)
        return 1
    text = S.dumps(state)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"寫好 {a.out}：{len(state['items'])} 筆")
    if a.push:
        cur, sha = S.remote_read()
        if cur.get("items"):
            print("state 分支已經有內容，不蓋掉（bootstrap 只跑一次）", file=sys.stderr)
            return 1
        S.remote_write(text, sha, f"bootstrap: {len(state['items'])} 筆，從 factory_status 的推測產生")
        print(f"推到 {S.REPO}@{S.BRANCH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
