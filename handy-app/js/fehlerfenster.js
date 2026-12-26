// Fehleransicht für die Druckerseite. Status und Grund werden getrennt erfasst:
// Der Drucker meldet den Halt sofort, Flugschreiber und Sendedienst liefern Details nach.
import {app, t, lage, standbild} from './core.js';
import * as flug from './flug.js';

const ART = {paused: 'paused', error: 'error', shutdown: 'notaus'};
let vorfall = null, vorher = null, drucker = null;
export const aktuell = () => vorfall?.geschlossen ? null : vorfall;
export const geschlossen = () => !!vorfall?.geschlossen;
const neu = () => window.dispatchEvent(new Event('dtc-fehler'));
const zeitVon = m => typeof m?.zeit === 'number' ? m.zeit * 1000 : Date.parse(m?.zeit);

export function schliessen() {
  if (vorfall) { vorfall.geschlossen = true; neu(); }
}
export function wiederOeffnen() {
  if (vorfall) { vorfall.geschlossen = false; neu(); }
}

function flugPasst(v, f) {
  if (!v.datei || f?.datei !== v.datei || !f.id) return false;
  const art = v.art === 'fehlererkennung' ? 'hand' : v.art;
  const zeit = zeitVon(f);
  return f.art === art && Number.isFinite(zeit) && (!v.gesehen || Math.abs(zeit - v.gesehen) < 15000);
}

export function flugGespeichert(f) {
  if (vorfall && flugPasst(vorfall, f)) { vorfall.flug = f; vorfall.wartet = false; neu(); }
}

async function flugSuchen(v) {
  const fluege = await flug.liste();
  // Beim Öffnen in einem bereits bestehenden Fehler fehlt der lokale Übergangszeitpunkt.
  // Dann kommt nur der neueste Flug infrage, nie ein älterer Treffer derselben Datei.
  const treffer = (v.gesehen ? fluege : fluege.slice(0, 1)).find(f => flugPasst(v, f));
  if (vorfall !== v || v.flug) return;
  if (treffer) flugGespeichert(treffer);
}

async function details(v, mr) {
  try {
    const r = await fetch(mr.url('/instant/push/letzte'), {headers: mr.headers(), cache: 'no-store', signal: AbortSignal.timeout(3000)});
    const m = r.ok ? (await r.json()).meldung : null, zeit = zeitVon(m);
    if (vorfall !== v || !m) return;
    const ereignisse = v.art === 'shutdown' ? ['shutdown', 'notaus', 'error']
      : v.art === 'paused' ? ['paused', 'runout', 'fehlererkennung'] : [v.art];
    if (m.ereignis && !ereignisse.includes(m.ereignis)) return;
    if (Number.isFinite(zeit) && Math.abs(zeit - (v.gesehen || zeitVon(v.flug) || Date.now())) >= 15000) return;
    v.meldung = m;
    if (m.bild) v.bild = mr.abs(m.bild);
    neu();
  } catch (e) { /* der Status und der Flugschreiber bleiben verfügbar */ }
}

function oeffnen(art, l, text = '') {
  const mr = app.mr;
  const v = vorfall = {art, datei: l.datei, gesehen: vorher ? Date.now() : null, text, wartet: true};
  neu();
  flugSuchen(v);
  setTimeout(() => {
    if (vorfall !== v) return;
    details(v, mr);
    flugSuchen(v).finally(() => { if (vorfall === v && v.wartet) { v.wartet = false; neu(); } });
  }, 1500);
  standbild(app.cam, 720).then(bild => {
    if (vorfall === v && !v.bild && bild) { v.bild = bild; neu(); }
  });
  return v;
}

export function pruefen() {
  const l = lage(), art = ART[l.zustand] ? l.zustand : null;
  if (app.mr !== drucker) { drucker = app.mr; vorher = vorfall = null; }
  if (!art) {
    if (l.pause) app.mr.pausiertUm = 0;  // Sofort-Pause wurde bestätigt
    if (vorfall && (vorfall.art !== 'fehlererkennung' || !l.drucken || l.datei !== vorfall.datei)) { vorfall = null; neu(); }
  } else if (art !== vorher || vorfall && l.datei !== vorfall.datei) {
    const selbst = art === 'paused' && Date.now() - app.mr.pausiertUm < 60000 && vorfall?.art !== 'fehlererkennung';
    if (selbst) app.mr.pausiertUm = 0;
    if (!selbst) oeffnen(art, l);
  }
  vorher = l.zustand;
}

export function fund(text) {
  const l = lage();
  if (!l.drucken || vorfall) return;
  const v = oeffnen('fehlererkennung', l, text || t('melde.fund'));
  // Bei einer Warnung läuft der Druck weiter. Der Flugschreiber kann den Puffer dabei behalten.
  app.mr.post('/server/d5x/flug/ausloesen', {grund: v.text}).then(r => {
    if (vorfall === v && r.flug) flugGespeichert(r.flug);
  }).catch(() => null);
}
