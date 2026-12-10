// Dateien auf dem Drucker: suchen, auswählen und starten (Rückfrage "Bett frei?").
// Aufgabe 1 (JETZT2): Suchfeld (Name, ohne Groß/Klein), Anzahl, Vorschau/Dauer nur für sichtbare Zeilen und
// höchstens 4 Abfragen gleichzeitig (200 Dateien = sonst 200 gleichzeitige Anfragen an den Mini-PC).
import {app, h, esc, t, dauer, frage, befehl, lage, gehe} from '../core.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 2h8l4 4v16H6z"/><path d="M14 2v4h4"/></svg>';
let el = null, beobachter = null;
const PARALLEL = 4;

export async function drucken(datei) {
  if (lage().drucken || lage().pause) return;
  if (await frage(t('frage.starten', {datei}), {ja: t('knopf.starten')})) {
    if (await befehl(() => app.mr.start(datei)) !== null) gehe('uebersicht');
  }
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

export function passt(name, such) {
  const s = such.trim().toLowerCase();
  return !s || s.split(/\s+/).every(w => name.toLowerCase().includes(w));
}

export default {
  id: 'dateien', icon: ICON,
  async zeigen(main) {
    el = h(`<section class="karte"><h2>${t('dateien.titel')}</h2>
      <label class="feld"><span>${t('dateien.suche')}</span><input type="search" id="such" autocomplete="off" enterkeyhint="search"></label>
      <p class="anzahl" id="anz"></p><ul class="liste" id="li"></ul></section>`);
    main.append(el);
    const r = await befehl(() => app.mr.files());
    if (!el) return;
    const li = el.querySelector('#li'), fs = (r || []).filter(f => /\.(gcode|g|gco|3mf)$/i.test(f.path)).sort((a, b) => b.modified - a.modified);
    if (!fs.length) { li.append(h(`<li>${t('dateien.leer')}</li>`)); return; }
    beobachter && beobachter.disconnect();
    beobachter = 'IntersectionObserver' in window ? new IntersectionObserver(es => es.forEach(e => {
      if (e.isIntersecting && e.target._meta) { const m = e.target._meta; e.target._meta = null; beobachter.unobserve(e.target); holeMeta(m); }
    }), {rootMargin: '300px'}) : null;
    for (const f of fs) {
      const z = h(`<li data-name="${esc(f.path)}"><img alt=""><div class="info"><b>${esc(f.path)}</b><small>${new Date(f.modified * 1000).toLocaleString()}</small></div>
        <button class="k-pe">${t('knopf.starten')}</button></li>`);
      z.querySelector('button').onclick = () => drucken(f.path);
      li.append(z);
      z._meta = {z, run: () => app.mr.metadata(f.path).then(m => {           // Vorschaubild und Dauer, wenn der Slicer sie mitgeschickt hat
        const th = (m.thumbnails || []).sort((a, b) => b.width - a.width)[0];
        if (th) z.querySelector('img').src = app.mr.fileUrl((f.path.includes('/') ? f.path.replace(/[^/]+$/, '') : '') + th.relative_path);
        const s = [m.estimated_time ? t('dateien.dauer', {zeit: dauer(m.estimated_time)}) : '', m.filament_total ? t('dateien.filament', {m: (m.filament_total / 1000).toFixed(1)}) : ''].filter(Boolean).join(' · ');
        if (s) z.querySelector('small').textContent += ' · ' + s;
      }).catch(() => null)};
      if (beobachter) beobachter.observe(z); else { holeMeta(z._meta); z._meta = null; }
    }
    const such = el.querySelector('#such'), anz = el.querySelector('#anz');
    const filtern = () => {
      let n = 0;
      li.querySelectorAll('li[data-name]').forEach(z => { const ok = passt(z.dataset.name, such.value); z.hidden = !ok; n += ok; });
      anz.textContent = such.value.trim() ? t('dateien.treffer', {n, gesamt: fs.length}) : t('dateien.anzahl', {n: fs.length});
    };
    such.oninput = filtern;
    filtern();
  },
  verlassen() { el = null; beobachter && beobachter.disconnect(); beobachter = null; schlange.length = 0; },
  status(st) { if (el) el.querySelectorAll('button.k-pe').forEach(b => b.disabled = lage(st).drucken || lage(st).pause); },
};
