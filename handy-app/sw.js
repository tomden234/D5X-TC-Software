// DTC Control – Service Worker: App-Hülle offline aus dem Speicher, Drucker-Daten immer frisch.
const CACHE = 'dtc-control-1.3.1';
const SHELL = ['./', 'index.html', 'css/app.css', 'js/app.js', 'js/core.js', 'js/api.js', 'js/i18n.js',
  'js/modules/uebersicht.js', 'js/modules/kamera.js', 'js/modules/werkzeuge.js', 'js/modules/dateien.js',
  'js/modules/verlauf.js', 'js/modules/mehr.js', 'js/modules/wartung.js', 'js/stand.js', 'js/png2plot.js', 'js/modules/zeitleiste.js', 'js/modules/zeichnen.js', 'lang/de.json', 'lang/en.json', 'icons/logo.svg', 'icons/icon-192.png',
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
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const base = (e.notification.data && e.notification.data.base) || '';
  const oeffnen = () => self.clients.matchAll({type: 'window'}).then(cs => cs.length ? cs[0].focus() : self.clients.openWindow('./'));
  if (e.action === 'pause' && base) {      // Knopf „Pause“ direkt in der Meldung (Tom 21.12., Vorschlag 09 C): Sofort-Weg, sonst normal
    e.waitUntil(fetch(base + '/instant/hold?on=1', {method: 'POST'}).then(r => r.ok ? r : fetch(base + '/printer/print/pause', {method: 'POST'}))
      .catch(() => null).then(oeffnen));
    return;
  }
  e.waitUntil(oeffnen());
});
