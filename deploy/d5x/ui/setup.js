// DTC (5X): commissioning assistant for the real printer ("Inbetriebnahme"), step by step.
// Every step can be ticked; ticks are kept in the Moonraker database (namespace dtc, key inbetrieb).
// Checks that the page can see itself (Klipper ready, end stops pressed, heater warming) tick on their own.
"use strict";
let IB = {done: {}}, ibEnd = {}, ibHeat = {}, ibCfg = null;

const IB_STEPS = [
  ['verbindung', 'Verbindung', 'Klipper läuft und beide Boards antworten.'],
  ['notaus', 'Not-Aus', 'Den roten Not-Aus-Knopf oben rechts und den Schalter am Gerät kennen. Bei jedem folgenden Schritt die Hand am Not-Aus.'],
  ['endschalter', 'Endschalter', 'Jeden Schalter von Hand drücken. Wird er hier als „gedrückt“ gesehen, ist er abgehakt.'],
  ['motoren', 'Motoren', 'Jeden Motor einzeln kurz hin und her fahren lassen (je 10 mm). Richtiger Turm, richtige Richtung?'],
  ['referenz', 'Referenzfahrt', 'G28: alle Türme fahren nach oben an die Endschalter. Hand am Not-Aus.'],
  ['sicherheit', 'Sicherheitstest', 'Vor dem ersten richtigen Heizen: 7 Tests mit Messwerten, die Bremse zuerst. Am Ende gibt es ein Blatt als PDF.'],
  ['heizer', 'Heizungen', 'Düse auf 60 °C, Bett auf 45 °C. Steigt die Temperatur um 10 Grad, ist die Heizung abgehakt.'],
  ['luefter', 'Lüfter und Licht', 'Lüfter und alle Lichter einmal an und aus.'],
  ['docks', 'Werkzeugdocks einlernen', 'Für jedes Werkzeug: Kopf mit „Bewegen“ genau in das Dock fahren, dann „Position übernehmen“.'],
  ['station', 'Reinigungsstation einlernen', 'Auswurfpunkt, Anfang und Ende des Wischers anfahren und übernehmen.'],
  ['kalibrieren', 'Kalibrieren', 'Türme oben, Kreis um die Platte, Bett-Höhe, Bett-Mesh (ca. 5 Minuten).'],
  ['trocken', 'Trockenlauf aus', 'Erst jetzt darf der Drucker heizen und extrudieren: D5X_DRY_RUN ENABLE=0.'],
  ['slicer', 'Slicer verbinden', 'Im Slicer unter Drucker bei „Hostname/IP“ diese Adresse eintragen. Am Windows-PC den Twin umstellen (siehe unten).'],
];
const ibSave = () => run(dbSet('inbetrieb', IB));
const ibTick = (k, v = true) => { if (!!IB.done[k] !== v) { IB.done[k] = v ? Date.now() / 1000 : 0; ibSave(); } };
const sv = () => P.save_variables?.variables || {};

function ibBody(k) {
  const pos = P.toolhead?.position || [0, 0, 0], v = sv();
  if (k === 'verbindung') {
    const ok = P.webhooks?.state === 'ready'; if (ok) ibTick(k);
    return `<div class="line"><span>Klipper</span><span class="pill ${ok ? 'ok' : 'bad'}">${esc(P.webhooks?.state || '?')}</span></div>` + (ok ? '' : `<p class="muted">${esc(P.webhooks?.state_message || '')}</p>`);
  }
  if (k === 'endschalter') {
    const names = Object.keys(ibEnd.state || {});
    if (names.length && names.every(n => ibEnd.seen?.[n])) ibTick(k);
    const live = Date.now() < (ibEnd.until || 0);
    return `<div class="row fill" style="margin-bottom:6px"><button data-ibend>${live ? 'Liest mit … (' + Math.ceil((ibEnd.until - Date.now()) / 1000) + ' s)' : 'Endschalter 60 s mitlesen'}</button></div>` + (names.length ? names.map(n => `<div class="line"><span>${esc(n)}</span><span><span class="pill ${ibEnd.state[n] === 'TRIGGERED' ? 'warn' : ''}">${ibEnd.state[n] === 'TRIGGERED' ? 'gedrückt' : 'offen'}</span> ${ibEnd.seen?.[n] ? '✓' : ''}</span></div>`).join('') : '<p class="muted">Knopf drücken, dann die Schalter von Hand betätigen.</p>');
  }
  if (k === 'motoren') return `<div class="row fill">${(ibCfg?.steppers || ['stepper_a', 'stepper_b', 'stepper_c']).map(s => `<button data-ibgcode="STEPPER_BUZZ STEPPER=${s}" data-label="${s} bewegen">${s}</button>`).join('')}</div>`;
  if (k === 'referenz') return `<div class="row fill"><button data-macro="G28" data-label="Referenzfahrt">⌂ G28</button></div>`;
  if (k === 'sicherheit') { const n = siDone(); if (n === SI_TESTS.length) ibTick(k); return `<div class="line"><span>Abgeschlossen</span><b>${n} von ${SI_TESTS.length}</b></div><div class="row fill"><a class="btn" href="#Sicherheitstest">Sicherheitstest öffnen</a></div>`; }
  if (k === 'heizer') {
    const rows = [['extruder', 'Düse', 60], ['heater_bed', 'Bett', 45]].map(([o, n, t]) => {
      const cur = P[o]?.temperature || 0; if (ibHeat[o] != null && cur >= ibHeat[o] + 10) { ibHeat[o + '_ok'] = true; }
      return `<div class="line"><span>${n}: ${cur.toFixed(1)} °C ${ibHeat[o + '_ok'] ? '✓ heizt' : ''}</span><span><button data-ibheat="${o}" data-t="${t}">${t} °C testen</button></span></div>`;
    });
    if (ibHeat.extruder_ok && ibHeat.heater_bed_ok) ibTick(k);
    return rows.join('') + `<div class="row fill" style="margin-top:6px"><button data-ibgcode="TURN_OFF_HEATERS" data-label="Heizungen aus">Alle Heizungen aus</button></div>`;
  }
  if (k === 'luefter') return `<div class="row fill"><button data-ibgcode="M106 S255" data-label="Lüfter an">Lüfter an</button><button data-ibgcode="M107" data-label="Lüfter aus">Lüfter aus</button><button data-macro="LICHT" data-label="Licht">Licht</button></div>`;
  if (k === 'docks') return `<p class="muted">Kopf jetzt: X ${pos[0].toFixed(2)} · Y ${pos[1].toFixed(2)} · Z ${pos[2].toFixed(2)}</p>` +
    Array.from({length: 8}, (_, t) => { const x = v['d5x_dock_t' + t + '_x']; return `<div class="line"><span>T${t}: ${x != null ? `${(+x).toFixed(2)} / ${(+v['d5x_dock_t' + t + '_y']).toFixed(2)} / ${(+v['d5x_dock_t' + t + '_z']).toFixed(2)}` : '<span class="muted">CAD-Wert</span>'}</span><button data-ibteach="d5x_dock_t${t}">Position übernehmen</button></div>`; }).join('') + moveHtml();
  if (k === 'station') return `<p class="muted">Kopf jetzt: X ${pos[0].toFixed(2)} · Y ${pos[1].toFixed(2)} · Z ${pos[2].toFixed(2)}</p>` +
    [['d5x_prime', 'Auswurfpunkt'], ['d5x_wipe_start', 'Wischer Anfang'], ['d5x_wipe_end', 'Wischer Ende']].map(([key, n]) => { const x = v[key + '_x']; return `<div class="line"><span>${n}: ${x != null ? `${(+x).toFixed(2)} / ${(+v[key + '_y']).toFixed(2)} / ${(+v[key + '_z']).toFixed(2)}` : '<span class="muted">nicht eingelernt</span>'}</span><button data-ibteach="${key}">Position übernehmen</button></div>`; }).join('') + moveHtml();
  if (k === 'kalibrieren') return `<div class="row fill"><button data-macro="DX_CALIBRATE" data-label="Kalibrieren">Kalibrieren</button></div>`;
  if (k === 'trocken') { const dry = P.d5x_kinematics?.dry_run; if (dry === false) ibTick(k); return `<div class="line"><span>Trockenlauf</span><span class="pill ${dry ? 'warn' : 'ok'}">${dry ? 'an (heizt nicht)' : 'aus'}</span></div><div class="row fill"><button data-ibgcode="D5X_DRY_RUN ENABLE=0" data-label="Trockenlauf aus">Trockenlauf aus</button></div>`; }
  if (k === 'slicer') return `<div class="line"><span>Adresse für den Slicer</span><b>${esc(location.host)}</b></div><p class="muted">Twin und Kameras am Windows-PC auf diesen Drucker umstellen (PowerShell im Ordner d5x-twin):</p><pre>.\\tools\\drucker_verbinden.ps1 -Ip ${esc(location.hostname)} -Port ${esc(location.port || '80')}</pre>`;
  return '';
}

PAGES.Inbetriebnahme = {icon: '✔', async render() {
  main.innerHTML = card('Inbetriebnahme', '<div id="ib">lädt …</div>');
  IB = {done: {}, ...(await dbGet('inbetrieb', {done: {}}))};
  await siLoad();
  try { const c = (await api('printer/objects/query?configfile=settings')).status.configfile.settings; ibCfg = {steppers: Object.keys(c).filter(n => /^stepper_/.test(n))}; } catch (x) { ibCfg = null; }
  this.update();
}, update() {
  const el = $('#ib'); if (!el) return;
  const n = IB_STEPS.filter(([k]) => IB.done[k]).length;
  html(el, `<div class="line"><span>Fortschritt</span><b>${n} von ${IB_STEPS.length}</b></div><div class="bar"><i style="width:${n / IB_STEPS.length * 100}%"></i></div>` +
    IB_STEPS.map(([k, t, d], i) => `<section class="card" style="margin-top:10px"><h2><label class="row"><input type="checkbox" data-ibdone="${k}" ${IB.done[k] ? 'checked' : ''}> ${i + 1}. ${t}</label></h2><p class="muted">${d}</p>${ibBody(k)}</section>`).join('') +
    `<div class="row fill" style="margin-top:10px"><button data-ibreset>Alle Haken zurücksetzen</button></div>`);
  // reading the end stops counts as printer activity in Klipper (buttons would lock): only while asked, 60 s
  if (Date.now() < (ibEnd.until || 0) && Date.now() - (ibEnd.at || 0) > 700) {
    ibEnd.at = Date.now();
    api('printer/query_endstops/status').then(r => { ibEnd.state = r; ibEnd.seen = ibEnd.seen || {}; for (const [n, s] of Object.entries(r)) if (s === 'TRIGGERED') ibEnd.seen[n] = true; }).catch(() => {});
  }
}};

document.addEventListener('change', e => { const d = e.target.dataset; if (d.ibdone) { ibTick(d.ibdone, e.target.checked); PAGES.Inbetriebnahme.update(); } });
document.addEventListener('click', async e => {
  const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
  if (d.ibgcode) motion(d.ibgcode, d.label);
  if (d.ibend !== undefined) { ibEnd.until = Date.now() + 60000; PAGES.Inbetriebnahme.update(); }
  if (d.ibheat) { ibHeat[d.ibheat] = P[d.ibheat]?.temperature || 0; ibHeat[d.ibheat + '_ok'] = false; gcode(d.ibheat === 'extruder' ? 'M104 S' + d.t : 'M140 S' + d.t, 'Heizt auf ' + d.t + ' °C'); }
  if (d.ibteach) {
    const p = P.toolhead?.position; if (!p) return;
    const NAMES = {d5x_prime: 'den Auswurfpunkt (Düse ausspülen)', d5x_wipe_start: 'den Anfang des Wischers', d5x_wipe_end: 'das Ende des Wischers'};
    const dock = /^d5x_dock_t(\d)$/.exec(d.ibteach);
    const what = dock ? `das Dock von Werkzeug T${dock[1]}` : (NAMES[d.ibteach] || d.ibteach);
    let warn = '';
    if (dock) { const t = +dock[1], dx = [-147, -105, -63, -21, 21, 63, 105, 147][t]; if (Math.hypot(p[0] - dx, p[1] + 271) > 15) warn = ` ACHTUNG: Das liegt mehr als 15 mm neben dem Plan-Wert (X ${dx}, Y -271). Steht der Kopf wirklich im Dock von T${t}?`; }
    if (!await ask('Aktuelle Kopfposition speichern?', `Der Kopf bewegt sich dabei nicht. Seine jetzige Position (X ${p[0].toFixed(2)}, Y ${p[1].toFixed(2)}, Z ${p[2].toFixed(2)}) wird als ${what} gespeichert und ab jetzt bei jedem Werkzeugwechsel angefahren.${warn}`)) return;
    await run(post('printer/gcode/script?script=' + encodeURIComponent(['x', 'y', 'z'].map((a, i) => `SAVE_VARIABLE VARIABLE=${d.ibteach}_${a} VALUE=${p[i].toFixed(3)}`).join('\n'))), 'Gespeichert');
  }
  if (d.ibreset !== undefined && await ask('Alle Haken zurücksetzen?', 'Die eingelernten Positionen bleiben.')) { IB.done = {}; ibSave(); ibEnd.seen = {}; PAGES.Inbetriebnahme.update(); }
});
