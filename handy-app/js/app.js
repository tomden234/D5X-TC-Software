// DTC Control – Kern: Verbindung, Modul-System (Kacheln), Dialoge, Meldungen, Darstellung.
// Neue Funktion = neue Datei in js/modules/ + Eintrag in MODULE (nichts sonst anfassen).
import {Moonraker, loadConn, saveConn} from './api.js';
import {loadLang, setLang} from './i18n.js';
import {app, $, h, esc, t, toast, befehl, lage, setTheme, melden} from './core.js';
import uebersicht from './modules/uebersicht.js';
import kamera from './modules/kamera.js';
import werkzeuge from './modules/werkzeuge.js';
import dateien from './modules/dateien.js';
import verlauf from './modules/verlauf.js';
import mehr from './modules/mehr.js';

export const MODULE = [uebersicht, kamera, werkzeuge, dateien, verlauf, mehr];
app.module = MODULE;

// ------------------------------------------------------------------ Meldungen (über die App selbst)
const melde = {letzt: null, ace: null, fe: null, offlineSeit: 0, offlineGemeldet: false};
function pruefeMeldungen(st) {
  const l = lage(st), name = t('app.drucker');
  if (melde.letzt && melde.letzt !== l.zustand && ['paused', 'cancelled', 'error', 'complete', 'shutdown'].includes(l.zustand)) {
    const key = l.zustand === 'shutdown' ? 'notaus' : l.zustand;
    melden(`${name}: ${t('melde.' + key)}`, l.meldung || l.datei, 'zustand');
  }
  melde.letzt = l.zustand;
  const ace = st.d5x_ace;                                         // Filament leer (ACE-Modul 2.1)
  if (ace && ace.alert && ace.alert.reason && ace.alert.time !== melde.ace) {
    if (melde.ace !== null && /runout|swap/.test(ace.alert.reason)) melden(`${name}: ${t('melde.runout', {k: 'T' + ace.alert.head})}`, ace.alert.message, 'runout');
    melde.ace = ace.alert.time;
  } else if (ace && melde.ace === null) melde.ace = 0;
  const fe = st.d5x_fehlererkennung;                              // Fehlererkennung K1/K2 (2.4)
  if (fe && fe.last_event && fe.last_event !== melde.fe) {
    if (melde.fe !== null) melden(`${name}: ${t('melde.fehlererkennung', {m: fe.last_event})}`, '', 'fehlererkennung');
    melde.fe = fe.last_event;
  } else if (fe && melde.fe === null) melde.fe = '';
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
function zeige(id) {
  const m = MODULE.find(x => x.id === id) || MODULE[0];
  if (app.aktiv && app.aktiv.verlassen) app.aktiv.verlassen();
  app.aktiv = m; localStorage.setItem('dtc_control_seite', m.id);
  app.el.main.replaceChildren(); m.zeigen(app.el.main);
  if (m.status) m.status(app.status);
  document.querySelectorAll('nav.unten button').forEach(b => b.classList.toggle('an', b.dataset.id === m.id));
  scrollTo(0, 0);
}
window.addEventListener('dtc-gehe', e => zeige(e.detail));

function rahmen() {
  document.body.replaceChildren(
    h(`<header class="kopf"><img src="icons/logo.svg" alt=""><h1>${t('app.drucker')}</h1><span class="punkt" id="verb">${t('zustand.offline')}</span></header>`),
    app.el.main = h('<main id="seite"></main>'),
    h(`<nav class="unten">${MODULE.map(m => `<button data-id="${m.id}">${m.icon}<span>${t('nav.' + m.id)}</span></button>`).join('')}</nav>`));
  document.querySelectorAll('nav.unten button').forEach(b => b.onclick = () => zeige(b.dataset.id));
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
  } catch (e) { /* keine Vorgabe: Adresse wie bisher */ }
}

async function start() {
  await vorgabe();
  const conn = loadConn();
  if (!conn.gemerkt && !(await erreichbar(conn))) return loginSeite();
  if (!conn.gemerkt) saveConn(Object.assign(conn, {base: conn.base || location.origin, gemerkt: true}));
  app.mr = new Moonraker(loadConn());
  app.mr.addEventListener('login', () => { app.mr.stop(); loginSeite(); });   // alte Verbindung beenden: keine Anmelde-Schleife, keine doppelten Meldungen
  rahmen();
  app.mr.addEventListener('online', e => {
    const v = $('#verb'); v.classList.toggle('an', e.detail); v.textContent = t(e.detail ? 'zustand.online' : 'zustand.offline');
    offlineWache(e.detail);
    if (e.detail) ladeKameras();
  });
  app.mr.addEventListener('status', e => {
    app.status = e.detail; pruefeMeldungen(e.detail); ladeMeta();
    if (app.aktiv && app.aktiv.status) app.aktiv.status(e.detail);
  });
  zeige(localStorage.getItem('dtc_control_seite') || 'uebersicht');
  app.mr.connect();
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
}

// ------------------------------------------------------------------ los
setTheme();
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => setTheme());
if ('serviceWorker' in navigator && location.protocol !== 'file:') navigator.serviceWorker.register('sw.js').catch(() => null);
document.addEventListener('visibilitychange', () => { if (app.aktiv && app.aktiv.sichtbar) app.aktiv.sichtbar(!document.hidden); });
loadLang().then(start);
