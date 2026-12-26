// Node tests for the new parts of the tab "Zeichnen": crop and versions, extras, pens and colour separation, styles,
// cross stitch, the G-code with pens, the time plan and small paper sheets. Call: node neu.test.js
"use strict";
const assert = require("assert");
const P = require("../png2plot.js"), F = require("../stifte.js"), E = require("../extras.js"), S = require("../stile.js"),
  B = require("../bild.js"), L = require("../ablauf.js"), A = require("../assistent.js");

// crop: centred, inside the picture; A4 keeps 297:210 in the picture's direction
let a = B.ausschnitt("a4", 1000, 800);
assert(Math.abs(a.w / a.h - 297 / 210) < 0.01 && a.x >= 0 && a.y >= 0 && a.x + a.w <= 1000.5 && a.y + a.h <= 800.5, "a4 quer");
a = B.ausschnitt("quadrat", 1000, 800);
assert(Math.round(a.w) === 800 && Math.round(a.x) === 100, "quadrat");
const px = new Uint8ClampedArray([10, 20, 30, 255]);
B.ton(px, "negativ", 0, 0);
assert(px[0] === 245 && px[1] === 235 && px[2] === 225, "negativ");

// pens: standard pens keep sensible values, own pens are added, nonsense is clamped
assert.deepStrictEqual(F.liste([]).map(p => p.id), ["kuli", "fineliner", "filz"]);
const p = F.pruefen({ id: "x", name: "a\nM104 S200;", breite: 99, spitze: -3, druck: 9 });
assert(!/[\r\n;]/.test(p.name) && p.breite === 4 && p.spitze === 0 && p.druck === 2, "clamped");
assert.strictEqual(F.liste([p]).length, 4);
assert.deepStrictEqual(F.reihenfolge(["schwarz", "cyan", "magenta"]).slice(-1), ["schwarz"]);
const rot = F.trennen(new Uint8ClampedArray([255, 0, 0, 255]), 1, 1, ["cyan", "magenta", "schwarz"]);
assert(rot[0].g[0] > 0.8 && rot[1].g[0] < 0.3, "red takes magenta, not cyan");

// pen heights: tip below the nozzle plane, draws below the paper; never below the bed, never a temperature
assert.deepStrictEqual(P.stiftHoehen({ spitze: 1.5, druck: 1 }), { unten: 0.5, oben: 3 });
assert.deepStrictEqual(P.stiftHoehen({ spitze: 0, druck: 2 }), { unten: 0, oben: 3 });
const stifte = F.liste([]);
const g = P.gcodeStifte([{ lines: [[[0, 0], [10, 0]]], stift: stifte[0], titel: "Cyan" }, { lines: [[[0, 5], [10, 5]]], stift: stifte[1], titel: "Schwarz" }], { name: "t" });
assert(!/\bM10[49]\b|SET_HEATER/.test(g.text), "the pen never heats");
assert.strictEqual((g.text.match(/^PAUSE$/gm) || []).length, 1);
assert(g.text.indexOf("PEN_UP\nM117 Stift wechseln: Schwarz") > 0 && /D5X_PLOT_START[\s\S]*D5X_PLOT_ENDE/.test(g.text), "pen change and frame");
assert.throws(() => P.gcodeStifte([], {}));

// travel height: the highest pen of the file, set before D5X_PLOT_START lifts the pen and kept at every pen change
const lang = F.pruefen({ id: "l", name: "Lang", spitze: 8 });
for (const folge of [[stifte[0], lang], [lang, stifte[0]]]) {
  const t = P.gcodeStifte(folge.map((s, i) => ({ lines: [[[0, i], [10, i]]], stift: s, titel: "s" + i })), {}).text;
  const hoch = t.match(/VARIABLE=z_up VALUE=[\d.]+/g);
  assert(hoch.length === 3 && hoch.every(h => h.endsWith("=9.5")), "z_up " + hoch);
  assert(t.indexOf("VARIABLE=z_up VALUE=9.5") < t.indexOf("D5X_PLOT_START"), "before the start");
  // the spitze of each pen reaches the macros (PEN_TOUCH)
  assert.deepStrictEqual(t.match(/VARIABLE=spitze VALUE=[\d.]+/g).map(x => +x.split("=")[2]), folge.map(s => s.spitze));
}

// time plan of that G-code
const z = L.zeitplan(g.text);
assert(Math.abs(z.dauer - g.minuten * 60) < 0.2 && z.stifte.length === 2 && z.pausen.length === 1, "plan " + z.dauer);
assert(L.zeitBeiPosition(z, 0) === 0 && Math.abs(L.zeitBeiPosition(z, z.bytes) - z.dauer) < 0.5, "position");

// styles: every style of the strip has a preset; more density means closer lines
S.STILE.forEach(s => assert(S.PRESETS[S.aufgeloest(s.id, null).preset], s.id));
assert.deepStrictEqual(S.STILE.filter(s => s.mehr).map(s => s.id), ["strich", "wellen", "kritzel"]);
assert(S.optionen("wellen", 80).wabstand < S.optionen("wellen", 20).wabstand);

// cross stitch: white gives nothing, black gives three stitches per box
const w = 40, weiss = new Float32Array(w * w).fill(1), schwarz = new Float32Array(w * w);
assert.strictEqual(P.kreuzstich(weiss, w, w, { zelle: 10, kstufen: 3 }).length, 0);
const k = P.kreuzstich(schwarz, w, w, { zelle: 10, kstufen: 3 });
assert(k.length > 0 && k.length % 3 === 0, "stitches " + k.length);

// extras: shapes fit into width 1, QR code gets strokes, a frame lies around the picture
E.FORMEN.forEach(f => { const s = E.form(f.id); assert(s.lines.length && s.lines.every(l => l.every(q => Math.abs(q[0]) <= 0.5001))); });
assert(E.qr(21, (r, c) => (r + c) % 2 === 0, 40, 0.4).lines.length > 100);
assert(E.rahmen("einfach", 100, 80)[0].every(q => Math.abs(q[0]) > 50 || Math.abs(q[1]) > 40));

// sheets smaller than A4 are found too (A6, business card, sticky note); tiny scraps are not
function vogel(lang, kurz) {
  const n = 880, mm = 0.5, b = new Uint8ClampedArray(n * n * 4), c = Math.cos(12 * Math.PI / 180), s = Math.sin(12 * Math.PI / 180);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const xm = x * mm - 220 + mm / 2, ym = 220 - y * mm - mm / 2, dx = xm - 10, dy = ym + 5, u = dx * c + dy * s, v = -dx * s + dy * c, i = (y * n + x) * 4;
    let f = [15, 104, 112];
    if (Math.abs(u) <= lang / 2 && Math.abs(v) <= kurz / 2) f = [230, 226, 220];
    b[i] = f[0]; b[i + 1] = f[1]; b[i + 2] = f[2]; b[i + 3] = 255;
  }
  return b;
}
for (const [lang, kurz] of [[148, 105], [85, 55], [76, 76]]) {
  const r = A.blattFinden(vogel(lang, kurz), 880, 0.5);
  assert(r && Math.abs(r.lang - lang) < 4 && Math.abs(r.x - 10) < 2, lang + "x" + kurz);
}
assert.strictEqual(A.blattFinden(vogel(20, 20), 880, 0.5), null);
console.log("neu ok");
