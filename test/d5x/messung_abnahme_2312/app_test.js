// Bedient die Seite „Abnahme“ (gestartet von app.py): node app_test.js <Bildordner>
const {chromium} = require('playwright');
const fs = require('fs'), out = process.argv[2];
const t0 = Date.now(), log = s => console.log(((Date.now() - t0) / 1000).toFixed(0).padStart(4) + ' s  ' + s);
const check = (ok, s) => { if (!ok) throw new Error(s); log('ok: ' + s); };
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({viewport: {width: 1100, height: 900}, acceptDownloads: true});
  const bad = []; page.on('pageerror', e => bad.push(String(e)));
  const ab = w => page.click(`[data-ab="${w}"]`), shot = (n, sel) => sel ? page.locator(sel).screenshot({path: `${out}/${n}.png`}) : page.screenshot({path: `${out}/${n}.png`});
  const val = k => page.evaluate(k => AB.werte[k]?.v, k), put = async (k, v) => { await page.fill(`[data-abv="${k}"]`, v); await page.keyboard.press('Tab'); };
  const idle = async () => { await page.waitForTimeout(900); await page.waitForFunction(() => !busy && !machineBusy() && P.webhooks?.state === 'ready', null, {timeout: 60000}); };
  const load = async (click, name) => { const [d] = await Promise.all([page.waitForEvent('download'), click()]); await d.saveAs(`${out}/${name}`); return d.suggestedFilename(); };
  const state = () => page.evaluate(() => P['gcode_macro DX_WECHSELTEST']);
  const start = async () => { await ab('wechsel'); await page.click('#modal [data-a="1"]'); };

  await page.goto('http://127.0.0.1:8088/#Abnahme');
  await page.waitForSelector('#ab .abnoz'); await idle();
  log(await load(() => ab('pdf'), 'blatt_leer.pdf'));
  for (const f of ['3mf', 'step']) { await load(() => page.click(`a[href="messkoerper_v24.${f}"]`), 'm.' + f); check(fs.statSync(`${out}/m.${f}`).size > 50000, f + ' lässt sich laden'); fs.rmSync(`${out}/m.${f}`); }
  await ab('wechsel'); await page.waitForTimeout(300);
  check(!await page.evaluate(() => !!busy) && await page.isHidden('#modal'), 'ohne Namen fährt nichts');
  await page.fill('[data-abhead="name"]', 'Test Person'); await page.keyboard.press('Tab');
  await page.fill('[data-abhead="geraet"]', 'Beispiel 150 mm'); await page.fill('[data-abhead="material"]', 'PLA'); await page.keyboard.press('Tab');

  // nobody has told Klipper which tool is on the head: refused with a reason
  await start(); await page.waitForTimeout(800);
  check((await state()).stand === 'aus' && (await page.textContent('body')).includes('welches Werkzeug im Kopf'), 'unbekanntes Werkzeug: startet nicht'); await idle();
  const send = s => page.evaluate(s => post('printer/gcode/script?script=' + encodeURIComponent(s)), s); await send('D5X_SET_TOOL T=0');

  // stop after the change under way: the count so far is taken over
  await start(); await page.waitForFunction(() => P['gcode_macro DX_WECHSELTEST'].geschafft >= 2, null, {timeout: 90000});
  await ab('stopp'); await page.waitForFunction(() => AB.werte.wechsel, null, {timeout: 60000});
  const s = await state(); check(s.stand === 'gestoppt' && s.geschafft < 10 && await val('wechsel') === s.geschafft, `gestoppt nach ${s.geschafft}`);
  await idle();
  await send('SAVE_VARIABLE VARIABLE=d5x_dock_t7_x VALUE=900');
  // a change that breaks off (dock T7 far outside): the test ends with an error and the count before it
  await start();
  await page.waitForFunction(() => P['gcode_macro DX_WECHSELTEST'].stand === 'fehler', null, {timeout: 90000}); await page.waitForTimeout(500);
  const f = await state(); check(await val('wechsel') === f.geschafft && f.bei === 7, `Fehler beim Wechsel zu T${f.bei} erkannt, vorher ${f.geschafft}`); await shot('04_fehler', '#ab section:nth-of-type(4)');
  await send('SAVE_VARIABLE VARIABLE=d5x_dock_t7_x VALUE=105'); await idle();
  // the real one: 50 changes
  const a = Date.now(), pt = await page.evaluate(() => P.toolhead.print_time); await start(); await page.waitForFunction(() => P['gcode_macro DX_WECHSELTEST'].geschafft === 9, null, {timeout: 120000}); await shot('02_wechsel', '#ab section:nth-of-type(4)');
  await page.waitForFunction(() => P['gcode_macro DX_WECHSELTEST'].stand !== 'laeuft', null, {timeout: 240000}); await page.waitForTimeout(500);
  check((await state()).stand === 'fertig' && await val('wechsel') === 50, `50 Wechsel am Stück in ${((Date.now() - a) / 1000).toFixed(0)} s Rechenzeit, ${(await page.evaluate(() => P.toolhead.print_time) - pt).toFixed(0)} s am Drucker`);

  await put('d_A', 'abc'); await page.waitForTimeout(200); check(await val('d_A') === undefined, '„abc“ wird nicht genommen');
  await put('d_A', '6'); await page.waitForTimeout(200); check(await val('d_A') === undefined, '6 mm Durchmesser wird nicht genommen');
  for (const [k, v] of Object.entries({d_A: '59,88', d_B: '59,9', d_C: '59.86', d_quer: '59,92', m_A: '139,52', m_B: '139,72', m_C: '139,66', wechselfehler: '0'})) await put(k, v);
  let i = 0; for (const t of [0, 1, 2, 3, 6, 7, 8]) for (const x of 'xy') await put(`v${t}_${x}`, ['0,03', '-0,05', '0', '0,02', '−0,01'][i++ % 5]);   // T9 is left out on purpose
  await page.evaluate(() => document.activeElement.blur()); await page.waitForTimeout(1200);
  check((await page.textContent('#abarms')).includes('Zuerst Turm A prüfen'), 'Hinweis auf Turm A');
  await page.evaluate(() => { main.scrollTop = 0; }); await shot('01_seite');
  await ab('urteil 1'); await page.waitForTimeout(300); check((await page.textContent('#modal')).includes('12 Werte'), 'fragt nach, weil 12 Werte fehlen'); await page.click('#modal [data-a="1"]'); await page.waitForTimeout(500);
  await page.reload(); await page.waitForSelector('#ab .abnoz'); await page.waitForTimeout(1500);
  check(await page.evaluate(() => AB.urteil?.ok && Object.keys(AB.werte).length) === 23, 'nach dem Neuladen alles da');
  log(await load(() => ab('pdf'), 'blatt.pdf'));
  await put('m_A', '139,6'); check(await page.evaluate(() => AB.urteil) === null, 'geänderter Wert löscht das Urteil');
  await page.setViewportSize({width: 390, height: 800}); await page.waitForTimeout(500); await shot('03_handy');
  check(await page.evaluate(() => document.documentElement.scrollWidth) <= 390, 'passt aufs Handy');
  await browser.close();
  if (bad.length) throw new Error(bad.join('\n'));
  log('fertig');
})().catch(e => { console.error(String(e)); process.exit(1); });
