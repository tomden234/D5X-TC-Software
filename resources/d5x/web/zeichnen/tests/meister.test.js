// "Meisterzeichnung" (meister.js): edge pictures, points stay inside, edges give lines.
"use strict";
const assert = require("assert");
const P = require("../png2plot.js"), S = require("../stile.js");
const o = S.optionen("meister", S.DICHTE_STANDARD, null);
function zeichne(w, h, f, optionen = o) {
  const g = new Float32Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) g[y * w + x] = f(x, y);
  const L = P.linienPlus({ w, h, g }, optionen);
  L.forEach(l => l.forEach(p => assert(p[0] >= 0 && p[1] >= 0 && p[0] <= w - 1 && p[1] <= h - 1, "outside " + p)));
  return L;
}
assert.strictEqual(zeichne(400, 300, () => 1).length, 0, "white stays empty");
assert.strictEqual(zeichne(1, 1, () => 0).length, 0);
zeichne(600, 9, x => (x >> 4) % 2);
assert(zeichne(400, 300, () => 0).length > 0, "black is hatched");
assert(zeichne(400, 300, (x, y) => Math.hypot(x - 200, y - 150) < 90 ? 0.1 : 0.95).length > 3, "a disk has outline and tone");
// A card contributes a coherent edge even when the photo has no edge at that spot.
const w = 160, h = 120, linienkarte = new Float32Array(w * h).fill(255);
const maske = new Float32Array(w * h);
for (let y = 18; y < h - 18; y++) {
  for (let x = 45; x < 115; x++) {
    maske[y * w + x] = 1;
    if (Math.abs(x - w / 2 - 9 * Math.cos(y / 16)) < 2.1) linienkarte[y * w + x] = 0;
  }
}
assert.strictEqual(zeichne(w, h, () => 1, { ...o, maske }).length, 0, "a subject mask alone adds no ink");
const kartenlinien = zeichne(w, h, () => 1, { ...o, maske, linienkarte }).flat();
assert(kartenlinien.some(p => p[1] < 30) && kartenlinien.some(p => p[1] > 88), "the card edge survives feedback");
console.log("meister ok");
