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
    if (l.length < 3 || tol < 0) return l.slice();
    var tol2 = tol * tol, behalten = new Uint8Array(l.length), offen = [0, l.length - 1];
    behalten[0] = behalten[l.length - 1] = 1;
    while (offen.length) {
      var ende = offen.pop(), start = offen.pop(), a = l[start], b = l[ende];
      var dx = b[0] - a[0], dy = b[1] - a[1], len2 = dx * dx + dy * dy, max = tol2, ix = start;
      for (var i = start + 1; i < ende; i++) {
        var x = l[i][0] - a[0], y = l[i][1] - a[1];
        var t = len2 > 0 ? Math.max(0, Math.min(1, (x * dx + y * dy) / len2)) : 0;
        var ex = x - t * dx, ey = y - t * dy, d2 = ex * ex + ey * ey;
        if (d2 > max) { max = d2; ix = i; }
      }
      if (ix !== start) {
        behalten[ix] = 1;
        offen.push(start, ix, ix, ende);
      }
    }
    return l.filter(function (_, i) { return behalten[i]; });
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
    var step = hor ? 1 : w;
    // All parallel scan lines use the same clamped window offsets.
    var enter = new Int32Array(n), leave = new Int32Array(n);
    for (i = 0; i < n; i++) {
      enter[i] = Math.min(n - 1, i + k + 1) * step;
      leave[i] = Math.max(0, i - k) * step;
    }
    for (j = 0; j < m; j++) {
      var base = hor ? j * w : j, sum = 0;
      for (i = -k; i <= k; i++) sum += src[base + Math.min(n - 1, Math.max(0, i)) * step];
      for (i = 0; i < n; i++) {
        dst[base + i * step] = sum / d;
        sum += src[base + enter[i]] - src[base + leave[i]];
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

  // Join close line ends, shortest first. A predicate may supply a waypoint.
  function verbinden(L, gap, darf) {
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
          if (d > gap) continue;
          var bruecke = darf ? darf(q, o[2], d) : true;
          if (!bruecke) continue;
          var weg = bruecke === true ? d : dist(q, bruecke) + dist(bruecke, o[2]);
          cand.push([weg, i, e, o[0], o[1], bruecke]);
        }
      }
    }
    cand.sort(function (a, b) { return a[0] - b[0]; });
    cand.forEach(function (c) {
      if (!link[c[1]][c[2]] && !link[c[3]][c[4]]) {
        var ueber = c[5] === true ? null : c[5];
        link[c[1]][c[2]] = [c[3], c[4], ueber];
        link[c[3]][c[4]] = [c[1], c[2], ueber];
      }
    });
    var seen = new Uint8Array(L.length), out = [];
    function lauf(i0, entry) {
      var pts = [], cur = i0, en = entry;
      while (cur !== undefined && !seen[cur]) {
        seen[cur] = 1;
        var l = en === 0 ? L[cur] : L[cur].slice().reverse();
        for (var p of l) pts.push(p);
        var nx = link[cur][1 - en];
        if (!nx || seen[nx[0]]) break;
        if (nx[2]) pts.push(nx[2]);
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

  // Optional fields have the same size and 0..1 range as the source grey image.
  function graufeld(karte, w, h) {
    if (!karte) return null;
    if (karte.g) {
      if (karte.w !== w || karte.h !== h) return null;
      karte = karte.g;
    }
    return karte.length === w * h ? karte : null;
  }

  // wie linienPlus, rechnet aber mit `skal`-facher Aufloesung (glattere Linien) und gibt die Linien im Bildmass zurueck
  function linienPlus(img, o) {
    o = o || {};
    var f = o.skal > 1 ? o.skal : 1;
    if (f === 1) return linienPlus1(img, o);
    var up = hoch(img.g, img.w, img.h, f), o2 = {}, k;
    for (k in o) o2[k] = o[k];
    ["weich", "hweich", "abstand", "wabstand", "wperiode", "fleck", "minlen", "verbinden", "lokal_px", "zelle"].forEach(function (n) { if (o2[n] != null) o2[n] = o2[n] * f; });
    if (o.arten && o.arten.indexOf("meister") >= 0) {
      ["linienkarte", "maske"].forEach(function (name) {
        var feld = graufeld(o[name], img.w, img.h);
        o2[name] = feld ? hoch(feld, img.w, img.h, f).g : null;
      });
      if (o.detail) o2.detail = o.detail * f;
    }
    o2.skal = 1;
    return linienPlus1(up, o2).map(function (l) { return l.map(function (p) { return [p[0] / f, p[1] / f]; }); });
  }

  // XDoG edge mask (difference of two blurs, sharpened): dark = line. s = blur radius, eps = threshold
  function xdogMaske(g, w, h, s, eps) {
    var a = weich(g, w, h, s), b = weich(g, w, h, s * 1.6), m = new Uint8Array(w * h);
    for (var i = 0; i < m.length; i++) m[i] = 21 * a[i] - 20 * b[i] < eps ? 1 : 0;
    return { w: w, h: h, b: m };
  }

  // flow-field hatching: strokes follow the edge direction (structure tensor), denser where darker
  function fluss(g, w, h, o) {
    var abstand = o.abstand || 3, schritt = 1.2, maxl = Math.round((o.fmax || 30) / schritt), n = w * h, i, x, y;
    var gs = weich(g, w, h, 1), gx = new Float32Array(n), gy = new Float32Array(n);
    for (y = 1; y < h - 1; y++) for (x = 1; x < w - 1; x++) {
      var k = y * w + x;
      gx[k] = (gs[k - w + 1] + 2 * gs[k + 1] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - 1] + gs[k + w - 1]);
      gy[k] = (gs[k + w - 1] + 2 * gs[k + w] + gs[k + w + 1]) - (gs[k - w - 1] + 2 * gs[k - w] + gs[k - w + 1]);
    }
    var jxx = new Float32Array(n), jyy = new Float32Array(n), jxy = new Float32Array(n);
    for (i = 0; i < n; i++) { jxx[i] = gx[i] * gx[i]; jyy[i] = gy[i] * gy[i]; jxy[i] = gx[i] * gy[i]; }
    var R = Math.max(2, Math.round(o.fluss_r || 3));
    jxx = weich(jxx, w, h, R); jyy = weich(jyy, w, h, R); jxy = weich(jxy, w, h, R);
    var th = new Float32Array(n);
    for (i = 0; i < n; i++) th[i] = 0.5 * Math.atan2(2 * jxy[i], jxx[i] - jyy[i]) + Math.PI / 2;
    var dark = weich(g, w, h, 2); for (i = 0; i < n; i++) dark[i] = 1 - dark[i];
    var occ = new Uint8Array(n), out = [], seed = 12345;
    function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
    var cand = []; for (y = 0; y < h; y += 2) for (x = 0; x < w; x += 2) cand.push(y * w + x);
    for (i = cand.length - 1; i > 0; i--) { var j = Math.floor(rnd() * (i + 1)), t = cand[i]; cand[i] = cand[j]; cand[j] = t; }
    function stamp(px, py, r) {
      var ix = Math.round(px), iy = Math.round(py);
      for (var yy = -r; yy <= r; yy++) for (var xx = -r; xx <= r; xx++) {
        var X = ix + xx, Y = iy + yy; if (X >= 0 && Y >= 0 && X < w && Y < h && xx * xx + yy * yy <= r * r) occ[Y * w + X] = 1;
      }
    }
    for (var c = 0; c < cand.length; c++) {
      var k0 = cand[c], dk = dark[k0];
      if (dk < 0.2 || rnd() > dk * 2.2 || occ[k0]) continue;
      var sx = k0 % w, sy = (k0 - sx) / w, d = abstand * (1.9 - 1.2 * dk), pts = [[sx, sy]];
      for (var sg = 1; sg >= -1; sg -= 2) {
        var px = sx, py = sy, lx = 0, ly = 0, side = [];
        for (var st = 0; st < maxl; st++) {
          var ix = Math.floor(px), iy = Math.floor(py);
          if (ix < 0 || iy < 0 || ix >= w || iy >= h || dark[iy * w + ix] < 0.15) break;
          var a = th[iy * w + ix], vx = Math.cos(a) * sg, vy = Math.sin(a) * sg;
          if ((lx || ly) && vx * lx + vy * ly < 0) { vx = -vx; vy = -vy; }
          lx = vx; ly = vy; px += vx * schritt; py += vy * schritt;
          var jx = Math.floor(px), jy = Math.floor(py);
          if (jx < 0 || jy < 0 || jx >= w || jy >= h || (st > 2 && occ[jy * w + jx])) break;
          side.push([px, py]);
        }
        if (sg === 1) pts = pts.concat(side); else pts = side.reverse().concat(pts);
      }
      if (pts.length > 5) { out.push(pts); var r = Math.max(1, Math.round(d / 2)); pts.forEach(function (p) { stamp(p[0], p[1], r); }); }
    }
    return out;
  }
  // "Wellenlinien" (Tom 18.12., Frage 3 A): rows every wabstand px; along each row the pen draws a sine wave whose
  // amplitude and frequency grow with the darkness, so dark places look dense and light places nearly straight. Where
  // the paper is (almost) white the pen lifts, so the background stays empty. Few pen lifts, easy to plan.
  function wellen(g, w, h, o) {
    var ab = Math.max(2, o.wabstand || 6), amp = (o.wamp == null ? 0.45 : o.wamp) * ab, per = Math.max(2, o.wperiode || ab),
        weiss = o.wweiss == null ? 0.06 : o.wweiss, gl = weich(g, w, h, Math.max(1, Math.round(ab / 3))), out = [];
    for (var y0 = ab / 2 + (o.versatz || 0) * ab; y0 < h - 1; y0 += ab) {
      var cur = [], ph = 0, row = Math.min(h - 1, Math.round(y0)) * w;
      for (var x = 0; x < w; x++) {
        var d = Math.max(0, Math.min(1, 1 - gl[row + x]));
        ph += 2 * Math.PI / per * (0.5 + d);
        if (d < weiss) { if (cur.length > 1) out.push(cur); cur = []; continue; }
        cur.push([x, y0 + Math.sin(ph) * amp * d]);
      }
      if (cur.length > 1) out.push(cur);
    }
    return out;
  }

  // "Spirale" (C5, Tom 22.12.): one Archimedean spiral from the middle outwards, turns wabstand px apart; like the
  // waves it wiggles stronger and denser where the picture is dark and lifts on white paper. Very few pen lifts.
  function spirale(g, w, h, o) {
    var ab = Math.max(2, o.wabstand || 6), amp = (o.wamp == null ? 0.45 : o.wamp) * ab, per = Math.max(2, o.wperiode || ab),
        weiss = o.wweiss == null ? 0.06 : o.wweiss, gl = weich(g, w, h, Math.max(1, Math.round(ab / 3))), out = [], cur = [],
        cx = w / 2, cy = h / 2, rmax = Math.hypot(w, h) / 2, t = 0, ph = 0;
    while (true) {
      var r = ab * t / (2 * Math.PI);
      if (r > rmax) break;
      var x = cx + r * Math.cos(t), y = cy + r * Math.sin(t), xi = Math.round(x), yi = Math.round(y);
      var inside = xi >= 0 && yi >= 0 && xi < w && yi < h, d = inside ? Math.max(0, Math.min(1, 1 - gl[yi * w + xi])) : 0;
      ph += 2 * Math.PI / per * (0.5 + d);
      if (!inside || d < weiss) { if (cur.length > 1) out.push(cur); cur = []; }
      else { var a = Math.sin(ph) * amp * d; cur.push([x + a * Math.cos(t), y + a * Math.sin(t)]); }
      t += 1 / Math.max(r, ab);                           // about one pixel along the curve
    }
    if (cur.length > 1) out.push(cur);
    return out;
  }

  // "Punkte" (C5): stippling. A grid wabstand px wide with a little jitter; each cell gets a dot with a chance of its
  // darkness (gamma 1.5), drawn as a small circle so the pen leaves a round dot. Many pen lifts: the slowest style.
  function punkte(g, w, h, o) {
    var ab = Math.max(2, o.wabstand || 6), weiss = o.wweiss == null ? 0.06 : o.wweiss, gl = weich(g, w, h, Math.max(1, Math.round(ab / 3))),
        out = [], seed = 12345 + (o.seed || 0), rr = Math.max(0.6, ab * (o.punktgroesse == null ? 0.12 : o.punktgroesse));
    function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
    for (var y0 = ab / 2; y0 < h; y0 += ab * 0.5) {
      for (var x0 = ab / 2 + ((Math.round(y0 / (ab * 0.5)) % 2) * ab * 0.25); x0 < w; x0 += ab * 0.5) {
        var x = x0 + (rnd() - 0.5) * ab * 0.4, y = y0 + (rnd() - 0.5) * ab * 0.4, xi = Math.round(x), yi = Math.round(y);
        if (xi < 0 || yi < 0 || xi >= w || yi >= h) continue;
        var d = Math.max(0, Math.min(1, 1 - gl[yi * w + xi]));
        if (d < weiss || rnd() > Math.pow(d, 1.5)) continue;
        var c = [];
        for (var k = 0; k <= 6; k++) c.push([x + rr * Math.cos(k * Math.PI / 3), y + rr * Math.sin(k * Math.PI / 3)]);
        out.push(c);
      }
    }
    return out;
  }

  // "scribble": one wandering pen line; tone = line density. Each step the pen picks the best of a few random directions (near its heading or the
  // local edge direction) by how much ink is still missing there; every step uses up ink, so dark places get many passes and light places few.
  function kritzel(g, w, h, o) {
    var ink = o.ink || 0.06, gam = o.kgamma || 1.7, s0 = o.kmin || 1.2, s1 = o.kmax || 3, sp = (o.kspread || 50) * Math.PI / 180, thr = o.kthr || 0.22,
        stopMean = o.kstop || 0.03, maxpts = o.kmax_pts || 300000, n = w * h, i, x, y, seed = 987654321;
    function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
    if (o.kequal != null) {   // tone preparation: local contrast (unsharp), blend with histogram equalisation, stretch paper->white
      var bl = weich(g, w, h, Math.max(4, Math.round(Math.max(w, h) * 0.013))), am = o.kunsharp == null ? 0.9 : o.kunsharp, hist = new Float64Array(256), cdf = new Float64Array(256), g2 = new Float32Array(n);
      for (i = 0; i < n; i++) { g2[i] = Math.max(0, Math.min(1, g[i] + am * (g[i] - bl[i]))); hist[Math.min(255, Math.floor(g2[i] * 255.999))]++; }
      var acc = 0; for (i = 0; i < 256; i++) { acc += hist[i]; cdf[i] = acc / n; }
      var mm = o.kequal, srt = new Float32Array(n);
      for (i = 0; i < n; i++) srt[i] = (1 - mm) * g2[i] + mm * cdf[Math.min(255, Math.floor(g2[i] * 255.999))];
      var tmp = Float32Array.from(srt).sort(), lo = tmp[Math.floor(n * 0.01)], hi = tmp[Math.min(n - 1, Math.floor(n * (o.khi == null ? 0.97 : o.khi)))], dd = Math.max(0.05, hi - lo);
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
    var s = Float32Array.from(g).sort(), lo = s[Math.floor(s.length * 0.01)], hi = s[Math.floor(s.length * 0.85)], d = Math.max(0.05, hi - lo);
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
    var zeile = 0;
    for (var y0 = -v; y0 < h - 1; y0 += c, zeile++) {
      var zellen = [];
      for (var x0 = -v; x0 < w - 1; x0 += c) {
        var mx = Math.min(w - 1, Math.max(0, Math.round(x0 + c / 2))), my = Math.min(h - 1, Math.max(0, Math.round(y0 + c / 2)));
        var d = Math.max(0, Math.min(1, 1 - gl[my * w + mx]));
        if (d < weiss) continue;
        var s = Math.min(stufen, 1 + Math.floor((d - weiss) / (1 - weiss) * stufen));
        zellen.push({ x: x0 + c * 0.1, y: y0 + c * 0.1, l: c * 0.8, s: s });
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

  function einheit(v) { return Math.max(0, Math.min(1, v)); }

  // Adjust the middle tones without laying ink into areas of pure white paper.
  function fotoKontrast(g, k) {
    var c = Math.pow(2, k / 30);
    for (var i = 0; i < g.length; i++) {
      g[i] = g[i] < 0.5 ? 0.5 * Math.pow(2 * g[i], c) : 1 - 0.5 * Math.pow(2 - 2 * g[i], c);
    }
  }

  function probe(g, w, h, x, y) {
    x = Math.max(0, Math.min(w - 1, x)); y = Math.max(0, Math.min(h - 1, y));
    var ix = Math.floor(x), iy = Math.floor(y), i = iy * w + ix;
    var dx = ix + 1 < w ? 1 : 0, dy = iy + 1 < h ? w : 0;
    var a = g[i] + (g[i + dx] - g[i]) * (x - ix);
    var b = g[i + dy] + (g[i + dy + dx] - g[i + dy]) * (x - ix);
    return a + (b - a) * (y - iy);
  }

  function zufall(seed) {
    return function () {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      return seed / 4294967296;
    };
  }

  // Keep the large light/shadow shapes. Two bands of local contrast recover small features
  // without turning every darker-than-neighbour pixel into a black line.
  function fotoTon(g, w, h, o) {
    if (!o.auto) return new Float32Array(g);
    var hist = new Uint32Array(256), n = g.length, i, sum = 0, lo = 0, hi = 255;
    var istKritzel = o.arten && o.arten.indexOf("kritzel") >= 0;
    var weiss = istKritzel && o.khi != null ? o.khi : 0.992;
    for (i = 0; i < n; i++) hist[Math.round(einheit(g[i]) * 255)]++;
    while (lo < 255 && sum + hist[lo] < n * 0.02) sum += hist[lo++];
    sum = 0;
    while (hi > lo && sum + hist[hi] < n * (1 - weiss)) sum += hist[hi--];
    var mitte = 0, bisMitte = 0;
    while (mitte < 255 && bisMitte + hist[mitte] < n / 2) bisMitte += hist[mitte++];
    var span = Math.max(0.52, (hi - lo) / 255), schwarz = (hi + lo) / 510 - span / 2;
    var median = einheit((mitte / 255 - schwarz) / span);
    // Lift detail in low-key photographs before increasing the ink contrast.
    var belichtung = Math.max(0.46, Math.min(1.34, median * 1.45 / Math.max(0.02, 1 - median)));
    var spreizung = einheit((hi - lo) / 105);
    var ausgleich = istKritzel ? einheit(o.kequal || 0) : 0, verteilung = new Float32Array(256);
    if (ausgleich) {
      sum = 0;
      for (i = 0; i < 256; i++) {
        verteilung[i] = (sum + hist[i] / 2) / n;
        sum += hist[i];
      }
    }
    var fein = weich(g, w, h, o.weich == null ? 1 : o.weich);
    var mittel = o.lokal ? weich(g, w, h, Math.max(2, Math.max(w, h) * 0.009)) : fein;
    var grob = o.lokal ? weich(g, w, h, Math.max(4, Math.max(w, h) * o.lokal)) : fein;
    var ton = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var v = einheit((fein[i] - schwarz) / span);
      v /= v + (1 - v) * belichtung;
      var kontrast = 0.95 * (fein[i] - mittel[i]) + 0.84 * (mittel[i] - grob[i]);
      v = einheit(spreizung * v + (1 - spreizung) * fein[i] + kontrast);
      if (ausgleich) v += ausgleich * (verteilung[Math.round(einheit(fein[i]) * 255)] - v);
      // An S-curve keeps shadows distinct and puts clean paper back into the lights.
      v += 0.95 * v * (1 - v) * (2 * v - 1);
      ton[i] = einheit(Math.max((fein[i] - 0.975) / 0.025, v));
    }
    return ton;
  }

  // Skeletonise thin ink marks on white paper. Filled silhouettes still need
  // their outlines, and thinning their wide interiors is unnecessarily costly.
  function linienvorlage(g, w, h) {
    var hell = 0, mittel = 0, dunkel = 0, kern = 0;
    var r = Math.max(3, Math.round(Math.max(w, h) * 0.009));
    for (var i = 0; i < g.length; i += 5) {
      if (g[i] >= 0.93) hell++;
      else if (g[i] > 0.22) mittel++;
      else {
        dunkel++;
        var x = i % w, y = Math.floor(i / w);
        if (x >= r && y >= r && x < w - r && y < h - r &&
            g[i - r] < 0.22 && g[i + r] < 0.22 && g[i - r * w] < 0.22 && g[i + r * w] < 0.22) kern++;
      }
    }
    var n = Math.ceil(g.length / 5);
    return hell > n * 0.69 && mittel < n * 0.13 && kern <= dunkel * 0.33;
  }

  // Principal gradient direction and its coherence, in doubled-angle form.
  function richtungsfeld(g, w, h, sigma, radius, gradienten) {
    var n = g.length, radiusKlein = Math.floor(sigma), anteil = sigma - radiusKlein;
    var gl = weich(g, w, h, radiusKlein);
    if (anteil) {
      var gl2 = weich(g, w, h, radiusKlein + 1);
      gl = Float32Array.from(gl, function (v, i) { return v + anteil * (gl2[i] - v); });
    }
    var gx = gradienten ? new Float32Array(n) : null, gy = gradienten ? new Float32Array(n) : null;
    var xx = new Float32Array(n), yy = new Float32Array(n), xy = new Float32Array(n);
    for (var y = 1; y < h - 1; y++) for (var x = 1; x < w - 1; x++) {
      var i = y * w + x;
      var dx = (gl[i + 1] - gl[i - 1]) / 2, dy = (gl[i + w] - gl[i - w]) / 2;
      if (gradienten) { gx[i] = dx; gy[i] = dy; }
      xx[i] = dx * dx; yy[i] = dy * dy; xy[i] = dx * dy;
    }
    return { gx: gx, gy: gy, xx: weich(xx, w, h, radius), yy: weich(yy, w, h, radius), xy: weich(xy, w, h, radius) };
  }

  // Thin, coherent edges with hysteresis. The coarse gradient discounts cloth grain,
  // and a weak edge only survives if it leads into a strong one.
  function fotoKanten(g, w, h, o, akzent, kurz, motiv) {
    var v = richtungsfeld(g, w, h, Math.max(1, o.xsig || 1), 2, true), n = g.length;
    var gl = weich(g, w, h, Math.max(2, (o.xsig || 1) * 2));
    var m = new Float32Array(n), maske = new Uint8Array(n), stark = [];
    var schwelle = Math.max(0.012, 0.012 + (o.xeps == null ? 0.04 : o.xeps) * 0.58) * (akzent ? 1.50 : 1);
    // "Strich": am groben Ende von Dichte- und Schwellenregler blieb das Blatt sonst fast leer
    if (o.arten && o.arten.length === 1 && o.arten[0] === "xdog" && schwelle > 0.034) schwelle = 0.034 + (schwelle - 0.034) * 0.3;
    var randX = Math.max(2, Math.round(w * (o.rand || 0))), randY = Math.max(2, Math.round(h * (o.rand || 0)));
    for (var y = 1; y < h - 1; y++) for (var x = 1; x < w - 1; x++) {
      var i = y * w + x, dx = v.gx[i], dy = v.gy[i], grad = Math.hypot(dx, dy);
      if (grad < 1e-6) continue;
      var grob = ((gl[i + 1] - gl[i - 1]) * dx + (gl[i + w] - gl[i - w]) * dy) / (2 * grad);
      var klar = Math.hypot(v.xx[i] - v.yy[i], 2 * v.xy[i]) / (v.xx[i] + v.yy[i] + 1e-7);
      var schattendetail = 1 + (akzent ? 0.34 : 0.76) * (1 - gl[i]) ** 3;
      m[i] = (0.62 * grad + 0.58 * Math.max(0, grob)) * (0.48 + 0.52 * klar) * schattendetail;
      if (motiv) m[i] *= 0.33 + 0.89 * motiv[i];
    }
    for (y = randY; y < h - randY; y++) for (x = randX; x < w - randX; x++) {
      i = y * w + x;
      var s = m[i];
      if (s < schwelle * 0.43) continue;
      var a = Math.atan2(v.gy[i], v.gx[i]), nx = Math.cos(a), ny = Math.sin(a);
      if (s < probe(m, w, h, x + nx, y + ny) || s <= probe(m, w, h, x - nx, y - ny)) continue;
      maske[i] = s >= schwelle ? 2 : 1;
      if (maske[i] === 2) stark.push(i);
    }
    for (var k = 0; k < stark.length; k++) {
      i = stark[k];
      for (var d = 0; d < NB.length; d++) {
        var j = i + NB[d][0] + NB[d][1] * w;
        if (maske[j] === 1) { maske[j] = 2; stark.push(j); }
      }
    }
    for (i = 0; i < n; i++) maske[i] = maske[i] === 2 ? 1 : 0;
    var min = akzent ? Math.max(4, Math.max(w, h) * (kurz ? 0.0065 : 0.013)) : Math.max(o.fleck || 0, o.minlen || 0, 3.5);
    return pixel_zu_linien({ w: w, h: h, b: maske }).filter(function (l) {
      return laenge(l) >= min && (!o.rand || !randgerade(l, w, h));
    }).map(function (l) {
      // Fit the peak of the gradient to subpixel coordinates along its normal.
      var fein = l.map(function (p) {
        var i = p[1] * w + p[0], dx = v.gx[i], dy = v.gy[i], grad = Math.hypot(dx, dy);
        if (!grad) return p;
        var nx = dx / grad, ny = dy / grad;
        var a = probe(m, w, h, p[0] - nx, p[1] - ny), b = probe(m, w, h, p[0] + nx, p[1] + ny);
        var peak = 2 * m[i] - a - b;
        var t = peak > 1e-6 ? Math.max(-0.5, Math.min(0.5, (b - a) / (2 * peak))) : 0;
        return [p[0] + t * nx, p[1] + t * ny];
      });
      return glaetten(fein, o.rund == null ? 1 : o.rund);
    });
  }

  // Very straight lines near a side of the crop read as a frame.
  function randgerade(l, w, h) {
    var a = l[0], b = l[l.length - 1];
    for (var achse = 0; achse < 2; achse++) {
      var quer = achse ? h : w, laengs = achse ? w : h, andere = 1 - achse;
      var mitte = (a[achse] + b[achse]) / 2, strecke = Math.abs(b[andere] - a[andere]);
      if (strecke < laengs * 0.13 || Math.min(mitte, quer - 1 - mitte) > quer * 0.079) continue;
      if (l.every(function (p) { return Math.abs(p[achse] - mitte) < Math.max(2, quer * 0.005); })) return true;
    }
    return false;
  }

  // Parallel streams follow the dominant tangent at two spatial scales. Each
  // layer has its own angle and clearance, so crosshatching builds up in shadows.
  function fotoSchraffur(g, w, h, o, kupfer, fuehrung, verdichtung) {
    var radius = Math.max(2, o.fluss_r || 3), n = g.length, seite = Math.max(w, h);
    var fein = richtungsfeld(fuehrung || g, w, h, 1, radius);
    var grob = richtungsfeld(fuehrung || g, w, h, Math.max(2, seite / 145), radius * 2.2);
    var ab = Math.max(1.75, seite / 260, (o.abstand || 4) * (kupfer ? 1 : 0.63));
    var u = new Float32Array(n), v = new Float32Array(n), out = [];
    // Clearance for a 0.4 mm nib, projected onto A4 with a 10 mm margin.
    var stiftabstand = 0.53 * Math.max(seite / 277, Math.min(w, h) / 190);
    var basis = (o.winkel == null ? 45 : o.winkel) * Math.PI / 180;
    for (var y = 0, i = 0; y < h; y++) for (var x = 0; x < w; x++, i++) {
      var gf = 0.69 / (0.00009 + fein.xx[i] + fein.yy[i]);
      var gg = 0.95 / (0.000028 + grob.xx[i] + grob.yy[i]);
      var a = basis + 0.12 * Math.sin(x / 47 + y / 84) + 0.14 * Math.sin(y / 51 - x / 75);
      var stabil = kupfer ? 0.21 : 0.40;
      u[i] = Math.cos(2 * a) * stabil - (fein.xx[i] - fein.yy[i]) * gf - (grob.xx[i] - grob.yy[i]) * gg;
      v[i] = Math.sin(2 * a) * stabil - 2 * (fein.xy[i] * gf + grob.xy[i] * gg);
    }
    var rnd = zufall(128097 + Math.round((o.versatz || 0) * 15739));
    var kandidaten = [];
    var raster = Math.max(2, Math.floor(seite / 450));
    for (y = 1; y < h - 1; y += raster) for (x = 1; x < w - 1; x += raster) kandidaten.push(y * w + x);
    for (i = kandidaten.length - 1; i > 0; i--) {
      var j = Math.floor(rnd() * (i + 1)), tmp = kandidaten[i];
      kandidaten[i] = kandidaten[j]; kandidaten[j] = tmp;
    }
    var lagen = kupfer ? 2 : Math.max(1, o.stufen || 3);
    var hell = kupfer ? 0.14 : (o.hell == null ? 0.14 : o.hell);
    var dunkel = kupfer ? 0.66 : (o.dunkel == null ? 0.82 : o.dunkel);
    var max = Math.min(115, Math.max(16, o.fmax || (kupfer ? 52 : 64)));
    var min = Math.max(o.minlen || 0, o.fmin == null ? (kupfer ? 13 : 14) : o.fmin), ds = 1.25;
    var luecke = kupfer ? 0 : (o.luecke == null ? 1 : o.luecke);
    for (var lage = 0; lage < lagen; lage++) {
      var occ = new Uint8Array(n), f = lage / Math.max(1, lagen - 1), linien = [];
      var grenze = hell + (dunkel - hell) * Math.pow(f, 0.78);
      var dreh = kupfer ? lage * 0.84 :
        (o.kreuz ? (lage % 2) * 1.37 + Math.floor(lage / 2) * 0.54 : lage * (o.dreh || 0) * Math.PI / 180);
      function richtung(px, py) {
        return 0.5 * Math.atan2(probe(v, w, h, px, py), probe(u, w, h, px, py)) + dreh;
      }
      function arm(sx, sy, vx, vy, laengeMax, schwelle) {
        var pfad = [], px = sx, py = sy, drehung = 0, bis = 0;
        for (var schritt = 0; schritt < laengeMax; schritt++) {
          var a = richtung(px + vx * ds / 2, py + vy * ds / 2);
          var dx = Math.cos(a), dy = Math.sin(a);
          var dot = vx * dx + vy * dy;
          if (dot < 0) { dx = -dx; dy = -dy; dot = -dot; }
          if (dot < 0.54) break;
          drehung += vx * dy - vy * dx;
          if (Math.abs(drehung) > 2.55) break;
          px += dx * ds; py += dy * ds; vx = dx; vy = dy;
          if (px < 0 || py < 0 || px > w - 1 || py > h - 1) break;
          var idx = Math.round(py) * w + Math.round(px);
          if (occ[idx] || g[idx] >= 0.975) break;
          if (1 - g[idx] >= schwelle) bis = pfad.length + 1;
          else if ((pfad.length + 1 - bis) * ds > luecke) break;
          pfad.push([px, py]);
        }
        pfad.length = bis;
        return pfad;
      }
      for (var k of kandidaten) {
        if (occ[k]) continue;
        var d = 1 - g[k], schwelle = grenze + (rnd() - 0.5) * 0.10;
        if (d < Math.max(0.055, schwelle)) continue;
        var sx = k % w + (rnd() - 0.5), sy = Math.floor(k / w) + (rnd() - 0.5);
        var a = richtung(sx, sy), dx = Math.cos(a), dy = Math.sin(a);
        var budget = Math.ceil(max * (0.65 + 0.7 * rnd()) / ds);
        var abbruch = Math.max(0.04, schwelle - 0.042);
        var links = arm(sx, sy, -dx, -dy, budget, abbruch), rechts = arm(sx, sy, dx, dy, budget, abbruch);
        if ((links.length + rechts.length) * ds < min) continue;
        var linie = links.reverse().concat([[sx, sy]], rechts);
        linien.push(linie);
        for (var p of linie) {
          x = Math.round(p[0]); y = Math.round(p[1]); var position = y * w + x;
          // Spacing changes along a stroke. The first lines in a tone band
          // lie far apart, and subsequent shadows fill the space between them.
          var deckung = einheit(1 - g[position] / Math.max(0.045, 1 - grenze));
          var r = Math.max(1.1, ab * (0.70 + (lage ? 1.55 : 2.30) * Math.pow(1 - deckung, 1.72)));
          if (verdichtung) r = Math.max(stiftabstand, r * (1 - 0.61 * verdichtung[position]));
          var ir = Math.floor(r);
          for (var iy = Math.max(0, y - ir); iy <= Math.min(h - 1, y + ir); iy++) {
            var hy = Math.floor(Math.sqrt(r * r - (iy - y) ** 2));
            occ.fill(1, iy * w + Math.max(0, x - hy), iy * w + Math.min(w, x + hy + 1));
          }
        }
      }
      out = out.concat(verbinden(linien, Math.min(3.2, ab * 0.88), function (a, b) {
        return 1 - probe(g, w, h, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2) > Math.max(0.55, grenze);
      }));
    }
    return out;
  }

  // Interleave sparse highlight carriers with two carriers for darker tones.
  // Modulating their wave keeps the tone continuous between the three densities.
  function fotoWellen(g, w, h, o, istSpirale) {
    var raster = Math.max(2.35, (o.wabstand || 6) * 0.88);
    var ab = Math.max(raster, Math.max(w, h) / 235), per = Math.max(2, o.wperiode || 6) * ab / raster;
    var amp = (o.wamp == null ? 0.45 : o.wamp) * ab * 1.37, weiss = o.wweiss == null ? 0.06 : o.wweiss;
    var ds = 0.55, out = [], g2 = weich(g, w, h, 1);
    var schwellen = [weiss + 0.019, Math.max(weiss + 0.09, 0.32), 0.64];
    var lauf = [], bis = 0, phase = 0, weg = 0, versatz = 0;
    function ende(lage) {
      if (!lauf.length) return;
      lauf.length = bis;
      if (bis * ds >= ab * (lage ? 2.7 : 1.6)) out.push(lauf);
      lauf = []; bis = 0;
    }
    function punkt(x, y, nx, ny, lage) {
      weg += ds;
      if (x < 0 || y < 0 || x > w - 1 || y > h - 1) { ende(lage); return; }
      var d = 1 - probe(g2, w, h, x, y);
      phase += ds * (0.52 + 1.03 * d * d) * Math.PI * 2 / per;
      var schwelle = schwellen[lage];
      if (lage) schwelle += 0.12 * Math.sin(weg / (ab * 10) + versatz);
      var an = d >= schwelle - (bis ? 0.045 : 0);
      if (!an && (!bis || d <= weiss * 0.45 || (lauf.length - bis) * ds >= 1.25 * ab)) {
        ende(lage);
        return;
      }
      var a = Math.sin(phase) * amp * Math.pow(d, 1.60);
      lauf.push([Math.max(0, Math.min(w - 1, x + a * nx)), Math.max(0, Math.min(h - 1, y + a * ny))]);
      if (an) bis = lauf.length;
    }
    if (istSpirale) {
      var cx = (w - 1) / 2, cy = (h - 1) / 2, max = Math.hypot(cx, cy), b = 3 * ab / (2 * Math.PI);
      for (var lage = 0; lage < schwellen.length; lage++) {
        phase = versatz = lage * 2.399963; weg = 0;
        var start = (lage + (o.versatz || 0)) * ab;
        for (var t = 0, r = start; r <= max; t += ds / Math.hypot(r, b), r = b * t + start) {
          var dx = Math.cos(t), dy = Math.sin(t);
          punkt(cx + r * dx, cy + r * dy, dx, dy, lage);
        }
        ende(lage);
      }
    } else {
      for (var y = ab / 2 + (o.versatz || 0) * ab, row = 0; y < h; y += ab, row++) {
        phase = versatz = row * 2.399963; weg = 0;
        var lage = row % 3;
        for (var x = 0; x <= w - 1; x += ds) punkt(x, y, 0, 1, lage);
        ende(lage);
      }
    }
    return out;
  }

  // Variable-distance dart throwing. The spatial grid limits tests to neighbours.
  // Selected contours also get dots, so a thin lid or nostril can survive the
  // larger point spacing used for broad areas of tone.
  function fotoPunkte(g, w, h, o, kanten) {
    // Bound the density of candidate cells independently of image resolution.
    // In a dark image, about half those cells can hold a dot with this spacing.
    var ab = Math.max(2.15, (o.wabstand || 6) * 0.84, Math.sqrt(w * h / 26000));
    var weiss = o.wweiss == null ? 0.06 : o.wweiss;
    var groesse = o.punktgroesse == null ? 0.12 : o.punktgroesse;
    var rnd = zufall(141027 + (o.seed || 0)), out = [];
    var nx = Math.ceil(w / ab), ny = Math.ceil(h / ab), gitter = new Array(nx * ny);
    var gl = weich(g, w, h, Math.max(2, 0.9 * ab));
    function setze(x, y, d, platz) {
      var r = ab * groesse * (0.50 + 3.10 * Math.pow(d, 1.32));
      if (x - r < 0 || y - r < 0 || x + r > w - 1 || y + r > h - 1) return;
      for (var iy = Math.max(0, Math.floor((y - platz) / ab)); iy <= Math.min(ny - 1, Math.floor((y + platz) / ab)); iy++) {
        for (var ix = Math.max(0, Math.floor((x - platz) / ab)); ix <= Math.min(nx - 1, Math.floor((x + platz) / ab)); ix++) {
          var fach = gitter[iy * nx + ix];
          if (!fach) continue;
          for (var p of fach) {
            var min = Math.min(platz, p[2]);
            if ((p[0] - x) ** 2 + (p[1] - y) ** 2 < min * min) return;
          }
        }
      }
      var idx = Math.floor(y / ab) * nx + Math.floor(x / ab);
      if (!gitter[idx]) gitter[idx] = [];
      gitter[idx].push([x, y, platz]);
      // The short dash uses the round tip as a dot. An inwards turn closes the
      // centre of a larger dot with a single pen-down motion.
      if (r < 0.49) out.push([[x - r * 0.36, y], [x + r * 0.36, y]]);
      else {
        var b = r * 0.88, a = b * 0.62;
        out.push([[x + b, y], [x + a, y - a], [x - a, y - a], [x - b, y],
          [x - a, y + a], [x + a, y + a], [x + b * 0.46, y], [x - b * 0.46, y]]);
      }
    }
    function ton(x, y) {
      var v = probe(g, w, h, x, y), detail = Math.max(0, probe(gl, w, h, x, y) - v);
      return einheit((1 - v - weiss + detail * 0.62) / Math.max(0.1, 1 - weiss));
    }
    var budget = 0.115 * w * h / (ab * ab);
    // Keep fine contours in the lights ahead of long boundaries in the shadows.
    var akzente = kanten.map(function (l) {
      var p = l[Math.floor(l.length / 2)], d = ton(p[0], p[1]);
      return { linie: l, prio: Math.min(l.length, ab * 7) * (1.45 - d) };
    });
    akzente.sort(function (a, b) { return b.prio - a.prio; });
    for (var akzent of akzente) {
      if (out.length >= budget) break;
      var linie = akzent.linie, rest = rnd() * ab * 0.63;
      for (var k = 1; k < linie.length && out.length < budget; k++) {
        var p = linie[k - 1], q = linie[k], len = dist(p, q);
        for (; rest < len && out.length < budget; rest += ab * 0.67) {
          var f = rest / len, x = p[0] + f * (q[0] - p[0]), y = p[1] + f * (q[1] - p[1]);
          var d = ton(x, y);
          setze(x, y, 0.34 + 0.55 * d, ab * 0.69);
        }
        rest -= len;
      }
    }
    var versuche = Math.ceil(5.5 * w * h / (ab * ab));
    for (var i = 0; i < versuche; i++) {
      x = rnd() * (w - 1); y = rnd() * (h - 1);
      d = ton(x, y);
      if (d < 0.035 || rnd() > (d + 0.16)) continue;
      setze(x, y, d, ab / Math.sqrt(Math.max(0.085, Math.pow(d, 1.05))));
    }
    // A close travel order is needed even when there are too many points for
    // the UI's nearest-neighbour pass.
    out.sort(function (a, b) {
      var ra = Math.floor(a[0][1] / ab), rb = Math.floor(b[0][1] / ab);
      return ra - rb || (ra % 2 ? b[0][0] - a[0][0] : a[0][0] - b[0][0]);
    });
    return out;
  }

  // Each stitch uses lattice vertices, so touching stitches can share a pen-down
  // path. Pair the odd endpoints through a virtual vertex and split the Euler tour there.
  function fotoKreuzstich(g, w, h, o) {
    var c = Math.max(3, o.zelle || 7, Math.max(w, h) / 115), stufen = Math.max(1, Math.min(4, o.kstufen || 3));
    var weiss = o.wweiss == null ? 0.06 : o.wweiss, out = [], v = ((o.versatz || 0) % 1) * c;
    var gl = weich(g, w, h, Math.max(1, c * 0.22));
    var muster = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
    var spalten = Math.floor((w - 1 + v) / c), zeilen = Math.floor((h - 1 + v) / c);
    var stride = 2 * spalten + 1, virtuell = stride * (2 * zeilen + 1);
    var nachbarn = new Array(virtuell + 1), ziel = [], knoten = [];
    function arm(a, b) {
      if (!nachbarn[a]) { nachbarn[a] = []; knoten.push(a); }
      if (!nachbarn[b]) { nachbarn[b] = []; knoten.push(b); }
      nachbarn[a].push(ziel.length);
      nachbarn[b].push(ziel.length + 1);
      ziel.push(b, a);
    }
    for (var row = 0; row < zeilen; row++) for (var col = 0; col < spalten; col++) {
      var x = col * c - v, y = row * c - v;
      if (x < 0 || y < 0) continue;
      var d = einheit((1 - probe(gl, w, h, x + c / 2, y + c / 2) - weiss) / Math.max(0.1, 1 - weiss));
      var s = Math.min(stufen, Math.floor(Math.pow(d, 1.62) * stufen + (muster[(row & 3) * 4 + (col & 3)] + 0.5) / 16));
      if (!s) continue;
      var oben = 2 * row * stride + 2 * col, unten = oben + 2 * stride, mitte = oben + stride + 1;
      if (s === 1) {
        if ((row + Math.floor(col / 2) + Math.floor(row / 2)) % 2) arm(oben, unten + 2);
        else arm(unten, oben + 2);
      } else {
        arm(oben, mitte); arm(mitte, unten + 2);
        arm(unten, mitte); arm(mitte, oben + 2);
        if (s >= 3) { arm(oben + 1, mitte); arm(mitte, unten + 1); }
        if (s >= 4) { arm(mitte - 1, mitte); arm(mitte, mitte + 1); }
      }
    }
    knoten.slice().forEach(function (k) { if (nachbarn[k].length % 2) arm(k, virtuell); });
    var benutzt = new Uint8Array(ziel.length / 2);
    function zeichne(start) {
      var stapel = [start], tour = [];
      while (stapel.length) {
        var k = stapel[stapel.length - 1], arme = nachbarn[k];
        while (arme.length && benutzt[arme[arme.length - 1] >> 1]) arme.pop();
        if (arme.length) {
          var a = arme.pop();
          benutzt[a >> 1] = 1;
          stapel.push(ziel[a]);
        } else tour.push(stapel.pop());
      }
      var pfad = [];
      for (var i = 0; i < tour.length; i++) {
        k = tour[i];
        if (k === virtuell) {
          if (pfad.length > 1) out.push(pfad);
          pfad = [];
        } else pfad.push([(k % stride) * c / 2 - v, Math.floor(k / stride) * c / 2 - v]);
      }
      if (pfad.length > 1) out.push(pfad);
    }
    if (nachbarn[virtuell]) zeichne(virtuell);
    knoten.forEach(function (k) { if (nachbarn[k].length) zeichne(k); });
    return out;
  }

  function hilbert(x, y, groesse) {
    var index = 0;
    for (var s = groesse / 2; s >= 1; s /= 2) {
      var rx = (x & s) ? 1 : 0, ry = (y & s) ? 1 : 0;
      index += s * s * ((3 * rx) ^ ry);
      if (!ry) {
        if (rx) { x = s - 1 - x; y = s - 1 - y; }
        var tmp = x; x = y; y = tmp;
      }
    }
    return index;
  }

  // Sparse, tone-weighted waypoints give the pen room to draw broad curves.
  // Hilbert order and a local 2-opt pass keep the route close to the motif.
  function fotoKritzel(g, w, h, o, quelle) {
    var rnd = zufall(784121 + (o.seed || 0)), tintenmenge = Math.max(0.03, o.ink || 0.23);
    var ab = Math.max(o.kmin || 1.4, (2.5 + 8.0 * Math.sqrt(tintenmenge)) * Math.sqrt((o.kpen || 2) / 2));
    var max = Math.max(2, o.kmax_pts || 300000);
    ab = Math.max(ab, Math.max(w, h) / 180, Math.sqrt(w * h / max));
    var raster = ab / 2, dim = 1;
    while (dim * raster < Math.max(w, h)) dim *= 2;
    var punkte = [], gamma = Math.max(1.0, (o.kgamma || 1.8) * 0.73);
    var streuung = einheit((o.kspread || 40) / 90), jitter = 0.37 + streuung * 0.54;
    var kante = (o.kedge == null ? 0.25 : o.kedge) * (1.25 + (o.kunsharp == null ? 0.8 : o.kunsharp));
    var gl = kante > 0 ? weich(g, w, h, Math.max(2, ab * 0.67)) : g;
    var papier = Math.max(0.035, Math.min(0.2, (o.kthr || 0.18) * 0.55));
    var rest = Math.max(0, (o.kstop || 0.03) - 0.03);
    for (var y = ab / 2; y + ab / 2 <= h; y += ab) for (var x = ab / 2; x + ab / 2 <= w; x += ab) {
      var px = x + (rnd() - 0.5) * ab * jitter, py = y + (rnd() - 0.5) * ab * jitter;
      if (px > w - 1 || py > h - 1) continue;
      var ton = probe(g, w, h, px, py);
      var detail = probe(gl, w, h, px, py) - ton;
      // Anchor an occasional waypoint on a narrow dark detail at subcell scale.
      for (var k = 0; k < 2; k++) {
        var nx = x + (rnd() - 0.5) * ab, ny = y + (rnd() - 0.5) * ab;
        if (nx > w - 1 || ny > h - 1) continue;
        var grau = probe(g, w, h, nx, ny), akzent = probe(gl, w, h, nx, ny) - grau;
        if (akzent > Math.max(0.075, detail + 0.037)) { px = nx; py = ny; ton = grau; detail = akzent; }
      }
      var dunkel = einheit((1 - ton - papier) / (1 - papier) + kante * Math.max(0, detail));
      if (rnd() < (Math.pow(dunkel, gamma) - rest) / (1 - rest)) {
        einreihen([[px, py]]);
      }
    }
    function einreihen(pfad) {
      var p = pfad[Math.floor(pfad.length / 2)];
      punkte.push({ pfad: pfad, ord: hilbert(Math.floor(p[0] / raster), Math.floor(p[1] / raster), dim) });
    }
    if (o.auto && kante > 0) {
      // Preserve small eyes, mouths and object edges as part of the tour. In
      // dense shadows the loops already supply enough ink to mark the form.
      var kanten = fotoKanten(quelle, w, h, o, true), budget = w * h / 60 * Math.min(1.7, kante / 0.51);
      var stueck = Math.max(7, Math.round(2.6 * ab));
      kanten.sort(function (a, b) { return b.length - a.length; });
      for (var linie of kanten) {
        for (var j = 0; j < linie.length - 1 && budget > 0; j += stueck) {
          var ende = Math.min(linie.length - 1, j + stueck);
          if (ende - j < 4) continue;
          var mitte = linie[(j + ende) >> 1], ton = probe(g, w, h, mitte[0], mitte[1]);
          if (ton < 0.27 || ton > 0.96) continue;
          var teil = linie.slice(j, ende + 1);
          budget -= laenge(teil);
          einreihen(vereinfachen(teil, 0.29).map(function (p) { return [p[0], p[1], 1]; }));
        }
        if (budget <= 0) break;
      }
    }
    punkte.sort(function (a, b) { return a.ord - b.ord; });
    var tour = punkte.map(function (p) { return p.pfad; }), n = tour.length;
    function letzte(pfad) { return pfad[pfad.length - 1]; }
    for (var i = 1; i < n; i++) {
      var prev = letzte(tour[i - 1]), pfad = tour[i];
      if (dist(prev, pfad[0]) > dist(prev, letzte(pfad))) pfad.reverse();
    }
    var fenster = Math.max(4, Math.min(18, Math.round((o.kmax || 4) * 2.5)));
    var formtreue = o.kflow == null ? 0.7 : o.kflow;
    function kosten(a, b) {
      var len = dist(a, b);
      if (!formtreue || len < ab * 0.85) return len;
      var x = b[0] - a[0], y = b[1] - a[1];
      var quer = Math.max(probe(g, w, h, a[0] + x * 0.33, a[1] + y * 0.33),
        probe(g, w, h, a[0] + x * 0.67, a[1] + y * 0.67));
      return len * (1 + formtreue * 3.8 * Math.max(0, quer - 0.58));
    }
    for (var pass = 0; pass < 2; pass++) for (i = 0; i < n - 3; i++) {
      var beste = i, ersparnis = 0.14 * ab, a = letzte(tour[i]), b = tour[i + 1][0], alt = kosten(a, b);
      for (var j = i + 2; j < Math.min(n - 1, i + fenster); j++) {
        var c = letzte(tour[j]), d = tour[j + 1][0], diff = alt + kosten(c, d) - kosten(a, c) - kosten(b, d);
        if (diff > ersparnis) { beste = j; ersparnis = diff; }
      }
      for (var l = i + 1, r = beste; l < r; l++, r--) {
        var tmp = tour[l]; tour[l] = tour[r]; tour[r] = tmp;
      }
      for (l = i + 1; l <= beste; l++) tour[l].reverse();
    }
    function darf(a, b, len) {
      var hell = 0, schritt = 0.41 * ab, proben = Math.ceil(len / schritt);
      var max = a[2] || b[2] ? 2 : 3;
      for (var j = 1; j < proben; j++) {
        var f = j / proben;
        if (probe(g, w, h, a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f) > 0.91) {
          if (++hell >= max) return false;
        } else hell = 0;
      }
      return true;
    }
    function schattenweg(a, b) {
      var dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy), n = Math.ceil(len / (ab * 0.55));
      var summe = 0;
      for (var j = 1; j < n; j++) {
        var f = j / n, ton = probe(g, w, h, a[0] + dx * f, a[1] + dy * f);
        if (ton > 0.75) return Infinity;
        summe += ton;
      }
      return len * (1 + summe / n);
    }
    function bruecke(a, b, len) {
      if (len <= ab * 8 && darf(a, b, len)) return true;
      if (schattenweg(a, b) < Infinity) return true;
      // A bend can go around a light patch and avoid another pen lift.
      var dx = (b[0] - a[0]) / len, dy = (b[1] - a[1]) / len;
      var x = (a[0] + b[0]) / 2, y = (a[1] + b[1]) / 2;
      var beste = false, kosten = Infinity;
      var r = Math.min(ab * 4, len * 0.46);
      for (var k = -2; k <= 2; k++) {
        if (!k) continue;
        var p = [x - dy * k * r / 2, y + dx * k * r / 2];
        if (p[0] < 0 || p[1] < 0 || p[0] > w - 1 || p[1] > h - 1 || probe(g, w, h, p[0], p[1]) > 0.65) continue;
        var wert = schattenweg(a, p) + schattenweg(p, b);
        if (wert < kosten) { beste = p; kosten = wert; }
      }
      return beste;
    }
    var out = [], lauf = [];
    for (i = 0; i < n; i++) {
      var naechste = tour[i];
      if (lauf.length) {
        a = letzte(lauf); b = naechste[0];
        if (!darf(a, b, dist(a, b))) {
          if (lauf.length > 1) out.push(lauf);
          lauf = [];
        }
      }
      for (var p of naechste) lauf.push(p);
    }
    if (lauf.length > 1) out.push(lauf);
    return verbinden(out, ab * 15, bruecke).map(function (linie) {
      return kritzelKurve(linie, g, w, h, ab, streuung, rnd() * Math.PI * 2);
    });
  }

  // Round the carrier with quadratic splines. An elliptical motion over that
  // curve makes elongated loops in the shadows and tapers out near the paper.
  function kritzelKurve(linie, g, w, h, ab, streuung, phase) {
    var p = linie[0], out = [[p[0], p[1]]], lx = p[0], ly = p[1];
    var ux = 1, uy = 0, d = 0, weg = 0, sigma = phase;
    var schritt = Math.max(0.60, ab / 8);
    function punkt(x, y, akzent) {
      var dx = x - lx, dy = y - ly, len = Math.hypot(dx, dy);
      if (len < 1e-6) return;
      lx = x; ly = y; weg += len;
      var f = (ux * dx + uy * dy < 0 ? -1 : 1) / len;
      ux = 0.91 * ux + 0.09 * dx * f;
      uy = 0.91 * uy + 0.09 * dy * f;
      var norm = Math.hypot(ux, uy);
      ux /= norm; uy /= norm;
      var ton = 1 - probe(g, w, h, x, y);
      d += 0.27 * (ton - d);
      phase += len / ab * (1.96 + 1.45 * d + 0.40 * Math.sin(weg / (ab * 8) + sigma));
      var radius = ab * Math.pow(d, 1.39) * (0.67 + 0.42 * streuung) * (1 - 0.93 * akzent);
      radius *= 1 + 0.27 * einheit((d - 0.58) / 0.30);
      var a = Math.sin(phase) * radius * (1.31 + 0.23 * Math.sin(weg / (ab * 4.1)));
      var b = Math.cos(phase) * radius * (0.66 + 0.17 * Math.cos(weg / (ab * 5.2)));
      dx = a * ux - b * uy; dy = a * uy + b * ux;
      var frei = einheit((1 - probe(g, w, h, x + dx, y + dy) - 0.04) * 8);
      var einlauf = Math.min(1, weg / ab, frei);
      var px = Math.max(0, Math.min(w - 1, x + dx * einlauf));
      var py = Math.max(0, Math.min(h - 1, y + dy * einlauf));
      out.push([px, py]);
    }
    function gerade(a, b) {
      var n = Math.ceil(dist(a, b) / schritt);
      for (var j = 1; j <= n; j++) {
        var t = j / n;
        punkt(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t,
          (1 - t) * (a[2] || 0) + t * (b[2] || 0));
      }
    }
    for (var i = 1; i < linie.length - 1; i++) {
      var a = linie[i - 1], b = linie[i], c = linie[i + 1];
      var links = Math.min(0.5, 1.05 * ab / (dist(a, b) || 1)), rechts = Math.min(0.5, 1.05 * ab / (dist(b, c) || 1));
      var akzent = b[2] || 0;
      if (akzent) { links *= 0.3; rechts *= 0.3; }
      var ein = [b[0] + links * (a[0] - b[0]), b[1] + links * (a[1] - b[1]), akzent];
      var aus = [b[0] + rechts * (c[0] - b[0]), b[1] + rechts * (c[1] - b[1]), akzent];
      gerade(p, ein);
      var n = Math.ceil((dist(ein, b) + dist(b, aus)) / schritt);
      for (var j = 1; j <= n; j++) {
        var t = j / n, f = 1 - t;
        punkt(f * f * ein[0] + 2 * t * f * b[0] + t * t * aus[0],
          f * f * ein[1] + 2 * t * f * b[1] + t * t * aus[1], akzent);
      }
      p = aus;
    }
    gerade(p, linie[linie.length - 1]);
    return glaetten(out, 1);
  }

  // Self-guided local linear filter. Low-variance grain is smoothed while
  // the linear fit passes the location and contrast of strong edges through.
  function kantenSchonend(g, w, h, radius) {
    var mittel = weich(g, w, h, radius);
    var quadrat = weich(Float32Array.from(g, function (v) { return v * v; }), w, h, radius);
    var a = new Float32Array(g.length), b = new Float32Array(g.length);
    for (var i = 0; i < g.length; i++) {
      var varianz = Math.max(0, quadrat[i] - mittel[i] * mittel[i]);
      a[i] = varianz / (varianz + 0.0011);
      b[i] = mittel[i] * (1 - a[i]);
    }
    a = weich(a, w, h, radius); b = weich(b, w, h, radius);
    return Float32Array.from(g, function (v, i) { return a[i] * v + b[i]; });
  }

  // Side samples follow broad lighting gradients across a natural background.
  // Local contrast preserves salient features even in a low-key photograph.
  function zeichengewicht(g, w, h) {
    var seite = Math.max(w, h);
    var lokal = weich(g, w, h, Math.max(2, seite * 0.018));
    var grob = weich(g, w, h, Math.max(4, seite * 0.056));
    var gewicht = new Float32Array(g.length);
    var links = Math.floor(w * 0.045), rechts = w - links - 1;
    var mitteX = Float64Array.from({ length: w }, function (_, x) {
      return Math.sin(Math.PI * (x / Math.max(1, w - 1))) ** 0.85;
    });
    for (var y = 0, i = 0; y < h; y++) {
      var amRandLinks = grob[y * w + links], amRandRechts = grob[y * w + rechts];
      var mitteY = Math.sin(Math.PI * (0.16 + 0.68 * (y / Math.max(1, h - 1))));
      for (var x = 0; x < w; x++, i++) {
        var u = x / Math.max(1, w - 1);
        var kontrast = Math.abs(lokal[i] - ((1 - u) * amRandLinks + u * amRandRechts));
        var struktur = Math.abs(g[i] - grob[i]);
        var mitte = mitteX[x] * mitteY;
        gewicht[i] = einheit(0.17 + 0.31 * mitte + 1.60 * kontrast + 1.75 * struktur);
      }
    }
    return weich(gewicht, w, h, Math.max(2, seite * 0.011));
  }

  // A soft edge stays strong after blurring, unlike a sharp fold, whisker
  // or beam. Average this evidence over a small neighbourhood of the subject.
  function meisterFokus(foto, w, h) {
    var seite = Math.max(w, h);
    var grob = weich(foto, w, h, Math.max(2, seite * 0.006));
    var fokus = new Float32Array(foto.length);
    for (var y = 1; y < h - 1; y++) for (var x = 1; x < w - 1; x++) {
      var i = y * w + x;
      var fein = Math.hypot(foto[i + 1] - foto[i - 1], foto[i + w] - foto[i - w]);
      if (fein < 0.033) continue;
      var breit = Math.hypot(grob[i + 1] - grob[i - 1], grob[i + w] - grob[i - w]);
      fokus[i] = einheit((fein / (breit + 0.012) - 1.32) * 0.84) * einheit((fein - 0.022) * 17);
    }
    return { lokal: weich(fokus, w, h, Math.max(1, seite * 0.003)), umfeld: weich(fokus, w, h, seite * 0.025) };
  }

  // Measure separation from the upper image border on a coarse grid.
  // Crossing a sharp boundary costs more than following the same colour
  // through a defocused background. This leaves room for off-centre subjects.
  function meisterRandabstand(foto, fokus, w, h) {
    var faktor = Math.min(1, 120 / Math.max(w, h));
    var gw = Math.max(1, Math.round(w * faktor)), gh = Math.max(1, Math.round(h * faktor));
    var grau = new Float32Array(gw * gh), scharf = new Float32Array(grau.length), scharfFelder = 0;
    for (var y = 0, k = 0; y < gh; y++) for (var x = 0; x < gw; x++, k++) {
      var mx = Math.floor(x * w / gw), nx = Math.floor((x + 1) * w / gw);
      var my = Math.floor(y * h / gh), ny = Math.floor((y + 1) * h / gh);
      var summe = 0, maximum = 0;
      for (var yy = my; yy < ny; yy++) for (var xx = mx; xx < nx; xx++) {
        var i = yy * w + xx;
        summe += foto[i];
        maximum = Math.max(maximum, fokus[i]);
      }
      grau[k] = summe / ((nx - mx) * (ny - my));
      scharf[k] = einheit(maximum * 3);
      if (scharf[k] >= 0.50) scharfFelder++;
    }
    // A few isolated edges do not give enough evidence to infer a
    // foreground, for example in a photo of smooth tonal panels.
    if (scharfFelder < grau.length * 0.11) return null;
    var abstand = new Float32Array(grau.length).fill(Infinity);
    for (k = 0; k < gw; k++) abstand[k] = 0;
    for (y = 1; y < gh * 0.59; y++) {
      if (scharf[y * gw] < 0.23) abstand[y * gw] = 0;
      if (scharf[y * gw + gw - 1] < 0.23) abstand[y * gw + gw - 1] = 0;
    }
    for (var runde = 0; runde < 2; runde++) for (var dy of [1, -1]) for (var dx of [1, -1]) {
      var nachbarn = [[dx, 0], [0, dy], [dx, dy], [-dx, dy]];
      for (y = dy > 0 ? 0 : gh - 1; y >= 0 && y < gh; y += dy) {
        for (x = dx > 0 ? 0 : gw - 1; x >= 0 && x < gw; x += dx) {
          k = y * gw + x;
          if (!abstand[k]) continue;
          for (var normal of nachbarn) {
            var a = x - normal[0], b = y - normal[1];
            if (a < 0 || a >= gw || b < 0 || b >= gh) continue;
            var j = b * gw + a, kontur = Math.max(scharf[k], scharf[j]);
            var kosten = 0.003 + Math.abs(grau[k] - grau[j]) * (0.18 + 1.42 * kontur) + 0.045 * kontur;
            abstand[k] = Math.min(abstand[k], abstand[j] + kosten);
          }
        }
      }
    }
    return { g: abstand, w: gw, h: gh };
  }

  // Continue the shadow tone from a confident mask patch into attached
  // dark areas. A light gap in the original stops the continuation.
  function meisterSchattenanschluss(form, umfeld, w, h, randLicht) {
    var faktor = Math.min(1, 150 / Math.max(w, h));
    var gw = Math.max(1, Math.round(w * faktor)), gh = Math.max(1, Math.round(h * faktor));
    var start = Math.floor(gh * 0.50);
    var dunkel = new Float32Array(gw * gh), anschluss = new Float32Array(dunkel.length);
    for (var y = start; y < gh; y++) for (var x = 0; x < gw; x++) {
      var i = y * gw + x, px = (x + 0.5) * w / gw - 0.5, py = (y + 0.5) * h / gh - 0.5;
      dunkel[i] = einheit((randLicht - probe(form, w, h, px, py) - 0.095) * 4.8);
      anschluss[i] = dunkel[i] * einheit((probe(umfeld, w, h, px, py) - 0.10) * 4.1);
    }
    for (var dy of [1, -1]) for (var dx of [1, -1]) {
      for (y = dy > 0 ? start : gh - 1; y >= start && y < gh; y += dy) {
        for (x = dx > 0 ? 0 : gw - 1; x >= 0 && x < gw; x += dx) {
          i = y * gw + x;
          if (dunkel[i] < 0.28) continue;
          var seite = x - dx >= 0 && x - dx < gw ? anschluss[i - dx] : 0;
          var darueber = y - dy >= start && y - dy < gh ? anschluss[i - dy * gw] : 0;
          var verlust = 0.015 + 0.32 * (1 - dunkel[i]) ** 2;
          anschluss[i] = Math.max(anschluss[i], Math.max(seite, darueber) - verlust);
        }
      }
    }
    return { g: weich(anschluss, gw, gh, 1), w: gw, h: gh };
  }

  // Pair the arms of each skeleton junction by their outgoing directions.
  // Keeping the pairs fixed makes a crossing independent of the tracing order.
  function skelettPfade(b, w, h) {
    var nachbarn = new Uint8Array(b.length), knoten = [], pfade = [];
    var dx = [1, 1, 0, -1, -1, -1, 0, 1], dy = [0, 1, 1, 1, 0, -1, -1, -1];
    var schritt = dx.map(function (x, i) { return x + dy[i] * w; });
    for (var y = 1; y < h - 1; y++) for (var x = 1; x < w - 1; x++) {
      var i = y * w + x;
      if (!b[i]) continue;
      for (var d = 0; d < 8; d++) {
        if (!b[i + schritt[d]]) continue;
        if ((d & 1) && (b[i + schritt[d - 1]] || b[i + schritt[(d + 1) & 7]])) continue;
        nachbarn[i] |= 1 << d;
      }
    }
    // Thinning can leave a four-pixel square at the centre of an X.
    // Replace its redundant perimeter by the two actual continuations.
    var xEcken = [0b00100101, 0b10010100, 0b01001001, 0b01010010];
    var nordwestSuedost = 0b00100010, nordostSuedwest = 0b10001000;
    for (i = 0; i < b.length; i++) {
      var m = nachbarn[i];
      if (m === xEcken[0] && nachbarn[i + 1] === xEcken[1] &&
          nachbarn[i + w] === xEcken[2] && nachbarn[i + w + 1] === xEcken[3]) {
        nachbarn[i] = nordwestSuedost; nachbarn[i + 1] = nordostSuedwest;
        nachbarn[i + w] = nordostSuedwest; nachbarn[i + w + 1] = nordwestSuedost;
      }
    }
    for (i = 0; i < b.length; i++) {
      var bits = nachbarn[i];
      if (!bits) continue;
      var rest = bits & (bits - 1);
      if (!rest || (rest & (rest - 1))) knoten.push(i);
    }

    var paarungen = new Map();
    function bit(bits) { return 31 - Math.clz32(bits & -bits); }
    function arm(start, richtung) {
      var p = start + schritt[richtung];
      var d = richtung;
      for (var n = 1; n < 4; n++) {
        var weiter = nachbarn[p] & ~(1 << ((d + 4) & 7));
        if (!weiter || (weiter & (weiter - 1))) break;
        d = bit(weiter);
        p += schritt[d];
        if (p === start) break;
      }
      var x = p % w - start % w, y = Math.floor(p / w) - Math.floor(start / w);
      var len = Math.hypot(x, y);
      return len ? [x / len, y / len] : [0, 0];
    }
    for (var k of knoten) {
      var paare = new Int8Array(8).fill(-1), richtungen = [];
      for (d = 0; d < 8; d++) if (nachbarn[k] & (1 << d)) richtungen.push(d);
      var arme = richtungen.map(function (d) { return arm(k, d); }), moeglich = [];
      for (var a = 0; a < arme.length; a++) for (var c = a + 1; c < arme.length; c++) {
        var gerade = -(arme[a][0] * arme[c][0] + arme[a][1] * arme[c][1]);
        if (gerade > 0.64) moeglich.push([richtungen[a], richtungen[c], gerade]);
      }
      moeglich.sort(function (a, b) { return b[2] - a[2]; });
      for (var paar of moeglich) {
        if (paare[paar[0]] < 0 && paare[paar[1]] < 0) {
          paare[paar[0]] = paar[1]; paare[paar[1]] = paar[0];
        }
      }
      paarungen.set(k, paare);
    }

    function spur(start, d) {
      var p = start, linie = [[p % w, Math.floor(p / w)]];
      while (d >= 0 && (nachbarn[p] & (1 << d))) {
        nachbarn[p] &= ~(1 << d);
        p += schritt[d];
        var rueck = (d + 4) & 7;
        nachbarn[p] &= ~(1 << rueck);
        linie.push([p % w, Math.floor(p / w)]);
        var plan = paarungen.get(p);
        d = plan ? plan[rueck] : bit(nachbarn[p]);
      }
      pfade.push(linie);
    }
    for (k of knoten) {
      var plan = paarungen.get(k);
      for (d = 0; d < 8; d++) if (plan[d] < 0 && (nachbarn[k] & (1 << d))) spur(k, d);
    }
    for (i = 0; i < b.length; i++) while (nachbarn[i]) spur(i, bit(nachbarn[i]));
    return pfade;
  }

  // Keep the ridges of the grey line map before thinning. A threshold alone
  // bridges the narrow light gaps in ironwork and eyes.
  function meisterKartenlinien(karte, foto, hell, motiv, w, h, o) {
    var seite = Math.max(w, h), n = karte.length, grob = weich(foto, w, h, Math.max(2, seite / 270));
    var v = richtungsfeld(karte, w, h, 0, 1), mask = new Uint8Array(n), stark = [];
    var bx = Math.max(2, Math.round(w * (o.rand || 0))), by = Math.max(2, Math.round(h * (o.rand || 0)));
    var detail = (o.xeps == null ? 0.031 : o.xeps) - 0.031;
    for (var y = by; y < h - by; y++) for (var x = bx; x < w - bx; x++) {
      var i = y * w + x, ink = 1 - karte[i], m = motiv[i];
      if (ink < 0.064) continue;
      var dxFoto = foto[i + 1] - foto[i - 1], dyFoto = foto[i + w] - foto[i - w];
      var grad = Math.hypot(dxFoto, dyFoto);
      var breit = Math.hypot(grob[i + 1] - grob[i - 1], grob[i + w] - grob[i - w]);
      var scharf = einheit((grad - breit) / (breit + 0.022)) * einheit(grad * 15);
      var stuetze = einheit(grad * 12 + Math.abs(foto[i] - grob[i]) * 12);
      var schwelle = 0.16 + 0.32 * (1 - m) * (1 - scharf) + 0.23 * (1 - stuetze) - 0.07 * scharf + detail;
      if (ink < 0.51 * schwelle) continue;
      var xx = v.xx[i], yy = v.yy[i], xy = v.xy[i], klar = Math.hypot(xx - yy, 2 * xy) / (xx + yy + 1e-8);
      var a = 0.5 * Math.atan2(2 * xy, xx - yy), nx = Math.cos(a), ny = Math.sin(a);
      if (klar >= 0.26 && grad > 0.018) {
        var ausrichtung = Math.abs(nx * dxFoto + ny * dyFoto) / grad;
        schwelle += 0.15 * (1 - ausrichtung) * (1 - scharf);
      }
      if (ink < 0.51 * schwelle) continue;
      var l = probe(karte, w, h, x - nx, y - ny) - karte[i], r = probe(karte, w, h, x + nx, y + ny) - karte[i];
      if (klar >= 0.26) {
        if (Math.min(l, r) < -0.035 || l + r < 0.011) continue;
      } else {
        var kreuz = (karte[i - 1] + karte[i + 1] + karte[i - w] + karte[i + w]) / 4;
        if (kreuz - karte[i] < 0.005) continue;
      }
      // Faint texture in smooth highlights tends to be model noise.
      if (hell[i] > 0.80 && ink < 0.25 && grad < 0.027) continue;
      if (ink < 0.39 && grad < 0.037 && Math.abs(foto[i] - grob[i]) < 0.022) schwelle += 0.065;
      mask[i] = ink >= schwelle ? 2 : 1;
      if (mask[i] === 2) stark.push(i);
    }
    for (var k = 0; k < stark.length; k++) for (var nachbar of NB) {
      var j = stark[k] + nachbar[0] + nachbar[1] * w;
      if (mask[j] === 1) { mask[j] = 2; stark.push(j); }
    }
    mask.fill(0);
    for (var pixel of stark) mask[pixel] = 1;
    var ske = skelett({ w: w, h: h, b: mask }).b, priorisiert = [];
    for (var linie of skelettPfade(ske, w, h)) {
      var laengs = laenge(linie);
      if (laengs < 2.5) continue;
      var s = 0, f = 0;
      for (var p of linie) {
        i = p[1] * w + p[0]; s += 1 - karte[i]; f += motiv[i];
      }
      f /= linie.length; s /= linie.length;
      if (laengs < Math.max(2.5, seite * (0.0054 - 0.0025 * f - 0.002 * s))) continue;
      if (laengs < seite * 0.048 && s < 0.78) {
        // A faint line on a smooth surface often surrounds a fleck. Confirm
        // short branches against the photo across the stroke's own normal.
        var radius = Math.max(1.25, seite * 0.0028);
        var belege = 0, anzahl = 0;
        for (var k = 1; k < linie.length - 1; k++) {
          var p = linie[k], a = linie[Math.max(0, k - 2)], b = linie[Math.min(linie.length - 1, k + 2)];
          var dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy);
          if (!d) continue;
          var l = probe(foto, w, h, p[0] - radius * dy / d, p[1] + radius * dx / d);
          var r = probe(foto, w, h, p[0] + radius * dy / d, p[1] - radius * dx / d);
          var mitte = foto[p[1] * w + p[0]];
          belege += Math.max(Math.abs(l - r), 1.65 * ((l + r) / 2 - mitte));
          anzahl++;
        }
        var bogig = 1 - dist(linie[0], linie[linie.length - 1]) / laengs;
        var kurz = einheit(1 - laengs / (seite * 0.045));
        var schwach = 0.45 + 0.55 * einheit((0.63 - s) * 2.8);
        if (anzahl && belege / anzahl < schwach * (0.035 + 0.095 * kurz + 0.095 * bogig)) continue;
      }
      var fein = linie.map(function (p, k) {
        var a = linie[Math.max(0, k - 1)], b = linie[Math.min(linie.length - 1, k + 1)];
        var dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy);
        if (!d || k === 0 || k === linie.length - 1) return p;
        var nx = -dy / d, ny = dx / d;
        var m = karte[p[1] * w + p[0]];
        var l = probe(karte, w, h, p[0] - nx, p[1] - ny) - m, r = probe(karte, w, h, p[0] + nx, p[1] + ny) - m;
        var t = l + r > 0.02 ? Math.max(-0.42, Math.min(0.42, (l - r) / (2 * (l + r)))) : 0;
        return [p[0] + nx * t, p[1] + ny * t];
      });
      priorisiert.push({ linie: glaetten(fein, 1), wert: laengs * (0.3 + s) * (0.6 + f) });
    }
    priorisiert.sort(function (a, b) { return b.wert - a.wert; });
    var linien = priorisiert.map(function (p) { return p.linie; });
    var tangenten = new WeakMap(), luecke = Math.max(2.4, seite * 0.0026);
    for (var l of linien) {
      var ende = l.length - 1;
      if (dist(l[0], l[ende]) < 1) continue;
      for (var seiteIndex of [0, ende]) {
        var a = l[seiteIndex], b = l[Math.abs(seiteIndex - Math.min(ende, 3))], d = dist(a, b);
        if (d >= 1.8) tangenten.set(a, [(a[0] - b[0]) / d, (a[1] - b[1]) / d]);
      }
    }
    return verbinden(linien, luecke, function (a, b, d) {
      var t = tangenten.get(a), u = tangenten.get(b);
      if (!t || !u || d <= 1) return false;
      var dx = b[0] - a[0], dy = b[1] - a[1];
      if (dx * t[0] + dy * t[1] < d * 0.84 || dx * u[0] + dy * u[1] > -d * 0.84) return false;
      return probe(karte, w, h, a[0] + dx * 0.5, a[1] + dy * 0.5) <= 0.84;
    });
  }

  // Reserve some paper around existing contour ink. At plot size a 0.4 mm
  // nib already covers about 1.5 working pixels at a 1050 px long side.
  function meisterTinte(linien, w, h) {
    var tinte = new Float32Array(w * h);
    for (var l of linien) for (var p of l) tinte[Math.round(p[1]) * w + Math.round(p[0])] = 1;
    return weich(tinte, w, h, Math.max(1, Math.max(w, h) / 550));
  }

  // A line model can outline the gaps in a grille instead of the bright
  // bars themselves. Find the centres of straight bars directly in the photo.
  function meisterHelleGeraden(foto, motiv, w, h, o) {
    var seite = Math.max(w, h);
    var radius = Math.max(1.7, seite * 0.0021), schritt = Math.max(1.4, radius * 0.68);
    var min = Math.max(10, seite * 0.014), max = seite * 0.14;
    var bx = Math.max(4 * radius, w * (o.rand || 0)), by = Math.max(4 * radius, h * (o.rand || 0));
    var belegt = new Uint16Array(foto.length), kandidaten = [], out = [];
    function antwort(x, y, nx, ny) {
      var m = probe(foto, w, h, x, y);
      var l = m - probe(foto, w, h, x - radius * nx, y - radius * ny);
      var r = m - probe(foto, w, h, x + radius * nx, y + radius * ny);
      return Math.min(l, r) + 0.22 * Math.max(l, r);
    }
    function imMotiv(x, y) {
      return x >= bx && x < w - bx && y >= by && y < h - by && probe(motiv, w, h, x, y) >= 0.52;
    }
    var raster = Math.max(1, Math.round(seite / 840));
    for (var y = Math.ceil(by); y < h - by; y += raster) for (var x = Math.ceil(bx); x < w - bx; x += raster) {
      var i = y * w + x, f = foto[i];
      if (motiv[i] < 0.57 || f < 0.19) continue;
      var xx = 2 * f - foto[i - 1] - foto[i + 1], yy = 2 * f - foto[i - w] - foto[i + w];
      if (xx + yy < 0.016) continue;
      var xy = (foto[i - w + 1] + foto[i + w - 1] - foto[i + w + 1] - foto[i - w - 1]) / 4;
      var a = 0.5 * Math.atan2(2 * xy, xx - yy), nx = Math.cos(a), ny = Math.sin(a);
      var m = antwort(x, y, nx, ny);
      if (m < 0.038 || m < antwort(x + nx * 0.77, y + ny * 0.77, nx, ny) ||
          m <= antwort(x - nx * 0.77, y - ny * 0.77, nx, ny)) continue;
      var summe = 0;
      for (var t of [-2, -1, 1, 2]) {
        summe += Math.max(-0.02, antwort(x - t * ny * schritt, y + t * nx * schritt, nx, ny));
      }
      if (summe > 0.077) kandidaten.push({ x: x, y: y, a: a, wert: m + summe });
    }
    kandidaten.sort(function (a, b) { return b.wert - a.wert; });

    function richtungsBit(a) {
      return 1 << ((Math.round(a * 12 / Math.PI) + 12) % 12);
    }
    for (var k of kandidaten) {
      var idx = k.y * w + k.x;
      if (belegt[idx] & richtungsBit(k.a)) continue;
      var beste = null, wert = min * 0.029;
      for (var dreh of [0, -0.085, 0.085, -0.17, 0.17]) {
        var a = k.a + dreh, nx = Math.cos(a), ny = Math.sin(a);
        // Fit the peak across the bar to avoid the drift of a half-pixel
        // seed as the supporting line grows.
        var l = antwort(k.x - nx * 0.6, k.y - ny * 0.6, nx, ny);
        var r = antwort(k.x + nx * 0.6, k.y + ny * 0.6, nx, ny);
        var m = antwort(k.x, k.y, nx, ny);
        var mitte = Math.max(-0.6, Math.min(0.6, 0.3 * (r - l) / Math.max(0.02, 2 * m - l - r)));
        var x = k.x + nx * mitte, y = k.y + ny * mitte, bit = richtungsBit(a);
        var anfang = 0, ende = 0, summe = 0, punkte = 0;
        for (var s of [-1, 1]) {
          var bis = 0;
          for (var t = schritt; t <= max * 0.5; t += schritt) {
            var px = x - s * t * ny, py = y + s * t * nx;
            if (!imMotiv(px, py) || (belegt[Math.round(py) * w + Math.round(px)] & bit)) break;
            var v = antwort(px, py, nx, ny);
            if (v >= 0.024) {
              bis = t; summe += Math.min(v, 0.18); punkte++;
            } else if (t - bis > radius * 1.53) break;
          }
          if (s < 0) anfang = -bis;
          else ende = bis;
        }
        var span = ende - anfang;
        if (span < min || punkte * schritt < 0.76 * span) continue;
        var score = summe * schritt * (punkte * schritt / span);
        if (score > wert) {
          wert = score;
          beste = { x: x, y: y, nx: nx, ny: ny, a: a, anfang: anfang, ende: ende };
        }
      }
      if (!beste) continue;
      var pfad = [], span = beste.ende - beste.anfang, teile = Math.ceil(2 * span / schritt);
      var r = Math.max(1, Math.round(radius * 0.67));
      var bit = richtungsBit(beste.a - 0.26) | richtungsBit(beste.a) | richtungsBit(beste.a + 0.26);
      for (var j = 0; j <= teile; j++) {
        var t = beste.anfang + j * span / teile;
        var px = beste.x - t * beste.ny, py = beste.y + t * beste.nx;
        pfad.push([px, py]);
        for (var dy = -r; dy <= r; dy++) {
          var zeile = (Math.round(py) + dy) * w + Math.round(px) - r;
          for (var dx = 0; dx <= 2 * r; dx++) belegt[zeile + dx] |= bit;
        }
      }
      out.push(pfad);
    }
    return out;
  }

  // Repeated crossings, rather than one long highlight, distinguish an
  // open lattice from folds, hair and individual edges on a facade.
  function meisterGitter(geraden, foto, w, h, bau) {
    var seite = Math.max(w, h);
    var links = [], rechts = [];
    for (var linie of geraden) {
      var dx = linie[linie.length - 1][0] - linie[0][0];
      var dy = linie[linie.length - 1][1] - linie[0][1];
      if (Math.abs(dx * dy) < 0.34 * (dx * dx + dy * dy)) continue;
      (dx * dy < 0 ? links : rechts).push(linie);
    }
    if (links.length < 4 || rechts.length < 4) return null;
    // In a scene with strong masonry edges, small local crossings can
    // be roof texture or window rims. Keep the lattice pass for longer bars.
    if (bau) {
      var lang = function (l) { return dist(l[0], l[l.length - 1]) >= seite * 0.040; };
      if (links.filter(lang).length < 8 || rechts.filter(lang).length < 8) return null;
    }
    // A real bar stays bright across a wider profile. Narrow raised yarn
    // can look straight for a few millimetres, then merge into the next rib.
    var laengeGesamt = 0, gestuetzt = 0;
    var proben = [0.18, 0.34, 0.50, 0.66, 0.82], radius = Math.max(2.8, seite * 0.005);
    for (var linie of links.concat(rechts)) {
      var a = linie[0], b = linie[linie.length - 1], span = dist(a, b);
      var nx = radius * (b[1] - a[1]) / span, ny = -radius * (b[0] - a[0]) / span;
      var kontrast = 0;
      for (var t of proben) {
        var x = a[0] + t * (b[0] - a[0]), y = a[1] + t * (b[1] - a[1]);
        var m = probe(foto, w, h, x, y);
        kontrast += m - Math.max(probe(foto, w, h, x - nx, y - ny), probe(foto, w, h, x + nx, y + ny));
      }
      laengeGesamt += span;
      gestuetzt += span * einheit((kontrast / proben.length - 0.013) * 15);
    }
    if (gestuetzt < 0.565 * laengeGesamt) return null;
    var l = weich(meisterTinte(links, w, h), w, h, seite * 0.034);
    var r = weich(meisterTinte(rechts, w, h), w, h, seite * 0.034);
    return Float32Array.from(l, function (v, i) {
      return einheit((Math.min(v, r[i]) - 0.012) / 0.010);
    });
  }

  // Small directional marks shade curved midtones without spanning the
  // narrower shadow shapes with a full-length hatch.
  function meisterTonstriche(g, form, belegt, w, h, abstand, rand) {
    var seite = Math.max(w, h);
    var raster = Math.max(2, seite / 312, abstand * 0.44);
    var bx = Math.round(rand * w), by = Math.round(rand * h);
    var rnd = zufall(128324), out = [];
    for (var y = raster; y < h - raster; y += raster) for (var x = raster; x < w - raster; x += raster) {
      var px = x + (rnd() - 0.5) * raster * 0.76, py = y + (rnd() - 0.5) * raster * 0.76;
      var d = probe(g, w, h, px, py);
      var auswahl = rnd(), staffel = 0.70 + rnd() * 0.60;
      if (d < 0.040 || auswahl >= d) continue;
      var r = Math.max(1.5, seite * 0.003);
      var nx = probe(form, w, h, px + r, py) - probe(form, w, h, px - r, py);
      var ny = probe(form, w, h, px, py + r) - probe(form, w, h, px, py - r);
      var grad = Math.hypot(nx, ny);
      // In smooth tone keep the mark nearly round. Along a coherent shadow
      // run a short stroke tangent to the form.
      var len = raster * (0.13 + 0.47 * einheit(grad * 24)) * staffel;
      var ux = grad > 0.003 ? -ny / grad : 1, uy = grad > 0.003 ? nx / grad : 0;
      var lx = px - ux * len, ly = py - uy * len, rx = px + ux * len, ry = py + uy * len;
      if (Math.min(lx, rx) < bx || Math.max(lx, rx) >= w - bx || Math.min(ly, ry) < by || Math.max(ly, ry) >= h - by) continue;
      if (Math.min(probe(g, w, h, lx, ly), probe(g, w, h, rx, ry)) < Math.max(0.018, d * 0.28)) continue;
      if (Math.max(probe(belegt, w, h, lx, ly), probe(belegt, w, h, px, py), probe(belegt, w, h, rx, ry)) > 0.11) continue;
      out.push([[lx, ly], [rx, ry]]);
    }
    return out;
  }

  // Fill the dark interior of small isolated features such as eyes or
  // windows. Narrow pen runs preserve openings and photographic catchlights.
  function meisterDunkelkerne(foto, form, umfeld, motiv, tinte, gitter, koernung, w, h, o) {
    var seite = Math.max(w, h);
    var raster = Math.max(1, Math.round(seite / 740));
    var max = Math.max(5, Math.round(seite * 0.019));
    var bx = Math.max(2, Math.round(w * (o.rand || 0)));
    var by = Math.max(2, Math.round(h * (o.rand || 0)));
    var mask = new Uint8Array(foto.length), kerne = [], out = [];
    var nachbarn = [-1, 1, -w, w];
    for (var y = by; y < h - by; y++) for (var x = bx; x < w - bx; x++) {
      var i = y * w + x, f = foto[i];
      if (motiv[i] >= 0.67 && f < 0.32 && form[i] - f >= 0.135 && (!gitter || gitter[i] < 0.17)) mask[i] = 1;
    }
    for (var streng of [false, true]) {
      if (streng) {
        // A shadow can cover the entire local window around a pupil.
        // Segment the darker level independently against the broader tone.
        for (y = by; y < h - by; y++) for (x = bx; x < w - bx; x++) {
          i = y * w + x;
          if (mask[i] === 5) continue;
          f = foto[i];
          var tief = f < 0.17 && form[i] - f >= 0.18;
          var eingefasst = f < 0.13 && umfeld[i] >= 0.23 && 2.1 * f < umfeld[i];
          mask[i] = (tief || eingefasst) && motiv[i] >= 0.67 && (!gitter || gitter[i] < 0.17) ? 1 : 0;
        }
      }
      var hoeheMax = streng ? max * 1.48 : max;
      for (var i = 0; i < mask.length; i++) {
        if (mask[i] !== 1) continue;
        var feld = [i], x0 = w, y0 = h, x1 = 0, y1 = 0, prio = 0, summe = 0;
        mask[i] = 2;
        for (var j = 0; j < feld.length; j++) {
          var k = feld[j], x = k % w, y = Math.floor(k / w);
          x0 = Math.min(x0, x); x1 = Math.max(x1, x);
          y0 = Math.min(y0, y); y1 = Math.max(y1, y);
          var kontrast = (streng ? Math.max(form[k], umfeld[k] - 0.048) : form[k]) - foto[k];
          summe += foto[k];
          prio += kontrast * (1 - (streng ? 0.73 : 1) * einheit(tinte[k] * 2.8));
          for (var offset of nachbarn) {
            var a = k + offset;
            if (mask[a] === 1) { mask[a] = 2; feld.push(a); }
          }
        }
        var breit = x1 - x0 + 1, hoch = y1 - y0 + 1;
        // A deeply dark compact form can extend into a lid or shadow. At a
        // lattice, wider connected shadows tend to merge multiple details.
        var breiteMax = max;
        if (streng) {
          var satt = !gitter && summe < 0.112 * feld.length && prio > 0.078 * feld.length;
          breiteMax *= satt ? 3.8 : 2.26;
        }
        if (koernung && Math.max(breit, hoch) < seite * 0.017 &&
            probe(koernung.umfeld, koernung.w, koernung.h, (x0 + x1) / (2 * koernung.schritt), (y0 + y1) / (2 * koernung.schritt)) > 0.54) {
          continue;
        }
        if (breit <= breiteMax && hoch <= hoeheMax && prio >= 0.045 * feld.length && feld.length >= 5 * raster * raster &&
            feld.length >= (streng ? 0.24 : 0.31) * breit * hoch) {
          for (var index of feld) mask[index] = 5;
          kerne.push({ feld: feld, x0: x0, x1: x1, y0: y0, y1: y1, prio: prio / Math.sqrt(feld.length) });
        }
      }
    }
    kerne.sort(function (a, b) { return b.prio - a.prio; });
    for (var kern of kerne.slice(0, 170)) {
      for (var index of kern.feld) mask[index] = 3;
      for (y = kern.y0 + (kern.y1 - kern.y0) % raster; y <= kern.y1; y += raster) {
        for (x = kern.x0; x <= kern.x1;) {
          var start = x;
          while (x <= kern.x1 && mask[y * w + x] === 3) x++;
          if (x > start) {
            if (x - start >= raster || kern.y1 - kern.y0 < raster) out.push([[start - 0.20, y], [x - 0.80, y]]);
          } else x++;
        }
      }
      for (var index of kern.feld) mask[index] = 4;
    }
    return verbinden(out, raster * 1.62, function (a, b) {
      // Only connect adjacent runs through existing ink.
      var x = Math.round((a[0] + b[0]) / 2), y = Math.round((a[1] + b[1]) / 2);
      return mask[y * w + x] === 4;
    });
  }

  // Repeated bright and dark extrema at the scale of the pen indicate
  // surface grain. A single edge rises in one direction across this window.
  function meisterKoernung(foto, w, h) {
    var seite = Math.max(w, h);
    var schritt = Math.max(1, Math.round(seite / 740));
    var gw = Math.ceil(w / schritt), gh = Math.ceil(h / schritt);
    var hoehen = new Float32Array(gw * gh), tiefen = new Float32Array(hoehen.length);
    var abstand = Math.max(1, Math.round(seite / 1050));
    var achsen = [1, w, w - 1, w + 1];
    for (var y = 2; y < gh - 2; y++) for (var x = 2; x < gw - 2; x++) {
      var i = y * schritt * w + x * schritt;
      var oben = 0, unten = 0, mitte = foto[i];
      for (var a of achsen) {
        var d = a * abstand;
        var links = foto[i - d], rechts = foto[i + d];
        var l = mitte - links, r = mitte - rechts;
        var l2 = mitte - foto[i - 2 * d], r2 = mitte - foto[i + 2 * d];
        oben = Math.max(oben, Math.min(l, r), 0.72 * Math.min(l2, r2));
        unten = Math.max(unten, -Math.max(l, r), -0.72 * Math.max(l2, r2));
      }
      var k = y * gw + x;
      hoehen[k] = einheit((oben - 0.021) * 13);
      tiefen[k] = einheit((unten - 0.021) * 13);
    }
    var radius = Math.max(1, Math.round(Math.max(gw, gh) * 0.017));
    hoehen = weich(hoehen, gw, gh, radius);
    tiefen = weich(tiefen, gw, gh, radius);
    for (var k = 0; k < hoehen.length; k++) hoehen[k] = einheit((Math.min(hoehen[k], tiefen[k]) - 0.085) * 6);
    return { g: hoehen, umfeld: weich(hoehen, gw, gh, radius * 2.4), w: gw, h: gh, schritt: schritt };
  }

  // Texture needs tone. Keep separated folds and other strong edges through
  // a grainy patch if the brightness step persists across the wider profile.
  function meisterGewebelinien(linien, foto, koernung, w, h) {
    var seite = Math.max(w, h), radius = Math.max(2.2, seite * 0.0075);
    var grob = weich(foto, w, h, Math.max(1.5, seite * 0.0032));
    return linien.filter(function (l) {
      var len = laenge(l);
      if (len >= seite * 0.070 || l.length < 3) return true;
      var profil = 0, korn = 0, anzahl = 0;
      var schritt = Math.max(2, Math.floor(l.length / 16));
      for (var k = 1; k < l.length - 1; k += schritt) {
        var p = l[k], a = l[Math.max(0, k - 2)], b = l[Math.min(l.length - 1, k + 2)];
        var dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy);
        if (d < 0.5) continue;
        var nx = radius * dy / d, ny = -radius * dx / d;
        var links = probe(grob, w, h, p[0] - nx, p[1] - ny), rechts = probe(grob, w, h, p[0] + nx, p[1] + ny);
        var mitte = probe(grob, w, h, p[0], p[1]);
        profil += Math.max(Math.abs(links - rechts), 1.10 * Math.min(links - mitte, rechts - mitte));
        korn += probe(koernung.g, koernung.w, koernung.h, p[0] / koernung.schritt, p[1] / koernung.schritt);
        anzahl++;
      }
      var flaeche = einheit((korn / Math.max(1, anzahl) - 0.48) * 2.3);
      if (flaeche <= 0) return true;
      var bogig = 1 - dist(l[0], l[l.length - 1]) / len;
      return profil >= anzahl * flaeche * (0.20 + 0.12 * bogig);
    });
  }

  // Reserve short contour strokes for actual folds and dark features.
  // The wide profile reads past surface grain and keeps a strong one-sided
  // boundary as readily as a dark ridge between lighter sides.
  function meisterKurzlinien(linien, foto, w, h) {
    var seite = Math.max(w, h), radius = Math.max(2.2, seite * 0.006);
    return linien.filter(function (l) {
      var len = laenge(l);
      if (len >= seite * 0.047 || l.length < 3) return true;
      var kontrast = 0, helligkeit = 0, anzahl = 0;
      for (var k = 1; k < l.length - 1; k += 2) {
        var p = l[k], a = l[Math.max(0, k - 2)], b = l[Math.min(l.length - 1, k + 2)];
        var dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy);
        if (d < 0.5) continue;
        var nx = radius * dy / d, ny = -radius * dx / d;
        var links = probe(foto, w, h, p[0] - nx, p[1] - ny), rechts = probe(foto, w, h, p[0] + nx, p[1] + ny);
        var mitte = probe(foto, w, h, p[0], p[1]);
        kontrast += Math.max(Math.abs(links - rechts), 1.5 * ((links + rechts) * 0.5 - mitte));
        helligkeit += mitte;
        anzahl++;
      }
      if (!anzahl || helligkeit > 0.88 * anzahl) return true;
      var bogig = 1 - dist(l[0], l[l.length - 1]) / len;
      var kurz = einheit(1 - len / (seite * 0.047));
      return kontrast >= anzahl * (0.028 + 0.092 * kurz + 0.050 * bogig);
    });
  }

  // Several nearby straight edges in different directions support a
  // structure more reliably than an isolated branch or path through grass.
  function meisterBaukanten(linien, foto, w, h) {
    var rand = [];
    var y = Math.floor(h * 0.035);
    for (var x = 0; x < w; x += Math.max(1, Math.floor(w / 120))) rand.push(foto[y * w + x]);
    rand.sort(function (a, b) { return a - b; });
    var randton = rand[rand.length >> 1];
    if (randton < 0.32 || randton > 0.76) return null;
    var seite = Math.max(w, h);
    var faktor = Math.min(1, 120 / seite);
    var gw = Math.max(1, Math.round(w * faktor)), gh = Math.max(1, Math.round(h * faktor));
    var senkrecht = new Float32Array(gw * gh), quer = new Float32Array(gw * gh);
    for (var l of linien) {
      var a = l[0], b = l[l.length - 1], dx = b[0] - a[0], dy = b[1] - a[1];
      var d = Math.hypot(dx, dy);
      if (d < seite * 0.016 || d < 0.95 * laenge(l)) continue;
      var steile = Math.abs(dy) / d;
      var senk = einheit((steile - 0.945) * 22);
      var qu = einheit((0.94 - steile) * 12);
      var n = Math.ceil(d * faktor * 2), anteil = d * faktor / n;
      for (var j = 0; j < n; j++) {
        var t = (j + 0.5) / n;
        var x = Math.round((a[0] + dx * t + 0.5) * gw / w - 0.5);
        var y = Math.round((a[1] + dy * t + 0.5) * gh / h - 0.5);
        if (x < 0 || x >= gw || y < 0 || y >= gh) continue;
        var i = y * gw + x;
        senkrecht[i] += senk * anteil;
        quer[i] += qu * anteil;
      }
    }
    senkrecht = weich(senkrecht, gw, gh, 3);
    quer = weich(quer, gw, gh, 3);
    var feld = new Float32Array(gw * gh), stark = 0;
    for (var i = 0; i < feld.length; i++) {
      var wert = Math.sqrt(senkrecht[i] * quer[i]);
      feld[i] = einheit((wert - 0.036) * 9.5);
      if (wert >= 0.09) stark++;
    }
    if (stark < feld.length * 0.075) return null;
    // Smooth only the connected structural patches. A stray bright roof
    // or a clump of branches contributes to the environmental tone.
    var b = Uint8Array.from(feld, function (v) { return v >= 0.52 ? 1 : 0; });
    var zusammen = entflecken({ b: b, w: gw, h: gh }, Math.round(feld.length * 0.034));
    var summe = 0, hoehe = 0;
    for (i = 0; i < feld.length; i++) {
      feld[i] *= zusammen.b[i];
      summe += feld[i];
      hoehe += feld[i] * (Math.floor(i / gw) + 0.5);
    }
    if (summe < feld.length * 0.025) return null;
    return { g: weich(feld, gw, gh, 2), w: gw, h: gh, mitte: hoehe / (summe * gh) };
  }

  function meisterzeichnung(quelle, ton, w, h, o) {
    var seite = Math.max(w, h);
    var abstand = Math.max(seite / 255, (o.abstand || 6.6) * seite / (o.detail || seite));
    var glatt = kantenSchonend(quelle, w, h, Math.max(1, seite / 510));
    var motiv = zeichengewicht(glatt, w, h);
    var maske = graufeld(o.maske, w, h), karte = graufeld(o.linienkarte, w, h);
    var fokus = maske ? null : meisterFokus(glatt, w, h);
    var randabstand = fokus ? meisterRandabstand(glatt, fokus.lokal, w, h) : null;
    var vordergrund = maske ? weich(maske, w, h, Math.max(1, seite / 550)) :
      Float32Array.from(motiv, function (v, i) {
        if (!randabstand) return einheit(v * (0.69 + 0.31 * einheit(fokus.umfeld[i] * 5)) + 0.15 * einheit((v - 0.49) * 2.4));
        var x = i % w, y = Math.floor(i / w);
        var ab = probe(randabstand.g, randabstand.w, randabstand.h,
          (x + 0.5) * randabstand.w / w - 0.5, (y + 0.5) * randabstand.h / h - 0.5);
        var getrennt = Math.max(einheit((ab - 0.14) * 3.4), einheit(fokus.umfeld[i] * 4.2));
        return einheit(v * (0.41 + 0.59 * getrennt) + 0.15 * getrennt * einheit((v - 0.49) * 2.4));
      });
    var radiusUmfeld = Math.max(3, seite / 22);
    var umfeld = maske ? weich(maske, w, h, radiusUmfeld) : null;
    var randLicht = 0;
    if (maske) {
      // The top border supplies the tone of a studio backdrop or tabletop
      // when the saliency map omits adjacent clothing and cast shadows.
      var randProben = [];
      var randY = Math.floor(h * 0.035);
      for (var x = 0; x < w; x += Math.max(1, Math.floor(w / 120))) {
        var i = randY * w + x;
        if (vordergrund[i] < 0.24) randProben.push(glatt[i]);
      }
      randProben.sort(function (a, b) { return a - b; });
      if (randProben.length >= 8) {
        var n = randProben.length;
        if (randProben[Math.floor(n * 0.78)] - randProben[Math.floor(n * 0.22)] < 0.17) randLicht = randProben[Math.floor(n / 2)];
      }
    }
    var umfeldLicht = maske ? weich(Float32Array.from(vordergrund, function (v, i) {
      return v * einheit((glatt[i] - 0.55) * 2.2);
    }), w, h, radiusUmfeld) : null;
    var kanten = karte ? meisterKartenlinien(karte, glatt, ton, vordergrund, w, h, o) : [];
    if (kanten.length) {
      // Straight edges can survive in the photo where the line model misses a
      // beam or an architectural detail. Leave nearby model strokes alone.
      var vorlage = meisterTinte(kanten, w, h);
      var ergaenzung = fotoKanten(glatt, w, h, o, false, false, vordergrund).filter(function (l) {
        var strecke = dist(l[0], l[l.length - 1]);
        if (strecke < Math.max(6, seite * 0.009) || strecke < 0.94 * laenge(l)) return false;
        var frei = 0;
        for (var p of l) {
          var i = Math.round(p[1]) * w + Math.round(p[0]);
          if (vordergrund[i] >= 0.50 && vorlage[i] < 0.055) frei++;
        }
        return frei >= 0.84 * l.length;
      });
      kanten = kanten.concat(ergaenzung);
    } else {
      kanten = fotoKanten(glatt, w, h, o, false, false, vordergrund);
      if (fokus) kanten = kanten.filter(function (l) {
        var belegt = 0;
        for (var p of l) {
          var i = Math.round(p[1]) * w + Math.round(p[0]);
          belegt += Math.max(einheit((vordergrund[i] - 0.28) * 2.6), einheit(fokus.lokal[i] * 3.0));
        }
        return belegt >= 0.37 * l.length;
      });
    }
    kanten = meisterKurzlinien(kanten, glatt, w, h);
    var geraden = meisterHelleGeraden(glatt, vordergrund, w, h, o);
    var bau = meisterBaukanten(kanten.concat(geraden), glatt, w, h);
    var gitter = meisterGitter(geraden, glatt, w, h, bau);
    if (gitter) {
      bau = null;
      geraden = geraden.filter(function (l) {
        var p = l[Math.floor(l.length / 2)];
        return probe(gitter, w, h, p[0], p[1]) >= 0.23;
      });
      var geradenTinte = meisterTinte(geraden, w, h);
      kanten = kanten.filter(function (l) {
        var nah = 0, imGitter = 0;
        for (var p of l) {
          if (probe(geradenTinte, w, h, p[0], p[1]) > 0.07) nah++;
          if (probe(gitter, w, h, p[0], p[1]) > 0.32 && probe(vordergrund, w, h, p[0], p[1]) > 0.70) imGitter++;
        }
        var strecke = dist(l[0], l[l.length - 1]);
        return nah < 0.65 * l.length && (imGitter < 0.77 * l.length || strecke >= 0.93 * laenge(l));
      }).concat(geraden);
    }
    if (bau) {
      // Keep structural contours and confidently masked details. Detached
      // texture may contribute a quiet tone without tracing every fragment.
      kanten = kanten.filter(function (l) {
        var gut = 0;
        var len = laenge(l), gerade = dist(l[0], l[l.length - 1]);
        var ausserhalb = gerade >= seite * 0.024 && gerade >= len * 0.96 ? 0.13 : 0.37;
        for (var p of l) {
          var x = p[0], y = p[1];
          var b = probe(bau.g, bau.w, bau.h, (x + 0.5) * bau.w / w - 0.5, (y + 0.5) * bau.h / h - 0.5);
          var m = maske ? einheit((probe(vordergrund, w, h, x, y) - 0.21) * 2.8) : 0;
          gut += Math.max(b, m);
        }
        return gut / l.length >= ausserhalb;
      });
    }
    var koernung = bau || gitter ? null : meisterKoernung(quelle, w, h);
    if (koernung) kanten = meisterGewebelinien(kanten, glatt, koernung, w, h);
    // Dense photo textures can otherwise spend most of the plot on lifts.
    // Keep the longer and more salient contours before adding the tone layers,
    // leaving room for pen-up travel optimisation even at 2× smoothing.
    var kantenBudget = 5900;
    if (kanten.length > kantenBudget) {
      kanten = kanten.map(function (l) {
        var summe = 0;
        for (var p of l) summe += probe(vordergrund, w, h, p[0], p[1]);
        return { linie: l, prio: laenge(l) * (0.25 + 0.75 * summe / l.length) };
      }).sort(function (a, b) { return b.prio - a.prio; }).slice(0, kantenBudget).map(function (p) { return p.linie; });
    }
    var tinte = meisterTinte(kanten, w, h);
    var schraffurton = new Float32Array(ton.length), punkte = new Float32Array(ton.length), kritzelton = new Float32Array(ton.length);
    var feinton = new Float32Array(ton.length), verdichtung = new Float32Array(ton.length);
    var weichTon = weich(ton, w, h, o.hweich == null ? 1 : o.hweich);
    var formRadius = Math.max(2, seite * 0.008), form = weich(glatt, w, h, formRadius);
    var schattenanschluss = randLicht >= 0.48 ? meisterSchattenanschluss(form, umfeld, w, h, randLicht) : null;
    var formFein = weich(glatt, w, h, Math.max(1, seite * 0.0025));
    var gitterUmfeld = gitter ? weich(gitter, w, h, seite * 0.016) : null;
    var gitterTextur = gitter ? weich(Float32Array.from(glatt, function (v, i) {
      return Math.abs(v - formFein[i]);
    }), w, h, Math.max(1, seite * 0.0035)) : null;
    var kartenUmfeld = karte ? weich(karte, w, h, formRadius) : null;
    var radiusForm = Math.max(4, seite * 0.021);
    var formUmfeld = weich(form, w, h, radiusForm);
    var formQuadrat = weich(Float32Array.from(form, function (v) { return v * v; }), w, h, radiusForm);
    var kernMotiv = bau ? new Float32Array(ton.length) : vordergrund;
    for (var i = 0; i < ton.length; i++) {
      var d = 1 - weichTon[i];
      var textur = einheit(Math.abs(glatt[i] - form[i]) * 6);
      var gewicht = 0.08 + 0.71 * motiv[i] + 0.14 * textur, hintergrund = 0;
      if (fokus) {
        var fokusGewicht = Math.max(einheit(fokus.umfeld[i] * 6), einheit((vordergrund[i] - 0.32) * 2.4));
        var ort = Math.max(einheit((vordergrund[i] - 0.43) * 3), einheit(fokus.lokal[i] * 5));
        gewicht *= 0.27 + 0.73 * fokusGewicht * (0.32 + 0.68 * ort);
        if (randabstand) {
          var formImFokus = Math.max(einheit((vordergrund[i] - 0.30) * 3.8), einheit(fokus.lokal[i] * 4.5));
          gewicht *= 0.24 + 0.76 * formImFokus;
        }
      }
      if (maske) {
        var aussen = 1 - vordergrund[i], dunkel = einheit((0.43 - form[i]) / 0.37);
        // A soft contribution from the lower foreground keeps dark clothing
        // and contact shadows where the saliency map fades out.
        var unten = einheit((Math.floor(i / w) / h - 0.49) * 3);
        var anschluss = einheit(umfeld[i] * 4) * dunkel * unten;
        var schatten = 0;
        if (schattenanschluss && unten > 0) {
          var x = i % w, y = Math.floor(i / w);
          schatten = unten * einheit((randLicht - form[i] - 0.095) * 4.8) *
            probe(schattenanschluss.g, schattenanschluss.w, schattenanschluss.h,
              (x + 0.5) * schattenanschluss.w / w - 0.5, (y + 0.5) * schattenanschluss.h / h - 0.5);
        }
        gewicht = 0.065 + 0.20 * umfeld[i] + 0.63 * vordergrund[i] +
          aussen * (0.19 * textur + Math.max(0.28 * anschluss, 0.57 * schatten));
        hintergrund = 0.24 * aussen * Math.sqrt(einheit(umfeldLicht[i])) * dunkel * (1 - unten);
      }
      // The photo tone opens up low-key shots. Its local enhancement is useful
      // at edges, but broad strokes also need the smoother original exposure.
      var innen = einheit((vordergrund[i] - 0.48) * 2.5);
      var fotoAnteil = 0.28 + 0.20 * innen;
      var tiefe = d * (1 - fotoAnteil) + (1 - form[i]) * fotoAnteil;
      // Flat sky and wall tones at the edge of a lattice are often
      // dragged into the subject by a soft mask. Use the local photo texture
      // to avoid hatching those gaps and areas around the structure.
      var struktur = gitterUmfeld ? 1 - einheit(gitterUmfeld[i] * 2.4) *
        (1 - einheit((gitterTextur[i] - 0.010) * 46)) : 1;
      var gewichtet = Math.pow(tiefe, 1.52) * gewicht * (0.28 + 0.72 * struktur);
      // A low-frequency darkening inside the subject is a form shadow. Blend
      // it into the lighter tones where the global exposure loses small forms.
      var streuung = Math.sqrt(Math.max(0, formQuadrat[i] - formUmfeld[i] ** 2));
      var formschatten = einheit((formUmfeld[i] + 0.65 * streuung - form[i] - 0.012) * 3);
      var modellierung = 0.23 * formschatten * innen * (1 - 0.72 * tiefe);
      // A finer scale retains the shade beneath an eyelid or on a small
      // cheek where the broad form would average it together with the light.
      var feinschatten = einheit((form[i] + 0.32 * streuung - formFein[i] - 0.009) * 7.5);
      var fotolicht = einheit((glatt[i] - form[i] - 0.023) * 7), licht = fotolicht;
      if (kartenUmfeld) {
        // A white opening in the line map can be an iris or a narrow strip
        // between two shaded folds even when its photo tone is a midtone.
        var oeffnung = einheit((karte[i] - kartenUmfeld[i] - 0.035) * 8);
        licht = Math.max(licht, oeffnung * vordergrund[i] * (1 - 0.47 * gewichtet));
      }
      var rasterung = gitter ? gitter[i] * vordergrund[i] : 0;
      var platz = (1 - einheit(tinte[i] * 3.6)) * (1 - 0.77 * licht) * (1 - 0.90 * rasterung);
      var kraeusel = Math.max(0, gewichtet - 0.43) * einheit((textur - 0.07) * 3) * platz;
      // Hatching carries the continuous tone. Points soften its approach in
      // midtones, and a little scribble ink belongs to textured deep shadows.
      var strichton = gewichtet * (0.20 + 0.80 * platz) * (1 - 0.75 * rasterung);
      // Dark masses need a continuous tone base even where linework is
      // already present. A reserve for highlights keeps the eye glints open.
      var schattenFokus = Math.max(einheit((vordergrund[i] - 0.42) / 0.44),
        maske ? einheit((gewicht - 0.37) / 0.43) : 0);
      var schattentiefe = einheit((0.48 - form[i]) / 0.37);
      // White areas of a line map also occur inside unlit hair and cloth.
      // Let the photograph decide which of them are highlights in a shadow.
      var lichtreserve = Math.max(fotolicht, 0.27 * licht);
      var umgebung = 0, tieferSchatten = 1, boden = 0;
      if (bau) {
        var x = i % w, bauY = Math.floor(i / w);
        var b = probe(bau.g, bau.w, bau.h, (x + 0.5) * bau.w / w - 0.5, (bauY + 0.5) * bau.h / h - 0.5);
        var sicher = maske ? einheit((vordergrund[i] - 0.29) * 2.6) : 0;
        var strukturBelegt = einheit((b - 0.10) * 1.65);
        var motivton = Math.max(sicher, strukturBelegt);
        umgebung = 1 - motivton;
        tieferSchatten = Math.max(sicher, strukturBelegt * einheit((form[i] - 0.10) * 4));
        kernMotiv[i] = vordergrund[i] * (0.25 + 0.75 * einheit(motivton * 1.55));
        boden = einheit((bauY / h - bau.mitte + 0.22) * 2.65);
      }
      if (koernung) {
        var tx = i % w / koernung.schritt, ty = Math.floor(i / w) / koernung.schritt;
        var korn = probe(koernung.g, koernung.w, koernung.h, tx, ty);
        var textil = probe(koernung.umfeld, koernung.w, koernung.h, tx, ty);
        var gewebe = einheit((0.64 * korn + 0.36 * textil - 0.45) * 2.6) * einheit((0.63 - form[i]) * 4.1);
        var deckung = (1 - form[i]) * (0.49 + 0.15 * vordergrund[i]);
        strichton += gewebe * (1 - 0.52 * licht) * (deckung - strichton);
        kraeusel *= 1 - 0.9 * gewebe;
        // Dark folds interrupt the grain inside a piece of fabric. The
        // surrounding texture still supports the shadow across the fold.
        var stoffschatten = einheit((textil - 0.46) * 3.1) * einheit((0.39 - form[i]) * 4.8);
        schattenFokus = Math.max(schattenFokus, 0.75 * stoffschatten);
      }
      var schattenkern = schattentiefe * schattenFokus * struktur * (1 - 0.93 * rasterung) * (1 - 0.87 * lichtreserve);
      var dunkelton = 0.98 * schattenkern * (0.14 + 0.86 * tieferSchatten) * (1 - 0.13 * einheit(tinte[i] * 3.6));
      if (bau) {
        // Dark terrain below the architectural detail supports the motif.
        // Leave more paper around disconnected edges higher in the frame.
        var ruhigerTon = 0.245 * einheit((0.39 - form[i]) / 0.32) * (0.36 + 0.64 * boden);
        strichton += umgebung * (ruhigerTon - strichton);
        modellierung *= 1 - umgebung;
        kraeusel *= 1 - umgebung;
        gewichtet *= 1 - umgebung * (0.82 - 0.24 * boden);
        innen *= 1 - 0.9 * umgebung;
      }
      verdichtung[i] = (schattenkern * tieferSchatten) ** 1.65;
      schraffurton[i] = 1 - einheit(Math.max(strichton, dunkelton) + modellierung * platz * 1.6 - 0.48 * kraeusel);
      punkte[i] = 1 - einheit((2.5 * Math.max(0, gewichtet - 0.075) * Math.max(0, 0.66 - gewichtet) + 1.25 * modellierung + hintergrund) * platz);
      kritzelton[i] = 1 - einheit(kraeusel * 1.25);
      var mittelton = einheit((0.79 - formFein[i]) / 0.37) * einheit((formFein[i] - 0.15) / 0.27);
      var ruhig = (1 - 0.92 * textur) * (1 - rasterung) * struktur;
      if (fokus && gitterUmfeld) {
        // A broad tone field can spill across an open structure into the
        // sky. Short accents there need local detail or strong foreground.
        var belegtForm = Math.max(einheit(fokus.lokal[i] * 5 + fokus.umfeld[i] * 3.2),
          einheit((vordergrund[i] - 0.66) * 3.5));
        ruhig *= 0.19 + 0.81 * belegtForm;
      }
      feinton[i] = innen * ruhig * (1 - 0.85 * licht) *
        (mittelton ** 1.7 * (0.75 + 0.76 * feinschatten) * (1 - gewichtet) ** 2 + modellierung);
    }
    var rr = Math.max(0, Math.min(0.4, o.rand || 0));
    if (rr) {
      bildrandWeiss(schraffurton, w, h, rr);
      bildrandWeiss(punkte, w, h, rr);
      bildrandWeiss(kritzelton, w, h, rr);
    }
    var schraffur = fotoSchraffur(schraffurton, w, h, Object.assign({}, o, {
      abstand: abstand, dunkel: o.dunkel == null ? 0.73 : Math.min(0.94, o.dunkel + 0.10),
      kreuz: false, dreh: o.kreuz ? 28 : o.dreh,
      fmax: seite * 0.047, fmin: Math.max(5, seite * 0.0066)
    }), false, form, verdichtung).filter(function (l) {
      var p = l[Math.floor(l.length / 2)];
      return l.length >= 12 || probe(vordergrund, w, h, p[0], p[1]) >= 0.71;
    });
    var kritzel = fotoKritzel(kritzelton, w, h, { ink: 0.68, kedge: 0, kgamma: 1.45, kspread: 32, kthr: 0.10 });
    var stippen = fotoPunkte(punkte, w, h, { wabstand: abstand * 1.42, punktgroesse: 0.055, wweiss: 0.039 }, []);
    var dunkelkerne = meisterDunkelkerne(glatt, form, formUmfeld, kernMotiv, tinte, gitter, koernung, w, h, o);
    var belegt = meisterTinte(kanten.concat(dunkelkerne, schraffur, kritzel, stippen), w, h);
    var tonstriche = meisterTonstriche(feinton, formFein, belegt, w, h, abstand, rr);
    var alle = kanten.concat(dunkelkerne, schraffur, kritzel, stippen, tonstriche);
    return o.linienkarte ? alle : meisterStreuner(alle, w, h);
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

  function bildrandWeiss(g, w, h, frac) {
    var bx = Math.round(frac * w), by = Math.round(frac * h);
    for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
      if (x < bx || x >= w - bx || y < by || y >= h - by) g[y * w + x] = 1;
    }
  }

  function linienPlus1(img, o) {
    o = o || {};
    var w = img.w, h = img.h, g = new Float32Array(img.g), i, arten = o.arten && o.arten.length ? o.arten : ["kontur"];
    if (o.invert) for (i = 0; i < g.length; i++) g[i] = 1 - g[i];
    var rr = Math.max(0, Math.min(0.4, o.rand || 0));
    var quelle = g;
    if (o.fototon) g = fotoTon(quelle, w, h, o);
    if (rr > 0) bildrandWeiss(g, w, h, rr);
    if (o.lokal && !o.fototon) {
      var bg = weich(g, w, h, Math.max(2, Math.round(o.lokal * Math.max(w, h))));
      for (i = 0; i < g.length; i++) g[i] = Math.max(0, Math.min(1, 1 - Math.max(0, bg[i] - g[i]) * (o.kontrast || 2.2)));
    }
    if (o.auto && !o.fototon) kontrastAuto(g);
    if (o.tonk) {
      if (o.fototon) {
        quelle = new Float32Array(quelle);
        fotoKontrast(g, o.tonk);
        fotoKontrast(quelle, o.tonk);
      } else tonKontrast(g, o.tonk);
    }
    if (o.rahmen) {
      g = rahmenWeg(g, w, h, o.rahmen, 0.5);
      if (o.fototon) quelle = rahmenWeg(quelle, w, h, o.rahmen, 0.5);
    }
    var vorlage = o.fototon && arten.length === 1 && arten[0] === "xdog" && linienvorlage(quelle, w, h);
    if (vorlage && rr > 0) bildrandWeiss(quelle, w, h, rr);
    var mittellinie = arten.indexOf("mittellinie") >= 0, kontur = arten.indexOf("kontur") >= 0, roh = [];
    var wl, s;
    if (mittellinie || kontur || vorlage) {
      wl = weich(vorlage ? quelle : g, w, h, o.weich == null ? 1 : o.weich);
      s = o.schwelle == null ? otsu(wl) : o.schwelle;
    }
    if (mittellinie || vorlage) {
      var m = entflecken(dunkel({ w: w, h: h, g: wl }, s), o.fleck == null ? 0 : o.fleck);
      roh = roh.concat(pixel_zu_linien(skelett(m)).map(function (l) { return glaetten(l, o.rund == null ? 0 : o.rund); }));
    }
    if (kontur) {
      var kk = konturen(wl, w, h, s), fl = o.fleck || 0;
      roh = roh.concat(kk.filter(function (l) { return l.length >= 4 && laenge(l) >= Math.max(3, fl / 2); }));
    }
    if (!vorlage && o.fototon && arten.indexOf("xdog") >= 0) roh = roh.concat(fotoKanten(quelle, w, h, o, false));
    else if (!vorlage && arten.indexOf("xdog") >= 0) {
      (o.xmulti ? [1, 2, 3] : [o.xsig == null ? 1 : o.xsig]).forEach(function (sg, ix) {
        var xm = entflecken(xdogMaske(g, w, h, sg, ix === 0 ? (o.xeps == null ? 0 : o.xeps) : (o.xeps == null ? 0 : o.xeps) * 0.6), o.fleck == null ? 0 : o.fleck);
        roh = roh.concat(pixel_zu_linien(skelett(xm)).map(function (l) { return glaetten(l, o.rund == null ? 0 : o.rund); }));
      });
    }
    if (o.fototon && o.auto && arten.some(function (a) { return a === "wellen" || a === "spirale" || a === "kreuzstich"; })) {
      roh = roh.concat(fotoKanten(quelle, w, h, o, true));
    }
    if (arten.indexOf("meister") >= 0) roh = roh.concat(meisterzeichnung(quelle, g, w, h, o));
    if (arten.indexOf("kritzel") >= 0) roh = roh.concat(o.fototon ? fotoKritzel(g, w, h, o, quelle) : kritzel(g, w, h, o));
    if (arten.indexOf("wellen") >= 0) roh = roh.concat(o.fototon ? fotoWellen(g, w, h, o, false) : wellen(g, w, h, o));
    if (arten.indexOf("spirale") >= 0) roh = roh.concat(o.fototon ? fotoWellen(g, w, h, o, true) : spirale(g, w, h, o));
    if (arten.indexOf("punkte") >= 0) {
      roh = roh.concat(o.fototon ? fotoPunkte(g, w, h, o, o.auto ? fotoKanten(quelle, w, h, o, true, true) : []) : punkte(g, w, h, o));
    }
    if (arten.indexOf("kreuzstich") >= 0) roh = roh.concat(o.fototon ? fotoKreuzstich(g, w, h, o) : kreuzstich(g, w, h, o));
    if (arten.indexOf("fluss") >= 0) roh = roh.concat(o.fototon ? fotoSchraffur(g, w, h, o, true) : fluss(g, w, h, o));
    if (arten.indexOf("schraffur") >= 0) {
      var hg = weich(g, w, h, o.hweich == null ? 1 : o.hweich);
      roh = roh.concat(o.fototon ? fotoSchraffur(hg, w, h, o) : schraffur2(hg, w, h, o));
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
