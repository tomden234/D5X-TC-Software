// D5XSlicer (DTC) - tab "Zeichnen": the three steps (picture, style, on the sheet), the bed view with the mouse, the
// settings and the way to the printer. License: AGPL-3.0.
// The picture is prepared by bild.js, turned into lines by png2plot.js (pixel space, once per picture and setting);
// placing it only moves those lines. Styles: stile.js, pens: stifte.js, extras: extras.js, preview and printer: ablauf.js.
// The bed shows the live top view of the cameras K1 + K2 (vogel.js, 0.5 mm per pixel); without a printer a computed picture.
(function () {
  "use strict";
  var P = window.Png2Plot, V = window.Vogel, A = window.ZeichnenAssistent, S = window.ZeichnenStile, B = window.ZeichnenBild,
    F = window.ZeichnenStifte, E = window.ZeichnenExtras, L = window.ZeichnenAblauf, $ = function (id) { return document.getElementById(id); };
  var R_BETT = 220, R_MAX = P.R_MAX;
  var SCHRITTE = ["bild", "linien", "lage", "pruefen"];
  var SPEICHER = "d5xZeichnen";

  var st = {
    quelle: null, name: "", vorb: B.neu(), fertig: null, bild: null, img: null, auto: null,
    o: null, preset: null, stil: "auto", dichte: S.DICHTE_STANDARD, mehr: false,
    farbe: "eins", farben: F.DREI.slice(), stifte: [], stiftId: "kuli",
    x0: 0, y0: 0, breite: 190, dreh: 0, rahmen: "keiner", px: [], ebenen: [], mm: [], aussen: 0,
    docks: null, sn: 0, farbStifte: [0, 1, 2], elemente: [], aktiv: -1, blatt: null, blattGelegt: false, rechnen: 0, rechnet: false, fertigZahl: 0
  };
  var cv = $("leinwand"), ctx = cv.getContext("2d"), view = { k: 1, cx: 0, cy: 0, dpr: 1 }, zug = null;

  // ---------- pens ----------
  function merkliste() { try { var m = JSON.parse(localStorage.getItem("d5xPens") || "[]"); return Array.isArray(m) ? m : []; } catch (e) { return []; } }
  function stiftListe() { return F.mitMerkliste(F.liste(st.stifte), merkliste()); }
  function stift() { return F.finde(stiftListe(), st.stiftId); }

  // the pens in the docks; st.sn = the chosen one, its pen type is st.stiftId
  function dockListe() {
    st.docks = F.docks(st.docks, st.stiftId);
    if (!st.docks[st.sn]) st.sn = st.docks.findIndex(function (e) { return e; });
    return st.docks;
  }
  function stiftVon(s) { return F.finde(stiftListe(), dockListe()[s].stift); }
  function farbStift(i) { var l = dockListe(), s = st.farbStifte[i]; return l[s] ? s : st.sn; }
  function dockAntippen(d) {
    var l = dockListe(), s = F.imDock(l, d);
    if (s < 0) { s = d; l[s] = { dock: d, stift: st.stiftId }; }
    st.sn = s; st.stiftId = l[s].stift; stiftFelder(); farbFelder(); platzieren(); vorschauZeichnen();
  }
  function stiftRaus() {
    var l = dockListe(); l[st.sn] = null;
    st.sn = l.findIndex(function (e) { return e; }); if (st.sn >= 0) st.stiftId = l[st.sn].stift;
    stiftFelder(); farbFelder(); platzieren(); vorschauZeichnen();
  }
  function docksZeigen() {
    var l = dockListe(), w = $("docks"); w.textContent = "";
    for (var d = 0; d < 8; d++) (function (d) {
      var s = F.imDock(l, d), b = document.createElement("button"), o = document.createElement("span"), u = document.createElement(s < 0 ? "span" : "b");
      b.type = "button"; b.dataset.dock = d; o.textContent = "S" + d; u.textContent = s < 0 ? "leer" : "Stift";
      b.appendChild(o); b.appendChild(u);
      if (s >= 0) b.style.borderBottomColor = stiftVon(s).farbe;
      b.setAttribute("aria-pressed", String(s === st.sn));
      b.setAttribute("aria-label", "Platz S" + d + (s < 0 ? ", leer" : ", " + stiftVon(s).name));
      b.onclick = function () { dockAntippen(d); };
      w.appendChild(b);
    })(d);
    $("stiftwahl").textContent = "S" + st.sn;
    $("stiftraus").hidden = l.filter(Boolean).length < 2;
    $("stiftraus").textContent = "S" + st.sn + " herausnehmen";
  }

  // ---------- style and settings ----------
  function stilInfo() { return S.stil(st.stil) ? S.aufgeloest(st.stil, st.auto) : null; }
  function stilName() { var s = S.stil(st.stil); return !s ? "Eigene Einstellung" : s.id === "auto" ? "Empfohlen: " + S.aufgeloest("auto", st.auto).name : s.name; }
  function stellPreset(key) { var p = S.PRESETS[key]; st.preset = key; var tonk = st.o ? st.o.tonk : 0; st.o = JSON.parse(JSON.stringify(p.o)); st.o.tonk = tonk; }
  function stilOptionen() {                                 // a fresh copy of the style's preset at the chosen density
    var tonk = st.o ? st.o.tonk || 0 : 0;
    st.o = S.optionen(st.stil, st.dichte, st.auto, { kontrast: tonk });
    st.preset = stilInfo().preset;
  }
  function stilWaehlen(id) {
    st.stil = id;
    if (S.stil(id).mehr) st.mehr = true;
    stilOptionen(); optionenFelder(); streifenMarkieren(); neuRechnen(0, true);
  }
  // the density slider scales the spacings of the settings as they are now, so fine settings are kept
  function dichteSetzen(wert) {
    var f = S.dichteFaktor(wert) / S.dichteFaktor(st.dichte), o = st.o, a = o.arten;
    function hat(x) { return a.indexOf(x) >= 0; }
    function mal(k) { if (o[k] != null) o[k] = Math.round(o[k] * f * 1000) / 1000; }
    if (hat("wellen") || hat("spirale") || hat("punkte")) { mal("wabstand"); mal("wperiode"); }
    if (hat("schraffur") || hat("fluss")) mal("abstand");
    if (hat("kreuzstich")) mal("zelle");
    if (hat("kritzel")) mal("ink");
    if (hat("xdog") && !hat("fluss") && !hat("schraffur")) mal("xeps");
    st.dichte = wert;
  }
  // which style value the second slider of step 2 changes
  function zweitDef() {
    var s = stilInfo(); if (s && S.ZWEIT[s.id]) return S.ZWEIT[s.id];
    var a = st.o.arten, folge = [["wellen", "wellen"], ["spirale", "spirale"], ["punkte", "punkte"], ["kreuzstich", "kreuzstich"], ["schraffur", "schraffur"], ["fluss", "kupfer"], ["kritzel", "kritzel"], ["xdog", "strich"]];
    for (var i = 0; i < folge.length; i++) if (a.indexOf(folge[i][0]) >= 0) return S.ZWEIT[folge[i][1]];
    return null;
  }
  function stilFelder() {
    $("dichte").value = st.dichte; $("w_dichte").textContent = S.dichteWort(st.dichte);
    $("dichte").parentNode.hidden = st.o.arten.indexOf("bleistift") >= 0;   // the pen width alone sets its lines
    var z = zweitDef(); $("zweitfeld").hidden = !z;
    if (z) {
      var e = $("zweit"), v = st.o[z[0]];
      if (v == null) v = z[2];
      $("zweitname").textContent = z[1];
      if (document.activeElement !== e) { e.min = z[2]; e.max = z[3]; e.step = z[4]; e.value = v; }
      $("w_zweit").textContent = z[5] === "%" ? Math.round(v * 100) + " %" : (Math.round(v * 100) / 100) + z[5];
    }
    var k = st.o.tonk || 0;
    if (document.activeElement !== $("kontrast")) $("kontrast").value = k;
    $("w_kontrast").textContent = (k > 0 ? "+" : "") + k;
    dichteWarnen();
  }
  function dichteWarnen() {   // the lines lie closer than the pen is wide: it becomes nearly black
    var el = $("dichtewarn"), a = st.o.arten, key = a.indexOf("kreuzstich") >= 0 ? "zelle" : a.indexOf("schraffur") >= 0 || a.indexOf("fluss") >= 0 ? "abstand" :
      a.indexOf("wellen") >= 0 || a.indexOf("spirale") >= 0 ? "wabstand" : null;
    var mm = st.img && key ? st.o[key] * st.breite / st.img.w : null;
    el.hidden = !(mm !== null && mm < stift().breite * 0.9);
    if (!el.hidden) el.textContent = "Die Linien liegen " + mm.toFixed(2).replace(".", ",") + " mm auseinander, der Stift ist " +
      String(stift().breite).replace(".", ",") + " mm breit: es wird fast schwarz. Dichte verringern oder größer zeichnen.";
  }

  // ---------- fine settings (all sliders, as before) ----------
  function anzeige(r, v) { return r[5] === "%" ? Math.round(v * 100) + " %" : (Math.round(v * 100) / 100) + r[5]; }
  function eigen() { st.stil = "eigen"; st.preset = null; $("preset").value = ""; streifenMarkieren(); }
  function reglerBauen() {
    Object.keys(S.REGLER).forEach(function (box) {
      var el = $(box); el.innerHTML = "";
      S.REGLER[box].forEach(function (r) {
        var d = document.createElement("div"); d.className = "feld";
        d.innerHTML = '<label for="o_' + r[0] + '">' + r[1] + '</label><input type="range" id="o_' + r[0] + '" min="' + r[2] + '" max="' + r[3] + '" step="' + r[4] + '"><span id="w_' + r[0] + '"></span>';
        el.appendChild(d);
        d.querySelector("input").oninput = function () {
          eigen(); st.o[r[0]] = +this.value; if (r[0] === "schwelle") st.o.schwauto = false;
          if (r[0] === "rahmenlaenge") st.o.rahmen = st.o.rahmen ? +this.value : 0;
          optionenFelder(); neuRechnen(r[0] === "detail" ? 250 : null, r[0] === "detail");
        };
      });
    });
    var pr = $("preset"); pr.innerHTML = '<option value="">Eigene Einstellung</option>' + Object.keys(S.PRESETS).map(function (k) { return '<option value="' + k + '">' + S.PRESETS[k].name + '</option>'; }).join("");
    pr.onchange = function () {
      if (!this.value) return;
      var k = this.value, s = S.STILE.filter(function (x) { return x.preset === k; })[0];
      st.stil = s ? s.id : "eigen"; if (s && s.mehr) st.mehr = true;
      stellPreset(k); optionenFelder(); streifenMarkieren(); neuRechnen(0, true);
    };
    document.querySelectorAll("button[data-art]").forEach(function (b) {
      b.onclick = function () {
        eigen();
        var a = st.o.arten, i = a.indexOf(b.dataset.art);
        if (i >= 0) { if (a.length > 1) a.splice(i, 1); } else a.push(b.dataset.art);
        optionenFelder(); neuRechnen(0);
      };
    });
    [["o_invert", "invert"], ["o_kreuz", "kreuz"], ["o_lokal", "lokal", function (c) { return c ? 0.04 : 0; }], ["o_rahmen", "rahmen", function (c) { return c ? st.o.rahmenlaenge || 0.4 : 0; }],
      ["o_schwauto", "schwauto"], ["o_glatt2", "skal", function (c) { return c ? 2 : 1; }]].forEach(function (c) {
      $(c[0]).onchange = function () { eigen(); st.o[c[1]] = c[2] ? c[2](this.checked) : this.checked; optionenFelder(); neuRechnen(0); };
    });
  }
  function optionenFelder() {
    var o = st.o;
    Object.keys(S.REGLER).forEach(function (box) {
      S.REGLER[box].forEach(function (r) {
        var e = $("o_" + r[0]); if (document.activeElement !== e) e.value = o[r[0]];
        $("w_" + r[0]).textContent = r[0] === "schwelle" && o.schwauto ? "auto" : anzeige(r, o[r[0]]);
      });
    });
    $("o_invert").checked = !!o.invert; $("o_kreuz").checked = !!o.kreuz; $("o_lokal").checked = !!o.lokal; $("o_rahmen").checked = !!o.rahmen;
    $("o_schwauto").checked = !!o.schwauto; $("o_glatt2").checked = o.skal > 1;
    document.querySelectorAll("button[data-art]").forEach(function (b) { b.setAttribute("aria-pressed", String(o.arten.indexOf(b.dataset.art) >= 0)); });
    kartenAnordnen(); autohilfe(); stilFelder();
    $("modushilfe").textContent = o.arten.map(function (a) { return S.HILFE[a]; }).join(" ");
    if (st.preset && S.PRESETS[st.preset]) { $("preset").value = st.preset; $("presethilfe").textContent = S.PRESETS[st.preset].hilfe; } else $("presethilfe").textContent = "";
  }
  // Fine settings: cards fold, and only what the chosen line types need is shown
  var zu = { r_bild: true, r_linien: true };
  var NUR = { r_kritzel: ["kritzel"], r_schraffur: ["schraffur", "fluss"], r_wellen: ["wellen", "spirale", "punkte"] };
  var SLIDER_ART = { xsig: ["xdog"], xeps: ["xdog"], fluss_r: ["fluss"], abstand: ["schraffur", "fluss"], winkel: ["schraffur", "fluss"] };
  function kartenAnordnen() {
    var tab = $("fein"), a = st.o.arten;
    function braucht(l) { return l.some(function (x) { return a.indexOf(x) >= 0; }); }
    tab.querySelectorAll(".karte").forEach(function (k) {
      var box = k.querySelector("[id^='r_']"), id = box ? box.id : null, kopf = k.querySelector(".kopf");
      if (!id || !kopf) return;
      k.hidden = !!(NUR[id] && !braucht(NUR[id]));
      if (!kopf.dataset.fold) {
        kopf.dataset.fold = "1"; kopf.style.cursor = "pointer"; kopf.title = "Auf- oder zuklappen";
        kopf.insertAdjacentHTML("afterbegin", '<span class="pfeil"></span> ');
        kopf.onclick = function () { zu[id] = !zu[id]; kartenAnordnen(); };
      }
      k.classList.toggle("zu", !!zu[id]);
      kopf.querySelector(".pfeil").textContent = zu[id] ? "▸" : "▾";
    });
    Object.keys(SLIDER_ART).forEach(function (key) { var e = $("o_" + key); if (e && e.parentNode) e.parentNode.hidden = !braucht(SLIDER_ART[key]); });
  }

  // ---------- automatic choice (Tom 2026-12-21, method A) ----------
  function autoBewerten() {                                  // on a small copy (300 px), as the phone app does
    var c0 = st.fertig; if (!c0) return;
    var s = Math.max(1, Math.max(c0.width, c0.height) / 300), w = Math.max(1, Math.round(c0.width / s)), h = Math.max(1, Math.round(c0.height / s));
    var c = document.createElement("canvas"); c.width = w; c.height = h;
    var x = c.getContext("2d"); x.drawImage(c0, 0, 0, w, h);
    st.auto = A.autoVerfahren(P.grau(x.getImageData(0, 0, w, h).data, w, h));
  }
  function autohilfe() {
    var t = $("autohilfe");
    if (!st.auto) { t.textContent = "Nach dem Laden wählt der Assistent das Verfahren selbst."; return; }
    var name = st.auto.verfahren === "xdog" ? "Strich (feine Linien)" : "Wellenlinien (Foto)";
    t.textContent = (st.stil === "auto" ? "Gewählt: " : "Empfohlen: ") + name + ". Mitteltöne " + Math.round(st.auto.anteil * 100) + " %, darum " +
      (st.auto.verfahren === "xdog" ? "eine Strichzeichnung." : "ein Foto.");
  }

  // ---------- the strip of styles with small pictures ----------
  var daumen = { gen: 0, offen: [] };
  function streifenBauen() {
    var box = $("streifen"); box.textContent = "";
    S.STILE.forEach(function (s) {
      var b = document.createElement("button"); b.type = "button"; b.setAttribute("role", "radio"); b.dataset.stil = s.id;
      if (s.mehr) b.dataset.mehr = "1";
      var c = document.createElement("canvas"); c.width = 188; c.height = 148;
      var n = document.createElement("span"); n.textContent = s.name;
      b.appendChild(c); b.appendChild(n); b.onclick = function () { stilWaehlen(s.id); };
      box.appendChild(b);
    });
    var m = document.createElement("button"); m.type = "button"; m.className = "mehr"; m.id = "mehrstile";
    m.onclick = function () { st.mehr = !st.mehr; streifenMarkieren(); daumenWeiter(); };
    box.appendChild(m);
  }
  function streifenMarkieren() {
    document.querySelectorAll("#streifen button[data-stil]").forEach(function (b) {
      b.setAttribute("aria-checked", String(b.dataset.stil === st.stil));
      b.hidden = !!b.dataset.mehr && !st.mehr;
    });
    var m = $("mehrstile"); if (m) m.textContent = st.mehr ? "◂ Weniger" : "Mehr ▸";
  }
  function daumenNeu() {                                     // the picture changed: draw the small pictures again
    daumen.gen++; daumen.offen = st.fertig ? S.STILE.slice() : [];
    document.querySelectorAll("#streifen canvas").forEach(function (c) { c.getContext("2d").clearRect(0, 0, c.width, c.height); });
  }
  function daumenWeiter() {
    var gen = daumen.gen;
    if ($("seite").dataset.tab !== "linien" || !daumen.offen.length) return;
    var i = 0; while (i < daumen.offen.length && daumen.offen[i].mehr && !st.mehr) i++;
    if (i >= daumen.offen.length) return;
    var s = daumen.offen.splice(i, 1)[0];
    setTimeout(function () {
      if (gen !== daumen.gen) return;
      daumenZeichnen(s); daumenWeiter();
    }, 30);
  }
  function daumenZeichnen(s) {
    var c0 = st.fertig, f = Math.min(1, 260 / Math.max(c0.width, c0.height)), w = Math.max(1, Math.round(c0.width * f)), h = Math.max(1, Math.round(c0.height * f));
    var c = document.createElement("canvas"); c.width = w; c.height = h;
    var x = c.getContext("2d"); x.imageSmoothingQuality = "high"; x.drawImage(c0, 0, 0, w, h);
    var img = P.grau(x.getImageData(0, 0, w, h).data, w, h);
    var o = S.optionen(s.id, st.dichte, st.auto, { kontrast: st.o.tonk || 0 });
    o.wabstand *= 0.6; o.wperiode *= 0.6; o.abstand = Math.max(2, o.abstand * 0.7); o.zelle = Math.max(3, o.zelle * 0.6);
    o.fleck = Math.min(o.fleck, 1); o.minlen *= 0.5; o.ink *= 2; o.kmax_pts = 25000; o.skal = 1;
    var opt = optionenFuer(o); opt.stiftpx = undefined;                 // the small picture has its own scale
    var linien = P.linienPlus(img, opt);
    var ziel = document.querySelector('#streifen button[data-stil="' + s.id + '"] canvas'); if (!ziel) return;
    var z = ziel.getContext("2d"), k = Math.min(ziel.width / w, ziel.height / h), ox = (ziel.width - w * k) / 2, oy = (ziel.height - h * k) / 2;
    z.clearRect(0, 0, ziel.width, ziel.height); z.fillStyle = "#fff"; z.fillRect(0, 0, ziel.width, ziel.height);
    zeichneLinien(z, linien, ox, oy, k, "#141414", 1);
  }
  function zeichneLinien(z, linien, ox, oy, k, farbe, breite) {
    z.strokeStyle = farbe; z.lineWidth = breite; z.lineJoin = "round"; z.lineCap = "round"; z.beginPath();
    linien.forEach(function (l) {
      z.moveTo(ox + l[0][0] * k, oy + l[0][1] * k);
      for (var i = 1; i < l.length; i++) z.lineTo(ox + l[i][0] * k, oy + l[i][1] * k);
    });
    z.stroke();
  }

  // ---------- the big preview of step 2 ----------
  function vorschauZeichnen() {
    var c = $("vorschau"), r = c.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    if (!r.width) return;
    c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr);
    var z = c.getContext("2d");
    z.setTransform(dpr, 0, 0, dpr, 0, 0); z.clearRect(0, 0, r.width, r.height);
    if (!st.img) return;
    var rand = 18, k = Math.min((r.width - 2 * rand) / st.img.w, (r.height - 2 * rand) / st.img.h), w = st.img.w * k, h = st.img.h * k;
    var ox = (r.width - w) / 2, oy = (r.height - h) / 2;
    z.fillStyle = "#fff"; z.shadowColor = "rgba(0,0,0,.4)"; z.shadowBlur = 16; z.fillRect(ox - 6, oy - 6, w + 12, h + 12); z.shadowBlur = 0;
    var breite = Math.max(0.55, stift().breite * w / Math.max(st.breite, 1));
    z.globalCompositeOperation = "multiply";
    st.px.forEach(function (e) { zeichneLinien(z, e.linien, ox, oy, k, e.farbe ? F.farbe(e.farbe).wert : stift().farbe, breite); });
    z.globalCompositeOperation = "source-over";
  }
  function stilKarte() {
    $("stilname").textContent = stilName();
    var s = st.schaetzung;
    $("stildaten").textContent = st.rechnet ? "rechnet …" : s ? L.minuten(s.minuten * 60) + ", " + s.linienzuege + " Striche" : "";
    $("stilnehmen").disabled = st.rechnet || !st.mm.length;
  }

  // ---------- slicer bridge ----------
  function post(msg) {
    msg.d5x = "zeichnen";
    if (window.wx && typeof window.wx.postMessage === "function") { window.wx.postMessage(JSON.stringify(msg)); return true; }
    if (window.chrome && window.chrome.webview) { window.chrome.webview.postMessage(JSON.stringify(msg)); return true; }
    return false;
  }
  window.D5XDraw = {
    settings: function (text) { einstellungenLaden(text); },
    theme: function (dark) { document.documentElement.dataset.theme = dark ? "dark" : "light"; zeichnen(); vorschauZeichnen(); },
    toast: function (text) { toast(text); },
    kameras: function (a) { kameraAntwort(a || {}); },
    pause: function () { kam.warten = false; },
    bild: function (name, src) { bildAusQuelle(src, name); },
    status: function (s) { L.status(s); },
    gesendet: function (ok, text) { gesendet(ok, text); }
  };
  var q = /[?&]theme=(dark|light)/.exec(location.search);
  document.documentElement.dataset.theme = q ? q[1] : "light";

  var toastTimer = 0;
  function toast(text) {
    var t = $("toast"); t.textContent = text; t.classList.add("on");
    clearTimeout(toastTimer); toastTimer = setTimeout(function () { t.classList.remove("on"); }, 3200);
  }

  // ---------- picture ----------
  function bereiten() {                                     // the prepared picture at working size
    var im = st.fertig; if (!im) return;
    var s = Math.max(im.width, im.height) / st.o.detail, w = im.width, h = im.height;
    if (s > 1 || (s !== 1 && (st.o.arten.indexOf("kritzel") >= 0 || st.o.hoch))) { w = Math.max(1, Math.round(w / s)); h = Math.max(1, Math.round(h / s)); }
    var c = document.createElement("canvas"); c.width = w; c.height = h;
    var x = c.getContext("2d"); x.imageSmoothingQuality = "high"; x.drawImage(im, 0, 0, w, h);
    st.img = P.grau(x.getImageData(0, 0, w, h).data, w, h);
    st.bild = c;
    var q = st.quelle;
    $("dateiname").textContent = st.name + " · " + (q.naturalWidth || q.width) + " × " + (q.naturalHeight || q.height) + " px" + (s !== 1 && w !== im.width ? " (gerechnet mit " + w + " × " + h + ")" : "");
  }
  function bildAusQuelle(src, name, ohneMerken) {
    var im = new Image();
    im.onload = function () {
      st.quelle = im; st.name = name; st.vorb = B.neu(); st.blatt = null; st.blattGelegt = false; st.aktiv = -1;
      if (!ohneMerken) { B.merken(name, im); zuletztZeigen(); }
      $("hintergrund").checked = false; $("v_heller").value = 0; $("v_kontrast").value = 0;
      elementListe(); vorbNeu(true);
      schritt("bild");
    };
    im.onerror = function () { toast("Das Bild konnte nicht gelesen werden."); };
    im.src = src;
  }
  // the preparation changed (or a new picture): judge, compute, lay on the sheet
  function vorbNeu(neu) {
    if (!st.quelle) return;
    var altVerh = st.img ? st.img.h / st.img.w : 0;
    st.fertig = B.vorbereiten(st.quelle, st.vorb);
    autoBewerten();
    if (st.stil === "auto") stilOptionen();
    bereiten(); optionenFelder(); daumenNeu();
    if (neu || Math.abs(st.img.h / st.img.w - altVerh) > 0.01) legeAufBlatt();
    schnittBildNeu(); neuRechnen(0);
  }
  function bildAusDatei(f) {
    if (!f) return;
    if (!/^image\//.test(f.type) && !/\.svg$/i.test(f.name)) { toast("Bitte ein Bild wählen (PNG, JPG, BMP, GIF, WebP, SVG)."); return; }
    var r = new FileReader();
    r.onload = function () { bildAusQuelle(r.result, f.name.replace(/\.[^.]+$/, "")); };
    r.readAsDataURL(f);
  }
  // test picture as in tests/testbild.html: circle, line and the text "DTC"
  function testbild() {
    var c = document.createElement("canvas"); c.width = 400; c.height = 300;
    var x = c.getContext("2d");
    x.fillStyle = "#fff"; x.fillRect(0, 0, 400, 300); x.strokeStyle = "#000"; x.lineWidth = 6;
    x.beginPath(); x.arc(110, 130, 80, 0, 2 * Math.PI); x.stroke();
    x.beginPath(); x.moveTo(220, 60); x.lineTo(380, 200); x.stroke();
    x.fillStyle = "#000"; x.font = "bold 48px Arial"; x.fillText("DTC", 210, 270);
    bildAusQuelle(c.toDataURL("image/png"), "testbild", true);
  }
  function zuletztZeigen() {
    var l = B.laden(), box = $("zuletzt"); box.textContent = "";
    $("zuletztfeld").hidden = !l.length;
    l.forEach(function (e) {
      var b = document.createElement("button"); b.type = "button"; b.title = e.name;
      var im = document.createElement("img"); im.src = e.src; im.alt = e.name;
      b.appendChild(im); b.onclick = function () { bildAusQuelle(e.src, e.name, true); };
      box.appendChild(b);
    });
  }

  // ---------- step 1: crop and versions ----------
  var schnitt = { bild: null, feld: null, zug: null };
  function schnittBildNeu() {
    if (!st.quelle) return;
    var v = JSON.parse(JSON.stringify(st.vorb)); v.ausschnitt = "ganz";
    schnitt.bild = B.vorbereiten(st.quelle, v, 1000);
    var box = $("fassungen"); box.textContent = "";
    B.FASSUNGEN.forEach(function (f) {
      var w = JSON.parse(JSON.stringify(st.vorb)); w.fassung = f.id; w.heller = 0; w.kontrast = 0;
      var b = document.createElement("button"); b.type = "button"; b.setAttribute("role", "radio"); b.setAttribute("aria-checked", String(st.vorb.fassung === f.id)); b.dataset.fassung = f.id;
      var c = B.vorbereiten(st.quelle, w, 300), n = document.createElement("span"); n.textContent = f.name;
      b.appendChild(c); b.appendChild(n);
      b.onclick = function () { st.vorb.fassung = f.id; vorbNeu(false); };
      box.appendChild(b);
    });
    schnittZeichnen(); ausschnittMarkieren();
  }
  function ausschnittMarkieren() {
    document.querySelectorAll("#ausschnitt button").forEach(function (b) { b.setAttribute("aria-checked", String(b.dataset.a === st.vorb.ausschnitt)); });
    $("spiegeln").setAttribute("aria-pressed", String(st.vorb.spiegeln));
  }
  function schnittZeichnen() {
    var c = $("schnitt"), r = c.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    if (!r.width || !schnitt.bild) return;
    c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr);
    var z = c.getContext("2d"), b = schnitt.bild;
    z.setTransform(dpr, 0, 0, dpr, 0, 0); z.clearRect(0, 0, r.width, r.height);
    var k = Math.min((r.width - 24) / b.width, (r.height - 24) / b.height), ox = (r.width - b.width * k) / 2, oy = (r.height - b.height * k) / 2;
    schnitt.feld = { ox: ox, oy: oy, w: b.width * k, h: b.height * k };
    z.drawImage(b, ox, oy, b.width * k, b.height * k);
    var a = B.ausschnitt(st.vorb.ausschnitt, b.width, b.height, st.vorb.frei);
    var x = ox + a.x * k, y = oy + a.y * k, w = a.w * k, h = a.h * k;
    z.fillStyle = "rgba(0,0,0,.55)";
    z.fillRect(ox, oy, b.width * k, y - oy); z.fillRect(ox, y + h, b.width * k, oy + b.height * k - y - h);
    z.fillRect(ox, y, x - ox, h); z.fillRect(x + w, y, ox + b.width * k - x - w, h);
    z.strokeStyle = "#f0883a"; z.lineWidth = 2; z.strokeRect(x, y, w, h);
    z.strokeStyle = "rgba(255,255,255,.45)"; z.lineWidth = 1; z.beginPath();
    for (var i = 1; i < 3; i++) { z.moveTo(x + w * i / 3, y); z.lineTo(x + w * i / 3, y + h); z.moveTo(x, y + h * i / 3); z.lineTo(x + w, y + h * i / 3); }
    z.stroke();
    z.fillStyle = "#fff"; z.strokeStyle = "#f0883a"; z.lineWidth = 2;
    [[x, y], [x + w, y], [x + w, y + h], [x, y + h]].forEach(function (p) { z.fillRect(p[0] - 5, p[1] - 5, 10, 10); z.strokeRect(p[0] - 5, p[1] - 5, 10, 10); });
  }
  // the crop can be dragged: a corner changes the size, inside moves it, elsewhere draws a new one
  function schnittAnfassen(e) {
    var f = schnitt.feld; if (!f) return;
    var r = e.currentTarget.getBoundingClientRect(), x = (e.clientX - r.left - f.ox) / f.w, y = (e.clientY - r.top - f.oy) / f.h;
    var b = schnitt.bild, a = B.ausschnitt(st.vorb.ausschnitt, b.width, b.height, st.vorb.frei), c = { x: a.x / b.width, y: a.y / b.height, w: a.w / b.width, h: a.h / b.height };
    var tol = 14 / Math.min(f.w, f.h), ecken = [[c.x, c.y], [c.x + c.w, c.y], [c.x + c.w, c.y + c.h], [c.x, c.y + c.h]], art = null;
    for (var i = 0; i < 4; i++) if (Math.abs(x - ecken[i][0]) < tol && Math.abs(y - ecken[i][1]) < tol) art = { ecke: true, fx: ecken[(i + 2) % 4][0], fy: ecken[(i + 2) % 4][1] };
    if (!art) art = x > c.x && x < c.x + c.w && y > c.y && y < c.y + c.h && st.vorb.ausschnitt !== "ganz" ? { schieben: true, dx: x - c.x, dy: y - c.y, w: c.w, h: c.h } : { ecke: true, fx: clamp01(x), fy: clamp01(y) };
    schnitt.zug = art; schnitt.neu = false;
    e.currentTarget.setPointerCapture(e.pointerId); e.preventDefault();
  }
  function clamp01(v) { return Math.max(0, Math.min(1, v)); }
  function schnittZiehen(e) {
    var z = schnitt.zug, f = schnitt.feld; if (!z || !f) return;
    var r = e.currentTarget.getBoundingClientRect(), x = clamp01((e.clientX - r.left - f.ox) / f.w), y = clamp01((e.clientY - r.top - f.oy) / f.h);
    if (z.schieben) st.vorb.frei = { x: Math.max(0, Math.min(1 - z.w, x - z.dx)), y: Math.max(0, Math.min(1 - z.h, y - z.dy)), w: z.w, h: z.h };
    else {
      var w = Math.abs(x - z.fx), h = Math.abs(y - z.fy);
      if (w < 0.04 || h < 0.04) return;
      st.vorb.frei = { x: Math.min(x, z.fx), y: Math.min(y, z.fy), w: w, h: h };
    }
    st.vorb.ausschnitt = "frei"; schnitt.neu = true; ausschnittMarkieren(); schnittZeichnen();
  }
  function schnittLoslassen() { if (!schnitt.zug) return; schnitt.zug = null; if (schnitt.neu) vorbNeu(false); }

  // ---------- compute the lines ----------
  function optionenFuer(o) {
    return { arten: o.arten, invert: o.invert, rand: o.rand, rahmen: o.rahmen ? o.rahmenlaenge : 0, weich: o.weich, hweich: o.hweich,
      schwelle: o.schwauto ? undefined : o.schwelle, fleck: o.fleck, rund: o.rund, rund2: o.rund2, tol: o.tol, verbinden: o.verbinden, minlen: o.minlen,
      lokal: o.lokal, skal: o.skal, abstand: o.abstand, winkel: o.winkel, stufen: o.stufen, kreuz: o.kreuz, hell: o.hell, dunkel: o.dunkel, luecke: o.luecke, auto: o.auto,
      xsig: o.xsig, xeps: o.xeps, fluss_r: o.fluss_r, xmulti: o.xmulti, fmax: o.fmax, ink: o.ink, kgamma: o.kgamma, kmax: o.kmax, kspread: o.kspread, kstop: o.kstop,
      kmax_pts: o.kmax_pts, kpen: o.kpen, kmin: o.kmin, kflow: o.kflow, kedge: o.kedge, kequal: o.kequal, khi: o.khi, kunsharp: o.kunsharp, kthr: o.kthr,
      wabstand: o.wabstand, wamp: o.wamp, wperiode: o.wperiode, wweiss: o.wweiss, punktgroesse: o.punktgroesse, zelle: o.zelle, kstufen: o.kstufen, tonk: o.tonk,
      stiftpx: st.img && st.breite ? stift().breite * st.img.w / st.breite : undefined };
  }
  function neuRechnen(wait, neuBild) {
    if (!st.img) return;
    clearTimeout(st.rechnen);
    st.rechnet = true; stilKarte();
    st.rechnen = setTimeout(function () {
      if (neuBild) bereiten();
      var opt = optionenFuer(st.o);
      st.stiftpx = opt.stiftpx;
      if (st.farbe === "drei") {
        var w = st.img.w, h = st.img.h, rgba = st.bild.getContext("2d").getImageData(0, 0, w, h).data;
        var ids = F.reihenfolge(st.farben), bilder = F.trennen(rgba, w, h, ids);
        st.px = bilder.map(function (g, i) {
          var o = F.versatz(opt, opt.arten, i); o.auto = false; o.lokal = 0;
          return { farbe: ids[i], linien: P.linienPlus(g, o) };
        });
      } else st.px = [{ farbe: null, linien: P.linienPlus(st.img, opt) }];
      st.rechnet = false; st.fertigZahl++;
      platzieren(); vorschauZeichnen(); daumenWeiter();
    }, wait == null ? 120 : wait);
  }

  // ---------- lines on the bed: picture, frame and extras, one layer per pen ----------
  function hoehe() { return st.img ? st.breite * st.img.h / st.img.w : 0; }
  function elementLinien(el) {
    if (el.typ === "qr") {                                   // the strokes depend on size and pen
      var key = el.breite + "/" + stift().breite;
      if (el.key !== key) {
        el.lines = E.qr(el.qr.n, function (r, c) { return el.qr.m.charAt(r * el.qr.n + c) === "1"; }, el.breite, stift().breite).lines;
        el.key = key;
      }
    }
    return E.mm(el);
  }
  function ebenenBauen() {
    var s = stift(), bild = st.img ? st.px.map(function (e) { return { farbe: e.farbe, mm: P.platzieren(e.linien, [st.img.h, st.img.w], st.breite, st.x0, st.y0, st.dreh) }; }) : [];
    var extra = [];
    if (st.img && st.rahmen !== "keiner") extra = E.aufsBett(E.rahmen(st.rahmen, st.breite, hoehe()), st.x0, st.y0, 1, st.dreh);
    st.elemente.forEach(function (el) { extra = extra.concat(elementLinien(el)); });
    var ebenen;
    if (st.farbe === "drei" && bild.length === 3) {
      ebenen = bild.map(function (b) { var f = F.farbe(b.farbe), n = farbStift(Math.max(0, st.farben.indexOf(b.farbe))), p = stiftVon(n), t = {}; Object.keys(p).forEach(function (k) { t[k] = p[k]; }); t.farbe = f.wert; return { titel: f.name, s: n, stift: t, mm: b.mm }; });
      ebenen[2].mm = ebenen[2].mm.concat(extra);             // extras with the darkest pen, drawn last
    } else ebenen = [{ titel: s.name, s: (dockListe(), st.sn), stift: s, mm: (bild[0] ? bild[0].mm : []).concat(extra) }];
    return ebenen.filter(function (e) { return e.mm.length; });
  }
  function platzieren() {
    st.ebenen = ebenenBauen();
    st.mm = [].concat.apply([], st.ebenen.map(function (e) { return e.mm; }));
    st.aussen = P.pruefen(st.mm, R_MAX);
    felder(); werte(); zeichnen(); dichteWarnen(); tasten();
    // the Bleistiftbild fills shapes with pen-wide strokes: another pen or size needs new lines
    if (st.o.arten.indexOf("bleistift") >= 0 && st.img && st.stiftpx && Math.abs(stift().breite * st.img.w / st.breite - st.stiftpx) > 0.15 * st.stiftpx) neuRechnen(600);
  }
  var werteTimer = 0;
  function werte() {
    clearTimeout(werteTimer);
    werteTimer = setTimeout(werteJetzt, 60);
  }
  function werteJetzt() {
    var dl = $("werte"), punkte = 0, weg = 0;
    st.mm.forEach(function (l) { punkte += l.length; for (var i = 1; i < l.length; i++) weg += Math.hypot(l[i][0] - l[i - 1][0], l[i][1] - l[i - 1][1]); });
    var sum = { minuten: 0, linienzuege: 0, zeichenweg_mm: 0 };
    st.ebenen.forEach(function (e) {
      var s = P.schaetzen(st.mm.length < 12000 ? P.reihenfolge(e.mm) : e.mm, { v: e.stift.tempo });
      sum.minuten += s.minuten; sum.linienzuege += s.linienzuege; sum.zeichenweg_mm += s.zeichenweg_mm;
    });
    st.schaetzung = st.mm.length ? sum : null;
    var rows = [["Linienzüge", st.mm.length], ["Punkte", punkte], ["Zeichenweg", Math.round(weg) + " mm"],
      ["Größe", st.img ? Math.round(st.breite) + " × " + Math.round(hoehe()) + " mm" : "–"], ["Punkte außerhalb R " + R_MAX, st.aussen]];
    if (st.ebenen.length > 1) rows.splice(3, 0, ["Stifte", st.ebenen.length]);
    dl.textContent = "";
    rows.forEach(function (r, i) {
      var dt = document.createElement("dt"), dd = document.createElement("dd");
      dt.textContent = r[0]; dd.textContent = String(r[1]);
      if (i === rows.length - 1 && st.aussen) dd.className = "err";
      dl.appendChild(dt); dl.appendChild(dd);
    });
    var m = $("meldung"), da = st.img || st.elemente.length;
    var neben = nebenBlatt();
    m.className = st.aussen || neben ? "err" : "";
    m.textContent = !da ? "" : st.rechnet ? "" : !st.mm.length ? "Keine Linien gefunden: anderen Stil, Schwelle oder Kontrast versuchen." :
      st.aussen ? st.aussen + " Punkte liegen außerhalb des Kreises R " + R_MAX + " mm (rot). Bild verkleinern oder verschieben, dann geht es weiter." :
      neben ? "Achtung: Teile liegen neben dem Blatt und würden auf die Platte gezeichnet. Verschieben oder verkleinern." :
      "Alles innerhalb des Kreises R " + R_MAX + " mm.";
    $("dauer").textContent = st.schaetzung ? "Zeichenzeit " + L.minuten(sum.minuten * 60) + " (" + sum.linienzuege + " Linienzüge)" : "";
    var ok = !st.rechnet && st.mm.length && !st.aussen;
    $("speichern").disabled = !ok; $("senden").disabled = !ok; $("vs-zeichnen").disabled = !ok;
    stilKarte(); tasten();
  }
  function artName() { return st.stil === "eigen" ? st.o.arten.join("+") : stilInfo().id; }
  function dateiName() { return (st.name || (st.elemente[0] && st.elemente[0].typ) || "zeichnung") + "_" + (st.img ? artName() : "extra") + ".gcode"; }
  function gcodeBauen() {
    var lagen = st.ebenen.map(function (e) { return { titel: e.titel, s: e.s, stift: e.stift, lines: e.mm.length < 40000 ? P.reihenfolge(e.mm) : e.mm }; });
    return P.gcodeStifte(lagen, { name: (st.name || "Zeichnung") + " (" + (st.img ? artName() : "extra") + ")", docks: dockListe().map(function (e) { return e ? e.dock : -1; }) });
  }
  function bereit() { return !st.rechnet && st.mm.length > 0 && !st.aussen; }

  function speichern() {
    if (!bereit()) return;
    var g = gcodeBauen(), name = dateiName();
    if (post({ cmd: "save", name: name, gcode: g.text })) return;
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([g.text], { type: "text/plain" })); a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
    toast("G-Code gespeichert: " + name + " (" + g.linienzuege + " Linienzüge, ca. " + g.minuten.toFixed(1).replace(".", ",") + " min)");
  }

  // ---------- start window and printer ----------
  var senden = { offen: null, warten: 0 };
  function startFragen() {
    if (!bereit()) return;
    var g = gcodeBauen(), name = dateiName();
    var b = document.createElement("canvas"); b.width = 360; b.height = 290;
    zeichneBlattBild(b);
    var blatt = st.blatt ? "Blatt erkannt: " + (st.blatt.format || Math.round(st.blatt.lang) + " × " + Math.round(st.blatt.kurz) + " mm") : "Liegt ein Blatt auf dem Bett? (nicht erkannt)";
    var neben = nebenBlatt();
    if (neben) blatt = "Achtung: Teile liegen neben dem Blatt und kämen auf die Platte";
    L.startFenster({ minuten: g.minuten, striche: g.linienzuege, blatt: blatt, blattOk: !!st.blatt && !neben, stiftName: st.ebenen[0].titel,   // first layer: in three-colour mode a colour
      wechsel: st.ebenen.map(function (e) { return e.titel; }), bild: b, hand: g.text.indexOf("\nPAUSE\n") >= 0,
      docks: dockListe().map(function (e, s) { return e ? "S" + s : ""; }).filter(Boolean).join(", "), pen: "S" + st.ebenen[0].s, kamera: kam.bilder && !kam.test ? kam.bilder.K1 || kam.bilder.K2 || "" : "" },
      function () {
        if (!post({ cmd: "send", name: name, gcode: g.text, confirmed: true })) { toast("Senden geht nur im Slicer. Hier: G-Code speichern."); return; }
        senden.offen = { gcode: g.text, name: name, breite: stift().breite };
        clearTimeout(senden.warten);
        senden.warten = setTimeout(function () { if (senden.offen) { senden.offen = null; toast("Keine Rückmeldung. Den Stand im Drucker-Tab ansehen."); } }, 60000);
        toast("Wird gesendet …");
      });
  }
  function gesendet(ok, text) {
    var s = senden.offen; senden.offen = null; clearTimeout(senden.warten);
    if (!ok || !s) { if (text) toast(text); return; }
    $("toast").classList.remove("on");                       // "Wird gesendet …" is over
    L.liveAn(s.gcode, s.name, s.breite);
    if (kam.bilder) L.kamera(kam.bilder.K1 || "");
  }
  // drawing thumbnail for the start window: the sheet with the lines
  function zeichneBlattBild(c) {
    var z = c.getContext("2d"), x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    st.mm.forEach(function (l) { l.forEach(function (p) { x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]); }); });
    var k = Math.min(c.width / (x1 - x0 + 16), c.height / (y1 - y0 + 16)), ox = c.width / 2 - (x0 + x1) / 2 * k, oy = c.height / 2 + (y0 + y1) / 2 * k;
    z.fillStyle = "#fff"; z.fillRect(0, 0, c.width, c.height); z.globalCompositeOperation = "multiply";
    st.ebenen.forEach(function (e) {
      z.strokeStyle = e.stift.farbe; z.lineWidth = Math.max(0.7, e.stift.breite * k); z.lineJoin = "round"; z.lineCap = "round"; z.beginPath();
      e.mm.forEach(function (l) { z.moveTo(ox + l[0][0] * k, oy - l[0][1] * k); for (var i = 1; i < l.length; i++) z.lineTo(ox + l[i][0] * k, oy - l[i][1] * k); });
      z.stroke();
    });
    z.globalCompositeOperation = "source-over";
  }

  // ---------- paper sheet ----------
  function nebenBlatt() { return st.blatt ? A.daneben(st.blatt, st.mm, 2) : 0; }   // only against a sheet the cameras found
  // the picture was placed anew: the extras keep their place relative to it (size and turn included)
  function mitnehmen(alt) {
    var k = st.breite / alt.breite, w = (st.dreh - alt.dreh) * Math.PI / 180, c = Math.cos(w), s = Math.sin(w);
    st.elemente.forEach(function (e) {
      var x = (e.x - alt.x0) * k, y = (e.y - alt.y0) * k;
      e.x = st.x0 + x * c - y * s; e.y = st.y0 + x * s + y * c; e.breite *= k; e.dreh = (e.dreh + st.dreh - alt.dreh + 900) % 360 - 180;
    });
  }
  function lage() { return { x0: st.x0, y0: st.y0, breite: st.breite, dreh: st.dreh }; }
  function standardBlatt() {                                 // A4 in the middle, turned like the picture (assumed, without camera)
    var quer = st.img ? st.img.w > st.img.h : false;
    return { x: 0, y: 0, lang: 297, kurz: 210, grad: quer ? 0 : 90 };
  }
  function legeAufBlatt() {
    if (!st.img) return;
    var l = A.aufBlatt(st.blatt || standardBlatt(), st.img.w, st.img.h);
    st.x0 = l.x0; st.y0 = l.y0; st.dreh = l.dreh; st.breite = l.breite * l.breite / mitRahmen(st.rahmen, l.breite);
    // a sheet near the rim can stick out of the drawing circle: shrink until the whole box is inside R200
    function aussen() {
      var rand = mitRahmen(st.rahmen, st.breite) - st.breite;
      return kasten({ x: st.x0, y: st.y0, breite: st.breite + rand, hoehe: hoehe() + rand, dreh: st.dreh }).ecken.some(function (p) { return Math.hypot(p[0], p[1]) > R_MAX - 0.5; });
    }
    while (st.breite > 30 && aussen()) st.breite *= 0.98;
  }
  // the outer width of a picture of this width with its frame: the frame takes room around it
  function mitRahmen(art, breite) {
    if (!st.img || art === "keiner") return breite;
    var x = [].concat.apply([], E.rahmen(art, breite, breite * st.img.h / st.img.w)).map(function (p) { return p[0]; });
    return Math.max.apply(null, x) - Math.min.apply(null, x);
  }
  // largest width whose turned box still fits into R200 around the middle
  function ganzePlatte() {
    if (!st.img) return;
    var halbDiag = Math.hypot(1, st.img.h / st.img.w) / 2;
    st.breite = Math.floor((R_MAX - 5) / halbDiag); st.x0 = 0; st.y0 = 0;
  }
  function blattAusKamera(still) {
    var stand = $("blattstand");
    function melde(text, art) { stand.textContent = text; stand.className = "blattstand" + (art ? " " + art : ""); if (!still) toast(text); }
    if (!st.img && !st.elemente.length) { melde("Erst ein Bild laden.", "err"); return false; }
    if (!kam.canvas || kam.test || !kam.blattWartet && !still) {
      // C1: the button always fetches a fresh picture (the sheet was just laid down; the last one can be 6 s old),
      // also when there is none yet (the twin starts its camera renderer only when asked); the sheet is found when it arrives
      if (!kam.blattWartet) { kam.blattWartet = { still: still }; melde("Hole das Kamerabild von Drucker oder Twin …"); frageKameras(true); return false; }
      if (kam.canvas && !kam.test) { kam.blattWartet = null; }      // the fresh picture came, go on below
      else {
        kam.blattWartet = null;
        melde("Kein Kamerabild vom Drucker" + (kam.grund ? " (" + kam.grund + ")" : "") + ". Ohne Kamera das Bild mit der Maus oder den Feldern aufs Blatt legen.", "err"); return false;
      }
    }
    kam.blattWartet = null;
    var n = kam.canvas.width, px = kam.canvas.getContext("2d").getImageData(0, 0, n, n).data;
    var b = A.blattFinden(px, n, VOGEL_MMPX);
    if (!b) { st.blatt = null; zeichnen(); melde("Kein Blatt erkannt. Liegt ein weißes Blatt auf dem Bett und ist das Licht an?", "err"); return false; }
    var dreh = A.schraege(b) - (st.blatt ? A.schraege(st.blatt) : 0), alt = lage();
    st.blatt = b; st.blattGelegt = true;
    if (st.img) { legeAufBlatt(); mitnehmen(alt); }
    else {                                                   // only extras: their middle onto the sheet, turned with it
      var mx = 0, my = 0; st.elemente.forEach(function (e) { mx += e.x; my += e.y; }); mx /= st.elemente.length; my /= st.elemente.length;
      var c = Math.cos(dreh * Math.PI / 180), s = Math.sin(dreh * Math.PI / 180);
      st.elemente.forEach(function (e) { var x = e.x - mx, y = e.y - my; e.x = b.x + x * c - y * s; e.y = b.y + x * s + y * c; e.dreh += dreh; });
    }
    platzieren();
    function z(v) { return String(Math.round(v)).replace("-", "−"); }
    melde("Blatt erkannt: " + (b.format ? b.format + ", " : "") + z(b.lang) + " × " + z(b.kurz) + " mm, Mitte " + z(b.x) + " / " + z(b.y) + " mm, gedreht " +
      String(Math.round(b.grad * 10) / 10).replace(".", ",").replace("-", "−") + "°." + (st.img ? " Bild darauf gelegt." : "") +
      (st.aussen ? " Achtung: Teile liegen außerhalb R " + R_MAX + " mm." : ""), st.aussen ? "err" : "ok");
    return true;
  }

  // ---------- camera top view ----------
  var VOGEL_R = 220, VOGEL_MMPX = 0.5;
  var kam = { canvas: null, karten: {}, warten: false, letzte: 0, test: false, quelle: "", nummer: 0, bilder: null };
  function kameraStand(text, kurz) { $("kamerastand").textContent = text; $("kamera").textContent = kurz || text; }
  function bildDaten(src) {
    return new Promise(function (ok, fehler) {
      var im = new Image();
      im.onload = function () {
        var c = document.createElement("canvas"); c.width = im.naturalWidth; c.height = im.naturalHeight;
        var x = c.getContext("2d"); x.drawImage(im, 0, 0);
        ok({ rgba: x.getImageData(0, 0, c.width, c.height).data, w: c.width, h: c.height });
      };
      im.onerror = fehler; im.src = src;
    });
  }
  function karteFuer(cam) { // the look-up table only changes with the camera model and the picture size
    var key = JSON.stringify([cam.id, cam.size, cam.K, cam.R, cam.t, cam.linse]);
    if (!kam.karten[key]) kam.karten[key] = V.karte(cam, VOGEL_R, VOGEL_MMPX);
    return kam.karten[key];
  }
  function zeigeVogel(quellen) {
    var n = Math.round(2 * VOGEL_R / VOGEL_MMPX), px = V.vogelbild(quellen, n);
    if (!kam.canvas) { kam.canvas = document.createElement("canvas"); kam.canvas.width = n; kam.canvas.height = n; }
    kam.canvas.getContext("2d").putImageData(new ImageData(px, n, n), 0, 0);
    zeichnen();
  }
  function uhr() { var d = new Date(); return d.toLocaleTimeString("de-DE"); }
  function kameraAntwort(a) {
    kam.warten = false;
    var ids = Object.keys(a.bilder || {});
    if (ids.length) { kam.bilder = a.bilder; if (L.liveOffen()) L.kamera(a.bilder.K1 || a.bilder[ids[0]]); }
    if (!ids.length) { testbildKameras(a.fehler || "Keine Kamerabilder."); return; }
    var modelle = {};
    (a.kameras || []).forEach(function (c) { modelle[c.id] = c; });
    Promise.all(ids.map(function (id) { return bildDaten(a.bilder[id]).then(function (b) { b.id = id; return b; }); })).then(function (bilder) {
      var quellen = bilder.filter(function (b) { return modelle[b.id]; }).map(function (b) {
        var cam = V.phantomKamera(modelle[b.id], [b.w, b.h]);
        return { rgba: b.rgba, w: b.w, h: b.h, karte: karteFuer(cam) };
      });
      if (!quellen.length) { testbildKameras("Zu den Bildern fehlt das Kameramodell."); return; }
      kam.test = false; kam.grund = "";
      zeigeVogel(quellen);
      if (kam.blattWartet) blattAusKamera(kam.blattWartet.still);
      else if ($("seite").dataset.tab === "lage" && $("blattauto").checked && !st.blattGelegt && st.img) blattAusKamera(true);
      var namen = bilder.map(function (b) { return b.id; }).join(" + ");
      kameraStand("Live " + namen + (a.quelle === "phantom" ? " vom Phantom-Drucker (Simulation)" : "") + " · " + uhr() + ". Genauigkeit der Draufsicht etwa ± 0,5 mm in der Rechnung, am echten Drucker so gut wie die Kalibrierung.",
        "Kamerabild " + namen + " (Draufsicht) · " + uhr());
    }, function () { testbildKameras("Die Kamerabilder ließen sich nicht lesen."); });
  }
  // no picture from the printer: what K1 + K2 of the phantom printer would see of the empty bed (computed once)
  function testbildKameras(grund) {
    if (!kam.test) {
      kam.test = true;
      var quellen = V.PHANTOM_KAMERAS.map(function (c) {
        var cam = V.phantomKamera(c, [640, 360]);
        return { rgba: V.testKamerabild(cam, V.bettMuster), w: 640, h: 360, karte: karteFuer(cam) };
      });
      zeigeVogel(quellen);
    }
    kam.grund = grund;
    if (kam.blattWartet) blattAusKamera(kam.blattWartet.still);       // C1: still no picture: now say why
    kameraStand("Testbild (berechnet aus K1 + K2 des Phantom-Druckers): " + grund, "Testbild K1 + K2 (kein Kamerabild) · " + grund);
  }
  function frageKameras(jetzt) {
    if (!jetzt && (document.hidden || kam.warten && Date.now() - kam.letzte < 15000)) return;
    if (jetzt && kam.warten && Date.now() - kam.letzte < 15000) return;   // an answer is on its way, blattAusKamera runs with it
    kam.warten = true; kam.letzte = Date.now();
    if (!post({ cmd: "kameras" })) { kam.warten = false; testbildKameras("Seite läuft ohne Slicer."); }
  }

  // ---------- steps ----------
  function moeglich(tab) {
    if (tab === "bild") return true;
    if (tab === "linien") return !!st.img;
    if (tab === "lage") return !!st.img || st.elemente.length > 0;
    return bereit();
  }
  function schritt(tab) {
    if (SCHRITTE.indexOf(tab) < 0 || !moeglich(tab)) tab = "bild";
    var vorher = $("seite").dataset.tab;
    if (vorher === "pruefen" && tab !== "pruefen") L.vorschauAus();
    $("seite").dataset.tab = tab;
    ansicht();
    if (tab === "linien") { vorschauZeichnen(); daumenWeiter(); }
    if (tab === "lage" && vorher !== "lage" && st.img && $("blattauto").checked && !st.blattGelegt && kam.canvas && !kam.test) blattAusKamera(true);
    if (tab === "pruefen" && vorher !== "pruefen") L.vorschauAn(gcodeBauen().text);
    tasten();
  }
  function ansicht() {
    var tab = $("seite").dataset.tab;
    $("ansicht-laden").hidden = !(tab === "bild" && !st.quelle);
    $("ansicht-vorb").hidden = !(tab === "bild" && st.quelle);
    $("ansicht-stil").hidden = tab !== "linien";
    $("bett").hidden = !(tab === "lage" || tab === "pruefen");
    $("zeitleiste").hidden = tab !== "pruefen";
    document.body.classList.toggle("ohne-seite", tab === "bild" && !st.quelle && !st.elemente.length);
    document.querySelectorAll(".nurbild").forEach(function (e) { e.hidden = !st.quelle; });
    if (tab === "bild" && st.quelle) schnittZeichnen();
    if (tab === "lage" || tab === "pruefen") groesse();
  }
  function tasten() {
    var tab = $("seite").dataset.tab, i = SCHRITTE.indexOf(tab);
    document.querySelectorAll("#schritte button").forEach(function (b) {
      var j = SCHRITTE.indexOf(b.dataset.tab);
      b.setAttribute("aria-selected", String(b.dataset.tab === tab || tab === "pruefen" && b.dataset.tab === "lage"));
      b.disabled = !moeglich(b.dataset.tab);
      b.classList.toggle("erledigt", j < i && !(tab === "pruefen" && b.dataset.tab === "lage"));
    });
    $("zurueck").disabled = i === 0;
    $("weiter").hidden = tab === "pruefen";
    $("weiter").textContent = tab === "bild" ? (st.img ? "Weiter: Stil →" : "Weiter: aufs Blatt →") : tab === "linien" ? "Weiter: aufs Blatt →" : "Prüfen →";
    $("weiter").disabled = tab === "bild" ? !(st.img || st.elemente.length) : tab === "lage" ? !bereit() : false;
  }
  function weiter(richtung) {
    var tab = $("seite").dataset.tab, i = SCHRITTE.indexOf(tab) + richtung;
    while (i >= 0 && i < SCHRITTE.length && !moeglich(SCHRITTE[i])) i += richtung;
    if (i >= 0 && i < SCHRITTE.length) schritt(SCHRITTE[i]);
  }

  // ---------- extras ----------
  var eingabe = { typ: null, form: "rechteck", striche: [], strich: null };
  var ELEMENT_NAMEN = { text: "Text", form: "Form", qr: "QR-Code", unterschrift: "Unterschrift" };
  function eingabeAuf(typ) {
    eingabe.typ = typ;
    ["text", "form", "qr", "unterschrift"].forEach(function (t) { $("ei-" + t).hidden = t !== typ; });
    $("ei-titel").textContent = typ === "form" ? "Form oder Rahmen" : ELEMENT_NAMEN[typ];
    $("ei-fehler").hidden = true;
    if (typ === "unterschrift") feldLeeren();
    $("eingabe").hidden = false;
    var f = typ === "text" ? $("ei-wort") : typ === "qr" ? $("ei-adresse") : $("ei-ok");
    f.focus();
  }
  function eingabeFehler(t) { $("ei-fehler").textContent = t; $("ei-fehler").hidden = false; }
  function eingabeOk() {
    var typ = eingabe.typ, el = null;
    if (typ === "text") {
      var text = $("ei-wort").value.replace(/\s+$/, "");
      if (!text.trim()) return eingabeFehler("Bitte einen Text eingeben.");
      var c = E.textBild(text, $("ei-schrift").value), f = Math.min(1, 900 / c.width), w = Math.max(1, Math.round(c.width * f)), h = Math.max(1, Math.round(c.height * f));
      var k = document.createElement("canvas"); k.width = w; k.height = h; var kx = k.getContext("2d"); kx.imageSmoothingQuality = "high"; kx.drawImage(c, 0, 0, w, h);
      var img = P.grau(kx.getImageData(0, 0, w, h).data, w, h), einzel = $("ei-linie").value === "einzel";
      var linien = P.linienPlus(img, { arten: [einzel ? "mittellinie" : "kontur"], schwelle: 0.5, weich: 0.5, hweich: 1, tol: 0.7, rund: 1, minlen: 2, fleck: 2, skal: 1 });
      var g = E.ausPixel(linien);
      el = { typ: typ, name: "Text: " + text.split("\n")[0], lines: g.lines, hoehe: g.hoehe, breite: 120 };
    } else if (typ === "form") {
      var fo = E.form(eingabe.form);
      el = { typ: typ, name: E.FORMEN.filter(function (x) { return x.id === eingabe.form; })[0].name, lines: fo.lines, hoehe: fo.hoehe, breite: 60 };
    } else if (typ === "qr") {
      var a = $("ei-adresse").value.trim();
      if (!a) return eingabeFehler("Bitte eine Adresse oder einen Text eingeben.");
      var q = window.qrcode; q.stringToBytes = q.stringToBytesFuncs["UTF-8"];
      var code;
      try { code = q(0, "M"); code.addData(a); code.make(); } catch (e) { return eingabeFehler("Der Text ist zu lang für einen QR-Code."); }
      var n = code.getModuleCount(), m = "";
      for (var r = 0; r < n; r++) for (var s = 0; s < n; s++) m += code.isDark(r, s) ? "1" : "0";
      el = { typ: typ, name: "QR: " + a, qr: { n: n, m: m }, lines: [], hoehe: 1, breite: 40 };
    } else {
      var u = E.unterschrift(eingabe.striche);
      if (!u.lines.length) return eingabeFehler("Bitte erst im Feld schreiben.");
      el = { typ: typ, name: "Unterschrift", lines: u.lines, hoehe: u.hoehe, breite: 70 };
    }
    $("eingabe").hidden = true;
    elementDazu(el);
  }
  function elementDazu(el) {
    var h = el.breite * el.hoehe;
    if (st.img) {                                            // below the picture and its frame, turned like the picture
      var d = hoehe() / 2 + (mitRahmen(st.rahmen, st.breite) - st.breite) / 2 + h / 2 + 4, w = st.dreh * Math.PI / 180;
      el.dreh = st.dreh; el.x = st.x0 + d * Math.sin(w); el.y = st.y0 - d * Math.cos(w);
      if (Math.hypot(el.x, el.y) + Math.hypot(el.breite, h) / 2 > R_MAX) { el.x = 0.55 * R_MAX * Math.sin(w); el.y = -0.55 * R_MAX * Math.cos(w); }
    } else { var n = st.elemente.length, b = st.blatt; el.dreh = b ? A.schraege(b) : 0; el.x = b ? b.x : 0; el.y = (b ? b.y : 0) - n * 15; }
    st.elemente.push(el); st.aktiv = st.elemente.length - 1;
    elementListe(); platzieren();
    if ($("seite").dataset.tab !== "lage") schritt("lage"); else ansicht();
  }
  function elementWeg(i) {
    st.elemente.splice(i, 1); st.aktiv = -1; elementListe(); platzieren();
    if (!st.img && !st.elemente.length) schritt("bild"); else ansicht();
  }
  function elementListe() {
    var l = $("elementliste"); l.textContent = "";
    st.elemente.forEach(function (el, i) {
      var li = document.createElement("li"), n = document.createElement("button"), x = document.createElement("button");
      n.type = "button"; n.className = "name"; n.textContent = el.name; n.setAttribute("aria-current", String(i === st.aktiv));
      n.onclick = function () { st.aktiv = i; elementListe(); felder(); zeichnen(); };
      x.type = "button"; x.textContent = "✕"; x.title = "Löschen"; x.setAttribute("aria-label", el.name + " löschen"); x.onclick = function () { elementWeg(i); };
      li.appendChild(n); li.appendChild(x); l.appendChild(li);
    });
    $("lagekopf").textContent = st.aktiv >= 0 ? ELEMENT_NAMEN[st.elemente[st.aktiv].typ] : "Bild";
  }
  function feldLeeren() {
    eingabe.striche = []; eingabe.strich = null;
    var c = $("ei-feld"), x = c.getContext("2d"); x.clearRect(0, 0, c.width, c.height);
    x.strokeStyle = "#ccc"; x.lineWidth = 1; x.beginPath(); x.moveTo(40, c.height - 55); x.lineTo(c.width - 40, c.height - 55); x.stroke();
  }
  function feldPunkt(e) { var c = $("ei-feld"), r = c.getBoundingClientRect(); return [(e.clientX - r.left) * c.width / r.width, (e.clientY - r.top) * c.height / r.height]; }

  // ---------- the selected thing: the picture (-1) or an extra ----------
  function ziel() {
    var el = st.aktiv >= 0 ? st.elemente[st.aktiv] : null;
    if (el) return { x: el.x, y: el.y, breite: el.breite, dreh: el.dreh, hoehe: el.breite * el.hoehe };
    return st.img ? { x: st.x0, y: st.y0, breite: st.breite, dreh: st.dreh, hoehe: hoehe() } : null;
  }
  function setze(w) {                                       // w = {x, y, breite, dreh}, any of them
    var el = st.aktiv >= 0 ? st.elemente[st.aktiv] : null;
    Object.keys(w).forEach(function (k) {
      var v = k === "breite" ? Math.max(5, w[k]) : w[k];
      if (el) el[k] = v; else st[k === "x" ? "x0" : k === "y" ? "y0" : k] = v;
    });
    if (!el) st.blattGelegt = true;                          // placed by hand: the camera does not move it again
    platzieren();
  }

  // ---------- fields ----------
  function felder() {
    var z = ziel();
    [["x0", "x"], ["y0", "y"], ["breite", "breite"], ["dreh", "dreh"]].forEach(function (f) {
      var e = $(f[0]); if (document.activeElement !== e) e.value = z ? (Math.round(z[f[1]] * 10) / 10).toString() : "";
    });
  }
  function stiftFelder() {
    dockListe();
    var l = stiftListe(), s = stift(), w = $("stift"); w.textContent = "";
    l.forEach(function (p) { var o = document.createElement("option"); o.value = p.id; o.textContent = p.name + " (" + String(p.breite).replace(".", ",") + " mm)"; w.appendChild(o); });
    w.value = s.id;
    docksZeigen();
    [["s_name", "name"], ["s_farbe", "farbe"], ["s_breite", "breite"], ["s_tempo", "tempo"], ["s_spitze", "spitze"], ["s_druck", "druck"]].forEach(function (f) { var e = $(f[0]); if (document.activeElement !== e) e.value = s[f[1]]; });
  }
  function stiftAendern() {
    var s = stift(), neu = F.pruefen({ id: s.id, name: $("s_name").value, farbe: $("s_farbe").value, breite: $("s_breite").value, tempo: $("s_tempo").value, spitze: $("s_spitze").value, druck: $("s_druck").value });
    var i = -1; st.stifte.forEach(function (p, k) { if (p.id === s.id) i = k; });
    if (i >= 0) st.stifte[i] = neu; else st.stifte.push(neu);
    var nr = /^merk(\d+)$/.exec(s.id);                        // a pen of "Meine Stifte": name and colour go back there
    if (nr) {
      var m = merkliste();
      m[nr[1] - 1] = { name: neu.name, colour: neu.farbe };
      try { localStorage.setItem("d5xPens", JSON.stringify(m)); } catch (e) {}
    }
    stiftFelder(); platzieren(); vorschauZeichnen();
  }

  // ---------- settings are saved at every change, no save button ----------
  var letzte = "";
  function einstellungen() {
    return JSON.stringify({ o: st.o, preset: st.preset || null, stil: st.stil, dichte: st.dichte, mehr: st.mehr, farbe: st.farbe, farben: st.farben,
      stifte: st.stifte, stiftId: st.stiftId, docks: st.docks, sn: st.sn, farbStifte: st.farbStifte, zu: zu, bildzeigen: $("bildzeigen").checked, kamerazeigen: $("kamerazeigen").checked,
      rasterzeigen: $("rasterzeigen").checked, blattauto: $("blattauto").checked, rahmen: st.rahmen });
  }
  function einstellungenLaden(text) {
    if (!text) return;
    var d; try { d = JSON.parse(text); } catch (e) { return; }
    if (!d || !d.o || !d.o.arten) return;
    var alt = st.o, neu = {}; Object.keys(alt).forEach(function (k) { neu[k] = alt[k]; });
    Object.keys(d.o).forEach(function (k) { neu[k] = d.o[k]; });
    st.o = neu; st.preset = d.preset && S.PRESETS[d.preset] ? d.preset : null; if (d.zu) zu = d.zu;
    // settings of the first assistant: modus auto | xdog | wellen | eigen
    var stil = d.stil || { auto: "auto", xdog: "strich", wellen: "wellen", eigen: "eigen" }[d.modus];
    if (S.stil(stil) || stil === "eigen") st.stil = stil;
    if (isFinite(d.dichte)) st.dichte = Math.max(0, Math.min(100, +d.dichte));
    st.mehr = !!d.mehr || !!(S.stil(st.stil) && S.stil(st.stil).mehr);
    if (d.farbe === "drei" || d.farbe === "eins") st.farbe = d.farbe;
    if (Array.isArray(d.farben) && d.farben.length === 3) st.farben = d.farben.map(function (f) { return F.farbe(f).id; });
    if (Array.isArray(d.stifte)) st.stifte = d.stifte.slice(0, 23).map(F.pruefen);
    if (d.stiftId) st.stiftId = String(d.stiftId);
    st.docks = F.docks(d.docks, st.stiftId); st.sn = st.docks[d.sn] ? +d.sn : st.docks.findIndex(Boolean); st.stiftId = st.docks[st.sn].stift;
    if (Array.isArray(d.farbStifte) && d.farbStifte.length === 3) st.farbStifte = d.farbStifte.map(Number);
    if (E.RAHMEN.some(function (r) { return r.id === d.rahmen; })) st.rahmen = d.rahmen;
    ["bildzeigen", "kamerazeigen", "rasterzeigen", "blattauto"].forEach(function (id) { if (typeof d[id] === "boolean") $(id).checked = d[id]; });
    anzeigen();
    letzte = einstellungen();
    if (st.img) neuRechnen(0, true); else platzieren();
  }
  function anzeigen() {
    optionenFelder(); streifenMarkieren(); stiftFelder(); farbFelder(); $("rahmen").value = st.rahmen; zeichnen();
  }
  function einstellungenSichern() {
    if (!$("seite")) return;
    var t = einstellungen(); if (t === letzte) return;
    letzte = t;
    if (!post({ cmd: "settings", data: t })) { try { localStorage.setItem(SPEICHER, t); } catch (e) {} }
  }
  function farbFelder() {
    document.querySelectorAll("#farbart button").forEach(function (b) { b.setAttribute("aria-checked", String(b.dataset.f === st.farbe)); });
    $("farbwahl").hidden = st.farbe !== "drei";
    document.querySelectorAll("#farbwahl .kanal").forEach(function (s, i) { s.value = st.farben[i]; });
    document.querySelectorAll("#farbwahl .kanalstift").forEach(function (s, i) {
      s.textContent = "";
      dockListe().forEach(function (e, n) { if (!e) return; var o = document.createElement("option"); o.value = n; o.textContent = "S" + n; s.appendChild(o); });
      s.value = farbStift(i);
    });
  }

  function bind() {
    $("laden").onclick = function () { $("datei").click(); };
    $("datei").onchange = function () { bildAusDatei(this.files[0]); this.value = ""; };
    $("anderes").onclick = function () { st.quelle = null; st.fertig = null; st.img = null; st.bild = null; st.px = []; st.name = ""; st.blatt = null; st.blattGelegt = false; st.aktiv = st.elemente.length ? 0 : -1;
      $("dateiname").textContent = "Kein Bild geladen."; elementListe(); daumenNeu(); platzieren(); ansicht(); tasten(); };
    $("testbild").onclick = testbild;
    B.AUSSCHNITTE.forEach(function (a) {
      var b = document.createElement("button"); b.type = "button"; b.setAttribute("role", "radio"); b.dataset.a = a.id; b.textContent = a.name;
      b.onclick = function () { st.vorb.ausschnitt = a.id; if (a.id === "frei" && !st.vorb.frei) st.vorb.frei = { x: 0.1, y: 0.1, w: 0.8, h: 0.8 }; ausschnittMarkieren(); vorbNeu(false); };
      $("ausschnitt").appendChild(b);
    });
    $("drehen").onclick = function () { st.vorb.dreh = (st.vorb.dreh + 90) % 360; if (st.vorb.frei) { var f = st.vorb.frei; st.vorb.frei = { x: 1 - f.y - f.h, y: f.x, w: f.h, h: f.w }; } vorbNeu(false); };
    $("spiegeln").onclick = function () { st.vorb.spiegeln = !st.vorb.spiegeln; if (st.vorb.frei) st.vorb.frei.x = 1 - st.vorb.frei.x - st.vorb.frei.w; vorbNeu(false); };
    $("hintergrund").onchange = function () { st.vorb.hintergrund = this.checked; vorbNeu(false); };
    var vorbWarten = 0;
    [["v_heller", "heller"], ["v_kontrast", "kontrast"]].forEach(function (f) {
      $(f[0]).oninput = function () { st.vorb[f[1]] = +this.value; $("w_" + f[0]).textContent = this.value; clearTimeout(vorbWarten); vorbWarten = setTimeout(function () { vorbNeu(false); }, 180); };
    });
    $("vorbzurueck").onclick = function () { st.vorb = B.neu(); $("hintergrund").checked = false; $("v_heller").value = 0; $("v_kontrast").value = 0; $("w_v_heller").textContent = "0"; $("w_v_kontrast").textContent = "0"; vorbNeu(false); };
    var s = $("schnitt");
    s.addEventListener("pointerdown", schnittAnfassen); s.addEventListener("pointermove", schnittZiehen);
    s.addEventListener("pointerup", schnittLoslassen); s.addEventListener("pointercancel", schnittLoslassen);

    streifenBauen();
    $("stilnehmen").onclick = function () { weiter(1); };
    var dw = 0;
    $("dichte").oninput = function () { dichteSetzen(+this.value); optionenFelder(); clearTimeout(dw); dw = setTimeout(function () { daumenNeu(); }, 600); neuRechnen(150); };
    $("zweit").oninput = function () { var z = zweitDef(); if (!z) return; st.o[z[0]] = +this.value; optionenFelder(); neuRechnen(150); };
    $("kontrast").oninput = function () { st.o.tonk = +this.value; stilFelder(); clearTimeout(dw); dw = setTimeout(function () { daumenNeu(); }, 600); neuRechnen(150); };
    document.querySelectorAll("#farbart button").forEach(function (b) { b.onclick = function () { st.farbe = b.dataset.f; farbFelder(); neuRechnen(0); }; });
    document.querySelectorAll("#farbwahl .kanalstift").forEach(function (sel, i) {
      sel.onchange = function () { st.farbStifte[i] = +sel.value; platzieren(); };
    });
    document.querySelectorAll("#farbwahl .kanal").forEach(function (sel, i) {
      F.FARBEN.forEach(function (f) { var o = document.createElement("option"); o.value = f.id; o.textContent = f.name; sel.appendChild(o); });
      sel.onchange = function () { st.farben[i] = sel.value; neuRechnen(0); };
    });

    $("speichern").onclick = speichern;
    $("senden").onclick = startFragen;
    document.querySelectorAll("#schritte button").forEach(function (b) { b.onclick = function () { schritt(b.dataset.tab); }; });
    $("zurueck").onclick = function () { weiter(-1); };
    $("weiter").onclick = function () { weiter(1); };
    $("blattfinden").onclick = function () { blattAusKamera(false); };
    $("bildzeigen").onchange = zeichnen; $("kamerazeigen").onchange = zeichnen; $("rasterzeigen").onchange = zeichnen;
    [["x0", "x"], ["y0", "y"], ["breite", "breite"], ["dreh", "dreh"]].forEach(function (f) {
      $(f[0]).oninput = function () { var v = parseFloat(this.value); if (isFinite(v) && ziel()) { var w = {}; w[f[1]] = v; setze(w); } };
      $(f[0]).onblur = felder;
    });
    $("mitte").onclick = function () { var b = st.blatt; if (ziel()) setze({ x: b ? b.x : 0, y: b ? b.y : 0 }); };
    $("einpassen").onclick = function () {
      if (st.aktiv >= 0) { var el = st.elemente[st.aktiv], l = A.aufBlatt(st.blatt || standardBlatt(), 1, el.hoehe); setze({ x: l.x0, y: l.y0, breite: l.breite, dreh: l.dreh }); return; }
      var alt = lage(); st.blattGelegt = true; legeAufBlatt(); if (st.img) mitnehmen(alt); platzieren();
    };
    $("platte").onclick = function () {
      if (st.aktiv >= 0) { var el = st.elemente[st.aktiv]; setze({ x: 0, y: 0, breite: Math.floor((R_MAX - 5) / (Math.hypot(1, el.hoehe) / 2)) }); return; }
      var alt = lage(); st.blattGelegt = true; ganzePlatte(); if (st.img) mitnehmen(alt); platzieren();
    };
    E.RAHMEN.forEach(function (r) { var o = document.createElement("option"); o.value = r.id; o.textContent = r.name; $("rahmen").appendChild(o); });
    $("rahmen").onchange = function () {                      // picture and frame together keep the size the picture had
      var alt = mitRahmen(st.rahmen, st.breite), neu = mitRahmen(this.value, st.breite);
      st.rahmen = this.value;
      if (st.img) st.breite = st.breite * alt / neu;
      platzieren();
    };

    $("stiftraus").onclick = stiftRaus;
    $("stift").onchange = function () { st.stiftId = this.value; dockListe()[st.sn].stift = this.value; stiftFelder(); platzieren(); vorschauZeichnen(); };
    $("stiftneu").onclick = function () {
      var l = stiftListe();
      if (l.length >= F.MAX_EIGENE + F.STANDARD.length) { toast("Mehr Stifte passen nicht."); return; }
      var s = stift(), neu = F.pruefen({ id: F.neueId(l), name: "Mein Stift " + (l.length - 2), farbe: s.farbe, breite: s.breite, tempo: s.tempo, spitze: s.spitze, druck: s.druck });
      st.stifte.push(neu); st.stiftId = neu.id; dockListe()[st.sn].stift = neu.id; stiftFelder(); $("stiftfein").open = true; platzieren();
    };
    ["s_name", "s_farbe", "s_breite", "s_tempo", "s_spitze", "s_druck"].forEach(function (id) { $(id).onchange = stiftAendern; });

    document.querySelectorAll("button[data-neu]").forEach(function (b) { b.onclick = function () { eingabeAuf(b.dataset.neu); }; });
    E.SCHRIFTEN.forEach(function (s2) { var o = document.createElement("option"); o.value = s2.id; o.textContent = s2.name; $("ei-schrift").appendChild(o); });
    E.FORMEN.forEach(function (f) {
      var b = document.createElement("button"); b.type = "button"; b.setAttribute("role", "radio"); b.dataset.form = f.id; b.textContent = f.name;
      b.setAttribute("aria-checked", String(f.id === eingabe.form));
      b.onclick = function () { eingabe.form = f.id; document.querySelectorAll("#ei-formen button").forEach(function (x) { x.setAttribute("aria-checked", String(x === b)); }); };
      $("ei-formen").appendChild(b);
    });
    $("ei-ok").onclick = eingabeOk;
    $("ei-abbrechen").onclick = function () { $("eingabe").hidden = true; };
    $("ei-leeren").onclick = feldLeeren;
    var feld = $("ei-feld");
    feld.addEventListener("pointerdown", function (e) { eingabe.strich = [feldPunkt(e)]; eingabe.striche.push(eingabe.strich); feld.setPointerCapture(e.pointerId); e.preventDefault(); });
    feld.addEventListener("pointermove", function (e) {
      if (!eingabe.strich) return;
      var p = feldPunkt(e), a = eingabe.strich[eingabe.strich.length - 1], x = feld.getContext("2d");
      eingabe.strich.push(p); x.strokeStyle = "#111"; x.lineWidth = 2.5; x.lineCap = "round"; x.beginPath(); x.moveTo(a[0], a[1]); x.lineTo(p[0], p[1]); x.stroke();
    });
    ["pointerup", "pointercancel"].forEach(function (t) { feld.addEventListener(t, function () { eingabe.strich = null; }); });

    L.init({ post: post, neuZeichnen: zeichnen, toast: toast, holeKamera: function () { frageKameras(true); }, startFragen: startFragen,
      zurueckZumAnfang: function () { st.elemente = []; $("anderes").onclick(); schritt("bild"); } });

    // the list was changed in the tab Werkzeugköpfe while this page was open
    window.addEventListener("storage", function (e) { if (e.key === "d5xPens") { stiftFelder(); platzieren(); vorschauZeichnen(); } });

    reglerBauen(); optionenFelder(); streifenMarkieren(); stiftFelder(); farbFelder(); elementListe(); zuletztZeigen();

    ["dragenter", "dragover"].forEach(function (t) { document.addEventListener(t, function (e) { e.preventDefault(); document.body.classList.add("drop"); }); });
    ["dragleave", "drop"].forEach(function (t) { document.addEventListener(t, function (e) { e.preventDefault(); document.body.classList.remove("drop"); }); });
    document.addEventListener("drop", function (e) { if (e.dataTransfer && e.dataTransfer.files.length) bildAusDatei(e.dataTransfer.files[0]); });
    document.addEventListener("keydown", function (e) {
      // Ctrl+I: import a picture, as in the other tabs
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && (e.key === "i" || e.key === "I")) { e.preventDefault(); if (!post({ cmd: "import" })) $("datei").click(); }
      if (e.key === "Escape") { $("eingabe").hidden = true; L.startFensterAus(); }
    });

    cv.tabIndex = 0;
    cv.addEventListener("pointerdown", druck);
    cv.addEventListener("pointermove", bewegen);
    cv.addEventListener("pointerup", los);
    cv.addEventListener("pointercancel", los);
    cv.addEventListener("wheel", rad, { passive: false });
    cv.addEventListener("keydown", taste);
    window.addEventListener("resize", function () { ansicht(); vorschauZeichnen(); L.neuGross(); });
  }

  // ---------- bed view ----------
  function groesse() {
    var r = cv.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    if (!r.width) return;
    cv.width = Math.max(1, Math.round(r.width * dpr)); cv.height = Math.max(1, Math.round(r.height * dpr));
    view.dpr = dpr; view.k = Math.min(r.width, r.height) / (2 * R_BETT + 36); view.cx = r.width / 2; view.cy = r.height / 2;
    zeichnen();
  }
  function zuBild(x, y) { return [view.cx + x * view.k, view.cy - y * view.k]; }
  function zuMm(px, py) { return [(px - view.cx) / view.k, -(py - view.cy) / view.k]; }
  function farbe(n) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); }

  // corners and rotate handle of the box of a placed thing {x, y, breite, hoehe, dreh} in mm
  function kasten(z) {
    var w = z.breite / 2, h = z.hoehe / 2, c = Math.cos(z.dreh * Math.PI / 180), s = Math.sin(z.dreh * Math.PI / 180);
    function t(x, y) { return [x * c - y * s + z.x, x * s + y * c + z.y]; }
    return { ecken: [t(-w, h), t(w, h), t(w, -h), t(-w, -h)], dreh: t(0, h + 14 / view.k), oben: t(0, h) };
  }
  function lokal(z, m) { // mm on the bed -> coordinates of the thing (unturned, centre 0/0)
    var c = Math.cos(-z.dreh * Math.PI / 180), s = Math.sin(-z.dreh * Math.PI / 180), x = m[0] - z.x, y = m[1] - z.y;
    return [x * c - y * s, x * s + y * c];
  }
  function blattEcken(bl) {
    var bc = Math.cos(bl.grad * Math.PI / 180), bs = Math.sin(bl.grad * Math.PI / 180);
    return [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(function (e) { var u = e[0] * bl.lang / 2, v = e[1] * bl.kurz / 2; return zuBild(bl.x + u * bc - v * bs, bl.y + u * bs + v * bc); });
  }

  function zeichnen() {
    if ($("bett").hidden) return;
    var dpr = view.dpr, W = cv.width / dpr, H = cv.height / dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    // placeholder for the camera picture: dark bed with grid
    var c0 = zuBild(0, 0), rb = R_BETT * view.k;
    ctx.save();
    // plate look "Blaupause": shadow, rim with degree scale, petrol plate
    var rr = rb * 1.045;
    ctx.save(); ctx.shadowColor = "rgba(20,40,40,.28)"; ctx.shadowBlur = 24 * view.k / 1.5; ctx.shadowOffsetY = 8;
    ctx.beginPath(); ctx.arc(c0[0], c0[1], rr, 0, 2 * Math.PI); ctx.fillStyle = farbe("--rand"); ctx.fill(); ctx.restore();
    ctx.strokeStyle = farbe("--skala"); for (var gr = 0; gr < 360; gr += 5) {
      var an = gr * Math.PI / 180, ln = gr % 30 === 0 ? 0.026 : 0.013; ctx.lineWidth = gr % 30 === 0 ? 1.6 : 1;
      ctx.beginPath(); ctx.moveTo(c0[0] + rr * Math.cos(an), c0[1] + rr * Math.sin(an)); ctx.lineTo(c0[0] + (rr - rb * ln) * Math.cos(an), c0[1] + (rr - rb * ln) * Math.sin(an)); ctx.stroke();
    }
    ctx.beginPath(); ctx.arc(c0[0], c0[1], rb, 0, 2 * Math.PI); ctx.fillStyle = farbe("--platte"); ctx.fill(); ctx.clip();
    var mitBild = kam.canvas && $("kamerazeigen").checked;
    if (mitBild) {
      var e = zuBild(-VOGEL_R, VOGEL_R);
      ctx.imageSmoothingEnabled = true; ctx.drawImage(kam.canvas, e[0], e[1], 2 * VOGEL_R * view.k, 2 * VOGEL_R * view.k);
    }
    if (!mitBild || $("rasterzeigen").checked) for (var g = -R_BETT; g <= R_BETT; g += 10) {
      ctx.strokeStyle = mitBild ? (g % 50 === 0 ? "rgba(255,255,255,.28)" : "rgba(255,255,255,.12)") : g % 50 === 0 ? "rgba(255,255,255,.30)" : "rgba(255,255,255,.10)";
      ctx.lineWidth = g === 0 ? 1.5 : 1;
      var a = zuBild(g, -R_BETT), b = zuBild(g, R_BETT), c = zuBild(-R_BETT, g), d = zuBild(R_BETT, g);
      ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.moveTo(c[0], c[1]); ctx.lineTo(d[0], d[1]); ctx.stroke();
    }
    ctx.restore();
    // drawing limit R200
    ctx.setLineDash([6, 5]); ctx.strokeStyle = st.aussen ? farbe("--err") : farbe("--org"); ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.arc(c0[0], c0[1], R_MAX * view.k, 0, 2 * Math.PI); ctx.stroke(); ctx.setLineDash([]);
    ctx.fillStyle = st.aussen ? farbe("--err") : farbe("--org"); ctx.font = "11px Segoe UI, Arial";
    var lab = zuBild(R_MAX * Math.cos(-Math.PI / 4), R_MAX * Math.sin(-Math.PI / 4));
    ctx.fillText("Grenze R " + R_MAX + " mm", lab[0] + 6, lab[1] + 12);
    ctx.strokeStyle = farbe("--rand"); ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(c0[0], c0[1], rb, 0, 2 * Math.PI); ctx.stroke();

    // the sheet: found by the cameras, else (without a camera) an A4 in the middle as a guide
    var pruefen = $("seite").dataset.tab === "pruefen";
    var bl = st.blatt || (kam.test || !kam.canvas) && (st.img || st.elemente.length) && standardBlatt();
    if (bl) {
      var ecken = blattEcken(bl);
      ctx.beginPath(); ecken.forEach(function (p, i) { if (i) ctx.lineTo(p[0], p[1]); else ctx.moveTo(p[0], p[1]); }); ctx.closePath();
      ctx.fillStyle = st.blatt && !kam.test ? "rgba(255,255,255,.85)" : "#fff"; ctx.fill();
      if (st.blatt) { ctx.strokeStyle = farbe("--ok"); ctx.lineWidth = 2; ctx.setLineDash([8, 4]); ctx.stroke(); ctx.setLineDash([]); }
    } else if (pruefen && st.mm.length) {                    // a camera but no sheet: white paper behind the drawing
      var x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
      st.mm.forEach(function (l) { l.forEach(function (p) { x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]); }); });
      var p0 = zuBild(x0 - 8, y1 + 8), p1 = zuBild(x1 + 8, y0 - 8);
      ctx.fillStyle = "#fff"; ctx.fillRect(p0[0], p0[1], p1[0] - p0[0], p1[1] - p0[1]);
    }
    if (pruefen) { L.zeichneVorschau(ctx, zuBild, view.k, dpr, stift().breite); return; }

    // picture (faint) in its box
    if (st.img && $("bildzeigen").checked) {
      ctx.save(); ctx.globalAlpha = 0.25;
      ctx.translate(zuBild(st.x0, st.y0)[0], zuBild(st.x0, st.y0)[1]); ctx.rotate(-st.dreh * Math.PI / 180);
      ctx.drawImage(st.bild, -st.breite * view.k / 2, -hoehe() * view.k / 2, st.breite * view.k, hoehe() * view.k);
      ctx.restore();
    }
    // pen lines: in the pen colour on the sheet, light on the dark plate beside it; outside the circle red
    function blattPfad() { var e = blattEcken(bl); e.forEach(function (p, i) { if (i) ctx.lineTo(p[0], p[1]); else ctx.moveTo(p[0], p[1]); }); ctx.closePath(); }
    if (bl) {
      ctx.save(); ctx.beginPath(); ctx.rect(0, 0, W, H); blattPfad(); ctx.clip("evenodd"); linienZeichnen("#5fd3d9"); ctx.restore();
      ctx.save(); ctx.beginPath(); blattPfad(); ctx.clip(); linienZeichnen(null); ctx.restore();
    } else linienZeichnen("#5fd3d9");
    function linienZeichnen(einheit) {
    var rot = "#ff5a4f";
    ctx.lineJoin = "round"; ctx.lineCap = "round";
    st.ebenen.forEach(function (eb) {
      var rote = [];
      ctx.strokeStyle = einheit || eb.stift.farbe; ctx.lineWidth = Math.max(1, eb.stift.breite * view.k); ctx.beginPath();
      var limit = R_MAX * R_MAX;
      eb.mm.forEach(function (l) {
        var vorher = false;
        for (var i = 1; i < l.length; i++) {
          var a = l[i - 1], b = l[i];
          if (st.aussen && (a[0] * a[0] + a[1] * a[1] > limit || b[0] * b[0] + b[1] * b[1] > limit)) { rote.push([a, b]); vorher = false; continue; }
          var pa = zuBild(a[0], a[1]), pb = zuBild(b[0], b[1]);
          if (!vorher) ctx.moveTo(pa[0], pa[1]);
          ctx.lineTo(pb[0], pb[1]); vorher = true;
        }
      });
      ctx.stroke();
      if (rote.length) {
        ctx.strokeStyle = rot; ctx.beginPath();
        rote.forEach(function (s) { var pa = zuBild(s[0][0], s[0][1]), pb = zuBild(s[1][0], s[1][1]); ctx.moveTo(pa[0], pa[1]); ctx.lineTo(pb[0], pb[1]); });
        ctx.stroke();
      }
    });
    }
    // box, corner handles, rotate handle of the selected thing
    var z = ziel(); if (!z) return;
    var k = kasten(z);
    ctx.strokeStyle = farbe("--org"); ctx.lineWidth = 1; ctx.setLineDash([4, 3]);
    ctx.beginPath(); k.ecken.forEach(function (p, i) { var q = zuBild(p[0], p[1]); if (i) ctx.lineTo(q[0], q[1]); else ctx.moveTo(q[0], q[1]); }); ctx.closePath(); ctx.stroke();
    ctx.setLineDash([]);
    var o = zuBild(k.oben[0], k.oben[1]), d = zuBild(k.dreh[0], k.dreh[1]);
    ctx.beginPath(); ctx.moveTo(o[0], o[1]); ctx.lineTo(d[0], d[1]); ctx.stroke();
    ctx.fillStyle = "#fff"; ctx.strokeStyle = farbe("--org"); ctx.lineWidth = 1.5;
    k.ecken.forEach(function (p) { var q = zuBild(p[0], p[1]); ctx.fillRect(q[0] - 4, q[1] - 4, 8, 8); ctx.strokeRect(q[0] - 4, q[1] - 4, 8, 8); });
    ctx.beginPath(); ctx.arc(d[0], d[1], 5, 0, 2 * Math.PI); ctx.fill(); ctx.stroke();
  }

  // ---------- mouse ----------
  function maus(e) { var r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
  function innerhalb(z, m) { var l = lokal(z, m); return Math.abs(l[0]) <= z.breite / 2 && Math.abs(l[1]) <= Math.max(z.hoehe / 2, 4 / view.k); }
  // what is under the pointer: a handle of the selected thing, or the thing itself {art, wer}
  function treffer(p) {
    var z = ziel(), m = zuMm(p[0], p[1]);
    if (z) {
      var k = kasten(z), d = zuBild(k.dreh[0], k.dreh[1]);
      if (Math.hypot(p[0] - d[0], p[1] - d[1]) < 9) return { art: "dreh", wer: st.aktiv };
      for (var i = 0; i < 4; i++) { var q = zuBild(k.ecken[i][0], k.ecken[i][1]); if (Math.hypot(p[0] - q[0], p[1] - q[1]) < 9) return { art: "ecke", wer: st.aktiv }; }
    }
    for (var n = st.elemente.length - 1; n >= 0; n--) {
      var el = st.elemente[n];
      if (innerhalb({ x: el.x, y: el.y, breite: el.breite, hoehe: el.breite * el.hoehe, dreh: el.dreh }, m)) return { art: "ziehen", wer: n };
    }
    if (st.img && innerhalb({ x: st.x0, y: st.y0, breite: st.breite, hoehe: hoehe(), dreh: st.dreh }, m)) return { art: "ziehen", wer: -1 };
    return null;
  }
  function waehle(i) { if (st.aktiv !== i) { st.aktiv = i; elementListe(); felder(); zeichnen(); } }
  function druck(e) {
    if ($("seite").dataset.tab !== "lage") return;
    cv.focus();
    var p = maus(e), t = treffer(p);
    if (!t) return;
    waehle(t.wer);
    var z = ziel(), m = zuMm(p[0], p[1]);
    zug = { art: t.art, m: m, x: z.x, y: z.y, breite: z.breite, dreh: z.dreh, r: Math.hypot(m[0] - z.x, m[1] - z.y), w: Math.atan2(m[1] - z.y, m[0] - z.x) };
    cv.setPointerCapture(e.pointerId);
    e.preventDefault();
  }
  function bewegen(e) {
    var p = maus(e), m = zuMm(p[0], p[1]);
    $("mauslage").textContent = "X " + m[0].toFixed(1) + "  Y " + m[1].toFixed(1) + " mm";
    if ($("seite").dataset.tab !== "lage") { cv.style.cursor = "default"; return; }
    if (!zug) { var t = treffer(p); cv.style.cursor = !t ? "default" : t.art === "ziehen" ? "move" : t.art === "ecke" ? "nwse-resize" : "grab"; return; }
    if (zug.art === "ziehen") {
      var x = zug.x + m[0] - zug.m[0], y = zug.y + m[1] - zug.m[1];
      setze(e.altKey ? { x: x, y: y } : { x: Math.round(x), y: Math.round(y) });
    } else {
      var z = ziel();
      if (zug.art === "ecke") setze({ breite: Math.round(zug.breite * Math.hypot(m[0] - z.x, m[1] - z.y) / Math.max(zug.r, 1e-6)) });
      else {
        var w = zug.dreh + (Math.atan2(m[1] - z.y, m[0] - z.x) - zug.w) * 180 / Math.PI;
        w = ((w % 360) + 540) % 360 - 180; setze({ dreh: e.shiftKey ? w : Math.round(w / (e.ctrlKey ? 1 : 5)) * (e.ctrlKey ? 1 : 5) });
      }
    }
  }
  function los() { zug = null; }
  function rad(e) {
    if ($("seite").dataset.tab !== "lage") return;
    var t = treffer(maus(e)); if (!t) return;
    e.preventDefault(); waehle(t.wer);
    setze({ breite: Math.round(ziel().breite * (e.deltaY < 0 ? 1.05 : 1 / 1.05)) });
  }
  function taste(e) {
    var z = ziel(); if (!z || $("seite").dataset.tab !== "lage") return;
    if ((e.key === "Delete" || e.key === "Backspace") && st.aktiv >= 0) { e.preventDefault(); elementWeg(st.aktiv); return; }
    var s = e.shiftKey ? 10 : 1, d = { ArrowLeft: [-s, 0], ArrowRight: [s, 0], ArrowUp: [0, s], ArrowDown: [0, -s] }[e.key];
    if (!d) return;
    e.preventDefault(); setze({ x: z.x + d[0], y: z.y + d[1] });
  }

  st.o = S.optionen("auto", S.DICHTE_STANDARD, null);
  st.preset = "wellen";
  bind(); felder(); werteJetzt(); ansicht();
  schritt("bild");
  try { var gespeichert = localStorage.getItem(SPEICHER); if (gespeichert) einstellungenLaden(gespeichert); } catch (e) {}
  setInterval(einstellungenSichern, 700);
  window.addEventListener("pagehide", einstellungenSichern);
  post({ cmd: "ready" });
  frageKameras(); setInterval(frageKameras, 6000);
  var mq = /[?&]modus=(kontur|mittellinie|schraffur)/.exec(location.search);
  if (mq) { st.o.arten = [mq[1]]; st.preset = null; st.stil = "eigen"; anzeigen(); }
  if (/[?&]demo=1/.test(location.search)) testbild();
})();
