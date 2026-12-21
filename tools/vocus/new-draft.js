// 在方格子開一篇新文章草稿，印出草稿網址（https://vocus.cc/new-editor/<id>）。用法：node tools/vocus/new-draft.js
const { chromium } = require('playwright');
const STATE = process.env.VOCUS_STATE || require('path').join(require('os').homedir(), '.vocus-state.json');
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ locale: 'zh-TW', viewport: { width: 1280, height: 900 }, storageState: STATE });
  const p = await ctx.newPage();
  await p.goto('https://vocus.cc/creatordesk', { waitUntil: 'domcontentloaded' });
  await p.waitForTimeout(4000);
  await p.mouse.click(997, 283);          // 關掉「用 App 創作」的彈窗
  await p.waitForTimeout(1500);
  await p.getByText('完整的編輯功能').click({ force: true }).catch(() => p.mouse.click(750, 580));
  await p.waitForURL(/new-editor\//, { timeout: 20000 });
  console.log(p.url());
  await b.close();
})();
