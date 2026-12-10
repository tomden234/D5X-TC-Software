// D5XSlicer (DTC) - tab "Zeichnen": bird's eye view of the bed from the cameras K1 + K2. License: AGPL-3.0.
// Only the calculation, no DOM (tests/vogel.test.js runs it in node). The page hands in camera pictures (RGBA) and
// one calibration per camera; a real camera later only brings another picture source and its own calibration.
//
// Model: bed point (x, y, 0) mm --H--> ideal pinhole pixel --lens--> picture pixel.
//   H    homography of the bed plane, from the pose (K [r1 r2 t]) or from >= 4 calibration points on the bed
//        (bed circle R200 + centre; the points are undistorted first, so the homography stays exact with a lens)
//   lens "opencv" (k1 k2 p1 p2 k3, as d5x_camera stores it) or "phantom" (the lens pass of the twin's camera pictures)
(function (root) {
  "use strict";

  // ---------- small linear algebra ----------
  function loese(A, b) { // Gauss with pivoting, A n x n (array of rows), b n
    var n = b.length, M = A.map(function (r, i) { return r.concat([b[i]]); });
    for (var c = 0; c < n; c++) {
      var p = c;
      for (var r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
      var t = M[c]; M[c] = M[p]; M[p] = t;
      if (Math.abs(M[c][c]) < 1e-14) throw new Error("singular");
      for (r = c + 1; r < n; r++) { var f = M[r][c] / M[c][c]; for (var k = c; k <= n; k++) M[r][k] -= f * M[c][k]; }
    }
    var x = new Array(n);
    for (var i = n - 1; i >= 0; i--) { var s = M[i][n]; for (var j = i + 1; j < n; j++) s -= M[i][j] * x[j]; x[i] = s / M[i][i]; }
    return x;
  }
  function mal(H, x, y) { var w = H[6] * x + H[7] * y + H[8]; return [(H[0] * x + H[1] * y + H[2]) / w, (H[3] * x + H[4] * y + H[5]) / w]; }

  // homography (9 numbers, row by row, H[8] = 1) from >= 4 point pairs, least squares (normalised DLT)
  function homographie(von, nach) {
    if (von.length < 4 || von.length !== nach.length) throw new Error("mindestens 4 Punktpaare");
    function norm(P) {
      var cx = 0, cy = 0, d = 0;
      P.forEach(function (p) { cx += p[0]; cy += p[1]; }); cx /= P.length; cy /= P.length;
      P.forEach(function (p) { d += Math.hypot(p[0] - cx, p[1] - cy); }); var s = Math.SQRT2 / (d / P.length || 1);
      return { s: s, cx: cx, cy: cy, P: P.map(function (p) { return [(p[0] - cx) * s, (p[1] - cy) * s]; }) };
    }
    var a = norm(von), b = norm(nach), AtA = [], Atb = [], i, j;
    for (i = 0; i < 8; i++) { AtA.push([0, 0, 0, 0, 0, 0, 0, 0]); Atb.push(0); }
    function zeile(r, v) { for (i = 0; i < 8; i++) { Atb[i] += r[i] * v; for (j = 0; j < 8; j++) AtA[i][j] += r[i] * r[j]; } }
    for (var k = 0; k < a.P.length; k++) {
      var x = a.P[k][0], y = a.P[k][1], u = b.P[k][0], v = b.P[k][1];
      zeile([x, y, 1, 0, 0, 0, -u * x, -u * y], u);
      zeile([0, 0, 0, x, y, 1, -v * x, -v * y], v);
    }
    var h = loese(AtA, Atb).concat([1]);
    // undo the normalisation: H = Tb^-1 * Hn * Ta
    var Ta = [a.s, 0, -a.s * a.cx, 0, a.s, -a.s * a.cy, 0, 0, 1], Tbi = [1 / b.s, 0, b.cx, 0, 1 / b.s, b.cy, 0, 0, 1];
    var H = mul3(Tbi, mul3(h, Ta));
    return H.map(function (v) { return v / H[8]; });
  }
  function mul3(A, B) {
    var C = [];
    for (var r = 0; r < 3; r++) for (var c = 0; c < 3; c++) C.push(A[r * 3] * B[c] + A[r * 3 + 1] * B[3 + c] + A[r * 3 + 2] * B[6 + c]);
    return C;
  }

  // ---------- cameras ----------
  // OpenCV pose (K 3x3, R 3x3 world->camera, t) -> homography bed mm -> ideal pixel
  function homographieAusPose(K, R, t) {
    var M = [R[0][0], R[0][1], t[0], R[1][0], R[1][1], t[1], R[2][0], R[2][1], t[2]];
    var H = mul3([K[0][0], K[0][1], K[0][2], K[1][0], K[1][1], K[1][2], K[2][0], K[2][1], K[2][2]], M);
    return H.map(function (v) { return v / H[8]; });
  }
  // world -> camera rotation of a look-at camera (up = +z), rows: right, down, forward (OpenCV convention)
  function blick(pos, ziel) {
    var f = [ziel[0] - pos[0], ziel[1] - pos[1], ziel[2] - pos[2]], n = Math.hypot(f[0], f[1], f[2]);
    f = f.map(function (v) { return v / n; });
    var r = [f[1], -f[0], 0]; n = Math.hypot(r[0], r[1]); r = [r[0] / n, r[1] / n, 0];   // f x z
    var d = [f[1] * r[2] - f[2] * r[1], f[2] * r[0] - f[0] * r[2], f[0] * r[1] - f[1] * r[0]]; // f x r
    return [r, d, f];
  }
  // a camera of the phantom printer (entry of /phantom/cameras: pos, target, hfov, k) as it renders its pictures
  // (phantom_view.html: pinhole with the field of view widened by s = 1 + 1.45 k, then q = p (1 + k r^2) / s)
  function phantomKamera(c, size) {
    var W = size[0], H = size[1], a = H / W, k = c.k || 0, s = 1 + k * 1.45;
    var R = blick(c.pos, c.target), t = R.map(function (r) { return -(r[0] * c.pos[0] + r[1] * c.pos[1] + r[2] * c.pos[2]); });
    var f = (W / 2) / (Math.tan(c.hfov * Math.PI / 360) * s);   // pinhole of the widened render, in picture pixels
    var K = [[f, 0, W / 2], [0, f, H / 2], [0, 0, 1]];
    return { id: c.id, size: [W, H], K: K, R: R, t: t, linse: { art: "phantom", k: k, s: s, a: a } };
  }
  // calibration of d5x_camera (intrinsics.K / dist, extrinsics.R / t, picture size)
  function opencvKamera(id, K, dist, R, t, size) {
    return { id: id, size: size, K: K, R: R, t: t, linse: { art: "opencv", d: (dist || []).concat([0, 0, 0, 0, 0]).slice(0, 5) } };
  }

  // lens: ideal pixel -> picture pixel
  function verzerren(cam, u, v) {
    var L = cam.linse, K = cam.K;
    if (L.art === "opencv") {
      var x = (u - K[0][2]) / K[0][0], y = (v - K[1][2]) / K[1][1], r2 = x * x + y * y, d = L.d;
      var rad = 1 + d[0] * r2 + d[1] * r2 * r2 + d[4] * r2 * r2 * r2;
      var xd = x * rad + 2 * d[2] * x * y + d[3] * (r2 + 2 * x * x), yd = y * rad + d[2] * (r2 + 2 * y * y) + 2 * d[3] * x * y;
      return [xd * K[0][0] + K[0][2], yd * K[1][1] + K[1][2]];
    }
    if (L.art === "phantom") {
      // ideal pixel -> q (render coordinates, x in -1..1); picture p solves p (1 + k |p|^2) = s q
      var W = cam.size[0], qx = (u - W / 2) / (W / 2), qy = (v - cam.size[1] / 2) / (W / 2), rq = Math.hypot(qx, qy) * L.s;
      var rp = rq;
      for (var i = 0; i < 8 && L.k; i++) rp -= (rp + L.k * rp * rp * rp - rq) / (1 + 3 * L.k * rp * rp);
      var f = rq > 1e-12 ? rp / rq * L.s : 1;
      return [qx * f * W / 2 + W / 2, qy * f * W / 2 + cam.size[1] / 2];
    }
    return [u, v];
  }
  // lens: picture pixel -> ideal pixel (for measured calibration points)
  function entzerren(cam, u, v) {
    var p = [u, v];
    for (var i = 0; i < 20; i++) { // fixed point: ideal = picture - (distort(ideal) - ideal)
      var q = verzerren(cam, p[0], p[1]), dx = q[0] - u, dy = q[1] - v;
      p = [p[0] - dx, p[1] - dy];
      if (Math.abs(dx) + Math.abs(dy) < 1e-6) break;
    }
    return p;
  }

  // calibration points on the bed: centre + n points on the circle r (mm)
  function bettPunkte(r, n) {
    r = r || 200; n = n || 12;
    var P = [[0, 0]];
    for (var i = 0; i < n; i++) P.push([r * Math.cos(2 * Math.PI * i / n), r * Math.sin(2 * Math.PI * i / n)]);
    return P;
  }
  // where a calibrated camera sees the bed points (picture pixels): what a real camera measures on the bed marks
  function projiziere(cam, x, y) {
    var H = cam.H || (cam.H = homographieAusPose(cam.K, cam.R, cam.t)), p = mal(H, x, y);
    return verzerren(cam, p[0], p[1]);
  }
  // homography of a camera from measured bed points (bed mm -> picture px), the lens taken out first
  function homographieAusPunkten(cam, bettMm, bildPx) {
    return homographie(bettMm, bildPx.map(function (p) { return entzerren(cam, p[0], p[1]); }));
  }

  // ---------- bird's eye ----------
  // look-up table per camera: picture pixel and weight for each pixel of the top view (r mm around the centre, mm per pixel)
  function karte(cam, r, mmpx) {
    var n = Math.round(2 * r / mmpx), u = new Float32Array(n * n), v = new Float32Array(n * n), w = new Float32Array(n * n);
    var H = cam.H || (cam.H = homographieAusPose(cam.K, cam.R, cam.t)), W = cam.size[0], Hh = cam.size[1], rand = 0.06 * W;
    for (var j = 0; j < n; j++) for (var i = 0; i < n; i++) {
      var x = -r + (i + 0.5) * mmpx, y = r - (j + 0.5) * mmpx, k = j * n + i;
      if (x * x + y * y > r * r) continue;
      var h = H[6] * x + H[7] * y + H[8];
      if (h <= 0) continue;                                  // behind the camera
      var p = verzerren(cam, (H[0] * x + H[1] * y + H[2]) / h, (H[3] * x + H[4] * y + H[5]) / h);
      if (!(p[0] >= 0 && p[1] >= 0 && p[0] <= W - 1 && p[1] <= Hh - 1)) continue;
      // weight: fades out towards the picture edge, larger where the camera sees the bed with more pixels per mm
      var kante = Math.min(1, Math.min(p[0], p[1], W - 1 - p[0], Hh - 1 - p[1]) / rand);
      u[k] = p[0]; v[k] = p[1]; w[k] = kante * kante / (h * h);
    }
    return { n: n, r: r, mmpx: mmpx, u: u, v: v, w: w };
  }
  // top view RGBA (n x n) from the pictures {karte, rgba, w, h} of several cameras, bilinear, weighted mean
  function vogelbild(quellen, n) {
    var out = new Uint8ClampedArray(n * n * 4);
    for (var k = 0; k < n * n; k++) {
      var sr = 0, sg = 0, sb = 0, sw = 0;
      for (var c = 0; c < quellen.length; c++) {
        var q = quellen[c], wt = q.karte.w[k];
        if (!wt) continue;
        var x = q.karte.u[k], y = q.karte.v[k], x0 = x | 0, y0 = y | 0, fx = x - x0, fy = y - y0, x1 = Math.min(x0 + 1, q.w - 1), y1 = Math.min(y0 + 1, q.h - 1), d = q.rgba;
        var a = (y0 * q.w + x0) * 4, b = (y0 * q.w + x1) * 4, e = (y1 * q.w + x0) * 4, g = (y1 * q.w + x1) * 4;
        var w00 = (1 - fx) * (1 - fy), w10 = fx * (1 - fy), w01 = (1 - fx) * fy, w11 = fx * fy;
        sr += wt * (d[a] * w00 + d[b] * w10 + d[e] * w01 + d[g] * w11);
        sg += wt * (d[a + 1] * w00 + d[b + 1] * w10 + d[e + 1] * w01 + d[g + 1] * w11);
        sb += wt * (d[a + 2] * w00 + d[b + 2] * w10 + d[e + 2] * w01 + d[g + 2] * w11);
        sw += wt;
      }
      if (sw > 0) { out[k * 4] = sr / sw; out[k * 4 + 1] = sg / sw; out[k * 4 + 2] = sb / sw; out[k * 4 + 3] = 255; }
    }
    return out;
  }

  // ---------- test picture: what a camera would see of a bed with a grid (no printer at hand) ----------
  // bed seen through the camera: for every picture pixel the ray goes back through lens and homography onto the bed
  function testKamerabild(cam, muster) {
    var W = cam.size[0], H = cam.size[1], rgba = new Uint8ClampedArray(W * H * 4);
    var Hm = cam.H || (cam.H = homographieAusPose(cam.K, cam.R, cam.t)), Hi = invers3(Hm);
    for (var y = 0; y < H; y++) for (var x = 0; x < W; x++) {
      var p = entzerren(cam, x, y), b = mal(Hi, p[0], p[1]), c = muster(b[0], b[1]), k = (y * W + x) * 4;
      rgba[k] = c[0]; rgba[k + 1] = c[1]; rgba[k + 2] = c[2]; rgba[k + 3] = 255;
    }
    return rgba;
  }
  function invers3(m) {
    var a = m[0], b = m[1], c = m[2], d = m[3], e = m[4], f = m[5], g = m[6], h = m[7], i = m[8];
    var A = e * i - f * h, B = -(d * i - f * g), C = d * h - e * g, det = a * A + b * B + c * C;
    return [A / det, -(b * i - c * h) / det, (b * f - c * e) / det, B / det, (a * i - c * g) / det, -(a * f - c * d) / det, C / det, -(a * h - b * g) / det, (a * e - b * d) / det];
  }
  // bed pattern: dark grey bed, light 10 mm grid, bright circle R200, marks at the four axis points (x/y +-150)
  function bettMuster(x, y) {
    var r = Math.hypot(x, y);
    if (r > 220) return [92, 96, 102];
    if (Math.abs(r - 200) < 0.8) return [240, 150, 60];
    var m = [[150, 0], [-150, 0], [0, 150], [0, -150]];
    for (var i = 0; i < m.length; i++) if (Math.hypot(x - m[i][0], y - m[i][1]) < 4) return [235, 235, 235];
    var gx = Math.abs(x - Math.round(x / 10) * 10), gy = Math.abs(y - Math.round(y / 10) * 10);
    var g = Math.round(x / 50) * 50 === Math.round(x / 10) * 10 && gx < 0.6 || Math.round(y / 50) * 50 === Math.round(y / 10) * 10 && gy < 0.6;
    return gx < 0.35 || gy < 0.35 || g ? [70, 84, 88] : [34, 40, 43];
  }

  // nominal cameras of the phantom printer (twin d5x_soak/phantom.py CAMERA_DEFAULTS, 10.12.2026), when no printer answers
  var PHANTOM_KAMERAS = [
    { id: "K1", pos: [0.0, 120.0, 1100.0], target: [0.0, -120.0, 300.0], hfov: 100.0, k: 0.20 },
    { id: "K2", pos: [350.0, -153.0, 880.0], target: [0.0, 0.0, 60.0], hfov: 75.0, k: 0.04 }
  ];

  var api = { homographie: homographie, homographieAusPose: homographieAusPose, homographieAusPunkten: homographieAusPunkten, mal: mal, invers3: invers3,
    blick: blick, phantomKamera: phantomKamera, opencvKamera: opencvKamera, verzerren: verzerren, entzerren: entzerren, bettPunkte: bettPunkte,
    projiziere: projiziere, karte: karte, vogelbild: vogelbild, testKamerabild: testKamerabild, bettMuster: bettMuster,
    PHANTOM_KAMERAS: PHANTOM_KAMERAS };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Vogel = api;
})(this);
