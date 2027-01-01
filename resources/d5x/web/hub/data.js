// D5XSlicer (DTC) - Druckerzentrale: printer data (state from the slicer plus own reads of the Moonraker API),
// derived values and the actions. Unknown values stay null and are shown as "–". License: AGPL-3.0.
(function () {
  "use strict";
  var H = window.H;
  var D = H.D = { hello: null, st: null, page: "uebersicht", gen: 0 };

  function reset() {
    D.gen++;
    D.extra = {}; D.objects = null; D.info = null; D.pinfo = null; D.sys = null; D.help = null;
    D.phCams = null; D.live = null; D.phJobs = null; D.watch = null; D.tiltCfg = null; D.tiltAsked = false;
    D.meta = {}; D.history = null; D.totals = null; D.histErr = null; D.files = null; D.filesErr = null;
    D.log = []; D.logErr = null; D.logSeen = 0; D.logClear = 0; D.local = [];
    D.temps = []; D.tempsSeeded = false;
    D.cal = { list: null, err: null, missing: false };
    D.lastPrint = null; D.lowSpool = {};
    for (var k in tasks) { tasks[k].last = 0; tasks[k].busy = false; tasks[k].off = 0; }
  }

  // ---------- options ----------
  D.opt = function (key, def) {
    var o = D.hello && D.hello.options, v = o ? o[key] : undefined;
    if (v === undefined || v === null || v === "") return def;
    if (typeof def === "boolean") return v === true || v === 1 || v === "1" || v === "true";
    return v;
  };
  D.setOpt = function (key, value) {
    if (typeof value === "boolean") value = value ? "1" : "0";
    if (D.hello) { D.hello.options = D.hello.options || {}; D.hello.options[key] = value; }
    H.send("set_option", { key: key, value: value });
    H.refresh();
  };

  // ---------- status ----------
  D.connected = function () { return !!(D.st && D.st.connected); };
  D.has = function (name) { return D.obj(name) !== null; };
  D.obj = function (name) {
    if (!D.connected()) return null;
    var a = D.extra[name], b = D.st.status ? D.st.status[name] : undefined, o = {}, k;
    if (!a && !b) return null;
    for (k in a || {}) o[k] = a[k];
    for (k in b || {}) o[k] = b[k];
    return Object.keys(o).length ? o : null;
  };
  D.val = function (name, field) { var o = D.obj(name); return o && o[field] !== undefined ? o[field] : null; };
  D.names = function (re) {
    var set = {};
    (D.objects || []).forEach(function (n) { if (re.test(n)) set[n] = 1; });
    Object.keys((D.st && D.st.status) || {}).forEach(function (n) { if (re.test(n) && D.obj(n)) set[n] = 1; }); // Moonraker answers {} for unknown objects
    return Object.keys(set).sort();
  };
  D.base = function () { return (D.st && D.st.base) || (D.hello && D.hello.base) || ""; };
  D.sim = function () {
    var i = D.info, p = D.pinfo;
    return D.connected() && !!(D.phCams || (i && i.d5x_simulation === true) || (i && (/mock|phantom|sim/i.test(i.moonraker_version || "") || (i.components || []).indexOf("mock") >= 0)) || (p && /d5x-mock|phantom/i.test(p.hostname || "")));
  };
  D.printerName = function () {
    var h = D.hello;
    if (D.st && D.st.name) return D.st.name;
    var p = h && (h.printers || []).filter(function (x) { return x.id === h.selected; })[0];
    return p ? p.name : "Kein Drucker";
  };
  D.klippy = function () { if (!D.connected()) return null; return D.st.klippy || D.val("webhooks", "state"); };
  D.klippyText = function () {
    var k = D.klippy();
    return !D.connected() ? "nicht verbunden" : k === "ready" ? "Klipper bereit" : k === "startup" ? "Klipper startet" : k === "shutdown" ? "Klipper angehalten (shutdown)" : k === "error" ? "Klipper-Fehler" : k === "disconnected" ? "Klipper nicht erreichbar" : "Klipper: unbekannt";
  };
  function live() { return D.sim() && D.live ? D.live : null; }
  D.printState = function () {
    var s = D.val("print_stats", "state"), l = live();
    if (l && s === "printing" && l.paused) return "paused";
    if (D.val("pause_resume", "is_paused") === true && s === "printing") return "paused";
    return s;
  };
  D.printing = function () { var s = D.printState(); return s === "printing" || s === "paused"; };
  D.stateText = function () {
    var s = D.printState();
    return { printing: "Druckt", paused: "Pausiert", standby: "Bereit", complete: "Fertig", cancelled: "Abgebrochen", error: "Fehler" }[s] || (s ? s : "Unbekannt");
  };
  D.stateTag = function () { var s = D.printState(); return { printing: "tag", paused: "tag warn", complete: "tag ok", error: "tag err", cancelled: "tag warn" }[s] || "tag gray"; };
  D.calRunning = function () { return D.val("d5x_tool_offsets", "running") === true; };
  // why a command to the printer is not possible now (null = possible)
  D.offline = function () {
    if (!D.connected()) return "Nicht mit dem Drucker verbunden";
    if (D.klippy() !== "ready") return "Klipper ist nicht bereit";
    return null;
  };
  D.locked = function () {
    var o = D.offline();
    if (o) return o;
    if (!D.printState()) return "Druckzustand noch unbekannt";
    if (D.printing()) return "Während des Drucks gesperrt";
    if (D.calRunning()) return "Eine Kalibrierung läuft";
    return null;
  };

  D.filename = function () { var f = D.val("print_stats", "filename"); return f || null; };
  D.metaNow = function () { var f = D.filename(); return f && D.meta[f] && D.meta[f] !== true ? D.meta[f] : null; };
  D.progress = function () {
    var s = D.printState(), l = live();
    if (!s || s === "standby") return null;
    var p = H.num(D.val("virtual_sdcard", "progress"));
    if (p === null) p = H.num(D.val("display_status", "progress"));
    if (p === null && l) p = H.num(l.progress);
    if (p === null && s === "complete") p = 1;
    return p === null ? null : Math.max(0, Math.min(1, p));
  };
  D.elapsed = function () {
    var e = H.num(D.val("print_stats", "print_duration")), l = live();
    if (!D.printState() || D.printState() === "standby") return null;
    if (e === null && l) e = H.num(l.t);
    return e;
  };
  // remaining time without (raw) and with the skipped parts taken off (share estimated in objects.js)
  D.remaining = function () {
    var r = D.remainingRaw();
    return r === null || !D.skipShare ? r : r * (1 - D.skipShare());
  };
  D.remainingRaw = function () {
    if (!D.printing()) return null;
    var l = live(), p = D.progress(), m = D.metaNow();
    if (l && H.num(l.remaining_s) !== null) return l.remaining_s;
    if (m && H.num(m.estimated_time) !== null && p !== null) return m.estimated_time * (1 - p);
    var e = D.elapsed();
    if (e !== null && p !== null && p > 0.02) return e / p * (1 - p);
    return null;
  };
  D.finishAt = function () {
    var r = D.remaining(), l = live();
    if (!(r >= 1) || D.printState() === "paused") return null;
    if (l && H.num(l.time_scale)) r = r / l.time_scale;
    return new Date(Date.now() + r * 1000);
  };
  D.layer = function () {
    var info = D.val("print_stats", "info") || {}, m = D.metaNow();
    var c = H.num(info.current_layer), t = H.num(info.total_layer);
    if (t === null && m) t = H.num(m.layer_count);
    return { cur: c, total: t };
  };
  D.position = function () {
    // Klipper's motion report comes in on the printer connection. The Twin's
    // separately polled position can lag behind it during a move.
    var p = D.val("motion_report", "live_position");
    var l = live();
    if (!p && l && D.printing() && l.tcp) p = [l.tcp[0], l.tcp[1], l.tcp[2]];
    if (!p) p = D.val("toolhead", "position");
    return Array.isArray(p) && H.num(p[0]) !== null ? p : null;
  };
  D.homed = function () { var h = D.val("toolhead", "homed_axes"); return h === null ? null : /x/i.test(h) && /y/i.test(h) && /z/i.test(h); };
  D.nozzleDocks = [0, 1, 2, 3, 4, 5, 6, 7];
  // Klipper counts the pen as tool 8 (no T number); it is never heated
  D.toolName = function (t) { return t === 8 ? "Stift" : "T" + t; };
  // tool on the head: 0..7, 8 = pen, -1 = empty, null = unknown
  D.activeTool = function () {
    var known = D.val("d5x_kinematics", "tool_known");
    var saved = D.val("save_variables", "variables") || {};
    if (known === false) return null;
    if (H.num(saved.dx_tool_docked) === 1) return -1;
    var t = H.num(D.val("d5x_kinematics", "tool"));
    if (t !== null) return t;
    var l = live();
    if (l && l.follow && H.num(l.tool) !== null) return l.tool;
    var m = /^extruder(\d?)$/.exec(D.val("toolhead", "extruder") || "");
    return m ? Number(m[1] || 0) : null;
  };
  D.tool = function (i) {
    var list = (D.st && D.st.tools) || [], t = null;
    for (var k = 0; k < list.length; k++) if (list[k] && list[k].index === i) t = list[k];
    t = t || {};
    return { index: i, colour: H.colour(t.colour), type: t.type || null, preset: t.preset || null, nozzle: H.num(t.nozzle), remainingG: H.num(t.remainingG) };
  };
  D.toolsKey = function () { return D.nozzleDocks.map(D.tool); };
  D.heaterName = function (key) {
    if (key === "bedI") return "heater_bed";
    if (key === "bedA") return "heater_generic bed_outer";
    if (key === "cham") return "heater_generic chamber";
    var t = key === "noz" ? D.activeTool() : Number(key);
    if (D.nozzleDocks.indexOf(t) < 0) return null;
    // A4 (Tom 22.12.): the DTC has ONE head heater [extruder] (INDX); it belongs to the tool in the head. Before, tool N
    // read "extruderN", which the real printer does not have: no temperature unless T0 was in the head.
    if (D.names(/^extruder\d$/).length === 0) return t === D.activeTool() ? "extruder" : null;
    return t === 0 ? "extruder" : "extruder" + t;
  };
  D.heater = function (key) {
    var n = D.heaterName(key), o = n ? D.obj(n) : null;
    return { name: n, temp: o ? H.num(o.temperature) : null, target: o ? H.num(o.target) : null, present: !!o };
  };
  D.maxTemp = function (key) {
    if (key === "bedI" || key === "bedA") return 120;
    if (key === "cham") { var m = H.num(D.val("d5x_kinematics", "chamber_temp_max")); return m === null ? 55 : m; }
    return 300;
  };
  D.station = function () {
    var v = D.val("save_variables", "variables") || {}, s = D.st && D.st.station;
    var count = H.num(v.d5x_station_count), limit = H.num(v.d5x_station_limit);
    if (count === null && s) count = H.num(s.count);
    if (limit === null && s) limit = H.num(s.limit);
    if (count !== null && count < 0) count = null;
    if (limit === null && count !== null) limit = 10000;
    return { count: count, limit: limit };
  };
  // lights and chamber fan only if the printer reports them
  D.lights = function () { return D.names(/^output_pin light/i); };
  D.lightOn = function () { return D.lights().some(function (n) { return H.num(D.val(n, "value")) > 0; }); };
  D.chamberFan = function () { return D.names(/^(fan_generic|temperature_fan) .*(chamber|kammer|filter)/i).filter(function (n) { return /^fan_generic/.test(n); })[0] || null; };
  D.boxSensors = function () { return D.names(/^(temperature_sensor|aht10|aht20|htu21d|bme280|sht3x) .*(box|filament|dry|spool)/i); };

  D.thumbUrl = function (filename, meta) {
    var th = meta && meta.thumbnails;
    if (!th || !th.length || !D.base()) return null;
    var best = th.reduce(function (a, b) { return (b.width || 0) > (a.width || 0) ? b : a; });
    if (typeof best.relative_path !== "string") return null;
    var dir = filename.indexOf("/") >= 0 ? filename.slice(0, filename.lastIndexOf("/") + 1) : "";
    return D.base() + "/server/files/gcodes/" + (dir + best.relative_path).split("/").map(encodeURIComponent).join("/");
  };

  // ---------- cameras ----------
  D.camera = function (id) {
    var list = (D.st && D.st.webcams) || [], n = Number(id.slice(1)) - 1;
    var named = list.filter(function (w) { return new RegExp("(^|[^0-9a-z])" + id + "([^0-9]|$)", "i").test(w.name || ""); })[0];
    var anyNamed = list.some(function (w) { return /(^|[^0-9a-z])k[123]([^0-9]|$)/i.test(w.name || ""); });
    var w = named || (anyNamed ? null : list[n]);
    if (w && (w.stream_url || w.snapshot_url)) return { stream: w.stream_url || null, snapshot: w.snapshot_url || null, name: w.name };
    // the phantom has fixed camera routes even when it reports no webcam list
    if (D.sim() && D.phCams && D.base()) return { stream: D.base() + "/webcam/" + id + "/stream", snapshot: D.base() + "/webcam/" + id + "/snapshot", name: id };
    return null;
  };

  // ---------- console ----------
  D.logLines = function () {
    var all = D.log.concat(D.local).filter(function (l) { return l.time > D.logClear; });
    all.sort(function (a, b) { return a.time - b.time; });
    return all;
  };
  function lineKind(type, msg) {
    if (type === "command") return "cmd";
    if (/^\s*!!/.test(msg) || /\berror\b|\bfehler\b/i.test(msg)) return "err";
    if (/warn|achtung/i.test(msg)) return "wrn";
    if (/^(?:\/\/\s*)?probe at\s+-?[\d.]+\s*,\s*-?[\d.]+\s+is z=/i.test(msg)
        || /^\s*(?:B|T\d*):\s*-?[\d.]+\s*\//.test(msg)) return "measurement";
    return "info";
  }
  function localLine(msg, kind) { D.local.push({ time: Date.now() / 1000, message: msg, kind: kind }); if (D.local.length > 200) D.local.shift(); H.refresh(); }

  // ---------- commands ----------
  // read-only commands that need no question and are fine during a print
  D.harmless = function (script) { return script.split("\n").every(function (l) { return /^\s*(M105|M114|M115|M119|STATUS|HELP|GET_POSITION|QUERY_[A-Z0-9_]+|M117( .*)?)?\s*$/i.test(l); }); };
  D.gcode = function (script, okText) {
    // the console store of the printer shows the command itself; without it the page keeps its own list
    if (D.logErr || !D.log.length) localLine(script, "cmd");
    return H.request("POST", "/printer/gcode/script", { script: script }, 600000).then(function (r) {
      if (!r.ok) { H.toast("Befehl nicht ausgeführt: " + r.error, "error"); localLine("!! " + r.error, "err"); }
      else if (okText) H.toast(okText, "ok");
      tasks.log.last = 0; tasks.query.last = 0;
      return r.ok;
    });
  };
  // ask first, check the lock again after the answer, then send
  D.act = function (o) {
    var lock = o.lock || D.locked;
    var why = lock();
    if (why) { H.toast(why, "error"); return Promise.resolve(false); }
    var gen = D.gen;
    return H.dialog({ title: o.title, text: o.text, code: o.script, ok: o.ok || "Ausführen", danger: o.danger }).then(function (yes) {
      if (!yes) return false;
      var again = gen !== D.gen ? "Der Drucker wurde inzwischen gewechselt" : lock();
      if (again) { H.toast(again, "error"); return false; }
      if (o.run) return o.run();
      return D.gcode(o.script, o.done);
    });
  };
  D.post = function (path, body, okText) {
    return H.request("POST", path, body, 30000).then(function (r) {
      if (!r.ok) H.toast("Nicht ausgeführt: " + r.error, "error");
      else if (okText) H.toast(okText, "ok");
      tasks.query.last = 0; tasks.live.last = 0;
      return r.ok;
    });
  };
  D.setTemp = function (list, title) {
    var lines = [], text = [];
    for (var i = 0; i < list.length; i++) {
      var key = list[i][0], t = list[i][1], name = D.heaterName(key);
      if (!name) { H.toast("Kein Werkzeug im Kopf", "error"); return Promise.resolve(false); }
      if (!D.obj(name)) continue;
      var max = D.maxTemp(key);
      if (!H.isNum(t) || t < 0 || t > max) { H.toast("Solltemperatur muss zwischen 0 und " + max + " °C liegen", "error"); return Promise.resolve(false); }
      t = Math.round(t);
      lines.push("SET_HEATER_TEMPERATURE HEATER=" + name.replace(/^heater_generic /, "") + " TARGET=" + t);
      text.push(D.heaterLabel(key) + ": " + (t ? t + " °C" : "aus"));
    }
    if (!lines.length) { H.toast("Der Drucker meldet keine passende Heizung", "error"); return Promise.resolve(false); }
    return D.act({ title: title || "Temperatur setzen?", text: text.join("\n"), script: lines.join("\n"), ok: "Setzen", done: "Temperatur gesetzt" });
  };
  D.heaterLabel = function (key) {
    if (key === "bedI") return "Bett innen";
    if (key === "bedA") return "Bett außen";
    if (key === "cham") return "Kammer";
    if (key === "noz") { var t = D.activeTool(); return t === null || t < 0 || t === 8 ? "Düse" : "Düse T" + t; }
    return "Düse T" + key;
  };
  D.changeTool = function (t) {
    return D.act({ title: "Werkzeug T" + t + " holen?", text: "Der Drucker fährt zur Dock-Reihe, legt den Kopf ab und holt T" + t + ". Der Bauraum muss frei sein.", script: "T" + t, ok: "Holen",
      lock: function () { return D.locked() || (D.homed() === false ? "Erst referenzieren (G28)" : null); } });
  };
  D.homeAll = function () { return D.act({ title: "Alle Achsen referenzieren?", text: "Der Drucker fährt alle Wagen zu den Endschaltern. Der Bauraum muss frei sein.", script: "G28", ok: "Referenzieren" }); };
  D.selftest = function () { return D.act({ title: "Selbsttest starten?", text: "Der Kopf fährt im Kreis, Richtung der Türme, im Hub und an der Dock-Reihe entlang. Der Bauraum muss frei sein.", script: "DX_SELFTEST", ok: "Starten" }); };
  D.wipeLocked = function () { return D.locked() || (D.activeTool() === -1 ? "Erst ein Werkzeug holen" : null); };
  D.wipe = function () { return D.act({ title: "Wischen und spülen?", text: "Der Kopf fährt zur Reinigungsstation, spült Filament (Düse muss heiß sein) und wischt ab.", script: "DX_PRIME_STATION", ok: "Starten" }); };
  D.motorsOff = function () { return D.act({ title: "Motoren ausschalten?", text: "Die Achsen verlieren danach ihre Referenz.", script: "M84", ok: "Ausschalten" }); };
  D.emptied = function () { return D.act({ title: "Behälter geleert?", text: "Der Zähler der Prime-Station wird auf 0 gesetzt.", script: "DX_STATION_EMPTIED", ok: "Zähler zurücksetzen", lock: D.locked }); };
  D.pauseResume = function () {
    var paused = D.printState() === "paused";
    return D.act({ title: paused ? "Druck fortsetzen?" : "Druck pausieren?", text: paused ? "Der Drucker fährt zurück zum Teil und druckt weiter." : "Der Drucker hält an und parkt nach den Einstellungen der Pause.",
      ok: paused ? "Fortsetzen" : "Pausieren", lock: function () { return D.offline() || (D.printing() ? null : "Es läuft kein Druck"); },
      run: function () { return D.post("/printer/print/" + (paused ? "resume" : "pause"), undefined, paused ? "Druck wird fortgesetzt" : "Pause angefordert"); } });
  };
  D.cancelPrint = function () {
    return D.act({ title: "Druck abbrechen?", text: "Der laufende Auftrag „" + (D.filename() || "?") + "“ wird beendet. Er kann nicht fortgesetzt werden.", ok: "Druck abbrechen", danger: true,
      lock: function () { return D.offline() || (D.printing() ? null : "Es läuft kein Druck"); }, run: function () {
        // A running start macro (heating, homing, calibration) holds Klipper's G-code lock, so the stop waits behind it.
        // After 6 s the host is restarted instead: heaters go off, the job ends, the head stays where it is, homing works again.
        return H.request("POST", "/printer/print/cancel", undefined, 6000).then(function (r) {
          if (r.ok) { H.toast("Druck abgebrochen", "ok"); tasks.query.last = 0; tasks.live.last = 0; return true; }
          H.toast("Der Drucker steckt in einem Schritt fest. Notstopp: Klipper startet neu, Heizungen gehen aus.", "error");
          return H.request("POST", "/printer/restart", undefined, 8000).then(function (a) {
            H.toast(a.ok ? "Klipper startet neu (etwa 20 s). Danach geht Home wieder." : "Nicht ausgeführt: " + a.error, a.ok ? "ok" : "error");
            tasks.query.last = 0; tasks.live.last = 0; return a.ok;
          });
        });
      } });
  };
  D.startPrint = function (filename) {
    return D.act({ title: "Druck starten?", text: "Datei auf dem Drucker: " + filename + "\nDer Drucker heizt und fährt. Das Druckbett muss frei sein.", ok: "Drucken",
      run: function () { return D.post("/printer/print/start", { filename: filename }, "Druck gestartet"); } });
  };
  D.unqueue = function (job) {
    return D.act({ title: "Aus der Warteschlange löschen?", text: job.filename + "\nDie Datei bleibt auf dem Drucker.", ok: "Löschen", lock: D.offline,   // removing a waiting job moves nothing, so also while printing
      run: function () {
        return H.request("DELETE", "/server/job_queue/job?job_ids=" + encodeURIComponent(job.job_id)).then(function (r) {
          H.toast(r.ok ? "Aus der Warteschlange gelöscht" : "Nicht ausgeführt: " + r.error, r.ok ? "ok" : "error");
          tasks.queue.last = 0; return r.ok;
        });
      } });
  };
  D.startQueued = function () {
    return D.act({ title: "Nächsten Druck starten?", text: "Das Druckbett muss frei sein: das fertige Teil vorher abnehmen.", ok: "Starten",
      run: function () { return D.post("/server/job_queue/start", undefined, "Nächster Druck wird gestartet"); } });
  };
  D.emergency = function () {
    return H.dialog({ title: "NOT-AUS auslösen?", text: "Der Drucker hält sofort an, Heizungen und Motoren werden abgeschaltet. Danach ist ein Firmware-Neustart nötig.", ok: "NOT-AUS jetzt", danger: true, focusOk: true }).then(function (yes) {
      if (yes) D.post("/printer/emergency_stop", undefined, "Not-Aus gesendet");
    });
  };
  D.firmwareRestart = function () {
    return H.dialog({ title: "Firmware neu starten?", text: "Klipper und die Boards starten neu. Danach muss neu referenziert werden.", ok: "Neu starten" }).then(function (yes) {
      if (yes) D.post("/printer/firmware_restart", undefined, "Firmware-Neustart gesendet");
    });
  };
  // Tom 22.12.: one light button, everything on or off; the same macro LICHT as twin and app, brightness of scene
  // "normal" (DX_LIGHT_SCENE). Without the macro (other printers) the pins are set directly.
  var LIGHT_ON = { "output_pin light_station": 0.2, "output_pin light_cam_k1": 0.2, "output_pin light_cam_k2": 0.2 };
  function hasLichtMacro() { return (D.objects || []).indexOf("gcode_macro LICHT") >= 0; }
  D.toggleLight = function () {
    var on = D.lightOn(), names = D.lights();
    if (D.offline() || !names.length) return;
    if (hasLichtMacro()) { D.gcode(on ? "LICHT WERT=0" : "LICHT", on ? "Licht aus" : "Licht an"); return; }
    D.gcode(names.map(function (n) {
      return "SET_PIN PIN=" + n.replace(/^output_pin /, "") + " VALUE=" + (on ? 0 : LIGHT_ON[n] || 0.6);
    }).join("\n"), on ? "Licht aus" : "Licht an");
  };
  D.setFan = function (pct) {
    var n = D.chamberFan();
    if (D.offline() || !n) return Promise.resolve(false);
    return D.gcode("SET_FAN_SPEED FAN=" + n.replace(/^fan_generic /, "") + " SPEED=" + (pct / 100).toFixed(2), "Kammerlüfter " + pct + " %");
  };
  D.open = function (what, tool) { var d = { what: what }; if (tool !== undefined) d.tool = tool; H.send("open", d); };

  // ---------- polling ----------
  function onPage() { return Array.prototype.indexOf.call(arguments, D.page) >= 0; }
  function get(path, task, gen, fn) {
    return H.request("GET", path).then(function (r) { if (gen === D.gen) fn(r); });
  }
  var tasks = {
    // who is on the other end
    info: { every: function () { return D.info ? 30000 : 3000; }, run: function (g) {
      return Promise.all([
        get("/server/info", this, g, function (r) { if (r.ok) D.info = r.result; }),
        get("/printer/info", this, g, function (r) { if (r.ok) D.pinfo = r.result; }),
        get("/printer/objects/list", this, g, function (r) { if (r.ok && r.result && r.result.objects) D.objects = r.result.objects; })
      ]);
    } },
    once: { every: function () { return D.sys === null ? 20000 : 0; }, run: function (g) {
      return Promise.all([
        get("/machine/system_info", this, g, function (r) { D.sys = r.ok && r.result ? (r.result.system_info || r.result) : false; }),
        get("/printer/gcode/help", this, g, function (r) { D.help = r.ok && r.result ? r.result : false; })
      ]);
    } },
    phcams: { every: function () { return D.phCams === null ? 5000 : 0; }, run: function (g) {
      return get("/phantom/cameras", this, g, function (r) { if (r.ok) D.phCams = Array.isArray(r.result) ? r.result : false; else if (r.status === 404) D.phCams = false; });
    } },
    query: { every: function () { return 1000; }, run: function (g) {
      if (!D.objects) return null;
      var want = /^(webhooks|print_stats|virtual_sdcard|display_status|pause_resume|toolhead|motion_report|gcode_move|exclude_object|d5x_kinematics|d5x_tool_offsets|d5x_calibration|d5x_fehlererkennung|save_variables|heater_bed|extruder\d?|heater_generic .*|fan|fan_generic .*|output_pin light.*|temperature_sensor .*|(aht10|aht20|htu21d|bme280|sht3x) .*)$/i;
      var objects = {};
      D.objects.forEach(function (n) { if (want.test(n)) objects[n] = null; });
      return H.request("POST", "/printer/objects/query", { objects: objects }, 4000).then(function (r) { if (g === D.gen && r.ok && r.result && r.result.status) D.extra = r.result.status; });
    } },
    live: { every: function () { return D.sim() ? 1000 : 0; }, run: function (g) {
      return get("/phantom/live", this, g, function (r) { D.live = r.ok && r.result && r.result.state ? r.result : null; });
    } },
    watch: { every: function () { return !D.sim() ? 0 : D.watch === false ? 30000 : 2000; }, run: function (g) {
      return get("/phantom/watch", this, g, function (r) {
        var w = r.ok && r.result ? (r.result.obico ? r.result : r.result.result) : null;
        if (w && w.obico) D.watch = w; else if (r.status === 404) D.watch = false;
      });
    } },
    tiltcfg: { every: function () { return D.sim() || D.tiltAsked || !D.has("d5x_kinematics") ? 0 : 5000; }, run: function (g) {
      return get("/printer/objects/query?configfile=settings", this, g, function (r) {
        var c = r.ok && r.result && r.result.status && r.result.status.configfile;
        if (r.ok) { D.tiltAsked = true; D.tiltCfg = (c && c.settings && c.settings.d5x_kinematics) || null; }
      });
    } },
    tempstore: { every: function () { return D.tempsSeeded ? 0 : 5000; }, run: function (g) {
      if (!D.objects) return null;
      return get("/server/temperature_store", this, g, function (r) { if (r.ok && r.result) { seedTemps(r.result); D.tempsSeeded = true; } else if (r.status === 404) D.tempsSeeded = true; });
    } },
    meta: { every: function () { var f = D.filename(); return f && D.meta[f] === undefined ? 2000 : 0; }, run: function (g) {
      var f = D.filename();
      D.meta[f] = true;
      return get("/server/files/metadata?filename=" + encodeURIComponent(f), this, g, function (r) { D.meta[f] = r.ok && r.result ? r.result : false; });
    } },
    log: { every: function () { return D.logErr === 404 ? 30000 : onPage("konsole") ? 1200 : 4000; }, run: function (g) {
      return get("/server/gcode_store?count=200", this, g, function (r) {
        if (r.ok && r.result && r.result.gcode_store) {
          D.logErr = null;
          D.log = r.result.gcode_store.map(function (e) { var m = String(e.message || ""); return { time: H.num(e.time) || 0, message: m, kind: lineKind(e.type, m) }; });
          if (!D.logSeen) D.logSeen = D.log.length ? D.log[D.log.length - 1].time : 1;
        } else D.logErr = r.status || -1;
      });
    } },
    history: { every: function () { return onPage("verlauf") ? 10000 : D.history === null ? 30000 : 0; }, run: function (g) {
      return Promise.all([
        get("/server/history/list?limit=50&order=desc", this, g, function (r) { if (r.ok && r.result && r.result.jobs) { D.history = r.result.jobs; D.histErr = null; } else D.histErr = r.status || -1; }),
        get("/server/history/totals", this, g, function (r) { D.totals = r.ok && r.result ? (r.result.job_totals || r.result) : false; })
      ]);
    } },
    phjobs: { every: function () { return D.sim() && D.histErr && onPage("verlauf") ? 5000 : 0; }, run: function (g) {
      return get("/phantom/jobs", this, g, function (r) { D.phJobs = r.ok && r.result && r.result.jobs ? r.result.jobs : false; });
    } },
    queue: { every: function () { return onPage("uebersicht", "druck") || !D.queue ? 5000 : 30000; }, run: function (g) {
      return get("/server/job_queue/status", this, g, function (r) { D.queue = r.ok && r.result ? r.result.queued_jobs || [] : []; });
    } },
    files: { every: function () { return onPage("verlauf") ? 12000 : 0; }, run: function (g) {
      return get("/server/files/list?root=gcodes", this, g, function (r) { if (r.ok && Array.isArray(r.result)) { D.files = r.result; D.filesErr = null; } else D.filesErr = r.error || "?"; });
    } },
    cams: { every: function () { return D.cal.missing ? (onPage("kameras") ? 15000 : 60000) : onPage("kameras") ? 4000 : 0; }, run: function (g) {
      return get("/d5x/cameras", this, g, function (r) {
        D.cal.missing = r.status === 404;
        if (r.ok && r.result && r.result.cameras) { D.cal.list = r.result.cameras; D.cal.err = null; } else { D.cal.err = r.error || "?"; if (D.cal.missing) D.cal.list = null; }
      });
    } },
  };
  D.pageChanged = function () { ["log", "history", "files", "cams", "phjobs"].forEach(function (k) { tasks[k].last = 0; }); };

  function tick() {
    if (!D.connected()) return;
    var now = Date.now();
    Object.keys(tasks).forEach(function (k) {
      var t = tasks[k], every = t.every();
      if (!every || t.busy || now - (t.last || 0) < every) return;
      var p = t.run(D.gen);
      if (!p) return;
      t.busy = true; t.last = now;
      var gen = D.gen;
      p.then(function () { if (gen === D.gen) { t.busy = false; H.refresh(); } }, function (e) { t.busy = false; console.error(e); });
    });
  }

  // ---------- temperature history ----------
  var KEYS = ["noz", "bedI", "bedA", "cham"];
  function seedTemps(store) {
    function series(n) { return store[n] && store[n].temperatures ? store[n].temperatures : []; }
    var src = { noz: series(D.heaterName("noz") || "extruder"), bedI: series("heater_bed"), bedA: series("heater_generic bed_outer"), cham: series("heater_generic chamber") };
    var len = Math.max.apply(null, KEYS.map(function (k) { return src[k].length; }));
    var now = Date.now(), out = [];
    for (var i = 0; i < len; i++) {            // Moonraker keeps one value per second, newest last
      var p = { t: now - (len - 1 - i) * 1000 };
      KEYS.forEach(function (k) { var j = i - (len - src[k].length); p[k] = j >= 0 ? H.num(src[k][j]) : null; });
      out.push(p);
    }
    if (out.length) D.temps = out.concat(D.temps.filter(function (x) { return x.t > now; }));
  }
  function sample() {
    if (!D.connected()) return;
    var p = { t: Date.now() }, any = false;
    KEYS.forEach(function (k) { p[k] = D.heater(k).temp; if (p[k] !== null) any = true; });
    if (!any) return;
    D.temps.push(p);
    while (D.temps.length && D.temps[0].t < p.t - 30 * 60000) D.temps.shift();
  }

  // ---------- notices (while the page is open) ----------
  function notices() {
    var s = D.printState(), prev = D.lastPrint;
    if (s && prev && s !== prev && (prev === "printing" || prev === "paused")) {
      if (s === "complete" && D.opt("note_done", true)) H.toast("Druck fertig: " + (D.filename() || ""), "ok");
      if (s === "error" && D.opt("note_error", true)) H.toast("Druckfehler: " + (D.val("print_stats", "message") || D.filename() || ""), "error");
    }
    D.lastPrint = s;
    if (D.opt("note_spool", true) && D.connected()) D.nozzleDocks.forEach(function (i) {
      var g = D.tool(i).remainingG;
      if (g !== null && g < 100 && !D.lowSpool[i]) { D.lowSpool[i] = 1; H.toast("Filament fast leer: T" + i + ", noch " + Math.round(g) + " g", "info"); }
    });
  }

  reset();
  D.reset = reset;
  D.start = function () {
    setInterval(tick, 250);
    setInterval(function () { sample(); notices(); H.refresh(); }, 2000);
    setInterval(function () { H.refresh(); }, 1000);
  };
}());
