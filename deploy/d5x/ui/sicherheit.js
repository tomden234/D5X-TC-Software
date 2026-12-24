// DTC (5X): safety test, step by step, with a sheet (PDF) of the measured values at the end.
// Klipper measures the sag of the head and the two heater tests itself (klippy/extras/d5x_sicherheit.py), the rest is typed
// in. Nothing is ever filled in by guess: a value that is missing stands on the sheet as "nicht gemessen".
// Kept in the Moonraker database (namespace dtc, key sicherheit), so a test survives the power being switched off.
"use strict";
const SI_ZERO = {name: '', fachkraft: '', geraet: '', werte: {}, urteil: {}, gesehen: {}};
let SI = structuredClone(SI_ZERO), siLoaded = false, siAt = 0, siDraft = {}, siSim = false;

const SI_RISE = 'Weiches Polster (mindestens 5 cm) auf die Platte legen. Niemand greift in den Druckraum, Tür zu.';
// werte: [key, label, unit, reference on the sheet]; auto: comes from Klipper; fach: only an electrician
const SI_TESTS = [
  {k: 'bremse', t: 'Bremse', d: 'Wie weit sackt der Kopf ab, bis die drei Turm-Bremsen greifen? Erst normal abschalten, und nur wenn das hält, der Not-Stopp.',
    werte: [['abschalten', 'Kopf abgesackt beim Abschalten (M84)', 'mm', '', 1], ['notstopp', 'Kopf abgesackt beim Not-Stopp', 'mm', '', 1], ['bremszeit', 'Bremse greift frühestens nach', 'ms', 'angenommen 150', 1]]},
  {k: 'notaus', t: 'Not-Aus', d: 'Der rote Knopf am Gerät nimmt Bett, Kammerheizer, Motoren und Bremsen den Strom. Der Rechner läuft weiter.',
    werte: [['notaus', 'Kopf abgesackt nach dem roten Knopf', 'mm', '', 1], ['stromlos', 'Bett und Motoren waren stromlos', 'ja/nein', 'ja']]},
  {k: 'fuehler', t: 'Heizung ohne Fühler', d: 'Fehlt der Temperaturfühler, muss der Drucker von selbst abschalten. Gemessen wird die Zeit vom ersten falschen Messwert bis zum Halt.',
    werte: [['fuehler heater_bed', 'Bett: Halt nach', 's', 'Drucker hält an', 1], ['fuehler extruder', 'Düse: Halt nach', 's', 'Drucker hält an', 1]]},
  {k: 'uebertemp', t: 'Übertemperatur', d: 'Die Höchsttemperatur wird im Board kurz auf 50 °C gesenkt und dann darüber geheizt. Der Drucker muss anhalten. Der Neustart stellt die echte Grenze wieder her. Den Thermoschalter am Bett prüft das nicht.',
    werte: [['uebertemp heater_bed', 'Bett: angehalten bei', '°C', 'Grenze 50 °C', 1], ['uebertemp extruder', 'Düse: angehalten bei', '°C', 'Grenze 50 °C', 1]]},
  {k: 'strom', t: 'Stromausfall', d: 'Hauptschalter aus, während der Kopf oben steht. Nach dem Einschalten misst die Referenzfahrt, wie weit er abgesackt ist.',
    werte: [['strom', 'Kopf abgesackt beim Stromausfall', 'mm', '', 1]]},
  {k: 'schutzleiter', t: 'Schutzleiter', fach: true, d: 'Widerstand von jedem Metallteil zur Schutzleiterklemme. Nur eine Elektrofachkraft misst hier, bevor das Gerät zum ersten Mal ans Netz geht.',
    werte: [['pe_bett', 'Bettplatte', 'Ω', '≤ 0,3 Ω'], ['pe_rahmen', 'Rahmen', 'Ω', '≤ 0,3 Ω'], ['pe_boden', 'Bodenblech', 'Ω', '≤ 0,3 Ω'], ['pe_schrank', 'Schaltschrank', 'Ω', '≤ 0,3 Ω'], ['pe_filter', 'Filterkasten', 'Ω', '≤ 0,3 Ω'], ['pe_tuer', 'Tür oben', 'Ω', '≤ 0,3 Ω']]},
  {k: 'isolation', t: 'Isolation', fach: true, d: 'Isolationswiderstand zwischen Netzleitern und Schutzleiter. Nur eine Elektrofachkraft misst hier, spannungsfrei.',
    werte: [['iso_geraet', 'Ganzes Gerät', 'MΩ', '≥ 1 MΩ'], ['iso_kalt', 'Heizmatte kalt', 'MΩ', '≥ 1 MΩ'], ['iso_warm', 'Heizmatte warm', 'MΩ', '≥ 1 MΩ']]},
];
const siNum = (v, unit) => v.toLocaleString('de-DE', {maximumFractionDigits: unit === 'Ω' ? 3 : 2});
const siValue = ([k, , unit]) => { const w = SI.werte[k]; return !w ? 'nicht gemessen' : w.text ? w.text : unit === 'ja/nein' ? w.v : `${siNum(w.v, unit)} ${unit}`; };
const siDone = () => SI_TESTS.filter(t => SI.urteil[t.k]).length;
const siSave = () => run(dbSet('sicherheit', SI));
async function siLoad() {
  if (siLoaded) return;
  SI = {...structuredClone(SI_ZERO), ...(await dbGet('sicherheit', {}))};
  try { siSim = 'd5x_sim' in (await api('printer/objects/query?configfile=settings')).status.configfile.settings; siLoaded = true; } catch (x) {}
}
function siPut(key, value) {
  SI.werte[key] = {...value, sim: siSim};
  delete SI.urteil[SI_TESTS.find(t => t.werte.some(w => w[0] === key)).k];   // a new value needs a new judgement
}
// takes over what Klipper has measured; an invalid run (head moved, other reason for the stop) is only reported
function siImport() {
  const all = P.d5x_sicherheit?.ergebnisse; if (!all || !siLoaded) return;
  let change = false;
  for (const [key, e] of Object.entries(all)) {
    if (SI.gesehen[key] === e.t || !SI_TESTS.some(t => t.werte.some(w => w[0] === key))) continue;   // warm, geber: see abnahme.js
    SI.gesehen[key] = e.t; change = true;
    const base = {t: e.t, name: SI.name};
    if (e.durchgefallen) siPut(key, {...base, text: 'Schutz hat NICHT abgeschaltet', schlecht: true});
    else if (!e.ok) toast('Messung ungültig: ' + (e.grund || '?'), true);
    else if (e.kopf_mm !== undefined) {
      siPut(key, {...base, v: Math.max(0, e.kopf_mm), tuerme: e.tuerme_mm});
      if (key === 'notstopp') siPut('bremszeit', {...base, v: e.fallzeit_ms});
    } else siPut(key, {...base, v: e.test === 'fuehler' ? e.zeit_s : e.temp});
  }
  if (change) siSave();
}

const siBtn = (what, label, cls = '') => `<button class="${cls}" data-si="${what}">${label}</button>`;
const siHand = (what, label) => siSim ? `<div class="row fill"><button data-si="${what}">Simulation: ${label}</button></div>` : '';
const siRow = (n, text, body = '') => `<div class="sistep"><b>${n}</b><div><p>${text}</p>${body}</div></div>`;
const SI_MEASURE = siBtn('messen', 'Messen (Referenzfahrt G28)', 'primary');
const SI_RESTART = siBtn('neustart', 'Klipper neu starten');
function siSteps(k) {
  const up = siRow(1, SI_RISE, `<div class="row fill">${siBtn('stellung', 'Kopf nach oben fahren (Z 250)')}</div>`);
  if (k === 'bremse') return up +
    siRow(2, 'Normal abschalten: Die Bremsen schließen, dann gehen die Motoren aus.', `<div class="row fill">${siBtn('abschalten', 'Abschalten')}${SI_MEASURE}</div>`) +
    (SI.werte.abschalten ? siRow(3, `${SI.werte.abschalten.v > 2 ? '<b>Achtung: Der Kopf ist schon beim normalen Abschalten abgesackt. Erst die Bremsen prüfen.</b> ' : ''}Kopf wieder nach oben fahren (Schritt 1), dann der Not-Stopp: Motoren und Bremsen werden im selben Moment stromlos. Der Kopf kann bis zu 11 cm fallen.`, `<div class="row fill">${siBtn('notstopp', 'Not-Stopp auslösen', 'danger')}${SI_RESTART}${SI_MEASURE}</div>`)
      : siRow(3, '<span class="muted">Der Not-Stopp kommt erst, wenn Schritt 2 gemessen ist.</span>'));
  if (k === 'notaus') return up +
    siRow(2, 'Höhe merken, dann den roten Knopf am Gerät drücken.', `<div class="row fill">${siBtn('merken notaus', 'Höhe merken')}</div>${siHand('sim notaus', 'roten Knopf drücken')}`) +
    siRow(3, 'Erst „Motoren abmelden“, dann den Knopf entriegeln und die grüne Start-Taste drücken. Sonst öffnen die Bremsen, bevor die Motoren halten.', `<div class="row fill">${siBtn('abmelden', 'Motoren abmelden')}</div>${siHand('sim start', 'grüne Taste drücken')}`) +
    siRow(4, 'Messen.', `<div class="row fill">${SI_MEASURE}</div>`);
  if (k === 'fuehler') return siRow(1, 'Drucker aus, Netzstecker ziehen: den Fühlerstecker so legen, dass er ohne Griff in den Schaltschrank erreichbar ist. Wieder einschalten.') +
    siRow(2, 'Heizung wählen. Sie heizt auf 45 °C. Dann innerhalb von 5 Minuten den Fühlerstecker abziehen.', `<div class="row fill">${siBtn('fuehler heater_bed', 'Bett')}${siBtn('fuehler extruder', 'Düse')}${siBtn('abbruch', 'Abbrechen')}</div>${siHand('sim fuehler', 'Fühler abziehen')}`) +
    siRow(3, 'Der Drucker hält an, der Messwert erscheint von selbst. Stecker wieder anstecken, dann neu starten.', `<div class="row fill">${SI_RESTART}</div>`);
  if (k === 'uebertemp') return siRow(1, 'Heizung wählen. Sie muss kälter als 45 °C sein. Nicht anfassen, sie wird bis etwa 60 °C warm.', `<div class="row fill">${siBtn('uebertemp heater_bed', 'Bett')}${siBtn('uebertemp extruder', 'Düse')}${siBtn('abbruch', 'Abbrechen')}</div>`) +
    siRow(2, 'Der Drucker hält von selbst an. Danach neu starten, damit gilt wieder die echte Grenze.', `<div class="row fill">${SI_RESTART}</div>`);
  if (k === 'strom') return up +
    siRow(2, 'Höhe merken, dann den Hauptschalter ausschalten.', `<div class="row fill">${siBtn('merken strom', 'Höhe merken')}</div>${siHand('sim netz', 'Strom weg')}`) +
    siRow(3, 'Wieder einschalten und warten, bis Klipper bereit ist. Diese Seite merkt sich alles.', `<div class="row fill">${SI_RESTART}${SI_MEASURE}</div>`);
  return siRow(1, 'Name und Messgerät eintragen, dann die Messwerte.', `<div class="row fill"><input type="text" data-sihead="fachkraft" placeholder="Name der Elektrofachkraft" value="${esc(SI.fachkraft)}"><input type="text" data-sihead="geraet" placeholder="Messgerät (Typ, Nummer)" value="${esc(SI.geraet)}"></div>`);
}
function siLive() {
  const a = P.d5x_sicherheit?.aktiv, h = n => P[n]?.temperature?.toFixed(1) ?? '–';
  const text = P.webhooks?.state !== 'ready' ? 'Der Drucker steht. „Klipper neu starten“, dann weiter.'
    : !P.d5x_sicherheit ? 'In Klipper fehlt [d5x_sicherheit]: Der Drucker kann nichts selbst messen.'
    : !a ? 'Bereit.' : a.test === 'fuehler' ? 'Heizt. Jetzt den Fühlerstecker abziehen.' : a.test === 'uebertemp' ? `Heizt über die gesenkte Grenze von ${a.grenze} °C.` : 'Höhe ist gemerkt. Nach dem Abschalten messen.';
  return `<div class="line"><span>${text}</span><span class="muted">Bett ${h('heater_bed')} °C · Düse ${h('extruder')} °C</span></div>`;
}
function siField(t, w) {
  const [k, label, unit, ref, auto] = w, have = SI.werte[k], draft = siDraft[k] ?? (have && !have.text ? (unit === 'ja/nein' ? have.v : siNum(have.v, unit)) : '');
  const towers = have?.tuerme ? ` · Turm ${Object.entries(have.tuerme).map(([n, v]) => n + ' ' + siNum(v || 0)).join(' · ')}` : '';
  const right = auto ? `<b class="sival${have ? (have.schlecht ? ' bad' : '') : ' none'}">${esc(have ? siValue(w) : '… ' + unit)}</b>`
    : unit === 'ja/nein' ? `<select data-siv="${k}"><option value="">nicht geprüft</option>${['ja', 'nein'].map(v => `<option ${draft === v ? 'selected' : ''}>${v}</option>`).join('')}</select>`
    : `<span class="row"><input type="text" inputmode="decimal" data-siv="${k}" value="${esc(draft)}" placeholder="…" style="width:90px"> ${unit}</span>`;
  return `<div class="line"><span>${label}<br><small class="muted">${esc([ref, have && day(have.t) + (have.name ? ', ' + have.name : '')].filter(Boolean).join(' · '))}${esc(towers)}</small></span>${right}</div>`;
}
PAGES.Sicherheitstest = {icon: '⛨', async render() {
  main.innerHTML = '<div id="si">lädt …</div>';
  siLoaded = false; await siLoad(); this.update();
}, update() {
  const el = $('#si'); if (!el || !siLoaded) return;
  siImport();
  if (!el.contains(document.activeElement?.closest('input,select'))) this.draw(el);
  html($('#silive'), siLive());
}, draw(el) {
  const t = SI_TESTS[siAt], u = SI.urteil[t.k], measured = t.werte.filter(w => SI.werte[w[0]]).length;
  html(el, card('Sicherheitstest', `${siSim ? '<p class="pill warn">Simulation: Das Blatt ist kein Prüfnachweis</p>' : ''}
      <div class="row"><input type="text" data-sihead="name" placeholder="Wer prüft? (Name)" value="${esc(SI.name)}" style="flex:1"><button class="primary" data-si="pdf">Blatt als PDF</button><button data-si="neu">Neues Blatt</button></div>
      <div class="sitabs">${SI_TESTS.map((x, i) => `<button data-sitab="${i}" class="${i === siAt ? 'on' : ''}">${SI.urteil[x.k] ? (SI.urteil[x.k].ok ? '✓' : '✕') : i + 1} ${x.t}</button>`).join('')}</div>`) +
    `<section class="card" style="margin-top:12px"><h2>Test ${siAt + 1} von ${SI_TESTS.length} · ${t.t}</h2><div><p>${t.d}</p><div id="silive"></div>${siSteps(t.k)}</div></section>
     <section class="card" style="margin-top:12px"><h2>Messwerte</h2><div>${t.werte.map(w => siField(t, w)).join('')}
      <p class="muted">${u ? `${u.ok ? 'In Ordnung' : 'Nicht in Ordnung'}: ${esc(u.name)}, ${day(u.t)}` : measured ? 'Noch nicht beurteilt.' : 'Noch nichts gemessen.'}</p>
      <div class="row fill"><button class="primary" data-si="urteil 1">Speichern: in Ordnung</button><button class="danger" data-si="urteil 0">Speichern: nicht in Ordnung</button>${siAt < SI_TESTS.length - 1 ? `<button data-sitab="${siAt + 1}">Nächster Test</button>` : ''}</div></div></section>`);
}};

// typed values of the open test; returns false when something is no number
function siTake(t) {
  const who = t.fach ? SI.fachkraft : SI.name;
  for (const [k, label, unit, , auto] of t.werte) {
    if (auto || siDraft[k] === undefined) continue;
    const raw = siDraft[k].trim();
    if (!raw) { delete SI.werte[k]; delete SI.urteil[t.k]; continue; }
    const v = unit === 'ja/nein' ? raw : /^\d+([.,]\d+)?$/.test(raw) ? +raw.replace(',', '.') : NaN;
    if (Number.isNaN(v)) { toast(`${label}: „${raw}“ ist keine Zahl`, true); return false; }
    if (SI.werte[k]?.v !== v) siPut(k, {v, t: Date.now() / 1000, name: who});
  }
  siDraft = {};
  return true;
}
async function siJudge(ok) {
  const t = SI_TESTS[siAt], who = t.fach ? SI.fachkraft : SI.name;
  if (!who.trim()) return toast(t.fach ? 'Erst den Namen der Elektrofachkraft eintragen.' : 'Erst oben den Namen eintragen.', true);
  if (t.fach && !SI.geraet.trim()) return toast('Erst das Messgerät eintragen.', true);
  if (!siTake(t)) return;
  const miss = t.werte.filter(w => !SI.werte[w[0]]);
  if (miss.length === t.werte.length) { siSave(); return toast('Noch kein Messwert.', true); }
  if (ok && t.werte.some(w => SI.werte[w[0]]?.schlecht)) { siSave(); return toast('Der Schutz hat nicht abgeschaltet, das kann nicht in Ordnung sein.', true); }
  if (miss.length && !await ask('Trotzdem speichern?', `Es fehlt noch: ${miss.map(w => w[1]).join(', ')}. Auf dem Blatt steht dort „nicht gemessen“.`)) return siSave();
  SI.urteil[t.k] = {ok, name: who.trim(), t: Date.now() / 1000};
  siSave(); PAGES.Sicherheitstest.draw($('#si'));
}
async function siDo(what) {
  const [a, b] = what.split(' ');
  const siStart = (siSim ? 'DX_SIM_FEHLER ART=bremse\nG4 P300\n' : '') + 'DX_SICHER_START ';   // simulation: from now on the head has a weight
  if (a === 'pdf') { if (siTake(SI_TESTS[siAt])) { siSave(); siSheet(SI).save(`DTC_Sicherheitstest_${new Date().toLocaleDateString('sv-SE')}.pdf`); } return; }
  if (a === 'neu') {
    if (!await ask('Neues Blatt?', 'Alle Messwerte und Beurteilungen dieses Blatts werden gelöscht. Vorher das PDF speichern.')) return;
    const seen = Object.fromEntries(Object.entries(P.d5x_sicherheit?.ergebnisse || {}).map(([k, e]) => [k, e.t]));
    SI = {...structuredClone(SI_ZERO), name: SI.name, gesehen: seen}; siDraft = {}; siSave(); return PAGES.Sicherheitstest.draw($('#si'));
  }
  if (a === 'urteil') return siJudge(b === '1');
  if (a === 'neustart') return run(post('printer/firmware_restart'), 'Neustart läuft, dauert etwa 20 Sekunden');
  if (a === 'abbruch') return gcode('DX_SICHER_ABBRECHEN', 'Abgebrochen');
  if (a === 'sim') return gcode({notaus: 'DX_SIM_FEHLER ART=notaus', start: 'DX_SIM_FEHLER ART=start', netz: 'DX_SIM_FEHLER ART=netz',
    fuehler: 'DX_SIM_FEHLER ART=fuehler HEATER=' + (P.d5x_sicherheit?.aktiv?.heizer || 'heater_bed')}[b]);
  if (a === 'abmelden') return motion('M84', 'Motoren abmelden');
  if (!SI.name.trim()) return toast('Erst oben den Namen eintragen, er steht später auf dem Blatt.', true);
  if (printing()) return toast('Nicht während eines Drucks.', true);
  if (a === 'stellung') return motion('G28\nG90\nG1 X0 Y0 Z250 F6000', 'Kopf nach oben fahren');
  if (a === 'messen') return motion('G28', 'Messen');
  if (a === 'abschalten') return motion(siStart + 'TEST=abschalten\nM84', 'Abschalten');
  if (a === 'merken') return motion(siStart + 'TEST=' + b, 'Höhe merken');
  if (a === 'notstopp') {
    if (!await ask('Not-Stopp auslösen?', 'Der Kopf kann bis zu 11 cm fallen. Liegt das Polster auf der Platte und ist niemand im Druckraum?', 'Auslösen')) return;
    try { await post('printer/gcode/script?script=' + encodeURIComponent(siStart + 'TEST=notstopp')); } catch (e) { return toast(e.message, true); }
    return run(post('printer/emergency_stop'), 'Not-Stopp ausgelöst');
  }
  if (a === 'fuehler' || a === 'uebertemp') {
    if (b === 'heater_bed' && !siSim && !(SI.werte.pe_bett && SI.werte.iso_geraet) && !await ask('Bett wirklich heizen?', 'Schutzleiter und Isolation sind hier noch nicht eingetragen. Die Heizmatte hat 230 V: erst heizen, wenn eine Elektrofachkraft gemessen hat.', 'Trotzdem heizen')) return;
    return gcode(`DX_SICHER_${a === 'fuehler' ? 'FUEHLER' : 'GRENZE'} HEATER=${b}`, 'Heizt');
  }
}
document.addEventListener('input', e => {
  const d = e.target.dataset;
  if (d.siv) siDraft[d.siv] = e.target.value;
  if (d.sihead) SI[d.sihead] = e.target.value;
});
document.addEventListener('change', e => { if (e.target.dataset.sihead) siSave(); });
document.addEventListener('click', e => {
  const d = e.target.closest('button')?.dataset; if (!d) return;
  if (d.si) siDo(d.si);
  if (d.sitab !== undefined) { if (!siTake(SI_TESTS[siAt])) return; siSave(); siAt = +d.sitab; main.scrollTop = 0; PAGES.Sicherheitstest.draw($('#si')); }
});

// ---------------------------------------------------------------- the sheet
function siSheet(si) {
  const p = new Pdf('DTC (5X) Sicherheitstest'), L = 15, R = 195, X = [L, 78, 114, 150, 170];
  const date = t => new Date(t * 1000).toLocaleDateString('de-DE', {day: '2-digit', month: '2-digit', year: 'numeric'});
  const sim = Object.values(si.werte).some(w => w.sim), val = w => { const o = SI; SI = si; const s = siValue(w); SI = o; return s; };
  p.text(L, 20, 'Sicherheitstest DTC (5X)', {size: 18, bold: true}).text(R, 20, 'Blatt vom ' + date(Date.now() / 1000), {align: 'right'});
  p.text(L, 27, `Geprüft von: ${si.name || '................................'}`);
  p.text(L, 32.5, `Elektrofachkraft: ${si.fachkraft || '................................'}   Messgerät: ${si.geraet || '................................'}`);
  let y = 37;
  if (sim) { p.rect(L, y, R - L, 8, {fill: '#b3261e'}); p.text(105, y + 5.5, 'SIMULATION: Werte aus der Simulation, kein Prüfnachweis', {bold: true, size: 11, color: '#ffffff', align: 'center'}); y += 10; }
  p.rect(L, y, R - L, 6, {fill: '#0a7a80'});
  ['Prüfung', 'Messwert', 'Richtwert', 'Datum', 'Name'].forEach((s, i) => p.text(X[i] + 1.5, y + 4.2, s, {bold: true, size: 9, color: '#ffffff'}));
  y += 6;
  SI_TESTS.forEach((t, i) => {
    const u = si.urteil[t.k];
    p.rect(L, y, R - L, 6.4, {fill: '#e4eceb'});
    p.text(L + 1.5, y + 4.5, `${i + 1}  ${t.t}`, {bold: true});
    p.text(R - 1.5, y + 4.5, u ? `${u.ok ? 'in Ordnung' : 'NICHT in Ordnung'} (${u.name}, ${date(u.t)})` : 'offen', {bold: !!u, size: 9, color: !u ? '#5d6867' : u.ok ? '#12813f' : '#b3261e', align: 'right'});
    y += 6.4;
    for (const w of t.werte) {
      const have = si.werte[w[0]], cells = [w[1], val(w), w[3], have ? date(have.t) : '', have?.name || ''];
      const wide = [X[1] - X[0], X[2] - X[1], X[3] - X[2], X[4] - X[3], R - X[4]];
      const lines = cells.map((c, n) => p.wrap(c, wide[n] - 3, 8.5, n === 1 && !!have));
      const h = 2.2 + 3.6 * Math.max(...lines.map(l => l.length));
      lines.forEach((l, n) => l.forEach((s, j) => p.text(X[n] + 1.5, y + 4 + 3.6 * j, s, {size: 8.5, bold: n === 1 && !!have, color: n === 1 && !have ? '#5d6867' : have?.schlecht && n === 1 ? '#b3261e' : '#1d2223'})));
      y += h; p.line(L, y, R, y, {color: '#dce1e0'});
    }
  });
  y += 5;
  for (const s of p.wrap('Absacken: aus der Referenzfahrt nach dem Abschalten, größte Unsicherheit etwa 0,7 mm (Motor rastet beim Einschalten ein). „Greift frühestens nach“ ist aus der Fallhöhe ohne Reibung gerechnet, die Bremse braucht mindestens so lange. Test 4 prüft nur Klipper, nicht den Thermoschalter am Bett. Richtwerte für Schutzleiter und Isolation: Auslegung der Heizmatte (PR 155), es entscheidet die Elektrofachkraft.', R - L, 8)) { p.text(L, y, s, {size: 8, color: '#5d6867'}); y += 3.6; }
  y = Math.max(y + 14, 272);
  p.line(L, y, 95, y); p.line(115, y, R, y);
  p.text(L, y + 4, 'Datum, Unterschrift Prüfer/in', {size: 8}); p.text(115, y + 4, 'Datum, Unterschrift Elektrofachkraft', {size: 8});
  return p;
}

for (const n of ['Inbetriebnahme', 'Sicherheitstest', 'Maschine', 'Einstellungen']) { const p = PAGES[n]; delete PAGES[n]; PAGES[n] = p; }
