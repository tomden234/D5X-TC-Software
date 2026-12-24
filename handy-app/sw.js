// DTC Control – Service Worker: App-Hülle offline aus dem Speicher, Drucker-Daten immer frisch.
const CACHE = 'dtc-control-1.7.0';
const SHELL = ['./', 'index.html', 'css/app.css', 'js/app.js', 'js/core.js', 'js/api.js', 'js/i18n.js',
  'js/modules/uebersicht.js', 'js/modules/kamera.js', 'js/modules/werkzeuge.js', 'js/modules/dateien.js',
  'js/modules/verlauf.js', 'js/modules/mehr.js', 'js/modules/wartung.js', 'js/stand.js', 'js/push.js', 'js/fehlerfenster.js', 'js/flug.js', 'js/rettung.js', 'js/png2plot.js', 'js/modules/zeitleiste.js', 'js/modules/zeichnen.js', 'lang/de.json', 'lang/en.json', 'icons/logo.svg', 'icons/icon-192.png',
  'icons/icon-512.png', 'manifest.webmanifest'];
// B6 (Tom 22.12.): die App startet sofort aus dem Speicher, auch wenn der Drucker langsam oder weg ist. Neue Versionen
// holt sie nebenbei (alle Dateien zusammen oder keine) und zeigt sie beim nächsten Öffnen.
const holen = () => Promise.all(SHELL.map(p => fetch(p, {cache: 'no-cache'}))).then(rs => {
  if (!rs.every(r => r.ok)) throw new Error('unvollständig');
  return caches.open(CACHE).then(c => Promise.all(SHELL.map((p, i) => c.put(p, rs[i]))));
});
self.addEventListener('install', e => e.waitUntil(holen().then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))
  .then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url), wurzel = new URL('./', location.href);
  if (e.request.method !== 'GET' || u.origin !== location.origin || !u.pathname.startsWith(wurzel.pathname)) return;
  const rest = u.pathname.slice(wurzel.pathname.length);
  if (!SHELL.includes(rest === '' ? './' : rest)) return;
  if (e.request.mode === 'navigate') e.waitUntil(new Promise(r => setTimeout(r, 4000)).then(holen).catch(() => null));
  e.respondWith(caches.match(e.request, {ignoreSearch: true}).then(r => r || fetch(e.request)));
});
// Meldung vom Drucker (Web-Push, Paket S, 1B): Titel, Grund, Kamerabild, zwei Knöpfe. Inhalt baut dtc_push.py.
const KNOPF = {weiter: 'Weiter', pause: 'Pause'};
// Das Bild liegt beim Drucker. Ist er gerade nicht erreichbar (Tailscale aus), kommt die Meldung ohne Bild statt später.
const bildHolen = pfad => fetch(new URL(pfad, location.origin), {signal: AbortSignal.timeout(2500)}).then(async r => {
  if (!r.ok) return null;
  const b = new Uint8Array(await r.arrayBuffer());
  let s = '';
  for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192));
  return 'data:image/jpeg;base64,' + btoa(s);
}).catch(() => null);
self.addEventListener('push', e => e.waitUntil((async () => {
  let m = {};
  try { m = e.data.json(); } catch (x) { /* leere Meldung: trotzdem etwas zeigen, der Browser verlangt es */ }
  const opt = {body: m.text || '', tag: m.tag || 'dtc', renotify: true, icon: 'icons/icon-192.png', badge: 'icons/icon-192.png',
    timestamp: (m.zeit || Date.now() / 1000) * 1000, data: {code: m.code || ''},
    actions: [...(KNOPF[m.knopf] ? [{action: m.knopf, title: KNOPF[m.knopf]}] : []), {action: 'oeffnen', title: 'Öffnen'}]};
  const bild = m.bild ? await bildHolen(m.bild) : null;
  if (bild) opt.image = bild;
  await self.registration.showNotification(m.titel || 'DTC (5X)', opt);
})()));
const oeffnen = () => self.clients.matchAll({type: 'window'}).then(cs => cs.length ? cs[0].focus() : self.clients.openWindow('./')).catch(() => null);
// „Weiter“ und „Pause“ in der Meldung: Der Drucker prüft den Code der Meldung. Was er antwortet, steht danach in einer neuen
// Meldung; ist er nicht erreichbar, steht das dort auch.
async function ausfuehren(code, tag) {
  let ok = false, text = 'Der Drucker ist nicht erreichbar. Ist Tailscale an?';
  try {
    const r = await fetch(new URL('/instant/push/aktion', location.origin), {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({code}), signal: AbortSignal.timeout(10000)});
    const j = await r.json();
    ok = r.ok; text = ok ? j.text : j.fehler || text;
  } catch (x) { /* Text steht schon */ }
  await self.registration.showNotification(ok ? 'Erledigt' : 'Nicht ausgeführt', {body: text, tag, silent: ok, renotify: !ok,
    icon: 'icons/icon-192.png', badge: 'icons/icon-192.png', data: {}, actions: [{action: 'oeffnen', title: 'Öffnen'}]});
}
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const base = (e.notification.data && e.notification.data.base) || '';
  const code = e.notification.data && e.notification.data.code;
  if (KNOPF[e.action] && code) { e.waitUntil(ausfuehren(code, e.notification.tag)); return; }
  if (e.action === 'pause' && base) {      // Knopf „Pause“ direkt in der Meldung (Tom 21.12., Vorschlag 09 C): Sofort-Weg, sonst normal
    e.waitUntil(fetch(base + '/instant/hold?on=1', {method: 'POST'}).then(r => r.ok ? r : fetch(base + '/printer/print/pause', {method: 'POST'}))
      .catch(() => null).then(oeffnen));
    return;
  }
  e.waitUntil(oeffnen());
});
