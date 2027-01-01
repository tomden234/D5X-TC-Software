// Klickt den Sicherheitstest in der Oberfläche durch (gestartet von app.py): node app_test.js <Bildordner>
const {chromium} = require('playwright');
const fs = require('fs'), out = process.argv[2];
const t0 = Date.now(), log = s => console.log(((Date.now() - t0) / 1000).toFixed(0).padStart(4) + ' s  ' + s);
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({viewport: {width: 1100, height: 900}, acceptDownloads: true});
  const bad = []; page.on('pageerror', e => bad.push(String(e)));
  const si = (w, o) => page.click(`[data-si="${w}"]`, o), shot = n => page.screenshot({path: `${out}/${n}.png`, fullPage: false});
  const idle = async () => { await page.waitForTimeout(900); await page.waitForFunction(() => !busy && !machineBusy() && P.webhooks?.state === 'ready', null, {timeout: 60000}); };
  const got = async k => { await page.waitForFunction(k => SI.werte[k], k, {timeout: 60000}); log(k + ': ' + await page.evaluate(k => JSON.stringify(SI.werte[k]), k)); };
  const stopped = () => page.waitForFunction(() => P.webhooks?.state === 'shutdown', null, {timeout: 60000});
  const restart = async () => { await page.waitForTimeout(800); await si('neustart'); await page.waitForTimeout(1500); await idle(); };
  const up = async () => { await si('stellung'); await idle(); };
  const measure = async k => { await si('messen'); await got(k); await idle(); };
  const judge = async (ok = 1) => { await si('urteil ' + ok); await page.waitForTimeout(400); if (!await page.isHidden('#modal')) await page.click('#modal [data-a="1"]'); await page.waitForTimeout(400); };
  const tab = n => page.click(`.sitabs [data-sitab="${n}"]`);
  const pdf = async name => { const [d] = await Promise.all([page.waitForEvent('download'), si('pdf')]); await d.saveAs(`${out}/${name}.pdf`); log(name + '.pdf ' + d.suggestedFilename()); };

  await page.goto('http://127.0.0.1:8088/#Sicherheitstest');
  await page.waitForSelector('#si .sitabs'); await idle();
  await pdf('blatt_leer');
  await shot('01_start');
  await si('stellung'); await page.waitForTimeout(300);
  if (await page.evaluate(() => !!busy)) throw new Error('fährt ohne Namen los');
  await page.fill('[data-sihead="name"]', 'Test Person'); await page.keyboard.press('Tab');

  await up(); await si('abschalten'); await idle(); await measure('abschalten');
  await up(); await si('notstopp'); await page.click('#modal [data-a="1"]'); await stopped(); await restart(); await measure('notstopp');
  await shot('02_bremse'); await judge();

  await tab(1); await up(); await si('merken notaus'); await idle(); await si('sim notaus'); await stopped(); await shot('06_notaus');
  await si('sim start'); await page.waitForTimeout(500); await restart(); await measure('notaus');
  await page.selectOption('[data-siv="stromlos"]', 'ja'); await judge();

  await tab(2);
  for (const h of ['heater_bed', 'extruder']) {
    await si('fuehler ' + h); await page.waitForTimeout(2500); await si('sim fuehler'); await stopped(); await got('fuehler ' + h);
    if (h === 'heater_bed') await shot('03_fuehler');
    await restart();
  }
  await judge();

  await tab(3);
  for (const h of ['heater_bed', 'extruder']) { await si('uebertemp ' + h); await stopped(); await got('uebertemp ' + h); await restart(); }
  await judge();

  await tab(4); await up(); await si('merken strom'); await idle(); await si('sim netz'); await stopped(); await restart(); await measure('strom'); await judge();

  await tab(5);
  await si('urteil 1'); await page.waitForTimeout(300);
  if (await page.evaluate(() => !!SI.urteil.schutzleiter)) throw new Error('Schutzleiter ohne Fachkraft gespeichert');
  await page.fill('[data-sihead="fachkraft"]', 'Test Fachkraft'); await page.fill('[data-sihead="geraet"]', 'Beispielgerät');
  await page.fill('[data-siv="pe_bett"]', 'abc'); await si('urteil 1'); await page.waitForTimeout(300);
  if (await page.evaluate(() => !!SI.werte.pe_bett)) throw new Error('„abc“ als Zahl genommen');
  await page.fill('[data-siv="pe_bett"]', '0,12'); await shot('04_schutzleiter'); await judge();
  await tab(6);                     // Isolation bleibt absichtlich leer
  await page.reload(); await page.waitForSelector('#si .sitabs'); await page.waitForTimeout(1500);
  const end = await page.evaluate(() => ({done: siDone(), werte: Object.keys(SI.werte).length, name: SI.name}));
  log('nach dem Neuladen: ' + JSON.stringify(end));
  await pdf('blatt');
  await page.setViewportSize({width: 390, height: 800}); await tab(0); await page.waitForTimeout(500); await shot('05_handy');
  const wide = await page.evaluate(() => document.documentElement.scrollWidth); log('Breite am Handy ' + wide);
  fs.writeFileSync(out + '/werte.json', JSON.stringify(await page.evaluate(() => SI.werte), null, 1) + '\n');
  await browser.close();
  if (bad.length || end.done !== 6 || wide > 390) { console.error('FEHLER', bad); process.exit(1); }
  log('fertig');
})().catch(e => { console.error(String(e)); process.exit(1); });
