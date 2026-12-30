// D5XSlicer (DTC) - tab "Zeichnen": from the finished G-code to the drawing printer (Tom 22.12.2026: preview with a
// time line, a start window with the camera picture, camera and preview side by side while drawing).
// License: AGPL-3.0. zeitplan() has no DOM, node tests it (tests/ablauf.test.js).
(function (wurzel) {
  "use strict";

  var HEBEN = 0.09;                                   // seconds per PEN_UP or PEN_DOWN (like png2plot.gcode)

  function utf8Laenge(s) { var n = 0; for (var i = 0; i < s.length; i++) { var c = s.charCodeAt(i); n += c < 128 ? 1 : c < 2048 ? 2 : c >= 0xD800 && c <= 0xDFFF ? 2 : 3; } return n; }

  // G-code of the drawing -> moves with their times, pen colour and the file position after each line (the printer
  // reports the file position, so the live view knows exactly how far it is)
  function zeitplan(gcode) {
    var zeilen = String(gcode).split("\n"), x = 0, y = 0, f = 3000, unten = false, t = 0, pos = 0, farbe = "#141414", breite = null;
    var z = [], stifte = [], pausen = [];
    for (var i = 0; i < zeilen.length; i++) {
      var s = zeilen[i];
      pos += utf8Laenge(s) + 1;
      var m = /^; STIFT (\d+)\/(\d+) (.*) (#[0-9a-fA-F]{6})\s*$/.exec(s);
      if (m) { farbe = m[4]; stifte.push({ nr: +m[1], von: +m[2], name: m[3], farbe: m[4] }); continue; }
      if (s === "PEN_DOWN" || s === "PEN_UP") {
        var neu = s === "PEN_DOWN";
        if (neu !== unten) t += HEBEN;
        unten = neu; continue;
      }
      if (s === "PAUSE") { pausen.push({ t: t, pos: pos }); continue; }
      if (s.charCodeAt(0) !== 71 || !/^G[01] /.test(s)) continue;
      var nx = x, ny = y, w = s.split(" ");
      for (var k = 1; k < w.length; k++) {
        var v = parseFloat(w[k].slice(1));
        if (w[k].charAt(0) === "X") nx = v; else if (w[k].charAt(0) === "Y") ny = v; else if (w[k].charAt(0) === "F" && v > 0) f = v;
      }
      var d = Math.hypot(nx - x, ny - y), dt = d / (f / 60);
      if (d > 0) z.push({ t0: t, t1: t + dt, x0: x, y0: y, x1: nx, y1: ny, unten: unten, farbe: farbe, pos: pos });
      t += dt; x = nx; y = ny;
    }
    return { zuege: z, dauer: t, stifte: stifte, pausen: pausen, bytes: pos };
  }

  // index of the move that is being driven at time t (zuege.length = all done)
  function beiZeit(plan, t) {
    var a = 0, b = plan.zuege.length;
    while (a < b) { var m = (a + b) >> 1; if (plan.zuege[m].t1 <= t) a = m + 1; else b = m; }
    return a;
  }
  // time of the printer's file position (bytes): the end of the last move read up to there
  function zeitBeiPosition(plan, pos) {
    var a = 0, b = plan.zuege.length;
    while (a < b) { var m = (a + b) >> 1; if (plan.zuege[m].pos <= pos) a = m + 1; else b = m; }
    return a ? plan.zuege[a - 1].t1 : 0;
  }

  function uhrzeit(ms) { var d = new Date(ms); return ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2); }
  function minuten(sek) {
    var m = sek / 60;
    if (m >= 60) return Math.floor(m / 60) + " h " + Math.round(m % 60) + " min";
    return m < 10 ? m.toFixed(1).replace(".", ",") + " min" : Math.round(m) + " min";
  }

  var api = { HEBEN: HEBEN, utf8Laenge: utf8Laenge, zeitplan: zeitplan, beiZeit: beiZeit, zeitBeiPosition: zeitBeiPosition, uhrzeit: uhrzeit, minuten: minuten };
  if (typeof module === "object" && module.exports) { module.exports = api; return; }

  // ======================= the page part =======================
  var $ = function (id) { return document.getElementById(id); };
  var umfeld = null;            // functions of zeichnen.js: post, neuZeichnen, toast, kameraBild, holeKamera, blattText, stift, bett
  var vorschau = { plan: null, t: 0, laeuft: false, tempo: 10, letzte: 0, ebene: null, fertigBis: 0 };
  var live = { an: false, plan: null, name: "", status: null, uhr: 0, holen: 0, start: 0, kopie: null, stopp: false };

  api.init = function (u) {
    umfeld = u;
    $("vs-spiel").onclick = function () { setzeLauf(!vorschau.laeuft); };
    $("vs-regler").oninput = function () { setzeLauf(false); vorschau.t = +this.value / 1000 * (vorschau.plan ? vorschau.plan.dauer : 0); zeigeZeit(); umfeld.neuZeichnen(); };
    $("vs-tempo").onclick = function () {
      vorschau.tempo = vorschau.tempo === 1 ? 10 : vorschau.tempo === 10 ? 60 : vorschau.tempo === 60 ? 300 : 1;
      this.textContent = vorschau.tempo + "×";
    };
    $("vs-zeichnen").onclick = function () { umfeld.startFragen(); };
    $("lv-pause").onclick = function () {
      var p = live.status && live.status.state === "paused";
      umfeld.post({ cmd: "steuern", was: p ? "resume" : "pause" });
      this.disabled = true;
    };
    $("lv-stopp").onclick = function () {
      var b = this;
      if (!live.stopp) {                                   // a second click stops; no accidental stop
        live.stopp = true; b.textContent = "Wirklich abbrechen?";
        setTimeout(function () { live.stopp = false; b.textContent = "Stopp"; }, 4000);
        return;
      }
      live.stopp = false; b.textContent = "Stopp"; umfeld.post({ cmd: "steuern", was: "cancel" });
    };
    $("lv-fertig").onclick = function () { api.liveAus(); umfeld.zurueckZumAnfang(); };
    $("lv-zurueck").onclick = function () { api.liveAus(); };
  };

  // ---------- preview with time line (z11 B) ----------
  api.vorschauAn = function (gcode) {
    vorschau.plan = zeitplan(gcode); vorschau.t = 0; vorschau.ebene = null; vorschau.fertigBis = 0;
    $("vs-tempo").textContent = vorschau.tempo + "×";
    setzeLauf(true); zeigeZeit(); umfeld.neuZeichnen();
  };
  api.vorschauAus = function () { setzeLauf(false); vorschau.plan = null; vorschau.ebene = null; };
  api.vorschauPlan = function () { return vorschau.plan; };
  function setzeLauf(an) {
    if (an && vorschau.plan && vorschau.t >= vorschau.plan.dauer) vorschau.t = 0;
    vorschau.laeuft = an; vorschau.letzte = 0;
    $("vs-spiel").textContent = an ? "❚❚" : "▶";
    $("vs-spiel").setAttribute("aria-label", an ? "Anhalten" : "Abspielen");
    if (an) requestAnimationFrame(schritt);
  }
  function schritt(jetzt) {
    if (!vorschau.laeuft || !vorschau.plan) return;
    if (vorschau.letzte) vorschau.t = Math.min(vorschau.plan.dauer, vorschau.t + (jetzt - vorschau.letzte) / 1000 * vorschau.tempo);
    vorschau.letzte = jetzt;
    zeigeZeit(); umfeld.neuZeichnen();
    if (vorschau.t >= vorschau.plan.dauer) { setzeLauf(false); return; }
    requestAnimationFrame(schritt);
  }
  function zeigeZeit() {
    var p = vorschau.plan; if (!p) return;
    $("vs-regler").value = p.dauer ? Math.round(vorschau.t / p.dauer * 1000) : 0;
    $("vs-zeit").textContent = minuten(vorschau.t) + " von " + minuten(p.dauer);
  }

  // the lines drawn up to the time t on top of the bed view; finished moves are kept on a second canvas.
  // zuBild: mm -> CSS pixels of the bed canvas, k: CSS pixels per mm, dpr, breite mm of the pen
  api.zeichneVorschau = function (ctx, zuBild, k, dpr, breite) {
    var p = vorschau.plan; if (!p) return;
    var e = vorschau.ebene, w = ctx.canvas.width, h = ctx.canvas.height, bis = beiZeit(p, vorschau.t);
    if (!e || e.width !== w || e.height !== h || bis < vorschau.fertigBis || e.k !== k || e.breite !== breite) {
      e = vorschau.ebene = document.createElement("canvas"); e.width = w; e.height = h; e.k = k; e.breite = breite; vorschau.fertigBis = 0;
    }
    var ex = e.getContext("2d");
    ex.setTransform(dpr, 0, 0, dpr, 0, 0);
    zeichneZuege(ex, p, vorschau.fertigBis, bis, zuBild, Math.max(1, breite * k));
    vorschau.fertigBis = bis;
    ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.drawImage(e, 0, 0); ctx.restore();
    var z = p.zuege[bis];
    if (z) {                                                 // the move under way, and the pen
      var a = Math.max(0, Math.min(1, (vorschau.t - z.t0) / Math.max(z.t1 - z.t0, 1e-9))), x = z.x0 + (z.x1 - z.x0) * a, y = z.y0 + (z.y1 - z.y0) * a;
      var p0 = zuBild(z.x0, z.y0), p1 = zuBild(x, y);
      if (z.unten) { ctx.strokeStyle = z.farbe; ctx.lineWidth = Math.max(1, breite * k); ctx.beginPath(); ctx.moveTo(p0[0], p0[1]); ctx.lineTo(p1[0], p1[1]); ctx.stroke(); }
      stift(ctx, p1[0], p1[1], z.unten);
    }
  };
  function zeichneZuege(ctx, plan, von, bis, zuBild, lw) {
    ctx.lineWidth = lw; ctx.lineCap = "round"; ctx.lineJoin = "round";
    var farbe = null;
    for (var i = von; i < bis; i++) {
      var z = plan.zuege[i];
      if (!z.unten) continue;
      if (z.farbe !== farbe) { if (farbe !== null) ctx.stroke(); farbe = z.farbe; ctx.strokeStyle = farbe; ctx.beginPath(); }
      var a = zuBild(z.x0, z.y0), b = zuBild(z.x1, z.y1);
      ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]);
    }
    if (farbe !== null) ctx.stroke();
  }
  function stift(ctx, x, y, unten) {
    ctx.save(); ctx.strokeStyle = "#f0883a"; ctx.fillStyle = "#f0883a"; ctx.lineWidth = 4; ctx.lineCap = "round";
    ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + 12, y - 24); ctx.stroke();
    ctx.beginPath(); ctx.arc(x, y, unten ? 5 : 4, 0, 2 * Math.PI); if (unten) ctx.fill(); else { ctx.lineWidth = 1.5; ctx.stroke(); }
    ctx.restore();
  }

  // ---------- start window (z12 C) ----------
  // info: {minuten, striche, blatt, blattOk, stiftName, wechsel:[names], bild: canvas, kamera: data URL or ""}
  api.startFenster = function (info, los) {
    var f = $("startfenster");
    $("sf-kamera").hidden = !info.kamera; $("sf-keinekamera").hidden = !!info.kamera;
    if (info.kamera) $("sf-kamera").src = info.kamera;
    var z = $("sf-bild"), zx = z.getContext("2d");
    z.width = info.bild.width; z.height = info.bild.height; zx.drawImage(info.bild, 0, 0);
    $("sf-dauer").textContent = "Zeichnung, " + minuten(info.minuten * 60) + ", " + info.striche + " Striche";
    var l = $("sf-liste"); l.textContent = "";
    function punkt(text, ok) { var li = document.createElement("li"); li.textContent = text; li.className = ok ? "ok" : "pruefen"; l.appendChild(li); }
    punkt(info.blatt, info.blattOk);
    punkt("Stift " + info.pen + ": " + info.stiftName, false);
    $("sf-stifttext").textContent = "Ja, die Stifte stecken so: " + info.docks + ". Die Düse wird nicht geheizt.";
    if (info.wechsel.length > 1) punkt((info.wechsel.length - 1) + "× Stift wechseln: " + info.wechsel.join(" → ") + (info.hand ? " (Pause, dann Weiter)" : " (wechselt der Drucker selbst)"), false);
    var steckt = $("sf-stift");   // ask every time: a missing pen means a plot in the air
    steckt.checked = false; $("sf-starten").disabled = true;
    steckt.onchange = function () { $("sf-starten").disabled = !steckt.checked; };
    f.hidden = false;
    $("sf-abbrechen").onclick = function () { f.hidden = true; };
    $("sf-starten").onclick = function () { f.hidden = true; los(); };
    steckt.focus();
  };
  api.startFensterAus = function () { $("startfenster").hidden = true; };

  // ---------- while drawing (z13 C) ----------
  api.liveAn = function (gcode, name, stiftbreite) {
    api.vorschauAus();
    live.an = true; live.plan = zeitplan(gcode); live.name = name; live.status = null; live.start = Date.now(); live.breite = stiftbreite || 0.5; live.kopie = null; live.stopp = false; live.lief = false;
    $("ansicht-live").hidden = false; document.body.classList.add("live");
    $("lv-pause").disabled = false; $("lv-pause").textContent = "Pause"; $("lv-stopp").disabled = false; $("lv-stopp").textContent = "Stopp";
    $("lv-fertig").hidden = true; $("lv-banner").hidden = true;
    anzeigen();
    clearInterval(live.uhr); clearInterval(live.holen);
    live.uhr = setInterval(function () { umfeld.post({ cmd: "status" }); }, 2000);
    live.holen = setInterval(function () { umfeld.holeKamera(); }, 3000);
    umfeld.post({ cmd: "status" }); umfeld.holeKamera();
  };
  api.liveAus = function () {
    live.an = false; clearInterval(live.uhr); clearInterval(live.holen);
    $("ansicht-live").hidden = true; document.body.classList.remove("live");
    umfeld.neuZeichnen();
  };
  api.liveOffen = function () { return live.an; };
  api.kamera = function (url) {
    if (!live.an) return;
    $("lv-kamera").hidden = !url; $("lv-keinekamera").hidden = !!url;
    if (url) $("lv-kamera").src = url;
  };
  api.status = function (s) {
    if (!live.an || !s) return;
    live.status = s;
    if (s.state === "printing" || s.state === "paused") live.lief = true;
    anzeigen();
  };

  function anzeigen() {
    var p = live.plan, s = live.status, pos = s && s.position ? s.position : 0, zeit = p ? zeitBeiPosition(p, pos) : 0;
    var state = s ? s.state : "", fertig = state === "complete" || live.lief && state === "standby" && s.progress >= 1;
    var anteil = fertig ? 1 : p && p.dauer ? zeit / p.dauer : 0;
    $("lv-prozent").textContent = Math.round(anteil * 100) + " %";
    $("lv-balken").style.width = Math.round(anteil * 100) + "%";
    var rest = p ? Math.max(0, p.dauer - zeit) : 0, text;
    if (!s) text = "Warte auf den Drucker …";
    else if (s.fehler) text = s.fehler;
    else if (s.fremd) text = "Der Drucker macht gerade etwas anderes.";
    else if (fertig) text = "Fertig.";
    else if (state === "cancelled") text = "Abgebrochen.";
    else if (state === "error") text = "Fehler: " + (s.message || "siehe Drucker");
    else if (state === "paused") text = "Pause · noch " + minuten(rest);
    else if (state === "printing" && !zeit) text = s.message ? s.message : "Start: Kalibrieren und Stift holen …";
    else if (state === "printing") text = "noch " + minuten(rest) + " · fertig " + uhrzeit(Date.now() + rest * 1000);
    else text = "Der Drucker zeichnet gerade nicht.";
    $("lv-rest").textContent = text;
    var wechsel = /^Stift wechseln: (.*)$/.exec(s && s.message || "");
    $("lv-banner").hidden = !(state === "paused" && wechsel);
    if (wechsel) $("lv-banner").textContent = "Stift wechseln: " + wechsel[1] + " einsetzen, dann „Weiter“.";
    var zuEnde = fertig || state === "cancelled" || state === "error";
    $("lv-pause").textContent = state === "paused" ? "Weiter" : "Pause";
    $("lv-pause").disabled = !(state === "printing" || state === "paused");
    $("lv-stopp").disabled = !(state === "printing" || state === "paused");
    $("lv-fertig").hidden = !zuEnde;
    zeichneLive(zeit);
  }

  function zeichneLive(zeit) {
    var c = $("lv-bild"), p = live.plan; if (!p) return;
    var r = c.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    var w = Math.max(10, Math.round(r.width * dpr)), h = Math.max(10, Math.round(r.height * dpr));
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
    var ctx = c.getContext("2d");
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, w, h);
    var x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    p.zuege.forEach(function (z) { if (!z.unten) return; x0 = Math.min(x0, z.x0, z.x1); x1 = Math.max(x1, z.x0, z.x1); y0 = Math.min(y0, z.y0, z.y1); y1 = Math.max(y1, z.y0, z.y1); });
    if (!(x1 > x0 || y1 > y0)) return;
    var rand = 10, k = Math.min(w / (x1 - x0 + 2 * rand), h / (y1 - y0 + 2 * rand));
    var ox = w / 2 - (x0 + x1) / 2 * k, oy = h / 2 + (y0 + y1) / 2 * k;
    function zuBild(x, y) { return [ox + x * k, oy - y * k]; }
    var a = zuBild(x0 - rand, y1 + rand), b = zuBild(x1 + rand, y0 - rand);
    ctx.fillStyle = "#fff"; ctx.fillRect(a[0], a[1], b[0] - a[0], b[1] - a[1]);
    var bis = beiZeit(p, zeit), lw = Math.max(1, live.breite * k);
    ctx.globalAlpha = 0.13; zeichneZuege(ctx, p, bis, p.zuege.length, zuBild, lw);
    ctx.globalAlpha = 1; zeichneZuege(ctx, p, 0, bis, zuBild, lw);
    var z = p.zuege[bis];
    if (z && live.status && (live.status.state === "printing" || live.status.state === "paused")) { var q = zuBild(z.x0, z.y0); stift(ctx, q[0], q[1], z.unten); }
  }
  api.neuGross = function () { if (live.an) anzeigen(); };

  wurzel.ZeichnenAblauf = api;
})(this);
