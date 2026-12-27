// D5XSlicer (DTC) - line type "Meisterzeichnung" of the tab "Zeichnen": crisp single contours and thin dark
// details, then form-following engraving lines. A pen raster feeds back missing contours and tone errors.
// License: AGPL-3.0.
// Optional inputs o.maske (subject = bright) and o.linienkarte (line art, dark = line), Float32Array w*h in 0..1 or 0..255.
(function (wurzel) {
  "use strict";

  function klemme(v) { return v < 0 ? 0 : v > 1 ? 1 : v; }

  // separable Gaussian blur, borders repeated
  function gauss(src, w, h, s) {
    var r = Math.max(1, Math.ceil(2.5 * s)), k = new Float32Array(r + 1), sum = 1, i, x, y;
    k[0] = 1;
    for (i = 1; i <= r; i++) sum += 2 * (k[i] = Math.exp(-i * i / (2 * s * s)));
    for (i = 0; i <= r; i++) k[i] /= sum;
    var a = new Float32Array(w * h), b = new Float32Array(w * h), mitte = k[0];
    for (y = 0; y < h; y++) {
      var row = y * w;
      for (x = 0; x < w; x++) {
        var p = row + x, v = src[p] * mitte;
        if (x >= r && x < w - r) {
          for (i = 1; i <= r; i++) v += k[i] * (src[p - i] + src[p + i]);
        } else {
          for (i = 1; i <= r; i++) v += k[i] * (src[row + Math.max(0, x - i)] + src[row + Math.min(w - 1, x + i)]);
        }
        a[p] = v;
        b[p] = v * mitte;
      }
    }
    for (y = 0; y < h; y++) for (i = 1; i <= r; i++) {
      var row = y * w, oben = Math.max(0, y - i) * w, unten = Math.min(h - 1, y + i) * w, f = k[i];
      for (x = 0; x < w; x++) b[row + x] += (a[oben + x] + a[unten + x]) * f;
    }
    return b;
  }

  // running box mean (radius r), for the wide neighbourhoods where a Gaussian would be slow
  function mittel(src, w, h, r, arbeit, ausgabe) {
    var a = arbeit ? arbeit.zeilen : new Float32Array(w * h);
    var b = ausgabe || new Float32Array(w * h), x, y, s, breite = 2 * r + 1;
    function cl(v, n) { return v < 0 ? 0 : v >= n ? n - 1 : v; }
    var rand = arbeit && arbeit.rand.get(r);
    if (!rand) {
      rand = { eintritt: new Int32Array(w), austritt: new Int32Array(w) };
      for (x = 0; x < w; x++) {
        rand.eintritt[x] = cl(x + r + 1, w);
        rand.austritt[x] = cl(x - r, w);
      }
      if (arbeit) arbeit.rand.set(r, rand);
    }
    var eintritt = rand.eintritt, austritt = rand.austritt;
    for (y = 0; y < h; y++) {
      var zeile = y * w;
      for (s = 0, x = -r; x <= r; x++) s += src[zeile + cl(x, w)];
      for (x = 0; x < w; x++) {
        a[zeile + x] = s / breite;
        s += src[zeile + eintritt[x]] - src[zeile + austritt[x]];
      }
    }
    // The full horizontal pass makes in-place output safe. Advance the column
    // sums together, reading each row in order.
    var summe = arbeit ? arbeit.summe : new Float64Array(w);
    if (arbeit) summe.fill(0);
    for (y = -r; y <= r; y++) {
      zeile = cl(y, h) * w;
      for (x = 0; x < w; x++) summe[x] += a[zeile + x];
    }
    for (y = 0; y < h; y++) {
      var aus = y * w, neu = cl(y + r + 1, h) * w, alt = cl(y - r, h) * w;
      for (x = 0; x < w; x++) {
        b[aus + x] = summe[x] / breite;
        summe[x] += a[neu + x] - a[alt + x];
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
      m[i] = Math.sqrt(gx[i] * gx[i] + gy[i] * gy[i]);
    }
    return { x: gx, y: gy, m: m };
  }

  // Non maximum suppression of a response along the normals (nx, ny), then hysteresis. Returns chains of sub pixel
  // points with their mean response.
  function grate(R, nx, ny, w, h, tief, hoch, bruecke, gerade, aktiv, arbeit) {
    var n = w * h, saat = [], i, konstant = typeof nx === "number";
    var px = arbeit ? arbeit.px : new Float32Array(n);
    var py = arbeit ? arbeit.py : new Float32Array(n);
    var da = arbeit ? arbeit.da : new Uint8Array(n);
    var gesehen = arbeit ? arbeit.gesehen : new Uint8Array(n);
    if (arbeit) { da.fill(0); gesehen.fill(0); }
    function probe(fx, fy) {
      var x0 = Math.floor(fx), y0 = Math.floor(fy), ax = fx - x0, ay = fy - y0, p = y0 * w + x0;
      return (R[p] * (1 - ax) + R[p + 1] * ax) * (1 - ay) + (R[p + w] * (1 - ax) + R[p + w + 1] * ax) * ay;
    }
    function maximum(i, x, y) {
      var ux = konstant ? nx : nx[i], uy = konstant ? ny : ny[i];
      var v = R[i], a = probe(x + ux, y + uy), b = probe(x - ux, y - uy);
      if (v < a || v <= b) return;
      var d = a - 2 * v + b, t = d < 0 ? Math.max(-0.5, Math.min(0.5, 0.5 * (b - a) / d)) : 0;
      da[i] = 1; px[i] = x + t * ux; py[i] = y + t * uy;
      if (v >= hoch[i]) saat.push(i);
    }
    if (aktiv) {
      for (var j = 0; j < aktiv.length; j++) {
        i = aktiv[j];
        maximum(i, i % w, (i / w) | 0);
      }
    } else {
      for (var y = 2; y < h - 2; y++) for (var x = 2; x < w - 2; x++) {
        i = y * w + x;
        if (R[i] >= tief[i]) maximum(i, x, y);
      }
    }
    var ketten = [];
    var nachbarn = [1, w, -1, -w, w + 1, w - 1, -w - 1, -w + 1];
    function folge(start, weg) {
      var cur = start, lx = 0, ly = 0;
      for (;;) {
        var best = -1, bs = -1e9, cx = cur % w, cy = (cur / w) | 0;
        var sx = konstant ? nx : nx[cur], sy = konstant ? ny : ny[cur];
        for (var k = 0; k < 8; k++) {
          var j = cur + nachbarn[k];
          if (!da[j] || gesehen[j]) continue;
          var dx = j % w - cx, dy = ((j / w) | 0) - cy, l = Math.hypot(dx, dy);
          if (gerade && Math.abs(dx * sx + dy * sy) > 0.73 * l) continue;
          var s = (lx || ly ? (dx * lx + dy * ly) / l : 0) - 0.2 * l;
          if (s > bs) { bs = s; best = j; }
        }
        if (best < 0 || (lx || ly) && bs < -0.6) {
          best = -1;
          if (bruecke && (lx || ly)) {
            // Bridge a tiny interruption only along the current tangent and where
            // the photographic response continues through the gap.
            var l = Math.hypot(lx, ly), ux = lx / l, uy = ly / l;
            for (var t = 2; t <= bruecke; t++) {
              var fx = Math.round(cx + t * ux), fy = Math.round(cy + t * uy);
              if (fx < 2 || fx >= w - 2 || fy < 2 || fy >= h - 2) break;
              var mx = Math.round((cx + fx) / 2), my = Math.round((cy + fy) / 2), m = my * w + mx;
              var j = fy * w + fx;
              if (da[j] && !gesehen[j] && R[m] > 0.62 * tief[m] && Math.abs(ux * (konstant ? nx : nx[j]) + uy * (konstant ? ny : ny[j])) < 0.48) {
                best = j;
                break;
              }
            }
          }
          if (best < 0) return;
        }
        var ex = best % w - cx, ey = ((best / w) | 0) - cy, el = Math.hypot(ex, ey);
        lx = lx * 0.5 + ex / el * 0.5; ly = ly * 0.5 + ey / el * 0.5;
        // the pixels beside the step belong to the same ridge: no second line next to this one
        for (k = 0; k < 4; k++) { var q = cur + nachbarn[k]; if (q !== best && da[q] && !gesehen[q]) { var qx = q % w - cx, qy = ((q / w) | 0) - cy; if (qx * ex + qy * ey > 0) gesehen[q] = 1; } }
        gesehen[best] = 1; weg.push(best); cur = best;
      }
    }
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
  function stromlinien(w, h, winkel, abstand, belegt, minlen, maxschritte, raster) {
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
    for (var y = 2; y < h - 2; y += raster) for (var x = 2; x < w - 2; x += raster) {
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

  function zwischen(g, w, x, y) {
    var ix = Math.floor(x), iy = Math.floor(y), fx = x - ix, fy = y - iy, i = iy * w + ix;
    return (g[i] * (1 - fx) + g[i + 1] * fx) * (1 - fy) +
      (g[i + w] * (1 - fx) + g[i + w + 1] * fx) * fy;
  }

  // A reflection can be in the tear duct. Locate the iris by the rising
  // brightness along its lower rim, then check both eyes at the same scale.
  function irisPaar(g, w, h, augen, stift) {
    if (augen.length !== 2) return [];
    var richtungen = [];
    for (var t = 0; t <= 12; t++) {
      var a = Math.PI * t / 12;
      richtungen.push([Math.cos(a), Math.sin(a)]);
    }
    var kandidaten = augen.map(function (f) {
      var liste = [], schritt = Math.max(1, Math.round(0.13 * f.r));
      for (var r = Math.max(3 * stift, 0.71 * f.r); r <= 1.58 * f.r; r += schritt) {
        for (var y = f.y - 1.4 * f.r; y <= f.y + 0.85 * f.r; y += schritt) {
          for (var x = f.x - 3.65 * f.r; x <= f.x + 3.65 * f.r; x += schritt) {
            if (x < 2 * r || y < 2 * r || x >= w - 2 * r - 1 || y >= h - 2 * r - 1) continue;
            var kern = zwischen(g, w, x, y - 0.37 * r);
            var breite = zwischen(g, w, x - 1.2 * r, y) + zwischen(g, w, x + 1.2 * r, y);
            if (0.5 * breite - kern < 0.055 || kern > 0.45) continue;
            var plus = 0, treffer = 0, abschnitt = [0, 0, 0];
            for (var j = 0; j < richtungen.length; j++) {
              var dx = richtungen[j][0] * r, dy = richtungen[j][1] * r;
              var hell = zwischen(g, w, x + 1.16 * dx, y + 1.16 * dy);
              var dunkel = zwischen(g, w, x + 0.80 * dx, y + 0.80 * dy);
              var d = hell - dunkel;
              if (d > 0.035) { treffer++; abschnitt[Math.min(2, j >> 2)]++; }
              plus += Math.max(-0.15, Math.min(0.26, d));
            }
            if (treffer < 9 || Math.min.apply(null, abschnitt) < 2) continue;
            var wert = plus / richtungen.length + 0.13 * Math.min(0.25, 0.5 * breite - kern);
            if (wert > 0.058) liste.push({ x: x, y: y, r: r, wert: wert });
          }
        }
      }
      liste.sort(function (a, b) { return b.wert - a.wert; });
      return liste.slice(0, 32);
    });
    var beste = [], wert = 0;
    kandidaten[0].forEach(function (a) {
      kandidaten[1].forEach(function (b) {
        var dx = Math.abs(a.x - b.x), r = (a.r + b.r) / 2;
        if (dx < 5 * r || dx > 17 * r || Math.abs(a.y - b.y) > 0.17 * dx ||
            Math.min(a.r, b.r) < 0.73 * Math.max(a.r, b.r)) return;
        var v = (a.wert + b.wert) * Math.pow(Math.min(a.r, b.r) / Math.max(a.r, b.r), 0.5);
        if (v > wert) { wert = v; beste = [a, b]; }
      });
    });
    return beste;
  }

  // Fit the dark edges of the eye opening. Near the upper centre, the
  // pupil can merge with the lid, so the two sides drive the fit.
  function lidbogen(g, w, h, f, untenrum) {
    var r = f.r, beste = null, max = untenrum ? 0.049 : 0.041;
    var seite = untenrum ? -1 : 1, start = untenrum ? -1.72 : -1.14, ende = untenrum ? -1.21 : -0.53;
    function kontrast(x, y) {
      var oben = zwischen(g, w, x, y - seite * 0.23 * r);
      var unten = zwischen(g, w, x, y + seite * 0.28 * r);
      var mitte = zwischen(g, w, x, y);
      return Math.max(unten - oben, 0.8 * (0.5 * (unten + oben) - mitte));
    }
    for (var halb = 1.85; halb <= 2.8; halb += 0.2) {
      if (f.x < halb * r + 1 || f.x >= w - halb * r - 2 || f.y >= h - 2 * r - 2) continue;
      for (var grund = start; grund < ende; grund += 0.12) {
        for (var bogen = 0.75; bogen <= 1.6; bogen += 0.17) {
          for (var neigung = -0.36; neigung <= 0.39; neigung += 0.18) {
            var links = 0, rechts = 0;
            for (var j = 0; j < 5; j++) {
              var u = (untenrum ? 0.20 : 0.30) + j * 0.14, y = f.y + seite * r * (grund + bogen * u * u);
              links += Math.min(0.23, kontrast(f.x - halb * r * u, y - neigung * r * u)) / 5;
              rechts += Math.min(0.23, kontrast(f.x + halb * r * u, y + neigung * r * u)) / 5;
            }
            var wert = 0.70 * Math.min(links, rechts) + 0.30 * Math.max(links, rechts);
            if (wert > max) { max = wert; beste = { halb: halb, grund: grund, bogen: bogen, neigung: neigung }; }
          }
        }
      }
    }
    if (!beste) return null;
    var p = [];
    for (var j = -10; j <= 10; j++) {
      var u = j / 10, x = f.x + u * beste.halb * r;
      var y = f.y + r * (seite * (beste.grund + beste.bogen * u * u) + beste.neigung * u);
      if (Math.abs(u) > 0.35) {
        var wert = kontrast(x, y), alt = y;
        for (var d = -0.17; d <= 0.18; d += 0.085) {
          var v = kontrast(x, alt + d * r) - 0.11 * Math.abs(d);
          if (v > wert) { wert = v; y = alt + d * r; }
        }
        if (Math.abs(u) > 0.86 && wert < 0.024) continue;
      }
      p.push([x, y]);
    }
    return glatt(p, 2);
  }

  // Find repeated junctions between photo-supported straight segments.
  // Random grain may produce a short line, but seldom has a parallel
  // neighbour as well as an intersecting member of a second family.
  function gitterVerbindungen(kanten, w, h, S, stift) {
    var seite = Math.max(12, Math.round(24 * S)), spalten = Math.ceil(w / seite);
    var zeilen = Math.ceil(h / seite), zellen = Array.from({ length: spalten * zeilen }, function () { return []; });
    var tol = Math.max(2.2 * S, 1.25 * stift);
    kanten.forEach(function (k) {
      var a = k.p[0], b = k.p[k.p.length - 1], x = 0.5 * (a[0] + b[0]), y = 0.5 * (a[1] + b[1]);
      var dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy);
      k.lage = { x: x, y: y, dx: dx / l, dy: dy / l, halb: 0.5 * l };
      if (k.rang < 7 * S) return;
      var x0 = Math.floor((Math.min(a[0], b[0]) - tol) / seite), x1 = Math.floor((Math.max(a[0], b[0]) + tol) / seite);
      var y0 = Math.floor((Math.min(a[1], b[1]) - tol) / seite), y1 = Math.floor((Math.max(a[1], b[1]) + tol) / seite);
      for (var y = Math.max(0, y0); y <= Math.min(zeilen - 1, y1); y++)
        for (var x = Math.max(0, x0); x <= Math.min(spalten - 1, x1); x++) zellen[y * spalten + x].push(k);
    });
    kanten.forEach(function (k, index) {
      var a = k.lage, erste = -Infinity, letzte = Infinity;
      var links = 0, rechts = 0, x = Math.floor(a.x / seite), y = Math.floor(a.y / seite);
      for (var j = Math.max(0, y - 1); j <= Math.min(zeilen - 1, y + 1); j++) {
        for (var i = Math.max(0, x - 1); i <= Math.min(spalten - 1, x + 1); i++) {
          zellen[j * spalten + i].forEach(function (n) {
            if (n === k || n.marke === index) return;
            n.marke = index;
            var b = n.lage, x = b.x - a.x, y = b.y - a.y;
            var l = x * a.dx + y * a.dy, d = x * a.dy - y * a.dx;
            var winkel = b.dx * a.dy - b.dy * a.dx;
            if (Math.abs(winkel) < 0.23) {
              if (Math.abs(l) > a.halb + b.halb + 5 * S || Math.abs(d) < 2.4 * stift || Math.abs(d) > 27 * S) return;
              if (d < 0) links = Math.max(links, Math.min(1, n.rang / (16 * S)));
              else rechts = Math.max(rechts, Math.min(1, n.rang / (16 * S)));
              return;
            }
            if (Math.abs(winkel) < 0.53) return;
            var s = (b.dx * y - b.dy * x) / winkel, t = -d / winkel;
            if (Math.abs(s) > a.halb + tol || Math.abs(t) > b.halb + tol) return;
            erste = Math.max(erste, s);
            letzte = Math.min(letzte, s);
          });
        }
      }
      var parallel = links + rechts;
      var knoten = erste >= letzte;
      k.verbunden = knoten && (erste - letzte > Math.max(3.0 * stift, 6 * S) ? parallel >= 0.55 : parallel >= 1.25);
    });
  }

  // Follow slim photographic ridges in independent directions so a crossing
  // does not redirect either arm of a grid into the other.
  function feineStruktur(g, a, b, aktivitaet, kontrast, w, h, S, stift) {
    var n = w * h, anzahl = 12, kanten = [];
    var seite = Math.max(1.8 * S, 1.05 * stift), schritt = Math.max(2.4 * S, 1.36 * stift);
    var rand = Math.ceil(2 * schritt + seite + 2), aktiv = [], zelle = Math.max(10, Math.round(25 * S));
    var gw = Math.ceil(w / zelle), gh = Math.ceil(h / zelle), raster = new Float32Array(gw * gh * anzahl);
    for (var y = rand; y < h - rand; y++) for (var x = rand; x < w - rand; x++) {
      var i = y * w + x;
      if (a[i] - b[i] > 0.012 && b[i] < 0.71) aktiv.push(i);
    }
    if (aktiv.length < 2 * zelle) return { linien: [], zonen: null };
    var antwort = new Float32Array(n);
    var arbeit = { px: new Float32Array(n), py: new Float32Array(n), da: new Uint8Array(n), gesehen: new Uint8Array(n) };
    var tief = new Float32Array(n).fill(0.018), hoch = new Float32Array(n).fill(0.034);
    function streifen(x, y, dx, dy) {
      return zwischen(g, w, x, y) - 0.5 * (zwischen(g, w, x + dx, y + dy) + zwischen(g, w, x - dx, y - dy));
    }
    function zelleVon(p) { return Math.floor(p[1] / zelle) * gw + Math.floor(p[0] / zelle); }
    for (var k = 0; k < anzahl; k++) {
      var a0 = k * Math.PI / anzahl, ux = Math.cos(a0), uy = Math.sin(a0);
      var dx = -uy * seite, dy = ux * seite, tx = ux * schritt, ty = uy * schritt;
      var nx = Math.fround(-uy), ny = Math.fround(ux);
      var richtung = k, grateAktiv = [], geaendert = [];
      for (var j = 0; j < aktiv.length; j++) {
        var i = aktiv[j], x = i % w, y = (i / w) | 0;
        var mitte = Math.min(g[i] - zwischen(g, w, x + dx, y + dy), g[i] - zwischen(g, w, x - dx, y - dy));
        if (mitte < 0.010) continue;
        var v = streifen(x + tx, y + ty, dx, dy), r = streifen(x - tx, y - ty, dx, dy);
        if (Math.min(v, r) < -0.024 || v + r < 0.033) continue;
        var v2 = streifen(x + 2 * tx, y + 2 * ty, dx, dy), r2 = streifen(x - 2 * tx, y - 2 * ty, dx, dy);
        antwort[i] = Math.min(mitte * 1.45, (2 * mitte + v + r + 0.5 * (v2 + r2)) / 5);
        geaendert.push(i);
        if (antwort[i] >= tief[i]) grateAktiv.push(i);
      }
      grate(antwort, nx, ny, w, h, tief, hoch, 0, true, grateAktiv, arbeit).forEach(function (kette) {
        var p = kette.p, l = laenge(p);
        if (l < Math.max(2.8 * stift, 6 * S) || Math.hypot(p[0][0] - p[p.length - 1][0], p[0][1] - p[p.length - 1][1]) < 0.90 * l) return;
        var feld = zelleVon(p[p.length >> 1]) * anzahl + richtung;
        var gewicht = Math.min(l, 34 * S) * Math.min(2, kette.staerke);
        if (l > 12 * S && kette.staerke > 0.93) raster[feld] += gewicht;
        kanten.push({ p: glatt(p, 3), richtung: richtung, rang: l * kette.staerke, kurz: l < 11 * S });
      });
      for (var j = 0; j < geaendert.length; j++) antwort[geaendert[j]] = 0;
    }
    // A single straight edge belongs to the normal contours. Require a local
    // family of lines and a second direction before using the grid proposals.
    var felder = new Float32Array(gw * gh), familien = new Float32Array(raster.length);
    for (var y = 0; y < gh; y++) for (var x = 0; x < gw; x++) {
      var winkel = new Float32Array(anzahl), m = 0, beste = 0, sum = 0;
      for (var dy = -1; dy <= 1; dy++) for (var dx = -1; dx <= 1; dx++) {
        if (x + dx < 0 || x + dx >= gw || y + dy < 0 || y + dy >= gh) continue;
        var i = ((y + dy) * gw + x + dx) * anzahl;
        for (var k = 0; k < anzahl; k++) winkel[k] += raster[i + k] / (1 + dx * dx + dy * dy);
      }
      for (var k = 0; k < anzahl; k++) {
        if (winkel[k] > m) { m = winkel[k]; beste = k; }
        sum += winkel[k];
        familien[(y * gw + x) * anzahl + k] = winkel[k];
      }
      var kreuzung = 0;
      for (var k = 2; k <= anzahl - 2; k++) kreuzung = Math.max(kreuzung, winkel[(beste + k) % anzahl]);
      var muster = (m + kreuzung) / (sum + 1e-6);
      // A narrow object against quiet surroundings can have shorter bars.
      // Demand quiet on opposite flanks to distinguish it from busy texture.
      var cx = Math.floor((x + 0.5) * zelle), cy = Math.floor((y + 0.5) * zelle), isoliert = 0;
      for (var k = 0; k < 4; k++) {
        var dx = Math.round(2.6 * zelle * Math.cos(k * Math.PI / 4));
        var dy = Math.round(2.6 * zelle * Math.sin(k * Math.PI / 4));
        if (cx - Math.abs(dx) < 0 || cx + Math.abs(dx) >= w || cy - Math.abs(dy) < 0 || cy + Math.abs(dy) >= h) continue;
        var rand = Math.max(aktivitaet[(cy - dy) * w + cx - dx], aktivitaet[(cy + dy) * w + cx + dx]);
        isoliert = Math.max(isoliert, klemme((0.011 - rand * S) / 0.008));
      }
      var dichte = klemme((m / S - 23) / 34) * klemme((kreuzung / S - 14) / 24);
      felder[y * gw + x] = dichte * Math.max(isoliert, klemme((muster - 0.58) / 0.23));
    }
    gitterVerbindungen(kanten, w, h, S, stift);
    kanten.sort(function (a, b) { return b.rang - a.rang; });
    var frei = [], aus = [];
    for (var k = 0; k < anzahl; k++) frei.push(Belegung(w, h));
    kanten.forEach(function (k) {
      var p = k.p, i = k.richtung;
      var feld = zelleVon(p[p.length >> 1]);
      var gitter = felder[feld] >= (k.kurz ? 0.51 : 0.29) && (!k.kurz || familien[feld * anzahl + i] >= 13 * S);
      if (!gitter) {
        if (!k.verbunden) return;
        // Dark, mottled surfaces also contain chance junctions. Keep only
        // narrow bright bars that stand out along their own length.
        var stark = 0, gesamt = 0;
        for (var j = 0; j < p.length; j += 2) {
          var q = Math.round(p[j][1]) * w + Math.round(p[j][0]);
          if (g[q] > 0.57 && g[q] - b[q] > 0.10 + 0.13 * kontrast[q] && aktivitaet[q] * S > 0.045) stark++;
          gesamt++;
        }
        if (stark < 0.56 * gesamt) return;
      }
      var gut = 0;
      for (var j = 0; j < p.length; j++) if (frei[i].frei(p[j][0], p[j][1])) gut++;
      if (gut < 0.76 * p.length) return;
      for (var d = -1; d <= 1; d++) frei[(i + d + anzahl) % anzahl].setze(p, 1.2 * stift);
      aus.push(p);
    });
    return { linien: aus, zonen: mittel(mittel(felder, gw, gh, 1), gw, gh, 1), zelle: zelle, spalten: gw };
  }

  function irisStriche(g, roh, w, h, stift, f, irisSchatten, augeZiel) {
    var p = [], r = f.r;
    // Refine each point of the visible iris rim against the local gradient.
    for (var j = 0; j <= 16; j++) {
      var a = Math.PI * j / 16, ux = Math.cos(a), uy = Math.sin(a), bester = -Infinity, rand = r;
      for (var d = 0.84; d <= 1.17; d += 0.055) {
        var t = d * r, innen = t - 0.16 * r, aussen = t + 0.16 * r;
        var wert = zwischen(g, w, f.x + aussen * ux, f.y + aussen * uy) -
          zwischen(g, w, f.x + innen * ux, f.y + innen * uy) - 0.23 * Math.abs(d - 1);
        if (wert > bester) { bester = wert; rand = t; }
      }
      p.push([f.x + ux * rand, f.y + uy * rand]);
    }
    var striche = [glatt(p, 2)], lid = lidbogen(g, w, h, f, false);
    var unterlid = lidbogen(g, w, h, f, true);
    if (unterlid) striche.push(unterlid);
    var px = f.x, py = f.y - 0.38 * r, dunkel = Infinity;
    for (var dy = -0.56 * r; dy <= 0.02 * r; dy += 1) for (var dx = -0.32 * r; dx <= 0.32 * r; dx += 1) {
      var x = f.x + dx, y = f.y + dy, s = 0.24 * r;
      var d = (zwischen(g, w, x - s, y) + zwischen(g, w, x + s, y) +
        zwischen(g, w, x, y - s) + zwischen(g, w, x, y + s)) / 4;
      var wert = d + 0.09 * Math.hypot(dx / r, dy / r + 0.38);
      if (wert < dunkel) { dunkel = wert; px = x; py = y; }
    }
    var iris = zwischen(g, w, f.x, f.y + 0.55 * r);
    var schwelle = dunkel + Math.max(0.078, Math.min(0.175, 0.75 * (iris - dunkel)));
    var glanz = null, hell = 0.070;
    for (var dy = -0.80 * r; dy <= 0.26 * r; dy += 1) for (var dx = -0.56 * r; dx <= 0.56 * r; dx += 1) {
      var x = f.x + dx, y = f.y + dy;
      var mitte = zwischen(roh, w, x, y), s = Math.max(1.3 * stift, 0.23 * r);
      var um = (zwischen(g, w, x - s, y) + zwischen(g, w, x + s, y) +
        zwischen(g, w, x, y - s) + zwischen(g, w, x, y + s)) / 4;
      if (mitte - um > hell && um < schwelle + 0.08 && mitte > dunkel + 0.12) {
        hell = mitte - um;
        glanz = [x, y];
      }
    }
    if (lid) {
      // Split only when the white reflection lies under the pen's footprint.
      var anfang = 0;
      for (var j = 0; j < lid.length; j++) {
        if (glanz && Math.hypot(lid[j][0] - glanz[0], lid[j][1] - glanz[1]) < 1.02 * stift) {
          if (j - anfang > 1) striche.push(lid.slice(anfang, j));
          anfang = j + 1;
        }
      }
      if (lid.length - anfang > 1) striche.push(lid.slice(anfang));
    }
    var ry = 0.63 * r;
    // Leave paper between two sweeps where the photo has a lighter iris.
    // Slant the pen slightly so the dark core does not read as stacked bars.
    var neigung = 0.23;
    for (var y = py - ry + stift * 0.45; y < py + ry; y += stift * 1.16) {
      var lauf = [], rx = 0.72 * r * Math.sqrt(1 - Math.pow((y - py) / ry, 2));
      for (var x = px - rx; x <= px + rx + 0.65; x += 0.65) {
        var q = y + neigung * (x - px);
        if (x <= px + rx && zwischen(g, w, x, q) < schwelle &&
            (!glanz || Math.hypot(x - glanz[0], q - glanz[1]) > 1.45 * stift)) lauf.push([x, q]);
        else if (lauf.length) {
          if (lauf.length > 1) striche.push([lauf[0], lauf[lauf.length - 1]]);
          lauf = [];
        }
      }
    }
    // The iris may have a dark middle tone between pupil and rim. Preserve its
    // gradient with spaced, short arcs. The sharp photo target decides which stay.
    for (var dy = 0.18 * r; dy <= 0.75 * r; dy += 1.52 * stift) {
      var lauf = [], rx = 0.79 * r * Math.sqrt(1 - dy * dy / (r * r));
      for (var dx = -rx; dx <= rx + 1; dx += 1) {
        var x = f.x + dx, y = f.y + dy - 0.17 * r * dx * dx / (rx * rx);
        if (dx <= rx && zwischen(g, w, x, y) < Math.min(0.51, dunkel + 0.37) &&
            (!glanz || Math.hypot(x - glanz[0], y - glanz[1]) > 1.05 * stift)) lauf.push([x, y]);
        else if (lauf.length) {
          if (lauf.length > Math.max(2, 1.05 * stift)) irisSchatten.push(lauf);
          lauf = [];
        }
      }
    }
    f.oeffnung = lid && unterlid ? [lid, unterlid] : null;
    var hellton = Math.max(0.40, 0.5 * (zwischen(g, w, f.x - 1.6 * r, f.y + 0.14 * r) +
      zwischen(g, w, f.x + 1.6 * r, f.y + 0.14 * r)));
    // A few strokes at the eye corners preserve the real shadows that a
    // false reflection used to turn into a round black spot.
    for (var dy = -0.91 * r; dy <= 0.85 * r; dy += 1.52 * stift) {
      var lauf = [], rx = 2.45 * r * Math.sqrt(1 - dy * dy / (1.3 * r * 1.3 * r));
      for (var dx = -rx; dx <= rx + 1; dx += 1) {
        var x = f.x + dx, y = f.y + dy + 0.15 * r * dx * dx / (rx * rx);
        if (dx <= rx && Math.hypot(dx, dy) > r + 0.5 * stift && x >= 0 && x < w - 1 &&
            zwischen(g, w, x, y) < hellton * 0.68) lauf.push([x, y]);
        else if (lauf.length) {
          if (lauf.length > 1.15 * stift) irisSchatten.push(lauf);
          lauf = [];
        }
      }
    }
    for (var y = Math.ceil(f.y - 1.6 * r); y <= f.y + 1.6 * r; y++) {
      for (var x = Math.ceil(f.x - 2.45 * r); x <= f.x + 2.45 * r; x++) {
        if (x < 0 || y < 0 || x >= w || y >= h) continue;
        var dist = Math.hypot((x - f.x) / (2.45 * r), (y - f.y) / (1.6 * r));
        if (dist >= 1) continue;
        var i = y * w + x;
        var tiefe = Math.hypot(x - f.x, y - f.y) < 0.88 * r ? 0.88 : 0.62;
        var tint = tiefe * klemme((hellton - g[i]) / Math.max(0.12, hellton - dunkel));
        if (glanz && Math.hypot(x - glanz[0], y - glanz[1]) < 1.0 * stift) tint = 0;
        augeZiel.push({ i: i, tinte: tint, gewicht: 0.77 * klemme((1 - dist) * 2.8) });
      }
    }
    return striche;
  }

  // Reserve the photographed opening for pupil, iris and lid candidates.
  // Leave the surrounding wrinkles and brow available to normal contours.
  function sperreAugenoeffnung(f, belegt, stift) {
    if (!f.oeffnung) return;
    var oben = f.oeffnung[0], unten = f.oeffnung[1], j = 1, k = 1;
    var start = Math.ceil(Math.max(oben[0][0], unten[0][0]));
    var ende = Math.min(oben[oben.length - 1][0], unten[unten.length - 1][0]);
    for (var x = start; x < ende; x++) {
      while (oben[j][0] < x) j++;
      while (unten[k][0] < x) k++;
      var a = oben[j - 1], b = oben[j], c = unten[k - 1], d = unten[k];
      var y1 = a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]);
      var y2 = c[1] + (d[1] - c[1]) * (x - c[0]) / (d[0] - c[0]);
      if (y1 < y2) belegt.setze([[x, y1], [x, y2]], 0.62 * stift);
    }
  }

  // round glossy dark spots with lighter sides (irises, shiny buttons): filled with short rows, so the eyes look at you;
  // a catchlight stays white. Spots that come in crowds (cloth, leaves) are grain and stay out.
  function kerne(g, roh, gewicht, w, h, S, stift, kleineAugen, kleineLider, irisSchatten, augeZiel) {
    var funde = [], out = [];
    // how much lighter it gets somewhere below a spot (skin under an eye, wrinkles skipped)
    function unten(f, r) {
      var m = 0;
      for (var u = 2; u <= 4; u += 0.25) m = Math.max(m, g[Math.min(h - 1, Math.round(f.y + u * r)) * w + f.x] - f.d);
      return m;
    }
    // Repeated openings can look like eyes. Compare their fine detail after
    // subtracting the surrounding tone so a shadow does not hide repetition.
    function wiederholt(a, b, r) {
      var aa = 0, ab = 0, bb = 0;
      function detail(x, y) {
        return zwischen(g, w, x, y) - 0.25 * (zwischen(g, w, x - r, y) +
          zwischen(g, w, x + r, y) + zwischen(g, w, x, y - r) + zwischen(g, w, x, y + r));
      }
      for (var y = -2; y <= 2; y += 0.5) for (var x = -2; x <= 2; x += 0.5) {
        var dx = x * r, dy = y * r;
        if (Math.min(a.x, b.x) + dx - r < 0 || Math.max(a.x, b.x) + dx + r >= w - 1 ||
            Math.min(a.y, b.y) + dy - r < 0 || Math.max(a.y, b.y) + dy + r >= h - 1) continue;
        var u = detail(a.x + dx, a.y + dy), v = detail(b.x + dx, b.y + dy);
        aa += u * u; ab += u * v; bb += v * v;
      }
      return aa > 0 && bb > 0 && ab > 0.88 * Math.sqrt(aa * bb);
    }

    function seriell(f) {
      if (f.serie !== undefined) return f.serie;
      f.serie = false;
      for (var dx = Math.ceil(2.5 * f.r); dx <= 9 * f.r; dx++) {
        if (wiederholt(f, { x: f.x - dx, y: f.y }, f.r) ||
            wiederholt(f, { x: f.x + dx, y: f.y }, f.r)) {
          f.serie = true;
          break;
        }
      }
      return f.serie;
    }

    // the best two spots that lie like a pair of eyes: level, a face apart, similar size, light skin between them
    function paar(l, klein) {
      var best = [], wert = 0;
      for (var i = 0; i < l.length; i++) for (var j = i + 1; j < l.length; j++) {
        var a = l[i], b = l[j], dx = Math.abs(a.x - b.x), dy = Math.abs(a.y - b.y), r = (a.r + b.r) / 2;
        if (dx < 5 * r || dx > 22 * r || dy > 0.3 * dx || Math.max(a.r, b.r) > 2.5 * Math.min(a.r, b.r)) continue;
        var wange = Math.min(unten(a, r), unten(b, r));
        if (wange < 0.2) continue;
        var steg = 0, flaeche = 0, grundton = (a.d + b.d) / 2;
        for (var t = 0.25; t <= 0.75; t += 0.05) {
          var x = Math.round(a.x + t * (b.x - a.x)), y = a.y + t * (b.y - a.y);
          steg = Math.max(steg, g[Math.round(y - r) * w + x] - grundton);
          if (klein) flaeche += Math.max(0, g[Math.round(y + 2.5 * r) * w + x] - grundton);
        }
        if (steg < 0.25 || (klein && flaeche < 2.0)) continue;
        var v = (a.wert + b.wert + wange) * (1 - 2 * dy / dx);
        if (klein) {
          var gleich = Math.min(a.r, b.r) / Math.max(a.r, b.r);
          var abstand = 1 - 0.45 * klemme((dx / r - 10) / 8);
          v *= gleich * abstand * (1 - 1.5 * Math.abs(a.d - b.d));
        }
        if (v > wert && (!klein || (!seriell(a) && !seriell(b)))) { wert = v; best = [a, b]; }
      }
      return best;
    }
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
    function getrennt(a, max) {
      var eins = [];
      a.sort(function (a, b) { return b.wert - a.wert || a.y - b.y || a.x - b.x; });
      for (var i = 0; i < a.length && eins.length < max; i++) {
        var f = a[i];
        if (eins.every(function (v) { return Math.hypot(v.x - f.x, v.y - f.y) > 1.5 * (v.r + f.r); })) eins.push(f);
      }
      return eins;
    }
    var augen = paar(getrennt(funde, funde.length), false), klein = !augen.length;
    if (klein) {
      // A tiny iris may lose its catchlight at plot resolution. Look for an isolated
      // dark centre, with a bright eye corner and cheek, before accepting a pair.
      var kompakt = [];
      [3, 5].forEach(function (grund) {
        var r = Math.max(2, Math.round(grund * S)), k = Math.round(r * 0.5);
        var innen = mittel(g, w, h, k), um = mittel(g, w, h, 2 * r);
        for (var y = 4 * r; y < h - 4 * r; y++) for (var x = 4 * r; x < w - 4 * r; x++) {
          var i = y * w + x, d = innen[i], senke = um[i] - d;
          if (gewicht[i] < 0.60 || d > 0.38 || senke < 0.16 ||
              d >= innen[i - k] || d > innen[i + k] || d >= innen[i - k * w] || d > innen[i + k * w]) continue;
          var ecke = Math.max(g[i - 2 * r], g[i + 2 * r]);
          var wange = Math.min(um[i + 2 * r * w], (g[i + 2 * r * w - r] + g[i + 2 * r * w + r]) / 2);
          var stirn = um[i - 4 * r * w];
          if (ecke - d < 0.22 || wange - d < 0.20 || wange < 0.46 || stirn < Math.max(d + 0.18, wange - 0.16)) continue;
          kompakt.push({ x: x, y: y, r: r, d: d, wert: senke + wange - d });
        }
      });
      augen = paar(getrennt(kompakt, 64), true);
    }
    var iris = klein ? [] : irisPaar(g, w, h, augen, stift);
    if (iris.length && !iris.some(function (f, i) {
      return Math.hypot(f.x - augen[i].x, f.y - augen[i].y) > 0.9 * augen[i].r;
    })) iris = [];
    if (iris.length) return {
      striche: iris.reduce(function (a, f) { return a.concat(irisStriche(g, roh, w, h, stift, f, irisSchatten, augeZiel)); }, []),
      iris: iris, augen: augen
    };
    var kompakteAugen = klein && augen.length === 2 && Math.min(augen[0].r, augen[1].r) > 1.9 * stift;
    augen.forEach(function (f) {
      if (kompakteAugen) {
        // At this scale a lid and pupil can merge in the broad tone target.
        // Compare the local photo with the pen-width raster around the pair.
        var r = f.r, rx = 1.65 * r, ry = 1.30 * r;
        // The small dark core is reliable, but can touch the eyelid.
        // Offer independently fitted eyelid segments outside its ink.
        var auge = { x: f.x, y: f.y + 0.32 * r, r: 1.16 * r };
        [false, true].forEach(function (untenrum) {
          var lid = lidbogen(g, w, h, auge, untenrum);
          if (!lid) return;
          var lauf = [];
          for (var j = 0; j <= lid.length; j++) {
            var p = lid[j];
            if (p && Math.hypot((p[0] - f.x) * 0.86, p[1] - f.y) > 0.66 * r + 0.55 * stift) lauf.push(p);
            else {
              if (lauf.length >= 4 && laenge(lauf) > 2.2 * stift) kleineLider.push(lauf);
              lauf = [];
            }
          }
        });
        var licht = 0.5 * (g[(f.y + 2 * r) * w + f.x - r] + g[(f.y + 2 * r) * w + f.x + r]);
        for (var y = Math.ceil(f.y - ry); y <= f.y + ry; y++) {
          for (var x = Math.ceil(f.x - rx); x <= f.x + rx; x++) {
            var d = Math.hypot((x - f.x) / rx, (y - f.y) / ry);
            if (d >= 1) continue;
            var i = y * w + x;
            augeZiel.push({ i: i, tinte: 0.78 * klemme((licht - g[i]) / Math.max(0.17, licht - f.d)),
              gewicht: 1.6 * klemme((1 - d) * 2.0) });
          }
        }
      }
      var zurueck = false;
      for (var y = f.y - f.r; y <= f.y + f.r; y += 2) {
        var halb = Math.sqrt(Math.max(0, f.r * f.r - (y - f.y) * (y - f.y))), lauf = [];
        for (var x = Math.round(f.x - halb); x <= f.x + halb + 1; x++) {
          if (x <= f.x + halb && g[y * w + x] < f.d + 0.14) lauf.push(x);
          else if (lauf.length) {
            if (lauf.length > 2) {
              var z = [[lauf[0], y], [lauf[lauf.length - 1], y]];
              if (zurueck) z.reverse();
              if (klein) kleineAugen.push(z);
              else out.push(z);
              zurueck = !zurueck;
            }
            lauf = [];
          }
        }
      }
    });
    return { striche: out, iris: iris, augen: augen };
  }

  // An eye pair gives the local scale and tilt. Establish a diffuse skin
  // reference from the cheeks and bridge before comparing the face shadows.
  function gesichtsfeld(augen, g, w, h) {
    if (augen.length !== 2) return null;
    var a = augen[0], b = augen[1], dx = b.x - a.x, dy = b.y - a.y;
    var d = Math.hypot(dx, dy), cx = 0.5 * (a.x + b.x), cy = 0.5 * (a.y + b.y), ux = dx / d, uy = dy / d;
    if (ux < 0) { ux = -ux; uy = -uy; }
    var probe = [];
    for (var v = 0.15; v <= 0.81; v += 0.16) for (var u = -0.57; u <= 0.60; u += 0.14) {
      var x = cx + d * (u * ux - v * uy), y = cy + d * (v * ux + u * uy);
      if (x >= 0 && x < w - 1 && y >= 0 && y < h - 1) probe.push(zwischen(g, w, x, y));
    }
    probe.sort(function (a, b) { return a - b; });
    var licht = probe[Math.floor(probe.length * 0.76)];
    return { x: cx, y: cy, d: d, ux: ux, uy: uy, licht: licht || 0 };
  }

  // Recover the ridges of thin dark folds and gaps between bright strands.
  // Both flanks must be brighter at the scale of the pen. A one-sided edge
  // would otherwise show up twice, especially on the lips and nose.
  function gesichtsdetails(w, h, S, stift, gesicht, fein, breit, tx, ty, kontrast, frei) {
    if (!gesicht) return [];
    var d = gesicht.d, cx = gesicht.x, cy = gesicht.y, ux = gesicht.ux, uy = gesicht.uy;
    var n = w * h, antwort = new Float32Array(n), tief = new Float32Array(n), hoch = new Float32Array(n);
    var aktiv = [], seite = Math.max(1.3 * stift, 2.4 * S), rand = Math.ceil(seite) + 2;
    for (var y = Math.max(rand, Math.floor(cy - 2.25 * d)); y <= Math.min(h - rand - 1, cy + 1.35 * d); y++) {
      for (var x = Math.max(rand, Math.floor(cx - 1.20 * d)); x <= Math.min(w - rand - 1, cx + 1.20 * d); x++) {
        var i = y * w + x, u = ((x - cx) * ux + (y - cy) * uy) / d, v = ((y - cy) * ux - (x - cx) * uy) / d;
        var zone = u * u / (v < -0.25 ? 1.42 : 0.97) + v * v / (v < -0.25 ? 4.65 : 1.81);
        if (zone > 1 || breit[i] - fein[i] < 0.012 || !frei.frei(x, y)) continue;
        var nx = tx[i] * seite, ny = ty[i] * seite;
        var links = zwischen(fein, w, x - nx, y - ny) - fein[i];
        var rechts = zwischen(fein, w, x + nx, y + ny) - fein[i];
        var relief = Math.min(links, rechts);
        if (relief < 0.006) continue;
        var ton = klemme((0.82 - fein[i]) / 0.35);
        var haar = klemme((-v - 0.28) / 0.52) * klemme((breit[i] - 0.46) / 0.28);
        antwort[i] = Math.min(relief * 2.5, (links + rechts) * 0.46) * Math.max(ton, haar);
        hoch[i] = (0.020 + 0.12 * kontrast[i]) * (1 + 0.52 * zone);
        tief[i] = 0.40 * hoch[i];
        if (antwort[i] > tief[i]) aktiv.push(i);
      }
    }
    return grate(antwort, tx, ty, w, h, tief, hoch, Math.ceil(2.4 * S), true, aktiv).filter(function (k) {
      var l = laenge(k.p);
      return l >= Math.max(3.1 * stift, 7.5 * S) && k.staerke > 0.83;
    }).map(function (k) { return glatt(k.p, 2); });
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
  function rueckkopplung(w, h, S, radius, ton, kanten, laub, gruppen, nachziehen, augeZiel, lider, leitlinie, leeresPapier, diffuseSchatten, kreuzschatten, schattieren, detailsuche) {
    var n = w * h, rt = Math.max(2, Math.round(5 * S)), rk = Math.max(1, Math.round(S));
    var tinte = new Float32Array(n), raster = Stiftraster(w, h), striche = [], kosten = 0;
    function schalten(s, an) {
      var richtung = an ? 1 : -1;
      for (var j = 0; j < s.pixel.length; j++) tinte[s.pixel[j]] += richtung * s.werte[j];
      kosten += richtung * s.kosten;
      s.an = an;
    }
    function aufnehmen(gruppe) {
      gruppe.linien.forEach(function (linie) {
        var s = raster(linie, radius), sum = 0;
        if (!s.pixel.length) return;
        for (var j = 0; j < s.pixel.length; j++) {
          sum += s.werte[j] * (1 + gruppe.unruhe * laub[s.pixel[j]]);
        }
        s.linie = linie;
        s.kosten = gruppe.kosten * sum;
        s.detail = gruppe.detail || false;
        s.schraffur = gruppe.schraffur;
        s.an = false;
        if (gruppe.an) schalten(s, true);
        striche.push(s);
      });
    }
    gruppen.forEach(aufnehmen);
    var arbeit = { zeilen: new Float32Array(n), summe: new Float64Array(w), rand: new Map() };
    var deckung = new Float32Array(n), augenkorrektur = new Float64Array(augeZiel.length);
    var korrektur = new Float32Array(n), kontur = new Float32Array(n), flaeche = new Float32Array(n);
    function mittelwert(src, r, ziel) { return mittel(src, w, h, r, arbeit, ziel); }
    function messpuffer() {
      return { fehler: 0, masse: new Float32Array(n), fein: new Float32Array(n), gross: new Float32Array(n) };
    }
    function messen(ziel) {
      for (var i = 0; i < n; i++) deckung[i] = klemme(tinte[i]);
      var masse = ziel.masse, fein = ziel.fein, gross = ziel.gross;
      mittelwert(deckung, rt, masse);
      mittelwert(masse, rt, masse);
      mittelwert(deckung, rk, fein);
      var fehler = kosten;
      for (var j = 0; j < augeZiel.length; j++) {
        var p = augeZiel[j], d = p.tinte - fein[p.i];
        fehler += p.gewicht * d * d;
        augenkorrektur[j] = p.gewicht * d;
      }
      for (i = 0; i < n; i++) {
        var dt = ton[i] - masse[i], fleck = Math.max(0, masse[i] - 0.59);
        var dk = 0.68 - fein[i], k = kanten[i] * 0.62;
        fehler += dt * dt + 4 * fleck * fleck + k * dk * dk;
        gross[i] = dt;
        masse[i] = dt - 4 * fleck;
        fein[i] = k * dk;
      }
      for (j = 0; j < augeZiel.length; j++) fein[augeZiel[j].i] += augenkorrektur[j];
      // A small local error is less visible than the same error across a
      // whole shadow. The wider tone term balances large forms and reflections.
      mittelwert(gross, 3 * rt, gross);
      for (i = 0; i < n; i++) fehler += 0.64 * gross[i] * gross[i];
      ziel.fehler = fehler;
    }
    var stand = messpuffer(), probe = messpuffer();
    messen(stand);
    function verbessern(runden, details) {
      var zelle = Math.max(5, Math.round(10 * S)), spalten = Math.ceil(w / zelle);
      for (var runde = 0; runde < runden; runde++) {
        mittelwert(stand.masse, rt, korrektur);
        mittelwert(korrektur, rt, korrektur);
        mittelwert(stand.fein, rk, kontur);
        var vorschlaege = [];
        mittelwert(stand.gross, 3 * rt, flaeche);
        mittelwert(flaeche, rt, flaeche);
        mittelwert(flaeche, rt, flaeche);
        for (var i = 0; i < n; i++) korrektur[i] = 2 * (korrektur[i] + kontur[i] + 0.64 * flaeche[i]);
        striche.forEach(function (s) {
          if (details !== s.detail) return;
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
          messen(probe);
          if (probe.fehler < stand.fehler - toleranz) {
            var alt = stand;
            stand = probe; probe = alt; besser = true; break;
          }
          var behalten = versuch < 2 ? Math.floor(anzahl / 2) : 0;
          for (j = behalten; j < anzahl; j++) schalten(vorschlaege[j].s, !vorschlaege[j].s.an);
          anzahl = behalten;
          if (!anzahl) break;
        }
        if (!besser) break;
      }
    }
    verbessern(6, false);
    // Generate another set from the actual tone gaps, once the first contour
    // and hatch pass has settled. The same loss accepts or rejects these strokes.
    var nachzug = nachziehen(stand.masse, tinte);
    if (nachzug.length) {
      aufnehmen({ linien: nachzug, an: false, schraffur: true, kosten: 0.037, unruhe: 1.5 });
      verbessern(2, false);
    }
    verbessern(2, true);
    // Compare the short fitted lids only after the rest of the picture
    // has settled. Dark eye cores can already occupy part of their raster.
    if (lider.length) {
      lider.forEach(function (l) { leitlinie(l, 1.18); });
      aufnehmen({ linien: lider, an: false, kosten: 0.009, unruhe: 0, detail: "lid" });
      messen(stand);
      verbessern(2, "lid");
    }
    var feinlinien = detailsuche(tinte);
    if (feinlinien.length) {
      feinlinien.forEach(function (l) { leitlinie(l, 0.93); });
      aufnehmen({ linien: feinlinien, an: false, kosten: 0.020, unruhe: 1.2, detail: "relief" });
      messen(stand);
      verbessern(2, "relief");
    }
    var schattierung = schattieren(stand.masse, tinte);
    if (schattierung.length) {
      // Only give measured gaps on shaded surfaces a denser target. The
      // initial contour and hatch passes can therefore keep their spacing.
      for (var i = 0; i < n; i++) ton[i] = Math.min(0.55, ton[i] + diffuseSchatten[i] + kreuzschatten[i]);
      aufnehmen({ linien: schattierung, an: false, kosten: 0.020, unruhe: 1, detail: "ton" });
      messen(stand);
      verbessern(2, "ton");
    }
    if (leeresPapier) {
      // Revisit only hatching that mostly covers an empty photographic
      // surround. Keep the rest of the settled drawing available as context.
      var anzahl = 0;
      striche.forEach(function (s) {
        if (!s.an || !s.schraffur) return;
        var papier = 0, flaeche = 0;
        for (var j = 0; j < s.pixel.length; j++) {
          papier += leeresPapier[s.pixel[j]] * s.werte[j];
          flaeche += s.werte[j];
        }
        if (papier > 0.23 * flaeche) {
          s.detail = "papier";
          anzahl++;
        }
      });
      if (anzahl) {
        for (var i = 0; i < n; i++) ton[i] *= 1 - 0.95 * leeresPapier[i];
        messen(stand);
        verbessern(2, "papier");
      }
    }
    return striche.filter(function (s) { return s.an; }).map(function (s) { return s.linie; });
  }

  // Recover an isolated, round silhouette from a pale surround. The fit is
  // validated on both sides of the boundary, so an oval crop or a bright
  // patch inside a larger subject cannot set the hatch direction.
  function rundeFlaeche(g, w, h) {
    var schritt = Math.max(2, Math.floor(Math.min(w, h) / 120));
    var rand = Math.max(schritt, Math.round(0.035 * Math.min(w, h)));
    var randwerte = [];
    for (var x = rand; x < w - rand; x += schritt) randwerte.push(g[rand * w + x], g[(h - 1 - rand) * w + x]);
    for (var y = rand; y < h - rand; y += schritt) randwerte.push(g[y * w + rand], g[y * w + w - 1 - rand]);
    randwerte.sort(function (a, b) { return a - b; });
    var papier = randwerte[randwerte.length >> 1];
    if (papier < 0.63 || randwerte[Math.floor(0.15 * randwerte.length)] < papier - 0.18) return null;
    var schwelle = papier - 0.23, n = 0, sx = 0, sy = 0, sxx = 0, syy = 0;
    for (var y = rand; y < h - rand; y += schritt) for (var x = rand; x < w - rand; x += schritt) {
      if (g[y * w + x] >= schwelle) continue;
      n++; sx += x; sy += y; sxx += x * x; syy += y * y;
    }
    var anteil = n * schritt * schritt / (w * h);
    if (anteil < 0.13 || anteil > 0.66) return null;
    var cx = sx / n, cy = sy / n;
    var rx = 2 * Math.sqrt(sxx / n - cx * cx), ry = 2 * Math.sqrt(syy / n - cy * cy);
    if (Math.min(rx, ry) < 0.70 * Math.max(rx, ry)) return null;
    var schnitt = 0, vereinigt = 0, umriss = 0;
    for (var y = rand; y < h - rand; y += schritt) for (var x = rand; x < w - rand; x += schritt) {
      var dx = (x - cx) / rx, dy = (y - cy) / ry, innen = dx * dx + dy * dy < 1;
      var dunkel = g[y * w + x] < schwelle;
      if (innen || dunkel) vereinigt++;
      if (innen && dunkel) schnitt++;
    }
    for (var j = 0; j < 32; j++) {
      var a = j * Math.PI / 16, dx = Math.cos(a) * rx, dy = Math.sin(a) * ry;
      var x = cx + 1.08 * dx, y = cy + 1.08 * dy;
      if (x >= 0 && x < w - 1 && y >= 0 && y < h - 1 &&
          zwischen(g, w, x, y) - zwischen(g, w, cx + 0.88 * dx, cy + 0.88 * dy) > 0.10) umriss++;
    }
    if (schnitt < 0.81 * vereinigt || umriss < 23) return null;
    return { x: cx, y: cy, rx: rx, ry: ry };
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
    var flachesBild = perzentil(gewicht, 1) === 0;
    if (flachesBild) gewicht.fill(top);                   // nothing to tell apart (one flat tone)
    for (i = 0; i < n; i++) {
      var xx = (i % w) / w - 0.5, yy = ((i / w) | 0) / h - 0.5;
      gewicht[i] = klemme((gewicht[i] / top - 0.12) / 0.5) * (1 - 0.35 * klemme((Math.hypot(xx, yy) - 0.38) / 0.25));
    }

    // The mask is a prior for the subject. Preserve sharp structures and dark masses outside it.
    var bildgewicht = gewicht;
    if (maske) {
      var motiv = gauss(maske, w, h, 3 * S);
      gewicht = new Float32Array(n);
      for (i = 0; i < n; i++) gewicht[i] = Math.max(bildgewicht[i] * 0.84, motiv[i] * 0.94);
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
    var kohaerenz = new Float32Array(n), textur = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var energie = Math.max(0, wxx[i] + wyy[i]);
      var d = wxx[i] - wyy[i], e = 2 * wxy[i];
      var ko = klemme(Math.sqrt(d * d + e * e) / (energie + 1e-9));
      kohaerenz[i] = ko;
      var korn = klemme((0.55 - ko) / 0.28) * klemme((kontrast[i] - 0.055) / 0.06);
      textur[i] = korn * klemme((Math.sqrt(energie) * S - 0.011) / 0.024);
      // Leave coherent edges and quiet light areas intact, including when pale foliage is nearby.
      laub[i] = korn * Math.max(klemme((0.54 - masse[i]) / 0.16),
        0.44 * klemme((Math.sqrt(energie) * S - 0.011) / 0.027));
    }
    laub = mittel(mittel(laub, w, h, rUm), w, h, rUm);
    textur = mittel(textur, w, h, rUm);

    // Only substantial boundaries should interrupt the continuous grading on
    // mottled surfaces. Measure the fine, directionless signal separately.
    var koernig = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var g2 = Math.sqrt(Math.max(0, wxx[i] + wyy[i])) * S;
      koernig[i] = klemme((0.63 - kohaerenz[i]) / 0.44) *
        klemme((g2 - 0.006) / 0.013) * klemme((0.10 - kontrast[i]) / 0.051);
    }
    // Separate the direction of broad shading from scratches and spots on its
    // surface. Two running averages leave a smoothly varying hatch direction.
    var rundung = gradient(mittel(mittel(masse, w, h, 5 * rUm), w, h, 5 * rUm), w, h);
    var a = gauss(klar, w, h, Math.max(0.9, 1.4 * S)), b = gauss(klar, w, h, Math.max(0.9, 1.4 * S) * 2.2);
    var rohM = mittel(gr.m, w, h, Math.max(3, Math.round(10 * S)));
    var struktur = feineStruktur(nahbild, a, b, rohM, kontrast, w, h, S, stift), gitter = [];
    var rundform = rundeFlaeche(weit, w, h), rundMaske = rundform && new Float32Array(n);
    if (rundform) {
      for (i = 0; i < n; i++) {
        var dx = (i % w - rundform.x) / rundform.rx, dy = (((i / w) | 0) - rundform.y) / rundform.ry;
        rundMaske[i] = klemme((1.02 - dx * dx - dy * dy) / 0.21);
      }
    }
    var belegt = Belegung(w, h), linien = [], kantenreserve = [], schwer = [], tragend = [];
    var kanten = new Float32Array(n), guide = Stiftraster(w, h);
    var kleineAugen = [], kleineLider = [], irisSchatten = [], augeZiel = [];
    var auge = kerne(nahbild, roh, gewicht, w, h, S, stift, kleineAugen, kleineLider, irisSchatten, augeZiel);
    var fuell = auge.striche, irisfrei = Belegung(w, h);
    if (auge.iris.length) fuell.forEach(function (l) { irisfrei.setze(l, 0.72 * stift); });
    auge.iris.forEach(function (f) {
      sperreAugenoeffnung(f, irisfrei, stift);
      sperreAugenoeffnung(f, belegt, stift);
      irisfrei.setze([[f.x, f.y]], f.r + 0.55 * stift);
      belegt.setze([[f.x, f.y]], f.r + 0.92 * stift);
    });
    function leitlinie(p, staerke) {
      var f = guide(p, stift * 0.5 + 2.1 * S);
      for (var j = 0; j < f.pixel.length; j++) {
        var k = f.pixel[j];
        kanten[k] = Math.max(kanten[k], f.werte[j] * staerke);
      }
    }
    // lines from one response: strongest first, parts that lie on an earlier line are cut away
    function nimm(ketten, minlen, abstand, ziel, frei, reserve) {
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
            // Short, weak marks in a busy patch remain subordinate to longer boundaries.
            var kleinteilig = textur[j] * (1 - 0.75 * haupt[j]) * klemme((2.1 - k.staerke) / 0.85);
            var soll = minlen * (1 + 3.5 * (1 - fokus) + 1.2 * (1 - haupt[j]) + 2.4 * laub[j] + 4.5 * kleinteilig) / Math.min(1.8, Math.max(0.7, k.staerke));
            soll += 26 * S * koernig[j] * klemme((1.89 - k.staerke) / 0.80);
            if (rundMaske) soll *= 1 + 3.2 * rundMaske[j] * klemme((2.3 - k.staerke) / 1.4);
            var gerade = Math.hypot(e[0] - a[0], e[1] - a[1]) > 0.995 * l;
            // short crooked scraps are grain (cloth, leaves), not form
            var krumm = l < 45 * S && Math.hypot(e[0] - a[0], e[1] - a[1]) < 0.7 * l && k.staerke < 1.6;
            if (l >= soll && !krumm && !(gerade && gewicht[j] < 0.35)) {
              var fein = glatt(stueck, 3);
              ziel.push(fein); frei.setze(fein, abstand);
              leitlinie(fein, (reserve ? 0.66 : 0.82) * klemme(k.staerke * 0.75) * (1 - 0.55 * laub[j]));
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
        for (var i = 0; i < p.length; i++) { if (frei.frei(p[i][0], p[i][1]) && irisfrei.frei(p[i][0], p[i][1])) stueck.push(p[i]); else fertig(); }
        fertig();
      });
    }

    // 1) thin dark lines (eyelids, wrinkles, windows, seams): valleys of a difference of Gaussians
    struktur.linien.forEach(function (l) {
      if (!l.every(function (p) { return irisfrei.frei(p[0], p[1]); })) return;
      gitter.push(l);
      leitlinie(l, 0.68);
      belegt.setze(l, 0.76 * stift);
    });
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
    for (i = 0; i < n; i++) {
      var t2 = (0.020 / Math.max(0.6, S) * strenge + 0.95 * rohM[i]) * (1 + 0.8 * (1 - gewicht[i])) * (1 + 0.2 * (1 - haupt[i])) * (1 + 0.7 * laub[i]);
      hoch[i] = t2; tief[i] = t2 * 0.5;
    }
    nimm(grate(gr.m, nx, ny, w, h, tief, hoch), 18 * S, Math.max(4 * S, stift), linien, belegt, false);

    fuell.forEach(function (l) {
      belegt.setze(l, Math.max(2, 0.8 * stift));
      leitlinie(l, auge.iris.length ? 1.22 : 0.42);
    });
    kleineAugen.forEach(function (l) { leitlinie(l, 0.96); });

    // Reserve: coherent edges that the strict first pass skipped, plus bright strands and
    // wider dark ridges. Exclude the immediate footprint of the main contours.
    var frei = Belegung(w, h);
    linien.concat(fuell, gitter).forEach(function (l) { frei.setze(l, Math.max(2.2 * S, stift)); });
    for (i = 0; i < n; i++) {
      hoch[i] = 0.67 * hoch[i]; tief[i] = 0.47 * hoch[i];
    }
    nimm(grate(gr.m, nx, ny, w, h, tief, hoch), 18 * S, Math.max(4.1 * S, stift), kantenreserve, frei, true);

    var breit = gauss(klar, w, h, 5.2 * S);
    for (i = 0; i < n; i++) {
      var d = a[i] - b[i];
      tal[i] = Math.max(d * (0.5 + 0.5 * a[i]), breit[i] - b[i]);
      var dxy = fxx[i] - fyy[i], e = 2 * fxy[i];
      var ko = Math.sqrt(dxy * dxy + e * e) / (fxx[i] + fyy[i] + 1e-9);
      var hellerFaden = klemme((a[i] - 0.40) / 0.32) * ko;
      hoch[i] = (0.016 + 0.16 * kontrast[i]) * strenge * (1 + 1.3 * laub[i]) * (1 + 0.75 * (1 - ko) - 0.39 * hellerFaden);
      tief[i] = 0.48 * hoch[i];
    }
    nimm(grate(tal, tx, ty, w, h, tief, hoch), 10 * S, Math.max(3.8 * S, stift), kantenreserve, frei, true);

    // Find bright strand crests with a wider surround. The local strand direction
    // is measured at its own scale even when a wider tensor sees many crossing strands.
    for (i = 0; i < n; i++) {
      var dxy = fxx[i] - fyy[i], e = 2 * fxy[i];
      var ko = Math.sqrt(dxy * dxy + e * e) / (fxx[i] + fyy[i] + 1e-9);
      var hellerFaden = klemme((a[i] - 0.38) / 0.32) * klemme((ko - 0.20) / 0.55);
      tal[i] = Math.max(0, a[i] - b[i], (b[i] - breit[i]) * 0.80) * hellerFaden;
      hoch[i] = (0.008 + 0.10 * kontrast[i]) * strenge * (1 + 1.8 * laub[i] + 1.6 * textur[i]);
      tief[i] = 0.36 * hoch[i];
    }
    nimm(grate(tal, tx, ty, w, h, tief, hoch, Math.ceil(3.1 * S)), 13 * S, Math.max(4.3 * S, 1.15 * stift), kantenreserve, frei, true);

    var gesicht = gesichtsfeld(auge.augen, weit, w, h);
    var relief = gesichtsdetails(w, h, S, stift, gesicht, nahbild, b, tx, ty, kontrast, irisfrei);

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
      nimm(grate(tal, tx, ty, w, h, tief, hoch), 11 * S, Math.max(3.4 * S, stift), kantenreserve, Belegung(w, h), true);
      // Include near misses even if an existing photo contour blocked the card's path.
      for (i = 0; i < n; i++) kanten[i] = Math.max(kanten[i], 0.68 * klemme((tal[i] - 0.12) / 0.58) * (1 - 0.65 * laub[i]));
    }

    // 3) tone: engraving lines along the forms, only where really dark
    var ton = gauss(roh, w, h, 4 * S), ab = Math.max(0.3, (o.abstand || 4) / 4) * S;
    var d1 = new Float32Array(n), d2 = new Float32Array(n), d3 = new Float32Array(n);
    var dAkzent = new Float32Array(n), akzentwinkel = new Float32Array(n), tonziel = new Float32Array(n);
    var klein = new Float32Array(n);
    var diffuseSchatten = new Float32Array(n), kreuzschatten = new Float32Array(n);
    for (i = 0; i < n; i++) klein[i] = klemme((breit[i] - a[i] - 0.026) / 0.12) * klemme((0.79 - a[i]) / 0.35);
    var dichtKlein = mittel(mittel(klein, w, h, rUm), w, h, rUm);
    var form = mittel(koernig, w, h, rUm);
    var feinruhe = struktur.zonen && mittel(gr.m, w, h, Math.max(2, Math.round(2.6 * S)));
    var leeresPapier = feinruhe && new Float32Array(n);
    var dunkelkerne = [], kernabstand = Math.max(2, Math.round(0.82 * stift));
    var schwarz = Math.min(0.56, Math.max(0.38, perzentil(ton, 0.6))) + 0.12 * tonk;   // a dark picture is not hatched all over
    var weich = gauss(roh, w, h, 11 * S);                                 // tone of whole masses
    var nahLaub = mittel(mittel(laub, w, h, 2 * rUm), w, h, 2 * rUm);
    for (i = 0; i < n; i++) {
      if ((bx || by) && imRand(i)) { kanten[i] = 0; continue; }
      var glatten = Math.max(laub[i], 0.5 * textur[i] * (1 - haupt[i]), 0.66 * koernig[i]);
      var t = ton[i] + (weich[i] - ton[i]) * glatten;
      // Model the surface with its underlying tone where the photographic
      // microtexture has weak direction. Local highlights keep the raw signal.
      var unterton = form[i] * klemme(1.3 - 1.4 * kohaerenz[i]) * klemme((Math.min(haupt[i], bildgewicht[i]) - 0.41) / 0.40);
      t += 0.62 * unterton * (masse[i] - t);
      // Preserve the paper at a highlight on a shaded surface even when the
      // lower-frequency modelling around it still calls for ink.
      var glanz = klemme((ton[i] - weich[i] - 0.038) / 0.14) * klemme((ton[i] - 0.48) / 0.29);
      // A broad specular centre should stay visible without whitening the
      // diffuse shading around it. Compare both scales on the subject.
      var spiegelung = klemme((ton[i] - masse[i] - 0.125) / 0.15) *
        klemme((ton[i] - 0.60) / 0.21) * klemme((0.55 - masse[i]) / 0.18);
      glanz = Math.max(glanz, 0.55 * spiegelung * klemme((form[i] - 0.06) / 0.32));
      var rund = rundMaske ? rundMaske[i] : 0;
      if (rund) {
        // Separate fine mottling from the diffuse change in tone across the surface.
        t += rund * (0.50 * (weich[i] - t) + 0.34 * (masse[i] - t));
        glanz = Math.max(glanz, rund * klemme((ton[i] - masse[i] - 0.11) / 0.23) *
          klemme((ton[i] - 0.50) / 0.32));
      }
      t += (1 - t) * 0.8 * glanz;
      var ruhiggrund = klemme((0.0065 - rohM[i] * S) / 0.0053) * klemme((t - 0.185) / 0.12);
      var ruhe = struktur.zonen ? struktur.zonen[Math.floor(i / w / struktur.zelle) * struktur.spalten +
        Math.floor(i % w / struktur.zelle)] : 0;
      ruhiggrund *= flachesBild ? 0 : klemme((ruhe - 0.018) / 0.11);
      // The soft surroundings of a fine grid need empty paper. The local
      // variation test leaves the grid bars themselves outside the suppression.
      ruhiggrund = Math.max(ruhiggrund, klemme((ruhe - 0.035) / 0.16) *
        klemme((0.045 - kontrast[i]) / 0.030) * klemme((0.012 - rohM[i] * S) / 0.009));
      if (motiv) ruhiggrund *= 1 - 0.72 * motiv[i];
      // Keep paper outside fine structure where even the small photographic
      // neighbourhood has very little variation.
      if (leeresPapier) leeresPapier[i] = klemme((ruhe - 0.030) / 0.085) *
        klemme((0.009 - feinruhe[i] * S) / 0.0055);
      var dunkel = klemme((schwarz - t) / (schwarz - 0.08));              // 0 at the limit, 1 = black
      dunkel *= 0.12 + 0.88 * gewicht[i];
      var h1 = klemme(haupt[i] * 1.6 - 0.3);                             // 1 = subject, 0 = surroundings
      // a black area in the middle belongs to the subject even where it shows no detail (a dark coat)
      var schwarzfleck = klemme((0.15 - ton[i]) / 0.06) * klemme(mitte[i] * 2 - 1) * (1 - klemme(nahLaub[i] * 6));
      if (schwarzfleck > 0) { dunkel = Math.max(dunkel, klemme((schwarz - t) / (schwarz - 0.08)) * schwarzfleck); h1 = Math.max(h1, schwarzfleck); }
      var eng = Math.max(1.55 * stift, (4.1 + 3.8 * (1 - h1) + 1.2 * laub[i]) * ab);
      dunkel *= 1 - 0.93 * ruhiggrund;
      if (dunkel > 0.16) d1[i] = Math.min(Math.max(eng, 15 * ab), eng / Math.pow(dunkel, 1.2));
      if (dunkel > 0.61 && h1 > 0.6 && gewicht[i] > 0.45 && nahLaub[i] < 0.14 && kontrast[i] > 0.036)
        d2[i] = Math.min(Math.max(2.45 * stift, 13 * ab), Math.max(2.45 * stift, 7.5 * ab / Math.pow((dunkel - 0.4) * 2, 0.9)));
      var schattenziel = klemme((0.77 + 0.12 * tonk - t) / 0.74);
      var tiefe = 0.535 * klemme(1.25 - 0.48 * ab / S);
      var ruhig = 1 - klemme(kontrast[i] / 0.1);
      var papier = Math.max(schwarzfleck * 0.84, (0.20 + 0.80 * gewicht[i]) * (1 - 0.25 * ruhig * (1 - haupt[i] * 0.55)));
      if (motiv) papier *= 1 - 0.24 * (1 - motiv[i]) * (0.60 + 0.40 * ruhig);
      tonziel[i] = tiefe * papier * Math.pow(schattenziel, 1.25) * (1 - 0.27 * laub[i]) * (1 - 0.90 * ruhiggrund);
      // Set off pale shapes with ink on their darker side. A soft silhouette
      // can read through nearby tone while its light strands stay on the paper.
      var saum = Math.min(klemme((umfeld[i] - t - 0.035) / 0.12), klemme((umfeld[i] - 0.42) / 0.24));
      saum *= klemme((0.53 - t) / 0.17) * (1 - 0.8 * laub[i]);
      tonziel[i] = Math.max(tonziel[i], 0.76 * tiefe * saum * (1 - ruhiggrund));
      var flaeche = form[i] * klemme((haupt[i] - 0.39) / 0.38) * (1 - glanz);
      if (tonziel[i] > 0.054 - 0.04 * flaeche) tonziel[i] += 0.105 * flaeche * klemme((0.71 - t) / 0.35);
      diffuseSchatten[i] = 0.21 * flaeche * klemme((Math.min(haupt[i], bildgewicht[i]) - 0.50) / 0.34) *
        klemme((0.69 - t) / 0.25) * klemme((0.71 - weich[i]) / 0.24) * (1 - laub[i]) * (1 - ruhiggrund) * klemme((0.23 - tonziel[i]) / 0.095);
      if (rund) {
        var kugelton = klemme((0.79 - t) / 0.73);
        tonziel[i] = tonziel[i] * (1 - rund) + rund * tiefe * Math.pow(kugelton, 1.38);
        diffuseSchatten[i] *= 1 - rund;
      }
      if (tonziel[i] > 0.075 - 0.047 * flaeche && !d3[i] && (rund <= 0.1 || glanz <= 0.66))
        d3[i] = Math.max(1.8 * stift, eng, stift / (1.45 * tonziel[i]));
      if (rund > 0.1) {
        // Vary spacing continuously across the diffuse mids and stop at
        // the photographed reflection. The tone loop still accepts strokes
        // against the same physical raster.
        var deckung = 0.86 * tiefe * Math.pow(klemme((0.89 - t) / 0.79), 1.24);
        tonziel[i] = tonziel[i] * (1 - 0.80 * rund) + 0.80 * rund * deckung;
        d1[i] = deckung > 0.058 ? Math.max(1.75 * stift, stift / (1.19 * deckung)) : 0;
        d3[i] = deckung > 0.035 ? Math.max(2.2 * stift, stift / (1.18 * deckung)) : 0;
        if (glanz > 0.66) d1[i] = d2[i] = d3[i] = 0;
      }
      if (gesicht && gesicht.licht > 0.40) {
        var gx = i % w - gesicht.x, gy = ((i / w) | 0) - gesicht.y;
        var u = (gx * gesicht.ux + gy * gesicht.uy) / gesicht.d;
        var v = (gy * gesicht.ux - gx * gesicht.uy) / gesicht.d;
        var e = u * u / 0.91 + Math.pow((v - 0.29) / 1.17, 2);
        if (e < 1 && v > 0.18) {
          var haut = klemme((1 - e) * 2.3) * klemme((weich[i] - 0.28) / 0.15) *
            klemme((v - 0.18) / 0.23) * (1 - 0.82 * laub[i]);
          var deckung = 0.31 * haut * Math.pow(klemme((gesicht.licht + 0.033 - weich[i]) / 0.34), 1.23) * (1 - glanz);
          if (deckung > 0.063) {
            tonziel[i] = Math.max(tonziel[i], deckung);
            var gesichtsabstand = Math.max(2.15 * stift, stift / (1.60 * deckung));
            d3[i] = d3[i] ? Math.min(d3[i], gesichtsabstand) : gesichtsabstand;
          }
        }
      }
      // A late second layer is reserved for shadow pockets that still
      // lack ink. A photographed dark side and a quieter immediate
      // surface keep cross-hatching off the background and fine texture.
      kreuzschatten[i] = 0.20 * klemme((0.39 - t) / 0.25) *
        klemme((Math.max(umfeld[i], masse[i]) - t - 0.025) / 0.16) *
        klemme((haupt[i] - 0.62) / 0.32) * klemme((bildgewicht[i] - 0.51) / 0.35) *
        klemme((0.30 - nahLaub[i]) / 0.24) * (1 - 0.9 * glanz) * (1 - ruhiggrund);
      // Small, dark details have a separate narrow target. The broad tone blur alone
      // would average a pupil or lid into nearby skin. Use local contrast for their seeds.
      // Many small dark peaks in the same neighbourhood read as texture from a distance.
      // Keep isolated peaks and coherent dark bands available as individual strokes.
      var unruhe = klemme((dichtKlein[i] - 0.085) / 0.24) * (1 - 0.5 * kohaerenz[i]);
      var fokus = gewicht[i] * gewicht[i];
      var detaildunkel = klein[i] * (1 - 0.87 * unruhe) * (1 - 0.72 * laub[i]) * (0.24 + 0.76 * fokus);
      detaildunkel *= (1 - 0.75 * koernig[i]) * (1 - glanz) * (1 - 0.85 * rund);
      if (detaildunkel > 0.29 && irisfrei.frei(i % w, (i / w) | 0)) {
        kanten[i] = Math.max(kanten[i], 1.34 * detaildunkel);
        tonziel[i] += 0.12 * detaildunkel;
        dAkzent[i] = Math.max(1.38 * stift, 2.8 * ab);
        akzentwinkel[i] = 0.5 * Math.atan2(-2 * fxy[i], fyy[i] - fxx[i]);
        var x = i % w, y = (i / w) | 0, k = kernabstand;
        if (detaildunkel > 0.52 && x >= k && x < w - k && y >= k && y < h - k &&
            a[i] < a[i - k] && a[i] <= a[i + k] && a[i] < a[i - k * w] && a[i] <= a[i + k * w]) {
          // A dark core can fit only one short pen mark, even when there is no room for a streamline.
          var halbe = 0.55 * stift, dx = halbe * Math.cos(akzentwinkel[i]), dy = halbe * Math.sin(akzentwinkel[i]);
          dunkelkerne.push([[x - dx, y - dy], [x + dx, y + dy]]);
        }
      }
    }
    // direction: along the forms where they are clear, else the chosen angle; averaged as double angles
    var w0 = (o.winkel == null ? 45 : o.winkel) * Math.PI / 180, c0 = Math.cos(2 * w0), s2 = Math.sin(2 * w0);
    var kx = new Float32Array(n), ky = new Float32Array(n), grob = gradient(weich, w, h);
    var gross = gradient(masse, w, h);
    for (i = 0; i < n; i++) {
      var d = wxx[i] - wyy[i], e = 2 * wxy[i], m = Math.sqrt(d * d + e * e), coh = m / (wxx[i] + wyy[i] + 1e-9);
      var staerke = klemme((coh - 0.2) / 0.5) * klemme(Math.sqrt(Math.max(0, wxx[i] + wyy[i])) / 0.02) * klemme(haupt[i] * 2 - 0.4) * (1 - laub[i]) * (1 - 0.72 * koernig[i]);   // else the plain angle
      // tangent = normal + 90 degrees -> double angle + 180 degrees
      var gx = grob.x[i], gy = grob.y[i], g2 = gx * gx + gy * gy;
      var grossform = (0.35 - 0.24 * form[i]) * klemme(grob.m[i] * S / 0.011) * (1 - 0.55 * staerke);
      // A mask marks the subject, but broad form-directed shading also
      // needs photographic evidence of a well-defined surface.
      var vordergrund = klemme((Math.min(haupt[i], bildgewicht[i]) - 0.38) / 0.45);
      var f = (0.24 + (0.92 - 0.63 * vordergrund) * form[i]) * (1 - 0.8 * staerke) * klemme(gross.m[i] * S / 0.005);
      var ux = gross.x[i], uy = gross.y[i], u2 = ux * ux + uy * uy || 1;
      var rx = rundung.x[i], ry = rundung.y[i], r2 = rx * rx + ry * ry || 1;
      var rund = klemme(form[i] * 2.8) * vordergrund * (1 - 0.8 * staerke) * klemme(rundung.m[i] * S / 0.0025);
      kx[i] = 0.19 * c0 - rund * (rx * rx - ry * ry) / r2 - staerke * (m ? d / m : 0) - grossform * (g2 ? (gx * gx - gy * gy) / g2 : 0) - f * (ux * ux - uy * uy) / u2;
      ky[i] = 0.19 * s2 - rund * 2 * rx * ry / r2 - staerke * (m ? e / m : 0) - grossform * (g2 ? 2 * gx * gy / g2 : 0) - f * 2 * ux * uy / u2;
    }
    var rF = Math.max(3, Math.round(16 * S));
    kx = mittel(mittel(kx, w, h, rF), w, h, rF); ky = mittel(mittel(ky, w, h, rF), w, h, rF);
    var winkel = new Float32Array(n), quer = new Float32Array(n);
    var kurveX = Math.cos(0.52 * w0), kurveY = Math.sin(0.52 * w0);
    for (i = 0; i < n; i++) {
      winkel[i] = 0.5 * Math.atan2(ky[i], kx[i]) + 0.42 * (weich[i] - 0.33);
      if (rundMaske && rundMaske[i]) {
        // A family of nested arcs spans the surface without converging to
        // a pole. Its tangent bends more as it approaches the sides.
        var x = (i % w - rundform.x) / rundform.rx, y = (((i / w) | 0) - rundform.y) / rundform.ry;
        var u = kurveX, v = kurveY;
        var querlage = x * u + y * v, hoehe = y * u - x * v;
        var gw = 1.15 * querlage * (1 + 0.42 * hoehe), gh = 1 + 0.24 * querlage * querlage;
        var gx = (u * gw - v * gh) / rundform.rx, gy = (v * gw + u * gh) / rundform.ry;
        var g2 = gx * gx + gy * gy || 1, blend = 0.92 * rundMaske[i], a0 = winkel[i] * 2;
        winkel[i] = 0.5 * Math.atan2((1 - blend) * Math.sin(a0) - blend * 2 * gx * gy / g2,
          (1 - blend) * Math.cos(a0) - blend * (gx * gx - gy * gy) / g2);
      }
      quer[i] = winkel[i] + Math.PI / 3;
    }
    // Give predicted long, well-supported contours a pen-width gap in the hatch field.
    tragend.forEach(function (l) { belegt.setze(l, Math.max(stift, 2.2 * S)); });
    var schatten = stromlinien(w, h, winkel, d1, belegt, 14 * S, 170 * S, 3);
    var kreuz = stromlinien(w, h, quer, d2, belegt, 13 * S, 36 * S, 3);
    var nachschatten = stromlinien(w, h, winkel, d3, belegt, 22 * S, 106 * S, 3);
    var akzente = dunkelkerne.concat(stromlinien(w, h, akzentwinkel, dAkzent, Belegung(w, h), 4.5 * S, 9 * S, 2));
    schatten = schatten.filter(function (l) {                             // around the subject only calm long strokes, no ticks
      var q = l[l.length >> 1];
      return mitte[(q[1] | 0) * w + (q[0] | 0)] > 0.6 || laenge(l) > 45 * S;
    });

    var tol = o.tol == null ? 0.35 : o.tol;
    function vereinfachen(l) {
      return einfach(l, tol).map(function (p) { return [Math.min(w - 1, Math.max(0, p[0])), Math.min(h - 1, Math.max(0, p[1]))]; });
    }
    function nachziehen(rest, tinte) {
      var abstand = new Float32Array(n), puffer = mittel(tinte, w, h, Math.max(1, Math.round(0.65 * stift)));
      for (var i = 0; i < n; i++) {
        if (d3[i] && rest[i] > 0.072 && puffer[i] < 0.14)
          abstand[i] = Math.max(2.4 * stift, stift / (1.7 * rest[i]));
      }
      return stromlinien(w, h, winkel, abstand, { frei: function (x, y) {
        return puffer[(y + 0.5 | 0) * w + (x + 0.5 | 0)] < 0.14 && irisfrei.frei(x, y);
      } }, 21 * S, 68 * S, 4).map(vereinfachen);
    }
    function schattieren(rest, tinte) {
      var abstand = new Float32Array(n), puffer = mittel(tinte, w, h, Math.max(1, Math.round(0.9 * stift)));
      for (var i = 0; i < n; i++) {
        var mangel = rest[i] + diffuseSchatten[i];
        if (diffuseSchatten[i] > 0.019 && mangel > 0.066 && puffer[i] < 0.12)
          abstand[i] = Math.max(3.0 * stift, stift / (1.1 * mangel));
      }
      var rundlinien = stromlinien(w, h, winkel, abstand, { frei: function (x, y) {
        return puffer[(y + 0.5 | 0) * w + (x + 0.5 | 0)] < 0.12 && irisfrei.frei(x, y);
      } }, 25 * S, 76 * S, 3);
      abstand.fill(0);
      for (var i = 0; i < n; i++) {
        var mangel = rest[i] + kreuzschatten[i];
        if (kreuzschatten[i] > 0.023 && mangel > 0.087)
          abstand[i] = Math.max(3.1 * stift, stift / (1.42 * mangel));
      }
      var kreuzlinien = stromlinien(w, h, quer, abstand, irisfrei, 14 * S, 38 * S, 3);
      return rundlinien.concat(kreuzlinien).map(vereinfachen);
    }
    function detailsuche(tinte) {
      if (!relief.length) return relief;
      var puffer = mittel(tinte, w, h, Math.max(1, Math.round(0.9 * stift)));
      function luecke(p) { return puffer[(p[1] + 0.5 | 0) * w + (p[0] + 0.5 | 0)] < 0.18 && irisfrei.frei(p[0], p[1]); }
      var linien = [];
      relief.forEach(function (l) {
        var stueck = [];
        for (var j = 0; j <= l.length; j++) {
          if (j < l.length && luecke(l[j])) stueck.push(l[j]);
          else {
            if (stueck.length > 3 && laenge(stueck) >= Math.max(3.2 * stift, 8 * S))
              linien.push(vereinfachen(stueck));
            stueck = [];
          }
        }
      });
      return linien;
    }
    var gruppen = [
      { linien: linien,         an: true,  kosten: 0.010, unruhe: 1.8 },
      { linien: gitter,         an: true,  kosten: 0.020, unruhe: 1.4 },
      { linien: fuell,          an: true,  kosten: 0.003, unruhe: 0 },
      { linien: schatten,       an: true, schraffur: true,  kosten: 0.018, unruhe: 0.3 },
      { linien: kantenreserve, an: false, kosten: 0.026, unruhe: 3.5 },
      { linien: schwer,        an: false, kosten: 0.041, unruhe: 2 },
      { linien: irisSchatten,  an: false, kosten: 0.012, unruhe: 0 },
      { linien: kleineAugen,   an: true,  kosten: 0.005, unruhe: 0, detail: true },
      { linien: akzente,       an: false, kosten: 0.061, unruhe: 2.5, detail: true },
      { linien: kreuz,         an: false, schraffur: true, kosten: 0.045, unruhe: 1 },
      { linien: nachschatten,  an: false, schraffur: true, kosten: 0.026, unruhe: 0.8 }
    ];
    gruppen.forEach(function (gruppe) {
      gruppe.linien = gruppe.linien.map(vereinfachen);
    });
    return rueckkopplung(w, h, S, stift * 0.5, tonziel, kanten, laub, gruppen, nachziehen, augeZiel, kleineLider.map(vereinfachen), leitlinie, leeresPapier, diffuseSchatten, kreuzschatten, schattieren, detailsuche);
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
