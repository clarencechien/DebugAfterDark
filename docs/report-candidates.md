# imitator 2026 報告對照表與待製作清單

更新：2026-12-26（12/5 起 podcast 一天一集，暫定排檔排到 1/31）。共 154 份 2026 年的報告，分成推薦、可做、不做；已做和製作中的集數用 `tools/progress.py` 看。

這份是 podcast 唯一的選題清單：下一批做哪些報告。哪幾集做到哪一步用 `tools/progress.py` 看。YouTube 頻道上的待辦（舊片改標題、補 AI 標示、縮圖、上傳 Action）在 `youtube/todo.json`，整體順序在 [`strategy.md`](strategy.md)，這裡不重複。

**什麼時候更新**：只在調整選題時改這份（推薦的順序、新報告、系列）。每集做到哪一步記在那一集的 `progress.json`，不寫在這裡；推薦表裡已經開工的報告，報表會自動跳過，不用從表上刪。

- **來源**：imitator 的 `archive/report/`，加上只用 curl 推、不在 archive 的公開報告（`GET /v1/a` 列出，要 `IMITATOR_TOKEN`）。日期是報告的發佈或最後更新日；10-02 那一批是搬家日。
- **狀態**：已做（集數）、製作中（集數）、推薦（下一批）、可做、不做（工具、mockup、旅遊、私人、自家產品、轉載、內部筆記、教材）。
- **連結**：slug 一律用連字號，imitator 會把檔名的底線換成連字號。雲端容器抓得到公開報告的 `/r/<slug>`。
- **選題時**：先看推薦表的鉤子方向，再照 [`docs/hooks.md`](hooks.md) 定標題和第一段。收聽數據看，財經和台灣生活題材聽的人比較多。

## 製作中

**這張表不再手寫**，從每集自己的檔案現算，兩集平行做也不會在這份檔案衝突：

```bash
python3 tools/progress.py          # 製作中
python3 tools/progress.py --done   # 已做（依集數）
```

- 集數、報告、音檔、進 feed 從 `episodes/<ep>/episode.json` 推（`status: final`＋`published`：未來是 ⏰ 排程，過了是 ✅）。
- 試聽、影片版、Short、備註寫在那一集的 `episodes/<ep>/progress.json`；影片版和 Short 都做完就設 `"done": true`，那集就不再列在製作中。欄位說明在 `tools/progress.py` 開頭。
- 每週的 YouTube 報表（`yt_report.py`）「待製作」區塊也是讀同一份資料。

**每集的 PR 不改這份檔案**（也不改其他共用檔），只動 `episodes/<ep>/` 底下。這份檔案只在調整選題（推薦、可做、不做、系列）時另外改。

狀態：✅ 完成、🔶 進行中、⬜ 還沒做、⏰ 已排程。EP40 起每集在專案裡開一個 thread 做。

### 每集的步驟

開工時把這張複製到那一集的 thread 當進度表。細節在 [`recipe.md`](recipe.md)（第 0–8 步）和 [`video.md`](video.md)（第 9 步）。

| 步驟 | 誰 | 完成的樣子 |
|---|---|---|
| 1. 選題、草稿、素材、`episode.json`（含 `youtube` 欄位，照 [`hooks.md`](hooks.md)） | agent | `draft.json`、`sources/` |
| 2–3. 改寫、逐段核對 | agent | `script.json`，修正記在 `manual_edits` |
| 4–7. 語音、挑選、母帶、驗收 | agent | `<ep>.mp3`、`qa/` 全部通過 |
| 8. 交付：`package_episode.py`，章節時間用 `tools/chapters.py` | agent | `episode.json` 有長度、bytes、sha256、章節；`progress.json` 記試聽與備註 |
| 試聽 | **Clarence** | 說可以，或指出要重錄的段落 |
| 上架：`status: final`、填 `published` | agent，Clarence 同意後 commit | 網站與 feed 出現這一集；YouTube 約一天內用 RSS 匯入 |
| 9. 影片版（`make_video.py`，還在用 EP36 開發） | agent | `video/` 產出，Clarence 看過預覽與縮圖 |
| Short：cold open 剪成 Short（`make_short.py`） | agent；上傳目前手動 | 上傳後記在 `youtube/experiments.json` |
| YouTube：補 AI 標示（RSS 匯入不會自動標）、核對標題與章節 | 見 `youtube/todo.json` | — |

### 庫存（不用新做音檔）

- **Shorts**：EP01 到 EP36 都有 cold open，可以用 `make_short.py` 批次產出；API 稽核通過前每天手動上一支（`strategy.md` 第 2 條線）。
- **舊集改標題與說明欄**：屬於 YouTube 包裝，在 `youtube/todo.json` 追蹤。

## 推薦的下一批

依建議順序排。**排法（11/21 Clarence 定，11/30 因一天一集改寫法）：錢大約佔 1/5，不分平日假日。12/4 以前一天兩集，五天 10 集一個單位：四天 AI 或比較難的題目（8 集）、一天錢（2 集，上下篇同一天）。12/5 起一天一集，還是五天一輪（11/30 Clarence 定）：四天 AI（4 集）、一天錢（1 集），每週至少一集錢；上下篇放在連續兩個錢日（隔五天）。**比例還是 1:4。理由和數據在 [`strategy.md`](strategy.md)「選題比例」。

第一個單位因為上架時間實驗拉長成 7 天（11/25–12/1）：EP41、EP45 已經讓早上組（11/21–27）有 2 集錢，把錢日放在 12/1，晚上組（11/28–12/4）也剛好 2 集。12/5 起照五天一輪、一天一集：錢日 12/6、12/11、12/16、12/21、12/26、12/31……日期跟原本一樣，只是每個錢日從兩集變一集。

11-21：新增保險課下篇、番外和 Meta 詐騙上下篇（取代 5 月版 `meta-lawsuit`）；從可做移上來 8 篇 AI 題目、2 篇退休題。預排：#1–12 → EP48–EP59（11/26–12/1，錢日 12/1 是 EP58、EP59），#13 → EP67（12/6），#14 → EP72（12/11），#15 → EP87（12/26），#16 → EP92（12/31）（11-30 一天一集重排，原本是 EP68–69 12/6、EP78–79 12/11）。11-22：原 #1 知行筆記實作篇、#2 分層讀法番外二已做成 EP46、EP47，從表上移除，其餘往前遞補。其他 AI 集從可做挑，開工時再定（見下面暫定排檔）。標題是方向，不是定稿。11-25：鏡子篇三篇（#5–7）11-24 改 v3、換新網址 `ai-mirror-1`／`-2`／`-3`，作者註明論點沒改，只重排版面、修標點和系列連結；舊網址留著 7 月的 v1，做的時候讀新網址。#8、#9 只改標成延伸一、延伸二。系列順序：上篇 → 下篇 → 第三篇 → 延伸一 → 延伸二。製作時間是從開工到試聽版的估計，算法見下一節。

| # | 類別 | 報告 | 標題方向 | 鉤子 | 製作時間（估） | 估法 |
|---|---|---|---|---|---|---|
| 1 | AI | [一個指標個案，和一條隔離線 — Qwen3.8 沙箱事件查核報告](https://imitator.ai-apps.work/r/qwen-index-case)（10-27） | AI 在沙箱裡，做了一件它說不會做的事 | 真實個案＋懸念；通報者是競爭對手，網路摘要少講了幾件事 | 35–45 分鐘 | 約四千四百字、四百多個英文詞（模型名、公司名） |
| 2 | AI | [同一句話，換成簡體，答案就翻面](https://imitator.ai-apps.work/r/jevlike-tw-script)（10-12） | 同一句台灣是一個國家，繁體說對，簡體說錯 | 反差＋你已經在用了；八十四題裡三十五題翻面。題材敏感，只講測到的事 | 45–60 分鐘 | 約五千三百字、近八百個數字，改寫最容易出錯；敏感題材要逐句核對措辭 |
| 3 | AI | [每一層，都要能說不 — Zeabur 之後的 AI 平台地形](https://imitator.ai-apps.work/r/ai-platform-2026-10)（10-17） | Zeabur 要關了，你的服務搬去哪？ | 時事＋具體案例：台灣平台年底關閉當切點，問核心資產在哪一層；上下篇同一天 | 40–50 分鐘 | 約三千六百字、九百個英文詞（平台名） |
| 4 | AI | [帳單上印著誰的名字 — AI 平台地形 下篇](https://imitator.ai-apps.work/r/ai-platform-2026-11)（11-05） | AI 幫你按下購買，帳單上寫的是誰？ | 接上篇：agent 替你比價、下單之後，Booking、Amazon、DoorDash 這些平台還剩什麼 | 55–70 分鐘 | 約六千二百字、一千二百個英文詞，偏難；跟上篇一起做最划算 |
| 5 | AI | [同一個工具，為什麼結果差這麼多？ — LLM 使用者差異研究綜述（鏡子篇上篇）](https://imitator.ai-apps.work/r/ai-mirror-1)（07-23，11-24 v3 重排） | 同一個 AI，為什麼別人用得比你好？ | 流行說法對上研究：「放大器」「鏡子」「新模型降智」各對一角；鏡子系列第一篇，跟下一篇同一天 | 40–50 分鐘 | 約六千四百字、近七百個英文詞；7 月寫的，模型名和數字要更新到現在 |
| 6 | AI | [工具在手，怎麼用才算數？ — Claude Code 使用指南（鏡子篇下篇）](https://imitator.ai-apps.work/r/ai-mirror-2)（07-23，11-24 v3 重排） | AI 寫得越來越快，你的價值要放在哪？ | 接上篇：生成趨近免費，價值在鑑別力，鑑別力要寫成 repo 裡可執行的工件 | 30–40 分鐘 | 約三千八百字、五百個英文詞；工具名多，要換成白話；7 月寫的 |
| 7 | AI | [測試在測什麼？可測的、不可測的，與兩者之間的搬運（鏡子篇第三篇）](https://imitator.ai-apps.work/r/ai-mirror-3)（07-24，11-24 v3 重排） | AI 寫的程式，測試到底在測什麼？ | 接 EP42–44 不讀之後：Uncle Bob 不讀程式碼只讀指標，那測試在測什麼；鏡子系列第三篇 | 40–50 分鐘 | 約五千九百字、四百個英文詞；開頭可以接回不讀之後三集 |
| 8 | AI | [劍客、小孩，與一面歪掉的鏡子 — 2026H2 Agent 生存指南](https://imitator.ai-apps.work/r/agent-survival-2026h2)（10-04，11-24 改標延伸一） | 反差：同樣的工具、同樣的模型，結果差很多；鏡子篇延伸一，跟 EP11 主題接近，要用新的角度開場 | 反差：同樣的工具、同樣的模型，結果差很多；跟 EP11 主題接近，要用新的角度開場 | 75–90 分鐘 | 一萬二千字、近兩千個英文詞，最長；要大幅刪減成一集，或拆上下 |
| 9 | AI | [人人都是建築師，那誰來簽證 — AI 時代的程式設計師](https://imitator.ai-apps.work/r/everyone-an-architect)（10-05，11-24 改標延伸二） | 流行說法對上比喻：「程式設計師會變成建築師」，三隻小豬也都是建築師；鏡子篇延伸二，實作篇也提過 | 流行說法對上比喻：「程式設計師會變成建築師」，三隻小豬也都是建築師；實作篇提過這篇，可以接著做 | 50–60 分鐘 | 約六千四百字、九百多個英文詞（人名、工具名），Breeze 錯誤率要注意 |
| 10 | AI | [你連的是什麼線 — 從一百萬則通知的假議題，到 AI 時代的架構師](https://imitator.ai-apps.work/r/which-wire)（09-22） | 面試題「送一百萬則通知」，一百萬是假的 | 反差：一篇面試文被追問六輪，題目本身先站不住；跟上一集同一條「AI 時代的架構師」線 | 45–55 分鐘 | 約七千字、三百多個英文詞；技術詞要換成白話 |
| 11 | **錢** | [中國政府給保險公司補錢，等於要爆炸嗎？ — 保險課 上篇](https://imitator.ai-apps.work/r/japan-insurer-bailout-report-1)（11-21 二校 v0.2） | 國家給保險公司補錢，是要爆炸了嗎？ | 時事問句，答案是「不是，墊子變薄了先加厚」；這版補了數字和出處，訂正三處。先講清楚是中國的事、金額是人民幣 | 35–45 分鐘 | 約五千五百字、白話稿、幾乎沒有英文，最好做；跟下篇同一天出 |
| 12 | **錢** | [保險公司倒了，帳單寄給誰？ — 保險課 下篇](https://imitator.ai-apps.work/r/japan-insurer-bailout-report-2)（11-21） | 保險公司倒了，你的保單誰來賠？ | 聽眾自己的處境：洞不會自己消失，保戶、同業、接手公司、納稅人四種分攤，日韓台中各挑一種；台灣那一格聽眾最在意 | 40–50 分鐘 | 約六千字、幾乎沒有英文；四國幣別不互換，改寫時盯數字和幣別 |
| 13 | **錢** | [一筆被騙的錢，經過幾隻手 — Meta 詐騙 上篇](https://imitator.ai-apps.work/r/meta-lawsuit-1)（11-21 v0.4） | 你被騙的錢，Meta 收了幾手？ | 聽眾自己的處境＋具體數字：跟著一筆被騙的錢走過 Meta 三個 app、LINE 和銀行；取代 5 月版 `meta-lawsuit`。訴訟還沒判，講法要中性 | 45–55 分鐘 | 約六千八百字、近兩百個英文詞；公司名多，事實要逐句核對 |
| 14 | **錢** | [知道這一批有假的，算不算知道 — Meta 詐騙 下篇](https://imitator.ai-apps.work/r/meta-lawsuit-2)（11-21 v0.1） | 平台知道有詐騙廣告，算不算幫兇？ | 接上篇留下的那一題：各國法院和立法者蓋了四種章；台灣的做法可以當結尾 | 35–45 分鐘 | 約四千四百字；法律用語要換成白話，不要下判決式的結論 |
| 15 | **錢** | [活太久這件事，誰來保？ — 保險課 番外](https://imitator.ai-apps.work/r/japan-insurer-bailout-report-extra)（11-21） | 聽眾自己的處境：錢比命先用完、一場大病打穿存款；國家開的保險不會倒、只會改數字。接回退休三部曲（EP24–26），跟 VT 退休那集同一天 | 聽眾自己的處境：錢比命先用完、一場大病打穿存款；國家開的保險不會倒、只會改數字。接回退休三部曲（EP24–26） | 40–50 分鐘 | 約六千二百字、少量英文；開頭可以用「上兩集」接回保險課 |
| 16 | **錢** | [持有 VT 幾歲能退休](https://imitator.ai-apps.work/r/bysq-report-twvt)（09）＋[40 歲開始，退休金該怎麼算？](https://imitator.ai-apps.work/r/forties)（08-18） | 手上一千萬全買 VT，幾歲可以退休？ | 流行說法對上試算；兩篇都短，合成一集 | 30–40 分鐘 | 兩篇加起來約四千字；跟 EP25（退休地板）重疊，要先講清楚差在哪；錢的後備 |
| 17 | **錢** | [熄燈的窗 · 台灣少子化與房價](https://imitator.ai-apps.work/r/birthrate-vs-housing)（08-17） | 生的人變少了，房價為什麼還在漲？ | 流行說法對上資料 | 先評估 | **少子化系列上篇**，下篇＝自動研究 Q19（學校和補教業，主軸「時間差」；尚未發佈），做集數時兩篇連續排（上篇先）。原文是用程式畫的八頁投影片，網頁文字抓不出內容（只有幾十個字），要先把每頁的數字取出來才知道夠不夠一集 |

### 暫定排檔：12/2–1/31（12-26 加上 1 月；11-25 建；11-30 改成 12/5 起一天一集，同日依自動研究新佇列更新跑的日期，R04 併入 Q41）

**暫定，隨時會變動**：報告可能被重寫或換成新版、自動研究可能晚上線，開工時以當下的報告為準，換掉就直接改這張表。12/4 以前一天兩集（20:00、20:01），一列兩集；**12/5 起一天一集（20:00），一列一集**，排法照五天一輪（四天 AI、一天錢），理由見 [`strategy.md`](strategy.md)「Podcast 節奏」。EP48–59 照上表預排，不在這裡重複。

狀態：🟢 已上線可直接做｜🟡 自動研究排隊中，上線要 Clarence 審過｜🟠 只有研究稿（`questions.md` 的 Q 或重製 R），還沒排進自動研究。

| 日期 | 集數 | 類別 | 報告 | 狀態 |
|---|---|---|---|---|
| 12/2 | EP60–61 | AI | [ai-headcount-ledger](https://imitator.ai-apps.work/r/ai-headcount-ledger)（Q02，AI 省了人）＋[ai-datacenter-debt](https://imitator.ai-apps.work/r/ai-datacenter-debt)（Q18，蓋機房的錢是借來的） | 🟢 自動研究 |
| 12/3 | EP62–63 | AI | [eric-elliott-report](https://imitator.ai-apps.work/r/eric-elliott-report)（真人故事，要小心處理）＋[who-paid-the-entry-fee](https://imitator.ai-apps.work/r/who-paid-the-entry-fee)（知行筆記・無路之路，接 EP31；一個有跑道和退路、一個跑道用完回不去，同一個問題的兩面） | 🟢 |
| 12/4 | EP64–65 | AI | [ai-platform-2026-11-cf](https://imitator.ai-apps.work/r/ai-platform-2026-11-cf)（AI 平台地形番外，接 EP50–51）＋[one-word-five-ledgers](https://imitator.ai-apps.work/r/one-word-five-ledgers) | 🟢 |
| 12/5 | EP66 | AI | [layers-melting](https://imitator.ai-apps.work/r/layers-melting) | 🟢 一天一集的第一天 |
| 12/6 | EP67 | **錢** | 推薦 #13 Meta 詐騙上篇 | 預排 |
| 12/7 | EP68 | AI | [frontier-vs-ecosystem](https://imitator.ai-apps.work/r/frontier-vs-ecosystem) | 🟢 |
| 12/8 | EP69 | AI | [ai-earns-money-sim](https://imitator.ai-apps.work/r/ai-earns-money-sim)（Q35 AI 會自己賺錢嗎） | 🟢 自動研究 |
| 12/9 | EP70 | AI | [ai-lab-internal-models](https://imitator.ai-apps.work/r/ai-lab-internal-models)（Q36 AI 公司內部模型） | 🟢 自動研究 |
| 12/10 | EP71 | AI | [ai-19-percent-40-hours](https://imitator.ai-apps.work/r/ai-19-percent-40-hours)（Q23 METR 27 小時，併入 Q04） | 🟢 自動研究 |
| 12/11 | EP72 | **錢** | 推薦 #14 Meta 詐騙下篇 | 預排 |
| 12/12 | EP73 | AI | [ai-built-it-few-users](https://imitator.ai-apps.work/r/ai-built-it-few-users)（Q24 不會寫程式的人用 AI 做軟體） | 🟢 自動研究 |
| 12/13 | EP74 | AI | [pattern-story](https://imitator.ai-apps.work/r/pattern-story) | 🟢 緩衝，自動研究晚了可跟前後對調 |
| 12/14 | EP75 | AI | [sdlc-seal](https://imitator.ai-apps.work/r/sdlc-seal) | 🟢 緩衝，同上 |
| 12/15 | EP76 | AI | [ai-rack-taiwan-share](https://imitator.ai-apps.work/r/ai-rack-taiwan-share)（Q32 AI 伺服器台灣分幾成） | 🟢 自動研究 |
| 12/16 | EP77 | **錢** | ETF 系列 1 [etf-passive-market-cap](https://imitator.ai-apps.work/r/etf-passive-market-cap)（Q13） | 🟢；006208 分割 12/18 表決可當鉤子 |
| 12/17 | EP78 | AI | [export-boom-jobs](https://imitator.ai-apps.work/r/export-boom-jobs)（Q33 出口創新高、工廠就業反而減少，併入 Q21） | 🟢 自動研究 |
| 12/18 | EP79 | AI | [ai-fewer-junior-bootcamps](https://imitator.ai-apps.work/r/ai-fewer-junior-bootcamps)（Q01 AI 讓新人變少了嗎） | 🟢 自動研究 |
| 12/19 | EP80 | AI | [quartz-ai-work](https://imitator.ai-apps.work/r/quartz-ai-work)（R06 石英錶危機） | 🟢 自動研究；11-30 從 12/27 提前 |
| 12/20 | EP81 | AI | [loop-engineering](https://imitator.ai-apps.work/r/loop-engineering) | 🟢 後備補位（原本是 R01） |
| 12/21 | EP82 | **錢** | ETF 系列 2 Q29 主動式 | 🟡 排第 11，約 12/10 跑；趕不上改 [winners-on-the-list](https://imitator.ai-apps.work/r/winners-on-the-list)（🟢） |
| 12/22 | EP83 | AI | [ai-power-which-segment](https://imitator.ai-apps.work/r/ai-power-which-segment)（Q41 AI 機房最缺的是插頭；R04 已併入） | 🟢 自動研究 |
| 12/23 | EP84 | AI | [agent-arch-5](https://imitator.ai-apps.work/r/agent-arch-5)（架構系列） | 🟢 工程師向 |
| 12/24 | EP85 | AI | [agent-arch-6](https://imitator.ai-apps.work/r/agent-arch-6)（架構系列） | 🟢 工程師向 |
| 12/25 | EP86 | AI | [self-hosted-agent-side-job](https://imitator.ai-apps.work/r/self-hosted-agent-side-job)（Q50 自己架 AI 助理，你就多了一份兼差；Q161 的前篇） | 🟢 已上線；12-19 取代 Q05 |
| 12/26 | EP87 | **錢** | 推薦 #15 保險課番外 | 預排 |
| 12/27 | EP88 | AI | [life-system-most-dont-need](https://imitator.ai-apps.work/r/life-system-most-dont-need)（Q161 要把人生放進系統嗎；接 Q50 前篇，跨年前寫新年計畫，開場用 Muse 在 PChome 結帳的實例） | 🟢 已上線；12-19 取代 R01 |
| 12/28 | EP89 | AI | [musk-code-ends-typing-shrinks](https://imitator.ai-apps.work/r/musk-code-ends-typing-shrinks)（Q143 寫程式年底消失？年底對帳，接 EP79 轉職班） | 🟢 已上線；12-19 取代 R02 |
| 12/29 | EP90 | AI | [ai-watch-pin-old-trick-anyone-can-try](https://imitator.ai-apps.work/r/ai-watch-pin-old-trick-anyone-can-try)（Q200 AI 偷看你打密碼；有幾段靠畫面，寫稿要改成用聽的講） | 🟢 已上線；12-19 取代 Q42 |
| 12/30 | EP91 | AI | [robot-ramen-how-many-shops](https://imitator.ai-apps.work/r/robot-ramen-how-many-shops)（Q99 機器人煮拉麵） | 🟢 已上線；12-19 取代 Q44 |
| 1/1 | EP93 | AI | [IBM 預測 2027 年的 AI，有三項今天就有了](https://imitator.ai-apps.work/r/ibm-2027-predictions-three-piles)（IBM 的 2027 預測，只挑三堆講） | 🟢 已上線 |
| 1/2 | EP94 | AI | [Claude 會偷偷搞砸 AI 研究嗎？](https://imitator.ai-apps.work/r/claude-sabotage-slower-not-worse)（Claude 會不會偷偷搞砸 AI 研究；要講明節目用 Claude 製作） | 🟢 已上線 |
| 1/3 | EP95 | AI | [17 個 AI 辦了一場婚禮，為什麼沒人喊停？](https://imitator.ai-apps.work/r/ai-wedding-break-in-not-stopped)（17 個 AI 辦婚禮；英文名詞要刪減） | 🟢 已上線 |
| 1/4 | EP96 | AI | [AI 快十倍，你的工作為什麼沒變快？](https://imitator.ai-apps.work/r/ai-10x-work-not-faster)（AI 快十倍，工作沒變快） | 🟢 已上線 |
| 1/5 | EP97 | **錢** | [央行升息半碼，房貸一個月多繳多少？](https://imitator.ai-apps.work/r/rate-hike-principal-month)（升息與房貸；報告寫在 12/17 升息以前，寫稿前要更新數字） | 🟢 已上線 |
| 1/6 | EP98 | 生活 | [Google 帳號被鎖，停的是全部](https://imitator.ai-apps.work/r/account-locked-everything)（Google 帳號被鎖） | 🟢 已上線 |
| 1/7 | EP99 | 產業 | [HTC 一年少掉的營收，少在哪裡？](https://imitator.ai-apps.work/r/htc-three-customers-fell)（品牌與代工 1；大客戶是誰是推論，要講明） | 🟢 已上線 |
| 1/8 | EP100 | AI | [管一群 AI，先想誰來檢查](https://imitator.ai-apps.work/r/agents-checks-not-titles)（管一群 AI 先想誰檢查；用自家 podcast 工廠當例子） | 🟢 已上線 |
| 1/9 | EP101 | 生活 | [偷走利息零頭的工程師，真有其人嗎？](https://imitator.ai-apps.work/r/decimal-thief-no-verdict)（偷利息零頭的工程師） | 🟢 已上線 |
| 1/10 | EP102 | **錢** | [存中華電、存統一，真的贏 0050 嗎？](https://imitator.ai-apps.work/r/winners-on-the-list)（存股對 0050；價格算到 11/20，要說明日期或重算） | 🟢 已上線 |
| 1/11 | EP103 | AI | [一人抵十人，另外九個人去哪了？](https://imitator.ai-apps.work/r/one-for-ten-agents-fill-gaps)（一人抵十人，上篇） | 🟢 已上線 |
| 1/12 | EP104 | AI | 微軟 AI 執行長的 15 個 2027 預測，哪些對得了帳？（Q328，跟 1/1 EP93 IBM 配對；1/6 前 Clarence 要看完，趕不上就用〈接案的人〉頂上） | 🟠 報告 12/30 晚上寫，Clarence 看過才上線 |
| 1/13 | EP105 | 產業 | [四支 iPhone 一支印度做，Apple 離得開中國嗎？](https://imitator.ai-apps.work/r/iphone-last-stop-moves)（品牌與代工 2；要在 1/25 美國關稅公聽會前上） | 🟢 已上線 |
| 1/14 | EP106 | 生活 | [VPN 業配那麼多，是誰在付錢？](https://imitator.ai-apps.work/r/vpn-sponsor-prepaid)（VPN 業配誰付錢；英文品牌名多，要先試念） | 🟢 已上線 |
| 1/15 | EP107 | **錢** | [竹北房子賣到 2.3 倍，店租為什麼只多兩成五？](https://imitator.ai-apps.work/r/ground-floor-7)（竹北房價與店租；錢來自高薪這段證據弱，要講明） | 🟢 已上線 |
| 1/16 | EP108 | 生活 | [韓國星巴克的廣告出事，說是問了 AI](https://imitator.ai-apps.work/r/korea-starbucks-tank-day-seven-signed)（韓國星巴克廣告；牽涉光州事件，語氣要收） | 🟢 已上線 |
| 1/17 | EP109 | AI | [接案的人，先少掉的是客戶還是價錢？](https://imitator.ai-apps.work/r/freelancers-lose-clients-first)（接案的人先少客戶還是價錢，下篇） | 🟢 已上線 |
| 1/18 | EP110 | AI | [自己寫 App 拿去賣，一年後月收多少？](https://imitator.ai-apps.work/r/ai-apps-more-made-few-paid)（自己寫 App 拿去賣） | 🟢 已上線 |
| 1/19 | EP111 | 產業 | [同樣切一刀，為什麼宏碁輸、華碩贏？](https://imitator.ai-apps.work/r/acer-asus-split-who-earned)（品牌與代工 3） | 🟢 已上線 |
| 1/20 | EP112 | **錢** | [網銀的錢被轉走，誰賠？](https://imitator.ai-apps.work/r/sms-otp-who-pays)（網銀被轉走誰賠；錄音前查簡訊驗證碼退場有沒有公布） | 🟢 已上線 |
| 1/21 | EP113 | 產業 | [馬斯克說的日期，九個準了幾個？](https://imitator.ai-apps.work/r/spacex-impossible-vs-elon-dates)（馬斯克說的日期；EP19 講過股權，這集只講日期） | 🟢 已上線 |
| 1/22 | EP114 | **錢** | [互助會說好領 42.8 萬，為什麼家屬只拿到 15.2 萬？](https://imitator.ai-apps.work/r/death-bet-mutual-aid)（只講判決寫的，不講案號） | 🟢 已上線 |
| 1/23 | EP115 | AI | [AI 會算開你的網銀嗎？](https://imitator.ai-apps.work/r/ai-crypto-one-missing-bit)（AI 會算開網銀嗎；可併入 crypto-lock-change-has-a-date） | 🟢 已上線 |
| 1/24 | EP116 | **錢** | 一般家庭買得起雙北的房子嗎？（Q186，1/17 前 Clarence 要看完） | 🟠 草稿，Clarence 看過才上線 |
| 1/25 | EP117 | 產業 | [工廠回台了，工作回來了嗎？](https://imitator.ai-apps.work/r/factory-back-not-jobs)（工廠回台，工作呢；接 EP78） | 🟢 已上線 |
| 1/26 | EP118 | **錢** | 抽新股每送一次，平均賺多少？（Q82，1/19 前 Clarence 要看完） | 🟠 草稿，Clarence 看過才上線 |
| 1/27 | EP119 | 產業 | [最大客戶少買六成，台積電為什麼還在長？](https://imitator.ai-apps.work/r/tsmc-top-customer-left-grew)（品牌與代工 4，收尾） | 🟢 已上線 |
| 1/28 | EP120 | **錢** | [建商倒了，買方為什麼從專戶拿到零？](https://imitator.ai-apps.work/r/builder-failed-buyers)（只講判決寫的，不講案號） | 🟢 已上線 |
| 1/29 | EP121 | AI | [一件難事拆給 16 個 AI，有比較好嗎？](https://imitator.ai-apps.work/r/one-hard-task-many-agents)（難事拆給 16 個 AI） | 🟢 已上線 |
| 1/30 | EP122 | **錢** | 都說台灣人存太多，你家存了幾成？（Q126，1/23 前 Clarence 要看完） | 🟠 草稿，Clarence 看過才上線 |
| 1/31 | EP123 | 生活 | [行動電源寫「固態」，就不會燒嗎？](https://imitator.ai-apps.work/r/power-bank-same-cells-solid-claims)（固態行動電源；錄音前重查搭機規定） | 🟢 已上線 |
| 2/1 | EP124 | 產業 | [AI 短劇便宜九成，錢去了哪？](https://imitator.ai-apps.work/r/ai-short-drama-money-to-bytedance)（AI 短劇的錢去哪；報告最長，只取一條線） | 🟢 已上線 |

- **12-30 換 1/12（Clarence「改1/12好了」）**：Q328 微軟 AI 執行長的 2027 預測當 EP104，跟 1/1 EP93 IBM 配對。〈接案的人〉改 1/17 EP109（1/11 EP103 的下篇，隔 6 天，開頭要補前情），AI 短劇移到 2/1 EP124。Q328 的報告 1/6 前沒看完，1/12 就照舊播〈接案的人〉。1/8 EP100 題目不變。影片日期不動。
- **12-26 排 1 月（Clarence「先訂這樣」）**：EP93–123 接在同一張表。錢日 1/5、1/10、1/15、1/20；1/21 起試兩天一集錢（Clarence 12/26「換」）：1/22、1/24、1/26、1/28、1/30，2 月看數據再決定要不要維持。EP116、EP118、EP122 的報告還是草稿，來不及就用後備：錢 [population-timetable](https://imitator.ai-apps.work/r/population-timetable)；其他 [code-many-times-shipped-tens-percent](https://imitator.ai-apps.work/r/code-many-times-shipped-tens-percent)、[tesla-battery-third-not-in-cars](https://imitator.ai-apps.work/r/tesla-battery-third-not-in-cars)、[nvidia-backs-rent-not-loan](https://imitator.ai-apps.work/r/nvidia-backs-rent-not-loan)（這三篇原本排在 1/22、1/24、1/28）、[founder-came-back](https://imitator.ai-apps.work/r/founder-came-back)、[anthropic-195x-what-it-measures](https://imitator.ai-apps.work/r/anthropic-195x-what-it-measures)、[vietnam-goods-not-money](https://imitator.ai-apps.work/r/vietnam-goods-not-money)、[charger-smallest-who-makes-it](https://imitator.ai-apps.work/r/charger-smallest-who-makes-it)。影片版 1/1–1/31 每天一支、錢與非錢交錯，日期看狀態檔的 `epNN-video.publishAt`，比較方法見 `youtube/experiments.json` 的 `video-money-vs-other`。
- **12-19 換五格（Clarence「先照你推的 更新12月的」）**：Q05、R01、R02 是暫停中的 GPT 初稿，Q42、Q44 還排在佇列很後面（優先 110、111），12/25、12/27–12/30 都趕不上。改排已上線、還沒做成 podcast 的 AI 報告：Q50（Q161 前篇，先上）、Q161、Q143、Q200、Q99；Q72 claude-sabotage-slower-not-worse 移到 1 月第一個 AI 日（講 Anthropic，要講利益揭露）。錢日不動。
- **11-30 改一天一集時怎麼重排**：報告和順序都沒換，12/5 起一天放一篇，同一批報告從排到 12/16 拉長到 12/28。原本同一天的兩篇（例如 Q35＋Q36）改成連續兩天。錢日照舊每五天一次（12/6、12/11、12/16、12/21、12/26），每次一集；上下篇分在連續兩個錢日（Meta 上 12/6、下 12/11；ETF 1 12/16、2 12/21），開頭要用「上一集錢的題目」接回來。調過順序的只有錢：ETF 提前到 12/16、12/21（12/18 的 006208 分割表決夾在中間，兩集都能用），保險課番外 12/26、VT／40 歲 12/31（這兩篇已經做好報告，不怕晚）。
- **11-30 晚上第二次調整**：自動研究把 Q05、R01、R02 往後排到 R13 前面（約 12/18、12/19、12/20 才跑），原本 12/19、12/20 的檔期趕不上，改排到 12/25、12/27、12/28，跑完到上架都留 5 天以上給 Clarence 審和做音檔。空出來的 12/19 放已經上線的 R06（從 12/27 提前），12/20 用後備 loop-engineering。錢日不動。12/29、12/30 排上自動研究的 Q42、Q44（Clarence 11/30）；12/31 是錢日 VT／40 歲。
- **AI 後備**（🟢）：[incumbents-are-coming](https://imitator.ai-apps.work/r/incumbents-are-coming)（11-26 讓位；跟 Q44〈AI 寫程式從聊天走到管一隊 agent〉比較像，Q44 約 12/14 跑，上線後可配對）、[actor-to-durable-objects-v2](https://imitator.ai-apps.work/r/actor-to-durable-objects-v2)、[ai-economics](https://imitator.ai-apps.work/r/ai-economics)。
- **新報告**：[who-paid-the-entry-fee](https://imitator.ai-apps.work/r/who-paid-the-entry-fee)（11-26 v0.3）知行筆記第四篇，把《無路之路》的式子當程式碼除錯，換成台灣參數；算「比較難的題目」，不算錢日；排 12/3，配 eric-elliott-report。作者註明沒讀完全書，英文人名多（Millerd、Ibarra），Breeze 要注意。
- **新報告**：[winners-on-the-list](https://imitator.ai-apps.work/r/winners-on-the-list)（11-22 v0.2，錢）分散筆記番外，接 EP34、EP35：當年的存股名單補登到今天，對 0050。
- **12/31 之後的錢**（參考）：VT／40 歲（12/31，推薦 #16）→ ETF 3 Q30＋winners-on-the-list → 少子化 1＋2（Q25 [population-timetable](https://imitator.ai-apps.work/r/population-timetable)、Q26）→ 少子化 3 Q27；少子化 AI 番外 Q28 排在少子化錢日之後的第一個 AI 日。推薦 #17〈熄燈的窗〉由 Q27 重做取代。錢日 1/5、1/10……

**來源還夠多久**（一天一集之後，消耗減半）：
- 錢：五天一集，一週約 1.4 集。這張表排到 12/26，12/31 是 VT；之後 ETF 3、winners-on-the-list、少子化 1–3 可以排五個錢日，大約撐到 1 月底。
- AI：五天四集，一週約 5.6 集，是之前的一半。這張表排到 12/30，後面自動研究排隊中的 AI 題（Q72、Q64、Q71、Q47、Q50、Q53 等，12/2–12/17 陸續跑）可以接著排，後面還有後備 3 篇和可做的能用約 16 篇，大約撐到 1 月中，比原本估的 12/10 寬很多。12/4 檢查點改看「自動研究的上線速度跟不跟得上一天一集」。

## 製作時間怎麼估

從開工到試聽版、agent 這一端的時間（git 紀錄）。不含試聽：一集大約十分鐘，聽完說可以之後，定稿上架再五分鐘。

| 集數 | 開工到試聽版 | 備註 |
|---|---|---|
| EP30＋EP31 | 約 40 分鐘（兩集一起） | 兩集的改寫同時跑；音高跳動第一次都超過，各補錄 7 段 |
| EP32＋EP33 | 約 40 分鐘（兩集一起） | 同上；EP33 補錄 8 段 |
| EP36＋EP37 | 約 60 分鐘（兩集一起），試聽後改一句再 15 分鐘 | 改寫把數字改模糊的段落多，各有 3 到 4 段照草稿重寫；韓國人名、公司一律中文念法；抖動補錄 EP36 3 段、EP37 4 段（其中 3 段補兩輪）；EP36「你猜怎麼著」是大陸說法，聽完改掉重錄 |
| EP34＋EP35 | 約 60 分鐘（兩集一起） | 中間同時做 Colab 對 Modal 的比較（docs/colab-vs-modal.md）；各補錄 1 段 |
| EP28、EP29 | 各約 60–90 分鐘 | 單集，EP28 中途改了標題；「當物／當金」「分紅公式」聽錯，各重錄 3 到 8 段 |

一集的時間大概這樣分（`docs/recipe.md` 各步驟的實測）：

| 步驟 | 時間 |
|---|---|
| 讀報告、寫草稿與素材 | 10–15 分鐘 |
| 改寫（三個候選） | 6–7 分鐘，兩集可以同時跑 |
| 逐段核對、改回原文 | 10–15 分鐘，數字越密越久 |
| 生成語音與挑選 | 3–4 分鐘 |
| 混音與驗收 | 3–4 分鐘 |
| 補錄（音高跳動超過 0.23、詞被聽錯） | 5–15 分鐘，最常見的拖延 |

一集照表加起來是 40–60 分鐘。兩集一起做時，改寫、語音和挑選的等待會重疊，所以兩集跟一集差不多，上下集一起做最划算。

會拉長時間的：英文詞多（Breeze 錯誤率過線，要改說法或重錄）、數字密（改寫最常改錯數字）、敏感題材（要逐句核對）、原文太短（要補資料）、原文不是文字（投影片、圖表）。

## 系列與成對

| 系列 | 報告 | 怎麼做 |
|---|---|---|
| 韓劇的中間層 | `credit-line-changed`、`nameless-made-famous` | 已做：EP36、EP37 |
| 分散筆記 | `winners-win-themselves`、`not-extra-money` | 已做：EP34、EP35 |
| 不讀之後 | `no-read-1`、`no-read-2`、`no-read-3` | 已做：EP42、EP43、EP44；三集：Uncle Bob 改讀規格、Lauren Tan 改看證據、檢查本身要校正（Claude Code 團隊的做法）；取代前版 `uncle-bob` |
| 知行筆記 | `dankoe-one-day`、`knowing-is-dear`、`practice-on-purpose` | 已做：EP30、EP31、EP46（實作篇） |
| Slotbound 案卷 | `slotbound-case`、`slotbound-case-2` | 已做：EP32、EP33 |
| 分層讀法 | `who-is-using`（番外一）、`who-is-using-micro`（番外二）、`layers-of-llm`（上篇）、`no-exchange-rate`（下篇） | 已做：EP38（番外一）、EP39（上篇，併入下篇的三本帳）、EP47（番外二） |
| jevlike | `jevlike-tw-script`、`jevlike-primer`、`jevlike-audio` | 只做繁簡那篇；另外兩篇是自家實驗，偏技術 |
| 架構系列 | `agent-arch` 到 `agent-arch-6`、`test-agent-arch` | 可做，工程師向；挑一兩篇合成一集 |
| 尋租系列〈一樓的帳〉 | `ground-floor-1`～`ground-floor-10`，含 `ground-floor-3-5`；`ground-floor-5-5` 是方法附錄 | 可做，12 篇已上線，連續排。四題都有答案，有幾題只答了一部分，把握和缺口看終集的總表。EP5.5 是方法附錄，不單獨做成一集，併進 EP5 或略過。偏理財、生活向，可以排在錢日以外的日子 |
| 品牌與代工 | `iphone-last-stop-moves`、`acer-asus-split-who-earned`、`htc-three-customers-fell`、`tsmc-top-customer-left-grew`；番外 `charger-smallest-who-makes-it`、`power-bank-same-cells-solid-claims` | 可做，6 篇都已上線，能做 6 集（正篇 4、番外 2），見下面 |

### 品牌與代工系列做 podcast（12/24 記，還沒排）

能做 6 集：正篇 4 集、番外 2 集，一篇報告一集。每集都能單獨聽，所以照好不好入口排，不照報告的篇號：

| 順序 | 標題方向 | 報告 | 聽眾聽完能回答什麼 |
|---|---|---|---|
| 1（先做） | HTC 一年少掉一千七百多億，錢少在哪裡？ | [htc-three-customers-fell](https://imitator.ai-apps.work/r/htc-three-customers-fell)（Q39） | 近八成少在前一年的三個大客戶；為什麼跌，要看產品、iPhone 和三星。從替 Compaq 做掌上電腦講到把團隊賣給 Google |
| 2 | 四支 iPhone 一支印度做，Apple 離得開中國嗎？ | [iphone-last-stop-moves](https://imitator.ai-apps.work/r/iphone-last-stop-moves)（R07） | 搬得動的是最後組裝，零件廠多半是多開一間，最難做的摺疊機還在中國 |
| 3 | 同樣切一刀，為什麼宏碁輸、華碩贏？ | [acer-asus-split-who-earned](https://imitator.ai-apps.work/r/acer-asus-split-who-earned)（Q264） | 品牌和代工分家以後誰賺得多；「客戶抽單逼分家」對多少 |
| 4（收尾） | 最大客戶少買六成，台積電為什麼還在長？ | [tsmc-top-customer-left-grew](https://imitator.ai-apps.work/r/tsmc-top-customer-left-grew)（Q40） | 市場在長，另一個大客戶買到三倍；2009 年大家一起少買就掉了。最後收四集的結論 |
| 番外 1 | 充電器誰都做得出來，多付的錢買到什麼？ | [charger-smallest-who-makes-it](https://imitator.ai-apps.work/r/charger-smallest-who-makes-it)（Q129） | 65W 以下已經是公版，差在熱和誰負責 |
| 番外 2 | 行動電源寫「固態」，就不會燒嗎？ | [power-bank-same-cells-solid-claims](https://imitator.ai-apps.work/r/power-bank-same-cells-solid-claims)（Q144） | 形狀、磁吸、「固態」都不保證；能比的是 Wh，能查的是型號和召回名單 |

- **排哪一天**：算「比較難的題目」那一格，不占錢日。第 2 集最好在 2027-01-25 以前上，那天美國對中國商品的關稅提案開公聽會，之後數字可能要改。番外不接正篇，哪天缺題都能補。
- **先做 HTC**：故事最完整，台灣聽眾也熟。看自然流量（排除廣告）再決定後面排多密；影片版先不排。
- **不要重講**：EP18 講過「自研」的三個問題，EP76 講過 AI 機櫃台灣賺幾塊，提到就一句帶過。台達電在第 4 集只留一小段。
- **口徑**：台積電和 HTC 的大客戶是誰，年報都沒寫，節目要說是推論。系列結論只能說「看不出關係」，不能說「沒有關係」。HTC 早年做的是電信商客製機，不要說白牌。只解釋公司的帳，不給投資建議。
- **用聽的要注意**：緯創和緯穎容易聽混，緯穎改說「緯創做伺服器的子公司」；宏碁的四種算法只講一種，其餘一句帶過；英文公司名多，要先試念。

### 尋租系列做影片（構想，12/23 記，還沒排）

主題暫定〈街上那間店，錢被誰賺走了〉。12 篇濃縮成 4 集，不照篇數做：

| 影片 | 題目 | 用哪幾篇 |
|---|---|---|
| 1 | 店面空了十個月，房東為什麼不降租？ | `ground-floor-1`、`-2`、`-3-5` |
| 2 | 百貨和餐廳，一百元裡有多少是房租？ | `ground-floor-3`、`-6` |
| 3（先做，試水溫） | 竹北房價漲到 2.3 倍，店租為什麼只多 25%？ | `ground-floor-4`、`-7` |
| 4 | 錢最後進了誰的口袋？ | `ground-floor-9`、`-10` |

- 番外可做「臺北貴的是五個區」（`ground-floor-5`、`-8`）；`ground-floor-5-5` 不做。
- 先做第 3 集：數字落差最大，不看前面也懂。看自然流量的點閱和觀看時間（排除廣告），再決定做不做另外三集。
- 只解釋，不建議買賣店面。系列結論「錢先進了土地，店租只沾到一點」的把握是中，題名的「賺走」偏重，旁白要講清楚。大直、內湖那段只講公開程序，不點名。
- 下一步：Clarence 說要做，再寫第 3 集的影片大綱給他看。

## 已做（依集數）

由 `python3 tools/progress.py --done` 從各集 `episode.json` 產生（標題是 feed 上現在的標題；一集用了多份報告時寫在 `progress.json` 的 `also_reports`）。

另外標已做、但沒有自己一集的：[第五個錯，和漏掉的第六個 — 外送專法篇二校](https://imitator.ai-apps.work/r/second-read)（EP16、EP17 說明欄更正）、[AI 溢酬:一般人版報告 — 論文、分析師與台股實證](https://imitator.ai-apps.work/r/ai-premium)（EP20 的背景資料）。

## 可做

| 日期 | 報告 | 備註 |
|---|---|---|
| 2026-11-11 | [線索要一節一節拉回來 — Taguri 收線紀錄](https://imitator.ai-apps.work/r/taguri) | 本機模型檢索 POC，小眾 |
| 2026-11-11 | [推理搬走了，畫布還在 — 哪一種 low-code 下課，哪一種沒有](https://imitator.ai-apps.work/r/agent-arch-6) | 架構系列 6 |
| 2026-11-09 | [同一個字，五本帳 — 從 BPM、n8n、Airflow、Airbyte 到 durable execution](https://imitator.ai-apps.work/r/one-word-five-ledgers) | workflow 的五本帳 |
| 2026-11-09 | [8 成不會錯，1 成真的省 — 選 Cloudflare 的實戰帳](https://imitator.ai-apps.work/r/ai-platform-2026-11-cf) | 選 Cloudflare 的帳，工程師向 |
| 2026-11-09 | [動詞沒變，受詞換了 — Steenberg 的架構課，給帶 agent 的人重上一次](https://imitator.ai-apps.work/r/agent-arch-5) | 架構系列 5 |
| 2026-11-09 | [演員登台：從 Actor 模型到 Durable Objects 的五十年](https://imitator.ai-apps.work/r/actor-to-durable-objects-v2) | 同上，最新版 |
| 2026-10-30 | [Eric Elliott：從年薪五十萬到住車](https://imitator.ai-apps.work/r/eric-elliott-report) | 真人故事（AI 讓我無家可歸），要小心處理 |
| 2026-10-16 | [jevlike 懶人包 — 不寫一個字，只讀一個字母](https://imitator.ai-apps.work/r/jevlike-primer) | 自家實驗：只讀一個字母的決策 API，偏技術 |
| 2026-10-06 | [它很會分，但它不會想 — Jev 在 agent workflow 裡的位置](https://imitator.ai-apps.work/r/agent-arch-4) | 架構系列 4 |
| 2026-10-02 | [一天一萬顆神經元能買到什麼 — Workers AI 番外](https://imitator.ai-apps.work/r/workers-ai-appendix) | Workers AI 番外，小眾 |
| 2026-10-02 | [帽子可以借，印章借不走：一人公司裡的 AI-native SDLC](https://imitator.ai-apps.work/r/sdlc-seal) | 一人公司的 AI-native SDLC |
| 2026-10-02 | [62% 同意，是兩個答案 — 拆解 Pocket Polis](https://imitator.ai-apps.work/r/pocket-polis-case-study) | 公民審議工具，小眾 |
| 2026-10-02 | [同事換了職業：從定理、pattern 到數位同事的九十年](https://imitator.ai-apps.work/r/pattern-story) | 從定理、pattern 到數位同事的九十年 |
| 2026-10-02 | [沒有匯率：三個分母、四種單位、一頁字典](https://imitator.ai-apps.work/r/no-exchange-rate) | 分層讀法下篇：AI 支出的三本帳，較抽象，跟上篇或番外合成一集 |
| 2026-10-02 | [分層融化：四個詞、兩根軸、一個迴圈](https://imitator.ai-apps.work/r/layers-melting) | 分層融化 |
| 2026-10-02 | [工作比紀錄大：Incumbent 往上爬的一年](https://imitator.ai-apps.work/r/incumbents-are-coming) | Incumbent 往上爬 |
| 2026-10-02 | [Mod 到底是什麼 · Claude Code 改裝手冊](https://imitator.ai-apps.work/r/claude-code-mods) | Claude Code 改裝手冊，小眾 |
| 2026-10-02 | [你早就在用 harness 了 — 買哪一層、刻哪一層](https://imitator.ai-apps.work/r/agent-arch-3) | 架構系列 3 |
| 2026-10-02 | [演員登台:從 Actor 模型到 Durable Objects 的五十年](https://imitator.ai-apps.work/r/actor-to-durable-objects-public) | 同上 |
| 2026-09-03 | [先看有沒有 Ultra：2026 Intel 筆電處理器對照](https://imitator.ai-apps.work/r/intel-core-ultra-2026-guide) | 筆電處理器對照，購物指南 |
| 2026-08-22 | [演員登台:從 Actor 模型到 Durable Objects 的五十年](https://imitator.ai-apps.work/r/actor) | Actor 模型到 Durable Objects（有三個版本） |
| 2026-08-20 | [迴圈工程](https://imitator.ai-apps.work/r/loop-engineering) | 迴圈工程，EP22 提過 |
| 2026-08-20 | [第一百次,要比第一次聰明 — Agent 系統的演進設計](https://imitator.ai-apps.work/r/agent-arch-2) | 架構系列 2 |
| 2026-08-11 | [一個 agent loop,還是一條有界的流程?](https://imitator.ai-apps.work/r/test-agent-arch) | 架構 |
| 2026-08-11 | [它們不會報錯,它們會成功 — 兩個 AI 系統的架構選型](https://imitator.ai-apps.work/r/agent-arch) | 架構系列 1 |
| 2026-07-26 | [Elon Musk 深度訪談解析：近乎無限的經濟與星際文明](https://imitator.ai-apps.work/r/elon-interview) | 與 EP19 重疊 |
| 2026-06-16 | [前沿與生態之間，藏著一條沒人標出來的曲線](https://imitator.ai-apps.work/r/frontier-vs-ecosystem) | AI 產業分析 |
| 2026-06-09 | [智慧的經濟學 · Cursor Developer Habits Report 重點一頁](https://imitator.ai-apps.work/r/ai-economics) | Cursor 開發習慣報告，一頁重點 |
| 2026-03-24 | [xAI 將會獲勝：Elon Musk 的生態系戰略與時間軸圖表](https://imitator.ai-apps.work/r/xai-will-win) | 3 月寫的，與 EP19 重疊 |
| 2026-02-23 | [Tesla Comet：基於 ClickHouse 的千兆級觀測平台技術解析](https://imitator.ai-apps.work/r/tesla-with-clickhouse) | 工程師向、小眾 |
| 2026-02-16 | [巨變前夕：AI 生存指南](https://imitator.ai-apps.work/r/ai-shift-2026) | 2 月寫的，可能過時 |
| 2026-01-08 | [2026-2030 AI 時代財富生存指南](https://imitator.ai-apps.work/r/ai-weath-survival) | 財經，1 月寫的，內容可能過時 |

## 不做

| 日期 | 報告 | 備註 |
|---|---|---|
| 2026-05-20 | [Meta 詐騙廣告醜聞完整解析 ／ 聖塔克拉拉郡 vs Meta 訴訟 2026.5.11](https://imitator.ai-apps.work/r/meta-lawsuit) | 被同作者改寫成 meta-lawsuit-1、meta-lawsuit-2（2026-11-21），做那兩篇 |
| 2026-07-25 | [Uncle Bob 為何不讀 AI 寫的程式碼？｜完整研究](https://imitator.ai-apps.work/r/uncle-bob) | 被同作者改寫成 no-read-1、no-read-2（2026-11-17），做那兩篇 |
| 2026-11-06 | [Jev 式決策，值得，而且不用買 — 給長官的判定備忘](https://imitator.ai-apps.work/r/gb10-typed-decisions) | 內部判定備忘 |
| 2026-10-15 | [像不像，不是是不是 — EmbeddingGemma 2 能當哪一種 Jev](https://imitator.ai-apps.work/r/eg2-which-jev) | 自家專案 |
| 2026-10-15 | [jevlike 音訊番外篇 — 讓模型聽，不等於讓它聽出錯](https://imitator.ai-apps.work/r/jevlike-audio) | 自家實驗番外，結論是這條線收了 |
| 2026-10-13 | [校正記錄簿：jevlike 上線後的長期迴圈，從校正到 LoRA](https://imitator.ai-apps.work/r/jevlike-calibration-loop) | 自家專案 |
| 2026-10-02 | [不是叫它記得，是讓它被提醒 — OKF 多 repo 知識庫使用說明](https://imitator.ai-apps.work/r/okf-dev-multirepo-guide) | 內部使用說明 |
| 2026-10-02 | [熄燈的窗 · Motion Deck Mockup](https://imitator.ai-apps.work/r/motion-deck-mockup) | mockup |
| 2026-10-02 | [報告樣式示範 — imitator](https://imitator.ai-apps.work/r/mockup) | 樣式示範 |
| 2026-10-02 | [市長你給我聽好了：沈伯洋專訪政策檢驗與施政藍圖全解析](https://imitator.ai-apps.work/r/mayor-you-better-listen-up) | 候選人政策解析，避開選舉題材 |
| 2026-10-02 | [技術架構備忘錄：從 Linux 筆電困境到 macOS 容器化與特權存取治理](https://imitator.ai-apps.work/r/macbook) | 技術備忘 |
| 2026-10-02 | [星期日，一起去宜蘭｜慢遊手帳](https://imitator.ai-apps.work/r/lanyang-trip-elder) | 旅遊 |
| 2026-10-02 | [宜蘭三星・大同山麓半日行旅踏查帖](https://imitator.ai-apps.work/r/lanyang-trip) | 旅遊 |
| 2026-10-02 | [Kaburi](https://imitator.ai-apps.work/r/kaburi-mockup-v3) | 自家產品 mockup |
| 2026-10-02 | [Kaburi 工作檯](https://imitator.ai-apps.work/r/kaburi-docs) | 自家產品 |
| 2026-10-02 | [Jev 式決策層放進 GB10：什麼可以、什麼確定不行、實驗能回答什麼](https://imitator.ai-apps.work/r/jev-on-gb10-feasibility) | 自家專案 |
| 2026-10-02 | [技術備忘錄：Linux 筆電痛點、macOS 容器架構與面板治理選型](https://imitator.ai-apps.work/r/gemini-note) | 技術備忘 |
| 2026-10-02 | [Architecture Memo: Container Runtime & Governance](https://imitator.ai-apps.work/r/gemini-code-vercel-version) | 架構備忘 |
| 2026-10-02 | [EV Charge Ops 七天工作坊主控台](https://imitator.ai-apps.work/r/ev-charge-ops-workshop) | 工作坊主控台 |
| 2026-10-02 | [哪條線接得通（修訂）— Claude Code session 與跨 session 傳訊](https://imitator.ai-apps.work/r/claude-sessions) | Claude Code 內部筆記 |
| 2026-09-17 | [教師版 · EV Charge Ops 七天工作坊竣工紀錄（含 D1–D7 共 8 份）](https://imitator.ai-apps.work/r/ev-charge-ops-teacher) | 工作坊教材 |
| 2026-09-08 | [私架網路裁決備忘 · 設備不是重點，行為才是](https://imitator.ai-apps.work/r/private-lan-verdict) | 內部網路備忘 |
| 2026-09-03 | [筆電不是伺服器：從 Linux 行動端困境到 macOS 容器化與特權治理](https://imitator.ai-apps.work/r/macbook-again) | 個人設備備忘 |
| 2026-09-02 | [不是權限沒開完，是沒有「直接改」這條路](https://imitator.ai-apps.work/r/gas-permission-denied) | 單一事件排錯 |
| 2026-09-02 | [Claude 為什麼說不能改 Apps Script？一次把問題拆到真正的邊界](https://imitator.ai-apps.work/r/claude-apps-script-incident-report) | 單一事件排錯 |
| 2026-09-01 | [Claude Code 連線地圖](https://imitator.ai-apps.work/r/session-connectivity) | Claude Code 內部筆記 |
| 2026-08-26 | [Working Artifact — HTML 什麼時候值得做](https://imitator.ai-apps.work/r/html-working-artifact) | 內部筆記 |
| 2026-08-25 | [Anthropic’s approach to teaching and learning AI ／ Claude by Anthropic](https://imitator.ai-apps.work/r/learningai) | 轉載 Anthropic 文章 |
| 2026-08-25 | [疊 Kasanemu 封測手冊](https://imitator.ai-apps.work/r/kasanemu) | 自家產品手冊 |
| 2026-08-25 | [Autonomy and Innovation – Stratechery by Ben Thompson](https://imitator.ai-apps.work/r/ani-by-ben) | 轉載他人文章 |
| 2026-08-23 | [Windows 11 25H2 × YouTube 卡頓：現象、根因與解法](https://imitator.ai-apps.work/r/win1125h2-youtube) | 單一故障排除 |
| 2026-07-31 | [manemu 完整成本分析 · 字幕 fallback + 金流毛利](https://imitator.ai-apps.work/r/manemu-cost-analysis) | 自家產品成本 |
| 2026-07-30 | [Manemu 方案與策略平台](https://imitator.ai-apps.work/r/manemu-price) | 自家產品 |
| 2026-07-30 | [manemu 定價模型 · 把翻譯分鐘當 eSIM 賣](https://imitator.ai-apps.work/r/manemu) | 自家產品定價 |
| 2026-07-30 | [我們的家宴｜婚禮網站 Mockup](https://imitator.ai-apps.work/r/family-feast) | 私人網站 mockup |
| 2026-07-10 | [釜山旅遊指南 부산 — 給第一次去的台灣人](https://imitator.ai-apps.work/r/busan-v3) | 旅遊手冊 |
| 2026-07-10 | [釜山旅遊書 · 第一次就上手｜부산 여행](https://imitator.ai-apps.work/r/busan-v2) | 旅遊手冊 |
| 2026-07-10 | [釜山初旅手帖｜台灣人的第一次釜山自由行](https://imitator.ai-apps.work/r/busan-v1) | 旅遊手冊 |
| 2026-06-30 | [誠實魔術 · Match-3 TAS](https://imitator.ai-apps.work/r/match-tree-magic) | 遊戲，小眾 |
| 2026-06-30 | [Match-3 Architecture: Scanner & Validation](https://imitator.ai-apps.work/r/match-tree) | 遊戲架構，小眾 |
| 2026-06-17 | [路上有雨嗎](https://imitator.ai-apps.work/r/tapiei-rain-report) | 工具 |
| 2026-05-29 | [SPCX 戰情指揮面板 v8.3 — 家族辦公室機構版](https://imitator.ai-apps.work/r/spcx-war-room) | 投資面板 |
| 2026-04-27 | [Howard Marks：戰勝大腦的出場策略](https://imitator.ai-apps.work/r/selling-out) | 被同作者改寫成 same-ledger（2026-11-13），做那篇 |
| 2026-04-25 | [SpaceX 2026 AR Calendar](https://imitator.ai-apps.work/r/spacex) | 行事曆 |
| 2026-04-14 | [DataBlock (Excel 快查 Prototype)](https://imitator.ai-apps.work/r/datablock) | 工具原型 |
| 2026-03-30 | [雙北地區房價趨勢](https://imitator.ai-apps.work/r/house-dashboard) | 資料儀表板 |
| 2026-03-24 | [雙北捷運全線｜租金熱力地圖](https://imitator.ai-apps.work/r/mrt-rental) | 資料儀表板 |
| 2026-02-14 | [Bruce ／ 現實世界的鍊金術師](https://imitator.ai-apps.work/r/alchemist-bio) | 私人介紹 |
| 2026-02-14 | [訪談實錄：從台積電到魔藥學 ／ Bruce 的職涯鍊金術](https://imitator.ai-apps.work/r/alchemist) | 私人訪談 |
| 2026-01-07 | [證件安全浮水印產生器](https://imitator.ai-apps.work/r/watermark) | 工具 |
| 2026-01-07 | [PDF Lite Editor (HTML Version)](https://imitator.ai-apps.work/r/pdf) | 工具 |
