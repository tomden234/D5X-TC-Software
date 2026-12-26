// D5XSlicer (DTC) - Druckerzentrale, section "Kalibrieren". License: AGPL-3.0.
// Classic script, used by the hub page: window.D5XCalib.mount(container, api) once,
// .update(state) for every state message, .visible(bool). All data goes in through textContent.
(function () {
  "use strict";

  var CAMS = [
    { id: "K1", role: "Übersicht" },
    { id: "K2", role: "Bett und Werkzeug" },
    { id: "K3", role: "Erste Schicht" },
    { id: "K4", role: "Werkzeugbahnhof" }
  ];
  var TOOLS = [0, 1, 2, 3, 4, 5, 6, 7];
  // machine calibration (06.12.2026): towers on top, nozzle on the bed, mesh. script = Klipper macro (d5x_calibrate.cfg)
  var MACH = [
    { id: "t1", title: "Turm 1 oben", help: "Wagen 1 allein zum Endschalter oben.", script: "DX_CAL_TOWER TOWER=1", button: "Antasten",
      ask: "Turm 1 fährt allein zu seinem Endschalter oben. Bauraum frei?" },
    { id: "t2", title: "Turm 2 oben", help: "Wagen 2 allein zum Endschalter oben.", script: "DX_CAL_TOWER TOWER=2", button: "Antasten",
      ask: "Turm 2 fährt allein zu seinem Endschalter oben. Bauraum frei?" },
    { id: "t3", title: "Turm 3 oben", help: "Wagen 3 allein zum Endschalter oben.", script: "DX_CAL_TOWER TOWER=3", button: "Antasten",
      ask: "Turm 3 fährt allein zu seinem Endschalter oben. Bauraum frei?" },
    { id: "top", title: "Alle drei Türme oben", help: "Türme 1, 2, 3 einzeln, dann alle zusammen. Danach ist oben kalibriert.", script: "DX_CAL_TOP", button: "Oben kalibrieren",
      ask: "Die Türme 1, 2 und 3 fahren nacheinander einzeln zum Endschalter oben, danach alle drei zusammen. Bauraum frei?" },
    { id: "bed", title: "Düse auf dem Bett", help: "T0, Düse kalt: fünfmal in der Mitte aufsetzen. Das ist Z 0.", script: "DX_CAL_BED", button: "Aufsetzen",
      ask: "Der Kopf holt T0 (kalt) und setzt die Düse fünfmal in der Bettmitte auf. Bett frei und leer?" },
    { id: "mesh", title: "Bettnetz", help: "Einmal in der Mitte aufsetzen, dann das Netz messen.", script: "DX_CAL_MESH", button: "Netz messen",
      ask: "Der Kopf setzt einmal in der Mitte auf und misst dann das Bettnetz. Bett frei und leer?" }
  ];

  var api = null, root = null, ui = {}, state = null, isVisible = false, timer = 0, gen = 0;
  var S;

  function fresh() {
    return {
      base: null, sim: false, simCam: false,
      extra: {},              // printer objects asked for here, if the state message lacks them
      cams: null,             // list from GET /d5x/cameras
      camService: "unknown",  // unknown | ok | missing | error
      camError: "",
      flowId: null, flow: null, flowBusy: false,
      selected: {},
      mach: null,             // machine calibration started here: { id, error }
      run: null,              // measurement started here
      lines: [], remoteLines: false,
      last: {}                // time of the last poll per kind
    };
  }
  S = fresh();

  // ---- DOM helpers ----
  function el(tag, props) {
    var e = document.createElement(tag), k, i;
    for (k in props || {}) {
      if (props[k] === undefined || props[k] === null) continue;
      if (k === "text") e.textContent = props[k];
      else if (k === "class") e.className = props[k];
      else if (k.indexOf("on") === 0) e.addEventListener(k.slice(2), props[k]);
      else e.setAttribute(k, props[k]);
    }
    for (i = 2; i < arguments.length; i++) {
      var c = arguments[i];
      if (c === null || c === undefined || c === false) continue;
      e.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    }
    return e;
  }
  function text(e, t) { t = String(t); if (e.textContent !== t) e.textContent = t; }
  function cls(e, c) { if (e.className !== c) e.className = c; }
  function show(e, on) { if (e.hidden === !!on) e.hidden = !on; }
  function off(b, disabled, why) {
    if (b.disabled !== !!disabled) b.disabled = !!disabled;
    var t = disabled && why ? why : "";
    if (b.title !== t) b.title = t;
  }
  function button(label, kind, click) {
    return el("button", { type: "button", class: "dxc-btn" + (kind ? " " + kind : ""), text: label, onclick: click });
  }
  function num(v, digits) {
    return typeof v === "number" && isFinite(v) ? v.toFixed(digits).replace(".", ",") : "–";
  }
  function when(unix) {
    if (typeof unix !== "number" || !(unix > 0)) return "–";
    var d = new Date(unix * 1000);
    function p(n) { return (n < 10 ? "0" : "") + n; }
    return p(d.getDate()) + "." + p(d.getMonth() + 1) + "." + d.getFullYear() + ", " + p(d.getHours()) + ":" + p(d.getMinutes());
  }

  function shortWhen(unix) { return when(unix).replace(/\.\d{4},/, "."); }

  // ---- state helpers ----
  function obj(name) {
    var st = state && state.status;
    if (st && st[name]) return st[name];
    return S.extra[name] || null;
  }
  function connected() { return !!(state && state.connected); }
  function printState() { var p = obj("print_stats"); return p && p.state; }
  function offsets() { return obj("d5x_tool_offsets"); }
  function notHomed() {
    var th = obj("toolhead");
    return !!th && typeof th.homed_axes === "string" && !/x.*y.*z/.test(th.homed_axes);
  }
  function measureBlocked() { return blocked() || (notHomed() ? "Erst referenzieren (G28)." : ""); }
  function measuring() { var o = offsets(); return !!(S.run && !S.run.done) || !!(o && o.running); }
  function simulated() {
    if (!connected()) return false;
    var o = offsets(), t = state && state.twin;
    return S.sim || S.simCam || !!(o && o.simulated) || !!(t && typeof t === "object" && (t.simulation || t.d5x_simulation));
  }
  // why the machine must not move now; "" = free
  function blocked() {
    if (!connected()) return "Kein Drucker verbunden.";
    if (state.klippy && state.klippy !== "ready") return "Der Drucker ist nicht bereit (" + state.klippy + ").";
    var p = printState();
    if (p === "printing") return "Während eines Drucks gesperrt.";
    if (p === "paused") return "Während eines pausierten Drucks gesperrt.";
    if (measuring()) return "Eine Werkzeugmessung läuft.";
    if (machBusy()) return "Eine Maschinenkalibrierung läuft.";
    if (S.flow && S.flow.state === "running") return "Eine Kamerakalibrierung läuft.";
    return "";
  }
  function request(method, path, body, timeout) {
    var g = gen;
    return Promise.resolve()
      .then(function () { return api.request(method, path, body, timeout); })
      .catch(function (e) { return { ok: false, status: 0, error: String(e && e.message || e) }; })
      .then(function (r) {
        if (g !== gen) return new Promise(function () {});   // answer of the printer used before
        return r || { ok: false, status: 0, error: "keine Antwort" };
      });
  }
  function result(r) { return r && r.ok && r.body && r.body.result !== undefined ? r.body.result : null; }
  function failure(r) {
    var b = r && r.body;
    if (b && b.error && b.error.message) return b.error.message;
    if (r && r.error) return r.error;
    return r && r.status ? "Fehler " + r.status : "keine Antwort";
  }

  // ---- building ----
  function build(container) {
    root = el("div", { class: "dxcal" });
    ui.sim = el("span", { class: "dxc-badge orange", text: "Simulation" });
    ui.block = el("div", { class: "dxc-note warn", role: "status" });

    // overview
    ui.step = [];
    var steps = el("ol", { class: "dxc-order" });
    [["Kameras", "K1, dann K2, dann K3.", "cams"],
     ["Docks anteachen", "Jedes eingesetzte Werkzeug einmal.", "tools"],
     ["Werkzeugversatz messen", "Erst wenn Kamera K3 kalibriert ist und die Docks stimmen.", "tools"]
    ].forEach(function (s, i) {
      var status = el("span", { class: "dxc-badge", text: "–" });
      ui.step.push(status);
      var go = button("Ansehen", "sm", function () { ui[s[2]].scrollIntoView({ behavior: "smooth", block: "start" }); });
      steps.appendChild(el("li", { class: "dxc-card dxc-step" },
        el("span", { class: "dxc-no", text: String(i + 1) }),
        el("div", { class: "dxc-grow" }, el("strong", { text: s[0] }), el("div", { class: "dxc-small", text: s[1] }),
          el("div", { class: "dxc-row" }, status, go))));
    });
    root.appendChild(el("section", null,
      el("div", { class: "dxc-title" }, el("h2", { text: "Alles kalibrieren" }), ui.sim),
      el("p", { class: "dxc-lead", text: "In dieser Reihenfolge vorgehen. Vor jeder Bewegung fragt die Seite nach." }),
      ui.block, steps));

    // machine: towers on top, nozzle on the bed, mesh
    ui.mach = {};
    ui.machNote = el("div", { class: "dxc-note warn", role: "status" });
    var machList = el("ol", { class: "dxc-order" });
    MACH.forEach(function (m, i) {
      var badge = el("span", { class: "dxc-badge", text: "–" });
      var val = el("div", { class: "dxc-small", text: "" });
      var go = button(m.button, "sm", function () { machRun(m); });
      ui.mach[m.id] = { badge: badge, val: val, go: go };
      machList.appendChild(el("li", { class: "dxc-card dxc-step" },
        el("span", { class: "dxc-no", text: String(i + 1) }),
        el("div", { class: "dxc-grow" }, el("strong", { text: m.title }), el("div", { class: "dxc-small", text: m.help }), val,
          el("div", { class: "dxc-row" }, badge, go))));
    });
    ui.machAll = button("Alles nacheinander", "primary", function () {
      machRun({ id: "all", title: "Maschine kalibrieren", script: "DX_CALIBRATE",
                ask: "Erst die Türme oben (einzeln, dann zusammen), dann die Düse auf dem Bett, dann das Bettnetz. Das dauert einige Minuten. Bauraum und Bett frei?" });
    });
    ui.machHome = button("Referenzieren (G28)", "", home);
    ui.machSection = el("section", null, el("h2", { text: "Maschine: oben, Düse, Bett" }),
      el("p", { class: "dxc-lead", text: "Erst die drei Türme oben antasten, dann unten die Düse auf das Bett setzen und das Netz messen. Die Düse ist die Sonde (Wägezelle im INDX-Kopf), es ist keine zusätzliche Sonde nötig." }),
      ui.machNote, el("div", { class: "dxc-row dxc-bar" }, ui.machHome, ui.machAll), machList);
    root.appendChild(ui.machSection);

    // cameras
    ui.camNote = el("div", { class: "dxc-note warn" });
    ui.camGrid = el("div", { class: "dxc-cams" });
    ui.cam = {};
    CAMS.forEach(function (c) { ui.cam[c.id] = camCard(c); ui.camGrid.appendChild(ui.cam[c.id].card); });
    ui.flow = flowPanel();
    ui.cams = el("section", null, el("h2", { text: "Kameras" }), ui.camNote, ui.camGrid, ui.flow.card);
    root.appendChild(ui.cams);

    // tool slots
    ui.all = button("Alle auswählen", "", function () { TOOLS.forEach(function (t) { S.selected[t] = true; }); render(); });
    ui.none = button("Auswahl leeren", "", function () { S.selected = {}; render(); });
    ui.measureSel = button("Ausgewählte messen", "primary", function () { measure(selection()); });
    ui.measureAll = button("Alle messen", "", function () { measure(TOOLS.slice()); });
    ui.home = button("Referenzieren (G28)", "", home);
    ui.homeNote = el("span", { class: "dxc-small", text: "Zum Messen muss der Drucker zuerst referenziert werden." });
    ui.tool = [];
    var grid = el("div", { class: "dxc-tools" });
    TOOLS.forEach(function (t) { ui.tool[t] = toolCard(t); grid.appendChild(ui.tool[t].card); });
    ui.run = runPanel();
    ui.tools = el("section", null, el("h2", { text: "Werkzeugwechsler T0–T7" }),
      el("div", { class: "dxc-row dxc-bar" }, ui.home, ui.measureSel, ui.measureAll, ui.all, ui.none, ui.homeNote),
      ui.run.card, grid);
    root.appendChild(ui.tools);
    container.appendChild(root);
  }

  function pair(label) {
    var v = el("dd", { text: "–" });
    return { dt: el("dt", { text: label }), dd: v };
  }
  function list(pairs) {
    var d = el("dl", { class: "dxc-facts" });
    pairs.forEach(function (p) { d.appendChild(p.dt); d.appendChild(p.dd); });
    return d;
  }

  function camCard(c) {
    var u = { id: c.id, loading: false, fails: 0 };
    u.role = el("span", { class: "dxc-small", text: c.role });
    u.badge = el("span", { class: "dxc-badge dxc-end", text: "–" });
    u.img = el("img", { alt: "Bild der Kamera " + c.id });
    u.img.hidden = true;
    u.none = el("span", { text: "Kein Bild" });
    u.date = pair("Kalibriert am");
    u.err = pair("Fehler");
    u.summary = el("div", { class: "dxc-small dxc-summary" });
    u.start = button("Kalibrieren", "primary", function () { openFlow(c.id); });
    u.card = el("div", { class: "dxc-card dxc-cam " + c.id.toLowerCase() },
      el("div", { class: "dxc-head" }, el("strong", { text: c.id }), u.role, u.badge),
      el("div", { class: "dxc-pic" }, u.img, u.none),
      list([u.date, u.err]), u.summary,
      el("div", { class: "dxc-row dxc-foot" }, u.start));
    return u;
  }

  function flowPanel() {
    var u = {};
    u.title = el("strong", { text: "" });
    u.badge = el("span", { class: "dxc-badge", text: "–" });
    u.close = button("Schließen", "sm dxc-end", closeFlow);
    u.step = el("div", { class: "dxc-now" });
    u.bar = el("i");
    u.progress = el("div", { class: "dxc-progress", role: "progressbar", "aria-label": "Fortschritt" }, u.bar);
    u.percent = el("span", { class: "dxc-small", text: "" });
    u.message = el("div", { class: "dxc-note" });
    u.steps = el("ol", { class: "dxc-steps" });
    u.stepsKey = "";
    u.result = el("div", { class: "dxc-result" });
    u.resultKey = "";
    u.start = button("Starten", "primary", function () { flowAction("start"); });
    u.next = button("Weiter", "primary", function () { flowAction("next"); });
    u.cancel = button("Abbrechen", "", function () { flowAction("cancel"); });
    u.reset = button("Zurücksetzen", "danger", function () { flowAction("reset"); });
    u.card = el("div", { class: "dxc-card dxc-flow" },
      el("div", { class: "dxc-head" }, u.title, u.badge, u.close),
      u.step, el("div", { class: "dxc-row" }, u.progress, u.percent), u.message, u.steps, u.result,
      el("div", { class: "dxc-row dxc-foot" }, u.start, u.next, u.cancel, u.reset));
    u.card.hidden = true;
    return u;
  }

  function toolCard(t) {
    var u = {};
    u.check = el("input", { type: "checkbox", "aria-label": "T" + t + " auswählen", onchange: function () { S.selected[t] = u.check.checked; render(); } });
    u.badge = el("span", { class: "dxc-badge dxc-end" });
    u.swatch = el("span", { class: "dxc-swatch" });
    u.filament = el("span", { class: "dxc-filament", text: "–" });
    u.dock = pair("Dock");
    u.source = pair("Quelle");
    u.offset = pair("Versatz");
    u.time = pair("Stand");
    u.teach = button("Dock anteachen", "", function () { teach(t); });
    u.card = el("div", { class: "dxc-card dxc-tool" },
      el("label", { class: "dxc-head" }, u.check, el("strong", { text: "T" + t }), u.badge),
      el("div", { class: "dxc-spool" }, u.swatch, u.filament),
      list([u.dock, u.source, u.offset, u.time]),
      el("div", { class: "dxc-row dxc-foot" }, u.teach));
    return u;
  }

  function runPanel() {
    var u = {};
    u.title = el("strong", { text: "" });
    u.close = button("Schließen", "sm dxc-end", function () { S.run = null; S.lines = []; render(); });
    u.bar = el("i");
    u.progress = el("div", { class: "dxc-progress", role: "progressbar", "aria-label": "Fortschritt der Messung" }, u.bar);
    u.percent = el("span", { class: "dxc-small", text: "" });
    u.note = el("div", { class: "dxc-note" });
    u.log = el("pre", { class: "dxc-log" });
    u.card = el("div", { class: "dxc-card dxc-run" },
      el("div", { class: "dxc-head" }, u.title, u.close),
      el("div", { class: "dxc-row" }, u.progress, u.percent), u.note, u.log);
    u.card.hidden = true;
    return u;
  }

  // ---- cameras ----
  function camInfo(id) {
    var l = S.cams || [];
    for (var i = 0; i < l.length; i++) if (String(l[i].id).toUpperCase() === id) return l[i];
    return null;
  }
  function absolute(url) {
    if (!url) return "";
    if (/^(https?:|data:)/i.test(url)) return url;
    return String(state && state.base || "").replace(/\/$/, "") + (url.charAt(0) === "/" ? "" : "/") + url;
  }
  function snapshotUrl(id) {
    var w = state && state.webcams || [], re = new RegExp("(^|[^a-z0-9])" + id + "($|[^0-9])", "i");
    for (var i = 0; i < w.length; i++) if (re.test(w[i].name || "") && w[i].snapshot_url) return absolute(w[i].snapshot_url);
    var c = camInfo(id);
    return c ? absolute(c.snapshot) : "";
  }
  function clearPicture(id) {
    var u = ui.cam[id];
    u.loading = false; u.fails = 0; u.img.hidden = true; u.img.removeAttribute("src"); show(u.none, true); text(u.none, "Kein Bild");
  }
  // load the next picture aside and swap when it is there: no flicker
  function loadPicture(id) {
    var u = ui.cam[id], url = connected() ? snapshotUrl(id) : "";
    if (!url) { u.img.hidden = true; u.img.removeAttribute("src"); show(u.none, true); text(u.none, "Kein Bild"); return; }
    if (u.loading && Date.now() - u.loading < 8000) return;
    var started = u.loading = Date.now(), g = gen, probe = new Image();
    if (u.img.hidden && !u.fails) text(u.none, "Kamera startet …");
    var next = /^data:/i.test(url) ? url : url + (url.indexOf("?") < 0 ? "?" : "&") + "t=" + started;
    probe.onload = function () {
      if (g !== gen || u.loading !== started) return;
      u.loading = false; u.fails = 0; u.img.src = next; u.img.hidden = false; show(u.none, false);
    };
    probe.onerror = function () {
      if (g !== gen || u.loading !== started) return;
      u.loading = false;
      if (++u.fails < 3 && !u.img.hidden) return;    // keep the last picture over a short gap
      u.img.hidden = true; show(u.none, true); text(u.none, "Kein Bild – neuer Versuch");
    };
    probe.src = next;
  }

  function loadCameras() {
    S.last.cams = Date.now();
    request("GET", "/d5x/cameras").then(function (r) {
      var res = result(r);
      if (res && Array.isArray(res.cameras)) {
        S.cams = res.cameras; S.camService = "ok";
        S.simCam = !!res.simulated || res.cameras.some(function (c) { return c.simulated; });
      } else if (r.status === 404) { S.cams = null; S.camService = "missing"; closeFlow(); }
      else { S.cams = null; S.camService = "error"; S.camError = failure(r); }
      render();
    });
  }

  function openFlow(id) {
    S.flowId = id; S.flow = null; S.flowError = "";
    render();
    loadFlow();
    ui.flow.card.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  function closeFlow() {
    if (S.flow && S.flow.state === "running") return;
    S.flowId = null; S.flow = null; S.flowError = "";
    render();
  }
  function takeFlow(id, r) {
    if (S.flowId !== id) return;
    var res = result(r);
    if (res) {
      var before = S.flow && S.flow.state;
      S.flow = res; S.flowError = "";
      if (res.simulated) S.simCam = true;
      if (before === "running" && res.state !== "running") loadCameras();
    } else S.flowError = r.status === 404 ? "Der Kameradienst kennt " + id + " nicht." : failure(r);
    render();
  }
  function loadFlow() {
    var id = S.flowId;
    if (!id) return;
    S.last.flow = Date.now();
    request("GET", "/d5x/cameras/" + id).then(function (r) { takeFlow(id, r); });
  }
  function flowAction(action) {
    var id = S.flowId;
    if (!id || S.flowBusy) return;
    var ask = Promise.resolve(true);
    if (action === "start") ask = api.confirm("Kamera " + id + " kalibrieren",
      "Die Kalibrierung beginnt. Der Drucker kann sich dabei bewegen. Bauraum frei?", "Starten");
    if (action === "reset") ask = api.confirm("Kalibrierung zurücksetzen",
      "Die gespeicherte Kalibrierung der Kamera " + id + " wird verworfen.", "Zurücksetzen");
    var g = gen;
    Promise.resolve(ask).then(function (yes) {
      if (!yes || g !== gen || S.flowId !== id) return;
      // the printer may have changed while the question was open
      if (action === "start" || action === "next") {
        var why = flowBlocked();
        if (why) { api.toast("error", why); return; }
      }
      S.flowBusy = true; render();
      request("POST", "/d5x/cameras/" + id + "/calibrate", { action: action }, 120000).then(function (r) {
        S.flowBusy = false;
        if (!r.ok) api.toast("error", "Kamera " + id + ": " + failure(r));
        takeFlow(id, r);
        if (!result(r)) loadFlow();
        if (action !== "next") loadCameras();
      });
    });
  }
  // as blocked(), but the own running flow does not count
  function flowBlocked() {
    var keep = S.flow;
    S.flow = null;
    var why = blocked();
    S.flow = keep;
    return why;
  }

  // ---- tool slots ----
  function selection() { return TOOLS.filter(function (t) { return S.selected[t]; }); }
  function toolInfo(t) {
    var l = state && state.tools || [];
    for (var i = 0; i < l.length; i++) if (l[i] && l[i].index === t) return l[i];
    return null;
  }
  function offsetOf(t) {
    var o = offsets();
    return o && o.tools && o.tools[String(t)] || null;
  }
  function dockOf(t) {
    var sv = obj("save_variables"), v = sv && sv.variables || null;
    var cad = [[-147, -105, -63, -21, -189, 189, 21, 63, 105, 147][t], -271, 510], taught = 0;   // CAD v23
    var p = ["x", "y", "z"].map(function (axis, i) {
      var s = v && v["d5x_dock_t" + t + "_" + axis];
      if (s !== undefined && s !== null && isFinite(Number(s))) { taught++; return Number(s); }
      return cad[i];
    });
    var source = !v ? "CAD v23, Anlernstand unbekannt" : taught === 3 ? "angelernt" : taught ? "teilweise angelernt" : "CAD v23";
    return { text: p.map(function (n) { return String(Math.round(n * 100) / 100).replace(".", ","); }).join(" / "), source: source, taught: taught === 3, known: !!v };
  }
  function teach(t) {
    var why = blocked();
    if (why) { api.toast("error", why); return; }
    api.open("anteach", t);
  }

  function home() {
    if (blocked()) return;
    var g = gen;
    Promise.resolve(api.confirm("Referenzieren", "Der Drucker fährt jetzt in die Referenzposition. Bauraum frei?", "Referenzieren")).then(function (yes) {
      if (!yes || g !== gen) return;
      var why = blocked();
      if (why) { api.toast("error", why); return; }
      S.homing = true; render();
      request("POST", "/printer/gcode/script", { script: "G28" }, 180000).then(function (r) {
        S.homing = false;
        if (!r.ok) api.toast("error", "Referenzieren: " + failure(r));
        loadObjects(); render();
      });
    });
  }

  function measure(tools) {
    if (!tools.length || measureBlocked()) return;
    var names = tools.map(function (t) { return "T" + t; }).join(", "), g = gen;
    Promise.resolve(api.confirm("Werkzeugversatz messen",
      "Gemessen wird: " + names + ". Der Drucker wechselt die Werkzeuge, fährt zur Bettmitte und vor die Kamera K3. " +
      "Bauraum und Bett müssen frei sein. Stoppen geht nur mit dem Not-Halt.", "Messen")).then(function (yes) {
      if (!yes || g !== gen) return;
      var why = measureBlocked();
      if (why) { api.toast("error", why); return; }
      var before = {};
      tools.forEach(function (t) { var o = offsetOf(t); before[t] = o ? o.time : null; });
      // remember where the console ends now, so only lines of this run are shown
      request("GET", "/server/gcode_store?count=200").then(function (r) {
        var res = result(r), s = res && res.gcode_store || [];
        var again = measureBlocked();
        if (again) { api.toast("error", again); return; }
        if (S.run && !S.run.done) return;
        var run = S.run = { tools: tools, before: before, done: false, error: "", reported: {}, mark: s.length ? s[s.length - 1].time : 0 };
        S.lines = [];
        render();
        var script = "DX_CAL_TOOLS TOOLS=" + tools.join(",");
        request("POST", "/printer/gcode/script", { script: script }, 180000 * tools.length).then(function (a) {
          if (S.run !== run) return;
          run.answered = Date.now();
          if (!a.ok) {
            // a time-out of the request does not end the measurement on the printer
            var o = offsets();
            if (o && o.running) { run.lost = true; return; }
            run.error = failure(a); run.done = true;
            api.toast("error", "Messung: " + run.error);
          }
          loadLog(true);
          loadObjects();
          render();
        });
      });
    });
  }

  // ---- machine calibration ----
  // what is known: the twin shows the object d5x_calibration, the real printer keeps the numbers in save_variables
  function machState() {
    var c = obj("d5x_calibration"), sv = obj("save_variables"), v = sv && sv.variables || {}, r = { towers: {}, running: false };
    if (c) {
      r.running = !!c.running; r.step = c.step || null; r.simulated = !!c.simulated;
      ["1", "2", "3"].forEach(function (k) { if (c.towers && c.towers[k]) r.towers[k] = c.towers[k].offset_mm; });
      r.top = c.top ? { ok: c.top.ok !== false, spread: c.top.spread_mm } : null;
      r.bed = c.bed ? c.bed.z0_mm : null;
      r.mesh = c.mesh ? c.mesh : null;
      return r;
    }
    ["1", "2", "3"].forEach(function (k) { var x = v["d5x_tower_" + k + "_offset"]; if (x !== undefined) r.towers[k] = Number(x); });
    r.top = Number(v.d5x_top_ok) === 1 ? { ok: true, spread: Number(v.d5x_top_spread) } : null;
    r.bed = v.d5x_bed_z0 !== undefined ? Number(v.d5x_bed_z0) : null;
    r.mesh = Number(v.d5x_mesh_ok) === 1 ? { points: null } : null;
    return r;
  }
  function machBusy() { var m = machState(); return !!(S.mach && !S.mach.done) || m.running; }

  function machRun(m) {
    var why = measureBlocked();
    if (!why && machBusy()) why = "Eine Kalibrierung läuft.";
    if (why) { api.toast("error", why); return; }
    var g = gen;
    Promise.resolve(api.confirm(m.title, m.ask, "Starten")).then(function (yes) {
      if (!yes || g !== gen) return;
      var again = measureBlocked();
      if (again) { api.toast("error", again); return; }
      var run = S.mach = { id: m.id, title: m.title, done: false, error: "" };
      render();
      request("POST", "/printer/gcode/script", { script: m.script }, 900000).then(function (a) {
        if (S.mach !== run) return;
        run.done = true;
        if (!a.ok) { run.error = failure(a); api.toast("error", m.title + ": " + run.error); }
        loadObjects(); render();
      });
    });
  }

  function renderMachine(why) {
    var m = machState(), busy = machBusy(), run = S.mach;
    var blockedWhy = why || (notHomed() ? "Erst referenzieren (G28)." : "");
    var note = "";
    if (busy) note = "Läuft: " + (run && !run.done ? run.title : stepName(m.step)) + ".";
    else if (run && run.error) note = run.title + " fehlgeschlagen: " + run.error;
    else if (!why && notHomed()) note = "Erst referenzieren (G28), dann kalibrieren.";
    show(ui.machNote, !!note); text(ui.machNote, note);
    function set(id, done, label, value) {
      var u = ui.mach[id];
      text(u.badge, label); cls(u.badge, "dxc-badge" + (done === true ? " ok" : done === false ? " err" : ""));
      text(u.val, value || "");
      off(u.go, !!blockedWhy || busy, blockedWhy || (busy ? "Eine Kalibrierung läuft." : ""));
    }
    ["1", "2", "3"].forEach(function (k) {
      var x = m.towers[k];
      set("t" + k, x === undefined ? null : true, x === undefined ? "offen" : "angetastet", x === undefined ? "" : "Abstand zur Referenz " + num(x, 3) + " mm");
    });
    set("top", m.top ? m.top.ok : null, m.top ? (m.top.ok ? "oben kalibriert" : "Türme weichen ab") : "offen",
      m.top && typeof m.top.spread === "number" && isFinite(m.top.spread) ? "Unterschied der Türme " + num(m.top.spread, 3) + " mm" : "");
    set("bed", m.bed === null || m.bed === undefined ? null : true, m.bed === null || m.bed === undefined ? "offen" : "Z 0 gesetzt",
      m.bed === null || m.bed === undefined ? "" : "Betthöhe " + num(m.bed, 3) + " mm");
    set("mesh", m.mesh ? true : null, m.mesh ? "gemessen" : "offen",
      m.mesh && m.mesh.points ? m.mesh.points + " Punkte, " + num(m.mesh.min_mm, 2) + " bis " + num(m.mesh.max_mm, 2) + " mm" : "");
    off(ui.machAll, !!blockedWhy || busy, blockedWhy || (busy ? "Eine Kalibrierung läuft." : ""));
    off(ui.machHome, !!why || busy, why || "");
  }
  function stepName(id) {
    var f = MACH.filter(function (x) { return x.id === id; })[0];
    return f ? f.title : "Kalibrierung";
  }

  function loadLog(last) {
    S.last.log = Date.now();
    var run = S.run;
    request("GET", "/server/gcode_store?count=200").then(function (r) {
      var res = result(r), store = res && res.gcode_store;
      if (!store || S.run !== run) return;
      var lines = store.filter(function (l) {
        if (run && !(l.time > run.mark)) return false;
        return /d5x|dx_cal|calibrat|kalibr|tool_offset|^!!|error/i.test(l.message || "");
      });
      lines.forEach(function (l) {
        var m = /action:d5x_tool_offset\s+T=(\d+)/.exec(l.message);
        if (run && m) run.reported[Number(m[1])] = true;
      });
      S.lines = lines.slice(-40).map(function (l) { return String(l.message).replace(/^\/\/\s*/, ""); });
      // finished: the printer answered, or (after a time-out) it no longer says "running"
      if (run && !run.done && run.answered) {
        var o = offsets();
        if (count(run) === run.tools.length || (Date.now() - run.answered > 4000 && !(o && o.running))) {
          run.done = true;
          if (!run.error) api.toast(count(run) === run.tools.length ? "ok" : "info", "Messung beendet: " + count(run) + " von " + run.tools.length + " Werkzeugen gemeldet.");
        }
      }
      if (last || run) render();
    });
  }
  function count(run) {
    return run.tools.filter(function (t) {
      var o = offsetOf(t);
      return run.reported[t] || (o && o.time && o.time !== run.before[t]);
    }).length;
  }

  function loadObjects() {
    S.last.obj = Date.now();
    var want = {}, st = state && state.status || {}, n = 0;
    ["save_variables", "d5x_tool_offsets", "d5x_calibration", "print_stats", "d5x_kinematics", "toolhead"].forEach(function (k) { if (!st[k]) { want[k] = null; n++; } });
    if (!n) return;
    request("POST", "/printer/objects/query", { objects: want }).then(function (r) {
      var res = result(r), s = res && res.status;
      if (!s) return;
      Object.keys(want).forEach(function (k) {
        if (s[k] && Object.keys(s[k]).length) S.extra[k] = s[k]; else delete S.extra[k];
      });
      render();
    });
  }
  function loadInfo() {
    S.last.info = Date.now();
    request("GET", "/server/info").then(function (r) {
      var res = result(r);
      if (res) { S.sim = !!res.d5x_simulation; S.infoDone = true; render(); }
    });
  }

  // ---- polling ----
  function due(key, ms) { return Date.now() - (S.last[key] || 0) >= ms; }
  function tick() {
    if (!api || !state) return;
    var running = S.run && !S.run.done;
    if (!connected()) return;
    if (S.mach && !S.mach.done && due("obj", 1500)) loadObjects();
    // a measurement started here is followed even while another section is open
    if (!isVisible && !running) return;
    if (running && due("log", 1400)) loadLog();
    if (due("obj", running ? 1500 : 3000)) loadObjects();
    if (!isVisible) return;
    if (!running && measuring() && due("log", 1500)) loadLog();
    if (!S.infoDone && due("info", 5000)) loadInfo();
    if (due("cams", S.camService === "missing" ? 30000 : 8000)) loadCameras();
    if (S.flowId && !S.flowBusy && due("flow", S.flow && S.flow.state === "running" ? 1000 : 4000)) loadFlow();
    if (due("pic", 2000)) { S.last.pic = Date.now(); CAMS.forEach(function (c) { loadPicture(c.id); }); }
  }

  // ---- showing ----
  function render() {
    if (!root) return;
    var why = blocked();
    show(ui.sim, simulated());
    show(ui.block, !!why);
    text(ui.block, why ? why + " Aktionen, die den Drucker bewegen, sind gesperrt." : "");
    renderMachine(why);
    renderCameras();
    renderFlow();
    renderTools(why);
    renderRun();
    renderOrder();
  }

  function renderOrder() {
    var cams = S.cams ? CAMS.filter(function (c) { var i = camInfo(c.id); return i && i.calibrated; }).length : null;
    status(ui.step[0], !connected() || cams === null ? null : cams, 3, " Kameras kalibriert");
    var docks = TOOLS.map(dockOf);
    status(ui.step[1], !connected() || !docks[0].known ? null : docks.filter(function (d) { return d.taught; }).length, TOOLS.length, " Docks angelernt");
    status(ui.step[2], !connected() || !offsets() ? null : TOOLS.filter(offsetOf).length, TOOLS.length, " Werkzeuge gemessen");
  }
  function status(badge, n, total, what) {
    text(badge, n === null ? "Stand unbekannt" : n + " von " + total + what);
    cls(badge, "dxc-badge" + (n === total ? " ok" : ""));
  }

  function renderCameras() {
    var note = "";
    if (!connected()) note = "Kein Drucker verbunden.";
    else if (S.camService === "missing") note = "Der Kameradienst ist auf diesem Drucker nicht verfügbar. Kameras können hier nicht kalibriert werden.";
    else if (S.camService === "error") note = "Kameradienst antwortet nicht: " + S.camError;
    show(ui.camNote, !!note);
    text(ui.camNote, note);
    CAMS.forEach(function (c) {
      if (!connected()) clearPicture(c.id);
      var u = ui.cam[c.id], i = connected() ? camInfo(c.id) : null;
      text(u.role, i && i.role || c.role);
      text(u.badge, !i ? "–" : i.calibrated ? "kalibriert" : "nicht kalibriert");
      cls(u.badge, "dxc-badge dxc-end" + (!i ? "" : i.calibrated ? " ok" : " orange"));
      text(u.date.dd, i ? when(i.time) : "–");
      text(u.err.dd, i && typeof i.error_px === "number" ? num(i.error_px, 2) + " px" + (S.simCam ? " (Simulation)" : "") : "–");
      text(u.summary, i && i.summary || "");
      text(u.start, i && i.calibrated ? "Neu kalibrieren" : "Kalibrieren");
      off(u.start, !connected() || S.camService !== "ok" || !i || (S.flow && S.flow.state === "running" && S.flowId !== c.id),
        !connected() ? "Kein Drucker verbunden." : S.camService !== "ok" ? "Kameradienst nicht verfügbar." : "");
      u.card.classList.toggle("open", S.flowId === c.id);
    });
  }

  function showResult(box, res) {
    var facts = el("dl", { class: "dxc-facts" });
    function fact(label, value) { facts.appendChild(el("dt", { text: label })); facts.appendChild(el("dd", { text: value })); }
    var sim = res.simulated || S.simCam ? " (Simulation)" : "";
    if (res.summary) fact("Ergebnis", String(res.summary));
    if (typeof res.error_px === "number") fact("Fehler", num(res.error_px, 2) + " px" + sim);
    var i = res.intrinsics || {}, x = res.extrinsics || {};
    if (typeof i.rms_px === "number") fact("Linse", num(i.rms_px, 2) + " px bei " + (i.pictures || "–") + " Bildern" + sim);
    if (typeof x.reprojection_px === "number") fact("Lage", num(x.reprojection_px, 2) + " px" + sim);
    if (Array.isArray(x.delta_mm)) fact("Abweichung zur Sollage", x.delta_mm.map(function (v) { return num(v, 1); }).join(" / ") + " mm" + sim);
    if (res.simulation_check && res.simulation_check.text) fact("Gegenprobe", String(res.simulation_check.text));
    box.appendChild(facts);
    var lines = (res.image_checks || []).map(function (c) { return (c.ok ? "In Ordnung: " : "Prüfen: ") + (c.name || "") + " – " + (c.text || ""); }).concat(res.advice || []);
    if (lines.length) {
      var ul = el("ul", { class: "dxc-advice" });
      lines.forEach(function (t) { ul.appendChild(el("li", { text: String(t) })); });
      box.appendChild(ul);
    }
    var url = typeof res.image === "string" && /^(https?:\/\/|\/)/.test(res.image) ? absolute(res.image) : "";
    if (url) box.appendChild(el("img", { class: "dxc-found", src: url + (url.indexOf("?") < 0 ? "?t=" : "&t=") + Date.now(), alt: "Bild mit gefundenen Ecken" + sim }));
  }

  var FLOW_STATE = { idle: ["bereit", ""], running: ["läuft", " petrol"], done: ["fertig", " ok"], failed: ["fehlgeschlagen", " err"] };
  function renderFlow() {
    var u = ui.flow, f = S.flow;
    show(u.card, !!S.flowId);
    if (!S.flowId) return;
    var st = f && FLOW_STATE[f.state] || [f ? String(f.state) : "wird geladen", ""];
    text(u.title, "Kamera " + S.flowId + " kalibrieren" + (S.simCam ? " (Simulation)" : ""));
    text(u.badge, st[0]);
    cls(u.badge, "dxc-badge" + st[1]);
    text(u.step, f && f.step || "");
    var p = f && typeof f.progress === "number" ? Math.max(0, Math.min(1, f.progress)) : 0;
    u.bar.style.width = (p * 100) + "%";
    u.progress.setAttribute("aria-valuenow", String(Math.round(p * 100)));
    text(u.percent, f ? Math.round(p * 100) + " %" : "–");
    var msg = S.flowError || f && f.message || "";
    show(u.message, !!msg);
    text(u.message, msg);
    cls(u.message, "dxc-note" + (S.flowError || (f && f.state === "failed") ? " err" : f && f.state === "done" ? " ok" : ""));
    var steps = f && f.steps || [], key = JSON.stringify(steps);
    if (key !== u.stepsKey) {
      u.stepsKey = key;
      u.steps.textContent = "";
      var current = false;
      steps.forEach(function (s) {
        var now = !s.done && !current;
        if (now) current = true;
        u.steps.appendChild(el("li", { class: s.done ? "done" : now ? "now" : "" },
          el("strong", { text: (s.title || "") + (s.done ? " – erledigt" : "") }), el("div", { class: "dxc-small", text: s.text || "" })));
      });
    }
    var res = f && f.result && typeof f.result === "object" ? f.result : null, rkey = JSON.stringify(res);
    if (rkey !== u.resultKey) {
      u.resultKey = rkey;
      u.result.textContent = "";
      if (res) showResult(u.result, res);
    }
    var why = flowBlocked(), running = !!(f && f.state === "running");
    // "waiting" (phantom): the service waits for "next"; without the key "next" is allowed while running
    var waiting = running && f.waiting !== false;
    text(u.start, f && (f.state === "done" || f.state === "failed") ? "Neu starten" : "Starten");
    show(u.start, !running);
    show(u.next, running);
    show(u.cancel, running);
    show(u.reset, !running);
    off(u.start, !f || S.flowBusy || !!why, why);
    off(u.next, S.flowBusy || !waiting || !!why, why || "Bitte warten.");
    off(u.cancel, !connected(), "Kein Drucker verbunden.");
    off(u.reset, !f || S.flowBusy || !!why, why);
    off(u.close, running, "Erst abbrechen oder beenden.");
  }

  function renderTools(why) {
    var kin = connected() ? obj("d5x_kinematics") : null, o = connected() ? offsets() : null;
    TOOLS.forEach(function (t) {
      var u = ui.tool[t], info = toolInfo(t), dock = dockOf(t), v = connected() ? offsetOf(t) : null;
      if (u.check.checked !== !!S.selected[t]) u.check.checked = !!S.selected[t];
      var badge = "", kind = "";
      if (o && o.running && o.current === t) { badge = "wird gemessen"; kind = " petrol"; }
      else if (kin && kin.tool === t) { badge = "im Kopf"; kind = " orange"; }
      show(u.badge, !!badge);
      text(u.badge, badge);
      cls(u.badge, "dxc-badge dxc-end" + kind);
      u.card.classList.toggle("on", !!S.selected[t]);
      var colour = info && /^#[0-9a-f]{3,8}$/i.test(info.colour || "") ? info.colour : "";
      if (u.swatch.style.getPropertyValue("--sw") !== colour) u.swatch.style.setProperty("--sw", colour || "transparent");
      var fil = info ? [info.type, info.preset].filter(Boolean).join(" · ") : "";
      text(u.filament, fil || "–");
      u.filament.title = fil + (info && info.nozzle ? " · Düse " + num(info.nozzle, 2) + " mm" : "");
      text(u.dock.dd, connected() ? dock.text : "–");
      u.dock.dd.title = "X / Y / Z in mm";
      text(u.source.dd, connected() ? dock.source : "–");
      var sim = v && (v.simulated || (o && o.simulated));
      text(u.offset.dd, v ? num(v.x, 3) + " / " + num(v.y, 3) + " / " + num(v.z, 3) : "–");
      u.offset.dd.title = "X / Y / Z in mm" + (sim ? " (Simulation)" : "");
      text(u.time.dd, v ? shortWhen(v.time) + (sim ? " · Sim." : "") : "–");
      u.time.dd.title = v ? when(v.time) + (sim ? " (Simulation)" : "") : "";
      off(u.teach, !!why, why);
    });
    var n = selection().length;
    text(ui.measureSel, n ? "Ausgewählte messen (" + n + ")" : "Ausgewählte messen");
    var homing = !why && notHomed(), mwhy = why || (homing ? "Erst referenzieren (G28)." : "");
    show(ui.home, connected() && notHomed());
    show(ui.homeNote, connected() && notHomed());
    off(ui.home, !!why || !!S.homing, why || "Referenzieren läuft.");
    off(ui.measureSel, !!mwhy || !n, mwhy || "Zuerst Werkzeuge ankreuzen.");
    off(ui.measureAll, !!mwhy, mwhy);
    off(ui.all, n === TOOLS.length);
    off(ui.none, !n);
  }

  function renderRun() {
    var u = ui.run, run = S.run, o = connected() ? offsets() : null, external = !run && !!(o && o.running);
    show(u.card, !!run || external);
    if (!run && !external) return;
    var current = o && o.running && typeof o.current === "number" && o.current >= 0 ? o.current : -1;
    if (external) {
      text(u.title, "Eine Werkzeugmessung läuft");
      u.progress.parentNode.hidden = true;
      text(u.note, current >= 0 ? "Gerade: T" + current : "Warte auf den Drucker.");
      cls(u.note, "dxc-note");
    } else {
      var done = count(run), total = run.tools.length;
      u.progress.parentNode.hidden = false;
      text(u.title, (run.done ? (run.error ? "Messung abgebrochen" : "Messung beendet") : "Messung läuft") + (simulated() ? " (Simulation)" : ""));
      u.bar.style.width = (100 * done / total) + "%";
      u.progress.setAttribute("aria-valuenow", String(Math.round(100 * done / total)));
      text(u.percent, done + " von " + total);
      var msg = run.error ? run.error
        : !connected() ? "Verbindung verloren. Stand der Messung unbekannt."
        : run.done ? (done === total ? "Alle gewählten Werkzeuge wurden gemessen." : "Nicht für alle Werkzeuge kam eine Meldung. Bitte die Zeilen unten prüfen.")
        : current >= 0 ? "Gerade: T" + current + ". Stoppen nur mit dem Not-Halt."
        : "Der Drucker arbeitet. Stoppen nur mit dem Not-Halt.";
      text(u.note, msg);
      cls(u.note, "dxc-note" + (run.error ? " err" : run.done && done === total ? " ok" : run.done ? " warn" : ""));
    }
    off(u.close, !run || !run.done);
    var log = S.lines.join("\n") || "Noch keine Meldungen.";
    if (u.log.textContent !== log) {
      u.log.textContent = log;
      u.log.scrollTop = u.log.scrollHeight;
    }
  }

  window.D5XCalib = {
    mount: function (container, a) {
      if (root) return;
      api = a;
      build(container);
      render();
      timer = setInterval(tick, 500);
    },
    update: function (s) {
      if (!s) return;
      var key = (s.base || "") + "|" + (s.name || "");
      if (S.base !== null && S.base !== key) {   // another printer: forget everything
        gen++;
        S = fresh();
        ui.flow.stepsKey = ui.flow.resultKey = "-";
        CAMS.forEach(function (c) { clearPicture(c.id); });
      }
      S.base = key;
      if (state && state.connected && !s.connected) { S.extra = {}; S.cams = null; S.camService = "unknown"; S.infoDone = false; S.sim = false; S.simCam = false; }
      state = s;
      render();
      tick();
    },
    visible: function (on) {
      isVisible = !!on;
      if (isVisible) { S.last = {}; render(); tick(); }
    }
  };
})();
