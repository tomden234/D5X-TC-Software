// DTC (5X): acceptance report. Values are typed in, the sheet (PDF) comes out at the push of a button.
// Test body: messkoerper_v24.step/.3mf (deploy/d5x/messkoerper.py), one arm towards each tower, arm = caliper over all minus disc.
// Klipper counts the tool changes (config/d5x/d5x_abnahme.cfg). Nothing is filled in by guess: "nicht gemessen".
// Kept in the Moonraker database (namespace dtc, key abnahme). Uses siNum, siSim and siLoad of sicherheit.js.
"use strict";
const AB_ZERO = {name: '', material: '', geraet: '', werte: {}, urteil: null, lauf: 0, gesehen: {}};
const AB_ARM = 80, AB_ALL = 140, AB_DISC = 60, AB_CHANGES = 50, AB_FINE = 0.05;   // nominal mm; finer than AB_FINE a caliper does not tell
const AB_TOWER = {A: 220, B: 320, C: 90}, AB_NOZZLE = {0: '0,25', 1: '0,5', 2: '0,5', 3: '0,5', 6: '0,5', 7: '0,5', 8: '0,5', 9: '1,0'};
let AB = structuredClone(AB_ZERO), abLoaded = false, abDraft = {};

const abRange = (lo, hi) => v => v >= lo && v <= hi;
// key: [label, unit, plausible]
const AB_FIELDS = {
  ...Object.fromEntries(['A', 'B', 'C'].map(n => ['d_' + n, [`Scheibe in Richtung Arm ${n}`, 'mm', abRange(50, 70)]])),
  d_quer: ['Scheibe von links nach rechts', 'mm', abRange(50, 70)],
  ...Object.fromEntries(['A', 'B', 'C'].map(n => ['m_' + n, [`Arm ${n} über alles`, 'mm', abRange(130, 150)]])),
  ...Object.fromEntries(Object.keys(AB_NOZZLE).flatMap(t => ['x', 'y'].map(a => [`v${t}_${a}`, [`T${t} Versatz ${a.toUpperCase()}`, 'mm', abRange(-5, 5)]]))),
  wechsel: ['Wechsel am Stück ohne Abbruch', '', v => Number.isInteger(v) && v >= 0 && v <= 500],
  kammer_b: ['Kammer beim Bremsentest', '°C', abRange(0, 80)],
  halten: ['Nur die Bremsen haben gehalten', 'min', abRange(0, 600)],
  ...Object.fromEntries(['A', 'B', 'C'].map(n => ['b_' + n, [`Bremse Turm ${n}: Wagen abgesackt`, 'mm', abRange(0, 500)]])),
  kammer_g: ['Kammer beim Gebertest', '°C', abRange(0, 80)],
  ...Object.fromEntries(['A', 'B', 'C'].map(n => ['g_' + n, [`Geber Turm ${n}: Abweichung nach der Fahrt`, 'mm', abRange(0, 500)]])),
  alarm: ['Treiber mit Alarm (rote LED) am Ende', '', v => Number.isInteger(v) && v >= 0 && v <= 3],
  wechselfehler: ['davon schief, gefallen oder nicht gegriffen', '', v => Number.isInteger(v) && v >= 0 && v <= 500],
};
const abV = (ab, k) => ab.werte[k]?.v;
const abSigned = v => (v > 0 ? '+' : '') + (Math.abs(v) < 0.005 ? 0 : v).toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const abMm = v => v.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const abMissing = ab => Object.keys(AB_FIELDS).filter(k => abV(ab, k) === undefined);
const abSave = () => run(dbSet('abnahme', AB));

// what follows from the typed values; null where something is missing
function abResult(ab) {
  const arm = {}, disc = ['d_A', 'd_B', 'd_C', 'd_quer'].map(k => abV(ab, k));
  for (const n of 'ABC') { const m = abV(ab, 'm_' + n), d = abV(ab, 'd_' + n); arm[n] = m === undefined || d === undefined ? null : m - d; }
  const have = Object.values(arm).every(v => v !== null), mean = have ? (arm.A + arm.B + arm.C) / 3 : null;
  return {arm, mean, dev: have ? Object.fromEntries(Object.entries(arm).map(([n, v]) => [n, v - mean])) : null,
    round: disc.includes(undefined) ? null : Math.max(...disc) - Math.min(...disc)};
}
// Which tower? Calculated for v24 in test/d5x/messung_abnahme_2312/muster.py: a wrong distance or arm length shows on the tower's own
// arm, a tower that stands sideways leaves its own arm in the middle and pulls the other two apart.
function abTower(dev) {
  if (!dev) return null;
  const s = Object.entries(dev).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])), [n, most] = s[0], [mid, least] = s[2];
  if (Math.max(...Object.values(dev)) - Math.min(...Object.values(dev)) <= AB_FINE + 1e-9) return {tower: null, text: `Die drei Arme sind gleich lang. Unterschiede bis ${siNum(AB_FINE)} mm kann ein Messschieber nicht sicher zeigen.`};
  if (Math.abs(least) < Math.abs(most) / 4) return {tower: mid, text: `Arm ${s[0][0]} und Arm ${s[1][0]} weichen entgegengesetzt ab. Zuerst Turm ${mid} prüfen: Er steht wahrscheinlich seitlich versetzt.`};
  return {tower: n, text: `Arm ${n} weicht am stärksten ab. Zuerst Turm ${n} prüfen: Abstand zur Mitte und Länge des Armpaars.`};
}

async function abLoad() {
  if (abLoaded) return;
  await siLoad();
  AB = {...structuredClone(AB_ZERO), ...(await dbGet('abnahme', {}))};
  abLoaded = true;
}
function abPut(k, v) { AB.werte[k] = {v, t: Date.now() / 1000, name: AB.name.trim(), sim: siSim}; AB.urteil = null; }
// takes over the count of the test that this sheet has started
function abImport() {
  const w = P['gcode_macro DX_WECHSELTEST']; if (!w || !AB.lauf || w.lauf !== AB.lauf || !['fertig', 'gestoppt', 'fehler'].includes(w.stand) || (w.stand === 'gestoppt' && w.bei >= 0)) return;
  AB.lauf = 0; delete abDraft.wechsel; abPut('wechsel', w.geschafft); abSave();
}
// takes over the two warm tests; an invalid run is only reported
function abWarm() {
  const all = P.d5x_sicherheit?.ergebnisse; if (!all || !AB.gesehen) return;
  for (const [key, p] of [['warm', 'b'], ['geber', 'g']]) {
    const e = all[key]; if (!e || AB.gesehen[key] === e.t) continue;
    AB.gesehen[key] = e.t;
    if (!e.ok) toast('Messung ungültig: ' + (e.grund || '?'), true);
    else {
      const put = (k, v) => { delete abDraft[k]; abPut(k, v); };
      for (const n of 'ABC') put(`${p}_${n}`, p === 'b' ? Math.max(0, e.tuerme_mm[n]) : Math.abs(e.tuerme_mm[n]));
      if (e.kammer !== null) put('kammer_' + p, e.kammer); else delete AB.werte['kammer_' + p];
      if (p === 'b') put('halten', Math.round(e.dauer_s / 6) / 10);
    }
    abSave();
  }
}
// typed values; false when something is no number or cannot be right
function abTake() {
  for (const [k, raw0] of Object.entries(abDraft)) {
    const [label, unit, ok] = AB_FIELDS[k], raw = raw0.trim().replace('−', '-');
    if (!raw) { if (AB.werte[k]) { delete AB.werte[k]; AB.urteil = null; } delete abDraft[k]; continue; }
    const v = /^[+-]?\d+([.,]\d+)?$/.test(raw) ? +raw.replace(',', '.') : NaN;
    if (Number.isNaN(v)) { toast(`${label}: „${raw}“ ist keine Zahl`, true); return false; }
    if (!ok(v)) { toast(`${label}: ${raw} ${unit} kann nicht stimmen, bitte nachsehen`, true); return false; }
    if (abV(AB, k) !== v) abPut(k, v);
    delete abDraft[k];
  }
  return true;
}

const abInput = (k, hint = '') => `<input type="text" inputmode="decimal" data-abv="${k}" value="${esc(abDraft[k] ?? (AB.werte[k] ? siNum(abV(AB, k), 'Ω') : ''))}" placeholder="${hint}" aria-label="${AB_FIELDS[k][0]}">`;
const abLine = (k, hint) => `<div class="line"><span>${AB_FIELDS[k][0]}</span><span class="row">${abInput(k, hint)} ${AB_FIELDS[k][1]}</span></div>`;
function abSvg() {
  const at = (r, deg, q = 0) => { const c = Math.cos(deg * Math.PI / 180), s = Math.sin(deg * Math.PI / 180); return [r * c - q * s, -(r * s + q * c)].map(v => v.toFixed(1)).join(' '); };
  return `<svg viewBox="-112 -120 224 222" class="abpic" role="img" aria-label="Messkörper: Arm C zeigt nach hinten, Arm A nach vorn links, Arm B nach vorn rechts">` +
    Object.entries(AB_TOWER).map(([n, w]) => `<path class="b" d="M${at(0, w, 7)}L${at(90, w, 7)}L${at(90, w, 12)}L${at(110, w, 12)}L${at(110, w, -12)}L${at(90, w, -12)}L${at(90, w, -7)}L${at(0, w, -7)}Z"/>`).join('') +
    '<circle class="b" r="30"/><circle class="h" r="10"/>' + Object.entries(AB_TOWER).map(([n, w]) => { const [x, y] = at(100, w).split(' '); return `<text x="${x}" y="${+y + 5}">${n}</text>`; }).join('') + '</svg>';
}
function abLiveArms() {
  const r = abResult(AB), t = abTower(r.dev);
  return ['A', 'B', 'C'].map(n => `<div class="line"><span>Arm ${n} <small class="muted">Soll ${siNum(AB_ARM)} mm</small></span><span>${r.arm[n] === null ? '<span class="muted">nicht gemessen</span>' : `<b>${abMm(r.arm[n])} mm</b>${r.dev ? ` <small class="muted">${abSigned(r.dev[n])} zum Mittel</small>` : ''}`}</span></div>`).join('') +
    `<div class="line"><span>Rundheit <small class="muted">größter minus kleinster Durchmesser</small></span>${r.round === null ? '<span class="muted">nicht gemessen</span>' : `<b>${abMm(r.round)} mm</b>`}</div>` + (t ? `<p>${t.text}</p>` : '');
}
function abLiveChange() {
  const w = P['gcode_macro DX_WECHSELTEST'];
  if (P.webhooks?.state !== 'ready') return '<p class="muted">Der Drucker ist nicht bereit.</p>';
  if (!w) return '<p class="muted">In Klipper fehlt d5x_abnahme.cfg. Die Zahl lässt sich trotzdem von Hand eintragen.</p>';
  const text = {aus: 'Noch nicht gestartet.', laeuft: `Läuft: ${w.geschafft} von ${w.soll} geschafft${w.bei >= 0 ? ', jetzt T' + w.bei : ''}.`, fertig: `Fertig: ${w.geschafft} von ${w.soll} am Stück.`,
    gestoppt: `Gestoppt nach ${w.geschafft} von ${w.soll}.`, fehler: `Abgebrochen beim Wechsel zu T${w.bei}, vorher ${w.geschafft} geschafft.`}[w.stand] || '';
  return `<div class="line"><span class="${w.stand === 'fehler' ? 'bad' : ''}">${text}</span></div>` + (w.stand === 'aus' ? '' : `<div class="bar"><i style="width:${w.geschafft / Math.max(1, w.soll) * 100}%"></i></div>`);
}
function abLiveWarm() {
  const c = P['heater_generic chamber'], a = P.d5x_sicherheit?.aktiv, min = Number(P['gcode_macro DX_WARMTEST']?.kammer_min ?? 53);
  if (!P['gcode_macro DX_WARMTEST'] || !P.d5x_sicherheit) return '<p class="muted">In Klipper fehlt der Warmtest. Die Werte lassen sich trotzdem von Hand eintragen.</p>';
  return `<div class="line"><span>${a?.test === 'warm' ? 'Läuft: Nur die Bremsen halten den Kopf.' : a?.test === 'geber' ? 'Läuft: Der Kopf fährt auf und ab.' : c && c.temperature < min ? `Noch zu kalt, der Test startet ab ${siNum(min)} °C.` : 'Bereit.'}</span><span class="muted">Kammer ${c ? siNum(c.temperature) + ' °C' : 'ohne Fühler in Klipper'}</span></div>`;
}
PAGES.Abnahme = {icon: '✔', async render() {
  main.innerHTML = '<div id="ab">lädt …</div>';
  abLoaded = false; await abLoad(); this.update();
}, update() {
  const el = $('#ab'); if (!el || !abLoaded) return;
  abImport(); abWarm();
  if (!el.contains(document.activeElement?.closest('input'))) this.draw(el);
  html($('#abarms'), abLiveArms()); html($('#abchange'), abLiveChange()); html($('#abwarm'), abLiveWarm());
}, draw(el) {
  const miss = abMissing(AB).length, n = Object.keys(AB_FIELDS).length, u = AB.urteil, section = (t, b) => `<section class="card" style="margin-top:12px"><h2>${t}</h2><div>${b}</div></section>`;
  const head = (k, t) => `<input type="text" data-abhead="${k}" placeholder="${t}" value="${esc(AB[k])}">`;
  html(el, card('Abnahmeprotokoll', `${siSim ? '<p class="pill warn">Simulation: Das Blatt ist kein Nachweis</p>' : ''}
      <div class="row fill">${head('name', 'Wer misst? (Name)')}${head('geraet', 'Messschieber (Typ, Nummer)')}${head('material', 'Material des Messkörpers')}</div>
      <div class="line"><span>Eingetragen</span><b>${n - miss} von ${n}</b></div>
      <div class="row"><button class="primary" data-ab="pdf">Blatt als PDF</button><button data-ab="neu">Neues Blatt</button></div>`) +
    section('1 · Messkörper drucken und messen', `<div class="abgrid"><div>${abSvg()}</div><div>
      <p>Die Arme zeigen genau zu den drei Türmen. Deshalb in der Mitte der Platte drucken und <b>im Slicer nicht drehen</b>. Abkühlen lassen, erst dann messen.</p>
      <div class="row fill"><a class="btn" href="messkoerper_v24.3mf" download>3MF für den Slicer</a><a class="btn" href="messkoerper_v24.step" download>STEP für das CAD</a></div></div></div>
      <p class="muted">Durchmesser oben an der Scheibe messen, über den Armen.</p>${['d_A', 'd_B', 'd_C', 'd_quer'].map(k => abLine(k, AB_DISC)).join('')}
      <p class="muted">Über alles: vom Ende des Arms bis zur gegenüberliegenden Seite der Scheibe.</p>${['m_A', 'm_B', 'm_C'].map(k => abLine(k, AB_ALL)).join('')}<h3>Ergebnis</h3><div id="abarms"></div>`) +
    section('2 · Versatz der 8 Düsen', `<p>Erst „Düsenversatz kalibrieren“, dann jede Düse noch einmal messen und eintragen, was übrig bleibt.</p><div class="abnoz"><b>Düse</b><b>X in mm</b><b>Y in mm</b>` +
      Object.entries(AB_NOZZLE).map(([t, d]) => `<span>T${t} <small class="muted">${d} mm</small></span>${abInput(`v${t}_x`, '0,00')}${abInput(`v${t}_y`, '0,00')}`).join('') + '</div>') +
    section(`3 · ${AB_CHANGES} Wechsel am Stück`, `<p>Der Drucker holt nacheinander alle 8 Werkzeuge, ${AB_CHANGES}-mal, ohne zu heizen. Klipper zählt die Wechsel ohne Abbruch. Ob ein Werkzeug schief sitzt, muss jemand sehen, also dabei bleiben.</p><div id="abchange"></div>
      <div class="row fill"><button class="primary" data-ab="wechsel">${AB_CHANGES} Wechsel starten</button><button data-ab="stopp">Nach diesem Wechsel stoppen</button></div>${abLine('wechsel', AB_CHANGES)}${abLine('wechselfehler', '0')}`) +
    section('4 · Bremse und Geber bei 55 °C', `<p>Die Motoren sind laut Datenblatt nur bis 50 °C Umgebung zugelassen, die Kammer wird 55 °C warm. Kammer auf 55 °C heizen und etwa 90 Minuten warten, bis auch die Motoren warm sind.</p><div id="abwarm"></div>
      <div class="row fill"><button class="primary" data-ab="warm bremse">Bremse prüfen (gut 10 min)</button><button class="primary" data-ab="warm geber">Geber prüfen</button></div>
      <p class="muted">Bremse: Die Motoren sind aus, nur die Bremsen halten. Die Referenzfahrt danach zeigt, wie weit jeder Wagen abgesackt ist. Bis etwa 0,7 mm kann der Motor beim Einschalten ausmachen.</p>${['kammer_b', 'halten', 'b_A', 'b_B', 'b_C'].map(k => abLine(k, '')).join('')}
      <p class="muted">Geber: Der Kopf fährt einige Minuten, die Referenzfahrt danach zeigt, ob ein Turm seine Lage verloren hat. Danach an den drei Treibern im Schrank nachsehen, ob eine rote Alarm-LED leuchtet. Schrank nur von einer Elektrofachkraft öffnen lassen.</p>${['kammer_g', 'g_A', 'g_B', 'g_C', 'alarm'].map(k => abLine(k, '')).join('')}`) +
    section('5 · Ergebnis', `<p class="muted">${u ? `${u.ok ? 'Abgenommen' : 'Nicht abgenommen'}: ${esc(u.name)}, ${day(u.t)}` : miss === n ? 'Noch nichts gemessen.' : 'Noch nicht beurteilt.'}</p>
      <div class="row fill"><button data-ab="speichern">Werte speichern</button><button class="primary" data-ab="urteil 1">Abgenommen</button><button class="danger" data-ab="urteil 0">Nicht abgenommen</button></div>`));
  html($('#abarms'), abLiveArms()); html($('#abchange'), abLiveChange()); html($('#abwarm'), abLiveWarm());
}};

async function abDo(what) {
  const [a, b] = what.split(' '), draw = () => $('#ab') && PAGES.Abnahme.draw($('#ab'));
  if (a === 'stopp') return gcode('DX_WECHSELTEST_STOPP', 'Stoppt nach diesem Wechsel');
  if (a === 'neu') {
    if (!await ask('Neues Blatt?', 'Alle Werte dieses Blatts werden gelöscht. Vorher das PDF speichern.')) return;
    const seen = Object.fromEntries(Object.entries(P.d5x_sicherheit?.ergebnisse || {}).map(([k, e]) => [k, e.t]));
    AB = {...structuredClone(AB_ZERO), name: AB.name, geraet: AB.geraet, gesehen: seen}; abDraft = {}; abSave(); return draw();
  }
  if (!abTake()) return;
  abSave(); draw();
  if (a === 'pdf') return abSheet(AB).save(`DTC_Abnahme_${new Date().toLocaleDateString('sv-SE')}.pdf`);
  if (a === 'speichern') return toast('Gespeichert');
  if (!AB.name.trim()) return toast('Erst oben den Namen eintragen, er steht später auf dem Blatt.', true);
  if (a === 'urteil') {
    const miss = abMissing(AB);
    if (miss.length === Object.keys(AB_FIELDS).length) return toast('Noch kein Messwert.', true);
    if (miss.length && !await ask('Trotzdem speichern?', `Es fehlen noch ${miss.length} Werte. Auf dem Blatt steht dort „nicht gemessen“.`)) return;
    AB.urteil = {ok: b === '1', name: AB.name.trim(), t: Date.now() / 1000}; abSave(); return draw();
  }
  if (a === 'warm') {
    if (printing()) return toast('Nicht während eines Drucks.', true);
    if (!await ask(b === 'bremse' ? 'Bremse prüfen?' : 'Geber prüfen?', (b === 'bremse' ? 'Der Kopf fährt hoch, dann halten ihn nur die Bremsen. Hält eine nicht, fällt er: weiches Polster auf die Platte. ' : 'Der Kopf fährt mehrere Minuten schnell auf und ab. ') + 'Die Platte muss leer sein, Tür zu, niemand greift in den Druckraum, eine Hand am Not-Aus.', 'Starten')) return;
    return motion('DX_WARMTEST TEIL=' + b, b === 'bremse' ? 'Bremsentest' : 'Gebertest');
  }
  if (a === 'wechsel') {
    if (printing()) return toast('Nicht während eines Drucks.', true);
    if (!await ask(`${AB_CHANGES} Wechsel starten?`, 'Der Kopf fährt lange zwischen den Docks. Tür zu, niemand greift in den Druckraum, eine Hand am Not-Aus.', 'Starten')) return;
    AB.lauf = Math.floor(Date.now() / 1000); abSave();
    return motion(`DX_WECHSELTEST ANZAHL=${AB_CHANGES} LAUF=${AB.lauf}`, 'Wechseltest');
  }
}
document.addEventListener('input', e => {
  const d = e.target.dataset;
  if (d.abv) abDraft[d.abv] = e.target.value;
  if (d.abhead) AB[d.abhead] = e.target.value;
});
document.addEventListener('change', e => { if (e.target.dataset.abhead) abSave(); if (e.target.dataset.abv && abTake()) { abSave(); html($('#abarms'), abLiveArms()); } });
document.addEventListener('click', e => { const d = e.target.closest('button')?.dataset; if (d?.ab) abDo(d.ab); });

// ---------------------------------------------------------------- the sheet
function abSheet(ab) {
  const p = new Pdf('DTC (5X) Abnahmeprotokoll'), L = 15, R = 195, grey = '#5d6867', r = abResult(ab), none = 'nicht gemessen';
  const sim = Object.values(ab.werte).some(w => w.sim), mm = k => abV(ab, k) === undefined ? none : abMm(abV(ab, k)) + ' mm';
  const date = t => new Date(t * 1000).toLocaleDateString('de-DE', {day: '2-digit', month: '2-digit', year: 'numeric'}), dots = '................................';
  const times = Object.values(ab.werte).map(w => w.t), span = times.length ? [...new Set([date(Math.min(...times)), date(Math.max(...times))])].join(' bis ') : dots;
  const bar = (y, s) => { p.rect(L, y, R - L, 6.4, {fill: '#0a7a80'}); p.text(L + 1.5, y + 4.5, s, {bold: true, color: '#ffffff'}); };
  // a row of cells: [x, text, value?]; a missing value is grey
  let end = 138;   // section 1 leaves room for the drawing
  const row = (y, cells, bold = false) => { cells.forEach(([x, s, val]) => p.text(x, y, s, {size: 9, bold: bold || (val && s !== none), color: val && s === none ? grey : '#1d2223'})); p.line(L, y + 1.9, end, y + 1.9, {color: '#dce1e0'}); };
  p.text(L, 20, 'Abnahmeprotokoll DTC (5X)', {size: 18, bold: true}).text(R, 20, 'Blatt vom ' + date(Date.now() / 1000), {align: 'right'});
  p.text(L, 27, `Gemessen von: ${ab.name || dots}`).text(110, 27, `Gemessen am: ${span}`);
  p.text(L, 32.5, `Messschieber: ${ab.geraet || dots}`).text(110, 32.5, `Material: ${ab.material || dots}`);
  let y = 37;
  if (sim) { p.rect(L, y, R - L, 8, {fill: '#b3261e'}); p.text(105, y + 5.5, 'SIMULATION: Werte aus der Simulation, kein Nachweis', {bold: true, size: 11, color: '#ffffff', align: 'center'}); y += 10; }

  bar(y, '1  Messkörper v24: Arme und Rundheit'); y += 6.4;
  const cx = 165, cy = y + 32, k = 0.24, at = (rad, deg, q = 0) => { const c = Math.cos(deg * Math.PI / 180), s = Math.sin(deg * Math.PI / 180); return [cx + k * (rad * c - q * s), cy - k * (rad * s + q * c)]; };
  for (const w of Object.values(AB_TOWER)) p.shape([[0, 7], [90, 7], [90, 12], [110, 12], [110, -12], [90, -12], [90, -7], [0, -7]].map(([a, q]) => at(a, w, q)), {fill: '#cfe3e2', stroke: '#0a7a80'});
  p.circle(cx, cy, 30 * k, {fill: '#cfe3e2', stroke: '#0a7a80'}).circle(cx, cy, 10 * k, {fill: '#ffffff', stroke: '#0a7a80'});
  for (const [n, w] of Object.entries(AB_TOWER)) { const [x, yy] = at(100, w); p.text(x, yy + 1.4, n, {bold: true, size: 11, align: 'center'}); }
  p.text(cx, cy + 27, 'von oben, vorn ist unten', {size: 7.5, color: grey, align: 'center'});
  const X = [L + 1.5, 34, 64, 92, 116]; y += 4.6;
  row(y, [[X[0], ''], [X[1], 'Über alles'], [X[2], 'Scheibe'], [X[3], 'Armlänge'], [X[4], 'zum Mittel']], true);
  for (const n of 'ABC') { y += 6.6; row(y, [[X[0], 'Arm ' + n], [X[1], mm('m_' + n), 1], [X[2], mm('d_' + n), 1], [X[3], r.arm[n] === null ? none : abMm(r.arm[n]) + ' mm', 1], [X[4], r.dev ? abSigned(r.dev[n]) + ' mm' : '', 1]]); }
  y += 6.6; row(y, [[X[0], 'Soll'], [X[1], AB_ALL + ' mm'], [X[2], AB_DISC + ' mm'], [X[3], AB_ARM + ' mm'], [X[4], '0 mm']]);
  y += 6.6; row(y, [[X[0], 'Scheibe von links nach rechts'], [X[2], mm('d_quer'), 1]]);
  y += 6.6; row(y, [[X[0], 'Rundheit (größter minus kleinster Durchmesser)'], [X[3], r.round === null ? none : abMm(r.round) + ' mm', 1]]);
  y += 6; for (const s of p.wrap(abTower(r.dev)?.text || 'Welcher Turm abweicht, steht hier, sobald alle drei Arme gemessen sind.', 118, 9)) { p.text(L + 1.5, y, s, {size: 9}); y += 4; }

  y = cy + 33; end = R; bar(y, '2  Versatz der 8 Düsen nach dem Kalibrieren'); y += 11;
  const N = [L + 1.5, 32, 50, 78, 108, 125, 143, 171], keys = Object.keys(AB_NOZZLE), head = ['', 'Düse', 'X', 'Y'];
  row(y, N.map((x, i) => [x, head[i % 4]]), true);
  for (let i = 0; i < 4; i++) { y += 6.6; row(y, [keys[i], keys[i + 4]].flatMap((t, j) => [[N[4 * j], 'T' + t], [N[4 * j + 1], AB_NOZZLE[t] + ' mm'], [N[4 * j + 2], mm(`v${t}_x`), 1], [N[4 * j + 3], mm(`v${t}_y`), 1]])); }

  y += 7; bar(y, `3  ${AB_CHANGES} Werkzeugwechsel am Stück`); y += 11;
  const count = key => abV(ab, key) === undefined ? none : String(abV(ab, key));
  row(y, [[L + 1.5, AB_FIELDS.wechsel[0]], [108, abV(ab, 'wechsel') === undefined ? none : `${count('wechsel')} von ${AB_CHANGES}`, 1]]);
  y += 6.6; row(y, [[L + 1.5, AB_FIELDS.wechselfehler[0]], [108, count('wechselfehler'), 1]]);

  y += 7; bar(y, '4  Bremse und Geber bei 55 °C Kammer'); y += 11;
  const unit = (key, s) => abV(ab, key) === undefined ? none : siNum(abV(ab, key)) + s, W = [L + 1.5, 78, 107, 136, 166];
  row(y, ['', 'Kammer', 'Turm A', 'Turm B', 'Turm C'].map((s, i) => [W[i], s]), true);
  for (const [c, s] of [['b', 'Bremse: Wagen abgesackt'], ['g', 'Geber: Abweichung nach der Fahrt']]) { y += 6.6; row(y, [[W[0], s], [W[1], unit('kammer_' + c, ' °C'), 1], ...['A', 'B', 'C'].map((n, i) => [W[2 + i], mm(`${c}_${n}`), 1])]); }
  y += 6.6; row(y, [[W[0], AB_FIELDS.halten[0]], [W[1], unit('halten', ' min'), 1], [W[2], AB_FIELDS.alarm[0]], [W[4], count('alarm'), 1]]);

  y += 8; const u = ab.urteil, gone = abMissing(ab).length;
  p.rect(L, y, R - L, 9, {fill: '#e4eceb'});
  p.text(L + 1.5, y + 6, 'Ergebnis: ' + (u ? `${u.ok ? 'abgenommen' : 'NICHT abgenommen'} (${u.name}, ${date(u.t)})` : 'offen'), {bold: true, size: 11, color: !u ? grey : u.ok ? '#12813f' : '#b3261e'});
  if (gone) p.text(R - 1.5, y + 6, `${gone} von ${Object.keys(AB_FIELDS).length} Werten nicht gemessen`, {size: 9, color: grey, align: 'right'});
  y += 14;
  for (const s of p.wrap('Armlänge = über alles minus Scheibe. Der Vergleich der Arme untereinander zeigt den Turm, gemeinsames Schrumpfen beim Abkühlen zählt nicht mit. Der Hinweis auf den Turm ist gerechnet und gilt für einen einzelnen Fehler. Steht ein Turm 0,5 mm falsch und ist nicht kalibriert, ändert das einen Arm nur um etwa 0,05 bis 0,16 mm. Hat eine Kalibrierung den Fehler schon ausgeglichen, sind die Arme gleich lang. Bremse: Bis etwa 0,7 mm kann der Motor beim Einschalten ausmachen.', R - L, 8)) { p.text(L, y, s, {size: 8, color: grey}); y += 3.6; }
  y = Math.max(y + 12, 276); p.line(L, y, 95, y); p.text(L, y + 4, 'Datum, Unterschrift', {size: 8});
  return p;
}

for (const n of ['Abnahme', 'Maschine', 'Einstellungen']) { const p = PAGES[n]; delete PAGES[n]; PAGES[n] = p; }
