// DTC Control – Moonraker-Anbindung (HTTP + WebSocket JSON-RPC). Nur Moonraker-Standard-API,
// damit dieselbe App am Phantom-Drucker (Twin) und am echten Drucker läuft.
import {t} from './i18n.js';
const LS = 'dtc_control_verbindung';

export function loadConn() {
  try { return JSON.parse(localStorage.getItem(LS)) || {}; } catch (e) { return {}; }
}
export function saveConn(c) { localStorage.setItem(LS, JSON.stringify(c)); }

export class Moonraker extends EventTarget {
  constructor(conn) {
    super();
    this.conn = conn;                       // {base, refresh, user}
    this.base = (conn.base || location.origin).replace(/\/+$/, '');
    this.token = null;                      // JWT (nur wenn Moonraker Anmeldung verlangt)
    this.ws = null; this.id = 0; this.wait = new Map();
    this.status = {}; this.online = false; this.retry = 1000; this.subs = null; this.pausiertUm = 0;
  }

  stop() { this.stopped = true; if (this.ws) this.ws.close(); }    // vor neuer Anmeldung: diese Verbindung endgültig beenden
  url(p) { return this.base + p; }
  headers(json) {
    const h = json ? {'Content-Type': 'application/json'} : {};
    if (this.token) h.Authorization = 'Bearer ' + this.token;
    return h;
  }

  async http(method, path, body) {
    let r = await fetch(this.url(path), {method, headers: this.headers(body !== undefined), body: body !== undefined ? JSON.stringify(body) : undefined});
    if (r.status === 401 && this.conn.refresh && await this.refresh()) {
      r = await fetch(this.url(path), {method, headers: this.headers(body !== undefined), body: body !== undefined ? JSON.stringify(body) : undefined});
    }
    if (r.status === 401) { this.dispatchEvent(new Event('login')); throw new Error('login'); }
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Object.assign(new Error((j.error && j.error.message) || j.detail || ('HTTP ' + r.status)), {status: r.status});
    return j.result !== undefined ? j.result : j;
  }
  get(p) { return this.http('GET', p); }
  post(p, b) { return this.http('POST', p, b); }

  // Anmeldung: einmal Benutzer/Passwort, danach nur noch das gemerkte Refresh-Token (kein PIN).
  async login(user, pass) {
    const r = await fetch(this.url('/access/login'), {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({username: user, password: pass, source: 'moonraker'})});
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error((j.error && j.error.message) || t('fehler.anmeldung'));
    this.token = j.result.token; this.conn.refresh = j.result.refresh_token; this.conn.user = user;
    saveConn(this.conn);
  }
  async refresh() {
    try {
      const r = await fetch(this.url('/access/refresh_jwt'), {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({refresh_token: this.conn.refresh})});
      if (!r.ok) return await this.neuAnmelden();
      this.token = (await r.json()).result.token; return true;
    } catch (e) { return false; }
  }
  // Per QR-Code verbundenes Handy: eigenes Konto, meldet sich nach Ablauf (90 Tage) von selbst neu an
  async neuAnmelden() {
    if (!this.conn.geraet) return false;
    await this.login(this.conn.user, this.conn.geraet.pass);
    return true;
  }

  // WebSocket: Status-Abo, automatisch neu verbinden
  async connect() {
    let q = '';
    if (this.conn.refresh) {
      if (!this.token) await this.refresh();
      try { q = '?token=' + encodeURIComponent(await this.get('/access/oneshot_token')); } catch (e) { q = ''; }
    }
    if (this.stopped) return;
    let ws;
    try { ws = new WebSocket(this.base.replace(/^http/, 'ws') + '/websocket' + q); }
    catch (e) { setTimeout(() => this.connect(), this.retry); this.retry = Math.min(this.retry * 2, 15000); return; }   // ungültige Adresse: später neu
    this.ws = ws;
    ws.onopen = async () => {
      this.retry = 1000;
      try {
        // B6 (Tom 22.12.): alles gleichzeitig. Die zuletzt abonnierten Objekte werden sofort wieder abonniert,
        // die Objektliste prüft nebenbei, ob sich am Drucker etwas geändert hat.
        const merk = 'dtc_control_objekte:' + this.base;
        let alt = null;
        try { alt = JSON.parse(localStorage.getItem(merk) || 'null'); } catch (e) { /* */ }
        this.rpc('server.connection.identify', {client_name: 'DTC Control', version: '1.0', type: 'mobile', url: 'https://dtc.local'}).catch(() => null);
        const liste = this.rpc('printer.objects.list');
        let r = alt ? await this.rpc('printer.objects.subscribe', {objects: alt}).catch(() => null) : null;
        this.subs = pickObjects((await liste).objects || []);
        if (!r || JSON.stringify(this.subs) !== JSON.stringify(alt)) r = await this.rpc('printer.objects.subscribe', {objects: this.subs});
        localStorage.setItem(merk, JSON.stringify(this.subs));
        this.status = r.status || {};
        this.setOnline(true);
        this.emit('status', this.status);
        this.wachen();
      } catch (e) { this.setOnline(false); ws.close(); }
    };
    ws.onmessage = (ev) => {
      let m; try { m = JSON.parse(ev.data); } catch (e) { return; }
      if (m.id !== undefined && this.wait.has(m.id)) {
        const w = this.wait.get(m.id); this.wait.delete(m.id);
        m.error ? w.rej(new Error(m.error.message)) : w.res(m.result);
      } else if (m.method === 'notify_status_update') {
        const d = m.params[0];
        for (const k in d) this.status[k] = Object.assign(this.status[k] || {}, d[k]);
        this.emit('status', this.status);
      } else if (m.method === 'notify_gcode_response') {
        this.emit('gcode', m.params[0]);
      } else if (m.method === 'notify_klippy_disconnected' || m.method === 'notify_klippy_shutdown') {
        // Klipper weg: sonst stünde der letzte Zustand („druckt“) einfach weiter da
        const state = m.method === 'notify_klippy_shutdown' ? 'shutdown' : 'disconnected';
        this.status.webhooks = {state, state_message: t('zustand.' + state)};
        this.emit('status', this.status);
      } else if (m.method === 'notify_klippy_ready') {
        ws.close();                 // nach FIRMWARE_RESTART (z. B. nach NOT-AUS) neu abonnieren, sonst bleibt der Status stehen
      } else if (m.method === 'notify_job_queue_changed') {
        this.emit('queue', m.params[0]);
      } else if (m.method === 'notify_d5x_alert') {
        this.emit('alert', m.params[0] || {});            // Meldung eines Makros (d5x_komfort)
      } else if (m.method === 'notify_d5x_flug_gespeichert') {
        this.emit('flug', m.params[0] || {});             // Flugschreiber hat gespeichert (d5x_flug)
      } else if (m.method === 'notify_history_changed') {
        this.emit('history', m.params[0]);
      } else if (m.method === 'notify_filelist_changed') {
        if (((m.params[0] || {}).item || {}).root === 'gcodes') this.emit('files');
      }
    };
    ws.onclose = () => {
      clearInterval(this.pingT);
      if (this.stopped) return;                 // abgemeldet: kein Neuversuch, sonst löst jeder Versuch die Anmeldeseite erneut aus
      this.setOnline(false);
      for (const w of this.wait.values()) w.rej(new Error(t('fehler.getrennt')));
      this.wait.clear();
      setTimeout(() => this.connect(), this.retry);
      this.retry = Math.min(this.retry * 2, 15000);
    };
  }
  rpc(method, params) {
    return new Promise((res, rej) => {
      if (!this.ws || this.ws.readyState !== 1) return rej(new Error(t('fehler.nicht_verbunden')));
      const id = ++this.id; this.wait.set(id, {res, rej});
      this.ws.send(JSON.stringify({jsonrpc: '2.0', method, params: params || {}, id}));
      setTimeout(() => { if (this.wait.has(id)) { this.wait.delete(id); rej(new Error(t('fehler.keine_antwort'))); } }, 15000);
    });
  }
  setOnline(v) { if (this.online !== v) { this.online = v; this.emit('online', v); } }
  emit(type, detail) { this.dispatchEvent(new CustomEvent(type, {detail})); }

  // Lebenszeichen: eine halb offene Verbindung (Handy im Standby, WLAN gewechselt) meldet sich nicht ab, der letzte
  // Stand bliebe als „live“ stehen. Darum alle 10 s und beim Zurückkehren in die App nachfragen.
  wachen() {
    clearInterval(this.pingT); this.pingT = setInterval(() => this.pruefen(), 10000);
    this.wach = this.wach || (() => { if (!document.hidden) this.pruefen(); });   // dieselbe Funktion: nur einmal angemeldet
    document.addEventListener('visibilitychange', this.wach);
  }
  pruefen() {
    const ws = this.ws;
    if (this.stopped || !this.online || !ws || ws.readyState !== 1 || this.fragt === ws) return;
    this.fragt = ws;
    const tot = setTimeout(() => {              // keine Antwort: nicht auf das Schließen warten, das dauert bei totem Netz
      const zu = ws.onclose;
      if (ws !== this.ws || !zu) return;
      ws.onclose = ws.onmessage = null; ws.close(); zu();
    }, 8000);
    this.rpc('server.info').catch(() => null).then(() => { clearTimeout(tot); this.fragt = null; });
  }

  // Befehle: HTTP-Endpunkte von Moonraker (gehen auch, wenn das Abo gerade neu verbindet)
  gcode(script) { return this.post('/printer/gcode/script?script=' + encodeURIComponent(script)); }
  // Pause, Weiter und Stopp zuerst über den Sofort-Weg des Druckers (nginx /instant/ -> dtc_watch -> Klipper direkt):
  // der normale Moonraker-Befehl wartet hinter einem laufenden Makro (Start, Werkzeugwechsel, Heizen), oft Minuten.
  // Ohne Sofort-Weg (älterer Drucker, Phantom) wie bisher über Moonraker.
  async instant(path) {
    try {
      const r = await fetch(this.url('/instant/' + path), {method: 'POST', headers: this.headers()});
      return r.ok ? await r.json().catch(() => null) : null;
    } catch (e) { return null; }
  }
  async pause() { this.pausiertUm = Date.now(); const j = await this.instant('hold?on=1'); return j && j.hold ? j : this.post('/printer/print/pause'); }
  async resume() { await this.instant('hold?on=0'); return this.post('/printer/print/resume').catch(e => { if (!/not paused/i.test(e.message)) throw e; return {}; }); }
  async cancel() { const j = await this.instant('stop'); return j && j.stop ? j : this.post('/printer/print/cancel'); }
  emergencyStop() { return this.post('/printer/emergency_stop'); }
  start(filename) { return this.post('/printer/print/start?filename=' + encodeURIComponent(filename)); }
  // Warteschlange (Tom 22.12.: Druck während Druck stellt sich hinten an). null = am Drucker nicht eingerichtet.
  async queue() { try { return await this.get('/server/job_queue/status'); } catch (e) { if (e.status === 404) return null; throw e; } }
  queueAdd(filename) { return this.post('/server/job_queue/job?filenames=' + encodeURIComponent(filename)); }
  queueDelete(id) { return this.http('DELETE', '/server/job_queue/job?job_ids=' + encodeURIComponent(id)); }
  files() { return this.get('/server/files/list?root=gcodes'); }
  metadata(filename) { return this.get('/server/files/metadata?filename=' + encodeURIComponent(filename)); }
  history(limit = 50) { return this.get('/server/history/list?limit=' + limit + '&order=desc'); }
  webcams() { return this.get('/server/webcams/list'); }
  fileUrl(rel) { return this.url('/server/files/gcodes/' + rel.split('/').map(encodeURIComponent).join('/')); }
  tempStore() { return this.get('/server/temperature_store?include_monitors=false'); }
  totals() { return this.get('/server/history/totals'); }
  timelapses() { return this.get('/server/files/list?root=timelapse'); }
  timelapseUrl(rel) { return this.url('/server/files/timelapse/' + rel.split('/').map(encodeURIComponent).join('/')); }
  // kleine Einstellungen der App auf dem Drucker (Moonraker-Datenbank): gelten für alle Handys
  async dbGet(key, vorgabe) { try { return (await this.get('/server/database/item?namespace=dtc_control&key=' + encodeURIComponent(key))).value; } catch (e) { return vorgabe; } }
  dbSet(key, value) { return this.post('/server/database/item', {namespace: 'dtc_control', key, value}); }
  speed(pct) { return this.gcode('M220 S' + Math.round(pct)); }
  abs(u) { return !u ? '' : /^https?:/.test(u) ? u : this.url(u.startsWith('/') ? u : '/' + u); }
}

// Nur Objekte abonnieren, die der Drucker hat (Phantom und echter Drucker unterscheiden sich).
export function pickObjects(list) {
  const want = {
    print_stats: null, virtual_sdcard: ['progress', 'is_active', 'file_position'], display_status: null,
    toolhead: ['extruder', 'homed_axes', 'position'], gcode_move: ['speed_factor'], heater_bed: ['temperature', 'target', 'power'],
    pause_resume: null, webhooks: null, idle_timeout: ['state'], d5x_ace: null,
    d5x_resume: ['pending', 'rettung', 'rest'],
    d5x_kinematics: ['tool', 'tool_known'], save_variables: ['variables'], d5x_instant: ['hold'],
    'gcode_macro LICHT': null, 'gcode_macro _D5X_PAUSE_VARS': null, d5x_fehlererkennung: null, d5x_anstoss: null,
  };
  const out = {};
  for (const n of list) {
    if (n in want) out[n] = want[n];
    else if (/^extruder\d?$/.test(n)) out[n] = ['temperature', 'target', 'power'];
    else if (/^heater_generic /.test(n) || /^temperature_sensor /.test(n)) out[n] = ['temperature', 'target'];
    else if (/^output_pin (licht|light)/.test(n)) out[n] = ['value'];          // auch licht_dock / licht_ring / licht_decke
  }
  return out;
}
