// D5XSlicer (DTC) - Druckerzentrale: parts on the plate and skipping one during a print.
// The slicer writes every part with its outline (EXCLUDE_OBJECT_DEFINE NAME= CENTER= POLYGON= HEIGHT=); Klipper keeps
// the list in the status object exclude_object. EXCLUDE_OBJECT NAME=<part> makes Klipper drop every later move inside
// that part, so the part is simply not printed further. The slicer keeps tool changes outside the parts, so the moves
// of a tool change are never dropped with it. License: AGPL-3.0.
(function () {
  "use strict";
  var H = window.H, D = H.D, W = H.W, el = H.el;
  var BED_R = 210;   // print diameter 420 mm (d5x_machine.json bed.print_diameter), origin = bed centre

  // ---------- data ----------
  function state() { return D.obj("exclude_object"); }
  var stops = {};                                   // height where a skipped part stopped (kept while the page is open)
  D.parts = function () {
    var s = state(), m = D.metaNow(), fallback = m ? H.num(m.object_height) : null;
    if (!s || !Array.isArray(s.objects)) return [];
    var skipped = s.excluded_objects || [];
    var z = D.position() ? H.num(D.position()[2]) : null, st = D.printState();
    return s.objects.map(function (o, i) {
      var h = H.num(o.height !== undefined ? o.height : o.HEIGHT);
      return { name: String(o.name), label: D.partLabel(o.name), center: Array.isArray(o.center) ? o.center.map(H.num) : null,
        polygon: Array.isArray(o.polygon) ? o.polygon.filter(function (p) { return Array.isArray(p) && H.num(p[0]) !== null && H.num(p[1]) !== null; }) : [],
        height: h !== null && h > 0 ? h : fallback !== null && fallback > 0 ? fallback : 10,
        skipped: skipped.indexOf(String(o.name)) >= 0, current: s.current_object === o.name, no: i + 1 };
    }).map(function (p) {
      // height printed so far: all of it when done, up to the nozzle while printing (a skipped part stops where it was)
      p.done = st === "complete" && !p.skipped ? p.height : z !== null && D.printing() ? Math.max(0, Math.min(p.height, p.skipped && p.stop !== undefined ? p.stop : z)) : 0;
      if (p.skipped) { var k = p.name; if (stops[k] === undefined && D.printing()) stops[k] = p.done; if (stops[k] !== undefined) p.done = Math.min(p.done, stops[k]); }
      return p;
    });
  };
  // "3DBENCHY.STL_ID_0_COPY_1" -> "3DBENCHY.STL · Kopie 2"
  D.partLabel = function (name) {
    var m = /^(.*?)_ID_\d+_COPY_(\d+)$/i.exec(String(name || ""));
    if (!m) return String(name || "?");
    return m[1] + (Number(m[2]) > 0 ? " · Kopie " + (Number(m[2]) + 1) : "");
  };
  D.partsKey = function () { var s = state(); return s ? [s.objects, s.excluded_objects] : null; };
  D.skipLocked = function () { return D.offline() || (D.printing() ? null : "Es läuft kein Druck"); };
  D.skipPart = function (name) {
    var parts = D.parts(), left = parts.filter(function (p) { return !p.skipped; });
    var p = parts.filter(function (x) { return x.name === name; })[0];
    if (!p || p.skipped) return Promise.resolve(false);
    if (left.length <= 1) { H.toast("Das ist das letzte Teil. Dann lieber den Druck abbrechen.", "error"); return Promise.resolve(false); }
    return D.act({ title: "Teil überspringen?", text: "„" + p.label + "“ wird ab jetzt nicht mehr gedruckt. Die anderen Teile laufen weiter. Das lässt sich in diesem Druck nicht zurücknehmen.",
      script: "EXCLUDE_OBJECT NAME=" + name, ok: "Überspringen", danger: true, lock: D.skipLocked, done: "Teil wird übersprungen" });
  };

  // ---------- 3D plate ----------
  // Parts are drawn as prisms over their outline. Drag turns the view, click picks a part.
  var view = { yaw: -0.6, pitch: 0.75 };
  function css(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888"; }
  // plain orthographic camera: look down at pitch from horizontal, yaw about z
  function proj(cam, x, y, z) {
    var cy = Math.cos(cam.yaw), sy = Math.sin(cam.yaw), cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
    var rx = x * cy - y * sy, ry = x * sy + y * cy;
    return [cam.cx + rx * cam.s, cam.cy - (ry * sp + z * cp) * cam.s, ry * cp - z * sp];    // third = depth (larger = farther)
  }
  function hull(pts) {
    pts = pts.slice().sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });
    if (pts.length < 3) return pts;
    function cross(o, a, b) { return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]); }
    var lo = [], up = [], i;
    for (i = 0; i < pts.length; i++) { while (lo.length >= 2 && cross(lo[lo.length - 2], lo[lo.length - 1], pts[i]) <= 0) lo.pop(); lo.push(pts[i]); }
    for (i = pts.length - 1; i >= 0; i--) { while (up.length >= 2 && cross(up[up.length - 2], up[up.length - 1], pts[i]) <= 0) up.pop(); up.push(pts[i]); }
    return lo.slice(0, -1).concat(up.slice(0, -1));
  }
  function inside(pt, poly) {
    var c = false;
    for (var i = 0, j = poly.length - 1; i < poly.length; j = i++)
      if ((poly[i][1] > pt[1]) !== (poly[j][1] > pt[1]) && pt[0] < (poly[j][0] - poly[i][0]) * (pt[1] - poly[i][1]) / (poly[j][1] - poly[i][1]) + poly[i][0]) c = !c;
    return c;
  }
  function shade(hex, f) {
    var m = /^#?([0-9a-f]{6})$/i.exec(hex);
    if (!m) return hex;
    var n = parseInt(m[1], 16), r = n >> 16, g = (n >> 8) & 255, b = n & 255;
    function c(x) { return Math.max(0, Math.min(255, Math.round(x * f))); }
    return "rgb(" + c(r) + "," + c(g) + "," + c(b) + ")";
  }
  function poly(ctx, pts) { ctx.beginPath(); pts.forEach(function (p, i) { if (i) ctx.lineTo(p[0], p[1]); else ctx.moveTo(p[0], p[1]); }); ctx.closePath(); }

  W.plate = function (v, opts) {
    opts = opts || {};
    var canvas = el("canvas", { "class": "plate3d", role: "img", "aria-label": "Druckplatte mit den Teilen", style: "width:100%;height:" + (opts.height || 300) + "px;display:block;touch-action:none;cursor:grab" });
    var hover = null, picked = opts.picked || { name: null }, shapes = [], drag = null;
    // zoom on the parts (with room around them), not on the whole 420 mm bed
    function camera(w, h, parts) {
      var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, top = 0;
      parts.forEach(function (p) { top = Math.max(top, p.height); p.polygon.forEach(function (q) { x0 = Math.min(x0, q[0]); y0 = Math.min(y0, q[1]); x1 = Math.max(x1, q[0]); y1 = Math.max(y1, q[1]); }); });
      var mx = 0, my = 0, r = BED_R;
      if (x0 < x1) { mx = (x0 + x1) / 2; my = (y0 + y1) / 2; r = Math.min(BED_R, Math.max(70, Math.hypot(x1 - x0, y1 - y0) / 2 * 1.35)); }
      top = Math.min(top, 2 * r);
      var sp = Math.sin(view.pitch), cp = Math.cos(view.pitch);
      var s = Math.min(w / (2 * r), h / ((2 * r * sp + top * cp) * 1.08));
      var cam = { yaw: view.yaw, pitch: view.pitch, s: s, cx: w / 2, cy: h / 2 + top * cp * s / 2 };
      var c = proj(cam, mx, my, 0);                                     // centre of the parts in the middle
      cam.cx += w / 2 - c[0]; cam.cy += h / 2 + top * cp * s / 2 - c[1];
      return cam;
    }
    function draw() {
      var dpr = window.devicePixelRatio || 1, w = canvas.clientWidth, h = canvas.clientHeight;
      if (!w || !h) return;
      if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) { canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); }
      var ctx = canvas.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      var parts = D.parts(), cam = camera(w, h, parts);
      var org = css("--org"), grey = css("--tx3"), line = css("--line"), card2 = css("--card2"), card = css("--card"), pet = css("--pet"), err = css("--err"), tx = css("--tx");
      var dark = document.documentElement.dataset.theme === "dark";
      // bed: a plate with a visible edge, a soft light in the middle and a 50 mm grid
      var disc = [], rim = [];
      for (var a = 0; a < 96; a++) { var ca = Math.cos(a / 48 * Math.PI), sa = Math.sin(a / 48 * Math.PI); disc.push(proj(cam, BED_R * ca, BED_R * sa, 0)); rim.push(proj(cam, BED_R * ca, BED_R * sa, -6)); }
      poly(ctx, rim); ctx.fillStyle = shade(line.length === 7 ? line : "#cfd6d4", dark ? 0.8 : 0.88); ctx.fill();
      var mid0 = proj(cam, 0, 0, 0), grad = ctx.createRadialGradient(mid0[0], mid0[1], 0, mid0[0], mid0[1], BED_R * cam.s);
      grad.addColorStop(0, dark ? shade(card2, 1.25) : card); grad.addColorStop(1, card2);
      poly(ctx, disc); ctx.fillStyle = grad; ctx.fill(); ctx.strokeStyle = line; ctx.lineWidth = 1.2; ctx.stroke();
      ctx.save(); poly(ctx, disc); ctx.clip();
      ctx.strokeStyle = line; ctx.lineWidth = 0.6;
      for (var g = -200; g <= 200; g += 50) {
        var e = Math.sqrt(Math.max(0, BED_R * BED_R - g * g));
        var p1 = proj(cam, g, -e, 0), p2 = proj(cam, g, e, 0), p3 = proj(cam, -e, g, 0), p4 = proj(cam, e, g, 0);
        ctx.beginPath(); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]); ctx.moveTo(p3[0], p3[1]); ctx.lineTo(p4[0], p4[1]); ctx.stroke();
      }
      // soft shadows of the parts on the plate
      ctx.fillStyle = dark ? "rgba(0,0,0,.35)" : "rgba(20,40,40,.14)"; ctx.filter = "blur(4px)";
      parts.forEach(function (p) { if (p.polygon.length >= 3) { poly(ctx, p.polygon.map(function (q) { return proj(cam, q[0] + 3, q[1] - 3, 0); })); ctx.fill(); } });
      ctx.filter = "none"; ctx.restore();
      var front = proj(cam, 0, -BED_R - 14, 0);
      ctx.fillStyle = grey; ctx.font = "11px system-ui, sans-serif"; ctx.textAlign = "center"; ctx.fillText("Tür", front[0], front[1] + 4);
      // parts, far ones first
      shapes = [];
      var order = parts.filter(function (p) { return p.polygon.length >= 3; }).map(function (p) {
        var c = p.center || [0, 0];
        return { p: p, depth: proj(cam, c[0], c[1], p.height / 2)[2] };
      }).sort(function (a, b) { return b.depth - a.depth; });
      var badges = [];
      order.forEach(function (o) {
        var p = o.p, base = p.skipped ? grey : p.name === picked.name ? pet : org, done = p.done;
        var bottom = p.polygon.map(function (q) { return proj(cam, q[0], q[1], 0); });
        var mid = p.polygon.map(function (q) { return proj(cam, q[0], q[1], done); });
        var top = p.polygon.map(function (q) { return proj(cam, q[0], q[1], p.height); });
        var n = p.polygon.length, area = 0;
        for (var t = 0; t < n; t++) { var u = p.polygon[t], w2 = p.polygon[(t + 1) % n]; area += u[0] * w2[1] - w2[0] * u[1]; }
        var turn = area >= 0 ? 1 : -1;                                     // outward normals for either winding
        function sides(lo, hi, alpha, edge) {
          for (var i = 0; i < n; i++) {
            var j = (i + 1) % n, q = [lo[i], lo[j], hi[j], hi[i]];
            var dx = p.polygon[j][0] - p.polygon[i][0], dy = p.polygon[j][1] - p.polygon[i][1];
            var nx = dy * turn, ny = -dx * turn, len = Math.hypot(nx, ny) || 1;           
            var cyw = Math.cos(cam.yaw), syw = Math.sin(cam.yaw), vy = (nx * syw + ny * cyw) / len;
            if (vy > 0.02) continue;                                        // faces away from the viewer (view looks to +y)
            var light = 0.75 + 0.25 * ((nx * cyw - ny * syw) / len);
            poly(ctx, q); ctx.globalAlpha = alpha; ctx.fillStyle = shade(base, light); ctx.fill(); ctx.globalAlpha = 1;
            if (edge) { ctx.strokeStyle = edge; ctx.lineWidth = 0.7; ctx.stroke(); }
          }
        }
        // printed part solid, the rest as a light ghost
        if (done > 0.01) sides(bottom, mid, p.skipped ? 0.55 : 1, null);
        sides(done > 0.01 ? mid : bottom, top, p.skipped ? 0.12 : 0.22, shade(base, 0.9));
        poly(ctx, top); ctx.globalAlpha = p.skipped ? 0.15 : done >= p.height - 0.01 ? 1 : 0.3; ctx.fillStyle = shade(base, 1.08); ctx.fill(); ctx.globalAlpha = 1;
        ctx.strokeStyle = p.name === hover || p.name === picked.name ? pet : shade(base, 0.8); ctx.lineWidth = p.name === hover || p.name === picked.name ? 2 : 1; ctx.stroke();
        if (done > 0.01 && done < p.height - 0.01) { poly(ctx, mid); ctx.fillStyle = shade(base, 1.15); ctx.fill(); ctx.strokeStyle = shade(base, 0.7); ctx.lineWidth = 1; ctx.stroke(); }
        if (p.skipped) {                                                  // hatch on the top of a skipped part
          ctx.save(); poly(ctx, done > 0.01 ? mid : top); ctx.clip(); ctx.strokeStyle = err; ctx.globalAlpha = 0.35; ctx.lineWidth = 1;
          for (var hx = -w; hx < w * 2; hx += 7) { ctx.beginPath(); ctx.moveTo(hx, 0); ctx.lineTo(hx + h, h); ctx.stroke(); }
          ctx.restore();
        }
        // mark of a skipped part, and the part being printed now
        var c = p.center || [0, 0], tc = proj(cam, c[0], c[1], p.height);
        badges.push({ p: p, x: tc[0], y: tc[1] });
        shapes.push({ name: p.name, hull: hull(bottom.concat(top)), depth: o.depth });
      });
      // number badges over the parts (the same numbers as in the list), on top of everything
      badges.forEach(function (b) {
        var p = b.p, r = 10, y = b.y - 16, col = p.skipped ? err : p.name === picked.name || (p.current && D.printing()) ? pet : org;
        ctx.strokeStyle = col; ctx.lineWidth = 1.2; ctx.globalAlpha = 0.6; ctx.beginPath(); ctx.moveTo(b.x, b.y); ctx.lineTo(b.x, y + r); ctx.stroke(); ctx.globalAlpha = 1;
        if (p.current && D.printing() && !p.skipped) { ctx.fillStyle = col; ctx.globalAlpha = 0.25; ctx.beginPath(); ctx.arc(b.x, y, r + 5, 0, 2 * Math.PI); ctx.fill(); ctx.globalAlpha = 1; }
        ctx.fillStyle = col; ctx.beginPath(); ctx.arc(b.x, y, r, 0, 2 * Math.PI); ctx.fill();
        ctx.strokeStyle = card; ctx.lineWidth = 2; ctx.stroke();
        ctx.fillStyle = "#fff"; ctx.font = "700 11px system-ui, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText(p.skipped ? "✕" : String(p.no), b.x, y + 0.5); ctx.textBaseline = "alphabetic";
      });
      if (!parts.length) {
        ctx.fillStyle = grey; ctx.font = "13px system-ui, sans-serif"; ctx.textAlign = "center";
        ctx.fillText(D.printing() ? "Die Datei enthält keine Teile-Liste" : "Teile erscheinen beim Druck", w / 2, h / 2);
      }
    }
    function at(ev) {
      var r = canvas.getBoundingClientRect(), pt = [ev.clientX - r.left, ev.clientY - r.top], best = null;
      shapes.forEach(function (s) { if (inside(pt, s.hull) && (!best || s.depth < best.depth)) best = s; });
      return best ? best.name : null;
    }
    canvas.addEventListener("pointerdown", function (ev) { if (opts.fixed) { drag = { x: ev.clientX, y: ev.clientY, moved: false, fixed: true }; return; } drag = { x: ev.clientX, y: ev.clientY, yaw: view.yaw, pitch: view.pitch, moved: false }; canvas.setPointerCapture(ev.pointerId); });
    canvas.addEventListener("pointermove", function (ev) {
      if (drag) {
        var dx = ev.clientX - drag.x, dy = ev.clientY - drag.y;
        if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = !drag.fixed;
        if (drag.moved) { view.yaw = drag.yaw - dx * 0.01; view.pitch = Math.max(0.15, Math.min(Math.PI / 2, drag.pitch + dy * 0.01)); canvas.style.cursor = "grabbing"; draw(); }
        return;
      }
      var hv = at(ev);
      if (hv !== hover) { hover = hv; canvas.style.cursor = hv ? "pointer" : "grab"; draw(); }
    });
    canvas.addEventListener("pointerup", function (ev) {
      var d = drag; drag = null; canvas.style.cursor = "grab";
      if (d && !d.moved) { var n = at(ev); picked.name = n; if (opts.onpick) opts.onpick(n); H.refresh(); }
    });
    canvas.addEventListener("pointerleave", function () { if (hover) { hover = null; draw(); } });
    canvas.addEventListener("dblclick", function () { if (opts.fixed) return; view.yaw = -0.6; view.pitch = 0.75; draw(); });
    v.on(draw);
    if (window.ResizeObserver) new ResizeObserver(draw).observe(canvas);
    setTimeout(draw, 0);
    return canvas;
  };

  // ---------- card: plate, list, skip ----------
  // Look (option parts_style): "3d" turnable plate with list, "top" plan view like a print preview with list,
  // "compact" plate only: a click on a part shows its skip button.
  W.partsCard = function (v) {
    var picked = { name: null }, style = String(D.opt("parts_style", "3d"));
    if (style === "top") { view.pitch = Math.PI / 2; view.yaw = 0; }
    var plate = W.plate(v, { height: style === "compact" ? 340 : 300, picked: picked, fixed: style === "top" });
    var list = H.block(v, { "class": "partlist" }, function () { return [D.partsKey(), picked.name, D.printing()]; }, function (b) {
      var parts = D.parts();
      if (style === "compact" && parts.length) parts = parts.filter(function (p) { return p.name === picked.name; });
      if (style === "compact" && !parts.length && D.parts().length) return el("div", { "class": "muted mini", style: "padding:4px 0", text: "Teil im Bild antippen, um es zu überspringen." });
      if (!parts.length) return el("div", { "class": "muted mini", style: "padding:4px 0", text: !D.connected() ? "–" : !D.has("exclude_object") ? "Der Drucker meldet kein exclude_object (in printer.cfg [exclude_object] eintragen)." : D.printing() ? "Diese Datei wurde ohne Teile-Liste gesliced (Option „Objekte beschriften“ und „Objekte ausschließen“)." : "Kein Druck." });
      return parts.map(function (p) {
        var bar = el("i"), info = el("small");
        b.on(function () {
          var q = D.parts().filter(function (x) { return x.name === p.name; })[0] || p, f = q.height ? q.done / q.height : 0;
          bar.style.width = Math.round(f * 100) + "%";
          H.text(info, H.unit(q.height, 1, "mm") + " hoch · " + (q.skipped ? "bei " + H.unit(q.done, 1, "mm") + " gestoppt" : Math.round(f * 100) + " %" + (q.current && D.printing() ? " · jetzt dran" : "")));
        });
        var row = el("div", { "class": "setrow partrow" + (p.name === picked.name ? " sel" : "") + (p.skipped ? " off" : ""), "data-key": "part" + p.name, onclick: function () { picked.name = p.name; H.refresh(); } },
          el("span", { "class": "pno" + (p.skipped ? " off" : p.current && D.printing() ? " now" : ""), text: p.skipped ? "✕" : String(p.no) }),
          el("div", { "class": "l" }, el("span", { "class": "ell", text: p.label, title: p.name }), info, el("div", { "class": "pbar" }, bar)),
          p.skipped ? el("span", { "class": "tag err", text: "übersprungen" }) : null,
          p.skipped ? null : H.button(b, { cls: "sm danger", key: "skip" + p.name, icon: "x", label: "Überspringen", reason: D.skipLocked }, function () { D.skipPart(p.name); }));
        return row;
      });
    });
    return W.card("Teile auf der Platte", "cube", H.t(v, "span", { "class": "sm" }, function () {
      var parts = D.parts(), s = parts.filter(function (p) { return p.skipped; }).length;
      return parts.length ? parts.length + " Teile" + (s ? ", " + s + " übersprungen" : "") + (style === "top" ? " · Klick wählt" : " · ziehen dreht, Klick wählt") : "";
    }), W.bd(el("div", { "class": "platewrap" }, plate,
      el("div", { "class": "plegend" }, el("span", {}, el("i", { "class": "lg done" }), "gedruckt"), el("span", {}, el("i", { "class": "lg open" }), "noch offen"), el("span", {}, el("i", { "class": "lg off" }), "übersprungen"),
        style === "top" ? null : el("button", { type: "button", "class": "preset", title: "Ansicht zurücksetzen", onclick: function () { view.yaw = -0.6; view.pitch = 0.75; H.refresh(); } }, H.ic("refresh")))),
      el("div", { style: "margin-top:10px" }, list)));
  };
}());
