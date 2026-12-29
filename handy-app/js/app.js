// DTC Control – Kern: Verbindung, Modul-System (Kacheln), Dialoge, Meldungen, Darstellung.
// Neue Funktion = neue Datei in js/modules/ + Eintrag in MODULE (nichts sonst anfassen).
import {Moonraker, loadConn, saveConn} from './api.js';
import {loadLang, setLang} from './i18n.js';
import {app, $, h, esc, t, toast, befehl, lage, setTheme, melden, standbild, frage, ladeQueue, uhr, zurueckFuer} from './core.js';
import {standLesen, standSchreiben} from './stand.js';
import uebersicht from './modules/uebersicht.js';
import kamera from './modules/kamera.js';
import werkzeuge from './modules/werkzeuge.js';
import dateien from './modules/dateien.js';
import verlauf from './modules/verlauf.js';
import mehr from './modules/mehr.js';
import zeichnen from './modules/zeichnen.js';
import * as fenster from './fehlerfenster.js';
import {koppelSeite, abgleichen} from './push.js';
import {endbildMerken} from './modules/verlauf.js';
import {pruefen as wartungPruefen} from './modules/wartung.js';

export const MODULE = [uebersicht, kamera, werkzeuge, dateien, verlauf, zeichnen, mehr];
// Vier Tabs unten (Tom 21.12., Vorschlag 17 A): Drucker, Kamera, Dateien, Mehr. Die übrigen Seiten hängen an einem Tab.
const TAB = {werkzeuge: 'uebersicht', verlauf: 'dateien', zeichnen: 'dateien'};
app.module = MODULE;

// ------------------------------------------------------------------ Meldungen (über die App selbst)
const melde = {letzt: null, ace: null, fe: null, alarm: null, stoss: null, schicht: null, offlineSeit: 0, offlineGemeldet: false};
function pruefeMeldungen(st) {
  const l = lage(st), name = t('app.drucker');
  if (melde.letzt && melde.letzt !== l.zustand && ['paused', 'cancelled', 'error', 'complete', 'shutdown'].includes(l.zustand)) {
    const key = l.zustand === 'shutdown' ? 'notaus' : l.zustand, datei = l.datei;
    // Kamerabild vom Moment (Fehler 10 B, Meldung mit Bild 09 C, Kachel im Verlauf 11 B)
    standbild().then(bild => {
      if (['error', 'shutdown', 'cancelled'].includes(l.zustand) && bild && lage().zustand === l.zustand) app.fehlerbild = {bild, zeit: Date.now()};
      if (['complete', 'cancelled', 'error'].includes(l.zustand)) endbildMerken(datei, bild);
      melden(`${name}: ${t('melde.' + key)}`, l.meldung || datei, l.zustand === 'shutdown' ? 'error' : l.zustand, {bild, knoepfe: false});
    });
  }
  if (l.drucken && melde.schicht === 1 && l.schicht >= 2) {           // erste Schicht fertig (09 A), mit Bild und Knopf „Pause“ (09 C)
    standbild().then(bild => melden(`${name}: ${t('melde.erste_schicht')}`, l.datei, 'erste_schicht', {bild, knoepfe: true}));
  }
  if (l.drucken && melde.letzt && !['printing', 'paused'].includes(melde.letzt)) melden(`${name}: ${t('melde.gestartet')}`, l.datei, 'gestartet');
  if (l.drucken && melde.letzt !== 'printing') app.fehlerbild = null;
  melde.schicht = l.drucken ? l.schicht : null;
  melde.letzt = l.zustand;
  const ace = st.d5x_ace;                                         // Filament leer (ACE-Modul 2.1)
  if (ace && ace.alert && ace.alert.reason && ace.alert.time !== melde.ace) {
    if (melde.ace !== null && /runout|swap/.test(ace.alert.reason)) melden(`${name}: ${t('melde.runout', {k: 'T' + ace.alert.head})}`, ace.alert.message, 'runout');
    melde.ace = ace.alert.time;
  } else if (ace && melde.ace === null) melde.ace = 0;
  const fe = st.d5x_fehlererkennung;                              // Fehlererkennung K1/K2 (2.4)
  if (fe && fe.last_event && fe.last_event !== melde.fe) {
    if (melde.fe !== null) standbild().then(bild => melden(`${name}: ${t('melde.fehlererkennung', {m: fe.last_event})}`, '', 'fehlererkennung', {bild, knoepfe: true}));
    if (melde.fe !== null) fenster.fund(fe.last_event);
    melde.fe = fe.last_event;
  } else if (fe && melde.fe === null) melde.fe = '';
  const st1 = st.d5x_anstoss;                                     // Anstoß-Wächter (Issue 147, 19): der Druck läuft weiter
  if (st1) {
    const nr = st1.alert ? `${st1.alert.zeit}#${st1.alert.nummer}` : '';
    if (melde.stoss !== null && nr && nr !== melde.stoss) standbild().then(bild => melden(`${name}: ${t('melde.stoss')}`, st1.alert.message, 'stoss', {bild, knoepfe: true}));
    melde.stoss = nr;
  }
  if (fe && !fe.last_event) {
    const alarm = Object.keys(fe.alarm || {}).filter(k => fe.alarm[k]).sort().join(', ');
    if (alarm && melde.alarm !== null && !melde.alarm && fe.last_action === 'warn') {
      const text = t('b2.kamera_alarm', {k: alarm});
      standbild().then(bild => melden(`${name}: ${t('melde.fund')}`, text, 'fehlererkennung', {bild, knoepfe: true}));
      fenster.fund(text);
    }
    melde.alarm = alarm;
  }
}
// Text eines Makros („Tür offen“, „Spule reicht nicht“): d5x_komfort schickt ihn an alle offenen Apps
function makroMeldung(a) {
  if (!['warn', 'error'].includes(a.level) || !a.message) return;
  melden(`${t('app.drucker')}: ${t('melde.nachsehen')}`, a.message, /spule|filament/i.test(a.message) ? 'runout' : a.level === 'error' ? 'error' : 'paused');
}
function offlineWache(on) {
  if (on) { melde.offlineSeit = 0; melde.offlineGemeldet = false; return; }
  melde.offlineSeit = Date.now();
  setTimeout(() => {
    if (!app.mr.online && melde.offlineSeit && !melde.offlineGemeldet && Date.now() - melde.offlineSeit >= 29000) {
      melde.offlineGemeldet = true; melden(`${t('app.drucker')}: ${t('melde.offline')}`, '', 'offline');
    }
  }, 30000);
}

// ------------------------------------------------------------------ Seiten
let abmelden = null, dateienT = null;
function dateienNeu() { clearTimeout(dateienT); dateienT = setTimeout(() => window.dispatchEvent(new Event('dtc-files')), 500); }
function zeige(id) {
  const m = MODULE.find(x => x.id === id) || MODULE[0];
  if (app.aktiv && app.aktiv.verlassen) app.aktiv.verlassen();
  app.aktiv = m; localStorage.setItem('dtc_control_seite', m.id);
  if (m.id !== 'uebersicht' && !abmelden) abmelden = zurueckFuer(() => { abmelden = null; zeige('uebersicht'); });
  else if (m.id === 'uebersicht' && abmelden) { abmelden(); abmelden = null; }
  app.el.main.replaceChildren(); m.zeigen(app.el.main);
  if (m.status) m.status(app.status);
  document.querySelectorAll('nav.unten button').forEach(b => b.classList.toggle('an', b.dataset.id === (TAB[m.id] || m.id)));
  scrollTo(0, 0);
}
window.addEventListener('dtc-gehe', e => zeige(e.detail));

function rahmen() {
  document.body.replaceChildren(
    h(`<header class="kopf"><img src="icons/logo.svg" alt=""><button class="druckerwahl" id="dwahl"><h1>${esc(druckerName())}</h1><span>▾</span></button><span class="punkt" id="verb">${t('kopf.verbinde')}</span></header>`),
    h('<div id="altband" class="altband" hidden></div>'),
    app.el.main = h('<main id="seite"></main>'),
    h(`<nav class="unten">${MODULE.filter(m => m.nav !== false).map(m => `<button data-id="${m.id}">${m.icon}<span>${t('nav.' + m.id)}</span></button>`).join('')}</nav>`));
  document.querySelectorAll('nav.unten button').forEach(b => b.onclick = () => zeige(b.dataset.id));
  $('#dwahl').onclick = druckerMenue;
}

// Mehrere Drucker (Tom 21.12., Vorschlag 18 B): Umschalten oben im Titel. Gemerkt werden Adresse und Anmeldung je Drucker.
const DRUCKER = 'dtc_control_drucker';
function druckerListe() { try { return JSON.parse(localStorage.getItem(DRUCKER) || '[]'); } catch (e) { return []; } }
function druckerName(c = loadConn()) { const d = druckerListe().find(x => x.base === c.base); return (d && d.name) || t('app.drucker'); }
function druckerMerken(conn, name) {
  const l = druckerListe().filter(x => x.base !== conn.base);
  l.push({name: name || druckerName(conn), base: conn.base, conn}); localStorage.setItem(DRUCKER, JSON.stringify(l));
}
function druckerMenue() {
  const akt = loadConn(), l = druckerListe();
  if (!l.some(x => x.base === akt.base)) l.unshift({name: t('app.drucker'), base: akt.base, conn: akt});
  const d = h(`<dialog class="druckermenue"><h3>${t('drucker.titel')}</h3><ul class="liste">${l.map((x, i) => `<li><div class="info"><b>${x.base === akt.base ? '● ' : ''}${esc(x.name)}</b><small>${esc(x.base)}</small></div>
    <button class="k-grau" data-i="${i}" data-a="umb">✎</button>${x.base === akt.base ? '' : `<button class="k-pe" data-i="${i}" data-a="wahl">${t('drucker.wechseln')}</button>`}</li>`).join('')}</ul>
    <div class="zeile"><button class="knopf k-grau" data-a="zu">${t('knopf.abbrechen')}</button><button class="knopf k-pe" data-a="neu">+ ${t('drucker.neu')}</button></div></dialog>`);
  document.body.append(d); d.showModal(); d.onclose = () => d.remove();
  d.querySelectorAll('button').forEach(b => b.onclick = async () => {
    const x = l[b.dataset.i];
    if (b.dataset.a === 'zu') d.close();
    else if (b.dataset.a === 'neu') { d.close(); druckerMerken(akt, druckerName(akt)); app.mr && app.mr.stop(); saveConn({}); loginSeite(); }
    else if (b.dataset.a === 'wahl') { druckerMerken(akt, druckerName(akt)); app.mr && app.mr.stop(); saveConn(Object.assign({}, x.conn, {gemerkt: true})); location.reload(); }
    else if (b.dataset.a === 'umb') { d.close(); const n = await frage(t('drucker.name'), {eingabe: x.name, ja: t('knopf.speichern'), text: true}); if (n) { druckerMerken(x.conn, n); if (x.base === akt.base) $('#dwahl h1').textContent = n; } }
  });
}

function loginSeite(fehler) {
  const c = loadConn();
  document.body.replaceChildren(h(`<div class="login"><img src="icons/logo.svg" alt=""><h1>${t('login.titel')}</h1><p>${t('login.text')}</p>
    <form><label class="feld"><span>${t('login.adresse')}</span><input name="base" value="${esc(c.base || location.origin)}" inputmode="url"></label>
    <label class="feld"><span>${t('login.benutzer')}</span><input name="user" autocomplete="username" value="${esc(c.user || '')}"></label>
    <label class="feld"><span>${t('login.passwort')}</span><input name="pass" type="password" autocomplete="current-password"></label>
    ${fehler ? `<p class="meldung">${esc(fehler)}</p>` : ''}<button class="knopf k-pe" style="width:100%">${t('knopf.verbinden')}</button></form></div>`));
  $('form').onsubmit = async ev => {
    ev.preventDefault();
    const f = new FormData(ev.target), conn = {base: f.get('base').trim().replace(/\/+$/, '')};
    const mr = new Moonraker(conn);
    try {
      if (f.get('user')) await mr.login(f.get('user'), f.get('pass'));
      await mr.get('/server/info');
      saveConn(Object.assign(conn, mr.conn, {gemerkt: true}));
      start();
    } catch (e) { loginSeite(t('login.fehler', {e: e.message})); }
  };
}

// Liefert der Twin am PC die App aus (http://127.0.0.1:8766/dtc/), nennt er in verbindung.json den Drucker, dem er selbst
// folgt. Dann zeigt die App ohne Einstellung denselben Drucker wie Slicer und Twin. Am echten Drucker gibt es die Datei nicht.
async function vorgabe() {
  try {
    const r = await fetch('verbindung.json', {cache: 'no-store'});
    const j = r.ok ? await r.json() : null;
    if (j && typeof j.base === 'string' && /^https?:\/\//.test(j.base)) {
      const c = loadConn(), base = j.base.replace(/\/+$/, '');
      if (c.base !== base) saveConn({base, gemerkt: true});
    }
    if (j && j.quelle === 'twin') twinFolgen();
  } catch (e) { /* keine Vorgabe: Adresse wie bisher */ }
}

// B1 (Tom 22.12.): App und Twin zeigen dieselbe Restzeit. Liefert der Twin die App aus, holt sie seine Restzeit einmal je
// Sekunde (/phantom/live): sie zählt gleichmäßig herunter und wird beim Überspringen eines Teils sofort kürzer (A9).
function twinFolgen() {
  if (app.twinLive) return;
  const url = new URL('../phantom/live', location.href).href;
  app.twinLive = {s: null, at: 0};
  const holen = async () => {
    try {
      const r = await fetch(url, {cache: 'no-store'});
      if (r.ok) { app.twinLive.s = await r.json(); app.twinLive.at = Date.now(); }
    } catch (e) { /* Twin weg: die App rechnet selbst */ }
    setTimeout(holen, 1000);
  };
  holen();
}

const basisVon = c => (c.base || location.origin).replace(/\/+$/, '');
let letztLive = 0, gemerktUm = 0;

// Kopfzeile: Zustand in einem Wort, dazu das Band „Stand von vor …“, solange keine Verbindung steht
function kopfZeigen() {
  const v = $('#verb'), band = $('#altband');
  if (!v) return;
  const on = !!(app.mr && app.mr.online && !app.alt);
  v.classList.toggle('an', on);
  v.textContent = on ? t('kopf.' + lage().zustand) : t(app.alt && app.alt.verbindet ? 'kopf.verbinde' : 'zustand.offline');
  const um = app.alt ? app.alt.t : letztLive;
  band.hidden = on || !um;
  if (!band.hidden) {
    const min = Math.round((Date.now() - um) / 60000);
    band.textContent = app.alt && app.alt.verbindet ? t('alt.vor', {zeit: min < 1 ? t('alt.gerade') : min < 90 ? `${min} min` : uhr(new Date(um))})
      : t('alt.weg', {uhr: uhr(new Date(um))});
  }
}
function merken() {                    // letzten Stand sichern, höchstens alle 2 s
  if (Date.now() - gemerktUm < 2000) return;
  gemerktUm = Date.now();
  standSchreiben(app.mr.base, {t: Date.now(), status: app.status, cams: app.cams, meta: app.meta || null});
}
async function standbildMerken() {
  if (document.hidden || !app.mr || !app.mr.online) return;
  const k1 = app.cams.find(c => /^K1/.test(c.name));
  const bild = await standbild(k1 ? k1.name : app.cam, 480);
  if (bild) standSchreiben(app.mr.base, {bild});
}
function verbinden() {
  app.mr.addEventListener('login', () => { app.mr.stop(); loginSeite(); });   // alte Verbindung beenden: keine Anmelde-Schleife, keine doppelten Meldungen
  app.mr.addEventListener('online', e => {
    if (!e.detail) {                 // Verbindung weg: der Stand ist ab jetzt alt, Bedienung sperren (live: Stopp bleibt)
      if (app.alt) app.alt.verbindet = false; else if (letztLive) app.alt = {t: letztLive, verbindet: false, live: true};
      if (app.aktiv && app.aktiv.status) app.aktiv.status(app.status);
    }
    kopfZeigen();
    offlineWache(e.detail);
    if (e.detail) { dateienNeu(); ladeKameras(); ladeQueue(); wartungPruefen(); setTimeout(standbildMerken, 3000); }   // Wartung meldet nur einmal je Start
  });
  app.mr.addEventListener('queue', () => ladeQueue());
  app.mr.addEventListener('alert', e => makroMeldung(e.detail));
  app.mr.addEventListener('files', dateienNeu);            // neue Datei vom Slicer: Listen sofort aktualisieren
  app.mr.addEventListener('history', dateienNeu);
  app.mr.addEventListener('flug', e => fenster.flugGespeichert(e.detail));
  app.mr.addEventListener('status', e => {
    const warAlt = !!app.alt;
    app.status = e.detail; app.alt = null; letztLive = Date.now();
    kopfZeigen(); fenster.pruefen(); pruefeMeldungen(e.detail); ladeMeta(); merken();
    if (app.aktiv && app.aktiv.status) app.aktiv.status(e.detail, warAlt);
  });
  app.mr.connect();
}
let letzterVorfall;
window.addEventListener('dtc-fehler', () => {
  const v = fenster.aktuell();
  if (v && v !== letzterVorfall && app.aktiv?.id !== 'uebersicht' && !document.querySelector('dialog[open]')) zeige('uebersicht');
  letzterVorfall = v;
});

async function start() {
  if (koppelSeite(start)) return;                       // geöffnet über den QR-Code „Handy verbinden“
  // Tom 22.12. (h3 A): den letzten Stand sofort zeigen, erst danach den Drucker fragen
  let conn = loadConn();
  const alt = conn.gemerkt ? standLesen(basisVon(conn)) : null;
  if (alt && alt.status) {
    app.mr = new Moonraker(conn);
    Object.assign(app, {status: alt.status, cams: alt.cams || [], meta: alt.meta || null, alt: Object.assign(alt, {verbindet: true})});
    if (app.cams.length && !app.cams.some(c => c.name === app.cam)) app.cam = app.cams[0].name;
    rahmen(); zeige('uebersicht'); kopfZeigen();
  }
  await vorgabe();
  conn = loadConn();
  if (!conn.gemerkt && !(await erreichbar(conn))) return loginSeite();
  if (!conn.gemerkt) saveConn(Object.assign(conn, {base: conn.base || location.origin, gemerkt: true}));
  conn = loadConn();
  if (!app.mr || app.mr.base !== basisVon(conn)) {                 // anderer Drucker als gemerkt: neu anfangen
    Object.assign(app, {mr: new Moonraker(conn), status: {}, cams: [], meta: null, alt: null});
    rahmen(); zeige(localStorage.getItem('dtc_control_seite') || 'uebersicht');
  }
  verbinden();
  abgleichen().catch(() => null);
  setInterval(kopfZeigen, 15000);
  setInterval(standbildMerken, 20000);
}
async function erreichbar(conn) {        // läuft die App vom Drucker selbst (nginx /dtc/ oder Phantom), geht es ohne Eingabe
  try { const r = await fetch((conn.base || location.origin) + '/server/info'); return r.ok; } catch (e) { return false; }
}
async function ladeKameras() {
  const r = await befehl(() => app.mr.webcams());
  app.cams = ((r && r.webcams) || []).filter(c => c.enabled !== false).sort((a, b) => a.name.localeCompare(b.name));
  if (app.cams.length && !app.cams.some(c => c.name === app.cam)) app.cam = app.cams[0].name;
  window.dispatchEvent(new Event('dtc-kameras'));
}
async function ladeMeta() {                 // geschätzte Druckzeit der laufenden Datei (für Restzeit)
  const f = (app.status.print_stats || {}).filename;
  if (!f || (app.meta && app.meta.datei === f) || app.metaLaedt === f) return;
  app.metaLaedt = f;
  try { const m = await app.mr.metadata(f); app.meta = Object.assign({datei: f}, m); } catch (e) { app.meta = {datei: f}; }
  if (app.aktiv && app.aktiv.status) app.aktiv.status(app.status);
}

// ------------------------------------------------------------------ los
setTheme();
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => setTheme());
if ('serviceWorker' in navigator && location.protocol !== 'file:') navigator.serviceWorker.register('sw.js').catch(() => null);
document.addEventListener('visibilitychange', () => { if (app.aktiv && app.aktiv.sichtbar) app.aktiv.sichtbar(!document.hidden); });
window.addEventListener('hashchange', () => { if (location.hash.startsWith('#koppeln=')) location.reload(); });   // QR-Code gescannt, App war schon offen
loadLang().then(start);
