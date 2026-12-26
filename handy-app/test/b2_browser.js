// B2-Abnahme mit nachgebildeten Moonraker-Antworten. Aufruf: node handy-app/test/b2_browser.js
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium, expect} = require('playwright/test');

const APP = path.resolve(__dirname, '..');
const BASE = 'http://127.0.0.1:8765';
const JOB = 'winkelhalter.gcode';
const status = {
  webhooks: {state: 'ready'},
  print_stats: {state: 'printing', filename: JOB, print_duration: 123, info: {current_layer: 101, total_layer: 240}},
  virtual_sdcard: {progress: 0.42}, toolhead: {extruder: 'extruder'},
  heater_bed: {temperature: 60, target: 60}, extruder: {temperature: 218, target: 220},
  'temperature_sensor kammer': {temperature: 29}, gcode_move: {speed_factor: 1.24},
  d5x_ace: {active_head: 2, heads: [{color: '7CCDD0'}, {}, {color: '387E85'}]},
  'gcode_macro LICHT': {an: 0},
};
const cams = ['Übersicht', 'Bett', 'Erste Schicht', 'Docks'].map((name, i) => ({
  name: `K${i + 1} ${name}`, stream_url: `/cam/K${i + 1}/stream`, snapshot_url: `/cam/K${i + 1}/snapshot`,
}));
const files = ['clipset.gcode', 'abdeckung.gcode', JOB];
let jobs = files.slice(0, 2).map((filename, i) => ({filename, job_id: String(i + 1)}));
const frameTimes = [-25, -15, -12, -9, -6, -3, -0.5];
const fehler = [], requests = [], frames = [];
let ws, fluege = [], meldung = null, nummer = 0;

function aktualisiere(s) {
  Object.assign(status, s);
  const event = {jsonrpc: '2.0', method: 'notify_status_update', params: [s, ++nummer]};
  ws.send(JSON.stringify(event));
}

async function start() {
  const b = await chromium.launch();
  try {
    const p = await b.newPage({viewport: {width: 412, height: 915}, isMobile: true, hasTouch: true, locale: 'de-DE', serviceWorkers: 'block'});
    p.on('pageerror', e => fehler.push(e.message));
    await p.routeWebSocket('**/websocket*', s => {
      ws = s;
      s.onMessage(m => {
        const q = JSON.parse(m);
        const result = q.method === 'printer.objects.list' ? {objects: Object.keys(status)}
          : q.method === 'printer.objects.subscribe' ? {status, eventtime: ++nummer} : {};
        s.send(JSON.stringify({jsonrpc: '2.0', id: q.id, result}));
      });
    });
    const bild = await fs.readFile(path.join(__dirname, 'bilder', 'vorschau_K1.jpg'));
    await p.route(`${BASE}/**`, async r => {
      const u = new URL(r.request().url()), pfad = u.pathname;
      const antwort = result => r.fulfill({json: {result}});
      if (/^\/(cam|bild)\//.test(pfad)) return r.fulfill({contentType: 'image/jpeg', body: bild});
      if (pfad.startsWith('/server/files/d5x_flug/')) {
        if (pfad.endsWith('daten.json')) return r.fulfill({json: {bilder: {K1: frameTimes.map(t => [t, `bilder/${t}.jpg`])}}});
        frames.push(pfad);
        return r.fulfill({contentType: 'image/jpeg', body: bild});
      }
      switch (pfad) {
        case '/server/webcams/list': return antwort({webcams: cams});
        case '/server/files/list': return antwort(files.map((datei, i) => ({path: datei, modified: 10000 - i})));
        case '/server/files/metadata': return antwort({estimated_time: 2700, referenced_tools: [2]});
        case '/server/history/list': return antwort({jobs: []});
        case '/server/job_queue/status': return antwort({queued_jobs: jobs});
        case '/server/job_queue/job':
          if (r.request().method() === 'DELETE') jobs = jobs.filter(j => j.job_id !== u.searchParams.get('job_ids'));
          return antwort({});
        case '/server/d5x/flug': return antwort({fluege});
        case '/server/temperature_store': return antwort({extruder: {temperatures: [210, 218], targets: [220, 220]}});
        case '/instant/push/letzte': return r.fulfill({json: {meldung}});
        case '/instant/hold': return r.fulfill({status: 404});
        case '/printer/print/pause':
          aktualisiere({print_stats: {...status.print_stats, state: 'paused'}});
          break;
        case '/printer/print/resume':
          aktualisiere({print_stats: {...status.print_stats, state: 'printing'}});
          break;
        case '/printer/print/cancel':
          aktualisiere({print_stats: {...status.print_stats, state: 'cancelled'}});
          break;
        case '/printer/print/start':
          aktualisiere({print_stats: {state: 'printing', filename: u.searchParams.get('filename')}});
          break;
        default:
          if (!/^\/(server|machine|printer|instant)\//.test(pfad)) {
            const rel = pfad === '/' ? 'index.html' : pfad.slice(1);
            const datei = path.join(APP, rel);
            return fs.stat(datei).then(s => s.isFile() ? r.fulfill({path: datei}) : r.fulfill({status: 404}), () => r.fulfill({status: 404}));
          }
      }
      if (r.request().method() === 'POST') requests.push(pfad);
      return antwort({});
    });
    const shot = async name => {
      if (process.env.D5X_B2_BILDER) await p.screenshot({path: path.join(process.env.D5X_B2_BILDER, name + '.png')});
    };
    const knopf = s => p.locator(s);
    await p.goto(BASE);
    await expect(knopf('#kambox img')).toHaveJSProperty('naturalWidth', 1280);
    await expect(knopf('#pz')).toHaveText('42 %');
    await expect(knopf('#mname')).toHaveText(JOB);
    await expect(knopf('#tempo [data-v="124"]')).toHaveClass('an');
    assert(await p.evaluate(() => {
      const nav = document.querySelector('nav.unten').getBoundingClientRect();
      return scrollY === 0 && ['#kambox', '#pz', '#balb', '#pause', '#stopp'].every(s => {
        const e = document.querySelector(s), r = e.getBoundingClientRect();
        return r.top >= 0 && r.bottom <= nav.top && e.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2));
      });
    }), 'Kamera, Fortschritt, Pause und Stopp liegen frei über der Tab-Leiste');
    await shot('druckt');

    await knopf('#stopp').click();
    assert(!requests.includes('/printer/print/cancel'));
    await knopf('#pause').click();
    await expect(knopf('#pause')).toHaveText('Fortsetzen');
    await expect(knopf('#alarm')).toBeHidden();
    await knopf('#pause').click();
    await expect(knopf('#pause')).toHaveText('Pause');

    await knopf('#kamreihe [data-k="K2"]').click();
    await expect(knopf('#kambox img')).toHaveAttribute('src', /\/cam\/K2\/stream/);
    await knopf('#vollplatz .voll').click();
    await expect(knopf('.vollbild')).toBeVisible();
    await knopf('.vollbild .zu').click();
    await knopf('#kamreihe .licht').click();
    assert(requests.includes('/printer/gcode/script'));
    await knopf('#zu-werkzeugen').click();
    await expect(knopf('#dockbild img')).toHaveAttribute('src', /\/cam\/K4\/stream/);
    await expect(knopf('.dockplan .dock')).toHaveCount(8);
    await expect(knopf('.dockplan .an')).toContainText('T2');
    await expect(knopf('.dockplan .dock').last()).toContainText('1,0 mm');
    await shot('werkzeuge');
    await knopf('.bereichstitel button').click();
    await expect(knopf('#kambox img')).toHaveAttribute('src', /\/cam\/K2\/stream/);

    await knopf('#notaus').click();
    await p.getByRole('dialog').locator('[value=ja]').click();
    await p.getByRole('dialog').locator('[value=nein]').click();
    assert(!requests.includes('/printer/emergency_stop'));
    await knopf('#notaus').click();
    await p.getByRole('dialog').locator('[value=ja]').click();
    await p.getByRole('dialog').locator('[value=ja]').click();
    await expect.poll(() => requests.includes('/printer/emergency_stop')).toBe(true);

    // Ein gleichnamiger Bericht eines alten Drucks darf nicht in der neuen Fehleransicht erscheinen.
    fluege = [{id: 'alt', art: 'error', datei: JOB, zeit: new Date(Date.now() - 60000).toISOString()}];
    meldung = {zeit: Date.now() / 1000, ereignis: 'error', text: 'Move out of range', tun: 'Endschalter prüfen.'};
    aktualisiere({print_stats: {...status.print_stats, state: 'error', message: meldung.text}});
    await expect(knopf('#alarm')).toBeVisible();
    await expect(knopf('#alarm-grund')).toHaveText(meldung.text);
    await expect(knopf('.rueck-status')).toContainText('Keine Aufnahme');
    assert(!frames.length);
    await expect(knopf('[data-modus="live"]')).toHaveAttribute('aria-pressed', 'true');
    const f = {id: 'passend', art: 'error', datei: JOB, zeit: new Date().toISOString()};
    fluege.unshift(f);
    ws.send(JSON.stringify({jsonrpc: '2.0', method: 'notify_d5x_flug_gespeichert', params: [f]}));
    await expect(knopf('[data-modus="rueck"]')).toHaveAttribute('aria-pressed', 'true');
    await expect(knopf('.rueckbild img')).toHaveJSProperty('naturalWidth', 1280);
    await expect(knopf('.rueck-status')).toContainText('Letzte 15 s');
    await expect(knopf('#alarm-rat')).toHaveText(meldung.tun);
    await expect(knopf('#pause')).toBeHidden();
    await expect(knopf('#stopp')).toBeHidden();
    const regler = knopf('.rueck-zeit input');
    await regler.evaluate(el => { el.value = '-0.25'; el.dispatchEvent(new Event('input')); });
    await knopf('.rueck-spiel').click();
    await expect.poll(async () => Number(await regler.inputValue())).toBeLessThan(-12);
    assert(frames.every(f => !f.endsWith('/-25.jpg') && f.includes('/passend/')));
    await shot('fehler');
    await knopf('[data-modus="live"]').click();
    await expect(knopf('.rueck-live img')).toHaveAttribute('src', /\/cam\/K1\/stream/);
    await expect(knopf('.rueckbild')).toBeHidden();
    await knopf('[data-modus="rueck"]').click();
    await expect(knopf('.rueck-live')).toBeHidden();
    await p.goBack();
    await expect(knopf('#alarm')).toBeHidden();

    aktualisiere({print_stats: {state: 'standby', filename: ''}});
    await expect(knopf('#naechste .dzeile')).toContainText('clipset.gcode');
    await expect(knopf('#queue-liste li')).toContainText('abdeckung.gcode');
    await expect(knopf('#direktstart')).toBeDisabled();
    await p.evaluate(() => scrollTo(0, 0));
    await shot('kein_druck');
    await knopf('#bettleer').check();
    await knopf('#direktstart').click();
    await expect(knopf('.startdialog')).toBeVisible();
    assert(!requests.includes('/printer/print/start'));
    await p.getByRole('dialog').locator('[value=ja]').click();
    await expect(knopf('#mname')).toHaveText('clipset.gcode');
    assert(requests.includes('/printer/print/start'));
    const stopp = await knopf('#stopp').boundingBox();
    await p.mouse.move(stopp.x + stopp.width / 2, stopp.y + stopp.height / 2);
    await p.mouse.down();
    await p.waitForTimeout(1100);
    await p.mouse.up();
    assert(requests.includes('/printer/print/cancel'));

    await p.goto(BASE + '/test/werkzeuge_test.html');
    await expect(knopf('#ergebnis')).toContainText('werkzeuge ok');
    assert.deepEqual(fehler, []);
    console.log('B2: vier Ansichten, Bedienung und Kamerarücklauf geprüft.');
  } finally { await b.close(); }
}

start().catch(e => { console.error(e); process.exitCode = 1; });
