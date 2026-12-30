// D5XSlicer (DTC) - tab "Zeichnen": the pens (Tom 22.12.2026: ballpoint and fineliner now, more pens later, all
// adjustable) and the colour picture from three pens. License: AGPL-3.0. No DOM, node tests it (tests/stifte.test.js).
(function (wurzel) {
  "use strict";

  // breite = line width in mm, tempo = drawing speed mm/s, spitze = how far the pen tip stands below the nozzle plane
  // of the pen, druck = how far below the first contact with the paper it draws (the spring gives way), both in mm.
  // Start values from the holder design (not printed yet): the real ones are measured with the pen in the holder.
  var STANDARD = [
    { id: "kuli", name: "Kugelschreiber", farbe: "#141414", breite: 0.4, tempo: 60, spitze: 1.5, druck: 1.0 },
    { id: "fineliner", name: "Fineliner", farbe: "#141414", breite: 0.5, tempo: 50, spitze: 1.5, druck: 1.0 },
    { id: "filz", name: "Filzstift", farbe: "#141414", breite: 1.0, tempo: 60, spitze: 1.5, druck: 1.0 }
  ];
  var FARBEN = [
    { id: "cyan", name: "Cyan", wert: "#009fda" }, { id: "magenta", name: "Magenta", wert: "#d4007a" },
    { id: "gelb", name: "Gelb", wert: "#f7c600" }, { id: "schwarz", name: "Schwarz", wert: "#141414" },
    { id: "blau", name: "Blau", wert: "#1c4fb5" }, { id: "rot", name: "Rot", wert: "#c8261d" },
    { id: "gruen", name: "Grün", wert: "#1e7f3c" }
  ];
  var DREI = ["cyan", "magenta", "schwarz"];
  var MAX_EIGENE = 20;

  function klemme(v, a, b, sonst) { v = Number(v); return isFinite(v) ? Math.max(a, Math.min(b, v)) : sonst; }
  function farbwert(t) { return /^#[0-9a-f]{6}$/i.test(t) ? t.toLowerCase() : "#141414"; }

  // a pen from the settings or the edit form, with every value in a sensible range
  function pruefen(p) {
    p = p || {};
    return { id: String(p.id || "eigen"), name: String(p.name || "Stift").replace(/[\r\n;"\\<>]/g, " ").trim().slice(0, 30) || "Stift",
      farbe: farbwert(p.farbe), breite: klemme(p.breite, 0.1, 4, 0.5), tempo: klemme(p.tempo, 5, 150, 50), spitze: klemme(p.spitze, 0, 15, 1.5), druck: klemme(p.druck, 0, 2, 1) };
  }
  // the standard pens (their values may be changed) plus the user's own; "gespeichert" comes from the settings
  function liste(gespeichert) {
    var l = STANDARD.map(function (s) { return pruefen(s); }), g = Array.isArray(gespeichert) ? gespeichert : [];
    g.slice(0, MAX_EIGENE + STANDARD.length).forEach(function (p) {
      if (!p || !p.id) return;
      var q = pruefen(p), i = -1;
      l.forEach(function (x, k) { if (x.id === q.id) i = k; });
      if (i >= 0) l[i] = q; else l.push(q);
    });
    return l;
  }
  // The list "Meine Stifte" of the tab Werkzeugköpfe ([{name, colour}], empty entries are skipped). Name and colour
  // come from that list, width, speed and tip from the drawing settings if they were changed there, else from the
  // ballpoint.
  function mitMerkliste(l, merk) {
    var out = l.filter(function (p) { return !/^merk\d+$/.test(p.id); });
    (Array.isArray(merk) ? merk.slice(0, 8) : []).forEach(function (m, i) {
      if (!m || !String(m.name || "").trim()) return;
      var id = "merk" + (i + 1), alt = l.filter(function (p) { return p.id === id; })[0] || l[0];
      out.push(pruefen({ id: id, name: m.name, farbe: m.colour || "#1d1d24", breite: alt.breite, tempo: alt.tempo,
        spitze: alt.spitze, druck: alt.druck }));
    });
    return out;
  }
  function finde(l, id) { for (var i = 0; i < l.length; i++) if (l[i].id === id) return l[i]; return l[0]; }
  function neueId(l) { var n = 1; while (l.some(function (p) { return p.id === "eigen" + n; })) n++; return "eigen" + n; }

  function farbe(id) { for (var i = 0; i < FARBEN.length; i++) if (FARBEN[i].id === id) return FARBEN[i]; return FARBEN[3]; }
  function helligkeit(hex) { return (parseInt(hex.substr(1, 2), 16) * 299 + parseInt(hex.substr(3, 2), 16) * 587 + parseInt(hex.substr(5, 2), 16) * 114) / 1000; }
  // light inks are drawn first
  function reihenfolge(ids) { return ids.slice().sort(function (a, b) { return helligkeit(farbe(b).wert) - helligkeit(farbe(a).wert); }); }

  // ---------- colour separation ----------
  // For every pixel the share 0..1 of each pen so that white paper minus the pens' inks comes closest to the colour
  // (least squares with 0 <= share <= 1, by projected Gauss-Seidel). Returns one grey image per pen (1 = no ink).
  function trennen(rgba, w, h, ids) {
    var P = ids.map(function (id) { var v = farbe(id).wert; return [1 - parseInt(v.substr(1, 2), 16) / 255, 1 - parseInt(v.substr(3, 2), 16) / 255, 1 - parseInt(v.substr(5, 2), 16) / 255]; });
    var n = ids.length, G = [], i, j, k;
    for (i = 0; i < n; i++) { G.push([]); for (j = 0; j < n; j++) G[i].push(P[i][0] * P[j][0] + P[i][1] * P[j][1] + P[i][2] * P[j][2] + (i === j ? 0.03 : 0)); }
    var bilder = ids.map(function () { return new Float32Array(w * h); }), anteil = new Float64Array(n), b = new Float64Array(n);
    var letzte = -1, merk = new Float64Array(n);
    for (var px = 0, o = 0; px < w * h; px++, o += 4) {
      var al = rgba[o + 3] / 255;
      var key = al === 1 ? (rgba[o] << 16 | rgba[o + 1] << 8 | rgba[o + 2]) : -2;
      if (key !== letzte || key < 0) {
        var a = [(1 - rgba[o] / 255) * al, (1 - rgba[o + 1] / 255) * al, (1 - rgba[o + 2] / 255) * al];
        for (i = 0; i < n; i++) { b[i] = P[i][0] * a[0] + P[i][1] * a[1] + P[i][2] * a[2]; anteil[i] = 0; }
        for (k = 0; k < 25; k++) for (i = 0; i < n; i++) {
          var s = b[i];
          for (j = 0; j < n; j++) if (j !== i) s -= G[i][j] * anteil[j];
          anteil[i] = Math.max(0, Math.min(1, s / G[i][i]));
        }
        for (i = 0; i < n; i++) merk[i] = anteil[i];
        letzte = key;
      }
      for (i = 0; i < n; i++) bilder[i][px] = 1 - merk[i];
    }
    return bilder.map(function (g) { return { w: w, h: h, g: g }; });
  }

  // how the same style is turned or shifted for the second and third colour, so that the lines do not lie on each other
  function versatz(o, stilArten, nummer) {
    var k = {}, key;
    for (key in o) k[key] = o[key];
    if (!nummer) return k;
    k.winkel = ((o.winkel == null ? 45 : o.winkel) + nummer * 30) % 180;
    k.versatz = nummer / 3;
    k.seed = nummer * 7919;
    return k;
  }

  // The pens in the docks (CAD v24): index = pen number S0..S7, value {dock: 1..7, stift: pen id} or null.
  // Dock 0 stays a nozzle (T0 measures), a dock holds one pen, and there is always at least one pen.
  function docks(gespeichert, stiftId) {
    var g = Array.isArray(gespeichert) ? gespeichert : [], belegt = {}, out = [], n = 0;
    for (var s = 0; s < 8; s++) {
      var e = g[s], d = e ? Number(e.dock) : -1;
      if (d >= 1 && d <= 7 && d % 1 === 0 && !belegt[d]) { belegt[d] = true; out.push({ dock: d, stift: String(e.stift || stiftId) }); n++; }
      else out.push(null);
    }
    if (!n) out[0] = { dock: 7, stift: String(stiftId) };
    return out;
  }
  function imDock(l, dock) { for (var s = 0; s < l.length; s++) if (l[s] && l[s].dock === dock) return s; return -1; }

  var api = { docks: docks, imDock: imDock, mitMerkliste: mitMerkliste, STANDARD: STANDARD, FARBEN: FARBEN, DREI: DREI, MAX_EIGENE: MAX_EIGENE, pruefen: pruefen, liste: liste, finde: finde, neueId: neueId,
    farbe: farbe, helligkeit: helligkeit, reihenfolge: reihenfolge, trennen: trennen, versatz: versatz };
  if (typeof module === "object" && module.exports) module.exports = api; else wurzel.ZeichnenStifte = api;
})(this);
