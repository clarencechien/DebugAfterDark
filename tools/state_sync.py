#!/usr/bin/env python3
"""YouTube 那一側的狀態轉換，由工具自己推，不靠 thread 記得寫（docs/state.md 第 3 步）。

  python3 tools/state_sync.py             # 查 YouTube，該推的一次寫進 state（一個 commit）
  python3 tools/state_sync.py --dry-run   # 只印會改什麼

規則（全部是查到的事實才寫，查不到就不動）：
  1. 影片版、Short 在「已上傳／已排程」，YouTube 已公開 → 已上線
  2. Short 已上線、它的影片版也已上線、相關影片還沒設、沒有 waitingOn → 掛一條等 Clarence：在 Studio 設相關影片
  3. Short 在等相關影片，公開頁面看到已連去影片版 → 已設相關影片，清掉 waitingOn（同時把 youtube/todo.json 那條標 done，
     由 short_related.py --write 做；這裡只改狀態）

yt-autofix（每小時 :17，cron-worker 觸發）跑完會呼叫這支，所以上架時間一過一小時內狀態就會變，不用輪詢 LLM。
只用標準函式庫。
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import state as S  # noqa: E402

STUDIO = "https://studio.youtube.com/video/{}/edit"
BY = "state_sync.py"


def statuses(ids):
    from yt_upload import API, access_token, request
    tok, out, ids = access_token(), {}, sorted(ids)
    for i in range(0, len(ids), 50):
        _, _, b = request(tok, "GET", f"{API}/videos", params=dict(part="status", id=",".join(ids[i:i + 50])))
        for v in json.loads(b).get("items", []):
            out[v["id"]] = v["status"].get("privacyStatus")
    return out


def plan(state, yt, related_of):
    """回傳 [(id, kwargs for S.apply)]。yt：{video id: privacy}；related_of(short_id) → set 或 None。"""
    items = state.get("items") or {}
    out = []
    for i, it in sorted(items.items()):
        vid = (it.get("youtube") or {}).get("id")
        if it.get("kind") in ("video", "short") and it.get("stage") in ("已上傳", "已排程") and vid and yt.get(vid) == "public":
            out.append((i, dict(stage="已上線", sets=[("youtube.privacy", "public")], why="YouTube 上已公開")))
    live = {i for i, _ in out} | {i for i, it in items.items() if it.get("stage") in ("已上線", "已設相關影片")}
    for i, it in sorted(items.items()):
        if it.get("kind") != "short" or i not in live or it.get("stage") == "已設相關影片":
            continue
        parent = items.get(f"{it.get('parent')}-video") or {}
        pvid = (parent.get("youtube") or {}).get("id")
        if not pvid or f"{it.get('parent')}-video" not in live:
            continue
        sid = (it.get("youtube") or {}).get("id")
        rel = related_of(sid) if sid else None
        if rel is not None and pvid in rel:
            out.append((i, dict(stage="已設相關影片", clear_wait=True, why=f"公開頁面看到相關影片已連 {pvid}")))
        elif not it.get("waitingOn"):
            ep = (it.get("parent") or "").upper()
            out.append((i, dict(wait={"who": "clarence", "what": f"在 YouTube Studio 把 {ep} Short 的相關影片設成 {ep} 影片版（{pvid}）",
                                      "where": "YouTube Studio", "say": "設好會自動清掉，不用回報", "link": STUDIO.format(sid)},
                                why="影片版已公開，可以設 Short 的相關影片了")))
    merged = {}   # 同一項的幾個改變併成一次寫入
    for i, kw in out:
        if i in merged:
            m = merged[i]
            m["sets"] = m.get("sets", []) + kw.get("sets", [])
            m["why"] = m["why"] + "；" + kw["why"]
            m.update({k: v for k, v in kw.items() if k not in ("sets", "why")})
        else:
            merged[i] = dict(kw)
    return list(merged.items())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--file", help="讀寫本機 state 檔（測試用）")
    a = ap.parse_args()
    import short_related as SR
    state = S.load(a.file)
    ids = {(it.get("youtube") or {}).get("id") for it in (state.get("items") or {}).values()} - {None}
    yt = statuses(ids)
    changes = plan(state, yt, SR.related_of)
    for i, kw in changes:
        print(f"{i}: {kw.get('stage') or '掛待辦'}（{kw['why']}）")
    if not changes or a.dry_run:
        print(f"{len(changes)} 項要改" + ("（dry run，沒寫）" if a.dry_run and changes else ""))
        return 0

    def mutate(st):
        done = []
        for i, kw in plan(st, yt, SR.related_of):   # 重讀後再算一次，別人剛寫的不會被蓋掉
            try:
                S.apply(st, i, by=BY, **kw)
                done.append(i)
            except S.StateError as e:
                print(f"略過 {i}：{e}", file=sys.stderr)
        return done

    done = S.transact(mutate, lambda d: f"state_sync: {len(d)} 項（{'、'.join(d)}）", a.file)
    print(f"寫好 {len(done)} 項")
    return 0


if __name__ == "__main__":
    sys.exit(main())
