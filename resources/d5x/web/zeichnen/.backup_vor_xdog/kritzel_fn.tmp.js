  // "scribble": one wandering pen line; tone = line density. Each step the pen picks the best of a few random directions (near its heading or the
  // local edge direction) by how much ink is still missing there; every step uses up ink, so dark places get many passes and light places few.
  function kritzel(g, w, h, o) {
    var ink = o.ink || 0.06, gam = o.kgamma || 1.7, s0 = o.kmin || 1.2, s1 = o.kmax || 3, sp = (o.kspread || 50) * Math.PI / 180, thr = o.kthr || 0.22,
        stopMean = o.kstop || 0.03, maxpts = o.kmax_pts || 300000, n = w * h, i, x, y, seed = 987654321;
    function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
    var gs = weich(g, w, h, 1), gx = new Float32Array(n), gy = new Float32Array(n), R = new Float32Array(n);
    for (i = 0; i < n; i++) R[i] = Math.pow(Math.max(0, Math.min(1, 1 - g[i])), gam);
    for (y = 1; y < h - 1; y++) for (x = 1; x < w - 1; x++) {
      var k = y * w + x;
      gx[k] = (gs[k - w + 1] + 2 * gs[k + 1] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - 1] + gs[k + w - 1]);
      gy[k] = (gs[k + w - 1] + 2 * gs[k + w] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - w] + gs[k - w + 1]);
    }
    var jxx = new Float32Array(n), jyy = new Float32Array(n), jxy = new Float32Array(n), th = new Float32Array(n);
    for (i = 0; i < n; i++) { jxx[i] = gx[i] * gx[i]; jyy[i] = gy[i] * gy[i]; jxy[i] = gx[i] * gy[i]; }
    var FR = Math.max(2, Math.round(o.fluss_r || 3));
    jxx = weich(jxx, w, h, FR); jyy = weich(jyy, w, h, FR); jxy = weich(jxy, w, h, FR);
    for (i = 0; i < n; i++) th[i] = 0.5 * Math.atan2(2 * jxy[i], jxx[i] - jyy[i]) + Math.PI / 2;
    var out = [], cur = [], px, py, ang = 0, steps = 0, meanR = 1;
    function start() {
      for (var t = 0; t < 400; t++) { var xx = 1 + rnd() * (w - 3), yy = 1 + rnd() * (h - 3); if (rnd() < R[(yy | 0) * w + (xx | 0)]) { px = xx; py = yy; ang = rnd() * 6.2832; return true; } }
      return false;
    }
    function nimm(cx, cy, tries, l0, l1, base, spread, mid) {
      var best = -1, bx = 0, by = 0, ba = 0;
      for (var c = 0; c < tries; c++) {
        var a = (rnd() < 0.6 ? base : th[(cy | 0) * w + (cx | 0)] + (rnd() < 0.5 ? 0 : Math.PI)) + (rnd() * 2 - 1) * spread, L = l0 + rnd() * (l1 - l0),
            nx = cx + Math.cos(a) * L, ny = cy + Math.sin(a) * L;
        if (nx < 1 || ny < 1 || nx >= w - 2 || ny >= h - 2) continue;
        var s = R[(ny | 0) * w + (nx | 0)] + rnd() * 0.08;
        if (mid && R[(((cy + ny) / 2) | 0) * w + (((cx + nx) / 2) | 0)] < thr * 0.9) continue;
        if (s > best) { best = s; bx = nx; by = ny; ba = a; }
      }
      return { s: best, x: bx, y: by, a: ba };
    }
    function tinte(x0, y0, x1, y1) {
      for (var t = 0.25; t <= 1.001; t += 0.25) {
        var ix = Math.round(x0 + (x1 - x0) * t), iy = Math.round(y0 + (y1 - y0) * t);
        if (ix < 1 || iy < 1 || ix >= w - 1 || iy >= h - 1) continue;
        var kk = iy * w + ix;
        R[kk] = Math.max(0, R[kk] - ink); R[kk - 1] = Math.max(0, R[kk - 1] - ink * 0.5); R[kk + 1] = Math.max(0, R[kk + 1] - ink * 0.5);
        R[kk - w] = Math.max(0, R[kk - w] - ink * 0.5); R[kk + w] = Math.max(0, R[kk + w] - ink * 0.5);
      }
    }
    function mittel() { var s = 0; for (var j = 0; j < n; j += 7) s += R[j]; return s / Math.ceil(n / 7); }
    if (!start()) return [];
    cur = [[px, py]];
    while (steps < maxpts) {
      if (steps % 4000 === 0) { meanR = mittel(); if (meanR < stopMean) break; }
      var c1 = nimm(px, py, 12, s0, s1, ang, sp);
      if (c1.s < thr) {
        var c2 = nimm(px, py, 30, 6, 20, ang, Math.PI, true);   // wide hop with the pen down (keeps it one line)
        if (c2.s >= thr * 1.4) c1 = c2;
        else { if (cur.length > 1) out.push(cur); cur = []; if (!start()) break; cur = [[px, py]]; steps++; continue; }
      }
      tinte(px, py, c1.x, c1.y);
      cur.push([c1.x, c1.y]); px = c1.x; py = c1.y; ang = c1.a; steps++;
    }
    if (cur.length > 1) out.push(cur);
    return out;
  }
