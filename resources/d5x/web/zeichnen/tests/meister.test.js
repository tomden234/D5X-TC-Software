// "Meisterzeichnung" (meister.js): edge pictures, points stay inside, edges give lines.
"use strict";
const assert = require("assert");
const P = require("../png2plot.js"), S = require("../stile.js");
const o = S.optionen("meister", S.DICHTE_STANDARD, null);
function zeichne(w, h, f) {
  const g = new Float32Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) g[y * w + x] = f(x, y);
  const L = P.linienPlus({ w, h, g }, o);
  L.forEach(l => l.forEach(p => assert(p[0] >= 0 && p[1] >= 0 && p[0] <= w - 1 && p[1] <= h - 1, "outside " + p)));
  return L;
}
assert.strictEqual(zeichne(400, 300, () => 1).length, 0, "white stays empty");
assert.strictEqual(zeichne(1, 1, () => 0).length, 0);
zeichne(600, 9, x => (x >> 4) % 2);
assert(zeichne(400, 300, () => 0).length > 0, "black is hatched");
assert(zeichne(400, 300, (x, y) => Math.hypot(x - 200, y - 150) < 90 ? 0.1 : 0.95).length > 3, "a disk has outline and tone");
console.log("meister ok");
