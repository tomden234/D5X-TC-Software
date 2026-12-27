// D5XSlicer (DTC) - line type "Meisterzeichnung" of the tab "Zeichnen": crisp single contours and thin dark
// details, then form-following engraving lines. A pen raster feeds back missing contours and tone errors.
// License: AGPL-3.0.
// Optional inputs o.maske (subject = bright) and o.linienkarte (line art, dark = line), Float32Array w*h in 0..1 or 0..255.
(function (wurzel) {
  "use strict";

  function klemme(v) { return v < 0 ? 0 : v > 1 ? 1 : v; }

  // separable Gaussian blur, borders repeated
  function gauss(src, w, h, s) {
    var r = Math.max(1, Math.ceil(2.5 * s)), k = new Float32Array(2 * r + 1), sum = 0, i, x, y, v;
    for (i = -r; i <= r; i++) sum += k[i + r] = Math.exp(-i * i / (2 * s * s));
    for (i = 0; i < k.length; i++) k[i] /= sum;
    var a = new Float32Array(w * h), b = new Float32Array(w * h);
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) {
      var row = y * w;
      v = 0;
      if (x >= r && x < w - r) {
        for (i = 0; i < k.length; i++) v += k[i] * src[row + x - r + i];
      } else {
        for (i = 0; i < k.length; i++) v += k[i] * src[row + Math.min(w - 1, Math.max(0, x - r + i))];
      }
      a[row + x] = v;
    }
    for (y = 0; y < h; y++) for (i = -r; i <= r; i++) {
      var q = Math.min(h - 1, Math.max(0, y + i)) * w, f = k[i + r];
      for (x = 0; x < w; x++) b[y * w + x] += f * a[q + x];
    }
    return b;
  }

  // Running box mean with repeated borders. The vertical sums advance a row at
  // a time so both passes read and write contiguous image pixels.
  function mittel(src, w, h, r) {
    var a = new Float32Array(w * h), b = new Float32Array(w * h);
    var spalten = new Float64Array(w), x, y;
    for (y = 0; y < h; y++) {
      var zeile = y * w, s = 0;
      for (x = -r; x <= r; x++) s += src[zeile + Math.min(w - 1, Math.max(0, x))];
      for (x = 0; x < w; x++) {
        a[zeile + x] = s / (2 * r + 1);
        s += src[zeile + Math.min(w - 1, x + r + 1)] - src[zeile + Math.max(0, x - r)];
      }
    }
    for (y = -r; y <= r; y++) {
      var erste = Math.min(h - 1, Math.max(0, y)) * w;
      for (x = 0; x < w; x++) spalten[x] += a[erste + x];
    }
    for (y = 0; y < h; y++) {
      var raus = Math.max(0, y - r) * w, rein = Math.min(h - 1, y + r + 1) * w;
      for (x = 0; x < w; x++) {
        b[y * w + x] = spalten[x] / (2 * r + 1);
        spalten[x] += a[rein + x] - a[raus + x];
      }
    }
    return b;
  }

  function perzentil(a, p) {
    var H = new Uint32Array(1001), i, s = 0;
    for (i = 0; i < a.length; i++) H[Math.round(klemme(a[i]) * 1000)]++;
    for (i = 0; i <= 1000; i++) { s += H[i]; if (s >= p * a.length) return i / 1000; }
    return 1;
  }

  function karte(k, n) {
    if (k && k.g) k = k.g;
    if (!k || k.length !== n) return null;
    var max = 0, i; for (i = 0; i < n; i++) if (k[i] > max) max = k[i];
    var r = new Float32Array(n); for (i = 0; i < n; i++) r[i] = max > 1.5 ? k[i] / 255 : k[i];
    return r;
  }

  // Sobel gradient
  function gradient(g, w, h) {
    var gx = new Float32Array(w * h), gy = new Float32Array(w * h), m = new Float32Array(w * h);
    for (var y = 1; y < h - 1; y++) for (var x = 1; x < w - 1; x++) {
      var i = y * w + x;
      gx[i] = (g[i - w + 1] + 2 * g[i + 1] + g[i + w + 1] - g[i - w - 1] - 2 * g[i - 1] - g[i + w - 1]) / 8;
      gy[i] = (g[i + w - 1] + 2 * g[i + w] + g[i + w + 1] - g[i - w - 1] - 2 * g[i - w] - g[i - w + 1]) / 8;
      m[i] = Math.hypot(gx[i], gy[i]);
    }
    return { x: gx, y: gy, m: m };
  }

  // Non maximum suppression of a response along the normals (nx, ny), then hysteresis. Returns chains of sub pixel
  // points with their mean response.
  function grate(R, nx, ny, w, h, tief, hoch, bruecke) {
    var n = w * h, px = new Float32Array(n), py = new Float32Array(n), da = new Uint8Array(n), x, y, i;
    function probe(fx, fy) {
      var x0 = Math.floor(fx), y0 = Math.floor(fy), ax = fx - x0, ay = fy - y0, p = y0 * w + x0;
      return (R[p] * (1 - ax) + R[p + 1] * ax) * (1 - ay) + (R[p + w] * (1 - ax) + R[p + w + 1] * ax) * ay;
    }
    for (y = 2; y < h - 2; y++) for (x = 2; x < w - 2; x++) {
      i = y * w + x;
      var v = R[i]; if (v < tief[i]) continue;
      var a = probe(x + nx[i], y + ny[i]), b = probe(x - nx[i], y - ny[i]);
      if (v < a || v <= b) continue;
      var d = a - 2 * v + b, t = d < 0 ? Math.max(-0.5, Math.min(0.5, 0.5 * (b - a) / d)) : 0;
      da[i] = 1; px[i] = x + t * nx[i]; py[i] = y + t * ny[i];
    }
    var gesehen = new Uint8Array(n), ketten = [];
    var nachbarn = [1, w, -1, -w, w + 1, w - 1, -w - 1, -w + 1];
    var spruenge = [];
    if (bruecke) for (var dy = -3; dy <= 3; dy++) for (var dx = -3; dx <= 3; dx++) {
      var d = Math.hypot(dx, dy);
      if (d >= 2 && d <= 3.2) spruenge.push([dx, dy, d]);
    }
    function folge(start, weg) {
      var cur = start, lx = 0, ly = 0;
      for (;;) {
        var best = -1, bs = -1e9, cx = cur % w, cy = (cur / w) | 0;
        for (var k = 0; k < 8; k++) {
          var j = cur + nachbarn[k];
          if (!da[j] || gesehen[j]) continue;
          var dx = j % w - cx, dy = ((j / w) | 0) - cy, l = Math.hypot(dx, dy);
          var s = (lx || ly ? (dx * lx + dy * ly) / l : 0) - 0.2 * l;
          if (s > bs) { bs = s; best = j; }
        }
        // A faint ridge can miss a pixel at a turn. Join only across a short gap whose
        // response and tangents agree on both sides.
        if (best < 0 && bruecke && (lx || ly)) {
          var ll = Math.hypot(lx, ly);
          for (var m = 0; m < spruenge.length; m++) {
            var sprung = spruenge[m], sx = sprung[0], sy = sprung[1], dist = sprung[2];
            var end = cur + sx + sy * w;
            if (cx + sx < 2 || cx + sx >= w - 2 || !da[end] || gesehen[end]) continue;
            var gleich = (lx * sx + ly * sy) / (ll * dist);
            if (gleich < 0.87 || Math.abs(nx[end] * sx + ny[end] * sy) > 0.46 * dist) continue;
            var mitte = (cy + Math.round(sy / 2)) * w + cx + Math.round(sx / 2);
            if (R[mitte] < 0.60 * tief[mitte]) continue;
            var nutzen = gleich - 0.13 * dist;
            if (nutzen > bs) { bs = nutzen; best = end; }
          }
        }
        if (best < 0 || (lx || ly) && bs < -0.6) return;
        var ex = best % w - cx, ey = ((best / w) | 0) - cy, el = Math.hypot(ex, ey);
        lx = lx * 0.5 + ex / el * 0.5; ly = ly * 0.5 + ey / el * 0.5;
        // the pixels beside the step belong to the same ridge: no second line next to this one
        for (k = 0; k < 4; k++) { var q = cur + nachbarn[k]; if (q !== best && da[q] && !gesehen[q]) { var qx = q % w - cx, qy = ((q / w) | 0) - cy; if (qx * ex + qy * ey > 0) gesehen[q] = 1; } }
        gesehen[best] = 1; weg.push(best); cur = best;
      }
    }
    var saat = [];
    for (i = 0; i < n; i++) if (da[i] && R[i] >= hoch[i]) saat.push(i);
    saat.sort(function (a, b) { return R[b] / hoch[b] - R[a] / hoch[a] || a - b; });
    saat.forEach(function (s0) {
      if (gesehen[s0]) return;
      gesehen[s0] = 1;
      var vor = [], rueck = [];
      folge(s0, vor); folge(s0, rueck);
      var idx = rueck.reverse().concat([s0], vor), sum = 0;
      var p = idx.map(function (j) { sum += R[j] / hoch[j]; return [px[j], py[j]]; });
      ketten.push({ p: p, staerke: sum / idx.length });
    });
    return ketten;
  }

  // occupied pixels around the lines already drawn
  function Belegung(w, h) {
    var b = new Uint8Array(w * h), scheiben = new Map();
    function scheibe(r) {
      if (!scheiben.has(r)) {
        var muster = [], R = Math.ceil(r);
        for (var dy = -R; dy <= R; dy++) for (var dx = -R; dx <= R; dx++) {
          if (dx * dx + dy * dy <= r * r) muster.push(dx, dy, dy * w + dx);
        }
        scheiben.set(r, muster);
      }
      return scheiben.get(r);
    }
    return {
      frei: function (x, y) { return !b[(y + 0.5 | 0) * w + (x + 0.5 | 0)]; },
      setze: function (p, r) {
        var muster = scheibe(r), R = Math.ceil(r);
        for (var i = 0; i < p.length; i++) {
          var a = p[i], c = p[i + 1] || a, n = Math.max(1, Math.ceil(Math.hypot(c[0] - a[0], c[1] - a[1])));
          for (var t = 0; t < n; t++) {
            var x = Math.round(a[0] + (c[0] - a[0]) * t / n), y = Math.round(a[1] + (c[1] - a[1]) * t / n);
            var mitte = y * w + x;
            if (x >= R && y >= R && x < w - R && y < h - R) {
              for (var k = 2; k < muster.length; k += 3) b[mitte + muster[k]] = 1;
            } else {
              for (k = 0; k < muster.length; k += 3) {
                var px = x + muster[k], py = y + muster[k + 1];
                if (px >= 0 && py >= 0 && px < w && py < h) b[mitte + muster[k + 2]] = 1;
              }
            }
          }
        }
      }
    };
  }

  function laenge(p) { var s = 0; for (var i = 1; i < p.length; i++) s += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); return s; }

  function glatt(p, runden) {
    for (var r = 0; r < runden && p.length > 2; r++) {
      var q = [p[0]];
      for (var i = 1; i < p.length - 1; i++) q.push([(p[i - 1][0] + 2 * p[i][0] + p[i + 1][0]) / 4, (p[i - 1][1] + 2 * p[i][1] + p[i + 1][1]) / 4]);
      q.push(p[p.length - 1]); p = q;
    }
    return p;
  }

  // the same line shifted sideways: two passes of the pen make a heavier contour
  function daneben(p, d) {
    return p.map(function (q, i) {
      var a = p[Math.max(0, i - 3)], b = p[Math.min(p.length - 1, i + 3)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      return [q[0] - (b[1] - a[1]) / l * d, q[1] + (b[0] - a[0]) / l * d];
    });
  }

  // evenly spaced streamlines (Jobard / Lefer) along the field, spacing abstand(i), 0 = leave white
  function stromlinien(w, h, winkel, abstand, belegt, minlen, maxschritte, raster, versatz) {
    var zelle = 16, gw = Math.ceil(w / zelle), gh = Math.ceil(h / zelle), gitter = [], out = [], i;
    for (i = 0; i < gw * gh; i++) gitter.push([]);
    function nah(x, y, d) {
      var cx = (x / zelle) | 0, cy = (y / zelle) | 0, d2 = d * d;
      var r = Math.ceil(d / zelle);
      for (var gy = Math.max(0, cy - r); gy <= Math.min(gh - 1, cy + r); gy++)
        for (var gx = Math.max(0, cx - r); gx <= Math.min(gw - 1, cx + r); gx++) {
          var c = gitter[gy * gw + gx];
          for (var k = 0; k < c.length; k += 2) { var dx = c[k] - x, dy = c[k + 1] - y; if (dx * dx + dy * dy < d2) return true; }
        }
      return false;
    }
    function halbe(x, y, richtung) {
      var p = [], vx = 0, vy = 0, start = winkel[(y | 0) * w + (x | 0)];
      // Vary the ends deterministically so neighbouring strokes do not stop in rows.
      var streuung = ((Math.imul(x | 0, 15731) ^ Math.imul(y | 0, 789221) ^ richtung * 1376312589) >>> 0) % 101;
      var max = maxschritte * (0.70 + streuung / 180);
      for (var s = 0; s < max; s++) {
        var a = winkel[(y + 0.5 | 0) * w + (x + 0.5 | 0)], dx = Math.cos(a), dy = Math.sin(a);
        if (s === 0) { dx *= richtung; dy *= richtung; } else if (dx * vx + dy * vy < 0) { dx = -dx; dy = -dy; }
        if (s && dx * vx + dy * vy < 0.9) break;                        // no hooks
        if (Math.abs(Math.cos(a - start)) < 0.55) break;                // a stroke bends, it does not turn round
        var nx = x + dx * 1.5, ny = y + dy * 1.5;
        if (nx < 1 || ny < 1 || nx > w - 2 || ny > h - 2) break;
        var d = abstand[(ny + 0.5 | 0) * w + (nx + 0.5 | 0)];
        if (!d || !belegt.frei(nx, ny) || nah(nx, ny, d * 0.75)) break;
        x = nx; y = ny; vx = dx; vy = dy; p.push([x, y]);
      }
      return p;
    }
    var saat = [];
    for (var y = versatz ? 3 : 2; y < h - 2; y += raster) for (var x = 2; x < w - 2; x += raster) {
      var d = abstand[y * w + x];
      if (d) saat.push([x, y, d + ((x * 7919 + y * 104729) % 1000) / 4000]);
    }
    saat.sort(function (a, b) { return a[2] - b[2]; });                 // darkest first
    for (i = 0; i < saat.length; i++) {
      var sx = saat[i][0], sy = saat[i][1], dd = abstand[sy * w + sx];
      if (!belegt.frei(sx, sy) || nah(sx, sy, dd)) continue;
      var l = halbe(sx, sy, -1).reverse().concat([[sx, sy]], halbe(sx, sy, 1));
      if ((l.length - 1) * 1.5 < minlen) continue;
      for (var k = 0; k < l.length; k += 2) gitter[((l[k][1] / zelle) | 0) * gw + ((l[k][0] / zelle) | 0)].push(l[k][0], l[k][1]);
      out.push(l);
    }
    return out;
  }

  // round glossy dark spots with lighter sides (irises, shiny buttons): filled with short rows, so the eyes look at you;
  // a catchlight stays white. Spots that come in crowds (cloth, leaves) are grain and stay out.
  function kerne(g, gewicht, w, h, S, stift, belegt) {
    var funde = [], out = [];
    // how much lighter it gets somewhere below a spot (skin under an eye, wrinkles skipped)
    function unten(f, r) {
      var m = 0;
      for (var u = 2; u <= 4; u += 0.25) m = Math.max(m, g[Math.min(h - 1, Math.round(f.y + u * r)) * w + f.x] - f.d);
      return m;
    }
    // the best two spots that lie like a pair of eyes: level, a face apart, similar size, light skin between them
    function paar(l) {
      var best = [], wert = 0;
      for (var i = 0; i < l.length; i++) for (var j = i + 1; j < l.length; j++) {
        var a = l[i], b = l[j], dx = Math.abs(a.x - b.x), dy = Math.abs(a.y - b.y), r = (a.r + b.r) / 2;
        if (dx < 5 * r || dx > 24 * r || dy > 0.3 * dx || Math.max(a.r, b.r) > 2.5 * Math.min(a.r, b.r)) continue;
        var wange = Math.min(unten(a, r), unten(b, r));
        if (wange < 0.2) continue;
        var steg = 0;                                                    // and a lit nose between
        for (var t = 0.25; t <= 0.75; t += 0.05) steg = Math.max(steg, g[Math.round(a.y + t * (b.y - a.y) - r) * w + Math.round(a.x + t * (b.x - a.x))] - (a.d + b.d) / 2);
        if (steg < 0.25) continue;
        var v = (a.wert + b.wert + wange) * (1 - 2 * dy / dx);
        if (v > wert) { wert = v; best = [a, b]; }
      }
      return best;
    }
    // bright pixel with dark all round: a dot of light, not the edge of a bright area
    function insel(x, y, d) {
      var k = Math.max(4, Math.round(5 * S)), dunkel = 0;
      for (var a = 0; a < 8; a++) if (g[(y + Math.round(Math.sin(a * Math.PI / 4) * k)) * w + x + Math.round(Math.cos(a * Math.PI / 4) * k)] < d + 0.22) dunkel++;
      return dunkel >= 7;
    }
    // a catchlight: a few bright pixels well inside a disk that is dark otherwise. Shadows have none, eyes and buttons do.
    function glanz(x, y, r, d) {
      // dark on two opposite sides: a piece of a line or tube, not a spot
      for (var a = 0; a < 8; a++) {
        var ux = Math.round(Math.cos(a * Math.PI / 8) * 2 * r), uy = Math.round(Math.sin(a * Math.PI / 8) * 2 * r), p = (y + uy) * w + x + ux, m = (y - uy) * w + x - ux;
        if (g[p] < d + 0.14 && g[m] < d + 0.14) return false;
      }
      var hell = 0, dunkel = 0, alle = 0;
      for (var dy = -r; dy <= r; dy++) for (var dx = -r; dx <= r; dx++) if (dx * dx + dy * dy <= r * r) {
        var v = g[(y + dy) * w + x + dx]; alle++;
        if (v < d + 0.14) dunkel++; else if (v > d + 0.4 && dx * dx + dy * dy <= 0.5 * r * r && insel(x + dx, y + dy, d)) hell++;
      }
      return hell >= 1 && hell < 0.14 * alle && dunkel > 0.78 * alle;
    }
    [5, 8, 12, 17].forEach(function (grund) {
      var r = Math.max(2, Math.round(grund * S)), innen = mittel(g, w, h, Math.round(r * 0.75)), um = mittel(g, w, h, r * 2);
      for (var y = 2 * r; y < h - 2 * r; y += 2) for (var x = 2 * r; x < w - 2 * r; x += 2) {
        var i = y * w + x, d = innen[i];
        if (d > 0.22 || gewicht[i] < 0.6 || um[i] - d < 0.1) continue;
        // left, right and three places below (above lies the lid): at least four are clearly lighter, edge is sharp
        var e = Math.round(r * 1.5), q = Math.round(r * 1.06), k = Math.round(r * 0.6), qk = Math.round(r * 0.42);
        var aussen = [g[i - e], g[i + e], g[i + e * w], g[i + q * w - q], g[i + q * w + q]];
        var nah = [g[i - k], g[i + k], g[i + k * w], g[i + qk * w - qk], g[i + qk * w + qk]];
        var scharfe = 0, hell = 0;
        for (var t = 0; t < 5; t++) { if (aussen[t] - nah[t] > 0.14) scharfe++; hell += (aussen[t] - d) / 5; }
        if (scharfe >= 3 && hell > 0.18 && (aussen[0] - nah[0] > 0.14 || aussen[1] - nah[1] > 0.14) && aussen[2] - d > 0.14 && glanz(x, y, r, d)) funde.push({ x: x, y: y, r: r, d: d, wert: hell + um[i] - d });
      }
    });
    funde.sort(function (a, b) { return b.wert - a.wert || a.y - b.y || a.x - b.x; });
    var eins = [];
    funde.forEach(function (f) { if (eins.every(function (v) { return Math.hypot(v.x - f.x, v.y - f.y) > 1.5 * (v.r + f.r); })) eins.push(f); });
    var augen = paar(eins);
    if (!augen.length) {
      // A distant dark core can merge with its lid and lose its catchlight in the photo.
      // Compare small local minima with their sides and cheeks before matching a pair.
      var klein = [];
      new Set([2, 3, 4].map(function (r) { return Math.max(2, Math.round(r * S)); })).forEach(function (r) {
        var innen = mittel(g, w, h, Math.max(1, Math.round(r * 0.6)));
        var um = mittel(g, w, h, r * 2), e = Math.round(r * 1.5);
        var rand = Math.max(2 * r, Math.round(8 * S));
        for (var y = rand; y < h - rand; y++) for (var x = rand; x < w - rand; x++) {
          var i = y * w + x, d = innen[i];
          if (d > 0.43 || um[i] - d < 0.145 || gewicht[i] < 0.50 ||
              d > innen[i - 1] || d > innen[i + 1] || d > innen[i - w] || d > innen[i + w]) continue;
          var links = g[i - e] - d, rechts = g[i + e] - d, unten = g[i + e * w] - d;
          if (unten > 0.24 && Math.min(links, rechts) > 0.024 && Math.max(links, rechts) > 0.103) {
            klein.push({ x: x, y: y, r: r, d: d, wert: unten + um[i] - d });
          }
        }
      });
      klein.sort(function (a, b) { return b.wert - a.wert; });
      var einzel = [];
      for (var i = 0; i < klein.length && einzel.length < 96; i++) {
        var f = klein[i];
        if (einzel.every(function (e) { return Math.hypot(e.x - f.x, e.y - f.y) > 1.5 * (e.r + f.r); })) einzel.push(f);
      }
      augen = paar(einzel);
    }
    augen.forEach(function (f) {
      var zurueck = false, pitch = Math.max(1, Math.round(stift * 0.83));
      for (var y = f.y - Math.floor(f.r / pitch) * pitch; y <= f.y + f.r; y += pitch) {
        var halb = Math.sqrt(Math.max(0, f.r * f.r - (y - f.y) * (y - f.y))), lauf = [];
        for (var x = Math.round(f.x - halb); x <= f.x + halb + 1; x++) {
          if (x <= f.x + halb && g[y * w + x] < f.d + 0.14) lauf.push(x);
          else if (lauf.length) {
            if (lauf.length >= 2) { var z = [[lauf[0], y], [lauf[lauf.length - 1], y]]; if (zurueck) z.reverse(); out.push(z); belegt.setze(z, 2); zurueck = !zurueck; }
            lauf = [];
          }
        }
      }
    });
    return out;
  }

  // Rasterize the simplified toolpath with round caps and joins. The half-pixel ramp approximates
  // area coverage at the boundary. Keep each footprint sparse so a trial only touches changed strokes.
  function Stiftraster(w, h) {
    var deckung = new Float32Array(w * h);
    return function (linie, radius) {
      var pixel = [], werte = [], r = radius + 0.5;
      for (var k = 1; k < linie.length; k++) {
        var a = linie[k - 1], b = linie[k], dx = b[0] - a[0], dy = b[1] - a[1];
        var l2 = dx * dx + dy * dy, inv = l2 ? 1 / l2 : 0;
        var y0 = Math.max(0, Math.ceil(Math.min(a[1], b[1]) - r));
        var y1 = Math.min(h - 1, Math.floor(Math.max(a[1], b[1]) + r));
        for (var y = y0; y <= y1; y++) {
          // Limit each row to the portion of the segment that can reach it.
          var t0 = dy ? klemme((y - a[1] - r) / dy) : 0;
          var t1 = dy ? klemme((y - a[1] + r) / dy) : 1;
          var x0 = Math.max(0, Math.ceil(a[0] + Math.min(t0 * dx, t1 * dx) - r));
          var x1 = Math.min(w - 1, Math.floor(a[0] + Math.max(t0 * dx, t1 * dx) + r));
          for (var x = x0; x <= x1; x++) {
            var t = klemme(((x - a[0]) * dx + (y - a[1]) * dy) * inv);
            var ex = x - a[0] - t * dx, ey = y - a[1] - t * dy, d2 = ex * ex + ey * ey;
            if (d2 >= r * r) continue;
            var i = y * w + x, f = Math.min(1, 2 * radius, r - Math.sqrt(d2));
            if (!deckung[i]) pixel.push(i);
            deckung[i] = Math.max(deckung[i], f);
          }
        }
      }
      for (var j = 0; j < pixel.length; j++) { werte.push(deckung[pixel[j]]); deckung[pixel[j]] = 0; }
      return { pixel: Int32Array.from(pixel), werte: Float32Array.from(werte) };
    };
  }

  // Compare paper coverage on two scales. The wide blur sees masses of tone between hatch lines.
  // The narrow one measures ink close to a contour, with some freedom for subpixel alignment.
  function rueckkopplung(w, h, S, radius, ton, kanten, laub, gruppen, nachziehen) {
    var n = w * h, rt = Math.max(2, Math.round(5 * S)), rk = Math.max(1, Math.round(S));
    var tinte = new Float32Array(n), raster = Stiftraster(w, h), striche = [], kosten = 0;
    function schalten(s, an) {
      var richtung = an ? 1 : -1;
      for (var j = 0; j < s.pixel.length; j++) tinte[s.pixel[j]] += richtung * s.werte[j];
      kosten += richtung * s.kosten;
      s.an = an;
    }
    function eintragen(gruppe) {
      gruppe.linien.forEach(function (linie) {
        var s = raster(linie, radius), sum = 0;
        if (!s.pixel.length) return;
        for (var j = 0; j < s.pixel.length; j++) {
          sum += s.werte[j] * (1 + gruppe.unruhe * laub[s.pixel[j]]);
        }
        s.linie = linie;
        s.kosten = gruppe.kosten * sum;
        s.detail = gruppe.detail;
        s.fest = gruppe.fest;
        s.an = false;
        if (gruppe.an) schalten(s, true);
        striche.push(s);
      });
    }
    gruppen.forEach(eintragen);
    function messen() {
      var deckung = new Float32Array(n);
      for (var i = 0; i < n; i++) deckung[i] = klemme(tinte[i]);
      var masse = mittel(mittel(deckung, w, h, rt), w, h, rt), fein = mittel(deckung, w, h, rk);
      var fehler = kosten;
      for (i = 0; i < n; i++) {
        var dt = ton[i] - masse[i], fleck = Math.max(0, masse[i] - 0.59);
        var dk = Math.max(0, 0.66 - fein[i]), k = kanten[i] * 0.63;
        var stau = Math.max(0, fein[i] - (0.65 + 0.16 * kanten[i]));
        fehler += dt * dt + 4 * fleck * fleck + k * dk * dk + 0.7 * stau * stau;
        masse[i] = dt - 4 * fleck;
        fein[i] = k * dk - 0.7 * stau;
      }
      return { fehler: fehler, masse: masse, fein: fein };
    }
    var stand = messen();
    function verbessern(runden, details) {
      var zelle = Math.max(5, Math.round(10 * S)), spalten = Math.ceil(w / zelle);
      for (var runde = 0; runde < runden; runde++) {
        var korrektur = mittel(mittel(stand.masse, w, h, rt), w, h, rt);
        var kontur = mittel(stand.fein, w, h, rk), vorschlaege = [];
        for (var i = 0; i < n; i++) korrektur[i] = 2 * (korrektur[i] + kontur[i]);
        striche.forEach(function (s) {
          if (s.fest || details !== Boolean(s.detail)) return;
          var nutzen = s.an ? s.kosten : -s.kosten;
          for (var j = 0; j < s.pixel.length; j++) {
            var i = s.pixel[j], alt = tinte[i], neu = alt + (s.an ? -s.werte[j] : s.werte[j]);
            nutzen += (klemme(neu) - klemme(alt)) * korrektur[i];
          }
          if (nutzen > 0) vorschlaege.push({ s: s, nutzen: details ? nutzen / Math.sqrt(s.pixel.length) : nutzen });
        });
        if (!vorschlaege.length) break;
        vorschlaege.sort(function (a, b) { return b.nutzen - a.nutzen; });
        if (details) {
          // Locally competing accent strokes are tried one at a time per neighbourhood.
          // This gives short eyelids and similar features a turn after long strokes settle.
          var belegt = new Uint8Array(spalten * Math.ceil(h / zelle));
          vorschlaege = vorschlaege.filter(function (v) {
            var p = v.s.linie[v.s.linie.length >> 1];
            var k = Math.floor(p[1] / zelle) * spalten + Math.floor(p[0] / zelle);
            if (belegt[k]) return false;
            belegt[k] = 1;
            return true;
          });
        }
        var anzahl = vorschlaege.length;
        for (var j = 0; j < anzahl; j++) schalten(vorschlaege[j].s, !vorschlaege[j].s.an);
        var besser = false;
        var toleranz = details ? 0.01 : Math.max(0.01, stand.fehler * 0.00015);
        // Benefits can overlap, so measure the updated raster before retaining the batch.
        for (var versuch = 0; versuch < 3; versuch++) {
          var probe = messen();
          if (probe.fehler < stand.fehler - toleranz) {
            stand = probe; besser = true; break;
          }
          var behalten = versuch < 2 ? Math.floor(anzahl / 2) : 0;
          for (j = behalten; j < anzahl; j++) schalten(vorschlaege[j].s, !vorschlaege[j].s.an);
          anzahl = behalten;
          if (!anzahl) break;
        }
        if (!besser) break;
      }
    }
    function aktiv() {
      return striche.filter(function (s) { return s.an; }).map(function (s) { return s.linie; });
    }
    verbessern(6, false);
    var fehlende = nachziehen(stand.masse, aktiv());
    if (fehlende.length) {
      eintragen({ linien: fehlende, kosten: 0.028, unruhe: 0.7 });
      verbessern(2, false);
    }
    verbessern(2, true);
    return aktiv();
  }

  // grey picture {w, h, g: 0..1} -> polylines in pixels
  function zeichne(img, o) {
    o = o || {};
    var w = img.w, h = img.h, n = w * h, i;
    if (w < 8 || h < 8) return [];
    var S = Math.max(0.6, Math.max(w, h) / 1400);                         // all sizes below are meant for 1400 px
    // A4 with a 10 mm margin, rotated to fit the image. Convert the 0.4 mm pen to image pixels.
    var stift = 0.4 * Math.max(Math.max(w, h) / 277, Math.min(w, h) / 190);
    var roh = new Float32Array(n);
    for (i = 0; i < n; i++) roh[i] = img.g[i];
    if (o.invert) for (i = 0; i < n; i++) roh[i] = 1 - roh[i];
    var lo = perzentil(roh, 0.005), hi = perzentil(roh, 0.995);
    if (hi - lo > 0.15) for (i = 0; i < n; i++) roh[i] = klemme((roh[i] - lo) / (hi - lo));
    var bx = Math.round((o.rand || 0) * w), by = Math.round((o.rand || 0) * h);     // ignored margin = paper
    function imRand(i) { return i % w < bx || i % w >= w - bx || i < by * w || i >= (h - by) * w; }
    if (bx || by) for (i = 0; i < n; i++) if (imRand(i)) roh[i] = 1;
    var tonk = (o.tonk || 0) / 100, detail = o.mdetail == null ? 0.6 : o.mdetail;
    var maske = karte(o.maske, n), linienkarte = karte(o.linienkarte, n);

    var weit = gauss(roh, w, h, 9 * S), klar = new Float32Array(n);        // local contrast for the line search
    for (i = 0; i < n; i++) klar[i] = klemme(roh[i] + 0.7 * (roh[i] - weit[i]));
    var g1 = gauss(klar, w, h, Math.max(0.8, 1.2 * S)), gr = gradient(g1, w, h);
    var rUm = Math.max(4, Math.round(14 * S)), umfeld = mittel(mittel(roh, w, h, rUm), w, h, rUm);
    var kontrast = new Float32Array(n);                                   // local standard deviation
    for (i = 0; i < n; i++) { var dv = g1[i] - umfeld[i]; kontrast[i] = dv * dv; }
    kontrast = mittel(kontrast, w, h, rUm);
    for (i = 0; i < n; i++) kontrast[i] = Math.sqrt(Math.max(0, kontrast[i]));   // the running mean may end a hair below 0

    // where is the subject: sharp places (large local gradient against the local contrast), or the given mask
    var nahbild = gauss(roh, w, h, Math.max(0.8, S));
    var scharf = gradient(nahbild, w, h).m, rW = Math.max(8, Math.round(48 * S));
    for (i = 0; i < n; i++) scharf[i] = Math.min(1, scharf[i] * S / 0.045);
    var gewicht = mittel(mittel(scharf, w, h, rW), w, h, rW);
    var top = Math.max(0.05, perzentil(gewicht, 0.95));
    if (perzentil(gewicht, 1) === 0) gewicht.fill(top);                   // nothing to tell apart (one flat tone)
    for (i = 0; i < n; i++) {
      var xx = (i % w) / w - 0.5, yy = ((i / w) | 0) / h - 0.5;
      gewicht[i] = klemme((gewicht[i] / top - 0.12) / 0.5) * (1 - 0.35 * klemme((Math.hypot(xx, yy) - 0.38) / 0.25));
    }

    // The mask is a prior for the subject. Preserve sharp structures and dark masses outside it.
    if (maske) {
      var motiv = gauss(maske, w, h, 3 * S);
      for (i = 0; i < n; i++) gewicht[i] = Math.max(gewicht[i] * 0.75, motiv[i] * 0.94);
    }

    // Away from the main subject the hatch field and contour selection get quieter.
    var haupt = new Float32Array(n), mitte = new Float32Array(n), sx = 0, sy = 0, sg = 0;
    for (i = 0; i < n; i++) { var g4 = Math.pow(gewicht[i], 4); sx += g4 * (i % w); sy += g4 * ((i / w) | 0); sg += g4; }
    var mx = sg ? (sx / sg + w / 2) / 2 : w / 2, my = sg ? (sy / sg + h / 2) / 2 : h / 2;
    for (i = 0; i < n; i++) {
      var er = Math.hypot(((i % w) - mx) / (0.39 * w), (((i / w) | 0) - my) / (0.5 * h));
      mitte[i] = 1 - klemme((er - 0.75) / 0.45);
      if (motiv) mitte[i] = Math.max(mitte[i], motiv[i]);
      haupt[i] = gewicht[i] * mitte[i];
    }
    var jxx = new Float32Array(n), jyy = new Float32Array(n), jxy = new Float32Array(n);
    for (i = 0; i < n; i++) { jxx[i] = gr.x[i] * gr.x[i]; jyy[i] = gr.y[i] * gr.y[i]; jxy[i] = gr.x[i] * gr.y[i]; }
    // tensor over a wide area: leaves and cloth cancel out, forms keep their direction
    var rT = Math.max(3, Math.round(9 * S));
    var wxx = mittel(mittel(jxx, w, h, rT), w, h, rT), wyy = mittel(mittel(jyy, w, h, rT), w, h, rT), wxy = mittel(mittel(jxy, w, h, rT), w, h, rT);
    var masse = mittel(mittel(roh, w, h, 2 * rUm), w, h, 2 * rUm), laub = new Float32Array(n);
    var kohaerenz = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var energie = Math.max(0, wxx[i] + wyy[i]);
      var ko = klemme(Math.hypot(wxx[i] - wyy[i], 2 * wxy[i]) / (energie + 1e-9));
      kohaerenz[i] = ko;
      var korn = klemme((0.62 - ko) / 0.35) * klemme((kontrast[i] - 0.045) / 0.07);
      // Leave coherent edges and quiet light areas intact, including when pale foliage is nearby.
      laub[i] = korn * Math.max(klemme((0.54 - masse[i]) / 0.16),
        0.67 * klemme((Math.sqrt(energie) * S - 0.010) / 0.024));
    }
    laub = mittel(mittel(laub, w, h, rUm), w, h, rUm);

    var belegt = Belegung(w, h), linien = [], kantenreserve = [], schwer = [], tragend = [];
    var kanten = new Float32Array(n), guide = Stiftraster(w, h), kartenkonturen = [], lichtlinien = [];
    function leitlinie(p, staerke) {
      var f = guide(p, stift * 0.5 + 1.95 * S);
      for (var j = 0; j < f.pixel.length; j++) {
        var k = f.pixel[j];
        kanten[k] = Math.max(kanten[k], f.werte[j] * staerke);
      }
    }
    // lines from one response: strongest first, parts that lie on an earlier line are cut away
    function nimm(ketten, minlen, abstand, ziel, frei, reserve, licht) {
      ketten.forEach(function (k) { k.rang = k.staerke * Math.sqrt(laenge(k.p)); });
      ketten.sort(function (a, b) { return b.rang - a.rang; });
      ketten.forEach(function (k) {
        var stueck = [], p = k.p;
        function fertig() {
          if (stueck.length > 2) {
            var l = laenge(stueck), a = stueck[0], e = stueck[stueck.length - 1];
            var x = Math.round(stueck[stueck.length >> 1][0]), y = Math.round(stueck[stueck.length >> 1][1]), j = y * w + x;
            // short strokes need to be strong and in the subject; in calm background only long clear lines stay
            var fokus = gewicht[j];
            if (reserve) fokus = Math.max(fokus, kohaerenz[j] * klemme((k.staerke - 0.75) / 0.85));
            if (licht) fokus = Math.max(fokus, 0.68 + 0.30 * kohaerenz[j]);
            var soll = minlen * (1 + 3.5 * (1 - fokus) + (licht ? 0.55 : 1.2) * (1 - haupt[j]) + 3.1 * laub[j]) / Math.min(1.8, Math.max(0.7, k.staerke));
            var gerade = Math.hypot(e[0] - a[0], e[1] - a[1]) > 0.995 * l;
            // short crooked scraps are grain (cloth, leaves), not form
            var krumm = l < (40 + 25 * laub[j]) * S &&
              Math.hypot(e[0] - a[0], e[1] - a[1]) < (0.66 + 0.30 * laub[j]) * l &&
              k.staerke < 1.52 + 0.65 * laub[j];
            if (l >= soll && !krumm && !(gerade && gewicht[j] < 0.35)) {
              var fein = glatt(stueck, 3);
              ziel.push(fein); frei.setze(fein, abstand);
              leitlinie(fein, (licht ? 0.88 : reserve ? 0.65 : 0.82) * klemme(k.staerke * 0.75) * (1 - 0.81 * laub[j]));
              if (reserve && l > 46 * S && k.staerke > 1.50 && laub[j] < 0.14) tragend.push(fein);
              if (!reserve && l > 10 * S && haupt[j] > 0.56 && laub[j] < 0.20 && k.staerke > 1.35) {
                // Move a second pass to the darker side of a strong contour. Tone feedback
                // decides whether there is room for it, including on short eye and lip contours.
                var d = Math.max(1.4 * S, 0.68 * stift), links = daneben(fein, d), rechts = daneben(fein, -d);
                var s = 0;
                for (var t = 0; t < fein.length; t += 3) {
                  var u = links[t], v = rechts[t];
                  var ju = Math.min(h - 1, Math.max(0, Math.round(u[1]))) * w + Math.min(w - 1, Math.max(0, Math.round(u[0])));
                  var jv = Math.min(h - 1, Math.max(0, Math.round(v[1]))) * w + Math.min(w - 1, Math.max(0, Math.round(v[0])));
                  s += roh[ju] - roh[jv];
                }
                schwer.push(s < 0 ? links : rechts);
              }
            }
          }
          stueck = [];
        }
        for (var i = 0; i < p.length; i++) { if (frei.frei(p[i][0], p[i][1])) stueck.push(p[i]); else fertig(); }
        fertig();
      });
    }

    // 1) thin dark lines (eyelids, wrinkles, windows, seams): valleys of a difference of Gaussians
    var s0 = Math.max(0.9, 1.4 * S), a = gauss(klar, w, h, s0), b = gauss(klar, w, h, s0 * 2.2);
    var tal = new Float32Array(n), tx = new Float32Array(n), ty = new Float32Array(n);
    for (i = 0; i < n; i++) tal[i] = Math.max(0, b[i] - a[i]);
    // normal of the valley: main direction of the structure tensor
    var fxx = gauss(jxx, w, h, 2.5 * S), fyy = gauss(jyy, w, h, 2.5 * S), fxy = gauss(jxy, w, h, 2.5 * S);
    for (i = 0; i < n; i++) { var th = 0.5 * Math.atan2(2 * fxy[i], fxx[i] - fyy[i]); tx[i] = Math.cos(th); ty[i] = Math.sin(th); }
    var tief = new Float32Array(n), hoch = new Float32Array(n), strenge = 1.5 - detail;
    for (i = 0; i < n; i++) {
      // texture (foliage, tweed) raises the threshold, blurred background too
      var t = ((0.022 + 0.2 * kontrast[i]) * strenge) * (1 + 0.8 * (1 - gewicht[i])) * (1 + 0.2 * (1 - haupt[i])) * (1 + 0.8 * laub[i]);
      hoch[i] = t; tief[i] = t * 0.5;
    }
    nimm(grate(tal, tx, ty, w, h, tief, hoch), 13 * S, Math.max(3.2 * S, stift), linien, belegt, false);

    // 2) contours between areas: gradient ridges
    var nx = new Float32Array(n), ny = new Float32Array(n);
    for (i = 0; i < n; i++) if (gr.m[i] > 0) { nx[i] = gr.x[i] / gr.m[i]; ny[i] = gr.y[i] / gr.m[i]; }
    var rohM = mittel(gr.m, w, h, Math.max(3, Math.round(10 * S)));
    for (i = 0; i < n; i++) {
      var t2 = (0.020 / Math.max(0.6, S) * strenge + 0.95 * rohM[i]) * (1 + 0.8 * (1 - gewicht[i])) * (1 + 0.2 * (1 - haupt[i])) * (1 + 0.7 * laub[i]);
      hoch[i] = t2; tief[i] = t2 * 0.5;
    }
    nimm(grate(gr.m, nx, ny, w, h, tief, hoch), 18 * S, Math.max(4 * S, stift), linien, belegt, false);

    var fuell = kerne(nahbild, gewicht, w, h, S, stift, belegt);
    fuell.forEach(function (l) { leitlinie(l, 0.79); });

    // Reserve: coherent edges that the strict first pass skipped, plus bright strands and
    // wider dark ridges. Exclude the immediate footprint of the main contours.
    var frei = Belegung(w, h);
    linien.concat(fuell).forEach(function (l) { frei.setze(l, Math.max(2.2 * S, stift)); });
    for (i = 0; i < n; i++) {
      hoch[i] = 0.67 * hoch[i]; tief[i] = 0.47 * hoch[i];
    }
    nimm(grate(gr.m, nx, ny, w, h, tief, hoch), 18 * S, Math.max(4.1 * S, stift), kantenreserve, frei, true);

    var breit = gauss(klar, w, h, 5.2 * S);
    var formkante = gradient(breit, w, h);
    // At the scale of a pen stroke, a broken silhouette can be one solid boundary.
    // Suppress soft changes inside a smooth patch and leave room for the original fine edge.
    for (i = 0; i < n; i++) {
      var m = formkante.m[i];
      if (m > 0) { nx[i] = formkante.x[i] / m; ny[i] = formkante.y[i] / m; }
      hoch[i] = (0.018 / S * strenge + 0.27 * rohM[i]) * (1 + 0.75 * laub[i]);
      tief[i] = 0.55 * hoch[i];
    }
    nimm(grate(formkante.m, nx, ny, w, h, tief, hoch, true), 33 * S, Math.max(5.3 * S, 1.8 * stift), kantenreserve, frei, true);
    for (i = 0; i < n; i++) {
      tal[i] = Math.max(0, breit[i] - b[i]);
      var ko = Math.hypot(fxx[i] - fyy[i], 2 * fxy[i]) / (fxx[i] + fyy[i] + 1e-9);
      var hellerFaden = klemme((a[i] - 0.40) / 0.32) * ko;
      hoch[i] = (0.016 + 0.16 * kontrast[i]) * strenge * (1 + 1.3 * laub[i]) * (1 + 0.75 * (1 - ko) - 0.39 * hellerFaden);
      tief[i] = 0.48 * hoch[i];
    }
    nimm(grate(tal, tx, ty, w, h, tief, hoch), 10 * S, Math.max(3.8 * S, stift), kantenreserve, frei, true);

    // Coherent pale crests can survive even where their absolute contrast is low.
    // Trace these separately to avoid switching between adjacent bright and dark strands.
    var lichtFrei = Belegung(w, h);
    linien.forEach(function (l) { lichtFrei.setze(l, Math.max(2.4 * S, 1.10 * stift)); });
    for (i = 0; i < n; i++) {
      var hell = klemme((a[i] - 0.49) / 0.24), hervor = klemme((a[i] - umfeld[i] + 0.01) / 0.13);
      var hellerFaden = hell * (0.45 + 0.55 * hervor) * klemme((kohaerenz[i] - 0.22) / 0.50);
      tal[i] = Math.max(0, Math.max(a[i] - b[i], (b[i] - breit[i]) * 0.81)) * hellerFaden;
      hoch[i] = (0.0065 + 0.081 * kontrast[i]) * strenge * (1 + 1.85 * laub[i]);
      tief[i] = 0.41 * hoch[i];
    }
    nimm(grate(tal, tx, ty, w, h, tief, hoch, true), 13 * S, Math.max(5.1 * S, 1.55 * stift), lichtlinien, lichtFrei, true, true);

    if (linienkarte) {
      // Trace the geometry of the card itself. It often suppresses texture or includes
      // simplified edges, so its directions need not agree with the photograph's tensor.
      var karteWeich = gauss(linienkarte, w, h, Math.max(0.8, S));
      var kg = gradient(karteWeich, w, h);
      for (i = 0; i < n; i++) {
        jxx[i] = kg.x[i] * kg.x[i]; jyy[i] = kg.y[i] * kg.y[i]; jxy[i] = kg.x[i] * kg.y[i];
      }
      var kr = Math.max(1, Math.round(2 * S));
      jxx = mittel(jxx, w, h, kr); jyy = mittel(jyy, w, h, kr); jxy = mittel(jxy, w, h, kr);
      for (i = 0; i < n; i++) {
        var th = 0.5 * Math.atan2(2 * jxy[i], jxx[i] - jyy[i]);
        tx[i] = Math.cos(th); ty[i] = Math.sin(th);
        tal[i] = 1 - karteWeich[i];
        hoch[i] = 0.30 * (1 + 0.7 * (1 - gewicht[i]) + 0.8 * laub[i]);
        tief[i] = 0.52 * hoch[i];
        if ((bx || by) && imRand(i)) tal[i] = 0;
      }
      // The card proposes whole contours independently. Where a photo stroke already
      // covers the same edge, the raster can reject the duplicate.
      nimm(grate(tal, tx, ty, w, h, tief, hoch), 11 * S, Math.max(3.4 * S, stift), kartenkonturen, Belegung(w, h), true);
      // Include near misses even if an existing photo contour blocked the card's path.
      for (i = 0; i < n; i++) kanten[i] = Math.max(kanten[i], 0.83 * klemme((tal[i] - 0.12) / 0.58) * (1 - 0.73 * laub[i]));
    }

    // 3) tone: engraving lines along the forms, only where really dark
    var ton = gauss(roh, w, h, 4 * S), ab = Math.max(0.3, (o.abstand || 4) / 4) * S;
    var d1 = new Float32Array(n), d2 = new Float32Array(n), d3 = new Float32Array(n);
    var dAkzent = new Float32Array(n), akzentwinkel = new Float32Array(n), tonziel = new Float32Array(n);
    var klein = new Float32Array(n);
    for (i = 0; i < n; i++) klein[i] = klemme((breit[i] - a[i] - 0.026) / 0.12) * klemme((0.79 - a[i]) / 0.35);
    var dichtKlein = mittel(mittel(klein, w, h, rUm), w, h, rUm);
    var schwarz = Math.min(0.56, Math.max(0.38, perzentil(ton, 0.6))) + 0.12 * tonk;   // a dark picture is not hatched all over
    var tiefe = 0.535 * klemme(1.25 - 0.48 * ab / S);
    var weich = gauss(roh, w, h, 11 * S);                                 // tone of whole masses
    var nahLaub = mittel(mittel(laub, w, h, 2 * rUm), w, h, 2 * rUm);
    for (i = 0; i < n; i++) {
      if ((bx || by) && imRand(i)) { kanten[i] = 0; continue; }
      var t = ton[i] + (weich[i] - ton[i]) * laub[i];
      var dunkel = klemme((schwarz - t) / (schwarz - 0.08));              // 0 at the limit, 1 = black
      dunkel *= 0.12 + 0.88 * gewicht[i];
      var h1 = klemme(haupt[i] * 1.6 - 0.3);                             // 1 = subject, 0 = surroundings
      // a black area in the middle belongs to the subject even where it shows no detail (a dark coat)
      var schwarzfleck = klemme((0.15 - ton[i]) / 0.06) * klemme(mitte[i] * 2 - 1) * (1 - klemme(nahLaub[i] * 6));
      if (schwarzfleck > 0) { dunkel = Math.max(dunkel, klemme((schwarz - t) / (schwarz - 0.08)) * schwarzfleck); h1 = Math.max(h1, schwarzfleck); }
      var eng = Math.max(1.55 * stift, (4.1 + 3.8 * (1 - h1) + 1.2 * laub[i]) * ab);
      if (dunkel > 0.16) d1[i] = Math.min(Math.max(eng, 15 * ab), eng / Math.pow(dunkel, 1.2));
      if (dunkel > 0.61 && h1 > 0.6 && gewicht[i] > 0.45 && nahLaub[i] < 0.14 && kontrast[i] > 0.036)
        d2[i] = Math.min(Math.max(2.45 * stift, 13 * ab), Math.max(2.45 * stift, 7.5 * ab / Math.pow((dunkel - 0.4) * 2, 0.9)));
      var schattenziel = klemme((0.77 + 0.12 * tonk - t) / 0.74);
      var ruhig = 1 - klemme(kontrast[i] / 0.1);
      var papier = Math.max(schwarzfleck * 0.84, (0.20 + 0.80 * gewicht[i]) * (1 - 0.25 * ruhig * (1 - haupt[i] * 0.55)));
      if (motiv) papier *= 1 - 0.30 * (1 - motiv[i]) * (0.60 + 0.40 * ruhig);
      tonziel[i] = tiefe * papier * Math.pow(schattenziel, 1.25) * (1 - 0.27 * laub[i]);
      if (tonziel[i] > 0.075) d3[i] = Math.max(1.8 * stift, eng, stift / (1.45 * tonziel[i]));
      // Small, dark details have a separate narrow target. The broad tone blur alone
      // would average a pupil or lid into nearby skin. Use local contrast for their seeds.
      // Many small dark peaks in the same neighbourhood read as texture from a distance.
      // Keep isolated peaks and coherent dark bands available as individual strokes.
      var unruhe = klemme((dichtKlein[i] - 0.085) / 0.24) * (1 - 0.5 * kohaerenz[i]);
      var fokus = gewicht[i] * gewicht[i];
      var detaildunkel = klein[i] * (1 - 0.87 * unruhe) * (1 - 0.72 * laub[i]) * (0.24 + 0.76 * fokus);
      if (detaildunkel > 0.29) {
        kanten[i] = Math.max(kanten[i], 1.34 * detaildunkel);
        tonziel[i] += 0.085 * detaildunkel;
        dAkzent[i] = Math.max(1.38 * stift, 2.8 * ab);
        akzentwinkel[i] = 0.5 * Math.atan2(-2 * fxy[i], fyy[i] - fxx[i]);
      }
    }
    // direction: along the forms where they are clear, else the chosen angle; averaged as double angles
    var w0 = (o.winkel == null ? 45 : o.winkel) * Math.PI / 180, c0 = Math.cos(2 * w0), s2 = Math.sin(2 * w0);
    var kx = new Float32Array(n), ky = new Float32Array(n), grob = gradient(weich, w, h);
    for (i = 0; i < n; i++) {
      var d = wxx[i] - wyy[i], e = 2 * wxy[i], m = Math.hypot(d, e), coh = m / (wxx[i] + wyy[i] + 1e-9);
      var staerke = klemme((coh - 0.28) / 0.54) * klemme(Math.sqrt(Math.max(0, wxx[i] + wyy[i])) / 0.02) * klemme(haupt[i] * 2 - 0.4) * (1 - laub[i]);   // else the plain angle
      // tangent = normal + 90 degrees -> double angle + 180 degrees
      var gx = grob.x[i], gy = grob.y[i], g2 = gx * gx + gy * gy;
      var grossform = (0.29 + 0.33 * laub[i]) * klemme(grob.m[i] * S / 0.010) * (1 - 0.55 * staerke);
      kx[i] = 0.19 * c0 - staerke * (m ? d / m : 0) - grossform * (g2 ? (gx * gx - gy * gy) / g2 : 0);
      ky[i] = 0.19 * s2 - staerke * (m ? e / m : 0) - grossform * (g2 ? 2 * gx * gy / g2 : 0);
    }
    var rF = Math.max(3, Math.round(16 * S));
    kx = mittel(mittel(kx, w, h, rF), w, h, rF); ky = mittel(mittel(ky, w, h, rF), w, h, rF);
    var winkel = new Float32Array(n), quer = new Float32Array(n);
    for (i = 0; i < n; i++) {
      winkel[i] = 0.5 * Math.atan2(ky[i], kx[i]) + 0.61 * (weich[i] - 0.33);
      quer[i] = winkel[i] + Math.PI / 3;
    }
    // Reserve room for long contours in the hatch field.
    tragend.forEach(function (l) { belegt.setze(l, Math.max(stift, 2.2 * S)); });
    var schatten = stromlinien(w, h, winkel, d1, belegt, 14 * S, 147 * S, 3);
    var kreuz = stromlinien(w, h, quer, d2, belegt, 13 * S, 36 * S, 3);
    var nachschatten = stromlinien(w, h, winkel, d3, belegt, 22 * S, 106 * S, 3);
    var akzente = stromlinien(w, h, akzentwinkel, dAkzent, Belegung(w, h), 4.5 * S, 9 * S, 2);
    schatten = schatten.filter(function (l) {                             // around the subject only calm long strokes, no ticks
      var q = l[l.length >> 1];
      return mitte[(q[1] | 0) * w + (q[0] | 0)] > 0.6 || laenge(l) > 45 * S;
    });

    var tol = o.tol == null ? 0.35 : o.tol;
    function abschliessen(l) {
      return einfach(l, tol).map(function (p) {
        return [Math.min(w - 1, Math.max(0, p[0])), Math.min(h - 1, Math.max(0, p[1]))];
      });
    }
    function fehlton(rest, bisher) {
      // Re-trace with the actual retained strokes as obstacles. These proposals fill
      // physical gaps left by the first selection, including where a contour was dropped.
      var belegung = Belegung(w, h), abstand = new Float32Array(n);
      bisher.forEach(function (l) { belegung.setze(l, Math.max(1.48 * stift, 2.4 * S)); });
      for (var j = 0; j < n; j++) {
        if (d3[j] && rest[j] > 0.055) abstand[j] = Math.max(2.3 * stift, 0.70 * d3[j], stift / (1.7 * rest[j]));
      }
      return stromlinien(w, h, winkel, abstand, belegung, 21 * S, 91 * S, 3, true).filter(function (l) {
        var q = l[l.length >> 1], j = (q[1] | 0) * w + (q[0] | 0);
        return haupt[j] > 0.52 || laenge(l) > (35 + 12 * laub[j]) * S;
      }).map(abschliessen);
    }
    var gruppen = [
      { linien: linien,         an: true,  kosten: 0.010, unruhe: 1.8 },
      { linien: fuell,          an: true,  kosten: 0, unruhe: 0, fest: true },
      { linien: schatten,       an: true,  kosten: 0.018, unruhe: 0.3 },
      { linien: kantenreserve, an: false, kosten: 0.026, unruhe: 3.5 },
      { linien: kartenkonturen, an: false, kosten: 0.019, unruhe: 3.5 },
      { linien: schwer,        an: false, kosten: 0.049, unruhe: 2 },
      { linien: akzente,       an: false, kosten: 0.079, unruhe: 2.8, detail: true },
      { linien: lichtlinien,   an: false, kosten: 0.043, unruhe: 3.8, detail: true },
      { linien: kreuz,         an: false, kosten: 0.045, unruhe: 1 },
      { linien: nachschatten,  an: false, kosten: 0.026, unruhe: 0.8 }
    ];
    gruppen.forEach(function (gruppe) {
      gruppe.linien = gruppe.linien.map(abschliessen);
    });
    return rueckkopplung(w, h, S, stift * 0.5, tonziel, kanten, laub, gruppen, fehlton);
  }

  // drop points that lie (almost) on a straight line
  function einfach(p, tol) {
    if (p.length < 3) return p;
    var out = [p[0]], a = 0;
    for (var i = 2; i < p.length; i++) {
      var x = p[a][0], y = p[a][1], dx = p[i][0] - x, dy = p[i][1] - y, l = Math.hypot(dx, dy) || 1e-9;
      for (var j = a + 1; j < i; j++) if (Math.abs((p[j][0] - x) * dy - (p[j][1] - y) * dx) / l > tol || i - a > 40) { a = i - 1; out.push(p[a]); break; }
    }
    out.push(p[p.length - 1]);
    return out;
  }

  var api = { zeichne: zeichne };
  if (typeof module === "object" && module.exports) module.exports = api; else wurzel.ZeichnenMeister = api;
})(this);
