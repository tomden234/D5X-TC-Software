// DTC Control - Brücke zur Android-APK (Capacitor). In der PWA tut diese Datei nichts.
// In der APK: Meldungen als echte Android-Benachrichtigung und eine Dauer-Benachrichtigung
// mit Fortschrittsbalken und Restzeit (Vordergrund-Dienst, läuft weiter, wenn die App im Hintergrund ist).
// Einbinden: in index.html nach app.js  <script type="module" src="capacitor/native-bruecke.js"></script>
// (der Build-Schritt "npm run www" kopiert die Datei mit; siehe BAUANLEITUNG_APK.md).
const Cap = window.Capacitor;
if (Cap && Cap.isNativePlatform && Cap.isNativePlatform()) {
  const {LocalNotifications, ForegroundService} = Cap.Plugins;
  let id = 100;
  LocalNotifications.requestPermissions().catch(() => null);
  window.addEventListener('dtc-meldung', e => {
    LocalNotifications.schedule({notifications: [{id: ++id, title: e.detail.titel, body: e.detail.text || '', smallIcon: 'ic_stat_dtc'}]}).catch(() => null);
  });
  // Dauer-Benachrichtigung: alle 10 s aus dem Status der App
  let an = false;
  setInterval(async () => {
    const core = await import('../js/core.js');
    const l = core.lage();
    if (l.drucken || l.pause) {
      const body = `${Math.floor(l.p * 100)} % · ${isFinite(l.rest) ? core.t('status.noch', {zeit: core.dauer(l.rest)}) : ''}`;
      const opt = {id: 1, title: `DTC (5X) · ${core.t('zustand.' + l.zustand)}`, body, smallIcon: 'ic_stat_dtc',
                   progress: {max: 100, progress: Math.floor(l.p * 100), indeterminate: false}};
      await (an ? ForegroundService.updateForegroundService(opt) : ForegroundService.startForegroundService(opt)).catch(() => null);
      an = true;
    } else if (an) { await ForegroundService.stopForegroundService().catch(() => null); an = false; }
  }, 10000);
}
