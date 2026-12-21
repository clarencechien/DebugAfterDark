# 工廠狀態正本（state.json）

dashboard 只讀這份。每一集、每支影片版、每支 Short、每份研究報告各一筆，放在 `state` 分支的 `state.json`
（orphan 分支，跟 `dashboard-data` 一樣不碰 main，寫入不用先問 Clarence：Clarence 12/7 同意）。
**改了東西就用 `tools/state.py set` 寫**，不要再寫到別的檔案讓 dashboard 去猜。

原則（Clarence 12/7）：flow 由工具跑、狀態由工具寫，不靠 LLM 一步一步推。能由工具在做事那一刻寫的，就不靠 thread 記得寫。

## id 與階段

| id | 種類 | 階段（照順序） |
| --- | --- | --- |
| `ep72` | podcast 集數 | 寫稿 → 錄製 → 等試聽 → 等合併 → 已排程 → 已上線（或 擱置） |
| `ep72-video` | 影片版 | 排隊 → 做畫面 → 已渲染 → 已上傳 → 已排程 → 已上線（或 擱置） |
| `ep72-short` | Short | 製作中 → 已上傳 → 已排程 → 已上線 → 已設相關影片（或 擱置） |
| `Q83` | 研究題 | 候選 → 排隊 → 研究中 → 等你看 → 已上線（或 不收） |
| `nl01` | 方格子電子報文章 | 寫稿 → 草稿已上傳 → 已排程 → 已上線（或 擱置） |

到某一階一定要有的欄位（沒有就寫入失敗）：影片與 Short 從「已上傳」起要 `youtube.id`；影片「已排程」要 `publishAt`；
集數「已排程」起要 `publishAt`；研究題「已上線」要 `url`；電子報文章從「草稿已上傳」起要 `url`（方格子草稿或文章網址），「已排程」再要 `publishAt`。

## 欄位

```json
"ep72-video": {
  "kind": "video", "parent": "ep72", "title": "…", "stage": "已排程",
  "publishAt": "2026-12-11T12:00+08:00",
  "youtube": {"id": "oIs_u8lSWDw", "privacy": "private"},
  "opening": {"planned": "B", "actual": "A"},
  "version": "v1.1", "url": "…", "files": {"dir": "…", "mp4": "…"},
  "replaced": [{"field": "youtube.id", "old": "…", "at": "2026-12-07", "why": "重傳"}],
  "waitingOn": {"who": "clarence", "what": "要做什麼", "where": "去哪裡", "say": "可以怎麼說", "link": "…", "due": "2026-12-11"},
  "thread": "cmsg_…", "updatedAt": "…", "updatedBy": "yt_upload.py"
}
```

- `youtube.id`、`version`、`url`、`files.mp4/mp3/report` 被換掉時，舊值自動進 `replaced`。重傳、出 v1.1 就直接改正本。
- `waitingOn.group` 相同的幾項，dashboard 併成一條（例：「8 項 研究等你看」）。
- `waitingOn.who` 是 `clarence` 時一定要有 `where` 和 `say`：dashboard 的「你下一步」直接顯示，Clarence 照抄去下指令。
- **狀態跟著真實世界走，不等 PR 合併。** 影片重傳了、Short 上了，就在那一刻寫進狀態；PR 只管 repo 裡的檔案什麼時候進 main。
  （12/7 EP72：13:38 換開場 B 重傳成 eVXHiiDuOTg，PR 136 還開著，舊推測就一直顯示舊 id。）
- 歷史不存在檔案裡：每次 `set` 是一個 commit，`git log origin/state` 就是。

## 寫法

```bash
python3 tools/state.py set ep72-video --stage 已上傳 --set youtube.id=oIs_u8lSWDw --why "節奏 B 重傳" --by yt_upload.py
python3 tools/state.py set ep73 --stage 等試聽 --wait clarence --what "聽 EP73 試聽稿、標 tag" \
    --where "EP73 thread" --say "EP73 可以" --link "https://claude.ai/…" --why "試聽稿好了"
python3 tools/state.py set ep73 --stage 等合併 --clear-wait --why "Clarence 說可以" --by "EP73 thread"
python3 tools/state.py list --waiting clarence
python3 tools/state.py get ep72-video
```

預設走 git（只抓 `state` 分支到暫存目錄，commit + push；雲端 session 的 API 寫入會被擋，git 可以），所以雲端 session、排程、GitHub Action、專案資料夾裡的研究腳本都能用同一個寫法。同時寫的人 push 被拒會自動重讀重試。`STATE_TRANSPORT=api` 改走 gh api。
`--file x.json` 改讀寫本機檔案（測試用）。

## 哪支工具寫哪一步（已接上的）

| 轉換 | 誰寫 |
| --- | --- |
| 影片版「已渲染」、這次錄的開場（`render.opening`、`render.mp4`） | `tools/webvideo/render.js` 整集長片錄完時（不往回退） |
| 影片版／Short「已上傳／已排程」、`youtube.id`、實際開場 `opening.actual` | `tools/yt_upload.py` 上傳成功那一刻（重傳自動把舊 id 移進 `replaced`） |
| 「已上線」、Short 的「設相關影片」待辦掛上與清掉 | `tools/state_sync.py`，yt-autofix 每小時 :17 跑完接著跑 |
| podcast「等試聽」＋等 Clarence 的待辦 | `tools/review_html.py`（有 mp3 時；`--thread` 帶這集 thread） |
| podcast「已排程」（合併進 main）、「已上線」（feed.xml 有這集） | `tools/state_sync.py`：合併到 main 時（factory-state.yml）和每小時 |
| 研究題：研究中、等你看（附 version、files.report、等 Clarence 的待辦，`--group 研究等你看`） | `research/api_draft.py` 各步驟跑完時（auto-research thread 接上） |
| 研究題：已上線 | 發佈的人：imitator 合併後等幾秒查網址，200 才寫 `--stage 已上線 --set url=…`；查不到就掛 `--wait clarence`（「imitator 上看不到 Qnn，請人工確認」） |
| 寫稿、錄製、等合併、做畫面、擱置、其他人工決定 | 做的 thread：`tools/state.py set …`（見 docs/recipe.md 總覽下面） |

## 遷移（見提案 https://claude.ai/artifact/MQNb1bGhdifbcsuwVqkBvZ）

1. `tools/state.py` + `tools/state_bootstrap.py`：從舊推測產生第一份 state.json。✓
2. ✓ `state` 分支 push → state-push.yml 呼叫 factory-state.yml：一致性檢查、產生 dashboard 讀的檔；dashboard 改讀它，舊推測並排比對一週。
3. ✓ 影片版線與 Short：yt_upload、渲染、yt_autofix（每小時 :17，順便把過了 publishAt 的推到「已上線」）、short_related 寫狀態。
4. ✓ Podcast 線。 5. ✓ 研究線（questions.md 一次匯入 `state_bootstrap.py --research … --merge`，版本看 runs/ 實際的檔；imitator 發佈後等幾秒查網址，查不到就掛 waitingOn 請 Clarence 人工確認）。
6. ✓（12/14）每 4 小時的 cron 改成每天 08:05 一次一致性檢查；Short 相關影片只由 state_sync 核對；dashboard 的 Podcast 階段先看狀態檔。shadow 比對一週 0 筆對不上，repo.json 只剩當作集數標題、排程表、實驗等資料來源。
