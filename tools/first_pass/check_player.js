// 交試聽頁前：確認播放器看得到、按時間能播。usage: node check_player.js <index.html 或 epNN-review.html> <成品.mp3>
// 模擬三種打開方式：放在框裡（claude.ai 的試聽頁）、讀不到音檔、工廠儀表板（srcdoc 框，由外層播放）。
// 測試用的 Chromium 不能解 mp3，所以音檔先轉成 ogg 再送；mp3 有沒有真的上傳要另外用 list_files 確認。
const {chromium}=require('playwright'),fs=require('fs'),os=require('os'),path=require('path'),{execFileSync}=require('child_process');
(async()=>{
  const [page,mp3]=process.argv.slice(2),html=fs.readFileSync(page,'utf8'),dir=fs.mkdtempSync(path.join(os.tmpdir(),'player-')),ogg=path.join(dir,'a.ogg');
  execFileSync('ffmpeg',['-v','error','-i',mp3,'-ac','1','-c:a','libopus','-b:a','24k',ogg]); const audio=fs.readFileSync(ogg);
  const src=(html.match(/<audio[^>]*\ssrc="([^"]+)"/)||[])[1]; let bad=0;
  const say=(ok,name,info)=>{ if(!ok) bad++; console.log(ok?'OK  ':'FAIL',name,JSON.stringify(info)); };
  if(!src){ say(false,'頁面裡沒有接音檔的播放器',null); process.exit(1); }
  const b=await chromium.launch();
  await Promise.all(['ok','404','dashboard'].map(async mode=>{
    const p=await b.newPage();
    const outer=mode==='dashboard'
      ? `<audio id="v" src="/outer.ogg"></audio><iframe id="f" sandbox="allow-scripts" width=900 height=600></iframe><script>var f=document.getElementById('f'),v=document.getElementById('v');addEventListener('message',e=>{if(e.source===f.contentWindow&&e.data&&e.data.type==='review-seek'){v.currentTime=e.data.t;v.play()}});fetch('/page.html').then(r=>r.text()).then(t=>f.srcdoc=t)</script>`
      : '<iframe id="f" sandbox="allow-scripts" src="/page.html" width=900 height=600></iframe>';
    await p.route('**/*',r=>{ const u=decodeURIComponent(new URL(r.request().url()).pathname);
      if(u==='/wrap') return r.fulfill({contentType:'text/html; charset=utf-8',body:outer});
      if(u==='/page.html') return r.fulfill({contentType:'text/html; charset=utf-8',body:html});
      if(u==='/outer.ogg'||(mode==='ok'&&u.endsWith('/'+src.split('/').pop()))) return r.fulfill({contentType:'audio/ogg',headers:{'accept-ranges':'bytes'},body:audio});
      return r.fulfill({status:404,body:''}); });
    await p.goto('http://player.test/wrap'); await p.waitForTimeout(2500);
    const f=await (await p.$('#f')).contentFrame(), q=()=>f.evaluate(()=>{ const a=document.getElementById('player'),h=document.querySelector('#bar .hint'); return {visible:!!a&&a.getBoundingClientRect().height>0,ready:a?a.readyState:null,t:a?a.currentTime:null,playing:!!a&&!a.paused,hint:h?h.textContent:null}; });
    const before=await q(), ts=f.locator('button.ts').nth(1), want=Number(await ts.getAttribute('data-t')); await ts.click(); await p.waitForTimeout(1200); const s=await q();
    if(mode==='ok') say(before.visible&&s.playing&&s.t>=want,'試聽頁：看得到、點時間會播',{want,...s});
    if(mode==='404') say(!s.visible&&!!s.hint,'讀不到音檔：有文字說明',s);
    if(mode==='dashboard'){ const v=await p.evaluate(()=>({t:document.getElementById('v').currentTime,playing:!document.getElementById('v').paused})); say(!s.visible&&v.playing&&v.t>=want,'儀表板：外層播放器會跳到那裡播',{want,...v}); }
  }));
  await b.close(); fs.rmSync(dir,{recursive:true}); process.exit(bad?1:0);
})();
