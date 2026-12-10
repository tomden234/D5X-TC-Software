// Werkzeuge T0–T7: Temperatur, Material/Farbe/Düse (aus dem ACE-Modul d5x_ace), aktives Werkzeug, Spule leer.
import {app, h, esc, t, lage, setTemp} from '../core.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 3h8v6l-2 3v5l-2 4-2-4v-5L8 9z"/></svg>';
let el = null;

export default {
  id: 'werkzeuge', icon: ICON,
  zeigen(main) { el = h(`<section class="karte"><h2>${t('werkzeuge.titel')}</h2><div class="raster" id="wzr"></div></section>`); main.append(el); },
  verlassen() { el = null; },
  status(st) {
    if (!el) return;
    const l = lage(st), ace = st.d5x_ace || {}, heads = ace.heads || [], leer = ace.empty || [];
    const r = el.querySelector('#wzr');
    r.replaceChildren(...Array.from({length: 8}, (_, i) => {
      const n = i === 0 ? 'extruder' : `extruder${i}`, hz = st[n] || {}, k = heads[i] || {};
      const an = l.werkzeug === i, ist = hz.temperature, soll = hz.target;
      const b = h(`<button class="wz ${an ? 'an' : ''} ${leer[i] ? 'leer' : ''}">
        <h3><span class="farbe" style="background:#${esc(k.color || '9DA8A6')}"></span>T${i}</h3>
        <small>${ist !== undefined ? Math.round(ist) + ' °C' : '–'} → ${soll ? Math.round(soll) + ' °C' : 'aus'}</small>
        <small>${esc(k.material || '')}${k.nozzle ? ' · ' + t('werkzeuge.duese', {d: k.nozzle}) : ''}</small>
        <small>${an ? '● ' + t('werkzeuge.aktiv') : ''}${leer[i] ? '⚠ ' + t('werkzeuge.leer') : ''}</small></button>`);
      b.onclick = () => setTemp({id: n, name: `T${i}`, soll});
      return b;
    }));
  },
};
