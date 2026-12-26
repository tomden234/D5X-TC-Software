// Test of png2plot.js with testbild.png (circle + line + text "DTC"): node png2plot.test.js
// Decodes the PNG with node's zlib (8 bit RGB/RGBA, not interlaced), runs all three modes and the G-code.
"use strict";
var fs = require("fs"), zlib = require("zlib"), path = require("path"), assert = require("assert");
var P = require("../png2plot.js");

function readPng(file) {
  var buf = fs.readFileSync(file), pos = 8, w, h, ct, idat = [];
  while (pos < buf.length) {
    var len = buf.readUInt32BE(pos), type = buf.toString("ascii", pos + 4, pos + 8), data = buf.subarray(pos + 8, pos + 8 + len);
    if (type === "IHDR") { w = data.readUInt32BE(0); h = data.readUInt32BE(4); ct = data[9]; assert.strictEqual(data[8], 8); assert.strictEqual(data[12], 0); }
    if (type === "IDAT") idat.push(data);
    pos += 12 + len;
  }
  var bpp = ct === 6 ? 4 : ct === 2 ? 3 : assert.fail("colour type " + ct), raw = zlib.inflateSync(Buffer.concat(idat)), stride = w * bpp;
  var px = Buffer.alloc(h * stride), rgba = new Uint8Array(w * h * 4);
  for (var y = 0; y < h; y++) {
    var f = raw[y * (stride + 1)], line = raw.subarray(y * (stride + 1) + 1, (y + 1) * (stride + 1));
    for (var x = 0; x < stride; x++) {
      var a = x >= bpp ? px[y * stride + x - bpp] : 0, b = y ? px[(y - 1) * stride + x] : 0, c = x >= bpp && y ? px[(y - 1) * stride + x - bpp] : 0, v = line[x];
      if (f === 1) v += a; else if (f === 2) v += b; else if (f === 3) v += (a + b) >> 1;
      else if (f === 4) { var p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c); v += pa <= pb && pa <= pc ? a : pb <= pc ? b : c; }
      px[y * stride + x] = v & 255;
    }
  }
  for (var i = 0; i < w * h; i++) { rgba[i * 4] = px[i * bpp]; rgba[i * 4 + 1] = px[i * bpp + 1]; rgba[i * 4 + 2] = px[i * bpp + 2]; rgba[i * 4 + 3] = bpp === 4 ? px[i * bpp + 3] : 255; }
  return { w: w, h: h, rgba: rgba };
}

var png = readPng(path.join(__dirname, "testbild.png")), img = P.grau(png.rgba, png.w, png.h);
var s = P.otsu(img.g);
assert(s > 0.2 && s < 0.8, "Otsu threshold " + s);

var res = {};
["kontur", "mittellinie", "schraffur"].forEach(function (modus) {
  var l = P.linien(img, { modus: modus });
  var mm = P.reihenfolge(P.platzieren(l, [img.h, img.w], 300, 0, 0, 0));
  var g = P.gcode(mm, { name: "testbild " + modus });
  res[modus] = { linien: l.length, punkte: l.reduce(function (n, q) { return n + q.length; }, 0), aussen: P.pruefen(mm), weg: g.zeichenweg_mm, min: +g.minuten.toFixed(1) };
  assert(l.length > 0, modus + ": no lines");
  assert.strictEqual(P.pruefen(mm), 0, modus + ": 300 mm wide picture must fit into R200");
  assert(/^D5X_PLOT_START STIFT=7( PRINT_MIN=\S+ PRINT_MAX=\S+)?$/m.test(g.text) && /D5X_PLOT_ENDE/.test(g.text) && /Stift in Dock T7/.test(g.text), modus + ": G-code frame");
  fs.writeFileSync(path.join(require("os").tmpdir(), "d5x_zeichnen_" + modus + ".gcode"), g.text);
});
// circle (r 80 px, stroke 6): the centre line has roughly one ring, the contour two (inside + outside)
assert(res.mittellinie.linien < res.kontur.linien, "centre lines should give fewer lines than contours");

// skeleton of a 5 px thick bar is one line one pixel wide
var bar = { w: 40, h: 11, b: new Uint8Array(440) };
for (var y = 3; y < 8; y++) for (var x = 5; x < 35; x++) bar.b[y * 40 + x] = 1;
var sk = P.skelett(bar), n = 0;
for (var i = 0; i < sk.b.length; i++) n += sk.b[i];
assert(n > 20 && n < 35, "skeleton pixels " + n);
assert.strictEqual(P.pixel_zu_linien(sk).length, 1);

// placement: 400 px wide picture, 200 mm, turned 90 degrees, moved to x 50
var pl = P.platzieren([[[400, 150]]], [300, 400], 200, 50, 0, 90)[0][0];
assert(Math.abs(pl[0] - 50) < 1e-9 && Math.abs(pl[1] - 100) < 1e-9, "placement " + pl);
// too large: 500 mm wide sticks out of R200
assert(P.pruefen(P.platzieren(P.linien(img, { modus: "kontur" }), [img.h, img.w], 500, 0, 0, 0)) > 0);
// Douglas-Peucker keeps the end points of a straight line only
assert.deepStrictEqual(P.vereinfachen([[0, 0], [1, 0.1], [2, 0], [3, 0]], 0.8), [[0, 0], [3, 0]]);

console.log("Otsu", s.toFixed(3), JSON.stringify(res));
console.log("png2plot ok");
