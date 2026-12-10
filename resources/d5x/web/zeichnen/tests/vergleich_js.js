// Helper of vergleich_python.py: runs png2plot.js on the same grey image (JSON {w, h, g}) and prints the figures.
"use strict";
var P = require("../png2plot.js"), d = JSON.parse(require("fs").readFileSync(process.argv[2], "utf8"));
var img = { w: d.w, h: d.h, g: Float32Array.from(d.g) }, out = {};
["kontur", "mittellinie", "schraffur"].forEach(function (m) {
  var l = P.linien(img, { modus: m }), s = 300 / img.w, weg = 0, punkte = 0;
  l.forEach(function (q) { punkte += q.length; for (var i = 1; i < q.length; i++) weg += Math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]) * s; });
  out[m] = { linien: l.length, punkte: punkte, weg_mm: Math.round(weg * 10) / 10 };
});
process.stdout.write(JSON.stringify(out));
