# 影片版：做一頁網頁，再逐格錄成影片

狀態：**11/27 決定做**。非 AI 的舊集（錢＋其他）照 EP36 的做法做影片版，RSS 版改私人，開場 A/B 一起跑，12/5 起上架。
排程和集數見下面「開場 A/B 實驗」，每集的流程圖見 [`video-version-flow.svg`](video-version-flow.svg)（12/19 照現行做法更新：節奏 B、Short、visual_check、公開當天的 RSS 私人化）。 改流程圖時也複製一份到專案檔案 `factory/video-version-flow.svg`（儀表板「影片版線」的「看流程圖」開這份）。

現行的影片做法見 [`video.md`](video.md)（`tools/make_video.py`），這份只寫另一條路，跟它的差別。
比較頁（六種畫面風格示意、成本表）：<https://claude.ai/artifact/XmMBuTwUxBknyUrdPBtb6Q>。

## 每集的配方（11/28 定，EP41、EP30 樣片做法）

長片一律走這條路（`opening` 或 `opening-b`，照「開場 A/B 實驗」的排法）。一集約 30–40 分鐘，錄製本身約 4 分鐘（每分鐘影片約 22 秒）。
產出先放專案資料夾 `video/old-nonai/<epNN>/`（新集放 `video/<epNN>/`），Clarence 看過才 commit、上傳。

0. **環境**（雲端容器每次都要）：`apt-get install -y fonts-noto-cjk fonts-noto-cjk-extra`；LXGW WenKai TC 放
   `~/.cache/dad-fonts/LXGWWenKaiTC-Bold.ttf`（用 `User-Agent: Wget/1.0` 讀 `fonts.googleapis.com/css2?family=LXGW+WenKai+TC:wght@700`
   會拿到完整的 ttf，不是切片的 woff2）。
1. **字卡**：`make_video.py episodes/<ep> --skeleton` 產 `video/visuals.json`，照 `script.json` 一段一段寫數字卡
   （`anchor` 是腳本裡的原句，`top`、`value`、`label`、`source`）。
   - `value` 最多約 11 個字（136px 襯線字，超過會折行、最後剩一個字掛在第二行），長的部分移到 `top` 或 `label`。
   - **畫面上的數字一律用阿拉伯數字**（Clarence 12/11 定 ticker，12/15 擴大到所有數字）：字幕、數字卡、圖、章節、
     Short 的字卡和字幕都寫 `0050`、`00981A`、`160 塊`、`1 成`、`12 月 4 號`，不寫「零零五零」「零零九八一A」「一百六十塊」。
     旁白照念中文（TTS 要中文才念得對），所以 `script.json` 不動，改在 `visuals.json` 的 `display` 寫「念法 → 畫面寫法」的對照，
     例如 `{"零零五零": "0050", "一百六十塊": "160塊", "一成多一點": "1成多一點"}`。
     - `display` 照順序做字串取代，**長的寫前面**（「一成多一點」要排在「一成」前面），只寫真的是數量的詞：
       「一樣」「一下」「同一檔」「第一」「沒有一檔」這類慣用語不換。
     - 字幕裡的取代值不加空格（「今年1月初」），不然前後空格會不一致。
     - Short 的 `cues` 從長片的 srt 抄（`make_video.py` 輸出的 srt 已經套過 `display`），所以要等 `display` 定好、跑完 `--no-video` 再抄。
     - 做完 grep 一次 srt 和 `visuals.json`，看還有沒有漏網的中文數字（例：`grep -n '[一二三四五六七八九十百千]' video/*.srt`）。
   - 數字只能用腳本講過的。`number_cards` 檢查拿套過 `display` 的腳本來比，所以卡片寫「160 元」，`display` 裡要有
     「一百六十塊 → 160塊」，不然會被擋下。
   - `source` 寫真正的出處（主計總處、勞動部、研究名稱）；只有報告自己算的、推論的才寫 `report`。
   - **開場的 root cause**：trace 開場把 cold open 裡**第一張 `source` 是 `report` 的卡**標成 ERROR（`◀ root cause?`）。
     這張要是這集要追的問題（EP41 是「巷口的店生意慘」，不是「成交金額 2.6 倍」）；不對就把前面的卡標成它真正的出處。
   - 沒有 `youtube` 欄位的舊集（例如 EP30），補 `title` 和兩組 `thumbnail`（照 `hooks.md`），`--thumbnail-only` 出縮圖。
   - **影片標題先寫「發生什麼事」，再寫「哪裡反常」**（Clarence 12/28），上傳前對照 `hooks.md`「影片版標題」檢查一次。
2. **抓報告的圖表**：`make_video.py --capture-figures` 會截報告的 figure 和 table。報告有藏起來的元素時會逾時失敗，
   這時直接讀報告 HTML 的 `<figure>`、`<table>` 和「看數字」表，把數字抄出來。
3. **圖表重新配色**：報告的圖是淺色頁面畫的，放在深色畫面裡很刺眼，**一律用報告的數字重畫**，不直接貼截圖。
   - 寫 `video/charts.json`（格式見 `tools/webvideo/make_charts.py` 開頭；每張寫 `from` 註明數字取自報告哪一節），
     跑 `python3 tools/webvideo/make_charts.py episodes/<ep>`，產 `video/visuals/chart-*.png`（1600×440，背景就是畫面的底色）。
   - 配色：重點用橘（`acc`），這張圖要講的那一根用紅（`red`），其他灰（`dim`），對照組用藍（`blue`）。橫條圖從 0 開始，
     負值往左長；差好幾個數量級的用 `"log": true`。流程或刻度（協定的回合、揭露的等級）用 `steps`。
   - 在 `visuals.json` 對應的段落加 `{"type": "figure", "anchor": "…", "image": "visuals/chart-x.png", "caption": "…", "source": "…"}`，
     anchor 選旁白講到那張圖的句子，不要跟數字卡同一句。一集 2–4 張就好，表格太長的挑 5–6 列改成短句。
   - 播放器看到檔名 `chart-*` 就不加白框；舊的截圖（`fig*.png`）照舊有白框。
4. **時間、字幕、檢查**：`make_video.py episodes/<ep> --no-video`，六項檢查都要 PASS（boundaries、subtitle_sync、subtitle_text、
   chapters、number_cards、figures）。
   - **挑 take 之後縮過停頓的集數**（EP97 起）：`qa/select_log.json` 記的是原始 take 的時間，會整段對錯。先把 `out/master/norm_D1_<ep>/` 的分段重新辨識，
     寫成 `qa/phrases_final.json`（`{段落 id: [[開始秒數, 文字], …]}`），`make_video.py` 會優先讀它。每次重做母帶後也要重新複製 `gaps.json` 等檔到 `qa/`。
5. **錄製**：先做影片版的音檔（見下面「影片版的節奏」）：`tools/webvideo/tighten.py episodes/<ep> /tmp/vb`，
   再 `build_timeline.py /tmp/vb/<ep> -o tl.json`（讀縮過的資料夾，不是 `episodes/<ep>`），`render.js tl.json <ep>-A.mp4 --theme opening --variant pulse`（B 版 `--theme opening-b`）。
   先用 `--still <秒>` 看幾張：開場的 trace、每張圖出現的那一刻、最後的 breakpoint。
5b. **畫面檢查**（12/18 加）：`python3 tools/visual_check.py <ep>-A.mp4 --text episodes/<ep>/video/visuals.json --episode <ep> --out episodes/<ep>/qa/visual.json`。
   - 字幕檔（mp4 旁邊同名的 `.srt`）和 `visuals.json` 用文字比對找國字數字（第 1 步的規則），列出檔名、行號、那個詞。
   - 影片拿掉聲音、每 60 秒一段丟給 Gemini Decision 2，問四件事：製作痕跡（審稿人、模型名、`v0.1` 這類版本號、TODO、檔名）、
     文字重疊或超出畫面、豆腐字／亂碼、簡體字；另外問畫面上有沒有「買進」「快買」這類字。超過門檻的段落列出秒數，
     到那幾秒抽一張圖看（`ffmpeg -ss <秒> -i <mp4> -frames:v 1 x.jpg`），是誤報就在給 Clarence 的訊息裡寫一句。
   - 有任何 flag 時結束碼是 1。一支 6 分鐘的影片版約 US$0.012。
   - 12/18 校過：故意弄壞的 13 支（加國字卡、製作痕跡、豆腐字、簡體字、重疊、叫人買）每一種都抓到，「叫人買」只在 Short 抓到；
     真的 22 支 Short 抓到 EP45 引用標題裡的 `v0.1`，誤報 1 支（EP35 簡體字 0.71）。**國字數字不問模型**：它只抓到 17 支裡的 10 支，
     旁白念的國字也會被它算進去。聲音（齒音、口哨、破音、念錯）它完全聽不出來，照舊用 `artifact_check.py`、`tame.py`、`stt_check.py`。
6. **給 Clarence 看**：mp4、預覽總表、縮圖，加上要他決定的事（root cause 對不對、新擬的標題縮圖、旁白跟報告不一致的地方）。
   他說好之後再 commit（`visuals.json`、`charts.json`、`visuals/chart-*.png`、srt、chapters、縮圖、`render_log.json`），上傳照 `publish.md`。

## 影片版的節奏（12/7 定：縮停頓＋快 10%）

EP41 影片版 12/6 有兩則留言說旁白「猶豫、斷點怪、看得很痛苦」。EP41 是 B12 之前做的（換段固定 0.6 秒），
拖的是 TTS 在句子裡自己停的空白：整集 237 處，最長 1.35 秒。Podcast 聽眾在通勤不太在意，影片觀眾盯著畫面就覺得慢。
比較頁（A 現在的／B0 只縮停頓／B 縮停頓＋快 10%，同一段 60 秒）：<https://claude.ai/artifact/Cpa5Dvpt3uzgPwBR6Cd1Md>，
Clarence 12/7 選 **B**。**只有影片版這樣做，podcast／RSS 的音檔不動。**

`tools/webvideo/tighten.py episodes/<ep> <out> [--src <音檔>]`：

- 超過 0.3 秒的停頓留「0.3 秒＋多出來的四分之一」，最多 0.45 秒；從停頓中間剪掉，5 ms 交叉淡化，環境音不會斷。
  開頭的 sting、ident、放了鍵盤／杯子聲的停頓（`qa/ambience.json`）不剪。
- 「停頓」的門檻：乾的 master 用 -40 dB；有 B12 底噪和殘響的（EP66 起）底噪約 -46 dB，-40 幾乎抓不到停頓（EP67 只抓到 37 處），
  所以用「底噪＋12 dB」（EP67 是 -35 dB，抓到 162 處），夾在 -40 到 -30 之間。
- 整集 ffmpeg `atempo=1.1`，音高不變。長度約剩 85%（EP41 10:14 → 8:45，EP45 10:06 → 8:40）。
- 字幕、數字卡、圖、章節、段落起點用同一張剪接表換算，**不重新對時**；寫成一個影子資料夾 `<out>/<ep>/`
  （縮過的 mp3、srt、`render_log.json` 多一個 `tighten` 欄位、`chapters.txt`；visuals 用連結），`build_timeline.py` 照常讀。
- 驗收：成品每個字幕開頭到最近一次開口的距離，中位數跟原版一樣（EP45 0.037 秒，原版 0.035 秒）。
- 上傳的說明欄章節時間要換成 `<out>/<ep>/video/chapters.txt`。字幕檔用縮過的 srt。
  上傳的那份 srt、`render_log.json`、`chapters.txt` commit 在 `episodes/<ep>/video/pace/`（原本的留著，podcast 和 Shorts 還在用）。
- 12/7 已換成 B 版重傳的：EP45、EP27、EP67、EP26（排程不變，舊的取消排程、留私人沒刪；Short 說明欄連結改指新版）。
- 舊集（12/1 前做的）沒有削口哨，影片版先 `tools/dewhistle.py` 再 `--src` 餵進來。
- **8 分鐘**：短於 8 分鐘不能放中段廣告。原本不到約 9 分 22 秒的集數，縮完會低於 8 分鐘（現有 72 集約 28 集）。
  Clarence 12/7 知道這點仍選 B；頻道還沒開營利，之後要放中段廣告時再看要不要對這些集只縮停頓、不加速。
- **Short 也用節奏 B**（Clarence 12/17，EP32 起；之前上傳的不動）：先跑 tighten.py，把 `short.json` 放進影子資料夾 `<out>/<ep>/`，跑 `make_short.py <out>/<ep> <dir>`。`audio.start` 用縮過的 `trim_start_s`，`cues` 抄縮過的 srt，卡片時間照字幕換算。音軌已經是削過口哨的，不用再換。
- 「挑比較穩的 take」還沒做：舊集的 take 沒留下來。新集有 take 時可以再加。

## 這條路是什麼

AI SDLC 課程 A1 的 demo 重播（專案資料夾 `ai-sdlc-course/a1-runs/replay-src/`）用了這個做法：

1. 一頁 HTML 提供 `seek(t)`：給一個秒數，就把畫面畫成那一刻的樣子。畫面只由資料和 `t` 決定，沒有計時器。
2. Playwright 打開這頁，逐格呼叫 `seek(i / fps)` 再截圖，PNG 直接餵給 ffmpeg，接上 mp3 成為 mp4。

它不是錄螢幕：同一份資料每次輸出一樣的影片，要改字只要改資料再重算。

跟現行的 `make_video.py`（Pillow 畫卡片、ffmpeg 合成）比：

| | make_video.py（現行） | 網頁錄製 |
|---|---|---|
| 換風格 | 改 Python 畫圖的程式 | 換一份 CSS |
| 報告的圖表 | 從報告截圖，整張出現 | 可以重畫成 SVG，跟著旁白逐條出現、標重點 |
| 動態 | 淡入、推近、進度條（ffmpeg 濾鏡） | 網頁能做的都能做，仍然可以只用低調的動態 |
| Shorts | `make_short.py` 另外一套 | 同一份資料換直式版面 |
| 時間、字幕、驗收 | 已經做好 | 先沿用 make_video.py 的產出 |

## 原型（這個 PR）

`tools/webvideo/`，沿用 make_video.py 已經算好的時間，所以不用重新對時：

- `build_timeline.py episodes/<ep>`：讀 `video/<ep>.srt`（字幕）、`video/render_log.json`（卡片時間、章節、段落起點）、
  `video/visuals.json`（卡片文字、每段背景），寫成一份 `timeline.json`。
- `player.html`：播放器，三種風格。沒有第三方 script、沒有 storage API（照 imitator `style/STYLE.md`），字型用系統的 Noto CJK。
  - `slide`：現行 make_video.py 的版面搬到網頁。**留給 Shorts 用**（使用者 11/27），長片不用。
  - `paper`：資料新聞風，**深色**（深夜的調性；使用者 11/27 確認可以）。
  - 兩種開場都先放**開機封面**：開機訊息（掛載這集的報告、載入幾個 finding 和章節、啟動 ping@debugafterdark），
    接著打出 EP 編號和這集的標題。標題打完後至少停留到能慢慢念完的時間（每秒 4.5 字，最少 4 秒；
    EP36 的 23 字標題停約 5 秒，封面總長約 6.8 秒）。封面疊在 cold open 的聲音上，不加長影片，字幕照常顯示。
  - `opening`（**A 版，11/27 定稿**：開機封面 → trace 開場（pulse）→ 深色 paper）：**建議的長片組合**（使用者 11/27）。cold open 用 trace 畫面，之後整集接 `paper`。整集都是終端機會太多，
    所以 debug 感只放在開場。trace 畫面是可觀測性工具的樣子：終端機的使用者是 `ping`（節目主持人），跑
    `trace tail --episode <ep> --follow`，cold open 的每張卡片變成一個 span（瀑布圖跟著旁白長出來），下方是結構化 log
    （INFO／WARN／ERROR）。報告自己提出的第一個論點標成 ERROR 和「root cause?」，就是這集要追的問題。
    span 名稱、數值、出處都是卡片本身的內容；trace id 由集數算出來，固定不變。
    長條的動法有四種，用 `render.js --variant` 選，版面都一樣（11/27 使用者覺得第一版一路慢慢爬有點毛躁）：
    `step`（第一版）、`ease`（0.8 秒衝到最終長度，時間數字往上跳）、`scan`（一條掃描線掃過時間軸，長條跟著填）、
    `pulse`（ease 加上進行中的 span 輕微呼吸，**預設**，使用者 11/27 選定）。
    trace 在開機封面結束後才開始：指令一個鍵一個鍵打出來（間隔不均勻但固定），按 Enter 後，
    已經發生的 span 依序補上，第一條也有動畫；新 span 那一列整列亮一下（ERROR 是紅色）。後三種在新 span 出現時，那一列和對應的 log 會亮 0.6 秒。
    樣片在 `video/web-video-options/ep36-sample/trace-motion/`。
  - `opening-b`（**B 版**）：同一個開機封面，cold open 直接用深色 paper 的大數字卡，整集都是 paper。跟 A 只差 cold open 那約 40 秒。
  - `terminal`：有 debug 代入感的終端機。每張數字卡變成一道指令（提示字元是 `ping@debugafterdark`）：前後對比的數字用 SQL 查詢，結果是表格加長條；
    單一數字用 SQL 回傳一列；其他用 `trace grep`、`trace plot`，結果是 TUI 方框。指令會先打字、
    「查詢中」一下再出結果，結果剛好落在旁白講到那句的時候。底部是 tmux 式的狀態列（集數、章節、進度、出處），換章就清畫面。
    **介於真實與 mock 之間**：指令、資料表名、`trace` 這個工具是佈景；畫面上的每個數字、說明和出處都是那張卡片本身的內容，
    不另外編。CJK 等寬字型的框線字是全形，對不齊，所以方框和表格用 CSS 邊框畫。
- `render.js timeline.json out.mp4 --theme paper --from 0 --to 30`：逐格錄製。`seek()` 回傳一個 key，
  key 沒變的格子直接重用上一張截圖，所以畫面靜止的時候幾乎不花時間。`--still 15.5 x.png` 只出一張預覽。

```bash
apt-get install -y fonts-noto-cjk fonts-noto-cjk-extra    # 雲端容器要先裝
python3 tools/webvideo/build_timeline.py episodes/ep36-credit-line -o /tmp/tl.json
node tools/webvideo/render.js /tmp/tl.json /tmp/paper.mp4 --theme paper --from 0 --to 30
```

### 2026-11-27 實測（EP36 前 30 秒，4 核雲端容器）

| 風格 | 30 秒裡真的截圖的格數（共 900 格） | 花的時間 | 換算每分鐘影片 |
|---|---|---|---|
| slide（背景一直慢慢推近） | 133 | 26.5 秒 | 53 秒 |
| paper | 93 | 11.4 秒 | 23 秒 |
| terminal（有打字效果） | 173 | 12.6 秒 | 25 秒 |

11/27 第二版（terminal 改成 SQL／CLI，paper 改深色）：paper 每分鐘 21 秒，terminal 每分鐘 28 到 29 秒。
第三版 `opening`（前 60 秒，其中 43 秒是 trace，瀑布圖一直在長）：每分鐘 38 秒。

照這個速度，9 分鐘的 EP36 整集約 3.5 到 8 分鐘，跟現行 make_video.py（約 9 分鐘）差不多或更快。
樣片和截圖在專案資料夾 `video/web-video-options/ep36-sample/`（第二版在 `v2/`，opening 在 `v3/`），只在本機產出，沒有上傳。

原型還沒做的：數字卡和字幕的驗收（目前直接沿用 make_video.py 的檢查結果）、slide 的 Shorts 直式版面、
資料新聞風的「圖表重畫成 SVG」（目前只放報告截圖）、報告導讀風格。

## 如果要做，接進流程的方式

```
imitator 報告 HTML ─┐
script.json、mp3 ───┼─> 分鏡（新）：scenes.json ─> player.html + 風格 CSS ─> render.js ─> 驗收 ─> 使用者看 ─> 9c、9d（不變）
每句的時間 ─────────┘
```

- **分鏡**：先沿用 `visuals.json`（已經有 anchor、數字卡、出處）。之後要做圖表重畫時，再讓模型從報告抽出圖表資料寫進 scenes，
  數字一律跟報告或 `script.json` 比對，比不到就不出現（跟現在 `numbers_not_in_script` 的檢查一樣）。
- **風格**：同一份 scenes 可以換 CSS，也可以混用（例如平常資料新聞風，AI 題的段落插終端機）。
- 9b 確認、9c commit、9d 上傳都不變。mp4 一樣放 Release、比對 sha256。

## 等數字出來要決定的事

1. EP36 影片版第 7 天跟 EP28–EP39（RSS 版）比，自然流量有沒有比較好。沒有的話，先查是畫面還是包裝的問題，再決定要不要換畫面風格。
2. 要不要做風格的 A/B：同一集只能上一支影片，所以比較的方式是「連續幾集輪流用不同風格」，每集看第 7 天的點閱率、30 秒和 1 分鐘留存，只看自然流量。
   上架時間實驗（到 12/4，檢討 12/10）還在跑，風格測試要排在它之後，或至少不要跟它用同一批集數。
3. 主風格。11/27 使用者的方向：長片用 `opening`（trace 開場 + 深色 paper），slide 只做 Shorts。

## 開場 A/B 實驗（11/27 定：用非 AI 的舊集跑）

問題：cold open 用 trace 畫面（A，`opening`）還是直接用大數字卡（B，`opening-b`），觀眾比較會留下來？
A 和 B 只差 cold open 那約 40 秒，開機封面、標題、縮圖版型、後面的 paper 都一樣，所以差別可以算在開場上。

- **用哪些集（使用者 11/27）**：非 AI 的舊集，照 EP36 的做法：影片版公開，那集 RSS 匯入的版本改私人
  （videoId 加進 `tools/yt_autofix.py` 的 `KEEP_PRIVATE`）。分類照 `strategy.md`「選題比例」；EP38 和之後的新集算 AI。
  不另做「純音訊、自己上傳」的對照組（使用者選少做一個實驗），所以影片版跟 RSS 版的差別分不出是畫面還是不走 RSS 匯入。
- **怎麼分組**：「測試與比較」不能換影片內容，所以用集數輪流，**在類型裡面輪流**：錢和其他各自照 ABBA 排。
  - 錢（11 集）：EP41 A、45 B、26 B、35 A、24 A、34 B、28 B、25 A、29 A、12 B、20 B（12/1 依 hook 插隊：每個位置的 A/B 不變，只換集數）
  - 其他（9 集）：EP30 A、27 B、19 B、23 A、14 A、18 B、22 B、32 A、40 A
  - **錢的新集插隊**（Clarence 12/1）：錢的新集同時出 podcast 和影片版，影片版插進 12:00——EP67 12/9，之後 EP72、77、82、87、92 跟 podcast 同一天。插隊那天舊集順延，保留的 6 集排到 1/5。新集不算進這個 A/B 的判讀（RSS 版從沒公開過），開場照 ABBA 另外記（`experiments.json` 的 `inserts`）。上傳後在 `youtube/uploads.json` 那集寫 `"opening": "A"` 或 `"B"`（實際用的開場），儀表板以它為準，跟排定的不一樣會看得出來（EP72 12/7 排 B 卻先上傳了 A，已換成 B）。
  - 新集的 RSS 版：`yt_autofix` 看到 `uploads.json` 已經有那集的 `video`，就不會把 RSS 匯入的那支公開。所以影片版要在 podcast 上架**之前**上傳排程；來不及的話，就照舊集的做法在影片版公開時改私人並加 KEEP_PRIVATE。
  - 原本先不翻的 EP06、07、13、15、16、37，Clarence 11/30 決定接在後面做（RSS 版一週只剩 0–5 次自然觀看）：12/25 EP15（其他 B）、12/26 EP07（錢 A）、12/27 EP37（其他 B）、12/28 EP13（錢 A）、12/29 EP16（錢 B）、12/30 EP06（錢 B）。錢的四集照樣做 Short；EP37 已有 Short，12/27 把相關影片改成影片版。
- **什麼時候**：12/4 舊集改標題和 EP07 A/B 結束、上架時間實驗的晚上組也跑完之後。**12/5 起每天 12:00（台北）一支**，
  錢和其他輪流（避開 20:00 的新集），原本 12/24 上完；加上錢的新集插隊和接在後面的 6 集，現在排到約 1/5。上傳用 `yt_upload.py`，`private` + `publishAt` 排程。
- **庫存（使用者 11/28）**：一天上一集，但隨時保持 **4 集做好、看過**的影片版庫存，照上面的順序往下做。
- **同一個時段、都不下廣告、縮圖同一個版型**（EP07 那個版型；12/4 A/B 曝光不足沒分出勝負，字走 A 型「具體數字」），「測試與比較」兩組都不做。
- **看什麼**：只看自然流量（排除廣告），每集第 7 天的數字。
  - 主要：**30 秒留存**（開場剛結束的時候還剩幾成人）。
  - 次要：1 分鐘留存、平均觀看百分比。
  - 點閱率不看：觀眾點進來之前看不到開場，點閱率差異只會來自題目。
- **怎麼判斷**（事先定好，免得看到數字再改標準）：A 的 30 秒留存中位數比 B 高 5 個百分點以上，而且兩類各自的前 4 集裡
  至少 3 組（相鄰的 A、B 配成一組）方向一樣，就用 A；B 比 A 高同樣幅度就用 B；其他情況算平手，用 B（錄製快一半，畫面也比較單純）。
  也分開看錢和其他：如果真的是一類適合 A、一類適合 B，再改成按類型固定。
- **檢查點**：12/23 期中看過（兩類各前 4 集到第 7 天），**1/6 定案**（Clarence 12/23）：用 19 集第 7 天的數字，不等 EP22（影片版排 1/1；等它要到 1/10）。
  - 期中結果：30 秒留存中位數 A 59.7%、B 54.2%，4 組裡 3 組 A 較高；EP27 只有 22 次觀看，沒有留存資料。差距幾乎都來自 EP23（57 次觀看），1 分鐘留存反過來（A 41.6%、B 46.6%），所以先不換開場。
  - 定案時要記得：EP41、EP30（都是 A）用的是 12/7 加快節奏之前的版本。
- **舊集的限制**：題目可能過時（例如 EP45 講台股跌 28%），所以不跟 EP36 這種新集直接比，只比同一批的 A 和 B。
- **要人工的**：每支 Short 的「相關影片」要在工作室改連到影片版（API 沒有這個欄位），在影片版 12:00 公開那天做。上傳 Short（或做影片版的那集已經有舊 Short）時，在 `youtube/todo.json` 加一條 `kind: "short-related"`、`owner: Clarence`、`due` 是影片版公開日、`url` 是那支 Short 的工作室編輯頁；儀表板會在前一天把它放到「你下一步」最上面，總覽的 Short 格也會標出來。Clarence 說改好了就把 status 改成 done。字幕用 API（`captions.insert`）上傳：
  11/27 重新授權加了 `youtube.force-ssl`，雲端環境驗證通過（repo secret 給 Action 用的那份還沒驗）。
- 實驗記錄在 `youtube/experiments.json` 的 `video-version-old-nonai`，上傳後把 videoId 填進 `videos`。

樣片（EP36 前 60 秒，只在本機）：專案資料夾 `video/web-video-options/ep36-sample/ab/` 的 `A-0-60.mp4`、`B-0-60.mp4`。
