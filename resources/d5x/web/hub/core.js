// D5XSlicer (D5X-TC) - Druckerzentrale: bridge to the slicer and DOM helpers. License: AGPL-3.0.
(function () {
  "use strict";
  var H = window.H = {};

  // ---------- bridge ----------
  var nextId = 1, waiting = {}, handlers = {};
  H.send = function (cmd, data) {
    var m = {}, k;
    for (k in data || {}) m[k] = data[k];
    m.d5x = "hub";
    m.cmd = cmd;
    if (window.wx && window.wx.postMessage) { window.wx.postMessage(JSON.stringify(m)); return true; }
    return false;
  };
  H.on = function (type, fn) { handlers[type] = fn; };
  // Moonraker request through the slicer. Resolves always: {ok, status, body, result, error}.
  H.request = function (method, path, body, timeoutMs) {
    return new Promise(function (resolve) {
      var id = nextId++, ms = timeoutMs || 8000;
      var timer = setTimeout(function () {
        delete waiting[id];
        resolve({ ok: false, status: 0, body: null, result: null, timeout: true, error: "Keine Antwort (Zeitüberschreitung)" });
      }, ms + 1500);
      waiting[id] = function (m) {
        clearTimeout(timer);
        var b = m.body;
        if (typeof b === "string" && /^\s*[{\[]/.test(b)) { try { b = JSON.parse(b); } catch (e) { /* keep text */ } }
        var err = m.error;
        if (!m.ok && !err) err = (b && b.error && b.error.message) || (b && typeof b.detail === "string" && b.detail) || ("Fehler " + m.status);
        resolve({ ok: !!m.ok, status: m.status || 0, body: b, result: b && typeof b === "object" && "result" in b ? b.result : b, error: err });
      };
      var data = { id: id, method: method, path: path, timeoutMs: ms };
      if (body !== undefined) data.body = body;
      if (!H.send("request", data)) { clearTimeout(timer); delete waiting[id]; resolve({ ok: false, status: 0, error: "Kein Slicer verbunden" }); }
    });
  };
  window.d5xHub = {
    receive: function (m) {
      if (typeof m === "string") { try { m = JSON.parse(m); } catch (e) { return; } }
      if (!m || !m.type) return;
      if (m.type === "response") {
        var f = waiting[m.id];
        if (f) { delete waiting[m.id]; f(m); }
      } else if (handlers[m.type]) handlers[m.type](m);
    }
  };

  // ---------- formatting ----------
  H.isNum = function (v) { return typeof v === "number" && isFinite(v); };
  H.num = function (v) { if (typeof v === "string" && v.trim() !== "") v = Number(v); return H.isNum(v) ? v : null; };
  H.de = function (v, d) { v = H.num(v); if (v === null) return "–"; var s = v.toFixed(d === undefined ? 1 : d); if (/^-0(\.0+)?$/.test(s)) s = s.slice(1); return s.replace(".", ","); };
  H.unit = function (v, d, u) { return H.num(v) === null ? "–" : H.de(v, d) + " " + u; };
  H.pad2 = function (n) { return String(n).padStart(2, "0"); };
  H.dur = function (s) { s = H.num(s); if (s === null || s < 0) return "–"; s = Math.round(s); if (s < 60) return s + " s"; return Math.floor(s / 3600) + ":" + H.pad2(Math.floor(s % 3600 / 60)) + " h"; };
  H.clock = function (d, sec) { return H.pad2(d.getHours()) + ":" + H.pad2(d.getMinutes()) + (sec ? ":" + H.pad2(d.getSeconds()) : ""); };
  H.when = function (unix) {
    var t = typeof unix === "string" ? Date.parse(unix) : H.num(unix) === null ? NaN : unix * 1000;
    if (!isFinite(t) || t <= 0) return "–";
    var d = new Date(t), n = new Date();
    var day = d.toDateString() === n.toDateString() ? "heute" : H.pad2(d.getDate()) + "." + H.pad2(d.getMonth() + 1) + "." + (d.getFullYear() !== n.getFullYear() ? d.getFullYear() : "");
    return day + " " + H.clock(d);
  };
  H.colour = function (c) { return typeof c === "string" && /^#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$/.test(c) ? c : null; };

  // ---------- DOM (all data goes in as text) ----------
  H.el = function (tag, props) {
    var e = document.createElement(tag), k;
    for (k in props || {}) {
      var v = props[k];
      if (v === undefined || v === null || v === false) continue;
      if (k === "text") e.textContent = v;
      else if (k === "class") e.className = v;
      else if (k === "style") e.style.cssText = v;
      else if (k.indexOf("on") === 0) e.addEventListener(k.slice(2), v);
      else if (k === "checked" || k === "disabled" || k === "value") e[k] = v;
      else e.setAttribute(k, v === true ? "" : v);
    }
    for (var i = 2; i < arguments.length; i++) H.add(e, arguments[i]);
    return e;
  };
  H.add = function (e, c) {
    if (c === null || c === undefined || c === false) return;
    if (Array.isArray(c)) c.forEach(function (x) { H.add(e, x); });
    else e.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
  };
  H.svg = function (tag, attrs) {
    var e = document.createElementNS("http://www.w3.org/2000/svg", tag), k;
    for (k in attrs || {}) { if (k === "text") e.textContent = attrs[k]; else e.setAttribute(k, attrs[k]); }
    for (var i = 2; i < arguments.length; i++) if (arguments[i]) e.appendChild(arguments[i]);
    return e;
  };
  var IC = {
    grid: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z", camera: "M4 8h3l2-3h6l2 3h3v11H4zM12 17a3.5 3.5 0 100-7 3.5 3.5 0 000 7z",
    printer: "M7 9V4h10v5M7 17H5a1 1 0 01-1-1v-5a2 2 0 012-2h12a2 2 0 012 2v5a1 1 0 01-1 1h-2M7 14h10v6H7z",
    tool: "M5 4h14v6a3 3 0 01-3 3h-2v4l-2 3-2-3v-4H8a3 3 0 01-3-3z", thermo: "M10 4a2 2 0 014 0v9a4 4 0 11-4 0z",
    move: "M12 3v18M3 12h18M12 3l-3 3M12 3l3 3M12 21l-3-3M12 21l3-3M3 12l3-3M3 12l3 3M21 12l-3-3M21 12l-3 3",
    term: "M4 5h16v14H4zM7 9l3 3-3 3M12 15h5", hist: "M3 12a9 9 0 109-9 9 9 0 00-6.4 2.6L3 8M3 3v5h5M12 7v5l3 2",
    gear: "M12 15a3 3 0 100-6 3 3 0 000 6zM19 12a7 7 0 00-.1-1.200l2-1.600-2-3.400-2.400 1a7 7 0 00-2-1.200L14 3h-4l-.4 2.600a7 7 0 00-2 1.200l-2.400-1-2 3.400 2 1.600a7 7 0 000 2.400l-2 1.600 2 3.400 2.400-1a7 7 0 002 1.200L10 21h4l.4-2.600a7 7 0 002-1.200l2.400 1 2-3.400-2-1.600c.1-.4.2-.8.2-1.200z",
    target: "M12 12m-8 0a8 8 0 1016 0 8 8 0 10-16 0M12 12m-3 0a3 3 0 106 0 3 3 0 10-6 0M12 2v4M12 18v4M2 12h4M18 12h4",
    pause: "M8 5v14M16 5v14", stop: "M6 6h12v12H6z", play: "M7 4l13 8-13 8z", bulb: "M9 18h6M10 21h4M12 3a6 6 0 00-4 10.5c.7.7 1 1.500 1 2.500h6c0-1 .3-1.800 1-2.500A6 6 0 0012 3z",
    fan: "M12 12m-1.500 0a1.500 1.500 0 103 0 1.500 1.500 0 10-3 0M12 10.500C12 6 14 3 17 4.500c2 1-1 5-5 6M13.500 12c4.500 0 7.500 2 6 5-1 2-5-1-6-5M12 13.500c0 4.500-2 7.500-5 6-2-1 1-5 5-6M10.500 12C6 12 3 10 4.500 7c1-2 5 1 6 5",
    expand: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5", home: "M3 11l9-8 9 8M5 10v10h14V10", check: "M5 12l5 5 9-10", warn: "M12 4l9 16H3zM12 10v4M12 17h.01",
    link: "M10 14a4 4 0 005.6 0l3-3a4 4 0 00-5.6-5.6l-1 1M14 10a4 4 0 00-5.6 0l-3 3a4 4 0 005.6 5.6l1-1", bell: "M6 16V11a6 6 0 1112 0v5l2 2H4zM10 20a2 2 0 004 0",
    refresh: "M20 12a8 8 0 10-2.3 5.7M20 5v5h-5", swap: "M7 4L3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7", spool: "M12 12m-8 0a8 8 0 1016 0 8 8 0 10-16 0M12 12m-2.500 0a2.500 2.500 0 105 0 2.500 2.500 0 10-5 0",
    drop: "M12 3s6 6.500 6 11a6 6 0 11-12 0c0-4.500 6-11 6-11z", clock: "M12 21a9 9 0 100-18 9 9 0 000 18zM12 7v5l3 2", eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 15a3 3 0 100-6 3 3 0 000 6z",
    chart: "M4 4v16h16M8 15l3-4 3 2 5-6", copy: "M9 9h11v11H9zM5 15H4V4h11v1", send: "M4 12l16-8-6 16-3-7z", shield: "M12 3l8 3v6c0 5-3.500 8-8 9-4.500-1-8-4-8-9V6z",
    cube: "M12 3l8 4.500v9L12 21l-8-4.500v-9zM12 12l8-4.500M12 12v9M12 12L4 7.500", x: "M6 6l12 12M18 6L6 18", up: "M12 19V5M6 11l6-6 6 6", down: "M12 5v14M6 13l6 6 6-6",
    left: "M19 12H5M11 6l-6 6 6 6", right: "M5 12h14M13 6l6 6-6 6", axes: "M5 19L19 5M5 19h6M5 19v-6M14 5h5v5", layers: "M12 3l9 5-9 5-9-5zM3 13l9 5 9-5"
  };
  H.ic = function (name) { return H.svg("svg", { "class": "ic", viewBox: "0 0 24 24", "aria-hidden": "true" }, H.svg("path", { d: IC[name] || "" })); };

  // ---------- live bindings ----------
  // A view collects update functions; they run after every data change. Elements are changed in place, never replaced,
  // except inside H.block (which waits while somebody is typing in it).
  H.view = function () {
    var list = [];
    return {
      on: function (fn) { list.push(fn); return fn; },
      run: function () { list.forEach(function (f) { try { f(); } catch (e) { console.error(e); } }); },
      clear: function () { list = []; }
    };
  };
  H.text = function (e, t) { t = t === null || t === undefined ? "–" : String(t); if (e.textContent !== t) e.textContent = t; };
  H.attr = function (e, name, v) {
    if (v === null || v === undefined || v === false) { if (e.hasAttribute(name)) e.removeAttribute(name); }
    else if (e.getAttribute(name) !== String(v)) e.setAttribute(name, v);
  };
  H.cls = function (e, c) { if (e.className !== c) e.className = c; };
  // element whose text follows fn()
  H.t = function (v, tag, props, fn) { var e = H.el(tag, props); v.on(function () { H.text(e, fn()); }); H.text(e, fn()); return e; };
  // value of an input follows fn(), but never while the user is typing in it or has an unsent change
  H.follow = function (v, input, fn) {
    var upd = function () {
      if (document.activeElement === input || input.dataset.dirty) return;
      var x = fn(); x = x === null || x === undefined ? "" : String(x);
      if (input.value !== x) input.value = x;
    };
    v.on(upd); upd();
    return input;
  };
  H.typingIn = function (box) { var a = document.activeElement; return !!a && box.contains(a) && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && a.type !== "checkbox"; };
  // container that is rebuilt only when keyFn() changes
  H.block = function (v, props, keyFn, buildFn) {
    var box = H.el("div", props || {}), inner = H.view(), last;
    var upd = function () {
      var k = JSON.stringify(keyFn());
      if (k !== last && !H.typingIn(box)) {
        last = k; inner.clear();
        var focus = document.activeElement && box.contains(document.activeElement) ? document.activeElement.getAttribute("data-key") : null;
        box.textContent = "";
        H.add(box, buildFn(inner));
        if (focus) { var f = box.querySelector('[data-key="' + focus + '"]'); if (f) f.focus(); }
      }
      inner.run();
    };
    v.on(upd); upd();
    return box;
  };
  // button; enabled follows reason(): null = enabled, text = disabled with that explanation
  H.button = function (v, opts, onclick) {
    var b = H.el("button", { type: "button", "class": "btn" + (opts.cls ? " " + opts.cls : ""), "data-key": opts.key, "aria-label": opts.aria },
      opts.icon ? H.ic(opts.icon) : null, opts.label !== undefined ? H.el("span", { text: opts.label }) : null);
    b.addEventListener("click", function () { if (!b.disabled) onclick(b); });
    if (opts.title) b.title = opts.title;
    if (opts.reason) {
      var upd = function () { var r = opts.reason(); b.disabled = !!r; b.title = r || opts.title || ""; };
      v.on(upd); upd();
    }
    return b;
  };

  // ---------- toast and dialogs ----------
  var toastTimer = 0;
  H.toast = function (text, kind) {
    var t = document.getElementById("toast");
    t.textContent = text;
    t.className = "show " + (kind || "info");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.className = ""; }, kind === "error" ? 7000 : 3200);
  };
  var modalDone = null;
  H.closeModal = function (value) {
    var m = document.getElementById("modal");
    m.className = ""; m.textContent = "";
    var f = modalDone; modalDone = null;
    if (f) f(!!value);
  };
  // dialog {title, text, code, ok, cancel, danger, content}: resolves true on OK
  H.dialog = function (o) {
    if (modalDone) H.closeModal(false);
    return new Promise(function (resolve) {
      modalDone = resolve;
      var m = document.getElementById("modal");
      var ok = o.ok === null ? null : H.el("button", { type: "button", "class": "btn " + (o.danger ? "danger" : "pri"), text: o.ok || "Ja", onclick: function () { H.closeModal(true); } });
      var no = H.el("button", { type: "button", "class": "btn", text: o.cancel || "Abbrechen", onclick: function () { H.closeModal(false); } });
      var body = H.el("div", { "class": "mb" });
      if (o.text) H.add(body, H.el("div", { text: o.text }));
      if (o.code) H.add(body, H.el("pre", { "class": "mono", text: o.code }));
      if (o.content) H.add(body, o.content);
      m.textContent = "";
      m.appendChild(H.el("div", { "class": "modal", role: "dialog", "aria-modal": "true", "aria-label": o.title },
        H.el("div", { "class": "mh" }, H.ic(o.danger ? "warn" : "check"), H.el("span", { text: o.title })), body, H.el("div", { "class": "mf" }, no, ok)));
      m.className = "show";
      (o.focusOk && ok ? ok : no).focus();
    });
  };
}());
