// D5XSlicer (DTC) - tab "Zeichnen": bed view, picture placement with the mouse, settings and saving. License: AGPL-3.0.
// The picture is turned into lines by png2plot.js (pixel space, once per picture/setting); placing it only moves those lines.
// The bed shows the live top view of the cameras K1 + K2 (vogel.js, 0.5 mm per pixel); without a printer a computed test picture.
(function () {
  "use strict";
  var P = window.Png2Plot, V = window.Vogel, A = window.ZeichnenAssistent, $ = function (id) { return document.getElementById(id); };
  var R_BETT = 220, R_MAX = P.R_MAX;
  var HILFE = { kontur: "Umrisse aller dunklen Flächen (dicke Striche werden doppelt gezogen).",
    mittellinie: "Eine Linie in der Mitte jedes Strichs, gut für Schrift und Strichzeichnungen.",
    schraffur: "Graustufen als Schraffur: je dunkler, desto mehr Linienlagen übereinander.",
    xdog: "Feine Linien an allen Kanten, für Strichbilder und Logos.", kritzel: "Eine wandernde Linie, dunkel = viele Striche.",
    fluss: "Schraffur, deren Striche den Formen folgen.", wellen: "Waagrechte Wellenlinien, dunkel = stärkere Wellen.",
    spirale: "Eine Spirale von der Mitte nach außen, dunkel = stärkere Wellen. Sehr wenige Stiftheber.",
    punkte: "Punkte, dunkel = dichter. Viele Stiftheber, darum langsam." };

  var st = { img: null, name: "", bild: null, o: null, quelle: null,
    x0: 0, y0: 0, breite: 200, dreh: 0, px: [], mm: [], aussen: 0, rechnen: 0 };
  var cv = $("leinwand"), ctx = cv.getContext("2d"), view = { k: 1, cx: 0, cy: 0, dpr: 1 }, zug = null;


  // ---------- Linien-Einstellungen (Regler aus einer Tabelle) ----------
  var ARTEN = { kontur: "Konturen", mittellinie: "Mittellinien", schraffur: "Schraffur", xdog: "Feine Linien (XDoG)", kritzel: "Kritzel", fluss: "Flow-Schraffur", wellen: "Wellenlinien", spirale: "Spirale", punkte: "Punkte" };
  var REGLER = {
    r_bild: [["detail", "Detailgrad", 200, 1400, 50, " px"], ["rand", "Rand ignorieren", 0, 0.25, 0.01, "%"], ["rahmenlaenge", "Rahmenlinie ab Länge", 0.3, 0.9, 0.05, "%"],
      ["weich", "Weich", 0, 4, 0.5, ""], ["schwelle", "Schwelle", 0.05, 0.98, 0.01, ""]],
    r_linien: [["fleck", "Flecken entfernen", 0, 60, 1, " px"], ["minlen", "Mindestlänge", 0, 60, 1, " px"], ["verbinden", "Lücken schließen", 0, 8, 0.5, " px"],
      ["rund", "Rundung Mittellinie", 0, 4, 1, ""], ["tol", "Glättung", 0, 3, 0.1, ""],
      ["xsig", "Feine Linien: Weichheit", 1, 3, 1, ""], ["xeps", "Feine Linien: Schwelle", -0.05, 0.3, 0.01, ""], ["fluss_r", "Flow: Formtreue", 2, 8, 1, ""]],
    r_schraffur: [["abstand", "Abstand", 2, 12, 0.5, " px"], ["winkel", "Winkel", 0, 175, 5, "°"], ["stufen", "Stufen", 1, 6, 1, ""],
      ["hell", "Hellste Stelle", 0.3, 1, 0.01, ""], ["dunkel", "Dunkelste Stufe", 0.05, 0.8, 0.01, ""], ["luecke", "Lücke überbrücken", 0, 8, 1, " px"]]
  };
  REGLER.r_wellen = [["wabstand", "Zeilenabstand", 3, 16, 0.5, " px"], ["wamp", "Wellenhöhe (Anteil vom Abstand)", 0.1, 0.5, 0.01, ""],
    ["wperiode", "Wellenlänge", 2, 16, 0.5, " px"], ["wweiss", "Papierweiß ab (Stift hebt)", 0, 0.3, 0.01, ""]];
  REGLER.r_kritzel = [["kpen", "Stiftbreite", 1, 4, 1, " px"], ["ink", "Tinte pro Strich (klein = dichter)", 0.1, 1, 0.05, ""], ["kgamma", "Tonwerte (klein = dunkler)", 0.8, 3, 0.1, ""],
    ["kmax", "Schrittlänge", 2, 8, 0.5, " px"], ["kspread", "Wackeligkeit", 15, 90, 5, "°"], ["kflow", "Strich folgt Formen", 0, 1, 0.05, ""], ["kedge", "Kanten betonen", 0, 0.6, 0.05, ""],
    ["kequal", "Kontrast ausgleichen", 0, 1, 0.05, ""], ["khi", "Papierweiß ab Anteil", 0.8, 1, 0.01, ""], ["kstop", "Fertig bei Restton", 0.01, 0.1, 0.005, ""], ["kmax_pts", "Höchstzahl Schritte", 50000, 3000000, 50000, ""]];
  var PRESETS = {
    radierung: { name: "Radierung (Standard)", hilfe: "Mittellinien der Federstriche plus Schraffur in den Tonflächen, Rahmen und Papierrand werden ignoriert.",
      o: { arten: ["mittellinie", "schraffur"], detail: 400, skal: 2, lokal: 0.04, schwauto: false, schwelle: 0.9, weich: 1, rand: 0.12, rahmen: 0.4, rahmenlaenge: 0.4, fleck: 2, minlen: 4,
        verbinden: 2, rund: 1, rund2: 1, tol: 1, abstand: 3, winkel: 45, stufen: 3, kreuz: true, hell: 0.75, dunkel: 0.3, luecke: 2, hweich: 1, invert: false } },
    strich: { name: "Strichzeichnung / Schrift", hilfe: "Eine Linie in der Mitte jedes Strichs, ohne Schraffur.",
      o: { arten: ["mittellinie"], detail: 400, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1, rand: 0, rahmen: 0, rahmenlaenge: 0.5, fleck: 0, minlen: 0,
        verbinden: 0, rund: 0, rund2: 0, tol: 0.8, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false } },
    umriss: { name: "Umrisse", hilfe: "Umrisse aller dunklen Flächen.",
      o: { arten: ["kontur"], detail: 400, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1, rand: 0, rahmen: 0, rahmenlaenge: 0.5, fleck: 0, minlen: 0,
        verbinden: 0, rund: 0, rund2: 0, tol: 0.8, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false } },
    kritzel: { name: "Kritzel-Zeichnung (eine durchgehende Linie)", hilfe: "Ein Stift wandert wild über das Blatt: dunkle Stellen bekommen viele Striche, helle wenige. Wie eine Federzeichnung aus Kritzeln. Dauert lange.",
      o: { arten: ["kritzel"], auto: false, detail: 900, skal: 1, lokal: 0, schwauto: false, schwelle: 0.5, weich: 1, rand: 0.03, rahmen: 0, rahmenlaenge: 0.4, fleck: 0, minlen: 3,
        verbinden: 0, rund: 0, rund2: 0, tol: 0.4, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false, xsig: 1, xeps: 0.04, fluss_r: 3,
        ink: 0.35, kpen: 2, kgamma: 1.8, kmin: 1.5, kmax: 4, kspread: 40, kflow: 0.7, kedge: 0.25, kthr: 0.18, kstop: 0.03, kmax_pts: 1000000, kequal: 0, khi: 0.99, kunsharp: 0.8 } },
    spirale: { name: "Spirale", hilfe: "Eine Spirale von der Mitte nach außen; in dunklen Stellen wellt sie stärker, auf weißem Papier hebt der Stift. Sehr wenige Stiftheber.",
      o: { arten: ["spirale"], auto: true, detail: 500, skal: 1, lokal: 0, schwauto: false, schwelle: 0.5, weich: 1, rand: 0.02, rahmen: 0, rahmenlaenge: 0.5, fleck: 0, minlen: 2,
        verbinden: 0, rund: 0, rund2: 0, tol: 0.3, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false,
        wabstand: 5, wamp: 0.45, wperiode: 5, wweiss: 0.06 } },
    punkte: { name: "Punkte", hilfe: "Punkte, in dunklen Stellen dichter. Jeder Punkt ist ein kleiner Kreis, viele Stiftheber: langsam.",
      o: { arten: ["punkte"], auto: true, detail: 500, skal: 1, lokal: 0, schwauto: false, schwelle: 0.5, weich: 1, rand: 0.02, rahmen: 0, rahmenlaenge: 0.5, fleck: 0, minlen: 0,
        verbinden: 0, rund: 0, rund2: 0, tol: 0.1, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false,
        wabstand: 6, wamp: 0.45, wperiode: 6, wweiss: 0.08 } },
    wellen: { name: "Wellenlinien", hilfe: "Waagrechte Zeilen, die in dunklen Stellen stärker und enger wellen; auf weißem Papier hebt der Stift. Wenige Stiftheber, schnell.",
      o: { arten: ["wellen"], auto: true, detail: 500, skal: 1, lokal: 0, schwauto: false, schwelle: 0.5, weich: 1, rand: 0.02, rahmen: 0, rahmenlaenge: 0.5, fleck: 0, minlen: 2,
        verbinden: 0, rund: 0, rund2: 0, tol: 0.3, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false,
        wabstand: 6, wamp: 0.45, wperiode: 6, wweiss: 0.06 } },
    strichbild: { name: "Strichbild: feine Linien (XDoG)", hilfe: "Für Zeichnungen, Schrift und Logos: feine Linien an allen Kanten (XDoG), ohne Schraffur. Wählt der Assistent bei wenig Mitteltönen.",
      o: { arten: ["xdog"], hoch: true, auto: true, detail: 900, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1, rand: 0.02, rahmen: 0, rahmenlaenge: 0.5, fleck: 2, minlen: 4,
        verbinden: 0, rund: 1, rund2: 1, tol: 0.8, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false, xsig: 1, xeps: 0.05, fluss_r: 3 } },
    stich1: { name: "Stich leicht (Konturen + Formlinien)", hilfe: "Saubere Linienzeichnung: Konturen in drei Feinheiten plus Linien, die den Formen folgen.",
      o: { arten: ["xdog", "fluss"], xmulti: true, hoch: true, fmax: 45, auto: true, detail: 1100, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1, rand: 0.03, rahmen: 0, rahmenlaenge: 0.5, fleck: 2, minlen: 4,
        verbinden: 0, rund: 1, rund2: 1, tol: 0.8, abstand: 2.2, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false, xsig: 1, xeps: 0.05, fluss_r: 3 } },
    stich2: { name: "Stich mittel", hilfe: "Wie leicht, mit mehr Formlinien und Schatten.",
      o: { arten: ["xdog", "fluss"], xmulti: true, hoch: true, fmax: 45, auto: true, detail: 1100, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1, rand: 0.03, rahmen: 0, rahmenlaenge: 0.5, fleck: 2, minlen: 4,
        verbinden: 0, rund: 1, rund2: 1, tol: 0.8, abstand: 1.7, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false, xsig: 1, xeps: 0.05, fluss_r: 3 } },
    stich3: { name: "Stich dicht", hilfe: "Viel Detail, dunkle Flächen gefüllt.",
      o: { arten: ["xdog", "fluss"], xmulti: true, hoch: true, fmax: 45, auto: true, detail: 1100, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1, rand: 0.03, rahmen: 0, rahmenlaenge: 0.5, fleck: 2, minlen: 4,
        verbinden: 0, rund: 1, rund2: 1, tol: 0.8, abstand: 1.3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false, xsig: 1, xeps: 0.05, fluss_r: 3 } },
    neuronal: { name: "Neuronal: Linien aus Informative Drawings", hilfe: "Für Bilder, die der Linienzeichner (Informative Drawings) schon in Linien umgewandelt hat: zeichnet die Mittellinien der Striche mit allen feinen Details nach.",
      o: { arten: ["mittellinie"], hoch: true, detail: 1100, skal: 1, lokal: 0, schwauto: false, schwelle: 0.86, weich: 0, rand: 0.02, rahmen: 0, rahmenlaenge: 0.5, fleck: 2, minlen: 3,
        verbinden: 1, rund: 1, rund2: 0, tol: 0.6, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false, xsig: 1, xeps: 0.05, fluss_r: 3 } },
    kupfer: { name: "Kupferstich / Radierung (Flow)", hilfe: "Feine Konturen plus Schraffur, deren Striche den Formen folgen: dunkel = dichter. Für Radierungen und Fotos.",
      o: { arten: ["xdog", "fluss"], auto: true, detail: 640, skal: 1, lokal: 0.04, schwauto: true, schwelle: 0.5, weich: 1, rand: 0, rahmen: 0, rahmenlaenge: 0.5, fleck: 3, minlen: 5,
        verbinden: 1, rund: 1, rund2: 1, tol: 0.8, abstand: 2.6, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false, xsig: 1, xeps: 0.04, fluss_r: 3 } },
    tonwerte: { name: "Foto: Tonwert-Kreuzschraffur", hilfe: "Feine Konturen plus Kreuzschraffur in 4 Stufen je nach Helligkeit. Sieht aus wie das Foto, braucht aber viele Striche.",
      o: { arten: ["xdog", "schraffur"], auto: true, detail: 640, skal: 1, lokal: 0.04, schwauto: true, schwelle: 0.5, weich: 1, rand: 0, rahmen: 0, rahmenlaenge: 0.5, fleck: 3, minlen: 5,
        verbinden: 1, rund: 1, rund2: 1, tol: 0.8, abstand: 4, winkel: 45, stufen: 4, kreuz: true, hell: 0.22, dunkel: 0.78, luecke: 1, hweich: 2, invert: false, xsig: 1, xeps: 0.04, fluss_r: 3 } },
    foto: { name: "Foto als Schraffur", hilfe: "Graustufen als Schraffur: je dunkler, desto mehr Linienlagen, dazu Konturen.",
      o: { arten: ["kontur", "schraffur"], detail: 400, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1.5, rand: 0, rahmen: 0, rahmenlaenge: 0.5, fleck: 4, minlen: 6,
        verbinden: 0, rund: 0, rund2: 1, tol: 1, abstand: 3, winkel: 45, stufen: 4, kreuz: true, hell: 0.9, dunkel: 0.2, luecke: 2, hweich: 1.5, invert: false } }
  };
  Object.keys(PRESETS).forEach(function (k) { var o = PRESETS[k].o; if (o.xsig == null) o.xsig = 1; if (o.xeps == null) o.xeps = 0.04; if (o.fluss_r == null) o.fluss_r = 3; if (o.ink == null) { o.ink = 0.06; o.kgamma = 1.4; o.kmax = 3; o.kspread = 50; o.kstop = 0.03; o.kmax_pts = 300000; } if (o.kpen == null) { o.kpen = 2; o.kmin = 1.5; o.kflow = 0.7; o.kedge = 0.25; } if (o.kequal == null) { o.kequal = 0.3; o.khi = 0.97; o.kunsharp = 0.9; o.kthr = 0.15; } if (o.wabstand == null) { o.wabstand = 6; o.wamp = 0.45; o.wperiode = 6; o.wweiss = 0.06; } });
  function stellOptionen(key) { var p = PRESETS[key]; st.preset = key; st.o = JSON.parse(JSON.stringify(p.o)); }
  function anzeige(r, v) { return r[5] === "%" ? Math.round(v * 100) + " %" : (Math.round(v * 100) / 100) + r[5]; }
  function reglerBauen() {
    Object.keys(REGLER).forEach(function (box) {
      var el = $(box); el.innerHTML = "";
      REGLER[box].forEach(function (r) {
        var d = document.createElement("div"); d.className = "feld";
        d.innerHTML = '<label for="o_' + r[0] + '">' + r[1] + '</label><input type="range" id="o_' + r[0] + '" min="' + r[2] + '" max="' + r[3] + '" step="' + r[4] + '"><span id="w_' + r[0] + '"></span>';
        el.appendChild(d);
        d.querySelector("input").oninput = function () {
          st.modus = "eigen"; st.o[r[0]] = +this.value; if (r[0] === "schwelle") st.o.schwauto = false;
          if (r[0] === "rahmenlaenge") st.o.rahmen = st.o.rahmen ? +this.value : 0;
          optionenFelder(); st.preset = null; $("preset").value = ""; neuRechnen(r[0] === "detail" ? 250 : null, r[0] === "detail");
        };
      });
    });
    var pr = $("preset"); pr.innerHTML = '<option value="">Eigene Einstellung</option>' + Object.keys(PRESETS).map(function (k) { return '<option value="' + k + '">' + PRESETS[k].name + '</option>'; }).join("");
    pr.onchange = function () { if (!this.value) return; st.modus = "eigen"; stellOptionen(this.value); optionenFelder(); neuRechnen(0, true); };
    document.querySelectorAll("button[data-art]").forEach(function (b) {
      b.onclick = function () {
        st.modus = "eigen";
        var a = st.o.arten, i = a.indexOf(b.dataset.art);
        if (i >= 0) { if (a.length > 1) a.splice(i, 1); } else a.push(b.dataset.art);
        optionenFelder(); neuRechnen(0);
      };
    });
    [["o_invert", "invert"], ["o_kreuz", "kreuz"], ["o_lokal", "lokal", function (c) { return c ? 0.04 : 0; }], ["o_rahmen", "rahmen", function (c) { return c ? st.o.rahmenlaenge || 0.4 : 0; }],
      ["o_schwauto", "schwauto"], ["o_glatt2", "skal", function (c) { return c ? 2 : 1; }]].forEach(function (c) {
      $(c[0]).onchange = function () { st.modus = "eigen"; st.o[c[1]] = c[2] ? c[2](this.checked) : this.checked; optionenFelder(); st.preset = null; $("preset").value = ""; neuRechnen(0); };
    });
  }
  function optionenFelder() {
    var o = st.o;
    Object.keys(REGLER).forEach(function (box) {
      REGLER[box].forEach(function (r) {
        var e = $("o_" + r[0]); if (document.activeElement !== e) e.value = o[r[0]];
        $("w_" + r[0]).textContent = r[0] === "schwelle" && o.schwauto ? "auto" : anzeige(r, o[r[0]]);
      });
    });
    $("o_invert").checked = !!o.invert; $("o_kreuz").checked = !!o.kreuz; $("o_lokal").checked = !!o.lokal; $("o_rahmen").checked = !!o.rahmen;
    $("o_schwauto").checked = !!o.schwauto; $("o_glatt2").checked = o.skal > 1;
    document.querySelectorAll("button[data-art]").forEach(function (b) { b.setAttribute("aria-pressed", String(o.arten.indexOf(b.dataset.art) >= 0)); });
    kartenAnordnen(); verfahrenAnzeigen();
    $("modushilfe").textContent = o.arten.map(function (a) { return HILFE[a]; }).join(" ");
    if (st.preset) { $("preset").value = st.preset; $("presethilfe").textContent = PRESETS[st.preset].hilfe; } else $("presethilfe").textContent = "";
  }
  stellOptionen("radierung");

  // ---------- assistant step 2: method chosen by the picture (Tom 2026-12-21, method A) ----------
  // modus "auto": line art -> preset strichbild (XDoG), photo -> preset wellen; "xdog"/"wellen" fixed; "eigen" = fine settings.
  var VERFAHREN_PRESET = { auto: null, xdog: "strichbild", wellen: "wellen", eigen: null };
  st.modus = "auto"; st.auto = null;
  function verfahrenWaehlen(modus, still) {
    st.modus = modus;
    var key = modus === "auto" ? (st.auto ? VERFAHREN_PRESET[st.auto.verfahren] : null) : VERFAHREN_PRESET[modus];
    if (key) stellOptionen(key);
    if (modus === "eigen") $("fein").open = true;
    optionenFelder();
    if (!still) neuRechnen(0, true);
  }
  function autoBewerten() { // on a small copy (300 px), as the phone app does
    var im = st.quelle; if (!im) return;
    var s = Math.max(im.naturalWidth, im.naturalHeight) / 300, w = Math.max(1, Math.round(im.naturalWidth / Math.max(s, 1))), h = Math.max(1, Math.round(im.naturalHeight / Math.max(s, 1)));
    var c = document.createElement("canvas"); c.width = w; c.height = h;
    var x = c.getContext("2d"); x.drawImage(im, 0, 0, w, h);
    st.auto = A.autoVerfahren(P.grau(x.getImageData(0, 0, w, h).data, w, h));
  }
  function verfahrenAnzeigen() {
    document.querySelectorAll("#verfahren button").forEach(function (b) { b.setAttribute("aria-checked", String(b.dataset.v === st.modus)); });
    var t = $("autohilfe");
    if (!st.auto) { t.textContent = "Nach dem Laden wählt der Assistent das Verfahren selbst."; return; }
    var prozent = Math.round(st.auto.anteil * 100) + " %", name = st.auto.verfahren === "xdog" ? "Strichbild: feine Linien (XDoG)" : "Foto: Wellenlinien";
    t.textContent = (st.modus === "auto" ? "Gewählt: " : "Empfohlen: ") + name + ". Mitteltöne im Bild " + prozent +
      (st.auto.verfahren === "xdog" ? " (unter " : " (ab ") + Math.round(A.MITTE_GRENZE * 100) + " % gilt es als " + (st.auto.verfahren === "xdog" ? "Strichbild)." : "Foto).");
  }

  // ---------- assistant steps 1-2-3 with Back / Next ----------
  var SCHRITTE = ["bild", "linien", "lage"];
  function schritt(tab) {
    if (SCHRITTE.indexOf(tab) < 0) tab = "bild";
    var vorher = $("seite").dataset.tab;
    $("seite").dataset.tab = tab;
    document.querySelectorAll("#reiter button").forEach(function (o) { o.setAttribute("aria-selected", String(o.dataset.tab === tab)); });
    var i = SCHRITTE.indexOf(tab);
    $("zurueck").disabled = i === 0;
    $("weiter").hidden = i === SCHRITTE.length - 1;
    $("weiter").disabled = !st.img;
    $("weiter").textContent = i === 0 ? "Weiter: Verfahren →" : "Weiter: aufs Blatt →";
    if (tab === "lage" && vorher !== "lage" && st.img && $("blattauto").checked && !st.blattGelegt && kam.canvas && !kam.test) blattAusKamera(true);
  }

  // ---------- assistant step 3: find the paper sheet in the camera top view and lay the picture on it ----------
  function blattAusKamera(still) {
    var stand = $("blattstand");
    function melde(text, art) { stand.textContent = text; stand.className = "klein" + (art ? " " + art : ""); if (!still) toast(text); }
    if (!st.img) { melde("Erst ein Bild laden.", "err"); return false; }
    if (!kam.canvas || kam.test || !kam.blattWartet && !still) {
      // C1: the button always fetches a fresh picture (the sheet was just laid down; the last one can be 6 s old),
      // also when there is none yet (the twin starts its camera renderer only when asked); the sheet is found when it arrives
      if (!kam.blattWartet) { kam.blattWartet = { still: still }; melde("Hole das Kamerabild von Drucker oder Twin …"); frageKameras(true); return false; }
      if (kam.canvas && !kam.test) { kam.blattWartet = null; }      // the fresh picture came, go on below
      else {
        kam.blattWartet = null;
        melde("Kein Kamerabild vom Drucker" + (kam.grund ? " (" + kam.grund + ")" : "") + ". Ohne Kamera das Bild mit der Maus oder den Feldern unten aufs Blatt legen.", "err"); return false;
      }
    }
    kam.blattWartet = null;
    var n = kam.canvas.width, px = kam.canvas.getContext("2d").getImageData(0, 0, n, n).data;
    var b = A.blattFinden(px, n, VOGEL_MMPX);
    if (!b) { st.blatt = null; zeichnen(); melde("Kein Blatt erkannt. Liegt ein weißes Blatt auf dem Bett und ist das Licht an?", "err"); return false; }
    var l = A.aufBlatt(b, st.img.w, st.img.h, 10);
    st.blatt = b; st.x0 = l.x0; st.y0 = l.y0; st.breite = l.breite; st.dreh = l.dreh; st.blattGelegt = true;
    platzieren();
    function z(v) { return String(Math.round(v)).replace("-", "−"); }
    melde("Blatt erkannt: " + z(b.lang) + " × " + z(b.kurz) + " mm" + (b.a4 ? " (DIN A4)" : "") + ", Mitte " + z(b.x) + " / " + z(b.y) + " mm, gedreht " +
      String(Math.round(b.grad * 10) / 10).replace(".", ",").replace("-", "−") + "°. Bild " + l.breite + " mm breit mit 10 mm Rand daraufgelegt." +
      (st.aussen ? " Achtung: Teile liegen außerhalb R " + R_MAX + " mm." : ""), st.aussen ? "err" : "ok");
    return true;
  }

  // ---------- Linien tab: cards fold, and only what the chosen line types need is shown ----------
  var zu = { r_bild: true, r_linien: true };           // folded cards (by the id of their slider box), remembered
  var NUR = { r_kritzel: ["kritzel"], r_schraffur: ["schraffur", "fluss"], r_wellen: ["wellen", "spirale", "punkte"] };       // card only for these line types
  var SLIDER_ART = { xsig: ["xdog"], xeps: ["xdog"], fluss_r: ["fluss"], abstand: ["schraffur", "fluss"], winkel: ["schraffur", "fluss"] };
  function kartenAnordnen() {
    var tab = document.querySelector('.tab[data-tab="linien"]'); if (!tab) return;
    var a = st.o.arten;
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

  // ---------- settings are saved at every change, no save button ----------
  var SPEICHER = "d5xZeichnen", letzte = "";
  function einstellungen() {
    return JSON.stringify({ o: st.o, preset: st.preset || null, zu: zu, bildzeigen: $("bildzeigen").checked, kamerazeigen: $("kamerazeigen").checked,
      rasterzeigen: $("rasterzeigen").checked, tab: $("seite").dataset.tab, modus: st.modus, blattauto: $("blattauto").checked });
  }
  function einstellungenLaden(text) {
    if (!text) return;
    var d; try { d = JSON.parse(text); } catch (e) { return; }
    if (!d || !d.o || !d.o.arten) return;
    var alt = st.o, neu = {}; Object.keys(alt).forEach(function (k) { neu[k] = alt[k]; });
    Object.keys(d.o).forEach(function (k) { neu[k] = d.o[k]; });
    st.o = neu; st.preset = d.preset && PRESETS[d.preset] ? d.preset : null; if (d.zu) zu = d.zu;
    if (VERFAHREN_PRESET[d.modus] !== undefined) st.modus = d.modus;
    if (typeof d.blattauto === "boolean") $("blattauto").checked = d.blattauto;
    ["bildzeigen", "kamerazeigen", "rasterzeigen"].forEach(function (id) { if (typeof d[id] === "boolean") $(id).checked = d[id]; });
    if (d.tab) { var b = document.querySelector('#reiter button[data-tab="' + d.tab + '"]'); if (b) b.onclick(); }
    letzte = einstellungen(); optionenFelder(); zeichnen();
    if (st.img) neuRechnen(0, true);
  }
  function einstellungenSichern() {
    if (!$("seite")) return;
    var t = einstellungen(); if (t === letzte) return;
    letzte = t;
    if (!post({ cmd: "settings", data: t })) { try { localStorage.setItem(SPEICHER, t); } catch (e) {} }
  }
  function artName() { return st.o.arten.join("+"); }

  // ---------- slicer bridge ----------
  function post(msg) {
    msg.d5x = "zeichnen";
    if (window.wx && typeof window.wx.postMessage === "function") { window.wx.postMessage(JSON.stringify(msg)); return true; }
    if (window.chrome && window.chrome.webview) { window.chrome.webview.postMessage(JSON.stringify(msg)); return true; }
    return false;
  }
  window.D5XDraw = {
    settings: function (text) { einstellungenLaden(text); },
    theme: function (dark) { document.documentElement.dataset.theme = dark ? "dark" : "light"; zeichnen(); },
    toast: function (text) { toast(text); },
    kameras: function (a) { kameraAntwort(a || {}); },
    pause: function () { kam.warten = false; },
    bild: function (name, src) { bildAusQuelle(src, name); }
  };
  var q = /[?&]theme=(dark|light)/.exec(location.search);
  document.documentElement.dataset.theme = q ? q[1] : "light";

  var toastTimer = 0;
  function toast(text) {
    var t = $("toast"); t.textContent = text; t.classList.add("on");
    clearTimeout(toastTimer); toastTimer = setTimeout(function () { t.classList.remove("on"); }, 3200);
  }

  // ---------- picture ----------
  function bereiten() {
    var im = st.quelle; if (!im) return;
    var s = Math.max(im.naturalWidth, im.naturalHeight) / st.o.detail, w = im.naturalWidth, h = im.naturalHeight;
    if (s > 1 || (s !== 1 && (st.o.arten.indexOf("kritzel") >= 0 || st.o.hoch))) { w = Math.max(1, Math.round(w / s)); h = Math.max(1, Math.round(h / s)); }
    var c = document.createElement("canvas"); c.width = w; c.height = h;
    var x = c.getContext("2d"); x.imageSmoothingQuality = "high"; x.drawImage(im, 0, 0, w, h);
    st.img = P.grau(x.getImageData(0, 0, w, h).data, w, h);
    st.bild = c;
    $("dateiname").textContent = st.name + " · " + im.naturalWidth + " × " + im.naturalHeight + " px" + (s !== 1 && w !== im.naturalWidth ? " (gerechnet mit " + w + " × " + h + ")" : "");
  }
  function bildAusQuelle(src, name) {
    var im = new Image();
    im.onload = function () {
      st.quelle = im; st.name = name; autoBewerten(); st.blatt = null; st.blattGelegt = false;
      if (st.modus === "auto" || !st.modus) verfahrenWaehlen("auto", true); else verfahrenAnzeigen();
      bereiten();
      $("hinweis").hidden = true;
      groesstmoeglich(); st.x0 = 0; st.y0 = 0; st.dreh = 0;
      neuRechnen(0);
      if ($("seite").dataset.tab === "bild") schritt("linien"); else schritt($("seite").dataset.tab);
    };
    im.onerror = function () { toast("Das Bild konnte nicht gelesen werden."); };
    im.src = src;
  }
  function bildAusDatei(f) {
    if (!f) return;
    if (!/^image\//.test(f.type)) { toast("Bitte ein Bild wählen (PNG, JPG, BMP, GIF, WebP)."); return; }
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
    bildAusQuelle(c.toDataURL("image/png"), "testbild");
  }

  function neuRechnen(wait, neuBild) {
    if (!st.img) return;
    clearTimeout(st.rechnen);
    st.rechnen = setTimeout(function () {
      if (neuBild) { var alt = st.img; bereiten(); if (alt.w / alt.h !== st.img.w / st.img.h) { /* Seitenverhaeltnis rundungsbedingt gleich genug */ } }
      var o = st.o, opt = { arten: o.arten, invert: o.invert, rand: o.rand, rahmen: o.rahmen ? o.rahmenlaenge : 0, weich: o.weich, hweich: o.hweich,
        schwelle: o.schwauto ? undefined : o.schwelle, fleck: o.fleck, rund: o.rund, rund2: o.rund2, tol: o.tol, verbinden: o.verbinden, minlen: o.minlen,
        lokal: o.lokal, skal: o.skal, abstand: o.abstand, winkel: o.winkel, stufen: o.stufen, kreuz: o.kreuz, hell: o.hell, dunkel: o.dunkel, luecke: o.luecke, auto: o.auto, xsig: o.xsig, xeps: o.xeps, fluss_r: o.fluss_r, ink: o.ink, kgamma: o.kgamma, kmax: o.kmax, kspread: o.kspread, kstop: o.kstop, kmax_pts: o.kmax_pts, kpen: o.kpen, kmin: o.kmin, kflow: o.kflow, kedge: o.kedge, kequal: o.kequal, khi: o.khi, kunsharp: o.kunsharp, kthr: o.kthr };
      st.px = P.linienPlus(st.img, opt);
      platzieren();
    }, wait == null ? 120 : wait);
  }
  function platzieren() {
    st.mm = st.img ? P.platzieren(st.px, [st.img.h, st.img.w], st.breite, st.x0, st.y0, st.dreh) : [];
    st.aussen = P.pruefen(st.mm, R_MAX);
    felder(); werte(); zeichnen();
  }
  function hoehe() { return st.img ? st.breite * st.img.h / st.img.w : 0; }
  // largest width whose turned box still fits into R200 around the current centre ... kept simple: around 0/0 with 5 mm margin
  function groesstmoeglich() {
    if (!st.img) return;
    var halbDiag = Math.hypot(1, st.img.h / st.img.w) / 2;
    st.breite = Math.floor((R_MAX - 5) / halbDiag);
  }

  // ---------- camera top view ----------
  var VOGEL_R = 220, VOGEL_MMPX = 0.5;
  var kam = { canvas: null, karten: {}, warten: false, letzte: 0, test: false, quelle: "", nummer: 0 };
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

  // ---------- result ----------
  function werte() {
    var dl = $("werte"), punkte = 0, weg = 0;
    st.mm.forEach(function (l) { punkte += l.length; for (var i = 1; i < l.length; i++) weg += Math.hypot(l[i][0] - l[i - 1][0], l[i][1] - l[i - 1][1]); });
    var min = (weg / 60 + st.mm.length * 0.18) / 60;
    var rows = [["Linienzüge", st.mm.length], ["Punkte", punkte], ["Zeichenweg", Math.round(weg) + " mm"], ["Zeit (ohne Leerwege)", "ca. " + min.toFixed(1).replace(".", ",") + " min"],
      ["Größe", st.img ? Math.round(st.breite) + " × " + Math.round(hoehe()) + " mm" : "–"], ["Punkte außerhalb R " + R_MAX, st.aussen]];
    dl.textContent = "";
    rows.forEach(function (r, i) {
      var dt = document.createElement("dt"), dd = document.createElement("dd");
      dt.textContent = r[0]; dd.textContent = String(r[1]);
      if (i === rows.length - 1 && st.aussen) dd.className = "err";
      dl.appendChild(dt); dl.appendChild(dd);
    });
    var m = $("meldung"), ok = st.img && st.mm.length && !st.aussen;
    m.className = st.aussen ? "err" : "";
    m.textContent = !st.img ? "" : !st.mm.length ? "Keine Linien gefunden: Schwelle oder Linienart ändern." :
      st.aussen ? st.aussen + " Punkte liegen außerhalb des Kreises R " + R_MAX + " mm (rot). Bild verkleinern oder verschieben, dann geht es weiter." :
      "Alles innerhalb des Kreises R " + R_MAX + " mm.";
    var dz = $("dauer");
    if (dz) { var sc = st.mm.length && st.mm.length < 12000 ? P.schaetzen(P.reihenfolge(st.mm)) : st.mm.length ? P.schaetzen(st.mm) : null;
      dz.textContent = sc ? "Plotter-Dauer ca. " + (sc.minuten >= 60 ? Math.floor(sc.minuten / 60) + " h " + Math.round(sc.minuten % 60) + " min" : sc.minuten.toFixed(1).replace(".", ",") + " min") +
        " (" + sc.linienzuege + " Linienzüge, Zeichenweg " + Math.round(sc.zeichenweg_mm / 1000 * 10) / 10 + " m)" : ""; }
    $("speichern").disabled = !ok;
    $("senden").disabled = !ok;
  }
  function senden() {
    if (!st.img || st.aussen || !st.mm.length) return;
    var g = P.gcode(P.reihenfolge(st.mm), { name: st.name + " (" + artName() + ")" });
    var name = (st.name || "zeichnung") + "_" + artName() + ".gcode";
    if (!post({ cmd: "send", name: name, gcode: g.text })) toast("Senden geht nur im Slicer. Hier: G-Code speichern.");
  }
  function speichern() {
    if (!st.img || st.aussen || !st.mm.length) return;
    var g = P.gcode(P.reihenfolge(st.mm), { name: st.name + " (" + artName() + ")" });
    var name = (st.name || "zeichnung") + "_" + artName() + ".gcode";
    if (post({ cmd: "save", name: name, gcode: g.text })) return;
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([g.text], { type: "text/plain" })); a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
    toast("G-Code gespeichert: " + name + " (" + g.linienzuege + " Linienzüge, ca. " + g.minuten.toFixed(1).replace(".", ",") + " min)");
  }

  // ---------- fields ----------
  function felder() {
    [["x0", 0], ["y0", 0], ["breite", 0], ["dreh", 0]].forEach(function (f) {
      var e = $(f[0]); if (document.activeElement !== e) e.value = (Math.round(st[f[0]] * 10) / 10).toString();
    });
  }
  function bind() {
    $("laden").onclick = function () { $("datei").click(); };
    $("datei").onchange = function () { bildAusDatei(this.files[0]); this.value = ""; };
    $("testbild").onclick = testbild;
    $("bildzeigen").onchange = zeichnen;
    $("kamerazeigen").onchange = zeichnen;
    $("rasterzeigen").onchange = zeichnen;
    $("speichern").onclick = speichern;
  $("senden").onclick = senden;
    document.querySelectorAll("#reiter button").forEach(function (b) { b.onclick = function () { schritt(b.dataset.tab); }; });
    $("zurueck").onclick = function () { schritt(SCHRITTE[Math.max(0, SCHRITTE.indexOf($("seite").dataset.tab) - 1)]); };
    $("weiter").onclick = function () { schritt(SCHRITTE[Math.min(SCHRITTE.length - 1, SCHRITTE.indexOf($("seite").dataset.tab) + 1)]); };
    document.querySelectorAll("#verfahren button").forEach(function (b) { b.onclick = function () { verfahrenWaehlen(b.dataset.v); }; });
    $("blattfinden").onclick = function () { blattAusKamera(false); };
    ["x0", "y0", "breite", "dreh"].forEach(function (id) {
      $(id).oninput = function () { var v = parseFloat(this.value); if (isFinite(v)) { st[id] = id === "breite" ? Math.max(5, v) : v; platzieren(); } };
      $(id).onblur = felder;
    });
    $("mitte").onclick = function () { st.x0 = 0; st.y0 = 0; platzieren(); };
    $("einpassen").onclick = function () { st.x0 = 0; st.y0 = 0; groesstmoeglich(); platzieren(); };
    reglerBauen(); optionenFelder();

    var bett = $("bett");
    ["dragenter", "dragover"].forEach(function (t) { document.addEventListener(t, function (e) { e.preventDefault(); bett.classList.add("drop"); }); });
    ["dragleave", "drop"].forEach(function (t) { document.addEventListener(t, function (e) { e.preventDefault(); bett.classList.remove("drop"); }); });
    document.addEventListener("keydown", function (e) { // Ctrl+I: import a picture, as in the other tabs
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && (e.key === "i" || e.key === "I")) { e.preventDefault(); if (!post({ cmd: "import" })) $("datei").click(); }
  });
  document.addEventListener("drop", function (e) { if (e.dataTransfer && e.dataTransfer.files.length) bildAusDatei(e.dataTransfer.files[0]); });

    cv.tabIndex = 0;
    cv.addEventListener("pointerdown", druck);
    cv.addEventListener("pointermove", bewegen);
    cv.addEventListener("pointerup", los);
    cv.addEventListener("pointercancel", los);
    cv.addEventListener("wheel", rad, { passive: false });
    cv.addEventListener("keydown", taste);
    window.addEventListener("resize", groesse);
  }

  // ---------- bed view ----------
  function groesse() {
    var r = cv.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    cv.width = Math.max(1, Math.round(r.width * dpr)); cv.height = Math.max(1, Math.round(r.height * dpr));
    view.dpr = dpr; view.k = Math.min(r.width, r.height) / (2 * R_BETT + 36); view.cx = r.width / 2; view.cy = r.height / 2;
    zeichnen();
  }
  function zuBild(x, y) { return [view.cx + x * view.k, view.cy - y * view.k]; }
  function zuMm(px, py) { return [(px - view.cx) / view.k, -(py - view.cy) / view.k]; }
  function farbe(n) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); }

  // corners and rotate handle of the picture box in mm
  function kasten() {
    var w = st.breite / 2, h = hoehe() / 2, c = Math.cos(st.dreh * Math.PI / 180), s = Math.sin(st.dreh * Math.PI / 180);
    function t(x, y) { return [x * c - y * s + st.x0, x * s + y * c + st.y0]; }
    return { ecken: [t(-w, h), t(w, h), t(w, -h), t(-w, -h)], dreh: t(0, h + 14 / view.k), oben: t(0, h) };
  }
  function lokal(m) { // mm on the bed -> picture coordinates (unturned, centre 0/0)
    var c = Math.cos(-st.dreh * Math.PI / 180), s = Math.sin(-st.dreh * Math.PI / 180), x = m[0] - st.x0, y = m[1] - st.y0;
    return [x * c - y * s, x * s + y * c];
  }

  function zeichnen() {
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
    if (st.blatt) { // sheet found by the cameras: green outline
      var bl = st.blatt, bc = Math.cos(bl.grad * Math.PI / 180), bs = Math.sin(bl.grad * Math.PI / 180);
      ctx.strokeStyle = farbe("--ok"); ctx.lineWidth = 2; ctx.setLineDash([8, 4]); ctx.beginPath();
      [[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach(function (e, i) {
        var u = e[0] * bl.lang / 2, v = e[1] * bl.kurz / 2, q = zuBild(bl.x + u * bc - v * bs, bl.y + u * bs + v * bc);
        if (i) ctx.lineTo(q[0], q[1]); else ctx.moveTo(q[0], q[1]);
      });
      ctx.closePath(); ctx.stroke(); ctx.setLineDash([]);
    }
    if (!st.img) return;

    // picture (faint) in its box
    var k = kasten();
    if ($("bildzeigen").checked) {
      ctx.save(); ctx.globalAlpha = 0.33;
      ctx.translate(zuBild(st.x0, st.y0)[0], zuBild(st.x0, st.y0)[1]); ctx.rotate(-st.dreh * Math.PI / 180);
      ctx.drawImage(st.bild, -st.breite * view.k / 2, -hoehe() * view.k / 2, st.breite * view.k, hoehe() * view.k);
      ctx.restore();
    }
    // pen lines: inside petrol (light in the dark camera area), outside red
    var innen = "#5fd3d9", rot = "#ff5a4f";
    ctx.lineWidth = 1.4; ctx.lineJoin = "round"; ctx.lineCap = "round";
    st.mm.forEach(function (l) {
      for (var i = 1; i < l.length; i++) {
        var a = l[i - 1], b = l[i], raus = Math.hypot(a[0], a[1]) > R_MAX || Math.hypot(b[0], b[1]) > R_MAX;
        var pa = zuBild(a[0], a[1]), pb = zuBild(b[0], b[1]);
        ctx.strokeStyle = raus ? rot : innen; ctx.beginPath(); ctx.moveTo(pa[0], pa[1]); ctx.lineTo(pb[0], pb[1]); ctx.stroke();
      }
    });
    // box, corner handles, rotate handle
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
  function treffer(p) {
    if (!st.img) return null;
    var k = kasten(), d = zuBild(k.dreh[0], k.dreh[1]);
    if (Math.hypot(p[0] - d[0], p[1] - d[1]) < 9) return "dreh";
    for (var i = 0; i < 4; i++) { var q = zuBild(k.ecken[i][0], k.ecken[i][1]); if (Math.hypot(p[0] - q[0], p[1] - q[1]) < 9) return "ecke"; }
    var l = lokal(zuMm(p[0], p[1]));
    return Math.abs(l[0]) <= st.breite / 2 && Math.abs(l[1]) <= hoehe() / 2 ? "ziehen" : null;
  }
  function druck(e) {
    cv.focus();
    var p = maus(e), art = treffer(p);
    if (!art) return;
    var m = zuMm(p[0], p[1]);
    zug = { art: art, m: m, x0: st.x0, y0: st.y0, breite: st.breite, dreh: st.dreh, r: Math.hypot(m[0] - st.x0, m[1] - st.y0), w: Math.atan2(m[1] - st.y0, m[0] - st.x0) };
    cv.setPointerCapture(e.pointerId);
    e.preventDefault();
  }
  function bewegen(e) {
    var p = maus(e), m = zuMm(p[0], p[1]);
    $("mauslage").textContent = "X " + m[0].toFixed(1) + "  Y " + m[1].toFixed(1) + " mm";
    if (!zug) { var t = treffer(p); cv.style.cursor = t === "ziehen" ? "move" : t === "ecke" ? "nwse-resize" : t === "dreh" ? "grab" : "default"; return; }
    if (zug.art === "ziehen") { st.x0 = zug.x0 + m[0] - zug.m[0]; st.y0 = zug.y0 + m[1] - zug.m[1]; if (!e.altKey) { st.x0 = Math.round(st.x0); st.y0 = Math.round(st.y0); } }
    else if (zug.art === "ecke") st.breite = Math.max(5, Math.round(zug.breite * Math.hypot(m[0] - st.x0, m[1] - st.y0) / Math.max(zug.r, 1e-6)));
    else {
      var w = zug.dreh + (Math.atan2(m[1] - st.y0, m[0] - st.x0) - zug.w) * 180 / Math.PI;
      w = ((w % 360) + 540) % 360 - 180; st.dreh = e.shiftKey ? w : Math.round(w / (e.ctrlKey ? 1 : 5)) * (e.ctrlKey ? 1 : 5);
    }
    platzieren();
  }
  function los() { zug = null; }
  function rad(e) {
    if (!st.img || treffer(maus(e)) === null) return;
    e.preventDefault();
    st.breite = Math.max(5, Math.round(st.breite * (e.deltaY < 0 ? 1.05 : 1 / 1.05)));
    platzieren();
  }
  function taste(e) {
    if (!st.img) return;
    var s = e.shiftKey ? 10 : 1, d = { ArrowLeft: [-s, 0], ArrowRight: [s, 0], ArrowUp: [0, s], ArrowDown: [0, -s] }[e.key];
    if (!d) return;
    e.preventDefault(); st.x0 += d[0]; st.y0 += d[1]; platzieren();
  }

  bind(); felder(); werte(); groesse();
  schritt("bild");
  try { var gespeichert = localStorage.getItem(SPEICHER); if (gespeichert) einstellungenLaden(gespeichert); } catch (e) {}
  setInterval(einstellungenSichern, 700);
  window.addEventListener("pagehide", einstellungenSichern);
  post({ cmd: "ready" });
  frageKameras(); setInterval(frageKameras, 6000);
  var mq = /[?&]modus=(kontur|mittellinie|schraffur)/.exec(location.search);
  if (mq) { st.o.arten = [mq[1]]; st.preset = null; optionenFelder(); }
  if (/[?&]demo=1/.test(location.search)) testbild();
})();
