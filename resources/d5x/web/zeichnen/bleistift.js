// D5XSlicer (DTC) - tab "Zeichnen": style "Bleistiftbild" (Tom 2.1.2027, A14). License: AGPL-3.0.
// The photo is turned into a pencil picture (grey divided by its blurred negative, local contrast), and that picture is
// drawn with the pen as it is: dark shapes are outlined and filled from outside to inside, then real lines of the picture
// are added where the drawing is still lighter than the picture. No network, no model. No DOM: node can test it.
(function (root) {
  "use strict";
  var P = typeof module === "object" && module.exports ? null : root.Png2Plot;
  function png() { return P || (P = require("./png2plot.js")); }

  function gauss(a, w, h, sigma) {
    var r = Math.max(1, Math.ceil(sigma * 3)), k = new Float64Array(2 * r + 1), sum = 0, i, x, y;
    for (i = -r; i <= r; i++) { k[i + r] = Math.exp(-i * i / (2 * sigma * sigma)); sum += k[i + r]; }
    for (i = 0; i < k.length; i++) k[i] /= sum;
    var t = new Float32Array(w * h), o = new Float32Array(w * h);
    for (y = 0; y < h; y++) for (x = 0; x < w; x++) {
      var s = 0; for (i = -r; i <= r; i++) { var xx = x + i; s += k[i + r] * a[y * w + (xx < 0 ? 0 : xx >= w ? w - 1 : xx)]; }
      t[y * w + x] = s;
    }
    var zeile = new Float64Array(w);
    for (y = 0; y < h; y++) {
      zeile.fill(0);
      for (i = -r; i <= r; i++) { var yy = y + i, q = (yy < 0 ? 0 : yy >= h ? h - 1 : yy) * w, f = k[i + r]; for (x = 0; x < w; x++) zeile[x] += f * t[q + x]; }
      for (x = 0; x < w; x++) o[y * w + x] = zeile[x];
    }
    return o;
  }

  // contrast limited adaptive histogram equalisation, 8 x 8 tiles
  function clahe(a, w, h, grenze) {
    var N = 8, tw = w / N, th = h / N, lut = [], i, x, y;
    for (var ty = 0; ty < N; ty++) for (var tx = 0; tx < N; tx++) {
      var hist = new Float64Array(256), n = 0;
      for (y = Math.floor(ty * th); y < Math.floor((ty + 1) * th); y++) for (x = Math.floor(tx * tw); x < Math.floor((tx + 1) * tw); x++) { hist[Math.round(a[y * w + x] * 255)]++; n++; }
      var max = Math.max(1, grenze * n / 256), zuviel = 0, c = 0, l = new Float32Array(256);
      for (i = 0; i < 256; i++) if (hist[i] > max) { zuviel += hist[i] - max; hist[i] = max; }
      for (i = 0; i < 256; i++) { c += hist[i] + zuviel / 256; l[i] = n ? c / n : i / 255; }
      lut.push(l);
    }
    var o = new Float32Array(w * h);
    for (y = 0; y < h; y++) {
      var gy = Math.min(N - 1, Math.max(0, (y + 0.5) / th - 0.5)), y0 = Math.floor(gy), y1 = Math.min(N - 1, y0 + 1), fy = gy - y0;
      for (x = 0; x < w; x++) {
        var gx = Math.min(N - 1, Math.max(0, (x + 0.5) / tw - 0.5)), x0 = Math.floor(gx), x1 = Math.min(N - 1, x0 + 1), fx = gx - x0, v = Math.round(a[y * w + x] * 255);
        o[y * w + x] = (lut[y0 * N + x0][v] * (1 - fx) + lut[y0 * N + x1][v] * fx) * (1 - fy) + (lut[y1 * N + x0][v] * (1 - fx) + lut[y1 * N + x1][v] * fx) * fy;
      }
    }
    return o;
  }

  // grey photo -> pencil picture (1 = paper)
  function bleistiftbild(g, w, h) {
    var s = w / 1800, fg = gauss(g, w, h, Math.max(0.6, 1.5 * s)), inv = new Float32Array(w * h), i;
    for (i = 0; i < inv.length; i++) inv[i] = 1 - fg[i];
    var bl = gauss(inv, w, h, Math.max(2, 9 * s)), q = new Float32Array(w * h);
    for (i = 0; i < q.length; i++) q[i] = Math.max(0, Math.min(1, fg[i] / Math.max(1 - bl[i], 0.02)));
    var c = clahe(q, w, h, 3);
    for (i = 0; i < c.length; i++) c[i] = Math.max(0, Math.min(1, 1 - (1 - c[i]) * 1.5));
    return c;
  }

  // squared euclidean distance to the next pixel where feld == 0 (Felzenszwalb), returned as distance
  function abstandsfeld(feld, w, h) {
    var INF = 1e12, d = new Float64Array(w * h), n = Math.max(w, h), f = new Float64Array(n), out = new Float64Array(n), v = new Int32Array(n), z = new Float64Array(n + 1), i, x, y;
    for (i = 0; i < d.length; i++) d[i] = feld[i] ? INF : 0;
    function eins(len) {
      var k = 0, q, s; v[0] = 0; z[0] = -INF; z[1] = INF;
      for (q = 1; q < len; q++) {
        for (;;) { s = (f[q] + q * q - f[v[k]] - v[k] * v[k]) / (2 * q - 2 * v[k]); if (s > z[k]) break; k--; }
        k++; v[k] = q; z[k] = s; z[k + 1] = INF;
      }
      for (q = 0, k = 0; q < len; q++) { while (z[k + 1] < q) k++; out[q] = (q - v[k]) * (q - v[k]) + f[v[k]]; }
    }
    for (x = 0; x < w; x++) { for (y = 0; y < h; y++) f[y] = d[y * w + x]; eins(h); for (y = 0; y < h; y++) d[y * w + x] = out[y]; }
    for (y = 0; y < h; y++) { for (x = 0; x < w; x++) f[x] = d[y * w + x]; eins(w); for (x = 0; x < w; x++) d[y * w + x] = out[x]; }
    var r = new Float32Array(w * h); for (i = 0; i < r.length; i++) r[i] = Math.sqrt(d[i]);
    return r;
  }

  function mass(l) { var s = 0; for (var i = 1; i < l.length; i++) s += Math.hypot(l[i][0] - l[i - 1][0], l[i][1] - l[i - 1][1]); return s; }
  function teilen(l, f) { return l.map(function (p) { return [p[0] / f, p[1] / f]; }); }

  // dark shapes of the picture, outlined and filled ring by ring; parts thinner than the pen get one centre line
  function fuellen(up, W, H, F, B, schwelle) {
    var Pn = png(), glatt = gauss(up, W, H, Math.max(0.5, B * 0.12)), m = new Uint8Array(W * H), i, out = [];
    for (i = 0; i < m.length; i++) m[i] = glatt[i] < schwelle ? 1 : 0;
    var d = abstandsfeld(m, W, H), tief = 0;
    for (i = 0; i < d.length; i++) if (d[i] > tief) tief = d[i];
    for (var ebene = B / 2; ebene < tief; ebene += B * 0.85) {
      Pn.konturen(d, W, H, ebene).forEach(function (l) { if (l.length >= 6) out.push(teilen(Pn.vereinfachen(l, 1.2), F)); });
    }
    var fern = new Uint8Array(W * H);
    for (i = 0; i < fern.length; i++) fern[i] = d[i] >= B / 2 ? 0 : 1;
    var zumKern = abstandsfeld(fern, W, H), w = W / F, h = H / F, klein = new Uint8Array(w * h);
    for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) { i = (y * F) * W + x * F; klein[y * w + x] = m[i] && zumKern[i] > B / 2 + 1 ? 1 : 0; }
    Pn.pixel_zu_linien(Pn.skelett({ w: w, h: h, b: klein })).forEach(function (l) { out.push(Pn.vereinfachen(l, 0.6)); });
    return out;
  }

  // centre lines of the dark ridges of the pencil picture
  function gratlinien(up, W, H, F) {
    var Pn = png(), inv = new Float32Array(W * H), i, x, y;
    for (i = 0; i < inv.length; i++) inv[i] = 1 - up[i];
    var d = gauss(inv, W, H, 0.6 * F), r = Math.round(4.5 * F), mx = new Float32Array(W * H), tmp = new Float32Array(W * H);
    for (y = 0; y < H; y++) for (x = 0; x < W; x++) { var a = 0; for (i = Math.max(0, x - r); i <= Math.min(W - 1, x + r); i++) if (d[y * W + i] > a) a = d[y * W + i]; tmp[y * W + x] = a; }
    for (y = 0; y < H; y++) for (x = 0; x < W; x++) { var b = 0; for (i = Math.max(0, y - r); i <= Math.min(H - 1, y + r); i++) if (tmp[i * W + x] > b) b = tmp[i * W + x]; mx[y * W + x] = b; }
    var top = gauss(mx, W, H, 4 * F), art = new Uint8Array(W * H), stapel = [];
    function wert(px, py) {
      var x0 = Math.max(0, Math.min(W - 2, Math.floor(px))), y0 = Math.max(0, Math.min(H - 2, Math.floor(py))), fx = px - x0, fy = py - y0, q = y0 * W + x0;
      return (d[q] * (1 - fx) + d[q + 1] * fx) * (1 - fy) + (d[q + W] * (1 - fx) + d[q + W + 1] * fx) * fy;
    }
    for (y = 1; y < H - 1; y++) for (x = 1; x < W - 1; x++) {
      i = y * W + x;
      var s = d[i] * Math.max(1, Math.min(2.2, 0.6 / (top[i] + 0.08)));
      if (s <= 0.06) continue;
      var xx = d[i - 1] - 2 * d[i] + d[i + 1], yy = d[i - W] - 2 * d[i] + d[i + W], xy = (d[i + W + 1] - d[i + W - 1] - d[i - W + 1] + d[i - W - 1]) / 4;
      var l2 = (xx + yy - Math.sqrt((xx - yy) * (xx - yy) + 4 * xy * xy)) / 2;
      if (l2 >= 0) continue;
      var nx = xy, ny = l2 - xx, nn = Math.hypot(nx, ny);
      if (nn < 1e-9) { nx = Math.abs(xx) > Math.abs(yy) ? 1 : 0; ny = 1 - nx; } else { nx /= nn; ny /= nn; }
      if (d[i] < wert(x + 1.2 * nx, y + 1.2 * ny) || d[i] < wert(x - 1.2 * nx, y - 1.2 * ny)) continue;
      art[i] = s > 0.14 ? 2 : 1;
      if (art[i] === 2) stapel.push(i);
    }
    var m = new Uint8Array(W * H);
    stapel.forEach(function (j) { m[j] = 1; });
    var nachbarn = [-W - 1, -W, -W + 1, -1, 1, W - 1, W, W + 1];
    while (stapel.length) {
      var j = stapel.pop();
      for (var k = 0; k < 8; k++) { var n = j + nachbarn[k]; if (art[n] && !m[n]) { m[n] = 1; stapel.push(n); } }
    }
    var dick = new Uint8Array(W * H);
    for (y = 1; y < H - 1; y++) for (x = 1; x < W - 1; x++) if (m[y * W + x]) for (k = -1; k <= 1; k++) dick.fill(1, (y + k) * W + x - 1, (y + k) * W + x + 2);
    var L = Pn.pixel_zu_linien(Pn.skelett({ w: W, h: H, b: dick }));
    return Pn.verbinden(L, 1.6 * F).map(function (l) { return teilen(Pn.vereinfachen(Pn.glaetten(l, 2), 0.8), F); });
  }

  // paint strokes with a round pen of diameter `dicke` into a ×2 canvas (1 = paper)
  function malen(c, W, H, linien, dicke) {
    var r = dicke / 2, ri = Math.ceil(r);
    function punkt(px, py) {
      for (var y = Math.max(0, Math.floor(py) - ri); y <= Math.min(H - 1, Math.floor(py) + ri); y++)
        for (var x = Math.max(0, Math.floor(px) - ri); x <= Math.min(W - 1, Math.floor(px) + ri); x++)
          if ((x + 0.5 - px) * (x + 0.5 - px) + (y + 0.5 - py) * (y + 0.5 - py) <= r * r) c[y * W + x] = 0;
    }
    linien.forEach(function (l) {
      for (var i = 1; i < l.length; i++) {
        var n = Math.max(1, Math.ceil(Math.hypot(l[i][0] - l[i - 1][0], l[i][1] - l[i - 1][1]) * 2 / Math.max(1, r * 0.7)));
        for (var k = 0; k <= n; k++) punkt(2 * (l[i - 1][0] + (l[i][0] - l[i - 1][0]) * k / n), 2 * (l[i - 1][1] + (l[i][1] - l[i - 1][1]) * k / n));
      }
    });
  }

  // grey picture {w, h, g} -> polylines in pixels; opt.stiftpx = pen width in pixels of this picture
  function bleistift(img, opt) {
    var w = img.w, h = img.h, i, x, y, stift = Math.max(1.5, (opt && opt.stiftpx) || Math.max(w, h) / 630);
    var sk = bleistiftbild(img.g, w, h), F = 2, W = w * F, H = h * F, up = png().hoch(sk, w, h, F).g, B = Math.max(2, Math.round(stift * F));
    var out = fuellen(up, W, H, F, B, 0.45);
    var s = w / 1800;
    function dunkelheit(feld, l) {
      var sum = 0;
      for (var j = 0; j < l.length; j++) sum += feld[Math.max(0, Math.min(h - 1, Math.floor(l[j][1]))) * w + Math.max(0, Math.min(w - 1, Math.floor(l[j][0])))];
      return sum / l.length;
    }
    var dk = new Float32Array(w * h);
    for (i = 0; i < dk.length; i++) dk[i] = 1 - sk[i];
    var rest = gratlinien(up, W, H, F).filter(function (l) { return l.length >= 2 && mass(l) >= Math.max(3, 7 * s) && dunkelheit(dk, l) > 0.3; });
    // add real lines of the picture where the drawing is still too light
    var soll = gauss(sk, w, h, stift * 1.5), c = new Uint8Array(W * H).fill(1), klein = new Float32Array(w * h), fehlt = new Float32Array(w * h);
    malen(c, W, H, out, stift * F);
    for (var runde = 0; runde < 6 && rest.length; runde++) {
      for (y = 0; y < h; y++) for (x = 0; x < w; x++) { var q = y * F * W + x * F; klein[y * w + x] = (c[q] + c[q + 1] + c[q + W] + c[q + W + 1]) / 4; }
      var ist = gauss(klein, w, h, stift * 1.5);
      for (i = 0; i < fehlt.length; i++) fehlt[i] = ist[i] - soll[i];
      var wahl = rest.map(function (l, n) { return [dunkelheit(fehlt, l), n]; }).filter(function (p) { return p[0] > 0.02; }).sort(function (a, b) { return b[0] - a[0]; });
      if (wahl.length > 600) wahl = wahl.slice(0, Math.floor(wahl.length / 3) + 200);
      if (!wahl.length) break;
      var nimm = {}, neu = wahl.map(function (p) { nimm[p[1]] = 1; return rest[p[1]]; });
      malen(c, W, H, neu, stift * F);
      out = out.concat(neu);
      rest = rest.filter(function (l, n) { return !nimm[n]; });
    }
    return ohneRand(out, w, h, Math.max(2, 14 * s));
  }

  // the picture's own edge is not part of the motif: cut away every piece that runs along it
  function ohneRand(linien, w, h, rand) {
    var out = [];
    linien.forEach(function (l) {
      var teil = [l[0]];
      for (var i = 1; i < l.length; i++) {
        var a = l[i - 1], b = l[i];
        if ((a[0] < rand && b[0] < rand) || (a[0] > w - rand && b[0] > w - rand) || (a[1] < rand && b[1] < rand) || (a[1] > h - rand && b[1] > h - rand)) {
          if (teil.length > 1) out.push(teil);
          teil = [b];
        } else teil.push(b);
      }
      if (teil.length > 1) out.push(teil);
    });
    return out;
  }

  var api = { bleistift: bleistift, bleistiftbild: bleistiftbild, abstandsfeld: abstandsfeld };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.ZeichnenBleistift = api;
})(this);
