# 深夜 Debug 製作配方：一集怎麼做

給要做新一集的 agent：照這份從一篇 imitator 報告做出一集 mp3。每一步都有指令、產出和通過條件。
為什麼這樣做、試過哪些不行：POC 在 ttspoc 的 `podcast/RESULTS.md`，搬家後的發現在 `PIPELINE.md` §2 和
`episodes/ep00-intro/review/README.md`。節目怎麼營運（選題、審稿、發佈、上架）在 `PIPELINE.md`。

來源：ttspoc `podcast/PIPELINE.md`（`799872e`），2026-11-04 搬過來時改了路徑，並加上 EP00 試作學到的規則：
主持人 Ping 與每集結構、全集同一個 mood、挑選加穩定度與語速、段落間停頓的 bug 修正。EP02 是第一集照這份做的。

## 總覽

| 步驟 | 誰做 | 指令或工具 | 產出（都在 `episodes/<ep>/`） |
|---|---|---|---|
| 0. 環境 | 一次性 | pip、轉換 Breeze | 套件、`/home/user/models/breeze-asr-25-ct2-int8` |
| 1. 選題、草稿與素材 | agent 自己寫 | — | `draft.json`、`sources/<段>.txt`、`episode.json` |
| 2. 台灣口語稿 | EP77 起 agent 手寫（以前是 Gemini 3.8 Flash 改寫） | 手寫；舊做法 `tools/rewrite_episode.py` | `script.json`、`rewrites/<段>.json`（手寫的 `model` 記 `hand-written`） |
| 3. 檢查稿子 | 工具加 agent 逐段核對 | `tools/script_lint.py`、`tools/twtone_check.py` | 修正後的 `script.json`，修正紀錄在 `manual_edits` |
| 4. 生成語音 | Gemini 3.8 Flash TTS（EP89 起；EP57–88 是 Flash-Lite） | `tools/make_podcast.py episode` | `out/segments/D1_<ep>/` 每段 4 次（EP76 起；之前 3 次） |
| 5. 挑選 | Breeze-ASR-25（Modal GPU，或本機 CPU）、Resemblyzer | `tools/select_takes.py` | 每段一個 `<段>.wav`、`select_log.json` |
| 6. 後製 | ffmpeg | `tools/make_podcast.py master` | `<ep>.mp3` |
| 7. 驗收 | Breeze、Resemblyzer、Gemini | `stt_check.py`、`consistency_check.py`、`measures.py`、`gemini_check.py` | `qa/`，不合格回第 4 或第 3 步 |
| 8. 交付 | — | `tools/package_episode.py` | `episode.json` 補上長度、bytes、sha256 |
| 10. Short | agent 做、使用者審、API 上傳排程 | `tools/make_short.py`、`tools/yt_upload.py` | `short.json`；成品在專案檔案 `shorts/<ep>/` |

**狀態正本**（[`docs/state.md`](state.md)，dashboard 只讀它）：工具能寫的工具自己寫，這幾步由這集的 thread 用 `tools/state.py` 寫，不用等 PR 合併：

```bash
python3 tools/state.py set epNN --stage 寫稿 --title "…" --thread <這集 thread 的 cmsg_ id> --why "開工" --by "EPNN thread"
python3 tools/state.py set epNN --stage 錄製 --why "TTS 開始" --by "EPNN thread"
python3 tools/review_html.py /mnt/project-files/episodes/epNN/epNN-review.md --thread <cmsg_ id>   # 自動寫「等試聽」並掛待辦給 Clarence
python3 tools/state.py set epNN --stage 等合併 --clear-wait --why "Clarence 說可以，PR #… 開了" --by "EPNN thread"
```

合併進 main 之後的「已排程」、上架後的「已上線」由 `tools/state_sync.py` 自己推（合併時和每小時）。

整條流程的圖：[`docs/podcast-pipeline.svg`](podcast-pipeline.svg)（2026/12/28 照 EP93–98 的實際做法更新）。

YouTube 影片版（第 9 步）見 [`docs/video.md`](video.md)；11/28 起的做法（網頁錄製、圖表重新配色）照 [`docs/video-web.md`](video-web.md)「每集的配方」。

`<ep>` 是這一集的資料夾名，例如 `ep02-harness-probe`。指令都在 repo 根目錄執行。中間檔都在 `out/`（不進 git）。

## 0. 環境（每個新容器做一次）

環境變數：`gemini_key`（或 `GEMINI_API_KEY`）。

```bash
python3 -m pip install -r requirements.txt
git clone --depth 1 https://github.com/clarencechien/twtonepoc /home/user/twtonepoc && /home/user/twtonepoc/setup.sh   # twtone（第 3 步），會下載 zhtw-mcp 並驗 SHA256
python3 -m pip install --index-url https://download.pytorch.org/whl/cpu torch
python3 -m pip install -r requirements-qa.txt
python3 -m pip install --ignore-installed pillow      # 系統的 Pillow 跟 python3.11 不相容時
python3 -m pip install "av<14"                        # faster-whisper 1.2 跟 PyAV 15 以上不相容（open() 不收 metadata_errors）
mkdir -p /home/user/models
ct2-transformers-converter --model MediaTek-Research/Breeze-ASR-25 \
  --output_dir /home/user/models/breeze-asr-25-ct2-int8 --quantization int8 \
  --copy_files tokenizer.json preprocessor_config.json   # 約 3 GB 下載、1.5 GB 結果、幾分鐘
```

- 一定用 `python3 -m pip`。模型放在別的路徑時設 `BREEZE_CT2=<路徑>`。
- **Modal（第 5、7 步的 Breeze 改在雲端 GPU 跑）**：環境變數 `modal`、`modal_secret` 是 Modal 的 token（不要印出來）。
  雲端容器要經過 HTTPS proxy 才連得到 Modal，所以要裝 proxy 支援；app 只要部署一次，改了 `tools/modal_breeze.py` 才重新部署：

  ```bash
  python3 -m pip install 'modal[api-proxy-support]'      # 少了 python-socks 會連不上
  MODAL_TOKEN_ID="$modal" MODAL_TOKEN_SECRET="$modal_secret" SSL_CERT_FILE=/root/.ccr/ca-bundle.crt \
    modal deploy tools/modal_breeze.py                    # 第一次會建 image、在 image 裡轉好 Breeze int8
  ```

  之後的指令都要帶 `SSL_CERT_FILE=/root/.ccr/ca-bundle.crt`；`transcribe_remote()` 會自己把 `modal`／`modal_secret` 對應成 Modal 要的變數。
  本機的 Breeze 轉換（上面的 `ct2-transformers-converter`）仍然要做：Modal 失敗時會退回本機跑。
- D1 的聲線 ID 在 `voices/registry.json`，語氣在 `prompts/styles.json`，`make_podcast.py` 會自動讀。
- 雲端容器抓不到 imitator 網站（Cloudflare 挑戰頁擋資料中心 IP），報告原文從 imitator repo 的 `archive/report/<slug>.html` 拿。

## 1. 選題、草稿與素材（agent 自己寫）

**開工先報到**：一開始就在專案檔案建 `/mnt/project-files/episodes/epNN/`（NN 是集數，例如 `ep52`），放一個 `epNN-review.md`，
第一行寫 `# EPNN 標題（製作中）`。工廠儀表板看這個資料夾知道有一集在做（沒 mp3＝製作中，有 mp3＝等試聽）；
做好後同一個檔案改寫成試聽稿，第一行改成 `# EPNN 標題（試聽稿 v1）`，mp3 也放這裡。
寫好試聽稿後跑 `python3 tools/review_html.py /mnt/project-files/episodes/epNN/epNN-review.md`，套成同版型的 `epNN-review.html`
（上面有播放器，稿子裡的時間點了就跳過去播；不花 token）。之後改了 .md 就再跑一次。交之前跑 `node tools/first_pass/check_player.js <epNN-review.html> <成品.mp3>`，三行都 OK 才貼。儀表板的「打開試聽稿」開的是這個 HTML。

**先找主線**（EP93 對照 EP95）：寫稿前先答得出「真的發生過哪件事」和「哪個問題要等到中段才揭曉」。清單型的報告（八個趨勢）要先挑一條主線。主線要從報告本身找，節目要講到報告的主要論點，內容約 80% 報告、20% 發揮（EP100 v1 因此重寫）。一集一次就過的完整步驟和門檻在 [`first-pass.md`](first-pass.md)。

**選題**：public 的報告，不會很快過時，有故事可講。先讀完全文，只挑 **2 到 3 個重點**（降低門檻：聽眾沒看過原文，
不追求完整），其他明說「細節在原文」或直接略過。

切成 13 到 15 段（EP83–86；早期是 8 到 10 段），每段 150 到 350 字；財經、學術題材每段 300 字內（EP06：超過 350 字的段落念得最不穩）。

**長度與好不好聽**（Clarence 定的）：

- 只出 podcast 的集數也要 **10 分鐘以上**（12/17：7 分鐘太短；影片版會加速，所以 podcast 不用為它縮短）。EP83–85 是 10.5 到 13 分鐘。
- **只靠耳朵也要聽得懂**（12/14，EP81）：多用比喻、概念少一點，不要依賴報告的圖和架構。
- **開頭用一個具體事件，中段要有轉折或人物**（12/17）：平鋪直敘的稿子他會聽到睡著。
- **像聊天、不要照本宣科**（12/9）：短句、欸、齁、生活比喻；少用「這份報告」開頭。

**結構固定**：

| 位置 | 內容 |
|---|---|
| 第一段 | **cold open**：一個鉤子直接切進痛點，不打招呼、不自我介紹（固定開場會接在後面）。標題和第一段怎麼下鉤子見 [`docs/hooks.md`](hooks.md) |
| 中間 | 正文，每段一個重點或一個例子 |
| 最後一段 | **今晚的 breakpoint**：三個帶走的重點，每個一句、只能是前面講過的；接片尾「原文連結在節目資訊欄。我是 Ping，有收到的話，回我一個 pong。下次見。」 |

### `draft.json`

```json
{
 "show": "深夜 Debug",
 "episode": "EP02 標題",
 "source": "https://imitator.ai-apps.work/r/<slug>",
 "audience": "工程師、想搞懂 AI 的人",
 "segments": [
  {"id": "s00_open",  "mood": "<全集同一個 mood>", "text": "這一段要講的內容（草稿，事實要對）"},
  {"id": "s08_outro", "mood": "<全集同一個 mood>", "text": "…"}
 ]
}
```

- **`text`** 只決定這段講什麼，不必口語；事實、人名、數字要對，因為改寫只會改說法。**誰說的要寫清楚**
  （「報告的作者做了實驗」，不是「我做了實驗」：Ping 沒有個人經歷）。
- **`mood` 全集用同一個**（EP00 試作：三段各用不同 mood，語速差了 27%，接起來像換人）。目前的版本：
  > 像深夜跟朋友聊天，有點感性但不畏縮。英文詞（Ping、pong、Claude Code、Three.js、prompt 這些）用台灣工程師平常講英文的念法自然帶過，就像台灣人講 double check 那樣
  - 不要寫「慵懶」「壓低聲音」「語速偏慢」：念得畏縮、停頓多。
  - 不要寫「篤定」「句尾俐落」「整集前後一致」這類控制型的句子：推向播音腔，台灣人聽起來偏大陸腔。
  - 「慢一點」會讓語速明顯變慢。

### 系列與上一集：`previously`、`recap`
接著上一集的話，在 `draft.json` 加：

```json
"series": "第五招 2/2（上：EP01）",
"previously": {"episode": "EP01", "title": "記住了第一招，漏掉了第五招", "summary": "一兩句：上一集講了什麼，這集跟它的關係"},
```

並在第一個正文段（cold open 之後那段）加 `"recap": true`。改寫時只有那一段會被要求開頭用「上一集……」接回去，
沒說「上一集」的候選會排最後。**用聽的，集與集的關係只能靠主持人講出來**：EP02 草稿原本寫了「上一集聊過」，
改寫時被當成多餘的話刪掉，聽眾完全聽不出 EP02 是 EP01 第五招的下集（2026-11-04）。
只回顧上一集，不預告下一集：上架順序可能會變，預告不一定成立。節目說明也寫「上一集：」「延伸收聽：」。

### `sources/<段落 id>.txt`
每段一個檔，放這段對應的原文摘錄。改寫時事實只能來自這裡，所以要涵蓋這段要講的全部事實。

### `episode.json`
先寫好 `id`、`number`、`type`（`full`）、`guid`（`debug-after-dark:ep02`，永遠不變）、`title`、`description`（show notes 格板見
`episodes/ep00-intro/script.md`）、`report_slug`、`source_url`、`voice`、`audio.file`。其餘第 8 步補。

說明欄照 [`docs/hooks.md`](hooks.md)「YouTube：說明欄」的順序寫：鉤子、章節（`00:00` 起，時間用 `python3 tools/chapters.py episodes/<ep>` 算，母帶做完再填；`qa/consistency.json` 的 `start` 少算了 ident，第二段以後早約 10 秒，不要用）、數字的出處與但書、原文與主要來源、breakpoint 與延伸收聽、AI 揭露。
另加 `youtube`：`title`（YouTube 標題，可以跟 podcast 標題不同）、`thumbnail`（兩組縮圖字，各是［白字主題, 紅底結論］）、`synthetic_content: true`（上傳時「變造或合成內容」勾是）。範例：`episodes/ep38-who-is-using/`。

範例：`episodes/ep02-harness-probe/`。

## 2. 台灣口語改寫

> **EP77 起都是 thread 手寫，不跑這一步。** 寫法照下面「Gemini 改寫不能用、要自己重寫時」和第 1 步的「長度與好不好聽」，
> 每段寫進 `rewrites/<段>.json`（`"model": "hand-written"`）再組成 `script.json`；EP84–86 的組稿腳本放在專案檔案 `episodes/epNN/work/build.py`。
> 第 3 步的檢查照做。下面是改寫工具本身的說明，要回頭用時參考。

```bash
python3 tools/rewrite_episode.py --episode episodes/<ep> --n 3 --resume
```

- 寫稿 prompt 在 `prompts/spoken_script_zh-TW.md`：每句 ≤ 20 字、每段 ≤ 1 個精確數字、不條列、素人感、台灣用字、避開大陸用語、
  Ping 不講自己的經歷、cold open 不打招呼、最後一段是 breakpoint、術語第一次出現就解釋。
- 每段三個候選，自動挑沒有大陸用語、口頭禪沒超額、數字少、句子短的那個。整集口頭禪額度在 `rewrite_episode.py` 的 `PHRASE_CAPS`。
- `--resume`：容器重啟會砍掉執行中的工作，加這個會沿用已完成的段落。
- 有自我更正（呃、我是說、應該說、啊不對、刪節號）或 cold open 打招呼的候選排最後；三個都有就再要三個，最多再兩輪（`--extra-rounds`）。2026-11-12 起 prompt 第 12、14 條不再鼓勵改口和「嘿，還醒著嗎？」，並加第 20 條；用 EP23 前 5 段實測，15 個候選的自我更正都是 0（舊版同段 3 個裡有 2 個有）。
- 2026-11-30 起 prompt 第 5 條不再要主持人加「反應、感受」（EP58–61 每集都生出「很扯」「傻眼」「玩文字遊戲」這類評語要手動刪），改成白話解釋或比喻；第 6 條的範例不再用「你猜」，第 3、13 條拿掉「重點來了」「很扯」「更扯的是」（它們本來就在避用清單）。下一集照常跑，改寫結果要看一下評語是否變少。
- 每段的三個候選同時送出，各自最多重試 3 次（proxy 偶爾斷線）。一段約 25 秒，EP11 十段 261 秒（以前一段約 70 秒）。

## 3. 檢查稿子（不能省）

```bash
python3 tools/script_lint.py episodes/<ep>/script.json
```

通過條件：每段 `mainland_words` 和 `avoid_words` 都是空的（`avoid_words` 是台灣人少講的說法，例如「有感」「商模」），`precise_numbers` 最多一個。

再跑 twtone（[`clarencechien/twtonepoc`](https://github.com/clarencechien/twtonepoc)，零 token 的繁中檢查：表層 AI 味訊號加上 zhtw-mcp 的台灣用詞與翻譯腔，門檻來自 2015–2022 的台灣同類文章）：

```bash
python3 tools/twtone_check.py episodes/<ep>/script.json      # 報告存到 episodes/<ep>/qa/twtone.md，每行標出是哪一段
```

- 「要改」區（超過台灣基準語料任何一篇，最常見的是「不是…而是」對舉）：一句一句最小改動，保留事實與限定詞，記進 `manual_edits`；在澄清誤讀的句子可以留，但同一段別連用。
- 用詞區（zhtw-mcp）：只是建議，不自動套用。像「數據→資料」「沙箱→沙盒」是教育部立場，口語節目照聽眾習慣決定。
- 翻譯腔 warning、「略過」區：不主動改。twtone 是給文章用的，Ping 的反問和「對」「嘛」這類口語是刻意的。
- 2026-11-07 回頭跑已上架的集數：EP05、EP08 各有 2 處對舉超過門檻，EP09 沒有。

接著 agent 逐段對照 `sources/<段>.txt` 讀一遍。這些錯自動檢查抓不到，都實際發生過：

| 問題 | 實例 | 怎麼改 |
|---|---|---|
| 歸屬錯 | 「其他評論者說的」寫成「Felix 說的」；作者做的實驗寫成「我做了」 | 照素材改回；Ping 用「作者」「報告」 |
| 誇大或自己加數量 | 「三處不符」寫成「根本對不上」；「遮住部分資料」寫成「蓋住一半」 | 照素材改回、刪掉數量 |
| 改口、口頭禪太多 | 十段裡九段有「我是說」「呃不對」 | 全集留 3 到 4 處 |
| 同音或聽起來像別的詞 | 季度→基督、忙人→盲人、正本→這本、時間戳→時間出；句首的「報告說」→「包括說」（EP06、EP09） | 換說法：每一季的檢討會、一群很忙的人、原文、時間戳記；「這份報告說」「報告裡說」（`script_lint.py` 的 `bare_report`） |
| 兩個字的簡稱 | EP72：「批退」兩套辨識都聽成「劈腿」、「待證」聽成「呆帳」，「特採」Clarence 聽不懂 | 說完整：整批退回、還沒證實、特別採用；非用不可時先講全稱再帶簡稱（寫稿規則第 21 條，Clarence 12/7） |
| 單字動詞「量」 | EP93：「可以量的標準」念成「亮」（四聲），應該是二聲 | 寫成「測量」；同類的多音單字也改用兩個字的常用詞（Clarence 12/28） |
| 播出年份 | EP94 在 2027/1/2 播，稿子寫「今年六月」，要改「去年六月」 | 「今年、去年、明年」逐條對播出日期（`first_pass/gate.py` 會列出來） |
| 偏大陸的用語 | 更狠的是、盲猜、坑 | 更扯的是、用猜的、要注意的地方 |
| 書面專業詞、英文術語、改口、段落太長 | EP06 第一版：段落近 400 字，超額報酬、過擬合、樣本外、edge、alpha，加上「呃我是說」；前五分鐘念得不穩、偏大陸腔、咬字聽不出詞 | 換成白話（多賺的部分、太貼合過去、沒看過的新資料），拿掉改口，每段 300 字內、每句平均 18 字內（寫稿規則第 18 條） |
| 書面詞 | 季度、推估、處方 | 換成聊天的說法 |
| 結構走樣 | cold open 打了招呼；breakpoint 加了前面沒講的事；片尾句不對 | 照第 1 步的結構改 |
| 回顧不見或講錯 | 有 `previously` 卻沒有「上一集」；EP02 的回顧寫成「Felix 漏掉的第五招」（漏掉的是轉傳的人） | 補上或照上一集的稿子改正 |
| 對真實的人語氣不當 | 「你猜他怎麼做？結果只開給一個帳號」「你猜贊助拿了多少」 | 照素材的框架敘述，不讓聽眾看笑話；當事人要求匿名就不寫名字 |

每處修改記在 `rewrites/<段>.json` 的 `manual_edits`（`{"from", "to", "reason"}`），再存回 `script.json`。

### Gemini 改寫不能用、要自己重寫時（EP60、EP61，2026-11-30）

報告型的集數，Gemini 改寫常常一次犯一整排錯：加 Ping 的情緒評語（「很扯」「很殘酷」「玩文字遊戲」）、用避用詞（你猜、重點來了、我看到這）、把推論講成確定（「全都是外包」）、拿掉數字和但書。這時整段照 `sources/` 重寫比逐句修快。
但 EP60、EP61 第一版重寫時，連口語也一起拿掉了，Clarence 試聽說「像唸稿、數字太多、聲音太硬」。兩版用同一個 TTS（Flash-Lite、D1、v5、Batch），差別只在稿子：

| | EP58（正常） | EP60 v1 | EP61 v1 | EP60 v2 | EP61 v2 |
|---|---|---|---|---|---|
| 喔、啦、嘛等語助詞（整集） | 13 | 1 | 0 | 11 | 7 |
| 問句（整集） | 16 | 8 | 11 | 15 | 14 |
| 帶單位的數字（整集） | 13 | 17 | 約 30 | 14 | 約 20，多數是約略說法 |

自己重寫時照這幾條：

- **每段 1 到 2 個數字**，其他改成約略說法（差不多一半、三成、十倍、好幾千億）。精確數字、利差、出處放說明欄。改約略說法時要對原文算一次：EP61 v2 草稿寫「利息貴一倍多」（實際是利差 2.25 到 5.5 個百分點）、「帳外比帳上多好幾倍」（實際 2.7 倍），都是查證時抓到的。
- **語助詞和問句留到 EP58 的程度**：整集約 10 個「喔、啦、嘛、齁」，每段至少一個問句或「你想想看」「對吧」這類對聽眾說話的句子。這是聊天口氣，跟 Ping 的情緒評語是兩回事：評語（很扯、很殘酷、我覺得）照樣不放。
- **專有名詞第一次出現就用一句白話解釋**（「先買後付，就是先拿東西、之後再分期付錢」），收尾可以用比喻（「多付一點利息，換一個比較乾淨的帳面」），但比喻不能加原文沒有的判斷。
- **句子接起來寫，每段 `<short pause>` 大約兩個**（EP90 起，Clarence 12/22）：只放在真的換話題的地方，其他停頓交給標點。手寫稿的停頓標記從每千字約 5 個（EP76 以前）漲到 16–19 個（EP86–89），聽起來一句一句斷開。EP89 盲聽三段，同樣用 Flash-Lite，他選少停頓的新稿兩段、平手一段；樣本小，但方向一致。
- 重寫後跑一次 `script_lint.py`，看 `particles_per_100` 和 `precise_numbers`：每段 0 個語助詞、或 `precise_numbers` 超過 2 個，就是又寫回書面稿了。


錄音前跑 `python3 tools/first_pass/gate.py x episodes/<ep>/script.json --script-only`，FAIL 是 0 才錄；還沒有 `episode.json` 時加 `--year <播出年份>`。

## 4. 生成語音

```bash
python3 tools/make_podcast.py episode --voice D1 --script episodes/<ep>/script.json --tag <ep> --takes 4
```

- **EP89 起整集用 Flash、走 Batch**（Clarence 12/22 決定）：`gemini-3.8-flash-tts` 是預設，不用帶 `--model`，補錄也一樣。EP20 盲聽 4 題他選了 3 題 Flash，說「比較穩、咬字比較正常」，Flash-Lite「有一些口齒沒有很清楚」。每集約多 NT$6。EP57–88 用的是 Flash-Lite；那些集數要補錄時照舊帶 `--model gemini-3.8-flash-lite-tts`，免得同一集混兩種模型。EP89 第二次盲聽他反而選了 Flash-Lite（三段都是），兩次加起來分不出勝負；Google 公布的評測和 Artificial Analysis 排行榜上兩者也很接近，而且都沒有單獨測中文。Clarence 12/22 看過後決定維持 Flash，力氣放在稿子。依據見 [`cost.md`](cost.md)「換回 Flash」。
- **D1** 是設計聲線 `voice_b3c8x0jsntqc`，閒置一年才會刪除。**語氣預設 v5**（`prompts/styles.json`）。
- **挑 take 時看音高離整集中位數多遠，盡量在 ±2 Hz 內**：`--pitch-align` 用重新取樣推音高，音色會跟著變。EP89 v1 推最多的兩段（−5.3、+3.7 Hz）剛好就是 Clarence 說「激動」「尖、不穩」的段落（推測的原因，沒有單獨驗證）。
- **每段念 4 次**（EP76 起；EP66–75 是 3 次）：沒有種子，每次差很多。驗收被標出的段落再用 `--only <段> --add-takes 3`（或 4）補，所以常看到 take5、take6，最多到 take9。每次都自動檢查時長，太短或太長就重念，最多重試 2 次。
- **Batch API 預設開**（12/19 Clarence 決定，EP87 起）：`--batch` 是預設，所有 take 打包成一個批次工作送出，半價（11/28 帳單驗證過；當時驗的是 Flash，Flash-Lite 的批次價第一次帳單出來要再對一次）。EP57 的 33 次約 3.5 分鐘回來，比一般呼叫慢一點；批次失敗的 take 會自動改用一般呼叫重念。趕時間或要立刻聽一兩段時加 `--no-batch`。EP73–86 都沒開。
- **全部的生成同時送**（`--parallel`，預設 6 個同時進行），每次各自做時長檢查和最多 3 次網路重試。EP11 的 30 次生成 70 秒（EP10 逐一生成約 8 分鐘）。
- 中斷後重下同一指令即可，已存在的生成檔不會重做。
- **一定要帶 `--tag <ep>`**：漏了會寫進 `out/segments/D1/`，兩集先後漏帶就會互相蓋掉同名的 take（2026-11-07 EP10、EP11 一起重錄時發生過）。
- **不要整集一次生成**當正式版：EP00 試作的一次生成比較連貫，但音高跳動多 29%、聽起來咬字抖、口音偏大陸。

## 5. 挑選

```bash
python3 tools/select_takes.py --script episodes/<ep>/script.json --segments out/segments/D1_<ep> \
  --asr breeze-cloud --consistency --neighbour
```

`--asr breeze-cloud`（2026-11-22 起，也是預設）依序試：**Colab L4 → Modal → 本機 CPU**，前一個失敗才換下一個，同一個模型和解碼設定。
Colab 那段是 `tools/colab_remote.py`：開一台 L4（沒貨就 A100）、上傳生成檔、在 VM 上轉好模型、3 條執行緒轉寫、下載結果，最後一定關機。
EP46 切 32 段（11.7 分鐘音檔）整套 2 分 28 秒（開機 8 秒、上傳 22 秒、裝套件加轉模型 57 秒、轉寫 30 秒），約 0.1 運算單元；
3 條執行緒和 1 條的轉寫文字 32/32 相同。帳號餘額看 `colab --auth=adc usage`（11/22 為 200 單元，L4 每小時 1.94）。
憑證是環境變數 `COLAB_ADC_JSON`，CLI 缺的話會自己 `uv tool install google-colab-cli`。
只想用 Modal 時用 `--asr breeze-modal`，以下是 Modal 的說明。

`--asr breeze-modal` 把轉寫送到 Modal 的 L4 GPU（`tools/modal_breeze.py`）：同一個 Breeze int8 模型、同樣的解碼設定（zh、beam 5、VAD、
時間戳超出音檔時的重試），只有裝置不同。EP10 的 30 次生成在 GPU 上重挑，10 段選中的版本跟 CPU 完全相同；挑選 79 秒，本機 22 分鐘。
每批 12 個檔同時送出，每批最多等 600 秒、失敗重試一次，還是失敗就在本機 CPU 轉寫那一批，所以網路斷了也不會丟掉整次執行。
只用本機時改 `--asr breeze`。Colab 不用 T4：11/18 那次 T4 有 3/19 段選到跟 Modal 不同的生成，見 [`docs/colab-vs-modal.md`](colab-vs-modal.md)。

**Modal 等開機（2026-11-10）**：EP16 挑選 9 分鐘，第一批在開始後 412 秒才回來，GPU 實際只算了 37 秒，其餘是在排 L4；
本機的聲紋、抖動、亮度合計約 30–44 秒，不是瓶頸，所以聲紋不搬上 Modal。現在 `gpu=["L4", "A10G", "T4"]`（排不到 L4 就用別的），
`make_podcast.py episode` 開始生成時就先 `warm_remote()` 叫醒容器，容器閒置 10 分鐘才關。EP17 挑選 1 分 16 秒，
補錄後重選 40 秒（Modal 8 秒）。`transcribe_remote` 每批會印「開始後幾秒回來、GPU 算了幾秒」，差很多就是在等開機。

依序篩選：
1. **清楚**：Breeze 盲聽錯誤率跟最好的那次差 0.012 以內。
2. **專有名詞**（`--terms`）：盲聽稿要出現同樣次數。**Breeze 會把 Ping 寫成「pin」**，所以 Ping 不要放進 `--terms`，
   改用第 7 步的 `gemini_check.py terms`。
3. **穩定**：音高跳動（`measures.py`）比最穩的那次多 0.02 半音以內。EP00：0.20 聽起來穩，0.26 聽起來抖。
4. **語速**：字／秒離整集中位數一成以內。
5. **像同一個人**：聲紋接近整集平均（差 0.015 以內）、音色重心離中位數最近的那次再加 300 Hz 以內。
6. **停頓**：長停頓最少。

另外每次生成都記 `affect`（音高範圍等）和 `affect_flag`（`excited?` = 可能太激動），**只記錄、不參與挑選**。
語氣（太淡／太激動）由 Gemini 先選、Clarence 挑戰，在最後一次挑選之後跑 `affect_judge.py apply`，見 [`docs/voice.md`](voice.md)「語氣太淡、太激動」。

最後一輪相鄰段比對（`--neighbour`）：有一次生成跟前後段更像（相似度高出 0.01 以上）就換。
選擇紀錄在 `out/segments/D1_<ep>/select_log.json`，每次生成的轉寫文字和時間戳也存在裡面（第 7 步會沿用）。
Breeze 在 CPU 上轉寫 30 次生成約 20 到 25 分鐘；用 Modal 時整個挑選 1.5 到 4 分鐘（含 GPU 開機，聲紋仍在本機算）。只改規則或只補了幾次生成時加 `--reuse`，只轉寫新的檔。

- **`--reuse` 是用檔名對轉寫**：改了稿子重新生成的段落，檔名還是 `take0`～`take2`，會拿到舊稿的轉寫。
  改稿的段落要先刪掉它的 `*.take*.wav`，並把那段從 `select_log.json` 拿掉，再生成、挑選。
- **整集音高跳動超過 0.23**（EP30、EP31 第一次混音是 0.240、0.249）：挑跳動最高的幾段各補 3 次，`select_takes.py --reuse` 之後跑 `python3 tools/steady_pick.py <ep>`：每段在音高 ±5 Hz、語速 ±10%、錯誤率離最佳 0.02 以內的版本裡挑跳動最低的，寫進 `manual_override`。它會蓋掉之前的手動指定，要重做。`tools/f0.py out/segments/D1_<ep>` 列出每次生成的音高。
- **音高不在篩選條件裡**：挑完看一下各段選中那次的中位音高，離整集中位數超過 ±6 Hz 就補生成再挑（第 7 步的 `consistency_check.py` 也會標）。
- **手動指定**：自動挑的那次有問題（例如語速慢兩成），把想要的 take 複製成 `<段>.wav`，在 `select_log.json` 那段改 `chosen`
  並寫 `manual_override` 說明原因。之後再跑 `select_takes.py` 會蓋掉，要重做一次。

**不要用 `--beam 1` 省時間**（2026-11-04 用 EP02 的 27 次生成實測）：只快 30%（832 秒對 1,182 秒；CPU 上時間主要花在編碼器，
beam 只影響解碼），但 9 段裡有 3 段選中的不同，單次錯誤率最多差 0.04，比「一樣清楚」的容忍值 0.012 大三倍。
**只重做幾段時**，用第 7 步最後的 `--only <段> --add-takes 3` 加 `--reuse`：新生成接在舊的後面，其他段的選擇和轉寫不變
（`--neighbour` 可能讓鄰段換一次，看一下輸出）。

**挑完再整集重挑一次**（EP96 起）：`python3 tools/first_pass/path_pick_pa.py out/segments/D1_<ep> '' episodes/<ep>/script.json`。上面的規則幾乎不看聲音悶不悶、停頓、跟前後段的快慢，EP93、EP97 第一版就是這樣挑到悶的開場。程式只印建議，照「手動指定」套用；都不合格就補錄。接著處理怪停頓，步驟見 [`first-pass.md`](first-pass.md) 第 3 節。

## 6. 後製

```bash
python3 tools/make_podcast.py master --voice D1 --tag <ep> --script episodes/<ep>/script.json --pitch-align --match-eq --match-edges \
  --ident show/ident/ident.flac --gap-range 0.4,1.2 --room-wet -20 --ambience show/ambience --deess 0.25 --dewhistle --tame \
  --out episodes/<ep>/<ep>.mp3
```

1. 每段調到 -20 LUFS（各段音量會差 4 到 6 dB）。
   - `--pitch-align` 音高對齊（Clarence 12/18 起）：每段的平均音高往整集中位數推，最多 6 Hz，用重新取樣做（長度不變）。
     12/28 起只推差很多的：離中位數 2.5 Hz 以內不推，超過的只推多出來的部分（`--pitch-dead-hz`）。推音高會把共振峰一起推走，
     EP94、EP98 的對照 Clarence 都選不推的。
     各段是分開生成的，平均音高會差到 8 Hz，換段時聽得出忽高忽低。EP83 盲聽兩輪：rubberband 保留共振峰的版本有「共鳴聲」，
     重新取樣的版本沒有、換段明顯比較順。紀錄在 `pitch_align.json`。固定開場不動。
2. `--match-eq` 音色匹配：每段頻譜往整集中位數拉 80%，每頻帶最多 ±6 dB，再調回 -20 LUFS。
   - `--match-edges` 頭尾對齊（Clarence 12/24，EP92 起）：每次生成的開頭都比段尾大聲約 1 dB、2.5 kHz 以上悶約 3 dB，整段平均對齊了，換段時還是會跳（EP87、EP90、EP91 量起來也一樣）。
     把每段頭尾約 14 秒慢慢拉回那段自己的平均，中間不動。EP92 接縫落差：音量 1.7 → 0.5 dB，2.5–6 kHz 3.7 → 1.5 dB（同一段裡面的自然起伏是 1.0 和 2.4 dB）。
     紀錄在 `edge_match.json`；只量不改用 `python3 tools/edge_match.py report <norm 資料夾>`。
3. 順序：片頭音效 → 第一段（cold open）→ **固定開場**（`show/ident/ident.flac`，每集同一個音檔，不做音色匹配）→ 其餘各段 → 片尾音效，
   段與段之間 0.6 秒（ttspoc 版的這個停頓從來沒插進去，這裡已修）；EP66 起 `--gap-range 0.4,1.2`，每次換段停 0.4 到 1.2 秒，照集數固定亂數。
4. 空間感與環境音（EP66 起，`--room-wet -20`、`--ambience`）：先加一點小房間殘響，再鋪很小聲的房間底噪，加上 4 次停頓裡的鍵盤或杯子聲，見 [`docs/ambience.md`](ambience.md)。
5. 整集：高通、輕壓縮、-16 LUFS、128 kbps 單聲道 mp3，ID3 寫上 AI 合成聲音的揭露。
6. 去齒音、削口哨（EP68 起，`--deess 0.25 --dewhistle`）：ㄙㄘㄕ 太尖的地方 loudnorm 之後輕輕壓一下；ㄕ、ㄙ 裡像吹口哨的窄頻單音（2.9–4.5 kHz）在最後削掉，寫 `qa/dewhistle.json`。EP70 起削口哨門檻 25 → 20 dB，並加 `--tame`：ㄑㄙㄕㄐ 的高頻跟母音一樣大聲時壓下來（最多 8 dB），寫 `qa/tame.json`（Clarence 12/3：「之後齒音跟口哨音都要處理」）。見 [`docs/ambience.md`](ambience.md)「尖音、口哨與其他怪音」。

## 7. 驗收

```bash
python3 tools/stt_check.py --asr breeze-cloud --from-select --script episodes/<ep>/script.json \
  --segments out/segments/D1_<ep> --out episodes/<ep>/qa/stt_check.json
python3 tools/consistency_check.py --script episodes/<ep>/script.json \
  --segments out/master/norm_D1_<ep> --out episodes/<ep>/qa/consistency.json
python3 tools/measures.py wobble episodes/<ep>/<ep>.mp3 --skip 3.6 --tail 3.6
python3 tools/sibilance.py episodes/<ep>/<ep>.mp3 --out episodes/<ep>/qa/sibilance.json
python3 tools/artifact_check.py out/segments/D1_<ep> --out episodes/<ep>/qa/artifacts.json
python3 tools/gemini_check.py terms --segments out/segments/D1_<ep> --script episodes/<ep>/script.json --terms Ping,pong
python3 tools/first_pass/gate.py out/segments/D1_<ep> episodes/<ep>/script.json --mp3 episodes/<ep>/<ep>.mp3 \
  --pitch episodes/<ep>/qa/pitch_align.json    # FAIL 0 才交稿；它不看聲紋，consistency_check 也要過
```

- `--from-select`：Breeze 那一半直接沿用第 5 步存下的選中那次的轉寫，不再轉寫一次；只有 Gemini 那一半要跑。
  Gemini 轉寫各段同時送（6 個），每段最多重試 3 次，回空白就記成 `"empty": true` 繼續（EP10 的 oh F moment 那段三次都回空白），不會讓整個檢查中斷。
- 六個檢查彼此獨立，可以同時跑。EP11 的驗收 85 秒（EP10 本機約 9 分鐘）。

| 檢查 | 通過 |
|---|---|
| Breeze 盲聽錯誤率，各段平均 | 3.5% 以下（EP01 3.0%） |
| 兩套辨識都聽錯的內容詞 | 0 處 |
| `consistency_check.py` | 全部段落在範圍內：相鄰段聲紋 ≥ 0.93、**跟整集 ≥ 0.96**、音高 ±6 Hz、音色重心 ±350 Hz、響度 ±1 dB、**接縫亮度 ±400 Hz、語速 ±10%** |
| 整集音高跳動 | 0.23 半音以下（EP00 定稿 0.20；聽起來抖的那版 0.26） |
| 尖音、口哨（`sibilance.py`，成品） | 沒有警告：尖度 > +3 dB 的格數 ≤ 200、最尖 ≤ +9 dB、口哨 ≤ 10 格、0 個削峰、true peak ≤ -1.0 dBFS（EP66 加 `--deess --dewhistle` 後 20 格、+4.3、口哨 0）。有警告就到列出的時間點聽 |
| 怪音（`artifact_check.py`，各段） | 沒有段被標：持續單音（金屬聲）≤ 12 dB、停頓嘶嘶聲 ≤ -45 dB、段尾雜音 ≤ 15 dB。口哨只記格數不標：master `--dewhistle` 每次都削，不用為口哨換 take 或重念；成品再由 `sibilance.py` 確認 ≤ 10 格。其他三種被標就換 take 或重念那段 |
| Ping／pong | `gemini_check.py terms` 判為英文念法（粗篩，人耳為準） |

- **跟整集 < 0.96**（EP85，12/18）：Clarence 聽 s01（0.960）、s09（0.949）說「聲音的本質不一樣了，是感冒了嗎」。那段補 4 個 take，挑跟其他已選段落聲紋最像的那個（EP85 補完是 0.990、0.983）。12/19 起 `consistency_check.py` 會直接標出來；EP76–85 上架版每段都在 0.97 以上。
- **兩邊都錯**：念不清楚或用字有問題，回第 3 步改稿或第 4 步重念。
- **只有 Breeze 標**：常是英文詞拼錯（Claude、Three.js、Ping→pin）；中文內容詞到標註時間點聽一下。
- **只有 Gemini 標**：Gemini 常把「二零二六」聽成「二零二四」。
- **數字的寫法不算錯**：Breeze 會寫成 `1,500 萬`、`3.8％`、`2500 萬`。`stt_check.norm` 2026-11-13 起把 ％、小數、後面接萬／億／塊／元／倍／次的四五位數照念法換回中文（其他四位數仍當年份逐字念）。EP24 數字很多，改之前 Breeze 5.9%、Gemini 1.5%，改之後 1.6%。
- **用聽的會被聽錯的說法**（EP24，兩套辨識三次生成都錯）：「打平」→打拼、「五、六萬」→5 600 萬、「兩到五百萬」→2 到 500 萬、「近似」→淨死、「壞一級」→換一級。改成「差不多」「至少五萬」「兩百到五百萬」「模擬」「變差一級」。

不合格的段補生成，再挑選和後製：

```bash
python3 tools/make_podcast.py episode --voice D1 --script episodes/<ep>/script.json --tag <ep> --only <段> --add-takes 3
python3 tools/select_takes.py --script episodes/<ep>/script.json --segments out/segments/D1_<ep> --asr breeze-cloud --consistency --neighbour --reuse
```

**自動檢查都不能判斷口音**：Gemini 評審判斷台灣腔與大陸腔跟台灣母語者相反。口音、磁性、整體感覺只能人耳。

## 8. 交付

把 `select_log.json`、`out/master/norm_D1_<ep>/levels.json`、`pitch_align.json`、`match_eq.json`、`gaps.json`（換段停頓，`chapters.py` 會讀）複製到 `episodes/<ep>/qa/`，`out/segments/D1_<ep>/log.json` 複製成 `episodes/<ep>/qa/tts_log.json`，然後：

```bash
python3 tools/package_episode.py episodes/<ep>
python3 tools/match_voice.py track episodes/<ep>   # 聲紋跟參考錄音比，寫 episodes/<ep>/qa/voice_drift.json
```

補上 `episode.json` 的長度、bytes、sha256、響度（RSS 的 `<enclosure length>` 要跟檔案完全一致），以及實際回應的 TTS 模型（`voice.model_served`）。如果 package_episode 警告模型不一樣，或 track 標出「voice changed?」，先照 [`docs/voice.md`](voice.md) 處理，再交付。進度寫在 `episodes/<ep>/progress.json`（試聽、影片版、Short、備註，欄位見 `tools/progress.py`；`python3 tools/progress.py` 看全部）。開 PR 給人審：稿子（關卡 A）與成品（關卡 B）。

**每集的 PR 只動 `episodes/<ep>/`**。兩集常常同時做，兩個 PR 只要改到同一個共用檔（以前是 `docs/report-candidates.md` 的製作中表和 `voices/drift.json`），後合的那個一定衝突。所以進度、聲紋、QA 都寫在那一集自己的資料夾，彙整的表用腳本現算。`git diff --name-only origin/main` 出現 `episodes/<ep>/` 以外的檔案，就拆成另一個 PR。

**工廠儀表板會自己更新**：狀態以 `state` 分支的狀態檔為準（見上面「狀態正本」和 [`docs/state.md`](state.md)）。PR 開、關、合併到 main 時，GitHub Action（`.github/workflows/factory-state.yml`）會重算 `dashboard-data` 分支的 `repo.json`（集數標題、排程表、實驗），12/14 起每 4 小時的重算改成每天 08:05 一次一致性檢查，不用手動跑。儀表板讀不到 GitHub（Clarence 的 GitHub 連接器失敗）時才用專案檔案的備份 `factory/repo.json` 和 `factory/view.json`，頁面頂端會寫「⚠ 讀不到 GitHub，顯示專案資料夾 X/X HH:MM 的備份」。備份要更新就把 `dashboard-data` 分支的兩個檔案原樣複製過去：`git fetch origin dashboard-data && git show origin/dashboard-data:repo.json > /mnt/project-files/factory/repo.json && git show origin/dashboard-data:view.json > /mnt/project-files/factory/view.json`（幾秒、不花 token）。

## 10. Short（長片公開後）

細節見 [`docs/video.md`](video.md)「Shorts」。

1. `python3 tools/make_short.py episodes/<ep> --align` 拿 cold open 的逐字時間，寫 `episodes/<ep>/short.json`（範例 EP24–27）。字幕照 `script.json`；母帶念的跟稿子不一樣時照母帶寫，並請使用者確認（EP24「租一間」）。
2. `--previews` 出預覽，給使用者看預覽總表；確認後出 mp4，再用 `--cover` 出封面。
   出 mp4 後跑畫面檢查：`python3 tools/visual_check.py shorts/<ep>/<ep>-short.mp4 --text episodes/<ep>/short.json --episode <ep>`
   （國字數字、製作痕跡、文字重疊、豆腐字、簡體字；做法和門檻見 [`docs/video-web.md`](video-web.md) 第 5b 步）。flag 寫進給使用者的訊息。
3. 在專案檔案 `shorts/<ep>/` 放 mp4、srt、封面、`<ep>-short.md` 上架清單：三個標題選項、說明欄（第一行放長片網址）、「變造或合成內容」勾是、「相關影片」選長片、排程時間。
4. 使用者同意上架清單後，用 API 上傳並排程，**每天一支、台北時間 20:00**（API 稽核 11/20 結案，`private` + `publishAt` 實測可排程）：
   ```bash
   python3 tools/yt_upload.py --video <ep>-short.mp4 --title "…" --description-file <說明欄.txt> \
     --privacy private --publish-at 2026-12-01T20:00:00+08:00 --channel UCet7D-lLR3LKQY0NeMjYxoA
   ```
   不加 `--playlist`（Short 不進 podcast 播放清單）；`--captions` 要等權限加了 `youtube.force-ssl`（字幕已燒進畫面，可省）。
   上傳後讀回 `uploadStatus: processed`、`privacyStatus: private`、`publishAt`（20:00 台北 = 12:00Z）、沒有 `rejectionReason`／`failureReason`、不在播放清單。
   「相關影片」API 沒有欄位，請使用者在工作室選長片（約 30 秒，可選）；第一次用 API 上傳時，也請使用者確認合成內容標示和封面。
   之後要改成 commit 就由 Action 上傳，規劃見 [`docs/publish.md`](publish.md)。
5. 約 7 天後看成效，只看自然流量。

## 不要做的事

- 不要讓 Gemini 評審判斷台灣口音。
- 不要複製或模仿真人的聲音。
- 不要把稿子寫成一句一行：TTS 會在每個換行停頓。
- 不要只看清晰度挑選：會挑到停頓多、或聽起來抖的那次（EP00 第二版就是這樣挑錯的）。
- 不要加重壓縮：氣音和齒音會變亮。
- 不要每段用不同的 mood：語速和語調會在接縫換檔，音色匹配救不回來。

## 時間與費用（一集約 7 到 9 分鐘）

> 現在一集 11 到 13 分鐘、13 到 15 段、每段 4 個 take、稿子手寫：Gemini 約 US$1.2–1.5（配音約 0.9、驗收 0.3–0.6，12/17–19 的 `usage.jsonl` 粗估）；EP87 起配音走 Batch 半價，配音約降到 0.45。下表是 EP10、EP11 當時量的，留著看速度怎麼變快。

| 步驟 | 以前（EP10，逐一、本機） | 現在（EP11，同時送、Modal） | 費用（2026 年底前） |
|---|---|---|---|
| 2. 改寫，10 段各 3 候選 | 約 10 分鐘 | 261 秒 | 約 0.35 美元 |
| 4. 生成，30 次 | 約 8 分鐘 | 70 秒 | 約 0.35 美元 |
| 5. 挑選，Breeze | 22 分鐘（CPU） | 93 秒（L4 GPU） | Modal 按秒計費，每集 GPU 只開一兩分鐘 |
| 6. 後製 | 約 1 分鐘 | 36 秒 | 0 |
| 7. 驗收 | 約 9 分鐘 | 85 秒 | 約 0.06 美元 |
| 合計 | 約 50 分鐘 | 約 9 分鐘 | 約 0.8 美元，2027 年起約 1.6 美元，加 Modal |

加上第 1、3 步 agent 自己的寫稿和核對時間，以及補生成、重挑的回合（每回合約 2 到 4 分鐘）。
以前慢在三件事：生成和改寫一個一個等、Breeze 在 4 核 CPU 上轉寫、驗收又把選中的那次轉寫一遍。
實際用量和各步驟的替代 API 見 [`cost.md`](cost.md)（2026-11-26）。
Modal 費用以 Modal 後台帳單為準。EP02 的實際數字見 `episodes/ep02-harness-probe/README.md`。

## 替代方案

- **整集一次生成**：沒有接縫，但 EP00 試作偏抖、口音偏掉，只當候選。
- **ElevenLabs Hardy**：最清楚，但長停頓是 D1 的兩倍。`tools/elevenlabs_tts.py episode --voice HARDY`。
