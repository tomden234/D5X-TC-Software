// D5XSlicer (DTC) - Druckerzentrale: Übersicht, Kameras, Druckstatus, Werkzeuge & Filament, Temperaturen.
// Variants chosen by Tom: Kameras 2, Werkzeuge 3, all others 1. License: AGPL-3.0.
(function () {
  "use strict";
  var H = window.H, D = H.D, W = H.W, el = H.el, P = H.pages = {};
  var ui = H.ui = { tool: null, show: { noz: true, bedI: true, bedA: true, cham: true } };

  function toolName(t) { return t.preset || t.type || "–"; }
  function selTool() { if (D.nozzleDocks.indexOf(ui.tool) >= 0) return ui.tool; var a = D.activeTool(); return D.nozzleDocks.indexOf(a) >= 0 ? a : 0; }

  // ---------- Übersicht ----------
  function toolsCard(v) {
    var list = H.block(v, {}, D.toolsKey, function (b) {
      var rows = [];
      D.nozzleDocks.forEach(function (i) {
        var t = D.tool(i);
        var where = H.el("span", { "class": "mini", style: "width:50px;text-align:right;flex:none" });
        var row = el("button", { type: "button", "class": "trow", "data-key": "tool" + i, onclick: function () { ui.tool = i; H.go("werkzeuge"); } },
          W.swatch(b, function () { return t.colour; }), el("b", { style: "width:20px;flex:none", text: "T" + i }), el("span", { "class": "grow ell", text: t.type || "–", title: t.preset || "" }),
          el("span", { "class": "faint mini toolnoz", text: H.unit(t.nozzle, 2, "mm") }), el("span", { "class": "faint mini", style: "width:42px;text-align:right;flex:none", text: t.remainingG === null ? "– g" : Math.round(t.remainingG) + " g" }), where);
        b.on(function () {
          var a = D.activeTool();
          H.cls(row, "trow" + (a === i ? " on" : ""));
          H.text(where, a === null ? "–" : a === i ? "im Kopf" : "Dock");
          where.style.color = a === i ? "var(--org2)" : "var(--tx3)"; where.style.fontWeight = a === i ? "700" : "400";
        });
        rows.push(row);
      });
      return rows;
    });
    return W.card("Werkzeuge", "tool", H.t(v, "span", { "class": "sm" }, function () { var a = D.activeTool(); return a === null ? "–" : a < 0 ? "Kopf leer" : D.toolName(a) + " aktiv"; }), list);
  }
  function tiltText() { var a = D.val("d5x_kinematics", "bed_angles"); return a ? H.de(a[0], 1) + "° / " + H.de(a[1], 1) + "°" : "–"; }
  function headTilt() {
    var n = D.val("d5x_kinematics", "tool_axis");
    if (!n || H.num(n[2]) === null) return "–";
    return H.de(Math.acos(Math.max(-1, Math.min(1, n[2] / (Math.hypot(n[0], n[1], n[2]) || 1)))) * 180 / Math.PI, 1) + "°";
  }
  W.tiltText = tiltText; W.headTilt = headTilt;
  function cameraError() {
    if (!D.connected()) return "";
    if (D.klippy() !== "ready") return D.val("webhooks", "state_message") || D.klippyText();
    var state = D.printState();
    if (state === "error") return D.val("print_stats", "message") || "Der Druck wurde wegen eines Fehlers gestoppt.";
    if (state !== "printing" && state !== "paused") return "";
    var sim = D.sim() && D.watch && D.watch.obico;
    if (sim && sim.level === "fehler") return (sim.text || "Kamera meldet einen Druckfehler") + " (Simulation)";
    var detection = D.obj("d5x_fehlererkennung");
    if (detection && detection.active && detection.last_action === "pause" && state === "paused")
      return "Druck wegen einer Meldung der Fehlererkennung pausiert.";
    return "";
  }
  function printerCard(v) {
    var fill = el("i");
    var progress = el("div", { "class": "bar", role: "progressbar", "aria-label": "Druckfortschritt" }, fill);
    v.on(function () {
      var value = D.connected() ? D.progress() : null;
      var percent = value === null ? null : Math.floor(Math.max(0, Math.min(1, value)) * 100);
      fill.style.width = (percent === null ? 0 : percent) + "%";
      H.attr(progress, "aria-valuenow", percent);
    });
    function temperature(key) {
      return function () {
        var heater = D.heater(key);
        return D.connected() && heater.present ? H.unit(heater.temp, 0, "°C") : "–";
      };
    }
    return W.card("DTC (5X)", "printer",
      H.t(v, "span", { "class": "sm" }, function () { return D.connected() ? D.stateText() : "Nicht verbunden"; }),
      W.bd(W.kv(v, [
        ["Fortschritt", function () { return D.connected() ? W.pct() : "–"; }],
        ["Düse", temperature("noz")],
        ["Druckbett", temperature("bedI")]
      ]), progress));
  }

  function deviceOverview(v) {
    // Karte "Weitere Drucker" (Wahl 19.12.2026, Seite 3, Frage 2 B): kein Herstellername in der Anzeige.
    // Der Slicer liefert die Liste weiter unter dem Schlüssel bambuPrinters, nur die Texte sind neutral.
    var otherPrinters = function () { return D.st && Array.isArray(D.st.bambuPrinters) ? D.st.bambuPrinters : []; };
    var others = H.block(v, {}, otherPrinters, function () {
      var printers = otherPrinters();
      var rows = printers.length ? printers.map(function (p, i) {
        return W.setrow(p.name || "Drucker " + (i + 1), "", el("span", { "class": p.connected ? "tag ok" : "tag gray", text: p.connected ? "Verbunden" : "Nicht verbunden" }));
      }) : [el("div", { "class": "muted", text: "Kein Gerät verbunden" })];
      return W.card("Weitere Drucker", "printer", null, W.bd(rows));
    });
    return el("section", { "class": "grid", "aria-label": "Geräte" }, printerCard(v), others);
  }

  P.uebersicht = function (v) {
    var status = el("div", { style: "display:none", role: "status", "aria-live": "polite" });
    v.on(function () {
      var error = cameraError();
      status.style.display = error ? "" : "none";
      H.cls(status, error ? "note err" : "");
      H.text(status, error ? "Fehler · " + error : "");
    });
    return el("div", { "class": "grid ov start" },
      el("div", { "class": "grid" },
        status,
        el("div", { "class": "ovcams" }, W.cam(v, "K1", { cls: "fill" }), el("div", { "class": "stack" }, W.cam(v, "K2"), W.cam(v, "K3"))),
        W.jobCard(v), W.queueCard(v), W.partsCard(v), W.chartCard(v, 170)),
      el("div", { "class": "grid" }, deviceOverview(v), W.tempsCard(v), toolsCard(v),
        W.tiltCards.uebersicht ? W.card("Kippachsen", "axes", H.t(v, "span", { "class": "sm" }, function () { return D.sim() ? "CAD v20: Bett fest" : ""; }), W.bd(W.kv(v, [["Bett A / B", tiltText], ["Kopf", headTilt]]))) : null));
  };

  // ---------- Kameras (Variante 2: drei gleich groß, K1 als Ausschnitt) ----------
  function calInfo(id) { return (D.cal.list || []).filter(function (c) { return c.id === id; })[0] || null; }
  function camPose(id) { return (D.phCams || []).filter(function (c) { return c.id === id; })[0] || null; }
  W.calInfo = calInfo;
  W.calTag = function (v, id) {
    var t = el("span");
    var upd = function () {
      var c = calInfo(id);
      H.cls(t, "tag " + (!c ? "gray" : c.calibrated ? "ok" : "warn"));
      H.text(t, !D.connected() ? "–" : c ? (c.calibrated ? "kalibriert" : "nicht kalibriert") : D.cal.missing ? "kein Dienst" : "–");
    };
    v.on(upd); upd();
    return t;
  };
  function snapshot(id) {
    var c = D.camera(id);
    if (!c || !c.snapshot) { H.toast(id + ": keine Adresse für Standbilder", "error"); return; }
    var img = el("img", { alt: "Standbild " + id, style: "width:100%;border-radius:8px;display:block" });
    var msg = el("div", { "class": "hint", style: "margin-top:8px", text: "Aufgenommen " + H.clock(new Date(), true) + (D.sim() ? " · Simulation" : "") + ". Speichern: rechte Maustaste auf das Bild." });
    img.addEventListener("error", function () { img.remove(); msg.textContent = "Kein Bild von " + id + " erhalten."; });
    img.src = c.snapshot + (c.snapshot.indexOf("?") < 0 ? "?" : "&") + "t=" + Date.now();
    H.dialog({ title: "Standbild " + id, content: [img, msg], ok: null, cancel: "Schließen" });
  }
  P.kameras = function (v) {
    var head = W.heading("Kameras", "3 Kameras gleich groß, K1 als Ausschnitt", [
      el("div", { "class": "row", style: "gap:6px" }, el("span", { "class": "muted", text: "Standbild:" }), ["K1", "K2", "K3", "K4"].map(function (id) {
        return H.button(v, { key: "snap" + id, icon: "camera", label: id, reason: function () { return D.camera(id) ? null : "Keine Kamera"; } }, function () { snapshot(id); });
      })),
      W.timelapseButton(v),
      H.button(v, { label: "Licht", icon: "bulb", reason: function () { return D.offline() || (D.lights().length ? null : "Der Drucker meldet keine Lichtausgänge"); } }, D.toggleLight)
    ]);
    var cams = el("div", { "class": "grid cols3 g12" }, W.cam(v, "K1", { zoom: 1.6 }), W.cam(v, "K2"), W.cam(v, "K3"), W.cam(v, "K4"));
    var cards = el("div", { "class": "grid cols3 g12", style: "margin-top:14px;align-items:stretch" }, ["K1", "K2", "K3", "K4"].map(function (id) {
      return W.card(id, "camera", W.calTag(v, id), W.bd(
        W.kv(v, [
          ["Aufgabe", function () { var p = camPose(id); return (p && p.role) || (calInfo(id) && calInfo(id).role) || W.CAMS[id]; }],
          ["Lage (x, y, z)", function () { var p = camPose(id); return p && p.pos ? p.pos.map(function (n) { return H.de(n, 0); }).join(" / ") + " mm" : "–"; }],
          ["Bildwinkel", function () { var p = camPose(id); return p ? H.unit(p.hfov, 0, "°").replace(" °", "°") : "–"; }],
          ["Abweichung", function () { var c = calInfo(id); return c ? H.unit(c.error_px, 2, "px") : "–"; }],
          ["Zuletzt", function () { var c = calInfo(id); return c ? H.when(c.time) : "–"; }],
          ["Erkennung", W.obicoShort]
        ]),
        el("div", { "class": "row wrap", style: "margin-top:12px" }, H.button(v, { cls: "sm", icon: "target", label: "Kalibrieren" }, function () { H.go("kalibrieren"); }))));
    }));
    var note = H.t(v, "div", { "class": "hint", style: "margin-top:12px" }, function () {
      return !D.connected() ? "" : D.sim() ? "Simulation: Bilder und Lage stammen aus dem digitalen Zwilling." : "Lage und Bildwinkel meldet dieser Drucker nicht.";
    });
    return el("div", {}, head, cams, cards, el("div", { style: "margin-top:6px" }, W.timelapseRow(v)), note);
  };

  // ---------- Druckstatus ----------
  var PHASES = [["Dock anfahren", /ins Dock: Anfahrt/], ["Kopf ablegen", /im Dock ablegen/], ["Neuen Kopf holen", /holen: Anfahrt/], ["Aufnehmen", /aus dem Dock aufnehmen/], ["Wischen und Spülen", /Reinigungsstation|spülen|abstreifen/], ["Zurück", /Zurück/]];
  function swapPhase() {
    var s = D.sim() && D.live && D.printing() ? D.live.step : null;
    if (!s || !(s.phase === "change" || /Werkzeugwechsel/.test(s.label) || (s.phase === "wipe") || /Zurück zum/.test(s.label))) return -1;
    for (var i = PHASES.length - 1; i >= 0; i--) if (PHASES[i][1].test(s.label)) return i;
    return -1;
  }
  function factorRow(v, label, field, cmd, min, max) {
    var out = el("b", { style: "width:52px;text-align:right;flex:none" });
    var range = el("input", { type: "range", min: String(min), max: String(max), step: "1", "aria-label": label, "data-key": field });
    var cur = function () { var f = H.num(D.val("gcode_move", field)); return f === null ? null : Math.round(f * 100); };
    H.follow(v, range, function () { var c = cur(); return c === null ? 100 : c; });
    range.addEventListener("input", function () { range.dataset.dirty = "1"; out.textContent = range.value + " %"; });
    range.addEventListener("change", function () {
      var val = Math.max(min, Math.min(max, Math.round(Number(range.value))));
      D.act({ title: label + " auf " + val + " % setzen?", script: cmd + " S" + val, ok: "Setzen", lock: D.offline, done: label + " " + val + " %" })
        .then(function () { delete range.dataset.dirty; range.blur(); H.refresh(); });
    });
    range.addEventListener("blur", function () { if (!document.getElementById("modal").className) { delete range.dataset.dirty; } });
    v.on(function () {
      var c = cur();
      range.disabled = !!D.offline() || c === null;
      if (!range.dataset.dirty) H.text(out, c === null ? "–" : c + " %");
    });
    return el("div", { "class": "row", style: "margin:4px 0" }, el("span", { style: "width:104px;flex:none", text: label }), range, out);
  }
  function messages() {
    var out = [];
    if (!D.connected()) return out;
    if (D.klippy() !== "ready") out.push(["err", D.klippyText(), D.val("webhooks", "state_message") || ""]);
    var m = D.val("print_stats", "message");
    if (m) out.push([D.printState() === "error" ? "err" : "warn", "Meldung zum Druck", m]);
    var s = D.station();
    if (s.count !== null && s.limit && s.count >= s.limit * 0.9) out.push([s.count >= s.limit ? "err" : "warn", "Prime-Station " + (s.count >= s.limit ? "voll" : "bald voll"), s.count + " von " + s.limit + " Pellets"]);
    D.nozzleDocks.forEach(function (i) { var g = D.tool(i).remainingG; if (g !== null && g < 100) out.push(["warn", "T" + i + ": noch " + Math.round(g) + " g", "Spule fast leer"]); });
    var job = D.sim() && D.live && D.live.job;
    if (job && job.findings && job.findings.length) job.findings.slice(0, 5).forEach(function (f) { out.push(["err", "Prüfung im Zwilling: " + (f.text || f.kind), String(f.detail || "")]); });
    D.logLines().filter(function (l) { return l.kind === "err"; }).slice(-3).forEach(function (l) { out.push(["err", l.message, H.when(l.time)]); });
    return out;
  }
  P.druckstatus = function (v) {
    var head = W.heading("Druckstatus", H.t(v, "span", { "class": "sub2" }, function () { return D.connected() ? D.stateText() + (D.progress() === null ? "" : " · " + W.pct()) : "nicht verbunden"; }));
    var steps = PHASES.map(function (p) { return el("div", { text: p[0] }); });
    v.on(function () { var s = swapPhase(); steps.forEach(function (d, i) { H.cls(d, s < 0 ? "" : i < s ? "done" : i === s ? "act" : ""); }); });
    var swap = W.card("Aktueller Werkzeugwechsel", "swap", H.t(v, "span", { "class": "sm" }, function () {
      if (!D.connected()) return "–";
      if (!D.sim()) return "keine Schritte gemeldet";
      return swapPhase() < 0 ? "kein Wechsel aktiv" : "Simulation";
    }), W.bd(el("div", { "class": "stepper" }, steps), H.t(v, "div", { "class": "muted mini", style: "margin-top:8px" }, function () {
      if (D.sim()) return D.live && D.live.step && D.printing() ? "Schritt im Zwilling: " + D.live.step.label : "Die Schritte erscheinen, während der Phantom-Drucker das Werkzeug wechselt.";
      var t = D.activeTool();
      return "Der Drucker meldet keine einzelnen Wechselschritte. Im Kopf: " + (t === null ? "–" : t < 0 ? "kein Werkzeug" : "T" + t) + ".";
    })));
    function meta(f) { var m = D.metaNow(); return m ? f(m) : "–"; }
    var job = W.card("Angaben zur Datei", "layers", H.t(v, "span", { "class": "sm" }, function () { var f = D.filename(); return !f ? "kein Auftrag" : D.metaNow() ? "aus der Datei" : "Drucker liefert keine Dateiangaben"; }), W.bd(W.kv(v, [
      ["Datei", function () { return D.filename() || "–"; }],
      ["Geschätzte Druckzeit", function () { return meta(function (m) { return H.dur(m.estimated_time); }); }],
      ["Schichthöhe", function () { return meta(function (m) { return H.unit(m.layer_height, 2, "mm"); }); }],
      ["Objekthöhe", function () { return meta(function (m) { return H.unit(m.object_height, 1, "mm"); }); }],
      ["Filament laut Slicer", function () { return meta(function (m) { return H.num(m.filament_weight_total) !== null ? H.unit(m.filament_weight_total, 0, "g") : H.num(m.filament_total) !== null ? H.unit(m.filament_total / 1000, 1, "m") : "–"; }); }],
      ["Slicer", function () { return meta(function (m) { return m.slicer ? m.slicer + (m.slicer_version ? " " + m.slicer_version : "") : "–"; }); }]
    ])));
    var heads = W.card("Werkzeuge", "tool", el("span", { "class": "sm", text: "laut Slicer" }), H.block(v, { "class": "tablewrap" }, D.toolsKey, function (b) {
      var rows = [];
      D.nozzleDocks.forEach(function (i) {
        var t = D.tool(i), state = el("span"), temp = el("td", { "class": "num" });
        var tr = el("tr", {}, el("td", {}, el("div", { "class": "row", style: "gap:8px" }, W.swatch(b, function () { return t.colour; }), el("b", { text: "T" + i }))), el("td", { text: toolName(t) }), el("td", { "class": "num", text: H.unit(t.nozzle, 2, "mm") }), el("td", { "class": "num", text: t.remainingG === null ? "–" : Math.round(t.remainingG) + " g" }), temp, el("td", {}, state));
        b.on(function () { var a = D.activeTool(); H.text(temp, W.temp(i)); H.cls(state, "tag " + (a === i ? "org" : "gray")); H.text(state, a === null ? "–" : a === i ? "im Kopf" : "Dock"); });
        rows.push(tr);
      });
      return el("table", {}, el("thead", {}, el("tr", {}, el("th", { text: "Platz" }), el("th", { text: "Filament" }), el("th", { "class": "num", text: "Düse" }), el("th", { "class": "num", text: "Rest" }), el("th", { "class": "num", text: "Ist" }), el("th", { text: "" }))), el("tbody", {}, rows));
    }));
    var numbers = W.card("Zahlen", "clock", null, W.bd(W.kv(v, [
      ["Schicht", function () { if (!D.printState() || D.printState() === "standby") return "–"; var l = D.layer(); return (l.cur === null ? "–" : l.cur) + " / " + (l.total === null ? "–" : l.total); }],
      ["Kopf-Z", function () { var p = D.position(); return D.layer().cur > 0 && p ? H.unit(p[2], 1, "mm") : "–"; }],
      ["Laufzeit", function () { return H.dur(D.elapsed()); }],
      ["Rest", function () { var r = D.remaining(); return r >= 1 ? H.dur(r) : "–"; }],
      ["Fertig um", function () { var f = D.finishAt(); return f ? H.clock(f) + " Uhr" : "–"; }],
      ["Filament verbraucht", function () { var f = H.num(D.val("print_stats", "filament_used")); return f === null || D.printState() === "standby" ? "–" : H.unit(f / 1000, 2, "m"); }],
      ["Spülungen (Zähler)", function () { var s = D.station(); return s.count === null ? "–" : s.count + " Pellets"; }],
      ["Aktives Werkzeug", function () { var t = D.activeTool(); if (t === null) return "–"; if (t < 0) return "keins"; var x = D.tool(t); return D.toolName(t) + (x.type ? " " + x.type : ""); }]
    ])));
    var factors = W.card("Geschwindigkeit und Fluss", "refresh", null, W.bd(factorRow(v, "Geschwindigkeit", "speed_factor", "M220", 50, 200), factorRow(v, "Fluss", "extrude_factor", "M221", 80, 120),
      H.t(v, "div", { "class": "hint" }, function () { return D.connected() && !D.has("gcode_move") ? "Der Drucker meldet diese Werte nicht (gcode_move fehlt)." : ""; })));
    var msgs = W.card("Meldungen", "warn", null, H.block(v, { "class": "bd", style: "padding-top:6px;padding-bottom:6px" }, messages, function () {
      var m = messages();
      if (!m.length) return el("div", { "class": "muted", style: "padding:6px 0", text: D.connected() ? "Keine Meldungen." : "–" });
      return m.map(function (x) { return W.setrow(x[1], x[2], el("span", { "class": "tag " + x[0], text: x[0] === "err" ? "Fehler" : "Hinweis" })); });
    }));
    return el("div", {}, head, el("div", { "class": "grid st2 start" }, el("div", { "class": "grid" }, W.jobCard(v), W.queueCard(v), swap, heads, job), el("div", { "class": "grid" }, W.partsCard(v), numbers, W.cam(v, "K3"), W.obicoCard(v), W.layerCard(v), factors, msgs)));
  };

  // ---------- Werkzeuge & Filament (Variante 3: Dock-Reihe oben, Auswahl unten) ----------
  W.dock = function (i) {
    var vars = D.val("save_variables", "variables"), nominal = [[-147, -105, -63, -21, -189, 189, 21, 63, 105, 147][i], -271, 510], keys = ["x", "y", "z"];
    var taught = vars ? keys.map(function (k) { return H.num(vars["d5x_dock_t" + i + "_" + k]); }) : [null, null, null];
    var arr = vars && Array.isArray(vars["d5x_dock_t" + i]) ? vars["d5x_dock_t" + i].map(H.num) : null;
    if (arr && arr.length === 3) taught = arr;
    var any = taught.some(function (x) { return x !== null; });
    return { pos: nominal.map(function (n, k) { return taught[k] !== null ? taught[k] : n; }), taught: any, known: !!vars };
  };
  W.offset = function (i) {
    var o = D.val("d5x_tool_offsets", "tools"), e = o && (o[String(i)] || o[i]);
    if (e && H.num(e.x) !== null) return { x: H.num(e.x), y: H.num(e.y), z: H.num(e.z), time: H.num(e.time) };
    var vars = D.val("save_variables", "variables");
    if (vars) {
      var a = vars["d5x_tool_offset_t" + i];
      if (!Array.isArray(a)) a = [vars["d5x_tool_offset_t" + i + "_x"], vars["d5x_tool_offset_t" + i + "_y"], vars["d5x_tool_offset_t" + i + "_z"]];
      if (H.num(a[0]) !== null) return { x: H.num(a[0]), y: H.num(a[1]), z: H.num(a[2]), time: null };
    }
    return null;
  };
  W.xyz = function (a, d) { return a.map(function (n) { return H.de(n, d); }).join(" / "); };
  P.werkzeuge = function (v) {
    var fetch = H.button(v, { cls: "pri", icon: "tool", label: "Holen", reason: function () { return D.locked() || (D.activeTool() === selTool() ? "T" + selTool() + " ist schon im Kopf" : null); } }, function () { D.changeTool(selTool()); });
    v.on(function () { H.text(fetch.querySelector("span"), "T" + selTool() + " jetzt holen"); });
    var head = W.heading("Werkzeuge und Filament", "Dock-Reihe oben, Auswahl unten", [
      H.button(v, { icon: "swap", label: "Köpfe tauschen", title: "Öffnet den Reiter „Werkzeugköpfe“ im Slicer" }, function () { D.open("toolheads_tab"); }), fetch]);
    var slots = H.block(v, { "class": "slots" }, D.toolsKey, function (b) {
      var out = [];
      D.nozzleDocks.forEach(function (i) {
        var t = D.tool(i), tag = el("span", { "class": "tag org", text: "Kopf" });
        var col = el("div", { "class": "col" + (t.colour ? "" : " none") });
        if (t.colour) col.style.background = t.colour;
        var card = el("button", { type: "button", "class": "card slot", "data-key": "slot" + i, onclick: function () { ui.tool = i; H.refresh(); } },
          col, el("div", { "class": "in" }, el("div", { "class": "top" }, el("b", { text: "T" + i }), tag),
            el("div", { "class": "muted mini ell", text: t.type || "kein Filament", title: t.preset || "" }),
            el("div", { "class": "mini ell", text: H.unit(t.nozzle, 2, "mm") + " · " + (t.remainingG === null ? "– g" : Math.round(t.remainingG) + " g") })));
        b.on(function () { H.cls(card, "card slot" + (selTool() === i ? " sel" : "")); tag.style.display = D.activeTool() === i ? "" : "none"; H.attr(card, "aria-pressed", selTool() === i ? "true" : "false"); });
        out.push(card);
      });
      return out;
    });
    var detail = H.block(v, {}, function () { return [selTool(), D.tool(selTool())]; }, function (b) {
      var i = selTool(), t = D.tool(i);
      var frac = t.remainingG === null ? null : Math.max(0, Math.min(1, t.remainingG / 1000));
      var swatch = W.swatch(b, function () { return t.colour; }, "lg");
      return W.card(el("span", { "class": "row" }, swatch, el("span", { text: "T" + i + " · " + (t.type || "kein Filament") })), null, el("span", { "class": "sm", text: t.preset || "" }), W.bd(
        W.kv(b, [
          ["Farbe", t.colour ? t.colour.toUpperCase() : "–"], ["Material", t.type || "–"], ["Filament-Profil", t.preset || "–"], ["Düse", H.unit(t.nozzle, 2, "mm")],
          ["Restmenge auf der Spule", t.remainingG === null ? "– (nicht erfasst)" : Math.round(t.remainingG) + " g"],
          ["Temperatur Ist / Soll", function () { var h = D.heater(i); return H.unit(h.temp, 1, "°C") + " / " + H.unit(h.target, 0, "°C"); }],
          ["Platz", function () { var a = D.activeTool(); return a === null ? "–" : a === i ? "im Kopf" : "im Dock"; }],
          ["Dock (x / y / z)", function () { var d = W.dock(i); return W.xyz(d.pos, 1) + " mm" + (d.taught ? " (angelernt)" : " (CAD-Soll)"); }],
          ["Werkzeugversatz", function () { var o = W.offset(i); return o ? W.xyz([o.x, o.y, o.z], 3) + " mm" : "–"; }]
        ]),
        frac === null ? null : el("div", { "class": "bar pet", style: "margin-top:12px", title: "bezogen auf eine 1-kg-Spule" }, el("i", { style: "width:" + frac * 100 + "%" })),
        el("div", { "class": "sep" }),
        el("div", { "class": "row wrap" },
          H.button(b, { cls: "pet", icon: "spool", label: "Farbe, Material, Düse ändern", title: "Öffnet den Reiter „Werkzeugköpfe“" }, function () { D.open("toolheads_tab", i); }),
          H.button(b, { icon: "target", label: "Dock anteachen" }, function () { D.open("anteach", i); }),
          H.button(b, { icon: "check", label: "Kalibrieren" }, function () { H.go("kalibrieren"); })),
        el("div", { "class": "hint", style: "margin-top:8px", text: "Farbe, Material, Düse und Spulen verwaltet der Slicer im Reiter „Werkzeugköpfe“." })));
    });
    var side = el("div", { "class": "grid" }, W.cam(v, "K4"),
      W.card("Detailerkennung", "eye", null, W.bd(el("div", { "class": "muted", text: "Welche Düse für Details und welche für Füllung passt, schlägt der Slicer im Reiter „Werkzeugköpfe“ vor." }),
        el("div", { "class": "row", style: "margin-top:10px" }, H.button(v, { cls: "sm", label: "Vorschläge im Slicer ansehen" }, function () { D.open("toolheads_tab"); })))));
    return el("div", {}, head, slots, el("div", { "class": "grid tl2 start" }, detail, side));
  };

  // ---------- Temperaturen ----------
  P.temperaturen = function (v) {
    var presets = [["Aus", 0, 0, 0], ["PLA 215/60", 215, 60, 0], ["PETG 240/80", 240, 80, 0], ["ABS 260/100", 260, 100, 50]];
    var seg = el("div", { "class": "seg" }, presets.map(function (p) {
      var b = el("button", { type: "button", text: p[0], onclick: function () {
        var list = [["bedI", p[2]], ["bedA", p[2]], ["cham", Math.min(p[3], D.maxTemp("cham"))]];
        var a = D.activeTool();
        if (p[1] === 0) { D.nozzleDocks.forEach(function (i) { list.push([String(i), 0]); }); }
        else if (a !== null && a >= 0) list.unshift(["noz", p[1]]);
        D.setTemp(list, p[1] === 0 ? "Alle Heizungen ausschalten?" : "Vorgabe " + p[0] + " setzen?");
      } });
      v.on(function () { var r = D.locked(); b.disabled = !!r; b.title = r || ""; });
      return b;
    }));
    var head = W.heading("Temperaturen", H.t(v, "span", { "class": "sub2" }, function () { return D.locked() && D.connected() ? D.locked() : ""; }), seg);
    var top = el("div", { "class": "grid cols4 temps", style: "margin-bottom:14px;gap:12px" }, W.SERIES.map(function (s) {
      var key = s[0];
      var eye = H.button(v, { cls: "sm", icon: "eye", aria: "Kurve " + s[1] + " zeigen", title: "Kurve ein- oder ausblenden" }, function () { ui.show[key] = !ui.show[key]; H.refresh(); });
      v.on(function () { eye.classList.toggle("on", ui.show[key]); H.attr(eye, "aria-pressed", ui.show[key] ? "true" : "false"); });
      var bar = el("i", { style: "background:var(" + s[2] + ")" });
      v.on(function () { var h = D.heater(key); bar.style.width = h.target > 0 && h.temp !== null ? Math.min(100, h.temp / h.target * 100) + "%" : "0"; });
      return el("div", { "class": "card" }, W.bd(
        el("div", { "class": "row", style: "gap:8px" }, el("span", { style: "width:10px;height:10px;border-radius:3px;flex:none;background:var(" + s[2] + ")" }), H.t(v, "b", { "class": "grow ell" }, function () { return D.heaterLabel(key); }), eye),
        el("div", { "class": "row", style: "margin-top:10px;align-items:baseline;gap:8px" }, H.t(v, "span", { "class": "big" }, function () { return W.temp(key); }), el("span", { "class": "muted", text: "/" }), W.tin(v, key)),
        el("div", { "class": "bar", style: "margin-top:12px" }, bar)));
    }));
    var chart = W.card("Live-Verlauf", "chart", H.t(v, "span", { "class": "sm" }, function () { return "bis 30 min · Werte seit dem Öffnen der Seite oder aus dem Speicher des Druckers"; }),
      el("div", { "class": "bd", style: "padding:8px 10px" }, W.chart(v, 280, function (k) { return ui.show[k]; })));
    var fanOut = el("b", { style: "flex:none" });
    var fan = el("input", { type: "range", min: "0", max: "100", step: "5", "aria-label": "Kammerlüfter", "data-key": "fan" });
    var fanNow = function () { var n = D.chamberFan(), s = n ? H.num(D.val(n, "speed")) : null; return s === null ? null : Math.round(s * 100); };
    H.follow(v, fan, function () { return fanNow() || 0; });
    fan.addEventListener("input", function () { fan.dataset.dirty = "1"; fanOut.textContent = fan.value + " %"; });
    fan.addEventListener("change", function () { D.setFan(Number(fan.value)).then(function () { delete fan.dataset.dirty; fan.blur(); H.refresh(); }); });
    v.on(function () { fan.disabled = !!D.offline() || !D.chamberFan(); if (!fan.dataset.dirty) H.text(fanOut, fanNow() === null ? "–" : fanNow() + " %"); });
    var box = W.card("Filamentbox und Kammer", "drop", null, [W.bd(W.kv(v, [
      ["Filamentbox", W.boxText], ["Kammer höchstens", function () { return D.connected() ? D.maxTemp("cham") + " °C" : "–"; }],
      ["Lüfter am Bauteil", function () { var s = H.num(D.val("fan", "speed")); return s === null ? "–" : Math.round(s * 100) + " %"; }]
    ]), el("div", { "class": "sep" }), el("div", { "class": "row" }, el("span", { "class": "muted grow", text: "Kammerlüfter" }), fanOut), fan,
      H.t(v, "div", { "class": "hint" }, function () { return D.connected() && !D.chamberFan() ? "Der Drucker meldet keinen steuerbaren Kammerlüfter." : ""; }))]);
    var rows = [];
    D.nozzleDocks.forEach(function (i) {
      var state = el("span"), name = el("td"), sw = W.swatch(v, function () { return D.tool(i).colour; });
      v.on(function () { H.text(name, toolName(D.tool(i))); var h = D.heater(i), a = D.activeTool(); var s = !h.present ? ["gray", "nicht gemeldet"] : h.target > 0 ? ["org", a === i ? "heizt, im Kopf" : "heizt"] : a === i ? ["", "im Kopf, aus"] : ["gray", "aus"]; H.cls(state, "tag " + s[0]); H.text(state, s[1]); });
      rows.push(el("tr", {}, el("td", {}, el("div", { "class": "row", style: "gap:8px" }, sw, el("b", { text: "T" + i }))), name, H.t(v, "td", { "class": "num" }, function () { return W.temp(i); }), el("td", { "class": "num" }, W.tin(v, String(i), "Düse T" + i)), el("td", {}, state)));
    });
    var table = W.card("Alle acht Köpfe", "tool", null, el("div", { "class": "tablewrap" }, el("table", {}, el("thead", {}, el("tr", {}, el("th", { text: "Werkzeug" }), el("th", { text: "Filament" }), el("th", { "class": "num", text: "Ist" }), el("th", { "class": "num", text: "Soll" }), el("th", { text: "Zustand" }))), el("tbody", {}, rows))));
    table.style.marginTop = "14px";
    return el("div", {}, head, top, el("div", { "class": "grid tmp2 start" }, chart, box), table);
  };
}());
