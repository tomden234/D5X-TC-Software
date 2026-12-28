// DTC Control – gemeinsame Helfer für Kern und Module.
import {t, lang} from './i18n.js';
import {loadConn} from './api.js';
export {t};

export const app = {mr: null, status: {}, cams: [], cam: localStorage.getItem('dtc_control_kamera') || 'K1', aktiv: null, el: {},
  alt: null,                       // gemerkter Stand, solange noch keine Verbindung steht (stand.js)
  queue: {jobs: [], da: true}};
export const VERSION = '1.9.0';

// ------------------------------------------------------------------ kleine Helfer für die Module
export const $ = (s, r = document) => r.querySelector(s);
export function h(html) { const d = document.createElement('div'); d.innerHTML = html.trim(); return d.firstElementChild; }
export function esc(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c])); }
export function dauer(s) {
  if (!isFinite(s) || s < 0) return '–';
  s = Math.round(s); const hh = Math.floor(s / 3600), mm = Math.floor(s % 3600 / 60);
  return hh ? `${hh}:${String(mm).padStart(2, '0')} h` : `${mm} min`;
}
export function dateiName(p) { return String(p || '').replace(/^.*\//, '').replace(/\.(gcode|gco|g|3mf)$/i, '').replace(/_/g, ' '); }
export function istZeichnung(p) { return /^zeichnen\/|plot|zeichnung/i.test(p || ''); }
export function zahl(n) { return Number(n).toLocaleString(lang, {maximumFractionDigits: 2, minimumFractionDigits: 1}); }
export async function ladeQueue() {
  try {
    const r = await app.mr.queue();
    app.queue = {jobs: (r && r.queued_jobs) || [], da: !!r};
    window.dispatchEvent(new Event('dtc-queue'));
  } catch (e) { /* offline: alter Stand bleibt */ }
}
export function uhr(d) { return d.toLocaleTimeString(lang, {hour: '2-digit', minute: '2-digit'}); }
export function toast(msg) {
  const d = h(`<div class="toast">${esc(msg)}</div>`); document.body.append(d); setTimeout(() => d.remove(), 3200);
}
export function frage(text, {ja = t('knopf.ok'), klasse = 'k-pe', eingabe = null, text: alsText = false} = {}) {
  return new Promise(res => {
    const d = h(`<dialog><p>${esc(text)}</p>${eingabe !== null ? (alsText ? `<input type="text" value="${esc(eingabe)}">` : `<input type="number" inputmode="decimal" value="${esc(eingabe)}">`) : ''}
      <div class="zeile"><button class="knopf k-grau" value="nein">${t('knopf.abbrechen')}</button><button class="knopf ${klasse}" value="ja">${esc(ja)}</button></div></dialog>`);
    document.body.append(d);
    d.querySelectorAll('button').forEach(b => b.onclick = () => { d.close(b.value); });
    d.onclose = () => { const v = d.returnValue === 'ja' ? (eingabe !== null ? d.querySelector('input').value : true) : null; d.remove(); res(v); };
    d.showModal();
  });
}
// Fehlertexte kurz: erste Zeile, ohne "!! " und Stacktrace, höchstens 90 Zeichen.
export function kurz(msg, n = 90) {
  const s = String(msg || '').split('\n')[0].replace(/^!!\s*/, '').trim();
  return s.length > n ? s.slice(0, n - 1) + '…' : s;
}
export async function befehl(fn) {
  try { return await fn(); } catch (e) { if (e.message !== 'login') toast(t('fehler.befehl', {e: kurz(e.message)})); return null; }
}

let notausOffen = false;
export async function notaus() {
  if (notausOffen) return;
  notausOffen = true;
  try {
    if (!await frage(t('frage.notaus1'), {ja: t('knopf.notaus'), klasse: 'k-rot'})) return;
    if (!await frage(t('frage.notaus2'), {ja: t('knopf.notaus'), klasse: 'k-rot'})) return;
    if (await befehl(() => app.mr.emergencyStop()) !== null) toast(t('melde.notaus'));
  } finally { notausOffen = false; }
}

const symbole = {
  voll: '<path d="M8 3H3v5m13-5h5v5M3 16v5h5m8 0h5v-5"/>',
  licht: '<path d="M9 18h6m-5 3h4m-5-6c0-2-3-3-3-7a6 6 0 0 1 12 0c0 4-3 5-3 7"/>',
  kamera: '<rect x="2" y="6" width="14" height="12" rx="2"/><path d="m16 10 6-3v10l-6-3"/>',
  zurueck: '<path d="m13 5-7 7 7 7m-7-7h14"/>',
  weiter: '<path d="m9 6 6 6-6 6"/>',
  datei: '<path d="M6 2h8l4 4v16H6zM14 2v4h4"/>',
  spielen: '<path d="m8 5 12 7-12 7z"/>',
  pause: '<path d="M9 5v14m6-14v14"/>',
  stopp: '<rect x="6" y="6" width="12" height="12" rx="1"/>',
  warnung: '<path d="M12 3 2 21h20zM12 9v5m0 3v.1"/>',
  schleife: '<path d="M4 10V7h15m-4-4 4 4-4 4M20 14v3H5m4-4-4 4 4 4"/>',
  duese: '<path d="M5 3h14v9l-5 4v3l-2 2-2-2v-3l-5-4z"/>',
  stift: '<path d="m4 20 4-1L19 8l-3-3L5 16z"/>',
  temp: '<path d="M10 14V5a2 2 0 1 1 4 0v9a4 4 0 1 1-4 0zM12 10v7"/>',
  suche: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/>',
  schliessen: '<path d="m6 6 12 12M18 6 6 18"/>',
  ok: '<path d="m5 12 4 4L19 6"/>',
};
export const symbol = name => `<svg class="b2-icon" viewBox="0 0 24 24" aria-hidden="true">${symbole[name]}</svg>`;

// Kennzahlen aus dem Status (Phantom und echter Drucker liefern dieselben Moonraker-Objekte)
export function lage(st = app.status) {
  const ps = st.print_stats || {}, vs = st.virtual_sdcard || {}, wh = st.webhooks || {};
  let zustand = ps.state || 'standby';
  if (wh.state && wh.state !== 'ready') zustand = ['startup', 'disconnected'].includes(wh.state) ? wh.state : 'shutdown';
  const p = Math.max(0, Math.min(1, (st.display_status || {}).progress ?? vs.progress ?? 0));
  const dur = ps.print_duration || ps.total_duration || 0;     // in der Startsequenz ist print_duration noch 0
  let rest = NaN;
  if (app.meta && app.meta.datei === ps.filename && app.meta.estimated_time) rest = Math.max(app.meta.estimated_time * (1 - p), 0);
  else if (p > 0.01 && dur > 0) rest = dur / p - dur;
  const tw = app.twinLive && app.twinLive.s;      // B1: die Restzeit des Twins, solange er denselben Auftrag zeigt
  if (tw && Date.now() - app.twinLive.at < 3000 && typeof tw.remaining_s === 'number' && String(tw.key || '').replace(/#teil$/, '') === ps.filename) rest = Math.max(tw.remaining_s, 0);
  const info = ps.info || {};
  const kopf = (st.toolhead || {}).extruder || 'extruder';
  const ace = st.d5x_ace || {}, kin = st.d5x_kinematics;
  const docked = Number(st.save_variables?.variables?.dx_tool_docked) === 1;
  const held = zustand === 'printing' && !!(st.d5x_instant || {}).hold;      // Pause über den Sofort-Weg: Kopf steht, Klipper druckt formal weiter
  let werkzeug = ace.active_head ?? (kopf === 'extruder' ? 0 : parseInt(kopf.replace('extruder', ''), 10));
  if (kin && (kin.tool_known === false || docked)) werkzeug = -1;          // Kalico (D5X-Klipper): Kopf leer oder unbekannt
  else if (kin && Number.isInteger(kin.tool)) werkzeug = kin.tool;
  return {zustand, p, rest, dur, datei: ps.filename || '', schicht: info.current_layer, schichten: info.total_layer,
          meldung: ps.message || (st.display_status || {}).message || '', kopf, werkzeug, drucken: zustand === 'printing' && !held, pause: zustand === 'paused' || held};
}
// Die Belegung für Stift und leere Docks kommt ausschließlich vom Drucker.
export function kopfHeizbar(st = app.status, l = lage(st)) {
  const a = st.d5x_ace || {};
  return l.werkzeug >= 0 && l.werkzeug !== a.pen_tool && !(a.empty_tools || []).includes(l.werkzeug);
}
export function heizer(st = app.status) {
  const l = lage(st), e = st[l.kopf] || st.extruder || {}, ok = kopfHeizbar(st, l);
  const kam = st['heater_generic chamber'] || st['temperature_sensor kammer_unten'] || st['temperature_sensor kammer'] || null;
  return [{id: ok ? l.kopf : null, name: t('status.duese') + (l.werkzeug >= 0 ? ` T${l.werkzeug}` : ''), ist: ok ? e.temperature : undefined, soll: ok ? e.target : undefined},
          {id: 'heater_bed', name: t('status.bett'), ist: (st.heater_bed || {}).temperature, soll: (st.heater_bed || {}).target},
          kam ? {id: st['heater_generic chamber'] ? 'chamber' : null, name: t('status.kammer'), ist: kam.temperature, soll: kam.target} : null].filter(Boolean);
}
export function lichtAn(st = app.status) {
  const m = st['gcode_macro LICHT'];
  if (m && m.an !== undefined) return Number(m.an) > 0;
  return Object.keys(st).some(k => /^output_pin (licht|light)/.test(k) && (st[k].value || 0) > 0);
}
// Grenzen wie printer.cfg (max_temp Bett 120, Kammer-Software 55 °C, Düse 300); über 260 °C Düse: zweite Rückfrage.
export const GRENZE = {heater_bed: 120, chamber: 55, duese: 300, duese_warn: 260};
// Liste neu zeichnen, ohne die Knöpfe auszutauschen: ein Status kommt mehrmals je Sekunde, und ein Knopf, der zwischen
// Antippen und Loslassen ersetzt wird, bekommt keinen Klick.
export function nachfuehren(box, neu) {
  const da = [...box.childNodes];
  neu.forEach((n, i) => (da[i] ? angleichen(da[i], n) : box.append(n)));
  da.slice(neu.length).forEach(a => a.remove());
}
function angleichen(a, n) {
  if (a.nodeName !== n.nodeName) return a.replaceWith(n);
  if (a.nodeType !== 1) { if (a.nodeValue !== n.nodeValue) a.nodeValue = n.nodeValue; return; }
  for (const x of [...a.attributes]) if (!n.hasAttribute(x.name)) a.removeAttribute(x.name);
  for (const x of n.attributes) if (a.getAttribute(x.name) !== x.value) a.setAttribute(x.name, x.value);
  a.onclick = n.onclick;
  nachfuehren(a, [...n.childNodes]);
}
// Pause und Fortsetzen sind derselbe Knopf: ein Doppeltipp darf den angehaltenen Druck nicht gleich weiterlaufen lassen.
// Solange gesperrt, ist der Knopf sichtbar aus (kein Tipp verschwindet stillschweigend).
let pauseGedrueckt = 0;
const SPERRE_MS = 1500;
export const pauseGesperrt = () => Date.now() - pauseGedrueckt < SPERRE_MS;
export function einmalTippen(btn, neu) {
  btn.addEventListener('click', () => {
    pauseGedrueckt = Date.now();
    btn.disabled = true;
    setTimeout(neu, SPERRE_MS + 20);      // danach neu zeichnen: der Knopf geht nur an, wenn er dann auch darf
  });
}
export async function setTemp(hz) {
  const v = await frage(t('frage.temp', {name: hz.name}), {eingabe: Math.round(hz.soll || 0), ja: t('knopf.speichern')});
  if (v === null || v === '') return;
  const n = Math.round(Number(String(v).replace(',', '.')));
  const max = hz.id === 'heater_bed' ? GRENZE.heater_bed : hz.id === 'chamber' ? GRENZE.chamber : GRENZE.duese;
  if (!isFinite(n) || n < 0) { toast(t('fehler.wert')); return; }
  if (n > max) { toast(t('fehler.zu_heiss', {name: hz.name, max})); return; }       // nicht still kappen: Tom soll es merken
  const duese = hz.id !== 'heater_bed' && hz.id !== 'chamber';
  if (duese && n > GRENZE.duese_warn && !await frage(t('frage.temp_hoch', {name: hz.name, n}), {ja: t('knopf.trotzdem'), klasse: 'k-rot'})) return;
  const g = hz.id === 'heater_bed' ? `M140 S${n}` : hz.id === 'chamber' ? `M141 S${n}` : `SET_HEATER_TEMPERATURE HEATER=${hz.id} TARGET=${n}`;
  await befehl(() => app.mr.gcode(g));
}

// ------------------------------------------------------------------ Darstellung
// Tom 21.12. (Vorschlag 16 B): hell/dunkel folgt immer der Handy-Einstellung, keine eigene Wahl mehr
export function setTheme() {
  localStorage.removeItem('dtc_control_theme');
  document.documentElement.removeAttribute('data-theme');
  $('meta[name=theme-color]').content = matchMedia('(prefers-color-scheme: dark)').matches ? '#121718' : '#F4F7F7';
}

// Tom 21.12. (Vorschlag 05 B): Stopp nur durch 1 s Halten, kein Dialog. Der Knopf füllt sich beim Halten.
export function halten(btn, fn, ms = 1000) {
  let tm = null;
  btn.classList.add('halten');
  const ab = () => { clearTimeout(tm); tm = null; btn.classList.remove('haelt'); };
  btn.addEventListener('pointerdown', e => {
    if (btn.disabled || !e.isPrimary || e.button !== 0) return;
    e.preventDefault(); btn.style.setProperty('--halten', ms + 'ms'); btn.classList.add('haelt');
    tm = setTimeout(() => { ab(); if (!btn.disabled && btn.isConnected) fn(); }, ms);
  });
  ['pointerup', 'pointerleave', 'pointercancel'].forEach(ev => btn.addEventListener(ev, ab));
  btn.addEventListener('click', e => { if (!tm) toast(t('knopf.halten_hinweis')); e.preventDefault(); });
  btn.addEventListener('contextmenu', e => e.preventDefault());
}

// Standbild der gewählten (oder genannten) Kamera als data:-URL, klein genug zum Speichern (Fehlerbild, Verlauf, „Bett leer?“)
export async function standbild(name = app.cam, breite = 480) {
  const c = app.cams.find(x => x.name === name) || app.cams[0];
  if (!c || !c.snapshot_url) return null;
  try {
    const img = new Image(); img.crossOrigin = 'anonymous';
    img.src = app.mr.abs(c.snapshot_url) + (c.snapshot_url.includes('?') ? '&' : '?') + 'dtc=' + Date.now();
    // eine langsame Kamera darf die Meldung nicht aufhalten
    await Promise.race([img.decode(), new Promise((_, nein) => setTimeout(() => nein(new Error('zu langsam')), 4000))]);
    const k = Math.min(1, breite / img.naturalWidth), cv = document.createElement('canvas');
    cv.width = Math.round(img.naturalWidth * k); cv.height = Math.round(img.naturalHeight * k);
    cv.getContext('2d').drawImage(img, 0, 0, cv.width, cv.height);
    return cv.toDataURL('image/jpeg', 0.7);
  } catch (e) { return null; }
}

// Tom 21.12. (Vorschlag 09 A+B+C): Meldungen je Ereignis einstellbar, mit Nachtruhe; mit Kamerabild und Knöpfen in der Meldung.
// Reihenfolge und „ab Werk“ nach Toms Wahl 2B (22.12.); dieselbe Liste steht im Sendedienst (dtc_push.py, EVENTS).
const AB_WERK = {complete: true, error: true, paused: true, erste_schicht: true, runout: true, fehlererkennung: true, stoss: true,
  gestartet: false, cancelled: false, offline: false, wartung: false};
export const EREIGNISSE = Object.keys(AB_WERK);
export function meldeEinst() {
  const d = {an: Object.assign({}, AB_WERK), ruhe: false, von: '22:00', bis: '07:00'};
  let e = {};
  try { e = JSON.parse(localStorage.getItem('dtc_control_meldeeinst') || '{}'); } catch (x) { /* */ }
  // Schalter von vor 1.4 stammen von den alten Vorgaben (Pause aus): einmal auf Toms Wahl setzen
  const an = e.an && 'gestartet' in e.an ? e.an : {};
  return Object.assign(d, e, {an: Object.assign(d.an, an)});
}
// Schickt der Drucker die Meldungen selbst (Web-Push)? Dann meldet die offene App nichts doppelt.
export function pushAktiv() {
  const g = loadConn().geraet;
  return !!g && !!g.push && 'Notification' in window && Notification.permission === 'granted';
}
export function nachtruhe(e = meldeEinst(), jetzt = new Date()) {
  if (!e.ruhe) return false;
  const m = s => { const [a, b] = String(s).split(':').map(Number); return a * 60 + (b || 0); };
  const n = jetzt.getHours() * 60 + jetzt.getMinutes(), v = m(e.von), b = m(e.bis);
  return v <= b ? n >= v && n < b : n >= v || n < b;
}
// Meldung über die App selbst (Benachrichtigung, sonst Hinweis unten)
export async function melden(titel, text, tag, {bild = null, knoepfe = false} = {}) {
  if (localStorage.getItem('dtc_control_meldungen') === 'aus') return;
  const e = meldeEinst();
  if (tag && tag !== 'test' && e.an[tag] === false) return;                       // dieses Ereignis ist abgeschaltet
  const ruhe = tag !== 'test' && tag !== 'error' && nachtruhe(e);                  // Fehler kommen auch in der Nachtruhe
  window.dispatchEvent(new CustomEvent('dtc-meldung', {detail: {titel, text, tag, ruhe, bild: !!bild}}));   // für Tests und die APK-Brücke
  if (ruhe) return;
  const vomDrucker = tag !== 'offline' && pushAktiv();        // „nicht erreichbar“ kann ein ausgeschalteter Drucker nicht schicken
  if (vomDrucker || !('Notification' in window) || Notification.permission !== 'granted') { toast(`${titel}: ${text}`); return; }
  const reg = await navigator.serviceWorker?.getRegistration();
  const opt = {body: text, tag: tag || titel, icon: 'icons/icon-192.png', badge: 'icons/icon-192.png', renotify: true,
    data: {base: app.mr ? app.mr.base : ''}};
  if (bild) opt.image = bild;                                                       // Android zeigt das Kamerabild groß in der Meldung
  if (knoepfe && reg) opt.actions = [{action: 'pause', title: t('knopf.pause')}, {action: 'oeffnen', title: t('knopf.oeffnen')}];
  if (reg) reg.showNotification(titel, opt); else new Notification(titel, opt);
}
// Android-Zurück-Taste: schließt zuerst Vollbild bzw. führt von einer Unterseite zum Drucker, statt die App zu verlassen.
// zurueckFuer(fn) merkt sich, was „Zurück“ tun soll; die Rückgabe meldet es wieder ab (wenn die Oberfläche selbst schließt).
const zurueck = [], wartet = [];
let ueberspringen = 0;
window.addEventListener('popstate', () => {
  if (ueberspringen) { if (!--ueberspringen) wartet.splice(0).forEach(f => f()); return; }
  const fn = zurueck.pop(); fn && fn();
});
export function zurueckFuer(fn) {
  zurueck.push(fn);
  let drin = false;
  // history.back() wirkt erst einen Moment später: sofort danach eingetragen, ginge „Zurück“ einen Schritt zu weit
  // (Fehlerfenster zu und gleich das nächste Fenster auf führte aus der App hinaus).
  const eintragen = () => { if (zurueck.includes(fn)) { history.pushState({dtc: zurueck.length}, ''); drin = true; } };
  if (ueberspringen) wartet.push(eintragen); else eintragen();
  return () => { const i = zurueck.indexOf(fn); if (i >= 0) { zurueck.splice(i, 1); if (drin) { ueberspringen++; history.back(); } } };
}
// Seitenwechsel aus einem Modul heraus
export function gehe(id) { window.dispatchEvent(new CustomEvent('dtc-gehe', {detail: id})); }
