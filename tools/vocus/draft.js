// 把 article.html 整篇貼進方格子草稿，再補圖（呼叫 imgs.js）。只存草稿，不發佈。說明見 docs/newsletter.md。
// 用法（在放 article.html、fig1.png 的資料夾執行）：node tools/vocus/draft.js <草稿網址> "<標題>" article.html
const { chromium } = require('playwright');
const STATE = process.env.VOCUS_STATE || require('path').join(require('os').homedir(), '.vocus-state.json');  // 登入 cookie，不要 commit
const fs = require('fs');
const [,, draftUrl, title, htmlFile] = process.argv;
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ locale: 'zh-TW', viewport: {width: 1280, height: 1000}, storageState: STATE });
  const p = await ctx.newPage();
  await p.goto(draftUrl, { waitUntil: 'domcontentloaded' }); await p.waitForTimeout(6000);
  await p.fill('textarea[placeholder="請輸入文章名稱"]', title);
  const ed = p.locator('.ContentEditable__root');
  await ed.click(); await p.keyboard.press('Control+A'); await p.keyboard.press('Delete'); await p.waitForTimeout(1000);
  // also remove leftover decorator (image) blocks
  for (let i=0;i<5;i++) { const n = await p.$$eval('.ContentEditable__root > *', e=>e.length); if (n<=1) break; await ed.click(); await p.keyboard.press('Control+A'); await p.keyboard.press('Delete'); await p.waitForTimeout(800); }
  let html = fs.readFileSync(htmlFile, 'utf8').replace(/\[\[(FIG\d)\]\]/g, '<p>【$1】</p>');
  await ed.evaluate((el, html) => {
    const dt = new DataTransfer(); dt.setData('text/html', html); dt.setData('text/plain', html.replace(/<[^>]+>/g,''));
    el.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
  }, html);
  await p.waitForTimeout(2000);
  await p.waitForTimeout(4000);
  await b.close();
  require('child_process').execFileSync(process.execPath, [__dirname + '/imgs.js', draftUrl, ...(html.match(/【FIG\d】/g)||[]).map(f=>f.replace(/[【】]/g,''))], {stdio:'inherit', cwd: process.cwd()});
})();
