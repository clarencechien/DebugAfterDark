#!/usr/bin/env python3
"""工廠的狀態正本：每集、每支影片版、每支 Short、每份研究報告各一筆，全部在 `state` 分支的 state.json。

dashboard 只讀這份，不再從十幾個檔案自己推。誰做完事就由誰（工具優先，thread 其次）用這支寫進去：

  python3 tools/state.py get ep72-video
  python3 tools/state.py list --kind video --stage 已排程
  python3 tools/state.py set ep72-video --stage 已上傳 --set youtube.id=oIs_u8lSWDw --why "節奏 B 重傳"
  python3 tools/state.py set ep45-short --wait clarence \
      --what "在 YouTube Studio 設 Short 的相關影片" --where "YouTube Studio" \
      --say "設好會自動清掉，不用回報" --link https://studio.youtube.com/video/-dfFShcVfs0/edit
  python3 tools/state.py set ep45-short --stage 已設相關影片 --clear-wait --why "公開頁面看到已設好"

每次 set 是 `state` 分支上的一個 commit（訊息寫「誰、從哪一階到哪一階、為什麼」），所以 git log 就是歷史。
同時有兩個人寫時，後到的會被 GitHub 擋下（sha 不符），這裡自動重讀再套一次，不會互相蓋掉。
寫入後若在 GitHub Action 裡（內建 token 寫的 commit 不會觸發別的 workflow），會再 dispatch state-push.yml。

換版、重傳時直接改正本：youtube.id、version、url 有舊值又被改掉，舊值自動記進 replaced，不會兩處各記一半。
不合理的寫入直接失敗（例如「已上傳」卻沒有 youtube.id），不會留下半套。

傳輸預設走 git（只抓 state 分支到暫存目錄，commit + push）；STATE_TRANSPORT=api 改走 gh api。--file 改讀寫本機檔案（測試、bootstrap 用）。
只用 Python 標準函式庫，不呼叫 LLM。格式與階段見 docs/state.md。
"""
import argparse
import base64
import copy
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = os.environ.get("STATE_REPO", "clarencechien/debugafterdark")
BRANCH = "state"
PATH = "state.json"
TPE = dt.timezone(dt.timedelta(hours=8))

# 每種項目的階段，照順序往前走（docs/state.md）。研究題沿用 questions.md 的字。
STAGES = {
    "episode": ["寫稿", "錄製", "等試聽", "等合併", "已排程", "已上線", "擱置"],
    "video": ["排隊", "做畫面", "已渲染", "已上傳", "已排程", "已上線", "擱置"],
    "short": ["製作中", "已上傳", "已排程", "已上線", "已設相關影片", "擱置"],
    "report": ["候選", "排隊", "研究中", "等你看", "已上線", "不收"],
    "article": ["寫稿", "草稿已上傳", "已排程", "已上線", "擱置"],
}
# 到了這一階（含之後，擱置除外）一定要有的欄位
REQUIRED = {
    "episode": {"已排程": ["publishAt"], "已上線": ["publishAt"]},
    "video": {"已上傳": ["youtube.id"], "已排程": ["youtube.id", "publishAt"], "已上線": ["youtube.id"]},
    "short": {"已上傳": ["youtube.id"], "已排程": ["youtube.id"], "已上線": ["youtube.id"], "已設相關影片": ["youtube.id"]},
    "report": {"已上線": ["url"]},
    "article": {"草稿已上傳": ["url"], "已排程": ["url", "publishAt"], "已上線": ["url"]},
}
# 這些欄位被換掉時，舊值記進 replaced
TRACKED = ("youtube.id", "version", "url", "files.mp4", "files.mp3", "files.report")
WAIT_KEYS = ("who", "what", "where", "say", "link", "due", "group")


class StateError(Exception):
    pass


def now_iso():
    return dt.datetime.now(TPE).isoformat(timespec="seconds")


def kind_of(item_id):
    if item_id.endswith("-video"):
        return "video"
    if item_id.endswith("-short"):
        return "short"
    if item_id[:1] in "QRC" and item_id[1:].isdigit():
        return "report"
    if item_id.startswith("ep") and item_id[2:].isdigit():
        return "episode"
    if item_id.startswith("nl") and item_id[2:].isdigit():
        return "article"
    raise StateError(f"看不出 {item_id} 是哪一種項目：用 epNN、epNN-video、epNN-short、Qnn、nlNN")


def dig(d, path):
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def put(d, path, value):
    ks = path.split(".")
    for k in ks[:-1]:
        d = d.setdefault(k, {})
    if value is None:
        d.pop(ks[-1], None)
    else:
        d[ks[-1]] = value


def parse_value(s):
    """`key=value` 的 value：null 刪掉欄位；看起來像 JSON（數字、true、[..]、{..}）就照 JSON；其他是字串。"""
    if s == "null":
        return None
    if s[:1] in "[{" or s in ("true", "false") or s.lstrip("-").replace(".", "", 1).isdigit():
        try:
            return json.loads(s)
        except ValueError:
            pass
    return s


def validate(item_id, it):
    k = it.get("kind")
    if k not in STAGES:
        raise StateError(f"{item_id}: kind 要是 {'/'.join(STAGES)}，現在是 {k!r}")
    st = it.get("stage")
    if st not in STAGES[k]:
        raise StateError(f"{item_id}: {k} 的階段只有 {' → '.join(STAGES[k])}，沒有 {st!r}")
    order = STAGES[k]
    for need_stage, fields in REQUIRED[k].items():
        if st in ("擱置", "不收") or order.index(st) < order.index(need_stage):
            continue
        missing = [f for f in fields if dig(it, f) in (None, "")]
        if missing:
            raise StateError(f"{item_id}: 到「{st}」一定要有 {', '.join(missing)}")
    if k == "report":
        # 初稿誰寫（route）和 GPT 稿的信任等級（trust，Clarence 11/30：A 達標／B Fable 多補一輪／C 要先補查）
        if it.get("route") not in (None, "gpt", "opus"):
            raise StateError(f"{item_id}: route 只能是 gpt 或 opus，現在是 {it.get('route')!r}")
        if it.get("trust") not in (None, "A", "B", "C"):
            raise StateError(f"{item_id}: trust 只能是 A、B、C，現在是 {it.get('trust')!r}")
    w = it.get("waitingOn")
    if w is not None:
        if not isinstance(w, dict) or not w.get("who") or not w.get("what"):
            raise StateError(f"{item_id}: waitingOn 至少要有 who 和 what")
        if w["who"] == "clarence" and not (w.get("where") and w.get("say")):
            raise StateError(f"{item_id}: 等 Clarence 的事要寫 where（去哪裡）和 say（可以怎麼說），他看了才知道對誰下指令")


def apply(state, item_id, stage=None, sets=(), wait=None, clear_wait=False, why="", by="", title=None, parent=None, thread=None, today=None,
          forward_only=False):
    """把一次寫入套到 state（就地修改），回傳 (舊階段, 新階段)。驗不過丟 StateError，state 不動。
    forward_only：已經走過 stage 的就不往回退（例如已上傳之後又錄一次測試版），其他欄位照寫。"""
    if not why:
        raise StateError("每次寫入都要 --why（寫進 commit，之後查歷史用）")
    items = state.setdefault("items", {})
    old = items.get(item_id)
    it = copy.deepcopy(old) if old else {"kind": kind_of(item_id)}
    before = it.get("stage")
    if title is not None:
        it["title"] = title
    if parent is not None:
        it["parent"] = parent
    if thread is not None:
        it["thread"] = thread
    if stage is not None:
        order = STAGES[it["kind"]]
        cur = it.get("stage")
        if not (forward_only and cur in order and stage in order and order.index(cur) >= order.index(stage)):
            it["stage"] = stage
    for path, value in sets:
        prev = dig(it, path)
        if path in TRACKED and prev not in (None, "") and prev != value:
            it.setdefault("replaced", []).append({"field": path, "old": prev, "at": today or now_iso()[:10], "why": why})
        put(it, path, value)
    if clear_wait:
        it.pop("waitingOn", None)
    if wait:
        it["waitingOn"] = {k: v for k, v in wait.items() if v}
    if not it.get("stage"):
        raise StateError(f"{item_id} 是新的項目，要給 --stage")
    it["updatedAt"] = now_iso()
    it["updatedBy"] = by or "unknown"
    validate(item_id, it)
    items[item_id] = it
    return before, it["stage"]


def check_all(state):
    """整份驗一次，回傳錯誤訊息清單。"""
    errs = []
    for i, it in sorted((state.get("items") or {}).items()):
        try:
            validate(i, it)
        except StateError as e:
            errs.append(str(e))
    return errs


# ── 傳輸 ────────────────────────────────────────────────────────────────────
# 預設 git：在一個快取目錄裡只抓 state 分支，改完 commit + push；push 被拒（別人先寫了）就 fetch 重來。
# 雲端 session 的 GitHub API 寫入會被 proxy 擋，git push 可以；GitHub Action 裡也有 git。
# STATE_TRANSPORT=api 改走 gh api（contents API），給沒有 git 的地方用。

def gh(args, stdin=None):
    r = subprocess.run(["gh", "api", *args], input=stdin, capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def git(cwd, *args, check=True):
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise StateError(f"git {' '.join(args[:2])} 失敗：{(r.stderr or r.stdout).strip()}")
    return r


def remote_url():
    if os.environ.get("STATE_REMOTE"):
        return os.environ["STATE_REMOTE"]
    here = Path(__file__).resolve().parent.parent
    r = subprocess.run(["git", "-C", str(here), "remote", "get-url", "origin"], capture_output=True, text=True)
    url = r.stdout.strip()
    return url if r.returncode == 0 and REPO.split("/")[1].lower() in url.lower() else f"https://github.com/{REPO}.git"


def workdir():
    d = Path(os.environ.get("STATE_CACHE") or Path(tempfile.gettempdir()) / "factory-state")
    if not (d / ".git").exists():
        d.mkdir(parents=True, exist_ok=True)
        git(d, "init", "-q")
        git(d, "remote", "add", "origin", remote_url())
    else:
        git(d, "remote", "set-url", "origin", remote_url())
    git(d, "config", "user.name", os.environ.get("STATE_GIT_NAME", "factory-state"))
    git(d, "config", "user.email", os.environ.get("STATE_GIT_EMAIL", "factory-state@users.noreply.github.com"))
    return d


def git_read():
    """回傳 (state, 目前 commit 或 None)。"""
    d = workdir()
    r = git(d, "fetch", "-q", "--depth=1", "origin", f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}", check=False)
    if r.returncode != 0:
        if "couldn't find remote ref" in r.stderr:
            return {"schema": 1, "items": {}}, None
        raise StateError(f"抓不到 {BRANCH} 分支：{r.stderr.strip()}")
    head = git(d, "rev-parse", f"origin/{BRANCH}").stdout.strip()
    text = git(d, "show", f"origin/{BRANCH}:{PATH}").stdout
    return json.loads(text), head


def git_write(text, head, message):
    d = workdir()
    if head:
        git(d, "checkout", "-q", "-B", BRANCH, head)
    else:
        git(d, "checkout", "-q", "--orphan", BRANCH)
        git(d, "rm", "-rq", "--cached", ".", check=False)
    (d / PATH).write_text(text, encoding="utf-8")
    git(d, "add", PATH)
    git(d, "commit", "-q", "--allow-empty", "-m", message)
    for n in range(4):
        r = git(d, "push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", check=False)
        if r.returncode == 0:
            return True
        if "rejected" in r.stderr or "non-fast-forward" in r.stderr or "fetch first" in r.stderr:
            return False
        time.sleep(2 ** n)   # 網路問題：退避重試
    raise StateError(f"push 不上去：{r.stderr.strip()}")


def api_read():
    """回傳 (state, sha)；分支或檔案還不存在回 (空 state, None)。"""
    code, out, err = gh([f"repos/{REPO}/contents/{PATH}?ref={BRANCH}"])
    if code != 0:
        if "404" in err or "Not Found" in err:
            return {"schema": 1, "items": {}}, None
        raise StateError(f"讀不到 {REPO}@{BRANCH}:{PATH}：{err.strip()}")
    meta = json.loads(out)
    if not meta.get("content") or meta.get("encoding") != "base64":   # 超過 1 MB 時不給內容，改抓 raw
        code, raw, err = gh([f"repos/{REPO}/contents/{PATH}?ref={BRANCH}", "-H", "Accept: application/vnd.github.raw"])
        if code != 0:
            raise StateError(err.strip())
        return json.loads(raw), meta["sha"]
    return json.loads(base64.b64decode(meta["content"])), meta["sha"]


def api_write(text, sha, message):
    if sha is None:
        raise StateError("state 分支還不存在；第一次請用 git 寫（tools/state_bootstrap.py --push）")
    body = {"message": message, "content": base64.b64encode(text.encode()).decode(), "sha": sha, "branch": BRANCH}
    code, out, err = gh(["-X", "PUT", f"repos/{REPO}/contents/{PATH}", "--input", "-"], json.dumps(body))
    if code == 0:
        return True
    if "409" in err or "does not match" in err:
        return False
    raise StateError(f"寫不進 {REPO}@{BRANCH}：{err.strip()}")


def use_api():
    return os.environ.get("STATE_TRANSPORT") == "api"


def remote_read():
    return api_read() if use_api() else git_read()


def remote_write(text, ref, message):
    """True 成功；False 是別人先寫了，呼叫端重讀再來。"""
    return api_write(text, ref, message) if use_api() else git_write(text, ref, message)


def dispatch_check():
    """在 GitHub Action 裡用內建 token 寫的 commit 不會觸發 push workflow，所以直接叫 state 分支的 state-push.yml 跑一次。"""
    if os.environ.get("GITHUB_ACTIONS") == "true" and not os.environ.get("STATE_NO_DISPATCH"):
        gh(["-X", "POST", f"repos/{REPO}/actions/workflows/state-push.yml/dispatches", "-f", "ref=state"])


def dumps(state):
    return json.dumps(state, ensure_ascii=False, indent=1, sort_keys=False) + "\n"


def transact(mutate, message, file=None, tries=6):
    """讀 → mutate(state) → 寫；sha 不符就重來。mutate 丟 StateError 時什麼都不寫。"""
    if file:
        p = Path(file)
        state = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"schema": 1, "items": {}}
        res = mutate(state)
        p.write_text(dumps(state), encoding="utf-8")
        return res
    for n in range(tries):
        state, sha = remote_read()
        before = dumps(state)
        res = mutate(state)
        if dumps(state) == before:   # 沒有任何改變：不留空 commit
            return res
        if remote_write(dumps(state), sha, message(res) if callable(message) else message):
            dispatch_check()
            return res
        time.sleep(1 + n)
    raise StateError("別人一直在寫，重試幾次都沒搶到；等一下再跑")


def try_set(item_id, why, by, **kw):
    """給工具用：寫狀態失敗不能讓本來的工作失敗（例如上傳已經成功了）。失敗只印警告，一致性檢查會抓到沒寫的。"""
    try:
        b, s2 = transact(lambda st: apply(st, item_id, why=why, by=by, **kw),
                         lambda r: f"{item_id}: {r[0] + ' → ' if r[0] and r[0] != r[1] else ''}{r[1]}（{why}）by {by}")
        print(f"state: {item_id} {b or '（新）'} → {s2}", file=sys.stderr)
        return True
    except Exception as e:   # noqa: BLE001
        print(f"state: 沒寫進 {item_id}（{e}）；之後補 `python3 tools/state.py set {item_id} …`", file=sys.stderr)
        return False


def load(file=None):
    if file:
        p = Path(file)
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"schema": 1, "items": {}}
    return remote_read()[0]


# ── CLI ─────────────────────────────────────────────────────────────────────

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", help="讀寫本機檔案，不走 GitHub（測試、bootstrap 用）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("get")
    g.add_argument("id")
    ls = sub.add_parser("list")
    ls.add_argument("--kind", choices=list(STAGES))
    ls.add_argument("--stage")
    ls.add_argument("--waiting", help="只列在等這個人（clarence）或這個 thread 的")
    s = sub.add_parser("set")
    s.add_argument("id")
    s.add_argument("--stage")
    s.add_argument("--set", action="append", default=[], metavar="PATH=VALUE", help="例：youtube.id=abc、opening.actual=A、publishAt=2026-12-11T12:00+08:00；值寫 null 刪掉")
    s.add_argument("--title")
    s.add_argument("--parent")
    s.add_argument("--thread", help="負責這一項的 thread（cmsg_…），dashboard 會連過去")
    s.add_argument("--wait", metavar="WHO", help="在等誰：clarence，或一個 thread／工具的名字")
    s.add_argument("--what", help="要做什麼")
    s.add_argument("--where", help="去哪裡（哪個 thread、Studio…）")
    s.add_argument("--say", help="可以怎麼說（給 Clarence 照抄的指令）")
    s.add_argument("--link")
    s.add_argument("--due", help="YYYY-MM-DD 或 ISO 時間")
    s.add_argument("--group", help="同一組的待辦在 dashboard 併成一條（例：研究等你看）")
    s.add_argument("--clear-wait", action="store_true")
    s.add_argument("--forward-only", action="store_true", help="已經在 --stage 之後的就不往回退")
    s.add_argument("--why", required=True)
    s.add_argument("--by", default=os.environ.get("STATE_BY") or Path(sys.argv[0]).name, help="誰寫的（工具名或 thread）")
    sub.add_parser("validate")
    a = ap.parse_args(argv)

    try:
        if a.cmd == "get":
            it = (load(a.file).get("items") or {}).get(a.id)
            if it is None:
                raise StateError(f"沒有 {a.id}")
            print(json.dumps(it, ensure_ascii=False, indent=1))
        elif a.cmd == "list":
            for i, it in sorted((load(a.file).get("items") or {}).items()):
                if a.kind and it.get("kind") != a.kind or a.stage and it.get("stage") != a.stage:
                    continue
                w = it.get("waitingOn") or {}
                if a.waiting and w.get("who") != a.waiting:
                    continue
                print(f"{i}\t{it.get('stage')}\t{it.get('title', '')}" + (f"\t等 {w['who']}：{w.get('what')}" if w else ""))
        elif a.cmd == "validate":
            errs = check_all(load(a.file))
            print("\n".join(errs) or "OK")
            return 1 if errs else 0
        elif a.cmd == "set":
            sets = []
            for kv in a.set:
                if "=" not in kv:
                    raise StateError(f"--set 要寫成 PATH=VALUE：{kv}")
                k, v = kv.split("=", 1)
                sets.append((k, parse_value(v)))
            wait = {"who": a.wait, "what": a.what, "where": a.where, "say": a.say, "link": a.link, "due": a.due, "group": a.group} if a.wait else None

            def mutate(state):
                return apply(state, a.id, stage=a.stage, sets=sets, wait=wait, clear_wait=a.clear_wait, why=a.why, by=a.by,
                             title=a.title, parent=a.parent, thread=a.thread, forward_only=a.forward_only)

            def message(res):
                b, s2 = res
                arrow = f"{b} → {s2}" if b and b != s2 else (s2 if not b else s2)
                return f"{a.id}: {arrow}（{a.why}）by {a.by}"

            b, s2 = transact(mutate, message, a.file)
            print(f"{a.id}: {b or '（新）'} → {s2}")
    except StateError as e:
        print(f"state: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
