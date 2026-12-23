// Werkzeuge T0–T9 (10 Docks): Temperatur, Material/Farbe/Düse (aus dem ACE-Modul d5x_ace), aktives Werkzeug, Spule leer.
// Belegung (Tom 15.12.2026): T0–T3 und T6–T9 Düsen, T4 leer (kein Werkzeug), T5 Stift (keine Heizung, kein Filament).
// Stift/leer kommen bevorzugt aus d5x_ace (pen_tool, empty_tools); die Konstanten sind der Standard.
import {app, h, esc, t, lage, setTemp, toast, nachfuehren} from '../core.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 3h8v6l-2 3v5l-2 4-2-4v-5L8 9z"/></svg>';
export const N_WERKZEUGE = 10, STIFT = 5, LEER = 4;
export const DUESEN_MM = [0.25, 0.5, 0.5, 0.5, null, null, 0.5, 0.5, 0.5, 1.0];   // feste Belegung, falls d5x_ace keine Düse meldet
let el = null;

export default {
  id: 'werkzeuge', icon: ICON, nav: false,
  zeigen(main) { el = h(`<section class="karte"><h2>${t('werkzeuge.titel')}</h2><div class="raster" id="wzr"></div></section>`); main.append(el); },
  verlassen() { el = null; },
  status(st) {
    if (!el) return;
    const l = lage(st), ace = st.d5x_ace || {}, heads = ace.heads || [], leer = ace.empty || [];
    const stiftNr = ace.pen_tool !== undefined ? ace.pen_tool : STIFT, leereDocks = ace.empty_tools || [LEER];
    const r = el.querySelector('#wzr');
    // Der echte Drucker hat EINE Kopfheizung ([extruder], INDX): sie gehört dem Werkzeug am Kopf, die anderen stehen im Dock.
    // Nur ein Drucker mit eigenen Heizungen je Werkzeug (extruder1 … gemeldet, z. B. Phantom) zeigt alle zehn Temperaturen.
    const jeWerkzeug = st.extruder1 !== undefined;
    nachfuehren(r, Array.from({length: Math.max(N_WERKZEUGE, heads.length)}, (_, i) => {
      const an = l.werkzeug === i, stift = i === stiftNr, kein = leereDocks.includes(i);
      const n = jeWerkzeug ? (i === 0 ? 'extruder' : `extruder${i}`) : (an ? l.kopf : null);
      const hz = (n && st[n]) || {}, k = heads[i] || {}, duese = k.nozzle || DUESEN_MM[i];
      const ist = hz.temperature, soll = hz.target;
      const art = stift ? t('werkzeuge.stift') : kein ? t('werkzeuge.kein_werkzeug') : '';
      const temp = stift ? t('werkzeuge.keine_heizung') : kein ? '' : !n ? t('werkzeuge.im_dock')
        : `${ist !== undefined ? Math.round(ist) + ' °C' : '–'} → ${soll ? Math.round(soll) + ' °C' : t('werkzeuge.aus')}`;
      const b = h(`<button class="wz ${an ? 'an' : ''} ${leer[i] ? 'leer' : ''} ${stift || kein ? 'stift' : ''}" data-t="${i}">
        <h3><span class="farbe" style="background:#${esc(stift || kein ? '1D2223' : (k.color || '9DA8A6'))}"></span>T${i}${art ? ' · ' + esc(art) : ''}</h3>
        <small>${esc(temp)}</small>
        <small>${stift || kein ? '' : esc(k.material || '')}${!stift && !kein && duese ? ' · ' + t('werkzeuge.duese', {d: duese}) : ''}</small>
        <small>${an ? '● ' + t('werkzeuge.aktiv') : ''}${leer[i] ? '⚠ ' + t('werkzeuge.leer') : ''}</small></button>`);
      b.onclick = () => app.alt ? toast(t('zustand.offline')) : stift ? toast(t('werkzeuge.stift_hinweis', {n: i})) : kein ? toast(t('werkzeuge.kein_hinweis', {n: i}))
        : !n ? toast(t('werkzeuge.im_dock_hinweis', {n: i})) : setTemp({id: n, name: `T${i}`, soll});
      return b;
    }));
  },
};
