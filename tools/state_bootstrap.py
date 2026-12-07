#!/usr/bin/env python3
"""一次性：用現在 factory_status.py 的推測，產生第一份 state.json（podcast 集數、影片版、Short）。

  python3 tools/state_bootstrap.py --out /tmp/state.json      # 只寫本機，給人抽查
  python3 tools/state_bootstrap.py --push                     # 寫進 state 分支（分支已存在且有內容時拒絕，免得蓋掉）

之後就不再推測：各工具與 thread 用 tools/state.py set 寫轉換。

研究題（遷移第 5 步）：
  python3 tools/state_bootstrap.py --research /mnt/project-files/research/questions.md --merge   # 只補 state 裡還沒有的 Qnn，不動已有的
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


RESEARCH_THREAD = "https://claude.ai/code/project/chan_01Mad2JYPwQvk2b5JKLStpt3?thread=cmsg_01Mad2JYPwQvk2b5JKLStpt37E4TyZzv4XvpBARwpZMRUF"
STATUS = ("候選", "排隊", "研究中", "等你看", "已上線", "不收")


def version_key(path):
    """Q79-report-v1.1.html → (1, 1)；沒寫版號當 v1（Q02-report-v03 → (3,)）。"""
    m = re.search(r"[-.]v(\d+(?:\.\d+)*)\.html$", path)
    return tuple(int(x) for x in m.group(1).split(".")) if m else (1,)


def research_items(md_path, now):
    """questions.md 的題目表（表頭「編號 | 問題 … | 狀態」，到「## 對帳簿」為止）→ {Qnn: item}。同一題只取第一次出現。"""
    md = Path(md_path).read_text(encoding="utf-8").split("\n## 對帳簿")[0]
    stamp, items, head, section = now.isoformat(timespec="seconds"), {}, None, ""
    for line in md.splitlines():
        if line.startswith("## "):
            section, head = line[3:].strip(), None
            continue
        if not line.startswith("|"):
            head = None
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if cells and cells[0] == "編號":
            head = cells
            continue
        if not head or not re.fullmatch(r"[QRC]\d+", cells[0] or "") or cells[0] in items or "狀態" not in head:
            continue
        col = dict(zip(head, cells))
        raw = col.get("狀態", "")
        stage = next((w for w in STATUS if raw.startswith(w)), None)
        if not stage:
            continue
        q = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", col.get("問題", "")).strip()
        it = {"kind": "report", "title": q[:120], "stage": stage, "series": section, "updatedAt": stamp, "updatedBy": "state_bootstrap.py --research"}
        u = re.search(r"\((https://imitator\.ai-apps\.work/r/[^)\s]+)\)", raw)
        if u:
            it["url"] = u.group(1)
        pr = re.search(r"優先\s*(\d+)", raw)
        if stage == "排隊" and pr:
            it["priority"] = int(pr.group(1))
        root = Path(md_path).parent
        gd = root / "gpt-drafts" / f"{cells[0]}-draft.md"
        if re.search(r"GPT\s*初稿", raw) or gd.exists() or list(root.glob(f"gpt-outbox/*/{cells[0].lower()}-*.md")):
            it["route"] = "gpt"
            if gd.exists():
                it.setdefault("files", {})["draft"] = f"research/gpt-drafts/{cells[0]}-draft.md"
            t = re.search(r"信任\s*([ABC])", raw)
            if t:
                it["trust"] = t.group(1)
        # 版本看 runs/ 裡實際有的檔，不看狀態欄的連結（v1.1 常常只有檔案、沒寫進連結）
        reps = [str(p.relative_to(Path(md_path).parent)) for p in Path(md_path).parent.glob(f"runs/*/*/{cells[0]}-report*.html")
                if ".raw." not in p.name and ".prefix." not in p.name]
        reps = [x for x in reps if re.fullmatch(rf"{cells[0]}-report(?:[-.]v[\d.]+)?\.html", Path(x).name)]
        if reps:
            best = max(reps, key=lambda x: (version_key(x), x))
            it.setdefault("files", {})["report"] = "research/" + best
            it["version"] = "v" + ".".join(map(str, version_key(best)))
        if stage in ("等你看", "候選"):
            n = cells[0]
            it["waitingOn"] = {"who": "clarence", "group": "研究等你看" if stage == "等你看" else "候選題",
                               "what": f"看 {n} 報告" + (f" {it['version']}" if it.get("version") else "") if stage == "等你看" else f"決定 {n} 收不收",
                               "where": "自動研究 thread", "say": f"{n} 可以上（或說要改哪裡）" if stage == "等你看" else f"{n} 可以／{n} 不收",
                               "link": RESEARCH_THREAD}
        if stage == "已上線" and not it.get("url"):
            continue   # 沒有網址的「已上線」格式不完整，交給 auto-research thread 補
        items[cells[0]] = it
    return items


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out")
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--research", help="questions.md 的路徑：產生研究題（Qnn）")
    ap.add_argument("--merge", action="store_true", help="跟 --research：只補 state 分支裡還沒有的題目")
    ap.add_argument("--fill", help="跟 --research --merge：已經有的題目也補這些欄位（逗號分隔，例如 route,trust,files.draft），只補沒有的")
    a = ap.parse_args()
    now = dt.datetime.now(TPE)
    if a.research:
        new = research_items(a.research, now)
        if not a.merge:
            print(json.dumps(new, ensure_ascii=False, indent=1)[:3000])
            print(f"{len(new)} 題（只印出；加 --merge 寫進 state 分支）")
            return 0

        def mutate(st):
            items = st.setdefault("items", {})
            added = [k for k in new if k not in items]
            for k in added:
                items[k] = new[k]
            for k in new:
                if k in added:
                    continue
                for f in (a.fill or "").split(","):
                    v = S.dig(new[k], f) if f else None
                    if v is not None and S.dig(items[k], f) is None:
                        *pre, last = f.split(".")
                        d = items[k]
                        for x in pre:
                            d = d.setdefault(x, {})
                        d[last] = v
                        if k not in added:
                            added.append(k)
            errs = S.check_all({"items": {k: items[k] for k in added}})
            if errs:
                raise S.StateError("；".join(errs[:5]))
            return added
        added = S.transact(mutate, lambda ad: f"bootstrap research: 補 {len(ad)} 題（questions.md 狀態欄{'；補欄位 ' + a.fill if a.fill else ''}）")
        print(f"補進 {len(added)} 題")
        return 0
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
