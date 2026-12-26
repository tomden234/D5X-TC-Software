// D5XSlicer (DTC) - tab "Zeichnen": presets (line types and their settings), the styles of step 2 and the three
// sliders Tom chose (22.12.2026: density, one style value, contrast; the rest under "Mehr"). License: AGPL-3.0.
// Pure data and functions without the page, so node can test them (tests/stile.test.js).
(function (wurzel) {
  "use strict";

  var HILFE = { kontur: "Umrisse aller dunklen Flächen (dicke Striche werden doppelt gezogen).",
    mittellinie: "Eine Linie in der Mitte jedes Strichs, gut für Schrift und Strichzeichnungen.",
    schraffur: "Graustufen als Schraffur: je dunkler, desto mehr Linienlagen übereinander.",
    xdog: "Feine Linien an allen Kanten, für Strichbilder und Logos.", kritzel: "Eine wandernde Linie, dunkel = viele Striche.",
    fluss: "Schraffur, deren Striche den Formen folgen.", wellen: "Waagrechte Wellenlinien, dunkel = stärkere Wellen.",
    spirale: "Eine Spirale von der Mitte nach außen, dunkel = stärkere Wellen. Sehr wenige Stiftheber.",
    punkte: "Punkte, dunkel = dichter. Viele Stiftheber, darum langsam.",
    kreuzstich: "Kästchen mit Stichen, dunkel = mehr Stiche.",
    meister: "Kombiniert scharfe Konturen, formfolgende Gravur, zarte Gesichtspunkte und ruhigen Hintergrund." };
  var ARTEN = { kontur: "Konturen", mittellinie: "Mittellinien", schraffur: "Schraffur", xdog: "Feine Linien (XDoG)", kritzel: "Kritzel", fluss: "Flow-Schraffur", wellen: "Wellenlinien", spirale: "Spirale", punkte: "Punkte", kreuzstich: "Kreuzstich", meister: "Meisterzeichnung" };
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
    meister: { name: "Meisterzeichnung (kombiniert)", hilfe: "Kombiniert gestochen scharfe Konturen, feine formfolgende Gravurlinien, zarte Punkte in Gesichtern und ruhigen Hintergrund — wie eine Meisterfederzeichnung.",
      o: { arten: ["meister"], auto: true, detail: 1050, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1, rand: 0.02, rahmen: 0, rahmenlaenge: 0.5, fleck: 2, minlen: 0,
        verbinden: 1.5, rund: 1, rund2: 0, tol: 0.24, abstand: 5.8, winkel: 38, stufen: 3, kreuz: true, hell: 0.22, dunkel: 0.88, luecke: 1, hweich: 0.8, invert: false,
        xsig: 1.05, xeps: 0.048, fluss_r: 3, mdetail: 0.70, mhintergrund: 0.35 } },
    radierung: { name: "Radierung (Standard)", hilfe: "Mittellinien der Federstriche plus Schraffur in den Tonflächen, Rahmen und Papierrand werden ignoriert.",
      o: { arten: ["mittellinie", "schraffur"], detail: 400, skal: 2, lokal: 0.04, schwauto: false, schwelle: 0.9, weich: 1, rand: 0.12, rahmen: 0.4, rahmenlaenge: 0.4, fleck: 2, minlen: 4,
        verbinden: 2, rund: 1, rund2: 1, tol: 1, abstand: 3, winkel: 45, stufen: 3, kreuz: true, hell: 0.75, dunkel: 0.3, luecke: 2, hweich: 1, invert: false } },
    strich: { name: "Strichzeichnung / Schrift", hilfe: "Eine Linie in der Mitte jedes Strichs, ohne Schraffur.",
      o: { arten: ["mittellinie"], detail: 400, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1, rand: 0, rahmen: 0, rahmenlaenge: 0.5, fleck: 0, minlen: 0,
        verbinden: 0, rund: 0, rund2: 0, tol: 0.8, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false } },
    umriss: { name: "Umrisse", hilfe: "Umrisse aller dunklen Flächen.",
      o: { arten: ["kontur"], detail: 400, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1, rand: 0, rahmen: 0, rahmenlaenge: 0.5, fleck: 0, minlen: 0,
        verbinden: 0, rund: 0, rund2: 0, tol: 0.8, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false } },
    kritzel: { name: "Kritzel-Zeichnung (eine durchgehende Linie)", hilfe: "Ein Stift wandert flüssig über das Blatt: dunkle Stellen bekommen viele Striche, helle bleiben frei. Wie eine Federzeichnung aus Kritzeln.",
      o: { arten: ["kritzel"], auto: true, detail: 750, skal: 1, lokal: 0, schwauto: false, schwelle: 0.5, weich: 1, rand: 0.02, rahmen: 0, rahmenlaenge: 0.4, fleck: 0, minlen: 4,
        verbinden: 0, rund: 0, rund2: 0, tol: 0.45, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false, xsig: 1, xeps: 0.04, fluss_r: 3,
        ink: 0.42, kpen: 2, kgamma: 1.85, kmin: 1.8, kmax: 5, kspread: 38, kflow: 0.72, kedge: 0.32, kthr: 0.16, kstop: 0.052, kmax_pts: 450000, kequal: 0.42, khi: 0.985, kunsharp: 0.45 } },
    spirale: { name: "Spirale", hilfe: "Eine Spirale von der Mitte nach außen; in dunklen Stellen wellt sie stärker, auf weißem Papier hebt der Stift. Sehr wenige Stiftheber.",
      o: { arten: ["spirale"], auto: true, detail: 600, skal: 1, lokal: 0, schwauto: false, schwelle: 0.5, weich: 1, rand: 0.02, rahmen: 0, rahmenlaenge: 0.5, fleck: 0, minlen: 2,
        verbinden: 0, rund: 0, rund2: 0, tol: 0.12, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false,
        wabstand: 7.2, wamp: 0.46, wperiode: 6.4, wweiss: 0.05 } },
    punkte: { name: "Punkte", hilfe: "Gleichmäßige Voronoi-Punkte, in dunklen Stellen dichter und voll ausgefüllt.",
      o: { arten: ["punkte"], auto: true, detail: 550, skal: 1, lokal: 0, schwauto: false, schwelle: 0.5, weich: 1, rand: 0.02, rahmen: 0, rahmenlaenge: 0.5, fleck: 0, minlen: 0,
        verbinden: 0, rund: 0, rund2: 0, tol: 0.05, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false,
        wabstand: 6.2, wamp: 0.45, wperiode: 6, wweiss: 0.06, punktgroesse: 0.18 } },
    kreuzstich: { name: "Kreuzstich", hilfe: "Kleine Kästchen wie beim Sticken: je dunkler, desto mehr Stiche, mit feiner Rasterung.",
      o: { arten: ["kreuzstich"], auto: true, detail: 550, skal: 1, lokal: 0, schwauto: false, schwelle: 0.5, weich: 1, rand: 0.02, rahmen: 0, rahmenlaenge: 0.5, fleck: 0, minlen: 0,
        verbinden: 0, rund: 0, rund2: 0, tol: 0.1, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false,
        zelle: 10.2, kstufen: 4, wweiss: 0.09 } },
    wellen: { name: "Wellenlinien", hilfe: "Waagrechte Zeilen, die in dunklen Stellen stärker und enger wellen; auf weißem Papier hebt der Stift. Wenige Stiftheber, schnell.",
      o: { arten: ["wellen"], auto: true, detail: 600, skal: 1, lokal: 0, schwauto: false, schwelle: 0.5, weich: 1, rand: 0.02, rahmen: 0, rahmenlaenge: 0.5, fleck: 0, minlen: 2,
        verbinden: 0, rund: 0, rund2: 0, tol: 0.12, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false,
        wabstand: 7.2, wamp: 0.46, wperiode: 6.4, wweiss: 0.05 } },
    strichbild: { name: "Strichbild: feine Linien (FDoG)", hilfe: "Für Zeichnungen, Schrift, Logos und klare Fotokonturen: formfolgende Kantenlinien (FDoG) ohne Rauschen.",
      o: { arten: ["xdog"], hoch: true, auto: true, detail: 900, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1, rand: 0.02, rahmen: 0, rahmenlaenge: 0.5, fleck: 2, minlen: 5,
        verbinden: 2.5, rund: 1, rund2: 1, tol: 0.55, abstand: 3, winkel: 45, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false, xsig: 1.15, xeps: 0.075, fluss_r: 3 } },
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
    kupfer: { name: "Kupferstich / Radierung (Flow)", hilfe: "Feine Konturen plus formfolgende Kupferstich-Strömungslinien mit Kreuzschatten in Tiefen: dunkel = dichter.",
      o: { arten: ["xdog", "fluss"], auto: true, detail: 700, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1, rand: 0.02, rahmen: 0, rahmenlaenge: 0.5, fleck: 2, minlen: 4.5,
        verbinden: 2.2, rund: 1, rund2: 1, tol: 0.45, abstand: 6.0, winkel: 35, stufen: 3, kreuz: false, hell: 0.85, dunkel: 0.3, luecke: 2, hweich: 1, invert: false, xsig: 1.05, xeps: 0.056, fluss_r: 4 } },
    tonwerte: { name: "Foto: Tonwert-Kreuzschraffur", hilfe: "Feine Konturen plus mehrlagige Kreuzschraffur mit weichen Übergängen je nach Helligkeit.",
      o: { arten: ["xdog", "schraffur"], auto: true, detail: 700, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1, rand: 0.02, rahmen: 0, rahmenlaenge: 0.5, fleck: 2, minlen: 4,
        verbinden: 2.0, rund: 1, rund2: 1, tol: 0.45, abstand: 7.2, winkel: 45, stufen: 4, kreuz: true, hell: 0.24, dunkel: 0.89, luecke: 1, hweich: 0.8, invert: false, xsig: 1.05, xeps: 0.055, fluss_r: 3 } },
    foto: { name: "Foto als Schraffur", hilfe: "Graustufen als Schraffur: je dunkler, desto mehr Linienlagen, dazu Konturen.",
      o: { arten: ["kontur", "schraffur"], detail: 400, skal: 1, lokal: 0, schwauto: true, schwelle: 0.5, weich: 1.5, rand: 0, rahmen: 0, rahmenlaenge: 0.5, fleck: 4, minlen: 6,
        verbinden: 0, rund: 0, rund2: 1, tol: 1, abstand: 3, winkel: 45, stufen: 4, kreuz: true, hell: 0.9, dunkel: 0.2, luecke: 2, hweich: 1.5, invert: false } }
  };
  Object.keys(PRESETS).forEach(function (k) { var o = PRESETS[k].o; if (o.xsig == null) o.xsig = 1; if (o.xeps == null) o.xeps = 0.04; if (o.fluss_r == null) o.fluss_r = 3; if (o.ink == null) { o.ink = 0.06; o.kgamma = 1.4; o.kmax = 3; o.kspread = 50; o.kstop = 0.03; o.kmax_pts = 300000; } if (o.kpen == null) { o.kpen = 2; o.kmin = 1.5; o.kflow = 0.7; o.kedge = 0.25; } if (o.kequal == null) { o.kequal = 0.3; o.khi = 0.97; o.kunsharp = 0.9; o.kthr = 0.15; } if (o.wabstand == null) { o.wabstand = 6; o.wamp = 0.45; o.wperiode = 6; o.wweiss = 0.06; } if (o.punktgroesse == null) o.punktgroesse = 0.18; if (o.zelle == null) { o.zelle = 10.2; o.kstufen = 4; } if (o.tonk == null) o.tonk = 0; if (o.mdetail == null) o.mdetail = 0.7; if (o.mhintergrund == null) o.mhintergrund = 0.35; });

  // ---------- styles of step 2: Tom picked C E F H O (Kreuzschraffur, Kupferstich, Spirale, Punkte, Kreuzstich) + Meisterzeichnung;
  // Strich, Wellen and Kritzel stay behind "Mehr". "Empfohlen" is the automatic choice by the picture. ----------
  var STILE = [
    { id: "auto", name: "Empfohlen", preset: null },
    { id: "meister", name: "Meisterzeichnung", preset: "meister" },
    { id: "schraffur", name: "Kreuzschraffur", preset: "tonwerte" },
    { id: "kupfer", name: "Kupferstich", preset: "kupfer" },
    { id: "spirale", name: "Spirale", preset: "spirale" },
    { id: "punkte", name: "Punkte", preset: "punkte" },
    { id: "kreuzstich", name: "Kreuzstich", preset: "kreuzstich" },
    { id: "strich", name: "Strich", preset: "strichbild", mehr: true },
    { id: "wellen", name: "Wellenlinien", preset: "wellen", mehr: true },
    { id: "kritzel", name: "Kritzel", preset: "kritzel", mehr: true }
  ];
  // the automatic choice: line art -> Strich (XDoG), photo -> Wellenlinien (assistent.js autoVerfahren)
  var AUTO_STIL = { xdog: "strich", wellen: "wellen" };
  function stil(id) { for (var i = 0; i < STILE.length; i++) if (STILE[i].id === id) return STILE[i]; return null; }
  // the real style behind id: "auto" resolved with the judgement of the picture (null = not judged yet)
  function aufgeloest(id, auto) { return id === "auto" ? stil(AUTO_STIL[auto ? auto.verfahren : "wellen"]) : stil(id); }

  // ---------- density: 0 = grob, 50 = mittel (the presets as they were), 100 = fein. Default fein (z6 C). ----------
  var DICHTE_STANDARD = 80;
  function dichteFaktor(d) { return Math.pow(2, (50 - d) / 50); }   // spacing factor: smaller = denser
  function dichteWort(d) { return d < 34 ? "grob" : d < 67 ? "mittel" : "fein"; }

  // second slider per style: [option key, label, min, max, step, unit] - unit "%" shows percent
  var ZWEIT = {
    meister: ["mdetail", "Detailschärfe", 0.3, 1.0, 0.05, "%"],
    schraffur: ["winkel", "Winkel", 0, 175, 5, "°"],
    kupfer: ["fluss_r", "Formtreue", 2, 8, 1, ""],
    spirale: ["wamp", "Wellenhöhe", 0.1, 0.5, 0.01, "%"],
    punkte: ["punktgroesse", "Punktgröße", 0.06, 0.25, 0.01, "%"],
    kreuzstich: ["kstufen", "Stufen", 1, 4, 1, ""],
    strich: ["xeps", "Schwelle (weniger Linien)", 0, 0.2, 0.01, ""],
    wellen: ["wamp", "Wellenhöhe", 0.1, 0.5, 0.01, "%"],
    kritzel: ["kspread", "Wackeligkeit", 15, 90, 5, "°"]
  };

  // the settings for a style at a density: a fresh copy of the preset with the spacing scaled. "behalten" keeps the
  // second-slider value and the contrast the user set before.
  function optionen(stilId, dichte, auto, behalten) {
    var s = aufgeloest(stilId, auto), o = JSON.parse(JSON.stringify(PRESETS[s.preset].o)), f = dichteFaktor(dichte);
    function rund(v) { return Math.round(v * 100) / 100; }
    if (s.id === "wellen" || s.id === "spirale" || s.id === "punkte") {
      o.wabstand = rund(o.wabstand * f); o.wperiode = rund(o.wperiode * f);
    }
    if (s.id === "schraffur") o.abstand = rund(o.abstand * f);
    if (s.id === "kupfer") o.abstand = rund(o.abstand * f);
    if (s.id === "meister") o.abstand = rund(o.abstand * f);
    if (s.id === "kreuzstich") o.zelle = rund(o.zelle * f);
    if (s.id === "strich") { o.xeps = rund(o.xeps * f); o.fleck = Math.round(o.fleck * f); o.minlen = rund(o.minlen * f); }
    if (s.id === "kritzel") o.ink = rund(o.ink * f);
    if (behalten) {
      var z = ZWEIT[s.id];
      if (z && behalten.zweit != null) o[z[0]] = behalten.zweit;
      if (behalten.kontrast != null) o.tonk = behalten.kontrast;
    }
    return o;
  }

  var api = { HILFE: HILFE, ARTEN: ARTEN, REGLER: REGLER, PRESETS: PRESETS, STILE: STILE, ZWEIT: ZWEIT, AUTO_STIL: AUTO_STIL,
    DICHTE_STANDARD: DICHTE_STANDARD, stil: stil, aufgeloest: aufgeloest, dichteFaktor: dichteFaktor, dichteWort: dichteWort, optionen: optionen };
  if (typeof module === "object" && module.exports) module.exports = api; else wurzel.ZeichnenStile = api;
})(this);
