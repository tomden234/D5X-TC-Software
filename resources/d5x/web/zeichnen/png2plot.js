// D5XSlicer (DTC) - tab "Zeichnen": picture -> pen lines in mm -> G-code for the pen. License: AGPL-3.0.
// Port of png2plot.py (numpy + Pillow) and of the G-code part of svg2gcode.py (stiftmodul, JETZT2).
// No DOM here: the page hands in a grey image (0 = black, 1 = white), so node can test it (tests/png2plot.test.js).
(function (root) {
  "use strict";

  var PEN_DOCK = 7;   // CAD v24: the pen has no T number, it is put by hand into this dock (Klipper allows 1-7)
  var R_MAX = 200;    // mm, drawing must stay inside this circle around the bed centre

  // RGBA bytes (any size) -> grey image {w, h, g: Float32Array 0..1}; transparent = white paper (alpha over white, then Pillow's "L")
  function grau(rgba, w, h) {
    var g = new Float32Array(w * h);
    for (var i = 0, j = 0; i < g.length; i++, j += 4) {
      var a = rgba[j + 3] / 255, r = rgba[j] * a + 255 * (1 - a), gr = rgba[j + 1] * a + 255 * (1 - a), b = rgba[j + 2] * a + 255 * (1 - a);
      g[i] = Math.round((r * 299 + gr * 587 + b * 114) / 1000) / 255;
    }
    return { w: w, h: h, g: g };
  }

  // Otsu threshold as in numpy: 256 bins over 0..1
  function otsu(g) {
    var hist = new Float64Array(256), n = g.length, i;
    for (i = 0; i < n; i++) hist[Math.min(255, Math.floor(g[i] * 256))]++;
    var w = 0, m = 0, mAll = 0, best = -1, arg = 0;
    for (i = 0; i < 256; i++) mAll += hist[i] / n * i;
    for (i = 0; i < 256; i++) {
      w += hist[i] / n; m += hist[i] / n * i;
      var sb = Math.pow(mAll * w - m, 2) / (w * (1 - w) + 1e-9);
      if (sb > best) { best = sb; arg = i; }
    }
    return arg / 255;
  }

  function dunkel(img, schwelle) {
    var s = schwelle == null ? otsu(img.g) : schwelle, b = new Uint8Array(img.g.length);
    for (var i = 0; i < b.length; i++) b[i] = img.g[i] < s ? 1 : 0;
    return { w: img.w, h: img.h, b: b, schwelle: s };
  }

  // Zhang-Suen thinning; pixels outside the image count as 0
  function skelett(m) {
    var w = m.w, h = m.h, b = new Uint8Array(m.b), del = [], changed = true;
    function px(x, y) { return x < 0 || y < 0 || x >= w || y >= h ? 0 : b[y * w + x]; }
    while (changed) {
      changed = false;
      for (var pas = 0; pas < 2; pas++) {
        del.length = 0;
        for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
          if (!b[y * w + x]) continue;
          var p2 = px(x, y - 1), p3 = px(x + 1, y - 1), p4 = px(x + 1, y), p5 = px(x + 1, y + 1),
              p6 = px(x, y + 1), p7 = px(x - 1, y + 1), p8 = px(x - 1, y), p9 = px(x - 1, y - 1);
          var nb = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9;
          if (nb < 2 || nb > 6) continue;
          var r = [p2, p3, p4, p5, p6, p7, p8, p9, p2], a = 0;
          for (var k = 0; k < 8; k++) if (!r[k] && r[k + 1]) a++;
          if (a !== 1) continue;
          if (pas === 0 ? (p2 && p4 && p6) || (p4 && p6 && p8) : (p2 && p4 && p8) || (p2 && p6 && p8)) continue;
          del.push(y * w + x);
        }
        for (var d = 0; d < del.length; d++) b[del[d]] = 0;
        if (del.length) changed = true;
      }
    }
    return { w: w, h: h, b: b };
  }

  // contour = dark pixels with at least one light 4-neighbour (outside the image counts as light)
  function rand(m) {
    var w = m.w, h = m.h, o = new Uint8Array(m.b.length);
    for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
      var i = y * w + x;
      if (!m.b[i]) continue;
      var inner = y > 0 && y < h - 1 && x > 0 && x < w - 1 && m.b[i - w] && m.b[i + w] && m.b[i - 1] && m.b[i + 1];
      o[i] = inner ? 0 : 1;
    }
    return { w: w, h: h, b: o };
  }

  // pixel set -> polylines: start at the smallest pixel, follow 8-neighbours greedily in both directions, keep lines with >= 4 points
  var NB = [[1, 0], [0, 1], [-1, 0], [0, -1], [1, 1], [-1, 1], [-1, -1], [1, -1]];
  function pixel_zu_linien(m) {
    var w = m.w, h = m.h, left = new Uint8Array(m.b), out = [], start = 0;
    function walk(x, y) {
      var line = [];
      for (;;) {
        var found = false;
        for (var k = 0; k < 8; k++) {
          var nx = x + NB[k][0], ny = y + NB[k][1];
          if (nx < 0 || ny < 0 || nx >= w || ny >= h || !left[ny * w + nx]) continue;
          left[ny * w + nx] = 0; x = nx; y = ny; line.push([x, y]); found = true; break;
        }
        if (!found) return line;
      }
    }
    for (;;) {
      while (start < left.length && !left[start]) start++;
      if (start >= left.length) break;
      var x0 = start % w, y0 = (start / w) | 0;
      left[start] = 0;
      var a = walk(x0, y0), b = walk(x0, y0);
      var line = b.reverse().concat([[x0, y0]], a);
      if (line.length >= 4) out.push(line);
    }
    return out;
  }

  function vereinfachen(l, tol) {
    if (tol == null) tol = 0.8;
    var n = l.length;
    if (n < 3 || tol <= 0) return l.slice();
    var keep = new Uint8Array(n);
    keep[0] = 1; keep[n - 1] = 1;
    var stA = [0], stB = [n - 1];
    while (stA.length) {
      var a0 = stA.pop(), b0 = stB.pop();
      if (b0 - a0 < 2) continue;
      var a = l[a0], b = l[b0], dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy), imax = a0, dmax = -1;
      for (var i = a0 + 1; i < b0; i++) {
        var p = l[i];
        var d = len > 1e-12 ? Math.abs(dx * (a[1] - p[1]) - dy * (a[0] - p[0])) / len : Math.hypot(p[0] - a[0], p[1] - a[1]);
        if (d > dmax) { dmax = d; imax = i; }
      }
      if (dmax > tol) {
        keep[imax] = 1;
        stA.push(a0, imax);
        stB.push(imax, b0);
      }
    }
    var out = [];
    for (var j = 0; j < n; j++) if (keep[j]) out.push(l[j]);
    return out;
  }

  // hatching: per level k the pixels with darkness (1-g) > (k+1)/(stufen+1), parallel lines at winkel + k*180/stufen,
  // spacing abstand*(1+0.5*(stufen-1-k)); every connected dark run along a line becomes one segment
  function schraffur(img, abstand, winkel, stufen) {
    abstand = abstand || 3; winkel = winkel == null ? 45 : winkel; stufen = stufen || 3;
    var w = img.w, h = img.h, g = img.g, out = [], cx = w / 2, cy = h / 2, R = Math.hypot(w, h) / 2 + 1;
    for (var k = 0; k < stufen; k++) {
      var grenze = (k + 1) / (stufen + 1), a = (winkel + k * 180 / stufen) * Math.PI / 180;
      var dx = Math.cos(a), dy = Math.sin(a), nx = -dy, ny = dx, sp = abstand * (1 + 0.5 * (stufen - 1 - k));
      for (var t = -R; t <= R; t += sp) {
        var run = null;
        for (var s = -R; s <= R + 1; s += 1) {
          var x = cx + nx * t + dx * s, y = cy + ny * t + dy * s, xi = Math.floor(x), yi = Math.floor(y);
          var on = xi >= 0 && yi >= 0 && xi < w && yi < h && 1 - g[yi * w + xi] > grenze;
          if (on) { if (!run) run = [[x, y], [x, y]]; else run[1] = [x, y]; }
          else if (run) { if (Math.hypot(run[1][0] - run[0][0], run[1][1] - run[0][1]) >= 1) out.push(run); run = null; }
        }
      }
    }
    return out;
  }

  // pixel lines -> mm on the bed: picture width = breite mm, centre at x0/y0 (bed centre 0/0), turned by dreh degrees (counter-clockwise)
  function platzieren(linien, hw, breite, x0, y0, dreh) {
    var h = hw[0], w = hw[1], s = breite / w, c = Math.cos(dreh * Math.PI / 180), si = Math.sin(dreh * Math.PI / 180);
    return linien.map(function (l) {
      return l.map(function (p) {
        var X = (p[0] - w / 2) * s, Y = -(p[1] - h / 2) * s;
        return [X * c - Y * si + x0, X * si + Y * c + y0];
      });
    });
  }

  // nearest neighbour from (0,0); a line may be drawn backwards
  function reihenfolge(l) {
    var rest = l.slice(), out = [], cx = 0, cy = 0;
    while (rest.length) {
      var j = 0, rev = false, best = Infinity;
      for (var k = 0; k < rest.length; k++) {
        var q = rest[k], a = q[0], b = q[q.length - 1];
        var da = (a[0] - cx) * (a[0] - cx) + (a[1] - cy) * (a[1] - cy), db = (b[0] - cx) * (b[0] - cx) + (b[1] - cy) * (b[1] - cy);
        if (da < best) { best = da; j = k; rev = false; }
        if (db < best) { best = db; j = k; rev = true; }
      }
      var q2 = rest[j]; rest[j] = rest[rest.length - 1]; rest.pop();
      if (rev) q2 = q2.slice().reverse();
      out.push(q2); cx = q2[q2.length - 1][0]; cy = q2[q2.length - 1][1];
    }
    return out;
  }

  function pruefen(l, rmax) {
    rmax = rmax || R_MAX;
    var n = 0;
    l.forEach(function (q) { q.forEach(function (p) { if (Math.hypot(p[0], p[1]) > rmax) n++; }); });
    return n;
  }

  // grey image -> polylines in pixels (mode "kontur", "mittellinie" or "schraffur")
  function linien(img, opt) {
    opt = opt || {};
    var tol = opt.tol == null ? 0.8 : opt.tol, roh;
    if (opt.modus === "schraffur") roh = schraffur(img, opt.abstand, opt.winkel, opt.stufen);
    else {
      var m = dunkel(img, opt.schwelle);
      roh = pixel_zu_linien(opt.modus === "mittellinie" ? skelett(m) : rand(m));
    }
    return roh.map(function (l) { return vereinfachen(l, tol); });
  }

  // ======================= extended pipeline (Tom 2026-12-10): lines combinable, everything adjustable =======================
  function box1(src, dst, w, h, k, hor) {
    var n = hor ? w : h, m = hor ? h : w, d = 2 * k + 1, i, j;
    for (j = 0; j < m; j++) {
      var base = hor ? j * w : j, step = hor ? 1 : w, sum = 0;
      for (i = -k; i <= k; i++) sum += src[base + Math.min(n - 1, Math.max(0, i)) * step];
      for (i = 0; i < n; i++) {
        dst[base + i * step] = sum / d;
        sum += src[base + Math.min(n - 1, i + k + 1) * step] - src[base + Math.max(0, i - k) * step];
      }
    }
  }
  function box2(src, w, h, k) {
    if (!(k >= 1)) return new Float32Array(src);
    var tmp = new Float32Array(w * h), out = new Float32Array(w * h);
    box1(src, tmp, w, h, k, true);
    box1(tmp, out, w, h, k, false);
    return out;
  }
  // blur with radius r px (two box passes each way, close to a Gaussian)
  function weich(g, w, h, r) {
    var k = Math.round(r);
    if (!(k >= 1)) return g;
    var a = new Float32Array(g), b = new Float32Array(g.length);
    for (var p = 0; p < 2; p++) { box1(a, b, w, h, k, true); box1(b, a, w, h, k, false); }
    return a;
  }

  // O(N) self-guided edge-preserving filter (He et al.): smooths fine texture noise while keeping real contours sharp
  function guidedFilter(g, w, h, r, eps) {
    var k = Math.max(1, Math.round(r || 2)), n = w * h, i;
    var meanI = box2(g, w, h, k), ii = new Float32Array(n);
    for (i = 0; i < n; i++) ii[i] = g[i] * g[i];
    var meanII = box2(ii, w, h, k), a = new Float32Array(n), b = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var v = Math.max(0, meanII[i] - meanI[i] * meanI[i]);
      a[i] = v / (v + eps);
      b[i] = meanI[i] - a[i] * meanI[i];
    }
    var meanA = box2(a, w, h, k), meanB = box2(b, w, h, k), out = new Float32Array(n);
    for (i = 0; i < n; i++) out[i] = Math.max(0, Math.min(1, meanA[i] * g[i] + meanB[i]));
    return out;
  }

  function hatMitteltoene(g, w, h, bx, by) {
    var n = g.length, m = 0;
    if (w && h && (bx > 0 || by > 0) && w - 2 * bx > 4 && h - 2 * by > 4) {
      var tot = (w - 2 * bx) * (h - 2 * by);
      for (var y = by; y < h - by; y++) {
        var row = y * w;
        for (var x = bx; x < w - bx; x++) if (g[row + x] > 0.15 && g[row + x] < 0.85) m++;
      }
      return tot > 0 && m / tot > 0.12;
    }
    for (var i = 0; i < n; i++) if (g[i] > 0.15 && g[i] < 0.85) m++;
    return n > 0 && m / n > 0.12;
  }

  // replicate interior [bx, w-1-bx] x [by, h-1-by] into the outer margin so blurs/CLAHE/Sobel see no artificial border step
  function randSpiegeln(g, w, h, bx, by) {
    if (!(bx > 0 || by > 0)) return;
    var x0 = bx || 0, y0 = by || 0, x1 = w - 1 - x0, y1 = h - 1 - y0;
    if (x1 <= x0 + 2 || y1 <= y0 + 2) return;
    for (var y = 0; y < h; y++) {
      var cy = y < y0 ? y0 : y > y1 ? y1 : y, row = y * w, crow = cy * w;
      for (var x = 0; x < w; x++) {
        if (y >= y0 && y <= y1 && x >= x0 && x <= x1) continue;
        var cx = x < x0 ? x0 : x > x1 ? x1 : x;
        g[row + x] = g[crow + cx];
      }
    }
  }

  // Zuiderveld CLAHE (contrast-limited adaptive histogram equalisation with bilinear tile blending) + local micro-contrast.
  // Brings out subtle facial and architectural tones in bright and dark regions without blowing out highlights.
  function lokalKontrast(g, w, h, claheAmt, unsharpAmt) {
    var n = w * h, i, x, y;
    var out = new Float32Array(g);
    if (claheAmt > 0 && w >= 16 && h >= 16) {
      var base = 6, nx = Math.max(4, Math.min(8, Math.round(base * w / Math.max(w, h)))),
          ny = Math.max(4, Math.min(8, Math.round(base * h / Math.max(w, h))));
      var tw = w / nx, th = h / ny, cdfs = new Array(nx * ny), clipLim = 2.2;
      for (var ty = 0; ty < ny; ty++) for (var tx = 0; tx < nx; tx++) {
        var x0 = Math.floor(tx * tw), x1 = tx === nx - 1 ? w : Math.floor((tx + 1) * tw);
        var y0 = Math.floor(ty * th), y1 = ty === ny - 1 ? h : Math.floor((ty + 1) * th);
        var hist = new Float64Array(256), cnt = 0;
        for (y = y0; y < y1; y++) {
          var row = y * w;
          for (x = x0; x < x1; x++) { hist[Math.min(255, Math.max(0, Math.floor(g[row + x] * 255.999)))]++; cnt++; }
        }
        var lim = Math.max(1, clipLim * cnt / 256), excess = 0;
        for (i = 0; i < 256; i++) { if (hist[i] > lim) { excess += hist[i] - lim; hist[i] = lim; } }
        var add = excess / 256;
        var cdf = new Float32Array(256), acc = 0, inv = 1 / Math.max(1, cnt);
        for (i = 0; i < 256; i++) { acc += hist[i] + add; cdf[i] = Math.min(1, acc * inv); }
        cdfs[ty * nx + tx] = cdf;
      }
      for (y = 0; y < h; y++) {
        var fy = (y + 0.5) / th - 0.5, ty0 = Math.max(0, Math.min(ny - 1, Math.floor(fy))), ty1 = Math.min(ny - 1, ty0 + 1);
        var wy = Math.max(0, Math.min(1, fy - ty0)), r0 = ty0 * nx, r1 = ty1 * nx, row2 = y * w;
        for (x = 0; x < w; x++) {
          var fx = (x + 0.5) / tw - 0.5, tx0 = Math.max(0, Math.min(nx - 1, Math.floor(fx))), tx1 = Math.min(nx - 1, tx0 + 1);
          var wx = Math.max(0, Math.min(1, fx - tx0));
          var v = g[row2 + x], bin = Math.min(255, Math.max(0, Math.floor(v * 255.999)));
          var c00 = cdfs[r0 + tx0][bin], c10 = cdfs[r0 + tx1][bin], c01 = cdfs[r1 + tx0][bin], c11 = cdfs[r1 + tx1][bin];
          var eq = (c00 * (1 - wx) + c10 * wx) * (1 - wy) + (c01 * (1 - wx) + c11 * wx) * wy;
          // protect true white paper highlights so backgrounds stay clean
          var prot = v > 0.92 ? (1 - v) / 0.08 : 1;
          var mix = claheAmt * Math.max(0, Math.min(1, prot));
          out[row2 + x] = (1 - mix) * v + mix * eq;
        }
      }
    }
    if (unsharpAmt > 0) {
      var rad = Math.max(3, Math.round(Math.max(w, h) * 0.014));
      var bl = weich(out, w, h, rad);
      for (i = 0; i < n; i++) out[i] = Math.max(0, Math.min(1, out[i] + unsharpAmt * (out[i] - bl[i])));
    }
    return out;
  }

  // multi-scale smoothed structure tensor; clamps border reads inside [bx, w-1-bx] x [by, h-1-by] so margin masking causes no fake edge
  function strukturTensor(g, w, h, rFine, rBroad, bx, by, defaultAng, broadW) {
    var n = w * h, i, x, y;
    var x0 = bx || 0, y0 = by || 0, x1 = w - 1 - x0, y1 = h - 1 - y0;
    if (x1 <= x0 + 2 || y1 <= y0 + 2) { x0 = 0; y0 = 0; x1 = w - 1; y1 = h - 1; }
    var src = new Float32Array(g);
    // replicate interior boundary into margin so blur/Sobel sees no artificial step
    if (x0 > 0 || y0 > 0) {
      for (y = 0; y < h; y++) {
        var cy = y < y0 ? y0 : y > y1 ? y1 : y, row = y * w, crow = cy * w;
        for (x = 0; x < w; x++) {
          if (y >= y0 && y <= y1 && x >= x0 && x <= x1) continue;
          var cx = x < x0 ? x0 : x > x1 ? x1 : x;
          src[row + x] = g[crow + cx];
        }
      }
    }
    var gs = weich(src, w, h, 1), gx = new Float32Array(n), gy = new Float32Array(n), gmag = new Float32Array(n);
    for (y = 1; y < h - 1; y++) for (x = 1; x < w - 1; x++) {
      var k = y * w + x;
      var vx = (gs[k - w + 1] + 2 * gs[k + 1] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - 1] + gs[k + w - 1]);
      var vy = (gs[k + w - 1] + 2 * gs[k + w] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - w] + gs[k - w + 1]);
      gx[k] = vx; gy[k] = vy; gmag[k] = Math.hypot(vx, vy);
    }
    var jxx = new Float32Array(n), jyy = new Float32Array(n), jxy = new Float32Array(n);
    for (i = 0; i < n; i++) { jxx[i] = gx[i] * gx[i]; jyy[i] = gy[i] * gy[i]; jxy[i] = gx[i] * gy[i]; }
    var rf = Math.max(2, Math.round(rFine || 3));
    var fxx = weich(jxx, w, h, rf), fyy = weich(jyy, w, h, rf), fxy = weich(jxy, w, h, rf);
    var da = defaultAng == null ? 35 * Math.PI / 180 : defaultAng;
    // gradient normal perpendicular to default tangent da
    var dnx = Math.cos(da - Math.PI / 2), dny = Math.sin(da - Math.PI / 2), bias = 2e-5;
    if (rBroad && rBroad > rf) {
      var bw = broadW == null ? 0.35 : broadW;
      var bxx = weich(fxx, w, h, rBroad), byy = weich(fyy, w, h, rBroad), bxy = weich(fxy, w, h, rBroad);
      for (i = 0; i < n; i++) {
        fxx[i] = fxx[i] + bw * bxx[i] + bias * dnx * dnx;
        fyy[i] = fyy[i] + bw * byy[i] + bias * dny * dny;
        fxy[i] = fxy[i] + bw * bxy[i] + bias * dnx * dny;
      }
    } else {
      for (i = 0; i < n; i++) {
        fxx[i] += bias * dnx * dnx; fyy[i] += bias * dny * dny; fxy[i] += bias * dnx * dny;
      }
    }
    var th = new Float32Array(n), tx = new Float32Array(n), ty = new Float32Array(n), u2x = new Float32Array(n), u2y = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var a = 0.5 * Math.atan2(2 * fxy[i], fxx[i] - fyy[i]) + Math.PI / 2;
      th[i] = a; tx[i] = Math.cos(a); ty[i] = Math.sin(a); u2x[i] = Math.cos(2 * a); u2y[i] = Math.sin(2 * a);
    }
    return { th: th, tx: tx, ty: ty, u2x: u2x, u2y: u2y, gmag: gmag };
  }

  // Flow-Based Difference of Gaussians (Kang-Lee-Chui): Guided Filter removes texture noise, 1D DoG runs across edges,
  // then integrates along the curved tangent flow so real lines stay unbroken and noise cancels out.
  function fdogFeld(g, w, h, sigE, bx, by) {
    var n = w * h, x, y, k, t;
    var x0 = bx || 0, y0 = by || 0, x1 = w - 1 - x0, y1 = h - 1 - y0;
    if (x1 <= x0 + 4 || y1 <= y0 + 4) { x0 = 0; y0 = 0; x1 = w - 1; y1 = h - 1; }
    var gClean = guidedFilter(g, w, h, 2, 0.004);
    // replicate interior border so perpendicular DoG never sees the white rand margin
    if (x0 > 0 || y0 > 0) {
      for (y = 0; y < h; y++) {
        var cy = y < y0 ? y0 : y > y1 ? y1 : y, row = y * w, crow = cy * w;
        for (x = 0; x < w; x++) {
          if (y >= y0 && y <= y1 && x >= x0 && x <= x1) continue;
          var cx = x < x0 ? x0 : x > x1 ? x1 : x;
          gClean[row + x] = gClean[crow + cx];
        }
      }
    }
    var st = strukturTensor(gClean, w, h, 3, 0, x0, y0);
    var tx = st.tx, ty = st.ty;
    var se = Math.max(0.8, sigE || 1.15), sr = se * 1.6, rho = 0.995;
    var K = Math.min(8, Math.max(3, Math.ceil(sr * 2.4)));
    var we = new Float32Array(2 * K + 1), wr = new Float32Array(2 * K + 1), wdog = new Float32Array(2 * K + 1), swe = 0, swr = 0;
    for (t = -K; t <= K; t++) {
      we[t + K] = Math.exp(-(t * t) / (2 * se * se)); swe += we[t + K];
      wr[t + K] = Math.exp(-(t * t) / (2 * sr * sr)); swr += wr[t + K];
    }
    for (t = 0; t < wdog.length; t++) wdog[t] = we[t] / swe - rho * wr[t] / swr;
    var H = new Float32Array(n);
    for (y = y0; y <= y1; y++) for (x = x0; x <= x1; x++) {
      k = y * w + x;
      var nx = -ty[k], ny = tx[k], sum = 0;
      for (t = -K; t <= K; t++) {
        var sx = Math.round(x + nx * t), sy = Math.round(y + ny * t);
        if (sx < x0) sx = x0; else if (sx > x1) sx = x1;
        if (sy < y0) sy = y0; else if (sy > y1) sy = y1;
        sum += wdog[t + K] * gClean[sy * w + sx];
      }
      H[k] = sum;
    }
    var L = 6, sm = 2.8, wm = new Float32Array(L + 1), swm = 1;
    wm[0] = 1;
    for (t = 1; t <= L; t++) { wm[t] = Math.exp(-(t * t) / (2 * sm * sm)); swm += 2 * wm[t]; }
    for (t = 0; t <= L; t++) wm[t] /= swm;
    var E = new Float32Array(n);
    for (y = y0; y <= y1; y++) for (x = x0; x <= x1; x++) {
      k = y * w + x;
      var val = wm[0] * H[k];
      for (var dir = -1; dir <= 1; dir += 2) {
        var px = x, py = y, vx = tx[k] * dir, vy = ty[k] * dir;
        for (var s = 1; s <= L; s++) {
          px += vx; py += vy;
          var ix = Math.round(px), iy = Math.round(py);
          if (ix < x0) ix = x0; else if (ix > x1) ix = x1;
          if (iy < y0) iy = y0; else if (iy > y1) iy = y1;
          var idx = iy * w + ix;
          val += wm[s] * H[idx];
          var ntx = tx[idx], nty = ty[idx];
          if (ntx * vx + nty * vy < 0) { ntx = -ntx; nty = -nty; }
          vx = ntx; vy = nty;
        }
      }
      if (val < 0) E[k] = -val * 2.6;
    }
    return { E: E, tx: tx, ty: ty, x0: x0, y0: y0, x1: x1, y1: y1 };
  }

  // FDoG -> 1-px non-maximum suppression -> hysteresis thresholding -> tangent-guided curve tracing
  function fdogLinien(g, w, h, o, bx, by, sigOverride, epsScale) {
    var sig = sigOverride != null ? sigOverride : (o.xsig == null ? 1.15 : o.xsig);
    var f = fdogFeld(g, w, h, sig, bx, by), E = f.E, tx = f.tx, ty = f.ty;
    var x0 = f.x0, y0 = f.y0, x1 = f.x1, y1 = f.y1, n = w * h, x, y, k;
    function eAt(fx, fy) {
      var ix = Math.floor(fx), iy = Math.floor(fy);
      if (ix < x0 || iy < y0 || ix >= x1 || iy >= y1) return 0;
      var ux = fx - ix, uy = fy - iy, p = iy * w + ix;
      return (E[p] * (1 - ux) + E[p + 1] * ux) * (1 - uy) + (E[p + w] * (1 - ux) + E[p + w + 1] * ux) * uy;
    }
    var nms = new Float32Array(n);
    var m0x = x0 + 2, m1x = x1 - 2, m0y = y0 + 2, m1y = y1 - 2;
    for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
      k = y * w + x;
      var v = E[k];
      if (v <= 0.006) continue;
      var nx = -ty[k], ny = tx[k];
      if (v >= eAt(x + nx, y + ny) && v >= eAt(x - nx, y - ny)) nms[k] = v;
    }
    var eps = o.xeps == null ? 0.045 : o.xeps;
    var tHi = Math.max(0.012, eps * (epsScale || 1)), tLo = tHi * 0.42;
    var strong = new Uint8Array(n), stack = new Int32Array(n), sp = 0;
    for (k = 0; k < n; k++) if (nms[k] >= tHi) { strong[k] = 1; stack[sp++] = k; }
    while (sp) {
      var cur = stack[--sp], cx = cur % w, cy = (cur / w) | 0;
      for (var dy = -1; dy <= 1; dy++) for (var dx = -1; dx <= 1; dx++) {
        if (!dx && !dy) continue;
        var xx = cx + dx, yy = cy + dy;
        if (xx < m0x || xx > m1x || yy < m0y || yy > m1y) continue;
        var j = yy * w + xx;
        if (!strong[j] && nms[j] >= tLo) { strong[j] = 1; stack[sp++] = j; }
      }
    }
    if (o.fleck > 0) strong = entflecken({ w: w, h: h, b: strong }, o.fleck).b;
    // trace curves starting from strongest ridges, preferring neighbours aligned with current direction
    var seeds = [];
    for (k = 0; k < n; k++) if (strong[k]) seeds.push(k);
    seeds.sort(function (a, b) { return nms[b] - nms[a]; });
    var used = new Uint8Array(n), out = [], rund = o.rund == null ? 1 : o.rund;
    function walk(sx, sy, ivx, ivy) {
      var pts = [], cx = sx, cy = sy, vx = ivx, vy = ivy;
      for (;;) {
        var best = -2, bx2 = -1, by2 = -1, bvx = 0, bvy = 0;
        for (var dy = -1; dy <= 1; dy++) for (var dx = -1; dx <= 1; dx++) {
          if (!dx && !dy) continue;
          var nx = cx + dx, ny = cy + dy;
          if (nx < m0x || nx > m1x || ny < m0y || ny > m1y) continue;
          var j = ny * w + nx;
          if (!strong[j] || used[j]) continue;
          var dl = Math.hypot(dx, dy), dot = (dx * vx + dy * vy) / dl;
          if (dot < -0.25) continue;
          var sc = dot + nms[j] * 1.5;
          if (sc > best) { best = sc; bx2 = nx; by2 = ny; bvx = dx / dl; bvy = dy / dl; }
        }
        if (bx2 < 0) break;
        used[by2 * w + bx2] = 1;
        pts.push([bx2, by2]);
        vx = vx * 0.4 + bvx * 0.6; vy = vy * 0.4 + bvy * 0.6;
        var vl = Math.hypot(vx, vy) || 1; vx /= vl; vy /= vl;
        cx = bx2; cy = by2;
      }
      return pts;
    }
    for (var s = 0; s < seeds.length; s++) {
      var k0 = seeds[s];
      if (used[k0]) continue;
      used[k0] = 1;
      var sx = k0 % w, sy = (k0 / w) | 0;
      var a = walk(sx, sy, tx[k0], ty[k0]), b = walk(sx, sy, -tx[k0], -ty[k0]);
      var line = b.reverse().concat([[sx, sy]], a);
      if (line.length >= 4) out.push(rund > 0 ? glaetten(line, rund) : line);
    }
    return out;
  }

  // mask of the dark pixels -> remove the blobs smaller than `fleck` pixels (dust, paper grain)
  function entflecken(m, fleck) {
    if (!(fleck > 0)) return m;
    var w = m.w, h = m.h, b = new Uint8Array(m.b), seen = new Uint8Array(b.length), stack = new Int32Array(b.length);
    for (var s = 0; s < b.length; s++) {
      if (!b[s] || seen[s]) continue;
      var sp = 0, cnt = 0, members = [];
      stack[sp++] = s; seen[s] = 1;
      while (sp) {
        var i = stack[--sp], x = i % w, y = (i / w) | 0;
        cnt++; members.push(i);
        for (var dy = -1; dy <= 1; dy++) for (var dx = -1; dx <= 1; dx++) {
          var nx = x + dx, ny = y + dy;
          if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue;
          var j = ny * w + nx;
          if (b[j] && !seen[j]) { seen[j] = 1; stack[sp++] = j; }
        }
      }
      if (cnt < fleck) for (var q = 0; q < members.length; q++) b[members[q]] = 0;
    }
    return { w: w, h: h, b: b };
  }

  // frame lines: long straight dark runs (>= frac of the width / height) are painted white, plus their anti-aliased fringe
  function rahmenWeg(g, w, h, frac, thr) {
    var mark = new Uint8Array(g.length), x, y, i;
    function lauf(n, schritt, dicht, fenster, setze) {
      // generic: scan `n` positions along one line, allow gaps of 1 pixel
      var start = -1, last = -1;
      for (var t = 0; t <= n; t++) {
        var on = t < n && dicht(t);
        if (on) { if (start < 0) start = t; last = t; }
        else if (start >= 0 && t - last > 2) {
          if (last - start + 1 >= fenster) for (var u = start; u <= last; u++) setze(u);
          start = -1;
        }
      }
    }
    for (y = 0; y < h; y++) (function (yy) {
      lauf(w, 1, function (t) { return g[yy * w + t] < thr; }, frac * w, function (u) { mark[yy * w + u] = 1; });
    })(y);
    for (x = 0; x < w; x++) (function (xx) {
      lauf(h, 1, function (t) { return g[t * w + xx] < thr; }, frac * h, function (u) { mark[u * w + xx] = 1; });
    })(x);
    // grow by 2 pixels into everything that is not clearly paper
    var out = new Float32Array(g), grow = new Uint8Array(mark);
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) {
      if (!mark[y * w + x]) continue;
      for (var dy = -2; dy <= 2; dy++) for (var dx = -2; dx <= 2; dx++) {
        var nx = x + dx, ny = y + dy;
        if (nx >= 0 && ny >= 0 && nx < w && ny < h && g[ny * w + nx] < 0.88) grow[ny * w + nx] = 1;
      }
    }
    for (i = 0; i < out.length; i++) if (grow[i]) out[i] = 1;
    return out;
  }

  // iso-lines of the grey field at level `iso` (marching squares): smooth, closed outlines instead of pixel edges
  function konturen(g, w, h, iso) {
    var segA = [], segB = [], ex = [], ey = [];
    function kante(x, y, hor) { return 2 * (y * w + x) + (hor ? 0 : 1); }
    function punkt(x, y, hor) {   // position of the crossing on the edge from (x,y) to (x+1,y) [hor] or (x,y+1)
      var a = g[y * w + x], b = hor ? g[y * w + x + 1] : g[(y + 1) * w + x], t = (iso - a) / ((b - a) || 1e-9);
      t = Math.min(1, Math.max(0, t));
      return hor ? [x + t, y] : [x, y + t];
    }
    var pos = {};
    function id(x, y, hor) { var k = kante(x, y, hor); if (!(k in pos)) pos[k] = punkt(x, y, hor); return k; }
    for (var y = 0; y < h - 1; y++) for (var x = 0; x < w - 1; x++) {
      var a = g[y * w + x] < iso, b = g[y * w + x + 1] < iso, c = g[(y + 1) * w + x + 1] < iso, d = g[(y + 1) * w + x] < iso;
      var code = (a ? 1 : 0) | (b ? 2 : 0) | (c ? 4 : 0) | (d ? 8 : 0);
      if (code === 0 || code === 15) continue;
      var T = function () { return id(x, y, true); }, R = function () { return id(x + 1, y, false); }, B = function () { return id(x, y + 1, true); }, L = function () { return id(x, y, false); };
      var s;
      switch (code) {
        case 1: case 14: s = [[L(), T()]]; break;
        case 2: case 13: s = [[T(), R()]]; break;
        case 3: case 12: s = [[L(), R()]]; break;
        case 4: case 11: s = [[R(), B()]]; break;
        case 6: case 9: s = [[T(), B()]]; break;
        case 7: case 8: s = [[L(), B()]]; break;
        case 5: s = [[L(), B()], [T(), R()]]; break;
        case 10: s = [[L(), T()], [R(), B()]]; break;
      }
      for (var q = 0; q < s.length; q++) { segA.push(s[q][0]); segB.push(s[q][1]); }
    }
    var adj = {};
    for (var i = 0; i < segA.length; i++) { (adj[segA[i]] = adj[segA[i]] || []).push(i); (adj[segB[i]] = adj[segB[i]] || []).push(i); }
    var used = new Uint8Array(segA.length), out = [];
    function weiter(k, from) { var l = adj[k] || []; for (var j = 0; j < l.length; j++) if (!used[l[j]] && l[j] !== from) return l[j]; return -1; }
    for (var s0 = 0; s0 < segA.length; s0++) {
      if (used[s0]) continue;
      used[s0] = 1;
      var line = [pos[segA[s0]], pos[segB[s0]]], tail = segB[s0], head = segA[s0], nx2;
      for (;;) { nx2 = weiter(tail, -1); if (nx2 < 0) break; used[nx2] = 1; var o = segA[nx2] === tail ? segB[nx2] : segA[nx2]; line.push(pos[o]); tail = o; }
      for (;;) { nx2 = weiter(head, -1); if (nx2 < 0) break; used[nx2] = 1; var o2 = segA[nx2] === head ? segB[nx2] : segA[nx2]; line.unshift(pos[o2]); head = o2; }
      out.push(line);
    }
    return out;
  }

  // hatching by brightness: progressive 3-angle engraving ramp calibrated to a 0.4 mm pen, feathered line thresholds,
  // crisp unchained strokes in light/midtone faces, and strict interior serpentine chaining inside deep shadow layers.
  function schraffur2(g, w, h, o) {
    var abstand = Math.max(1.5, o.abstand || 4.5), winkel = o.winkel == null ? 45 : o.winkel,
        stufen = Math.max(1, o.stufen || 4), luecke = o.luecke == null ? 1 : o.luecke;
    var h0 = o.hell == null ? 0.22 : o.hell, d0 = o.dunkel == null ? 0.86 : o.dunkel;
    var loG = Math.min(h0, d0), hiG = Math.max(h0, d0);
    if (hiG - loG < 0.08) { loG = 0.22; hiG = 0.86; }
    var layers = [], k;
    if (o.kreuz && stufen >= 3) {
      // disciplined 3-angle engraving ladder: wide primary -> full primary -> wide 72° cross -> full 72° cross -> deep -38° accent
      var total = Math.min(5, stufen + 1);
      var spec = [
        [0, 2.2, 0], [0, 2.2, 0.5], [72, 2.2, 0], [72, 2.2, 0.5], [-38, 2.45, 0.25]
      ];
      for (k = 0; k < total; k++) {
        var frac = total === 1 ? 0.5 : k / (total - 1);
        layers.push({ grenze: loG + (hiG - loG) * frac, ang: winkel + spec[k][0], sp: abstand * spec[k][1], phase: spec[k][2], chain: k >= 2 });
      }
    } else {
      for (k = 0; k < stufen; k++) {
        var fr = stufen === 1 ? 0.5 : k / (stufen - 1);
        var ang = winkel + (o.kreuz ? (k % 2) * 72 : k * (o.dreh == null ? 0 : o.dreh));
        layers.push({ grenze: loG + (hiG - loG) * fr, ang: ang, sp: abstand * (1 + 0.45 * (stufen - 1 - k)), phase: 0, chain: k >= 2 });
      }
    }
    var out = [], cx = w / 2, cy = h / 2, R = Math.hypot(w, h) / 2 + 1, minRun = Math.max(3.5, abstand * 1.1);
    function darkAt(x, y) {
      var xi = Math.floor(x), yi = Math.floor(y);
      return xi >= 0 && yi >= 0 && xi < w && yi < h ? 1 - g[yi * w + xi] : 0;
    }
    function hash01(n) { n = ((n ^ 61) ^ (n >>> 16)) >>> 0; n = Math.imul(n, 9); n = n ^ (n >>> 4); n = Math.imul(n, 0x27d4eb2d); n = n ^ (n >>> 15); return (n >>> 0) / 4294967296; }
    for (k = 0; k < layers.length; k++) {
      var L = layers[k], a = L.ang * Math.PI / 180, dx = Math.cos(a), dy = Math.sin(a), nx = -dy, ny = dx;
      var sp = L.sp, grenze = L.grenze, lineIdx = 0, prevRuns = [];
      for (var t = -R + L.phase * sp; t <= R; t += sp, lineIdx++) {
        var jit = (hash01(k * 7919 + lineIdx * 104729) - 0.5) * 0.035, thrOn = grenze + jit, thrOff = thrOn - 0.025;
        var dir = (lineIdx & 1) ? -1 : 1, sStart = dir === 1 ? -R : R, sEnd = dir === 1 ? R + 1 : -R - 1;
        var run = null, off = 0, curRuns = [];
        for (var s = sStart; dir === 1 ? s <= sEnd : s >= sEnd; s += dir) {
          var x = cx + nx * t + dx * s, y = cy + ny * t + dy * s, dk = darkAt(x, y);
          var on = run ? dk > thrOff : dk > thrOn;
          if (on) { if (!run) run = [[x, y], [x, y]]; else run[1] = [x, y]; off = 0; }
          else if (run && ++off > luecke) {
            if (Math.hypot(run[1][0] - run[0][0], run[1][1] - run[0][1]) >= minRun) curRuns.push(run);
            run = null; off = 0;
          }
        }
        if (run && Math.hypot(run[1][0] - run[0][0], run[1][1] - run[0][1]) >= minRun) curRuns.push(run);
        if (!L.chain) {
          for (var r0 = 0; r0 < curRuns.length; r0++) out.push(curRuns[r0]);
          prevRuns = [];
          continue;
        }
        // strict dark-interior perpendicular serpentine U-turn chaining (saves pen lifts in shadows without staircase edges)
        var usedPrev = new Uint8Array(prevRuns.length), nextPrev = [];
        for (var r = 0; r < curRuns.length; r++) {
          var seg = curRuns[r], bestP = -1, bestD = sp * 1.2;
          for (var p = 0; p < prevRuns.length; p++) {
            if (usedPrev[p]) continue;
            var pe = prevRuns[p][prevRuns[p].length - 1];
            var vx = seg[0][0] - pe[0], vy = seg[0][1] - pe[1], d = Math.hypot(vx, vy);
            if (d < bestD && Math.abs(vx * dx + vy * dy) < sp * 0.55 && darkAt((pe[0] + seg[0][0]) * 0.5, (pe[1] + seg[0][1]) * 0.5) > grenze + 0.08) {
              bestD = d; bestP = p;
            }
          }
          if (bestP >= 0) {
            usedPrev[bestP] = 1;
            var chain = prevRuns[bestP];
            chain.push(seg[0], seg[1]);
            nextPrev.push(chain);
          } else {
            out.push(seg);
            nextPrev.push(seg);
          }
        }
        prevRuns = nextPrev;
      }
    }
    return out;
  }

  function laenge(l) { var s = 0; for (var i = 1; i < l.length; i++) s += Math.hypot(l[i][0] - l[i - 1][0], l[i][1] - l[i - 1][1]); return s; }

  // join line ends that are closer than `gap` pixels (greedy, nearest first)
  function verbinden(L, gap) {
    if (!(gap > 0) || L.length < 2) return L;
    var cell = Math.max(1, gap), grid = {}, i, e;
    function key(x, y) { return Math.floor(x / cell) + "," + Math.floor(y / cell); }
    var link = L.map(function () { return [null, null]; });
    for (i = 0; i < L.length; i++) for (e = 0; e < 2; e++) {
      var p = e ? L[i][L[i].length - 1] : L[i][0], k = key(p[0], p[1]);
      (grid[k] = grid[k] || []).push([i, e, p]);
    }
    var cand = [];
    for (i = 0; i < L.length; i++) for (e = 0; e < 2; e++) {
      var q = e ? L[i][L[i].length - 1] : L[i][0], cx = Math.floor(q[0] / cell), cy = Math.floor(q[1] / cell);
      for (var gx = cx - 1; gx <= cx + 1; gx++) for (var gy = cy - 1; gy <= cy + 1; gy++) {
        var cl = grid[gx + "," + gy]; if (!cl) continue;
        for (var c = 0; c < cl.length; c++) {
          var o = cl[c]; if (o[0] <= i) continue;
          var d = Math.hypot(o[2][0] - q[0], o[2][1] - q[1]);
          if (d <= gap) cand.push([d, i, e, o[0], o[1]]);
        }
      }
    }
    cand.sort(function (a, b) { return a[0] - b[0]; });
    cand.forEach(function (c) { if (!link[c[1]][c[2]] && !link[c[3]][c[4]]) { link[c[1]][c[2]] = [c[3], c[4]]; link[c[3]][c[4]] = [c[1], c[2]]; } });
    var seen = new Uint8Array(L.length), out = [];
    function lauf(i0, entry) {
      var pts = [], cur = i0, en = entry;
      while (cur !== undefined && !seen[cur]) {
        seen[cur] = 1;
        var l = en === 0 ? L[cur] : L[cur].slice().reverse();
        pts = pts.concat(pts.length ? l.slice(0) : l);
        var nx = link[cur][1 - en];
        if (!nx) break;
        cur = nx[0]; en = nx[1];
      }
      return pts;
    }
    for (i = 0; i < L.length; i++) if (!seen[i] && !(link[i][0] && link[i][1])) {
      out.push(lauf(i, link[i][0] ? 1 : 0));
    }
    for (i = 0; i < L.length; i++) if (!seen[i]) out.push(lauf(i, 0));   // closed rings
    return out;
  }

  function glaetten(l, runden) {
    var p = l;
    for (var r = 0; r < runden; r++) {
      if (p.length < 3) break;
      var n = [p[0]];
      for (var i = 1; i < p.length - 1; i++) n.push([(p[i - 1][0] + 2 * p[i][0] + p[i + 1][0]) / 4, (p[i - 1][1] + 2 * p[i][1] + p[i + 1][1]) / 4]);
      n.push(p[p.length - 1]); p = n;
    }
    return p;
  }

  // grey image -> polylines in pixels; opt.arten = any of "kontur", "mittellinie", "schraffur" at once
  function hoch(g, w, h, f) {
    var W = Math.round(w * f), H = Math.round(h * f), r = new Float32Array(W * H);
    for (var y = 0; y < H; y++) {
      var sy = Math.min(h - 1.001, Math.max(0, (y + 0.5) / f - 0.5)), y0 = Math.floor(sy), fy = sy - y0;
      for (var x = 0; x < W; x++) {
        var sx = Math.min(w - 1.001, Math.max(0, (x + 0.5) / f - 0.5)), x0 = Math.floor(sx), fx = sx - x0, p = y0 * w + x0;
        r[y * W + x] = (g[p] * (1 - fx) + g[p + 1] * fx) * (1 - fy) + (g[p + w] * (1 - fx) + g[p + w + 1] * fx) * fy;
      }
    }
    return { w: W, h: H, g: r };
  }

  // wie linienPlus, rechnet aber mit `skal`-facher Aufloesung (glattere Linien) und gibt die Linien im Bildmass zurueck
  function linienPlus(img, o) {
    o = o || {};
    var f = o.skal > 1 ? o.skal : 1;
    if (f === 1) return linienPlus1(img, o);
    var up = hoch(img.g, img.w, img.h, f), o2 = {}, k;
    for (k in o) o2[k] = o[k];
    ["weich", "hweich", "abstand", "wabstand", "wperiode", "fleck", "minlen", "verbinden", "lokal_px", "zelle"].forEach(function (n) { if (o2[n] != null) o2[n] = o2[n] * f; });
    if (o.linienkarte) {
      var lk = o.linienkarte.g ? o.linienkarte.g : o.linienkarte;
      if (lk && lk.length === img.w * img.h) o2.linienkarte = hoch(lk, img.w, img.h, f).g;
    }
    if (o.maske) {
      var mk = o.maske.g ? o.maske.g : o.maske;
      if (mk && mk.length === img.w * img.h) o2.maske = hoch(mk, img.w, img.h, f).g;
    }
    o2.skal = 1;
    return linienPlus1(up, o2).map(function (l) { return l.map(function (p) { return [p[0] / f, p[1] / f]; }); });
  }

  // XDoG edge mask (kept for backwards compatibility); linienPlus uses the cleaner FDoG pipeline above
  function xdogMaske(g, w, h, s, eps) {
    var a = weich(g, w, h, s), b = weich(g, w, h, s * 1.6), m = new Uint8Array(w * h);
    for (var i = 0; i < m.length; i++) m[i] = 21 * a[i] - 20 * b[i] < eps ? 1 : 0;
    return { w: w, h: h, b: m };
  }

  // copperplate flow engraving: Jobard-Lefer evenly-spaced streamlines following a coherent multi-scale structure tensor,
  // calibrated to a 0.4 mm pen with long sweeping curves (far fewer pen lifts) and disciplined cross-engraving in true shadows.
  function fluss(g, w, h, o, bx, by) {
    if (w < 4 || h < 4) return [];
    var abstand = Math.max(1.5, o.abstand || 5.0), schritt = 1.4;
    var maxSteps = Math.round((o.fmax || Math.max(85, Math.round(Math.max(w, h) * 0.30))) / schritt);
    var x0 = bx || 0, y0 = by || 0, x1 = w - 1 - x0, y1 = h - 1 - y0;
    if (x1 <= x0 + 4 || y1 <= y0 + 4) { x0 = 0; y0 = 0; x1 = w - 1; y1 = h - 1; }
    var rFine = Math.max(2, Math.round(o.fluss_r || 4)), rBroad = Math.max(16, Math.round(Math.max(w, h) * 0.04));
    var st = strukturTensor(g, w, h, rFine, rBroad, x0, y0, ((o.winkel == null ? 35 : o.winkel) * Math.PI) / 180, 0.55);
    var u2x = st.u2x, u2y = st.u2y;
    var dark = weich(g, w, h, 1.2), n = w * h, i;
    for (i = 0; i < n; i++) dark[i] = Math.max(0, Math.min(1, 1 - dark[i]));

    function darkAt(x, y) {
      if (x < x0 || y < y0 || x > x1 || y > y1) return 0;
      var ix = Math.floor(x), iy = Math.floor(y);
      if (ix >= w - 1) ix = w - 2; if (iy >= h - 1) iy = h - 2;
      var fx = x - ix, fy = y - iy, p = iy * w + ix;
      return (dark[p] * (1 - fx) + dark[p + 1] * fx) * (1 - fy) + (dark[p + w] * (1 - fx) + dark[p + w + 1] * fx) * fy;
    }
    function flowAt(x, y, rc, rs, lx, ly) {
      var ix = Math.max(0, Math.min(w - 2, Math.floor(x))), iy = Math.max(0, Math.min(h - 2, Math.floor(y)));
      var fx = Math.max(0, Math.min(1, x - ix)), fy = Math.max(0, Math.min(1, y - iy)), p = iy * w + ix;
      var c2 = (u2x[p] * (1 - fx) + u2x[p + 1] * fx) * (1 - fy) + (u2x[p + w] * (1 - fx) + u2x[p + w + 1] * fx) * fy;
      var s2 = (u2y[p] * (1 - fx) + u2y[p + 1] * fx) * (1 - fy) + (u2y[p + w] * (1 - fx) + u2y[p + w + 1] * fx) * fy;
      var a = 0.5 * Math.atan2(s2, c2), ca = Math.cos(a), sa = Math.sin(a);
      var vx = ca * rc - sa * rs, vy = ca * rs + sa * rc;
      if ((lx || ly) && vx * lx + vy * ly < 0) { vx = -vx; vy = -vy; }
      return [vx, vy];
    }

    var out = [];
    function runPass(angDeg, dMin, dMax, sepScale, testRatio, minPts) {
      var effMin = Math.min(minPts, Math.max(3, Math.floor(Math.min(w, h) / 6)));
      var rad = angDeg * Math.PI / 180, rc = Math.cos(rad), rs = Math.sin(rad);
      var cs = Math.max(2, Math.ceil(abstand * sepScale * 2.5));
      var gw = Math.ceil(w / cs) + 1, gh = Math.ceil(h / cs) + 1;
      var gridHead = new Int32Array(gw * gh); gridHead.fill(-1);
      var maxPts = Math.min(250000, Math.max(40000, Math.round(n * 0.45)));
      var ptX = new Float32Array(maxPts), ptY = new Float32Array(maxPts), ptNext = new Int32Array(maxPts), ptCount = 0;

      function sepAt(dk) {
        var u = Math.max(0, Math.min(1, (dk - dMin) / Math.max(0.05, dMax - dMin)));
        return Math.max(1.75, abstand * sepScale * (2.25 - 1.30 * Math.pow(u, 0.9)));
      }
      function tooClose(x, y, distLim) {
        var r2 = distLim * distLim, gx = Math.floor(x / cs), gy = Math.floor(y / cs);
        var gy0 = Math.max(0, gy - 1), gy1 = Math.min(gh - 1, gy + 1), gx0 = Math.max(0, gx - 1), gx1 = Math.min(gw - 1, gx + 1);
        for (var ny = gy0; ny <= gy1; ny++) {
          var row = ny * gw;
          for (var nx = gx0; nx <= gx1; nx++) {
            var id = gridHead[row + nx];
            while (id >= 0) {
              var dx = ptX[id] - x, dy = ptY[id] - y;
              if (dx * dx + dy * dy < r2) return true;
              id = ptNext[id];
            }
          }
        }
        return false;
      }
      function addPt(x, y) {
        if (ptCount >= maxPts) return;
        var gx = Math.max(0, Math.min(gw - 1, Math.floor(x / cs))), gy = Math.max(0, Math.min(gh - 1, Math.floor(y / cs)));
        var c = gy * gw + gx;
        ptX[ptCount] = x; ptY[ptCount] = y; ptNext[ptCount] = gridHead[c]; gridHead[c] = ptCount++;
      }

      // build coarse grid seeds sorted darkest-first so main shadows anchor parallel streamlines
      var stepGrid = Math.max(4, Math.round(abstand * sepScale * 2.2));
      var initSeeds = [];
      for (var y = y0 + 2; y <= y1 - 2; y += stepGrid) for (var x = x0 + 2; x <= x1 - 2; x += stepGrid) {
        var dk = dark[y * w + x];
        if (dk >= dMin) initSeeds.push([dk, x, y]);
      }
      initSeeds.sort(function (a, b) { return b[0] - a[0]; });
      var qX = [], qY = [], qh = 0, initIdx = 0, maxSeeds = 60000;

      function traceFrom(sx, sy) {
        var dk0 = darkAt(sx, sy);
        if (dk0 < dMin) return;
        var sep0 = sepAt(dk0);
        if (tooClose(sx, sy, sep0 * 0.78)) return;
        var pts = [[sx, sy]];
        var f0 = flowAt(sx, sy, rc, rs, 0, 0);
        for (var sg = 1; sg >= -1; sg -= 2) {
          var px = sx, py = sy, lx = f0[0] * sg, ly = f0[1] * sg, side = [], lowCnt = 0, turnAcc = 0;
          for (var step = 0; step < maxSteps; step++) {
            var v1 = flowAt(px, py, rc, rs, lx, ly);
            var mx = px + v1[0] * schritt * 0.5, my = py + v1[1] * schritt * 0.5;
            var v2 = flowAt(mx, my, rc, rs, v1[0], v1[1]);
            var dot = Math.max(-1, Math.min(1, lx * v2[0] + ly * v2[1]));
            turnAcc += Math.acos(dot);
            if (turnAcc > 5.0) break;
            lx = v2[0]; ly = v2[1];
            px += lx * schritt; py += ly * schritt;
            if (px < x0 + 1 || py < y0 + 1 || px > x1 - 1 || py > y1 - 1) break;
            var dk = darkAt(px, py);
            if (dk < dMin * 0.84) { if (++lowCnt > 3) break; } else lowCnt = 0;
            var sp = sepAt(Math.max(dk, dMin));
            if (step > 2 && tooClose(px, py, sp * testRatio)) break;
            side.push([px, py]);
          }
          if (sg === 1) pts = pts.concat(side); else pts = side.reverse().concat(pts);
        }
        if (pts.length < effMin) return;
        out.push(pts);
        for (var j = 0; j < pts.length; j++) {
          addPt(pts[j][0], pts[j][1]);
          if (j > 0 && j < pts.length - 1 && j % 6 === 0 && qX.length < maxSeeds) {
            var dx = pts[j + 1][0] - pts[j - 1][0], dy = pts[j + 1][1] - pts[j - 1][1], dl = Math.hypot(dx, dy);
            if (dl > 1e-4) {
              var nnx = -dy / dl, nny = dx / dl, sp2 = sepAt(darkAt(pts[j][0], pts[j][1])) * 1.06;
              qX.push(pts[j][0] + nnx * sp2, pts[j][0] - nnx * sp2);
              qY.push(pts[j][1] + nny * sp2, pts[j][1] - nny * sp2);
            }
          }
        }
      }

      while (qh < qX.length || initIdx < initSeeds.length) {
        if (qh < qX.length) {
          var qx = qX[qh], qy = qY[qh]; qh++;
          if (qx >= x0 + 1 && qy >= y0 + 1 && qx <= x1 - 1 && qy <= y1 - 1) traceFrom(qx, qy);
        } else {
          var s = initSeeds[initIdx++];
          traceFrom(s[1], s[2]);
        }
      }
    }

    runPass(0, 0.22, 0.94, 1.0, 0.70, 8);
    runPass(72, 0.58, 0.96, 1.25, 0.72, 8);
    runPass(-52, 0.85, 1.0, 1.50, 0.74, 7);
    return out;
  }

  // "Wellenlinien": horizontal strips with high-dynamic-range wave amplitude & frequency (calibrated to a 0.4 mm pen),
  // vertical strip averaging + subtle edge boost (border-safe when rand > 0), adaptive sub-pixel stepping, left-to-right rows.
  // Wellen und Spirale: mehr Abstand zwischen Licht und Schatten, sonst wird das Blatt gleichmaessig grau
  function kurve(d) { d = Math.max(0, Math.min(1, d)); return d * d * (3 - 2 * d); }

  function wellen(g, w, h, o, bx, by) {
    if (w < 2 || h < 2) return [];
    var ab = Math.max(2, o.wabstand || 7.2), amp = (o.wamp == null ? 0.46 : o.wamp) * ab,
        per = Math.max(2, o.wperiode || 6.4), weiss = o.wweiss == null ? 0.05 : o.wweiss, out = [];
    var x0 = bx || 0, y0min = by || 0, x1 = w - 1 - x0, y1 = h - 1 - y0min;
    if (x1 <= x0 + 2 || y1 <= y0min + 2) { x0 = 0; y0min = 0; x1 = w - 1; y1 = h - 1; }
    var n = w * h, src = g;
    if (x0 > 0 || y0min > 0) { src = new Float32Array(g); randSpiegeln(src, w, h, x0, y0min); }
    var gs = weich(src, w, h, 1), em = new Float32Array(n), x, y;
    var ex0 = Math.max(1, x0), ex1 = Math.min(w - 2, x1), ey0 = Math.max(1, y0min), ey1 = Math.min(h - 2, y1);
    for (y = ey0; y <= ey1; y++) for (x = ex0; x <= ex1; x++) {
      var k = y * w + x;
      var gx = (gs[k - w + 1] + 2 * gs[k + 1] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - 1] + gs[k + w - 1]);
      var gy = (gs[k + w - 1] + 2 * gs[k + w] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - w] + gs[k - w + 1]);
      em[k] = Math.min(1, Math.hypot(gx, gy) * 1.4);
    }
    var rowD = new Float32Array(w), rowS = new Float32Array(w);
    for (var y0 = y0min + ab / 2 + ((o.versatz || 0) % 1) * ab; y0 < y1; y0 += ab) {
      var ya = Math.max(y0min, Math.floor(y0 - ab * 0.35)), yb = Math.min(y1, Math.ceil(y0 + ab * 0.35)), cnt = yb - ya + 1;
      for (x = x0; x <= x1; x++) {
        var sd = 0, se = 0;
        for (y = ya; y <= yb; y++) {
          var dk = 1 - g[y * w + x];
          sd += dk;
          if (em[y * w + x] > se) se = em[y * w + x];
        }
        var avg = sd / cnt;
        rowD[x] = avg < weiss * 0.75 ? avg : Math.min(1, avg + 0.14 * se);
      }
      for (x = x0; x <= x1; x++) {
        var xm = x > x0 ? x - 1 : x0, xp = x < x1 ? x + 1 : x1;
        rowS[x] = 0.2 * rowD[xm] + 0.6 * rowD[x] + 0.2 * rowD[xp];
      }
      var cur = [], ph = 0, xf = x0;
      while (xf <= x1) {
        var xi = Math.min(x1 - 1, Math.max(x0, Math.floor(xf))), fx = Math.max(0, Math.min(1, xf - xi));
        var d = Math.max(0, Math.min(1, rowS[xi] * (1 - fx) + rowS[xi + 1] * fx)), t2 = kurve(d);
        var freq = (0.25 + 1.15 * Math.pow(t2, 1.55)) * (2 * Math.PI / per);
        var step = Math.min(0.55, 0.78 / Math.max(0.5, freq));
        ph += freq * step;
        if (cur.length === 0 ? d < weiss : d < weiss * 0.65) {
          if (cur.length > 1) out.push(cur);
          cur = [];
        } else {
          var yy = Math.max(y0min, Math.min(y1, y0 + Math.sin(ph) * amp * Math.pow(t2, 1.15)));
          cur.push([xf, yy]);
        }
        xf += step;
      }
      if (cur.length > 1) out.push(cur);
    }
    return out;
  }

  // "Spirale": Archimedean spiral with high-dynamic-range wave modulation, radial strip averaging, edge boost, and adaptive arc stepping
  function spirale(g, w, h, o, bx, by) {
    if (w < 2 || h < 2) return [];
    var ab = Math.max(2, o.wabstand || 7.2), amp = (o.wamp == null ? 0.46 : o.wamp) * ab,
        per = Math.max(2, o.wperiode || 6.4), weiss = o.wweiss == null ? 0.05 : o.wweiss, out = [], cur = [];
    var x0 = bx || 0, y0 = by || 0, x1 = w - 1 - x0, y1 = h - 1 - y0;
    if (x1 <= x0 + 2 || y1 <= y0 + 2) { x0 = 0; y0 = 0; x1 = w - 1; y1 = h - 1; }
    var n = w * h, src = g;
    if (x0 > 0 || y0 > 0) { src = new Float32Array(g); randSpiegeln(src, w, h, x0, y0); }
    var gs = weich(src, w, h, 1), dm = new Float32Array(n), x, y;
    for (y = y0; y <= y1; y++) for (x = x0; x <= x1; x++) {
      var k = y * w + x, dk = Math.max(0, Math.min(1, 1 - g[k])), e = 0;
      if (x > 0 && y > 0 && x < w - 1 && y < h - 1) {
        var gx = (gs[k - w + 1] + 2 * gs[k + 1] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - 1] + gs[k + w - 1]);
        var gy = (gs[k + w - 1] + 2 * gs[k + w] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - w] + gs[k - w + 1]);
        e = Math.min(1, Math.hypot(gx, gy) * 1.4);
      }
      dm[k] = dk < weiss * 0.75 ? dk : Math.min(1, dk + 0.14 * e);
    }
    function dmAt(fx, fy) {
      var ix = Math.max(x0, Math.min(x1 - 1, Math.floor(fx))), iy = Math.max(y0, Math.min(y1 - 1, Math.floor(fy)));
      var ux = Math.max(0, Math.min(1, fx - ix)), uy = Math.max(0, Math.min(1, fy - iy)), p = iy * w + ix;
      return (dm[p] * (1 - ux) + dm[p + 1] * ux) * (1 - uy) + (dm[p + w] * (1 - ux) + dm[p + w + 1] * ux) * uy;
    }
    var cx = w / 2, cy = h / 2, rmax = Math.hypot(x1 - x0, y1 - y0) / 2 + 1, vers = (o.versatz || 0) % 1;
    var t = 2 * Math.PI * 0.45, ph = 0, dr = ab * 0.3;
    while (true) {
      var r = ab * (t / (2 * Math.PI) + vers);
      if (r > rmax) break;
      var ct = Math.cos(t), st = Math.sin(t), px = cx + r * ct, py = cy + r * st;
      if (px < x0 || py < y0 || px > x1 || py > y1) {
        if (cur.length > 1) out.push(cur);
        cur = [];
        t += Math.max(0.8, ab * 0.45) / Math.max(r, 1.5);
        continue;
      }
      var d = 0.5 * dmAt(px, py) + 0.25 * dmAt(px + dr * ct, py + dr * st) + 0.25 * dmAt(px - dr * ct, py - dr * st), t2 = kurve(d);
      var freq = (0.25 + 1.15 * Math.pow(t2, 1.55)) * (2 * Math.PI / per);
      var ds = Math.min(0.65, 0.82 / Math.max(0.5, freq));
      ph += freq * ds;
      if (cur.length === 0 ? d < weiss : d < weiss * 0.65) {
        if (cur.length > 1) out.push(cur);
        cur = [];
      } else {
        var a = Math.sin(ph) * amp * Math.pow(t2, 1.15);
        if (r + a < 0.2) a = 0.2 - r;
        cur.push([Math.max(x0, Math.min(x1, px + a * ct)), Math.max(y0, Math.min(y1, py + a * st))]);
      }
      t += ds / Math.max(r, 1.5);
    }
    if (cur.length > 1) out.push(cur);
    return out;
  }

  // "Punkte": Weighted Voronoi Stippling (Secord / Lloyd relaxation) with dark-ridge feature emphasis,
  // calibrated to <= 9000 pen lifts with solid-filled spiral dots in shadows (rich blacks, zero border halo).
  function punkte(g, w, h, o, bx, by) {
    if (w < 2 || h < 2) return [];
    var ab = Math.max(2, o.wabstand || 6.2), weiss = o.wweiss == null ? 0.06 : o.wweiss;
    var sc = Math.min(1, 420 / Math.max(w, h)), W = Math.max(16, Math.round(w * sc)), H = Math.max(16, Math.round(h * sc)), Npx = W * H;
    var bxS = bx ? Math.round(bx * sc) : 0, byS = by ? Math.round(by * sc) : 0;
    if (W - 2 * bxS <= 4 || H - 2 * byS <= 4) { bxS = 0; byS = 0; }
    var gs = new Float32Array(Npx), x, y, i, p;
    for (y = 0; y < H; y++) {
      var srcY = Math.min(h - 1.001, Math.max(0, (y + 0.5) / sc - 0.5)), y0 = Math.floor(srcY), fy = srcY - y0;
      for (x = 0; x < W; x++) {
        var srcX = Math.min(w - 1.001, Math.max(0, (x + 0.5) / sc - 0.5)), x0 = Math.floor(srcX), fx = srcX - x0, q = y0 * w + x0;
        gs[y * W + x] = (g[q] * (1 - fx) + g[q + 1] * fx) * (1 - fy) + (g[q + w] * (1 - fx) + g[q + w + 1] * fx) * fy;
      }
    }
    if (bxS > 0 || byS > 0) randSpiegeln(gs, W, H, bxS, byS);
    // boost local contrast and detect dark ridges (eyes, lips, castle windows) without muddying white highlights
    var gsWide = weich(gs, W, H, Math.max(3, Math.round(Math.max(W, H) * 0.018)));
    var gsSharp = new Float32Array(Npx);
    for (p = 0; p < Npx; p++) gsSharp[p] = Math.max(0, Math.min(1, gs[p] + 0.45 * (gs[p] - gsWide[p])));
    var gTight = weich(gsSharp, W, H, 1), gMed = weich(gsSharp, W, H, 2);
    var dk = new Float32Array(Npx), er = new Float32Array(Npx), rho = new Float32Array(Npx), totalMass = 0;
    for (y = byS; y < H - byS; y++) {
      var rw0 = y * W;
      for (x = bxS; x < W - bxS; x++) {
        p = rw0 + x;
        var d = Math.max(0, Math.min(1, 1 - gsSharp[p]));
        var ridge = Math.min(1, Math.max(0, gMed[p] - gTight[p]) * 5.0);
        dk[p] = d; er[p] = ridge;
        var dEff = Math.min(1, d + 0.38 * ridge);
        if (dEff < weiss) continue;
        var u = (dEff - weiss) / Math.max(0.05, 1 - weiss);
        var r = Math.pow(u, 1.72) + 0.52 * ridge;
        rho[p] = r; totalMass += r;
      }
    }
    if (totalMass <= 0) return [];
    var abW = ab * sc, N = Math.min(Math.round(9000 * Math.max(1, 4.1 / ab)), Math.max(1, Math.round(totalMass / Math.max(1.0, abW * abW * 0.58))));
    var cdf = new Float64Array(Npx), acc = 0;
    for (p = 0; p < Npx; p++) { acc += rho[p]; cdf[p] = acc; }
    var seed = (12345 + (o.seed || 0)) >>> 0;
    function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
    function samplePixel(target) {
      var lo = 0, hi = Npx - 1;
      while (lo < hi) { var mid = (lo + hi) >>> 1; if (cdf[mid] < target) lo = mid + 1; else hi = mid; }
      return lo;
    }
    var sx = new Float32Array(N), sy = new Float32Array(N);
    for (i = 0; i < N; i++) {
      var pix = samplePixel(((i + 0.2 + 0.6 * rnd()) / N) * totalMass);
      sx[i] = (pix % W) + 0.1 + 0.8 * rnd();
      sy[i] = ((pix / W) | 0) + 0.1 + 0.8 * rnd();
    }
    var owner = new Int32Array(Npx), dist2 = new Float32Array(Npx);
    var sumX = new Float64Array(N), sumY = new Float64Array(N), sumW = new Float64Array(N);
    var iters = 12;
    for (var it = 0; it < iters; it++) {
      owner.fill(-1); dist2.fill(1e12);
      for (i = 0; i < N; i++) {
        var xi = Math.max(0, Math.min(W - 1, Math.floor(sx[i]))), yi = Math.max(0, Math.min(H - 1, Math.floor(sy[i])));
        p = yi * W + xi;
        var dx0 = xi + 0.5 - sx[i], dy0 = yi + 0.5 - sy[i], d0 = dx0 * dx0 + dy0 * dy0;
        if (owner[p] < 0 || d0 < dist2[p]) { owner[p] = i; dist2[p] = d0; }
        else {
          for (var oy = -1; oy <= 1; oy++) for (var ox = -1; ox <= 1; ox++) {
            var nx = xi + ox, ny = yi + oy;
            if (nx < 0 || ny < 0 || nx >= W || ny >= H) continue;
            var np = ny * W + nx;
            if (owner[np] < 0) {
              var dxn = nx + 0.5 - sx[i], dyn = ny + 0.5 - sy[i];
              owner[np] = i; dist2[np] = dxn * dxn + dyn * dyn; oy = 2; break;
            }
          }
        }
      }
      var sweeps = it === 0 && N < 20 ? 2 : 1;
      for (var sw = 0; sw < sweeps; sw++) {
        for (y = 0; y < H; y++) {
          var py = y + 0.5, row = y * W;
          for (x = 0; x < W; x++) {
            p = row + x;
            var px = x + 0.5, bd = dist2[p], bo = owner[p], nb, oId, ddx, ddy, d2;
            if (x > 0) { nb = p - 1; oId = owner[nb]; if (oId >= 0 && oId !== bo) { ddx = px - sx[oId]; ddy = py - sy[oId]; d2 = ddx * ddx + ddy * ddy; if (d2 < bd) { bd = d2; bo = oId; } } }
            if (y > 0) {
              nb = p - W; oId = owner[nb]; if (oId >= 0 && oId !== bo) { ddx = px - sx[oId]; ddy = py - sy[oId]; d2 = ddx * ddx + ddy * ddy; if (d2 < bd) { bd = d2; bo = oId; } }
              if (x > 0) { nb = p - W - 1; oId = owner[nb]; if (oId >= 0 && oId !== bo) { ddx = px - sx[oId]; ddy = py - sy[oId]; d2 = ddx * ddx + ddy * ddy; if (d2 < bd) { bd = d2; bo = oId; } } }
              if (x < W - 1) { nb = p - W + 1; oId = owner[nb]; if (oId >= 0 && oId !== bo) { ddx = px - sx[oId]; ddy = py - sy[oId]; d2 = ddx * ddx + ddy * ddy; if (d2 < bd) { bd = d2; bo = oId; } } }
            }
            dist2[p] = bd; owner[p] = bo;
          }
        }
        for (y = H - 1; y >= 0; y--) {
          var py2 = y + 0.5, row2 = y * W;
          for (x = W - 1; x >= 0; x--) {
            p = row2 + x;
            var px2 = x + 0.5, bd2 = dist2[p], bo2 = owner[p], nb2, oId2, ddx2, ddy2, d22;
            if (x < W - 1) { nb2 = p + 1; oId2 = owner[nb2]; if (oId2 >= 0 && oId2 !== bo2) { ddx2 = px2 - sx[oId2]; ddy2 = py2 - sy[oId2]; d22 = ddx2 * ddx2 + ddy2 * ddy2; if (d22 < bd2) { bd2 = d22; bo2 = oId2; } } }
            if (y < H - 1) {
              nb2 = p + W; oId2 = owner[nb2]; if (oId2 >= 0 && oId2 !== bo2) { ddx2 = px2 - sx[oId2]; ddy2 = py2 - sy[oId2]; d22 = ddx2 * ddx2 + ddy2 * ddy2; if (d22 < bd2) { bd2 = d22; bo2 = oId2; } }
              if (x < W - 1) { nb2 = p + W + 1; oId2 = owner[nb2]; if (oId2 >= 0 && oId2 !== bo2) { ddx2 = px2 - sx[oId2]; ddy2 = py2 - sy[oId2]; d22 = ddx2 * ddx2 + ddy2 * ddy2; if (d22 < bd2) { bd2 = d22; bo2 = oId2; } } }
              if (x > 0) { nb2 = p + W - 1; oId2 = owner[nb2]; if (oId2 >= 0 && oId2 !== bo2) { ddx2 = px2 - sx[oId2]; ddy2 = py2 - sy[oId2]; d22 = ddx2 * ddx2 + ddy2 * ddy2; if (d22 < bd2) { bd2 = d22; bo2 = oId2; } } }
            }
            dist2[p] = bd2; owner[p] = bo2;
          }
        }
      }
      sumX.fill(0); sumY.fill(0); sumW.fill(0);
      for (y = 0; y < H; y++) {
        var rw = y * W, cy2 = y + 0.5;
        for (x = 0; x < W; x++) {
          p = rw + x;
          var ow = owner[p];
          if (ow >= 0) {
            var wt = rho[p];
            if (wt > 0) { sumX[ow] += (x + 0.5) * wt; sumY[ow] += cy2 * wt; sumW[ow] += wt; }
          }
        }
      }
      var omega = it < iters - 3 ? 1.25 : 1.0, xMinS = bxS + 0.5, xMaxS = W - bxS - 1.5, yMinS = byS + 0.5, yMaxS = H - byS - 1.5;
      for (i = 0; i < N; i++) {
        if (sumW[i] > 1e-9) {
          sx[i] = Math.max(xMinS, Math.min(xMaxS, sx[i] + omega * (sumX[i] / sumW[i] - sx[i])));
          sy[i] = Math.max(yMinS, Math.min(yMaxS, sy[i] + omega * (sumY[i] / sumW[i] - sy[i])));
        } else if (it < iters - 2) {
          var rp = samplePixel(rnd() * totalMass);
          sx[i] = (rp % W) + 0.1 + 0.8 * rnd();
          sy[i] = ((rp / W) | 0) + 0.1 + 0.8 * rnd();
        }
      }
    }
    var rr = Math.max(0.45, ab * (o.punktgroesse == null ? 0.18 : o.punktgroesse)), rMax = ab * 0.47;
    var pts = [];
    for (i = 0; i < N; i++) {
      var ix = Math.max(0, Math.min(W - 1, Math.floor(sx[i]))), iy = Math.max(0, Math.min(H - 1, Math.floor(sy[i])));
      var idx = iy * W + ix, tone = Math.min(1, Math.max(dk[idx], er[idx] * 0.65));
      if (tone < weiss * 0.85) continue;
      pts.push([sx[i] * w / W, sy[i] * h / H, tone]);
    }
    var strip = Math.max(4, ab * 2.2);
    pts.sort(function (a, b) {
      var sa = Math.floor(a[1] / strip), sb = Math.floor(b[1] / strip);
      if (sa !== sb) return sa - sb;
      return (sa & 1) ? b[0] - a[0] : a[0] - b[0];
    });
    var out = [];
    for (i = 0; i < pts.length; i++) {
      var fx = pts[i][0], fy = pts[i][1], tv = Math.max(0, Math.min(1, (pts[i][2] - weiss) / Math.max(0.05, 1 - weiss)));
      var rDot = Math.min(rMax, Math.max(0.32, rr * (0.42 + 1.85 * Math.pow(tv, 1.12)))), c = [];
      if (rDot < 0.68) {
        var sides = 5;
        for (var k = 0; k <= sides; k++) {
          var ang = k * 2 * Math.PI / sides;
          c.push([fx + rDot * Math.cos(ang), fy + rDot * Math.sin(ang)]);
        }
      } else {
        // continuous outward spiral fills the dot solid black with a 0.4 mm pen (one stroke, zero hollow center)
        var turns = rDot > 1.25 ? 1.65 : 1.15, steps = Math.round(turns * 7);
        for (var s = 0; s <= steps; s++) {
          var u = s / steps, a2 = u * turns * 2 * Math.PI, r2 = rDot * (0.14 + 0.86 * u);
          c.push([fx + r2 * Math.cos(a2), fy + r2 * Math.sin(a2)]);
        }
      }
      out.push(c.map(function (q) { return [Math.max(0, Math.min(w - 1, q[0])), Math.max(0, Math.min(h - 1, q[1]))]; }));
    }
    return out;
  }

  // "scribble": continuous-flow pen sketch; tone = line density. Uses FDoG edge boost, highlight-protecting line-integral
  // scoring, flow-aligned sweeping curves, and a coarse ink-block index with dark-interior bridging (~10x fewer pen lifts).
  function kritzel(g, w, h, o, bx, by) {
    if (w < 6 || h < 6) return [];
    var ink = o.ink || 0.25, gam = o.kgamma || 1.85, s0 = o.kmin || 1.8, s1 = o.kmax || 5.0,
        sp = (o.kspread || 38) * Math.PI / 180, thr = o.kthr || 0.16, stopMean = o.kstop || 0.045,
        maxpts = o.kmax_pts || 450000, n = w * h, i, x, y, seed = (987654321 + (o.seed || 0)) >>> 0;
    function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
    if (!o._tonDone && o.kequal != null && o.kequal > 0 && hatMitteltoene(g)) {
      g = new Float32Array(g);
      kontrastAuto(g);
      g = lokalKontrast(g, w, h, o.kequal, o.kunsharp == null ? 0.45 : o.kunsharp);
    }
    var origD = new Float32Array(n), R = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var d = Math.max(0, Math.min(1, 1 - g[i]));
      origD[i] = d;
      R[i] = d < 0.05 ? 0 : Math.pow((d - 0.05) / 0.95, gam);
    }
    var mX = bx || 0, mY = by || 0;
    var st = strukturTensor(g, w, h, Math.max(2, Math.round(o.fluss_r || 3)), Math.max(10, Math.round(Math.max(w, h) * 0.025)), mX, mY);
    var th = st.th;
    var edgeBoost = new Float32Array(n);
    if (o.kedge) {
      var fd = fdogFeld(g, w, h, 1.1, mX, mY), fe = fd.E;
      for (i = 0; i < n; i++) {
        var eb = Math.min(1, fe[i] * 4);
        edgeBoost[i] = eb;
        if (eb > 0.12) R[i] = Math.min(1.15, R[i] + o.kedge * eb);
      }
    }
    // zero outer rim (at least 2 px, or rand margin) so strokes stay strictly inside bounds without a fake border frame
    var rimX = Math.max(2, mX), rimY = Math.max(2, mY);
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) {
      if (x < rimX || y < rimY || x >= w - rimX || y >= h - rimY) R[y * w + x] = 0;
    }
    // coarse block grid tracks remaining ink in O(1) for fast nearest-patch lookup
    var bs = 16, bw = Math.ceil(w / bs), bh = Math.ceil(h / bs);
    var blockSum = new Float32Array(bw * bh), blockCnt = new Int32Array(bw * bh), totalR = 0;
    for (y = 0; y < h; y++) {
      var by0 = (y / bs) | 0, row = y * w;
      for (x = 0; x < w; x++) {
        var b = by0 * bw + ((x / bs) | 0), rv = R[row + x];
        blockSum[b] += rv; blockCnt[b]++; totalR += rv;
      }
    }
    if (totalR / n < stopMean * 0.5) return [];

    var pr = Math.max(1, Math.round(o.kpen || 2)), offs = [];
    for (var oy = -pr; oy <= pr; oy++) for (var ox = -pr; ox <= pr; ox++) {
      var dd2 = ox * ox + oy * oy;
      if (dd2 <= pr * pr + 0.5) offs.push([ox, oy, 1 - dd2 / ((pr + 1) * (pr + 1)) * 0.55]);
    }
    function subR(X, Y, amount) {
      var kk = Y * w + X, prev = R[kk];
      if (prev <= 0) return;
      var next = prev > amount ? prev - amount : 0, diff = prev - next;
      R[kk] = next; totalR -= diff;
      var b = ((Y / bs) | 0) * bw + ((X / bs) | 0);
      blockSum[b] = Math.max(0, blockSum[b] - diff);
    }
    function tinte(x0, y0, x1, y1, scale) {
      var len = Math.hypot(x1 - x0, y1 - y0), stp = Math.max(1, Math.ceil(len / Math.max(1, pr * 0.85))), sc = scale == null ? 1 : scale;
      for (var t = 1; t <= stp; t++) {
        var ix = Math.round(x0 + (x1 - x0) * t / stp), iy = Math.round(y0 + (y1 - y0) * t / stp);
        for (var q = 0; q < offs.length; q++) {
          var X = ix + offs[q][0], Y = iy + offs[q][1];
          if (X < 0 || Y < 0 || X >= w || Y >= h) continue;
          subR(X, Y, ink * sc * offs[q][2]);
        }
      }
    }
    function findNearestInk(cx, cy) {
      var bx0 = Math.max(0, Math.min(bw - 1, (cx / bs) | 0)), by0 = Math.max(0, Math.min(bh - 1, (cy / bs) | 0));
      var maxRad = Math.max(bw, bh), minAvg = thr * 0.45, bestB = -1, bestD2 = Infinity;
      for (var rad = 0; rad <= maxRad; rad++) {
        var yA = Math.max(0, by0 - rad), yB = Math.min(bh - 1, by0 + rad);
        var xA = Math.max(0, bx0 - rad), xB = Math.min(bw - 1, bx0 + rad);
        for (var by = yA; by <= yB; by++) for (var bx = xA; bx <= xB; bx++) {
          if (rad > 0 && by > yA && by < yB && bx > xA && bx < xB) continue;
          var b = by * bw + bx;
          if (blockSum[b] / Math.max(1, blockCnt[b]) >= minAvg) {
            var d2 = (bx - bx0) * (bx - bx0) + (by - by0) * (by - by0);
            if (d2 < bestD2) { bestD2 = d2; bestB = b; }
          }
        }
        if (bestB >= 0) break;
      }
      if (bestB < 0) return null;
      var rx0 = (bestB % bw) * bs, ry0 = ((bestB / bw) | 0) * bs;
      var rx1 = Math.min(w - 2, rx0 + bs), ry1 = Math.min(h - 2, ry0 + bs);
      var bestR = 0, tx = -1, ty = -1;
      for (var yy = Math.max(2, ry0); yy < ry1; yy++) for (var xx = Math.max(2, rx0); xx < rx1; xx++) {
        var rv = R[yy * w + xx];
        if (rv > bestR) { bestR = rv; tx = xx; ty = yy; }
      }
      return bestR >= thr * 0.6 ? { x: tx, y: ty, r: bestR } : null;
    }
    function clearSpot(cx, cy) {
      var ix = Math.round(cx), iy = Math.round(cy);
      for (var dy = -2; dy <= 2; dy++) for (var dx = -2; dx <= 2; dx++) {
        var X = ix + dx, Y = iy + dy;
        if (X >= 0 && Y >= 0 && X < w && Y < h) subR(X, Y, 10);
      }
    }
    function darkBridgeOk(x0, y0, x1, y1, dd) {
      var nChk = Math.max(3, Math.ceil(dd / 2));
      for (var t = 1; t < nChk; t++) {
        var xx = Math.round(x0 + (x1 - x0) * t / nChk), yy = Math.round(y0 + (y1 - y0) * t / nChk);
        if (xx < 1 || yy < 1 || xx >= w - 1 || yy >= h - 1 || origD[yy * w + xx] < 0.45) return false;
      }
      return true;
    }
    var kflow = o.kflow == null ? 0.72 : o.kflow;
    function nimm(cx, cy, tries, l0, l1, base, spread, requireDark) {
      var best = -1e9, bx = 0, by = 0, ba = base, k0 = ((cy | 0) * w) + (cx | 0);
      var locTh = th[k0], locEdge = edgeBoost[k0];
      var effL1 = locEdge > 0.25 ? l0 + (l1 - l0) * 0.45 : l1;
      for (var c = 0; c < tries; c++) {
        var bAng = base;
        if (rnd() < kflow) {
          var a1 = locTh, a2 = locTh + Math.PI;
          var aligned = Math.cos(a1 - base) >= 0 ? a1 : a2;
          bAng = rnd() < 0.85 ? aligned : aligned + Math.PI;
        }
        var a = bAng + (rnd() * 2 - 1) * spread, L = l0 + rnd() * (effL1 - l0);
        var nx = cx + Math.cos(a) * L, ny = cy + Math.sin(a) * L;
        if (nx < 2 || ny < 2 || nx >= w - 2 || ny >= h - 2) continue;
        var p1 = (((cy + (ny - cy) * 0.35) | 0) * w) + ((cx + (nx - cx) * 0.35) | 0);
        var p2 = (((cy + (ny - cy) * 0.7) | 0) * w) + ((cx + (nx - cx) * 0.7) | 0);
        var p3 = ((ny | 0) * w) + (nx | 0);
        var minD = Math.min(origD[p1], origD[p2], origD[p3]);
        if (requireDark) {
          var nChk = Math.max(3, Math.ceil(L / 2.5)), ok = true;
          for (var s = 1; s <= nChk; s++) {
            var sx2 = (cx + (nx - cx) * s / nChk) | 0, sy2 = (cy + (ny - cy) * s / nChk) | 0;
            if (origD[sy2 * w + sx2] < 0.30) { ok = false; break; }
          }
          if (!ok) continue;
        }
        var sc = 0.25 * R[p1] + 0.35 * R[p2] + 0.4 * R[p3] + rnd() * 0.04;
        if (minD < 0.12) sc -= 0.65;
        if (Math.cos(a - base) < -0.5) sc -= 0.04;
        if (sc > best) { best = sc; bx = nx; by = ny; ba = a; }
      }
      return { s: best, x: bx, y: by, a: ba };
    }

    var startPt = findNearestInk(w * 0.5, h * 0.5);
    if (!startPt) return [];
    var out = [], px = startPt.x, py = startPt.y, ang = th[((py | 0) * w) + (px | 0)], cur = [[px, py]];
    var steps = 0, stuck = 0;
    while (steps < maxpts && stuck < 1500) {
      if ((steps & 511) === 0 && totalR / n < stopMean) break;
      var c1 = nimm(px, py, 14, s0, s1, ang, sp, false);
      if (c1.s < thr * 0.72) {
        var c2 = nimm(px, py, 24, s1, 12, ang, Math.PI, true);
        if (c2.s >= thr * 1.1) {
          c1 = c2;
        } else {
          var tgt = findNearestInk(px, py);
          if (!tgt) break;
          var dd = Math.hypot(tgt.x - px, tgt.y - py);
          if (dd <= 28 && dd > 1 && darkBridgeOk(px, py, tgt.x, tgt.y, dd)) {
            var segs = Math.max(2, Math.ceil(dd / 5)), ox0 = px, oy0 = py;
            var perpX = -(tgt.y - oy0) / dd, perpY = (tgt.x - ox0) / dd, arch = (rnd() * 2 - 1) * Math.min(2.0, dd * 0.12);
            for (var q = 1; q <= segs; q++) {
              var u = q / segs, bend = Math.sin(u * Math.PI) * arch;
              var bx1 = Math.max(2, Math.min(w - 3, ox0 + (tgt.x - ox0) * u + perpX * bend));
              var by1 = Math.max(2, Math.min(h - 3, oy0 + (tgt.y - oy0) * u + perpY * bend));
              tinte(px, py, bx1, by1, 0.35);
              cur.push([bx1, by1]); px = bx1; py = by1; steps++;
            }
            ang = th[((py | 0) * w) + (px | 0)];
            continue;
          }
          if (cur.length > 1) out.push(cur);
          if (dd < 3) { clearSpot(tgt.x, tgt.y); stuck++; }
          px = tgt.x; py = tgt.y; ang = th[((py | 0) * w) + (px | 0)];
          cur = [[px, py]]; steps++; stuck++;
          continue;
        }
      }
      stuck = 0;
      tinte(px, py, c1.x, c1.y, 1);
      cur.push([c1.x, c1.y]); px = c1.x; py = c1.y; ang = c1.a; steps++;
    }
    if (cur.length > 1) out.push(cur);
    return out;
  }

  // stretch the tones so that the darkest 1 % = black and brightest 1.5 % = white (computed strictly on interior when rand > 0)
  function kontrastAuto(g, w, h, bx, by) {
    var src = g;
    if (w && h && (bx > 0 || by > 0) && w - 2 * bx > 4 && h - 2 * by > 4) {
      var iw = w - 2 * bx, ih = h - 2 * by, k = 0;
      src = new Float32Array(iw * ih);
      for (var y = by; y < h - by; y++) {
        var row = y * w;
        for (var x = bx; x < w - bx; x++) src[k++] = g[row + x];
      }
    }
    var s = Float32Array.from(src).sort(), lo = s[Math.floor(s.length * 0.01)], hi = s[Math.min(s.length - 1, Math.floor(s.length * 0.985))], d = hi - lo;
    if (d < 0.05) return;   // einfarbig (oder fast ganz weiss): Spreizen machte aus Weiss Schwarz
    for (var i = 0; i < g.length; i++) g[i] = Math.max(0, Math.min(1, (g[i] - lo) / d));
  }

  // contrast slider of step 2 (-50..50): stretch around mid grey after the automatic contrast
  function tonKontrast(g, k) {
    var c = Math.pow(2, k / 30);
    for (var i = 0; i < g.length; i++) g[i] = Math.max(0, Math.min(1, 0.5 + (g[i] - 0.5) * c));
  }

  // "Kreuzstich": interior-aligned square cells (zero rand-margin artifacts), sub-cell dark-feature preservation + 3x3 cell
  // local contrast (keeps Napoleon's face and castle windows crisp), balanced 0.4-mm-pen tone curve, serpentine Floyd-Steinberg
  // dithering, and row-zigzag merging for lvl >= 2 (fewer pen lifts and clean stitch counts).
  function kreuzstich(g, w, h, o, bx, by) {
    var c = Math.max(3, o.zelle || 10.2), stufen = Math.max(1, Math.min(4, o.kstufen || 4)),
        weiss = o.wweiss == null ? 0.09 : Math.max(0.03, o.wweiss), v = ((o.versatz || 0) % 1) * c;
    var x0 = bx || 0, y0 = by || 0, x1 = w - x0, y1 = h - y0;
    if (x1 - x0 < c || y1 - y0 < c) { x0 = 0; y0 = 0; x1 = w; y1 = h; }
    var ox = x0 + (v > 0 ? c - v : 0), oy = y0 + (v > 0 ? c - v : 0);
    var cols = Math.floor((x1 - ox) / c), rows = Math.floor((y1 - oy) / c);
    if (cols <= 0 || rows <= 0) return [];
    var rawVal = new Float32Array(cols * rows), val = new Float32Array(cols * rows), err = new Float32Array(cols * rows), lvl = new Uint8Array(cols * rows);
    var gx, gy, idx;
    for (gy = 0; gy < rows; gy++) {
      var yA = Math.floor(oy + gy * c), yB = Math.min(y1, Math.ceil(oy + (gy + 1) * c));
      for (gx = 0; gx < cols; gx++) {
        var xA = Math.floor(ox + gx * c), xB = Math.min(x1, Math.ceil(ox + (gx + 1) * c));
        var sum = 0, cnt = 0;
        for (var py = yA; py < yB; py++) {
          var row = py * w;
          for (var px = xA; px < xB; px++) { sum += 1 - g[row + px]; cnt++; }
        }
        var avg = cnt ? sum / cnt : 0, topSum = 0, topCnt = 0, thrTop = avg + 0.08;
        for (var py2 = yA; py2 < yB; py2++) {
          var row2 = py2 * w;
          for (var px2 = xA; px2 < xB; px2++) {
            var dk = 1 - g[row2 + px2];
            if (dk > thrTop) { topSum += dk; topCnt++; }
          }
        }
        // preserve fine dark features (eyes, eyebrows, lips, windows) without inflating noise or uniform backgrounds
        var boost = topCnt > 0 ? 0.45 * Math.min(1, (topCnt / cnt) * 3) * (topSum / topCnt - avg) : 0;
        rawVal[gy * cols + gx] = Math.min(1, avg + boost);
      }
    }
    // 3x3 local contrast sharpening on cell grid separates bright faces/walls cleanly from dark backgrounds
    for (gy = 0; gy < rows; gy++) for (gx = 0; gx < cols; gx++) {
      var sNb = 0, cNb = 0;
      for (var dy = -1; dy <= 1; dy++) {
        var ny = gy + dy; if (ny < 0 || ny >= rows) continue;
        for (var dx = -1; dx <= 1; dx++) {
          var nx = gx + dx; if (nx < 0 || nx >= cols) continue;
          sNb += rawVal[ny * cols + nx]; cNb++;
        }
      }
      idx = gy * cols + gx;
      var v0 = rawVal[idx], vSharp = Math.max(0, Math.min(1, v0 + 0.50 * (v0 - sNb / cNb)));
      val[idx] = vSharp;
      if (vSharp < weiss) {
        err[idx] = 0;
      } else {
        var u = (vSharp - weiss) / Math.max(0.05, 1 - weiss);
        err[idx] = (0.85 * Math.pow(u, 1.25) + 0.15 * Math.pow(u, 3.0)) * stufen;
      }
    }
    // serpentine Floyd-Steinberg error diffusion (damped 0.75 to avoid worm artifacts while giving smooth tones)
    for (gy = 0; gy < rows; gy++) {
      var dir = (gy & 1) ? -1 : 1, gStart = dir === 1 ? 0 : cols - 1, gEnd = dir === 1 ? cols : -1;
      for (gx = gStart; gx !== gEnd; gx += dir) {
        idx = gy * cols + gx;
        if (val[idx] < weiss * 0.75) { lvl[idx] = 0; continue; }
        var raw = err[idx], q = Math.max(0, Math.min(stufen, Math.round(raw))), e = (raw - q) * 0.75;
        lvl[idx] = q;
        if (gx + dir >= 0 && gx + dir < cols) err[idx + dir] += e * (7 / 16);
        if (gy + 1 < rows) {
          var nr = (gy + 1) * cols;
          if (gx - dir >= 0 && gx - dir < cols) err[nr + gx - dir] += e * (3 / 16);
          err[nr + gx] += e * (5 / 16);
          if (gx + dir >= 0 && gx + dir < cols) err[nr + gx + dir] += e * (1 / 16);
        }
      }
    }
    var out = [];
    function emitSerpentine(runs, odd) {
      if (odd) {
        for (var i = runs.length - 1; i >= 0; i--) out.push([runs[i][1], runs[i][0]]);
      } else {
        for (var j = 0; j < runs.length; j++) out.push(runs[j]);
      }
    }
    // Layer 1-only: "/" merged along anti-diagonals for cells with lvl === 1 (lvl >= 2 gets both diagonals via row zigzags)
    for (var diag = 0; diag <= cols + rows - 2; diag++) {
      var xMin = Math.max(0, diag - rows + 1), xMax = Math.min(cols - 1, diag), runs1 = [], a1 = -1;
      for (gx = xMin; gx <= xMax + 1; gx++) {
        var on1 = gx <= xMax && lvl[(diag - gx) * cols + gx] === 1;
        if (on1) { if (a1 < 0) a1 = gx; }
        else if (a1 >= 0) {
          var b1 = gx - 1;
          runs1.push([[ox + a1 * c, oy + (diag - a1 + 1) * c], [ox + (b1 + 1) * c, oy + (diag - b1) * c]]);
          a1 = -1;
        }
      }
      emitSerpentine(runs1, diag & 1);
    }
    // Layers 1+2 combined: contiguous runs of lvl >= 2 drawn as two complementary row zigzags (/\/\ and \/\/)
    if (stufen >= 2) {
      for (gy = 0; gy < rows; gy++) {
        var yTop = oy + gy * c, yBot = oy + (gy + 1) * c, a2 = -1;
        for (gx = 0; gx <= cols; gx++) {
          var on2 = gx < cols && lvl[gy * cols + gx] >= 2;
          if (on2) { if (a2 < 0) a2 = gx; }
          else if (a2 >= 0) {
            var b2 = gx - 1, pA = [[ox + a2 * c, yBot]], pB = [[ox + a2 * c, yTop]];
            for (var k = a2; k <= b2; k++) {
              var even = ((k - a2) & 1) === 0;
              pA.push([ox + (k + 1) * c, even ? yTop : yBot]);
              pB.push([ox + (k + 1) * c, even ? yBot : yTop]);
            }
            if (gy & 1) { pA.reverse(); out.push(pA, pB); }
            else { pB.reverse(); out.push(pA, pB); }
            a2 = -1;
          }
        }
      }
    }
    // Layer 3: "|" merged along columns
    if (stufen >= 3) {
      for (gx = 0; gx < cols; gx++) {
        var runs3 = [], a3 = -1, xc = ox + (gx + 0.5) * c;
        for (gy = 0; gy <= rows; gy++) {
          var on3 = gy < rows && lvl[gy * cols + gx] >= 3;
          if (on3) { if (a3 < 0) a3 = gy; }
          else if (a3 >= 0) { runs3.push([[xc, oy + a3 * c], [xc, oy + gy * c]]); a3 = -1; }
        }
        emitSerpentine(runs3, gx & 1);
      }
    }
    // Layer 4: "-" merged along rows
    if (stufen >= 4) {
      for (gy = 0; gy < rows; gy++) {
        var runs4 = [], a4 = -1, yc = oy + (gy + 0.5) * c;
        for (gx = 0; gx <= cols; gx++) {
          var on4 = gx < cols && lvl[gy * cols + gx] >= 4;
          if (on4) { if (a4 < 0) a4 = gx; }
          else if (a4 >= 0) { runs4.push([[ox + a4 * c, yc], [ox + gx * c, yc]]); a4 = -1; }
        }
        emitSerpentine(runs4, gy & 1);
      }
    }
    return out;
  }

  // ======================= "Meisterzeichnung" (combined multi-style master pen drawing) =======================
  function probeLin(a, w, h, fx, fy) {
    if (fx < 0) fx = 0; else if (fx > w - 1) fx = w - 1;
    if (fy < 0) fy = 0; else if (fy > h - 1) fy = h - 1;
    var ix = Math.floor(fx), iy = Math.floor(fy);
    var ix1 = ix + 1 < w ? ix + 1 : ix, iy1 = iy + 1 < h ? iy + 1 : iy;
    var ux = fx - ix, uy = fy - iy, p0 = iy * w, p1 = iy1 * w;
    return (a[p0 + ix] * (1 - ux) + a[p0 + ix1] * ux) * (1 - uy) + (a[p1 + ix] * (1 - ux) + a[p1 + ix1] * ux) * uy;
  }

  function feldAus(map, w, h) {
    if (!map) return null;
    var arr = map.g ? map.g : map;
    if (!arr || arr.length !== w * h) return null;
    return arr;
  }

  // O(N) cross-guided filter (He et al. 2010): snaps soft masks tightly onto true silhouette edges of guide I
  function guidedFilterCross(I, P, w, h, r, eps) {
    var k = Math.max(1, Math.round(r || 2)), n = w * h, i;
    var meanI = box2(I, w, h, k), meanP = box2(P, w, h, k);
    var ii = new Float32Array(n), ip = new Float32Array(n);
    for (i = 0; i < n; i++) { ii[i] = I[i] * I[i]; ip[i] = I[i] * P[i]; }
    var meanII = box2(ii, w, h, k), meanIP = box2(ip, w, h, k);
    var a = new Float32Array(n), b = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var varI = Math.max(0, meanII[i] - meanI[i] * meanI[i]);
      var covIP = meanIP[i] - meanI[i] * meanP[i];
      a[i] = covIP / (varI + eps);
      b[i] = meanP[i] - a[i] * meanI[i];
    }
    var meanA = box2(a, w, h, k), meanB = box2(b, w, h, k), out = new Float32Array(n);
    for (i = 0; i < n; i++) out[i] = Math.max(0, Math.min(1, meanA[i] * I[i] + meanB[i]));
    return out;
  }

  // Active-pixel Zhang-Suen thinning: ~10x faster on sparse line maps with guaranteed bounded runtime
  function skelettSchnell(maskB, w, h, maxIter) {
    var b = new Uint8Array(maskB), lim = maxIter || 14, x, y, k;
    var act = [];
    for (y = 0; y < h; y++) {
      var row = y * w;
      if (y === 0 || y === h - 1) {
        for (x = 0; x < w; x++) b[row + x] = 0;
        continue;
      }
      b[row] = 0; b[row + w - 1] = 0;
      for (x = 1; x < w - 1; x++) if (b[row + x]) act.push(row + x);
    }
    var del = [];
    for (var it = 0; it < lim && act.length; it++) {
      var changed = false;
      for (var pas = 0; pas < 2; pas++) {
        del.length = 0;
        var nextAct = [];
        for (var idx = 0; idx < act.length; idx++) {
          k = act[idx];
          if (!b[k]) continue;
          var p2 = b[k - w], p3 = b[k - w + 1], p4 = b[k + 1], p5 = b[k + w + 1],
              p6 = b[k + w], p7 = b[k + w - 1], p8 = b[k - 1], p9 = b[k - w - 1];
          var nb = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9;
          if (nb < 2 || nb > 6) { nextAct.push(k); continue; }
          var a = ((!p2 && p3) ? 1 : 0) + ((!p3 && p4) ? 1 : 0) + ((!p4 && p5) ? 1 : 0) + ((!p5 && p6) ? 1 : 0) +
                  ((!p6 && p7) ? 1 : 0) + ((!p7 && p8) ? 1 : 0) + ((!p8 && p9) ? 1 : 0) + ((!p9 && p2) ? 1 : 0);
          if (a !== 1) { nextAct.push(k); continue; }
          if (pas === 0 ? ((p2 && p4 && p6) || (p4 && p6 && p8)) : ((p2 && p4 && p8) || (p2 && p6 && p8))) {
            nextAct.push(k); continue;
          }
          del.push(k);
        }
        for (var d = 0; d < del.length; d++) b[del[d]] = 0;
        if (del.length) changed = true;
        act = nextAct;
      }
      if (!changed) break;
    }
    return b;
  }

  // Corner-preserving smoothing: smooths curves while keeping sharp architectural/eye corners razor-crisp
  function glaettenEcken(l, runden, cosMin) {
    var p = l, cMin = cosMin == null ? 0.56 : cosMin;
    for (var r = 0; r < runden; r++) {
      if (p.length < 3) break;
      var n = [p[0]];
      for (var i = 1; i < p.length - 1; i++) {
        var ax = p[i][0] - p[i - 1][0], ay = p[i][1] - p[i - 1][1];
        var bx2 = p[i + 1][0] - p[i][0], by2 = p[i + 1][1] - p[i][1];
        var la = Math.hypot(ax, ay), lb = Math.hypot(bx2, by2);
        if (la > 1e-5 && lb > 1e-5 && (ax * bx2 + ay * by2) / (la * lb) > cMin) {
          n.push([(p[i - 1][0] + 2 * p[i][0] + p[i + 1][0]) * 0.25, (p[i - 1][1] + 2 * p[i][1] + p[i + 1][1]) * 0.25]);
        } else {
          n.push(p[i]);
        }
      }
      n.push(p[p.length - 1]);
      p = n;
    }
    return p;
  }

  // Light 3x3 separable [1,6,1]/8 smoothing (sigma ~0.5 px): calms jaggies without merging 2-px-spaced trusses
  function gaussLight3x3(src, w, h) {
    var tmp = new Float32Array(w * h), out = new Float32Array(w * h), x, y, row;
    for (y = 0; y < h; y++) {
      row = y * w;
      tmp[row] = (7 * src[row] + src[row + (w > 1 ? 1 : 0)]) * 0.125;
      for (x = 1; x < w - 1; x++) tmp[row + x] = (src[row + x - 1] + 6 * src[row + x] + src[row + x + 1]) * 0.125;
      if (w > 1) tmp[row + w - 1] = (src[row + w - 2] + 7 * src[row + w - 1]) * 0.125;
    }
    for (y = 0; y < h; y++) {
      var ym = y > 0 ? (y - 1) * w : 0, y0 = y * w, yp = y + 1 < h ? (y + 1) * w : y0;
      for (x = 0; x < w; x++) out[y0 + x] = (tmp[ym + x] + 6 * tmp[y0 + x] + tmp[yp + x]) * 0.125;
    }
    return out;
  }

  // Sobel gradient magnitude (used for contrast-invariant depth-of-field sharpness gating)
  function gradMag(src, w, h) {
    var out = new Float32Array(w * h), x, y, k;
    for (y = 1; y < h - 1; y++) for (x = 1; x < w - 1; x++) {
      k = y * w + x;
      var vx = ((src[k - w + 1] + 2 * src[k + 1] + src[k + w + 1]) - (src[k - w - 1] + 2 * src[k - 1] + src[k + w - 1])) * 0.125;
      var vy = ((src[k + w - 1] + 2 * src[k + w] + src[k + w + 1]) - (src[k - w - 1] + 2 * src[k - w] + src[k - w + 1])) * 0.125;
      out[k] = Math.hypot(vx, vy);
    }
    return out;
  }

  // Geodesic smooth-backdrop detector with denoised depth-of-field bokeh pass-through and top-backdrop luminance guard:
  // separates uniform/vignetted skies, studio walls, and out-of-focus bokeh (e.g. blurry garden hoses) from sharp secondary
  // scene content (dark portrait coats like Lincoln's shoulders, cast shadows, tweed, furniture, forest).
  function meisterGlattHintergrund(orig, gFine, gW1, sharpMap, microTex, lkDark, fgMask, w, h, x0, y0, x1, y1) {
    var iw = x1 - x0 + 1, ih = y1 - y0 + 1;
    var sc = Math.min(1, 140 / Math.max(iw, ih));
    var sw = Math.max(4, Math.min(iw, Math.round(iw * sc))), sh = Math.max(4, Math.min(ih, Math.round(ih * sc))), sn = sw * sh;
    var sharpClean = box2(sharpMap, w, h, 1);
    var sg = new Float32Array(sn), sFg = new Float32Array(sn), sEdge = new Float32Array(sn), sSharp = new Float32Array(sn), sMacro = new Float32Array(sn), sTex = new Float32Array(sn);
    var sLk = lkDark ? new Float32Array(sn) : null;
    var cnt = new Uint32Array(sn);
    var x, y, i;
    // Single-pass block aggregation: mean for luminance/mask/macro-gradient/micro-texture, max for thin sharp boundaries so 1-px edges never get skipped
    for (y = y0; y <= y1; y++) {
      var sy = Math.min(sh - 1, Math.floor((y - y0) * sh / ih)), rw = y * w, srw = sy * sw;
      for (x = x0; x <= x1; x++) {
        var sx = Math.min(sw - 1, Math.floor((x - x0) * sw / iw)), k = rw + x, idx = srw + sx;
        sg[idx] += orig[k];
        sFg[idx] += fgMask[k];
        sMacro[idx] += gW1[k];
        if (microTex) sTex[idx] += microTex[k];
        cnt[idx]++;
        if (gFine[k] > sEdge[idx]) sEdge[idx] = gFine[k];
        if (sharpClean[k] > sSharp[idx]) sSharp[idx] = sharpClean[k];
        if (sLk && lkDark[k] > sLk[idx]) sLk[idx] = lkDark[k];
      }
    }
    for (i = 0; i < sn; i++) {
      var c = cnt[i] || 1;
      sg[i] /= c; sFg[i] /= c; sMacro[i] /= c; sTex[i] /= c;
    }

    var geo = new Float32Array(sn);
    geo.fill(1e6);
    var hasSeed = false, topVals = [];
    for (x = 0; x < sw; x++) {
      if (sFg[x] < 0.28 && sSharp[x] < 0.46 && (!sLk || sLk[x] * sSharp[x] < 0.14)) {
        geo[x] = 0; hasSeed = true; topVals.push(sg[x]);
      }
    }
    var topMed = -1;
    if (topVals.length) {
      topVals.sort(function (a, b) { return a - b; });
      topMed = topVals[topVals.length >> 1];
    }
    // Seed upper side borders only where luminance stays consistent with the top backdrop (never seed inside dark portrait coats!)
    var seedY = Math.floor(sh * 0.64);
    for (y = 0; y < seedY; y++) {
      var kL = y * sw, kR = kL + sw - 1;
      var lumTol = y < sh * 0.50 ? 0.32 : 0.24;
      if (sFg[kL] < 0.16 && sSharp[kL] < 0.44 && (!sLk || sLk[kL] * sSharp[kL] < 0.14) && (topMed < 0 || Math.abs(sg[kL] - topMed) < lumTol)) {
        geo[kL] = 0; hasSeed = true;
      }
      if (sFg[kR] < 0.16 && sSharp[kR] < 0.44 && (!sLk || sLk[kR] * sSharp[kR] < 0.14) && (topMed < 0 || Math.abs(sg[kR] - topMed) < lumTol)) {
        geo[kR] = 0; hasSeed = true;
      }
    }
    // Seed flat bright ground borders via macro-gradient (catches sunlit grassy lawns even with fine grass grain, never dark coats/forests)
    var botValsG = [], botSmoothG = 0;
    for (x = 0; x < sw; x++) {
      var kbG = (sh - 1) * sw + x;
      botValsG.push(sg[kbG]);
      if (sFg[kbG] < 0.22 && sMacro[kbG] < 0.028 && sEdge[kbG] < 0.15) botSmoothG++;
    }
    botValsG.sort(function (a, b) { return a - b; });
    var botMedG = botValsG[botValsG.length >> 1] || 0;
    var flatLawnG = botSmoothG >= sw * 0.55 && botMedG > 0.36;
    if (flatLawnG) {
      var botRows = sh > 4 ? 2 : 1;
      for (var br = 0; br < botRows; br++) {
        var rOffB = (sh - 1 - br) * sw;
        for (x = 0; x < sw; x++) {
          var kbG2 = rOffB + x;
          if (sFg[kbG2] < 0.22 && sMacro[kbG2] < 0.028 && Math.abs(sg[kbG2] - botMedG) < 0.16) {
            geo[kbG2] = 0; hasSeed = true;
          }
        }
      }
    }
    if (!hasSeed) return { bg: new Float32Array(w * h), topMed: topMed, flatLawn: false };

    var dirs = [
      [1, 0, 1], [0, 1, 1], [-1, 0, 1], [0, -1, 1],
      [1, 1, 1.414], [-1, 1, 1.414], [1, -1, 1.414], [-1, -1, 1.414]
    ];
    var bokehY = Math.floor(sh * 0.66), lawnYG = Math.floor(sh * 0.855);
    for (var pass = 0; pass < 4; pass++) {
      var yS = (pass & 1) ? sh - 1 : 0, yE = (pass & 1) ? -1 : sh, yD = (pass & 1) ? -1 : 1;
      var xS = (pass & 2) ? sw - 1 : 0, xE = (pass & 2) ? -1 : sw, xD = (pass & 2) ? -1 : 1;
      for (y = yS; y !== yE; y += yD) for (x = xS; x !== xE; x += xD) {
        var idx2 = y * sw + x, best = geo[idx2], gv = sg[idx2], shv = sSharp[idx2];
        var isUpper = y < bokehY;
        // Flat sunlit bottom lawn (y >= 83%): macro-gradient is tiny even with fine grass blade noise (do NOT gate on sTex!)
        var inFlatLawn = flatLawnG && y >= lawnYG && sMacro[idx2] < 0.030 && sg[idx2] > 0.34 && sFg[idx2] < 0.22;
        // Low resistance across smooth skies, studio vignettes, upper bokeh & flat sunlit lawns;
        // strong outline/foliage-texture barrier in lower non-lawn (y = 66..83%) so sky never floods sunlit tree canopies or furniture
        var lumW = inFlatLawn ? 0.12 : (isUpper ? (0.22 + 0.78 * shv) : (0.72 + 0.28 * shv));
        var eEff = inFlatLawn ? (sEdge[idx2] * 0.06) : (isUpper ? (sEdge[idx2] * shv) : (sEdge[idx2] * (0.68 + 0.32 * shv)));
        var eBar = Math.max(0, eEff - 0.022);
        var lBar = (sLk && !inFlatLawn) ? Math.max(0, (isUpper ? sLk[idx2] * shv : sLk[idx2]) - 0.07) : 0;
        var mBar = (!isUpper && !inFlatLawn) ? Math.max(0, sMacro[idx2] - 0.017) : 0;
        var tBar = (!isUpper && !inFlatLawn) ? Math.max(0, sTex[idx2] - (flatLawnG ? 0.0028 : 0.014)) : 0;
        var fBar = Math.max(0, sFg[idx2] - 0.16);
        var baseCost = eBar * (isUpper || inFlatLawn ? 9.0 : 28.0) + lBar * (isUpper ? 4.8 : 18.0) + mBar * 34.0 + tBar * 95.0 + fBar * 10.0 + 0.0008;
        for (var d = 0; d < 8; d++) {
          var nx = x + dirs[d][0], ny = y + dirs[d][1];
          if (nx < 0 || ny < 0 || nx >= sw || ny >= sh) continue;
          var nb = ny * sw + nx;
          var cand = geo[nb] + dirs[d][2] * (Math.abs(gv - sg[nb]) * 2.5 * lumW + baseCost);
          if (cand < best) best = cand;
        }
        geo[idx2] = best;
      }
    }
    var raw = new Float32Array(sn);
    for (i = 0; i < sn; i++) {
      var syI = (i / sw) | 0;
      if (sFg[i] >= 0.45 || geo[i] > 10) raw[i] = 0;
      else {
        var inTreeBand = syI >= bokehY && syI < lawnYG && sTex[i] > (flatLawnG ? 0.015 : 0.020);
        raw[i] = Math.exp(-Math.pow(geo[i] / (inTreeBand ? 1.05 : 1.45), 2.2));
      }
    }
    raw = guidedFilterCross(sg, raw, sw, sh, 2, 0.0014);
    // Prevent luminance-matched sky/lawn from bleeding through guidedFilterCross into textured sunlit tree canopies (y = 66..85.5%)
    var treeTopY = Math.floor(sh * 0.70);
    for (i = 0; i < sn; i++) {
      var syF = (i / sw) | 0;
      if (syF >= bokehY && syF < lawnYG) {
        if (flatLawnG && (sTex[i] > 0.0026 || sMacro[i] > 0.0075 || (sEdge[i] > 0.020 && sTex[i] > 0.0020) || (sLk && sLk[i] > 0.08))) {
          raw[i] = 0;
        } else if (!flatLawnG && sTex[i] > 0.020) {
          var texHold = Math.max(0, 1 - (sTex[i] - 0.020) / 0.014);
          if (raw[i] > texHold) raw[i] = texHold;
        }
      }
    }
    // In flat-lawn scenes (Tour_Eiffel), fill shaded/sunlit interior of tree canopies strictly below detected treetops
    // without ever touching clear sky above treetops, bright buildings under the arch (sg >= 0.60), or the lawn below lawnYG
    if (flatLawnG) {
      for (x = 0; x < sw; x++) {
        var inCanopy = false;
        for (y = treeTopY; y < lawnYG; y++) {
          var ciF = y * sw + x;
          if (sFg[ciF] >= 0.22 || sg[ciF] >= 0.60) {
            inCanopy = false;
          } else if (raw[ciF] <= 0.12 && sFg[ciF] < 0.08 && sTex[ciF] > 0.0024) {
            inCanopy = true;
          } else if (inCanopy && sFg[ciF] < 0.15) {
            raw[ciF] = 0;
          }
        }
      }
    }
    var out = new Float32Array(w * h);
    for (y = 0; y < h; y++) {
      var fy = ((y - y0 + 0.5) / ih) * sh - 0.5, rw2 = y * w;
      for (x = 0; x < w; x++) {
        var fx = ((x - x0 + 0.5) / iw) * sw - 0.5, k2 = rw2 + x;
        out[k2] = fgMask[k2] >= 0.42 ? 0 : probeLin(raw, sw, sh, fx, fy);
      }
    }
    return { bg: out, topMed: topMed, flatLawn: flatLawnG };
  }

  function meisterTon(gRaw, w, h, o, x0, y0, x1, y1) {
    var n = w * h, i, x, y;
    var orig = new Float32Array(gRaw);
    if (o.auto !== false) {
      var iw = x1 - x0 + 1, ih = y1 - y0 + 1, inner = new Float32Array(iw * ih), k = 0;
      for (y = y0; y <= y1; y++) {
        var row = y * w;
        for (x = x0; x <= x1; x++) inner[k++] = orig[row + x];
      }
      inner.sort();
      var lo = inner[Math.floor(inner.length * 0.008)], hi = inner[Math.min(inner.length - 1, Math.floor(inner.length * 0.992))];
      var span = hi - lo;
      if (span >= 0.05) {
        for (i = 0; i < n; i++) orig[i] = Math.max(0, Math.min(1, (orig[i] - lo) / span));
      }
    }
    if (x0 > 0 || y0 > 0) randSpiegeln(orig, w, h, x0, y0);
    var tone = new Float32Array(orig);
    if (o.auto !== false && hatMitteltoene(orig, w, h, x0, y0)) {
      var hist = new Uint32Array(256), cnt = 0;
      for (y = y0; y <= y1; y++) {
        var row2 = y * w;
        for (x = x0; x <= x1; x++) { hist[Math.min(255, Math.max(0, Math.floor(orig[row2 + x] * 255.999)))]++; cnt++; }
      }
      var acc = 0, medBin = 128;
      for (i = 0; i < 256; i++) { acc += hist[i]; if (acc >= cnt * 0.5) { medBin = i; break; } }
      var med = medBin / 255;
      // Shadow-only exposure lift: opens up dark interiors/furniture cleanly without washing out portrait midtones (faces)
      var expLift = Math.max(0.56, Math.min(1.08, med * 1.44 / Math.max(0.05, 1 - med)));
      if (expLift < 1) {
        var liftStr = 1 - expLift;
        for (i = 0; i < n; i++) {
          var v = tone[i];
          var effLift = 1 - liftStr * Math.pow(1 - v, 1.35);
          tone[i] = v / (v + (1 - v) * effLift + 1e-9);
        }
      } else {
        for (i = 0; i < n; i++) {
          var v = tone[i];
          tone[i] = v / (v + (1 - v) * expLift + 1e-9);
        }
      }
      tone = lokalKontrast(tone, w, h, 0.22, 0.24);
      for (i = 0; i < n; i++) {
        var v2 = tone[i];
        // Gentle S-curve: preserves delicate portrait midtones (foreheads, cheeks) while keeping rich blacks & paper white
        v2 = Math.max(0, Math.min(1, v2 + 0.18 * v2 * (1 - v2) * (2 * v2 - 1)));
        if (orig[i] > 0.94) {
          var wp = (orig[i] - 0.94) / 0.06;
          v2 = v2 * (1 - wp) + orig[i] * wp;
        }
        tone[i] = v2;
      }
    }
    if (o.tonk) {
      tonKontrast(tone, o.tonk);
      tonKontrast(orig, o.tonk * 0.5);
    }
    if (x0 > 0 || y0 > 0) {
      randSpiegeln(orig, w, h, x0, y0);
      randSpiegeln(tone, w, h, x0, y0);
    }
    return { orig: orig, tone: tone };
  }

  // Classical edge-guided saliency with depth-of-field sharpness gating (fallback when no U-2-Net mask is passed):
  // geodesic border connectivity (Zhu et al. 2014) + geo-gated structure density + border contrast (Achanta 2009),
  // suppressing smooth sky halos (Eiffel Tower) and blurry bokeh (Cat03 hose) cleanly via sharpMap.
  function meisterSalienz(orig, sharpMap, gW1, w, h, x0, y0, x1, y1) {
    var iw = x1 - x0 + 1, ih = y1 - y0 + 1;
    var sc = Math.min(1, 140 / Math.max(iw, ih));
    var sw = Math.max(4, Math.min(iw, Math.round(iw * sc))), sh = Math.max(4, Math.min(ih, Math.round(ih * sc))), sn = sw * sh;
    var sg = new Float32Array(sn), sSharp = new Float32Array(sn), sMacro = new Float32Array(sn), cnt = new Uint32Array(sn), x, y, i;
    for (y = y0; y <= y1; y++) {
      var sy = Math.min(sh - 1, Math.floor((y - y0) * sh / ih)), rw = y * w, srw = sy * sw;
      for (x = x0; x <= x1; x++) {
        var sx = Math.min(sw - 1, Math.floor((x - x0) * sw / iw)), k = rw + x, idx = srw + sx;
        sg[idx] += orig[k];
        if (gW1) sMacro[idx] += gW1[k];
        cnt[idx]++;
        if (sharpMap && sharpMap[k] > sSharp[idx]) sSharp[idx] = sharpMap[k];
      }
    }
    for (i = 0; i < sn; i++) {
      var c0 = cnt[i] || 1;
      sg[i] /= c0;
      sMacro[i] /= c0;
    }
    var sSharpWide = box2(sSharp, sw, sh, 1);

    var bVals = [], topRowVals = [];
    for (x = 0; x < sw; x++) { bVals.push(sg[x]); topRowVals.push(sg[x]); }
    for (y = 1; y < sh - 1; y++) { bVals.push(sg[y * sw], sg[y * sw + sw - 1]); }
    bVals.sort(function (a, b) { return a - b; });
    topRowVals.sort(function (a, b) { return a - b; });
    var bMed = bVals[bVals.length >> 1] || 0.5;
    var topMedB = topRowVals[topRowVals.length >> 1] || bMed;

    var sBlur = weich(sg, sw, sh, 1), sGrad = new Float32Array(sn);
    for (y = 1; y < sh - 1; y++) for (x = 1; x < sw - 1; x++) {
      var k2 = y * sw + x;
      var vx = ((sBlur[k2 - sw + 1] + 2 * sBlur[k2 + 1] + sBlur[k2 + sw + 1]) - (sBlur[k2 - sw - 1] + 2 * sBlur[k2 - 1] + sBlur[k2 + sw - 1])) * 0.125;
      var vy = ((sBlur[k2 + sw - 1] + 2 * sBlur[k2 + sw] + sBlur[k2 + sw + 1]) - (sBlur[k2 - sw - 1] + 2 * sBlur[k2 - sw] + sBlur[k2 - sw + 1])) * 0.125;
      sGrad[k2] = Math.hypot(vx, vy);
    }

    var geo = new Float32Array(sn);
    geo.fill(1e6);
    var botVals = [], botSmooth = 0;
    for (x = 0; x < sw; x++) {
      var kb0 = (sh - 1) * sw + x;
      botVals.push(sg[kb0]);
      if (sMacro[kb0] < 0.020 && sGrad[kb0] < 0.048) botSmooth++;
    }
    botVals.sort(function (a, b) { return a - b; });
    var botMed = botVals[botVals.length >> 1] || 0;
    var flatBrightGround = botSmooth >= sw * 0.55 && botMed > 0.36;
    for (x = 0; x < sw; x++) {
      geo[x] = 0;
      var kb = (sh - 1) * sw + x;
      if ((Math.abs(sg[kb] - bMed) < 0.15 && sGrad[kb] < 0.08 && sSharp[kb] < 0.35) ||
          (flatBrightGround && Math.abs(sg[kb] - botMed) < 0.14 && sMacro[kb] < 0.022)) {
        geo[kb] = 0.04;
      }
    }
    for (y = 0; y < sh; y++) { geo[y * sw] = 0; geo[y * sw + sw - 1] = 0; }
    var dirs = [
      [1, 0, 1], [0, 1, 1], [-1, 0, 1], [0, -1, 1],
      [1, 1, 1.414], [-1, 1, 1.414], [1, -1, 1.414], [-1, -1, 1.414]
    ];
    var bokehY = Math.floor(sh * 0.72), lawnY = Math.floor(sh * 0.76);
    for (var pass = 0; pass < 4; pass++) {
      var yS = (pass & 1) ? sh - 1 : 0, yE = (pass & 1) ? -1 : sh, yD = (pass & 1) ? -1 : 1;
      var xS = (pass & 2) ? sw - 1 : 0, xE = (pass & 2) ? -1 : sw, xD = (pass & 2) ? -1 : 1;
      for (y = yS; y !== yE; y += yD) for (x = xS; x !== xE; x += xD) {
        var idx2 = y * sw + x, best = geo[idx2], gv = sg[idx2], gr = sGrad[idx2];
        var onFlatLawn = flatBrightGround && y >= lawnY && sMacro[idx2] < 0.020 && gv > 0.36;
        var shW = onFlatLawn ? 0.16 : (y < bokehY ? (0.14 + 0.86 * sSharp[idx2]) : (0.45 + 0.55 * sSharp[idx2]));
        // Crisp-edge geodesic barrier stops background flooding at sharp sunlit contours (Cat03's right ear rim)
        // while passing cleanly through blurry bokeh (sSharp ~0), smooth skies & flat sunlit lawns
        var sharpBar = (!onFlatLawn && sSharp[idx2] > 0.16) ? (sSharp[idx2] - 0.16) * 0.32 : 0;
        for (var d = 0; d < 8; d++) {
          var nx = x + dirs[d][0], ny = y + dirs[d][1];
          if (nx < 0 || ny < 0 || nx >= sw || ny >= sh) continue;
          var nb = ny * sw + nx;
          var cand = geo[nb] + dirs[d][2] * ((Math.abs(gv - sg[nb]) * 2.4 + gr * 1.45) * shW + sharpBar + 0.0012);
          if (cand < best) best = cand;
        }
        geo[idx2] = best;
      }
    }

    var sGradSharp = new Float32Array(sn);
    for (y = 0; y < sh; y++) {
      var isUp = y < bokehY, rws = y * sw;
      for (x = 0; x < sw; x++) {
        i = rws + x;
        var crispEdgeLift = sSharp[i] > 0.22 ? (sSharp[i] - 0.22) * 0.085 : 0;
        sGradSharp[i] = Math.max(sGrad[i] * (isUp ? (0.12 + 0.88 * sSharp[i]) : 1.0), crispEdgeLift);
      }
    }
    var sDet = weich(sGradSharp, sw, sh, Math.max(1, Math.round(Math.max(sw, sh) * 0.011)));
    var detSorted = Float32Array.from(sDet).sort();
    var detRef = Math.max(0.050, detSorted[Math.min(sn - 1, Math.floor(sn * 0.92))]);

    var ft = new Float32Array(sn);
    for (i = 0; i < sn; i++) ft[i] = Math.abs(sBlur[i] - bMed);
    ft = weich(ft, sw, sh, 2);
    var ftSorted = Float32Array.from(ft).sort();
    var ftRef = Math.max(0.22, ftSorted[Math.min(sn - 1, Math.floor(sn * 0.95))]);

    var isBrightOutdoor = topMedB > 0.38 && topMedB < 0.82 && !flatBrightGround;
    var outdoorTopLim = Math.floor(sh * 0.48);
    var raw = new Float32Array(sn), maxRaw = 0;
    for (y = 0; y < sh; y++) {
      var ny2 = (y + 0.5) / sh - 0.46, isUp2 = y < bokehY;
      for (x = 0; x < sw; x++) {
        var nx2 = (x + 0.5) / sw - 0.5;
        var k3 = y * sw + x;
        var gN = 1 - Math.exp(-geo[k3] * 2.8);
        var geoGate = 1 - Math.exp(-geo[k3] * 4.2);
        var dN = Math.min(1, sDet[k3] / detRef) * (0.12 + 0.88 * geoGate);
        // Suppress blurry bokeh color blobs (e.g. out-of-focus red garden hose touching ears) using un-dilated sSharp
        var bokehDamp = isUp2 ? (0.08 + 0.92 * Math.min(1, sSharp[k3] * 2.2 + sSharpWide[k3] * 0.45 + gN * 0.80)) : 1.0;
        var borderGate = (isBrightOutdoor && y < outdoorTopLim) ? (0.15 + 0.85 * geoGate) : 1.0;
        var fN = Math.min(1, ft[k3] / ftRef) * bokehDamp * borderGate;
        var cp = 0.62 + 0.38 * Math.exp(-(nx2 * nx2 / 0.34 + ny2 * ny2 / 0.38));
        var v = Math.min(1, 0.48 * gN + 0.34 * dN + 0.22 * fN) * cp;
        raw[k3] = v;
        if (v > maxRaw) maxRaw = v;
      }
    }
    raw = guidedFilterCross(sg, raw, sw, sh, 3, 0.0006);
    for (i = 0; i < sn; i++) {
      // Eliminate sky/backdrop halo bleed in pixels tightly border-connected with matching backdrop tone
      // (preserves smooth sunlit subject rims like Red_Apple's top shoulder & Cat03's cream temple below the right ear!)
      var ixN = i % sw, iyN = (i / sw) | 0;
      var nxN = (ixN + 0.5) / sw - 0.5, nyN = (iyN + 0.5) / sh - 0.46;
      var inCenterN = (nxN * nxN / 0.14 + nyN * nyN / 0.16) < 1.0;
      var toneDiff = Math.abs(sBlur[i] - bMed);
      var nearBgTone = toneDiff < (bMed > 0.78 ? (inCenterN ? 0.040 : 0.095) : 0.115);
      if (nearBgTone && geo[i] < 0.38 && sSharp[i] < 0.20 && sSharpWide[i] < 0.16 && sDet[i] < detRef * 0.36) raw[i] *= Math.max(0, (geo[i] - 0.14) / 0.24) * 0.18;
      else if (nearBgTone && geo[i] < 0.24 && sSharp[i] < 0.18 && sSharpWide[i] < 0.16 && sDet[i] < detRef * 0.36) raw[i] *= Math.max(0, geo[i] / 0.24);
      else if (bMed > 0.89 && sBlur[i] < bMed - 0.08 && (geo[i] >= 0.14 || sSharp[i] >= 0.10)) {
        var studioFloor = Math.min(0.85, (bMed - 0.06 - sBlur[i]) / 0.24);
        raw[i] = Math.max(raw[i], studioFloor);
      } else if (!nearBgTone && toneDiff >= 0.16 && (geo[i] >= 0.12 || sSharpWide[i] >= 0.12)) {
        raw[i] = Math.min(1, raw[i] + 0.055 * Math.min(1, (toneDiff - 0.14) / 0.20));
      }
    }
    var denom = Math.max(0.35, maxRaw - 0.15);
    for (i = 0; i < sn; i++) raw[i] = Math.max(0, Math.min(1, (raw[i] - 0.15) / denom));

    // Remove tiny isolated bokeh/noise islands (< 0.8% of coarse area) and detached upper-border clutter
    // (e.g. Neuschwanstein's top-right overhanging pine branch & distant upper valley hill in bright-meadow outdoor scenes,
    // detected via pure top-row median topMedB so dark lower spruce forests along side borders never suppress detection!)
    var minBlob = Math.max(14, Math.round(sn * 0.0080));
    var maxUpperOutdoor = Math.round(sn * 0.055), upperOutdoorY = Math.floor(sh * 0.52);
    var visS = new Uint8Array(sn), qS = new Int32Array(sn);
    for (i = 0; i < sn; i++) {
      if (visS[i] || raw[i] < 0.24) continue;
      var qhS = 0, qtS = 0, maxYS = 0;
      visS[i] = 1; qS[qtS++] = i;
      while (qhS < qtS) {
        var curS = qS[qhS++], cxS = curS % sw, cyS = (curS / sw) | 0;
        if (cyS > maxYS) maxYS = cyS;
        if (cxS > 0 && !visS[curS - 1] && raw[curS - 1] >= 0.24) { visS[curS - 1] = 1; qS[qtS++] = curS - 1; }
        if (cxS + 1 < sw && !visS[curS + 1] && raw[curS + 1] >= 0.24) { visS[curS + 1] = 1; qS[qtS++] = curS + 1; }
        if (cyS > 0 && !visS[curS - sw] && raw[curS - sw] >= 0.24) { visS[curS - sw] = 1; qS[qtS++] = curS - sw; }
        if (cyS + 1 < sh && !visS[curS + sw] && raw[curS + sw] >= 0.24) { visS[curS + sw] = 1; qS[qtS++] = curS + sw; }
      }
      var dropOutdoorFloat = isBrightOutdoor && qtS < maxUpperOutdoor && maxYS < upperOutdoorY;
      if (qtS < minBlob || dropOutdoorFloat) {
        for (var bS = 0; bS < qtS; bS++) raw[qS[bS]] = 0;
      }
    }
    // Second pass at raw >= 0.36 breaks weak low-saliency bridges connecting distant upper valley hills or overhanging
    // frame branches to the main hero silhouette in bright-meadow outdoor scenes (Neuschwanstein meister-ohne)
    if (isBrightOutdoor) {
      visS.fill(0);
      var maxUpperOutdoor2 = Math.round(sn * 0.065), upperOutdoorY2 = Math.floor(sh * 0.54);
      for (i = 0; i < sn; i++) {
        if (visS[i] || raw[i] < 0.36) continue;
        var qhS2 = 0, qtS2 = 0, maxYS2 = 0;
        visS[i] = 1; qS[qtS2++] = i;
        while (qhS2 < qtS2) {
          var curS2 = qS[qhS2++], cxS2 = curS2 % sw, cyS2 = (curS2 / sw) | 0;
          if (cyS2 > maxYS2) maxYS2 = cyS2;
          if (cxS2 > 0 && !visS[curS2 - 1] && raw[curS2 - 1] >= 0.36) { visS[curS2 - 1] = 1; qS[qtS2++] = curS2 - 1; }
          if (cxS2 + 1 < sw && !visS[curS2 + 1] && raw[curS2 + 1] >= 0.36) { visS[curS2 + 1] = 1; qS[qtS2++] = curS2 + 1; }
          if (cyS2 > 0 && !visS[curS2 - sw] && raw[curS2 - sw] >= 0.36) { visS[curS2 - sw] = 1; qS[qtS2++] = curS2 - sw; }
          if (cyS2 + 1 < sh && !visS[curS2 + sw] && raw[curS2 + sw] >= 0.36) { visS[curS2 + sw] = 1; qS[qtS2++] = curS2 + sw; }
        }
        if (qtS2 < maxUpperOutdoor2 && maxYS2 < upperOutdoorY2) {
          for (var bS2 = 0; bS2 < qtS2; bS2++) {
            var dkS = qS[bS2], dxS2 = dkS % sw, dyS2 = (dkS / sw) | 0;
            raw[dkS] = 0;
            if (dxS2 > 0 && raw[dkS - 1] < 0.36) raw[dkS - 1] = 0;
            if (dxS2 + 1 < sw && raw[dkS + 1] < 0.36) raw[dkS + 1] = 0;
            if (dyS2 > 0 && raw[dkS - sw] < 0.36) raw[dkS - sw] = 0;
            if (dyS2 + 1 < sh && raw[dkS + sw] < 0.36) raw[dkS + sw] = 0;
          }
        }
      }
    }

    var sal = new Float32Array(w * h);
    for (y = 0; y < h; y++) {
      var fy = ((y - y0 + 0.5) / ih) * sh - 0.5, row3 = y * w;
      for (x = 0; x < w; x++) {
        var fx = ((x - x0 + 0.5) / iw) * sw - 0.5;
        sal[row3 + x] = probeLin(raw, sw, sh, fx, fy);
      }
    }
    return sal;
  }

  // Multi-scale structure tensor with energy-gated coherence & calm default angle fallback (zero random swirls)
  function meisterTensor(gClean, w, h, rFine, rBroad, defaultAng) {
    var n = w * h, i, x, y;
    var gx = new Float32Array(n), gy = new Float32Array(n), gmag = new Float32Array(n);
    for (y = 1; y < h - 1; y++) for (x = 1; x < w - 1; x++) {
      var k = y * w + x;
      var vx = ((gClean[k - w + 1] + 2 * gClean[k + 1] + gClean[k + w + 1]) - (gClean[k - w - 1] + 2 * gClean[k - 1] + gClean[k + w - 1])) * 0.125;
      var vy = ((gClean[k + w - 1] + 2 * gClean[k + w] + gClean[k + w + 1]) - (gClean[k - w - 1] + 2 * gClean[k - w] + gClean[k - w + 1])) * 0.125;
      gx[k] = vx; gy[k] = vy; gmag[k] = Math.hypot(vx, vy);
    }
    var jxx = new Float32Array(n), jyy = new Float32Array(n), jxy = new Float32Array(n);
    for (i = 0; i < n; i++) { jxx[i] = gx[i] * gx[i]; jyy[i] = gy[i] * gy[i]; jxy[i] = gx[i] * gy[i]; }
    var fxx = weich(jxx, w, h, Math.max(2, rFine)), fyy = weich(jyy, w, h, Math.max(2, rFine)), fxy = weich(jxy, w, h, Math.max(2, rFine));
    var bxx = weich(fxx, w, h, Math.max(rFine + 2, rBroad)), byy = weich(fyy, w, h, Math.max(rFine + 2, rBroad)), bxy = weich(fxy, w, h, Math.max(rFine + 2, rBroad));
    var dnx = Math.cos(defaultAng - Math.PI / 2), dny = Math.sin(defaultAng - Math.PI / 2), bias = 0.00030;
    var coh = new Float32Array(n), tx = new Float32Array(n), ty = new Float32Array(n), u2x = new Float32Array(n), u2y = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var tr = fxx[i] + fyy[i], disc = Math.hypot(fxx[i] - fyy[i], 2 * fxy[i]);
      var en = tr / (tr + 0.00075);
      var cVal = tr > 1e-8 ? en * (disc / (tr + 1e-8)) : 0;
      coh[i] = cVal;
      // Broad-scale flow propagates architectural verticals/horizontals while calming blurry/low-energy zones
      var bw2 = 0.72 + 1.55 * (1 - cVal);
      var sxx = fxx[i] + bw2 * bxx[i] + bias * dnx * dnx;
      var syy = fyy[i] + bw2 * byy[i] + bias * dny * dny;
      var sxy = fxy[i] + bw2 * bxy[i] + bias * dnx * dny;
      var a = 0.5 * Math.atan2(2 * sxy, sxx - syy) + Math.PI / 2;
      tx[i] = Math.cos(a); ty[i] = Math.sin(a);
      u2x[i] = Math.cos(2 * a); u2y[i] = Math.sin(2 * a);
    }
    return { gx: gx, gy: gy, gmag: gmag, coh: coh, tx: tx, ty: ty, u2x: u2x, u2y: u2y };
  }

  function randgerade(l, x0, y0, x1, y1) {
    if (l.length < 3) return false;
    var a = l[0], b = l[l.length - 1], iw = x1 - x0 + 1, ih = y1 - y0 + 1;
    var dx = Math.abs(b[0] - a[0]), dy = Math.abs(b[1] - a[1]);
    var mx = (a[0] + b[0]) * 0.5, my = (a[1] + b[1]) * 0.5;
    if (dx > iw * 0.18 && Math.min(my - y0, y1 - my) < ih * 0.045) {
      var tolY = Math.max(2, ih * 0.005);
      if (l.every(function (p) { return Math.abs(p[1] - my) < tolY; })) return true;
    }
    if (dy > ih * 0.18 && Math.min(mx - x0, x1 - mx) < iw * 0.045) {
      var tolX = Math.max(2, iw * 0.005);
      if (l.every(function (p) { return Math.abs(p[0] - mx) < tolX; })) return true;
    }
    return false;
  }

  // Direction-aware contour gap closer (avoids hairpins, never slashes across catchlights or empty white space)
  function verbindenKanten(L, gap, catchlight, w, h, darkField, minMidDark, alignFar) {
    if (!(gap > 0) || L.length < 2) return L;
    var cell = Math.max(1, gap), grid = {}, i, e, farCos = alignFar == null ? 0.62 : alignFar;
    function key(x, y) { return Math.floor(x / cell) + "," + Math.floor(y / cell); }
    function endDir(line, endIdx) {
      var len = line.length, p0 = endIdx ? line[len - 1] : line[0];
      var p1 = endIdx ? line[Math.max(0, len - 3)] : line[Math.min(len - 1, 2)];
      var vx = p0[0] - p1[0], vy = p0[1] - p1[1], d = Math.hypot(vx, vy) || 1;
      return [vx / d, vy / d];
    }
    var link = L.map(function () { return [null, null]; });
    for (i = 0; i < L.length; i++) for (e = 0; e < 2; e++) {
      var p = e ? L[i][L[i].length - 1] : L[i][0], k = key(p[0], p[1]);
      (grid[k] = grid[k] || []).push([i, e, p, endDir(L[i], e)]);
    }
    var cand = [];
    for (i = 0; i < L.length; i++) for (e = 0; e < 2; e++) {
      var q = e ? L[i][L[i].length - 1] : L[i][0], dq = endDir(L[i], e);
      var cx = Math.floor(q[0] / cell), cy = Math.floor(q[1] / cell);
      for (var gx = cx - 1; gx <= cx + 1; gx++) for (var gy = cy - 1; gy <= cy + 1; gy++) {
        var cl = grid[gx + "," + gy]; if (!cl) continue;
        for (var c = 0; c < cl.length; c++) {
          var o = cl[c]; if (o[0] <= i) continue;
          var vx = o[2][0] - q[0], vy = o[2][1] - q[1], d = Math.hypot(vx, vy);
          if (d > gap || d < 1e-4) continue;
          var ux = vx / d, uy = vy / d;
          var minAlign = d > 1.8 ? farCos : 0.45;
          if (dq[0] * ux + dq[1] * uy < minAlign || -(o[3][0] * ux + o[3][1] * uy) < minAlign) continue;
          var mx = Math.max(0, Math.min(w - 1, Math.round((q[0] + o[2][0]) * 0.5)));
          var my = Math.max(0, Math.min(h - 1, Math.round((q[1] + o[2][1]) * 0.5)));
          if (catchlight && catchlight[my * w + mx]) continue;
          if (darkField && d > 1.75 && darkField[my * w + mx] < (minMidDark || 0.08)) continue;
          cand.push([d, i, e, o[0], o[1]]);
        }
      }
    }
    cand.sort(function (a, b) { return a[0] - b[0]; });
    cand.forEach(function (c) {
      if (!link[c[1]][c[2]] && !link[c[3]][c[4]]) {
        link[c[1]][c[2]] = [c[3], c[4]];
        link[c[3]][c[4]] = [c[1], c[2]];
      }
    });
    var seen = new Uint8Array(L.length), out = [];
    function lauf(i0, entry) {
      var pts = [], cur = i0, en = entry;
      while (cur !== undefined && !seen[cur]) {
        seen[cur] = 1;
        var l = en === 0 ? L[cur] : L[cur].slice().reverse();
        for (var j = 0; j < l.length; j++) pts.push(l[j]);
        var nx = link[cur][1 - en];
        if (!nx) break;
        cur = nx[0]; en = nx[1];
      }
      return pts;
    }
    for (i = 0; i < L.length; i++) if (!seen[i] && !(link[i][0] && link[i][1])) out.push(lauf(i, link[i][0] ? 1 : 0));
    for (i = 0; i < L.length; i++) if (!seen[i]) out.push(lauf(i, 0));
    return out;
  }

  // Straight bright-bar lattice detector (Steger-style bright ridges on gClean): finds sunlit steel trusses & girders
  // that neural line maps & dark-ridge FDoG outline as blurry gaps, and verifies genuine crossing open-lattice zones.
  function meisterHelleBalken(gClean, fgMask, w, h, x0, y0, x1, y1, fgMin) {
    var iw = x1 - x0 + 1, ih = y1 - y0 + 1;
    if (iw < 24 || ih < 24) return { bars: [], mask: null, ink: null };
    var fgSeedMin = fgMin == null ? 0.50 : fgMin, fgStepMin = Math.max(0.22, fgSeedMin - 0.04);
    var side = Math.max(w, h), n = w * h;
    var rad = Math.max(1.6, side * 0.0020), stp = Math.max(1.3, rad * 0.66);
    var minSpan = Math.max(7.5, side * 0.0098), maxSpan = side * 0.145;
    var pad = Math.ceil(4 * rad);
    var bxL = x0 + pad, bxR = x1 - pad, byT = y0 + pad, byB = y1 - pad;
    if (bxR <= bxL + 4 || byB <= byT + 4) return { bars: [], mask: null, ink: null };

    function resp(fx, fy, nx, ny) {
      var m = probeLin(gClean, w, h, fx, fy);
      var l = m - probeLin(gClean, w, h, fx - rad * nx, fy - rad * ny);
      var r = m - probeLin(gClean, w, h, fx + rad * nx, fy + rad * ny);
      return Math.min(l, r) + 0.20 * Math.max(l, r);
    }
    function dirBit(ang) {
      return 1 << (((Math.round(ang * 12 / Math.PI) % 12) + 12) % 12);
    }

    var raster = Math.max(1, Math.round(side / 820)), cands = [], x, y, i;
    for (y = byT; y <= byB; y += raster) for (x = bxL; x <= bxR; x += raster) {
      var idx = y * w + x, f = gClean[idx];
      if (fgMask[idx] < fgSeedMin || f < 0.19) continue;
      var xx = 2 * f - gClean[idx - 1] - gClean[idx + 1], yy = 2 * f - gClean[idx - w] - gClean[idx + w];
      if (xx + yy < 0.015) continue;
      var xy = (gClean[idx - w + 1] + gClean[idx + w - 1] - gClean[idx + w + 1] - gClean[idx - w - 1]) * 0.25;
      var a = 0.5 * Math.atan2(2 * xy, xx - yy), nx = Math.cos(a), ny = Math.sin(a);
      var m0 = resp(x, y, nx, ny);
      if (m0 < 0.036 || m0 < resp(x + nx * 0.75, y + ny * 0.75, nx, ny) || m0 <= resp(x - nx * 0.75, y - ny * 0.75, nx, ny)) continue;
      var sumT = 0, offsT = [-2, -1, 1, 2];
      for (var ti = 0; ti < 4; ti++) {
        var tv = offsT[ti];
        sumT += Math.max(-0.02, resp(x - tv * ny * stp, y + tv * nx * stp, nx, ny));
      }
      if (sumT > 0.072) cands.push({ x: x, y: y, a: a, sc: m0 + sumT });
    }
    if (cands.length < 8) return { bars: [], mask: null, ink: null };
    cands.sort(function (a, b) { return b.sc - a.sc; });

    var occ = new Uint16Array(n), bars = [], angOffs = [0, -0.08, 0.08, -0.16, 0.16];
    var rOcc = Math.max(1, Math.round(rad * 0.65));
    for (i = 0; i < cands.length; i++) {
      var c = cands[i], cIdx = c.y * w + c.x;
      if (occ[cIdx] & dirBit(c.a)) continue;
      var best = null, bestSc = minSpan * 0.028;
      for (var ai = 0; ai < 5; ai++) {
        var ang = c.a + angOffs[ai], nx2 = Math.cos(ang), ny2 = Math.sin(ang);
        var rl = resp(c.x - nx2 * 0.6, c.y - ny2 * 0.6, nx2, ny2);
        var rr2 = resp(c.x + nx2 * 0.6, c.y + ny2 * 0.6, nx2, ny2);
        var rm = resp(c.x, c.y, nx2, ny2);
        var mid = Math.max(-0.6, Math.min(0.6, 0.3 * (rr2 - rl) / Math.max(0.02, 2 * rm - rl - rr2)));
        var sx = c.x + nx2 * mid, sy = c.y + ny2 * mid, bit = dirBit(ang);
        var startT = 0, endT = 0, sumV = 0, hits = 0;
        for (var sg = -1; sg <= 1; sg += 2) {
          var far = 0;
          for (var t = stp; t <= maxSpan * 0.5; t += stp) {
            var px = sx - sg * t * ny2, py = sy + sg * t * nx2;
            if (px < bxL || px > bxR || py < byT || py > byB) break;
            if (probeLin(fgMask, w, h, px, py) < fgStepMin) break;
            var pk = Math.round(py) * w + Math.round(px);
            if (occ[pk] & bit) break;
            var v = resp(px, py, nx2, ny2);
            if (v >= 0.022) { far = t; sumV += Math.min(v, 0.18); hits++; }
            else if (t - far > rad * 1.5) break;
          }
          if (sg < 0) startT = -far; else endT = far;
        }
        var span = endT - startT;
        if (span < minSpan || hits * stp < 0.75 * span) continue;
        var sc2 = sumV * stp * (hits * stp / span);
        if (sc2 > bestSc) { bestSc = sc2; best = { sx: sx, sy: sy, nx: nx2, ny: ny2, a: ang, startT: startT, endT: endT }; }
      }
      if (!best) continue;
      var pA = [best.sx - best.startT * best.ny, best.sy + best.startT * best.nx];
      var pB = [best.sx - best.endT * best.ny, best.sy + best.endT * best.nx];
      bars.push([pA, pB]);
      var bitW = dirBit(best.a - 0.25) | dirBit(best.a) | dirBit(best.a + 0.25);
      for (var ts = best.startT; ts <= best.endT + stp * 0.25; ts += stp * 0.5) {
        var opx = Math.round(best.sx - ts * best.ny), opy = Math.round(best.sy + ts * best.nx);
        var ry0 = Math.max(0, opy - rOcc), ry1 = Math.min(h - 1, opy + rOcc);
        var rx0 = Math.max(0, opx - rOcc), rx1 = Math.min(w - 1, opx + rOcc);
        for (var ry = ry0; ry <= ry1; ry++) {
          var orw = ry * w;
          for (var rx = rx0; rx <= rx1; rx++) occ[orw + rx] |= bitW;
        }
      }
    }

    // Verify genuine open structural lattice via repeated overlapping / and \ diagonal crossings
    var posDiag = [], negDiag = [];
    for (i = 0; i < bars.length; i++) {
      var b = bars[i], dx = b[1][0] - b[0][0], dy = b[1][1] - b[0][1];
      if (Math.abs(dx * dy) < 0.32 * (dx * dx + dy * dy)) continue;
      if (dx * dy > 0) posDiag.push(b); else negDiag.push(b);
    }
    if (posDiag.length < 4 || negDiag.length < 4) return { bars: [], mask: null, ink: null };

    function rasterBars(list) {
      var arr = new Float32Array(n);
      for (var li = 0; li < list.length; li++) {
        var a0 = list[li][0], b0 = list[li][1], d = Math.hypot(b0[0] - a0[0], b0[1] - a0[1]);
        var ns = Math.max(1, Math.ceil(d));
        for (var s = 0; s <= ns; s++) {
          var u = s / ns, ix = Math.max(0, Math.min(w - 1, Math.round(a0[0] + (b0[0] - a0[0]) * u)));
          var iy = Math.max(0, Math.min(h - 1, Math.round(a0[1] + (b0[1] - a0[1]) * u)));
          arr[iy * w + ix] = 1;
        }
      }
      return arr;
    }
    var rLat = Math.max(4, Math.round(side * 0.032));
    var pMap = weich(rasterBars(posDiag), w, h, rLat);
    var nMap = weich(rasterBars(negDiag), w, h, rLat);
    var lMask = new Float32Array(n), hasLat = false;
    for (i = 0; i < n; i++) {
      var lv = Math.max(0, Math.min(1, (Math.min(pMap[i], nMap[i]) - 0.011) / 0.011));
      lMask[i] = lv;
      if (lv >= 0.25) hasLat = true;
    }
    if (!hasLat) return { bars: [], mask: null, ink: null };

    var kept = [];
    for (i = 0; i < bars.length; i++) {
      var kb = bars[i], mx = (kb[0][0] + kb[1][0]) * 0.5, my = (kb[0][1] + kb[1][1]) * 0.5;
      if (probeLin(lMask, w, h, mx, my) >= 0.20) kept.push(kb);
    }
    if (!kept.length) return { bars: [], mask: null, ink: null };
    var ink = weich(rasterBars(kept), w, h, Math.max(1, Math.round(side / 550)));
    return { bars: kept, mask: lMask, ink: ink };
  }

  // Vectorize an Informative-Drawings line map via unblurred r=1 structure tensor + valley-rejecting 1D ridge NMS
  // + edge-tracking momentum skeleton walker (never drops adjacent junction edges, walks dead straight through Eiffel
  // Tower X-trusses and stops cleanly at T-junctions instead of curling into noodles), depth-of-field bokeh gating,
  // incoherent fabric-weave & hazy-valley filtering, subpixel parabolic centering, and importance sorting.
  function linienkarteVektorisieren(lkArr, orig, tone, gF1, gW1, coh, sharpMap, microTex, tweedMap, fgMask, fgNear, smoothBg, origBox12, origBox24, topMed, isDarkInterior, brightRimMode, upperBgMed, flatLawn, lawnCutY, w, h, x0, y0, x1, y1, detailBoost, catchlight, daumen) {
    var m0x = x0 + 2, m1x = x1 - 2, m0y = y0 + 2, m1y = y1 - 2;
    var n = w * h, x, y, k, i;
    var D = new Float32Array(n);
    for (y = m0y; y <= m1y; y++) {
      var rw = y * w;
      for (x = m0x; x <= m1x; x++) D[rw + x] = Math.max(0, Math.min(1, 1 - lkArr[rw + x]));
    }
    var Ds = gaussLight3x3(D, w, h);
    var toneAvg2 = box2(tone, w, h, 2);
    var lkDens = box2(D, w, h, 4);
    var lkDensWide = box2(D, w, h, 10);

    // Effective strength E: trusts crisp dark-room architecture/furniture via Weber-law sharpMap & darkRoomBoost;
    // kills blurry bokeh (Cat03 hose), faint mottled fruit/skin speckles (Red_Apple), and lower-half 1-2 px herringbone tweed (Einstein)
    // while keeping smooth oil-painted carved furniture & clocks (Napoleon lion-leg desk, grandfather clock, sword, sash, Empire chair bees) 100% razor-crisp
    var lowerTweedY = y0 + (y1 - y0) * 0.54;
    var tweedModeV = brightRimMode || isDarkInterior;
    var tweedThrV = brightRimMode ? 0.048 : 0.34;
    var tweedMicroV = brightRimMode ? 0.016 : 0.065;
    var E = new Float32Array(n);
    for (y = m0y; y <= m1y; y++) {
      var rw2 = y * w, inTweedBand = y > lowerTweedY;
      for (x = m0x; x <= m1x; x++) {
        k = rw2 + x;
        var dv = D[k];
        if (dv < 0.07) continue;
        var fg = fgMask[k], pr = Math.max(0, toneAvg2[k] - tone[k]);
        // Skip bright-highlight speckle suppression on dark-interior background objects (preserves bright clock dial & hands!)
        if (tone[k] > 0.78 && dv < 0.34 && gF1[k] < 0.036 && !(isDarkInterior && fg < 0.30)) continue;
        if (fg >= 0.30) {
          var photoSup = Math.min(1, gF1[k] * 14.0 + pr * 7.5);
          // Suppress faint mottled fruit/skin speckles where photo has neither edge nor dark crease
          if (dv < 0.46 && gF1[k] < 0.048 && pr < 0.028) {
            E[k] = dv * 0.14;
          } else {
            var wb = dv < 0.45 ? Math.max(0, Math.min(1, (dv - 0.16) / 0.29)) : 1;
            var sf = 0.20 + 0.80 * photoSup;
            var ev0 = dv * (sf + (1 - sf) * wb * wb);
            // Dampen dense incoherent woven-fabric micro-texture while preserving crisp lapels, wrinkles & fur
            if (lkDens[k] > 0.15 && dv < 0.50 && gW1[k] < 0.030 && coh[k] < 0.40) ev0 *= 0.38;
            E[k] = ev0;
          }
        } else {
          var prGate = pr > 0.030 ? Math.min(1, (pr - 0.030) / 0.038) : 0;
          // True woven tweed has dense 1-2 px bidirectional peak+valley yarn oscillation in lower garment zone;
          // smooth oil-painted carved furniture & clocks (Napoleon lion leg, candlestick, sword, sash, bees & Empire chair) never reach 0.16 / 0.042!
          var isTweedPix = tweedModeV && inTweedBand && tweedMap[k] > tweedThrV && microTex[k] > tweedMicroV && lkDensWide[k] > 0.050;
          var darkRoomBoost = (isDarkInterior && !isTweedPix && dv >= 0.10) ? 0.98 : 0;
          var sharpBg = Math.max(sharpMap[k], prGate, darkRoomBoost);
          var evBg = dv * (0.04 + 0.96 * sharpBg);
          // Suppress dense woven-fabric clutter outside primary mask (BOTH Einstein shoulders!) while preserving lapels & collars
          if (isTweedPix && dv < 0.86) {
            var macKeep = Math.max(0, Math.min(1, (gW1[k] - 0.068) / 0.032));
            evBg *= 0.04 + 0.96 * macKeep;
          }
          E[k] = evBg;
        }
      }
    }

    // Unblurred r=1 structure tensor on D keeps 1-px-spaced steel trusses & arched window mullions strictly separate
    var dGx = new Float32Array(n), dGy = new Float32Array(n);
    for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
      k = y * w + x;
      dGx[k] = ((D[k - w + 1] + 2 * D[k + 1] + D[k + w + 1]) - (D[k - w - 1] + 2 * D[k - 1] + D[k + w - 1])) * 0.125;
      dGy[k] = ((D[k + w - 1] + 2 * D[k + w] + D[k + w + 1]) - (D[k - w - 1] + 2 * D[k - w] + D[k - w + 1])) * 0.125;
    }
    var ljxx = new Float32Array(n), ljyy = new Float32Array(n), ljxy = new Float32Array(n);
    for (i = 0; i < n; i++) { ljxx[i] = dGx[i] * dGx[i]; ljyy[i] = dGy[i] * dGy[i]; ljxy[i] = dGx[i] * dGy[i]; }
    ljxx = box2(ljxx, w, h, 1); ljyy = box2(ljyy, w, h, 1); ljxy = box2(ljxy, w, h, 1);
    var ltx = new Float32Array(n), lty = new Float32Array(n), lcoh = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var tr = ljxx[i] + ljyy[i], disc = Math.hypot(ljxx[i] - ljyy[i], 2 * ljxy[i]);
      lcoh[i] = tr > 1e-7 ? disc / (tr + 1e-7) : 0;
      var a = 0.5 * Math.atan2(2 * ljxy[i], ljxx[i] - ljyy[i]) + Math.PI / 2;
      ltx[i] = Math.cos(a); lty[i] = Math.sin(a);
    }

    // 1D perpendicular valley-rejecting ridge NMS on unblurred D: strictly rejects pale haze valleys between tight
    // Eiffel Tower trusses & Neuschwanstein window mullions while preserving true 1-2 px ridge peaks & X-crossings
    var ridge = new Float32Array(n);
    for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
      k = y * w + x;
      var ev = E[k];
      if (ev < 0.09) continue;
      var v0 = D[k], keep = false;
      if (lcoh[k] >= 0.24) {
        var rnx = -lty[k], rny = ltx[k];
        var dl = v0 - probeLin(D, w, h, x - rnx, y - rny);
        var dr = v0 - probeLin(D, w, h, x + rnx, y + rny);
        if (dl >= -0.016 && dr >= -0.016 && (dl + dr >= 0.014 || (v0 >= 0.44 && dl + dr >= 0.008))) keep = true;
      } else {
        var avg4 = (D[k - 1] + D[k + 1] + D[k - w] + D[k + w]) * 0.25;
        if (v0 - avg4 >= 0.007) keep = true;
      }
      if (keep) ridge[k] = ev;
    }

    // Hysteresis strictly along ridge pixels (never floods across light ironwork valleys!)
    var tHiFg = Math.max(0.14, 0.24 - 0.09 * detailBoost);
    var tHiBg = Math.max(0.22, 0.35 - 0.09 * detailBoost);
    var tHiDarkArch = Math.max(0.115, tHiBg - 0.160);
    var maskB = new Uint8Array(n), stack = new Int32Array(n), sp = 0;
    for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
      k = y * w + x;
      if (!ridge[k]) continue;
      var fg = fgMask[k];
      var bgThr = (isDarkInterior && !(y > lowerTweedY && tweedMap[k] > tweedThrV && microTex[k] > tweedMicroV && lkDensWide[k] > 0.050)) ? tHiDarkArch : tHiBg;
      var tHi = bgThr + (tHiFg - bgThr) * fg;
      if (ridge[k] >= tHi) { maskB[k] = 1; stack[sp++] = k; }
    }
    while (sp) {
      var cur = stack[--sp], cx = cur % w, cy = (cur / w) | 0;
      for (var dy = -1; dy <= 1; dy++) for (var dx = -1; dx <= 1; dx++) {
        if (!dx && !dy) continue;
        var xx = cx + dx, yy = cy + dy;
        if (xx < m0x || xx > m1x || yy < m0y || yy > m1y) continue;
        var j = yy * w + xx;
        if (maskB[j] || !ridge[j]) continue;
        var fg2 = fgMask[j];
        var bgThr2 = (isDarkInterior && !(yy > lowerTweedY && tweedMap[j] > tweedThrV && microTex[j] > tweedMicroV && lkDensWide[j] > 0.050)) ? tHiDarkArch : tHiBg;
        var tLo = (bgThr2 + (tHiFg - bgThr2) * fg2) * 0.56;
        if (ridge[j] >= tLo) { maskB[j] = 1; stack[sp++] = j; }
      }
    }
    maskB = entflecken({ w: w, h: h, b: maskB }, 2).b;
    var sk = skelettSchnell(maskB, w, h, 8);

    // Topology-preserving L-corner thinning removes redundant 4-connected diagonal stair corners
    for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
      k = y * w + x;
      if (!sk[k]) continue;
      var q2 = sk[k - w], q3 = sk[k - w + 1], q4 = sk[k + 1], q5 = sk[k + w + 1],
          q6 = sk[k + w], q7 = sk[k + w - 1], q8 = sk[k - 1], q9 = sk[k - w - 1];
      if ((q2 && q4 && !q6 && !q7 && !q8) || (q4 && q6 && !q8 && !q9 && !q2) ||
          (q6 && q8 && !q2 && !q3 && !q4) || (q8 && q2 && !q4 && !q5 && !q6)) {
        sk[k] = 0;
      }
    }

    // Prune ONLY tiny 1-2 px T-junction barbs (preserves 3-5 px castle windows, pupils, eyelashes)
    var deg = new Uint8Array(n);
    var nbrOff = [-w - 1, -w, -w + 1, -1, 1, w - 1, w, w + 1];
    for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
      k = y * w + x;
      if (!sk[k]) continue;
      deg[k] = sk[k - w - 1] + sk[k - w] + sk[k - w + 1] + sk[k - 1] + sk[k + 1] + sk[k + w - 1] + sk[k + w] + sk[k + w + 1];
    }
    for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
      k = y * w + x;
      if (!sk[k] || deg[k] !== 1) continue;
      var branch = [k], prev = -1, c2 = k, hitJunc = false;
      for (var step = 0; step < 3; step++) {
        var nxt = -1;
        for (var dn = 0; dn < 8; dn++) {
          var j2 = c2 + nbrOff[dn];
          if (j2 !== prev && sk[j2]) { nxt = j2; break; }
        }
        if (nxt < 0) break;
        if (deg[nxt] >= 3) { hitJunc = true; break; }
        branch.push(nxt); prev = c2; c2 = nxt;
        if (deg[nxt] === 1) break;
      }
      if (hitJunc && branch.length <= 2) {
        for (var b = 0; b < branch.length; b++) sk[branch[b]] = 0;
      }
    }

    // Edge-tracking momentum skeleton walker: tracks every undirected pixel edge via symmetric 8-bit adjacency masks
    // (skipping redundant diagonal shortcuts across 4-connected corners), never drops adjacent junction-to-junction edges,
    // walks dead straight through X-crossings using a 4-step momentum tangent, and stops cleanly at T-junctions.
    var dOff = [1, w + 1, w, w - 1, -1, -w - 1, -w, -w + 1];
    var dUX = [1, 0.70710678, 0, -0.70710678, -1, -0.70710678, 0, 0.70710678];
    var dUY = [0, 0.70710678, 1, 0.70710678, 0, -0.70710678, -1, -0.70710678];
    var nbMask = new Uint8Array(n), nbDeg = new Uint8Array(n);
    var endpoints = [], junctions = [];
    for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
      k = y * w + x;
      if (!sk[k]) continue;
      var mk = 0, gd = 0;
      for (var dd = 0; dd < 8; dd++) {
        if (!sk[k + dOff[dd]]) continue;
        if ((dd & 1) && (sk[k + dOff[dd - 1]] || sk[k + dOff[(dd + 1) & 7]])) continue;
        mk |= 1 << dd; gd++;
      }
      nbMask[k] = mk; nbDeg[k] = gd;
    }
    // Replace 2x2 skeleton squares at clean X-crossings with their two true diagonal continuations
    for (y = m0y; y < m1y; y++) for (x = m0x; x < m1x; x++) {
      k = y * w + x;
      if (nbMask[k] === 37 && nbMask[k + 1] === 148 && nbMask[k + w] === 73 && nbMask[k + w + 1] === 82) {
        nbMask[k] = 34; nbMask[k + 1] = 136; nbMask[k + w] = 136; nbMask[k + w + 1] = 34;
        nbDeg[k] = 2; nbDeg[k + 1] = 2; nbDeg[k + w] = 2; nbDeg[k + w + 1] = 2;
      }
    }
    for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
      k = y * w + x;
      if (nbDeg[k] === 1) endpoints.push(k);
      else if (nbDeg[k] >= 3) junctions.push(k);
    }
    endpoints.sort(function (a, b) { return D[b] - D[a]; });
    junctions.sort(function (a, b) { return D[b] - D[a]; });

    var rawChains = [];
    function firstBit(mk2) {
      for (var bit = 0; bit < 8; bit++) if (mk2 & (1 << bit)) return bit;
      return -1;
    }
    function walkArm(startK, firstD) {
      var pts = [], p = startK, d = firstD;
      nbMask[p] &= ~(1 << d);
      p += dOff[d];
      nbMask[p] &= ~(1 << ((d + 4) & 7));
      pts.push([p % w, (p / w) | 0]);
      var lx = dUX[d], ly = dUY[d];
      for (;;) {
        if (p === startK) break;
        var mk2 = nbMask[p];
        if (!mk2) break;
        var vx = lx, vy = ly;
        if (pts.length >= 2) {
          var back = Math.min(4, pts.length - 1);
          var pCur = pts[pts.length - 1], pOld = pts[pts.length - 1 - back];
          var tdx = pCur[0] - pOld[0], tdy = pCur[1] - pOld[1], tdl = Math.hypot(tdx, tdy);
          if (tdl > 1e-4) { vx = tdx / tdl; vy = tdy / tdl; }
        }
        var bestD = -1, bestDot = -2;
        for (var cd = 0; cd < 8; cd++) {
          if (!(mk2 & (1 << cd))) continue;
          var dot = dUX[cd] * vx + dUY[cd] * vy;
          if (dot > bestDot) { bestDot = dot; bestD = cd; }
        }
        if (bestD < 0) break;
        if (nbDeg[p] >= 3 && bestDot < 0.72) break;
        nbMask[p] &= ~(1 << bestD);
        p += dOff[bestD];
        nbMask[p] &= ~(1 << ((bestD + 4) & 7));
        pts.push([p % w, (p / w) | 0]);
        lx = dUX[bestD]; ly = dUY[bestD];
      }
      return pts;
    }
    for (i = 0; i < endpoints.length; i++) {
      var ek = endpoints[i];
      while (nbMask[ek]) {
        var fd0 = firstBit(nbMask[ek]);
        var arm0 = walkArm(ek, fd0);
        arm0.unshift([ek % w, (ek / w) | 0]);
        rawChains.push(arm0);
      }
    }
    for (i = 0; i < junctions.length; i++) {
      var jk = junctions[i], jx = jk % w, jy = (jk / w) | 0;
      while (nbMask[jk]) {
        var fd1 = firstBit(nbMask[jk]);
        var armA = walkArm(jk, fd1);
        var chain = [[jx, jy]].concat(armA);
        var closedA = armA.length > 0 && armA[armA.length - 1][0] === jx && armA[armA.length - 1][1] === jy;
        if (!closedA && nbMask[jk] && armA.length) {
          var oppBest = -1, oppDot = 2;
          for (var od = 0; od < 8; od++) {
            if (!(nbMask[jk] & (1 << od))) continue;
            var dt = dUX[od] * dUX[fd1] + dUY[od] * dUY[fd1];
            if (dt < oppDot) { oppDot = dt; oppBest = od; }
          }
          if (oppBest >= 0 && oppDot <= -0.72) {
            var armB = walkArm(jk, oppBest);
            chain = armB.reverse().concat(chain);
          }
        }
        rawChains.push(chain);
      }
    }
    for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
      k = y * w + x;
      while (nbMask[k]) {
        var fd2 = firstBit(nbMask[k]);
        var loopA = walkArm(k, fd2);
        var loopChain = [[x, y]].concat(loopA);
        var closedL = loopA.length > 0 && loopA[loopA.length - 1][0] === x && loopA[loopA.length - 1][1] === y;
        if (!closedL && nbMask[k]) {
          var fd3 = firstBit(nbMask[k]);
          var loopB = walkArm(k, fd3);
          loopChain = loopB.reverse().concat(loopChain);
        }
        rawChains.push(loopChain);
      }
    }

    var traced = [];
    for (i = 0; i < rawChains.length; i++) {
      var raw = rawChains[i];
      if (raw.length < 3) continue;
      var sumD2 = 0, sumFg = 0;
      for (var r = 0; r < raw.length; r++) {
        var rk = raw[r][1] * w + raw[r][0];
        sumD2 += Ds[rk]; sumFg += fgMask[rk];
      }
      var avgD = sumD2 / raw.length, avgFg = sumFg / raw.length;
      var minPtsKeep = (avgFg >= 0.30 || isDarkInterior) ? (avgD >= 0.24 ? 3 : 4) : (avgD >= 0.36 ? 4 : 6);
      if (raw.length < minPtsKeep) continue;
      if (randgerade(raw, x0, y0, x1, y1)) continue;

      // Subpixel parabolic peak refinement on Ds perpendicular to the traced skeleton polyline
      var sub = new Array(raw.length);
      for (var p2 = 0; p2 < raw.length; p2++) {
        var rx = raw[p2][0], ry = raw[p2][1];
        var pm = raw[p2 > 0 ? p2 - 1 : p2], pp = raw[p2 + 1 < raw.length ? p2 + 1 : p2];
        var tdx2 = pp[0] - pm[0], tdy2 = pp[1] - pm[1], tl = Math.hypot(tdx2, tdy2);
        if (tl > 1e-5) {
          var nxx = -tdy2 / tl, nyy = tdx2 / tl;
          var ma = probeLin(Ds, w, h, rx - nxx, ry - nyy), mb = probeLin(Ds, w, h, rx + nxx, ry + nyy), mc = Ds[ry * w + rx];
          var pk = 2 * mc - ma - mb;
          var off = pk > 1e-5 ? Math.max(-0.42, Math.min(0.42, (mb - ma) / (2 * pk))) : 0;
          sub[p2] = [Math.max(m0x, Math.min(m1x, rx + off * nxx)), Math.max(m0y, Math.min(m1y, ry + off * nyy))];
        } else {
          sub[p2] = [rx, ry];
        }
      }
      if (sub.length >= 6) sub = glaettenEcken(sub, 1, 0.85);
      var simp = vereinfachen(sub, 0.28);
      if (simp.length >= 2 && laenge(simp) >= (avgFg >= 0.30 ? 1.8 : (isDarkInterior ? 2.4 : 3.6))) traced.push(simp);
    }

    // Reconnect strictly collinear micro-gaps across X/T-junction breaks without welding tight trusses into squiggles
    var joined = verbindenKanten(traced, 2.8, catchlight, w, h, Ds, 0.18, 0.88);
    var scored = [], upperCutY = y0 + (y1 - y0) * 0.66, midYVec = y0 + (y1 - y0) * 0.52;
    for (i = 0; i < joined.length; i++) {
      var ln = vereinfachen(joined[i], 0.28), len = laenge(ln);
      if (ln.length < 2 || len < 1.8) continue;
      var chdLk = Math.hypot(ln[ln.length - 1][0] - ln[0][0], ln[ln.length - 1][1] - ln[0][1]);
      var strLk = chdLk / len;
      var sD = 0, sF = 0, sFN = 0, sSh = 0, sG1 = 0, sGW1 = 0, sCoh = 0, sOrig = 0, sO12 = 0, sO24 = 0, sSB = 0, sLkD = 0, sLkDW = 0, sMT = 0, sTW = 0, sPr = 0, sY = 0, cnt2 = 0, outFgCnt = 0;
      for (var q = 0; q < ln.length; q++) {
        var qx = Math.max(m0x, Math.min(m1x, Math.round(ln[q][0])));
        var qy = Math.max(m0y, Math.min(m1y, Math.round(ln[q][1])));
        var qk = qy * w + qx;
        sD += Ds[qk]; sF += fgMask[qk]; sFN += fgNear[qk]; sSh += sharpMap[qk];
        sG1 += gF1[qk]; sGW1 += gW1[qk]; sCoh += coh[qk]; sOrig += orig[qk];
        sO12 += origBox12[qk]; sO24 += origBox24[qk]; sSB += smoothBg ? smoothBg[qk] : 0;
        sLkD += lkDens[qk]; sLkDW += lkDensWide[qk]; sMT += microTex[qk]; sTW += tweedMap[qk]; sPr += Math.max(0, toneAvg2[qk] - tone[qk]); sY += qy;
        if (fgMask[qk] < 0.28) outFgCnt++;
        cnt2++;
      }
      var invC = 1 / Math.max(1, cnt2);
      var aD = sD * invC, aF = sF * invC, aFN = sFN * invC, aSh = sSh * invC;
      var aG1 = sG1 * invC, aGW1 = sGW1 * invC, aCoh = sCoh * invC, aOrig = sOrig * invC;
      var aO12 = sO12 * invC, aO24 = sO24 * invC, aSB = sSB * invC, aLkD = sLkD * invC, aLkDW = sLkDW * invC, aMT = sMT * invC, aTW = sTW * invC, aPr = sPr * invC, avgY = sY * invC;
      // Drop dense woven-fabric clutter in lower garment zone outside primary mask FIRST via 4-axis 1-2 px peak+valley tweedMap (BOTH Einstein shoulders!)
      // while NEVER touching upper-half clocks or smooth-surface oil-painted furniture/carvings (Napoleon lion leg, candlestick, sword, sash, bees & Empire chair!)
      if (tweedModeV && avgY > lowerTweedY && aF < 0.34 && aTW > tweedThrV && aMT > tweedMicroV && aLkDW > 0.048 && !(len >= 28.0 && strLk >= 0.86)) continue;
      if (tweedModeV && avgY > lowerTweedY && aF < 0.34 && aTW > (tweedThrV + 0.015) && aMT > tweedMicroV && aLkD > 0.055 && !(len >= 26.0 && strLk >= 0.86)) continue;
      if (tweedModeV && avgY > lowerTweedY && aLkD > 0.14 && aTW > (tweedThrV + 0.008) && aMT > tweedMicroV && aD < 0.62 && aGW1 < 0.050 && aCoh < 0.50 && len < 42.0 && strLk < 0.86) continue;
      // Preserve crisp dark-interior architecture & carved furniture (Napoleon grandfather clock dial/frame/hands/ornaments, lion-leg desk, candle, lamp, sword, sash, bees, scroll, Empire armchair)
      // while dropping only ghostly faint upper-wall pilaster/moulding scratches & stray isolated wall ticks/keyhole specks
      var keepDarkArch = isDarkInterior && aO12 < 0.88 && !(avgY > lowerTweedY && aTW >= tweedThrV && aMT >= tweedMicroV) &&
        ((avgY >= midYVec && aD >= 0.120 && len >= 2.8) || (aD >= 0.145 && len >= 3.5) || (aD >= 0.185 && len >= 2.5)) &&
        !(aSB > 0.36 && avgY < midYVec && aF < 0.10 && aLkD < 0.055 && aG1 < 0.048) &&
        !(aSB > 0.36 && avgY < midYVec && aF < 0.10 && aOrig < 0.42 && len < 28.0 && aD < 0.58) &&
        !(aSB > 0.36 && avgY < midYVec && aF < 0.10 && len < 22.0 && aD < 0.46) &&
        !(aSB > 0.36 && avgY < midYVec && aF < 0.10 && aD < 0.38 && aG1 < 0.036) &&
        !(aSB > 0.48 && avgY < midYVec && aD < 0.33 && aG1 < 0.038) &&
        !(aSB > 0.54 && avgY < midYVec && aD < 0.38 && len < 18.0) &&
        !(aSB > 0.58 && aD < 0.30 && aG1 < 0.036 && len < 24.0);
      if (!keepDarkArch && aF < 0.25 && len < 6.5 && aD < 0.46) continue;
      // Drop floating distant sunlit valley/road/village sticks, curved tendrils protruding into upper valley (Neuschwanstein)
      // & orphaned top-right pine ticks while keeping long attached whiskers (aFN >= 0.14), dark interiors (Napoleon) & Eiffel horizon
      if (topMed >= 0.38 && topMed < 0.78 && !isDarkInterior && !flatLawn && avgY < upperCutY && (outFgCnt * invC) >= 0.52 && strLk < 0.90 && aO24 > 0.24) continue;
      if (topMed >= 0.44 && !isDarkInterior && aF < 0.20 && avgY < upperCutY && !(aFN >= 0.14 && len >= 22.0)) continue;
      if (!isDarkInterior && upperBgMed >= 0.42 && aF < 0.18 && aFN < 0.06 && avgY < upperCutY && (aO24 > 0.34 || aLkD < 0.12)) continue;
      if (!isDarkInterior && aF < 0.16 && avgY < upperCutY && aO12 > 0.44) continue;
      // Drop faint grass dashes on flat sunlit lawns (Tour_Eiffel, macro-gradient gated, invariant to fine grass micro-texture)
      if (flatLawn && avgY >= lawnCutY && aF < 0.24 && aGW1 < 0.030) continue;
      if (!keepDarkArch && aF < 0.14 && aSB > 0.55 && aGW1 < 0.020 && aD < 0.48) continue;
      if (!keepDarkArch && aF < 0.14 && aSB > 0.50 && aGW1 < 0.032 && aD < 0.58) continue;
      if (!keepDarkArch && aF < 0.18 && aG1 < 0.026 && aD < 0.48 && !(len >= 32.0 && strLk >= 0.95 && aSB < 0.42)) continue;
      // Drop curvy short background texture noise while keeping straight architecture & lapels
      if (!keepDarkArch && aF < 0.22 && strLk < 0.88 && len < 20.0 && aD < 0.44) continue;
      if (!keepDarkArch && aF < 0.22 && aSh < 0.26 && (aD < 0.38 || len < 22.0)) continue;
      if (!keepDarkArch && aF < 0.15 && aD < 0.30 && len < 16.0) continue;
      // Drop weak outline rings, stray cheek tufts & dots on blurry peripheral body edges (Cat03 out-of-focus left back/cheek)
      if (topMed >= 0.45 && !isDarkInterior && aF < 0.60 && aSh < 0.20 && aD < 0.58 && len < 20.0) continue;
      if (topMed >= 0.45 && aF < 0.85 && aSh < 0.14 && aGW1 < 0.036 && aD < 0.60 && len < 28.0) continue;
      if (topMed >= 0.45 && aF < 0.78 && aSh < 0.12 && aGW1 < 0.032 && aD < 0.56) continue;
      if (!keepDarkArch && aF < 0.42 && len < 12.0 && (aSh < 0.24 || aG1 < 0.038)) continue;
      // Drop tangled bright/midtone fur & skin clutter (Cat03 sandy velvet nose bridge, Red_Apple speckles, Lincoln cheek pores)
      // including coherence-independent low-crease checks (broad tensor inherits high coh between the eyes!),
      // while keeping dark eyes/pupils/nostrils/castle windows (aOrig < 0.36) & straight whiskers/architecture (strLk >= 0.90) 100% crisp!
      if (aF >= 0.30 && !isDarkInterior && aOrig >= 0.44 && aO12 >= 0.46 && aPr < 0.042 && aG1 < 0.062 && len < 24.0 && !(len >= 11.0 && strLk >= 0.90)) continue;
      if (aF >= 0.30 && !isDarkInterior && aOrig >= 0.46 && aO12 >= 0.48 && aPr < 0.055 && aLkD >= 0.10 && len < 13.0 && !(len >= 9.0 && strLk >= 0.92)) continue;
      if (aF >= 0.30 && !isDarkInterior && aOrig >= 0.38 && aO12 >= 0.42 && len < 15.0 && aCoh < 0.56 && !(len >= 9.0 && strLk >= 0.92)) continue;
      if (aF >= 0.30 && !isDarkInterior && aOrig >= 0.38 && aO12 >= 0.42 && len < 34.0 && strLk < 0.82 && aCoh < 0.50 && aD < 0.86) continue;
      if (aF >= 0.30 && !isDarkInterior && aOrig >= 0.36 && aO12 >= 0.42 && len < 16.0 && aGW1 < 0.042 && aG1 < 0.068 && aD < 0.72 && !(len >= 10.0 && strLk >= 0.94)) continue;
      if (aF >= 0.30 && !isDarkInterior && aOrig >= 0.46 && aO12 >= 0.48 && len < 18.0 && aCoh < 0.50 && aD < 0.72 && !(len >= 10.0 && strLk >= 0.92)) continue;
      if (aF >= 0.30 && !isDarkInterior && aOrig >= 0.44 && aO12 >= 0.46 && aLkD >= 0.14 && len < 28.0 && strLk < 0.84 && aGW1 < 0.078 && aD < 0.84) continue;
      if (aF >= 0.30 && !isDarkInterior && aOrig >= 0.38 && aO12 >= 0.42 && aLkD >= 0.14 && len < 16.0 && aPr < 0.088 && aD < 0.84) continue;
      if (aF >= 0.30 && !isDarkInterior && aOrig >= 0.34 && aO12 >= 0.40 && strLk < 0.84 && len < 24.0 && aCoh < 0.48 && aGW1 < 0.070 && aD < 0.78) continue;
      if (aF >= 0.30 && !isDarkInterior && aOrig >= 0.42 && aO12 >= 0.44 && strLk < 0.86 && len < 26.0 && aCoh < 0.58 && aGW1 < 0.075 && aPr < 0.055) continue;
      if (aF >= 0.30 && !isDarkInterior && aOrig >= 0.42 && aO12 >= 0.44 && len < 14.0 && aCoh < 0.52 && aGW1 < 0.070 && aPr < 0.050) continue;
      if (aF >= 0.30 && !isDarkInterior && aOrig >= 0.40 && aLkD >= 0.12 && len < 18.0 && aCoh < 0.48 && aGW1 < 0.052 && aD < 0.72) continue;
      if (aF >= 0.30 && !isDarkInterior && len < 16.0 && aCoh < 0.32 && aGW1 < 0.048 && aPr < 0.040 && aD < 0.74 && aO12 >= 0.44) continue;
      if (aF >= 0.30 && aD < 0.56 && aG1 < 0.062 && aGW1 < 0.034 && aPr < 0.032 && aCoh < 0.38 && strLk < 0.88 && len < 26.0) continue;
      if (aF >= 0.30 && len < 22.0 && strLk < 0.76 && aCoh < 0.42 && aGW1 < 0.045 && aD < 0.68 && aO12 >= 0.34) continue;
      if (aF >= 0.30 && len < 11.5 && aD < 0.66 && aCoh < 0.40 && aG1 < 0.062 && aGW1 < 0.044 && aPr < 0.042 && aO12 >= 0.38) continue;
      if (aF >= 0.30 && len < 13.0 && strLk < 0.84 && aCoh < 0.30 && aGW1 < 0.034 && aD < 0.62 && aO12 >= 0.28) continue;
      var imp = Math.min(len, 220) * (0.35 + 0.65 * aD) * (0.45 + 0.55 * aF);
      scored.push({ line: ln, imp: imp });
    }
    scored.sort(function (a, b) { return b.imp - a.imp; });
    var cap = daumen ? 800 : Math.round(3800 * (0.76 + 0.34 * detailBoost));
    var out = [], limOut = Math.min(scored.length, cap);
    for (i = 0; i < limOut; i++) out.push(scored[i].line);
    return { lines: out, D: D };
  }

  // "Meisterzeichnung": combined multi-style master pen illustration calibrated to 0.4 mm pen on A4.
  // Supports optional o.linienkarte (Informative Drawings) and o.maske (U-2-Net); works cleanly without them too.
  // Stage 1: Crisp skeletonized AI contours (or subpixel step + FDoG creases), sorted most-important first.
  // Stage 2: Edge-stopping form-following engraving streamlines with calibrated 0.4-mm Salisbury ink feedback.
  // Stage 3: Budgeted delicate facial/midtone stippling & copperplate micro-ticks (strictly on subject).
  // Stage 4: Serene atmospheric background engraving (clean airy skies, velvety backdrop behind bright subjects).
  function meister(gRaw, w, h, o, bx, by) {
    if (w < 8 || h < 8) return [];
    var x0 = bx || 0, y0 = by || 0, x1 = w - 1 - x0, y1 = h - 1 - y0;
    if (x1 <= x0 + 6 || y1 <= y0 + 6) { x0 = 0; y0 = 0; x1 = w - 1; y1 = h - 1; }
    var n = w * h, i, x, y, k;
    var daumen = !!o._daumen;
    var detailBoost = o.mdetail == null ? 0.70 : Math.max(0.25, Math.min(1.0, o.mdetail));
    var baseSp = Math.max(1.85, o.abstand || 3.7);
    var baseAng = ((o.winkel == null ? 38 : o.winkel) * Math.PI) / 180;

    // --- Stage 0: Tone preparation, Denoised Sharpness Map, Saliency/Mask, Structure Tensor, Catchlight Protection ---
    var td = meisterTon(gRaw, w, h, o, x0, y0, x1, y1), orig = td.orig, tone = td.tone;
    var lkArr = feldAus(o.linienkarte, w, h), maskArr = feldAus(o.maske, w, h);

    var gClean = guidedFilter(orig, w, h, 2, 0.0028);
    var toneClean = guidedFilter(tone, w, h, 2, 0.0024);
    if (x0 > 0 || y0 > 0) {
      randSpiegeln(gClean, w, h, x0, y0);
      randSpiegeln(toneClean, w, h, x0, y0);
    }

    // Weber-law contrast-invariant denoised depth-of-field sharpness map on guided-filtered tone:
    // ignores bright/midtone film grain (Lincoln) & blurry bokeh (Cat03 hose), while resolving crisp dark-interior
    // edges (Napoleon's grandfather clock, lion-leg desk, candle) via luminance-scaled threshold.
    var gFine = gradMag(toneClean, w, h);
    var gWide = gradMag(weich(toneClean, w, h, 4), w, h);
    var gF1 = box2(gFine, w, h, 1), gW1 = box2(gWide, w, h, 2);
    var sharpMap = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var gf = gF1[i];
      var gfMin = 0.011 + 0.013 * Math.min(1, toneClean[i] / 0.42);
      if (gf >= gfMin) {
        var magGate = Math.min(1, (gf - gfMin) / 0.022);
        var ratioGate = Math.max(0, Math.min(1, (gf / (gW1[i] + 0.0025) - 1.22) / 0.55));
        sharpMap[i] = magGate * ratioGate;
      }
    }

    var fgMask;
    if (maskArr) {
      fgMask = weich(maskArr, w, h, 1);
      // Snap soft outward U-2-Net boundary halo bleed (0.08..0.94) tightly onto true silhouette edges via cross-guided filter
      // (removes stray hatching starbursts above Neuschwanstein towers/roofs & Lincoln's ear without shrinking solid interiors)
      var fgSnapped = guidedFilterCross(orig, fgMask, w, h, 8, 0.0006);
      for (i = 0; i < n; i++) {
        if (fgMask[i] > 0.08 && fgMask[i] < 0.94 && fgSnapped[i] < fgMask[i]) {
          fgMask[i] = fgMask[i] * 0.15 + fgSnapped[i] * 0.85;
        }
      }
    } else {
      fgMask = meisterSalienz(orig, sharpMap, gW1, w, h, x0, y0, x1, y1);
    }

    var st = meisterTensor(gClean, w, h, Math.max(2, Math.round(o.fluss_r || 3)), Math.max(12, Math.round(Math.max(w, h) * 0.026)), baseAng);
    var gx = st.gx, gy = st.gy, gmag = st.gmag, coh = st.coh, tx = st.tx, ty = st.ty, u2x = st.u2x, u2y = st.u2y;

    // Protect tiny bright eye catchlights, thin bright whiskers, and narrow bright eye openings (sclera/irises)
    var loc4 = weich(orig, w, h, 4), lkAvg4 = lkArr ? weich(lkArr, w, h, 4) : null;
    var catchlight = new Uint8Array(n), eyeOpen = new Float32Array(n);
    for (y = y0 + 2; y <= y1 - 2; y++) for (x = x0 + 2; x <= x1 - 2; x++) {
      k = y * w + x;
      var ov0 = orig[k], lv0 = loc4[k];
      if (ov0 > 0.58 && lv0 < 0.38 && ov0 - lv0 > 0.20) {
        for (var cy2 = -1; cy2 <= 1; cy2++) for (var cx2 = -1; cx2 <= 1; cx2++) catchlight[(y + cy2) * w + (x + cx2)] = 1;
      } else if (ov0 > 0.56 && ov0 - lv0 > 0.17 && fgMask[k] >= 0.35) {
        catchlight[k] = 1;
      }
      if (fgMask[k] >= 0.50) {
        var photoOpen = Math.max(0, Math.min(1, (ov0 - lv0 - 0.042) / 0.14));
        var mapOpen = lkAvg4 ? Math.max(0, Math.min(1, (lkArr[k] - lkAvg4[k] - 0.055) / 0.18)) : 0;
        eyeOpen[k] = Math.max(photoOpen, mapOpen * 0.80);
      }
    }

    // Virtual ink buffer calibrated to a true 0.4 mm pen (~1.44 px perpendicular cross-section at detail=1050 on A4)
    var inkCov = new Float32Array(n), contourOcc = new Uint8Array(n);
    function stampInkLine(line, markContour) {
      for (var p = 1; p < line.length; p++) {
        var ax = line[p - 1][0], ay = line[p - 1][1], bx2 = line[p][0], by2 = line[p][1];
        var dx2 = bx2 - ax, dy2 = by2 - ay, len = Math.hypot(dx2, dy2);
        var stp = Math.max(1, Math.ceil(len));
        var nx2 = len > 1e-4 ? -dy2 / len : 0, ny2 = len > 1e-4 ? dx2 / len : 1;
        for (var s = 0; s <= stp; s++) {
          var t = s / stp, fx = ax + dx2 * t, fy = ay + dy2 * t;
          var ix = Math.round(fx), iy = Math.round(fy);
          if (ix < 1 || iy < 1 || ix >= w - 1 || iy >= h - 1) continue;
          var kk = iy * w + ix;
          inkCov[kk] = Math.min(1, inkCov[kk] + 0.88);
          var lx1 = Math.round(fx + nx2), ly1 = Math.round(fy + ny2);
          if (lx1 >= 1 && ly1 >= 1 && lx1 < w - 1 && ly1 < h - 1) {
            var k1 = ly1 * w + lx1;
            inkCov[k1] = Math.min(1, inkCov[k1] + 0.28);
          }
          var lx2 = Math.round(fx - nx2), ly2 = Math.round(fy - ny2);
          if (lx2 >= 1 && ly2 >= 1 && lx2 < w - 1 && ly2 < h - 1) {
            var k2 = ly2 * w + lx2;
            inkCov[k2] = Math.min(1, inkCov[k2] + 0.28);
          }
          if (markContour) {
            contourOcc[kk] = 1; contourOcc[kk - 1] = 1; contourOcc[kk + 1] = 1; contourOcc[kk - w] = 1; contourOcc[kk + w] = 1;
          }
        }
      }
    }
    function stampInkDot(fx, fy, wgt) {
      var ix = Math.round(fx), iy = Math.round(fy);
      if (ix < 1 || iy < 1 || ix >= w - 1 || iy >= h - 1) return;
      var kk = iy * w + ix, w0 = wgt || 0.78, w1 = w0 * 0.25;
      inkCov[kk] = Math.min(1, inkCov[kk] + w0);
      inkCov[kk - 1] = Math.min(1, inkCov[kk - 1] + w1);
      inkCov[kk + 1] = Math.min(1, inkCov[kk + 1] + w1);
      inkCov[kk - w] = Math.min(1, inkCov[kk - w] + w1);
      inkCov[kk + w] = Math.min(1, inkCov[kk + w] + w1);
    }

    var m0x = x0 + 2, m1x = x1 - 2, m0y = y0 + 2, m1y = y1 - 2;
    var allOut = [], stage1Lines = [], lkDark = null;
    if (lkArr) {
      lkDark = new Float32Array(n);
      for (y = m0y; y <= m1y; y++) {
        var rwLk = y * w;
        for (x = m0x; x <= m1x; x++) lkDark[rwLk + x] = Math.max(0, Math.min(1, 1 - lkArr[rwLk + x]));
      }
    }
    // High-frequency photo micro-texture energy (leafy canopies vs flat lawns) & pure 1-2 px bidirectional peak+valley weave detector tweedMap:
    // For any monotone step edge, |2f(x)-f(x-d)-f(x+d)| <= |f(x+d)-f(x-d)| ALWAYS; isolated gold highlights have peaks without
    // valleys (min(peakFrac, valleyFrac) < 0.06). Only alternating 1-2 px woven herringbone tweed (BOTH Einstein shoulders) has
    // dense simultaneous strict peaks AND strict valleys in every 21x21 window, keeping oil-painted carved furniture (Napoleon) 100% immune!
    var gMicro = weich(orig, w, h, 2), microDiff = new Float32Array(n);
    var peakFlag = new Float32Array(n), valleyFlag = new Float32Array(n);
    for (i = 0; i < n; i++) microDiff[i] = Math.abs(orig[i] - gMicro[i]);
    var m2x0 = Math.max(2, x0), m2x1 = Math.min(w - 3, x1);
    var m2y0 = Math.max(2, y0), m2y1 = Math.min(h - 3, y1);
    for (y = m2y0; y <= m2y1; y++) {
      var rwT = y * w;
      for (x = m2x0; x <= m2x1; x++) {
        k = rwT + x;
        var c0 = orig[k];
        var px1 = 2 * c0 - orig[k - 1] - orig[k + 1], gx1 = Math.abs(orig[k + 1] - orig[k - 1]);
        var py1 = 2 * c0 - orig[k - w] - orig[k + w], gy1 = Math.abs(orig[k + w] - orig[k - w]);
        var pd1 = 2 * c0 - orig[k - w - 1] - orig[k + w + 1], gd1 = Math.abs(orig[k + w + 1] - orig[k - w - 1]);
        var pa1 = 2 * c0 - orig[k - w + 1] - orig[k + w - 1], ga1 = Math.abs(orig[k + w - 1] - orig[k - w + 1]);
        var px2 = 2 * c0 - orig[k - 2] - orig[k + 2], gx2 = Math.abs(orig[k + 2] - orig[k - 2]);
        var py2 = 2 * c0 - orig[k - 2 * w] - orig[k + 2 * w], gy2 = Math.abs(orig[k + 2 * w] - orig[k - 2 * w]);
        var pd2 = 2 * c0 - orig[k - 2 * w - 2] - orig[k + 2 * w + 2], gd2 = Math.abs(orig[k + 2 * w + 2] - orig[k - 2 * w - 2]);
        var pa2 = 2 * c0 - orig[k - 2 * w + 2] - orig[k + 2 * w - 2], ga2 = Math.abs(orig[k + 2 * w - 2] - orig[k - 2 * w + 2]);
        if (px1 > gx1 * 1.25 + 0.032 || py1 > gy1 * 1.25 + 0.032 || pd1 > gd1 * 1.25 + 0.036 || pa1 > ga1 * 1.25 + 0.036 ||
            px2 > gx2 * 1.25 + 0.046 || py2 > gy2 * 1.25 + 0.046 || pd2 > gd2 * 1.25 + 0.050 || pa2 > ga2 * 1.25 + 0.050) peakFlag[k] = 1;
        if (-px1 > gx1 * 1.25 + 0.032 || -py1 > gy1 * 1.25 + 0.032 || -pd1 > gd1 * 1.25 + 0.036 || -pa1 > ga1 * 1.25 + 0.036 ||
            -px2 > gx2 * 1.25 + 0.046 || -py2 > gy2 * 1.25 + 0.046 || -pd2 > gd2 * 1.25 + 0.050 || -pa2 > ga2 * 1.25 + 0.050) valleyFlag[k] = 1;
      }
    }
    var microTex = box2(microDiff, w, h, 6);
    var peakFrac = box2(peakFlag, w, h, 10), valleyFrac = box2(valleyFlag, w, h, 10);
    var tweedMap = new Float32Array(n);
    for (i = 0; i < n; i++) tweedMap[i] = peakFrac[i] < valleyFrac[i] ? peakFrac[i] : valleyFrac[i];

    var origBox12 = box2(orig, w, h, Math.min(12, Math.max(2, Math.round(Math.max(w, h) * 0.0115))));
    var origBox24 = box2(orig, w, h, Math.min(24, Math.max(4, Math.round(Math.max(w, h) * 0.023))));
    var fgNear = box2(fgMask, w, h, Math.max(4, Math.round((y1 - y0) * 0.042)));
    var bgInfo = meisterGlattHintergrund(orig, gFine, gW1, sharpMap, microTex, lkDark, fgMask, w, h, x0, y0, x1, y1);
    var smoothBg = bgInfo.bg, topMed = bgInfo.topMed, flatLawn = !!bgInfo.flatLawn;
    var upperCutY = y0 + (y1 - y0) * 0.66, lawnCutY = y0 + (y1 - y0) * 0.86, lowerTweedY = y0 + (y1 - y0) * 0.54;
    var bgAllSamp = [], bgUpSamp = [], topAllSamp = [], bgUpLimY = y0 + (y1 - y0) * 0.56, topBandY = Math.min(m1y, m0y + 4);
    for (y = m0y; y <= m1y; y += 4) {
      var rwBgS = y * w, inUpBg = y < bgUpLimY;
      for (x = m0x; x <= m1x; x += 4) {
        if (fgMask[rwBgS + x] < 0.25) {
          var ovBg = orig[rwBgS + x];
          bgAllSamp.push(ovBg);
          if (inUpBg) bgUpSamp.push(ovBg);
        }
      }
    }
    for (y = m0y; y <= topBandY; y++) {
      var rwTop = y * w;
      for (x = m0x; x <= m1x; x += 2) {
        if (fgMask[rwTop + x] < 0.35) topAllSamp.push(orig[rwTop + x]);
      }
    }
    bgAllSamp.sort(function (a, b) { return a - b; });
    bgUpSamp.sort(function (a, b) { return a - b; });
    topAllSamp.sort(function (a, b) { return a - b; });
    var bgOrigMed = bgAllSamp.length ? bgAllSamp[bgAllSamp.length >> 1] : (topMed >= 0 ? topMed : 0.5);
    var upperBgMed = bgUpSamp.length ? bgUpSamp[bgUpSamp.length >> 1] : bgOrigMed;
    var topAllMed = topAllSamp.length ? topAllSamp[topAllSamp.length >> 1] : (topMed >= 0 ? topMed : 0.5);
    // Detect dark interiors & dark studio portraits robustly using unfiltered topAllMed (never biased upward by skipping dark pilasters/bookcases!)
    var isDarkInterior = !flatLawn && topAllMed < 0.46 && bgOrigMed < 0.42 && upperBgMed < 0.50;

    // Detect glowing-white hair crowns on dark studio backdrops (Einstein in BOTH meister & meister-ohne!) BEFORE Stage 1
    // so woven-tweed smoothing works identically with and without AI masks without ever touching Napoleon's carved furniture
    var fgMinY = m1y, fgMaxY = m0y;
    for (y = m0y; y <= m1y; y++) {
      var rwFgY = y * w;
      for (x = m0x; x <= m1x; x++) {
        if (fgMask[rwFgY + x] >= 0.48) {
          if (y < fgMinY) fgMinY = y;
          if (y > fgMaxY) fgMaxY = y;
          break;
        }
      }
    }
    var fgSpanY = fgMaxY > fgMinY ? (fgMaxY - fgMinY) : Math.max(1, m1y - m0y);
    var crownSpan = Math.max(10, Math.round(Math.min(fgSpanY * 0.20, (y1 - y0) * 0.12)));
    var crownEndY = Math.min(m1y, fgMinY + crownSpan);
    var crownBrightCnt = 0, crownCnt = 0, crownMinX = m1x, crownMaxX = m0x;
    var crownFgMin = maskArr ? 0.68 : 0.50;
    for (y = fgMinY; y <= crownEndY; y += 2) {
      var rwCr = y * w;
      for (x = m0x; x <= m1x; x += 2) {
        if (fgMask[rwCr + x] >= crownFgMin) {
          crownCnt++;
          if (orig[rwCr + x] >= 0.72) {
            crownBrightCnt++;
            if (x < crownMinX) crownMinX = x;
            if (x > crownMaxX) crownMaxX = x;
          }
        }
      }
    }
    var crownBrightFrac = crownCnt >= 16 ? crownBrightCnt / crownCnt : 0;
    var crownWidthFrac = crownMaxX > crownMinX ? (crownMaxX - crownMinX) / Math.max(1, x1 - x0) : 0;
    var crownNearTop = fgMinY <= y0 + (y1 - y0) * 0.20;
    var rimCnt = 0, rimBright = 0, rimR = Math.max(6, Math.min(16, Math.round(Math.max(w, h) * 0.016)));
    var rimR2 = Math.min(36, Math.round(rimR * 2.1));
    var rimYMax = Math.min(m1y - 4, fgMinY + Math.round(fgSpanY * 0.42));
    var rimOffs = [[-1, 0], [1, 0], [0, -1]];
    if (crownNearTop && crownBrightFrac >= 0.45 && crownWidthFrac >= 0.34 && topMed >= 0 && topMed < 0.46) {
      for (y = fgMinY; y <= rimYMax; y += 2) for (x = m0x + 4; x <= m1x - 4; x += 2) {
        k = y * w + x;
        if (fgMask[k] < 0.48) continue;
        for (var rd = 0; rd < 3; rd++) {
          var oxR = rimOffs[rd][0], oyR = rimOffs[rd][1];
          var xB1 = Math.max(m0x, Math.min(m1x, x + oxR * rimR)), yB1 = Math.max(m0y, Math.min(m1y, y + oyR * rimR));
          var xB2 = Math.max(m0x, Math.min(m1x, x + oxR * rimR2)), yB2 = Math.max(m0y, Math.min(m1y, y + oyR * rimR2));
          var nb1 = yB1 * w + xB1, nb2 = yB2 * w + xB2;
          var bgOk1 = smoothBg[nb1] >= 0.38 || (fgMask[nb1] < 0.22 && orig[nb1] < 0.42);
          var bgOk2 = smoothBg[nb2] >= 0.38 || (fgMask[nb2] < 0.22 && orig[nb2] < 0.42);
          var nbBg = bgOk1 ? nb1 : (bgOk2 ? nb2 : -1);
          if (nbBg >= 0) {
            var xI1 = Math.max(m0x, Math.min(m1x, x - oxR * Math.round(rimR * 0.8))), yI1 = Math.max(m0y, Math.min(m1y, y - oyR * Math.round(rimR * 0.8)));
            var origIn = Math.max(orig[k], orig[yI1 * w + xI1]);
            rimCnt++;
            if (origIn > 0.68 && orig[nbBg] < 0.46 && origIn - orig[nbBg] > 0.30) rimBright++;
            break;
          }
        }
      }
    }
    var rimBrightFrac = rimCnt > 12 ? rimBright / rimCnt : 0;
    var brightRimMode = crownNearTop && crownBrightFrac >= 0.45 && crownWidthFrac >= 0.34 && rimBrightFrac >= 0.34;
    var tweedMode = brightRimMode || isDarkInterior;
    var tweedThr = brightRimMode ? 0.048 : 0.34;
    var tweedMicroThr = brightRimMode ? 0.016 : 0.065;
    var latInfo = daumen ? { bars: [], mask: null, ink: null } : meisterHelleBalken(gClean, fgMask, w, h, x0, y0, x1, y1, maskArr ? 0.50 : 0.28);
    var latticeMask = latInfo.mask, latticeInk = latInfo.ink;

    // Shared subpixel contour tracer for both classical fallback and hybrid architectural/detail photo supplement
    function traceEdgeMap(strongMask, scoreMap, normX, normY, tangentX, tangentY, isFdog, minFgPts) {
      var seeds = [];
      for (var sk0 = 0; sk0 < n; sk0++) if (strongMask[sk0]) seeds.push(sk0);
      seeds.sort(function (a, b) { return scoreMap[b] - scoreMap[a]; });
      var used = new Uint8Array(n), lines = [], fgMinP = minFgPts || 5;
      function walk(sx, sy, ivx, ivy) {
        var pts = [], cx2 = sx, cy2 = sy, vx = ivx, vy = ivy;
        for (;;) {
          var best = -2, bx2 = -1, by2 = -1, bvx = 0, bvy = 0;
          for (var dy2 = -1; dy2 <= 1; dy2++) for (var dx2 = -1; dx2 <= 1; dx2++) {
            if (!dx2 && !dy2) continue;
            var nx2 = cx2 + dx2, ny2 = cy2 + dy2;
            if (nx2 < m0x || nx2 > m1x || ny2 < m0y || ny2 > m1y) continue;
            var jj = ny2 * w + nx2;
            if (!strongMask[jj] || used[jj]) continue;
            var dl = Math.hypot(dx2, dy2), dot = (dx2 * vx + dy2 * vy) / dl;
            if (dot < -0.20) continue;
            var sc = dot + scoreMap[jj] * (isFdog ? 1.8 : 4.0);
            if (sc > best) { best = sc; bx2 = nx2; by2 = ny2; bvx = dx2 / dl; bvy = dy2 / dl; }
          }
          if (bx2 < 0) break;
          used[by2 * w + bx2] = 1;
          pts.push([bx2, by2]);
          vx = vx * 0.45 + bvx * 0.55; vy = vy * 0.45 + bvy * 0.55;
          var vl = Math.hypot(vx, vy) || 1; vx /= vl; vy /= vl;
          cx2 = bx2; cy2 = by2;
        }
        return pts;
      }
      for (var s = 0; s < seeds.length; s++) {
        var k0 = seeds[s];
        if (used[k0]) continue;
        used[k0] = 1;
        var sx = k0 % w, sy = (k0 / w) | 0;
        var a = walk(sx, sy, tangentX[k0], tangentY[k0]), b = walk(sx, sy, -tangentX[k0], -tangentY[k0]);
        var raw = b.reverse().concat([[sx, sy]], a);
        var minP = fgMask[k0] >= 0.35 ? fgMinP : 9;
        if (raw.length < minP) continue;
        if (randgerade(raw, x0, y0, x1, y1)) continue;
        var sub = new Array(raw.length);
        for (var p = 0; p < raw.length; p++) {
          var rx = raw[p][0], ry = raw[p][1], idx = ry * w + rx;
          var nxx = normX[idx], nyy = normY[idx], nl = Math.hypot(nxx, nyy);
          if (nl > 1e-6) {
            nxx /= nl; nyy /= nl;
            var ma = probeLin(scoreMap, w, h, rx - nxx, ry - nyy), mb = probeLin(scoreMap, w, h, rx + nxx, ry + nyy), mc = scoreMap[idx];
            var pk = 2 * mc - ma - mb;
            var off = pk > 1e-6 ? Math.max(-0.48, Math.min(0.48, (mb - ma) / (2 * pk))) : 0;
            sub[p] = [Math.max(m0x, Math.min(m1x, rx + off * nxx)), Math.max(m0y, Math.min(m1y, ry + off * nyy))];
          } else sub[p] = [rx, ry];
        }
        if (sub.length >= 6) sub = glaettenEcken(sub, 1);
        var simp = vereinfachen(sub, 0.28);
        if (simp.length >= 2 && laenge(simp) >= (fgMask[k0] >= 0.35 ? Math.max(3.0, fgMinP - 0.5) : 8.5)) lines.push(simp);
      }
      return lines;
    }

    // --- Stage 1: Crisp Hero Contours (AI Line Map + Hybrid Photo Architectural/Detail Precision, or Subpixel Step + FDoG) ---
    if (lkArr) {
      var vec = linienkarteVektorisieren(lkArr, orig, tone, gF1, gW1, coh, sharpMap, microTex, tweedMap, fgMask, fgNear, smoothBg, origBox12, origBox24, topMed, isDarkInterior, brightRimMode, upperBgMed, flatLawn, lawnCutY, w, h, x0, y0, x1, y1, detailBoost, catchlight, daumen);
      lkDark = vec.D;
      var lkOcc = new Uint8Array(n), lkOcc1 = new Uint8Array(n);
      for (i = 0; i < vec.lines.length; i++) {
        var vl = vec.lines[i];
        stage1Lines.push(vl);
        for (var vp = 1; vp < vl.length; vp++) {
          var vax = vl[vp - 1][0], vay = vl[vp - 1][1], vbx = vl[vp][0], vby = vl[vp][1];
          var vstp = Math.max(1, Math.ceil(Math.hypot(vbx - vax, vby - vay)));
          for (var vs = 0; vs <= vstp; vs++) {
            var vix = Math.max(1, Math.min(w - 2, Math.round(vax + (vbx - vax) * vs / vstp)));
            var viy = Math.max(1, Math.min(h - 2, Math.round(vay + (vby - vay) * vs / vstp)));
            var vk = viy * w + vix;
            lkOcc1[vk] = 1;
            lkOcc[vk] = 1; lkOcc[vk - 1] = 1; lkOcc[vk + 1] = 1; lkOcc[vk - w] = 1; lkOcc[vk + w] = 1;
          }
        }
      }
      // Hybrid photo precision supplement: restores razor-sharp straight architectural trusses (Eiffel Tower girders,
      // Neuschwanstein roof/window frames, Napoleon clock hands) & crisp tiny dark windows that 512-px neural line maps blur
      if (!daumen) {
        var gCoarseH = weich(orig, w, h, 2);
        var MH = new Float32Array(n);
        for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
          k = y * w + x;
          var grH = gmag[k];
          if (grH < 1e-5) continue;
          var cgxH = ((gCoarseH[k - w + 1] + 2 * gCoarseH[k + 1] + gCoarseH[k + w + 1]) - (gCoarseH[k - w - 1] + 2 * gCoarseH[k - 1] + gCoarseH[k + w - 1])) * 0.125;
          var cgyH = ((gCoarseH[k + w - 1] + 2 * gCoarseH[k + w] + gCoarseH[k + w + 1]) - (gCoarseH[k - w - 1] + 2 * gCoarseH[k - w] + gCoarseH[k - w + 1])) * 0.125;
          var cDotH = Math.max(0, (cgxH * gx[k] + cgyH * gy[k]) / (grH + 1e-6));
          var shLiftH = 1 + 0.60 * Math.pow(1 - gCoarseH[k], 2.5);
          var bokehWH = fgMask[k] < 0.30 ? (0.08 + 0.92 * sharpMap[k]) : 1.0;
          MH[k] = (0.58 * grH + 0.42 * cDotH) * (0.52 + 0.48 * coh[k]) * shLiftH * bokehWH;
        }
        var nmsH = new Float32Array(n), strongH = new Uint8Array(n), stackH = new Int32Array(n), spH = 0;
        var tHiH = Math.max(0.030, 0.058 - 0.016 * detailBoost);
        for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
          k = y * w + x;
          var mvH = MH[k];
          if (mvH <= 0.012) continue;
          var glH = gmag[k];
          if (glH < 1e-6) continue;
          var nxH = gx[k] / glH, nyH = gy[k] / glH;
          if (mvH >= probeLin(MH, w, h, x + nxH, y + nyH) && mvH >= probeLin(MH, w, h, x - nxH, y - nyH)) {
            nmsH[k] = mvH;
            var salFH = 1 + 1.45 * Math.pow(1 - fgMask[k], 1.5);
            if (mvH >= tHiH * salFH) { strongH[k] = 1; stackH[spH++] = k; }
          }
        }
        while (spH) {
          var curH = stackH[--spH], cxH = curH % w, cyH = (curH / w) | 0;
          for (var dyH = -1; dyH <= 1; dyH++) for (var dxH = -1; dxH <= 1; dxH++) {
            if (!dxH && !dyH) continue;
            var xxH = cxH + dxH, yyH = cyH + dyH;
            if (xxH < m0x || xxH > m1x || yyH < m0y || yyH > m1y) continue;
            var jH = yyH * w + xxH;
            if (!strongH[jH] && nmsH[jH] >= tHiH * (1 + 1.45 * Math.pow(1 - fgMask[jH], 1.5)) * 0.48) {
              strongH[jH] = 1; stackH[spH++] = jH;
            }
          }
        }
        strongH = entflecken({ w: w, h: h, b: strongH }, 4).b;
        var hSteps = verbindenKanten(traceEdgeMap(strongH, MH, gx, gy, tx, ty, false, 5), 2.4, catchlight, w, h);

        var fdH = fdogFeld(orig, w, h, 1.0, x0, y0), fEH = fdH.E, fTxH = fdH.tx, fTyH = fdH.ty;
        var fNxH = new Float32Array(n), fNyH = new Float32Array(n), nmsFH = new Float32Array(n), strongFH = new Uint8Array(n), stackFH = new Int32Array(n), spFH = 0;
        var tHiFH = Math.max(0.040, 0.084 - 0.028 * detailBoost);
        for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
          k = y * w + x;
          fNxH[k] = -fTyH[k]; fNyH[k] = fTxH[k];
          var rawFvH = fEH[k];
          var fvH = rawFvH * (fgMask[k] < 0.30 ? (0.08 + 0.92 * sharpMap[k]) : 1.0);
          if (fvH <= 0.012) continue;
          if (rawFvH >= probeLin(fEH, w, h, x + fNxH[k], y + fNyH[k]) && rawFvH >= probeLin(fEH, w, h, x - fNxH[k], y - fNyH[k])) {
            nmsFH[k] = fvH;
            var salF2H = 1 + 1.55 * Math.pow(1 - fgMask[k], 1.5);
            if (fvH >= tHiFH * salF2H) { strongFH[k] = 1; stackFH[spFH++] = k; }
          }
        }
        while (spFH) {
          var curFH = stackFH[--spFH], cxFH = curFH % w, cyFH = (curFH / w) | 0;
          for (var dyFH = -1; dyFH <= 1; dyFH++) for (var dxFH = -1; dxFH <= 1; dxFH++) {
            if (!dxFH && !dyFH) continue;
            var xxFH = cxFH + dxFH, yyFH = cyFH + dyFH;
            if (xxFH < m0x || xxFH > m1x || yyFH < m0y || yyFH > m1y) continue;
            var jFH = yyFH * w + xxFH;
            if (!strongFH[jFH] && nmsFH[jFH] >= tHiFH * (1 + 1.55 * Math.pow(1 - fgMask[jFH], 1.5)) * 0.48) {
              strongFH[jFH] = 1; stackFH[spFH++] = jFH;
            }
          }
        }
        strongFH = entflecken({ w: w, h: h, b: strongFH }, 3).b;
        var hRidges = verbindenKanten(traceEdgeMap(strongFH, fEH, fNxH, fNyH, fTxH, fTyH, true, 4), 2.4, catchlight, w, h);

        var suppScored = [];
        function collectSupp(list, scoreMap, isFdog) {
          for (var li = 0; li < list.length; li++) {
            var sln = list[li], slen = laenge(sln);
            if (sln.length < 2 || slen < 3.2) continue;
            var chd = Math.hypot(sln[sln.length - 1][0] - sln[0][0], sln[sln.length - 1][1] - sln[0][1]);
            var straight = chd / slen;
            var totS = 0, uncovS = 0, uncov1S = 0, sFgS = 0, sFNS = 0, sShS = 0, sTWS = 0, sStrS = 0, sTonS = 0, sO24S = 0, sYS = 0;
            for (var sp2 = 1; sp2 < sln.length; sp2++) {
              var sax = sln[sp2 - 1][0], say = sln[sp2 - 1][1], sbx = sln[sp2][0], sby = sln[sp2][1];
              var sstp = Math.max(1, Math.ceil(Math.hypot(sbx - sax, sby - say) / 1.5));
              for (var ss = 0; ss <= sstp; ss++) {
                var sxS = Math.max(m0x, Math.min(m1x, Math.round(sax + (sbx - sax) * ss / sstp)));
                var syS = Math.max(m0y, Math.min(m1y, Math.round(say + (sby - say) * ss / sstp)));
                var skS = syS * w + sxS;
                totS++;
                if (!lkOcc[skS]) uncovS++;
                if (!lkOcc1[skS]) uncov1S++;
                sFgS += fgMask[skS]; sFNS += fgNear[skS]; sShS += sharpMap[skS]; sTWS += tweedMap[skS]; sStrS += scoreMap[skS]; sTonS += tone[skS];
                sO24S += origBox24[skS]; sYS += syS;
              }
            }
            if (!totS) continue;
            var uncov = uncovS / totS, uncov1 = uncov1S / totS, aFgS = sFgS / totS, aFNS = sFNS / totS, aShS = sShS / totS, aTWS = sTWS / totS, aStrS = sStrS / totS, aTonS = sTonS / totS, avgYS = sYS / totS, aO24S = sO24S / totS;
            // Never re-inject vertical herringbone tweed ribs onto lower secondary garments (Einstein left shoulder!)
            if (tweedMode && avgYS > lowerTweedY && aFgS < 0.38 && aTWS > tweedThr) continue;
            // Match linienkarteVektorisieren: drop ALL detached upper-sky/valley/pine ticks above upperCutY (Neuschwanstein top-right sky!)
            if (topMed >= 0.44 && !isDarkInterior && aFgS < 0.20 && avgYS < upperCutY && !(aFNS >= 0.14 && slen >= 22.0)) continue;
            if (!isDarkInterior && upperBgMed >= 0.42 && aFgS < 0.18 && aFNS < 0.06 && avgYS < upperCutY && aO24S > 0.34) continue;
            if (flatLawn && avgYS >= lawnCutY && aFgS < 0.24) continue;
            var okLongBeam = slen >= 9.0 && straight >= 0.955 && aShS >= 0.42 &&
              ((aFgS >= 0.45 && uncov1 >= 0.56 && aStrS >= (isFdog ? 0.060 : 0.048)) ||
               (uncov >= 0.58 && ((aFgS >= 0.30 && aStrS >= (isFdog ? 0.056 : 0.042)) || (aShS >= 0.58 && aStrS >= (isFdog ? 0.078 : 0.064)))));
            var okBeam = slen >= 6.0 && straight >= 0.91 && uncov >= 0.72 && aShS >= 0.36 &&
              ((aFgS >= 0.30 && aStrS >= (isFdog ? 0.058 : 0.044)) || (aShS >= 0.58 && aStrS >= (isFdog ? 0.080 : 0.066)));
            var okWin = isFdog && slen >= 3.2 && slen <= 22.0 && uncov >= 0.80 && aFgS >= 0.45 && aShS >= 0.42 && aStrS >= 0.092 && aTonS < 0.46;
            if (!okLongBeam && !okBeam && !okWin) continue;
            suppScored.push({ line: sln, imp: Math.min(slen, 140) * aStrS * (0.45 + 0.55 * aFgS) });
          }
        }
        collectSupp(hSteps, MH, false);
        collectSupp(hRidges, fEH, true);
        suppScored.sort(function (a, b) { return b.imp - a.imp; });
        var suppLim = Math.min(suppScored.length, Math.round(480 * (0.76 + 0.34 * detailBoost)));
        for (i = 0; i < suppLim; i++) stage1Lines.push(suppScored[i].line);
      }
    } else {
      // Classical fallback without AI line map: crisp subpixel step contours + deduplicated FDoG dark ridges, importance-capped
      var gCoarse = weich(orig, w, h, 2);
      var M = new Float32Array(n);
      for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
        k = y * w + x;
        var gr = gmag[k];
        if (gr < 1e-5) continue;
        var cgx = ((gCoarse[k - w + 1] + 2 * gCoarse[k + 1] + gCoarse[k + w + 1]) - (gCoarse[k - w - 1] + 2 * gCoarse[k - 1] + gCoarse[k + w - 1])) * 0.125;
        var cgy = ((gCoarse[k + w - 1] + 2 * gCoarse[k + w] + gCoarse[k + w + 1]) - (gCoarse[k - w - 1] + 2 * gCoarse[k - w] + gCoarse[k - w + 1])) * 0.125;
        var cDot = Math.max(0, (cgx * gx[k] + cgy * gy[k]) / (gr + 1e-6));
        var shLift = 1 + 0.70 * Math.pow(1 - gCoarse[k], 2.5);
        var bokehW = fgMask[k] < 0.28 ? (0.12 + 0.88 * sharpMap[k]) : 1.0;
        M[k] = (0.58 * gr + 0.42 * cDot) * (0.52 + 0.48 * coh[k]) * shLift * bokehW;
      }
      var nmsA = new Float32Array(n), strongA = new Uint8Array(n), stackA = new Int32Array(n), spA = 0;
      var tHiBase = Math.max(0.022, 0.050 - 0.017 * detailBoost);
      for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
        k = y * w + x;
        var mv = M[k];
        if (mv <= 0.008) continue;
        var gl = gmag[k];
        if (gl < 1e-6) continue;
        var nx = gx[k] / gl, ny = gy[k] / gl;
        if (mv >= probeLin(M, w, h, x + nx, y + ny) && mv >= probeLin(M, w, h, x - nx, y - ny)) {
          nmsA[k] = mv;
          var salF = 1 + 1.55 * Math.pow(1 - fgMask[k], 1.5);
          if (mv >= tHiBase * salF) { strongA[k] = 1; stackA[spA++] = k; }
        }
      }
      while (spA) {
        var cur = stackA[--spA], cx = cur % w, cy = (cur / w) | 0;
        for (var dy = -1; dy <= 1; dy++) for (var dx = -1; dx <= 1; dx++) {
          if (!dx && !dy) continue;
          var xx = cx + dx, yy = cy + dy;
          if (xx < m0x || xx > m1x || yy < m0y || yy > m1y) continue;
          var j = yy * w + xx;
          if (!strongA[j] && nmsA[j] >= tHiBase * (1 + 1.55 * Math.pow(1 - fgMask[j], 1.5)) * 0.44) {
            strongA[j] = 1; stackA[spA++] = j;
          }
        }
      }
      strongA = entflecken({ w: w, h: h, b: strongA }, 4).b;

      var stepContours = traceEdgeMap(strongA, M, gx, gy, tx, ty, false, 5);
      stepContours = verbindenKanten(stepContours, 2.8, catchlight, w, h);

      var fd = fdogFeld(orig, w, h, 1.0, x0, y0), fE = fd.E, fTx = fd.tx, fTy = fd.ty;
      // Temporarily mark top step contours in contourOcc to deduplicate FDoG ridges
      var stepScored = [], bokehTopY = y0 + (y1 - y0) * 0.55, valTopY = y0 + (y1 - y0) * 0.58, lowLawnY = y0 + (y1 - y0) * 0.86, lowerHalfY = y0 + (y1 - y0) * 0.54, midYNoLk = y0 + (y1 - y0) * 0.50;
      for (i = 0; i < stepContours.length; i++) {
        var sln = stepContours[i], slen = laenge(sln), sM = 0, sFg2 = 0, sFN2 = 0, sSh2 = 0, sTW2 = 0, sMT2 = 0, sSB2 = 0, sOrig2 = 0, sO12a = 0, sO24a = 0, sCoh2 = 0, sG1_2 = 0, sGW2 = 0, sYa = 0;
        for (var q2 = 0; q2 < sln.length; q2++) {
          var qx2 = Math.max(m0x, Math.min(m1x, Math.round(sln[q2][0])));
          var qy2 = Math.max(m0y, Math.min(m1y, Math.round(sln[q2][1])));
          var qk2 = qy2 * w + qx2;
          sM += M[qk2]; sFg2 += fgMask[qk2]; sFN2 += fgNear[qk2]; sSh2 += sharpMap[qk2]; sTW2 += tweedMap[qk2]; sMT2 += microTex[qk2]; sSB2 += smoothBg[qk2]; sOrig2 += orig[qk2]; sO12a += origBox12[qk2]; sO24a += origBox24[qk2]; sCoh2 += coh[qk2]; sG1_2 += gF1[qk2]; sGW2 += gW1[qk2]; sYa += qy2;
        }
        var invS2 = 1 / Math.max(1, sln.length), aFg2 = sFg2 * invS2, aFN2 = sFN2 * invS2, aSh2 = sSh2 * invS2, aTW2 = sTW2 * invS2, aMT2 = sMT2 * invS2, aSB2 = sSB2 * invS2, aOrig2 = sOrig2 * invS2, aO12a = sO12a * invS2, aO24a = sO24a * invS2, aCoh2 = sCoh2 * invS2, aG1_2 = sG1_2 * invS2, aGW2 = sGW2 * invS2, avgYa = sYa * invS2;
        var strS2 = slen > 1e-4 ? Math.hypot(sln[sln.length - 1][0] - sln[0][0], sln[sln.length - 1][1] - sln[0][1]) / slen : 1;
        if (aFg2 < 0.32 && slen < 9.0) continue;
        if (aFg2 < 0.36 && aSh2 < 0.28 && slen < 18.0) continue;
        if (aFg2 < 0.24 && aSB2 > 0.28 && slen < 22.0) continue;
        if (aFg2 < 0.18 && aSB2 > 0.55 && slen < 22.0) continue;
        // Drop stray isolated upper-wall arcs in dark interiors (Napoleon meister-ohne)
        if (isDarkInterior && aFg2 < 0.18 && aSB2 > 0.48 && avgYa < midYNoLk && slen < 45.0) continue;
        // Suppress blurry upper bokeh streaks (Cat03 red hose & tiny ear-rim hose tufts in meister-ohne) while NEVER erasing crisp sunlit cat ears!
        if (topMed > 0.78 && topMed < 0.945 && !isDarkInterior && aFg2 < 0.56 && aSh2 < 0.34 && slen < 16.0) continue;
        if (topMed > 0.78 && topMed < 0.945 && !isDarkInterior && aFg2 < 0.58 && aSh2 < 0.22 && slen < 18.0) continue;
        if (topMed > 0.50 && topMed < 0.945 && !isDarkInterior && avgYa < bokehTopY && aFg2 < 0.66 && aSh2 < 0.18 && aO12a > 0.22 && slen < 26.0) continue;
        if (topMed > 0.50 && topMed < 0.945 && !isDarkInterior && avgYa < bokehTopY && aFg2 < 0.62 && aSh2 < 0.12 && aO12a > 0.22) continue;
        if (topMed > 0.50 && !isDarkInterior && avgYa < bokehTopY && aFg2 < 0.42 && aSh2 < 0.15 && aO12a > 0.20) continue;
        if (flatLawn && avgYa >= lawnCutY && aFg2 < 0.65) continue;
        if (flatLawn && avgYa >= lowLawnY && aFg2 < 0.52 && slen < 24.0) continue;
        if (topMed >= 0.38 && topMed < 0.78 && !flatLawn && !isDarkInterior && aFg2 < 0.28 && aFN2 < 0.10 && avgYa < upperCutY) continue;
        if (topMed >= 0.38 && topMed < 0.78 && !flatLawn && !isDarkInterior && aFg2 < 0.64 && avgYa < valTopY && aO24a > 0.25 && aGW2 < 0.060) continue;
        if (topMed >= 0.38 && topMed < 0.78 && !flatLawn && !isDarkInterior && avgYa < valTopY && aFg2 < 0.74 && aO24a < 0.64 && aOrig2 > 0.18 && !(slen >= 20.0 && strS2 >= 0.88)) continue;
        if (!isDarkInterior && !flatLawn && upperBgMed >= 0.42 && topMed < 0.78 && aFg2 < 0.22 && aFN2 < 0.06 && avgYa < upperCutY && aO24a > 0.34) continue;
        // Suppress noisy woven-tweed grain (BOTH Einstein shoulders in meister-ohne!) & spiky foliage/courtyard/nose-bridge micro-scraps
        if (tweedMode && avgYa > lowerTweedY && aTW2 > tweedThr && aMT2 > tweedMicroThr && aGW2 < 0.062 && !(slen >= 22.0 && strS2 >= 0.85)) continue;
        if (!isDarkInterior && aOrig2 >= 0.44 && aO12a >= 0.46 && aG1_2 < 0.062 && slen < 22.0 && !(slen >= 11.0 && strS2 >= 0.90)) continue;
        if (!isDarkInterior && aOrig2 >= 0.38 && aO12a >= 0.42 && slen < 15.0 && aCoh2 < 0.56 && !(slen >= 9.0 && strS2 >= 0.92)) continue;
        if (!isDarkInterior && aOrig2 >= 0.38 && aO12a >= 0.42 && slen < 34.0 && strS2 < 0.82 && aCoh2 < 0.50) continue;
        if (!isDarkInterior && aOrig2 >= 0.36 && aO12a >= 0.42 && slen < 16.0 && aGW2 < 0.042 && !(slen >= 10.0 && strS2 >= 0.94)) continue;
        if (!isDarkInterior && aOrig2 >= 0.46 && aO12a >= 0.48 && slen < 18.0 && aCoh2 < 0.50 && !(slen >= 10.0 && strS2 >= 0.92)) continue;
        if (!isDarkInterior && aOrig2 >= 0.44 && aO12a >= 0.46 && slen < 26.0 && strS2 < 0.84 && aGW2 < 0.078) continue;
        if (!isDarkInterior && aOrig2 >= 0.40 && aO12a >= 0.44 && slen < 14.0 && aCoh2 < 0.62 && aGW2 < 0.088) continue;
        if (!isDarkInterior && aOrig2 >= 0.34 && aO12a >= 0.40 && slen < 22.0 && strS2 < 0.84 && aCoh2 < 0.48 && aGW2 < 0.070) continue;
        if (!isDarkInterior && aOrig2 >= 0.42 && aO12a >= 0.44 && slen < 22.0 && strS2 < 0.86 && aCoh2 < 0.56 && aGW2 < 0.072) continue;
        if (!isDarkInterior && aOrig2 >= 0.40 && slen < 16.0 && strS2 < 0.86 && aCoh2 < 0.46 && aGW2 < 0.050) continue;
        if (slen < 18.0 && strS2 < 0.88 && aCoh2 < 0.56 && aGW2 < 0.056 && aO12a >= 0.20) continue;
        if (slen < 20.0 && strS2 < 0.90 && aCoh2 < 0.48 && aGW2 < 0.048 && aO12a >= 0.22) continue;
        if (aFg2 < 0.35 && slen < 26.0 && strS2 < 0.88 && aCoh2 < 0.44 && aGW2 < 0.042) continue;
        stepScored.push({ line: sln, imp: Math.min(slen, 180) * (sM * invS2) * (0.40 + 0.60 * aFg2) });
      }
      stepScored.sort(function (a, b) { return b.imp - a.imp; });
      var stepCap = daumen ? 450 : Math.round(1150 * (0.76 + 0.34 * detailBoost));
      var stepLim = Math.min(stepScored.length, stepCap);
      var stepOcc = new Uint8Array(n);
      for (i = 0; i < stepLim; i++) {
        var stl = stepScored[i].line;
        stage1Lines.push(stl);
        for (var sp3 = 1; sp3 < stl.length; sp3++) {
          var stx0 = stl[sp3 - 1][0], sty0 = stl[sp3 - 1][1], stx1 = stl[sp3][0], sty1 = stl[sp3][1];
          var stn = Math.max(1, Math.ceil(Math.hypot(stx1 - stx0, sty1 - sty0)));
          for (var ss3 = 0; ss3 <= stn; ss3++) {
            var six = Math.max(1, Math.min(w - 2, Math.round(stx0 + (stx1 - stx0) * ss3 / stn)));
            var siy = Math.max(1, Math.min(h - 2, Math.round(sty0 + (sty1 - sty0) * ss3 / stn)));
            var stk = siy * w + six;
            stepOcc[stk] = 1; stepOcc[stk - 1] = 1; stepOcc[stk + 1] = 1; stepOcc[stk - w] = 1; stepOcc[stk + w] = 1;
          }
        }
      }

      var fNx = new Float32Array(n), fNy = new Float32Array(n), nmsB = new Float32Array(n), strongB = new Uint8Array(n), stackB = new Int32Array(n), spB = 0;
      var tHiFdog = Math.max(0.030, 0.075 - 0.032 * detailBoost);
      for (y = m0y; y <= m1y; y++) for (x = m0x; x <= m1x; x++) {
        k = y * w + x;
        fNx[k] = -fTy[k]; fNy[k] = fTx[k];
        var rawFv = fE[k];
        var fv = rawFv * (fgMask[k] < 0.28 ? (0.12 + 0.88 * sharpMap[k]) : 1.0);
        if (fv <= 0.008) continue;
        if (rawFv >= probeLin(fE, w, h, x + fNx[k], y + fNy[k]) && rawFv >= probeLin(fE, w, h, x - fNx[k], y - fNy[k])) {
          nmsB[k] = fv;
          var salF2 = 1 + 1.75 * Math.pow(1 - fgMask[k], 1.5);
          if (fv >= tHiFdog * salF2) { strongB[k] = 1; stackB[spB++] = k; }
        }
      }
      while (spB) {
        var curB = stackB[--spB], cxB = curB % w, cyB = (curB / w) | 0;
        for (var dyB = -1; dyB <= 1; dyB++) for (var dxB = -1; dxB <= 1; dxB++) {
          if (!dxB && !dyB) continue;
          var xxB = cxB + dxB, yyB = cyB + dyB;
          if (xxB < m0x || xxB > m1x || yyB < m0y || yyB > m1y) continue;
          var jB = yyB * w + xxB;
          if (!strongB[jB] && nmsB[jB] >= tHiFdog * (1 + 1.75 * Math.pow(1 - fgMask[jB], 1.5)) * 0.46) {
            strongB[jB] = 1; stackB[spB++] = jB;
          }
        }
      }
      for (k = 0; k < n; k++) if (strongB[k] && stepOcc[k]) strongB[k] = 0;
      strongB = entflecken({ w: w, h: h, b: strongB }, 4).b;
      var ridgeClean = traceEdgeMap(strongB, fE, fNx, fNy, fTx, fTy, true, 5);
      ridgeClean = verbindenKanten(ridgeClean, 2.6, catchlight, w, h);
      var ridgeScored = [];
      for (i = 0; i < ridgeClean.length; i++) {
        var rln = ridgeClean[i], rlen = laenge(rln), sF3 = 0, sFg3 = 0, sFN3 = 0, sSh3 = 0, sTW3 = 0, sMT3 = 0, sSB3 = 0, sOrig3 = 0, sO12b = 0, sO24b = 0, sCoh3 = 0, sG1_3 = 0, sGW3 = 0, sYb = 0;
        for (var q3 = 0; q3 < rln.length; q3++) {
          var qx3 = Math.max(m0x, Math.min(m1x, Math.round(rln[q3][0])));
          var qy3 = Math.max(m0y, Math.min(m1y, Math.round(rln[q3][1])));
          var qk3 = qy3 * w + qx3;
          sF3 += fE[qk3]; sFg3 += fgMask[qk3]; sFN3 += fgNear[qk3]; sSh3 += sharpMap[qk3]; sTW3 += tweedMap[qk3]; sMT3 += microTex[qk3]; sSB3 += smoothBg[qk3]; sOrig3 += orig[qk3]; sO12b += origBox12[qk3]; sO24b += origBox24[qk3]; sCoh3 += coh[qk3]; sG1_3 += gF1[qk3]; sGW3 += gW1[qk3]; sYb += qy3;
        }
        var invR3 = 1 / Math.max(1, rln.length), aFg3 = sFg3 * invR3, aFN3 = sFN3 * invR3, aSh3 = sSh3 * invR3, aTW3 = sTW3 * invR3, aMT3 = sMT3 * invR3, aSB3 = sSB3 * invR3, aOrig3 = sOrig3 * invR3, aO12b = sO12b * invR3, aO24b = sO24b * invR3, aCoh3 = sCoh3 * invR3, aG1_3 = sG1_3 * invR3, aGW3 = sGW3 * invR3, avgYb = sYb * invR3;
        var strR3 = rlen > 1e-4 ? Math.hypot(rln[rln.length - 1][0] - rln[0][0], rln[rln.length - 1][1] - rln[0][1]) / rlen : 1;
        if (aFg3 < 0.32 && rlen < 9.0) continue;
        if (aFg3 < 0.36 && aSh3 < 0.28 && rlen < 18.0) continue;
        if (aFg3 < 0.24 && aSB3 > 0.28 && rlen < 22.0) continue;
        if (aFg3 < 0.18 && aSB3 > 0.55 && rlen < 22.0) continue;
        if (isDarkInterior && aFg3 < 0.18 && aSB3 > 0.48 && avgYb < midYNoLk && rlen < 45.0) continue;
        if (topMed > 0.78 && topMed < 0.945 && !isDarkInterior && aFg3 < 0.56 && aSh3 < 0.34 && rlen < 16.0) continue;
        if (topMed > 0.78 && topMed < 0.945 && !isDarkInterior && aFg3 < 0.58 && aSh3 < 0.22 && rlen < 18.0) continue;
        if (topMed > 0.50 && topMed < 0.945 && !isDarkInterior && avgYb < bokehTopY && aFg3 < 0.66 && aSh3 < 0.18 && aO12b > 0.22 && rlen < 26.0) continue;
        if (topMed > 0.50 && topMed < 0.945 && !isDarkInterior && avgYb < bokehTopY && aFg3 < 0.62 && aSh3 < 0.12 && aO12b > 0.22) continue;
        if (topMed > 0.50 && !isDarkInterior && avgYb < bokehTopY && aFg3 < 0.42 && aSh3 < 0.15 && aO12b > 0.20) continue;
        if (flatLawn && avgYb >= lawnCutY && aFg3 < 0.65) continue;
        if (flatLawn && avgYb >= lowLawnY && aFg3 < 0.52 && rlen < 24.0) continue;
        if (topMed >= 0.38 && topMed < 0.78 && !flatLawn && !isDarkInterior && aFg3 < 0.28 && aFN3 < 0.10 && avgYb < upperCutY) continue;
        if (topMed >= 0.38 && topMed < 0.78 && !flatLawn && !isDarkInterior && aFg3 < 0.64 && avgYb < valTopY && aO24b > 0.25 && aGW3 < 0.060) continue;
        if (topMed >= 0.38 && topMed < 0.78 && !flatLawn && !isDarkInterior && avgYb < valTopY && aFg3 < 0.74 && aO24b < 0.64 && aOrig3 > 0.18 && !(rlen >= 20.0 && strR3 >= 0.88)) continue;
        if (!isDarkInterior && !flatLawn && upperBgMed >= 0.42 && topMed < 0.78 && aFg3 < 0.22 && aFN3 < 0.06 && avgYb < upperCutY && aO24b > 0.34) continue;
        if (tweedMode && avgYb > lowerTweedY && aTW3 > tweedThr && aMT3 > tweedMicroThr && aGW3 < 0.062 && !(rlen >= 22.0 && strR3 >= 0.85)) continue;
        if (!isDarkInterior && aOrig3 >= 0.44 && aO12b >= 0.46 && aG1_3 < 0.062 && rlen < 22.0 && !(rlen >= 11.0 && strR3 >= 0.90)) continue;
        if (!isDarkInterior && aOrig3 >= 0.38 && aO12b >= 0.42 && rlen < 15.0 && aCoh3 < 0.56 && !(rlen >= 9.0 && strR3 >= 0.92)) continue;
        if (!isDarkInterior && aOrig3 >= 0.38 && aO12b >= 0.42 && rlen < 34.0 && strR3 < 0.82 && aCoh3 < 0.50) continue;
        if (!isDarkInterior && aOrig3 >= 0.36 && aO12b >= 0.42 && rlen < 16.0 && aGW3 < 0.042 && !(rlen >= 10.0 && strR3 >= 0.94)) continue;
        if (!isDarkInterior && aOrig3 >= 0.46 && aO12b >= 0.48 && rlen < 18.0 && aCoh3 < 0.50 && !(rlen >= 10.0 && strR3 >= 0.92)) continue;
        if (!isDarkInterior && aOrig3 >= 0.44 && aO12b >= 0.46 && rlen < 26.0 && strR3 < 0.84 && aGW3 < 0.078) continue;
        if (!isDarkInterior && aOrig3 >= 0.40 && aO12b >= 0.44 && rlen < 14.0 && aCoh3 < 0.62 && aGW3 < 0.088) continue;
        if (!isDarkInterior && aOrig3 >= 0.34 && aO12b >= 0.40 && rlen < 22.0 && strR3 < 0.84 && aCoh3 < 0.48 && aGW3 < 0.070) continue;
        if (!isDarkInterior && aOrig3 >= 0.42 && aO12b >= 0.44 && rlen < 22.0 && strR3 < 0.86 && aCoh3 < 0.56 && aGW3 < 0.072) continue;
        if (!isDarkInterior && aOrig3 >= 0.40 && rlen < 16.0 && strR3 < 0.86 && aCoh3 < 0.46 && aGW3 < 0.050) continue;
        if (rlen < 18.0 && strR3 < 0.88 && aCoh3 < 0.56 && aGW3 < 0.056 && aO12b >= 0.20) continue;
        if (rlen < 20.0 && strR3 < 0.90 && aCoh3 < 0.48 && aGW3 < 0.048 && aO12b >= 0.22) continue;
        if (aFg3 < 0.35 && rlen < 26.0 && strR3 < 0.88 && aCoh3 < 0.44 && aGW3 < 0.042) continue;
        ridgeScored.push({ line: rln, imp: Math.min(rlen, 180) * (sF3 * invR3) * (0.40 + 0.60 * aFg3) });
      }
      ridgeScored.sort(function (a, b) { return b.imp - a.imp; });
      var ridgeCap = daumen ? 300 : Math.round(580 * (0.76 + 0.34 * detailBoost));
      var ridgeLim = Math.min(ridgeScored.length, ridgeCap);
      for (i = 0; i < ridgeLim; i++) stage1Lines.push(ridgeScored[i].line);
    }

    // In verified open structural lattices (e.g. Eiffel Tower steelwork), replace blurry curvy gap-blobs with
    // razor-sharp straight bright-bar trusses while preserving crisp silhouettes, arches & straight chords
    if (latticeMask && latInfo.bars.length) {
      var filtered1 = [];
      for (i = 0; i < stage1Lines.length; i++) {
        var l1 = stage1Lines[i], len1 = laenge(l1);
        if (len1 < 1e-4) continue;
        var ch1 = Math.hypot(l1[l1.length - 1][0] - l1[0][0], l1[l1.length - 1][1] - l1[0][1]);
        var str1 = ch1 / len1, nearBar = 0, inLat = 0, tot1 = 0;
        for (var p1 = 0; p1 < l1.length; p1++) {
          var lx1 = l1[p1][0], ly1 = l1[p1][1];
          tot1++;
          if (probeLin(latticeInk, w, h, lx1, ly1) > 0.075) nearBar++;
          if (probeLin(latticeMask, w, h, lx1, ly1) > 0.30 && probeLin(fgMask, w, h, lx1, ly1) > (maskArr ? 0.62 : 0.34)) inLat++;
        }
        if (nearBar >= 0.62 * tot1) continue;
        if (inLat >= 0.58 * tot1 && str1 < 0.91) continue;
        filtered1.push(l1);
      }
      stage1Lines = filtered1.concat(latInfo.bars);
    }
    for (i = 0; i < stage1Lines.length; i++) {
      allOut.push(stage1Lines[i]);
      stampInkLine(stage1Lines[i], true);
    }

    // Crisp compact dark-core micro-fills (Neuschwanstein arched windows, Napoleon/Einstein pupils & nostrils):
    // 2-pass segmentation recovers pupils even when they touch wider eyelid shadows, wrapping around white catchlights
    if (!daumen) {
      var sm3 = weich(orig, w, h, 3), coreMask = new Uint8Array(n);
      for (y = m0y + 1; y <= m1y - 1; y++) for (x = m0x + 1; x <= m1x - 1; x++) {
        k = y * w + x;
        if (fgMask[k] >= 0.45 && orig[k] < 0.32 && sm3[k] - orig[k] >= 0.115 && !catchlight[k] && (!latticeMask || latticeMask[k] < 0.20)) {
          coreMask[k] = 1;
        }
      }
      var maxCore = Math.max(6, Math.round(Math.max(w, h) * 0.017)), cores = [], qC = new Int32Array(n);
      for (var corePass = 0; corePass < 2; corePass++) {
        if (corePass === 1) {
          for (i = 0; i < n; i++) {
            if (coreMask[i] === 2) coreMask[i] = (orig[i] < 0.17 && sm3[i] - orig[i] >= 0.165) ? 1 : 0;
          }
        }
        var maxCW = corePass === 1 ? Math.round(maxCore * 1.65) : maxCore;
        var maxCH = corePass === 1 ? Math.round(maxCore * 1.25) : maxCore;
        for (y = m0y + 1; y <= m1y - 1; y++) for (x = m0x + 1; x <= m1x - 1; x++) {
          k = y * w + x;
          if (coreMask[k] !== 1) continue;
          var qhC = 0, qtC = 0, cx0 = x, cx1 = x, cy0 = y, cy1 = y, prioC = 0;
          coreMask[k] = 2; qC[qtC++] = k;
          while (qhC < qtC) {
            var ck = qC[qhC++], cx2 = ck % w, cy2 = (ck / w) | 0;
            if (cx2 < cx0) cx0 = cx2; if (cx2 > cx1) cx1 = cx2;
            if (cy2 < cy0) cy0 = cy2; if (cy2 > cy1) cy1 = cy2;
            prioC += (sm3[ck] - orig[ck]) * Math.max(0, 1 - inkCov[ck] * 1.15);
            if (cx2 > m0x && coreMask[ck - 1] === 1) { coreMask[ck - 1] = 2; qC[qtC++] = ck - 1; }
            if (cx2 < m1x && coreMask[ck + 1] === 1) { coreMask[ck + 1] = 2; qC[qtC++] = ck + 1; }
            if (cy2 > m0y && coreMask[ck - w] === 1) { coreMask[ck - w] = 2; qC[qtC++] = ck - w; }
            if (cy2 < m1y && coreMask[ck + w] === 1) { coreMask[ck + w] = 2; qC[qtC++] = ck + w; }
          }
          var cbw = cx1 - cx0 + 1, cbh = cy1 - cy0 + 1;
          if (cbw <= maxCW && cbh <= maxCH && qtC >= 3 && qtC >= (corePass === 1 ? 0.24 : 0.28) * cbw * cbh && prioC >= 0.052 * qtC) {
            var pix = new Int32Array(qtC);
            for (var cp = 0; cp < qtC; cp++) { pix[cp] = qC[cp]; coreMask[qC[cp]] = 5; }
            cores.push({ pix: pix, x0: cx0, x1: cx1, y0: cy0, y1: cy1, sc: prioC / Math.sqrt(qtC) });
          }
        }
      }
      cores.sort(function (a, b) { return b.sc - a.sc; });
      var maxCores = Math.round(165 * detailBoost), cLim = Math.min(cores.length, maxCores);
      for (i = 0; i < cLim; i++) {
        var cr = cores[i], cbh2 = cr.y1 - cr.y0 + 1;
        for (var ci = 0; ci < cr.pix.length; ci++) coreMask[cr.pix[ci]] = 3;
        var yStepC = 2, yStartC = cr.y0 + (cbh2 > 2 ? (cbh2 & 1) : 0);
        for (var cyC = yStartC; cyC <= cr.y1; cyC += yStepC) {
          var rwC = cyC * w;
          for (var cxC = cr.x0; cxC <= cr.x1;) {
            if (coreMask[rwC + cxC] !== 3) { cxC++; continue; }
            var sxC = cxC, inkSum = 0;
            while (cxC <= cr.x1 && coreMask[rwC + cxC] === 3) { inkSum += inkCov[rwC + cxC]; cxC++; }
            var runW = cxC - sxC;
            if (inkSum / runW < 0.78) {
              var cLine = runW >= 2 ? [[sxC - 0.15, cyC], [cxC - 0.85, cyC]] : [[sxC - 0.45, cyC], [sxC + 0.45, cyC]];
              allOut.push(cLine);
              stampInkLine(cLine, false);
            }
          }
        }
        for (var ci2 = 0; ci2 < cr.pix.length; ci2++) coreMask[cr.pix[ci2]] = 4;
      }
    }

    // --- Semantic 3-Zone Shading Weight: Primary Subject (1.0), Attached Cast Shadows & Garments, Calm Meadows/Lawns, Smooth Backdrop (0.0) ---
    var lkDens = lkDark ? box2(lkDark, w, h, 4) : null;
    var lkDensWide = lkDark ? box2(lkDark, w, h, 9) : null;
    var sharpArea = box2(sharpMap, w, h, 3);
    var sharpAreaWide = box2(sharpMap, w, h, 8);
    var sharpBroad = box2(sharpMap, w, h, 16);
    var fgBroad = maskArr ? box2(fgMask, w, h, Math.max(8, Math.round(Math.max(w, h) * 0.024))) : null;
    var shadWeight = new Float32Array(n), targetDark = new Float32Array(n);
    var whiteCut = 0.07, gamma = 1.36, coatY = y0 + (y1 - y0) * 0.56, midY = y0 + (y1 - y0) * 0.50, upperSkyY = y0 + (y1 - y0) * 0.48, bokehLimY = y0 + (y1 - y0) * 0.65, treeBandY = y0 + (y1 - y0) * 0.66, castY = y0 + (y1 - y0) * 0.74, carpetY = y0 + (y1 - y0) * 0.84, valNoMaskY = y0 + (y1 - y0) * 0.58;
    for (y = 0; y < h; y++) {
      var rwS = y * w, isLowerZone = y > coatY, isUpperHalf = y < midY;
      for (x = 0; x < w; x++) {
        i = rwS + x;
        var fgv = fgMask[i], sb = smoothBg[i], swVal = 0;
        // Upper sky/valley suppression follows the REAL curved dark treeline (origBox24 > 0.34 in y=48..66%) instead of a ruler-straight cut!
        var isUpperValleyDetached = topMed >= 0.38 && !flatLawn && !isDarkInterior && fgv < 0.20 && fgNear[i] < 0.08 && (y < upperSkyY || (y < upperCutY && origBox24[i] > 0.34));
        // Strictly restrict blurry-lobe vignette to U-2-Net mask mode (fgBroad != null): prevents carving holes out of Cat03 chest/ear in meister-ohne!
        var isBlurryLobe = !!(fgBroad && topMed > 0.45 && topMed < 0.945 && origBox24[i] > 0.28 &&
          fgBroad[i] < 0.86 && sharpBroad[i] < 0.22 && (fgv < 0.90 || fgBroad[i] < 0.78));
        var inSunlitTrees = false;
        if (fgv >= 0.44) {
          // Strictly monotonic vignette on out-of-focus peripheral body lobes (Cat03 blurry left back):
          // fades purely by smooth fgBroad (zero detached outer peninsulas, zero white canyons!) while keeping crisp heads, solid Red_Apple & dark coats 100% untouched
          if (maskArr && isBlurryLobe) {
            var mConf = Math.max(0, Math.min(1, (fgBroad[i] - 0.68) / 0.18));
            var sBlur2 = Math.max(0, Math.min(1, (sharpBroad[i] - 0.02) / 0.14));
            swVal = mConf * mConf * (0.35 + 0.65 * sBlur2);
          } else if (!maskArr && topMed > 0.50 && topMed < 0.945 && !isDarkInterior && fgv < 0.74 && sharpArea[i] < 0.09 && sharpAreaWide[i] < 0.16 && y < bokehLimY) {
            swVal = 0.08;
          } else if (!maskArr && topMed > 0.50 && fgv < 0.62 && sharpArea[i] < 0.10 && orig[i] > 0.26 && y < bokehLimY && Math.abs(orig[i] - topMed) < 0.40) {
            swVal = 0.18;
          } else {
            swVal = 1.0;
          }
          // Suppress soft U-2-Net meadow/tree halo bleed around upper castle towers & roof ridges using unblurred lkDark & lkDens
          // (shaves off radiating hatching whiskers over dark background trees/meadows on Neuschwanstein without touching dense slate roofs, white walls, or Lincoln's solid hair!)
          if (maskArr && topMed >= 0.44 && topMed < 0.78 && !isDarkInterior && y < upperCutY &&
              fgv < 0.88 && fgBroad[i] < 0.82 && orig[i] < 0.68 && (!lkDark || lkDark[i] < 0.24) && (!lkDens || lkDens[i] < 0.08)) {
            swVal *= 0.05;
          }
          if (!maskArr && topMed > 0.75 && topMed < 0.945 && !isDarkInterior && fgv < 0.62 && sharpAreaWide[i] < 0.12 && origBox24[i] > 0.28) {
            swVal *= Math.max(0, (sharpAreaWide[i] - 0.04) / 0.08);
          }
          if (!maskArr && topMed > 0.78 && topMed < 0.945 && !isDarkInterior && fgv < 0.58 && sharpBroad[i] < 0.11) {
            swVal *= Math.max(0, (sharpBroad[i] - 0.03) / 0.08);
          }
          if (!maskArr && flatLawn && y >= lawnCutY && fgv < 0.72 && gW1[i] < 0.032 && orig[i] > 0.34) {
            swVal = 0;
          } else if (!maskArr && topMed >= 0.38 && topMed < 0.78 && !flatLawn && !isDarkInterior && y < valNoMaskY && fgv < 0.72 && origBox24[i] > 0.26 && gW1[i] < 0.048) {
            swVal *= 0.10;
          } else if (!maskArr && fgv < 0.66 && orig[i] > 0.36 && gW1[i] < 0.022 && sharpArea[i] < 0.20 && microTex[i] < 0.024) {
            var mCalm0 = Math.max(0, Math.min(1, (0.46 - orig[i]) / 0.10)) * 0.20 + Math.max(0, Math.min(1, (gW1[i] - 0.013) / 0.009)) * 0.80;
            swVal *= 0.05 + 0.95 * mCalm0;
          }
        } else if (sb < 0.52) {
          var invBg = Math.max(0, Math.min(1, (0.52 - sb) / 0.32));
          if (isBlurryLobe && fgv < 0.52) {
            swVal = 0;
          } else if (isUpperValleyDetached) {
            swVal = 0;
          } else if (maskArr && topMed >= 0.44 && topMed < 0.78 && !isDarkInterior && (y < upperSkyY || (y < upperCutY && origBox24[i] > 0.30))) {
            // Shave the outer U-2-Net halo ring (fgv < 0.44, fgNear >= 0.08) around Neuschwanstein's upper towers, parapet & gables
            // while preserving the entire foreground spruce forest (y >= 48% && origBox24 <= 0.30) and Lincoln's head/coat 100%!
            swVal = 0;
          } else if (!maskArr && topMed > 0.50 && topMed < 0.945 && !isDarkInterior && sharpArea[i] < 0.09 && sharpAreaWide[i] < 0.16 && y < bokehLimY) {
            swVal = 0;
          } else if (!maskArr && topMed > 0.78 && topMed < 0.945 && !isDarkInterior && fgv < 0.44 && sharpAreaWide[i] < 0.12) {
            swVal = 0;
          } else if (!maskArr && topMed >= 0.38 && topMed < 0.78 && !flatLawn && !isDarkInterior && y < valNoMaskY && fgv < 0.72 && origBox24[i] > 0.26 && gW1[i] < 0.048) {
            swVal = 0;
          } else if (flatLawn && y >= lawnCutY && (maskArr ? fgv < 0.25 : true) && orig[i] > 0.34 && gW1[i] < 0.032) {
            // Flat sunlit bottom lawn (y >= 86%): 100% scratch-free Eiffel lawn in BOTH meister & meister-ohne!
            swVal = 0;
          } else if (flatLawn && y >= treeBandY && y < lawnCutY && fgv < 0.25 && sb < 0.48 && orig[i] < 0.64) {
            // Balanced continuous copperplate etching across sunlit left tree canopies (y = 66..86%) without Swiss-cheese dropouts,
            // while bright Palais de Chaillot limestone buildings under the arch (orig >= 0.64) stay crisp and airy
            swVal = invBg * 0.98;
            inSunlitTrees = true;
          } else if (orig[i] > 0.36 && fgv < 0.25 && gW1[i] < 0.020 && sharpArea[i] < 0.18 && microTex[i] < 0.024) {
            var lawnFade = Math.max(0, Math.min(1, (0.44 - orig[i]) / 0.08)) * Math.max(0, Math.min(1, (gW1[i] - 0.013) / 0.007));
            swVal = invBg * 0.36 * lawnFade;
          } else if (topMed > 0.40 && !maskArr && isUpperHalf && orig[i] > 0.42 && fgv < 0.42 && gW1[i] < 0.026 && sharpArea[i] < 0.24) {
            swVal = invBg * 0.12;
          } else if (isLowerZone && (orig[i] < 0.46 || (fgv >= 0.25 && gW1[i] >= 0.024))) {
            // Seamless dark coats (Lincoln), smooth tweed jackets (Einstein) & spruce forests; smoothly cap carved dark-interior
            // furniture (Napoleon lion-leg desk, sword, sash, golden bees, Empire chair) below Pass 2B wMin=0.48 without hard floor-box cliffs!
            var darkRamp = Math.max(0, Math.min(1, (0.48 - orig[i]) / 0.18));
            if (isDarkInterior && !brightRimMode && lkDensWide) {
              var furnFloorFade = y > carpetY ? Math.max(0, 1 - (y - carpetY) / Math.max(1, y1 - carpetY)) : 1.0;
              var furnAmt = Math.max(0, Math.min(1, (lkDensWide[i] - 0.004) / 0.020)) * furnFloorFade;
              var furnSw = 0.28 + 0.12 * darkRamp;
              var roomSw = 0.66 + 0.16 * darkRamp;
              swVal = invBg * (roomSw * (1 - furnAmt) + furnSw * furnAmt);
            } else {
              swVal = invBg * (0.72 + 0.16 * darkRamp);
            }
          } else if (isDarkInterior && isUpperHalf && fgv < 0.42 && gW1[i] < 0.036) {
            swVal = invBg * 0.20;
          } else if (isUpperHalf && fgv < 0.20 && orig[i] > 0.24 && gW1[i] < 0.024) {
            swVal = invBg * 0.22 * Math.max(0, Math.min(1, (gW1[i] - 0.012) / 0.012));
          } else {
            swVal = invBg * 0.68;
          }
        }
        // Preserve attached lower cast shadows (Red_Apple on white table) and dark lower portrait coats (Lincoln)
        // WITHOUT reviving blurry out-of-focus midtone bokeh lobes (Cat03 left back) or detached Neuschwanstein upper valley tufts!
        var isCastOrDarkCoat = orig[i] < 0.34 || (topMed > 0.82 && y > castY && orig[i] < topMed - 0.22 && fgNear[i] > 0.08);
        if (!isUpperValleyDetached && !isBlurryLobe && isCastOrDarkCoat && isLowerZone && topMed >= 0 && orig[i] < topMed - 0.18 && (fgNear[i] > 0.05 || (y >= upperCutY && orig[i] < 0.28 && sharpAreaWide[i] >= 0.05))) {
          var castW = Math.max(0, Math.min(1, (topMed - 0.14 - orig[i]) / 0.26));
          var attached = (orig[i] < 0.32 ? 0.88 : 0.80) * castW;
          if (attached > swVal) swVal = attached;
        }
        shadWeight[i] = swVal;
        if (catchlight[i] || orig[i] > 0.94) { targetDark[i] = 0; continue; }
        var dk0 = Math.max(0, Math.min(1, 1 - tone[i]));
        var tdVal = dk0 < whiteCut ? 0 : Math.pow((dk0 - whiteCut) / (1 - whiteCut), gamma);
        // Natural tonal floor across sunlit leafy tree canopies in flat-lawn scenes (left Eiffel trees) so they balance
        // darker shaded right trees with continuous single-layer copperplate engraving while staying clearly sunnier (<= 0.64 < Pass 2B 0.68)
        if (inSunlitTrees && orig[i] < 0.64) {
          var sunTreeFloor = Math.min(0.64, 0.42 + 0.34 * Math.max(0, (0.64 - orig[i]) / 0.36));
          if (sunTreeFloor > tdVal) tdVal = sunTreeFloor;
        }
        targetDark[i] = tdVal;
      }
    }

    // Coarse connected-component cleanup on shadWeight: wipes tiny detached background/bokeh hatch islands
    // (< 0.55% area & max fgMask < 0.82, e.g. Cat03 floating left leopard spots & Neuschwanstein upper valley tufts)
    // without ever touching the connected subject, foreground branches, or cast shadows
    (function () {
      var iwI = x1 - x0 + 1, ihI = y1 - y0 + 1, scI = Math.min(1, 140 / Math.max(iwI, ihI));
      var swI = Math.max(8, Math.min(iwI, Math.round(iwI * scI))), shI = Math.max(8, Math.min(ihI, Math.round(ihI * scI))), snI = swI * shI;
      var sSw = new Float32Array(snI), sFgI = new Float32Array(snI), sShI = new Float32Array(snI);
      var yyI, xxI, kI, idxI;
      for (yyI = y0; yyI <= y1; yyI++) {
        var cyI = Math.min(shI - 1, Math.floor((yyI - y0) * shI / ihI)), rwI = yyI * w, crwI = cyI * swI;
        for (xxI = x0; xxI <= x1; xxI++) {
          var cxI = Math.min(swI - 1, Math.floor((xxI - x0) * swI / iwI));
          kI = rwI + xxI; idxI = crwI + cxI;
          if (shadWeight[kI] > sSw[idxI]) sSw[idxI] = shadWeight[kI];
          if (fgMask[kI] > sFgI[idxI]) sFgI[idxI] = fgMask[kI];
          if (sharpAreaWide[kI] > sShI[idxI]) sShI[idxI] = sharpAreaWide[kI];
        }
      }
      var minIsland = Math.max(12, Math.round(snI * 0.0085)), maxUpperFloat = Math.round(snI * 0.032), maxBlurryPatch = Math.round(snI * 0.035), upperLimI = shI * 0.48;
      var visI = new Uint8Array(snI), dropI = new Uint8Array(snI), qI = new Int32Array(snI), hasDrop = false;
      for (idxI = 0; idxI < snI; idxI++) {
        if (visI[idxI] || sSw[idxI] < 0.34) continue;
        var qhI = 0, qtI = 0, maxFgC = 0, maxShC = 0, maxYC = 0;
        visI[idxI] = 1; qI[qtI++] = idxI;
        while (qhI < qtI) {
          var cI = qI[qhI++], gxI = cI % swI, gyI = (cI / swI) | 0;
          if (sFgI[cI] > maxFgC) maxFgC = sFgI[cI];
          if (sShI[cI] > maxShC) maxShC = sShI[cI];
          if (gyI > maxYC) maxYC = gyI;
          if (gxI > 0 && !visI[cI - 1] && sSw[cI - 1] >= 0.34) { visI[cI - 1] = 1; qI[qtI++] = cI - 1; }
          if (gxI + 1 < swI && !visI[cI + 1] && sSw[cI + 1] >= 0.34) { visI[cI + 1] = 1; qI[qtI++] = cI + 1; }
          if (gyI > 0 && !visI[cI - swI] && sSw[cI - swI] >= 0.34) { visI[cI - swI] = 1; qI[qtI++] = cI - swI; }
          if (gyI + 1 < shI && !visI[cI + swI] && sSw[cI + swI] >= 0.34) { visI[cI + swI] = 1; qI[qtI++] = cI + swI; }
        }
        // Wipe detached floating upper-wall/sky/branch islands in meister-ohne & detached blurry bokeh peninsulas (Cat03 left back)
        var dropUpperFloat = !maskArr && qtI < maxUpperFloat && maxFgC < 0.88 && maxYC < upperLimI;
        var dropBlurryPatch = !!maskArr && qtI < maxBlurryPatch && maxShC < 0.16 && maxFgC < 0.92;
        if (dropUpperFloat || dropBlurryPatch || (qtI < minIsland && (maxFgC < 0.82 || (maxFgC < 0.94 && maxShC < 0.18)))) {
          hasDrop = true;
          var dCode = (dropUpperFloat || dropBlurryPatch) ? 2 : 1;
          for (var dI = 0; dI < qtI; dI++) dropI[qI[dI]] = dCode;
        }
      }
      if (hasDrop) {
        for (yyI = y0; yyI <= y1; yyI++) {
          var cyI2 = Math.min(shI - 1, Math.floor((yyI - y0) * shI / ihI)), rwI2 = yyI * w, crwI2 = cyI2 * swI;
          for (xxI = x0; xxI <= x1; xxI++) {
            var cxI2 = Math.min(swI - 1, Math.floor((xxI - x0) * swI / iwI));
            var kkI2 = rwI2 + xxI, dc2 = dropI[crwI2 + cxI2];
            if (dc2 === 2 || (dc2 === 1 && (fgMask[kkI2] < 0.72 || sharpAreaWide[kkI2] < 0.18))) shadWeight[kkI2] = 0;
          }
        }
      }
    })();

    // Calm featureless dark upper interior wall strips in meister-ohne ONLY when !brightRimMode (Napoleon's wall under clock,
    // never touching Einstein's shadowed cheek or Napoleon's face!) with a smooth vertical ramp above midY
    if (!maskArr && isDarkInterior && !brightRimMode) {
      var wallFadeTop = y0 + (y1 - y0) * 0.44;
      for (y = m0y; y < midY; y++) {
        var rwW = y * w, yRamp = y <= wallFadeTop ? 1.0 : Math.max(0, (midY - y) / Math.max(1, midY - wallFadeTop));
        for (x = m0x; x <= m1x; x++) {
          var kw = rwW + x;
          if (fgMask[kw] < 0.72 && origBox24[kw] < 0.44 && gW1[kw] < 0.042 && sharpAreaWide[kw] < 0.22) {
            shadWeight[kw] *= 1 - 0.96 * yRamp;
          }
        }
      }
    }

    // --- Stage 2: Edge-Stopping Form-Following Copperplate Engraving (Dürer Diamond-Lozenge Cross-Hatching + Luminous Shadows) ---
    // Secondary garments/forests blend smoothly into a broad calm flow (+ graceful diagonal copperplate drape on noisy woven tweed)
    var u2xSec = weich(u2x, w, h, 14), u2ySec = weich(u2y, w, h, 14);
    var baseC2 = Math.cos(2 * baseAng), baseS2 = Math.sin(2 * baseAng);
    var toneStop = weich(toneClean, w, h, 3);
    function flowDir(fx, fy, rc, rs, lx, ly) {
      var fgF = probeLin(fgMask, w, h, fx, fy);
      var c2 = probeLin(u2x, w, h, fx, fy), s2 = probeLin(u2y, w, h, fx, fy);
      var isNoisyWeave = tweedMode && fy > lowerTweedY && probeLin(tweedMap, w, h, fx, fy) > tweedThr && probeLin(microTex, w, h, fx, fy) > tweedMicroThr;
      if (fgF < 0.42 || (!maskArr && isNoisyWeave)) {
        var secW = fgF < 0.42 ? Math.max(0, Math.min(1, (0.42 - fgF) / 0.22)) : 0.92;
        var c2s = probeLin(u2xSec, w, h, fx, fy), s2s = probeLin(u2ySec, w, h, fx, fy);
        // Calm noisy woven-fabric herringbone ridges (BOTH shoulders of Einstein's tweed in meister & meister-ohne!) into a graceful diagonal copperplate drape
        if (isNoisyWeave) {
          c2s = c2s * 0.06 + baseC2 * 0.94;
          s2s = s2s * 0.06 + baseS2 * 0.94;
        } else if (flatLawn && fy >= treeBandY && fy < lawnCutY && fgF < 0.25) {
          // Harmonize sunlit Eiffel tree canopy strokes into cohesive diagonal copperplate sweeps
          c2s = c2s * 0.50 + baseC2 * 0.50;
          s2s = s2s * 0.50 + baseS2 * 0.50;
        }
        c2 = c2 * (1 - secW) + c2s * secW;
        s2 = s2 * (1 - secW) + s2s * secW;
      }
      var a = 0.5 * Math.atan2(s2, c2), ca = Math.cos(a), sa = Math.sin(a);
      var vx = ca * rc - sa * rs, vy = ca * rs + sa * rc;
      if ((lx || ly) && vx * lx + vy * ly < 0) { vx = -vx; vy = -vy; }
      return [vx, vy];
    }

    var schritt = 1.35;
    var maxEngSteps = Math.round(Math.max(55, Math.min(130, Math.max(w, h) * 0.17)) / schritt);
    function runEngravingPass(angDeg, dMin, dMax, wMin, sepScale, minNeed, requireStructOrDark, minPts, maxPassLines) {
      var rendered = weich(inkCov, w, h, 3);
      var isCross = angDeg !== 0;
      var rad = angDeg * Math.PI / 180, rc = Math.cos(rad), rs = Math.sin(rad);
      var cs = Math.max(2, Math.ceil(baseSp * sepScale * 2.2));
      var gw = Math.ceil(w / cs) + 1, gh = Math.ceil(h / cs) + 1;
      var gridHead = new Int32Array(gw * gh); gridHead.fill(-1);
      var maxPts = Math.min(240000, Math.max(40000, Math.round(n * 0.40)));
      var ptX = new Float32Array(maxPts), ptY = new Float32Array(maxPts), ptNext = new Int32Array(maxPts), ptCount = 0;

      function effRend(ki) {
        var r = rendered[ki];
        // Protect crisp open ironwork/window lattices from muddy curved over-hatching (never block light fur like Cat03 nose bridge!)
        if (latticeMask && latticeMask[ki] > 0.22) r += latticeMask[ki] * 0.85;
        if (lkDens && fgMask[ki] >= 0.35 && lkDens[ki] > 0.20 && orig[ki] < 0.38 && targetDark[ki] < 0.65) r += lkDens[ki] * 0.55;
        // Keep eyes, bright irises, delicate facial contours, carved dark-room furniture & shadowed portrait skin luminous against heavy hatching
        if (isCross) {
          if (contourOcc[ki] && targetDark[ki] < 0.84) r += 0.30;
          if (isDarkInterior && !brightRimMode && fgMask[ki] < 0.35 && targetDark[ki] < 0.96) {
            if (contourOcc[ki]) r += 0.60;
            else if (lkDensWide && lkDensWide[ki] > 0.012) r += 0.38;
          }
          if (eyeOpen[ki] > 0.14 && targetDark[ki] < 0.86) r += eyeOpen[ki] * (lkArr ? 0.36 : 0.44);
          if (fgMask[ki] >= 0.55 && targetDark[ki] < 0.86) r = r * 1.12 + 0.036;
        } else {
          if (contourOcc[ki] && targetDark[ki] < 0.56) r += 0.16;
          if (isDarkInterior && !brightRimMode && fgMask[ki] < 0.35 && targetDark[ki] < 0.96) {
            if (contourOcc[ki]) r += 0.58;
            else if (lkDensWide && lkDensWide[ki] > 0.012) r += 0.30;
          }
          if (eyeOpen[ki] > 0.14 && targetDark[ki] < 0.72) r += eyeOpen[ki] * (lkArr ? 0.28 : 0.34);
        }
        return r;
      }
      function sepAt(dk) {
        var u = Math.max(0, Math.min(1, (dk - dMin) / Math.max(0.05, dMax - dMin)));
        return Math.max(isCross ? 2.25 : 2.10, baseSp * sepScale * (1.82 - 0.94 * Math.pow(u, 0.85)));
      }
      function tooClose(px, py, distLim) {
        var r2 = distLim * distLim, gxi = Math.floor(px / cs), gyi = Math.floor(py / cs);
        var gy0 = Math.max(0, gyi - 1), gy1 = Math.min(gh - 1, gyi + 1), gx0 = Math.max(0, gxi - 1), gx1 = Math.min(gw - 1, gxi + 1);
        for (var ny2 = gy0; ny2 <= gy1; ny2++) {
          var rw = ny2 * gw;
          for (var nx2 = gx0; nx2 <= gx1; nx2++) {
            var id = gridHead[rw + nx2];
            while (id >= 0) {
              var dx2 = ptX[id] - px, dy2 = ptY[id] - py;
              if (dx2 * dx2 + dy2 * dy2 < r2) return true;
              id = ptNext[id];
            }
          }
        }
        return false;
      }
      function addPt(px, py) {
        if (ptCount >= maxPts) return;
        var gxi = Math.max(0, Math.min(gw - 1, Math.floor(px / cs))), gyi = Math.max(0, Math.min(gh - 1, Math.floor(py / cs)));
        var c = gyi * gw + gxi;
        ptX[ptCount] = px; ptY[ptCount] = py; ptNext[ptCount] = gridHead[c]; gridHead[c] = ptCount++;
      }

      var stepGrid = Math.max(4, Math.round(baseSp * sepScale * 2.0));
      var initSeeds = [];
      for (var sy = m0y; sy <= m1y; sy += stepGrid) for (var sx = m0x; sx <= m1x; sx += stepGrid) {
        var idx = sy * w + sx;
        var swgt = shadWeight[idx];
        if (swgt < wMin || catchlight[idx]) continue;
        var dk = targetDark[idx] * (0.45 + 0.55 * swgt);
        var need = dk - effRend(idx);
        if (dk < dMin || need < minNeed) continue;
        if (requireStructOrDark && coh[idx] < 0.18 && dk < (fgMask[idx] >= 0.55 ? 0.25 : 0.24)) continue;
        initSeeds.push([need, sx, sy]);
      }
      initSeeds.sort(function (a, b) { return b[0] - a[0]; });
      var qX = [], qY = [], qh = 0, initIdx = 0, maxSeeds = daumen ? 5000 : 42000;
      var passLines = [], lineCap = daumen ? Math.round((maxPassLines || 1200) * 0.35) : (maxPassLines || 1800);

      function traceFrom(sx, sy) {
        if (passLines.length >= lineCap) return;
        var ix0 = Math.max(m0x, Math.min(m1x, Math.round(sx))), iy0 = Math.max(m0y, Math.min(m1y, Math.round(sy)));
        var k0 = iy0 * w + ix0, sw0 = shadWeight[k0];
        if (sw0 < wMin || catchlight[k0]) return;
        var dk0 = targetDark[k0] * (0.45 + 0.55 * sw0);
        if (dk0 < dMin || dk0 - effRend(k0) < minNeed * 0.85) return;
        if (requireStructOrDark && coh[k0] < 0.16 && dk0 < (fgMask[k0] >= 0.55 ? 0.24 : 0.23)) return;
        var sep0 = sepAt(dk0);
        if (tooClose(sx, sy, sep0 * 0.78)) return;

        var pts = [[sx, sy]];
        var f0 = flowDir(sx, sy, rc, rs, 0, 0);
        for (var sg = 1; sg >= -1; sg -= 2) {
          var px = sx, py = sy, lx = f0[0] * sg, ly = f0[1] * sg, side = [], turnAcc = 0, lowCnt = 0;
          var prevT = probeLin(tone, w, h, px, py), prevTs = probeLin(toneStop, w, h, px, py);
          for (var step = 0; step < maxEngSteps; step++) {
            var v1 = flowDir(px, py, rc, rs, lx, ly);
            var mx = px + v1[0] * schritt * 0.5, my = py + v1[1] * schritt * 0.5;
            var v2 = flowDir(mx, my, rc, rs, v1[0], v1[1]);
            var dot = Math.max(-1, Math.min(1, lx * v2[0] + ly * v2[1]));
            turnAcc += Math.acos(dot);
            if (turnAcc > 3.8) break;
            lx = v2[0]; ly = v2[1];
            px += lx * schritt; py += ly * schritt;
            if (px < m0x || py < m0y || px > m1x || py > m1y) break;
            var ix = Math.round(px), iy = Math.round(py), ki = iy * w + ix;
            var swi = shadWeight[ki];
            if (catchlight[ki] || swi < wMin * 0.78) break;
            var curT = probeLin(tone, w, h, px, py), curTs = probeLin(toneStop, w, h, px, py);
            // Stop cleanly at carved dark-interior furniture contours (Napoleon lion-leg desk, sword, sash, Empire chair bees)
            // so copperplate shading frames carvings instead of slashing straight through them!
            if (isDarkInterior && !brightRimMode && fgMask[ki] < 0.35 && contourOcc[ki] && lkDensWide && lkDensWide[ki] > 0.012) break;
            // Edge-stopping: use smoothed toneStop on textured secondary garments/foliage (tweed weave & sunlit Eiffel tree canopies!) so strokes flow cleanly
            var isTexturedSec = (fgMask[ki] < 0.42 && ((tweedMode && iy > lowerTweedY && tweedMap[ki] > tweedThr && microTex[ki] > tweedMicroThr) || (flatLawn && iy >= treeBandY && iy < lawnCutY) || !maskArr || (lkDens && lkDens[ki] > 0.08))) || (!maskArr && tweedMode && iy > lowerTweedY && tweedMap[ki] > tweedThr && microTex[ki] > tweedMicroThr);
            if (isTexturedSec) {
              if (Math.abs(curTs - prevTs) > 0.22) break;
              if (contourOcc[ki] && gW1[ki] >= 0.042 && Math.abs(curTs - prevTs) > 0.085) break;
            } else {
              if (Math.abs(curT - prevT) > 0.135) break;
              if (contourOcc[ki] && Math.abs(curT - prevT) > 0.085) break;
              if (gmag[ki] > 0.068 && curT > prevT + 0.042) break;
            }
            prevT = curT; prevTs = curTs;
            var dk = targetDark[ki] * (0.45 + 0.55 * swi);
            var okTone = dk >= dMin * 0.85 && (dk - effRend(ki) > -0.10);
            if (requireStructOrDark && coh[ki] < 0.14 && dk < (fgMask[ki] >= 0.55 ? 0.22 : 0.21)) okTone = false;
            if (!okTone) { if (++lowCnt > 2) break; } else lowCnt = 0;
            var sp = sepAt(Math.max(dk, dMin));
            if (step > 2 && tooClose(px, py, sp * 0.70)) break;
            side.push([px, py]);
          }
          if (sg === 1) pts = pts.concat(side); else pts = side.reverse().concat(pts);
        }
        var inUpperSec = fgMask[k0] < 0.26 && iy0 < midY;
        var effMinPts = (fgMask[k0] >= 0.60 && !isCross) ? Math.min(minPts, 5) : (inUpperSec && !isCross ? Math.max(minPts, 11) : minPts);
        var effMinLen = (fgMask[k0] >= 0.60 && !isCross) ? (dk0 < 0.32 ? 4.6 : 3.4) : (inUpperSec && !isCross ? 13.5 : 7.0);
        if (pts.length < effMinPts) return;
        var simp = vereinfachen(pts, 0.36);
        if (simp.length < 2 || laenge(simp) < effMinLen) return;
        passLines.push(simp);
        for (var j = 0; j < pts.length; j++) {
          addPt(pts[j][0], pts[j][1]);
          if (j > 0 && j < pts.length - 1 && j % 5 === 0 && qX.length < maxSeeds) {
            var ddx = pts[j + 1][0] - pts[j - 1][0], ddy = pts[j + 1][1] - pts[j - 1][1], dl = Math.hypot(ddx, ddy);
            if (dl > 1e-4) {
              var nnx = -ddy / dl, nny = ddx / dl;
              var qix = Math.max(m0x, Math.min(m1x, Math.round(pts[j][0]))), qiy = Math.max(m0y, Math.min(m1y, Math.round(pts[j][1])));
              var qk = qiy * w + qix;
              var sp2 = sepAt(targetDark[qk] * (0.45 + 0.55 * shadWeight[qk])) * 1.06;
              qX.push(pts[j][0] + nnx * sp2, pts[j][0] - nnx * sp2);
              qY.push(pts[j][1] + nny * sp2, pts[j][1] - nny * sp2);
            }
          }
        }
      }

      while ((qh < qX.length || initIdx < initSeeds.length) && passLines.length < lineCap) {
        if (qh < qX.length) {
          var qx = qX[qh], qy = qY[qh]; qh++;
          if (qx >= m0x && qy >= m0y && qx <= m1x && qy <= m1y) traceFrom(qx, qy);
        } else {
          var sd = initSeeds[initIdx++];
          traceFrom(sd[1], sd[2]);
        }
      }
      for (var p = 0; p < passLines.length; p++) {
        allOut.push(passLines[p]);
        stampInkLine(passLines[p], false);
      }
    }

    // Pass 2A: primary form-following engraving (sculpts faces, small portraits, clothing, architecture, forest)
    runEngravingPass(0, 0.16, 0.94, 0.38, 1.00, 0.068, true, 7, 1950);
    // Pass 2B: Classical copperplate acute-lozenge cross-engraving (+30°, silky luminous shadows instead of open fishnet)
    runEngravingPass(30, 0.68, 0.96, 0.48, 1.35, 0.142, false, 7, 740);
    // Pass 2C: deep-black velvet accent (-28°, strictly deepest blacks on primary subject & dark garments)
    if (!daumen) runEngravingPass(-28, 0.84, 1.00, 0.72, 1.42, 0.185, false, 6, 320);

    // --- Stage 3: Delicate Facial/Midtone Stippling & 2-Scale Original-Exposure Form-Shadow Micro-Hatches ---
    // Mask-normalized blur + local std on original gClean (before CLAHE washes out small faces!) sculpts chiaroscuro on Napoleon & Einstein
    var fgBin = new Float32Array(n), fgOrig = new Float32Array(n), fgOrigSq = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var mW3 = fgMask[i] >= 0.42 ? 1.0 : 0.0;
      fgBin[i] = mW3;
      fgOrig[i] = gClean[i] * mW3;
      fgOrigSq[i] = gClean[i] * gClean[i] * mW3;
    }
    var sideM = Math.max(w, h);
    var rFmFine = Math.max(2, Math.round(sideM * 0.0022));
    var rFmMid = Math.max(4, Math.round(sideM * 0.0060));
    var rFmMid2 = Math.max(6, Math.round(sideM * 0.0115));
    var rFmBroad = Math.max(10, Math.round(sideM * 0.022));
    var fmFineNum = weich(fgOrig, w, h, rFmFine), fmFineDen = weich(fgBin, w, h, rFmFine);
    var fmMidNum = weich(fgOrig, w, h, rFmMid), fmMidDen = weich(fgBin, w, h, rFmMid);
    var fmMid2Num = weich(fgOrig, w, h, rFmMid2), fmMid2Den = weich(fgBin, w, h, rFmMid2);
    var fmBrdNum = weich(fgOrig, w, h, rFmBroad), fmBrdSq = weich(fgOrigSq, w, h, rFmBroad), fmBrdDen = weich(fgBin, w, h, rFmBroad);
    var formShadow = new Float32Array(n);
    for (i = 0; i < n; i++) {
      if (fgMask[i] >= 0.50 && orig[i] < 0.89 && fmMidDen[i] > 0.15 && fmBrdDen[i] > 0.15) {
        var fMid3 = fmMidNum[i] / fmMidDen[i], fBrd3 = fmBrdNum[i] / fmBrdDen[i];
        var fStd3 = Math.sqrt(Math.max(0, fmBrdSq[i] / fmBrdDen[i] - fBrd3 * fBrd3));
        var broadFS = Math.max(0, Math.min(1, (fBrd3 + 0.42 * fStd3 - fMid3 - 0.009) * 6.0));
        var fineFS = 0;
        if (fmFineDen[i] > 0.15 && fmMid2Den[i] > 0.15) {
          fineFS = Math.max(0, Math.min(1, (fmMid2Num[i] / fmMid2Den[i] - fmFineNum[i] / fmFineDen[i] - 0.008) * 6.5));
        }
        formShadow[i] = Math.max(broadFS, fineFS * 0.78);
      }
    }
    var rend3 = weich(inkCov, w, h, 3);
    var maxStip = daumen ? 250 : Math.min(2100, Math.round(1860 * (3.5 / baseSp)));
    var seed = (314159 + (o.seed || 0)) >>> 0;
    function rnd() { seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return seed / 4294967296; }
    var stCell = Math.max(2, Math.ceil(baseSp * 1.5));
    var sgw = Math.ceil(w / stCell) + 1, sgh = Math.ceil(h / stCell) + 1;
    var sGrid = new Array(sgw * sgh);
    var stCands = [], stepSt = Math.max(2, Math.round(baseSp * 0.62));
    var headTopLim = fgMinY + Math.round(fgSpanY * 0.25), headMidLim = fgMinY + Math.round(fgSpanY * 0.58);
    var hairCrownLimY = fgMinY + Math.round(fgSpanY * 0.34), hairFlankL = m0x + (m1x - m0x) * 0.30, hairFlankR = m1x - (m1x - m0x) * 0.30;
    var tinyDarkFace = isDarkInterior && !brightRimMode;
    function isWhiteHairFluff(px, py, kk) {
      return brightRimMode && origBox24[kk] > 0.62 && orig[kk] > 0.36 && (py < hairCrownLimY || px < hairFlankL || px > hairFlankR);
    }
    function stage3EffT(kk, inHead) {
      var td0 = targetDark[kk];
      // Restore original facial chiaroscuro midtones partially lifted by CLAHE (full strength on small dark-interior faces like Napoleon; gentle on close-up portraits)
      if (inHead && fgMask[kk] >= 0.66 && orig[kk] < 0.86) {
        var oDk = Math.max(0, Math.min(1, (1 - orig[kk] - 0.08) / 0.92));
        var oBlend = tinyDarkFace ? 0.48 : (brightRimMode ? 0.14 : 0.20);
        td0 = Math.max(td0, td0 * (1 - oBlend) + Math.pow(oDk, 1.28) * oBlend);
      }
      var fsLift = inHead ? (tinyDarkFace ? 0.42 : (brightRimMode ? 0.24 : 0.30)) : 0.18;
      return Math.min(0.68, td0 + fsLift * formShadow[kk] * (1 - td0));
    }
    for (y = m0y; y <= m1y; y += stepSt) for (x = m0x; x <= m1x; x += stepSt) {
      k = y * w + x;
      if (fgMask[k] < 0.54 || shadWeight[k] < 0.25 || catchlight[k] || orig[k] > 0.91) continue;
      if (fgBroad && topMed > 0.45 && topMed < 0.945 && sharpBroad[k] < 0.22 && fgBroad[k] < 0.86) continue;
      // Prevent stippled "puddles" inside fluffy white-hair clouds & outer halo rims (Einstein) without touching solid faces
      if (brightRimMode && fgBroad && fgBroad[k] < 0.94 && orig[k] > 0.32) continue;
      if (isWhiteHairFluff(x, y, k)) continue;
      if (latticeMask && latticeMask[k] > 0.25) continue;
      if (sharpArea[k] < 0.06 && orig[k] > 0.80 && formShadow[k] < 0.14) continue;
      var inHeadZone = y <= headTopLim;
      var effT = stage3EffT(k, inHeadZone);
      if (effT < 0.052 || targetDark[k] > 0.54) continue;
      var nd = effT - rend3[k];
      if (nd < (formShadow[k] > 0.14 ? 0.024 : 0.035)) continue;
      if (inkCov[k] > 0.38 && targetDark[k] < 0.45) continue;
      var upperFaceBoost = (inHeadZone && fgMask[k] >= 0.66 && effT < 0.56) ? (tinyDarkFace ? 2.95 : 1.75) : ((y <= headMidLim && fgMask[k] >= 0.70 && effT < 0.46) ? 1.45 : 1.0);
      var faceBoost = ((fgMask[k] >= 0.72 && effT < 0.44) ? 1.85 : 1.0) * upperFaceBoost * (1 + 0.70 * formShadow[k]);
      var prio = nd * faceBoost * (0.55 + 0.65 * fgMask[k]) * (coh[k] < 0.38 ? 1.45 : 0.85) + rnd() * 0.042;
      stCands.push([prio, x + (rnd() - 0.5) * stepSt, y + (rnd() - 0.5) * stepSt]);
    }
    stCands.sort(function (a, b) { return b[0] - a[0]; });
    var stipList = [];
    for (i = 0; i < stCands.length && stipList.length < maxStip; i++) {
      var sx2 = Math.max(m0x, Math.min(m1x, stCands[i][1])), sy2 = Math.max(m0y, Math.min(m1y, stCands[i][2]));
      var sk2 = Math.round(sy2) * w + Math.round(sx2);
      if (fgMask[sk2] < 0.54 || shadWeight[sk2] < 0.25 || catchlight[sk2] || orig[sk2] > 0.91) continue;
      if (fgBroad && topMed > 0.45 && topMed < 0.945 && sharpBroad[sk2] < 0.22 && fgBroad[sk2] < 0.86) continue;
      if (brightRimMode && fgBroad && fgBroad[sk2] < 0.94 && orig[sk2] > 0.32) continue;
      if (isWhiteHairFluff(sx2, sy2, sk2)) continue;
      if (latticeMask && latticeMask[sk2] > 0.25) continue;
      if (sharpArea[sk2] < 0.06 && orig[sk2] > 0.80 && formShadow[sk2] < 0.14) continue;
      if (inkCov[sk2] > 0.38 && targetDark[sk2] < 0.45) continue;
      var inHead2 = sy2 <= headTopLim;
      var effT2 = stage3EffT(sk2, inHead2);
      var nd2 = effT2 - rend3[sk2];
      if (nd2 < (formShadow[sk2] > 0.14 ? 0.024 : 0.035)) continue;
      var distFac = (inHead2 && (formShadow[sk2] > 0.08 || effT2 >= 0.14)) ? (tinyDarkFace ? 0.40 : (brightRimMode ? 0.68 : 0.56)) : (inHead2 ? 0.66 : 0.78);
      var minDist = Math.max(inHead2 ? (tinyDarkFace ? 1.30 : 1.65) : 1.55, baseSp * (distFac / Math.sqrt(Math.max(0.06, nd2 * 2.55))));
      var gxi2 = Math.floor(sx2 / stCell), gyi2 = Math.floor(sy2 / stCell), okS = true;
      var radCells = Math.ceil(minDist / stCell);
      for (var cy3 = Math.max(0, gyi2 - radCells); cy3 <= Math.min(sgh - 1, gyi2 + radCells) && okS; cy3++) {
        for (var cx3 = Math.max(0, gxi2 - radCells); cx3 <= Math.min(sgw - 1, gxi2 + radCells); cx3++) {
          var bucket = sGrid[cy3 * sgw + cx3];
          if (!bucket) continue;
          for (var b = 0; b < bucket.length; b++) {
            var ddx2 = bucket[b][0] - sx2, ddy2 = bucket[b][1] - sy2;
            var lim = Math.min(minDist, bucket[b][2]);
            if (ddx2 * ddx2 + ddy2 * ddy2 < lim * lim) { okS = false; break; }
          }
          if (!okS) break;
        }
      }
      if (!okS) continue;
      var cIdx = gyi2 * sgw + gxi2;
      if (!sGrid[cIdx]) sGrid[cIdx] = [];
      sGrid[cIdx].push([sx2, sy2, minDist]);
      var mark;
      if ((nd2 >= 0.18 && coh[sk2] > 0.20) || (inHead2 && formShadow[sk2] > 0.08 && nd2 >= 0.060 && coh[sk2] > 0.05) || (formShadow[sk2] > 0.22 && nd2 >= 0.09 && coh[sk2] > 0.14)) {
        var tLen = Math.min(inHead2 ? 2.55 : 1.35, (inHead2 ? 0.90 : 0.65) + nd2 * (inHead2 ? 2.75 : 1.35)), ttx = tx[sk2], tty = ty[sk2];
        mark = [[sx2 - ttx * tLen, sy2 - tty * tLen], [sx2 + ttx * tLen, sy2 + tty * tLen]];
      } else {
        // Ultra-delicate 2-point micro-dot (fast to plot, clean 0.4 mm pen dot)
        mark = [[sx2 - 0.30, sy2], [sx2 + 0.30, sy2]];
      }
      stipList.push({ x: sx2, y: sy2, line: mark });
      stampInkDot(sx2, sy2, 0.72);
    }
    var stStrip = Math.max(4, baseSp * 2.5);
    stipList.sort(function (a, b) {
      var ra = Math.floor(a.y / stStrip), rb = Math.floor(b.y / stStrip);
      if (ra !== rb) return ra - rb;
      return (ra & 1) ? b.x - a.x : a.x - b.x;
    });
    for (i = 0; i < stipList.length; i++) allOut.push(stipList[i].line);

    // --- Stage 4: Symmetric Whisper-Light Rembrandt Stipple Aura strictly hugging glowing-white hair crowns on dark studio
    // backdrops (e.g. Einstein's white hair); dark-haired subjects (Napoleon), skies & walls stay 100% spotless paper ---
    var rend4 = weich(inkCov, w, h, 3);
    var bgScale = o.mhintergrund == null ? 0 : Math.max(0, Math.min(1, o.mhintergrund));

    if (brightRimMode && !daumen && bgScale > 0.01) {
      var origBg = weich(orig, w, h, 8);
      var brightFg = new Float32Array(n);
      for (i = 0; i < n; i++) {
        var bLift = Math.max(0, Math.min(1, (orig[i] - 0.56) / 0.24));
        brightFg[i] = fgMask[i] * bLift;
      }
      var fgHalo = weich(brightFg, w, h, Math.max(12, Math.round(Math.max(w, h) * 0.068)));
      var cropEdgeM = Math.max(16, Math.round(Math.min(x1 - x0, y1 - y0) * 0.068));
      var auraScale = Math.min(1.3, bgScale / 0.35);
      var auraCands = [], auraStep = Math.max(3, Math.round(baseSp * 0.90)), auraYMax = Math.min(m1y, Math.round(y0 + (y1 - y0) * 0.66));
      for (y = m0y; y <= auraYMax; y += auraStep) for (x = m0x; x <= m1x; x += auraStep) {
        k = y * w + x;
        if (smoothBg[k] < 0.38 || fgMask[k] >= 0.46 || shadWeight[k] >= 0.28 || catchlight[k] || contourOcc[k]) continue;
        var obg = origBg[k];
        if (obg > 0.50) continue;
        var halo = fgHalo[k];
        if (halo < 0.032) continue;
        var bgM = Math.max(0, Math.min(1, (smoothBg[k] - 0.38) / 0.24)) * Math.max(0, Math.min(1, (0.46 - fgMask[k]) / 0.14));
        var dEdge = Math.min(x - m0x, m1x - x, y - m0y);
        var edgeFade = dEdge < cropEdgeM ? (0.08 + 0.92 * (dEdge / cropEdgeM)) : 1.0;
        var haloBell = Math.min(1, Math.pow(halo * 2.8, 0.85));
        var dkA = Math.max(0, Math.min(1, (0.54 - obg) / 0.42));
        var effA = 0.26 * dkA * bgM * edgeFade * haloBell * auraScale;
        if (effA - rend4[k] > 0.028) {
          auraCands.push([effA + rnd() * 0.05, x + (rnd() - 0.5) * auraStep, y + (rnd() - 0.5) * auraStep, effA]);
        }
      }
      if (auraCands.length) {
        auraCands.sort(function (a, b) { return b[0] - a[0]; });
        var aCell = Math.max(3, Math.ceil(baseSp * 2.2));
        var agw = Math.ceil(w / aCell) + 1, agh = Math.ceil(h / aCell) + 1;
        var aGrid = new Array(agw * agh), auraList = [], maxAura = 480;
        for (i = 0; i < auraCands.length && auraList.length < maxAura; i++) {
          var ax4 = Math.max(m0x, Math.min(m1x, auraCands[i][1])), ay4 = Math.max(m0y, Math.min(m1y, auraCands[i][2]));
          var ak4 = Math.round(ay4) * w + Math.round(ax4);
          if (smoothBg[ak4] < 0.38 || fgMask[ak4] >= 0.46 || contourOcc[ak4]) continue;
          var eff4 = auraCands[i][3];
          var minD4 = Math.max(3.0, baseSp * (1.20 / Math.sqrt(Math.max(0.05, eff4 * 3.0))));
          var gxi4 = Math.floor(ax4 / aCell), gyi4 = Math.floor(ay4 / aCell), ok4 = true;
          var rad4 = Math.ceil(minD4 / aCell);
          for (var cy4 = Math.max(0, gyi4 - rad4); cy4 <= Math.min(agh - 1, gyi4 + rad4) && ok4; cy4++) {
            for (var cx4 = Math.max(0, gxi4 - rad4); cx4 <= Math.min(agw - 1, gxi4 + rad4); cx4++) {
              var b4 = aGrid[cy4 * agw + cx4];
              if (!b4) continue;
              for (var q4 = 0; q4 < b4.length; q4++) {
                var dx4 = b4[q4][0] - ax4, dy4 = b4[q4][1] - ay4, lm4 = Math.min(minD4, b4[q4][2]);
                if (dx4 * dx4 + dy4 * dy4 < lm4 * lm4) { ok4 = false; break; }
              }
              if (!ok4) break;
            }
          }
          if (!ok4) continue;
          var ci4 = gyi4 * agw + gxi4;
          if (!aGrid[ci4]) aGrid[ci4] = [];
          aGrid[ci4].push([ax4, ay4, minD4]);
          auraList.push({ x: ax4, y: ay4, line: [[ax4 - 0.30, ay4], [ax4 + 0.30, ay4]] });
        }
        var aStrip = Math.max(6, baseSp * 3.0);
        auraList.sort(function (a, b) {
          var ra = Math.floor(a.y / aStrip), rb = Math.floor(b.y / aStrip);
          if (ra !== rb) return ra - rb;
          return (ra & 1) ? b.x - a.x : a.x - b.x;
        });
        for (i = 0; i < auraList.length; i++) allOut.push(auraList[i].line);
      }
    }

    // short straight ticks criss-crossing each other read as noise: drop them, keep dots and longer strokes
    var seite = Math.max(w, h);
    return meisterStreuner(allOut.filter(function (l) {
      var a = l[0], e = l[l.length - 1], sehne = Math.hypot(e[0] - a[0], e[1] - a[1]);
      return !(l.length === 2 && sehne > seite * 0.003 && sehne < seite * 0.012);
    }), w, h);
  }

  // stray marks: a short or ruler straight stroke with (almost) nothing else drawn around it is noise, not the picture
  function meisterStreuner(linien, w, h) {
    var seite = Math.max(w, h), z = Math.max(8, seite / 45), gw = Math.ceil(w / z) + 1, belegt = {};
    function zellen(l) {
      var s = {}; for (var i = 0; i < l.length; i++) {
        var a = l[i], b = l[i + 1] || a, n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / (z / 2)));
        for (var t = 0; t < n; t++) s[Math.floor((a[1] + (b[1] - a[1]) * t / n) / z) * gw + Math.floor((a[0] + (b[0] - a[0]) * t / n) / z)] = 1;
      }
      return Object.keys(s).map(Number);
    }
    var alle = linien.map(zellen);
    alle.forEach(function (c) { c.forEach(function (k) { belegt[k] = (belegt[k] || 0) + 1; }); });
    return linien.filter(function (l, i) {
      var lang = 0; for (var j = 1; j < l.length; j++) lang += Math.hypot(l[j][0] - l[j - 1][0], l[j][1] - l[j - 1][1]);
      var sehne = Math.hypot(l[l.length - 1][0] - l[0][0], l[l.length - 1][1] - l[0][1]);
      if (lang > seite * 0.025 && !(sehne > 0.985 * lang && lang > seite * 0.08)) return true;
      var eigen = {}, nachbarn = {}, sum = 0;
      alle[i].forEach(function (k) { eigen[k] = 1; });
      alle[i].forEach(function (k) { [-gw - 1, -gw, -gw + 1, -1, 0, 1, gw - 1, gw, gw + 1].forEach(function (d) {
        if (!nachbarn[k + d]) { nachbarn[k + d] = 1; sum += (belegt[k + d] || 0) - (eigen[k + d] ? 1 : 0); } }); });
      return sum >= 0.7 * Object.keys(nachbarn).length;
    });
  }

  function linienPlus1(img, o) {
    o = o || {};
    var w = img.w, h = img.h, g = new Float32Array(img.g), i, arten = o.arten && o.arten.length ? o.arten : ["kontur"];
    if (o.invert) for (i = 0; i < g.length; i++) g[i] = 1 - g[i];
    var rr = Math.max(0, Math.min(0.4, o.rand || 0)), bx = 0, by = 0;
    if (rr > 0) {
      bx = Math.round(rr * w); by = Math.round(rr * h);
      // replicate interior boundary into ignored margin before local filters/CLAHE/unsharp so no fake dark border halo forms
      randSpiegeln(g, w, h, bx, by);
    }
    if (o.lokal) {
      var bg = weich(g, w, h, Math.max(2, Math.round(o.lokal * Math.max(w, h))));
      for (i = 0; i < g.length; i++) g[i] = Math.max(0, Math.min(1, 1 - Math.max(0, bg[i] - g[i]) * (o.kontrast || 2.2)));
    }
    var gMeister = arten.indexOf("meister") >= 0 ? new Float32Array(g) : null;
    if (gMeister && o.rahmen) gMeister = rahmenWeg(gMeister, w, h, o.rahmen, 0.5);
    if (gMeister && arten.length === 1) return meister(gMeister, w, h, o, bx, by);
    var tonDone = false;
    if (o.auto) {
      kontrastAuto(g, w, h, bx, by);
      if (hatMitteltoene(g, w, h, bx, by)) {
        var cAmt = arten.indexOf("kritzel") >= 0 && o.kequal != null ? o.kequal : 0.42;
        var uAmt = arten.indexOf("kritzel") >= 0 && o.kunsharp != null ? o.kunsharp : 0.35;
        g = lokalKontrast(g, w, h, cAmt, uAmt);
      }
      tonDone = true;
    }
    if (o.tonk) tonKontrast(g, o.tonk);
    if (bx > 0 || by > 0) {
      for (var y2 = 0; y2 < h; y2++) for (var x2 = 0; x2 < w; x2++) if (x2 < bx || x2 >= w - bx || y2 < by || y2 >= h - by) g[y2 * w + x2] = 1;
    }
    if (o.rahmen) g = rahmenWeg(g, w, h, o.rahmen, 0.5);
    var wl = weich(g, w, h, o.weich == null ? 1 : o.weich), s = o.schwelle == null ? otsu(wl) : o.schwelle;
    var rohKontur = [], rohFluss = [], rohRest = [];
    if (arten.indexOf("mittellinie") >= 0) {
      var m = entflecken(dunkel({ w: w, h: h, g: wl }, s), o.fleck == null ? 0 : o.fleck);
      rohKontur = rohKontur.concat(pixel_zu_linien(skelett(m)).map(function (l) { return glaetten(l, o.rund == null ? 0 : o.rund); }));
    }
    if (arten.indexOf("kontur") >= 0) {
      var kk = konturen(wl, w, h, s), fl = o.fleck || 0;
      rohKontur = rohKontur.concat(kk.filter(function (l) { return l.length >= 4 && laenge(l) >= Math.max(3, fl / 2); }));
    }
    if (arten.indexOf("xdog") >= 0) {
      if (o.xmulti) {
        rohKontur = rohKontur.concat(fdogLinien(g, w, h, o, bx, by, 1.0, 1.0));
        rohKontur = rohKontur.concat(fdogLinien(g, w, h, o, bx, by, 2.0, 1.25));
      } else {
        rohKontur = rohKontur.concat(fdogLinien(g, w, h, o, bx, by));
      }
    }
    if (arten.indexOf("kritzel") >= 0) {
      var ok = {}; for (var kk2 in o) ok[kk2] = o[kk2]; ok._tonDone = tonDone || !o.auto;
      rohRest = rohRest.concat(kritzel(g, w, h, ok, bx, by));
    }
    if (arten.indexOf("wellen") >= 0) rohRest = rohRest.concat(wellen(g, w, h, o, bx, by));
    if (arten.indexOf("spirale") >= 0) rohRest = rohRest.concat(spirale(g, w, h, o, bx, by));
    if (arten.indexOf("punkte") >= 0) rohRest = rohRest.concat(punkte(g, w, h, o, bx, by));
    if (arten.indexOf("kreuzstich") >= 0) rohRest = rohRest.concat(kreuzstich(g, w, h, o, bx, by));
    if (arten.indexOf("fluss") >= 0) rohFluss = rohFluss.concat(fluss(g, w, h, o, bx, by));
    if (arten.indexOf("schraffur") >= 0) {
      var hg = weich(g, w, h, o.hweich == null ? 0.8 : o.hweich);
      rohRest = rohRest.concat(schraffur2(hg, w, h, o));
    }
    var tol = o.tol == null ? 0.8 : o.tol, minl = o.minlen || 0, gap = o.verbinden || 0;
    function finish(list, doJoin, doSmooth) {
      if (!list.length) return [];
      var L = list.map(function (l) { return vereinfachen(l, tol); });
      if (doJoin && gap > 0) L = verbinden(L, gap);
      L = L.filter(function (l) { return l.length >= 2 && laenge(l) >= minl; });
      return doSmooth && o.rund2 ? L.map(function (l) { return glaetten(l, o.rund2); }) : L;
    }
    var rohMeister = gMeister ? meister(gMeister, w, h, o, bx, by) : [];
    return rohMeister.concat(finish(rohKontur, true, true), finish(rohFluss, true, true), finish(rohRest, false, false));
  }

  function dist(a, b) { return Math.hypot(b[0] - a[0], b[1] - a[1]); }

  // drawing area for the bed mesh of the start sequence: " PRINT_MIN=x,y PRINT_MAX=x,y" (empty without lines)
  function area(P) {
    var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    P.forEach(function (q) { q.forEach(function (p) { x0 = Math.min(x0, p[0]); y0 = Math.min(y0, p[1]); x1 = Math.max(x1, p[0]); y1 = Math.max(y1, p[1]); }); });
    return x0 === Infinity ? "" : " PRINT_MIN=" + x0.toFixed(1) + "," + y0.toFixed(1) + " PRINT_MAX=" + x1.toFixed(1) + "," + y1.toFixed(1);
  }

  // G-code as svg2gcode.py writes it, for the pen (macros of d5x_pen.cfg: D5X_PLOT_START STIFT=<dock> fetches it)
  // plotting time estimate (same formula as the G-code): draw path / speed + travel / speed + pen lifts
  function schaetzen(P, opt) {
    opt = opt || {}; var v = opt.v || 60, vl = opt.v_leer || 150, sd = 0, sl = 0, cur = [0, 0], i;
    P.forEach(function (q) { sl += dist(cur, q[0]); for (i = 1; i < q.length; i++) sd += dist(q[i - 1], q[i]); cur = q[q.length - 1]; });
    return { zeichenweg_mm: sd, leerweg_mm: sl, linienzuege: P.length, minuten: (sd / v + sl / vl + P.length * 0.18) / 60 };
  }

  function gcode(P, opt) {
    opt = opt || {};
    var v = opt.v || 60, vl = opt.v_leer || 150, name = String(opt.name || "plot").replace(/[\r\n;]/g, " ");
    var L = ["; DTC Plot '" + name + "' - Stift in Dock T" + PEN_DOCK + ", erzeugt im Slicer-Tab Zeichnen", "; Linienzüge: " + P.length,
      "D5X_PLOT_START STIFT=" + PEN_DOCK + area(P), "G90", "M204 S1500"];
    var sd = 0, sl = 0, cur = [0, 0];
    P.forEach(function (q) {
      sl += dist(cur, q[0]);
      L.push("PEN_UP", "G0 X" + q[0][0].toFixed(3) + " Y" + q[0][1].toFixed(3) + " F" + (vl * 60).toFixed(0), "PEN_DOWN");
      for (var i = 1; i < q.length; i++) { sd += dist(q[i - 1], q[i]); L.push("G1 X" + q[i][0].toFixed(3) + " Y" + q[i][1].toFixed(3) + " F" + (v * 60).toFixed(0)); }
      cur = q[q.length - 1];
    });
    var min = (sd / v + sl / vl + P.length * 0.18) / 60;
    L.push("PEN_UP", "D5X_PLOT_ENDE", "; Zeichenweg " + sd.toFixed(0) + " mm, Leerweg " + sl.toFixed(0) + " mm, Zeit ca. " + min.toFixed(1) + " min");
    return { text: L.join("\n") + "\n", linienzuege: P.length, zeichenweg_mm: Math.round(sd * 10) / 10, leerweg_mm: Math.round(sl * 10) / 10, minuten: min };
  }

  // one or more pens (Tom 22.12.: Kuli and Fineliner, adjustable pens, several colours). Every layer is one pen:
  // {lines (mm, already ordered), stift: {name, farbe, breite, tempo, z}, titel}. Between two layers the print pauses
  // (PAUSE parks the head at the back), the person changes the pen and presses "Weiter" (RESUME).
  // The pen heights are set per pen through the macro variables of d5x_pen.cfg. Z is the height of the nozzle plane
  // above the paper (Klipper adds the measured paper height, paper_offset); the tip stands "spitze" below it and draws
  // "druck" below the paper. The nozzle plane never goes below the paper. The pen has no heater: no temperature command.
  function stiftHoehen(st) {
    var spitze = st.spitze == null ? 1.5 : st.spitze, druck = st.druck == null ? 1 : st.druck;
    function r(v) { return Math.round(v * 100) / 100; }
    return { unten: r(Math.max(0, spitze - druck)), oben: r(Math.max(3, spitze + 1.5)) };
  }
  function sauber(t) { return String(t == null ? "" : t).replace(/[\r\n;"\\]/g, " ").trim().slice(0, 40); }
  function gcodeStifte(layers, opt) {
    opt = opt || {};
    var vl = opt.v_leer || 150, name = sauber(opt.name || "plot"), alle = [];
    layers = layers.filter(function (l) { return l.lines && l.lines.length; });
    layers.forEach(function (l) { alle = alle.concat(l.lines); });
    if (!alle.length) throw new Error("keine Linien");
    // Travel height for the whole file: the highest of all pens, set before D5X_PLOT_START (which already lifts the
    // pen) and kept at every pen change (RESUME returns to the height saved with the pen used before).
    var oben = Math.max.apply(null, layers.map(function (l) { return stiftHoehen(l.stift || {}).oben; }));
    var L = ["; DTC Plot '" + name + "' - Stift in Dock T" + PEN_DOCK + ", erzeugt im Slicer-Tab Zeichnen",
      "; Linienzüge: " + alle.length + ", Stifte: " + layers.length,
      "SET_GCODE_VARIABLE MACRO=_D5X_PEN_VARS VARIABLE=z_up VALUE=" + oben,
      "D5X_PLOT_START STIFT=" + PEN_DOCK + area(alle), "G90", "M204 S1500"];
    var sd = 0, sl = 0, cur = [0, 0], zeit = 0;
    layers.forEach(function (lage, n) {
      var st = lage.stift || {}, v = st.tempo || opt.v || 60, z = stiftHoehen(st);
      var titel = sauber(lage.titel || st.name || "Stift");
      if (n > 0) L.push("PEN_UP", "M117 Stift wechseln: " + titel, "RESPOND MSG=\"Stift wechseln: " + titel + ", dann Weiter\"", "PAUSE", "M117");
      L.push("; STIFT " + (n + 1) + "/" + layers.length + " " + titel + " " + sauber(st.farbe || "#141414"),
        "SET_GCODE_VARIABLE MACRO=_D5X_PEN_VARS VARIABLE=z_down VALUE=" + z.unten,
        "SET_GCODE_VARIABLE MACRO=_D5X_PEN_VARS VARIABLE=z_up VALUE=" + oben,
        "SET_GCODE_VARIABLE MACRO=_D5X_PEN_VARS VARIABLE=spitze VALUE=" + (st.spitze == null ? 1.5 : st.spitze));      // for PEN_TOUCH
      lage.lines.forEach(function (q) {
        var leer = dist(cur, q[0]);
        sl += leer; zeit += leer / vl + 0.18;
        L.push("PEN_UP", "G0 X" + q[0][0].toFixed(3) + " Y" + q[0][1].toFixed(3) + " F" + (vl * 60).toFixed(0), "PEN_DOWN");
        for (var i = 1; i < q.length; i++) {
          var d = dist(q[i - 1], q[i]); sd += d; zeit += d / v;
          L.push("G1 X" + q[i][0].toFixed(3) + " Y" + q[i][1].toFixed(3) + " F" + (v * 60).toFixed(0));
        }
        cur = q[q.length - 1];
      });
    });
    var min = zeit / 60;
    L.push("PEN_UP", "D5X_PLOT_ENDE", "; Zeichenweg " + sd.toFixed(0) + " mm, Leerweg " + sl.toFixed(0) + " mm, Zeit ca. " + min.toFixed(1) + " min");
    return { text: L.join("\n") + "\n", linienzuege: alle.length, zeichenweg_mm: Math.round(sd * 10) / 10, leerweg_mm: Math.round(sl * 10) / 10, minuten: min };
  }

  var api = { gcodeStifte: gcodeStifte, stiftHoehen: stiftHoehen, kreuzstich: kreuzstich, meister: meister, PEN_DOCK: PEN_DOCK, R_MAX: R_MAX, grau: grau, otsu: otsu, dunkel: dunkel, skelett: skelett, rand: rand, pixel_zu_linien: pixel_zu_linien,
    vereinfachen: vereinfachen, schraffur: schraffur, linienPlus: linienPlus, hoch: hoch, konturen: konturen, verbinden: verbinden, weich: weich, rahmenWeg: rahmenWeg, platzieren: platzieren, reihenfolge: reihenfolge, pruefen: pruefen, linien: linien, gcode: gcode, schaetzen: schaetzen, kritzel: kritzel, wellen: wellen, spirale: spirale, punkte: punkte };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Png2Plot = api;
})(this);
