// Test of the line type "Wellenlinien" (Tom 18.12., question 3 A). Runs in node (node wellen.test.js) and in a
// browser (wellen_test.html, e.g. msedge --headless --dump-dom): the result goes to the console / the page.
"use strict";
(function () {
  var P = typeof module === "object" && module.exports ? require("../png2plot.js") : window.Png2Plot;
  function check(c, msg) { if (!c) throw new Error(msg); }
  function bild(w, h, f) { var g = new Float32Array(w * h); for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) g[y * w + x] = f(x, y); return { w: w, h: h, g: g }; }
  var o = { wabstand: 6, wamp: 0.45, wperiode: 6, wweiss: 0.06 }, res = {};

  // white paper: the pen stays up
  var weiss = P.wellen(bild(120, 60, function () { return 1; }).g, 120, 60, o);
  check(weiss.length === 0, "white: no lines, got " + weiss.length);

  // black: one line per row over the full width, amplitude close to 0.45 * spacing
  var B = bild(120, 60, function () { return 0; }), schwarz = P.wellen(B.g, 120, 60, o);
  check(schwarz.length === 10, "black: 10 rows, got " + schwarz.length);
  var dev = 0; schwarz.forEach(function (l, k) { var y0 = 3 + 6 * k; l.forEach(function (p) { dev = Math.max(dev, Math.abs(p[1] - y0)); }); });
  check(dev > 0.4 * 6 && dev <= 0.45 * 6 + 1e-6, "black: amplitude " + dev);
  res.schwarz = { linien: schwarz.length, amplitude: +dev.toFixed(2) };

  // gradient white -> black from left to right: the lines start where the paper stops being white, the waves grow
  var G = bild(200, 60, function (x) { return 1 - x / 199; }), verlauf = P.wellen(G.g, 200, 60, o);
  check(verlauf.length === 10, "gradient: 10 rows, got " + verlauf.length);
  var l0 = verlauf[3], y0 = 3 + 6 * 3, links = 0, rechts = 0;
  check(l0[0][0] > 5 && l0[0][0] < 25, "gradient: line starts after the white part, x " + l0[0][0]);
  l0.forEach(function (p) { var d = Math.abs(p[1] - y0); if (p[0] < 80) links = Math.max(links, d); else if (p[0] > 160) rechts = Math.max(rechts, d); });
  check(rechts > 2 * links, "gradient: waves grow with darkness " + links.toFixed(2) + " -> " + rechts.toFixed(2));
  res.verlauf = { start_x: l0[0][0], links: +links.toFixed(2), rechts: +rechts.toFixed(2) };

  // the whole chain: line type in linienPlus, placement, G-code for the pen T5
  var L = P.linienPlus(G, { arten: ["wellen"], wabstand: 6, wamp: 0.45, wperiode: 6, wweiss: 0.06, tol: 0.3, minlen: 2 });
  check(L.length >= 10, "linienPlus: lines " + L.length);
  var mm = P.reihenfolge(P.platzieren(L, [G.h, G.w], 150, 0, 0, 0)), gc = P.gcode(mm, { name: "wellen" });
  check(P.pruefen(mm) === 0 && /D5X_PLOT_START/.test(gc.text) && /PEN_DOWN/.test(gc.text) && /D5X_PLOT_ENDE/.test(gc.text), "G-code frame");
  res.gcode = { linienzuege: gc.linienzuege, minuten: +gc.minuten.toFixed(1) };

  var text = "wellen ok " + JSON.stringify(res);
  if (typeof document !== "undefined") { var e = document.getElementById("ergebnis"); if (e) e.textContent = text; }
  console.log(text);
})();
