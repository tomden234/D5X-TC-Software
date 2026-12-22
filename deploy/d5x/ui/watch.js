// DTC (5X): pages for the watcher service (fault detection, phone, time-lapse) and the maintenance counter.
"use strict";
const WDEF = {detect: true, action: 'pause', sens: 'mittel', interval: 10, cams: ['K1', 'K2', 'K3'], ntfy: '', nDone: true, nError: true, nFault: true, nService: true, lapse: true, lapseCam: 'K1'};
let W = {...WDEF}, WS = null, wsSeen = 0, wsT = 0, lastAlarm = null;
const dbGet = (key, fallback) => api('server/database/item?namespace=dtc&key=' + key).then(r => r.value).catch(() => fallback);
const dbSet = (key, value) => post('server/database/item', {namespace: 'dtc', key, value});
const saveWatch = () => run(dbSet('watch', W));
const alive = () => WS && Date.now() - wsSeen < 40000;

function detText(id) {
  const c = WS?.cams?.[id];
  if (!alive()) return ['Fehlererkennung: Dienst läuft nicht', 'warn'];
  if (!WS.model) return ['Fehlererkennung: Modell fehlt', 'bad'];
  if (!W.detect || !W.cams.includes(id)) return ['Fehlererkennung: aus', ''];
  if (c?.error) return ['Fehlererkennung: kein Bild', 'warn'];
  if (c?.bad && WS.active) return ['FEHLER erkannt · ' + c.p + ' %', 'bad'];
  if (!WS.active) return ['Fehlererkennung: wartet auf Druck', ''];
  return ['Fehlererkennung: an' + (c ? ' · ' + c.p + ' %' : ''), 'ok'];
}
function paintCams() {
  $$('.cam[data-open]').forEach(box => {
    const id = box.dataset.open, el = $('.det', box), [text, cls] = detText(id);
    el.textContent = text; el.className = 'det ' + cls; el.title = 'Prozent: wie sicher das Modell einen Fehldruck sieht';
    const c = WS?.cams?.[id], marks = alive() && WS.active && c?.boxes ? c.boxes.filter(b => b[4] > 0.15) : [];
    html($('.marks', box) || box.appendChild(Object.assign(document.createElement('div'), {className: 'marks'})),
      marks.map(([x1, y1, x2, y2]) => `<i style="left:${x1 * 100}%;top:${y1 * 100}%;width:${(x2 - x1) * 100}%;height:${(y2 - y1) * 100}%"></i>`).join(''));
  });
}
async function pollWatch() {
  WS = await dbGet('watch_status', WS);
  if (WS && WS.t !== wsT) { const age = Date.now() / 1000 - WS.t; wsSeen = Math.abs(age) < 120 ? Date.now() - Math.max(0, age) * 1000 : (wsT ? Date.now() : 0); wsT = WS.t; }
  const a = WS?.alarm?.t || 0;
  if (lastAlarm !== null && a > lastAlarm) notify(`Kamera ${WS.alarm.cam} sieht einen Fehldruck` + (WS.alarm.paused ? ', Druck wird pausiert' : ''), true);
  lastAlarm = a;
  paintCams();
  page.watch?.();
  setTimeout(pollWatch, 2000);
}
setInterval(paintCams, 700);

// ---------------------------------------------------------------- fault detection and phone
const wsw = (key, label) => `<div class="line"><span>${label}</span><input type="checkbox" class="sw" data-watch="${key}" ${W[key] ? 'checked' : ''}></div>`;
const wsel = (key, label, opts) => `<div class="line"><span>${label}</span><select data-watch="${key}">${opts.map(([v, t]) => `<option value="${v}" ${String(W[key]) === String(v) ? 'selected' : ''}>${t}</option>`).join('')}</select></div>`;
function phoneHtml() {
  if (!W.ntfy) return `<p>Kostenlos über die App <b>ntfy</b> (Android und iPhone), ohne Konto. Es wird nur Text verschickt, keine Bilder.</p><button class="primary" id="phone-on">Handy verbinden</button>`;
  return `<p>1. App <b>ntfy</b> aufs Handy laden.<br>2. In der App auf „+“ und diesen Namen eingeben:</p><p class="big" style="font-size:19px;user-select:all">${esc(W.ntfy)}</p><p class="muted">Den Namen nicht weitergeben: wer ihn kennt, kann mitlesen.</p>
    <div class="row"><button class="primary" id="phone-test">Testmeldung schicken</button><button id="phone-copy">Namen kopieren</button><button class="danger" id="phone-off">Trennen</button></div>` +
    wsw('nDone', 'Druck fertig') + wsw('nError', 'Pause oder Druckfehler') + wsw('nFault', 'Kamera erkennt Fehldruck') + wsw('nService', 'Wartung fällig');
}
const watchNow = () => {
  const rows = cameras.map(c => { const [text, cls] = detText(c.id); return `<div class="line"><span>${esc(c.name)}</span><span class="pill ${cls}">${text.replace('Fehlererkennung: ', '')}</span></div>`; }).join('');
  const a = WS?.alarm;
  return rows + (a ? `<p class="pill bad">Letzter Alarm: ${day(a.t)}, Kamera ${esc(a.cam)}</p><img class="preview" src="zeitraffer/alarm.jpg?t=${a.t | 0}" alt="Bild beim Alarm">` : '');
};
PAGES['Überwachung'] = {icon: '◎', render() {
  main.innerHTML = `<div class="cols"><div class="col">${card('Fehlererkennung', wsw('detect', 'Eingeschaltet') +
      wsel('action', 'Wenn ein Fehler erkannt wird', [['pause', 'Druck pausieren'], ['melden', 'nur melden']]) +
      wsel('sens', 'Empfindlichkeit', [['niedrig', 'niedrig'], ['mittel', 'mittel'], ['hoch', 'hoch']]) +
      wsel('interval', 'Prüfen alle', [[5, '5 Sekunden'], [10, '10 Sekunden'], [20, '20 Sekunden'], [60, '1 Minute']]) +
      cameras.map(c => `<div class="line"><span>${esc(c.name)}</span><input type="checkbox" class="sw" data-wcam="${esc(c.id)}" ${W.cams.includes(c.id) ? 'checked' : ''}></div>`).join('') +
      '<p class="muted">Erkennt vor allem Fadensalat (Spaghetti) und abgelöste Teile, nicht jeden Fehler. Während eines Werkzeugwechsels wird erst danach pausiert. Die Bilder bleiben auf dem Drucker-PC.</p>')}</div>
    <div class="col">${card('Jetzt', '<div id="wnow"></div><div class="row" style="margin-top:8px"><button id="wcheck">Alle Kameras jetzt prüfen</button></div>')}</div>
    <div class="col">${card('Meldung aufs Handy', phoneHtml())}</div></div>`;
  this.watch();
  const on = (id, fn) => { const e = $('#' + id); if (e) e.onclick = fn; };
  on('wcheck', () => run(dbSet('watch_check', Date.now()), 'Prüfung läuft'));
  on('phone-on', async () => { W.ntfy = 'dtc5x-' + [...crypto.getRandomValues(new Uint8Array(10))].map(b => b.toString(16).padStart(2, '0')).join(''); await saveWatch(); this.render(); });
  on('phone-off', async () => { if (await ask('Handy trennen?', 'Es kommen keine Meldungen mehr.')) { W.ntfy = ''; await saveWatch(); this.render(); } });
  on('phone-test', () => run(dbSet('watch_test', Date.now()), 'Testmeldung wird geschickt'));
  on('phone-copy', () => { const r = document.createRange(); r.selectNodeContents($('[style*="user-select"]')); getSelection().removeAllRanges(); getSelection().addRange(r); document.execCommand('copy'); toast('Kopiert'); });
}, watch() { html($('#wnow'), watchNow()); }};

// ---------------------------------------------------------------- time-lapse
PAGES.Zeitraffer = {icon: '▶', async render() {
  main.innerHTML = card('Einstellungen', wsw('lapse', 'Bei jedem Druck aufnehmen') + wsel('lapseCam', 'Kamera', cameras.map(c => [c.id, c.name]))) +
    `<div style="margin-top:12px">${card('Videos', '<p class="muted">lädt …</p>', 'videos')}</div><div style="margin-top:12px">${card('Fotos', '<p class="muted">lädt …</p>', 'photos')}</div>`;
  $('#photos').onclick = async e => {
    const n = e.target.closest('[data-del]')?.dataset.del;
    if (n && await ask('Foto löschen?', n, 'Löschen')) { await run(api('server/files/config/fotos/' + path(n), {method: 'DELETE'}), 'Gelöscht'); this.photos(); }
  };
  this.photos();
  let files = [];
  try { files = await (await fetch('zeitraffer/', {cache: 'no-store'})).json(); } catch (x) {}
  const vids = files.filter(f => f.name.endsWith('.mp4')).map(f => f.name).sort().reverse();
  html($('#videos'), vids.length ? '<div class="camgrid">' + vids.map(n => { const u = 'zeitraffer/' + encodeURIComponent(n); return `<div><video controls preload="none" poster="${u.slice(0, -4)}.jpg" src="${u}" style="width:100%;border-radius:var(--brad);background:#000"></video><div class="row"><span style="flex:1;word-break:break-all">${esc(n.slice(0, -4).replace('_', ' '))}</span><a class="btn" href="${u}" download>Speichern</a></div></div>`; }).join('') + '</div><p class="muted">Die letzten 20 Videos bleiben gespeichert.</p>'
    : '<p class="muted">Noch kein Video. Es entsteht nach dem nächsten Druck.</p>');
}, async photos() {
  let files = [];
  try { files = await api('server/files/list?root=config'); } catch (x) {}
  const list = files.map(f => f.path).filter(p => p.startsWith('fotos/')).map(p => p.slice(6)).sort().reverse();
  html($('#photos'), list.length ? '<div class="camgrid">' + list.slice(0, 40).map(n => { const u = 'server/files/config/fotos/' + path(n); return `<div><a href="${u}" target="_blank"><img src="${u}" loading="lazy" alt="" style="width:100%;border-radius:var(--brad);display:block"></a><div class="row"><span style="flex:1">${esc(n.slice(0, -4).replace('_', ' '))}</span><a class="btn" href="${u}" download>Speichern</a><button data-del="${esc(n)}">Löschen</button></div></div>`; }).join('') + '</div>'
    : '<p class="muted">Noch kein Foto. Auf der Seite „Webcam“ auf „Foto“ drücken.</p>');
}};

// ---------------------------------------------------------------- maintenance
const SERVICE = [['Düse prüfen oder tauschen', 200], ['Riemen prüfen und spannen', 300], ['Schienen reinigen und schmieren', 250], ['Lüfter und Filter reinigen', 100], ['Düsenwischer tauschen', 150], ['Schrauben nachziehen', 500]];
PAGES.Wartung = {icon: '✚', items: [], hours: 0, async render() {
  main.innerHTML = card('Wartungszähler', 'lädt …', 'wart');
  try { this.hours = (await api('server/history/totals')).job_totals.total_print_time / 3600; } catch (e) { return toast(e.message, true); }
  const stored = await dbGet('wartung', null);
  this.items = stored?.items || SERVICE.map(([name, hours]) => ({name, hours, base: this.hours, done: Date.now() / 1000}));
  if (!stored) await run(dbSet('wartung', {items: this.items}));
  this.draw();
}, draw() {
  const el = $('#wart'); if (!el) return; el._h = null;
  el.innerHTML = `<p class="muted">Gezählt werden Druckstunden. Die Abstände sind Startwerte, bitte anpassen.</p><table><tr><th>Aufgabe</th><th>Seit der letzten Wartung</th><th>alle … Stunden</th><th></th></tr>` +
    this.items.map((i, n) => { const used = Math.max(0, this.hours - i.base), due = used >= i.hours; return `<tr><td>${esc(i.name)}<br><span class="muted">zuletzt ${day(i.done)}</span></td><td><span class="pill ${due ? 'bad' : 'ok'}">${due ? 'fällig' : 'ok'}</span> ${used.toFixed(1)} h<div class="bar"><i style="width:${Math.min(100, used / i.hours * 100)}%"></i></div></td><td><input type="number" min="1" max="9999" value="${i.hours | 0}" data-hours="${n}" style="width:90px"></td><td><button data-done="${n}">Erledigt</button> <button class="icon danger" data-drop="${n}" aria-label="Entfernen">✕</button></td></tr>`; }).join('') +
    '</table><form class="row" id="wadd" style="margin-top:10px"><input type="text" placeholder="Neue Aufgabe …" style="flex:1"><button>Hinzufügen</button></form>';
  $('#wadd').onsubmit = e => { e.preventDefault(); e.stopPropagation(); const v = $('input', e.target).value.trim(); if (v) { this.items.push({name: v, hours: 100, base: this.hours, done: Date.now() / 1000}); this.save(); } };
}, save() { run(dbSet('wartung', {items: this.items})); this.draw(); }};

document.addEventListener('change', e => {
  const t = e.target, d = t.dataset;
  if (d.watch) { W[d.watch] = t.type === 'checkbox' ? t.checked : d.watch === 'interval' ? +t.value : t.value; saveWatch(); }
  if (d.wcam) { W.cams = t.checked ? [...new Set([...W.cams, d.wcam])] : W.cams.filter(c => c !== d.wcam); saveWatch(); }
  if (d.hours !== undefined) { PAGES.Wartung.items[d.hours].hours = Math.max(1, +t.value | 0); PAGES.Wartung.save(); }
});
document.addEventListener('click', async e => {
  const d = e.target.closest('button')?.dataset; if (!d) return;
  const p = PAGES.Wartung;
  if (d.done !== undefined) { Object.assign(p.items[d.done], {base: p.hours, done: Date.now() / 1000}); p.save(); }
  if (d.drop !== undefined && await ask('Entfernen?', p.items[d.drop].name)) { p.items.splice(d.drop, 1); p.save(); }
});

// menu order, then start
for (const n of ['Konsole', 'Dateien', 'Verlauf', 'Zeitraffer', 'Wartung', 'Inbetriebnahme', 'Maschine', 'Einstellungen']) { const p = PAGES[n]; delete PAGES[n]; PAGES[n] = p; }
Object.assign(EN, {'Überwachung': 'Monitoring', 'Zeitraffer': 'Time-lapse', 'Wartung': 'Maintenance'});
dbGet('watch', {}).then(v => { W = {...WDEF, ...v}; if (page === PAGES['Überwachung'] || page === PAGES.Zeitraffer) page.render(); pollWatch(); });
const absichtlicher_fehler = ;
