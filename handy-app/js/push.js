// Web-Push (Tom 22.12., Paket S, 4A/5A): Handy per QR-Code koppeln, beim Browser anmelden, Schalter an den Drucker geben.
// Der Sendedienst läuft am Drucker (deploy/d5x/watch/dtc_push.py im Zweig klipper) unter /instant/push/.
import {app, h, t, meldeEinst, pushAktiv} from './core.js';
import {loadConn, saveConn} from './api.js';

const PFAD = '/instant/push/';
const unb64 = s => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));
export const kann = () => 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
export const verbunden = () => !!loadConn().geraet;

async function ruf(was, daten, basis = loadConn().base) {
  const r = await fetch((basis || location.origin) + PFAD + was, daten ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(daten)} : {cache: 'no-store'});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(j.fehler || 'HTTP ' + r.status), {status: r.status});
  return j;
}
const einstellungen = () => Object.assign(meldeEinst(), {zone: Intl.DateTimeFormat().resolvedOptions().timeZone});

// Beim Push-Dienst des Browsers anmelden (null, wenn es nicht geht oder nicht erlaubt ist)
async function abonnieren(basis) {
  if (!kann() || Notification.permission !== 'granted') return null;
  const reg = await navigator.serviceWorker.ready, schluessel = unb64((await ruf('schluessel', null, basis)).schluessel);
  let abo = await reg.pushManager.getSubscription();
  const alt = abo && abo.options.applicationServerKey && new Uint8Array(abo.options.applicationServerKey);
  if (abo && (!alt || alt.join() !== schluessel.join())) { await abo.unsubscribe(); abo = null; }      // gehörte zu einem anderen Drucker
  return (abo || await reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: schluessel})).toJSON();
}

function geraetName() {
  const u = navigator.userAgent, m = /Android [\d.]+; ([^;)]+)/.exec(u);
  return m && m[1].trim() !== 'K' ? m[1].trim() : /iPhone/.test(u) ? 'iPhone' : /iPad/.test(u) ? 'iPad' : /Android/.test(u) ? 'Android-Handy' : t('koppeln.geraet');
}

async function koppeln(code, erlauben) {
  if (erlauben && kann()) await Notification.requestPermission();
  const basis = location.origin, alt = loadConn();
  let sub = null, grund = '';
  if (erlauben) {
    try { sub = await abonnieren(basis); } catch (e) { grund = e.message; }
  }
  const g = await ruf('anmelden', {code, name: geraetName(), sub, einst: einstellungen(), alt: alt.base === basis ? alt.geraet : null}, basis);
  saveConn({base: basis, user: g.user, refresh: g.refresh, gemerkt: true, geraet: {id: g.id, geheim: g.geheim, pass: g.pass, push: !!sub}});
  localStorage.removeItem('dtc_control_meldungen');
  return !!sub || !erlauben ? '' : grund || t(!kann() ? 'koppeln.kann_nicht' : 'koppeln.verboten');
}

// Seite nach dem Scannen. Der Browser verlangt einen Tipp, bevor er nach der Erlaubnis fragt.
export function koppelSeite(fertig) {
  const code = (/^#koppeln=([\w-]+)$/.exec(location.hash) || [])[1];
  if (!code) return false;
  history.replaceState(null, '', location.pathname);
  const s = h(`<div class="login koppeln"><img src="icons/logo.svg" alt=""><h1>${t('koppeln.titel')}</h1><p>${t('koppeln.text')}</p>
    <p class="meldung" hidden></p><button class="knopf k-pe" id="kja" style="width:100%">${t('mehr.meldungen_an')}</button>
    <button class="knopf k-grau" id="kohne" style="width:100%;margin-top:10px">${t('koppeln.ohne')}</button></div>`);
  document.body.replaceChildren(s);
  const los = erlauben => async () => {
    const alle = s.querySelectorAll('button'), msg = s.querySelector('.meldung');
    alle.forEach(b => { b.disabled = true; });
    try {
      const hinweis = await koppeln(code, erlauben);
      if (!hinweis) return fertig();
      msg.hidden = false; msg.textContent = t('koppeln.nur_app', {grund: hinweis});
      s.querySelector('#kohne').remove();
      const w = s.querySelector('#kja'); w.textContent = t('koppeln.weiter'); w.disabled = false; w.onclick = fertig;
    } catch (e) {
      msg.hidden = false; msg.textContent = t('koppeln.fehler', {e: e.message});
      alle.forEach(b => { b.disabled = e.status === 403; });              // Code verbraucht oder abgelaufen: nur ein neuer hilft
    }
  };
  s.querySelector('#kja').onclick = los(true);
  s.querySelector('#kohne').onclick = los(false);
  return true;
}

// Schalter und Anmeldung am Drucker auffrischen: nach jeder Änderung und bei jedem Start (der Browser darf die Anmeldung erneuern)
export async function abgleichen(erlauben = false) {
  const c = loadConn();
  if (!c.geraet) return false;
  if (erlauben && kann()) await Notification.requestPermission();
  const sub = await abonnieren();
  await ruf('aendern', {id: c.geraet.id, geheim: c.geraet.geheim, sub, einst: einstellungen()});
  const neu = loadConn();
  if (neu.geraet) { neu.geraet.push = !!sub; saveConn(neu); if (app.mr) app.mr.conn = neu; }
  return !!sub;
}
export async function abmelden() {
  const c = loadConn();
  if (!c.geraet) return;
  await ruf('abmelden', {id: c.geraet.id, geheim: c.geraet.geheim}).catch(() => null);
  if (kann()) { const reg = await navigator.serviceWorker.getRegistration(), abo = reg && await reg.pushManager.getSubscription(); if (abo) await abo.unsubscribe().catch(() => null); }
}

// Zeile unter „Mehr → Meldungen“
export function zustandText() {
  if (pushAktiv()) return '✓ ' + t('koppeln.an');
  if (verbunden()) return t('mehr.meldungen_aus');
  return t('koppeln.so_gehts');
}
