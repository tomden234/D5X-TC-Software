// Kamera: IMMER Livestream (MJPEG von crowsnest/Moonraker), Umschalter K1–K4, Vollbild.
// Der Stream läuft nur, solange die Seite sichtbar ist (Last am Drucker gering halten).
// Aufgabe 1 (JETZT2): bricht ein Stream ab, zeigt die App „Kamera offline“ und verbindet selbst neu
// (nach 1, 2, 4, 8, 16, dann alle 30 s); eine ausgefallene Kamera wird im Umschalter markiert, die anderen laufen weiter.
import {app, h, esc, t, lage, befehl, halten, lichtAn, zurueckFuer, einmalTippen, pauseGesperrt, symbol} from '../core.js';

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

// reihe: eigener Platz für die Umschalter; poster: letztes Standbild, bis der Stream läuft
export function kameraBild(box, reihe = null, poster = null, {fest, vollBox, lichtBox, beiKamera} = {}) {
  let aus = document.hidden, versuch = 0, wieder = null, stand = 0;
  const root = h(`<div class="kam"><img alt=""><span class="tag"></span><span class="leer">${t('kamera.laedt')}</span></div>`);
  box.replaceChildren(root);
  const img = root.querySelector('img'), leer = root.querySelector('.leer'), tag = root.querySelector('.tag'), kam = root;
  const wahl = h('<div class="kamwahl"></div>');
  const kamera = () => fest ? fest(app.cams) : app.cams.find(c => c.name === app.cam);
  const voll = h(`<button class="voll b2-knopf" aria-label="${t('knopf.vollbild')}" title="${t('knopf.vollbild')}">${symbol('voll')}${fest && vollBox ? t('knopf.vollbild') : ''}</button>`);
  (vollBox || kam).append(voll);
  if (poster) kam.style.backgroundImage = `url(${poster})`;
  if (reihe && !fest) reihe.replaceChildren(wahl);
  const lichtKn = h(`<button class="licht b2-knopf" aria-label="${t('knopf.licht')}" title="${t('knopf.licht')}">${symbol('licht')}</button>`);
  if (lichtBox) lichtBox.append(lichtKn);
  lichtKn.onclick = () => befehl(() => app.mr.gcode('LICHT_UMSCHALTEN'));
  function laeuft() {
    if (leer.hidden && !kam.classList.contains('offline')) return;
    leer.hidden = true; versuch = 0; kam.classList.remove('offline');
    tag.textContent = kamera()?.name || '';
    if (offline.delete(kamera()?.name)) knoepfe();
  }
  img.onload = laeuft;
  // MJPEG: Chrome meldet "load" bei einem Dauerstrom nicht immer, deshalb auf das erste Bild schauen
  const wache = setInterval(() => { if (!root.isConnected) return clearInterval(wache); if (img.naturalWidth > 0 && !aus && img.src.startsWith('http')) laeuft(); }, 400);
  img.onerror = () => {
    const c = kamera();
    if (aus || !c || !root.isConnected || !img.src.startsWith('http')) return;
    const s = WARTE_S[Math.min(versuch++, WARTE_S.length - 1)];
    leer.hidden = false; kam.classList.add('offline');
    tag.textContent = `${c.name} · ${t('kamera.offline_kurz')}`;
    leer.textContent = t('kamera.offline', {k: c.name, s});
    if (!offline.has(c.name)) { offline.add(c.name); knoepfe(); }
    clearTimeout(wieder);
    wieder = setTimeout(() => { if (!aus && root.isConnected) quelle(true); }, s * 1000);
  };
  function quelle(nochmal) {
    clearTimeout(wieder);
    const nr = ++stand, c = kamera();
    beiKamera?.(c);
    tag.textContent = c?.name || '';
    tag.hidden = !c || !!vollBox;
    voll.disabled = !c?.stream_url;
    if (!c?.stream_url) { img.removeAttribute('src'); leer.hidden = false; leer.textContent = t('kamera.keine'); return; }
    if (aus) return;
    if (!nochmal) versuch = 0;
    if (!kam.classList.contains('offline')) { leer.hidden = false; leer.textContent = t('kamera.laedt'); }
    // Der Dauerstrom erst nach dem Laden der Seite, sonst wird sie nie „fertig geladen“
    const setzen = () => { if (!aus && stand === nr && root.isConnected) img.src = app.mr.abs(c.stream_url) + (c.stream_url.includes('?') ? '&' : '?') + 'dtc=' + Date.now(); };
    if (document.readyState === 'complete') setzen(); else window.addEventListener('load', () => setTimeout(setzen), {once: true});
    img.style.transform = `${c.flip_horizontal ? 'scaleX(-1)' : ''} ${c.flip_vertical ? 'scaleY(-1)' : ''} rotate(${c.rotation || 0}deg)`;
  }
  function knoepfe() {
    if (!reihe || fest) return;
    wahl.replaceChildren(...app.cams.map(c => {
      const {id, text} = kamName(c.name);
      const b = h(`<button data-k="${esc(id)}" class="${c.name === app.cam ? 'an' : ''} ${offline.has(c.name) ? 'aus' : ''}" aria-pressed="${c.name === app.cam}" title="${esc(c.name)}${offline.has(c.name) ? ' · ' + esc(t('kamera.offline_kurz')) : ''}"><b>${esc(id)}</b><small>${esc(text)}</small></button>`);
      b.onclick = () => { app.cam = c.name; localStorage.setItem('dtc_control_kamera', c.name); kam.classList.remove('offline'); knoepfe(); quelle(); };
      return b;
    }), ...(lichtBox ? [] : [lichtKn]));
  }
  function lichtStatus(st) {
    const an = lichtAn(st);
    lichtKn.classList.toggle('an', an); lichtKn.setAttribute('aria-pressed', an);
    lichtKn.disabled = !!app.alt;
  }
  lichtStatus(app.status);
  voll.onclick = () => { if (img.src.startsWith('http')) vollbild(img.src, img.style.transform); };
  kam.onclick = e => { if (!e.target.closest('button')) voll.onclick(); };
  const neu = () => { knoepfe(); quelle(); };
  window.addEventListener('dtc-kameras', neu);
  neu();
  return {
    lichtStatus,
    stopp() { aus = true; ++stand; clearTimeout(wieder); img.src = 'data:,'; },
    weiter(neueQuelle = false) { if ((aus || neueQuelle) && !document.hidden) { aus = false; quelle(); } },
    ende() { window.removeEventListener('dtc-kameras', neu); clearInterval(wache); this.stopp(); },
  };
}

// Vollbild (Tom 21.12., Vorschlag 02 B): dreht beim Querhalten mit (Android: quer gesperrt, solange es offen ist),
// Bedienung ausgeblendet bis Tippen, nach 3 s wieder weg. Unten Fortschritt, Pause und Stopp (1 s halten).
export function vollbild(src, transform = '') {
  const v = h(`<div class="vollbild"><img alt=""><button class="zu">✕</button>
    <div class="vb-leiste" hidden><span class="vb-pz"></span><button class="k-or vb-pause"></button><button class="k-rot vb-stopp">${t('knopf.stopp_halten')}</button></div></div>`);
  v.querySelector('img').src = src;
  v.querySelector('img').style.transform = transform;
  let weg = null;
  const zeigen = () => { const l = v.querySelector('.vb-leiste'); l.hidden = false; clearTimeout(weg); weg = setTimeout(() => { l.hidden = true; }, 3000); };
  const neu = () => { const l = lage(), laeuft = l.drucken || l.pause;
    v.querySelector('.vb-pz').textContent = laeuft ? Math.floor(l.p * 100) + ' %' : t('status.kein_druck');
    const p = v.querySelector('.vb-pause'); p.textContent = l.pause ? t('knopf.weiter') : t('knopf.pause'); p.disabled = !laeuft || !!app.alt || pauseGesperrt();
    v.querySelector('.vb-stopp').disabled = !laeuft || !!(app.alt && !app.alt.live); };
  const tk = setInterval(neu, 250); neu();             // „Fortsetzen" soll da sein, solange der Knopf noch gesperrt ist
  v.onclick = e => { if (e.target === v || e.target.tagName === 'IMG') zeigen(); };      // irgendwo ins Bild tippen
  einmalTippen(v.querySelector('.vb-pause'), () => v.isConnected && neu());
  v.querySelector('.vb-pause').onclick = () => { zeigen(); const l = lage(); befehl(() => (l.pause ? app.mr.resume() : app.mr.pause())); };
  halten(v.querySelector('.vb-stopp'), () => befehl(() => app.mr.cancel()));
  const zu = () => { clearInterval(tk); clearTimeout(weg); try { screen.orientation.unlock(); } catch (e) { /* */ } if (document.fullscreenElement) document.exitFullscreen().catch(() => null); v.remove(); };
  const fertig = zurueckFuer(zu);
  v.querySelector('.zu').onclick = () => { zu(); fertig(); };
  document.body.append(v);
  if (v.requestFullscreen) v.requestFullscreen().then(() => screen.orientation && screen.orientation.lock && screen.orientation.lock('landscape')).catch(() => null);
}

// Kamera-Seite (Tom 21.12., Vorschlag 03 C): Raster aller Kameras als Standbilder (je 3 s neu, schont den Drucker),
// Tippen öffnet sofort das Vollbild mit Livebild (B4, Tom 22.12.).
let bild = null, raster = null, rasterT = null, rasterNeu = null;   // bild: frühere Einzelansicht, B4 öffnet direkt das Vollbild
function rasterZeigen(box) {
  raster = h(`<div class="kamraster"></div>`);
  box.replaceChildren(h(`<h2>${t('kamera.alle')}</h2>`), raster);
  const neu = () => {
    if (!raster || !raster.isConnected) return;
    if (raster.children.length !== app.cams.length) raster.replaceChildren(...app.cams.map(c => {
      const b = h(`<button class="kam"><img alt=""><span class="tag">${esc(kamName(c.name).id)} ${esc(kamName(c.name).text)}</span></button>`);
      b.onclick = () => {                                              // B4 (Tom 22.12.): Tippen öffnet sofort Vollbild mit Livebild
        app.cam = c.name; localStorage.setItem('dtc_control_kamera', c.name);
        const im = b.querySelector('img');
        vollbild(c.stream_url ? app.mr.abs(c.stream_url) + (c.stream_url.includes('?') ? '&' : '?') + 'dtc=' + Date.now() : im.src, im.style.transform);
      };
      return b;
    }));
    app.cams.forEach((c, i) => { const im = raster.children[i].querySelector('img');
      if (im.dataset.laedt) return;                                   // nie mehrere Abfragen je Kamera gleichzeitig
      im.dataset.laedt = '1'; im.onload = im.onerror = () => { delete im.dataset.laedt; };
      if (c.snapshot_url) im.src = app.mr.abs(c.snapshot_url) + (c.snapshot_url.includes('?') ? '&' : '?') + 'dtc=' + Date.now();
      im.style.transform = `${c.flip_horizontal ? 'scaleX(-1)' : ''} ${c.flip_vertical ? 'scaleY(-1)' : ''} rotate(${c.rotation || 0}deg)`; });
    if (!app.cams.length) raster.replaceChildren(h(`<p>${t('kamera.keine')}</p>`));
  };
  neu(); clearInterval(rasterT); rasterT = setInterval(neu, 3000);
  window.removeEventListener('dtc-kameras', rasterNeu); window.addEventListener('dtc-kameras', rasterNeu = neu);
}

export default {
  id: 'kamera', icon: ICON,
  zeigen(main) {
    const box = h('<section class="karte"></section>'); main.append(box);
    rasterZeigen(box);
  },
  verlassen() { bild && bild.ende(); bild = null; clearInterval(rasterT); raster = null; window.removeEventListener('dtc-kameras', rasterNeu); },
  sichtbar(v) { if (bild) v ? bild.weiter() : bild.stopp(); else if (raster) { clearInterval(rasterT); if (v) rasterZeigen(raster.parentElement); } },
};
