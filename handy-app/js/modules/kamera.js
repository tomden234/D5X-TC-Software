// Kamera: IMMER Livestream (MJPEG von crowsnest/Moonraker), Umschalter K1–K4, Vollbild.
// Der Stream läuft nur, solange die Seite sichtbar ist (Last am Drucker gering halten).
import {app, h, esc, t} from '../core.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="6" width="14" height="12" rx="2"/><path d="M16 10l6-3v10l-6-3"/></svg>';

export function kameraBild(box, klein) {
  let img = null, aus = false;
  const root = h(`<div><div class="kam"><img alt=""><span class="tag"></span><span class="leer">${t('kamera.laedt')}</span><button class="voll">${t('knopf.vollbild')}</button></div>
    <div class="kamwahl"></div></div>`);
  box.replaceChildren(root);
  img = root.querySelector('img');
  const leer = root.querySelector('.leer');
  img.onload = () => { leer.hidden = true; };
  // MJPEG: Chrome meldet "load" bei einem Dauerstrom nicht immer, deshalb auf das erste Bild schauen
  const wache = setInterval(() => { if (!root.isConnected) return clearInterval(wache); if (img.naturalWidth > 0 && !aus) leer.hidden = true; }, 400);
  img.onerror = () => { leer.hidden = false; leer.textContent = t('kamera.fehler', {k: app.cam}); };
  function quelle() {
    const c = app.cams.find(x => x.name === app.cam);
    if (!c) { img.removeAttribute('src'); leer.hidden = false; leer.textContent = app.cams.length ? t('kamera.laedt') : t('kamera.keine'); return; }
    root.querySelector('.tag').textContent = `${c.name} · ${t('kamera.live')}`;
    leer.hidden = false; leer.textContent = t('kamera.laedt');
    if (!aus) img.src = app.mr.abs(c.stream_url) + (c.stream_url.includes('?') ? '&' : '?') + 'dtc=' + Date.now();
    img.style.transform = `${c.flip_horizontal ? 'scaleX(-1)' : ''} ${c.flip_vertical ? 'scaleY(-1)' : ''} rotate(${c.rotation || 0}deg)`;
  }
  function knoepfe() {
    const w = root.querySelector('.kamwahl');
    w.replaceChildren(...app.cams.map(c => {
      const b = h(`<button class="${c.name === app.cam ? 'an' : ''}">${esc(c.name)}</button>`);
      b.onclick = () => { app.cam = c.name; localStorage.setItem('dtc_control_kamera', c.name); knoepfe(); quelle(); };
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
    stopp() { aus = true; img.removeAttribute('src'); img.src = 'data:,'; },       // MJPEG-Verbindung wirklich schließen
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
