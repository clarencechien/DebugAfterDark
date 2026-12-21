# 方格子電子報（深夜 Debug 沙龍）

2026-12-21 起。Clarence 決定先在方格子開沙龍，**先免費、之後再開付費**，**每週一篇**（YouTube 照舊日更）。比較與理由見評估文件 https://claude.ai/artifact/6qHwtUnPC9NJadad83amwb 。

## 定位

- 沙龍名稱「深夜 Debug」。簡介：新聞看完了，然後呢？每週挑一個 AI、科技或錢的問題，用數據 debug 一遍，給一個有立場的結論。研究由 AI 協助，資料來源全部公開。只解說，不報明牌。
- 讀者：在意錢的上班族（跟頻道核心觀眾一樣，見 strategy.md）。
- imitator 報告維持公開，當資料庫和導流。付費內容（之後）另外寫，只放方格子：串讀幾份報告的結論、舊報告對帳、研究筆記。

## 文章寫法（Clarence 12/21 定）

一篇約 900–1,200 字，素材是 imitator 報告，不是 podcast 稿。

1. **衝突開頭**：先引一句大家相信的說法或一個看得到的現象，再用數據翻過來，最後丟出讀者會想問的問題。標題也要有衝突。
2. **數字和 2 張圖**：圖從報告的 `figure` 截（見下）。
3. **讀者帶得走的判斷方法**：「下次看到 X，先問三個問題」這類，讀者不點連結也有收穫。
4. **連結縮成文末一行**，分隔線隔開；最後一行放免責（只解說、不是建議）、AI 協助、查詢日，講到 Anthropic 要加利益揭露。

不要：照報告章節順序摘要（會變成引流文）、直接貼 podcast 稿（口語）、每集都發。錢的題目只解說不建議。

## 上架流程（只存草稿，發佈由 Clarence 按）

腳本在 `tools/vocus/`，需要雲端環境變數 `VOCUS_EMAIL`、`VOCUS_PASSWORD`（新 session 才讀得到）。

```bash
node tools/vocus/login.js                 # 登入，cookie 存到 ~/.vocus-state.json（不要 commit）
node tools/vocus/new-draft.js             # 開新草稿，印出 https://vocus.cc/new-editor/<id>
cd <放 article.html 和 fig1.png… 的資料夾>
node /path/to/tools/vocus/draft.js <草稿網址> "<標題>" article.html
```

- `article.html` 用 `[[FIG1]]`、`[[FIG2]]` 標圖的位置，圖檔是同資料夾的 `fig1.png`、`fig2.png`。
- draft.js 清空草稿，整篇 HTML 一次貼進編輯器（Lexical，標題、粗體、清單、連結、分隔線都保留），再由 imgs.js 把佔位段落換成圖（編輯器「+ → 圖片」上傳到 images.vocus.cc），最後刪掉圖下多出的空段落。
- 佔位字不能用 `@`（會觸發提及）。
- 雲端 headless 看草稿時圖會顯示「圖片來源已失效」：是瀏覽器 ORB 擋顯示，圖其實有上傳，Clarence 那邊看得到。
- 截圖：在報告頁隱藏 `position: fixed/sticky` 元素和 `figure details`，`deviceScaleFactor: 2` 截 `figure` 元素。
- 發佈設定（沙龍、免費／付費、標籤、封面）由 Clarence 在「準備發佈」裡設。

## 狀態

狀態檔用 `nlNN`（種類 article），階段：寫稿 → 草稿已上傳 → 已排程 → 已上線（或擱置）。從「草稿已上傳」起要 `url`，「已排程」再要 `publishAt`。另外記 `title`、`source`（imitator slug）、`episode`。預計發佈日也寫在 `publishAt`（dashboard 讀這一欄），Clarence 在方格子排程後再把階段改成「已排程」。等 Clarence 按發佈時用 `--wait clarence`。

```bash
python3 tools/state.py set nl02 --stage 草稿已上傳 --set url=https://vocus.cc/new-editor/<id> \
  --set title="…" --set source=<slug> --set publishAt=2026-12-29T20:00:00+08:00 --why "草稿上傳" --by "電子報 thread" \
  --wait clarence --what "看草稿、按發佈" --where "方格子草稿" --say "第 2 篇草稿好了"
```
