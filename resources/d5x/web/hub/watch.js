// D5XSlicer (DTC) - Druckerzentrale: Fehlererkennung (Obico), erste Schicht, Zeitraffer, Kippachsen.
// Detection, first layer check and time-lapse come from the phantom printer (simulation). License: AGPL-3.0.
(function () {
  "use strict";
  var H = window.H, D = H.D, W = H.W, el = H.el;
  var LEVEL = { aus: ["gray", "aus"], blind: ["warn", "keine Sicht"], fehler: ["err", "Fehler"], verdacht: ["warn", "Verdacht"], ok: ["ok", "unauffällig"] };

  var NOT_REAL = "Am echten Drucker noch nicht eingerichtet (Obico und Zeitraffer brauchen den Mini-PC).";
  function state() { return D.sim() && D.watch ? D.watch : null; }
  // why there is nothing to show: null = state() is there
  function missing() {
    if (!D.connected()) return "nicht verbunden";
    if (!D.sim()) return NOT_REAL;
    if (D.watch === false) return "Der Zwilling ist zu alt dafür. Er muss neu gestartet werden.";
    return D.watch ? null : "wird gelesen …";
  }
  function obicoShort() {
    var w = state();
    if (!w) return D.connected() && !D.sim() ? "nicht eingerichtet" : "–";
    return LEVEL[w.obico.level][1] + " (Simulation)";
  }
  W.watchState = state;
  W.obicoShort = obicoShort;
  W.obicoLine = function () { return "Fehlererkennung: " + obicoShort(); };

  function levelTag(v) {
    var t = el("span");
    var upd = function () {
      var w = state(), l = w ? LEVEL[w.obico.level] : ["gray", D.connected() && !D.sim() ? "nicht eingerichtet" : "–"];
      H.cls(t, "tag " + l[0]); H.text(t, l[1]);
    };
    v.on(upd); upd();
    return t;
  }
  function option(v, title, sub, key) {
    var get = function () { var w = state(); return !!(w && w.settings[key]); };
    var set = function (on) {
      var body = {}; body[key] = on;
      D.post("/phantom/watch", body).then(function (ok) { if (ok && D.watch) { D.watch.settings[key] = on; H.refresh(); } });
    };
    return W.setrow(title, sub, W.toggle(v, title, get, set));
  }
  W.watchOption = option;

  W.obicoCard = function (v) {
    var body = H.block(v, { "class": "bd" }, function () { var w = state(); return w ? [w.obico.level, w.obico.text, w.obico.blind, w.obico.events] : missing(); }, function (b) {
      var w = state();
      if (!w) return el("div", { "class": "muted", text: missing() });
      var o = w.obico, fill = el("i", { style: "width:" + Math.round(o.score * 100) + "%" });
      if (o.level === "fehler") fill.style.background = "var(--err)";
      var out = [
        el("div", { "class": "row", style: "justify-content:space-between;gap:10px" }, el("span", { text: o.text }), el("b", { style: "flex:none", text: Math.round(o.score * 100) + " %" })),
        el("div", { "class": "bar", style: "margin:8px 0 4px;position:relative", title: "Wie sicher die Erkennung einen Fehler sieht" }, fill)
      ];
      if (o.blind.length) out.push(el("div", { "class": "hint", text: "Ohne brauchbares Bild: " + o.blind.join(", ") }));
      out.push(option(b, "Fehlererkennung an", "", "obico"));
      out.push(option(b, "Bei Fehler pausieren", "sonst wird nur gemeldet", "obico_pause"));
      o.events.slice(0, 4).forEach(function (e) { out.push(W.setrow(e.name, H.when(e.time), el("span", { "class": "tag gray", text: e.action }))); });
      out.push(el("div", { "class": "hint", style: "margin-top:8px", text: "Simulation: Das Urteil kommt aus dem Sensormodell des Zwillings. Es läuft kein Obico-Server." }));
      return out;
    });
    return W.card("Fehlererkennung (Obico)", "shield", levelTag(v), body);
  };

  W.layerCard = function (v) {
    var tag = el("span");
    var upd = function () {
      var w = state(), f = w && w.first_layer;
      var s = !f ? ["gray", !w ? "–" : w.settings.first_layer ? "wartet" : "aus"] : f.state === "läuft" ? ["org", "wird gedruckt"] : f.state === "auffällig" ? ["err", "auffällig"] : ["ok", "in Ordnung"];
      H.cls(tag, "tag " + s[0]); H.text(tag, s[1]);
    };
    v.on(upd); upd();
    var body = H.block(v, { "class": "bd" }, function () { var w = state(); return w ? [w.first_layer, D.base()] : missing(); }, function (b) {
      var w = state();
      if (!w) return el("div", { "class": "muted", text: missing() });
      var f = w.first_layer, out = [];
      out.push(el("div", { "class": f ? "" : "muted", text: !f ? "Das Ergebnis erscheint, sobald ein Druck die erste Schicht beendet." : f.state === "läuft" ? "Schicht 1 von „" + f.job + "“ wird beobachtet." : f.text + (f.paused ? " Der Druck wurde pausiert." : "") }));
      if (f && f.picture) out.push(el("img", { alt: "Bild der ersten Schicht", src: D.base() + f.picture, style: "width:100%;border-radius:8px;display:block;margin-top:8px" }));
      out.push(option(b, "Erste Schicht prüfen", "Bild von K3 nach Schicht 1", "first_layer"));
      out.push(option(b, "Bei Auffälligkeit pausieren", "", "first_layer_pause"));
      out.push(el("div", { "class": "hint", style: "margin-top:8px", text: "Simulation: Auffälligkeiten kommen aus der Fehlersimulation, es läuft keine Bildauswertung." }));
      return out;
    });
    return W.card("Erste Schicht", "layers", tag, body);
  };

  // ---------- time-lapse viewer ----------
  function timelapse() {
    var w = state();
    if (!w) return;
    var recs = w.recordings.filter(function (r) { return r.frames > 0; });
    var img = el("img", { alt: "Zeitraffer", style: "width:100%;border-radius:8px;display:block;background:#000;aspect-ratio:16/9;object-fit:contain" });
    var info = el("div", { "class": "hint", style: "margin-top:6px" });
    var slider = el("input", { type: "range", min: "0", max: "0", step: "1", value: "0", "aria-label": "Bild im Zeitraffer" });
    var play = el("button", { type: "button", "class": "btn sm", text: "Abspielen" });
    var select = el("select", { "aria-label": "Aufnahme" }, recs.map(function (r) { return el("option", { value: r.id, text: r.name + " · " + H.when(Date.parse(r.when) / 1000) + " · " + r.frames + " Bilder" + (r.active ? " · läuft" : "") }); }));
    var frames = [], id = "", timer = 0;
    function show(i) {
      if (!frames.length) { info.textContent = "Noch keine Bilder."; return; }
      i = Math.max(0, Math.min(frames.length - 1, i));
      slider.value = String(i);
      img.src = D.base() + "/phantom/watch/rec/" + id + "/" + frames[i];
      info.textContent = "Bild " + (i + 1) + " von " + frames.length + " (Simulation, Kamera K1, ein Bild je Schicht)";
    }
    function stop() { clearInterval(timer); timer = 0; play.textContent = "Abspielen"; }
    function load() {
      stop(); id = select.value; frames = [];
      H.request("GET", "/phantom/watch/rec/" + id, undefined, 8000).then(function (r) {
        if (id !== select.value) return;
        var res = r.ok && r.result ? (r.result.frames ? r.result : r.result.result) : null;
        frames = res && res.frames || [];
        slider.max = String(Math.max(0, frames.length - 1));
        show(0);
      });
    }
    select.addEventListener("change", load);
    slider.addEventListener("input", function () { stop(); show(Number(slider.value)); });
    play.addEventListener("click", function () {
      if (timer) { stop(); return; }
      if (frames.length < 2) return;
      if (Number(slider.value) >= frames.length - 1) show(0);
      play.textContent = "Anhalten";
      timer = setInterval(function () { var i = Number(slider.value) + 1; if (i >= frames.length || !document.body.contains(img)) stop(); else show(i); }, 100);
    });
    var content = recs.length ? [select, el("div", { style: "margin-top:8px" }, img), el("div", { "class": "row", style: "gap:10px;margin-top:8px" }, play, slider), info]
      : [el("div", { "class": "muted", text: "Noch keine Aufnahme. Bei eingeschaltetem Zeitraffer entsteht beim nächsten Druck eine." })];
    select.style.maxWidth = "100%";
    var box = el("div", { style: "min-width:0" }, content);
    H.dialog({ title: "Zeitraffer", content: box, ok: null, cancel: "Schließen" }).then(stop);
    if (recs.length) load();
  }
  W.timelapseButton = function (v) {
    return H.button(v, { label: "Zeitraffer", icon: "clock", reason: missing }, timelapse);
  };
  W.timelapseRow = function (v) {
    return H.block(v, {}, function () { return !!state(); }, function (b) {
      return state() ? option(b, "Zeitraffer aufnehmen", "ein Bild je Schicht (Simulation)", "timelapse") : null;
    });
  };

  // ---------- tilt controls ----------
  // Kippachsen-Karten (Wahl 19.12.2026, Seite 3, Frage 3 C): auf der Übersicht ausgeblendet, der Code bleibt.
  // true zeigt die jeweilige Karte wieder. Die Regler-Karte auf "Bewegung" ist seit 19.12. auch ausgeblendet (Tom: erstmal raus).
  W.tiltCards = { uebersicht: false, bewegung: false };
  // what the printer says about its tilt axes: {bed, head} or null (not reported)
  function ability() {
    var c = D.tiltCfg;
    if (D.sim()) return { bed: false, head: false };
    if (!c) return null;
    var head = c.head_tilt_enabled;
    return { bed: String(c.bed_kinematics || "3-PRS") !== "fixed", head: !(head === false || String(head).toLowerCase() === "false") };
  }
  function tiltReason(part) {
    if (!D.connected()) return "nicht verbunden";
    var a = ability();
    if (!a) return "Der Drucker meldet nicht, ob er kippen kann";
    if (part === "bed" && !a.bed) return "Das Bett steht fest (CAD v20)";
    if (part === "head" && !a.head) return "Der Kopf bleibt waagerecht (CAD v20)";
    if (!part && !a.bed && !a.head) return "CAD v20: Bett fest, Kopf waagerecht";
    return D.locked();
  }
  var angle = { A: 0, B: 0, P: 0, Q: 0 };
  function slider(v, letter, label, part) {
    var out = el("b", { style: "width:46px;text-align:right;flex:none", text: angle[letter] + "°" });
    var range = el("input", { type: "range", min: "-25", max: "25", step: "1", value: String(angle[letter]), "aria-label": label, "data-key": "tilt" + letter });
    range.addEventListener("input", function () { angle[letter] = Number(range.value); out.textContent = range.value + "°"; });
    var upd = function () { var r = tiltReason(part); range.disabled = !!r; range.title = r || ""; };
    v.on(upd); upd();
    return el("div", { "class": "row", style: "margin:4px 0" }, el("span", { style: "width:92px;flex:none", text: label }), range, out);
  }
  function move() {
    var a = ability(), words = [];
    if (a.bed) words.push("A" + angle.A, "B" + angle.B);
    if (a.head) words.push("P" + angle.P, "Q" + angle.Q);
    D.act({ title: "Auf diese Winkel kippen?", text: "Der Drucker bewegt die Kippachsen. Der Bauraum muss frei sein.", script: "D5X_TILT ON\nG90\nG1 " + words.join(" ") + " F600", ok: "Kippen" });
  }
  W.tiltCard = function (v) {
    var mode = H.t(v, "span", { "class": "sm" }, function () {
      var a = ability();
      if (!D.connected()) return "–";
      if (a && !a.bed && !a.head) return "bei diesem Aufbau gesperrt";
      var m = D.val("d5x_kinematics", "tilt_mode");
      return m === null ? "Kippmodus unbekannt" : m ? "Kippmodus an" : "Kippmodus aus";
    });
    function cmd(key, label, script, title, text) {
      return H.button(v, { cls: "sm", key: key, label: label, reason: function () { return tiltReason(); } }, function () { D.act({ title: title, text: text, script: script, ok: label }); });
    }
    return W.card("Kippachsen", "axes", mode, W.bd(
      W.kv(v, [["Bett A / B", W.tiltText], ["Kopf", W.headTilt]]),
      el("div", { style: "margin-top:8px" }, slider(v, "A", "Bett A", "bed"), slider(v, "B", "Bett B", "bed"), slider(v, "P", "Kopf P", "head"), slider(v, "Q", "Kopf Q", "head")),
      el("div", { "class": "row wrap", style: "gap:6px;margin-top:10px" },
        H.button(v, { cls: "sm pet", key: "tiltgo", label: "Kippen", reason: function () { return tiltReason(); } }, move),
        cmd("tilton", "Kippmodus an", "D5X_TILT ON", "Kippmodus einschalten?", "Die Motoren der Kippachsen bleiben bestromt."),
        cmd("tiltoff", "Auf 0° und aus", "D5X_TILT OFF", "Kippachsen auf 0° fahren?", "Bett und Kopf fahren auf 0°, danach ist der Kippmodus aus.")),
      H.t(v, "div", { "class": "hint", style: "margin-top:8px" }, function () {
        var a = ability();
        return a && !a.bed && !a.head ? "In der CAD v20 steht das Bett fest und der Kopf waagerecht. Die Regler werden frei, sobald ein Drucker Kippachsen meldet." : "Winkel außerhalb des Arbeitsraums lehnt Klipper ab.";
      })));
  };
}());
