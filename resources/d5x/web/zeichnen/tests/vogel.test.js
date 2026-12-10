// Test of vogel.js (bird's eye view of the bed): node vogel.test.js
// 1) Phantom cameras K1 + K2: a test picture is computed backwards (picture pixel -> lens -> bed), the top view
//    forwards (bed -> homography -> lens -> picture); the bed marks must land within 2 mm.
// 2) Real calibration (d5x_camera, OpenCV lens): homography from the bed points R200 instead of the pose, also
//    with 0.5 px measuring noise; the mapping must agree within 2 mm over the whole circle R200.
"use strict";
var assert = require("assert"), V = require("../vogel.js");
var MMPX = 0.5, R = 220;

// 1) phantom cameras
var quellen = V.PHANTOM_KAMERAS.map(function (c) {
  var cam = V.phantomKamera(c, [1280, 720]);
  return { cam: cam, rgba: V.testKamerabild(cam, V.bettMuster), w: 1280, h: 720, karte: V.karte(cam, R, MMPX) };
});
var n = quellen[0].karte.n;
function marke(bild, mx, my) { // centroid of the bright pixels within 12 mm of the expected mark
  var sx = 0, sy = 0, s = 0;
  for (var j = 0; j < n; j++) for (var i = 0; i < n; i++) {
    var x = -R + (i + 0.5) * MMPX, y = R - (j + 0.5) * MMPX, k = (j * n + i) * 4;
    if (Math.hypot(x - mx, y - my) > 12 || bild[k + 3] === 0) continue;
    var hell = Math.max(0, bild[k] - 150) * (bild[k + 2] > 150 ? 1 : 0);
    sx += hell * x; sy += hell * y; s += hell;
  }
  return s ? [sx / s, sy / s] : null;
}
var ergebnis = {};
[["K1", [quellen[0]]], ["K2", [quellen[1]]], ["K1+K2", quellen]].forEach(function (f) {
  var bild = V.vogelbild(f[1], n), fehler = 0, gesehen = 0;
  [[150, 0], [-150, 0], [0, 150], [0, -150]].forEach(function (m) {
    var p = marke(bild, m[0], m[1]);
    if (!p) return;
    gesehen++; fehler = Math.max(fehler, Math.hypot(p[0] - m[0], p[1] - m[1]));
  });
  var bedeckt = 0, inR200 = 0;
  for (var j = 0; j < n; j++) for (var i = 0; i < n; i++) {
    var x = -R + (i + 0.5) * MMPX, y = R - (j + 0.5) * MMPX;
    if (x * x + y * y > 200 * 200) continue;
    inR200++; if (bild[(j * n + i) * 4 + 3]) bedeckt++;
  }
  ergebnis[f[0]] = { marken: gesehen, max_fehler_mm: +fehler.toFixed(2), bedeckt_R200: Math.round(100 * bedeckt / inR200) + " %" };
  assert(gesehen >= 1 && fehler < 2, f[0] + ": marks off by " + fehler.toFixed(2) + " mm");
});
assert.strictEqual(ergebnis["K1+K2"].marken, 4, "K1 + K2 together must see all four marks");

// 2) homography from the bed points with an OpenCV lens (calibration of K2 from d5x_cameras.json, twin test data)
var K2 = V.opencvKamera("K2", [[1354.09, 0, 641.28], [0, 1354.03, 358.66], [0, 0, 1]], [-0.0925, -0.0802, 0.000665, -0.000346, 0.3324],
  [[-0.90556, 0.42414, 0.00831], [0.29191, 0.63721, -0.71327], [-0.30782, -0.64348, -0.70084]], [75.996, 227.467, 687.285], [1280, 720]);
var punkte = V.bettPunkte(200, 12), seed = 7;
function rauschen() { seed = (seed * 16807) % 2147483647; return (seed / 2147483647 - 0.5); }
[0, 0.5].forEach(function (px) {
  var gemessen = punkte.map(function (p) { var q = V.projiziere(K2, p[0], p[1]); return [q[0] + 2 * px * rauschen(), q[1] + 2 * px * rauschen()]; });
  var H = V.homographieAusPunkten(K2, punkte, gemessen), Hi = V.invers3(H), fehler = 0;
  for (var y = -200; y <= 200; y += 10) for (var x = -200; x <= 200; x += 10) {
    if (x * x + y * y > 200 * 200) continue;
    var bild = V.projiziere(K2, x, y), ideal = V.entzerren(K2, bild[0], bild[1]), b = V.mal(Hi, ideal[0], ideal[1]);
    fehler = Math.max(fehler, Math.hypot(b[0] - x, b[1] - y));
  }
  ergebnis["Homographie R200, Rauschen " + px + " px"] = { max_fehler_mm: +fehler.toFixed(3) };
  assert(fehler < 2, "homography from points: " + fehler.toFixed(2) + " mm");
});
console.log(JSON.stringify(ergebnis, null, 1));
console.log("vogel ok");
