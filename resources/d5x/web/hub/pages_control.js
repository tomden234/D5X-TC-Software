// D5XSlicer (DTC) - Druckerzentrale: Bewegung (variant 3), Konsole (variant 2), Verlauf, Einstellungen. License: AGPL-3.0.
(function () {
  "use strict";
  var H = window.H, D = H.D, W = H.W, el = H.el, P = H.pages;
  var ui = H.ui;
  ui.step = 10; ui.logFilter = "alle"; ui.histFilter = "alle"; ui.cmds = []; ui.cmdText = "";
  var RADIUS = 210, APPROACH_Y = -156.5;

  // ---------- Bewegung ----------
  function moveLock() { return D.locked() || (D.homed() === false ? "Erst referenzieren (G28)" : D.homed() === null ? "Referenz unbekannt" : null) || (D.position() ? null : "Position unbekannt"); }
  function zMax() { var m = D.val("toolhead", "axis_maximum"); return m && H.num(m[2]) !== null ? m[2] : 520; }
  // target check: print cylinder; the dock row is only reached by the printer's own macros
  function checkTarget(from, to) {
    if (to[2] < 0) return "Z darf nicht unter 0 mm";
    if (to[2] > zMax()) return "Z darf nicht über " + H.de(zMax(), 0) + " mm";
    if (from[1] < APPROACH_Y - 0.5 && Math.hypot(from[0], from[1]) > RADIUS) return "Der Kopf steht an der Dock-Reihe. Erst referenzieren (G28).";
    var moved = Math.abs(to[0] - from[0]) + Math.abs(to[1] - from[1]) > 0.001;
    var r = Math.hypot(to[0], to[1]), r0 = Math.hypot(from[0], from[1]);
    if (moved && r > RADIUS + 0.001 && r >= r0) return "Ziel liegt außerhalb des Druckradius (" + RADIUS + " mm)";
    return null;
  }
  function jog(axis, dir) {
    var from = D.position();
    if (moveLock() || !from) return;
    var delta = [0, 0, 0], k = "XYZ".indexOf(axis);
    delta[k] = dir * ui.step;
    var to = [from[0] + delta[0], from[1] + delta[1], from[2] + delta[2]];
    var bad = checkTarget(from, to);
    if (bad) { H.toast(bad, "error"); return; }
    var move = "G1 " + axis + (dir * ui.step) + " F" + (axis === "Z" ? 1200 : 3000);
    D.act({ title: "Achse " + axis + " um " + H.de(dir * ui.step, ui.step < 1 ? 1 : 0) + " mm fahren?", text: "Neue Position: " + W.xyz(to, 1) + " mm",
      script: "SAVE_GCODE_STATE NAME=d5x_hub\nG91\n" + move + "\nG90\nRESTORE_GCODE_STATE NAME=d5x_hub", ok: "Fahren", lock: function () {
        var p = D.position();
        return moveLock() || (p && Math.hypot(p[0] - from[0], p[1] - from[1], p[2] - from[2]) > 0.5 ? "Der Kopf hat sich inzwischen bewegt" : null);
      } });
  }
  function moveTo(x, y) {
    var from = D.position();
    if (moveLock() || !from) { H.toast(moveLock() || "Position unbekannt", "error"); return; }
    x = Math.round(x); y = Math.round(y);
    var to = [x, y, from[2]];
    var bad = checkTarget(from, to) || (Math.hypot(x, y) > RADIUS ? "Ziel liegt außerhalb des Druckradius (" + RADIUS + " mm)" : null);
    if (bad) { H.toast(bad, "error"); return; }
    D.act({ title: "Kopf nach X " + x + " / Y " + y + " fahren?", text: "Höhe bleibt " + H.de(from[2], 1) + " mm. Liegt ein Teil höher als das auf dem Bett, erst Z anheben.",
      script: "G90\nG1 X" + x + " Y" + y + " F3000", ok: "Fahren", lock: moveLock });
  }
  function pad(v) {
    var S = H.svg;
    var svg = S("svg", { "class": "pad", viewBox: "-258 -262 516 524", role: "img", "aria-label": "Draufsicht Druckbett mit Kopfposition" });
    svg.appendChild(S("circle", { r: 236, fill: "var(--card2)", stroke: "var(--line)", "stroke-width": 3 }));
    svg.appendChild(S("circle", { r: RADIUS, fill: "var(--orgbg)", stroke: "var(--org)", "stroke-opacity": .4 }));
    [70, 140].forEach(function (r) { svg.appendChild(S("circle", { r: r, fill: "none", stroke: "var(--org)", "stroke-opacity": .25 })); });
    svg.appendChild(S("path", { d: "M-210 0H210M0 -210V210", stroke: "var(--org)", "stroke-opacity": .25 }));
    svg.appendChild(S("text", { x: 0, y: -190, "text-anchor": "middle", "font-size": 14, fill: "var(--tx3)", text: "hinten" }));
    svg.appendChild(S("text", { x: 0, y: 229, "text-anchor": "middle", "font-size": 14, fill: "var(--tx3)", text: "vorn (Docks)" }));
    // towers of CAD v15: A 210°, B 330°, C 90°
    [["A", 210], ["B", 330], ["C", 90]].forEach(function (t) {
      var x = 236 * Math.cos(t[1] * Math.PI / 180), y = -236 * Math.sin(t[1] * Math.PI / 180);
      svg.appendChild(S("g", { transform: "translate(" + x + "," + y + ")" }, S("rect", { x: -15, y: -15, width: 30, height: 30, rx: 5, fill: "var(--tx2)" }), S("text", { y: 5, "text-anchor": "middle", fill: "var(--card)", "font-size": 15, "font-weight": 700, text: t[0] })));
    });
    var trail = S("polyline", { fill: "none", stroke: "var(--pet)", "stroke-width": 2, "stroke-opacity": .7, points: "" });
    var head = S("g", {}, S("circle", { r: 14, fill: "var(--org)", "fill-opacity": .25 }), S("circle", { r: 6, fill: "var(--org)" }));
    svg.appendChild(trail); svg.appendChild(head);
    var pts = [];
    v.on(function () {
      var p = D.position();
      head.style.display = p ? "" : "none";
      if (p) {
        var x = Math.max(-245, Math.min(245, p[0])), y = Math.max(-245, Math.min(245, -p[1]));
        head.setAttribute("transform", "translate(" + x + "," + y + ")");
        var last = pts[pts.length - 1];
        if (!last || last[0] !== x || last[1] !== y) { pts.push([x, y]); if (pts.length > 120) pts.shift(); trail.setAttribute("points", pts.join(" ")); }
      } else { pts = []; trail.setAttribute("points", ""); }
      svg.classList.toggle("live", !moveLock());
    });
    svg.addEventListener("click", function (e) {
      var m = svg.getScreenCTM();
      if (!m) return;
      var pt = svg.createSVGPoint(); pt.x = e.clientX; pt.y = e.clientY;
      var q = pt.matrixTransform(m.inverse());
      if (Math.hypot(q.x, q.y) > 236) return;
      moveTo(q.x, -q.y);
    });
    return svg;
  }
  P.bewegung = function (v) {
    var head = W.heading("Bewegung", "Delta-Kinematik, CAD v15", [
      H.button(v, { icon: "home", label: "Alle referenzieren", reason: D.locked }, D.homeAll),
      H.button(v, { icon: "check", label: "Selbsttest", reason: D.locked }, D.selftest),
      H.button(v, { icon: "drop", label: "Wischen und Spülen", reason: D.wipeLocked }, D.wipe)]);
    var lock = H.block(v, {}, D.locked, function () {
      var r = D.locked();
      return r ? el("div", { "class": "note warn row", style: "margin-bottom:14px" }, H.ic("warn"), el("span", {}, el("b", { text: r + ". " }), el("span", { "class": "muted", text: D.printing() ? "Handsteuerung wird frei, sobald der Druck beendet oder abgebrochen ist. Die Anzeige ist live." : "Die Handsteuerung ist so lange gesperrt." }))) : null;
    });
    var left = W.card("Draufsicht Druckbett", "target", el("span", { "class": "sm", text: "Druckradius " + RADIUS + " mm" }), W.bd(pad(v), H.t(v, "div", { "class": "muted mini", style: "text-align:center;margin-top:6px" }, function () {
      return moveLock() ? (D.position() ? "Position des aktiven Kopfes" : "Position unbekannt") + (D.sim() ? " (Simulation)" : "") : "Ins Bett klicken, um den Kopf dorthin zu fahren";
    })));
    var steps = el("div", { "class": "seg" }, [0.1, 1, 10, 50].map(function (s) {
      var b = el("button", { type: "button", text: H.de(s, s < 1 ? 1 : 0) + " mm", onclick: function () { ui.step = s; H.refresh(); } });
      v.on(function () { H.cls(b, ui.step === s ? "on" : ""); });
      return b;
    }));
    function arrow(icon, axis, dir) { return H.button(v, { icon: icon, cls: "icobtn", aria: axis + (dir > 0 ? " plus" : " minus"), title: axis + (dir > 0 ? " +" : " −"), reason: moveLock }, function () { jog(axis, dir); }); }
    var gap = function () { return el("span"); };
    var manual = W.card("Handsteuerung", "move", H.t(v, "span", { "class": "sm" }, function () { return moveLock() || "jede Fahrt wird bestätigt"; }), W.bd(
      el("div", { "class": "row", style: "justify-content:center;margin-bottom:12px" }, steps),
      el("div", { "class": "jog" },
        gap(), arrow("up", "Y", 1), gap(), gap(), arrow("up", "Z", 1),
        arrow("left", "X", -1), H.button(v, { icon: "home", cls: "icobtn", aria: "Referenzieren", title: "Alle referenzieren", reason: D.locked }, D.homeAll), arrow("right", "X", 1), gap(), el("b", { style: "text-align:center", text: "Z" }),
        gap(), arrow("down", "Y", -1), gap(), gap(), arrow("down", "Z", -1)),
      el("div", { "class": "row", style: "justify-content:center;margin-top:10px" }, H.button(v, { cls: "sm", label: "Motoren aus", reason: D.locked }, D.motorsOff))));
    var tilt = W.tiltCard(v);
    var zustand = W.card("D5X-Zustand", "cube", null, W.bd(W.kv(v, [
      ["X / Y / Z", function () { var p = D.position(); return p ? W.xyz([p[0], p[1], p[2]], 1) : "–"; }],
      ["Referenziert", function () { var h = D.homed(); return h === null ? "–" : h ? "ja" : "nein"; }],
      ["Wagen (mm)", function () { var c = D.val("d5x_kinematics", "carriage_z"); return Array.isArray(c) ? c.map(function (n) { return H.de(n, 0); }).join(" / ") : "–"; }],
      ["Trockenlauf", function () { var d = D.val("d5x_kinematics", "dry_run"); return d === null ? "–" : d ? "an" : "aus"; }],
      ["Geschwindigkeit", function () { var s = H.num(D.val("motion_report", "live_velocity")); return s === null ? "–" : H.unit(s, 0, "mm/s"); }]
    ])));
    var fetch = W.card("Werkzeug holen", "tool", null, H.block(v, { "class": "bd toolbtns" }, D.toolsKey, function (b) {
      var out = [];
      for (var i = 0; i < 8; i++) (function (i) {
        var t = D.tool(i);
        var btn = H.button(b, { cls: "sm", key: "get" + i, label: "T" + i, reason: function () { return D.locked() || (D.activeTool() === i ? "T" + i + " ist schon im Kopf" : null); } }, function () { D.changeTool(i); });
        btn.insertBefore(W.swatch(b, function () { return t.colour; }), btn.firstChild);
        btn.firstChild.style.cssText += ";width:11px;height:11px";
        b.on(function () { btn.classList.toggle("on", D.activeTool() === i); });
        out.push(btn);
      }(i));
      return out;
    }));
    var station = W.card("Prime-Station", "drop", null, W.bd(W.kv(v, [
      ["Füllstand", function () { var s = D.station(); return s.count === null ? "–" : Math.min(999, Math.round(s.count / s.limit * 100)) + " %"; }],
      ["Pellets", function () { var s = D.station(); return s.count === null ? "–" : s.count + " / " + s.limit; }]
    ]), H.t(v, "div", { "class": "hint", style: "margin-top:6px" }, function () { return D.connected() && D.station().count === null ? "Der Drucker meldet keinen Zähler (save_variables)." : ""; }),
      el("div", { "class": "row", style: "margin-top:10px" }, H.button(v, { cls: "sm", label: "Behälter geleert", reason: function () { return D.locked() || (D.station().count === null ? "Kein Zähler gemeldet" : null); } }, D.emptied))));
    return el("div", {}, head, lock, el("div", { "class": "grid mv start" }, left, el("div", { "class": "grid" }, W.cam(v, "K1", { zoom: 1.4 }), manual, tilt), el("div", { "class": "grid mvstate" }, zustand, fetch, station)));
  };

  // ---------- Konsole ----------
  var FILTERS = [["alle", "Alle"], ["cmd", "Befehle"], ["info", "Info"], ["wrn", "Warnung"], ["err", "Fehler"]];
  W.logPane = function (v, filter, empty, props) {
    var box = el("div", props), last = "";
    box.setAttribute("role", "log");
    var upd = function () {
      var lines = D.logLines().filter(filter).slice(-300);
      var key = lines.length + "|" + (lines.length ? lines[0].time + "|" + lines[lines.length - 1].time + lines[lines.length - 1].message : "") + "|" + empty();
      if (key === last) return;
      var sel = window.getSelection();
      if (last && sel && !sel.isCollapsed && box.contains(sel.anchorNode)) return;      // do not destroy a text selection
      var bottom = !last || box.scrollHeight - box.scrollTop - box.clientHeight < 30;
      last = key;
      box.textContent = "";
      if (!lines.length) box.appendChild(el("div", { "class": "t", text: empty() }));
      lines.forEach(function (l) {
        box.appendChild(el("div", {}, el("span", { "class": "t", text: H.clock(new Date(l.time * 1000), true) }), el("span", { "class": l.kind === "info" ? "" : l.kind, text: (l.kind === "cmd" ? "> " : "") + l.message })));
      });
      if (bottom) setTimeout(function () { box.scrollTop = box.scrollHeight; }, 0);
    };
    v.on(upd); upd();
    return box;
  };
  function sendCommand(script) {
    script = String(script || "").trim();
    if (!script) return;
    if (ui.cmds[ui.cmds.length - 1] !== script) ui.cmds.push(script);
    if (ui.cmds.length > 50) ui.cmds.shift();
    if (/^M112\b/i.test(script)) { D.emergency(); return; }
    if (D.offline() && !/^(FIRMWARE_RESTART|RESTART|STATUS|HELP)$/i.test(script)) { H.toast(D.offline(), "error"); return; }
    if (D.harmless(script)) { D.gcode(script); return; }
    var duringPrint = /^(PAUSE|RESUME|CANCEL_PRINT|M220\b.*|M221\b.*|SET_PIN\b.*|SET_FAN_SPEED\b.*)$/i.test(script);
    D.act({ title: "Befehl senden?", text: "Der Befehl kann den Drucker bewegen oder heizen.", script: script, ok: "Senden",
      lock: duringPrint ? D.offline : /^(FIRMWARE_RESTART|RESTART)$/i.test(script) ? function () { return D.connected() ? (D.printing() ? "Während des Drucks gesperrt" : null) : "Nicht verbunden"; } : D.locked });
  }
  P.konsole = function (v) {
    var seg = el("div", { "class": "seg" }, FILTERS.map(function (f) {
      var b = el("button", { type: "button", text: f[1], onclick: function () { ui.logFilter = f[0]; H.refresh(); } });
      v.on(function () { H.cls(b, ui.logFilter === f[0] ? "on" : ""); });
      return b;
    }));
    var head = W.heading("Konsole", "Klipper-Befehle und Meldungen", [seg, H.button(v, { icon: "x", label: "Leeren", title: "Leert nur die Anzeige" }, function () { D.logClear = Date.now() / 1000; D.local = []; var l = D.log[D.log.length - 1]; if (l) D.logClear = Math.max(D.logClear, l.time); H.refresh(); })]);
    var pane = W.logPane(v, function (l) { return ui.logFilter === "alle" || l.kind === ui.logFilter; }, function () { return !D.connected() ? "Nicht verbunden." : "Keine Zeilen."; }, { "class": "console" });
    var missing = H.block(v, {}, function () { return !!(D.connected() && D.logErr); }, function () {
      return D.connected() && D.logErr ? el("div", { "class": "note warn", text: "Der Drucker liefert kein Konsolen-Protokoll (/server/gcode_store). Hier stehen nur die von hier gesendeten Befehle und Fehler." }) : null;
    });
    var input = el("input", { type: "text", "class": "mono", placeholder: "Befehl eingeben, z. B. M105, STATUS, G28, T3", "aria-label": "Befehl", spellcheck: "false", autocomplete: "off", list: "gcodehelp", value: ui.cmdText });
    var pos = null;
    input.addEventListener("input", function () { ui.cmdText = input.value; });
    function submit() { var s = input.value; input.value = ""; ui.cmdText = ""; pos = null; sendCommand(s); }
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); submit(); }
      else if ((e.key === "ArrowUp" || e.key === "ArrowDown") && ui.cmds.length) {
        e.preventDefault();
        pos = pos === null ? ui.cmds.length : pos;
        pos = Math.max(0, Math.min(ui.cmds.length, pos + (e.key === "ArrowUp" ? -1 : 1)));
        input.value = ui.cmds[pos] || ""; ui.cmdText = input.value;
      }
    });
    var help = H.block(v, {}, function () { return D.help ? Object.keys(D.help).length : 0; }, function () {
      return el("datalist", { id: "gcodehelp" }, D.help ? Object.keys(D.help).sort().map(function (k) { return el("option", { value: k, label: String(D.help[k]) }); }) : []);
    });
    var send = H.button(v, { cls: "pri", icon: "send", label: "Senden", reason: function () { return D.connected() ? null : "Nicht verbunden"; } }, submit);
    var macros = [["G28", "Referenzfahrt", D.homeAll, D.locked], ["DX_SELFTEST", "Selbsttest", D.selftest, D.locked], ["DX_PRIME_STATION", "Wischen und Spülen", D.wipe, D.wipeLocked],
      ["M105", "Temperaturen", function () { D.gcode("M105"); }, D.offline], ["STATUS", "Status", function () { D.gcode("STATUS"); }, D.offline], ["M84", "Motoren aus", D.motorsOff, D.locked]];
    var side = el("div", { "class": "conside" }, W.cam(v, "K1", { zoom: 1.4 }), W.cam(v, "K3"), W.card("Makros", null, null, el("div", { "class": "bd macros" }, macros.map(function (m) {
      var b = H.button(v, { cls: "sm", reason: m[3] }, m[2]);
      H.add(b, [el("span", { "class": "mono", text: m[0] }), el("span", { "class": "muted ell", text: m[1] })]);
      return b;
    }))));
    return el("div", { "class": "page fit" }, head, el("div", { "class": "grid con" }, el("div", { "class": "conleft" }, missing, pane, el("div", { "class": "cmdline" }, input, send, help)), side));
  };

  // ---------- Verlauf ----------
  var ST = { completed: ["ok", "fertig"], in_progress: ["org", "läuft"], cancelled: ["warn", "abgebrochen"], error: ["err", "Fehler"], klippy_shutdown: ["err", "Abbruch (Klipper)"], klippy_disconnect: ["err", "Verbindung weg"], server_exit: ["err", "Server beendet"], interrupted: ["warn", "unterbrochen"] };
  // history of Moonraker; the phantom without history reports its jobs instead
  function jobs() {
    if (!D.connected()) return null;
    if (D.history && !D.histErr) return D.history.map(function (j) {
      var m = j.metadata || {}, s = ST[j.status] || ["gray", String(j.status || "–")];
      return { id: String(j.job_id || j.start_time), name: String(j.filename || "–"), tag: s, ok: j.status === "completed", bad: !/completed|in_progress/.test(j.status), start: j.start_time, dur: H.num(j.print_duration),
        grams: H.num(m.filament_weight_total) !== null && j.status === "completed" ? m.filament_weight_total : null, meters: H.num(j.filament_used) !== null ? j.filament_used / 1000 : null,
        layers: H.num(m.layer_count), changes: null, meta: m, exists: j.exists !== false };
    });
    if (D.sim() && D.phJobs) return D.phJobs.map(function (j) {
      var s = String(j.state || "–"), done = /^fertig, keine/.test(s), found = /^fertig, Fehler/.test(s);
      return { id: String(j.key || j.start), name: String(j.name || "–"), tag: [done ? "ok" : found || s === "Fehler" ? "err" : s === "abgebrochen" ? "warn" : "org", s], ok: done, bad: found || s === "Fehler" || s === "abgebrochen", start: j.start, dur: H.num(j.duration_s),
        grams: null, meters: H.num(j.filament_mm) !== null ? j.filament_mm / 1000 : null, layers: null, changes: H.num(j.changes), meta: {}, exists: true, findings: j.findings || [] };
    });
    return null;
  }
  function fil(j) { return j.grams !== null ? H.unit(j.grams, 0, "g") : H.unit(j.meters, 1, "m"); }
  function closeDrawer() { var d = document.getElementById("drawer"); d.className = ""; d.textContent = ""; ui.drawer = null; ui.drawerView = null; }
  W.closeDrawer = closeDrawer;
  function openDrawer(j) {
    var d = document.getElementById("drawer"), v = H.view();
    d.textContent = "";
    ui.drawer = j.id; ui.drawerView = v;
    var url = D.thumbUrl(j.name, j.meta);
    H.add(d, el("div", { "class": "row", style: "padding:14px 18px;border-bottom:1px solid var(--line2)" }, el("b", { "class": "grow", style: "font-size:15px;overflow-wrap:anywhere", text: j.name }), el("button", { type: "button", "class": "btn sm", "aria-label": "Schließen", onclick: closeDrawer }, H.ic("x"))));
    H.add(d, el("div", { style: "padding:16px 18px" }, W.thumb(url, "xl"),
      W.kv(v, [["Zustand", j.tag[1]], ["Start", H.when(j.start)], ["Dauer", H.dur(j.dur)], ["Filament", fil(j)], ["Schichten", j.layers === null ? "–" : String(j.layers)], ["Werkzeugwechsel", j.changes === null ? "–" : String(j.changes)],
        j.meta.layer_height ? ["Schichthöhe", H.unit(j.meta.layer_height, 2, "mm")] : null, j.meta.filament_type ? ["Material", String(j.meta.filament_type)] : null]),
      j.findings && j.findings.length ? el("div", { "class": "note err", style: "margin-top:12px", text: "Prüfung im Zwilling: " + j.findings.map(function (f) { return f.text || f.kind; }).filter(function (x, i, a) { return a.indexOf(x) === i; }).join(", ") }) : null,
      el("div", { "class": "sep" }),
      el("div", { "class": "row wrap" }, H.button(v, { icon: "refresh", label: "Nochmal drucken", reason: function () { return D.locked() || (j.exists ? null : "Die Datei liegt nicht mehr auf dem Drucker"); } }, function () { D.startPrint(j.name); }))));
    d.className = "show";
    d.querySelector("button").focus();
  }
  function csv(list) {
    function q(s) { s = String(s); if (/^[=+\-@\t\r]/.test(s)) s = "'" + s; return '"' + s.replace(/"/g, '""') + '"'; }
    return ["Auftrag;Zustand;Start;Dauer (s);Filament (m);Filament (g);Schichten;Werkzeugwechsel"].concat(list.map(function (j) {
      return [q(j.name), q(j.tag[1]), q(H.when(j.start)), j.dur === null ? "" : Math.round(j.dur), j.meters === null ? "" : H.de(j.meters, 2), j.grams === null ? "" : H.de(j.grams, 1), j.layers === null ? "" : j.layers, j.changes === null ? "" : j.changes].join(";");
    })).join("\r\n");
  }
  function copyCsv() {
    var list = jobs() || [];
    var area = el("textarea", { rows: "10", readonly: true, "aria-label": "CSV" });
    area.value = csv(list);
    H.dialog({ title: "Verlauf als CSV", content: [el("div", { "class": "hint", style: "margin-bottom:8px", text: list.length + " Aufträge. In die Zwischenablage kopieren und z. B. in Excel einfügen." }), area], ok: "Kopieren", cancel: "Schließen", focusOk: true }).then(function (yes) {
      if (!yes) return;
      var t = el("textarea", {}); t.value = csv(list); document.body.appendChild(t); t.select();
      var ok = false; try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      t.remove();
      H.toast(ok ? "CSV kopiert" : "Kopieren nicht möglich", ok ? "ok" : "error");
    });
  }
  P.verlauf = function (v) {
    var seg = el("div", { "class": "seg" }, [["alle", "Alle"], ["fertig", "Fertig"], ["probleme", "Probleme"]].map(function (f) {
      var b = el("button", { type: "button", text: f[1], onclick: function () { ui.histFilter = f[0]; H.refresh(); } });
      v.on(function () { H.cls(b, ui.histFilter === f[0] ? "on" : ""); });
      return b;
    }));
    var head = W.heading("Verlauf", H.t(v, "span", { "class": "sub2" }, function () { return !D.connected() ? "nicht verbunden" : D.histErr && D.sim() ? "Aufträge des Phantom-Druckers (Simulation)" : "die letzten 50 Aufträge dieses Druckers"; }),
      [seg, H.button(v, { icon: "copy", label: "Als CSV", reason: function () { return (jobs() || []).length ? null : "Keine Aufträge"; } }, copyCsv),
        H.button(v, { icon: "printer", label: "Datei drucken …", reason: D.locked }, function () { D.open("print_file"); })]);
    function total(k) { return D.totals ? H.num(D.totals[k]) : null; }
    function rate() { var l = (jobs() || []).filter(function (j) { return j.ok || j.bad; }); return l.length ? Math.round(l.filter(function (j) { return j.ok; }).length / l.length * 100) + " %" : "–"; }
    var stats = el("div", { "class": "grid cols4 stats", style: "margin-bottom:14px;gap:12px" }, [
      ["Drucke gesamt", "hist", function () { var t = total("total_jobs"); if (t !== null) return String(t); var l = jobs(); return D.sim() && l ? String(l.length) : "–"; }],
      ["Erfolgsquote (Liste)", "check", rate],
      ["Druckzeit gesamt", "clock", function () { var t = total("total_print_time"); return t === null ? "–" : H.de(t / 3600, t < 36000 ? 1 : 0) + " h"; }],
      ["Filament gesamt", "spool", function () { var t = total("total_filament_used"); return t === null ? "–" : H.unit(t / 1000, 0, "m"); }]
    ].map(function (s) { return el("div", { "class": "card" }, el("div", { "class": "bd row" }, el("span", { "class": "tag", style: "padding:8px" }, H.ic(s[1])), el("div", { "class": "grow" }, el("div", { "class": "muted mini", text: s[0] }), H.t(v, "div", { "class": "big" }, s[2])))); }));
    function shown() { return (jobs() || []).filter(function (j) { return ui.histFilter === "alle" || (ui.histFilter === "fertig" && j.ok) || (ui.histFilter === "probleme" && j.bad); }); }
    var table = el("div", { "class": "card" }, H.block(v, { "class": "tablewrap" }, function () { return [shown().map(function (j) { return [j.id, j.tag[1], j.dur]; }), jobs() === null, D.histErr, ui.histFilter, D.connected()]; }, function () {
      var list = shown();
      if (!list.length) return el("div", { "class": "bd muted", text: !D.connected() ? "Nicht verbunden." : jobs() === null ? (D.histErr ? "Der Drucker liefert keinen Verlauf (/server/history)." : "Verlauf wird geladen …") : "Keine Aufträge in dieser Auswahl." });
      var changes = list.some(function (j) { return j.changes !== null; }), layers = list.some(function (j) { return j.layers !== null; });
      return el("table", {}, el("thead", {}, el("tr", {}, el("th", { text: "" }), el("th", { text: "Auftrag" }), el("th", { text: "Zustand" }), el("th", { text: "Start" }), el("th", { "class": "num", text: "Dauer" }), el("th", { "class": "num", text: "Filament" }), layers ? el("th", { "class": "num", text: "Schichten" }) : null, changes ? el("th", { "class": "num", text: "Wechsel" }) : null)),
        el("tbody", {}, list.map(function (j) {
          var tr = el("tr", { "class": "click" + (ui.drawer === j.id ? " on" : ""), tabindex: "0", "data-key": "job" + j.id.replace(/[^a-z0-9]/gi, "_"), onclick: function () { openDrawer(j); }, onkeydown: function (e) { if (e.key === "Enter") openDrawer(j); } },
            el("td", { style: "width:46px" }, W.thumb(D.thumbUrl(j.name, j.meta))), el("td", { "class": "name", text: j.name }), el("td", {}, el("span", { "class": "tag " + j.tag[0], text: j.tag[1] })), el("td", { style: "white-space:nowrap", text: H.when(j.start) }),
            el("td", { "class": "num", text: H.dur(j.dur) }), el("td", { "class": "num", text: fil(j) }), layers ? el("td", { "class": "num", text: j.layers === null ? "–" : String(j.layers) }) : null, changes ? el("td", { "class": "num", text: j.changes === null ? "–" : String(j.changes) }) : null);
          return tr;
        })));
    }));
    function files() { return (D.files || []).slice().sort(function (a, b) { return (b.modified || 0) - (a.modified || 0); }).slice(0, 30); }
    var filesCard = W.card("Dateien auf dem Drucker", "layers", H.t(v, "span", { "class": "sm" }, function () { return D.files ? D.files.length + " Dateien, neueste zuerst" : ""; }), H.block(v, { "class": "tablewrap" }, function () { return [files().map(function (f) { return [f.path || f.filename, f.modified]; }), D.files === null, !!D.filesErr, D.connected()]; }, function (b) {
      var l = D.connected() ? files() : [];
      if (!l.length) return el("div", { "class": "bd muted", text: !D.connected() ? "Nicht verbunden." : D.filesErr ? "Die Dateiliste ist nicht erreichbar." : D.files ? "Keine Dateien." : "Wird geladen …" });
      return el("table", {}, el("thead", {}, el("tr", {}, el("th", { text: "Datei" }), el("th", { text: "Geändert" }), el("th", { "class": "num", text: "Größe" }), el("th", { text: "" }))), el("tbody", {}, l.map(function (f, i) {
        var name = String(f.path || f.filename || "");
        return el("tr", {}, el("td", { "class": "name", text: name }), el("td", { style: "white-space:nowrap", text: H.when(f.modified) }), el("td", { "class": "num", text: H.num(f.size) === null ? "–" : H.unit(f.size / 1048576, 1, "MB") }),
          el("td", { "class": "num" }, H.button(b, { cls: "sm", key: "print" + i, label: "Drucken", reason: D.locked }, function () { D.startPrint(name); })));
      })));
    }));
    filesCard.style.marginTop = "14px";
    return el("div", {}, head, stats, table, filesCard);
  };

  // ---------- Einstellungen ----------
  P.einstellungen = function (v) {
    var head = W.heading("Einstellungen", "Druckerzentrale · Änderungen werden sofort gespeichert");
    var select = el("select", { "aria-label": "Drucker", "data-key": "printer", style: "max-width:240px" });
    select.addEventListener("change", function () { H.send("select_printer", { id: select.value }); select.blur(); });
    var options = "";
    v.on(function () {
      var list = (D.hello && D.hello.printers) || [], key = JSON.stringify(list.map(function (p) { return [p.id, p.name]; }));
      if (document.activeElement === select) return;
      if (key !== options) { options = key; select.textContent = ""; list.forEach(function (p) { select.appendChild(el("option", { value: String(p.id), text: p.name || String(p.id) })); }); }
      var sel = D.hello ? String(D.hello.selected) : "";
      if (select.value !== sel) select.value = sel;
      select.disabled = !list.length;
    });
    var testOut = el("span", { "class": "tag gray" });
    v.on(function () { H.cls(testOut, "tag " + (D.connected() ? "ok" : "gray")); H.text(testOut, D.connected() ? "verbunden" : "nicht verbunden"); });
    var conn = W.card("Verbindung", "link", testOut, W.bd(
      W.setrow("Drucker", "aus den Druckern des Slicers", select),
      W.setrow("Adresse", "", H.t(v, "span", { "class": "r mono" }, function () { return D.base() || "–"; })),
      W.setrow("Zustand", "", H.t(v, "span", { "class": "r" }, function () { return (D.st && D.st.link) || (D.connected() ? "verbunden" : "nicht verbunden"); })),
      el("div", { "class": "row wrap", style: "margin-top:12px" },
        H.button(v, { cls: "pet", icon: "link", label: "Verbinden", reason: function () { return D.connected() ? "Schon verbunden" : D.hello ? null : "Kein Slicer"; } }, function () { H.send("connect", D.hello && D.hello.selected !== undefined ? { printer: D.hello.selected } : {}); }),
        H.button(v, { label: "Trennen", reason: function () { return D.connected() ? null : "Nicht verbunden"; } }, function () { H.send("disconnect"); }),
        H.button(v, { label: "Verbindung testen", reason: function () { return D.hello ? null : "Kein Slicer"; } }, function () { H.request("GET", "/server/info", undefined, 5000).then(function (r) { H.toast(r.ok ? "Verbindung in Ordnung (" + (D.klippyText()) + ")" : "Keine Antwort: " + r.error, r.ok ? "ok" : "error"); }); }),
        H.button(v, { label: "Gerätereiter" }, function () { D.open("device_tab"); }))));
    var cams = W.card("Kameras", "camera", null, W.bd(["K1", "K2", "K3"].map(function (id) {
      return W.setrow(id + " · " + W.CAMS[id], H.t(v, "small", {}, function () { var c = D.camera(id); return c ? c.stream || c.snapshot : "keine Adresse gemeldet"; }), W.toggle(v, id + " anzeigen", function () { return D.opt("cam_" + id, true); }, function (on) { D.setOpt("cam_" + id, on); }));
    }), W.setrow("Fehlererkennung (Obico)", "Schalter auf der Seite Druckstatus", H.t(v, "span", { "class": "r" }, W.obicoShort)), W.timelapseRow(v)));
    function note(title, sub, key) { return W.setrow(title, sub, W.toggle(v, title, function () { return D.opt(key, true); }, function (on) { D.setOpt(key, on); })); }
    var notes = W.card("Hinweise auf dieser Seite", "bell", null, W.bd(note("Druck fertig", "", "note_done"), note("Druckfehler", "gemeldet von Klipper", "note_error"), note("Filament fast leer", "unter 100 g laut Slicer", "note_spool"),
      el("div", { "class": "hint", style: "margin-top:8px", text: "Die Hinweise erscheinen nur, solange die Druckerzentrale läuft. Nachrichten auf das Handy gibt es noch nicht." })));
    function twinText() {
      var t = D.st && D.st.twin;
      if (!D.st || t === undefined || t === null) return "–";
      if (typeof t === "string") return t;
      if (typeof t === "boolean") return t ? "erreichbar" : "nicht erreichbar";
      var ok = t.ok !== undefined ? t.ok : t.connected;
      return [ok === undefined ? null : ok ? "erreichbar" : "nicht erreichbar", t.url || t.address, t.text || t.message || t.version].filter(Boolean).join(" · ") || "–";
    }
    var twin = W.card("Digitaler Zwilling", "cube", null, W.bd(
      W.setrow("Dienst laut Slicer", "prüft Fahrten, z. B. beim Anteachen", H.t(v, "span", { "class": "r" }, twinText)),
      W.setrow("Dieser Drucker", "", H.t(v, "span", { "class": "r" }, function () { return !D.connected() ? "–" : D.sim() ? "Phantom-Drucker (Simulation)" : "keine Simulation erkannt"; })),
      H.block(v, {}, D.sim, function (b) {
        if (!D.sim()) return null;
        return W.setrow("Wiedergabe-Geschwindigkeit", "nur beim Phantom-Drucker", el("div", { "class": "seg" }, [1, 20, 50, 100].map(function (x) {
          var btn = el("button", { type: "button", text: x + "×", onclick: function () { D.post("/phantom/speed?x=" + x, undefined, "Wiedergabe " + x + "×"); } });
          b.on(function () { H.cls(btn, D.live && Math.round(D.live.time_scale) === x ? "on" : ""); });
          return btn;
        })));
      }),
      H.block(v, {}, D.sim, function (b) {
        if (!D.sim()) return null;
        return W.setrow("Platte", "Fertigen Druck oder Zeichnung (mit Blatt) im Twin wegnehmen", H.button(v, { label: "Platte leeren", reason: function () { return D.live && D.live.can_clear ? null : "Nichts auf der Platte oder es l\u00e4uft noch"; } }, function () { D.post("/phantom/platte_leeren", undefined, "Platte geleert"); }));
      })));
    var station = W.card("Prime-Station und Köpfe", "drop", null, W.bd(
      W.setrow("Zähler der Prime-Station", "", H.t(v, "span", { "class": "r" }, function () { var s = D.station(); return s.count === null ? "–" : s.count + " / " + s.limit + " Pellets"; })),
      el("div", { "class": "row wrap", style: "margin-top:12px" },
        H.button(v, { label: "Behälter geleert", reason: function () { return D.locked() || (D.station().count === null ? "Kein Zähler gemeldet" : null); } }, D.emptied),
        H.button(v, { icon: "target", label: "Anteach-Assistent" }, function () { D.open("anteach"); }),
        H.button(v, { icon: "gear", label: "Service" }, function () { D.open("service"); }),
        H.button(v, { icon: "tool", label: "Werkzeugköpfe" }, function () { D.open("toolheads_tab"); }))));
    var look = W.card("Darstellung", "eye", null, W.bd(W.setrow("Hell oder dunkel", "wird im Slicer eingestellt", H.t(v, "span", { "class": "r" }, function () { return document.documentElement.dataset.theme === "dark" ? "Dunkel" : "Hell"; })),
      el("div", { "class": "row", style: "margin-top:12px" }, H.button(v, { icon: "gear", label: "Slicer-Einstellungen" }, function () { D.open("preferences"); }))));
    var safety = W.card("Sicherheit", "shield", null, W.bd(
      W.setrow("Not-Aus", "unten links, auf jeder Seite", el("span", { "class": "tag ok", text: "immer an" })),
      W.setrow("Fahren und Heizen bestätigen", "vor jedem Befehl", el("span", { "class": "tag ok", text: "immer an" })),
      W.setrow("Handsteuerung während des Drucks sperren", "", el("span", { "class": "tag ok", text: "immer an" })),
      el("div", { "class": "row", style: "margin-top:12px" }, H.button(v, { cls: "danger", label: "Firmware neu starten", reason: function () { return D.connected() ? (D.printing() ? "Während des Drucks gesperrt" : null) : "Nicht verbunden"; } }, D.firmwareRestart))));
    var info = W.card("Info", "gear", null, W.bd(W.kv(v, [
      ["Drucker", function () { return D.printerName(); }], ["Klipper", D.klippyText],
      ["Klipper-Version", function () { return (D.pinfo && D.pinfo.software_version) || "–"; }],
      ["Moonraker", function () { return (D.info && D.info.moonraker_version) || "–"; }],
      ["Rechner", function () { return (D.pinfo && D.pinfo.hostname) || "–"; }],
      ["Prozessor", function () { var c = D.sys && D.sys.cpu_info; return c ? c.cpu_desc || c.model || "–" : "–"; }],
      ["System", function () { var d = D.sys && D.sys.distribution; return d ? d.name || "–" : "–"; }]
    ])));
    return el("div", {}, head, el("div", { "class": "grid cols2 start" }, conn, cams, notes, twin, station, look, safety, info));
  };
}());
