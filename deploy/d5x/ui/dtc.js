// DTC (5X) web interface for Klipper. Talks only to Moonraker on the same address. No libraries, no build step.
"use strict";
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const path = p => p.split('/').map(encodeURIComponent).join('/');
const html = (el, h) => { if (el && el._h !== h) { el.innerHTML = h; el._h = h; return true; } return false; };
const dur = s => { s = Math.max(0, Math.round(s || 0)); const h = s / 3600 | 0, m = s % 3600 / 60 | 0; return h ? h + ' h ' + m + ' min' : m ? m + ' min' : s + ' s'; };
const day = t => new Date(t * 1000).toLocaleDateString('de-DE', {day: '2-digit', month: '2-digit'}) + ' ' + new Date(t * 1000).toLocaleTimeString('de-DE', {hour: '2-digit', minute: '2-digit'});
const PALETTE = ['#e5731a', '#338ce6', '#d93340', '#40b359', '#8c59cc', '#e6c726', '#1aa6b3', '#737373'];

// ------------------------------------------------------------------ settings (kept on the printer, in Moonraker)
const DEFAULTS = {mode: 'windows', accent: '#0a7a80', form: 'rund', menu: 'text', lang: 'de', fps: true, camName: true,
  cams: [], mainCam: '', panels: ['werkzeuge', 'auftrag', 'temp', 'kameras', 'makros', 'mesh', 'kopf', 'extruder', 'luefter', 'konsole', 'verlauf'],
  hidden: [], right: ['kameras', 'makros', 'mesh', 'kopf', 'konsole'], askStop: true, askMove: true, askOff: true, askSave: true,
  noteDone: true, noteError: true, noteLayer: false, hideTemps: true, stamps: true, newestFirst: false,
  columns: ['bild', 'dauer', 'gramm', 'tools', 'datum'], sort: 'neu', window: 'druck'};
let S = {...DEFAULTS};

const EN = {'Hochladen': 'Upload', 'Notaus': 'E-stop', 'Dashboard': 'Dashboard', 'Webcam': 'Webcam', 'Konsole': 'Console', 'Dateien': 'Files', 'Verlauf': 'History',
  'Maschine': 'Machine', 'Einstellungen': 'Settings', 'Werkzeuge': 'Tools', 'Druckauftrag': 'Print job', 'Temperaturen': 'Temperatures', 'Kameras': 'Cameras',
  'Makros': 'Macros', 'Bewegen': 'Move', 'Extruder': 'Extruder', 'Lüfter und Licht': 'Fan and light', 'Letzte Drucke': 'Recent prints', 'Pause': 'Pause', 'Weiter': 'Resume',
  'Stopp': 'Stop', 'Drucken': 'Print', 'Löschen': 'Delete', 'Nochmal drucken': 'Print again', 'Kalibrieren': 'Calibrate', 'Selbsttest': 'Self test', 'Filament rein': 'Load filament',
  'Filament raus': 'Unload filament', 'Licht': 'Light', 'Kopf parken': 'Park head', 'Düse reinigen': 'Clean nozzle', 'Abkühlen': 'Cool down', 'Senden': 'Send', 'Speichern': 'Save',
  'Abbrechen': 'Cancel', 'Ja': 'Yes', 'Foto': 'Photo', 'Schließen': 'Close', 'Neustart': 'Restart', 'Ausschalten': 'Shut down', 'Konfiguration': 'Configuration', 'System': 'System',
  'Protokolle': 'Logs', 'Aussehen': 'Appearance', 'Startseite': 'Home page', 'Meldungen': 'Notifications', 'Nachtmodus': 'Night mode', 'Sprache': 'Language', 'Statistik': 'Statistics', 'im Kopf': 'in head', 'im Dock': 'docked',
  'bereit': 'ready', 'druckt': 'printing', 'pausiert': 'paused', 'fertig': 'done', 'abgebrochen': 'cancelled', 'Fehler': 'error', 'kein Auftrag': 'no job'};
const T = s => S.lang === 'en' ? EN[s] || s : s;

async function api(url, opt) {
  const r = await fetch(url, opt);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error((j.error && j.error.message) || 'HTTP ' + r.status);
  return j.result ?? j;
}
const post = (url, body) => api(url, {method: 'POST', headers: body ? {'Content-Type': 'application/json'} : {}, body: body && JSON.stringify(body)});
function toast(text, bad) {
  const d = document.createElement('div'); d.textContent = text; if (bad) d.className = 'bad'; $('#toast').append(d); setTimeout(() => d.remove(), bad ? 9000 : 4000);
}
const run = (p, okText) => p.then(() => okText && toast(okText)).catch(e => toast(e.message, true));
const gcode = (script, label) => run(post('printer/gcode/script?script=' + encodeURIComponent(script)), label);
async function saveSettings() { applyLook(); await post('server/database/item', {namespace: 'dtc', key: 'settings', value: S}).catch(e => toast(e.message, true)); }

function ask(title, text, yes = 'Ja') {
  return new Promise(res => {
    const m = $('#modal');
    m.innerHTML = `<div><h3>${esc(title)}</h3><p>${esc(text)}</p><div class="row" style="justify-content:flex-end"><button data-a="0">${T('Abbrechen')}</button><button class="primary" data-a="1">${T(yes)}</button></div></div>`;
    m.hidden = false;
    m.onclick = e => { const a = e.target.dataset.a; if (a !== undefined || e.target === m) { m.hidden = true; res(a === '1'); } };
  });
}
const darkQuery = matchMedia('(prefers-color-scheme: dark)');
function applyLook() {
  const d = document.documentElement;
  d.dataset.mode = S.mode === 'windows' ? (darkQuery.matches ? 'dark' : 'light') : S.mode;
  d.dataset.form = S.form; d.lang = S.lang;
  d.style.setProperty('--ac', S.accent);
  $('#nav').classList.toggle('icons', S.menu === 'icons');
  $$('header [data-t]').forEach(e => { e.dataset.de ??= e.textContent; e.textContent = T(e.dataset.de); });
}
darkQuery.addEventListener('change', applyLook);

// ------------------------------------------------------------------ printer state
const matList = v => { if (Array.isArray(v)) return v.map(String); let t = String(v || '').trim(); if (t.startsWith('[')) { try { return JSON.parse(t).map(String); } catch (e) { t = t.replace(/[\[\]"']/g, ''); } } return t ? t.split(/[;,]/).map(x => x.trim()) : []; };
const matText = v => { const l = matList(v); return l.length ? [...new Set(l.filter(Boolean))].join(' / ') : '–'; };
const OBJECTS = ['webhooks', 'print_stats', 'idle_timeout', 'virtual_sdcard', 'display_status', 'motion_report', 'toolhead', 'extruder', 'heater_bed', 'heater_generic chamber',
  'd5x_kinematics', 'd5x_sicherheit', 'gcode_macro DX_WECHSELTEST', 'gcode_macro DX_WARMTEST', 'save_variables', 'tools_calibrate', 'd5x_eddy_xy', 'fan', 'output_pin light_chamber', 'output_pin light_station', 'output_pin light_cam_k1', 'output_pin light_cam_k2', 'bed_mesh'];
let P = {}, meta = {}, metaName = '', lastState = null, measuredRest = null;
const printing = () => ['printing', 'paused'].includes(P.print_stats?.state);
const activeTool = () => P.d5x_kinematics?.tool_known === false || Number(P.save_variables?.variables?.dx_tool_docked) === 1 ? -1 : (P.d5x_kinematics?.tool ?? -1);

async function poll() {
  try {
    P = (await api('printer/objects/query?' + OBJECTS.map(encodeURIComponent).join('&'))).status;
    const ps = P.print_stats || {};
    if (ps.filename && ps.filename !== metaName) {
      metaName = ps.filename; meta = {};
      api('server/files/metadata?filename=' + encodeURIComponent(metaName)).then(m => meta = m).catch(() => {});
    }
    if (!printing()) measuredRest = null;
    else api('server/d5x/restzeit').then(r => measuredRest = r.rest ?? null).catch(() => measuredRest = null);
    watchState(ps);
    const ready = P.webhooks?.state === 'ready';
    if (!ready) abortMotion();
    const st = !ready ? ['Klipper: ' + (P.webhooks?.state || '?'), 'bad'] : {printing: ['druckt', 'ok'], paused: ['pausiert', 'warn'], complete: ['fertig', 'ok'], cancelled: ['abgebrochen', 'warn'], error: ['Fehler', 'bad']}[ps.state] || (busy ? ['arbeitet: ' + busy.label, 'warn'] : P.idle_timeout?.state === 'Printing' ? ['arbeitet …', 'warn'] : ['bereit', 'ok']);
    $('#state').textContent = T(st[0]); $('#state').className = 'pill ' + st[1];
    document.body.classList.toggle('busy', !!(busy || machineBusy()));
    $('#alert').hidden = ready;
    if (!ready) $('#alerttext').textContent = P.webhooks?.state === 'startup' ? 'Klipper startet …' : 'Drucker steht (Not-Aus oder Fehler): ' + (P.webhooks?.state_message || '').split('\n')[0];
    page.update?.();
  } catch (e) {
    $('#state').textContent = 'keine Verbindung'; $('#state').className = 'pill bad';
  }
  setTimeout(poll, 700);
}
function notify(text, bad) {
  toast(text, bad);
  if (window.Notification && Notification.permission === 'granted') new Notification('DTC (5X)', {body: text, icon: 'logo.svg'});
}
function watchState(ps) {
  const before = lastState; lastState = ps.state;
  if (!before || before === ps.state) return;
  if (ps.state === 'complete' && S.noteDone) notify('Druck fertig: ' + ps.filename);
  if ((ps.state === 'error' || ps.state === 'paused') && S.noteError) notify((ps.state === 'paused' ? 'Druck pausiert: ' : 'Fehler: ') + (ps.message || ps.filename), true);
  if (ps.state === 'complete') endPhoto(ps.filename);
}
async function endPhoto(file) {          // small picture for the history; only while this page is open
  const c = cameras.find(c => c.id === S.mainCam) || cameras[0];
  if (!c) return;
  try {
    const bmp = await createImageBitmap(await (await fetch(c.snapshot_url, {cache: 'no-store'})).blob());
    const cv = document.createElement('canvas'); cv.width = 320; cv.height = 180; cv.getContext('2d').drawImage(bmp, 0, 0, 320, 180);
    const jobs = (await api('server/history/list?limit=1&order=desc')).jobs;
    if (jobs[0] && jobs[0].filename === file) await post('server/database/item', {namespace: 'dtc', key: 'foto.' + jobs[0].job_id, value: cv.toDataURL('image/jpeg', 0.7)});
  } catch (x) {}
}

// ------------------------------------------------------------------ cameras: read the MJPEG stream, count the pictures
let cameras = [];
const feeds = new Map();
function feed(c) {
  let f = feeds.get(c.id);
  if (!f) { feeds.set(c.id, f = {url: '', n: 0, fps: 0, abort: new AbortController(), blob: null}); readStream(c, f); }
  return f;
}
async function readStream(c, f) {
  const show = () => $$(`img[data-cam="${CSS.escape(c.id)}"]`).forEach(i => i.src = f.url);
  try {
    const r = await fetch(c.stream_url, {signal: f.abort.signal, cache: 'no-store'});
    const rd = r.body.getReader(); let buf = new Uint8Array(0);
    for (;;) {
      const {value, done} = await rd.read();
      if (done) break;
      const n = new Uint8Array(buf.length + value.length); n.set(buf); n.set(value, buf.length); buf = n;
      for (;;) {                                   // a picture is FFD8 ... FFD9
        let a = -1, b = -1;
        for (let i = 0; i + 1 < buf.length; i++) {
          if (buf[i] !== 0xff) continue;
          if (a < 0 && buf[i + 1] === 0xd8) a = i; else if (a >= 0 && buf[i + 1] === 0xd9) { b = i + 2; break; }
        }
        if (b < 0) break;
        f.blob = new Blob([buf.slice(a, b)], {type: 'image/jpeg'}); buf = buf.slice(b); f.n++;
        const old = f.url; f.url = URL.createObjectURL(f.blob); show(); if (old) setTimeout(() => URL.revokeObjectURL(old), 300);
      }
      if (buf.length > 6e6) buf = new Uint8Array(0);
    }
  } catch (x) {
    if (f.abort.signal.aborted) return;
    // other address without permission, or the camera service restarted: plain stream, and try the counted way again later
    // (before, a restart of the camera service left the pictures black until the page was reloaded)
    const bust = c.stream_url + (c.stream_url.includes('?') ? '&' : '?') + 't=' + Date.now();
    $$(`img[data-cam="${CSS.escape(c.id)}"]`).forEach(i => { if (!f.plain || !i.naturalWidth) i.src = bust; });
    f.plain = true;
    setTimeout(() => { if (feeds.get(c.id) === f) readStream(c, f); }, 3000);
    return;
  }
  f.plain = false;
  setTimeout(() => { if (feeds.get(c.id) === f) readStream(c, f); }, 1500);
}
setInterval(() => {
  for (const [id, f] of feeds) {
    f.fps = f.n; f.n = 0;
    const used = document.querySelector(`img[data-cam="${CSS.escape(id)}"]`);
    if (!used || document.hidden) { f.abort.abort(); feeds.delete(id); continue; }
    $$(`[data-fps="${CSS.escape(id)}"]`).forEach(e => e.textContent = [S.camName ? id : '', S.fps ? f.fps + ' FPS' : ''].filter(Boolean).join(' · '));
  }
  if (!document.hidden) $$('img[data-cam]').forEach(i => { const c = cameras.find(c => c.id === i.dataset.cam); if (c && !feeds.has(c.id)) feed(c); });
}, 1000);
const shownCams = () => {
  const list = cameras.filter(c => !S.cams.length || S.cams.includes(c.id));
  return list.sort((a, b) => (b.id === S.mainCam) - (a.id === S.mainCam));
};
const camBox = c => `<div class="cam" data-open="${esc(c.id)}" title="${esc(c.name)}: groß ansehen"><img data-cam="${esc(c.id)}" alt="${esc(c.name)}"><span class="det">Fehlererkennung …</span><span class="tag" data-fps="${esc(c.id)}">${esc(c.id)}</span></div>`;
const camGrid = main => { const l = shownCams(); l.forEach(c => feed(c)); return `<div class="camgrid${main ? ' main' : ''}">${l.map(camBox).join('') || '<span class="muted">keine Kamera eingerichtet</span>'}</div>`; };
let photoBusy = false;
async function photo(c) {          // stored on the printer, shown on the page "Zeitraffer"; nothing lands in the downloads
  if (!c || photoBusy) return;
  photoBusy = true;
  try {
    let blob = feed(c).blob;
    try { const r = await fetch(c.snapshot_url, {cache: 'no-store'}); if (r.ok) blob = await r.blob(); } catch (x) {}
    if (!blob) return toast('noch kein Bild', true);
    const f = new FormData(); f.append('root', 'config'); f.append('path', 'fotos');
    f.append('file', blob, `${new Date().toLocaleString('sv-SE').replace(/[: ]/g, '-')}_${c.id}.jpg`);
    await api('server/files/upload', {method: 'POST', body: f});
    toast('Foto ' + c.id + ' gespeichert (Seite „Zeitraffer“)');
    if (page === PAGES.Zeitraffer) page.photos();
  } catch (e) { toast('Foto nicht gespeichert: ' + e.message, true); }
  finally { photoBusy = false; }
}
function openViewer(id) {
  const v = $('#viewer'); let c = cameras.find(c => c.id === id); if (!c) return;
  let z = 1, x = 0, y = 0, drag = null;
  v.innerHTML = `<div class="row">${cameras.map(k => `<button data-v="${esc(k.id)}">${esc(k.name)}</button>`).join('')}<span class="grow"></span><span data-fps="${esc(id)}"></span><button data-z="1.3">＋</button><button data-z="0.77">－</button><button data-z="0">1:1</button><button id="vphoto">${T('Foto')}</button><button id="vlight">${T('Licht')}</button><button id="vclose">${T('Schließen')}</button></div><div class="stage"><img data-cam="${esc(id)}" draggable="false"></div><div class="row muted">Mausrad oder Strg + Mausrad: zoomen · ziehen: verschieben · Esc: schließen</div>`;
  v.hidden = false;
  const stage = $('.stage', v), img = $('img', v), f = feed(c); if (f.url) img.src = f.url;
  const apply = () => { img.style.transform = `translate(${x}px,${y}px) scale(${z})`; };
  const zoom = (k, px, py) => {
    const r = img.getBoundingClientRect(), nz = Math.min(8, Math.max(1, z * k)), q = nz / z;
    x += (px - r.left) * (1 - q); y += (py - r.top) * (1 - q); z = nz; if (z === 1) x = y = 0; apply();
  };
  stage.onwheel = e => { e.preventDefault(); zoom(e.deltaY < 0 ? 1.2 : 0.83, e.clientX, e.clientY); };
  stage.onpointerdown = e => { drag = [e.clientX - x, e.clientY - y]; stage.setPointerCapture(e.pointerId); };
  stage.onpointermove = e => { if (drag && z > 1) { x = e.clientX - drag[0]; y = e.clientY - drag[1]; apply(); } };
  stage.onpointerup = () => drag = null;
  v.onclick = e => {
    const t = e.target.closest('button'); if (!t) return;
    if (t.dataset.v) openViewer(t.dataset.v);
    if (t.dataset.z !== undefined) { const r = stage.getBoundingClientRect(); if (t.dataset.z === '0') { z = 1; x = y = 0; apply(); } else zoom(+t.dataset.z, r.left + r.width / 2, r.top + r.height / 2); }
    if (t.id === 'vphoto') photo(c);
    if (t.id === 'vlight') light();
    if (t.id === 'vclose') closeViewer();
  };
}
const closeViewer = () => { $('#viewer').hidden = true; $('#viewer').innerHTML = ''; };
addEventListener('keydown', e => { if (e.key === 'Escape') { closeViewer(); $('#modal').hidden = true; } });

// ------------------------------------------------------------------ actions
const light = (name = 'light_chamber') => run(fetch('/instant/pin?name=' + name + '&value=' + ((P['output_pin ' + name]?.value || 0) > 0 ? 0 : 1), {method: 'POST'}).then(r => { if (!r.ok) throw new Error('Licht: Klipper antwortet nicht'); }), '');
// Klipper runs one command after the other: a second button would wait silently behind the first one.
// So: one action at a time, shown at once, the other buttons locked until it is finished (light, pause,
// stop and emergency stop always work).
let busy = null;
const machineBusy = () => P.idle_timeout?.state === 'Printing' && !['printing', 'paused'].includes(P.print_stats?.state);
const busyText = () => busy ? busy.label : machineBusy() ? 'eine Aktion' : '';
function abortMotion() { if (busy) { busy.controller.abort(); setBusy(null); } }
function setBusy(b) { busy = b; document.body.classList.toggle('busy', !!(b || machineBusy())); const st = $('#state'); if (b && st) { st.textContent = T('arbeitet: ') + b.label; st.className = 'pill warn'; } }
async function motion(script, label, completion = null) {
  if (busy || machineBusy()) return toast(T('Drucker arbeitet gerade') + ' (' + busyText() + '). ' + T('Bitte warten bis fertig, oder Notaus.'), true);
  // While printing, nothing that moves the head or changes the tool is sent: it would run between two print lines.
  // Paused is fine (the head is parked, Resume brings it back). Lights, fans and temperatures never move anything.
  if (P.print_stats?.state === 'printing' && !/^(M10[67]|M104|M140|M141|SET_PIN|SET_FAN|TURN_OFF_HEATERS|SET_HEATER)/.test(script)) {
    return toast(label + ': ' + T('geht nicht während des Drucks.') + ' ' + T('Erst pausieren: dann fährt der Kopf sicher weg und es geht wieder.'), true);
  }
  const action = {label, since: Date.now(), controller: new AbortController()};
  setBusy(action);
  toast(label + ': ' + T('gestartet'));
  try {
    const options = {method: 'POST', signal: action.controller.signal};
    await api('printer/gcode/script?script=' + encodeURIComponent(script), options);
    if (completion) {
      const log = (await api('server/gcode_store?count=80')).gcode_store;
      const confirmed = log.some(e => e.type === 'response' && e.message.trim() === 'echo: ' + completion);
      if (!confirmed) throw new Error('Klipper hat den Abschluss nicht bestätigt. Details stehen in der Konsole.');
    }
    toast(label + ': ' + T('fertig'));
  }
  catch (e) { if (!action.controller.signal.aborted) toast(label + ': ' + e.message, true); }
  finally { if (busy === action) setBusy(null); }
}
const NOZZLES = [0,1,2,3,6,7,8,9];
const MACROS = [['Kalibrieren', 'DX_CALIBRATE'], ['Selbsttest', 'DX_SELFTEST'], ['Filament rein', 'DX_FILAMENT_IN'], ['Filament raus', 'DX_FILAMENT_OUT'], ['Licht', 'LICHT'], ['Kopf parken', 'DX_KOPF_HALT'], ['Düse reinigen', 'DX_DUESE_REINIGEN'], ['Bett-Mesh messen', 'DX_CAL_MESH']];
const macroButtons = () => MACROS.map(([n, g]) => `<button data-macro="${g}" data-label="${n}">${T(n)}</button>`).join('') + '<button data-offsets>Düsenversatz kalibrieren</button><button data-macro="G28" data-label="Nullpunkt">⌂ G28</button>';
async function job(what) {
  if (what === 'cancel' && S.askStop && !await ask('Druck abbrechen?', 'Der laufende Druck wird beendet.', 'Stopp')) return;
  if (what !== 'cancel') return run(post('printer/print/' + what), what === 'pause' ? 'Pause angefordert' : '');
  // A running start macro holds the G-code lock, so a stop waits behind it: after 6 s restart Klipper (heaters off, job ends, Home works again).
  const t = new AbortController(), timer = setTimeout(() => t.abort(), 6000);
  try { await api('printer/print/cancel', {method: 'POST', signal: t.signal}); clearTimeout(timer); toast('Druck abgebrochen'); }
  catch (e) { clearTimeout(timer); toast('Stopp hängt: Notstopp, Klipper startet neu (etwa 20 s)', true); run(post('printer/restart'), 'Klipper startet neu'); }
}
async function startPrint(file) {
  if (printing()) return toast('Es läuft schon ein Druck', true);
  if (await NACHT.askStart(file)) { run(post('printer/print/start?filename=' + encodeURIComponent(file)), 'Druck gestartet'); location.hash = '#Dashboard'; }
}
async function setTemp(heater, now) {
  const m = $('#modal');
  m.innerHTML = `<div><h3>Zieltemperatur</h3><p class="row"><input type="number" id="tval" min="0" max="350" value="${now || 0}"> °C</p><div class="row" style="justify-content:flex-end"><button data-a="0">${T('Abbrechen')}</button><button class="primary" data-a="1">OK</button></div></div>`;
  m.hidden = false; $('#tval').select();
  m.onclick = e => { const a = e.target.dataset.a; if (a === undefined && e.target !== m) return; const v = +$('#tval').value; m.hidden = true; if (a === '1') gcode(`SET_HEATER_TEMPERATURE HEATER=${heater} TARGET=${v}`); };
}
const HEATERS = [['extruder', 'extruder', 'Düse', '#e5534b'], ['heater_bed', 'heater_bed', 'Bett', '#4d9bff'], ['heater_generic chamber', 'chamber', 'Kammer', '#2ec866']];

// ------------------------------------------------------------------ dashboard panels
let temps = null, lastTempAt = 0;
async function loadTemps() {
  try {
    const s = await api('server/temperature_store?include_monitors=false');
    temps = HEATERS.map(([obj, , , col]) => ({col, v: (s[obj]?.temperatures || []).slice(-600)}));
  } catch (x) {}
}
function drawGraph(cv) {
  if (!cv || !temps) return;
  const w = cv.clientWidth * devicePixelRatio | 0, h = cv.clientHeight * devicePixelRatio | 0;
  cv.width = w; cv.height = h;
  const g = cv.getContext('2d'), max = Math.max(80, ...temps.flatMap(t => t.v)) * 1.1;
  g.strokeStyle = '#8884'; g.fillStyle = '#888'; g.font = 11 * devicePixelRatio + 'px sans-serif';
  for (let v = 0; v < max; v += max > 160 ? 100 : 25) { const y = h - v / max * h; g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); g.fillText(v + '°', 2, y - 3); }
  for (const t of temps) { g.strokeStyle = t.col; g.lineWidth = 1.6 * devicePixelRatio; g.beginPath(); t.v.forEach((v, i) => { const x = i / Math.max(1, t.v.length - 1) * w, y = h - v / max * h; i ? g.lineTo(x, y) : g.moveTo(x, y); }); g.stroke(); }
}
// The slicer's M73 progress comes in whole percent: take the remaining time when the percent changes, then count it down evenly.
let restAt = null;
function restTime(pr, used) {
  if (!printing()) { restAt = null; return 0; }
  if (pr <= 0.02) return meta.estimated_time ? Math.max(meta.estimated_time - used, 0) : 0;
  if (!restAt || restAt.pr !== pr || used < restAt.used) restAt = {pr, used, rest: used / pr - used};
  return Math.max(restAt.rest - (used - restAt.used), 0);
}
function jobHtml() {
  const ps = P.print_stats || {}, pr = P.display_status?.progress || 0, used = ps.print_duration || 0;
  // measured speed and tool changes (moonraker/components/d5x_restzeit.py); the slicer's percent only until the G-code is read
  // with the night mode the speed changes on the way: then its own finish time counts (moonraker/components/d5x_nacht.py)
  const rest = NACHT.rest() ?? (printing() && measuredRest != null ? measuredRest : restTime(pr, used));
  // the slicer's time leaves out heating and the start macro: show the real total next to it
  const total = rest ? ` · gesamt ca. ${dur((ps.total_duration || 0) + rest)}${meta.estimated_time ? ' (Slicer ' + dur(meta.estimated_time) + ' ohne Aufheizen)' : ''}` : '';
  const layer = ps.info?.current_layer != null ? ` · Lage ${ps.info.current_layer}/${ps.info.total_layer || '?'}` : '';
  const th = meta.thumbnails?.at(-1);
  if (!ps.filename) return `<p class="muted">${T('kein Auftrag')}. Aus dem Slicer senden oder unter „${T('Dateien')}“ starten.</p>`;
  const dir = ps.filename.includes('/') ? ps.filename.slice(0, ps.filename.lastIndexOf('/') + 1) : '';
  return `<div class="row">${th ? `<img class="thumb" src="server/files/gcodes/${path(dir + th.relative_path)}" alt="">` : ''}<b style="word-break:break-all;flex:1">${esc(ps.filename)}</b></div>
  <div class="row"><span class="big">${Math.floor(pr * 100)} %</span><span class="muted">${rest ? 'Rest ' + dur(rest) + ' · fertig ' + new Date(Date.now() + rest * 1000).toLocaleTimeString('de-DE', {hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Berlin'}) + total : dur(ps.total_duration)}${layer}</span></div>
  <div class="bar"><i style="width:${(pr * 100).toFixed(1)}%"></i></div>${NACHT.line()}${STROM.line()}
  <div class="row fill">${printing() ? `<button class="primary" data-job="${ps.state === 'paused' ? 'resume' : 'pause'}">${T(ps.state === 'paused' ? 'Weiter' : 'Pause')}</button><button class="danger" data-job="cancel">${T('Stopp')}</button>` : `<button class="primary" data-print="${esc(ps.filename)}">${T('Nochmal drucken')}</button>`}</div>`;
}
function toolsHtml() {
  const act = activeTool(), e = P.extruder || {};
  const types = matList(meta.filament_type), cols = meta.filament_colors?.length ? meta.filament_colors : meta.extruder_colors || [];
  return '<div class="tools">' + Array.from({length: 10}, (_, t) => {
    if (t === 4) return '<div class="tool tool-empty" title="T4: leerer Wechselplatz"><i aria-hidden="true"></i><b>T4</b><small>Wechselplatz</small><small>Leer</small></div>';
    const slot = NOZZLES.indexOf(t);
    const color = /^#[0-9a-f]{6}$/i.test(cols[slot]) ? cols[slot] : PALETTE[slot];
    const icon = t === 5 ? '<i class="pen">&#9998;</i>' : `<i style="background:${color}"></i>`;
    const detail = t === 5 ? 'Stift' : esc(types[slot] || '');
    const state = t === act ? (t === 5 ? '' : Math.round(e.temperature || 0) + '° · ') + T('im Kopf') : T('im Dock');
    return `<button class="tool${act === t ? ' on' : ''}" data-tool="${t}">${icon}<b>T${t}</b><small>${detail}</small><small>${state}</small></button>`;
  }).join('') + '</div>';
}

function nozzleOffsets() {
  const m = $('#modal'), sv = P.save_variables?.variables || {};
  const hasPin = Boolean(P.tools_calibrate), hasEddy = Boolean(P.d5x_eddy_xy);
  const measured = t => [
    sv.dx_sim_xy_pin?.[t] ? 'Pin ✓' : '',
    sv.dx_sim_xy_eddy?.[t] ? 'Wirbelstrom ✓' : '',
  ].filter(Boolean).join(' · ');
  m.innerHTML = `<div class="offset-dialog" role="dialog" aria-modal="true" aria-labelledby="offset-title">
    <h3 id="offset-title">Düsenversatz kalibrieren</h3>
    <div class="offset-toolbar"><strong>Düsen</strong><button data-o="all">Alle auswählen</button></div>
    <div class="offset-grid">${NOZZLES.map((t, i) => `<label class="offset-tool">
      <input type="checkbox" name="offset-tool" value="${t}"${activeTool() === t ? ' checked' : ''}>
      <span class="dot" style="background:${PALETTE[i]}"></span><b>T${t}</b>
      <small>${activeTool() === t ? 'Im Kopf' : 'Im Dock'}</small>
      ${measured(t) ? `<small class="offset-measured">${measured(t)}</small>` : ''}
    </label>`).join('')}</div>
    <label class="offset-method">Messmethode <select id="offset-method">
      <option value="PIN"${hasPin ? '' : ' disabled'}>Kontaktpin</option>
      <option value="EDDY"${hasEddy ? '' : ' disabled'}>Wirbelstromsensor</option>
      <option value="BOTH"${hasPin && hasEddy ? '' : ' disabled'}>Beide Sensoren</option>
      <option value="K3">Betttaster und K3-Kamerafahrt</option>
    </select></label>
    <div class="row offset-footer"><button data-o="cancel">Abbrechen</button><button class="primary" data-o="start"></button></div>
  </div>`;
  const boxes = [...m.querySelectorAll('[name="offset-tool"]')];
  const start = m.querySelector('[data-o="start"]');
  const update = () => {
    const n = boxes.filter(c => c.checked).length;
    start.disabled = !n;
    start.textContent = n === 1 ? '1 Düse kalibrieren' : n + ' Düsen kalibrieren';
  };
  m.hidden = false;
  update();
  boxes.forEach(c => c.addEventListener('change', update));
  m.onclick = e => {
    const action = e.target.dataset.o;
    if (action === 'all') { boxes.forEach(c => { c.checked = true; }); update(); }
    if (action === 'cancel' || e.target === m) m.hidden = true;
    if (action !== 'start') return;
    if (['printing', 'paused'].includes(P.print_stats?.state)) return toast('Düsenversatz nur im Leerlauf.', true);
    const tools = boxes.filter(c => c.checked).map(c => Number(c.value)).filter(t => NOZZLES.includes(t));
    const method = m.querySelector('#offset-method').value;
    if (!tools.length || !['K3','PIN','EDDY','BOTH'].includes(method)) return;
    const request = crypto.randomUUID().replaceAll('-', '');
    m.hidden = true;
    motion('DX_DUESENVERSATZ TOOLS=' + tools.join(',') + ' METHOD=' + method + ' REQUEST=' + request,
      'Düsenversatz', 'DX_OFFSET_DONE ' + request);
  };
  (boxes.find(c => c.checked) || boxes[0]).focus();
}

const tempsHtml = () => '<table>' + HEATERS.filter(h => P[h[0]]).map(([obj, name, label, col]) => `<tr><td><span class="dot" style="background:${col}"></span>${label}</td><td><b>${(P[obj].temperature || 0).toFixed(1)}°</b></td><td><button data-temp="${name}" data-now="${P[obj].target || 0}">Ziel ${Math.round(P[obj].target || 0)}°</button></td></tr>`).join('') + `</table><div class="row" style="margin:8px 0"><button data-macro="TURN_OFF_HEATERS" data-label="Abkühlen">${T('Abkühlen')}</button></div>`;
let step = 10;
const moveHtml = () => { const p = P.motion_report?.live_position || [0, 0, 0]; return `<p class="muted">X ${p[0].toFixed(1)} · Y ${p[1].toFixed(1)} · Z ${p[2].toFixed(1)}</p>
  <div class="row">${[0.1, 1, 10, 50].map(s => `<button data-step="${s}" class="${s === step ? 'primary' : ''}">${s} mm</button>`).join('')}</div>
  <div class="row fill" style="margin-top:8px">${['X-', 'Y+', 'X+', 'Z+'].map(a => `<button data-move="${a}">${a}</button>`).join('')}</div>
  <div class="row fill" style="margin-top:8px"><button data-macro="G28" data-label="Nullpunkt">⌂</button>${['Y-', 'Z-'].map(a => `<button data-move="${a}">${a}</button>`).join('')}<button data-macro="M84" data-label="Motoren aus">Motoren aus</button></div>`; };
const extruderHtml = () => `<p class="muted">${P.extruder?.can_extrude ? 'Düse ist warm' : 'Düse zu kalt zum Fördern'}</p><div class="row fill"><button data-e="5">Fördern 5 mm</button><button data-e="-5">Zurück 5 mm</button></div>
  <div class="row fill" style="margin-top:8px"><button data-macro="DX_FILAMENT_IN" data-label="Filament rein">${T('Filament rein')}</button><button data-macro="DX_FILAMENT_OUT" data-label="Filament raus">${T('Filament raus')}</button></div>`;
const LIGHTS = [['light_chamber', 'Kammer'], ['light_station', 'Station'], ['light_cam_k1', 'Kamera K1'], ['light_cam_k2', 'Kamera K2']];
const fanHtml = () => `<div class="line"><span>Bauteillüfter ${Math.round((P.fan?.speed || 0) * 100)} %</span><span class="row">${[0, 50, 100].map(v => `<button data-fan="${v}">${v}</button>`).join('')}</span></div>` +
  LIGHTS.filter(l => P['output_pin ' + l[0]]).map(([n, label]) => `<div class="line"><span>${label}</span><input type="checkbox" class="sw" data-light="${n}" ${P['output_pin ' + n].value > 0 ? 'checked' : ''}></div>`).join('');

let store = [], storeAt = 0;
async function loadConsole() { try { store = (await api('server/gcode_store?count=300')).gcode_store; } catch (x) {} }
function consoleHtml(list) {
  let l = list.filter(m => !(S.hideTemps && /^(ok\s*)?(T\d?|B|C):\s*\d/.test(m.message)));
  if (S.newestFirst) l = [...l].reverse();
  return l.map(m => `<div class="${m.type === 'command' ? 'cmd' : /^!!|error/i.test(m.message) ? 'err' : ''}">${S.stamps ? '<span class="muted">' + new Date(m.time * 1000).toLocaleTimeString('de-DE') + '</span> ' : ''}${esc(m.message.replace(/^\/\/ /, ''))}</div>`).join('');
}
let commands = [];
const consoleInput = () => `<form class="row" data-send style="margin-top:8px"><input type="text" list="cmds" placeholder="Befehl …" style="flex:1" autocomplete="off"><datalist id="cmds">${commands.map(c => `<option value="${esc(c)}">`).join('')}</datalist><button class="primary">${T('Senden')}</button></form>`;
function fillConsole(el) {
  if (!el) return;
  const stick = el.scrollHeight - el.scrollTop - el.clientHeight < 30;
  if (html(el, consoleHtml(store)) && !S.newestFirst && (stick || !el._seen)) el.scrollTop = el.scrollHeight;
  el._seen = true;
}

// Bed mesh as a colour map (like the Klipper mesh view, seen from above): blue lower, red higher than the middle.
// Klipper corrects every move with it while it is active (the print start measures it under the part).
function meshHtml() {
  const b = P.bed_mesh, m = b?.probed_matrix;
  const btn = `<div class="row fill" style="margin-top:8px"><button data-macro="DX_CAL_MESH" data-label="Bett-Mesh messen">${T('Bett-Mesh messen')}</button></div>`;
  if (!m || !m.length || !m[0].length) return '<p class="muted">Noch kein Mesh gemessen.</p>' + btn;
  const ny = m.length, nx = m[0].length, all = m.flat(), lo = Math.min(...all), hi = Math.max(...all), span = Math.max(1e-6, hi - lo);
  const mid = all.reduce((a, v) => a + v, 0) / all.length, half = Math.max(Math.abs(hi - mid), Math.abs(lo - mid), 0.02);
  const col = v => { const k = Math.max(-1, Math.min(1, (v - mid) / half)); const a = Math.abs(k);
    const [r, g, bl] = k > 0 ? [215, 48, 39] : [49, 104, 189]; return `rgb(${Math.round(245 + (r - 245) * a)},${Math.round(245 + (g - 245) * a)},${Math.round(245 + (bl - 245) * a)})`; };
  const W = 220, cw = W / nx, ch = W / ny;
  let cells = '';
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const v = m[ny - 1 - j][i];
    cells += `<rect x="${(i * cw).toFixed(1)}" y="${(j * ch).toFixed(1)}" width="${(cw + .5).toFixed(1)}" height="${(ch + .5).toFixed(1)}" fill="${col(v)}"><title>${v.toFixed(3)} mm</title></rect>`;
    if (nx <= 9) cells += `<text x="${((i + .5) * cw).toFixed(1)}" y="${((j + .5) * ch + 4).toFixed(1)}" text-anchor="middle" font-size="10" fill="#222">${(v - mid >= 0 ? '+' : '') + (v - mid).toFixed(2)}</text>`;
  }
  const svg = `<svg viewBox="0 0 ${W} ${W}" width="100%" style="max-width:260px;display:block;margin:auto"><defs><clipPath id="bedc"><circle cx="${W / 2}" cy="${W / 2}" r="${W / 2}"/></clipPath></defs><g clip-path="url(#bedc)">${cells}</g><circle cx="${W / 2}" cy="${W / 2}" r="${W / 2 - .5}" fill="none" stroke="currentColor" stroke-opacity=".4"/></svg>`;
  const legend = `<div class="row" style="justify-content:center;gap:6px;font-size:12px;margin-top:6px"><span>${(lo - mid).toFixed(2)}</span><span style="width:120px;height:10px;border-radius:5px;background:linear-gradient(90deg,${col(mid - half)},${col(mid)},${col(mid + half)})"></span><span>+${(hi - mid).toFixed(2)} mm</span></div>`;
  return `<div class="line"><span>Unebenheit</span><b>${span.toFixed(3)} mm</b></div><div class="line"><span>Ausgleich</span><b>${b.profile_name ? 'aktiv (' + esc(b.profile_name) + ')' : 'aus'}</b></div>` + svg + legend + btn;
}

const PANELS = {
  werkzeuge: ['Werkzeuge', toolsHtml], auftrag: ['Druckauftrag', jobHtml], temp: ['Temperaturen', () => tempsHtml()], kameras: ['Kameras', null],
  makros: ['Makros', () => `<div class="row fill">${macroButtons()}</div>`], kopf: ['Bewegen', moveHtml], extruder: ['Extruder', extruderHtml],
  luefter: ['Lüfter und Licht', fanHtml], konsole: ['Konsole', null], verlauf: ['Letzte Drucke', null], mesh: ['Bett-Mesh', () => meshHtml()]};
const card = (title, body, id = '') => `<section class="card"><h2>${title}</h2><div ${id ? `id="${id}"` : ''}>${body}</div></section>`;

// ------------------------------------------------------------------ pages
let page = {};
const PAGES = {
  Dashboard: {icon: '▦', render() {
    const make = n => {
      if (!PANELS[n] || S.hidden.includes(n)) return '';
      const [t] = PANELS[n];
      let body = '';
      if (n === 'kameras') body = camGrid(true);
      if (n === 'konsole') body = '<div class="console small" id="dcon"></div>' + consoleInput();
      if (n === 'temp') return card(T(t), '<div id="p-temp"></div><canvas class="graph" id="graph"></canvas>');
      return card(T(t), body, n === 'kameras' || n === 'konsole' ? '' : 'p-' + n);
    };
    const left = S.panels.filter(n => !S.right.includes(n)), right = S.panels.filter(n => S.right.includes(n));
    main.innerHTML = `<div class="cols"><div class="col">${left.map(make).join('')}</div><div class="col">${right.map(make).join('')}</div></div>`;
    loadTemps().then(() => drawGraph($('#graph')));
    if ($('#p-verlauf')) api('server/history/list?limit=5&order=desc').then(r => html($('#p-verlauf'), historyTable(r.jobs))).catch(() => {});
    this.update();
  }, update() {
    for (const [n, [, fn]] of Object.entries(PANELS)) { const el = $('#p-' + n); if (el && fn && !el.contains(document.activeElement?.closest('input,select'))) html(el, fn()); }
    if (Date.now() - lastTempAt > 3000) { lastTempAt = Date.now(); loadTemps().then(() => drawGraph($('#graph'))); }
    if ($('#dcon') && Date.now() - storeAt > 2000) { storeAt = Date.now(); loadConsole().then(() => fillConsole($('#dcon'))); }
  }},

  Webcam: {icon: '◉', render() {
    main.innerHTML = `<div class="row" style="margin-bottom:10px"><button data-light="light_chamber">${T('Licht')}</button>${cameras.map(c => `<button data-photo="${esc(c.id)}">${T('Foto')} ${esc(c.id)}</button>`).join('')}<span class="muted">Bild antippen: groß ansehen und zoomen</span></div>` + '<div class="fit">' + camGrid(false) + '</div>';
  }},

  Konsole: {icon: '›_', render() {
    main.innerHTML = `<div class="cols"><div class="col" style="flex:2">${card(T('Konsole'), `<div class="row" style="margin-bottom:8px"><label class="row"><input type="checkbox" class="sw" data-set="stamps" ${S.stamps ? 'checked' : ''}> Uhrzeit</label><label class="row"><input type="checkbox" class="sw" data-set="hideTemps" ${S.hideTemps ? 'checked' : ''}> Temperaturmeldungen ausblenden</label></div><div class="console" id="con"></div>` + consoleInput())}</div>
      <div class="col">${card(T('Makros'), `<div class="row fill">${macroButtons()}</div>`)}</div></div>`;
    loadConsole().then(() => fillConsole($('#con')));
  }, update() { if (Date.now() - storeAt > 1000) { storeAt = Date.now(); loadConsole().then(() => fillConsole($('#con'))); } }},

  Dateien: {icon: '▤', files: [], meta: {}, sel: null, dir: '', async render() {
    main.innerHTML = `<div class="cols"><div class="col" style="flex:1.6">${card(T('Dateien'), `<div class="row" style="margin-bottom:8px"><label class="btn">${T('Hochladen')}<input type="file" data-upload accept=".gcode,.g" hidden></label><input type="text" id="search" placeholder="Suchen …"><select id="sort"><option value="neu">Neueste zuerst</option><option value="name">Nach Name</option></select></div><div class="scroll" id="flist">lädt …</div>`)}</div><div class="col">${card('Vorschau', '<p class="muted">Datei anklicken</p>', 'fprev')}</div></div>`;
    $('#sort').value = S.sort;
    $('#sort').onchange = e => { S.sort = e.target.value; saveSettings(); this.list(); };
    $('#search').oninput = () => this.list();
    try { this.files = await api('server/files/list?root=gcodes'); } catch (e) { return toast(e.message, true); }
    this.list();
    if (this.files.length) this.select(this.sel && this.files.some(f => f.path === this.sel) ? this.sel : this.sorted()[0].path);
  }, sorted() {
    return [...this.files].sort((a, b) => S.sort === 'name' ? a.path.localeCompare(b.path) : b.modified - a.modified);
  }, async info(p) {
    return this.meta[p] ??= await api('server/files/metadata?filename=' + encodeURIComponent(p)).catch(() => ({}));
  }, thumb(p, m, big) {
    const t = big ? m.thumbnails?.at(-1) : m.thumbnails?.[0];
    const dir = p.includes('/') ? p.slice(0, p.lastIndexOf('/') + 1) : '';
    return t ? `<img class="${big ? 'preview' : 'thumb'}" src="server/files/gcodes/${path(dir + t.relative_path)}" alt="">` : big ? '' : '<div class="thumb"></div>';
  }, list() {
    const q = $('#search')?.value.toLowerCase() || '', c = k => S.columns.includes(k);
    const rows = this.sorted().filter(f => f.path.toLowerCase().includes(q)).slice(0, 100);
    const el = $('#flist'); if (!el) return;
    el.innerHTML = `<table><tr>${c('bild') ? '<th></th>' : ''}<th>Datei</th>${c('dauer') ? '<th>Dauer</th>' : ''}${c('gramm') ? '<th>Filament</th>' : ''}${c('tools') ? '<th>Werkzeuge</th>' : ''}${c('datum') ? '<th>Datum</th>' : ''}</tr>` +
      rows.map(f => { const m = this.meta[f.path] || {}; return `<tr class="pick${f.path === this.sel ? ' sel' : ''}" data-file="${esc(f.path)}">${c('bild') ? `<td>${this.thumb(f.path, m)}</td>` : ''}<td style="word-break:break-all">${esc(f.path)}</td>${c('dauer') ? `<td>${m.estimated_time ? dur(m.estimated_time) : '–'}</td>` : ''}${c('gramm') ? `<td>${m.filament_weight_total ? Math.round(m.filament_weight_total) + ' g' : '–'}</td>` : ''}${c('tools') ? `<td>${this.toolDots(m)}</td>` : ''}${c('datum') ? `<td>${day(f.modified)}</td>` : ''}</tr>`; }).join('') + '</table>' + (rows.length ? '' : '<p class="muted">keine Dateien</p>');
    const missing = rows.filter(f => !this.meta[f.path]).slice(0, 8);
    if (missing.length) Promise.all(missing.map(f => this.info(f.path))).then(() => this.list());
  }, toolDots(m) {
    // the slicer does not always write referenced_tools: tools that use filament count as well
    const w = m.filament_weights || [], t = [...new Set([...(m.referenced_tools || []), ...w.map((g, i) => g > 0 ? i : -1).filter(i => i >= 0)])].sort();
    return t.length ? t.map(i => `<span class="dot" style="background:${PALETTE[i % 8]}"></span>T${i | 0}`).join(' ') : '–';
  }, async select(p) {
    this.sel = p; this.list();
    const m = await this.info(p), el = $('#fprev'); if (!el || this.sel !== p) return;
    el.innerHTML = `${this.thumb(p, m, true)}<h3 style="word-break:break-all">${esc(p)}</h3>
      <div class="line"><span>Dauer</span><b>${m.estimated_time ? dur(m.estimated_time) : '–'}</b></div><div class="line"><span>Filament</span><b>${m.filament_weight_total ? Math.round(m.filament_weight_total) + ' g' : m.filament_total ? (m.filament_total / 1000).toFixed(1) + ' m' : '–'}</b></div>
      <div class="line"><span>Material</span><b>${esc(matText(m.filament_type))}</b></div><div class="line"><span>Höhe / Lage</span><b>${m.object_height || '–'} / ${m.layer_height || '–'} mm</b></div><div class="line"><span>Werkzeuge</span><b>${this.toolDots(m)}</b></div>
      <div class="row fill" style="margin-top:10px"><button class="primary" data-print="${esc(p)}">${T('Drucken')}</button><button class="danger" data-delete="${esc(p)}">${T('Löschen')}</button></div>`;
  }},

  Verlauf: {icon: '↺', async render() {
    main.innerHTML = card(T('Statistik'), '<div class="stats" id="stats"></div>') + `<div class="cols" style="margin-top:12px"><div class="col">${card('Druckstunden je Tag (14 Tage)', '<div class="chart" id="chart"></div>')}</div><div class="col" style="flex:1.5">${card(T('Letzte Drucke'), '<div class="scroll" id="hist">lädt …</div>')}</div></div>`;
    try {
      const [tot, list, db] = await Promise.all([api('server/history/totals'), api('server/history/list?limit=100&order=desc'), api('server/database/item?namespace=dtc').catch(() => ({})), STROM.get()]);
      const t = tot.job_totals, jobs = list.jobs, done = jobs.filter(j => j.status === 'completed').length, ended = jobs.filter(j => j.status !== 'in_progress' && (j.status === 'completed' || j.print_duration >= 60)).length;   // jobs stopped within a minute are start-ups that never printed, not failed prints
      $('#stats').innerHTML = [[t.total_jobs | 0, 'Drucke'], [ended ? Math.round(done / ended * 100) + ' %' : '–', 'erfolgreich'], [dur(t.total_print_time), 'Druckzeit'], [(t.total_filament_used / 1000).toFixed(1) + ' m', 'Filament']].map(([a, b]) => `<div><b>${a}</b>${b}</div>`).join('');
      const days = [...Array(14)].map((_, i) => { const d = new Date(); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - 13 + i); return d; });
      const hours = days.map(d => jobs.filter(j => new Date(j.start_time * 1000).toDateString() === d.toDateString()).reduce((a, j) => a + j.print_duration / 3600, 0));
      const max = Math.max(0.1, ...hours);
      $('#chart').innerHTML = days.map((d, i) => `<div title="${hours[i].toFixed(2)} h"><i style="height:${hours[i] / max * 90}%"></i>${d.getDate()}.</div>`).join('');
      $('#hist').innerHTML = historyTable(jobs, db.value || {});
    } catch (e) { toast(e.message, true); }
  }},

  Maschine: {icon: '⚙', file: null, async render() {
    main.innerHTML = `<div class="cols"><div class="col">${card(T('Neustart'), `<div class="row fill"><button data-sys="printer/restart">Klipper</button><button data-sys="printer/firmware_restart">Firmware</button></div><div class="row fill" style="margin-top:8px"><button data-sys="machine/reboot">Rechner neu</button><button class="danger" data-sys="machine/shutdown">${T('Ausschalten')}</button></div>`)}
      ${card(T('System'), 'lädt …', 'sys')}${card('Stromzähler', STROM.card(), 'strom')}${card(T('Protokolle'), '<div class="row fill"><a class="btn" href="server/files/klippy.log" download>klippy.log</a><a class="btn" href="server/files/moonraker.log" download>moonraker.log</a></div><p class="muted">Experten-Ansicht (Mainsail) läuft auf Port <a href="" id="mainsail">81</a>.</p>')}</div>
      <div class="col" style="flex:1.8">${card(T('Konfiguration'), '<div id="cfg">lädt …</div>')}</div></div>`;
    $('#mainsail').href = location.hostname === '127.0.0.1' ? 'http://127.0.0.1:8110/' : `http://${location.hostname}:81/`;
    this.list(); this.update(true);
  }, async list() {
    this.file = null;
    try {
      const files = (await api('server/files/list?root=config')).filter(f => /\.(cfg|conf|css|json)$/i.test(f.path) && !f.path.startsWith('.'));
      const rank = f => /d5x|printer/.test(f.path) ? 0 : 1;
      files.sort((a, b) => rank(a) - rank(b) || a.path.localeCompare(b.path));
      html($('#cfg'), '<table>' + files.map(f => `<tr class="pick" data-cfg="${esc(f.path)}"><td>${esc(f.path)}</td><td class="muted">${day(f.modified)}</td><td>✎</td></tr>`).join('') + '</table>');
    } catch (e) { toast(e.message, true); }
  }, async open(p) {
    const text = await (await fetch('server/files/config/' + path(p), {cache: 'no-store'})).text();
    this.file = p;
    const el = $('#cfg'); el._h = null;
    el.innerHTML = `<div class="row" style="margin-bottom:8px"><b style="flex:1">${esc(p)}</b><button id="cback">Zurück</button><button class="primary" id="csave">${T('Speichern')}</button></div><textarea class="editor" spellcheck="false"></textarea><p class="muted">Vor dem Speichern wird eine Kopie in „sicherungen“ angelegt. Änderungen an .cfg wirken nach „Klipper“ neu starten.</p>`;
    const ta = $('textarea', el); ta.value = text;
    $('#cback').onclick = () => this.list();
    $('#csave').onclick = async () => {
      if (S.askSave && !await ask('Speichern?', p + ' wird überschrieben.', 'Speichern')) return;
      try {
        const stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-');
        await api('server/files/directory?path=config/sicherungen', {method: 'POST'}).catch(() => {});
        await post('server/files/copy', {source: 'config/' + p, dest: `config/sicherungen/${stamp}_${p.split('/').pop()}`});
        const f = new FormData(); f.append('root', 'config'); if (p.includes('/')) f.append('path', p.slice(0, p.lastIndexOf('/')));
        f.append('file', new Blob([ta.value]), p.split('/').pop());
        await api('server/files/upload', {method: 'POST', body: f});
        toast('Gespeichert');
      } catch (e) { toast('Nicht gespeichert: ' + e.message, true); }
    };
  }, at: 0, async update(now) {
    html($('#strom'), STROM.card());
    if (!now && Date.now() - this.at < 5000) return; this.at = Date.now();
    try {
      const [st, info] = await Promise.all([api('machine/proc_stats'), api('server/info')]);
      const mem = st.system_memory, cpu = st.system_cpu_usage?.cpu ?? 0;
      html($('#sys'), `<div class="line"><span>Rechner</span><b>${cpu.toFixed(0)} %</b></div><div class="line"><span>Speicher</span><b>${mem ? Math.round(mem.used / mem.total * 100) + ' %' : '–'}</b></div><div class="line"><span>Klipper</span><b>${esc(info.klippy_state)}</b></div><div class="line"><span>Warnungen</span><b>${info.warnings.length || 'keine'}</b></div><div class="line"><span>Läuft seit</span><b>${dur(st.system_uptime)}</b></div>`);
    } catch (x) {}
  }},

  Einstellungen: {icon: '☰', render() {
    const sw = (key, label) => `<div class="line"><span>${label}</span><input type="checkbox" class="sw" data-set="${key}" ${S[key] ? 'checked' : ''}></div>`;
    const sel = (key, label, opts) => `<div class="line"><span>${label}</span><select data-set="${key}">${opts.map(([v, t]) => `<option value="${v}" ${S[key] === v ? 'selected' : ''}>${t}</option>`).join('')}</select></div>`;
    const panelRows = S.panels.map((n, i) => `<div class="line"><span class="row"><input type="checkbox" class="sw" data-panel="${n}" ${S.hidden.includes(n) ? '' : 'checked'}> ${T(PANELS[n][0])}</span><span class="row"><button data-side="${n}">${S.right.includes(n) ? 'rechts' : 'links'}</button><button data-up="${i}" ${i ? '' : 'disabled'}>↑</button><button data-down="${i}" ${i < S.panels.length - 1 ? '' : 'disabled'}>↓</button></span></div>`).join('');
    const columns = [['bild', 'Vorschaubild'], ['dauer', 'Dauer'], ['gramm', 'Filament'], ['tools', 'Werkzeuge'], ['datum', 'Datum']].map(([k, t]) => `<div class="line"><span>${t}</span><input type="checkbox" class="sw" data-column="${k}" ${S.columns.includes(k) ? 'checked' : ''}></div>`).join('');
    main.innerHTML = `<div class="cols"><div class="col">${card(T('Aussehen'), sel('mode', 'Hell / dunkel', [['windows', 'wie Windows'], ['light', 'hell'], ['dark', 'dunkel']]) +
        `<div class="line"><span>Farbe</span><span class="row">${['#0a7a80', '#18a2a9', '#de6a14', '#2ec866', '#4d9bff', '#8c59cc', '#d93340'].map(c => `<button class="swatch${S.accent === c ? ' on' : ''}" style="background:${c}" data-accent="${c}" aria-label="${c}"></button>`).join('')}<input type="color" data-set="accent" value="${S.accent}"></span></div>` +
        sel('form', 'Form', [['rund', 'rund'], ['weich', 'sehr rund'], ['eckig', 'eckig']]) + sel('menu', 'Menü', [['text', 'mit Text'], ['icons', 'nur Symbole']]) + sel('lang', T('Sprache'), [['de', 'Deutsch'], ['en', 'English']]))}
      ${card(T('Kameras'), sw('fps', 'FPS im Bild') + sw('camName', 'Name im Bild') + cameras.map(c => `<div class="line"><span>${esc(c.name)}</span><input type="checkbox" class="sw" data-camera="${esc(c.id)}" ${!S.cams.length || S.cams.includes(c.id) ? 'checked' : ''}></div>`).join('') + sel('mainCam', 'Hauptkamera', cameras.map(c => [c.id, c.name])) + '<div class="line"><span>Fehlererkennung und Handy</span><a class="btn" href="#Überwachung">einstellen</a></div>')}</div>
      <div class="col">${card(T('Startseite'), panelRows)}${card(T('Dateien'), columns)}</div>
      <div class="col">${card(T('Nachtmodus'), NACHT.settings())}${card(T('Meldungen'), sw('noteDone', 'Druck fertig') + sw('noteError', 'Fehler oder Pause') + `<div class="line"><span>Windows-Meldungen</span>${!window.Notification ? '<span class="muted">hier nicht möglich</span>' : Notification.permission === 'granted' ? '<span class="pill ok">erlaubt</span>' : '<button id="allow">erlauben</button>'}</div>`)}
      ${card('Nachfragen', sw('askStop', 'Vor Stopp') + sw('askMove', 'Vor Bewegen im Druck') + sw('askOff', 'Vor Ausschalten') + sw('askSave', 'Vor Speichern'))}
      ${card('Slicer', sel('window', 'Browserfenster öffnen', [['druck', 'wenn ich drucke'], ['immer', 'bei jedem Slicer-Start'], ['nie', 'nie']]))}
      ${card('Konsole', sw('stamps', 'Uhrzeit') + sw('hideTemps', 'Temperaturmeldungen ausblenden') + sw('newestFirst', 'Neueste oben'))}
      <button id="reset">Alles auf Anfang</button></div></div>`;
    const allow = $('#allow'); if (allow) allow.onclick = () => Notification.requestPermission().then(() => this.render());
    $('#reset').onclick = async () => { if (await ask('Zurücksetzen?', 'Alle Einstellungen dieser Oberfläche gehen auf Anfang.')) { S = {...DEFAULTS}; await saveSettings(); this.render(); renderNav(); } };
  }}
};
function historyTable(jobs, db = {}) {
  const photos = db.foto || {};
  const result = {completed: ['fertig', 'ok'], cancelled: ['abgebrochen', 'warn'], in_progress: ['druckt', 'ok'], klippy_disconnect: ['unterbrochen', 'warn'], klippy_shutdown: ['Klipper-Fehler', 'bad'], interrupted: ['unterbrochen', 'warn']};
  return jobs.length ? '<table>' + jobs.map(j => { const [t, c] = result[j.status] || [j.status, 'bad']; const img = photos[j.job_id]; return `<tr>${img && img.startsWith('data:image/jpeg;base64,') ? `<td><img src="${esc(img)}" alt="" style="width:80px;border-radius:6px;display:block"></td>` : '<td></td>'}<td class="muted">${day(j.start_time)}</td><td style="word-break:break-all">${esc(j.filename)}</td><td><span class="pill ${c}">${T(t)}</span></td><td>${dur(j.print_duration > 30 ? j.print_duration : j.total_duration)}</td>${STROM.now?.eingerichtet ? `<td>${STROM.of(j)}</td>` : ''}<td>${j.exists ? `<button data-print="${esc(j.filename)}" title="${T('Nochmal drucken')}">↻</button>` : ''}</td></tr>`; }).join('') + '</table>' : '<p class="muted">noch keine Drucke</p>';
}

// ------------------------------------------------------------------ events
const main = $('#main');
async function upload(input) {
  const file = input.files[0]; if (!file) return;
  const f = new FormData(); f.append('root', 'gcodes'); f.append('file', file);
  await run(api('server/files/upload', {method: 'POST', body: f}), file.name + ' hochgeladen');
  input.value = '';
  if (page === PAGES.Dateien) page.render();
}
document.addEventListener('change', e => {
  const t = e.target, d = t.dataset;
  if (t.id === 'upload' || d.upload !== undefined) return upload(t);
  if (d.set) { S[d.set] = t.type === 'checkbox' ? t.checked : t.value; saveSettings(); renderNav(); if (['lang', 'accent'].includes(d.set)) page.render(); if (page === PAGES.Konsole) { const c = $('#con'); c._h = null; fillConsole(c); } }
  const toggle = (list, v, on) => on ? [...new Set([...list, v])] : list.filter(x => x !== v);
  if (d.panel) { S.hidden = toggle(S.hidden, d.panel, !t.checked); saveSettings(); }
  if (d.column) { S.columns = toggle(S.columns, d.column, t.checked); saveSettings(); }
  if (d.camera) { S.cams = toggle(S.cams.length ? S.cams : cameras.map(c => c.id), d.camera, t.checked); saveSettings(); }
  if (d.light && t.type === 'checkbox') gcode(`SET_PIN PIN=${d.light} VALUE=${t.checked ? 1 : 0}`);
});
document.addEventListener('submit', e => {
  e.preventDefault();
  const i = $('input', e.target), v = i.value.trim(); if (!v) return;
  i.value = ''; gcode(v).then(() => { storeAt = 0; });
});
document.addEventListener('click', async e => {
  const nav = $('#nav');
  if (e.target.closest('#burger')) return nav.classList.toggle('open');
  if (!e.target.closest('#nav')) nav.classList.remove('open');
  const t = e.target.closest('button,[data-open],tr[data-file],tr[data-cfg]'); if (!t) return;
  const d = t.dataset;
  if (t.id === 'estop') {
    abortMotion();
    return run(post('printer/emergency_stop'), 'Notaus ausgelöst');
  }
  if (t.id === 'restart') return run(post('printer/firmware_restart'), 'Neustart läuft, dauert etwa 20 Sekunden');
  if (d.open) return openViewer(d.open);
  if (d.offsets !== undefined) return busy || machineBusy() ? toast('Drucker arbeitet gerade.', true) : nozzleOffsets();
  if (d.macro) return d.macro === 'LICHT' ? light() : motion(d.macro, T(d.label));
  if (d.job) return job(d.job);
  if (d.print !== undefined) return startPrint(d.print);
  if (d.tool !== undefined) { if (await ask('Werkzeug T' + d.tool + ' holen?', 'Der Kopf fährt zu den Docks.')) motion('T' + (d.tool | 0), 'Werkzeugwechsel'); return; }
  if (d.temp) return setTemp(d.temp, +d.now);
  if (d.step) { step = +d.step; return page.update(); }
  if (d.move) return motion(`G91\nG1 ${d.move[0]}${d.move[1] === '-' ? '-' : ''}${step} F${d.move[0] === 'Z' ? 1800 : 6000}\nG90`, 'Bewegen');
  if (d.e) return motion(`M83\nG1 E${+d.e} F300`, 'Fördern');
  if (d.fan !== undefined) return gcode('M106 S' + Math.round(d.fan * 2.55));
  if (d.light) return light(d.light);
  if (d.photo) return photo(cameras.find(c => c.id === d.photo));
  if (d.file !== undefined) return PAGES.Dateien.select(d.file);
  if (d.delete !== undefined) { if (await ask('Löschen?', d.delete, 'Löschen')) { await run(api('server/files/gcodes/' + path(d.delete), {method: 'DELETE'}), 'Gelöscht'); PAGES.Dateien.sel = null; page.render(); } return; }
  if (d.cfg !== undefined) return PAGES.Maschine.open(d.cfg).catch(x => toast(x.message, true));
  if (d.sys) {
    const off = /reboot|shutdown/.test(d.sys);
    if (printing() ? !await ask('Während des Drucks neu starten?', 'Der laufende Druck geht verloren.') : off && S.askOff && !await ask('Wirklich?', t.textContent)) return;
    return run(post(d.sys), t.textContent + ': ausgeführt');
  }
  if (d.accent) { S.accent = d.accent; await saveSettings(); return page.render(); }
  if (d.side) { S.right = S.right.includes(d.side) ? S.right.filter(x => x !== d.side) : [...S.right, d.side]; await saveSettings(); return page.render(); }
  if (d.up !== undefined || d.down !== undefined) {
    const i = +(d.up ?? d.down), j = d.up !== undefined ? i - 1 : i + 1;
    [S.panels[i], S.panels[j]] = [S.panels[j], S.panels[i]]; await saveSettings(); return page.render();
  }
});

function renderNav() {
  const now = decodeURIComponent(location.hash.slice(1)) || 'Dashboard';
  $('#nav').innerHTML = Object.entries(PAGES).map(([n, p]) => `<a href="#${n}" class="${n === now ? 'on' : ''}" title="${T(n)}"><i>${n === 'Einstellungen' ? '🛠' : p.icon}</i><span>${T(n)}</span></a>`).join('');
}
function route() {
  page = PAGES[decodeURIComponent(location.hash.slice(1))] || PAGES.Dashboard;
  closeViewer(); renderNav(); main.scrollTop = 0; page.render();
}
addEventListener('hashchange', route);
(async () => {
  try { S = {...DEFAULTS, ...(await api('server/database/item?namespace=dtc&key=settings')).value}; } catch (x) {}
  for (const n of DEFAULTS.panels) if (!S.panels.includes(n)) { S.panels.splice(DEFAULTS.panels.indexOf(n), 0, n); if (DEFAULTS.right.includes(n) && !S.right.includes(n)) S.right.push(n); }   // panels added later
  try {
    cameras = (await api('server/webcams/list')).webcams.filter(w => w.enabled !== false && w.service !== 'iframe')
      .map(w => ({id: w.name.split(' ')[0], name: w.name.replace('Uebersicht', 'Übersicht'), stream_url: w.stream_url, snapshot_url: w.snapshot_url}));
  } catch (x) {}
  if (!cameras.some(c => c.id === S.mainCam)) S.mainCam = cameras[0]?.id || '';
  api('printer/gcode/help').then(h => commands = Object.keys(h).sort()).catch(() => {});
  applyLook();
  await poll();
  route();
})();
