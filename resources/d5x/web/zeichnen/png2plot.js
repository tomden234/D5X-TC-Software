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
    return finish(rohKontur, true, true).concat(finish(rohFluss, true, true), finish(rohRest, false, false));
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

  var api = { gcodeStifte: gcodeStifte, stiftHoehen: stiftHoehen, kreuzstich: kreuzstich, PEN_DOCK: PEN_DOCK, R_MAX: R_MAX, grau: grau, otsu: otsu, dunkel: dunkel, skelett: skelett, rand: rand, pixel_zu_linien: pixel_zu_linien,
    vereinfachen: vereinfachen, schraffur: schraffur, linienPlus: linienPlus, hoch: hoch, konturen: konturen, verbinden: verbinden, weich: weich, rahmenWeg: rahmenWeg, platzieren: platzieren, reihenfolge: reihenfolge, pruefen: pruefen, linien: linien, gcode: gcode, schaetzen: schaetzen, kritzel: kritzel, wellen: wellen, spirale: spirale, punkte: punkte };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Png2Plot = api;
})(this);
