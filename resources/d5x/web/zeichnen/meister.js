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
  function stromlinien(w, h, winkel, abstand, belegt, minlen, vorab, versatz) {
    var zelle = 16, gw = Math.ceil(w / zelle), gh = Math.ceil(h / zelle), gitter = [], out = [], i;
    for (i = 0; i < gw * gh; i++) gitter.push([]);
    if (vorab) {
      for (i = 0; i < vorab.length; i++) {
        var vl = vorab[i];
        for (var vk = 0; vk < vl.length; vk += 2) {
          var vgx = Math.min(gw - 1, Math.max(0, (vl[vk][0] / zelle) | 0));
          var vgy = Math.min(gh - 1, Math.max(0, (vl[vk][1] / zelle) | 0));
          gitter[vgy * gw + vgx].push(vl[vk][0], vl[vk][1]);
        }
      }
    }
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
    var saat = [], ox = (versatz || 0) % 3, oy = ((versatz || 0) * 2) % 3;
    for (var y = 2 + oy; y < h - 2; y += 3) for (var x = 2 + ox; x < w - 2; x += 3) if (abstand[y * w + x]) saat.push([x, y, abstand[y * w + x] + ((x * 7919 + y * 104729) % 1000) / 4000]);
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

  // downsample a smooth field onto the internal feedback raster
  function herunter(src, w, h, rw, rh) {
    var dst = new Float32Array(rw * rh), sx = w / rw, sy = h / rh;
    for (var y = 0; y < rh; y++) {
      var row = Math.min(h - 1, Math.floor((y + 0.5) * sy)) * w, drow = y * rw;
      for (var x = 0; x < rw; x++) dst[drow + x] = src[row + Math.min(w - 1, Math.floor((x + 0.5) * sx))];
    }
    return dst;
  }

  // rasterize one polyline with physical pen half-width rad onto ink coverage buffer deck (0 = paper, 1 = ink)
  function maleStrich(deck, rw, rh, l, sx, sy, rad) {
    var pad = rad >= 0.5 ? rad + 0.5 : 1, R = Math.ceil(pad);
    for (var i = 1; i < l.length; i++) {
      var x0 = l[i - 1][0] * sx, y0 = l[i - 1][1] * sy, x1 = l[i][0] * sx, y1 = l[i][1] * sy;
      var dx = x1 - x0, dy = y1 - y0, segLen = Math.hypot(dx, dy);
      var sub = segLen > 4 ? Math.ceil(segLen / 4) : 1;
      for (var s = 0; s < sub; s++) {
        var t0 = s / sub, t1 = (s + 1) / sub;
        var ax = x0 + dx * t0, ay = y0 + dy * t0, bx = x0 + dx * t1, by = y0 + dy * t1;
        var sdx = bx - ax, sdy = by - ay, sl2 = sdx * sdx + sdy * sdy;
        var minX = Math.max(0, Math.floor(Math.min(ax, bx) - R)), maxX = Math.min(rw - 1, Math.ceil(Math.max(ax, bx) + R));
        var minY = Math.max(0, Math.floor(Math.min(ay, by) - R)), maxY = Math.min(rh - 1, Math.ceil(Math.max(ay, by) + R));
        for (var y = minY; y <= maxY; y++) {
          var py = y + 0.5, row = y * rw;
          for (var x = minX; x <= maxX; x++) {
            var px = x + 0.5, u = sl2 > 1e-9 ? ((px - ax) * sdx + (py - ay) * sdy) / sl2 : 0;
            if (u < 0) u = 0; else if (u > 1) u = 1;
            var dist = Math.hypot(px - (ax + u * sdx), py - (ay + u * sdy));
            if (dist >= pad) continue;
            var cov = rad >= 0.5 ? klemme(rad + 0.5 - dist) : 2 * rad * klemme(1 - dist);
            if (cov > deck[row + x]) deck[row + x] = cov;
          }
        }
      }
    }
  }

  function blurR(src, rw, rh, r) { return mittel(mittel(src, rw, rh, r), rw, rh, r); }

  function tonFehler(ziel, ist, gew) {
    var s = 0, sw = 0;
    for (var i = 0; i < ziel.length; i++) {
      var w0 = 0.2 + 0.8 * gew[i], diff = ziel[i] - ist[i];
      s += w0 * (diff < 0 ? -1.25 * diff : diff);
      sw += w0;
    }
    return sw ? s / sw : 0;
  }

  // round glossy dark spots with lighter sides (irises): constructed anatomically for a 0.4 mm pen
  // (outer iris rim, dark pupil, spaced iris fibers, protected white catchlight, upper lid check)
  // so eyes stay crisp and expressive instead of collapsing into solid black ink blobs.
  function kerne(roh, g, gewicht, mitte, laub, scharf, w, h, S, penPx, belegt) {
    var funde = [], out = [], glanzKreise = [], irisKreise = [];
    var pen = Math.max(1.2, penPx);
    var gKlein = gauss(roh, w, h, Math.max(0.5, 0.55 * S));
    function clX(x) { return x < 0 ? 0 : x >= w ? w - 1 : x; }
    function clY(y) { return y < 0 ? 0 : y >= h ? h - 1 : y; }
    function at(src, x, y) { return src[clY(Math.round(y)) * w + clX(Math.round(x))]; }

    // how much lighter it gets somewhere below a spot (skin under an eye, wrinkles skipped)
    function unten(src, f, r) {
      var m = 0;
      for (var u = 2; u <= 4; u += 0.25) m = Math.max(m, src[clY(Math.round(f.y + u * r)) * w + clX(f.x)] - f.d);
      return m;
    }
    // darkest upper-eyelid / eyebrow band above a spot (3-point horizontal mean rejects stray folds and flat badges)
    function obenMin(src, x, y, r) {
      var m = 1, dx = Math.max(1, Math.round(0.35 * r));
      for (var u = 1.0; u <= 3.2; u += 0.25) {
        var yy = clY(Math.round(y - u * r));
        var v = (src[yy * w + clX(x - dx)] + src[yy * w + clX(x)] + src[yy * w + clX(x + dx)]) / 3;
        if (v < m) m = v;
      }
      return m;
    }
    // reject periodic rows of 3+ similar dark spots (e.g. facade windows)
    function istReihe(a, b, l) {
      var vx = b.x - a.x, vy = b.y - a.y, dist = Math.hypot(vx, vy);
      for (var k = 0; k < l.length; k++) {
        var c = l[k];
        if (c === a || c === b || Math.max(c.r, a.r) > 2.2 * Math.min(c.r, a.r)) continue;
        if (Math.hypot(c.x - (a.x - vx), c.y - (a.y - vy)) < 0.35 * dist ||
            Math.hypot(c.x - (b.x + vx), c.y - (b.y + vy)) < 0.35 * dist ||
            Math.hypot(c.x - (a.x + b.x) * 0.5, c.y - (a.y + b.y) * 0.5) < 0.3 * dist) return true;
      }
      return false;
    }
    // true if the area just outside a candidate eye is uniform empty background (sky/backdrop), not head/face
    function istFlachAussen(x, y, dir, r) {
      var d1 = Math.max(2.2 * r, 6 * S), d2 = Math.max(4.0 * r, 11 * S), d3 = Math.max(6.0 * r, 16 * S);
      if (x + dir * d2 < 1 || x + dir * d2 >= w - 2) return false;
      var x1 = clX(Math.round(x + dir * d1)), x2 = clX(Math.round(x + dir * d2)), x3 = clX(Math.round(x + dir * d3));
      var yy = clY(Math.round(y)), yp = clY(Math.round(y - Math.max(2, r))), yn = clY(Math.round(y + Math.max(2, r)));
      if (scharf[yy * w + x1] > 0.06 || scharf[yy * w + x2] > 0.06 || scharf[yy * w + x3] > 0.06) return false;
      var v1 = gKlein[yy * w + x1], v2 = gKlein[yy * w + x2], v3 = gKlein[yy * w + x3];
      var v4 = gKlein[yp * w + x2], v5 = gKlein[yn * w + x2];
      var loV = Math.min(v1, v2, v3, v4, v5), hiV = Math.max(v1, v2, v3, v4, v5);
      return hiV - loV < 0.03;
    }
    // the best two spots that lie like a pair of eyes: roughly level, a face apart, matching size and brightness, continuous lit nose bridge directly between them
    function paar(l, streng) {
      var best = [], wert = 0;
      var maxNeig = streng ? 0.24 : 0.40;
      var minWange = streng ? 0.16 : 0.17;
      var minSteg = streng ? 0.18 : 0.18;
      var minStegMittel = streng ? 0.12 : 0.09;
      var maxRatio = streng ? 1.42 : 1.52;
      for (var i = 0; i < l.length; i++) for (var j = i + 1; j < l.length; j++) {
        var a = l[i], b = l[j], dx = Math.abs(a.x - b.x), dy = Math.abs(a.y - b.y), r = (a.r + b.r) / 2;
        var minDx = r >= 14 ? 3.6 * r : 4.6 * r;
        var maxDx = r <= 4.5 ? 17.5 * r : 14.5 * r;
        if (dx < minDx || dx > maxDx || dy > maxNeig * dx || Math.max(a.r, b.r) > maxRatio * Math.min(a.r, b.r)) continue;
        if (Math.abs(a.d - b.d) > (streng ? 0.15 : 0.17)) continue;
        if (istReihe(a, b, l)) continue;
        if (!streng && dy > 0.34 * dx && (laub[a.y * w + a.x] > 0.30 || laub[b.y * w + b.x] > 0.30)) continue;
        var srcP = (a.klein || b.klein) ? gKlein : g;
        var links = a.x < b.x ? a : b, rechts = a.x < b.x ? b : a;
        // both eyes must sit inside the head/subject, not perched on a silhouette edge bordering flat sky or studio backdrop
        if (istFlachAussen(links.x, links.y, -1, links.r) || istFlachAussen(rechts.x, rechts.y, 1, rechts.r)) continue;
        if (streng && (at(srcP, links.x - 1.8 * r, links.y) > 0.96 || at(srcP, rechts.x + 1.8 * r, rechts.y) > 0.96)) continue;
        var uA = unten(srcP, a, r), uB = unten(srcP, b, r);
        var wange = Math.min(uA, uB);
        if (wange < minWange) continue;
        if (Math.abs((a.d + uA) - (b.d + uB)) > (streng ? 0.28 : 0.34)) continue;
        // continuous lit nose bridge directly on the eye-to-eye line (rejects dark stems/bars between two spots)
        var dAvg = (a.d + b.d) * 0.5, steg = 0, stegSum = 0, stegMin = 1, stegCnt = 0;
        for (var t = 0.25; t <= 0.75; t += 0.05) {
          var sy0 = clY(Math.round(a.y + t * (b.y - a.y)));
          var sx = clX(Math.round(a.x + t * (b.x - a.x)));
          var dv = srcP[sy0 * w + sx] - dAvg;
          if (dv > steg) steg = dv;
          if (t >= 0.30 && t <= 0.70) {
            stegSum += dv; stegCnt++;
            if (dv < stegMin) stegMin = dv;
          }
        }
        if (steg < minSteg || (stegCnt && stegSum / stegCnt < minStegMittel)) continue;
        if (streng && stegMin < 0.05) continue;
        if (streng) {
          var mxB = clX(Math.round((a.x + b.x) * 0.5)), myB = clY(Math.round((a.y + b.y) * 0.5));
          if (laub[myB * w + mxB] > 0.25) continue;
        }
        var groessenSym = 1 - 0.5 * Math.abs(a.r - b.r) / r;
        var ratioP = dx / r > 12 ? Math.max(0.75, 1 - 0.04 * (dx / r - 12)) : 1;
        var gBonus = (a.glanzG && b.glanzG) ? 1.12 : 1.0;
        var v = (a.wert + b.wert + wange) * (1 - 1.4 * dy / dx) * groessenSym * ratioP * gBonus;
        if (v > wert) { wert = v; best = [a, b]; }
      }
      return best;
    }
    // bright pixel with dark all round inside the iris: a dot of light, not the edge of a bright area
    function insel(src, x, y, r, d) {
      var k = Math.max(2, Math.min(Math.round(4 * S), Math.round(0.60 * r))), dunkel = 0;
      for (var a = 0; a < 8; a++) {
        var ix = clX(x + Math.round(Math.cos(a * Math.PI / 4) * k));
        var iy = clY(y + Math.round(Math.sin(a * Math.PI / 4) * k));
        if (src[iy * w + ix] < d + 0.24) dunkel++;
      }
      return dunkel >= 6;
    }
    // dark continuously on two opposite sides: a piece of a line or tube, not a round iris flanked by sclera
    function istRohr(src, x, y, r, d, klein) {
      for (var a = 0; a < 8; a++) {
        var ca = Math.cos(a * Math.PI / 8), sa = Math.sin(a * Math.PI / 8);
        // small and matte eyes sit inside horizontal eyelid creases, so check further out along near-horizontal angles
        var fOut = (klein && Math.abs(sa) < 0.45) ? 2.8 : 2.0;
        var fIn = (klein && Math.abs(sa) < 0.45) ? 1.7 : 1.15;
        var ux = Math.round(ca * fOut * r), uy = Math.round(sa * fOut * r);
        var p = clY(y + uy) * w + clX(x + ux), m = clY(y - uy) * w + clX(x - ux);
        if (src[p] < d + 0.14 && src[m] < d + 0.14) {
          var ux1 = Math.round(ca * fIn * r), uy1 = Math.round(sa * fIn * r);
          var p1 = clY(y + uy1) * w + clX(x + ux1), m1 = clY(y - uy1) * w + clX(x - ux1);
          if (src[p1] < d + 0.14 && src[m1] < d + 0.14) return true;
        }
      }
      return false;
    }
    // a catchlight: a few bright pixels well inside a disk that is dark otherwise, beneath an upper lid/brow.
    function glanz(src, x, y, r, d, schw) {
      if (istRohr(src, x, y, r, d, false)) return false;
      var hell = 0, dunkel = 0, alle = 0;
      for (var dy = -r; dy <= r; dy++) for (var dx = -r; dx <= r; dx++) if (dx * dx + dy * dy <= r * r) {
        var v = src[(y + dy) * w + x + dx]; alle++;
        if (v < d + 0.18) dunkel++;
        else if (v > d + schw && dx * dx + dy * dy <= 0.58 * r * r && insel(src, x + dx, y + dy, r, d)) hell++;
      }
      if (!(hell >= 1 && hell < 0.16 * alle && dunkel > 0.68 * alle)) return false;
      var uMaxG = unten(src, { x: x, y: y, d: d }, r) + d;
      var oMinG = obenMin(src, x, y, r);
      return oMinG < d + 0.36 && uMaxG - oMinG > 0.06;
    }
    // compact dark iris in matte or full-body portraits where a catchlight is faint or blurred away
    function mattKern(src, x, y, r, d) {
      if (istRohr(src, x, y, r, d, true)) return false;
      // reject protruding dark stems/bars sideways or downwards (eyebrow sits above, so upward rays are allowed)
      var dunkelStrahl = 0;
      for (var a = 0; a < 8; a++) {
        var ca = Math.cos(a * Math.PI / 4), sa = Math.sin(a * Math.PI / 4);
        if (sa < -0.2) continue;
        var v1 = at(src, x + ca * 1.6 * r, y + sa * 1.6 * r);
        var v2 = at(src, x + ca * 2.3 * r, y + sa * 2.3 * r);
        if (v1 < d + 0.12 && v2 < d + 0.12) dunkelStrahl++;
      }
      if (dunkelStrahl >= 2) return false;
      var uL = at(src, x - 1.3 * r, y + 1.5 * r), uM = at(src, x, y + 1.8 * r), uR = at(src, x + 1.3 * r, y + 1.5 * r);
      if (Math.max(uL, uM, uR) < d + 0.12) return false;
      var dunkel = 0, alle = 0, ryE = Math.max(1, 0.85 * r);
      for (var dy = -r; dy <= r; dy++) for (var dx = -r; dx <= r; dx++) {
        var ex = dx / r, ey = dy / ryE;
        if (ex * ex + ey * ey <= 1) {
          alle++;
          if (src[(y + dy) * w + x + dx] < d + 0.18) dunkel++;
        }
      }
      if (dunkel < 0.58 * alle) return false;
      var uMax = unten(src, { x: x, y: y, d: d }, r) + d;
      var oMin = obenMin(src, x, y, r);
      return oMin < d + 0.24 && oMin < 0.45 && uMax - oMin > 0.12;
    }
    var gesehenR = {};
    [3, 4, 6, 8.5, 12, 17].forEach(function (grund) {
      var r = Math.max(2, Math.round(grund * S)), klein = grund <= 4.5;
      if (gesehenR[r] || 2 * r >= Math.min(w, h) / 2) return;
      gesehenR[r] = 1;
      var src = klein ? gKlein : g;
      var rIn = r <= 3 ? 0 : Math.max(1, Math.round(r * 0.65));
      var innen = rIn ? mittel(src, w, h, rIn) : src;
      var um = mittel(src, w, h, r * 2);
      var schritt = r <= 3 ? 1 : (grund >= 16 ? 3 : 2);
      var e = Math.round(r * 1.5), e2 = Math.round(r * 2.2), q = Math.round(r * 1.06), k = klein ? 1 : Math.round(r * 0.6), qk = klein ? 1 : Math.round(r * 0.42);
      for (var y = 2 * r; y < h - 2 * r; y += schritt) for (var x = 2 * r; x < w - 2 * r; x += schritt) {
        var i = y * w + x, d = innen[i];
        if (d > (klein ? 0.42 : 0.36) || gewicht[i] < (klein ? 0.50 : 0.56) || um[i] - d < (klein ? 0.08 : 0.09)) continue;
        if (klein && (mitte[i] < 0.35 || laub[i] > 0.30)) continue;
        if (!klein && laub[i] > 0.36) continue;
        // left, right and three places below (above lies the lid): at least three are clearly lighter, edge is sharp
        var untenA = Math.max(src[i + e * w], src[clY(y + e2) * w + x]);
        var aussen = [src[i - e], src[i + e], untenA, src[i + q * w - q], src[i + q * w + q]];
        var nah = [src[i - k], src[i + k], src[i + k * w], src[i + qk * w - qk], src[i + qk * w + qk]];
        var scharfe = 0, hell = 0, sT = klein ? 0.07 : 0.09;
        for (var t = 0; t < 5; t++) { if (aussen[t] - nah[t] > sT) scharfe++; hell += (aussen[t] - d) / 5; }
        if (scharfe >= 3 && hell > (klein ? 0.10 : 0.12) && (aussen[0] - nah[0] > sT || aussen[1] - nah[1] > sT) && aussen[2] - d > sT) {
          var glanzG = !klein && glanz(g, x, y, r, d, r <= 7 ? 0.28 : 0.34);
          var hatGlanz = glanzG;
          if (!hatGlanz && grund <= 9 && laub[i] <= 0.32 && d <= (klein ? 0.36 : 0.32)) {
            hatGlanz = glanz(gKlein, x, y, r, d, klein ? 0.22 : 0.26);
          }
          var hatMatt = !hatGlanz && grund <= 13 && mitte[i] >= 0.35 && laub[i] <= 0.32 && d <= (klein ? 0.40 : 0.34) &&
            mattKern(klein ? gKlein : g, x, y, r, d);
          if (hatGlanz || hatMatt) {
            funde.push({ x: x, y: y, r: r, d: d, klein: klein, glanz: hatGlanz, glanzG: glanzG, wert: hell + um[i] - d });
          }
        }
      }
    });
    // scale-aware non-maximum suppression so a coarse eye-socket match never erases the true iris at a finer scale
    funde.sort(function (a, b) { return (b.glanzG - a.glanzG) || (b.glanz - a.glanz) || (b.wert - a.wert) || a.y - b.y || a.x - b.x; });
    var eins = [];
    funde.forEach(function (f) {
      if (eins.every(function (v) {
        var aehnlich = Math.max(v.r, f.r) <= 1.55 * Math.min(v.r, f.r);
        return !aehnlich || Math.hypot(v.x - f.x, v.y - f.y) > 1.5 * (v.r + f.r);
      })) eins.push(f);
    });
    var mitGlanz = eins.filter(function (f) { return f.glanz; });
    var gefunden = paar(mitGlanz, false);
    if (!gefunden.length) gefunden = paar(eins, true);

    function messeAuge(f) {
      var src = f.r <= 4 ? gKlein : roh;
      // 1) core darkness and gentle re-centering on the actual dark iris
      var vals = [], rCore = Math.max(1, Math.round(0.55 * f.r)), sx = 0, sy = 0, sw = 0, dx, dy;
      for (dy = -rCore; dy <= rCore; dy++) for (dx = -rCore; dx <= rCore; dx++) {
        if (dx * dx + dy * dy <= rCore * rCore) vals.push(at(src, f.x + dx, f.y + dy));
      }
      vals.sort(function (u, v) { return u - v; });
      var dCore = vals.length ? vals[Math.floor(vals.length * 0.25)] : f.d;
      var rCen = Math.max(1, Math.round(0.85 * f.r));
      for (dy = -rCen; dy <= rCen; dy++) for (dx = -rCen; dx <= rCen; dx++) {
        if (dx * dx + dy * dy <= rCen * rCen) {
          var vC = at(src, f.x + dx, f.y + dy);
          if (vC < dCore + 0.15) { var wt = dCore + 0.15 - vC; sx += (f.x + dx) * wt; sy += (f.y + dy) * wt; sw += wt; }
        }
      }
      var maxShift = Math.max(1, 0.35 * f.r);
      var cx = sw ? f.x + Math.max(-maxShift, Math.min(maxShift, sx / sw - f.x)) : f.x;
      var cy = sw ? f.y + Math.max(-maxShift, Math.min(maxShift, sy / sw - f.y)) : f.y;

      // 2) refine horizontal and vertical iris radii against surrounding sclera / lower lid
      var umProben = [
        at(gKlein, cx - 1.6 * f.r, cy), at(gKlein, cx + 1.6 * f.r, cy),
        at(gKlein, cx, cy + 1.6 * f.r), at(gKlein, cx - 1.15 * f.r, cy + 1.15 * f.r),
        at(gKlein, cx + 1.15 * f.r, cy + 1.15 * f.r)
      ];
      umProben.sort(function (u, v) { return u - v; });
      var hellUm = umProben[3];
      var grenze = dCore + Math.max(0.12, Math.min(0.28, 0.48 * Math.max(0, hellUm - dCore)));
      function strahlR(ang) {
        var ca = Math.cos(ang), sa = Math.sin(ang), treffer = 0;
        for (var t = Math.max(1, 0.5 * f.r); t <= 1.40 * f.r; t += 0.5) {
          if (at(gKlein, cx + ca * t, cy + sa * t) >= grenze) {
            if (++treffer >= 2) return t - 0.5;
          } else treffer = 0;
        }
        return f.r;
      }
      var hR = [strahlR(0), strahlR(Math.PI), strahlR(0.18), strahlR(Math.PI - 0.18)];
      hR.sort(function (u, v) { return u - v; });
      var rx = Math.max(Math.max(2, 0.68 * f.r), Math.min(1.28 * f.r, 0.5 * (hR[1] + hR[2])));
      var vR = [strahlR(Math.PI * 0.5), strahlR(Math.PI * 0.5 - 0.35), strahlR(Math.PI * 0.5 + 0.35)];
      vR.sort(function (u, v) { return u - v; });
      var ry = Math.max(Math.max(2, 0.68 * rx), Math.min(Math.min(1.30 * rx, 1.28 * f.r), vR[1]));
      return { f: f, cx: cx, cy: cy, rx: rx, ry: ry, dCore: dCore, hellUm: hellUm, grenze: grenze };
    }

    var vermessen = gefunden.map(messeAuge);
    // harmonize pair radii under side lighting so a shadowed eye never balloons wider than its lit partner
    if (vermessen.length === 2) {
      var minRx = Math.min(vermessen[0].rx, vermessen[1].rx), minRy = Math.min(vermessen[0].ry, vermessen[1].ry);
      for (var vi = 0; vi < 2; vi++) {
        vermessen[vi].rx = Math.min(vermessen[vi].rx, 1.18 * minRx);
        vermessen[vi].ry = Math.min(vermessen[vi].ry, 1.18 * minRy);
      }
    }

    function zeichneAuge(m) {
      var cx = m.cx, cy = m.cy, rx = m.rx, ry = m.ry, dCore = m.dCore, hellUm = m.hellUm, grenze = m.grenze;
      var rMin = Math.min(rx, ry), dx, dy;

      // 3) locate catchlight inside the iris on unblurred luminance and size its pen-aware white clearance
      // so the 0.4 mm pen leaves a genuine white highlight without swallowing the dark pupil core
      var gx = cx, gy = cy, bestS = -1e9, bestV = dCore;
      var rxI = Math.ceil(rx), ryI = Math.ceil(ry);
      for (dy = -ryI; dy <= ryI; dy++) for (dx = -rxI; dx <= rxI; dx++) {
        var ex = dx / rx, ey = dy / ry;
        if (ex * ex + ey * ey > 0.76 * 0.76) continue;
        var px = Math.round(cx + dx), py = Math.round(cy + dy);
        if (px < 1 || py < 1 || px >= w - 1 || py >= h - 1) continue;
        var vr = 0.65 * roh[py * w + px] + 0.35 * gKlein[py * w + px];
        var sc = vr - 0.03 * Math.max(0, ey);
        if (sc > bestS) { bestS = sc; bestV = vr; gx = px; gy = py; }
      }
      var rGlanz = 0.14 * rMin;
      var kGlanz = bestV - dCore;
      var echterGlanz = kGlanz >= 0.12;
      if (echterGlanz) {
        var gSchw = dCore + 0.65 * kGlanz, cntG = 0, gLim = Math.ceil(0.40 * rMin);
        for (dy = -gLim; dy <= gLim; dy++) for (dx = -gLim; dx <= gLim; dx++) {
          if (dx * dx + dy * dy <= gLim * gLim && at(roh, gx + dx, gy + dy) >= gSchw) cntG++;
        }
        rGlanz = Math.min(0.28 * rMin, Math.sqrt(cntG / Math.PI));
      } else {
        var lHell = at(gKlein, cx - 2 * rx, cy), rHell = at(gKlein, cx + 2 * rx, cy);
        gx = cx + (rHell >= lHell ? 0.34 : -0.34) * rx;
        gy = cy - 0.26 * ry;
      }
      var rSperr = rMin < 2.0 * pen
        ? Math.min(rMin * 0.48, Math.max(pen * 0.72, rGlanz + pen * 0.38))
        : rMin < 4.6 * pen
          ? Math.min(rMin * 0.44, Math.max(pen * (echterGlanz ? 0.96 : 0.80), rGlanz + pen * 0.48))
          : Math.min(rMin * 0.46, Math.max(pen * (echterGlanz ? 0.98 : 0.84), rGlanz + pen * 0.50));
      glanzKreise.push({ x: gx, y: gy, r: rSperr });
      irisKreise.push({ cx: cx, cy: cy, rx: rx, ry: ry, rMin: rMin });

      var aGlanz = Math.atan2(gy - cy, gx - cx);
      function darf(x, y) {
        return x >= 1 && y >= 1 && x <= w - 2 && y <= h - 2 && Math.hypot(x - gx, y - gy) >= rSperr;
      }
      function bogen(radX, radY, a0, a1, nPts, pruef) {
        var seg = [], minSeg = Math.max(1.2, pen * 0.55);
        for (var k = 0; k <= nPts; k++) {
          var ang = a0 + (a1 - a0) * k / nPts;
          var px = cx + radX * Math.cos(ang), py = cy + radY * Math.sin(ang);
          if (darf(px, py) && (!pruef || pruef(px, py))) seg.push([px, py]);
          else { if (seg.length >= 2 && laenge(seg) >= minSeg) out.push(seg); seg = []; }
        }
        if (seg.length >= 2 && laenge(seg) >= minSeg) out.push(seg);
      }
      function kernPunkt(pxC, pyC, len) {
        if (darf(pxC - len, pyC) && darf(pxC + len, pyC)) {
          out.push([[pxC - len, pyC], [pxC + len, pyC]]);
        } else if (darf(pxC, pyC)) {
          var ux = cx - gx, uy = cy - gy, ul = Math.hypot(ux, uy) || 1;
          var tx = -uy / ul * len, ty = ux / ul * len;
          if (darf(pxC - tx, pyC - ty) && darf(pxC + tx, pyC + ty)) out.push([[pxC - tx, pyC - ty], [pxC + tx, pyC + ty]]);
        }
      }
      function oberlid() {
        // reinforce the upper eyelid arc if it was not already drawn by the contour passes
        var xA = Math.max(2, Math.round(cx - 1.45 * rx)), xE = Math.min(w - 3, Math.round(cx + 1.45 * rx));
        var span = xE - xA;
        if (span < 3) return;
        var st = Math.max(1, Math.round(span / 14)), daCnt = 0, tot = 0, pts = [];
        for (var x = xA; x <= xE; x += st) {
          var u = (x - cx) / Math.max(1, 1.45 * rx);
          var yZiel = cy - ry * (1.05 - 0.50 * u * u);
          var yMin = Math.max(1, Math.round(yZiel - 0.45 * ry)), yMax = Math.min(h - 2, Math.round(yZiel + 0.40 * ry));
          var bestY = Math.round(yZiel), bestSc = 1e9;
          for (var yy = yMin; yy <= yMax; yy++) {
            var scL = gKlein[yy * w + x] + 0.06 * Math.abs(yy - yZiel) / Math.max(1, ry);
            if (scL < bestSc) { bestSc = scL; bestY = yy; }
          }
          tot++;
          if (!belegt.frei(x, bestY)) daCnt++;
          if (gKlein[bestY * w + x] < hellUm - 0.04 && Math.hypot(x - gx, bestY - gy) >= rSperr) pts.push([x, bestY]);
        }
        if (tot && daCnt / tot < 0.58 && pts.length >= 3) {
          var lid = glatt(pts, 2);
          out.push(lid);
          belegt.setze(lid, Math.max(1.5, 0.7 * pen));
        }
      }

      if (rMin < 2.0 * pen) {
        // small eye (e.g. full-body portrait): crisp iris rim + offset dark pupil core + visible glint + upper eyelid
        bogen(0.88 * rx, 0.88 * ry, aGlanz, aGlanz + Math.PI * 2, 22, null);
        var ox = cx, oy = cy;
        var ux0 = cx - gx, uy0 = cy - gy, ul0 = Math.hypot(ux0, uy0) || 1;
        if (rMin >= 1.50 * pen) {
          if (!darf(ox, oy)) { ox = cx + ux0 / ul0 * 0.22 * rx; oy = cy + uy0 / ul0 * 0.22 * ry; }
          kernPunkt(ox, oy, Math.min(1.0, 0.30 * rMin));
        } else {
          if (!darf(ox, oy)) { ox = cx + ux0 / ul0 * 0.28 * rx; oy = cy + uy0 / ul0 * 0.28 * ry; }
          kernPunkt(ox, oy, 0.65);
        }
        oberlid();
      } else if (rMin < 4.6 * pen) {
        // medium eye: crisp limbus + solid dark pupil separated by a clean white iris ring + airy upper-iris depth
        bogen(0.92 * rx, 0.92 * ry, aGlanz, aGlanz + Math.PI * 2, 28, function (x, y) { return at(gKlein, x, y) < grenze + 0.18; });
        var pRad = Math.min(0.40 * rMin, Math.max(0.42 * pen, 0.92 * rMin - 1.38 * pen));
        var ps = pRad / rMin;
        bogen(ps * rx, ps * ry, aGlanz, aGlanz + Math.PI * 2, 20, null);
        var lastPrM = pRad;
        for (var prM = pRad - 1.08 * pen; prM >= 0.85; prM -= 1.08 * pen) {
          var fsm = prM / rMin;
          bogen(fsm * rx, fsm * ry, aGlanz, aGlanz + Math.PI * 2, 14, null);
          lastPrM = prM;
        }
        if (lastPrM > 0.55 * pen || pRad < 1.15 * pen) {
          kernPunkt(cx, cy, Math.min(1.1, Math.max(0.65, 0.45 * lastPrM)));
        }
        // sparse upper-iris spokes only when enough white space exists between pupil and limbus
        if (rMin >= 3.2 * pen) {
          var tm0 = (pRad + 0.60 * pen) / rMin, tm1 = 0.92 - 0.58 * pen / rMin;
          if (tm1 - tm0 >= 0.12) {
            var rMidM = 0.5 * (tm0 + tm1) * Math.sqrt(rx * ry);
            var nRayM = Math.max(5, Math.min(9, Math.floor(2 * Math.PI * rMidM / (2.1 * pen))));
            for (var rkm = 0; rkm < nRayM; rkm++) {
              var angM = aGlanz + (rkm + 0.5) * (Math.PI * 2) / nRayM;
              var caM = Math.cos(angM), saM = Math.sin(angM);
              var tMidM = 0.5 * (tm0 + tm1);
              var vMidM = at(gKlein, cx + tMidM * rx * caM, cy + tMidM * ry * saM);
              if (saM > 0.25 && vMidM >= dCore + 0.14) continue;
              if (vMidM >= dCore + 0.26) continue;
              var mSeg = [];
              for (var tsm = 0; tsm <= 4; tsm++) {
                var tfm = tm0 + (tm1 - tm0) * tsm / 4;
                var mxP = cx + tfm * rx * caM, myP = cy + tfm * ry * saM;
                if (darf(mxP, myP) && at(gKlein, mxP, myP) < grenze + 0.12) mSeg.push([mxP, myP]);
                else { if (mSeg.length >= 2 && laenge(mSeg) >= 1.2) out.push(mSeg); mSeg = []; }
              }
              if (mSeg.length >= 2 && laenge(mSeg) >= 1.2) out.push(mSeg);
            }
          }
        }
        oberlid();
      } else {
        // large eye: outer limbal ring, subtle upper-lid shadow arc, shape-aware dark pupil, spaced radial iris fibers
        bogen(0.94 * rx, 0.94 * ry, aGlanz, aGlanz + Math.PI * 2, 36, function (x, y) { return at(gKlein, x, y) < grenze + 0.14; });
        if (0.94 * rMin - 1.25 * pen > 0.52 * rMin) {
          bogen(0.94 * rx - 1.25 * pen, 0.94 * ry - 1.25 * pen, -Math.PI * 0.85, -Math.PI * 0.15, 16, function (x, y) { return at(gKlein, x, y) < dCore + 0.22; });
        }
        // measure dark pupil aspect ratio so vertical slit pupils (e.g. animals) keep their shape while round pupils stay round
        var pScale = 0.42, pRx = pScale * rx, pRy = pScale * ry;
        var pvx = 0, pvy = 0, pvw = 0, prLim = Math.ceil(0.65 * Math.max(rx, ry));
        for (dy = -prLim; dy <= prLim; dy++) for (dx = -prLim; dx <= prLim; dx++) {
          var pex = dx / rx, pey = dy / ry;
          if (pex * pex + pey * pey > 0.65 * 0.65) continue;
          var vp = at(gKlein, cx + dx, cy + dy);
          if (vp < dCore + 0.10) { var pw = dCore + 0.10 - vp; pvx += pw * dx * dx; pvy += pw * dy * dy; pvw += pw; }
        }
        if (pvw > 0.15) {
          var pRatio = Math.sqrt((pvx / pvw + 0.25) / (pvy / pvw + 0.25));
          if (pRatio < 0.72) {
            pRy = Math.min(0.64 * ry, pScale * ry * 1.18);
            pRx = Math.max(0.18 * rx, pRy * Math.max(0.32, pRatio));
          }
        }
        var pMin = Math.min(pRx, pRy), lastPr = pMin;
        bogen(pRx, pRy, aGlanz, aGlanz + Math.PI * 2, 24, null);
        for (var pr = pMin - 1.10 * pen; pr >= 0.9; pr -= 1.10 * pen) {
          var fs = pr / pMin;
          bogen(fs * pRx, fs * pRy, aGlanz, aGlanz + Math.PI * 2, 16, function (x, y) { return at(gKlein, x, y) < dCore + 0.26; });
          lastPr = pr;
        }
        if (lastPr > 0.75 * pen && darf(cx, cy)) out.push([[cx - 0.9, cy], [cx + 0.9, cy]]);
        // radial iris fibers spaced >= 1.75 * pen so white paper breathes between strokes
        var t1 = 0.94 - 0.54 * pen / rMin;
        var t0Avg = Math.min(0.58, 0.5 * (pRx / rx + pRy / ry)) + 0.58 * pen / rMin;
        if (t1 - t0Avg >= 0.10) {
          var rMid = 0.5 * (t0Avg + t1) * Math.sqrt(rx * ry);
          var nRays = Math.max(8, Math.min(18, Math.floor(2 * Math.PI * rMid / (1.75 * pen))));
          for (var rk = 0; rk < nRays; rk++) {
            var ang = aGlanz + (rk + 0.5) * (Math.PI * 2) / nRays;
            var ca = Math.cos(ang), sa = Math.sin(ang);
            var tPup = 1 / Math.hypot(rx * ca / pRx, ry * sa / pRy);
            var t0 = tPup + 0.58 * pen / rMin;
            if (t1 - t0 < 0.10) continue;
            var tMid = 0.5 * (t0 + t1);
            var vMid = at(gKlein, cx + tMid * rx * ca, cy + tMid * ry * sa);
            var oben = sa < -0.2;
            if (vMid >= dCore + (oben ? 0.34 : 0.26) && (rk % 2 === 1 || vMid >= grenze + 0.04)) continue;
            var rSeg = [];
            for (var ts = 0; ts <= 6; ts++) {
              var tf = t0 + (t1 - t0) * ts / 6;
              var rxP = cx + tf * rx * ca, ryP = cy + tf * ry * sa;
              if (darf(rxP, ryP) && at(gKlein, rxP, ryP) < grenze + 0.12) rSeg.push([rxP, ryP]);
              else { if (rSeg.length >= 2 && laenge(rSeg) >= 1.4) out.push(rSeg); rSeg = []; }
            }
            if (rSeg.length >= 2 && laenge(rSeg) >= 1.4) out.push(rSeg);
          }
        }
        oberlid();
      }
      // protect the drawn iris and catchlight from subsequent coarse tone hatching
      belegt.setze([[cx, cy]], Math.max(rx, ry) + 0.45 * pen);
    }

    vermessen.forEach(zeichneAuge);
    return { linien: out, glanz: glanzKreise, iriden: irisKreise };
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

    var weit = gauss(roh, w, h, 9 * S), klar = new Float32Array(n);        // soft-cored local contrast: sharpens real edges without amplifying fine grain/mottle
    for (i = 0; i < n; i++) {
      var df = roh[i] - weit[i], ad = Math.abs(df);
      var boost = 0.20 + 0.50 * klemme((ad - 0.025) / 0.055);
      klar[i] = klemme(roh[i] + boost * df);
    }
    var g1 = gauss(klar, w, h, Math.max(0.8, 1.2 * S)), gr = gradient(g1, w, h);
    var rUm = Math.max(4, Math.round(14 * S)), umfeld = mittel(mittel(roh, w, h, rUm), w, h, rUm);
    var kontrast = new Float32Array(n);                                   // local standard deviation
    for (i = 0; i < n; i++) { var dv = g1[i] - umfeld[i]; kontrast[i] = dv * dv; }
    kontrast = mittel(kontrast, w, h, rUm);
    for (i = 0; i < n; i++) kontrast[i] = Math.sqrt(Math.max(0, kontrast[i]));   // the running mean may end a hair below 0

    // where is the subject: sharp places (large local gradient), boosted by the optional mask without amputating sharp scene parts
    var scharf = new Float32Array(n), rW = Math.max(8, Math.round(48 * S)), eng = gradient(gauss(roh, w, h, Math.max(0.8, S)), w, h).m;
    for (i = 0; i < n; i++) scharf[i] = Math.min(1, eng[i] / (0.045 / S));
    var mG = maske ? gauss(maske, w, h, 3 * S) : null;
    var gewicht = new Float32Array(n);
    if (mG) {
      // outside the core subject mask, keep sharp in-focus scene parts (forest, room, clothing)
      // while blocking mask-silhouette bleed (sky/studio halo) and out-of-focus bokeh
      var engW = gradient(gauss(roh, w, h, 4 * S), w, h).m;
      var mKern = new Float32Array(n);
      for (i = 0; i < n; i++) mKern[i] = klemme((mG[i] - 0.55) / 0.25);
      var mSperr = mittel(mKern, w, h, Math.max(4, Math.round(9 * S)));
      var scharfF = new Float32Array(n), scharfOut = new Float32Array(n), frei = new Float32Array(n);
      for (i = 0; i < n; i++) {
        var fokus = klemme((eng[i] / (engW[i] + 0.0015) - 1.25) / 0.75);
        var f = 1 - klemme(mSperr[i] * 4.5);
        frei[i] = f;
        scharfF[i] = scharf[i] * fokus;
        scharfOut[i] = scharfF[i] * f;
      }
      var autoF = mittel(mittel(scharfF, w, h, rW), w, h, rW);
      var topF = Math.max(0.05, perzentil(autoF, 0.95));
      var autoOut = mittel(mittel(scharfOut, w, h, rW), w, h, rW);
      var freiAnteil = mittel(mittel(frei, w, h, rW), w, h, rW);
      for (i = 0; i < n; i++) {
        var xxM = (i % w) / w - 0.5, yyM = ((i / w) | 0) / h - 0.5;
        var dichteOut = autoOut[i] / Math.max(0.25, freiAnteil[i]);
        var aOut = klemme((dichteOut / topF - 0.14) / 0.48) * (1 - 0.35 * klemme((Math.hypot(xxM, yyM) - 0.38) / 0.25));
        gewicht[i] = klemme(Math.max(mG[i], aOut));
      }
    } else {
      var autoG = mittel(mittel(scharf, w, h, rW), w, h, rW);
      var top = Math.max(0.05, perzentil(autoG, 0.95));
      if (perzentil(autoG, 1) === 0) autoG.fill(top);                     // nothing to tell apart (one flat tone)
      for (i = 0; i < n; i++) {
        var xx = (i % w) / w - 0.5, yy = ((i / w) | 0) / h - 0.5;
        gewicht[i] = klemme((autoG[i] / top - 0.12) / 0.5) * (1 - 0.35 * klemme((Math.hypot(xx, yy) - 0.38) / 0.25));
      }
    }

    // the middle of the sheet is the subject: around it everything gets quieter (gently preserved outside mask)
    var haupt = new Float32Array(n), mitte = new Float32Array(n), sxC = 0, syC = 0, sg = 0;
    for (i = 0; i < n; i++) { var g4 = Math.pow(gewicht[i], 4); sxC += g4 * (i % w); syC += g4 * ((i / w) | 0); sg += g4; }
    var mx = sg ? (sxC / sg + w / 2) / 2 : w / 2, my = sg ? (syC / sg + h / 2) / 2 : h / 2;
    for (i = 0; i < n; i++) {
      var er = Math.hypot(((i % w) - mx) / (0.39 * w), (((i / w) | 0) - my) / (0.5 * h));
      var mGeo = 1 - klemme((er - 0.75) / 0.45);
      mitte[i] = mG ? Math.max(mG[i], mGeo) : mGeo;
      haupt[i] = gewicht[i] * (mG ? Math.max(mG[i], mGeo) : mGeo);
    }
    var jxx = new Float32Array(n), jyy = new Float32Array(n), jxy = new Float32Array(n);
    for (i = 0; i < n; i++) { jxx[i] = gr.x[i] * gr.x[i]; jyy[i] = gr.y[i] * gr.y[i]; jxy[i] = gr.x[i] * gr.y[i]; }
    // tensor over a wide area: leaves and cloth cancel out, forms keep their direction
    var rT = Math.max(3, Math.round(9 * S));
    var wxx = mittel(mittel(jxx, w, h, rT), w, h, rT), wyy = mittel(mittel(jyy, w, h, rT), w, h, rT), wxy = mittel(mittel(jxy, w, h, rT), w, h, rT);
    var scharfNah = mittel(scharf, w, h, Math.max(2, Math.round(3 * S)));
    var masse = mittel(mittel(roh, w, h, 2 * rUm), w, h, 2 * rUm), laub = new Float32Array(n), glattKorn = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var ko = Math.hypot(wxx[i] - wyy[i], 2 * wxy[i]) / (wxx[i] + wyy[i] + 1e-9);
      // bright strands/highlights against a dark ground (e.g. light hair) are not dark foliage
      laub[i] = klemme((0.55 - ko) / 0.25) * klemme((kontrast[i] - 0.06) / 0.05) * klemme((0.52 - masse[i]) / 0.14) * klemme((0.68 - g1[i]) / 0.22);
      // smooth or low-contrast mottled areas (fruit peel, smooth skin, specular highlights):
      // calm spurious contour scraps so clean 3D form hatching and bright highlights carry the shape
      var sPeak = Math.max(scharf[i], scharfNah[i]);
      var gMott = klemme((0.52 - ko) / 0.28) * klemme((0.55 - sPeak) / 0.28);
      var gRamp = klemme((0.36 - sPeak) / 0.18);
      glattKorn[i] = Math.max(gMott, gRamp);
    }
    laub = mittel(mittel(laub, w, h, rUm), w, h, rUm);
    for (i = 0; i < n; i++) glattKorn[i] *= (1 - laub[i]);

    var belegt = Belegung(w, h), linien = [];
    // lines from one response: strongest first, parts that lie on an earlier line are cut away
    function nimm(ketten, minlen, abstand, modus) {
      ketten.forEach(function (k) { k.rang = k.staerke * Math.sqrt(laenge(k.p)); });
      ketten.sort(function (a, b) { return b.rang - a.rang; });
      var hinzu = [];
      ketten.forEach(function (k) {
        var stueck = [], p = k.p;
        function fertig() {
          if (stueck.length > 2) {
            var l = laenge(stueck), a = stueck[0], e = stueck[stueck.length - 1];
            var x = Math.round(stueck[stueck.length >> 1][0]), y = Math.round(stueck[stueck.length >> 1][1]), j = y * w + x;
            // short strokes need to be strong and in the subject; in calm background only long clear lines stay
            var wGew = modus === 1 ? 1.2 : modus === 2 ? 1.0 : 3.5;
            var wHpt = modus === 1 ? 0.4 : modus === 2 ? 0.4 : 1.2;
            var wLb = modus === 2 ? 0.6 : 1.8;
            var wGk = modus === 2 ? 0.4 : 1.4;
            var soll = minlen * (1 + wGew * (1 - gewicht[j]) + wHpt * (1 - haupt[j]) + wLb * laub[j] + wGk * glattKorn[j]) / Math.min(1.8, Math.max(0.7, k.staerke));
            var gerade = Math.hypot(e[0] - a[0], e[1] - a[1]) > 0.995 * l;
            // short crooked scraps are grain (cloth, leaves), not form
            var krumm = modus !== 2 && l < 45 * S && Math.hypot(e[0] - a[0], e[1] - a[1]) < 0.7 * l && k.staerke < 1.6;
            if (l >= soll && !krumm && !(gerade && gewicht[j] < 0.35)) {
              var fein = glatt(stueck, 3); linien.push(fein); hinzu.push(fein); belegt.setze(fein, abstand);
              if (!modus && l > 70 * S && haupt[j] > 0.6 && laub[j] < 0.3 && k.staerke > 1.35 && Math.hypot(e[0] - a[0], e[1] - a[1]) > 0.6 * l) {
                var neb = daneben(fein, 1.3 * S); linien.push(neb); hinzu.push(neb);       // main contour: heavier
              }
            }
          }
          stueck = [];
        }
        for (var idx = 0; idx < p.length; idx++) { if (belegt.frei(p[idx][0], p[idx][1])) stueck.push(p[idx]); else fertig(); }
        fertig();
      });
      return hinzu;
    }

    // 1) thin dark lines (eyelids, wrinkles, windows, seams): valleys of a difference of Gaussians, or the given line map
    var s0 = Math.max(0.9, 1.4 * S), a = gauss(klar, w, h, s0), b = gauss(klar, w, h, s0 * 2.2);
    var talFoto = new Float32Array(n), tal = new Float32Array(n), ptx = new Float32Array(n), pty = new Float32Array(n), tx = new Float32Array(n), ty = new Float32Array(n);
    for (i = 0; i < n; i++) { talFoto[i] = Math.max(0, b[i] - a[i]); tal[i] = linienkarte ? Math.max(0, 1 - linienkarte[i]) : talFoto[i]; }
    // normal of photo valleys: main direction of the photo structure tensor
    var fxx = gauss(jxx, w, h, 2.5 * S), fyy = gauss(jyy, w, h, 2.5 * S), fxy = gauss(jxy, w, h, 2.5 * S);
    for (i = 0; i < n; i++) { var th = 0.5 * Math.atan2(2 * fxy[i], fxx[i] - fyy[i]); ptx[i] = Math.cos(th); pty[i] = Math.sin(th); }
    if (linienkarte) {
      // ridge normals from the line map itself so NMS runs perpendicular to its lines
      var lgr = gradient(gauss(tal, w, h, Math.max(0.8, S)), w, h);
      var lxx = new Float32Array(n), lyy = new Float32Array(n), lxy = new Float32Array(n);
      for (i = 0; i < n; i++) { lxx[i] = lgr.x[i] * lgr.x[i]; lyy[i] = lgr.y[i] * lgr.y[i]; lxy[i] = lgr.x[i] * lgr.y[i]; }
      lxx = gauss(lxx, w, h, 2.0 * S); lyy = gauss(lyy, w, h, 2.0 * S); lxy = gauss(lxy, w, h, 2.0 * S);
      for (i = 0; i < n; i++) { var lth = 0.5 * Math.atan2(2 * lxy[i], lxx[i] - lyy[i]); tx[i] = Math.cos(lth); ty[i] = Math.sin(lth); }
    } else {
      for (i = 0; i < n; i++) { tx[i] = ptx[i]; ty[i] = pty[i]; }
    }
    var tief = new Float32Array(n), hoch = new Float32Array(n), strenge = 1.5 - detail;
    for (i = 0; i < n; i++) {
      // texture (foliage, tweed) and low-sharpness surface mottle raise the threshold, blurred background too
      var t = (linienkarte ? 0.28 : (0.022 + 0.2 * kontrast[i]) * strenge) * (1 + 0.8 * (1 - gewicht[i])) * (1 + 0.2 * (1 - haupt[i])) * (1 + 0.8 * laub[i]) * (1 + 1.15 * glattKorn[i]);
      hoch[i] = t; tief[i] = t * 0.5;
    }
    nimm(grate(tal, tx, ty, w, h, tief, hoch), 13 * S, 3.0 * S, 0);

    // 2) contours between areas: gradient ridges
    var nx = new Float32Array(n), ny = new Float32Array(n);
    for (i = 0; i < n; i++) if (gr.m[i] > 0) { nx[i] = gr.x[i] / gr.m[i]; ny[i] = gr.y[i] / gr.m[i]; }
    var rohM = mittel(gr.m, w, h, Math.max(3, Math.round(10 * S)));
    for (i = 0; i < n; i++) {
      var t2 = (0.020 / Math.max(0.6, S) * strenge + 0.95 * rohM[i]) * (1 + 0.8 * (1 - gewicht[i])) * (1 + 0.2 * (1 - haupt[i])) * (1 + 0.7 * laub[i]) * (1 + 1.25 * glattKorn[i]);
      hoch[i] = t2; tief[i] = t2 * 0.5;
    }
    nimm(grate(gr.m, nx, ny, w, h, tief, hoch), 18 * S, 3.6 * S, 0);

    // 3) internal feedback rasterizer (0.4 mm pen on A4 with 10 mm margin) & structured eyes
    var mmProPx = Math.min(277 / Math.max(w, h), 190 / Math.min(w, h));
    var penPx = Math.max(1.0, Math.min(4.5 * S, 0.4 / mmProPx));
    var augen = kerne(roh, gauss(roh, w, h, S), gewicht, mitte, laub, scharf, w, h, S, penPx, belegt);
    var fuell = augen.linien;
    if (augen.glanz.length || augen.iriden.length) {
      // clear coarse contour strokes from inside detected irises and catchlights so the structured eye stays crisp
      var bereinigt = [];
      for (i = 0; i < linien.length; i++) {
        var pl = linien[i], seg = [];
        for (var pk = 0; pk < pl.length; pk++) {
          var pt = pl[pk], drin = false;
          for (var gk = 0; gk < augen.glanz.length; gk++) {
            if (Math.hypot(pt[0] - augen.glanz[gk].x, pt[1] - augen.glanz[gk].y) < augen.glanz[gk].r) { drin = true; break; }
          }
          if (!drin) {
            for (var ik = 0; ik < augen.iriden.length; ik++) {
              var ir = augen.iriden[ik];
              var sX = ir.rMin < 2.0 * penPx ? 0.65 : 0.80;
              var sY = ir.rMin < 2.0 * penPx ? 0.65 : (pt[1] < ir.cy ? 0.74 : 0.82);
              var exI = (pt[0] - ir.cx) / (sX * ir.rx), eyI = (pt[1] - ir.cy) / (sY * ir.ry);
              if (exI * exI + eyI * eyI < 1) { drin = true; break; }
            }
          }
          if (!drin) seg.push(pt);
          else { if (seg.length >= 2 && laenge(seg) >= 1.5) bereinigt.push(seg); seg = []; }
        }
        if (seg.length >= 2 && laenge(seg) >= 1.5) bereinigt.push(seg);
      }
      linien = bereinigt;
    }

    var rs = Math.min(1, 560 / Math.max(w, h));
    var rw = Math.max(4, Math.round(w * rs)), rh = Math.max(4, Math.round(h * rs)), rn = rw * rh;
    var sxR = rw / w, syR = rh / h;
    var rad = 0.5 * penPx * ((sxR + syR) * 0.5);
    var deck = new Float32Array(rn);
    for (i = 0; i < linien.length; i++) maleStrich(deck, rw, rh, linien[i], sxR, syR, rad);
    for (i = 0; i < fuell.length; i++) maleStrich(deck, rw, rh, fuell[i], sxR, syR, rad);

    // 3a) selective edge feedback: recover strong missing silhouette contours (e.g. bright hair against dark ground) without adding texture noise
    var rE = Math.max(2, Math.round(3.5 * S * rs));
    var linieDa = blurR(deck, rw, rh, rE);
    var fehltR = new Float32Array(n);
    for (var fy = 0; fy < h; fy++) {
      var rRow = Math.min(rh - 1, Math.floor(fy * syR)) * rw, fRow = fy * w;
      for (var fx = 0; fx < w; fx++) {
        var idxF = fRow + fx;
        if (laub[idxF] < 0.30 && glattKorn[idxF] < 0.50 && linieDa[rRow + Math.min(rw - 1, Math.floor(fx * sxR))] < 0.04) fehltR[idxF] = gr.m[idxF];
      }
    }
    for (i = 0; i < n; i++) {
      var tF = Math.max(0.055 / Math.max(0.6, S), 1.05 * rohM[i]) * (1 + 0.35 * (1 - gewicht[i])) * (1 + 0.8 * laub[i]);
      hoch[i] = tF; tief[i] = tF * 0.55;
    }
    var neuKante = nimm(grate(fehltR, nx, ny, w, h, tief, hoch), 16 * S, 3.2 * S, 1);
    for (i = 0; i < neuKante.length; i++) maleStrich(deck, rw, rh, neuKante[i], sxR, syR, rad);

    // 3a-ii) recover missing bright strands against dark ground (e.g. light hair wisps, bright whiskers)
    linieDa = blurR(deck, rw, rh, rE);
    var fehltH = new Float32Array(n);
    for (var hy = 0; hy < h; hy++) {
      var hrRow = Math.min(rh - 1, Math.floor(hy * syR)) * rw, hRow = hy * w;
      for (var hx = 0; hx < w; hx++) {
        var idxH = hRow + hx;
        if (weit[idxH] < 0.42 && g1[idxH] > 0.44 && gewicht[idxH] > 0.15 && laub[idxH] < 0.35 && linieDa[hrRow + Math.min(rw - 1, Math.floor(hx * sxR))] < 0.04) {
          var br = a[idxH] - b[idxH];
          if (br > 0) fehltH[idxH] = br;
        }
      }
    }
    for (i = 0; i < n; i++) {
      var tH = (0.030 + 0.16 * kontrast[i]) * strenge * (1 + 0.5 * (1 - gewicht[i]));
      hoch[i] = tH; tief[i] = tH * 0.5;
    }
    var neuHell = nimm(grate(fehltH, ptx, pty, w, h, tief, hoch), 11 * S, 2.8 * S, 1);
    for (i = 0; i < neuHell.length; i++) maleStrich(deck, rw, rh, neuHell[i], sxR, syR, rad);

    // 3b) recover small crisp dark details inside the subject (small eyes, eyelids, dark accents)
    var rEDetail = Math.max(1, Math.round(1.5 * S * rs));
    linieDa = blurR(deck, rw, rh, rEDetail);
    var fehltT = new Float32Array(n);
    for (var ty2 = 0; ty2 < h; ty2++) {
      var trRow = Math.min(rh - 1, Math.floor(ty2 * syR)) * rw, tfRow = ty2 * w;
      for (var tx2 = 0; tx2 < w; tx2++) {
        var idxT = tfRow + tx2;
        if (roh[idxT] < 0.36 && haupt[idxT] > 0.45 && laub[idxT] < 0.20 && glattKorn[idxT] < 0.40 && linieDa[trRow + Math.min(rw - 1, Math.floor(tx2 * sxR))] < 0.08) fehltT[idxT] = talFoto[idxT];
      }
    }
    for (i = 0; i < n; i++) {
      var tT = (0.028 + 0.22 * kontrast[i]) * strenge;
      hoch[i] = tT; tief[i] = tT * 0.5;
    }
    var neuDetail = nimm(grate(fehltT, ptx, pty, w, h, tief, hoch), 6 * S, 2.2 * S, 2);
    for (i = 0; i < neuDetail.length; i++) maleStrich(deck, rw, rh, neuDetail[i], sxR, syR, rad);

    // 4) tone direction field: along the forms where they are clear, else the chosen angle; averaged as double angles
    var ton = gauss(roh, w, h, 4 * S), ab = Math.max(0.3, (o.abstand || 4) / 4) * S;
    var weich = gauss(roh, w, h, 11 * S);                                 // tone of whole masses
    var gWeich = gradient(weich, w, h);                                   // macroscopic 3D shading flow for smooth forms
    var nahLaub = mittel(mittel(laub, w, h, 2 * rUm), w, h, 2 * rUm);
    var w0 = (o.winkel == null ? 45 : o.winkel) * Math.PI / 180, c0 = Math.cos(2 * w0), s2 = Math.sin(2 * w0);
    var kx = new Float32Array(n), ky = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var d = wxx[i] - wyy[i], e = 2 * wxy[i], m = Math.hypot(d, e), coh = m / (wxx[i] + wyy[i] + 1e-9);
      var staerke = klemme((coh - 0.2) / 0.5) * klemme(Math.sqrt(Math.max(0, wxx[i] + wyy[i])) / 0.02) * klemme(haupt[i] * 2 - 0.4) * (1 - laub[i]);   // else the plain angle
      var formW = klemme((gWeich.m[i] - 0.0015 / S) / (0.0055 / S)) * klemme(haupt[i] * 2 - 0.3) * (1 - laub[i]);
      var fAnteil = formW * (0.25 + 0.75 * glattKorn[i]) * (1 - 0.6 * staerke);
      var gxW = gWeich.x[i], gyW = gWeich.y[i], gm2 = gxW * gxW + gyW * gyW;
      var txW = gm2 > 1e-12 ? -(gxW * gxW - gyW * gyW) / gm2 : 0;
      var tyW = gm2 > 1e-12 ? -(2 * gxW * gyW) / gm2 : 0;
      // tangent = normal + 90 degrees -> double angle + 180 degrees
      kx[i] = staerke * -(m ? d / m : 0) + fAnteil * txW + 0.16 * c0;
      ky[i] = staerke * -(m ? e / m : 0) + fAnteil * tyW + 0.16 * s2;
    }
    var rF = Math.max(3, Math.round(12 * S));
    kx = mittel(mittel(kx, w, h, rF), w, h, rF); ky = mittel(mittel(ky, w, h, rF), w, h, rF);
    var winkel = new Float32Array(n), quer = new Float32Array(n);
    for (i = 0; i < n; i++) { winkel[i] = 0.5 * Math.atan2(ky[i], kx[i]); quer[i] = winkel[i] + 1.15; }

    // 5) tone feedback loop: compare blurred 0.4 mm pen coverage with target tone, add strokes where too light, prune where too dark
    var schwarz = klemme(Math.min(0.64, Math.max(0.42, perzentil(ton, 0.65))) + 0.12 * tonk);
    if (schwarz < 0.25) schwarz = 0.25; else if (schwarz > 0.85) schwarz = 0.85;
    var dichteF = Math.min(2.0, 4 / Math.max(1.5, o.abstand || 4));
    var maxDeck = Math.min(0.76, 0.46 + 0.16 * dichteF);
    var rTon = Math.max(3, Math.round(9 * S * rs));
    var rTonMap = herunter(ton, w, h, rw, rh), rWeich = herunter(weich, w, h, rw, rh);
    var rGewicht = herunter(gewicht, w, h, rw, rh), rMitte = herunter(mitte, w, h, rw, rh);
    var rLaub = herunter(laub, w, h, rw, rh), rNahLaub = herunter(nahLaub, w, h, rw, rh);
    var zielDeck = new Float32Array(rn);
    for (i = 0; i < rn; i++) {
      var tv = rTonMap[i] + (rWeich[i] - rTonMap[i]) * rLaub[i];
      var d0 = klemme((schwarz - tv) / Math.max(0.15, schwarz - 0.06));
      var wF = mG ? (0.02 + 0.98 * rGewicht[i]) : (0.12 + 0.88 * rGewicht[i]);
      var dk = d0 * wF;
      var sf = klemme((0.15 - rTonMap[i]) / 0.06) * klemme(rMitte[i] * 2 - 1) * (1 - klemme(rNahLaub[i] * 6)) * (mG ? klemme(rGewicht[i] * 2.5) : 1);
      if (sf > 0) dk = Math.max(dk, d0 * sf);
      if (dk > 0.10) zielDeck[i] = maxDeck * Math.pow(dk, 1.05);
    }

    var basisDeck = new Float32Array(deck);
    var istDeck = blurR(deck, rw, rh, rTon);
    var tonLinien = [];
    var besterFehler = tonFehler(zielDeck, istDeck, rGewicht);

    // prune shading strokes that pushed local coverage above target (prevents solid black blobs at high density)
    function pruefeZuDunkel() {
      if (!tonLinien.length) return;
      var cand = [], k, idx, p, rx, ry, rq, sum, cnt;
      for (idx = 0; idx < tonLinien.length; idx++) {
        p = tonLinien[idx].p; sum = 0; cnt = 0;
        for (k = 0; k < p.length; k++) {
          rx = Math.min(rw - 1, Math.max(0, Math.floor(p[k][0] * sxR)));
          ry = Math.min(rh - 1, Math.max(0, Math.floor(p[k][1] * syR)));
          rq = ry * rw + rx;
          sum += zielDeck[rq] - istDeck[rq]; cnt++;
        }
        var mean = cnt ? sum / cnt : 0;
        if (mean < -0.055) cand.push({ idx: idx, score: mean - 0.025 * tonLinien[idx].lage });
      }
      if (!cand.length) return;
      cand.sort(function (u, v) { return u.score - v.score; });
      var C = Math.max(4, rTon), cw = Math.ceil(rw / C), ch = Math.ceil(rh / C);
      var cellDelta = new Float32Array(cw * ch), weg = new Uint8Array(tonLinien.length), geloescht = 0;
      var maxWeg = Math.max(1, Math.floor(tonLinien.length * 0.4));
      for (var ci = 0; ci < cand.length && geloescht < maxWeg; ci++) {
        idx = cand[ci].idx; p = tonLinien[idx].p; sum = 0; cnt = 0;
        for (k = 0; k < p.length; k++) {
          rx = Math.min(rw - 1, Math.max(0, Math.floor(p[k][0] * sxR)));
          ry = Math.min(rh - 1, Math.max(0, Math.floor(p[k][1] * syR)));
          rq = ry * rw + rx;
          sum += (zielDeck[rq] - istDeck[rq]) + cellDelta[((ry / C) | 0) * cw + ((rx / C) | 0)]; cnt++;
        }
        if (cnt && sum / cnt < -0.05) {
          weg[idx] = 1; geloescht++;
          for (k = 1; k < p.length; k++) {
            var sl = Math.hypot((p[k][0] - p[k - 1][0]) * sxR, (p[k][1] - p[k - 1][1]) * syR);
            rx = Math.min(rw - 1, Math.max(0, Math.floor(((p[k][0] + p[k - 1][0]) * 0.5) * sxR)));
            ry = Math.min(rh - 1, Math.max(0, Math.floor(((p[k][1] + p[k - 1][1]) * 0.5) * syR)));
            cellDelta[((ry / C) | 0) * cw + ((rx / C) | 0)] += 0.65 * (sl * 2 * rad) / (C * C);
          }
        }
      }
      if (geloescht > 0) {
        var behalten = [];
        for (idx = 0; idx < tonLinien.length; idx++) if (!weg[idx]) behalten.push(tonLinien[idx]);
        tonLinien = behalten;
        deck.set(basisDeck);
        for (idx = 0; idx < tonLinien.length; idx++) maleStrich(deck, rw, rh, tonLinien[idx].p, sxR, syR, rad);
        istDeck = blurR(deck, rw, rh, rTon);
      }
    }

    var dPass = new Float32Array(n);
    for (var it = 0; it < 3; it++) {
      dPass.fill(0);
      var istQuer = it === 1;
      var schwDef = it === 0 ? 0.055 : 0.065;
      var minBasis = istQuer ? Math.max(penPx * 1.90, 5.8 * ab) : it === 0 ? Math.max(penPx * 1.42, 3.8 * ab) : Math.max(penPx * 1.38, 3.5 * ab);
      var maxSp = istQuer ? Math.max(minBasis * 2.5, 16 * ab) : Math.max(minBasis * 3.5, 22 * ab);
      for (var py2 = 0; py2 < h; py2++) {
        var rRow2 = Math.min(rh - 1, Math.floor(py2 * syR)) * rw, pRow2 = py2 * w;
        for (var px2 = 0; px2 < w; px2++) {
          var qR = rRow2 + Math.min(rw - 1, Math.floor(px2 * sxR));
          var def = zielDeck[qR] - istDeck[qR];
          if (def <= schwDef) continue;
          var idxP = pRow2 + px2;
          var h1 = klemme(haupt[idxP] * 1.6 - 0.3);
          var sfP = klemme((0.15 - ton[idxP]) / 0.06) * klemme(mitte[idxP] * 2 - 1) * (1 - klemme(nahLaub[idxP] * 6)) * (mG ? klemme(gewicht[idxP] * 2.5) : 1);
          if (sfP > h1) h1 = sfP;
          if (istQuer && (zielDeck[qR] < 0.36 || h1 < 0.45 || gewicht[idxP] < 0.35 || nahLaub[idxP] >= 0.08)) continue;
          var cNeed = def / Math.max(0.25, 1 - istDeck[qR]);
          var minLokal = istQuer ? minBasis : minBasis * (1 + 0.65 * (1 - h1) + 0.25 * laub[idxP]);
          dPass[idxP] = Math.min(maxSp, Math.max(minLokal, penPx / Math.max(0.02, cNeed)));
        }
      }
      var vorab = it === 2 ? tonLinien.filter(function (t) { return t.lage === 0; }).map(function (t) { return t.p; }) : null;
      var neu = stromlinien(w, h, istQuer ? quer : winkel, dPass, belegt, (istQuer ? 11 : 14) * S, vorab, it);
      neu = neu.filter(function (l) {
        var q = l[l.length >> 1];
        return mitte[(q[1] | 0) * w + (q[0] | 0)] > 0.6 || laenge(l) > 45 * S;
      });
      if (!neu.length) continue;

      var vorherLinien = tonLinien.slice(), vorherDeck = new Float32Array(deck), vorherIst = new Float32Array(istDeck);
      for (i = 0; i < neu.length; i++) { tonLinien.push({ p: neu[i], lage: it }); maleStrich(deck, rw, rh, neu[i], sxR, syR, rad); }
      istDeck = blurR(deck, rw, rh, rTon);
      pruefeZuDunkel();
      var fNeu = tonFehler(zielDeck, istDeck, rGewicht);
      if (it > 0 && fNeu >= besterFehler - 0.0005) {
        tonLinien = vorherLinien; deck = vorherDeck; istDeck = vorherIst;
        continue;
      }
      besterFehler = fNeu;
    }

    var tol = o.tol == null ? 0.35 : o.tol;
    var alle = linien.concat(fuell, tonLinien.map(function (t) { return t.p; }));
    return alle.map(function (l) {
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
