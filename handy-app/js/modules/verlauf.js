// Druckverlauf (Moonraker history) mit "Nochmal drucken".
import {app, h, esc, t, dauer, befehl, lage} from '../core.js';
import {drucken} from './dateien.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>';
const WORT = {completed: 'ok', cancelled: 'abgebrochen', error: 'fehler', in_progress: 'laeuft', klippy_shutdown: 'unterbrochen', interrupted: 'unterbrochen', server_exit: 'unterbrochen'};
let el = null;

export default {
  id: 'verlauf', icon: ICON,
  async zeigen(main) {
    el = h(`<section class="karte"><h2>${t('verlauf.titel')}</h2><ul class="liste" id="li"></ul></section>`); main.append(el);
    const r = await befehl(() => app.mr.history(50));
    if (!el) return;
    const li = el.querySelector('#li'), jobs = (r && r.jobs) || [];
    if (!jobs.length) { li.append(h(`<li>${t('verlauf.leer')}</li>`)); return; }
    for (const j of jobs) {
      const z = h(`<li><div class="info"><b>${esc(j.filename)}</b><small>${new Date(j.start_time * 1000).toLocaleString()} · ${t('verlauf.' + (WORT[j.status] || 'unterbrochen'))} · ${dauer(j.print_duration || j.total_duration)}</small></div>
        <button class="k-grau">${t('knopf.nochmal')}</button></li>`);
      z.querySelector('button').onclick = () => drucken(j.filename);
      if (j.exists === false) z.querySelector('button').disabled = true;
      li.append(z);
    }
  },
  verlassen() { el = null; },
  status(st) { if (el) el.querySelectorAll('button').forEach(b => { if (!b.dataset.weg) b.disabled = lage(st).drucken || lage(st).pause; }); },
};
