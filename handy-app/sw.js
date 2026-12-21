// DTC Control – Service Worker: App-Hülle offline aus dem Speicher, Drucker-Daten immer frisch.
const CACHE = 'dtc-control-1.2.0';
const SHELL = ['./', 'index.html', 'css/app.css', 'js/app.js', 'js/core.js', 'js/api.js', 'js/i18n.js',
  'js/modules/uebersicht.js', 'js/modules/kamera.js', 'js/modules/werkzeuge.js', 'js/modules/dateien.js',
  'js/modules/verlauf.js', 'js/modules/mehr.js', 'js/modules/zeitleiste.js', 'js/modules/zeichnen.js', 'lang/de.json', 'lang/en.json', 'icons/logo.svg', 'icons/icon-192.png',
  'icons/icon-512.png', 'manifest.webmanifest'];
self.addEventListener('install', e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))
  .then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin || !SHELL.some(p => u.pathname.endsWith(p.replace('./', '/')))) return;
  // erst Netz (neue Version), sonst Speicher (Drucker aus / kein WLAN)
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const k = r.clone(); caches.open(CACHE).then(c => c.put(e.request, k)); } return r; })   // nur gute Antworten merken
    .catch(() => caches.match(e.request)));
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
