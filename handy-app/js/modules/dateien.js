// Dateien auf dem Drucker: suchen, auswählen und starten (Rückfrage "Bett frei?").
// Aufgabe 1 (JETZT2): Suchfeld (Name, ohne Groß/Klein), Anzahl, Vorschau/Dauer nur für sichtbare Zeilen und
// höchstens 4 Abfragen gleichzeitig (200 Dateien = sonst 200 gleichzeitige Anfragen an den Mini-PC).
import {app, h, esc, t, dauer, befehl, lage, gehe, standbild, toast, dateiName, ladeQueue, nachfuehren, symbol} from '../core.js';
import {lang} from '../i18n.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 2h8l4 4v16H6z"/><path d="M14 2v4h4"/></svg>';
let el = null, beobachter = null;
const PARALLEL = 4;
const KURZLISTE = 3;

// Druck starten (Tom 21.12., Vorschlag 12 A+B+C, zusammengeführt in EINEN Dialog): Datei antippen → Dialog mit
// Kamerabild „Bett leer?“ (C), den Werkzeugen des Drucks und ob das Filament reicht (B), dann „Drucken“ (A).
// Läuft schon ein Druck, stellt sich die Datei hinten an (Tom 22.12., f2 B)
async function anstellen(datei) {
  if (!app.queue.da) return toast(t('queue.fehlt'));
  const r = await befehl(() => app.mr.queueAdd(datei));
  if (r === null) return;
  await ladeQueue();
  toast(t('queue.dazu', {datei: dateiName(datei), n: app.queue.jobs.length}));
}
let beschaeftigt = false;          // Doppeltipp: nicht zwei Dialoge und nicht zweimal anstellen
export async function drucken(datei, opt) {
  if (beschaeftigt) return;
  beschaeftigt = true;
  try { await starten(datei, opt); } finally { beschaeftigt = false; }
}
async function starten(datei, {jobId = null, bettGeprueft = false} = {}) {
  // B2 (Tom 22.12.): geht der Start nicht, sagt die App warum (vorher passierte beim Tippen einfach nichts)
  const l = lage(), wh = (app.status && app.status.webhooks) || {};
  if (app.alt) return toast(t('zustand.offline'), 'warn');       // ohne Verbindung ist der Stand alt: nichts starten
  if (l.drucken || l.pause) return jobId ? toast(t('start.laeuft', {datei: l.datei || '?'})) : anstellen(datei);
  if (wh.state && wh.state !== 'ready') return toast(t('start.nicht_bereit', {m: (wh.state_message || wh.state).split('\n')[0]}), 'warn');
  try { await app.mr.metadata(datei); } catch (e) {
    if (/404|not found|does not exist/i.test(e.message)) return toast(t('start.datei_weg', {datei}), 'warn');
  }
  const d = h(`<dialog class="startdialog"><h3>${esc(datei)}</h3>
    <div class="kam klein"><img alt=""><span class="leer">${t('kamera.laedt')}</span></div><p class="frage">${t(bettGeprueft ? 'start.bett_geprueft' : 'start.bett_leer')}</p>
    <ul class="werkzeuge" id="wzl"><li>${t('start.pruefe')}</li></ul>
    <div class="zeile"><button class="knopf k-grau" value="nein">${t('knopf.abbrechen')}</button><button class="knopf k-pe" value="ja">${t('knopf.starten')}</button></div></dialog>`);
  document.body.append(d); d.showModal();
  standbild(app.cams.some(c => /^K1/.test(c.name)) ? app.cams.find(c => /^K1/.test(c.name)).name : app.cam, 640).then(b => {
    const im = d.querySelector('img'), le = d.querySelector('.leer');
    if (b) { im.src = b; le.hidden = true; } else le.textContent = t('kamera.keine');
  });
  app.mr.metadata(datei).then(m => d.querySelector('#wzl').replaceChildren(...startPruefung(m, app.status).map(z =>
    h(`<li class="${z.ok === false ? 'warn' : ''}">${z.ok === false ? '⚠ ' : z.ok ? '✓ ' : '• '}${esc(z.text)}</li>`)))).catch(() =>
    d.querySelector('#wzl').replaceChildren(h(`<li>${t('start.keine_daten')}</li>`)));
  const ok = await new Promise(res => { d.querySelectorAll('.zeile button').forEach(b => b.onclick = () => d.close(b.value)); d.onclose = () => { res(d.returnValue === 'ja'); d.remove(); }; });
  if (!ok) return;
  if (app.alt) return toast(t('zustand.offline'));
  if (lage().drucken || lage().pause) return toast(t('start.laeuft', {datei: lage().datei}));
  try {
    await app.mr.start(datei);
    if (jobId) { await befehl(() => app.mr.queueDelete(jobId)); ladeQueue(); }   // gestartet: raus aus der Warteschlange
    gehe('uebersicht');
  } catch (e) { if (e.message !== 'login') toast(t('start.fehlgeschlagen', {e: e.message}), 'warn'); }
}

// Werkzeuge des Drucks und Filament: aus den Metadaten (referenced_tools, Filamentmenge) und dem ACE-Stand (leer, Restmenge)
export function startPruefung(m, st) {
  const ace = (st && st.d5x_ace) || {}, heads = ace.heads || [], leer = ace.empty || [], stift = ace.pen_tool, ohne = ace.empty_tools || [];
  const tools = (m.referenced_tools || []).map(Number).filter(Number.isInteger);
  const out = [];
  if (!tools.length) out.push({text: t('start.werkzeuge_unbekannt')});
  for (const i of tools) {
    const k = heads[i] || {}, rest = k.remaining_g ?? k.weight ?? null;
    if (ohne.includes(i)) out.push({ok: false, text: t('start.kein_werkzeug', {n: i})});
    else if (i === stift) out.push({ok: true, text: t('start.stift', {n: i})});
    else if (leer[i]) out.push({ok: false, text: t('start.leer', {n: i})});
    else out.push({ok: rest === null ? null : true, text: `T${i}` + (k.material ? ' · ' + k.material : '') + (k.nozzle ? ' · ' + k.nozzle + ' mm' : '') + (rest !== null ? ' · ' + t('start.rest', {g: Math.round(rest)}) : '')});
  }
  const brauch = m.filament_weight_total || null;
  if (brauch) {
    const reste = tools.map(i => (heads[i] || {}).remaining_g ?? (heads[i] || {}).weight ?? null);
    const bekannt = reste.length && reste.every(r => r !== null), summe = reste.reduce((a, b) => a + (b || 0), 0);
    out.push(bekannt ? {ok: summe >= brauch, text: t(summe >= brauch ? 'start.reicht' : 'start.reicht_nicht', {g: Math.round(brauch), r: Math.round(summe)})}
      : {text: t('start.brauch', {g: Math.round(brauch)})});
  }
  return out;
}

// kleine Warteschlange für Metadaten (Vorschaubild, Dauer)
const schlange = [];
let laufend = 0;
function holeMeta(job) { schlange.push(job); weiter(); }
function weiter() {
  while (laufend < PARALLEL && schlange.length) {
    const job = schlange.shift();
    if (!job.z.isConnected) continue;
    laufend++;
    job.run().finally(() => { laufend--; weiter(); });
  }
}

// Navigation mit vier Tabs (Tom 21.12., Vorschlag 17 A): Dateien, Verlauf und Zeichnen teilen sich den Tab „Dateien“
export function umschalter(akt) {
  return `<div class="wahl reiter" role="navigation" aria-label="${t('dateien.bereich')}">${['dateien', 'verlauf', 'zeichnen'].map(id => `<button data-geh="${id}" ${id === akt ? 'class="an" aria-current="page"' : ''}>${t('nav.' + id)}</button>`).join('')}</div>`;
}
export function umschalterAn(root) { root.querySelectorAll('[data-geh]').forEach(b => b.onclick = () => gehe(b.dataset.geh)); }

export function passt(name, such) {
  const s = such.trim().toLowerCase();
  return !s || s.split(/\s+/).every(w => name.toLowerCase().includes(w));
}

// Warteschlange oben in „Dateien“: was läuft, was danach kommt (Bild f2 B)
function queueKarte() {
  const box = el && el.querySelector('#schlange');
  if (!box) return;
  const l = lage(), jobs = app.queue.jobs;
  const aktiv = l.drucken || l.pause;
  box.hidden = !jobs.length && !aktiv;
  if (box.hidden) return box.replaceChildren();
  const zeile = (j, i) => {
    const z = h(`<li class="${i ? 'danach' : 'naechste'}"><span class="dateisymbol">${symbol('datei')}</span>
      <div class="info"><small>${t(i ? 'queue.danach' : 'queue.naechste')}</small><b>${esc(j.filename)}</b></div>
      ${j.job_id != null ? `<button class="b2-knopf" aria-label="${esc(t('queue.weg_datei', {datei: j.filename}))}">${symbol('schliessen')}</button>` : ''}</li>`);
    const b = z.querySelector('button');
    if (b) b.onclick = () => befehl(async () => { await app.mr.queueDelete(j.job_id); await ladeQueue(); });
    return z;
  };
  const inhalt = [h(`<header class="b2-kartenkopf"><h3>${t('queue.titel')}</h3>
    ${app.queue.da ? `<small>${t('queue.anzahl', {n: jobs.length})}</small>` : ''}</header>`)];
  if (aktiv) {
    const p = Math.floor(l.p * 100);
    inhalt.push(h(`<div class="queue-aktuell"><div class="b2-kartenkopf"><h3>${t(l.pause ? 'zustand.paused' : 'queue.laeuft')}</h3><b>${p} %</b></div>
      <strong>${esc(l.datei)}</strong><progress value="${p}" max="100" aria-label="${t('b2.fortschritt')}"></progress></div>`));
  }
  const ul = h('<ul></ul>');
  ul.append(...jobs.map(zeile));
  inhalt.push(ul);
  nachfuehren(box, inhalt);
}
function beschriften(st = app.status) {
  if (!el) return;
  const busy = lage(st).drucken || lage(st).pause;
  el.querySelectorAll('li[data-name] button').forEach(b => { b.textContent = t(busy ? 'knopf.anstellen' : 'knopf.starten'); });
}

let anzahl = 0, lauf = 0, alleDateien = false;
function filtern() {
  if (!el) return;
  const such = el.querySelector('#such'), anz = el.querySelector('#anz'), alle = el.querySelector('#alle-dateien');
  const filter = such.value.trim();
  let n = 0;
  el.querySelectorAll('li[data-name]').forEach(z => {
    const ok = passt(z.dataset.name, filter);
    z.hidden = !ok || (!filter && !alleDateien && n >= KURZLISTE);
    if (ok) n++;
  });
  anz.textContent = !anzahl ? '' : filter ? t('dateien.treffer', {n, gesamt: anzahl}) : t('dateien.anzahl', {n: anzahl});
  el.querySelector('.dateien-kein-treffer').hidden = !anzahl || n > 0;
  alle.hidden = !!filter || anzahl <= KURZLISTE;
  alle.textContent = t(alleDateien ? 'dateien.weniger' : 'dateien.alle');
  alle.setAttribute('aria-expanded', alleDateien);
}
// Liste (neu) füllen: beim Öffnen und wenn sich am Drucker eine Datei ändert
async function laden() {
  const mein = el, nr = ++lauf;
  let r = null;
  try { r = await app.mr.files(); } catch (e) { /* offline */ }
  if (!el || el !== mein || nr !== lauf) return;        // Seite gewechselt oder neuerer Abruf unterwegs
  const li = el.querySelector('#li');
  if (!r) { if (!li.querySelector('li[data-name]')) li.replaceChildren(h(`<li>${t('dateien.offline')}</li>`)); return; }
  const fs = r.filter(f => /\.(gcode|g|gco|3mf)$/i.test(f.path)).sort((a, b) => b.modified - a.modified);
  anzahl = fs.length;
  beobachter && beobachter.disconnect(); schlange.length = 0;
  li.replaceChildren();
  if (!fs.length) { li.append(h(`<li>${t('dateien.leer')}</li>`)); filtern(); return; }
  beobachter = 'IntersectionObserver' in window ? new IntersectionObserver((es, quelle) => es.forEach(e => {
    if (e.isIntersecting && e.target._meta) { const m = e.target._meta; e.target._meta = null; quelle.unobserve(e.target); holeMeta(m); }
  }), {rootMargin: '300px'}) : null;
  for (const f of fs) {
    const z = h(`<li data-name="${esc(f.path)}"><span class="dateisymbol"><img alt="" hidden>${symbol('datei')}</span>
      <div class="info"><b>${esc(f.path)}</b><small>${f.modified ? esc(new Date(f.modified * 1000).toLocaleString(lang)) : ''}</small></div>
      <button class="k-pe">${t('knopf.starten')}</button></li>`);
    z.querySelector('button').onclick = () => drucken(f.path);
    li.append(z);
    z._meta = {z, run: () => app.mr.metadata(f.path).then(m => {           // Vorschaubild und Dauer, wenn der Slicer sie mitgeschickt hat
      const th = (m.thumbnails || []).sort((a, b) => b.width - a.width)[0];
      if (th) {
        const im = z.querySelector('img');
        im.onload = () => { im.hidden = false; };
        im.src = app.mr.fileUrl((f.path.includes('/') ? f.path.replace(/[^/]+$/, '') : '') + th.relative_path);
      }
      const s = [m.estimated_time ? t('dateien.dauer', {zeit: dauer(m.estimated_time)}) : '', m.filament_total ? t('dateien.filament', {m: (m.filament_total / 1000).toFixed(1)}) : ''].filter(Boolean).join(' · ');
      if (s) {
        const detail = z.querySelector('small');
        detail.textContent = [detail.textContent, s].filter(Boolean).join(' · ');
      }
    }).catch(() => null)};
    if (beobachter) beobachter.observe(z); else { holeMeta(z._meta); z._meta = null; }
  }
  filtern(); beschriften();
}

export default {
  id: 'dateien', icon: ICON,
  async zeigen(main) {
    anzahl = 0; alleDateien = false;
    el = h(`<div class="gestaltete-seite dateienseite">${umschalter('dateien')}<header class="seitenkopf"><h2>${t('dateien.titel')}</h2></header>
      <section id="schlange" class="karte schlange" hidden></section>
      <section class="karte dateienliste"><header class="b2-kartenkopf"><h3>${t('dateien.liste')}</h3><small id="anz" aria-live="polite"></small></header>
        <label class="dateisuche">${symbol('suche')}<input type="search" id="such" aria-label="${t('dateien.suche')}"
          placeholder="${t('dateien.suche')}" autocomplete="off" enterkeyhint="search"></label>
        <ul class="liste" id="li"></ul><p class="dateien-kein-treffer" hidden>${t('dateien.keine_treffer')}</p>
        <button class="b2-knopf listenwechsel" id="alle-dateien" aria-controls="li" hidden></button></section></div>`);
    main.append(el); umschalterAn(el);
    window.addEventListener('dtc-queue', queueKarte); ladeQueue();
    window.addEventListener('dtc-files', laden);
    el.querySelector('#such').oninput = e => {
      if (!e.target.value.trim()) alleDateien = true;
      filtern();
    };
    el.querySelector('#alle-dateien').onclick = () => { alleDateien = !alleDateien; filtern(); };
    await laden();
  },
  verlassen() { window.removeEventListener('dtc-queue', queueKarte); window.removeEventListener('dtc-files', laden); el = null; beobachter && beobachter.disconnect(); beobachter = null; schlange.length = 0; },
  status(st) { beschriften(st); queueKarte(); },
};
