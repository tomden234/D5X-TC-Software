// D5XSlicer (DTC) - Druckerzentrale: parts used on several pages. License: AGPL-3.0.
(function () {
  "use strict";
  var H = window.H, D = H.D, el = H.el, W = H.W = {};

  W.CAMS = { K1: "Übersicht", K2: "Bett und Werkzeug", K3: "erste Schicht", K4: "Werkzeugbahnhof" };   // wie CAD v21 Bau 7 (Wahl 18.12., Frage 5): K2 vorn rechts auf Bett und Werkzeug, K4 am Dockholm

  W.heading = function (title, sub, extra) {
    return el("div", { "class": "pagehead" }, el("h1", { text: title }), typeof sub === "string" ? el("span", { "class": "sub2", text: sub }) : sub, el("span", { "class": "spacer" }), extra);
  };
  W.card = function (title, icon, side, body) {
    return el("div", { "class": "card" }, title ? el("div", { "class": "hd" }, icon ? H.ic(icon) : null, typeof title === "string" ? el("span", { text: title }) : title, side) : null, body);
  };
  // Tom 22.12.: a print sent while another runs waits in Moonraker's queue; started here, once the plate is free
  W.queueCard = function (v) {
    return H.block(v, {}, function () { return (D.queue || []).map(function (j) { return j.job_id; }).join() + D.printing(); }, function (b) {
      if (!(D.queue || []).length) return [];
      return [W.card("Warteschlange", "clock", el("span", { "class": "sm", text: D.queue.length + " wartet" }), W.bd(
        D.queue.map(function (j) {
          return el("div", { style: "display:flex;align-items:center;gap:8px" }, el("div", { "class": "ell", style: "flex:1", text: j.filename }),
            H.button(b, { cls: "sm", key: "unqueue" + j.job_id, icon: "x", label: "Löschen" }, function () { D.unqueue(j); }));
        }),
        el("div", { "class": "hint", text: "Die Liste geht bei einem Neustart des Druckerdienstes verloren." }),
        el("div", { style: "margin-top:10px" }, H.button(b, { key: "queue_start", icon: "play", label: "Nächsten starten", reason: D.locked }, D.startQueued))))];
    });
  };
  W.bd = function () { var b = el("div", { "class": "bd" }); for (var i = 0; i < arguments.length; i++) H.add(b, arguments[i]); return b; };
  W.kv = function (v, rows, cls) {
    var g = el("div", { "class": "kv" + (cls ? " " + cls : "") });
    rows.forEach(function (r) { if (!r) return; H.add(g, el("span", { "class": "k", text: r[0] })); H.add(g, typeof r[1] === "function" ? H.t(v, "span", { "class": "v" }, r[1]) : el("span", { "class": "v" }, r[1])); });
    return g;
  };
  W.swatch = function (v, colourFn, cls) {
    var s = el("span", { "class": "sw" });
    v.on(upd); upd();
    function upd() { var c = colourFn(); H.cls(s, "sw" + (cls ? " " + cls : "") + (c ? "" : " none")); s.style.background = c || ""; }
    return s;
  };
  W.toggle = function (v, label, getFn, setFn) {
    var b = el("button", { type: "button", "class": "sw-tog", role: "switch", "aria-label": label, onclick: function () { setFn(!getFn()); } });
    var upd = function () { var on = getFn(); H.cls(b, "sw-tog" + (on ? " on" : "")); H.attr(b, "aria-checked", on ? "true" : "false"); };
    v.on(upd); upd();
    return b;
  };
  W.setrow = function (title, sub, control) {
    return el("div", { "class": "setrow" }, el("div", { "class": "l" }, el("span", { text: title }), typeof sub === "string" ? (sub ? el("small", { text: sub }) : null) : sub), control);
  };

  // ---------- camera picture ----------
  // opts: zoom (crop), cls, full (no expand button)
  W.cam = function (v, id, opts) {
    opts = opts || {};
    var img = el("img", { alt: "Kamera " + id, "class": "hide" });
    if (opts.zoom) img.style.transform = "scale(" + opts.zoom + ")";
    var title = el("span", { text: id + " · " + W.CAMS[id] + (opts.zoom ? " · Ausschnitt " + H.de(opts.zoom, 1) + "×" : "") });
    var lv = el("b", { "class": "lv" });
    var why = el("b"), more = el("small");
    var box = el("div", { "class": "cam" + (opts.cls ? " " + opts.cls : "") }, img, el("div", { "class": "msg" }, why, more),
      el("div", { "class": "live" }, el("i"), lv, title),
      opts.full ? null : el("button", { type: "button", "class": "ex", title: "Groß ansehen", "aria-label": id + " groß ansehen", onclick: function () { W.fullCam(id); } }, H.ic("expand")));
    var url = null, mode = "stream", ok = false, retry = 0, snapAt = 0, askedAt = 0;
    var loading = false;                  // a snapshot is on its way: do not cancel it with the next one
    function show(state) { ok = state; img.className = state ? "" : "hide"; box.classList.toggle("playing", state); }
    img.addEventListener("load", function () { loading = false; if (img.getAttribute("src")) show(true); upd(); });
    img.addEventListener("error", function () {
      loading = false;
      if (!img.getAttribute("src")) return;
      show(false);
      var c = D.camera(id);
      if (mode === "stream" && c && c.snapshot) { mode = "snapshot"; snapAt = 0; }
      else { mode = "failed"; retry = Date.now() + 5000; img.removeAttribute("src"); }
      upd();
    });
    function upd() {
      var c = D.camera(id), off = D.opt("cam_" + id, true) === false;
      var key = c && !off ? (c.stream || "") + "|" + (c.snapshot || "") : null;
      if (key !== url) { url = key; mode = c && c.stream ? "stream" : "snapshot"; snapAt = 0; show(false); loading = false; img.removeAttribute("src"); }
      if (url) {
        if (mode === "failed" && Date.now() > retry) mode = c.stream ? "stream" : "snapshot";
        if (mode === "stream") {
          if (!img.getAttribute("src")) { img.src = c.stream; askedAt = Date.now(); }
          else if (!ok && img.naturalWidth > 0) show(true);                     // MJPEG: not every engine reports "load"
          else if (!ok && c.snapshot && Date.now() - askedAt > 6000) { mode = "snapshot"; snapAt = 0; loading = false; img.removeAttribute("src"); }   // a stream that sends one picture only shows nothing
          else if (!ok && Date.now() - askedAt > 15000) { askedAt = Date.now(); img.src = c.stream + (c.stream.indexOf("?") < 0 ? "?" : "&") + "t=" + askedAt; }
        }
        else if (mode === "snapshot" && c.snapshot && Date.now() - snapAt > (loading ? 15000 : 1800)) { loading = true; snapAt = Date.now(); img.src = c.snapshot + (c.snapshot.indexOf("?") < 0 ? "?" : "&") + "t=" + snapAt; }
      }
      H.text(lv, ok ? (mode === "snapshot" ? "BILDER" : "LIVE") : "");
      H.text(why, off ? "Kamera ausgeblendet" : !D.connected() ? "Nicht verbunden" : !c ? "Keine Kamera gemeldet" : mode === "failed" ? "Kein Bild" : "Kamera startet …");
      H.text(more, off ? "Einstellungen › Kameras" : !D.connected() || !c ? "" : D.sim() ? (mode === "failed" ? "Der Phantom liefert noch kein Bild, neuer Versuch folgt." : "Das erste Bild dauert beim Phantom einige Sekunden.") : mode === "failed" ? "Adresse nicht erreichbar, neuer Versuch folgt." : "");
    }
    v.on(upd); upd();
    return box;
  };
  W.fullCam = function (id) {
    var f = document.getElementById("full");
    W.closeFull();
    var v = H.view();
    H.add(f, el("div", { "class": "box" }, W.cam(v, id, { full: true })));
    H.add(f, el("button", { type: "button", "class": "btn", onclick: W.closeFull }, H.ic("x"), el("span", { text: "Schließen" })));
    f.className = "show";
    W.fullView = v;
    f.querySelector("button.btn").focus();
  };
  W.stopImages = function (root) { Array.prototype.forEach.call(root.querySelectorAll(".cam img"), function (i) { i.removeAttribute("src"); }); };
  W.closeFull = function () { var f = document.getElementById("full"); W.stopImages(f); f.textContent = ""; f.className = ""; W.fullView = null; };

  W.thumb = function (url, cls) {
    var box = el("div", { "class": "thumb" + (cls ? " " + cls : "") });
    function icon() { box.textContent = ""; box.appendChild(H.ic("cube")); }
    if (!url) { icon(); return box; }
    var img = el("img", { alt: "", loading: "lazy" });
    img.addEventListener("error", icon);
    img.src = url;
    box.appendChild(img);
    return box;
  };

  // ---------- print job ----------
  function jobLine() {
    if (!D.connected()) return "Keine Verbindung zum Drucker.";
    var p = D.printState();
    if (!p || p === "standby") return "Der Drucker wartet auf einen Auftrag.";
    var l = D.layer(), t = D.activeTool(), parts = [];
    parts.push("Schicht " + (l.cur === null ? "–" : l.cur) + " / " + (l.total === null ? "–" : l.total));
    var heights = D.parts ? D.parts().map(function (p) { return p.done; }) : [];
    var printed = Math.max(0, ...heights);
    if (printed > 0) parts.push("Gedruckt bis " + H.de(printed, 2) + " mm");
    parts.push("Werkzeug " + (t === null ? "–" : t < 0 ? "keins" : "T" + t));
    if (D.sim() && D.live && D.live.step && D.printing()) parts.push(D.live.step.label);
    return parts.join(" · ");
  }
  W.pct = function () { var p = D.progress(); return p === null ? "–" : Math.floor(p * 100) + " %"; };
  W.jobCard = function (v) {
    var thumb = H.block(v, {}, function () { return [D.filename(), D.thumbUrl(D.filename() || "", D.metaNow())]; }, function () { return W.thumb(D.thumbUrl(D.filename() || "", D.metaNow()), "lg"); });
    var tag = el("span");
    v.on(function () { H.cls(tag, D.stateTag()); H.text(tag, D.connected() ? D.stateText() : "Offline"); });
    var bar = el("i"), barBox = el("div", { "class": "bar", role: "progressbar", "aria-label": "Fortschritt" }, bar);
    v.on(function () { var p = D.progress(); bar.style.width = (p || 0) * 100 + "%"; H.attr(barBox, "aria-valuenow", p === null ? null : Math.floor(p * 100)); });
    var eta = H.t(v, "div", { "class": "muted mini" }, function () {
      if (!D.printing()) return "";
      var r = D.remaining(), f = D.finishAt();
      if (!(r >= 1)) return "";
      return "Rest " + H.dur(r) + (f ? " · fertig " + H.clock(f) : "") + (D.sim() && D.live ? " (Wiedergabe " + H.de(D.live.time_scale, 0) + "×)" : "");
    });
    var buttons = H.block(v, { "class": "row wrap", style: "margin-top:12px" }, function () { return [D.printing(), D.printState() === "paused", !!D.chamberFan(), D.lights().length]; }, function (b) {
      var out = [];
      if (D.printing()) {
        var paused = D.printState() === "paused";
        out.push(H.button(b, { key: "pause", icon: paused ? "play" : "pause", label: paused ? "Fortsetzen" : "Pause", reason: D.offline }, D.pauseResume));
        out.push(H.button(b, { key: "stop", cls: "danger", icon: "stop", label: "Abbrechen", reason: D.offline }, D.cancelPrint));
      } else {
        out.push(H.button(b, { key: "plate", cls: "pri", icon: "printer", label: "Aktuelle Platte drucken", reason: D.locked }, function () { D.open("print_plate"); }));
        out.push(H.button(b, { key: "file", icon: "layers", label: "Datei drucken …", reason: D.locked }, function () { D.open("print_file"); }));
      }
      out.push(H.button(b, { key: "light", icon: "bulb", label: "Licht", reason: function () { return D.offline() || (D.lights().length ? null : "Der Drucker meldet keine Lichtausgänge"); } }, D.toggleLight));
      var fan = D.chamberFan();
      out.push(H.button(b, { key: "fan", icon: "fan", label: "Kammerlüfter", reason: function () { return D.offline() || (D.chamberFan() ? null : "Der Drucker meldet keinen Kammerlüfter"); } }, function () { H.go("temperaturen"); }));
      if (fan) out[out.length - 1].appendChild(H.t(b, "b", {}, function () { var s = H.num(D.val(fan, "speed")); return s === null ? "–" : Math.round(s * 100) + " %"; }));
      else out[out.length - 1].appendChild(el("b", { text: "–" }));
      out.push(el("span", { "class": "spacer" }));
      out.push(H.t(b, "span", { "class": "muted mini" }, function () { return W.obicoLine(); }));
      return out;
    });
    return el("div", { "class": "card job" }, W.bd(
      el("div", { "class": "row", style: "align-items:flex-start;gap:16px" }, thumb,
        el("div", { "class": "grow" },
          el("div", { "class": "row wrap", style: "gap:8px" }, H.t(v, "span", { "class": "title ell", style: "max-width:100%" }, function () { return D.filename() && D.printState() !== "standby" ? D.filename() : "Kein Druck"; }), tag),
          H.t(v, "div", { "class": "muted", style: "margin-top:4px" }, jobLine)),
        el("div", { style: "text-align:right;flex:none" }, H.t(v, "div", { "class": "pct" }, W.pct), eta)),
      el("div", { style: "margin:14px 0 0" }, barBox), buttons));
  };

  // ---------- temperatures ----------
  W.tin = function (v, key, label) {
    var input = el("input", { type: "number", min: "0", step: "1", inputmode: "numeric", "aria-label": "Solltemperatur " + (label || D.heaterLabel(key)), "data-key": "t_" + key });
    H.follow(v, input, function () { var t = D.heater(key).target; return t === null ? "" : Math.round(t); });
    input.addEventListener("input", function () { input.dataset.dirty = "1"; });
    function submit() {
      if (!input.dataset.dirty) return;
      var t = input.value.trim() === "" ? NaN : Number(input.value);
      delete input.dataset.dirty;
      if (!isFinite(t)) { H.refresh(); return; }
      input.blur();
      D.setTemp([[key, t]]).then(H.refresh);
    }
    input.addEventListener("change", submit);
    input.addEventListener("keydown", function (e) { if (e.key === "Enter") submit(); else if (e.key === "Escape") { delete input.dataset.dirty; input.blur(); H.refresh(); } });
    v.on(function () { var r = D.locked() || (D.heater(key).present ? null : "Diese Heizung meldet der Drucker nicht"); input.disabled = !!r && document.activeElement !== input; input.title = r || "Eingeben und Enter"; });
    return el("span", { "class": "tin" }, input, el("span", { text: "°C" }));
  };
  W.temp = function (key) { return H.unit(D.heater(key).temp, 1, "°C"); };
  W.tempsCard = function (v) {
    function row(labelFn, key) {
      return el("div", { "class": "trow" }, H.ic("thermo"), H.t(v, "span", { "class": "grow ell" }, labelFn), H.t(v, "b", { style: "font-size:16px;font-variant-numeric:tabular-nums;white-space:nowrap" }, function () { return W.temp(key); }), W.tin(v, key));
    }
    return W.card("Temperaturen", "thermo", null, [
      row(function () { var t = D.activeTool(); return "Kopf · " + (t === null ? "–" : t < 0 ? "leer" : D.toolName(t)); }, "noz"),
      row(function () { return "Bett innen"; }, "bedI"), row(function () { return "Bett außen"; }, "bedA"), row(function () { return "Kammer"; }, "cham"),
      el("div", { "class": "trow" }, H.ic("drop"), el("span", { "class": "grow", text: "Filamentbox" }), H.t(v, "span", { "class": "muted", style: "text-align:right" }, W.boxText))
    ]);
  };
  W.boxText = function () {
    var s = D.boxSensors();
    if (!s.length) return D.connected() ? "– (kein Sensor gemeldet)" : "–";
    var temp = null, hum = null;
    s.forEach(function (n) { var o = D.obj(n) || {}; if (temp === null) temp = H.num(o.temperature); if (hum === null) hum = H.num(o.humidity); });
    return H.unit(temp, 0, "°C") + (hum === null ? "" : " · " + H.de(hum, 0) + " % rF");
  };

  W.SERIES = [["noz", "Düse", "--org"], ["bedI", "Bett innen", "--pet"], ["bedA", "Bett außen", "--purple"], ["cham", "Kammer", "--green"]];
  W.chart = function (v, height, shown) {
    var cv = el("canvas", { "class": "chart", role: "img", "aria-label": "Temperaturverlauf", style: "height:" + height + "px" });
    function draw() {
      var w = cv.clientWidth, h = cv.clientHeight;
      if (!w || !h) return;
      var dpr = window.devicePixelRatio || 1;
      if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
      var x = cv.getContext("2d"), cs = getComputedStyle(document.documentElement);
      function col(n) { return cs.getPropertyValue(n).trim(); }
      x.setTransform(dpr, 0, 0, dpr, 0, 0); x.clearRect(0, 0, w, h);
      var L = 34, R = 12, T = 8, B = 22, pw = w - L - R, ph = h - T - B;
      var data = D.connected() ? D.temps : [];
      var max = 80;
      data.forEach(function (p) { W.SERIES.forEach(function (s) { if (p[s[0]] > max) max = p[s[0]]; }); });
      max = Math.ceil((max + 10) / 40) * 40;
      var step = h > 220 ? 40 : max > 160 ? 80 : 40;
      x.font = "11px 'Segoe UI', sans-serif"; x.lineWidth = 1; x.strokeStyle = col("--grid"); x.fillStyle = col("--tx3"); x.textAlign = "right";
      for (var g = 0; g <= max; g += step) { var y = T + ph - g / max * ph; x.beginPath(); x.moveTo(L, y); x.lineTo(w - R, y); x.stroke(); x.fillText(g, L - 6, y + 4); }
      var now = Date.now(), span = 30 * 60000;
      if (data.length) span = Math.min(span, Math.max(120000, now - data[0].t));
      x.textAlign = "left"; x.fillText("−" + Math.round(span / 60000) + " min", L, h - 5); x.textAlign = "right"; x.fillText("jetzt", w - R, h - 5);
      if (!data.length) { x.textAlign = "center"; x.fillText("Noch keine Werte", L + pw / 2, T + ph / 2); return; }
      W.SERIES.slice().reverse().forEach(function (s) {
        if (shown && !shown(s[0])) return;
        x.beginPath(); x.strokeStyle = col(s[2]); x.lineWidth = s[0] === "noz" ? 2.2 : 1.8; x.setLineDash(s[0] === "cham" ? [5, 4] : []);
        var started = false;
        data.forEach(function (p) {
          if (p[s[0]] === null || p.t < now - span) return;
          var px = L + (1 - (now - p.t) / span) * pw, py = T + ph - p[s[0]] / max * ph;
          if (started) x.lineTo(px, py); else { x.moveTo(px, py); started = true; }
        });
        x.stroke(); x.setLineDash([]);
      });
    }
    v.on(draw);
    return cv;
  };
  W.legend = function () {
    return el("div", { "class": "legend" }, W.SERIES.map(function (s) { return el("span", {}, el("i", { style: "background:var(" + s[2] + ")" }), s[1]); }));
  };
  W.chartCard = function (v, h) {
    return W.card("Temperaturverlauf", "chart", el("span", { "class": "sm" }, W.legend()), el("div", { "class": "bd", style: "padding:6px 10px 8px" }, W.chart(v, h)));
  };
}());
