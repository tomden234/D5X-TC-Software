const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']}); const p = await b.newPage({viewport:{width:1280,height:720}});
  const errs=[]; p.on('pageerror', e=>errs.push(String(e)));
  await p.goto('http://127.0.0.1:8768/', {waitUntil:'load'}); await p.waitForTimeout(3000);
  const t0=Date.now(); await p.evaluate(()=>fetch('/phantom/replay?name=maske.gcode&x=20',{method:'POST'}));
  const log=[];
  for (let i=0;i<40;i++){ const r=await p.evaluate(()=>({n: part.n, key: tl && tl.key, dur: tl && Math.round(tl.duration)})); log.push([((Date.now()-t0)/1000).toFixed(1), r.n, (r.key||'').slice(0,12)+(r.key||'').slice(-6), r.dur]); if (r.key && r.key.startsWith('wiedergabe') && !r.key.endsWith('#teil') && r.n>1e6) break; await p.waitForTimeout(500); }
  console.log(JSON.stringify(log.filter((x,i)=>i%3==0||i==log.length-1))); console.log('errors', errs.length, errs.slice(0,3));
  await p.screenshot({path:'/mnt/project-files/twin_zeitraffer_2112/wiedergabe_teile.png'});
  await fetch('http://127.0.0.1:8768/phantom/replay/stop',{method:'POST'}); await b.close();
})();
