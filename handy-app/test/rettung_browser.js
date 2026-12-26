// Rettungs-Knopf im Browser mit nachgestelltem Drucker: in handy-app/ `python3 -m http.server 8765` starten,
// dann `node test/rettung_browser.js` (braucht playwright). Bilder landen im Temp-Ordner oder in $RT_BILDER.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const APP = 'http://127.0.0.1:8765/index.html';
const rettung = {datei: 'Majoras_Maske.gcode', art: 'fehler', gut_min: 1, gut_max: 319, schichten: 799,
  zeit_s: Array.from({length: 319}, (_, i) => Math.round(78480 * (i + 1) / 319))};
const status = {
  webhooks: {state: 'ready', state_message: 'Printer is ready'},
  print_stats: {state: 'error', filename: 'Majoras_Maske.gcode', message: 'Move out of range', print_duration: 80000, total_duration: 80100, info: {current_layer: 320, total_layer: 799}},
  virtual_sdcard: {progress: 0.45}, heater_bed: {temperature: 59.8, target: 60}, extruder: {temperature: 40, target: 0},
  d5x_resume: {pending: {datei: 'Majoras_Maske.gcode', moeglich: true, werkzeug_fragen: false}, rettung, rest: null},
};
const sent = [];
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({viewport: {width: 412, height: 892}, deviceScaleFactor: +process.env.DSF || 1, locale: 'de-DE'});
  p.setDefaultTimeout(8000);
  const fehler = [];
  p.on('pageerror', e => fehler.push(e.message));
  let ws;
  await p.routeWebSocket(/\/websocket/, s => {
    ws = s;
    s.onMessage(m => {
      const q = JSON.parse(m); let result = {};
      if (q.method === 'printer.objects.list') result = {objects: Object.keys(status)};
      if (q.method === 'printer.objects.subscribe') result = {status, eventtime: 1};
      s.send(JSON.stringify({jsonrpc: '2.0', id: q.id, result}));
    });
  });
  await p.route(/:8765\/(server|printer|access|machine|api)\//, r => {
    const u = new URL(r.request().url());
    if (u.pathname === '/printer/gcode/script') {
      const g = u.searchParams.get('script'); sent.push(g);
      if (g.startsWith('DX_REST_DATEI')) setTimeout(() => ws.send(JSON.stringify({jsonrpc: '2.0', method: 'notify_status_update',
        params: [{d5x_resume: {rest: {gut: +g.split('=')[1], datei: 'Majoras_Maske_rest_ab_201.gcode'}}}, 2]})), 200);
    }
    const leer = u.pathname.includes('files/list') ? [] : u.pathname.includes('webcams') ? {webcams: []} : {};
    r.fulfill({status: u.pathname.includes('/instant/') ? 404 : 200, contentType: 'application/json', body: JSON.stringify({result: leer})});
  });
  await p.goto(APP);
  const shot = n => p.screenshot({path: `${process.env.RT_BILDER || require('os').tmpdir()}/${n}.png`});
  await p.waitForSelector('#alarm:not([hidden])', {timeout: 8000});
  await p.waitForSelector('#alarm-retten:not([hidden])');
  await shot('1_fehler');
  await p.click('#alarm-retten');
  await p.click('[data-k=fest][data-v="1"]');
  await p.click('[data-k=frei][data-v="1"]');
  await shot('2_schauen');
  console.log('rat:', await p.textContent('.rt-rat b'));
  await p.click('.rt-rat');
  console.log('start:', await p.textContent('#rt-schicht'), await p.textContent('#rt-zeit'));
  await shot('3_regler');
  await p.fill('#rt-regler', '200');
  console.log('200:', await p.textContent('#rt-schicht'), await p.textContent('#rt-zeit'));
  await p.click('[data-a=weiter]');
  console.log('frage:', await p.textContent('dialog p'));
  await p.click('dialog button[value=ja]');
  await p.waitForTimeout(800);
  console.log('gesendet:', sent.join(' | '));
  assert(sent.includes('DX_WEITERDRUCKEN GUT=200'));
  // Fehleransicht schließen und die Karte auf der Startseite für Weg B öffnen.
  await p.click('#alarm-zu');
  await p.click('#rettung');
  await p.click('[data-k=fest][data-v="0"]');
  await p.click('[data-k=frei][data-v="1"]');
  console.log('rat:', await p.textContent('.rt-rat b'));
  await p.click('.rt-rat');
  const weiter = await p.$$eval('[data-a=weiter]', x => x.length);
  console.log('weiter-knopf bei losem Teil:', weiter);
  assert.equal(weiter, 0);
  await p.fill('#rt-regler', '200');
  await p.click('[data-a=rest]');
  await p.waitForSelector('dialog', {timeout: 5000});
  console.log('frage:', await p.textContent('dialog p'));
  await shot('4_bett_leer');
  await p.click('dialog button[value=ja]');
  await p.waitForSelector('.startdialog', {timeout: 5000});
  console.log('startdialog:', await p.textContent('.startdialog h3'));
  assert.equal(await p.textContent('.startdialog h3'), 'Majoras_Maske_rest_ab_201.gcode');
  assert(sent.includes('DX_REST_DATEI GUT=200'));
  console.log('gesendet:', sent.join(' | '));
  console.log('seitenfehler:', fehler.join(' ; ') || 'keine');
  assert.deepEqual(fehler, []);
  await b.close();
})().catch(e => { console.error('FEHLER', e.message.split('\n').slice(0, 4).join('\n')); process.exit(1); });
