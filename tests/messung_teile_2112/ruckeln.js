// Ruckeln: Bildabstände (requestAnimationFrame) der Twin-Seite ab Druckstart, großer Auftrag, Tempo 5.
const { chromium } = require('playwright');
const [port, label] = [process.argv[2], process.argv[3]];
const post = u => fetch(u, {method: 'POST'});
(async () => {
  const b = await chromium.launch({args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader']});
  const p = await b.newPage({viewport: {width: 1280, height: 720}});
  const errs = []; p.on('pageerror', e => errs.push(String(e)));
  await post('http://127.0.0.1/printer/print/cancel'); await new Promise(r => setTimeout(r, 3000));
  await p.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'load'}); await p.waitForTimeout(4000);
  await p.evaluate(() => { window.__f = []; const f = t => { window.__f.push(t); requestAnimationFrame(f); }; requestAnimationFrame(f); });
  await post('http://127.0.0.1/printer/print/start?filename=maske.gcode');
  await p.waitForTimeout(2000); const sp = await (await post(`http://127.0.0.1:${port}/phantom/speed?x=5`)).json();
  await p.waitForTimeout(58000);
  const f = await p.evaluate(() => window.__f);
  const d = f.slice(1).map((t, i) => t - f[i]).sort((a, b) => a - b);
  const q = k => Math.round(d[Math.floor(k * (d.length - 1))]);
  const out = {label, speed: sp, bilder: d.length, bilder_s: +(d.length / ((f[f.length - 1] - f[0]) / 1000)).toFixed(1), median_ms: q(.5), p95_ms: q(.95),
    max_ms: Math.round(d[d.length - 1]), ueber_100ms: d.filter(x => x > 100).length, ueber_250ms: d.filter(x => x > 250).length, fehler: errs.slice(0, 3)};
  await p.screenshot({path: `/mnt/project-files/twin_zeitraffer_2112/ruckeln_${label}.png`});
  console.log(JSON.stringify(out));
  await post('http://127.0.0.1/printer/print/cancel'); await b.close();
})();
