// D5XSlicer (DTC) - tab "Zeichnen": extras besides the picture (Tom 22.12.2026: text, shapes and frames, QR code and
// signature). License: AGPL-3.0. Each extra becomes an "element": pen lines in width units (x from -0.5 to 0.5, y up),
// hoehe = height / width, placed on the bed with centre x/y (mm), breite (mm) and dreh (degrees) like the picture.
// The geometry has no DOM, node tests it (tests/extras.test.js).
(function (wurzel) {
  "use strict";

  var SCHRIFTEN = [
    { id: "sans", name: "Klar (Arial)", css: "Arial, Helvetica, sans-serif" },
    { id: "serif", name: "Buch (Times)", css: "\"Times New Roman\", Times, serif" },
    { id: "hand", name: "Handschrift", css: "\"Segoe Script\", \"Ink Free\", \"Comic Sans MS\", cursive" },
    { id: "mono", name: "Maschine (Courier)", css: "\"Courier New\", monospace" }
  ];
  var FORMEN = [
    { id: "rechteck", name: "Rechteck" }, { id: "rund", name: "Abgerundet" }, { id: "kreis", name: "Kreis" },
    { id: "ringe", name: "Ringe" }, { id: "stern", name: "Stern" }, { id: "dreieck", name: "Dreieck" },
    { id: "herz", name: "Herz" }, { id: "doppelt", name: "Doppelrahmen" }
  ];
  var RAHMEN = [{ id: "keiner", name: "Kein Rahmen" }, { id: "einfach", name: "Einfach" }, { id: "doppelt", name: "Doppelt" }, { id: "rund", name: "Abgerundet" }];

  // ---------- shapes ----------
  function bogen(cx, cy, r, a0, a1, n) {
    var p = [];
    for (var i = 0; i <= n; i++) { var a = a0 + (a1 - a0) * i / n; p.push([cx + r * Math.cos(a), cy + r * Math.sin(a)]); }
    return p;
  }
  // rectangle w x h around 0/0 with corner radius r, closed
  function rechteck(w, h, r) {
    var a = w / 2, b = h / 2;
    r = Math.min(r || 0, a, b);
    if (!r) return [[-a, -b], [a, -b], [a, b], [-a, b], [-a, -b]];
    var p = [].concat(bogen(a - r, -b + r, r, -Math.PI / 2, 0, 8), bogen(a - r, b - r, r, 0, Math.PI / 2, 8),
      bogen(-a + r, b - r, r, Math.PI / 2, Math.PI, 8), bogen(-a + r, -b + r, r, Math.PI, 1.5 * Math.PI, 8));
    p.push(p[0].slice());
    return p;
  }
  function form(id) {
    var lines = [], hoehe = 1;
    if (id === "rechteck") { hoehe = 0.7; lines = [rechteck(1, 0.7, 0)]; }
    else if (id === "rund") { hoehe = 0.7; lines = [rechteck(1, 0.7, 0.12)]; }
    else if (id === "kreis") lines = [bogen(0, 0, 0.5, 0, 2 * Math.PI, 90)];
    else if (id === "ringe") for (var i = 1; i <= 8; i++) lines.push(bogen(0, 0, 0.5 * i / 8, 0, 2 * Math.PI, 30 + i * 8));
    else if (id === "stern" || id === "dreieck") {
      var ecken = id === "stern" ? 10 : 3, p = [];
      for (var k = 0; k <= ecken; k++) {
        var a = Math.PI / 2 + k * 2 * Math.PI / ecken, rad = id === "stern" && k % 2 ? 0.21 : 0.5;
        p.push([rad * Math.cos(a), rad * Math.sin(a)]);
      }
      lines = [p];
    } else if (id === "herz") {
      var q = [];
      for (var t = 0; t <= 100; t++) {
        var s = t / 100 * 2 * Math.PI;
        q.push([16 * Math.pow(Math.sin(s), 3) / 34, (13 * Math.cos(s) - 5 * Math.cos(2 * s) - 2 * Math.cos(3 * s) - Math.cos(4 * s) + 2.5) / 34]);
      }
      lines = [q]; hoehe = 0.9;
    } else if (id === "doppelt") { hoehe = 0.7; lines = [rechteck(1, 0.7, 0.04), rechteck(0.94, 0.64, 0.02)]; }
    // the box of the element is the box of the lines
    return einpassen(lines, hoehe);
  }
  // centre the lines on 0/0 and scale them so that the box is exactly 1 wide; hoehe = the box height
  function einpassen(lines) {
    var x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    lines.forEach(function (l) { l.forEach(function (p) { x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]); }); });
    if (!(x1 > x0) && !(y1 > y0)) return { lines: [], hoehe: 1 };
    var w = Math.max(x1 - x0, 1e-6), cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    return { lines: lines.map(function (l) { return l.map(function (p) { return [(p[0] - cx) / w, (p[1] - cy) / w]; }); }), hoehe: (y1 - y0) / w };
  }

  // lines in pixels (y down), for example from png2plot, -> element lines
  function ausPixel(linien) {
    return einpassen(linien.map(function (l) { return l.map(function (p) { return [p[0], -p[1]]; }); }));
  }

  // ---------- QR code: dark modules filled with pen strokes ----------
  // dunkel(row, col) -> bool, n modules; breite = size of the element in mm; stift = pen width in mm. A quiet zone of
  // 2 modules belongs to the box (white paper around the code).
  function qr(n, dunkel, breite, stift) {
    var rand = 2, ges = n + 2 * rand, m = 1 / ges, pen = Math.max(0.05, stift || 0.4) / breite;
    var zeilen = Math.max(1, Math.ceil(m / (pen * 0.8) - 1e-9)), dy = m / zeilen, lines = [], nr = 0;
    var innen = Math.min(pen / 2, m * 0.3);                          // the stroke is pen wide: stay inside the module
    for (var r = 0; r < n; r++) {
      for (var z = 0; z < zeilen; z++) {
        var y = 0.5 - (rand + r) * m - (zeilen === 1 ? m / 2 : innen + (m - 2 * innen) * z / (zeilen - 1));
        var laeufe = [], c = 0;
        while (c < n) {
          if (!dunkel(r, c)) { c++; continue; }
          var c0 = c; while (c < n && dunkel(r, c)) c++;
          laeufe.push([-0.5 + (rand + c0) * m + innen, -0.5 + (rand + c) * m - innen]);
        }
        if (nr % 2) laeufe.reverse();
        laeufe.forEach(function (l) { lines.push(nr % 2 ? [[l[1], y], [l[0], y]] : [[l[0], y], [l[1], y]]); });
        nr++;
      }
    }
    return { lines: lines, hoehe: 1 };
  }

  // ---------- frame around the picture: lines in mm around 0/0 (the picture's own coordinates, not turned yet) ----------
  function rahmen(art, breite, hoehe, abstand) {
    var a = abstand == null ? 6 : abstand, w = breite + 2 * a, h = hoehe + 2 * a;
    if (art === "einfach") return [rechteck(w, h, 0)];
    if (art === "doppelt") return [rechteck(w, h, 0), rechteck(w + 4, h + 4, 0)];
    if (art === "rund") return [rechteck(w, h, Math.min(w, h) * 0.08)];
    return [];
  }

  // element (or a list of local lines) -> mm on the bed
  function aufsBett(lines, x, y, faktor, dreh) {
    var c = Math.cos(dreh * Math.PI / 180), s = Math.sin(dreh * Math.PI / 180);
    return lines.map(function (l) {
      return l.map(function (p) { var X = p[0] * faktor, Y = p[1] * faktor; return [X * c - Y * s + x, X * s + Y * c + y]; });
    });
  }
  function mm(el) { return aufsBett(el.lines, el.x, el.y, el.breite, el.dreh); }

  // strokes drawn with the mouse (canvas pixels, y down) -> element; short jitter is dropped, the rest smoothed once
  function unterschrift(striche) {
    var l = striche.filter(function (s) { return s.length > 1; }).map(function (s) {
      var out = [s[0]];
      for (var i = 1; i < s.length; i++) { var p = out[out.length - 1]; if (Math.hypot(s[i][0] - p[0], s[i][1] - p[1]) >= 2) out.push(s[i]); }
      if (out.length < 3) return out;
      return out.map(function (q, k) {
        if (k === 0 || k === out.length - 1) return q;
        return [(out[k - 1][0] + 2 * q[0] + out[k + 1][0]) / 4, (out[k - 1][1] + 2 * q[1] + out[k + 1][1]) / 4];
      });
    }).filter(function (s) { return s.length > 1; });
    return ausPixel(l);
  }

  // text as a black on white canvas (the page turns it into lines with png2plot)
  function textBild(text, schriftId) {
    var s = SCHRIFTEN.filter(function (x) { return x.id === schriftId; })[0] || SCHRIFTEN[0];
    var zeilen = String(text).split("\n").map(function (z) { return z.slice(0, 80); }).slice(0, 8), gr = 120;
    var c = document.createElement("canvas"), x = c.getContext("2d"), font = gr + "px " + s.css;
    x.font = font;
    var breite = Math.max(1, Math.ceil(Math.max.apply(null, zeilen.map(function (z) { return x.measureText(z).width; }))));
    c.width = breite + 40; c.height = Math.ceil(zeilen.length * gr * 1.25) + 40;
    x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height);
    x.fillStyle = "#000"; x.font = font; x.textAlign = "center"; x.textBaseline = "middle";
    zeilen.forEach(function (z, i) { x.fillText(z, c.width / 2, 20 + gr * 1.25 * (i + 0.5)); });
    return c;
  }

  var api = { SCHRIFTEN: SCHRIFTEN, FORMEN: FORMEN, RAHMEN: RAHMEN, bogen: bogen, rechteck: rechteck, form: form, einpassen: einpassen,
    ausPixel: ausPixel, qr: qr, rahmen: rahmen, aufsBett: aufsBett, mm: mm, unterschrift: unterschrift, textBild: textBild };
  if (typeof module === "object" && module.exports) module.exports = api; else wurzel.ZeichnenExtras = api;
})(this);
