// Dateien auf dem Drucker: auswählen und starten (Rückfrage "Bett frei?").
import {app, h, esc, t, dauer, frage, befehl, lage, gehe} from '../core.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 2h8l4 4v16H6z"/><path d="M14 2v4h4"/></svg>';
let el = null;

export async function drucken(datei) {
  if (lage().drucken || lage().pause) return;
  if (await frage(t('frage.starten', {datei}), {ja: t('knopf.starten')})) {
    if (await befehl(() => app.mr.start(datei)) !== null) gehe('uebersicht');
  }
}

export default {
  id: 'dateien', icon: ICON,
  async zeigen(main) {
    el = h(`<section class="karte"><h2>${t('dateien.titel')}</h2><ul class="liste" id="li"></ul></section>`); main.append(el);
    const r = await befehl(() => app.mr.files());
    if (!el) return;
    const li = el.querySelector('#li'), fs = (r || []).filter(f => /\.(gcode|g|gco|3mf)$/i.test(f.path)).sort((a, b) => b.modified - a.modified);
    if (!fs.length) { li.append(h(`<li>${t('dateien.leer')}</li>`)); return; }
    for (const f of fs) {
      const z = h(`<li><img alt=""><div class="info"><b>${esc(f.path)}</b><small>${new Date(f.modified * 1000).toLocaleString()}</small></div>
        <button class="k-pe">${t('knopf.starten')}</button></li>`);
      z.querySelector('button').onclick = () => drucken(f.path);
      li.append(z);
      app.mr.metadata(f.path).then(m => {                 // Vorschaubild und Dauer, wenn der Slicer sie mitgeschickt hat
        const th = (m.thumbnails || []).sort((a, b) => b.width - a.width)[0];
        if (th) z.querySelector('img').src = app.mr.fileUrl((f.path.includes('/') ? f.path.replace(/[^/]+$/, '') : '') + th.relative_path);
        const s = [m.estimated_time ? t('dateien.dauer', {zeit: dauer(m.estimated_time)}) : '', m.filament_total ? t('dateien.filament', {m: (m.filament_total / 1000).toFixed(1)}) : ''].filter(Boolean).join(' · ');
        if (s) z.querySelector('small').textContent += ' · ' + s;
      }).catch(() => null);
    }
  },
  verlassen() { el = null; },
  status(st) { if (el) el.querySelectorAll('button.k-pe').forEach(b => b.disabled = lage(st).drucken || lage(st).pause); },
};
