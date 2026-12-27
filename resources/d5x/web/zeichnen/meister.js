// D5XSlicer (DTC) - line type "Meisterzeichnung" of the tab "Zeichnen": crisp single contours and thin dark
// details first, then form following engraving lines only where the picture is really dark. The hatching keeps a
// gap to every contour so edges stay sharp; blurred and flat background stays calm. License: AGPL-3.0.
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
      for (v = 0, i = -r; i <= r; i++) v += k[i + r] * src[y * w + Math.min(w - 1, Math.max(0, x + i))];
      a[y * w + x] = v;
    }
    for (y = 0; y < h; y++) for (i = -r; i <= r; i++) {
      var q = Math.min(h - 1, Math.max(0, y + i)) * w, f = k[i + r];
      for (x = 0; x < w; x++) b[y * w + x] += f * a[q + x];
    }
    return b;
  }

  // running box mean (radius r), for the wide neighbourhoods where a Gaussian would be slow
  function mittel(src, w, h, r) {
    var a = new Float32Array(w * h), b = new Float32Array(w * h), x, y, s;
    function cl(v, n) { return v < 0 ? 0 : v >= n ? n - 1 : v; }
    for (y = 0; y < h; y++) {
      for (s = 0, x = -r; x <= r; x++) s += src[y * w + cl(x, w)];
      for (x = 0; x < w; x++) { a[y * w + x] = s / (2 * r + 1); s += src[y * w + cl(x + r + 1, w)] - src[y * w + cl(x - r, w)]; }
    }
    for (x = 0; x < w; x++) {
      for (s = 0, y = -r; y <= r; y++) s += a[cl(y, h) * w + x];
      for (y = 0; y < h; y++) { b[y * w + x] = s / (2 * r + 1); s += a[cl(y + r + 1, h) * w + x] - a[cl(y - r, h) * w + x]; }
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
  function grate(R, nx, ny, w, h, tief, hoch) {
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
    var b = new Uint8Array(w * h);
    return {
      frei: function (x, y) { return !b[(y + 0.5 | 0) * w + (x + 0.5 | 0)]; },
      setze: function (p, r) {
        var R = Math.ceil(r);
        for (var i = 0; i < p.length; i++) {
          var a = p[i], c = p[i + 1] || a, n = Math.max(1, Math.ceil(Math.hypot(c[0] - a[0], c[1] - a[1])));
          for (var t = 0; t < n; t++) {
            var x = Math.round(a[0] + (c[0] - a[0]) * t / n), y = Math.round(a[1] + (c[1] - a[1]) * t / n);
            for (var dy = -R; dy <= R; dy++) for (var dx = -R; dx <= R; dx++)
              if (dx * dx + dy * dy <= r * r && x + dx >= 0 && y + dy >= 0 && x + dx < w && y + dy < h) b[(y + dy) * w + x + dx] = 1;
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
  function stromlinien(w, h, winkel, abstand, belegt, minlen) {
    var zelle = 16, gw = Math.ceil(w / zelle), gh = Math.ceil(h / zelle), gitter = [], out = [], i;
    for (i = 0; i < gw * gh; i++) gitter.push([]);
    function nah(x, y, d) {
      var cx = (x / zelle) | 0, cy = (y / zelle) | 0, d2 = d * d;
      for (var gy = Math.max(0, cy - 1); gy <= Math.min(gh - 1, cy + 1); gy++)
        for (var gx = Math.max(0, cx - 1); gx <= Math.min(gw - 1, cx + 1); gx++) {
          var c = gitter[gy * gw + gx];
          for (var k = 0; k < c.length; k += 2) { var dx = c[k] - x, dy = c[k + 1] - y; if (dx * dx + dy * dy < d2) return true; }
        }
      return false;
    }
    function halbe(x, y, richtung) {
      var p = [], vx = 0, vy = 0, start = winkel[(y | 0) * w + (x | 0)];
      for (var s = 0; s < 220; s++) {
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
    for (var y = 2; y < h - 2; y += 3) for (var x = 2; x < w - 2; x += 3) if (abstand[y * w + x]) saat.push([x, y, abstand[y * w + x] + ((x * 7919 + y * 104729) % 1000) / 4000]);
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
  function kerne(g, gewicht, w, h, S, belegt) {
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
        if (dx < 5 * r || dx > 22 * r || dy > 0.3 * dx || Math.max(a.r, b.r) > 2.5 * Math.min(a.r, b.r)) continue;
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
    // a catchlight: a few bright pixels inside the dark disk. Shadows and grain have none, eyes and buttons do.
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
    paar(eins).forEach(function (f) {
      var zurueck = false;
      for (var y = f.y - f.r; y <= f.y + f.r; y += 2) {
        var halb = Math.sqrt(Math.max(0, f.r * f.r - (y - f.y) * (y - f.y))), lauf = [];
        for (var x = Math.round(f.x - halb); x <= f.x + halb + 1; x++) {
          if (x <= f.x + halb && g[y * w + x] < f.d + 0.14) lauf.push(x);
          else if (lauf.length) {
            if (lauf.length > 2) { var z = [[lauf[0], y], [lauf[lauf.length - 1], y]]; if (zurueck) z.reverse(); out.push(z); belegt.setze(z, 2); zurueck = !zurueck; }
            lauf = [];
          }
        }
      }
    });
    return out;
  }

  // grey picture {w, h, g: 0..1} -> polylines in pixels
  function zeichne(img, o) {
    o = o || {};
    var w = img.w, h = img.h, n = w * h, i;
    if (w < 8 || h < 8) return [];
    var S = Math.max(0.6, Math.max(w, h) / 1400);                         // all sizes below are meant for 1400 px
    var roh = new Float32Array(n);
    for (i = 0; i < n; i++) roh[i] = img.g[i];
    if (o.invert) for (i = 0; i < n; i++) roh[i] = 1 - roh[i];
    var lo = perzentil(roh, 0.005), hi = perzentil(roh, 0.995);
    if (hi - lo > 0.15) for (i = 0; i < n; i++) roh[i] = klemme((roh[i] - lo) / (hi - lo));
    var bx = Math.round((o.rand || 0) * w), by = Math.round((o.rand || 0) * h);     // ignored margin = paper
    if (bx || by) for (i = 0; i < n; i++) if (i % w < bx || i % w >= w - bx || i < by * w || i >= (h - by) * w) roh[i] = 1;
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
    var gewicht;
    if (maske) gewicht = gauss(maske, w, h, 3 * S);
    else {
      var scharf = new Float32Array(n), rW = Math.max(8, Math.round(48 * S)), eng = gradient(gauss(roh, w, h, Math.max(0.8, S)), w, h).m;
      for (i = 0; i < n; i++) scharf[i] = Math.min(1, eng[i] / (0.045 / S));
      gewicht = mittel(mittel(scharf, w, h, rW), w, h, rW);
      var top = Math.max(0.05, perzentil(gewicht, 0.95));
      if (perzentil(gewicht, 1) === 0) gewicht.fill(top);                   // nothing to tell apart (one flat tone)
      for (i = 0; i < n; i++) {
        var xx = (i % w) / w - 0.5, yy = ((i / w) | 0) / h - 0.5;
        gewicht[i] = klemme((gewicht[i] / top - 0.12) / 0.5) * (1 - 0.35 * klemme((Math.hypot(xx, yy) - 0.38) / 0.25));
      }
    }

    // the middle of the sheet is the subject: around it everything gets quieter (not with a given mask)
    var haupt = new Float32Array(n), mitte = new Float32Array(n), sx = 0, sy = 0, sg = 0;
    for (i = 0; i < n; i++) { var g4 = Math.pow(gewicht[i], 4); sx += g4 * (i % w); sy += g4 * ((i / w) | 0); sg += g4; }
    var mx = sg ? (sx / sg + w / 2) / 2 : w / 2, my = sg ? (sy / sg + h / 2) / 2 : h / 2;
    for (i = 0; i < n; i++) {
      var er = Math.hypot(((i % w) - mx) / (0.39 * w), (((i / w) | 0) - my) / (0.5 * h));
      mitte[i] = maske ? gewicht[i] : 1 - klemme((er - 0.75) / 0.45);
      haupt[i] = gewicht[i] * (maske ? 1 : mitte[i]);
    }
    var jxx = new Float32Array(n), jyy = new Float32Array(n), jxy = new Float32Array(n);
    for (i = 0; i < n; i++) { jxx[i] = gr.x[i] * gr.x[i]; jyy[i] = gr.y[i] * gr.y[i]; jxy[i] = gr.x[i] * gr.y[i]; }
    // tensor over a wide area: leaves and cloth cancel out, forms keep their direction
    var rT = Math.max(3, Math.round(9 * S));
    var wxx = mittel(mittel(jxx, w, h, rT), w, h, rT), wyy = mittel(mittel(jyy, w, h, rT), w, h, rT), wxy = mittel(mittel(jxy, w, h, rT), w, h, rT);
    var masse = mittel(mittel(roh, w, h, 2 * rUm), w, h, 2 * rUm), laub = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var ko = Math.hypot(wxx[i] - wyy[i], 2 * wxy[i]) / (wxx[i] + wyy[i] + 1e-9);
      laub[i] = klemme((0.55 - ko) / 0.25) * klemme((kontrast[i] - 0.06) / 0.05) * klemme((0.52 - masse[i]) / 0.14);
    }
    laub = mittel(mittel(laub, w, h, rUm), w, h, rUm);

    var belegt = Belegung(w, h), linien = [];
    // lines from one response: strongest first, parts that lie on an earlier line are cut away
    function nimm(ketten, minlen, abstand) {
      ketten.forEach(function (k) { k.rang = k.staerke * Math.sqrt(laenge(k.p)); });
      ketten.sort(function (a, b) { return b.rang - a.rang; });
      ketten.forEach(function (k) {
        var stueck = [], p = k.p;
        function fertig() {
          if (stueck.length > 2) {
            var l = laenge(stueck), a = stueck[0], e = stueck[stueck.length - 1];
            var x = Math.round(stueck[stueck.length >> 1][0]), y = Math.round(stueck[stueck.length >> 1][1]), j = y * w + x;
            // short strokes need to be strong and in the subject; in calm background only long clear lines stay
            var soll = minlen * (1 + 3.5 * (1 - gewicht[j]) + 1.2 * (1 - haupt[j]) + 1.8 * laub[j]) / Math.min(1.8, Math.max(0.7, k.staerke));
            var gerade = Math.hypot(e[0] - a[0], e[1] - a[1]) > 0.995 * l;
            // short crooked scraps are grain (cloth, leaves), not form
            var krumm = l < 45 * S && Math.hypot(e[0] - a[0], e[1] - a[1]) < 0.7 * l && k.staerke < 1.6;
            if (l >= soll && !krumm && !(gerade && gewicht[j] < 0.35)) { var fein = glatt(stueck, 3); linien.push(fein); belegt.setze(fein, abstand);
              if (l > 70 * S && haupt[j] > 0.6 && laub[j] < 0.3 && k.staerke > 1.35 && Math.hypot(e[0] - a[0], e[1] - a[1]) > 0.6 * l) linien.push(daneben(fein, 1.3 * S));       // main contour: heavier
            }
          }
          stueck = [];
        }
        for (var i = 0; i < p.length; i++) { if (belegt.frei(p[i][0], p[i][1])) stueck.push(p[i]); else fertig(); }
        fertig();
      });
    }

    // 1) thin dark lines (eyelids, wrinkles, windows, seams): valleys of a difference of Gaussians
    var s0 = Math.max(0.9, 1.4 * S), a = gauss(klar, w, h, s0), b = gauss(klar, w, h, s0 * 2.2);
    var tal = new Float32Array(n), tx = new Float32Array(n), ty = new Float32Array(n);
    for (i = 0; i < n; i++) tal[i] = linienkarte ? Math.max(0, 1 - linienkarte[i]) : Math.max(0, b[i] - a[i]);
    // normal of the valley: main direction of the structure tensor
    var fxx = gauss(jxx, w, h, 2.5 * S), fyy = gauss(jyy, w, h, 2.5 * S), fxy = gauss(jxy, w, h, 2.5 * S);
    for (i = 0; i < n; i++) { var th = 0.5 * Math.atan2(2 * fxy[i], fxx[i] - fyy[i]); tx[i] = Math.cos(th); ty[i] = Math.sin(th); }
    var tief = new Float32Array(n), hoch = new Float32Array(n), strenge = 1.5 - detail;
    for (i = 0; i < n; i++) {
      // texture (foliage, tweed) raises the threshold, blurred background too
      var t = (linienkarte ? 0.3 : (0.022 + 0.2 * kontrast[i]) * strenge) * (1 + 0.8 * (1 - gewicht[i])) * (1 + 0.2 * (1 - haupt[i])) * (1 + 0.8 * laub[i]);
      hoch[i] = t; tief[i] = t * 0.5;
    }
    nimm(grate(tal, tx, ty, w, h, tief, hoch), 13 * S, 3.2 * S);

    // 2) contours between areas: gradient ridges
    var nx = new Float32Array(n), ny = new Float32Array(n);
    for (i = 0; i < n; i++) if (gr.m[i] > 0) { nx[i] = gr.x[i] / gr.m[i]; ny[i] = gr.y[i] / gr.m[i]; }
    var rohM = mittel(gr.m, w, h, Math.max(3, Math.round(10 * S)));
    for (i = 0; i < n; i++) {
      var t2 = (0.020 / Math.max(0.6, S) * strenge + 0.95 * rohM[i]) * (1 + 0.8 * (1 - gewicht[i])) * (1 + 0.2 * (1 - haupt[i])) * (1 + 0.7 * laub[i]);
      hoch[i] = t2; tief[i] = t2 * 0.5;
    }
    nimm(grate(gr.m, nx, ny, w, h, tief, hoch), 18 * S, 4 * S);

    var fuell = kerne(gauss(roh, w, h, S), gewicht, w, h, S, belegt);

    // 3) tone: engraving lines along the forms, only where really dark
    var ton = gauss(roh, w, h, 4 * S), ab = Math.max(0.3, (o.abstand || 4) / 4) * S, d1 = new Float32Array(n), d2 = new Float32Array(n);
    var schwarz = Math.min(0.56, Math.max(0.38, perzentil(ton, 0.6))) + 0.12 * tonk;   // a dark picture is not hatched all over
    var weich = gauss(roh, w, h, 11 * S);                                 // tone of whole masses
    var nahLaub = mittel(mittel(laub, w, h, 2 * rUm), w, h, 2 * rUm);
    for (i = 0; i < n; i++) {
      var t = ton[i] + (weich[i] - ton[i]) * laub[i];
      var dunkel = klemme((schwarz - t) / (schwarz - 0.08));              // 0 at the limit, 1 = black
      dunkel *= maske ? gewicht[i] : 0.12 + 0.88 * gewicht[i];
      var h1 = klemme(haupt[i] * 1.6 - 0.3);                             // 1 = subject, 0 = surroundings
      // a black area in the middle belongs to the subject even where it shows no detail (a dark coat)
      var schwarzfleck = klemme((0.15 - ton[i]) / 0.06) * klemme(mitte[i] * 2 - 1) * (1 - klemme(nahLaub[i] * 6));
      if (schwarzfleck > 0) { dunkel = Math.max(dunkel, klemme((schwarz - t) / (schwarz - 0.08)) * schwarzfleck); h1 = Math.max(h1, schwarzfleck); }
      var eng = (4.1 + 3.8 * (1 - h1) + 1.2 * laub[i]) * ab;             // closest spacing, wider than the pen: never solid black
      if (dunkel > 0.16) d1[i] = Math.min(15 * ab, Math.max(eng, eng / Math.pow(dunkel, 1.2)));
      if (dunkel > 0.55 && h1 > 0.6 && gewicht[i] > 0.4 && nahLaub[i] < 0.07) d2[i] = Math.min(12 * ab, Math.max(6.6 * ab, 5 * ab / Math.pow((dunkel - 0.4) * 2, 0.9)));
    }
    // direction: along the forms where they are clear, else the chosen angle; averaged as double angles
    var w0 = (o.winkel == null ? 45 : o.winkel) * Math.PI / 180, c0 = Math.cos(2 * w0), s2 = Math.sin(2 * w0);
    var kx = new Float32Array(n), ky = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var d = wxx[i] - wyy[i], e = 2 * wxy[i], m = Math.hypot(d, e), coh = m / (wxx[i] + wyy[i] + 1e-9);
      var staerke = klemme((coh - 0.2) / 0.5) * klemme(Math.sqrt(Math.max(0, wxx[i] + wyy[i])) / 0.02) * klemme(haupt[i] * 2 - 0.4) * (1 - laub[i]);   // else the plain angle
      // tangent = normal + 90 degrees -> double angle + 180 degrees
      kx[i] = staerke * -(m ? d / m : 0) + 0.2 * c0; ky[i] = staerke * -(m ? e / m : 0) + 0.2 * s2;
    }
    var rF = Math.max(3, Math.round(12 * S));
    kx = mittel(mittel(kx, w, h, rF), w, h, rF); ky = mittel(mittel(ky, w, h, rF), w, h, rF);
    var winkel = new Float32Array(n), quer = new Float32Array(n);
    for (i = 0; i < n; i++) { winkel[i] = 0.5 * Math.atan2(ky[i], kx[i]); quer[i] = winkel[i] + 1.15; }
    var schatten = stromlinien(w, h, winkel, d1, belegt, 14 * S);
    var kreuz = stromlinien(w, h, quer, d2, belegt, 11 * S);
    schatten = schatten.filter(function (l) {                             // around the subject only calm long strokes, no ticks
      var q = l[l.length >> 1];
      return mitte[(q[1] | 0) * w + (q[0] | 0)] > 0.6 || laenge(l) > 45 * S;
    });

    var tol = o.tol == null ? 0.35 : o.tol;
    return linien.concat(fuell, schatten, kreuz).map(function (l) {
      return einfach(l, tol).map(function (p) { return [Math.min(w - 1, Math.max(0, p[0])), Math.min(h - 1, Math.max(0, p[1]))]; });
    });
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
