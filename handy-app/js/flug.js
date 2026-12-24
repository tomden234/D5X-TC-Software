// Flugschreiber (Idee 5, Tom 23.12.): Kurzbericht (Bild a5C) und Film mit Werten und Kurve (Bild a5B).
// Die Daten kommen von der Moonraker-Komponente d5x_flug; Bild, Werte und Kurve haben dieselbe Zeit t (s bis zum Halt).
import {app, h, esc, t, befehl, zurueckFuer, zahl, uhr, dateiName, toast} from './core.js';

const WEG = 'dtc_control_flug_weg';
const pfad = (id, datei) => `/server/files/d5x_flug/${id}/${datei}`;
const holen = async p => {
  const r = await fetch(app.mr.url(p), {headers: app.mr.headers()});
  if (!r.ok) throw new Error(r.status);
  return r;
};

export async function liste() {
  try { return (await app.mr.get('/server/d5x/flug')).fluege || []; } catch (e) { return []; }
}
// Eine Pause ohne Befund ist kein Bericht wert
export const meldenswert = f => !!f && (['error', 'shutdown', 'cancelled'].includes(f.art) || !!f.anstoss);
export const sekunden = s => `${s < 0 ? '−' : ''}${zahl(Math.abs(Math.round(s * 10) / 10))} s`;
export function unterzeile(f) {
  const teile = [];
  if (f.art === 'stoss') {
    if (f.kraft_g != null) teile.push(t('flug.w_kraft', {n: f.kraft_g}));
  } else if (f.anstoss) teile.push(t('flug.vorher', {s: Math.round(-f.anstoss.t)}));
  if (f.schicht != null) teile.push(t('flug.schicht', {n: f.schicht}));
  return teile.join(', ') || uhr(new Date(f.zeit));
}
export const titel = f => (f.art === 'stoss' ? t('melde.stoss') : f.grund);
// Letzter Eintrag bis t, sonst der erste
export function beiZeit(reihe, zeit, von = e => e.t) {
  let treffer = reihe[0];
  for (const e of reihe) { if (von(e) > zeit) break; treffer = e; }
  return treffer;
}

const daten = new Map();
async function laden(id) {
  if (!daten.has(id)) daten.set(id, await (await holen(pfad(id, 'daten.json'))).json());
  return daten.get(id);
}
const bilder = new Map();
function bildUrl(id, datei) {
  const k = id + '/' + datei;
  if (!bilder.has(k)) bilder.set(k, holen(pfad(id, datei)).then(r => r.blob()).then(b => URL.createObjectURL(b))
    .catch(() => { bilder.delete(k); return ''; }));
  return bilder.get(k);
}

export async function karte(box) {
  const f = (await liste())[0];
  if (!box.isConnected) return;
  const zeigen = meldenswert(f) && localStorage.getItem(WEG) !== f.id;
  box.hidden = !zeigen;
  if (!zeigen) { box.dataset.id = ''; return; }
  if (box.dataset.id === f.id) return;
  box.dataset.id = f.id;
  box.innerHTML = `<div class="fl-bild"><img alt=""></div><button class="ff-zu" aria-label="${t('fenster.zu')}">✕</button>
    <b>${esc(titel(f))}</b><span>${esc(unterzeile(f))}${f.art === 'stoss' ? '. ' + esc(t('flug.laeuft_weiter')) : ''}</span>
    <button class="knopf k-pe">${t(f.art === 'stoss' ? 'flug.stoss_ansehen' : 'flug.ansehen')}</button>
    ${f.art === 'stoss' && (app.status.d5x_anstoss || {}).warnen ? `<button class="knopf k-grau fl-aus">${t('flug.nicht_warnen')}</button>` : ''}`;
  box.querySelector('.ff-zu').onclick = () => { localStorage.setItem(WEG, f.id); box.hidden = true; };
  box.querySelector('.knopf').onclick = () => film(f.id);
  const aus = box.querySelector('.fl-aus');
  if (aus) aus.onclick = async () => { if (await befehl(() => app.mr.gcode('DX_ANSTOSS WARNEN=0')) !== null) { aus.remove(); toast(t('flug.warnen_aus')); } };
  try {
    const d = await laden(f.id), reihe = d.bilder[Object.keys(d.bilder).sort()[0]];
    if (reihe) box.querySelector('img').src = await bildUrl(f.id, beiZeit(reihe, d.anstoss ? d.anstoss.t : 0, e => e[0])[1]);
    else box.querySelector('.fl-bild').remove();
  } catch (e) { box.querySelector('.fl-bild').remove(); }
}

function linie(proben, feld, von) {
  const werte = proben.filter(p => p[feld] != null);
  if (werte.length < 2) return '';
  const min = Math.min(...werte.map(p => p[feld])), spanne = Math.max(...werte.map(p => p[feld])) - min || 1;
  const punkte = werte.map(p => `${((p.t - von) / -von * 100).toFixed(2)},${(36 - (p[feld] - min) / spanne * 32).toFixed(2)}`).join(' ');
  return `<svg viewBox="0 0 100 40" preserveAspectRatio="none"><polyline points="${punkte}"/><line class="fl-jetzt" y1="0" y2="40"/></svg>`;
}

export async function film(id) {
  let d;
  try { d = await laden(id); } catch (e) { return toast(t('flug.fehlt')); }
  const von = Math.min(Math.floor(d.von * 10) / 10, -0.1), kameras = Object.keys(d.bilder).sort();
  const feld = d.proben.some(p => p.kraft != null) ? 'kraft' : 'duese';
  const el = h(`<div class="fl" role="dialog" aria-modal="true" aria-label="${t('flug.titel')}">
    <header><div><b>${esc(d.grund)}</b><small>${esc(dateiName(d.datei))}</small></div><button class="ff-zu" aria-label="${t('fenster.zu')}">✕</button></header>
    <div class="fl-buehne"><img alt="">${kameras.length ? '' : `<p>${t('flug.ohne_bild')}</p>`}
      <div class="fl-werte"></div>
      <figure class="fl-kurve">${linie(d.proben, feld, von)}<figcaption>${t('flug.' + feld)}</figcaption></figure></div>
    <div class="fl-kameras">${kameras.map(k => `<button data-k="${k}">${k}</button>`).join('')}</div>
    <div class="fl-zeit"><button class="fl-spiel" aria-label="${t('flug.spielen')}">▶</button>
      <input type="range" min="${von}" max="0" step="0.1" aria-label="${t('flug.zeit')}"><output></output></div>
    <div class="zeile">${d.anstoss ? `<button class="knopf k-or fl-anstoss">${t(d.art === 'stoss' ? 'flug.zum_stoss' : 'flug.anstoss')}</button>` : ''}
      <button class="knopf k-grau fl-daten">${t('flug.daten')}</button></div></div>`);
  document.body.append(el);
  let kamera = kameras[0], zeit = d.anstoss ? d.anstoss.t : von, takt = 0;
  const q = s => el.querySelector(s);
  const anhalten = () => { clearInterval(takt); takt = 0; q('.fl-spiel').textContent = '▶'; };
  const malen = async () => {
    q('input').value = zeit;
    q('output').textContent = sekunden(zeit);
    const p = beiZeit(d.proben, zeit) || {};
    q('.fl-werte').innerHTML = [p.duese != null && t('flug.w_duese', {n: Math.round(p.duese)}), p.schicht != null && t('flug.schicht', {n: p.schicht}),
      p.werkzeug != null && t('flug.werkzeug', {n: p.werkzeug}), p.kraft != null && t('flug.w_kraft', {n: Math.round(p.kraft)})]
      .filter(Boolean).map(x => `<span>${esc(x)}</span>`).join('');
    const x = ((zeit - von) / -von * 100).toFixed(2), m = q('.fl-jetzt');
    if (m) { m.setAttribute('x1', x); m.setAttribute('x2', x); }
    el.querySelectorAll('.fl-kameras button').forEach(b => b.classList.toggle('an', b.dataset.k === kamera));
    if (!kamera) return;
    const bild = beiZeit(d.bilder[kamera], zeit, e => e[0]), soll = bild[1];
    q('img').dataset.soll = soll;
    const url = await bildUrl(id, soll);
    if (url && q('img').dataset.soll === soll) { q('img').src = url; q('img').dataset.t = bild[0]; }
  };
  const zurueck = zurueckFuer(() => { anhalten(); el.remove(); });
  q('.ff-zu').onclick = () => { anhalten(); el.remove(); zurueck(); };
  q('input').oninput = e => { anhalten(); zeit = Number(e.target.value); malen(); };
  q('.fl-spiel').onclick = () => {
    if (takt) return anhalten();
    if (zeit >= -0.05) zeit = von;
    q('.fl-spiel').textContent = '❚❚';
    takt = setInterval(() => { zeit = Math.min(0, zeit + 0.25); malen(); if (zeit >= 0) anhalten(); }, 250);
  };
  el.querySelectorAll('.fl-kameras button').forEach(b => b.onclick = () => { kamera = b.dataset.k; malen(); });
  if (d.anstoss) q('.fl-anstoss').onclick = () => { anhalten(); zeit = d.anstoss.t; malen(); };
  q('.fl-daten').onclick = () => {                      // für den Twin („Flug laden“)
    const a = h(`<a download="flug_${id}.json"></a>`);
    a.href = URL.createObjectURL(new Blob([JSON.stringify(d)], {type: 'application/json'}));
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  malen();
}
