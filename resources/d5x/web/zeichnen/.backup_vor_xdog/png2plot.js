// D5XSlicer (DTC) - tab "Zeichnen": picture -> pen lines in mm -> G-code for the pen tool T9. License: AGPL-3.0.
// Port of png2plot.py (numpy + Pillow) and of the G-code part of svg2gcode.py (stiftmodul, JETZT2).
// No DOM here: the page hands in a grey image (0 = black, 1 = white), so node can test it (tests/png2plot.test.js).
(function (root) {
  "use strict";

  var PEN_TOOL = 9;   // T0-T7 nozzles, T8 empty, T9 pen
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

  // wie linienPlus, rechnet aber mit `skal`-facher Aufloesung (glattere Linien) und gibt die Linien im Bildmass zurueck
  function linienPlus(img, o) {
    o = o || {};
    var f = o.skal > 1 ? o.skal : 1;
    if (f === 1) return linienPlus1(img, o);
    var up = hoch(img.g, img.w, img.h, f), o2 = {}, k;
    for (k in o) o2[k] = o[k];
    ["weich", "hweich", "abstand", "fleck", "minlen", "verbinden", "lokal_px"].forEach(function (n) { if (o2[n] != null) o2[n] = o2[n] * f; });
    o2.skal = 1;
    return linienPlus1(up, o2).map(function (l) { return l.map(function (p) { return [p[0] / f, p[1] / f]; }); });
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
    if (arten.indexOf("schraffur") >= 0) {
      var hg = weich(g, w, h, o.hweich == null ? 1 : o.hweich);
      roh = roh.concat(schraffur2(hg, w, h, o));
    }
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

  // G-code as svg2gcode.py writes it, for the pen tool T9 (macros of d5x_pen.cfg: D5X_PLOT_START fetches T9)
  function gcode(P, opt) {
    opt = opt || {};
    var v = opt.v || 60, vl = opt.v_leer || 150, name = String(opt.name || "plot").replace(/[\r\n;]/g, " ");
    var L = ["; DTC Plot '" + name + "' - Stift-Werkzeug T" + PEN_TOOL + ", erzeugt im Slicer-Tab Zeichnen", "; Linienzüge: " + P.length,
      "D5X_PLOT_START" + area(P), "G90", "M204 S1500"];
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

  var api = { PEN_TOOL: PEN_TOOL, R_MAX: R_MAX, grau: grau, otsu: otsu, dunkel: dunkel, skelett: skelett, rand: rand, pixel_zu_linien: pixel_zu_linien,
    vereinfachen: vereinfachen, schraffur: schraffur, linienPlus: linienPlus, hoch: hoch, konturen: konturen, verbinden: verbinden, weich: weich, rahmenWeg: rahmenWeg, platzieren: platzieren, reihenfolge: reihenfolge, pruefen: pruefen, linien: linien, gcode: gcode };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Png2Plot = api;
})(this);
