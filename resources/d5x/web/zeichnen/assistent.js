// D5XSlicer (DTC) - tab "Zeichnen", assistant (Tom 2026-12-21: layout A "Assistent", method A "automatisch"). License: AGPL-3.0.
// Pure functions without the page, so they also run in node (tests/assistent.test.js):
//  autoVerfahren(img)      picture -> "xdog" (line art, few mid tones) or "wellen" (photo)
//  blattFinden(rgba, n, mmpx)  camera top view (n x n, centre = bed 0/0, row 0 = +y) -> the paper sheet on the bed
//  aufBlatt(blatt, w, h, rand) largest placement of a w x h picture on that sheet
(function (wurzel) {
  "use strict";

  // Same rule as the phone app (handy-app/js/modules/zeichnen.js): share of mid tones (0.2..0.8) below 15 % = line art.
  var MITTE_GRENZE = 0.15;
  function mitteltonAnteil(img) {
    var g = img.g, n = 0;
    for (var i = 0; i < g.length; i++) if (g[i] > 0.2 && g[i] < 0.8) n++;
    return g.length ? n / g.length : 0;
  }
  function autoVerfahren(img) {
    var a = mitteltonAnteil(img);
    return { verfahren: a < MITTE_GRENZE ? "xdog" : "wellen", anteil: a };
  }

  // Paper = bright and grey-white (the plate is petrol, the rim dark). Works on a 2 mm grid, takes the largest
  // connected bright area inside the bed and measures centre, turn and side lengths from its moments and extents.
  var BLATT_MIN_MM2 = 8000;      // smaller than about A6 is no sheet (A6 = 15 500 mm2, leaves room for a partly hidden sheet)
  function blattFinden(rgba, n, mmpx, optionen) {
    var o = optionen || {}, hell = o.hell || 165, bunt = o.bunt || 45, schritt = Math.max(1, Math.round(2 / mmpx));
    var m = Math.floor(n / schritt), maske = new Uint8Array(m * m), r0 = n * mmpx / 2;
    for (var y = 0; y < m; y++) for (var x = 0; x < m; x++) {
      var px = x * schritt + (schritt >> 1), py = y * schritt + (schritt >> 1), j = (py * n + px) * 4;
      var r = rgba[j], gr = rgba[j + 1], b = rgba[j + 2], mx = Math.max(r, gr, b), mn = Math.min(r, gr, b);
      var xm = px * mmpx - r0, ym = r0 - py * mmpx;
      if (mn >= hell && mx - mn <= bunt && xm * xm + ym * ym < 215 * 215) maske[y * m + x] = 1;
    }
    // largest 4-connected area
    var marke = new Int32Array(m * m), stapel = new Int32Array(m * m), best = null, nr = 0;
    for (var s = 0; s < m * m; s++) {
      if (!maske[s] || marke[s]) continue;
      nr++; var oben = 0, zahl = 0; stapel[oben++] = s; marke[s] = nr;
      var sx = 0, sy = 0, sxx = 0, syy = 0, sxy = 0, punkte = [];
      while (oben) {
        var k = stapel[--oben], kx = k % m, ky = (k / m) | 0;
        var xm2 = (kx * schritt + (schritt >> 1)) * mmpx - r0, ym2 = r0 - (ky * schritt + (schritt >> 1)) * mmpx;
        zahl++; sx += xm2; sy += ym2; sxx += xm2 * xm2; syy += ym2 * ym2; sxy += xm2 * ym2; punkte.push(xm2, ym2);
        if (kx > 0 && maske[k - 1] && !marke[k - 1]) { marke[k - 1] = nr; stapel[oben++] = k - 1; }
        if (kx < m - 1 && maske[k + 1] && !marke[k + 1]) { marke[k + 1] = nr; stapel[oben++] = k + 1; }
        if (ky > 0 && maske[k - m] && !marke[k - m]) { marke[k - m] = nr; stapel[oben++] = k - m; }
        if (ky < m - 1 && maske[k + m] && !marke[k + m]) { marke[k + m] = nr; stapel[oben++] = k + m; }
      }
      if (!best || zahl > best.zahl) best = { zahl: zahl, sx: sx, sy: sy, sxx: sxx, syy: syy, sxy: sxy, punkte: punkte };
    }
    var zelle = Math.pow(schritt * mmpx, 2);
    if (!best || best.zahl * zelle < BLATT_MIN_MM2) return null;
    var N = best.zahl, cx = best.sx / N, cy = best.sy / N;
    var a = best.sxx / N - cx * cx, c = best.syy / N - cy * cy, bxy = best.sxy / N - cx * cy;
    var winkel = 0.5 * Math.atan2(2 * bxy, a - c);           // direction of the long axis from the moments
    // a hidden corner pulls the moments off: refine to the turn with the smallest enclosing rectangle (+-12 deg)
    var P = best.punkte, besteFl = Infinity, w0 = winkel;
    for (var d = -12; d <= 12; d += 0.25) {
      var wi = w0 + d * Math.PI / 180, cw = Math.cos(wi), sw = Math.sin(wi), u0 = Infinity, u1 = -Infinity, v0 = Infinity, v1 = -Infinity;
      for (var q = 0; q < P.length; q += 2) {
        var uu = P[q] * cw + P[q + 1] * sw, vv = -P[q] * sw + P[q + 1] * cw;
        if (uu < u0) u0 = uu; if (uu > u1) u1 = uu; if (vv < v0) v0 = vv; if (vv > v1) v1 = vv;
      }
      var fl = (u1 - u0) * (v1 - v0);
      if (fl < besteFl - 1e-6) { besteFl = fl; winkel = wi; }
    }
    var co = Math.cos(winkel), si = Math.sin(winkel), u = [], v = [];
    for (var i = 0; i < best.punkte.length; i += 2) {
      var dx = best.punkte[i] - cx, dy = best.punkte[i + 1] - cy;
      u.push(dx * co + dy * si); v.push(-dx * si + dy * co);
    }
    function spanne(l) { l.sort(function (p, q) { return p - q; }); var k = Math.floor(l.length * 0.005); return [l[k], l[l.length - 1 - k]]; }
    var su = spanne(u), sv = spanne(v), halb = schritt * mmpx / 2;
    var lang = su[1] - su[0] + 2 * halb, kurz = sv[1] - sv[0] + 2 * halb;
    // centre of the extents (the centroid moves when a corner is hidden)
    var mu = (su[0] + su[1]) / 2, mv = (sv[0] + sv[1]) / 2;
    var grad = winkel * 180 / Math.PI;
    while (grad > 90) grad -= 180; while (grad <= -90) grad += 180;
    var fuell = N * zelle / (lang * kurz);
    return { x: cx + mu * co - mv * si, y: cy + mu * si + mv * co, lang: lang, kurz: kurz, grad: grad, flaeche: N * zelle, fuellgrad: fuell,
      a4: Math.abs(lang - 297) < 15 && Math.abs(kurz - 210) < 12 };
  }

  // Picture w x h (any unit, only the ratio counts) as large as possible on the sheet with a margin in mm.
  // The picture is turned with the sheet; of the two ways (long side along the sheet or across) the larger one wins.
  function aufBlatt(blatt, w, h, rand) {
    var r = rand == null ? 10 : rand, L = blatt.lang - 2 * r, K = blatt.kurz - 2 * r, best = null;
    [[blatt.grad, L, K], [blatt.grad + 90, K, L]].forEach(function (v) {
      var breite = Math.min(v[1], v[2] * w / h);   // picture x axis along the first side
      if (!best || breite * h / w * breite > best.breite * h / w * best.breite) best = { breite: breite, dreh: v[0] };
    });
    var d = best.dreh; while (d > 180) d -= 360; while (d <= -180) d += 360;
    // keep the picture upright to the viewer: prefer turns within +-90 deg
    if (d > 90) d -= 180; else if (d <= -90) d += 180;
    return { x0: Math.round(blatt.x * 10) / 10, y0: Math.round(blatt.y * 10) / 10, breite: Math.max(5, Math.floor(best.breite)), dreh: Math.round(d * 10) / 10 };
  }

  var api = { autoVerfahren: autoVerfahren, mitteltonAnteil: mitteltonAnteil, blattFinden: blattFinden, aufBlatt: aufBlatt, MITTE_GRENZE: MITTE_GRENZE };
  if (typeof module === "object" && module.exports) module.exports = api; else wurzel.ZeichnenAssistent = api;
})(this);
