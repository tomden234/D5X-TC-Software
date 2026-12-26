// Kamera: K1 live, weitere Kameras als Standbilder, alle mit Vollbild.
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
const hatId = (c, id) => kamName(c.name).id === id;
export const dockKamera = cams => cams.find(c => hatId(c, 'K4')) || cams.find(c => /dock/i.test(c.name));
const uebersichtLive = cams => cams.find(c => hatId(c, 'K1') && c.stream_url);
const bildUrl = pfad => app.mr.abs(pfad) + (pfad.includes('?') ? '&' : '?') + 'dtc=' + Date.now();
const ausrichtung = c => `${c.flip_horizontal ? 'scaleX(-1)' : ''} ${c.flip_vertical ? 'scaleY(-1)' : ''} rotate(${c.rotation || 0}deg)`;
const beschriftung = c => {
  const {id, text} = kamName(c.name);
  return text && text !== id ? `${id} · ${text}` : id;
};
function kameraMerken(c) {
  app.cam = c.name;
  localStorage.setItem('dtc_control_kamera', c.name);
}

// reihe: eigener Platz für die Umschalter; poster: letztes Standbild, bis der Stream läuft
export function kameraBild(box, reihe = null, poster = null, {fest, vollBox, lichtBox, beiKamera, beiVollbild, liveMarke, vollText = true} = {}) {
  let aus = document.hidden, versuch = 0, wieder = null, stand = 0;
  const root = h(`<div class="kam"><img alt=""><span class="tag"></span><span class="leer">${t('kamera.laedt')}</span></div>`);
  box.replaceChildren(root);
  const img = root.querySelector('img'), leer = root.querySelector('.leer'), tag = root.querySelector('.tag'), kam = root;
  const wahl = h('<div class="kamwahl"></div>');
  const kamera = () => fest ? fest(app.cams) : app.cams.find(c => c.name === app.cam);
  const voll = h(`<button class="voll b2-knopf" aria-label="${t('knopf.vollbild')}" title="${t('knopf.vollbild')}">${symbol('voll')}${fest && vollBox && vollText ? t('knopf.vollbild') : ''}</button>`);
  (vollBox || kam).append(voll);
  if (poster) kam.style.backgroundImage = `url(${poster})`;
  if (reihe && !fest) reihe.replaceChildren(wahl);
  const lichtKn = h(`<button class="licht b2-knopf" aria-label="${t('knopf.licht')}" title="${t('knopf.licht')}">${symbol('licht')}</button>`);
  if (lichtBox) lichtBox.append(lichtKn);
  lichtKn.onclick = () => befehl(() => app.mr.gcode('LICHT_UMSCHALTEN'));
  function laeuft() {
    if (leer.hidden && !kam.classList.contains('offline')) return;
    leer.hidden = true; versuch = 0; kam.classList.remove('offline');
    const c = kamera();
    tag.textContent = c && liveMarke ? t('kamera.live_marke', {k: kamName(c.name).id}) : c?.name || '';
    if (offline.delete(c?.name)) knoepfe();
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
    tag.hidden = !c || (!!vollBox && !liveMarke);
    voll.disabled = !c?.stream_url;
    if (!c?.stream_url) { img.removeAttribute('src'); leer.hidden = false; leer.textContent = t('kamera.keine'); return; }
    if (aus) return;
    if (!nochmal) versuch = 0;
    if (!kam.classList.contains('offline')) { leer.hidden = false; leer.textContent = t('kamera.laedt'); }
    // Der Dauerstrom erst nach dem Laden der Seite, sonst wird sie nie „fertig geladen“
    const setzen = () => { if (!aus && stand === nr && root.isConnected) img.src = bildUrl(c.stream_url); };
    if (document.readyState === 'complete') setzen(); else window.addEventListener('load', () => setTimeout(setzen), {once: true});
    img.style.transform = ausrichtung(c);
  }
  function knoepfe() {
    if (!reihe || fest) return;
    wahl.replaceChildren(...app.cams.map(c => {
      const {id, text} = kamName(c.name);
      const b = h(`<button data-k="${esc(id)}" class="${c.name === app.cam ? 'an' : ''} ${offline.has(c.name) ? 'aus' : ''}" aria-pressed="${c.name === app.cam}" title="${esc(c.name)}${offline.has(c.name) ? ' · ' + esc(t('kamera.offline_kurz')) : ''}"><b>${esc(id)}</b><small>${esc(text)}</small></button>`);
      b.onclick = () => { kameraMerken(c); kam.classList.remove('offline'); knoepfe(); quelle(); };
      return b;
    }), ...(lichtBox ? [] : [lichtKn]));
  }
  function lichtStatus(st) {
    const an = lichtAn(st);
    lichtKn.classList.toggle('an', an); lichtKn.setAttribute('aria-pressed', an);
    lichtKn.disabled = !!app.alt;
  }
  lichtStatus(app.status);
  voll.onclick = () => {
    const c = kamera();
    if (!c || !img.src.startsWith('http')) return;
    beiVollbild?.(c);
    vollbild(img.src, img.style.transform);
  };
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

let seite = null, bild = null, rasterT = null, standbilder = [];

function kameraOeffnen(c, im) {
  if (!c?.stream_url && !c?.snapshot_url) return;
  kameraMerken(c);
  vollbild(c.stream_url ? bildUrl(c.stream_url) : im?.naturalWidth ? im.src : bildUrl(c.snapshot_url), ausrichtung(c));
}

function standbildKarte(c, gross) {
  const name = beschriftung(c);
  const inhalt = '<img alt="" hidden><span class="leer"></span>', label = esc(t('kamera.vollbild', {k: name}));
  const karte = h(gross ? `<article class="karte kamera-vorschau kamera-breit">
    <button class="kam" aria-label="${label}">${inhalt}</button>
    <div class="dockleiste"><div><b>${esc(name)}</b>${c.snapshot_url ? `<small>${t('kamera.standbild')}</small>` : ''}</div>
      <button class="b2-knopf">${t('knopf.vollbild')}</button></div></article>`
    : `<button class="karte kamera-vorschau kamera-klein" aria-label="${label}">
      <span class="kam">${inhalt}</span><span class="dockleiste"><b>${esc(name)}</b></span></button>`);
  const im = karte.querySelector('img'), leer = karte.querySelector('.leer');
  leer.textContent = t(c.snapshot_url ? 'kamera.laedt' : 'kamera.ohne_standbild');
  im.style.transform = ausrichtung(c);
  (gross ? [...karte.querySelectorAll('button')] : [karte]).forEach(b => {
    b.disabled = !c.stream_url && !c.snapshot_url;
    b.onclick = () => kameraOeffnen(c, im);
  });
  let laedt = false;
  im.onload = () => { laedt = false; im.hidden = false; leer.hidden = true; };
  im.onerror = () => { laedt = false; im.hidden = true; leer.hidden = false; leer.textContent = t('kamera.fehler', {k: kamName(c.name).id}); };
  standbilder.push(() => {
    if (laedt || !c.snapshot_url) return;
    laedt = true;
    im.src = bildUrl(c.snapshot_url);
  });
  return karte;
}

function standbilderAktualisieren() {
  if (!document.hidden) standbilder.forEach(laden => laden());
}

function kameraraster() {
  const live = uebersichtLive(app.cams);
  const k1Stand = live ? null : app.cams.find(c => hatId(c, 'K1'));
  const dock = dockKamera(app.cams.filter(c => c !== live && c !== k1Stand));
  const raster = seite.querySelector('.kamraster'), hero = seite.querySelector('.kamera-live');
  hero.hidden = !live && app.cams.length > 0;
  seite.querySelector('.kamera-gruppe').hidden = !app.cams.some(c => c !== live);
  seite.querySelector('.kamera-gruppe h2').textContent = t(live ? 'kamera.weitere' : 'kamera.alle');
  const statusVoll = seite.querySelector('.kamera-status button');
  const voll = live || app.cams.find(c => c.stream_url) || app.cams.find(c => c.snapshot_url);
  statusVoll.disabled = !voll;
  statusVoll.onclick = () => kameraOeffnen(voll);
  standbilder = [];
  const weitere = app.cams.filter(c => c !== live && c !== k1Stand && c !== dock);
  raster.replaceChildren(...[k1Stand, dock, ...weitere].filter(Boolean).map(c => standbildKarte(c, c === dock || c === k1Stand)));
  standbilderAktualisieren();
}

export default {
  id: 'kamera', icon: ICON,
  zeigen(main) {
    seite = h(`<div class="gestaltete-seite kameraseite">
      <section class="karte b2-camkarte kamera-live"><div class="kamera-livemode"></div>
        <div class="dockleiste"><div><b></b><small>${t('kamera.live_hinweis')}</small></div><div class="b2-werkzeugknopfe"></div></div></section>
      <section class="kamera-gruppe"><header class="b2-kartenkopf seitenkopf"><h2>${t('kamera.weitere')}</h2></header><div class="kamraster"></div></section>
      <section class="karte kamera-status"><div class="info"><b></b><small></small></div>
        <button class="b2-knopf k-pe">${t('knopf.vollbild')}</button></section></div>`);
    main.append(seite);
    const leiste = seite.querySelector('.dockleiste'), knoepfe = leiste.querySelector('.b2-werkzeugknopfe');
    bild = kameraBild(seite.querySelector('.kamera-livemode'), null, null, {
      fest: uebersichtLive, vollBox: knoepfe, lichtBox: knoepfe, vollText: false, liveMarke: true, beiVollbild: kameraMerken,
      beiKamera: c => {
        leiste.querySelector('b').textContent = c ? beschriftung(c) : t('kamera.keine');
        leiste.querySelector('small').hidden = !c;
      },
    });
    kameraraster();
    window.addEventListener('dtc-kameras', kameraraster);
    this.sichtbar(!document.hidden);
  },
  verlassen() {
    bild?.ende();
    clearInterval(rasterT);
    window.removeEventListener('dtc-kameras', kameraraster);
    standbilder = [];
    bild = seite = null;
  },
  sichtbar(v) {
    clearInterval(rasterT);
    if (!v) { bild?.stopp(); return; }
    bild?.weiter();
    standbilderAktualisieren();
    rasterT = setInterval(standbilderAktualisieren, 3000);
  },
  status(st) {
    if (!seite) return;
    bild.lichtStatus(st);
    const l = lage(st), aktiv = l.drucken || l.pause;
    const status = seite.querySelector('.kamera-status');
    status.querySelector('b').textContent = app.alt || !app.mr.online ? t('zustand.offline')
      : aktiv ? t('kamera.druckstatus', {status: t(l.pause ? 'zustand.paused' : 'zustand.printing'), p: Math.floor(l.p * 100)})
      : ['error', 'shutdown', 'startup', 'disconnected'].includes(l.zustand) ? t('zustand.' + l.zustand) : t('status.kein_druck');
    const detail = status.querySelector('small');
    detail.textContent = aktiv ? [l.datei, l.schicht != null && l.schichten > 0
      ? t('status.schicht', {a: l.schicht, b: l.schichten}) : ''].filter(Boolean).join(' · ') : '';
    detail.title = detail.textContent;
  },
};
