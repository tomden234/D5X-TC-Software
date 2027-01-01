// Bremse und Geber bei warmer Kammer (gestartet mit APP_TEST=warm_test.js python app.py): node warm_test.js <Bildordner>
const {chromium} = require('playwright');
const out = process.argv[2], t0 = Date.now(), log = s => console.log(((Date.now() - t0) / 1000).toFixed(0).padStart(4) + ' s  ' + s);
const check = (ok, s) => { if (!ok) throw new Error(s); log('ok: ' + s); };
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({viewport: {width: 1100, height: 1000}, acceptDownloads: true});
  const bad = []; page.on('pageerror', e => bad.push(String(e)));
  const send = s => page.evaluate(s => post('printer/gcode/script?script=' + encodeURIComponent(s)), s);
  const val = p => page.evaluate(p => 'ABC'.split('').map(n => AB.werte[p + '_' + n]?.v), p);
  const idle = async () => { await page.waitForTimeout(900); await page.waitForFunction(() => !busy && !machineBusy() && P.webhooks?.state === 'ready', null, {timeout: 60000}); };
  const start = async t => { await page.click(`[data-ab="warm ${t}"]`); await page.click('#modal [data-a="1"]'); };
  const seen = (k, t) => page.waitForFunction(([k, t]) => (AB.gesehen[k] || 0) > t, [k, t], {timeout: 200000});
  await page.goto('http://127.0.0.1:8088/#Abnahme'); await page.waitForSelector('#ab .abnoz'); await idle();
  await page.fill('[data-abhead="name"]', 'Test Person'); await page.keyboard.press('Tab');
  await start('bremse'); await page.waitForTimeout(800);
  check((await page.textContent('body')).includes('Die Kammer hat erst') && (await val('b'))[0] === undefined, 'kalte Kammer: startet nicht'); await idle();

  // the simulated chamber stays cold here: only the limit is lowered, the sheet shows the real reading
  await send('SET_GCODE_VARIABLE MACRO=DX_WARMTEST VARIABLE=kammer_min VALUE=0');
  await start('bremse'); await page.waitForFunction(() => P.d5x_sicherheit?.aktiv?.test === 'warm', null, {timeout: 60000}); await seen('warm', 0);
  const hold = await page.evaluate(() => AB.werte.halten.v); check((await val('b')).every(v => v < 0.1), 'Bremse hält, abgesackt ' + JSON.stringify(await val('b')) + ' mm, Haltezeit ' + hold + ' min'); await idle();
  await start('geber'); await seen('geber', 0); check((await val('g')).every(v => v < 0.1), 'Geber in Ordnung ' + JSON.stringify(await val('g')) + ' mm'); await idle();
  await page.locator('#ab section:nth-of-type(5)').screenshot({path: out + '/05_warm.png'});

  // counter-check: Klipper believes to be 2 mm higher than the head really is
  let t = await page.evaluate(() => AB.gesehen.geber);
  await send('G90\nG1 X0 Y0 Z250 F6000\nDX_SICHER_START TEST=geber\nM400\nSET_KINEMATIC_POSITION X=0 Y=0 Z=252\nG28'); await seen('geber', t);
  check((await val('g')).every(v => Math.abs(v - 2) < 0.1), 'verlorene Lage von 2 mm gefunden ' + JSON.stringify(await val('g'))); await idle();
  // motors off in between: no result, the old value stays
  t = await page.evaluate(() => AB.gesehen.geber);
  await send('DX_SICHER_START TEST=geber\nM84\nG28'); await seen('geber', t); check((await page.textContent('#toast')).includes('Motoren waren zwischendurch aus'), 'Motoren aus: Messung ungültig'); await idle();
  // the safety test page is not disturbed by the two results
  await page.goto('http://127.0.0.1:8088/#Sicherheitstest'); await page.waitForSelector('#si .sitabs'); await page.waitForTimeout(1500);
  check(await page.evaluate(() => Object.keys(SI.werte).length) === 0, 'Seite Sicherheitstest bleibt unberührt');
  await page.goto('http://127.0.0.1:8088/#Abnahme'); await page.waitForSelector('#ab .abnoz');
  const [d] = await Promise.all([page.waitForEvent('download'), page.click('[data-ab="pdf"]')]); await d.saveAs(out + '/blatt_warm.pdf');
  await browser.close(); if (bad.length) throw new Error(bad.join('\n')); log('fertig');
})().catch(e => { console.error(String(e)); process.exit(1); });
