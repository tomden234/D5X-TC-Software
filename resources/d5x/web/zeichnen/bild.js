// D5XSlicer (DTC) - tab "Zeichnen": preparing the picture (Tom 22.12.2026: crop and four ready versions) and the
// list of recently used pictures. License: AGPL-3.0. The pixel functions have no DOM, node tests them (tests/bild.test.js).
(function (wurzel) {
  "use strict";

  var MAX_SEITE = 1600;                 // the prepared picture is at most this large (the line finder works on less)
  var MERKEN = 6, MERK_SEITE = 900;     // recently used pictures
  var SPEICHER = "d5xZeichnenZuletzt";

  var AUSSCHNITTE = [
    { id: "ganz", name: "Ganzes Bild" }, { id: "a4", name: "Blatt A4" }, { id: "quadrat", name: "Quadrat" }, { id: "frei", name: "Frei" }
  ];
  var FASSUNGEN = [
    { id: "original", name: "Original" }, { id: "heller", name: "Heller" },
    { id: "kontrast", name: "Mehr Kontrast" }, { id: "negativ", name: "Negativ" }
  ];

  function neu() { return { ausschnitt: "ganz", frei: null, dreh: 0, spiegeln: false, hintergrund: false, fassung: "original", heller: 0, kontrast: 0 }; }
  function klemme(v, a, b) { return Math.max(a, Math.min(b, v)); }

  // size of the picture after turning (90 and 270 degrees swap the sides)
  function gedreht(w, h, dreh) { return dreh % 180 === 0 ? { w: w, h: h } : { w: h, h: w }; }

  // crop rectangle in pixels of the turned picture. frei = {x,y,w,h} as fractions of the picture
  function ausschnitt(art, w, h, frei) {
    function mitte(ratio) {                     // largest centred rectangle with width / height = ratio
      var bw = w, bh = Math.round(w / ratio);
      if (bh > h) { bh = h; bw = Math.round(h * ratio); }
      return { x: Math.floor((w - bw) / 2), y: Math.floor((h - bh) / 2), w: bw, h: bh };
    }
    if (art === "quadrat") return mitte(1);
    if (art === "a4") return mitte(w >= h ? 297 / 210 : 210 / 297);
    if (art === "frei" && frei) {
      var x = klemme(Math.round(frei.x * w), 0, w - 1), y = klemme(Math.round(frei.y * h), 0, h - 1);
      return { x: x, y: y, w: klemme(Math.round(frei.w * w), 1, w - x), h: klemme(Math.round(frei.h * h), 1, h - y) };
    }
    return { x: 0, y: 0, w: w, h: h };
  }

  // Background to white: grows from the picture border over pixels that change little from one to the next and stay
  // near the colour of the border. Works for calm backgrounds (studio, wall, paper); a busy one stays. Returns the share
  // of pixels that were turned white.
  function hintergrundWeg(rgba, w, h, opt) {
    var o = opt || {}, schritt = o.schritt || 14, rand = o.rand || 72, n = w * h, weg = new Uint8Array(n), stapel = new Int32Array(n), oben = 0, i;
    var sr = 0, sg = 0, sb = 0, z = 0;
    function rahmen(f) { for (var x = 0; x < w; x++) { f(x); f((h - 1) * w + x); } for (var y = 1; y < h - 1; y++) { f(y * w); f(y * w + w - 1); } }
    rahmen(function (k) { sr += rgba[k * 4]; sg += rgba[k * 4 + 1]; sb += rgba[k * 4 + 2]; z++; });
    sr /= z; sg /= z; sb /= z;
    function nah(k) { return Math.hypot(rgba[k * 4] - sr, rgba[k * 4 + 1] - sg, rgba[k * 4 + 2] - sb) < rand; }
    function gleich(a, b) { return Math.hypot(rgba[a * 4] - rgba[b * 4], rgba[a * 4 + 1] - rgba[b * 4 + 1], rgba[a * 4 + 2] - rgba[b * 4 + 2]) < schritt; }
    rahmen(function (k) { if (!weg[k] && nah(k)) { weg[k] = 1; stapel[oben++] = k; } });
    while (oben) {
      var k = stapel[--oben], x = k % w, y = (k / w) | 0, nb = [x > 0 ? k - 1 : -1, x < w - 1 ? k + 1 : -1, y > 0 ? k - w : -1, y < h - 1 ? k + w : -1];
      for (i = 0; i < 4; i++) { var m = nb[i]; if (m >= 0 && !weg[m] && gleich(k, m) && nah(m)) { weg[m] = 1; stapel[oben++] = m; } }
    }
    var zahl = 0;
    for (i = 0; i < n; i++) if (weg[i]) { rgba[i * 4] = rgba[i * 4 + 1] = rgba[i * 4 + 2] = 255; rgba[i * 4 + 3] = 255; zahl++; }
    return zahl / n;
  }

  // the four versions plus the two sliders of "Selbst einstellen" (-50..50), changes rgba in place
  function ton(rgba, fassung, heller, kontrast) {
    var lut = new Uint8ClampedArray(256), gamma = fassung === "heller" ? 0.7 : 1, c = fassung === "kontrast" ? 1.45 : 1;
    gamma *= Math.pow(2, -(heller || 0) / 60);
    c *= Math.pow(2, (kontrast || 0) / 40);
    for (var v = 0; v < 256; v++) {
      var t = Math.pow(v / 255, gamma);
      t = 0.5 + (t - 0.5) * c;
      if (fassung === "negativ") t = 1 - t;
      lut[v] = Math.round(klemme(t, 0, 1) * 255);
    }
    for (var i = 0; i < rgba.length; i += 4) {
      // transparent pixels are white paper
      var a = rgba[i + 3] / 255;
      for (var k = 0; k < 3; k++) rgba[i + k] = lut[Math.round(rgba[i + k] * a + 255 * (1 - a))];
      rgba[i + 3] = 255;
    }
  }

  // picture source (image or canvas) -> canvas with turn, mirror, crop, background and tone applied
  function vorbereiten(quelle, vorb, maxSeite) {
    var v = vorb || neu(), qw = quelle.naturalWidth || quelle.width, qh = quelle.naturalHeight || quelle.height;
    var f = Math.min(1, (maxSeite || MAX_SEITE) / Math.max(qw, qh));
    var w = Math.max(1, Math.round(qw * f)), h = Math.max(1, Math.round(qh * f)), g = gedreht(w, h, v.dreh);
    var c = document.createElement("canvas"); c.width = g.w; c.height = g.h;
    var x = c.getContext("2d");
    x.fillStyle = "#fff"; x.fillRect(0, 0, g.w, g.h);
    x.translate(g.w / 2, g.h / 2); x.rotate(v.dreh * Math.PI / 180); if (v.spiegeln) x.scale(-1, 1);
    x.imageSmoothingQuality = "high"; x.drawImage(quelle, -w / 2, -h / 2, w, h);
    var r = ausschnitt(v.ausschnitt, g.w, g.h, v.frei);
    var z = document.createElement("canvas"); z.width = r.w; z.height = r.h;
    var zx = z.getContext("2d");
    zx.drawImage(c, r.x, r.y, r.w, r.h, 0, 0, r.w, r.h);
    if (v.hintergrund || v.fassung !== "original" || v.heller || v.kontrast) {
      var d = zx.getImageData(0, 0, r.w, r.h);
      if (v.hintergrund) hintergrundWeg(d.data, r.w, r.h);
      ton(d.data, v.fassung, v.heller, v.kontrast);
      zx.putImageData(d, 0, 0);
    }
    return z;
  }

  // ---------- recently used pictures (kept in the web view's own storage, at most MERKEN, newest first) ----------
  function laden(speicher) {
    try { var l = JSON.parse((speicher || window.localStorage).getItem(SPEICHER) || "[]"); return Array.isArray(l) ? l : []; }
    catch (e) { return []; }
  }
  function einfuegen(liste, eintrag, max) {
    var l = liste.filter(function (e) { return e.src !== eintrag.src && e.name !== eintrag.name; });
    l.unshift(eintrag);
    return l.slice(0, max || MERKEN);
  }
  function merken(name, quelle) {
    var qw = quelle.naturalWidth || quelle.width, qh = quelle.naturalHeight || quelle.height, f = Math.min(1, MERK_SEITE / Math.max(qw, qh));
    var c = document.createElement("canvas"); c.width = Math.max(1, Math.round(qw * f)); c.height = Math.max(1, Math.round(qh * f));
    var x = c.getContext("2d"); x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); x.drawImage(quelle, 0, 0, c.width, c.height);
    var liste = einfuegen(laden(), { name: name, src: c.toDataURL("image/jpeg", 0.85) });
    while (liste.length) {                       // storage may be full: drop the oldest until it fits
      try { window.localStorage.setItem(SPEICHER, JSON.stringify(liste)); return liste; }
      catch (e) { liste.pop(); }
    }
    return liste;
  }

  var api = { AUSSCHNITTE: AUSSCHNITTE, FASSUNGEN: FASSUNGEN, neu: neu, gedreht: gedreht, ausschnitt: ausschnitt,
    hintergrundWeg: hintergrundWeg, ton: ton, vorbereiten: vorbereiten, laden: laden, einfuegen: einfuegen, merken: merken };
  if (typeof module === "object" && module.exports) module.exports = api; else wurzel.ZeichnenBild = api;
})(this);
