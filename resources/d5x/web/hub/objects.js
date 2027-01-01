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
  D.parts = function () {
    var s = state(), m = D.metaNow(), fallback = m ? H.num(m.object_height) : null;
    if (!s || !Array.isArray(s.objects)) return [];
    var skipped = s.excluded_objects || [];
    var printed = s.printed_height, complete = D.printState() === "complete";
    return s.objects.map(function (o, i) {
      var h = H.num(o.height !== undefined ? o.height : o.HEIGHT);
      var height = h !== null && h > 0 ? h : fallback !== null && fallback > 0 ? fallback : null;
      var excluded = skipped.indexOf(String(o.name)) >= 0;
      var done = printed ? H.num(printed[o.name]) || 0 : null;
      if (!printed && complete && !excluded && height !== null) done = height;
      if (height !== null && done !== null) done = Math.min(height, done);
      return { name: String(o.name), label: D.partLabel(o.name), center: Array.isArray(o.center) ? o.center.map(H.num) : null,
        polygon: Array.isArray(o.polygon) ? o.polygon.filter(function (p) { return Array.isArray(p) && H.num(p[0]) !== null && H.num(p[1]) !== null; }) : [],
        height: height, done: done, skipped: excluded, current: s.current_object === o.name, no: i + 1 };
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
  // Share (0..1) of the still open print that belongs to skipped parts, plus "extra" (a part about to be skipped).
  // shortcut: by footprint area x height left, ignores infill and travel; exact times would need the slicer's per-part times.
  D.skipShare = function (extra) {
    var parts = D.parts(), z = 0, all = 0, off = 0;
    parts.forEach(function (p) { if (!p.skipped && p.done > z) z = p.done; });
    parts.forEach(function (p) {
      var a = 0, q = p.polygon;
      for (var i = 0; i < q.length; i++) { var n = q[(i + 1) % q.length]; a += q[i][0] * n[1] - n[0] * q[i][1]; }
      var left = Math.abs(a) * Math.max(0, (p.height || 0) - z);
      all += left;
      if (p.skipped || p.name === extra) off += left;
    });
    return all > 0 ? Math.min(0.99, off / all) : 0;
  };
  // {now, then, saved}: finish time before and after and the seconds saved, null while unknown
  D.skipTimes = function (extra) {
    var raw = D.remainingRaw(), from = D.skipShare(), to = D.skipShare(extra);
    if (raw === null || D.printState() === "paused") return null;
    var before = raw * (extra ? 1 - from : 1), after = raw * (1 - to);
    if (before - after < 60) return null;
    var at = function (s) { return H.clock(new Date(Date.now() + s * 1000)); };
    return { before: at(before), after: at(after), saved: before - after };
  };
  D.skipPart = function (name) {
    var parts = D.parts(), left = parts.filter(function (p) { return !p.skipped; });
    var p = parts.filter(function (x) { return x.name === name; })[0];
    if (!p || p.skipped) return Promise.resolve(false);
    if (left.length <= 1) { H.toast("Das ist das letzte Teil. Dann lieber den Druck abbrechen.", "error"); return Promise.resolve(false); }
    var t = D.skipTimes(name);
    return D.act({ title: "Teil " + p.no + " überspringen?", text: (t ? "Spart ungefähr " + H.dur(t.saved) + ". Fertig um " + t.after + " statt " + t.before + ". " : "") +
        "„" + p.label + "“ wird ab jetzt nicht mehr gedruckt. Das lässt sich in diesem Druck nicht zurücknehmen.",
      script: "EXCLUDE_OBJECT NAME=" + name, ok: "Überspringen", danger: true, lock: D.skipLocked, done: "Teil wird übersprungen" });
  };

  // ---------- 3D plate ----------
  // Draw the selectable object outlines in their actual plate coordinates.
  var view = { yaw: -0.6, pitch: 0.75 };
  function css(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888"; }
  // plain orthographic camera: look down at pitch from horizontal, yaw about z
  function proj(cam, x, y, z) {
    var cy = Math.cos(cam.yaw), sy = Math.sin(cam.yaw), cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
    var rx = x * cy - y * sy, ry = x * sy + y * cy;
    return [cam.cx + rx * cam.s, cam.cy - (ry * sp + z * cp) * cam.s, ry * cp - z * sp];    // third = depth (larger = farther)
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
      var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      parts.forEach(function (p) { p.polygon.forEach(function (q) { x0 = Math.min(x0, q[0]); y0 = Math.min(y0, q[1]); x1 = Math.max(x1, q[0]); y1 = Math.max(y1, q[1]); }); });
      var mx = 0, my = 0, r = BED_R;
      if (x0 < x1) { mx = (x0 + x1) / 2; my = (y0 + y1) / 2; r = Math.min(BED_R, Math.max(70, Math.hypot(x1 - x0, y1 - y0) / 2 * 1.35)); }
      var sp = Math.sin(view.pitch);
      var s = Math.min(w / (2 * r), h / ((2 * r * sp) * 1.08));
      var cam = { yaw: view.yaw, pitch: view.pitch, s: s, cx: w / 2, cy: h / 2 };
      var c = proj(cam, mx, my, 0);                                     // centre of the parts in the middle
      cam.cx += w / 2 - c[0]; cam.cy += h / 2 - c[1];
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
      if (opts.dark) { card = "#1d2729"; card2 = "#151d1f"; line = "#2e3d3c"; grey = "#8fa5a2"; dark = true; }   // Karte (Frage 1 B): Platte immer dunkel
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
        return { p: p, depth: proj(cam, c[0], c[1], 0)[2] };
      }).sort(function (a, b) { return b.depth - a.depth; });
      var badges = [];
      order.forEach(function (o) {
        var p = o.p, selected = p.name === picked.name || p.name === hover;
        var base = p.skipped ? err : selected ? pet : org;
        var outline = p.polygon.map(function (q) { return proj(cam, q[0], q[1], 0); });
        poly(ctx, outline);
        ctx.fillStyle = base;
        ctx.globalAlpha = p.skipped ? 0.18 : p.done > 0 ? 0.76 : 0.22;
        ctx.fill();
        ctx.globalAlpha = 1;
        ctx.strokeStyle = base;
        ctx.lineWidth = selected ? 2 : 1;
        ctx.stroke();
        var c = p.center || [0, 0], tc = proj(cam, c[0], c[1], 0);
        badges.push({ p: p, x: tc[0], y: tc[1] });
        shapes.push({ name: p.name, outline: outline, depth: o.depth });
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
      shapes.forEach(function (s) { if (inside(pt, s.outline) && (!best || s.depth < best.depth)) best = s; });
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
  // Look (option parts_style): "karte" (default since the choice of 18.12., question 1 B) big plan view on the left,
  // "compact" plate only: a click on a part shows its skip button.
  W.partsCard = function (v) {
    var picked = { name: null }, style = String(D.opt("parts_style", "karte"));
    var karte = style === "karte";
    if (style === "top" || karte) { view.pitch = Math.PI / 2; view.yaw = 0; }
    var plate = W.plate(v, { height: karte ? 440 : style === "compact" ? 340 : 300, picked: picked, fixed: style === "top" || karte, dark: karte });
    var preview = H.block(v, { "class": "parts-preview" }, function () {
      return D.thumbUrl(D.filename() || "", D.metaNow());
    }, function () {
      var url = D.thumbUrl(D.filename() || "", D.metaNow());
      if (!url) return;
      var img = el("img", { alt: "Modellvorschau aus der Druckdatei", loading: "lazy", src: url });
      img.addEventListener("error", function () { img.parentElement.hidden = true; });
      return el("figure", {}, img, el("figcaption", { "class": "mini muted", text: "Modellvorschau aus der Druckdatei" }));
    });
    function legend() {
      return el("div", { "class": "plegend" }, el("span", {}, el("i", { "class": "lg done" }), "gedruckt"), el("span", {}, el("i", { "class": "lg open" }), "noch offen"), el("span", {}, el("i", { "class": "lg off" }), "übersprungen"));
    }
    var list = H.block(v, { "class": "partlist" }, function () { return [D.partsKey(), picked.name, D.printing()]; }, function (b) {
      var parts = D.parts();
      if (style === "compact" && parts.length) parts = parts.filter(function (p) { return p.name === picked.name; });
      if (style === "compact" && !parts.length && D.parts().length) return el("div", { "class": "muted mini", style: "padding:4px 0", text: "Teil im Bild antippen, um es zu überspringen." });
      if (!parts.length) return el("div", { "class": "muted mini", style: "padding:4px 0", text: !D.connected() ? "–" : !D.has("exclude_object") ? "Der Drucker meldet kein exclude_object (in printer.cfg [exclude_object] eintragen)." : D.printing() ? "Diese Datei wurde ohne Teile-Liste gesliced (Option „Objekte beschriften“ und „Objekte ausschließen“)." : "Kein Druck." });
      return parts.map(function (p) {
        var bar = el("i"), info = el("small");
        b.on(function () {
          var q = D.parts().filter(function (x) { return x.name === p.name; })[0] || p, f = q.height && q.done !== null ? q.done / q.height : 0;
          bar.style.width = Math.round(f * 100) + "%";
          var detail = q.done === null ? "Gedruckte Höhe unbekannt" : q.done === 0 ? "Noch nichts gedruckt" :
            H.unit(q.done, 2, "mm") + " gedruckt" + (q.height ? " · " + Math.round(f * 100) + " %" : "");
          H.text(info, detail + (q.current && D.printing() && !q.skipped ? " · jetzt dran" : ""));
        });
        var row = el("div", { "class": "setrow partrow" + (p.name === picked.name ? " sel" : "") + (p.skipped ? " off" : ""), "data-key": "part" + p.name, onclick: function () { picked.name = p.name; H.refresh(); } },
          el("span", { "class": "pno" + (p.skipped ? " off" : p.current && D.printing() ? " now" : ""), text: p.skipped ? "✕" : String(p.no) }),
          el("div", { "class": "l" }, el("span", { "class": "ell", text: p.label, title: p.name }), info, el("div", { "class": "pbar" }, bar)),
          p.skipped ? el("span", { "class": "tag err", text: "übersprungen" }) : null,
          p.skipped ? null : H.button(b, { cls: "sm danger", key: "skip" + p.name, icon: "x", label: "Überspringen", reason: D.skipLocked }, function () { D.skipPart(p.name); }));
        return row;
      });
    });
    var saved = H.block(v, { "class": "partsaved" }, function () { var t = D.skipTimes(); return t && [t.before, t.after, H.dur(t.saved)]; }, function () {
      var t = D.skipTimes();
      return t ? el("div", { "class": "sm", style: "padding:6px 0" }, "Fertig ", el("s", { "class": "muted", text: t.before }), " ", el("b", { text: t.after }),
        el("span", { "class": "tag ok", style: "margin-left:8px", text: "ungefähr " + H.dur(t.saved) + " gespart" })) : null;
    });
    return W.card("Teile auf der Platte", "cube", H.t(v, "span", { "class": "sm" }, function () {
      var parts = D.parts(), s = parts.filter(function (p) { return p.skipped; }).length;
      return parts.length ? parts.length + " Teile" + (s ? ", " + s + " übersprungen" : "") + (style === "top" || karte ? " · Klick wählt" : " · ziehen dreht, Klick wählt") : "";
    }), karte ? W.bd(el("div", { "class": "parts-layout karte" }, el("div", { "class": "platewrap" }, plate, legend()),
      el("div", { "class": "partside" }, list, saved, preview))) : W.bd(el("div", { "class": "parts-layout" }, preview, el("div", { "class": "platewrap" }, plate,
      el("div", { "class": "plegend" }, el("span", {}, el("i", { "class": "lg done" }), "gedruckt"), el("span", {}, el("i", { "class": "lg open" }), "noch offen"), el("span", {}, el("i", { "class": "lg off" }), "übersprungen"),
        style === "top" || karte ? null : el("button", { type: "button", "class": "preset", title: "Ansicht zurücksetzen", onclick: function () { view.yaw = -0.6; view.pitch = 0.75; H.refresh(); } }, H.ic("refresh"))))),
      el("div", { style: "margin-top:10px" }, list, saved)));
  };
}());
