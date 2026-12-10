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
    vereinfachen: vereinfachen, schraffur: schraffur, platzieren: platzieren, reihenfolge: reihenfolge, pruefen: pruefen, linien: linien, gcode: gcode };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Png2Plot = api;
})(this);
