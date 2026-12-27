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
    if (l.length < 3) return l.slice();
    var a = l[0], b = l[l.length - 1], dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy), imax = 0, dmax = -1;
    for (var i = 1; i < l.length - 1; i++) {
      var d = len > 1e-12 ? Math.abs(dx * (a[1] - l[i][1]) - dy * (a[0] - l[i][0])) / len : Math.hypot(l[i][0] - a[0], l[i][1] - a[1]);
      if (d > dmax) { dmax = d; imax = i; }
    }
    if (dmax <= tol) return [a, b];
    var left = vereinfachen(l.slice(0, imax + 1), tol), right = vereinfachen(l.slice(imax), tol);
    return left.slice(0, -1).concat(right);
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
  // blur with radius r px (two box passes each way, close to a Gaussian)
  function weich(g, w, h, r) {
    var k = Math.round(r);
    if (!(k >= 1)) return g;
    var a = new Float32Array(g), b = new Float32Array(g.length);
    for (var p = 0; p < 2; p++) { box1(a, b, w, h, k, true); box1(b, a, w, h, k, false); }
    return a;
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

  // hatching by brightness: stufen levels between the darkness `hell` and `dunkel`; the darker the level, the denser the lines;
  // kreuz = every second level turned by 90 degrees; luecke = gaps of this many pixels do not interrupt a line
  function schraffur2(g, w, h, o) {
    var abstand = o.abstand || 3, winkel = o.winkel == null ? 45 : o.winkel, stufen = Math.max(1, o.stufen || 3), hell = o.hell == null ? 0.15 : o.hell,
        dunkel = o.dunkel == null ? 0.8 : o.dunkel, luecke = o.luecke == null ? 1 : o.luecke, out = [], cx = w / 2, cy = h / 2, R = Math.hypot(w, h) / 2 + 1;
    for (var k = 0; k < stufen; k++) {
      var grenze = stufen === 1 ? hell : hell + (dunkel - hell) * k / (stufen - 1);
      var a = (winkel + (o.kreuz ? (k % 2) * 90 : 0) + (o.kreuz ? 0 : k * (o.dreh == null ? 0 : o.dreh))) * Math.PI / 180;
      var dx = Math.cos(a), dy = Math.sin(a), nx = -dy, ny = dx, sp = abstand * (1 + 0.45 * (stufen - 1 - k));
      for (var t = -R; t <= R; t += sp) {
        var run = null, off = 0;
        for (var s = -R; s <= R + 1; s += 1) {
          var x = cx + nx * t + dx * s, y = cy + ny * t + dy * s, xi = Math.floor(x), yi = Math.floor(y);
          var on = xi >= 0 && yi >= 0 && xi < w && yi < h && 1 - g[yi * w + xi] > grenze;
          if (on) { if (!run) run = [[x, y], [x, y]]; else run[1] = [x, y]; off = 0; }
          else if (run && ++off > luecke) { if (Math.hypot(run[1][0] - run[0][0], run[1][1] - run[0][1]) >= Math.max(2, abstand * 0.8)) out.push(run); run = null; off = 0; }
        }
        if (run && Math.hypot(run[1][0] - run[0][0], run[1][1] - run[0][1]) >= Math.max(2, abstand * 0.8)) out.push(run);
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

  // "Meisterzeichnung" lives in meister.js (page: script tag, node: require)
  function meister(img, o) {
    var M = typeof module === "object" && module.exports ? require("./meister.js") : root.ZeichnenMeister;
    return M.zeichne(img, o);
  }

  // wie linienPlus, rechnet aber mit `skal`-facher Aufloesung (glattere Linien) und gibt die Linien im Bildmass zurueck
  function linienPlus(img, o) {
    o = o || {};
    if (o.arten && o.arten.indexOf("meister") >= 0) return meister(img, o);
    var f = o.skal > 1 ? o.skal : 1;
    if (f === 1) return linienPlus1(img, o);
    var up = hoch(img.g, img.w, img.h, f), o2 = {}, k;
    for (k in o) o2[k] = o[k];
    ["weich", "hweich", "abstand", "wabstand", "wperiode", "fleck", "minlen", "verbinden", "lokal_px", "zelle"].forEach(function (n) { if (o2[n] != null) o2[n] = o2[n] * f; });
    o2.skal = 1;
    return linienPlus1(up, o2).map(function (l) { return l.map(function (p) { return [p[0] / f, p[1] / f]; }); });
  }

  // XDoG edge mask (difference of two blurs, sharpened): dark = line. s = blur radius, eps = threshold
  function xdogMaske(g, w, h, s, eps) {
    var a = weich(g, w, h, s), b = weich(g, w, h, s * 1.6), m = new Uint8Array(w * h);
    for (var i = 0; i < m.length; i++) m[i] = 21 * a[i] - 20 * b[i] < eps ? 1 : 0;
    return { w: w, h: h, b: m };
  }

  // flow hatching ("Kupferstich"): evenly spaced lines along the forms, closer where darker, a second layer across in
  // the shadows. abstand = closest line spacing in px.
  function fluss(g, w, h, o) {
    var ab = Math.max(1.5, o.abstand || 3), F = richtungsfeld(g, w, h, Math.max(2, Math.round((o.fluss_r || 3) * Math.max(w, h) / 600)));
    var erste = stromlinien(g, w, h, F, { dmin: ab * 1.05, dmax: ab * 4.5, ab: 0.1, winkel: 45 });
    return erste.concat(stromlinien(g, w, h, F, { dmin: ab * 1.3, dmax: ab * 3.5, ab: 0.55, winkel: 45, dreh: 65 }));
  }

  // "Wellenlinien" (Tom 18.12., Frage 3 A) and "Spirale" (C5): the pen draws a sine wave along a row or along the
  // spiral. Light places stay almost straight, dark places get a wide and tight zigzag, so tone = ink length.
  // Where the paper is (almost) white the pen lifts. Few pen lifts.
  function welle(o) {
    var ab = Math.max(2, o.wabstand || 6), amp = (o.wamp == null ? 0.45 : o.wamp) * ab, per = Math.max(2, o.wperiode || ab),
        weiss = o.wweiss == null ? 0.06 : o.wweiss, ph = 0;
    return { ab: ab, leer: function (d) { return d < weiss; }, versatz: function (d, schritt) {
      var t = Math.pow(Math.max(0, (d - weiss) / (1 - weiss)), 1.35);
      ph += 2 * Math.PI * schritt / per * (0.35 + 1.7 * t);
      return Math.sin(ph) * amp * Math.pow(t, 0.75);
    } };
  }
  function wellen(g, w, h, o) {
    var W = welle(o), ab = W.ab, gl = weich(g, w, h, Math.max(1, Math.round(ab / 4))), out = [];
    for (var y0 = ab / 2 + (o.versatz || 0) * ab; y0 < h - 1; y0 += ab) {
      var cur = [], row = Math.min(h - 1, Math.round(y0)) * w;
      for (var x = 0; x <= w - 1; x += 0.5) {
        var d = Math.max(0, Math.min(1, 1 - gl[row + Math.round(x)])), a = W.versatz(d, 0.5);
        if (W.leer(d)) { if (cur.length > 1) out.push(cur); cur = []; continue; }
        cur.push([x, Math.max(0, Math.min(h - 1, y0 + a))]);
      }
      if (cur.length > 1) out.push(cur);
    }
    return out;
  }
  function spirale(g, w, h, o) {
    var W = welle(o), ab = W.ab, gl = weich(g, w, h, Math.max(1, Math.round(ab / 4))), out = [], cur = [],
        cx = w / 2, cy = h / 2, rmax = Math.hypot(w, h) / 2, t = 0;
    while (true) {
      var r = ab * t / (2 * Math.PI);
      if (r > rmax) break;
      var x = cx + r * Math.cos(t), y = cy + r * Math.sin(t), xi = Math.round(x), yi = Math.round(y);
      var inside = xi >= 0 && yi >= 0 && xi < w && yi < h, d = inside ? Math.max(0, Math.min(1, 1 - gl[yi * w + xi])) : 0;
      var a = W.versatz(d, 0.5);
      if (!inside || W.leer(d)) { if (cur.length > 1) out.push(cur); cur = []; }
      else cur.push([Math.max(0, Math.min(w - 1, x + a * Math.cos(t))), Math.max(0, Math.min(h - 1, y + a * Math.sin(t)))]);
      t += 0.5 / Math.max(r, ab);                          // about half a pixel along the curve
    }
    if (cur.length > 1) out.push(cur);
    return out;
  }

  // ---------- tone preparation for the tonal styles: levels, local contrast (CLAHE), a little sharpening ----------
  function toene(g, w, h, staerke) {
    var n = w * h, i, k = staerke == null ? 0.6 : staerke, s = Float32Array.from(g).sort();
    var lo = s[Math.floor(n * 0.01)], hi = s[Math.floor(n * 0.98)], d = hi - lo, a = new Float32Array(n);
    if (d < 0.05) { lo = 0; d = 1; }   // einfarbig (oder fast ganz weiss): Spreizen machte aus Weiss Schwarz
    for (i = 0; i < n; i++) a[i] = Math.max(0, Math.min(1, (g[i] - lo) / d));
    var T = 6, tw = w / T, th = h / T, maps = [];
    for (var ty = 0; ty < T; ty++) for (var tx = 0; tx < T; tx++) {
      var hist = new Float64Array(64), z = 0, x, y;
      for (y = Math.floor(ty * th); y < Math.floor((ty + 1) * th); y++) for (x = Math.floor(tx * tw); x < Math.floor((tx + 1) * tw); x++) { hist[Math.min(63, a[y * w + x] * 64 | 0)]++; z++; }
      var clip = 2.2 * z / 64, rest = 0; for (i = 0; i < 64; i++) if (hist[i] > clip) { rest += hist[i] - clip; hist[i] = clip; }
      var m = new Float32Array(64), acc = 0; for (i = 0; i < 64; i++) { acc += hist[i] + rest / 64; m[i] = acc / (z || 1); }
      maps.push(m);
    }
    var bl = weich(a, w, h, Math.max(2, Math.round(Math.max(w, h) / 160))), out = new Float32Array(n);
    for (var y2 = 0; y2 < h; y2++) {
      var fy = Math.max(0, Math.min(T - 1, y2 / th - 0.5)), y0 = fy | 0, y1 = Math.min(T - 1, y0 + 1), vy = fy - y0;
      for (var x2 = 0; x2 < w; x2++) {
        var fx = Math.max(0, Math.min(T - 1, x2 / tw - 0.5)), x0 = fx | 0, x1 = Math.min(T - 1, x0 + 1), vx = fx - x0, p = y2 * w + x2, b = Math.min(63, a[p] * 64 | 0);
        var e = (maps[y0 * T + x0][b] * (1 - vx) + maps[y0 * T + x1][b] * vx) * (1 - vy) + (maps[y1 * T + x0][b] * (1 - vx) + maps[y1 * T + x1][b] * vx) * vy;
        out[p] = Math.max(0, Math.min(1, (1 - k) * a[p] + k * e + 0.8 * (a[p] - bl[p])));
      }
    }
    return out;
  }

  // ---------- smooth direction field along the forms (structure tensor). coh = how clear the direction is (0..1) ----------
  function richtungsfeld(g, w, h, R) {
    var n = w * h, gs = weich(g, w, h, 1), jxx = new Float32Array(n), jyy = new Float32Array(n), jxy = new Float32Array(n), x, y, i;
    for (y = 1; y < h - 1; y++) for (x = 1; x < w - 1; x++) {
      var k = y * w + x,
          gx = (gs[k - w + 1] + 2 * gs[k + 1] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - 1] + gs[k + w - 1]),
          gy = (gs[k + w - 1] + 2 * gs[k + w] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - w] + gs[k - w + 1]);
      jxx[k] = gx * gx; jyy[k] = gy * gy; jxy[k] = gx * gy;
    }
    for (i = 0; i < 2; i++) { jxx = weich(jxx, w, h, R); jyy = weich(jyy, w, h, R); jxy = weich(jxy, w, h, R); }
    var c2 = new Float32Array(n), s2 = new Float32Array(n), coh = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var a = jxx[i] - jyy[i], b = 2 * jxy[i], l = Math.hypot(a, b), tr = jxx[i] + jyy[i];
      coh[i] = l / (tr + 1e-6) * Math.min(1, tr / 0.05);
      // direction of the edge (gradient turned by 90 degrees), as a doubled angle
      c2[i] = l > 1e-9 ? -a / l : 0; s2[i] = l > 1e-9 ? -b / l : 0;
    }
    return { c2: c2, s2: s2, coh: coh };
  }

  // ---------- evenly spaced streamlines (Jobard and Lefer), spacing follows the tone: engraving ----------
  // winkel: direction in flat areas (degrees), dreh: turns the whole field (cross layer), ab: only where darker than this
  function stromlinien(g, w, h, F, o) {
    var dmin = o.dmin, dmax = o.dmax, ab = o.ab, n = w * h, i, dreh = (o.dreh || 0) * Math.PI / 180, win = (o.winkel == null ? 45 : o.winkel) * Math.PI / 180;
    var gl = weich(g, w, h, 2), th = new Float32Array(n), sep = new Float32Array(n);
    var wc = Math.cos(2 * win), ws = Math.sin(2 * win);
    for (i = 0; i < n; i++) {
      var m = Math.max(0, Math.min(1, F.coh[i] * 1.6));
      th[i] = 0.5 * Math.atan2(F.s2[i] * m + ws * (1 - m), F.c2[i] * m + wc * (1 - m)) + dreh;
      var d = Math.max(0, Math.min(1, (1 - gl[i] - ab) / (1 - ab)));
      sep[i] = gl[i] > 1 - ab ? 0 : 1 / (1 / dmax + (1 / dmin - 1 / dmax) * d);   // line density grows with the darkness
    }
    var C = Math.max(2, dmax), cw = Math.ceil(w / C), ch = Math.ceil(h / C), grid = [];
    for (i = 0; i < cw * ch; i++) grid.push([]);
    function frei(x, y, r) {
      var cx = x / C | 0, cy = y / C | 0, r2 = r * r;
      for (var Y = Math.max(0, cy - 1); Y <= Math.min(ch - 1, cy + 1); Y++) for (var X = Math.max(0, cx - 1); X <= Math.min(cw - 1, cx + 1); X++) {
        var c = grid[Y * cw + X]; for (var j = 0; j < c.length; j += 2) { var dx = c[j] - x, dy = c[j + 1] - y; if (dx * dx + dy * dy < r2) return false; }
      }
      return true;
    }
    function merke(p) { grid[(p[1] / C | 0) * cw + (p[0] / C | 0)].push(p[0], p[1]); }
    function lauf(x, y, sign) {
      var pts = [], lx = 0, ly = 0, px = x, py = y, turn = 0, last = null;
      for (var s = 0; s < 400; s++) {
        var a = th[(py | 0) * w + (px | 0)], vx = Math.cos(a) * sign, vy = Math.sin(a) * sign;
        if (s && vx * lx + vy * ly < 0) { vx = -vx; vy = -vy; }
        if (s) { turn = turn * 0.85 + Math.acos(Math.max(-1, Math.min(1, vx * lx + vy * ly))); if (turn > 1.6) break; }
        lx = vx; ly = vy; px += vx; py += vy;
        if (px < 0 || py < 0 || px >= w - 1 || py >= h - 1) break;
        var sp = sep[(py | 0) * w + (px | 0)];
        if (!sp || !frei(px, py, sp * 0.7)) break;
        pts.push([px, py]);
      }
      return pts;
    }
    var out = [], queue = [], seed = 4711;
    function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
    var cand = []; for (var y = 1; y < h - 1; y += 2) for (var x = 1; x < w - 1; x += 2) { var k = y * w + x; if (sep[k]) cand.push([x, y, gl[k] + rnd() * 0.2]); }
    cand.sort(function (a, b) { return a[2] - b[2]; });
    function setze(x, y) {
      if (x < 0 || y < 0 || x >= w - 1 || y >= h - 1) return;
      var sp = sep[(y | 0) * w + (x | 0)];
      if (!sp || !frei(x, y, sp * 0.95)) return;
      var vor = lauf(x, y, 1), zur = lauf(x, y, -1), l = zur.reverse().concat([[x, y]], vor);
      if (l.length < (o.kurz || 5)) return;
      for (var i = 0; i < l.length; i++) merke(l[i]);
      out.push(l);
      for (var j = 3; j < l.length; j += 6) queue.push(j);
      for (j = 3; j < l.length; j += 6) queue[queue.length - 1 - ((j - 3) / 6 | 0)] = l[j];
    }
    var q = 0;
    for (var c = 0; c < cand.length; c++) {
      setze(cand[c][0], cand[c][1]);
      while (q < queue.length) {
        var p = queue[q++]; if (!p || p.length !== 2) continue;
        var a = th[(p[1] | 0) * w + (p[0] | 0)], s2 = sep[(p[1] | 0) * w + (p[0] | 0)];
        setze(p[0] - Math.sin(a) * s2, p[1] + Math.cos(a) * s2);
        setze(p[0] + Math.sin(a) * s2, p[1] - Math.cos(a) * s2);
      }
    }
    return out;
  }

  // ---------- coherent contour lines (flow-based difference of Gaussians, Kang et al.): clean outlines, little noise ----------
  function fdogMaske(g, w, h, F, s, tau, eps) {
    var n = w * h, D = new Float32Array(n), r = Math.ceil(s * 1.6 * 2), x, y, t, i;
    var k1 = [], k2 = [];
    for (t = -r; t <= r; t++) { k1.push(Math.exp(-t * t / (2 * s * s))); k2.push(Math.exp(-t * t / (2 * s * s * 2.56))); }
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) {
      var p = y * w + x, a = 0.5 * Math.atan2(F.s2[p], F.c2[p]), nx = -Math.sin(a), ny = Math.cos(a), s1 = 0, s2 = 0, z1 = 0, z2 = 0;
      for (t = -r; t <= r; t++) {
        var X = Math.max(0, Math.min(w - 1, Math.round(x + nx * t))), Y = Math.max(0, Math.min(h - 1, Math.round(y + ny * t))), v = g[Y * w + X];
        s1 += v * k1[t + r]; z1 += k1[t + r]; s2 += v * k2[t + r]; z2 += k2[t + r];
      }
      D[p] = s1 / z1 - tau * s2 / z2;
    }
    var m = new Uint8Array(n), L = Math.ceil(s * 4);
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) {
      var p0 = y * w + x, sum = D[p0], z = 1;
      for (var sg = -1; sg <= 1; sg += 2) {
        var px = x, py = y, lx = 0, ly = 0;
        for (i = 1; i <= L; i++) {
          var a0 = 0.5 * Math.atan2(F.s2[(py + 0.5 | 0) * w + (px + 0.5 | 0)], F.c2[(py + 0.5 | 0) * w + (px + 0.5 | 0)]), vx = Math.cos(a0) * sg, vy = Math.sin(a0) * sg;
          if (i > 1 && vx * lx + vy * ly < 0) { vx = -vx; vy = -vy; }
          lx = vx; ly = vy; px += vx; py += vy;
          if (px < 0 || py < 0 || px > w - 1 || py > h - 1) break;
          var wt = Math.exp(-i * i / (2 * s * s * 4)); sum += D[(py + 0.5 | 0) * w + (px + 0.5 | 0)] * wt; z += wt;
        }
      }
      m[p0] = sum / z < eps ? 1 : 0;
    }
    return { w: w, h: h, b: m };
  }

  // contour lines of a picture: FDoG mask, thinned, traced, smoothed, short bits dropped
  function umrisse(g, w, h, F, o) {
    var s = o.s || 1.2, tau = 0.98, gl = weich(g, w, h, 1);
    var roh = fdogMaske(gl, w, h, F, s, tau, o.eps == null ? -0.004 : o.eps), bx = Math.round((o.rand || 0) * w) + Math.ceil(5 * s) + 4, by = Math.round((o.rand || 0) * h) + Math.ceil(5 * s) + 4;
    for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) if (x < bx || x >= w - bx || y < by || y >= h - by) roh.b[y * w + x] = 0;
    var m = entflecken(roh, o.fleck == null ? 8 : o.fleck);
    var L = pixel_zu_linien(skelett(m)).map(function (l) { return glaetten(vereinfachen(l, 0.9), 2); });
    L = verbinden(L, 4);
    var minl = o.minlen == null ? Math.max(w, h) / 55 : o.minlen;
    return L.filter(function (l) { return l.length >= 2 && laenge(l) >= minl; });
  }

  // ---------- weighted Voronoi stippling (Secord): dots sit evenly and follow the tone exactly ----------
  function stipple(g, w, h, N, iter) {
    var n = w * h, dens = new Float32Array(n), cdf = new Float64Array(n), i, acc = 0, seed = 12345;
    function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
    for (i = 0; i < n; i++) { var d = 1 - g[i]; d = d < 0.07 ? 0 : Math.pow(d, 1.6); dens[i] = d; acc += d; cdf[i] = acc; }
    if (!acc) return [];
    N = Math.round(Math.min(N, acc));
    var P = new Float32Array(N * 2);
    for (i = 0; i < N; i++) {
      var r = (i + rnd()) / N * acc, a = 0, b = n - 1; while (a < b) { var mid = (a + b) >> 1; if (cdf[mid] < r) a = mid + 1; else b = mid; }
      P[2 * i] = a % w + rnd(); P[2 * i + 1] = (a / w | 0) + rnd();
    }
    var C = Math.max(3, Math.sqrt(n / N) * 1.5), cw = Math.ceil(w / C), ch = Math.ceil(h / C);
    for (var it = 0; it < iter; it++) {
      var head = new Int32Array(cw * ch).fill(-1), next = new Int32Array(N);
      for (i = 0; i < N; i++) { var c = Math.min(ch - 1, P[2 * i + 1] / C | 0) * cw + Math.min(cw - 1, P[2 * i] / C | 0); next[i] = head[c]; head[c] = i; }
      var sx = new Float64Array(N), sy = new Float64Array(N), sw = new Float64Array(N);
      for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
        var v = dens[y * w + x]; if (!v) continue;
        var cx = x / C | 0, cy = y / C | 0, best = -1, bd = 1e18;
        for (var ring = 1; ring <= 4 && best < 0; ring++)
          for (var Y = Math.max(0, cy - ring); Y <= Math.min(ch - 1, cy + ring); Y++) for (var X = Math.max(0, cx - ring); X <= Math.min(cw - 1, cx + ring); X++)
            for (var j = head[Y * cw + X]; j >= 0; j = next[j]) { var dx = P[2 * j] - x - 0.5, dy = P[2 * j + 1] - y - 0.5, q = dx * dx + dy * dy; if (q < bd) { bd = q; best = j; } }
        if (best >= 0) { sx[best] += v * (x + 0.5); sy[best] += v * (y + 0.5); sw[best] += v; }
      }
      for (i = 0; i < N; i++) if (sw[i]) { P[2 * i] = sx[i] / sw[i]; P[2 * i + 1] = sy[i] / sw[i]; }
    }
    var out = []; for (i = 0; i < N; i++) out.push([P[2 * i], P[2 * i + 1]]);
    return out;
  }

  // "Punkte": weighted Voronoi stippling. wabstand = closest spacing of the dots; the dot count follows the darkness.
  // Each dot is a tiny circle so the pen leaves a round point. Many pen lifts: the slowest style.
  function punkte(g, w, h, o) {
    var ab = Math.max(1.5, o.wabstand || 6), rr = Math.max(0.5, ab * (o.punktgroesse == null ? 0.12 : o.punktgroesse));
    var pts = stipple(weich(g, w, h, 1), w, h, w * h / (ab * ab * 0.55), 14);
    return pts.map(function (p) {
      var c = []; for (var k = 0; k <= 6; k++) c.push([p[0] + rr * Math.cos(k * Math.PI / 3), p[1] + rr * Math.sin(k * Math.PI / 3)]);
      return c;
    });
  }

  // "scribble": one wandering pen line; tone = line density. Each step the pen picks the best of a few random directions (near its heading or the
  // local edge direction) by how much ink is still missing there; every step uses up ink, so dark places get many passes and light places few.
  function kritzel(g, w, h, o) {
    if (w < 4 || h < 4) return [];   // kein Platz zum Wandern (sonst eine Million leere Schritte)
    var ink = o.ink || 0.06, gam = o.kgamma || 1.7, s0 = o.kmin || 1.2, s1 = o.kmax || 3, sp = (o.kspread || 50) * Math.PI / 180, thr = o.kthr || 0.22,
        stopMean = o.kstop || 0.03, maxpts = o.kmax_pts || 300000, n = w * h, i, x, y, seed = 987654321;
    function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
    if (o.kequal != null) {   // tone preparation: local contrast (unsharp), blend with histogram equalisation, stretch paper->white
      var bl = weich(g, w, h, Math.max(4, Math.round(Math.max(w, h) * 0.013))), am = o.kunsharp == null ? 0.9 : o.kunsharp, hist = new Float64Array(256), cdf = new Float64Array(256), g2 = new Float32Array(n);
      for (i = 0; i < n; i++) { g2[i] = Math.max(0, Math.min(1, g[i] + am * (g[i] - bl[i]))); hist[Math.min(255, Math.floor(g2[i] * 255.999))]++; }
      var acc = 0; for (i = 0; i < 256; i++) { acc += hist[i]; cdf[i] = acc / n; }
      var mm = o.kequal, srt = new Float32Array(n);
      for (i = 0; i < n; i++) srt[i] = (1 - mm) * g2[i] + mm * cdf[Math.min(255, Math.floor(g2[i] * 255.999))];
      var tmp = Float32Array.from(srt).sort(), lo = tmp[Math.floor(n * 0.01)], hi = tmp[Math.min(n - 1, Math.floor(n * (o.khi == null ? 0.97 : o.khi)))], dd = hi - lo;
      if (dd < 0.05) { lo = 0; dd = 1; }   // einfarbiges Bild: weisses Papier bleibt weiss
      g = new Float32Array(n); for (i = 0; i < n; i++) g[i] = Math.max(0, Math.min(1, (srt[i] - lo) / dd));
    }
    var gs = weich(g, w, h, 1), gx = new Float32Array(n), gy = new Float32Array(n), R = new Float32Array(n);
    for (i = 0; i < n; i++) R[i] = Math.pow(Math.max(0, Math.min(1, 1 - g[i])), gam);
    for (y = 1; y < h - 1; y++) for (x = 1; x < w - 1; x++) {
      var k = y * w + x;
      gx[k] = (gs[k - w + 1] + 2 * gs[k + 1] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - 1] + gs[k + w - 1]);
      gy[k] = (gs[k + w - 1] + 2 * gs[k + w] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - w] + gs[k - w + 1]);
    }
    if (o.kedge) {   // extra ink on edges so eyes, outlines and folds stay crisp
      var em = new Float32Array(n), mx = 1e-6;
      for (i = 0; i < n; i++) { em[i] = Math.sqrt(gx[i] * gx[i] + gy[i] * gy[i]); if (em[i] > mx) mx = em[i]; }
      for (i = 0; i < n; i++) R[i] = Math.min(1, R[i] + o.kedge * Math.min(1, em[i] / mx * 3));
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
        var a = (rnd() < (o.kflow == null ? 0.6 : 1 - o.kflow) ? base : th[(cy | 0) * w + (cx | 0)] + (rnd() < 0.5 ? 0 : Math.PI)) + (rnd() * 2 - 1) * spread, L = l0 + rnd() * (l1 - l0),
            nx = cx + Math.cos(a) * L, ny = cy + Math.sin(a) * L;
        if (nx < 1 || ny < 1 || nx >= w - 2 || ny >= h - 2) continue;
        var s = R[(ny | 0) * w + (nx | 0)] + rnd() * 0.08;
        if (mid && R[(((cy + ny) / 2) | 0) * w + (((cx + nx) / 2) | 0)] < thr * 0.9) continue;
        if (s > best) { best = s; bx = nx; by = ny; ba = a; }
      }
      return { s: best, x: bx, y: by, a: ba };
    }
    var pr = Math.max(1, Math.round(o.kpen || 1)), offs = [];
    for (var oy = -pr; oy <= pr; oy++) for (var ox = -pr; ox <= pr; ox++) { var dd2 = ox * ox + oy * oy; if (dd2 <= pr * pr + 0.5) offs.push([ox, oy, 1 - dd2 / ((pr + 1) * (pr + 1)) * 0.6]); }
    function tinte(x0, y0, x1, y1) {   // the pen has a width of kpen px: every pass uses up ink in a disc around the line
      var len = Math.hypot(x1 - x0, y1 - y0), st = Math.max(1, Math.ceil(len / Math.max(1, pr * 0.8)));
      for (var t = 1; t <= st; t++) {
        var ix = Math.round(x0 + (x1 - x0) * t / st), iy = Math.round(y0 + (y1 - y0) * t / st);
        for (var q = 0; q < offs.length; q++) {
          var X = ix + offs[q][0], Y = iy + offs[q][1];
          if (X < 0 || Y < 0 || X >= w || Y >= h) continue;
          var kk = Y * w + X; R[kk] = Math.max(0, R[kk] - ink * offs[q][2]);
        }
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

  // stretch the tones so that paper = white and the darkest 1 % = black (washed-out engravings)
  function kontrastAuto(g) {
    var s = Float32Array.from(g).sort(), lo = s[Math.floor(s.length * 0.01)], hi = s[Math.floor(s.length * 0.85)], d = hi - lo;
    if (d < 0.05) return;   // einfarbig (oder fast ganz weiss): Spreizen machte aus Weiss Schwarz
    for (var i = 0; i < g.length; i++) g[i] = Math.max(0, Math.min(1, (g[i] - lo) / d));
  }

  // contrast slider of step 2 (-50..50): stretch around mid grey after the automatic contrast
  function tonKontrast(g, k) {
    var c = Math.pow(2, k / 30);
    for (var i = 0; i < g.length; i++) g[i] = Math.max(0, Math.min(1, 0.5 + (g[i] - 0.5) * c));
  }

  // "Kreuzstich" (Tom 22.12.): square cells; the darker a cell the more stitches: "/", then "X", then X plus "+".
  // o.zelle = cell size in px, o.kstufen = number of levels (1..4), o.versatz = grid offset (colour layers)
  function kreuzstich(g, w, h, o) {
    var c = Math.max(3, o.zelle || 7), stufen = Math.max(1, Math.min(4, o.kstufen || 3)), weiss = o.wweiss == null ? 0.12 : Math.max(0.05, o.wweiss),
        gl = weich(g, w, h, Math.max(1, Math.round(c / 2))), out = [], v = ((o.versatz || 0) % 1) * c;
    var zeile = 0, fehler = [], naechste = [];
    for (var y0 = -v; y0 < h - 1; y0 += c, zeile++) {
      var zellen = [], spalte = 0;
      fehler = naechste; naechste = [];
      for (var x0 = -v; x0 < w - 1; x0 += c, spalte++) {
        var mx = Math.min(w - 1, Math.max(0, Math.round(x0 + c / 2))), my = Math.min(h - 1, Math.max(0, Math.round(y0 + c / 2)));
        var d = Math.max(0, Math.min(1, 1 - gl[my * w + mx]));
        if (d < weiss) continue;
        // the level is rounded and the rest is passed on to the neighbours (Floyd-Steinberg): soft tones
        var soll = d * stufen + (fehler[spalte] || 0), s = Math.max(0, Math.min(stufen, Math.round(soll))), rest = soll - s;
        fehler[spalte + 1] = (fehler[spalte + 1] || 0) + rest * 7 / 16;
        naechste[spalte - 1] = (naechste[spalte - 1] || 0) + rest * 3 / 16;
        naechste[spalte] = (naechste[spalte] || 0) + rest * 5 / 16;
        naechste[spalte + 1] = (naechste[spalte + 1] || 0) + rest / 16;
        if (s) zellen.push({ x: x0 + c * 0.1, y: y0 + c * 0.1, l: c * 0.8, s: s });
      }
      if (zeile % 2) zellen.reverse();                         // serpentine: short travel
      zellen.forEach(function (z) {
        var x = z.x, y = z.y, l = z.l;
        if (x < 0 || y < 0 || x + l > w - 1 || y + l > h - 1) return;
        out.push([[x, y + l], [x + l, y]]);                                  // "/"
        if (z.s >= 2) out.push([[x, y], [x + l, y + l]]);                    // "\"
        if (z.s >= 3) out.push([[x + l / 2, y], [x + l / 2, y + l]]);        // "|"
        if (z.s >= 4) out.push([[x, y + l / 2], [x + l, y + l / 2]]);        // "-"
      });
    }
    return out;
  }

  function linienPlus1(img, o) {
    o = o || {};
    var w = img.w, h = img.h, g = new Float32Array(img.g), i, arten = o.arten && o.arten.length ? o.arten : ["kontur"];
    if (o.invert) for (i = 0; i < g.length; i++) g[i] = 1 - g[i];
    var rr = Math.max(0, Math.min(0.4, o.rand || 0));
    if (rr > 0) {
      var bx = Math.round(rr * w), by = Math.round(rr * h);
      for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) if (x < bx || x >= w - bx || y < by || y >= h - by) g[y * w + x] = 1;
    }
    if (o.lokal) {
      var bg = weich(g, w, h, Math.max(2, Math.round(o.lokal * Math.max(w, h))));
      for (i = 0; i < g.length; i++) g[i] = Math.max(0, Math.min(1, 1 - Math.max(0, bg[i] - g[i]) * (o.kontrast || 2.2)));
    }
    if (o.auto) kontrastAuto(g);
    if (o.ton != null) g = toene(g, w, h, o.ton);
    if (o.tonk) tonKontrast(g, o.tonk);
    if (o.rahmen) g = rahmenWeg(g, w, h, o.rahmen, 0.5);
    var wl = weich(g, w, h, o.weich == null ? 1 : o.weich), s = o.schwelle == null ? otsu(wl) : o.schwelle, roh = [];
    if (arten.indexOf("mittellinie") >= 0) {
      var m = entflecken(dunkel({ w: w, h: h, g: wl }, s), o.fleck == null ? 0 : o.fleck);
      roh = roh.concat(pixel_zu_linien(skelett(m)).map(function (l) { return glaetten(l, o.rund == null ? 0 : o.rund); }));
    }
    if (arten.indexOf("kontur") >= 0) {
      var kk = konturen(wl, w, h, s), fl = o.fleck || 0;
      roh = roh.concat(kk.filter(function (l) { return l.length >= 4 && laenge(l) >= Math.max(3, fl / 2); }));
    }
    if (arten.indexOf("xdog") >= 0) {
      (o.xmulti ? [1, 2, 3] : [o.xsig == null ? 1 : o.xsig]).forEach(function (sg, ix) {
        var xm = entflecken(xdogMaske(g, w, h, sg, ix === 0 ? (o.xeps == null ? 0 : o.xeps) : (o.xeps == null ? 0 : o.xeps) * 0.6), o.fleck == null ? 0 : o.fleck);
        roh = roh.concat(pixel_zu_linien(skelett(xm)).map(function (l) { return glaetten(l, o.rund == null ? 0 : o.rund); }));
      });
    }
    if (arten.indexOf("kritzel") >= 0) roh = roh.concat(kritzel(g, w, h, o));
    if (arten.indexOf("wellen") >= 0) roh = roh.concat(wellen(g, w, h, o));
    if (arten.indexOf("spirale") >= 0) roh = roh.concat(spirale(g, w, h, o));
    if (arten.indexOf("punkte") >= 0) roh = roh.concat(punkte(g, w, h, o));
    if (arten.indexOf("kreuzstich") >= 0) roh = roh.concat(kreuzstich(g, w, h, o));
    if (arten.indexOf("fluss") >= 0) roh = roh.concat(fluss(g, w, h, o));
    if (arten.indexOf("schraffur") >= 0) {
      var hg = weich(g, w, h, o.hweich == null ? 1 : o.hweich);
      roh = roh.concat(schraffur2(hg, w, h, o));
    }
    if (arten.indexOf("umriss") >= 0) roh = roh.concat(umrisse(g, w, h, richtungsfeld(g, w, h, 3), { s: o.usig, fleck: o.fleck, rand: o.rand,
      eps: o.uk ? -o.uk * Math.max(0.005, o.xeps) : o.ueps,      // "Strich": Schwellen- und Dichteregler wirken auf die Konturen
      minlen: o.uk ? Math.max(w, h) / 55 * Math.sqrt((o.minlen || 0) / 2.6) : o.umin }));
    var tol = o.tol == null ? 0.8 : o.tol;
    var L = roh.map(function (l) { return vereinfachen(l, tol); });
    L = verbinden(L, o.verbinden || 0);
    var minl = o.minlen || 0;
    return L.filter(function (l) { return l.length >= 2 && laenge(l) >= minl; }).map(function (l) { return o.rund2 ? glaetten(l, o.rund2) : l; });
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
    vereinfachen: vereinfachen, schraffur: schraffur, linienPlus: linienPlus, hoch: hoch, konturen: konturen, verbinden: verbinden, weich: weich, rahmenWeg: rahmenWeg, platzieren: platzieren, reihenfolge: reihenfolge, pruefen: pruefen, linien: linien, gcode: gcode, schaetzen: schaetzen, kritzel: kritzel, wellen: wellen, spirale: spirale, punkte: punkte, toene: toene, richtungsfeld: richtungsfeld, stromlinien: stromlinien, umrisse: umrisse, stipple: stipple };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Png2Plot = api;
})(this);
