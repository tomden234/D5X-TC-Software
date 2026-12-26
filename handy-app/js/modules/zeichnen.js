// Zeichnen (Tom 21.12., Vorschlag 20 A+B): wie Drucken mit Blatt-Kamera (A) und ein Foto vom Handy direkt zeichnen
// lassen, Verfahren wählbar (B). Verfahren wie im Slicer (Tom 21.12.: automatisch, Strichbild → XDoG, Foto → Wellenlinien).
// Die Umrechnung Bild → Linien → G-Code ist dieselbe Datei wie im Slicer-Reiter „Zeichnen“ (js/png2plot.js, Kopie).
// Ablauf: Bild wählen → Vorschau mit Zeit → Datei auf den Drucker laden → Startdialog mit Kamerabild „Blatt liegt?“.
import {app, h, esc, t, toast, befehl, lage, dauer, symbol, zahl} from '../core.js';
import {drucken, umschalter, umschalterAn} from './dateien.js';

const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 20l4-1 11-11-3-3L5 16z"/></svg>';
// A4 hochkant mit 15 mm Rand: 180 × 267 mm Zeichenfläche
export const BLATT = {b: 180, h: 267};
export const VERFAHREN = {
  wellen: {o: {arten: ['wellen'], auto: true, detail: 500, rand: 0.02, weich: 1, fleck: 0, minlen: 2, tol: 0.3, wabstand: 6, wamp: 0.45, wperiode: 6, wweiss: 0.06}},
  xdog: {o: {arten: ['xdog'], auto: true, hoch: true, detail: 900, rand: 0.02, weich: 1, fleck: 2, minlen: 4, rund: 1, rund2: 1, tol: 0.8, xsig: 1, xeps: 0.05}},
  umriss: {o: {arten: ['kontur'], detail: 400, weich: 1, fleck: 0, minlen: 0, tol: 0.8}},
};

let P = null;
function laden() {
  if (P) return Promise.resolve(P);
  return new Promise((res, rej) => { const s = document.createElement('script'); s.src = 'js/png2plot.js'; s.onload = () => res(P = window.Png2Plot); s.onerror = rej; document.head.append(s); });
}

// Strichbild oder Foto? Anteil der Mitteltöne (nicht fast weiß, nicht fast schwarz). Strichbilder haben kaum Mitteltöne.
export function autoVerfahren(img) {
  let mitte = 0;
  for (let i = 0; i < img.g.length; i++) if (img.g[i] > 0.2 && img.g[i] < 0.8) mitte++;
  return mitte / img.g.length < 0.15 ? 'xdog' : 'wellen';
}

let el = null, st = null;
function grauBild(quelle, detail) {
  const s = Math.max(quelle.naturalWidth, quelle.naturalHeight) / detail, w = Math.max(1, Math.round(quelle.naturalWidth / Math.max(s, 1e-9))), hh = Math.max(1, Math.round(quelle.naturalHeight / Math.max(s, 1e-9)));
  const c = document.createElement('canvas'); c.width = w; c.height = hh;
  const x = c.getContext('2d'); x.imageSmoothingQuality = 'high'; x.drawImage(quelle, 0, 0, w, hh);
  return P.grau(x.getImageData(0, 0, w, hh).data, w, hh);
}
async function rechnen() {
  const v = VERFAHREN[st.verfahren], img = grauBild(st.quelle, v.o.detail);
  const t0 = performance.now();
  const px = P.linienPlus(img, Object.assign({}, v.o));
  const breite = Math.min(BLATT.b, BLATT.h * img.w / img.h);
  st.mm = P.reihenfolge(P.platzieren(px, [img.h, img.w], breite, 0, 0, 0));
  st.schaetzung = P.schaetzen(st.mm); st.rechenzeit = performance.now() - t0;
  st.breite = breite; st.hoehe = breite * img.h / img.w;
  zeigen();
}
function zeigen() {
  const cv = el.querySelector('canvas'), k = cv.width / BLATT.b, x = cv.getContext('2d');
  cv.height = Math.round(cv.width * BLATT.h / BLATT.b);
  x.fillStyle = '#fff'; x.fillRect(0, 0, cv.width, cv.height); x.strokeStyle = '#1D2223'; x.lineWidth = Math.max(1, 0.4 * k);
  x.beginPath();
  for (const l of st.mm) { l.forEach((p, i) => { const X = (p[0] + BLATT.b / 2) * k, Y = (BLATT.h / 2 - p[1]) * k; i ? x.lineTo(X, Y) : x.moveTo(X, Y); }); }
  x.stroke();
  el.querySelectorAll('#verf button').forEach(b => b.classList.toggle('an', b.dataset.v === st.verfahren));
  const werte = [
    ['dauer', t('dateien.dauer', {zeit: dauer(st.schaetzung.minuten * 60)})],
    ['strichweg', t('dateien.filament', {m: zahl((st.schaetzung.zeichenweg_mm / 1000).toFixed(1))})],
    ['linien', st.schaetzung.linienzuege],
    ['groesse', t('zeichnen.mass', {b: Math.round(st.breite), h: Math.round(st.hoehe)})],
  ];
  el.querySelector('#werte').replaceChildren(...werte.map(([key, wert]) =>
    h(`<div><small>${t('zeichnen.' + key)}</small><b>${esc(wert)}</b></div>`)));
  const auto = el.querySelector('.plot-auto');
  auto.hidden = !st.auto;
  auto.textContent = st.auto ? t('zeichnen.auto_' + st.verfahren) : '';
  el.querySelector('#schritt2').hidden = false;
}
async function hochladen() {
  const g = P.gcode(st.mm, {name: st.name + ' (' + t('zeichnen.' + st.verfahren) + ')'});
  const datei = st.name.replace(/[^\w\-äöüÄÖÜß]+/g, '_').slice(0, 40) + '_' + st.verfahren + '.gcode';
  const fd = new FormData();
  fd.append('file', new Blob([g.text], {type: 'text/plain'}), datei); fd.append('root', 'gcodes'); fd.append('path', 'zeichnen');
  const name = 'zeichnen/' + datei;
  const r = await fetch(app.mr.url('/server/files/upload'), {method: 'POST', headers: app.mr.headers(false), body: fd});
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return name;
}

export default {
  id: 'zeichnen', icon: ICON, nav: false,
  async zeigen(main) {
    st = {verfahren: null, auto: true};
    el = h(`<div class="gestaltete-seite zeichenseite">${umschalter('zeichnen')}
      <section class="karte">
        <header class="b2-kartenkopf"><h2>${t('zeichnen.titel')}</h2>
          <button class="b2-knopf foto-waehlen" aria-label="${t('zeichnen.foto')}">${symbol('kamera')}${t('zeichnen.foto_kurz')}</button>
          <input type="file" accept="image/*" hidden></header>
        <div id="schritt2" hidden>
          <div class="wahl" id="verf">${Object.keys(VERFAHREN).map(v => `<button data-v="${v}">${t('zeichnen.' + v)}</button>`).join('')}</div>
          <div class="plot-buehne">
            <figure><canvas width="360" class="blatt" aria-label="${t('zeichnen.vorschau')}"></canvas>
              <figcaption>${t('zeichnen.blatt', BLATT)}</figcaption></figure>
            <div class="plot-daten"><div id="werte" aria-live="polite"></div><small class="plot-auto" hidden></small>
              <small class="plot-stift"></small><small>${t('zeichnen.blatt_pruefen')}</small></div>
          </div>
          <button class="b2-knopf k-pe" id="los">${t('zeichnen.los')}</button>
        </div></section>
      <section class="karte zeichnungenliste"><header class="b2-kartenkopf"><h2>${t('zeichnen.vom_slicer')}</h2><small class="plot-anzahl"></small></header>
        <ul class="liste" id="plots"></ul></section></div>`);
    main.append(el); umschalterAn(el);
    const inp = el.querySelector('input[type=file]');
    el.querySelector('.foto-waehlen').onclick = () => inp.click();
    inp.onchange = async () => {
      const f = inp.files[0]; if (!f) return;
      await laden();
      const im = new Image(); im.src = URL.createObjectURL(f); await im.decode();
      st.quelle = im; st.name = f.name.replace(/\.[^.]+$/, '') || 'foto'; st.auto = true;
      st.verfahren = autoVerfahren(grauBild(im, 300));
      el.querySelector('#werte').textContent = t('zeichnen.rechnet');
      setTimeout(rechnen, 30);
    };
    el.querySelectorAll('#verf button').forEach(b => b.onclick = () => { st.verfahren = b.dataset.v; st.auto = false; el.querySelector('#werte').textContent = t('zeichnen.rechnet'); setTimeout(rechnen, 30); });
    el.querySelector('#los').onclick = async () => {
      if (lage().drucken || lage().pause) { toast(t('zeichnen.belegt')); return; }
      const name = await befehl(() => hochladen());
      if (name) drucken(name);                  // Startdialog mit Kamerabild: liegt das Blatt?
    };
    // A: fertige Zeichnungen aus dem Slicer (Dateien mit „Plot“ im G-Code-Kopf landen meist unter zeichnen/ oder heißen *plot*)
    const mein = el, r = await befehl(() => app.mr.files());
    if (!el || el !== mein) return;
    const fs = (r || []).filter(f => /(^zeichnen\/|plot|zeichn)/i.test(f.path) && /\.g(code)?$/i.test(f.path)).sort((a, b) => b.modified - a.modified);
    el.querySelector('.plot-anzahl').textContent = fs.length ? t('dateien.anzahl', {n: fs.length}) : '';
    el.querySelector('#plots').replaceChildren(...(fs.length ? fs.map(f => { const z = h(`<li><span class="dateisymbol">${symbol('stift')}</span><div class="info"><b>${esc(f.path)}</b><small>${new Date(f.modified * 1000).toLocaleString()}</small></div><button class="k-pe">${t('knopf.starten')}</button></li>`);
      z.querySelector('button').onclick = () => drucken(f.path); return z; }) : [h(`<li>${t('zeichnen.keine')}</li>`)]));
  },
  status(status) {
    if (!el) return;
    const n = status.d5x_ace?.pen_tool;
    el.querySelector('.plot-stift').textContent = Number.isInteger(n) && n >= 0
      ? t('werkzeuge.stift_dock', {n}) : t('werkzeuge.stift_hand');
  },
  verlassen() { el = null; st = null; },
};
