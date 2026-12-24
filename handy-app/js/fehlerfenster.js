// Fehlerfenster (Tom 22.12., Paket S, 3C): von unten über der abgedunkelten Startseite, oranger Rand oben.
// Titel, Grund, was zu tun ist, Kamerabild, Weiter / Kamera / Stopp. Schließen lässt die Pause, wie sie ist.
import {app, h, esc, t, lage, befehl, halten, standbild, zurueckFuer, kurz, toast} from './core.js';
import {vollbild} from './modules/kamera.js';
import {fortsetzen} from './modules/uebersicht.js';
import * as rettung from './rettung.js';

const ART = {paused: 'paused', error: 'error', shutdown: 'notaus'};
let offen = null, gezeigt = '', holt = false;

// Was der Drucker dazu weiß (Grund, Rat, Bild vom Moment); ohne den Dienst null
async function vomDrucker() {
  try {
    const r = await fetch(app.mr.url('/instant/push/letzte'), {headers: app.mr.headers(), cache: 'no-store'});
    return r.ok ? (await r.json()).meldung : null;
  } catch (e) { return null; }
}

export function pruefen() {
  const l = lage(), klipperPause = (app.status.print_stats || {}).state === 'paused';
  const art = l.zustand === 'paused' && !klipperPause ? null : ART[l.zustand];         // Sofort-Pause (hold) kommt immer von Hand
  if (!art) { if (offen && !offen.laeuft) schliessen(); if (l.zustand !== 'printing' || !offen) gezeigt = ''; return; }
  if (offen && offen.art === art) { if (offen.retten) offen.retten(); return; }      // das Angebot kommt kurz danach
  if (gezeigt === art || holt) return;
  if (art === 'paused' && Date.now() - app.mr.pausiertUm < 60000) { gezeigt = art; return; }        // selbst auf „Pause“ getippt
  holt = true;
  // Der Sendedienst fragt den Drucker jede Sekunde: kurz warten, damit er den Grund schon kennt
  setTimeout(async () => {
    try {
      const m = await vomDrucker();
      if (ART[lage().zustand] === art) { gezeigt = art; zeigen(art, m); }
    } finally { holt = false; }
  }, 1500);
}

// Fund der Kamera, der Druck läuft weiter („nur melden“)
export async function fund(text) {
  if (offen || ART[lage().zustand]) return;
  zeigen('fehlererkennung', await vomDrucker() || {titel: t('melde.fund'), text, tun: ''}, true);
}

function zeigen(art, m, laeuft = false) {
  schliessen();
  const l = lage(), weiter = art === 'paused' || laeuft;
  const titel = (m && m.titel) || t('melde.' + (ART[art] ? art : 'fund'));
  const text = (m && m.text) || [kurz(l.meldung, 160), Math.floor(l.p * 100) + ' %'].filter(Boolean).join(' · ');
  const tun = (m && m.tun) || t(art === 'paused' ? 'fenster.tun_pause' : 'fenster.tun_fehler');
  const el = h(`<div class="ff-grund"><section class="ff" role="alertdialog" aria-modal="true" aria-labelledby="ff-titel">
    <button class="ff-zu" aria-label="${t('fenster.zu')}">✕</button><h2 id="ff-titel">${esc(titel)}</h2><p>${esc(text)}</p><p class="ff-tun">${esc(tun)}</p>
    <img class="ff-bild" alt="" hidden>
    <button class="knopf k-or ff-retten" data-a="retten" hidden>${t('rettung.knopf')}</button>
    <div class="zeile">${weiter ? `<button class="knopf ${laeuft ? 'k-or' : 'k-pe'}" data-a="weiter">${t(laeuft ? 'knopf.pause' : 'fenster.weiter')}</button>` : ''}
      <button class="knopf k-grau" data-a="kamera">${t('nav.kamera')}</button>${weiter ? `<button class="knopf k-rot" data-a="stopp">${t('knopf.stopp_halten')}</button>` : ''}</div></section></div>`);
  document.body.append(el);
  const zurueck = zurueckFuer(() => { offen = null; el.remove(); });
  offen = {art, el, laeuft, zurueck};
  const q = a => el.querySelector(`[data-a=${a}]`), bild = el.querySelector('.ff-bild');
  el.querySelector('.ff-zu').onclick = schliessen;
  el.onclick = e => { if (e.target === el) schliessen(); };
  q('kamera').onclick = () => {
    const c = app.cams.find(x => x.name === app.cam) || app.cams[0];
    if (c) vollbild(app.mr.abs(c.stream_url) + (c.stream_url.includes('?') ? '&' : '?') + 'dtc=' + Date.now());
  };
  if (weiter) {
    q('weiter').onclick = () => { if (app.alt) return toast(t('zustand.offline'));  // keine Verbindung: nichts fortsetzen
      schliessen(); if (laeuft) befehl(() => app.mr.pause()); else fortsetzen(); };
    halten(q('stopp'), () => { schliessen(); befehl(() => app.mr.cancel()); });
  }
  // Rettungs-Knopf: nach einem Fehler sobald der Drucker es anbietet, in der Pause beendet er den Druck zuerst
  offen.retten = () => {
    const b = q('retten'), pause = art === 'paused' && !laeuft && !!app.status.d5x_resume && !app.alt;
    b.hidden = !(pause || rettung.angebot());
    if (art === 'error' && rettung.angebot()) el.querySelector('.ff-tun').textContent = t('rettung.tun_fehler');
    b.onclick = () => { schliessen(); if (rettung.angebot()) rettung.zeigen(); else rettung.ausPause(); };
  };
  offen.retten();
  const setzen = src => { if (src) { bild.onload = () => { bild.hidden = false; }; bild.src = src; } };
  if (m && m.bild) setzen(app.mr.abs(m.bild)); else standbild(app.cam, 720).then(setzen);
}

export function schliessen() {
  if (!offen) return;
  const o = offen; offen = null;
  o.el.remove(); o.zurueck();
}
