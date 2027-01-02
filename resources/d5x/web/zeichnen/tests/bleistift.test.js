// Node tests for the style "Bleistiftbild". Call: node bleistift.test.js
"use strict";
const assert = require("assert");
const B = require("../bleistift.js"), P = require("../png2plot.js"), S = require("../stile.js");

// distance field: euclidean distance to the next 0 pixel
const feld = new Uint8Array(25).fill(1); feld[12] = 0;
const d = B.abstandsfeld(feld, 5, 5);
assert.strictEqual(d[12], 0); assert(Math.abs(d[0] - Math.hypot(2, 2)) < 1e-5);

// registered as its own style; the others are still there
assert.strictEqual(S.stil("bleistift").preset, "bleistift");
["schraffur", "kupfer", "spirale", "punkte", "kreuzstich", "strich", "wellen", "kritzel"].forEach(id => assert(S.stil(id), id));

// a grey picture with a black disk and a thin black line on light paper
const w = 360, h = 480, g = new Float32Array(w * h).fill(0.9);
for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
  if (Math.hypot(x - 120, y - 150) < 40) g[y * w + x] = 0.05;
  if (Math.abs(y - 350) < 2 && x > 60 && x < 300) g[y * w + x] = 0.05;
}
const linien = B.bleistift({ w, h, g }, { stiftpx: 3 });
assert(linien.length > 0);
linien.forEach(l => l.forEach(p => assert(p[0] >= 0 && p[0] <= w && p[1] >= 0 && p[1] <= h, "inside the picture")));
// lines are simplified, so measure to the segments, not only to their corners
const abstand = (a, b, x, y) => { const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy || 1)));
  return Math.hypot(a[0] + t * dx - x, a[1] + t * dy - y); };
const nah = (x, y, r) => linien.some(l => l.some((p, i) => i > 0 && abstand(l[i - 1], p, x, y) < r));
assert(nah(158, 150, 5) && nah(82, 150, 5), "the edge of the disk is drawn");
assert(nah(200, 350, 5), "the thin line is drawn");
assert(!nah(300, 80, 20), "blank paper stays blank");

// through the pipeline with the preset
const o = S.optionen("bleistift", 80, null);
o.stiftpx = 3;
assert(P.linienPlus({ w, h, g }, o).length > 0);
console.log("bleistift ok");
