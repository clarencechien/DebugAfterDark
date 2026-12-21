// 把草稿裡的【FIG1】佔位段落換成同資料夾的 fig1.png（編輯器「+ → 圖片」上傳），再刪掉圖下的空段落。由 draft.js 呼叫。
const { chromium } = require('playwright');
const STATE = process.env.VOCUS_STATE || require('path').join(require('os').homedir(), '.vocus-state.json');  // 登入 cookie，不要 commit
const [,, draftUrl, ...figs] = process.argv;
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ locale: 'zh-TW', viewport: {width: 1280, height: 1000}, storageState: STATE });
  const p = await ctx.newPage();
  await p.goto(draftUrl, { waitUntil: 'domcontentloaded' }); await p.waitForTimeout(6000);
  for (const fig of figs) {
    const ok = await p.evaluate((fig) => {
      const ps = [...document.querySelectorAll('.ContentEditable__root p')].filter(e => e.innerText.includes('【'+fig+'】'));
      if (!ps.length) return false;
      const el = ps[0]; el.scrollIntoView({block:'center'});
      document.querySelector('.ContentEditable__root').focus();
      const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); let t, last; while ((t = w.nextNode())) last = t;
      const s = window.getSelection(); s.removeAllRanges(); const r = document.createRange(); r.selectNodeContents(last); s.addRange(r);
      return true;
    }, fig);
    console.log(fig, ok); if (!ok) continue;
    await p.waitForTimeout(500); await p.keyboard.press('Backspace'); await p.waitForTimeout(600);
    await p.mouse.click(438,84); await p.waitForTimeout(1000);
    await p.mouse.click(451,131); await p.waitForTimeout(1500);
    await p.setInputFiles('input[type=file] >> nth=0', fig.toLowerCase() + '.png', {timeout: 15000});
    await p.waitForResponse(r => r.url().includes('/api/imgs'), {timeout: 30000});
    await p.waitForTimeout(1500);
    await p.getByRole('button', { name: '確認' }).click();
    await p.waitForTimeout(3000);
  }
  // 圖片下面會多一個空段落，刪掉
  for (let i = 0; i < 10; i++) {
    const done = await p.evaluate(() => {
      const kids = [...document.querySelectorAll('.ContentEditable__root > *')];
      const j = kids.findIndex((k, j) => k.tagName === 'P' && !k.innerText.trim() && kids[j - 1] && kids[j - 1].tagName === 'DIV' && kids[j + 1]);
      if (j < 0) return true;
      const n = kids[j + 1]; document.querySelector('.ContentEditable__root').focus();
      const t = document.createTreeWalker(n, NodeFilter.SHOW_TEXT).nextNode(); if (!t) return true;
      const r = document.createRange(); r.setStart(t, 0); r.collapse(true); const s = getSelection(); s.removeAllRanges(); s.addRange(r);
      return false;
    });
    if (done) break;
    await p.waitForTimeout(300); await p.keyboard.press('Backspace'); await p.waitForTimeout(800);
  }
  await p.waitForTimeout(5000);
  console.log(JSON.stringify(await p.$$eval('.ContentEditable__root > *', es => es.map(e => e.tagName==='DIV' ? '[IMG]' : e.tagName+':'+e.innerText.slice(0,10)))));
  await b.close();
})();
