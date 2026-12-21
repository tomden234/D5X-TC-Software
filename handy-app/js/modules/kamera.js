// Kamera: IMMER Livestream (MJPEG von crowsnest/Moonraker), Umschalter K1–K4, Vollbild.
// Der Stream läuft nur, solange die Seite sichtbar ist (Last am Drucker gering halten).
// Aufgabe 1 (JETZT2): bricht ein Stream ab, zeigt die App „Kamera offline“ und verbindet selbst neu
// (nach 1, 2, 4, 8, 16, dann alle 30 s); eine ausgefallene Kamera wird im Umschalter markiert, die anderen laufen weiter.
import {app, h, esc, t} from '../core.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="6" width="14" height="12" rx="2"/><path d="M16 10l6-3v10l-6-3"/></svg>';
export const offline = new Set();            // Kameras, deren letzter Versuch fehlschlug (für den Umschalter)
export const WARTE_S = [1, 2, 4, 8, 16, 30];

// Moonraker-Namen wie „K1 Uebersicht“: Kürzel und Klartext getrennt, Umlaute richtig (Tom 20.12.: Beschriftung kleiner, schöner)
const UML = [['Ue', 'Ü'], ['Ae', 'Ä'], ['Oe', 'Ö'], ['ue', 'ü'], ['ae', 'ä'], ['oe', 'ö']];
export function kamName(name) {
  const m = /^(K\d+)\s*(.*)$/.exec(name || '');
  let text = m ? m[2] : (name || '');
  for (const [a, b] of UML) text = text.split(a).join(b);
  return {id: m ? m[1] : (name || ''), text};
}

export function kameraBild(box, klein) {
  let img = null, aus = false, versuch = 0, wieder = null;
  const root = h(`<div><div class="kam"><img alt=""><span class="tag"></span><span class="leer">${t('kamera.laedt')}</span><button class="voll">${t('knopf.vollbild')}</button></div>
    <div class="kamwahl"></div></div>`);
  box.replaceChildren(root);
  img = root.querySelector('img');
  const leer = root.querySelector('.leer'), kam = root.querySelector('.kam');
  function laeuft() {
    if (leer.hidden && !kam.classList.contains('offline')) return;
    leer.hidden = true; versuch = 0; kam.classList.remove('offline');
    root.querySelector('.tag').textContent = kamName(app.cam).text || kamName(app.cam).id;
    if (offline.delete(app.cam)) knoepfe();
  }
  img.onload = laeuft;
  // MJPEG: Chrome meldet "load" bei einem Dauerstrom nicht immer, deshalb auf das erste Bild schauen
  const wache = setInterval(() => { if (!root.isConnected) return clearInterval(wache); if (img.naturalWidth > 0 && !aus && img.src.startsWith('http')) laeuft(); }, 400);
  img.onerror = () => {
    if (aus || !root.isConnected || !img.src.startsWith('http')) return;
    const s = WARTE_S[Math.min(versuch++, WARTE_S.length - 1)];
    leer.hidden = false; kam.classList.add('offline');
    root.querySelector('.tag').textContent = `${kamName(app.cam).text || kamName(app.cam).id} · ${t('kamera.offline_kurz')}`;
    leer.textContent = t('kamera.offline', {k: app.cam, s});
    if (!offline.has(app.cam)) { offline.add(app.cam); knoepfe(); }
    clearTimeout(wieder);
    wieder = setTimeout(() => { if (!aus && root.isConnected) quelle(true); }, s * 1000);
  };
  function quelle(nochmal) {
    clearTimeout(wieder);
    const c = app.cams.find(x => x.name === app.cam);
    if (!c) { img.removeAttribute('src'); leer.hidden = false; leer.textContent = app.cams.length ? t('kamera.laedt') : t('kamera.keine'); return; }
    if (!nochmal) versuch = 0;
    root.querySelector('.tag').textContent = kamName(c.name).text || kamName(c.name).id;
    if (!kam.classList.contains('offline')) { leer.hidden = false; leer.textContent = t('kamera.laedt'); }
    if (!aus) img.src = app.mr.abs(c.stream_url) + (c.stream_url.includes('?') ? '&' : '?') + 'dtc=' + Date.now();
    img.style.transform = `${c.flip_horizontal ? 'scaleX(-1)' : ''} ${c.flip_vertical ? 'scaleY(-1)' : ''} rotate(${c.rotation || 0}deg)`;
  }
  function knoepfe() {
    const w = root.querySelector('.kamwahl');
    w.replaceChildren(...app.cams.map(c => {
      const b = h(`<button class="${c.name === app.cam ? 'an' : ''} ${offline.has(c.name) ? 'aus' : ''}" title="${esc(kamName(c.name).text)}${offline.has(c.name) ? ' · ' + esc(t('kamera.offline_kurz')) : ''}"><b>${esc(kamName(c.name).id)}</b><small>${esc(kamName(c.name).text)}</small></button>`);
      b.onclick = () => { app.cam = c.name; localStorage.setItem('dtc_control_kamera', c.name); kam.classList.remove('offline'); knoepfe(); quelle(); };
      return b;
    }));
  }
  root.querySelector('.voll').onclick = () => {
    const v = h(`<div class="vollbild"><img alt=""><button>✕</button></div>`);
    v.querySelector('img').src = img.src; v.querySelector('button').onclick = () => v.remove();
    document.body.append(v);
    if (v.requestFullscreen) v.requestFullscreen().catch(() => null);
  };
  const neu = () => { knoepfe(); quelle(); };
  window.addEventListener('dtc-kameras', neu);
  neu();
  return {
    stopp() { aus = true; clearTimeout(wieder); img.removeAttribute('src'); img.src = 'data:,'; },       // MJPEG-Verbindung wirklich schließen
    weiter() { aus = false; quelle(); },
    ende() { window.removeEventListener('dtc-kameras', neu); this.stopp(); },
  };
}

let bild = null;
export default {
  id: 'kamera', icon: ICON,
  zeigen(main) {
    const box = h('<section class="karte"></section>'); main.append(box);
    bild = kameraBild(box, false);
  },
  verlassen() { bild && bild.ende(); bild = null; },
  sichtbar(v) { bild && (v ? bild.weiter() : bild.stopp()); },
};
