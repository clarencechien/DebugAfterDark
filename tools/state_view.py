#!/usr/bin/env python3
"""把 state.json 算成 dashboard 讀的 view.json，順便做一致性檢查（只報告，不改狀態）。

  python3 tools/state_view.py --state state.json --out view.json [--repo-json repo.json]

view.json：
  items      整份狀態（dashboard 畫各條線用）
  waiting    在等 Clarence 的事，照期限排；每筆有 what／where／say／link，他看了就知道去哪裡說什麼
  others     在等 thread 或工具的事
  stuck      在同一階停太久的
  drift      狀態檔跟真實世界對不上的地方（YouTube、main 上的檔案、舊推測）
  checks     這次哪些檢查有跑、哪些因為沒有憑證跳過

YouTube 檢查要 YT_CLIENT_ID／YT_CLIENT_SECRET／YT_REFRESH_TOKEN（Action 有）；沒有就跳過並寫在 checks。
只用標準函式庫，不呼叫 LLM。由 .github/workflows/factory-state.yml 在 state 分支每次寫入、合併到 main、每天一次時跑。
"""
import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import state as S  # noqa: E402

TPE = S.TPE
# 每一階預期最久停多久（小時）；超過就列進 stuck
STUCK_H = {"等合併": 24, "研究中": 48, "做畫面": 48, "已渲染": 48, "錄製": 48}


def parse_t(s):
    if not s:
        return None
    try:
        t = dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=TPE)


def youtube_status(ids):
    """{id: {privacy, publishAt}}；拿不到憑證回 None。"""
    if not all(os.environ.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")):
        return None
    from yt_upload import API, access_token, request
    tok, out = access_token(), {}
    ids = sorted(ids)
    for i in range(0, len(ids), 50):
        _, _, b = request(tok, "GET", f"{API}/videos", params=dict(part="status", id=",".join(ids[i:i + 50])))
        for v in json.loads(b).get("items", []):
            st = v.get("status", {})
            out[v["id"]] = {"privacy": st.get("privacyStatus"), "publishAt": st.get("publishAt")}
    return out


def build(state, root, now, repo_json=None, yt=None):
    items = state.get("items") or {}
    view = {"generated": now.isoformat(timespec="seconds"), "items": items, "waiting": [], "others": [], "stuck": [], "drift": [], "checks": {}}

    for e in S.check_all(state):
        view["drift"].append({"id": e.split(":")[0], "what": "格式不對", "detail": e})

    for i, it in items.items():
        w = it.get("waitingOn")
        if w:
            row = {"id": i, "title": it.get("title", ""), "stage": it.get("stage"), **w}
            (view["waiting"] if w.get("who") == "clarence" else view["others"]).append(row)
        up = parse_t(it.get("updatedAt"))
        lim = STUCK_H.get(it.get("stage"))
        if lim and up and now - up > dt.timedelta(hours=lim):
            view["stuck"].append({"id": i, "title": it.get("title", ""), "stage": it["stage"], "since": it["updatedAt"],
                                  "hours": int((now - up).total_seconds() // 3600), "thread": it.get("thread")})
        pub = parse_t(it.get("publishAt"))
        if it.get("stage") == "已排程" and pub and now - pub > dt.timedelta(hours=2):
            view["drift"].append({"id": i, "what": "過了上架時間還是「已排程」", "detail": f"publishAt {it['publishAt']}，該寫成已上線（或查為什麼沒上）"})
        d = (it.get("files") or {}).get("dir")
        if d and d.startswith("episodes/") and it.get("kind") == "episode" and not (root / d).exists():
            view["drift"].append({"id": i, "what": "main 上找不到檔案", "detail": d})
    view["checks"]["files"] = "main 上的集數資料夾"

    # YouTube：id 存不存在、公開狀態、排程時間
    ids = {(it.get("youtube") or {}).get("id"): i for i, it in items.items() if (it.get("youtube") or {}).get("id")}
    if yt is None:
        try:
            yt = youtube_status(ids)
        except Exception as e:   # 網路、憑證過期：不讓整支失敗
            view["checks"]["youtube"] = f"跳過（{e}）"
            yt = None
    if yt is None:
        view["checks"].setdefault("youtube", "跳過（沒有 YouTube 憑證）")
    else:
        view["checks"]["youtube"] = f"查了 {len(ids)} 支"
        for vid, i in ids.items():
            it, y = items[i], yt.get(vid)
            if y is None:
                view["drift"].append({"id": i, "what": "YouTube 上找不到這支", "detail": vid})
                continue
            st = it.get("stage")
            if st == "已上線" and y["privacy"] != "public":
                view["drift"].append({"id": i, "what": "狀態說已上線，YouTube 不是公開", "detail": f"{vid} 是 {y['privacy']}"})
            if st == "已排程" and y["privacy"] == "public":
                view["drift"].append({"id": i, "what": "YouTube 已公開，狀態還是已排程", "detail": vid})
            if st == "已排程" and it.get("publishAt") and y.get("publishAt"):
                a, b = parse_t(it["publishAt"]), parse_t(y["publishAt"].replace("Z", "+00:00"))
                if a and b and abs((a - b).total_seconds()) > 60:
                    view["drift"].append({"id": i, "what": "上架時間不一樣", "detail": f"狀態 {it['publishAt']}，YouTube {b.astimezone(TPE).isoformat(timespec='minutes')}"})

    # 舊推測並排比對（遷移期間，一週後拿掉）
    if repo_json:
        for r in ((repo_json.get("video") or {}).get("order") or []):
            it = items.get(f"ep{r['n']:02d}-video")
            if not it:
                view["drift"].append({"id": f"ep{r['n']:02d}-video", "what": "舊推測有、狀態檔沒有", "detail": r.get("title") or ""})
                continue
            if r.get("videoId") and r["videoId"] != (it.get("youtube") or {}).get("id"):
                view["drift"].append({"id": f"ep{r['n']:02d}-video", "what": "影片 id 跟舊推測不同", "detail": f"狀態 {(it.get('youtube') or {}).get('id')}，舊推測 {r['videoId']}", "shadow": True})
            if r.get("opening") and (it.get("opening") or {}).get("actual") and r["opening"] != it["opening"]["actual"]:
                view["drift"].append({"id": f"ep{r['n']:02d}-video", "what": "實際開場跟舊推測不同", "detail": f"狀態 {it['opening']['actual']}，舊推測 {r['opening']}", "shadow": True})
        view["checks"]["shadow"] = "跟舊推測比對（影片版線）"

    view["waiting"].sort(key=lambda r: (r.get("due") or "9999", r["id"]))
    view["stuck"].sort(key=lambda r: -r["hours"])
    return view


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--state", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repo-json")
    ap.add_argument("--commit", help="state 分支的 commit（顯示用）")
    a = ap.parse_args()
    state = json.loads(Path(a.state).read_text(encoding="utf-8"))
    repo = json.loads(Path(a.repo_json).read_text(encoding="utf-8")) if a.repo_json and Path(a.repo_json).exists() else None
    view = build(state, ROOT, dt.datetime.now(TPE), repo)
    if a.commit:
        view["stateCommit"] = a.commit
    Path(a.out).write_text(json.dumps(view, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"view：{len(view['items'])} 筆、等你 {len(view['waiting'])}、卡住 {len(view['stuck'])}、對不上 {len(view['drift'])}；{view['checks']}")


if __name__ == "__main__":
    main()
