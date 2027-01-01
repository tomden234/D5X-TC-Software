// Test of the drawing assistant (Tom 2026-12-21: layout A, method A): automatic method and sheet found by the cameras.
// Runs in node: node tests/assistent.test.js
"use strict";
var A = require("../assistent.js");
function check(c, msg) { if (!c) throw new Error(msg); }
function bild(w, h, f) { var g = new Float32Array(w * h); for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) g[y * w + x] = f(x, y); return { w: w, h: h, g: g }; }
var res = {};

// line art: white paper with black strokes -> XDoG
var strich = bild(300, 200, function (x, y) { return (Math.abs(x - 150) < 3 || Math.abs(Math.hypot(x - 80, y - 100) - 50) < 2) ? 0 : 1; });
var a1 = A.autoVerfahren(strich); check(a1.verfahren === "xdog", "line art -> xdog, got " + a1.verfahren);
// anti-aliased scan of a drawing (light grey paper, soft edges) is still line art
var scan = bild(300, 200, function (x, y) { var d = Math.abs(x - 150); return d < 3 ? 0.1 : d < 6 ? 0.5 : 0.92; });
check(A.autoVerfahren(scan).verfahren === "xdog", "scan -> xdog");
// photo-like: smooth shading -> wellen
var foto = bild(300, 200, function (x, y) { return 0.15 + 0.7 * (0.5 + 0.5 * Math.sin(x / 40) * Math.cos(y / 30)); });
var a2 = A.autoVerfahren(foto); check(a2.verfahren === "wellen", "photo -> wellen, got " + a2.verfahren);
res.auto = { strich: +a1.anteil.toFixed(3), foto: +a2.anteil.toFixed(3) };

// camera top view 880 x 880 px at 0.5 mm/px: petrol plate, dark rim, A4 sheet turned, one corner hidden by a dark object
function vogel(cx, cy, grad, lang, kurz, verdeckt) {
  var n = 880, mm = 0.5, px = new Uint8ClampedArray(n * n * 4), c = Math.cos(grad * Math.PI / 180), s = Math.sin(grad * Math.PI / 180);
  for (var y = 0; y < n; y++) for (var x = 0; x < n; x++) {
    var xm = x * mm - 220 + mm / 2, ym = 220 - y * mm - mm / 2, dx = xm - cx, dy = ym - cy, u = dx * c + dy * s, v = -dx * s + dy * c, k = (y * n + x) * 4;
    var f = Math.hypot(xm, ym) > 205 ? [20, 60, 64] : [15, 104, 112];
    if (Math.abs(u) <= lang / 2 && Math.abs(v) <= kurz / 2) f = [228 + (x * 7 + y * 3) % 20, 226, 220];   // paper with a little noise
    if (verdeckt && Math.hypot(xm - verdeckt[0], ym - verdeckt[1]) < verdeckt[2]) f = [40, 40, 40];
    px[k] = f[0]; px[k + 1] = f[1]; px[k + 2] = f[2]; px[k + 3] = 255;
  }
  return px;
}
function fall(name, cx, cy, grad, verdeckt) {
  var b = A.blattFinden(vogel(cx, cy, grad, 297, 210, verdeckt), 880, 0.5);
  check(b, name + ": sheet found");
  var dg = Math.abs(((b.grad - grad) % 180 + 270) % 180 - 90);
  check(Math.hypot(b.x - cx, b.y - cy) < 4, name + ": centre " + b.x.toFixed(1) + "/" + b.y.toFixed(1));
  check(dg < 1.5, name + ": angle " + b.grad.toFixed(2) + " vs " + grad);
  check(Math.abs(b.lang - 297) < 6 && Math.abs(b.kurz - 210) < 6, name + ": size " + b.lang.toFixed(1) + " x " + b.kurz.toFixed(1));
  res[name] = { x: +b.x.toFixed(1), y: +b.y.toFixed(1), grad: +b.grad.toFixed(2), lang: +b.lang.toFixed(1), kurz: +b.kurz.toFixed(1), a4: b.a4 };
  return b;
}
var b1 = fall("gerade", 0, 0, 0);
var b2 = fall("gedreht", 30, -20, 17);
fall("quer", -15, 10, -72);
fall("ecke_verdeckt", 20, 0, 8, [20 + 140, 0 + 100, 22]);

// nothing on the bed -> null
check(A.blattFinden(vogel(0, 0, 0, 0, 0), 880, 0.5) === null, "empty bed: no sheet");

// placement: landscape picture 4:3 on the turned sheet, 10 mm margin, stays inside the sheet
var l = A.aufBlatt(b2, 400, 300, 10);
check(Math.abs(l.x0 - 30) < 4 && Math.abs(l.y0 + 20) < 4, "placement centre");
check(Math.abs(((l.dreh - 17) % 180 + 270) % 180 - 90) < 1.5, "landscape picture follows the long side, dreh " + l.dreh);
check(l.breite <= 277 && l.breite * 3 / 4 <= 190 + 1 && l.breite >= 250, "size inside sheet minus margin, breite " + l.breite);
// portrait picture 3:4 on the same sheet: turned by 90 deg so the long sides match
var p = A.aufBlatt(b2, 300, 400, 10);
check(Math.abs(((p.dreh - 107) % 180 + 270) % 180 - 90) < 1.5, "portrait picture turned across, dreh " + p.dreh);
check(p.breite * 4 / 3 <= 277 + 1 && p.breite >= 185, "portrait size " + p.breite);
check(l.dreh > -90 && l.dreh <= 90 && p.dreh > -90 && p.dreh <= 90, "picture stays upright to the viewer");
res.platz = { quer: l, hoch: p };
console.log(JSON.stringify(res));
// beside the sheet: A4 turned by 90 degrees (long side along y), 2 mm are measuring tolerance
var hoch = { x: 10, y: 0, lang: 297, kurz: 210, grad: 90 };
check(A.daneben(hoch, [[[10, 0], [10, 148], [115, 0], [116, 0]]], 2) === 0, "inside the upright sheet");
check(A.daneben(hoch, [[[10, 152], [120, 0], [10, -148]]], 2) === 2, "two points beside the sheet");
check(A.schraege(hoch) === 0 && A.schraege({ grad: -80 }) === 10 && A.schraege({ grad: 14 }) === 14, "tilt of the sheet");
console.log("assistent.test.js: ok");
