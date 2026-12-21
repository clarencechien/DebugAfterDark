// 用環境變數 VOCUS_EMAIL / VOCUS_PASSWORD 登入方格子，把登入狀態存到 VOCUS_STATE（預設 ~/.vocus-state.json）。
// 那個檔案是登入 cookie：不要 commit、不要放進 project files。用法：node tools/vocus/login.js
const { chromium } = require('playwright');
const fs = require('fs');
const STATE = process.env.VOCUS_STATE || require('path').join(require('os').homedir(), '.vocus-state.json');
(async () => {
  if (!process.env.VOCUS_EMAIL || !process.env.VOCUS_PASSWORD) { console.error('缺 VOCUS_EMAIL / VOCUS_PASSWORD'); process.exit(2); }
  const b = await chromium.launch();
  const ctx = await b.newContext({ locale: 'zh-TW', viewport: { width: 1280, height: 900 } });
  const p = await ctx.newPage();
  await p.goto('https://vocus.cc/login', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await p.waitForTimeout(3000);
  await p.fill('input[placeholder="常用 Email"]', process.env.VOCUS_EMAIL);
  await p.fill('input[type=password]', process.env.VOCUS_PASSWORD);
  await p.click('button:has-text("登入") >> nth=-1');
  await p.waitForTimeout(8000);
  if (p.url().includes('/login')) { console.error('登入失敗（可能有驗證碼）'); await b.close(); process.exit(1); }
  await ctx.storageState({ path: STATE });
  fs.chmodSync(STATE, 0o600);
  console.log('已登入，狀態存在', STATE);
  await b.close();
})();
