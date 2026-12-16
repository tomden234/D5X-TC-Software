// D5XSlicer (DTC) - touch screen of the printer (13 inch). Mounted in the hub page with a shadow root (the slicer refuses frames).
// Live data from the hub (window.H.D); without the hub it shows demo values. AGPL-3.0.
(function(){"use strict";
window.D5X_mountScreen=function(host,opts){
if(host.__d5x)return;host.__d5x=1;
var root=host.attachShadow({mode:'open'});
root.innerHTML='<style>'+':host{display:block;width:100%;height:100%;--bg:#0f1a1d;--p:#17262a;--p2:#1f3338;--line:#2b464c;--tx:#e8f0ef;--tx2:#8fa6a8;--pet:#18b4bd;--org:#ff8a2a;--ok:#4cc77a;--err:#ff4d4d;--warn:#ffc233;--onorg:#1b1000}\n:host(.light){--bg:#eef2f1;--p:#ffffff;--p2:#e3ebea;--line:#cfdad9;--tx:#1b2628;--tx2:#5a6b6e;--org:#e0701a;--onorg:#fff}\n*{box-sizing:border-box;margin:0}\n.wrap{width:100%;height:100%;overflow:hidden;display:flex;align-items:center;justify-content:center;background:var(--bg);color:var(--tx);font:13px/1.3 system-ui,Segoe UI,Arial,sans-serif}\n#r{width:1920px;height:1080px;position:relative;flex:none;overflow:hidden;transform-origin:center}\n.top{height:34px;display:flex;align-items:center;gap:16px;padding:0 16px;background:var(--p);border-bottom:1px solid var(--line);font-size:14px;color:var(--tx2)}\n.top b{color:var(--tx);font-size:16px}.sp{flex:1}\n.dot{width:10px;height:10px;border-radius:50%;background:var(--err);display:inline-block;margin-right:6px}.dot.on{background:var(--ok)}\n.th{border:1px solid var(--line);background:var(--p2);color:var(--tx);border-radius:16px;padding:4px 12px;font:600 13px inherit;cursor:pointer}\n.nav{display:flex;height:56px;background:var(--p);border-top:1px solid var(--line);position:absolute;bottom:0;left:0;right:0}\n.nav div{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;font-size:12px;color:var(--tx2);gap:2px;cursor:pointer;position:relative}\n.nav div i{font-style:normal;font-size:20px}.nav .on{color:var(--org);background:var(--p2)}\n.nav .bd{position:absolute;top:6px;right:34%;background:var(--err);color:#fff;border-radius:9px;min-width:18px;height:18px;font-size:11px;display:none;align-items:center;justify-content:center}\n.main{position:absolute;top:34px;left:0;right:0;bottom:56px;padding:10px}\n.card{background:var(--p);border:1px solid var(--line);border-radius:10px;padding:9px}\n.btn{display:inline-flex;align-items:center;justify-content:center;min-height:38px;padding:0 14px;border-radius:12px;background:var(--p2);border:1px solid var(--line);font-weight:600;gap:8px;cursor:pointer;color:var(--tx);user-select:none}\n.btn:active{filter:brightness(1.3)}.btn.o{background:var(--org);color:var(--onorg);border-color:var(--org)}.btn.r{background:var(--err);color:#fff;border-color:var(--err)}.btn.g{background:var(--ok);color:#06210f;border-color:var(--ok)}\n.f1>.btn{flex:1}.btn.off{opacity:.4;pointer-events:none}\n.big{font-size:26px;font-weight:700}.mid{font-size:15px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.sm{font-size:11px;color:var(--tx2)}.fn{font-size:17px;font-weight:700;max-width:100%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n.row{display:flex;gap:12px}.col{display:flex;flex-direction:column;gap:12px}.f1{flex:1;min-width:0}.f2{flex:2;min-width:0}\n.bar{height:12px;border-radius:6px;background:var(--p2);overflow:hidden}.bar i{display:block;height:100%;background:var(--pet)}\n.camb{border-radius:12px;background:#0c1416;position:relative;overflow:hidden;border:1px solid var(--line);min-height:90px}\n.camb img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:none}\n.camb .msg{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:var(--tx2);font-size:14px}\n.camb .lb{position:absolute;left:8px;top:6px;font-size:12px;background:#000a;color:#fff;padding:2px 8px;border-radius:6px}\n.sw{display:inline-block;width:22px;height:22px;border-radius:50%;border:2px solid #fff3;vertical-align:middle;background:#555}\n.tc{border-radius:12px;background:var(--p);border:2px solid var(--line);padding:10px;position:relative}\n.tc.act{border-color:var(--org)}.tc.emp{opacity:.5}\n.tag{font-size:11px;padding:2px 8px;border-radius:99px;background:var(--p2);color:var(--tx2)}.tag.o{background:var(--org);color:var(--onorg)}\n.g1{display:grid;gap:12px}\n.ring{border-radius:50%;display:flex;align-items:center;justify-content:center;flex-direction:column}\n.cons{font:12px/1.4 Consolas,monospace;color:var(--tx2);overflow:hidden}.cons .e{color:var(--err)}.cons .c{color:var(--pet)}\n.note{position:absolute;left:14px;right:14px;bottom:64px;background:var(--p2);border:1px solid var(--line);border-radius:10px;padding:8px 14px;font-size:14px;display:none;z-index:5}\n.note.on{display:block}\n.mod{position:absolute;inset:0;background:#000b;display:flex;align-items:center;justify-content:center;z-index:9}\n.mod .card{width:560px;text-align:center;padding:22px}\n.tbl{width:100%;border-collapse:collapse}.tbl td,.tbl th{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left;font-size:12px}\n.g2{display:grid;gap:10px}\n.sml{min-height:30px!important;padding:0 10px!important}\n'+'</style><div class="wrap"></div>';
var Hh = window.H, D = Hh && Hh.D, LIVE = !!D;
var bs = [], timers = [];
function h(tag, a) { var e = document.createElement(tag), k; a = a || {};
  for (k in a) { var v = a[k]; if (v == null || v === false) continue; if (k === 'text') e.textContent = v; else if (k === 'cls') e.className = v; else if (k === 'css') e.style.cssText = v; else if (k.slice(0, 2) === 'on') e.addEventListener(k.slice(2), v); else e.setAttribute(k, v); }
  for (var i = 2; i < arguments.length; i++) { var c = arguments[i]; if (c == null || c === false) continue; if (Array.isArray(c)) c.forEach(function (x) { if (x) e.appendChild(x); }); else e.appendChild(typeof c === 'object' ? c : document.createTextNode(String(c))); }
  return e; }
function bind(e, fn) { bs.push(function () { fn(e); }); fn(e); return e; }
function txt(tag, cls, fn) { return bind(h(tag, { cls: cls }), function (e) { var t = fn(); if (e.textContent !== t) e.textContent = t; }); }
function de(v, d) { if (v == null || !isFinite(v)) return '–'; return Number(v).toFixed(d == null ? 0 : d).replace('.', ','); }
function dur(s) { if (s == null || !isFinite(s) || s < 0) return '–'; s = Math.round(s); return s < 60 ? s + ' s' : Math.floor(s / 3600) + ' h ' + String(Math.floor(s % 3600 / 60)).padStart(2, '0') + ' min'; }
function clock(d) { return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); }
// ---- data adapter: live from the hub (window.H.D), otherwise demo values ----
var nozzleDocks = LIVE ? D.nozzleDocks : [0, 1, 2, 3, 6, 7, 8, 9];
var demo = { t: 0 };
var A = {
  conn: function () { return LIVE ? D.connected() : true; },
  klippy: function () { return LIVE ? D.klippyText() : 'Klipper bereit'; },
  state: function () { return LIVE ? D.printState() : 'printing'; },
  stateText: function () { return LIVE ? (D.connected() ? D.stateText() : 'Getrennt') : 'Druckt (Demo)'; },
  printing: function () { return LIVE ? D.printing() : true; },
  paused: function () { return A.state() === 'paused'; },
  progress: function () { return LIVE ? D.progress() : 0.37; },
  file: function () { return LIVE ? D.filename() : 'Benchy_5Farben.gcode'; },
  layer: function () { return LIVE ? D.layer() : { cur: 142, total: 380 }; },
  rest: function () { return LIVE ? D.remaining() : 8040; },
  fin: function () { return LIVE ? D.finishAt() : new Date(Date.now() + 8040000); },
  active: function () { return LIVE ? D.activeTool() : 2; },
  tool: function (i) { return LIVE ? D.tool(i) : { index: i, colour: ['#e53935', '#1e88e5', '#fdd835', '#43a047', null, null, '#ffffff', '#333333', '#ff8a2a', '#8e24aa'][i], type: ['PLA', 'PETG', 'PLA', 'PLA', null, null, 'PLA+', 'ABS', 'PETG', 'TPU'][i], nozzle: [0.25, 0.5, 0.5, 0.5, 0, 0, 0.5, 0.5, 0.5, 1.0][i], remainingG: 800 - i * 90 }; },
  heater: function (k) { if (LIVE) return D.heater(k); var m = { noz: [212, 215], bedI: [60, 60], cham: [38, 0] }[k] || [k == '2' ? 212 : 24, k == '2' ? 215 : 0]; return { temp: m[0], target: m[1], present: true }; },
  pos: function () { return LIVE ? D.position() : [12, -40.5, 38.2]; },
  light: function () { return LIVE ? D.lightOn() : false; },
  lights: function () { return LIVE ? D.lights().length > 0 : true; },
  locked: function () { return LIVE ? D.locked() : null; },
  offline: function () { return LIVE ? D.offline() : null; },
  log: function () { return LIVE ? D.logLines().slice(-9) : [{ message: 'Demo: keine Verbindung zum Drucker', kind: 'info' }]; },
  cam: function (id) { return LIVE ? D.camera(id) : null; }
};
function gcode(s, ok) { if (!LIVE) return; D.gcode(s, ok); }
function note(root, msg) { var n = root.querySelector('.note'); if (!n) return; n.textContent = msg; n.classList.add('on'); clearTimeout(note.t); note.t = setTimeout(function () { n.classList.remove('on'); }, 3500); }
// ---- widgets ----
function camBox(id, css) {
  var img = h('img', { alt: id }), msg = h('div', { cls: 'msg' }), box = h('div', { cls: 'camb', css: css || '' }, img, msg, h('div', { cls: 'lb', text: id }));
  var url = null, at = 0, stream = false, snap = false, busy = false, failAt = 0;
  bs.push(function () {
    var c = A.cam(id), key = c ? (c.stream || '') + '|' + (c.snapshot || '') : null;
    if (key !== url) { url = key; stream = false; snap = false; busy = false; img.removeAttribute('src'); img.style.display = 'none'; at = 0; }
    if (!c) { msg.textContent = A.conn() ? 'Keine Kamera gemeldet' : (LIVE ? 'Nicht verbunden' : 'Kamerabild (Demo)'); msg.style.display = ''; return; }
    if (c.stream && !snap) { if (!stream) { stream = true; img.src = c.stream; } }
    else if (c.snapshot && !busy && Date.now() - at > 350 && Date.now() > failAt) { at = Date.now(); busy = true; img.src = c.snapshot + (c.snapshot.indexOf('?') < 0 ? '?' : '&') + 't=' + at; }
  });
  img.addEventListener('load', function () { busy = false; img.style.display = 'block'; msg.style.display = 'none'; });
  img.addEventListener('error', function () { busy = false; var c = A.cam(id); if (stream && !snap && c && c.snapshot) { snap = true; stream = false; img.removeAttribute('src'); return; } failAt = Date.now() + 4000; img.style.display = 'none'; msg.style.display = ''; msg.textContent = 'Kein Bild'; });
  box.stop = function () { img.removeAttribute('src'); };
  return box; }
function swatch(i) { return bind(h('span', { cls: 'sw' }), function (e) { e.style.background = A.tool(i).colour || '#555'; }); }
function btn(label, cls, fn, enabled) { var b = h('div', { cls: 'btn ' + (cls || ''), text: label, onclick: function () { if (!b.classList.contains('off')) fn(); } }); if (enabled) bind(b, function () { b.classList.toggle('off', !!enabled()); }); return b; }
function ring(sz) { var r = h('div', { cls: 'ring' }), inner = h('div', { cls: 'ring', css: 'width:' + (sz - 28) + 'px;height:' + (sz - 28) + 'px;background:var(--p)' }, txt('div', 'big', function () { var p = A.progress(); return p == null ? '–' : Math.round(p * 100) + ' %'; }), txt('div', 'sm', function () { var l = A.layer(); return l.cur != null && l.total ? l.cur + '/' + l.total : ''; }));
  r.style.width = r.style.height = sz + 'px'; r.appendChild(inner);
  bs.push(function () { var p = A.progress() || 0; r.style.background = 'conic-gradient(var(--org) ' + (p * 360) + 'deg,var(--p2) 0)'; }); return r; }
function stat(label, fn) { return h('div', { cls: 'f1' }, h('div', { cls: 'sm', text: label }), txt('div', 'mid', fn)); }
function tmpLine(label, key) { return h('div', { cls: 'f1' }, h('div', { cls: 'sm', text: label }), txt('div', 'mid', function () { var x = A.heater(key); return x.present ? de(x.temp, 0) + ' °C' : '–'; }), txt('div', 'sm', function () { var x = A.heater(key); return x.target ? 'Soll ' + de(x.target, 0) + ' °C' : 'aus'; })); }
// ---- pages ----
var NAV = [['⌂', 'Start'], ['⛭', 'Köpfe'], ['✥', 'Bewegung'], ['♨', 'Temp'], ['⚠', 'Meldungen'], ['⚙', 'Mehr'], ['▤', 'Dateien'], ['◍', 'Filament'], ['⌖', 'Kalibrieren']];
var PG = [];
function toolList() { var l = h('div', { css: 'width:100%;display:flex;flex-direction:column;gap:6px' });
  nozzleDocks.forEach(function (i) { var r = h('div', { cls: 'row', css: 'align-items:center;padding:5px 8px;border-radius:8px;border:1px solid var(--line)' }, h('b', { text: 'T' + i, css: 'width:28px' }), swatch(i), txt('span', 'f1', function () { var t = A.tool(i); return (t.type || 'leer') + (t.nozzle ? ' · ' + de(t.nozzle, 2) + ' mm' : ''); }), txt('span', 'sm', function () { var x = A.heater(String(i)); return x.present ? de(x.temp, 0) + ' °C' : ''; }), txt('span', 'tag', function () { return A.active() === i ? 'im Einsatz' : ''; }));
    bind(r, function (e) { e.style.borderColor = A.active() === i ? 'var(--org)' : 'var(--line)'; }); l.appendChild(r); }); return l; }

function pauseBtn() { var p = btn('', '', function () { if (LIVE) D.pauseResume(); }, function () { return !A.printing(); }); bind(p, function (e) { var t = A.paused() ? '▶ Weiter' : '⏸ Pause'; if (e.textContent !== t) e.textContent = t; }); return p; }
function headsList() { var l = h('div'); nozzleDocks.forEach(function (i) { l.appendChild(bind(h('div', { cls: 'row', css: 'align-items:center;padding:4px 0;border-bottom:1px solid var(--line)' }, h('b', { text: 'T' + i, css: 'width:24px' }), swatch(i), txt('span', 'f1', function () { var t = A.tool(i); return (t.type || 'leer') + (t.nozzle ? ' · ' + de(t.nozzle, 2) + ' mm' : ''); }), txt('span', 'sm', function () { var x = A.heater(String(i)); return x.present ? de(x.temp, 0) + ' °C' : ''; }), txt('span', 'tag', function () { return A.active() === i ? 'Einsatz' : ''; })), function (e) { e.style.color = A.active() === i ? 'var(--org)' : ''; })); }); return l; }
function tmp(label, key) { return h('div', { cls: 'f1' }, h('div', { cls: 'sm', text: label }), txt('div', 'm', function () { var x = A.heater(key); return x.present ? de(x.temp, 0) + ' °C' : '–'; }), txt('div', 'sm', function () { var x = A.heater(key); return x.target ? 'Soll ' + de(x.target, 0) : 'aus'; })); }
// Start (Runde 2, Variante 1): Auftrag + Köpfe | Kameras | Temperaturen + Knöpfe
PG[0] = function () {
  return h('div', { cls: 'row', css: 'height:100%' },
    h('div', { cls: 'card', css: 'width:430px;overflow:hidden' },
      h('div', { cls: 'row', css: 'align-items:center' }, ring(110), h('div', { cls: 'f1' }, txt('div', 'fn', function () { return A.file() || 'Kein Auftrag'; }), txt('div', 'sm', function () { var f = A.fin(); return A.printing() ? 'noch ' + dur(A.rest()) + (f ? ' · fertig ' + clock(f) : '') : A.stateText(); }))),
      h('div', { cls: 'row', css: 'margin:12px 0' }, stat('Verstrichen', function () { return LIVE ? dur(D.elapsed()) : '–'; }), stat('Restzeit', function () { return A.printing() ? dur(A.rest()) : '–'; }), stat('Zustand', function () { return A.stateText(); })),
      h('div', { cls: 'sm', text: 'Köpfe' }), headsList()),
    h('div', { cls: 'col f1' }, camBox('K1', 'flex:1'), h('div', { cls: 'row', css: 'height:200px' }, camBox('K2', 'flex:1'), camBox('K3', 'flex:1'))),
    h('div', { cls: 'col', css: 'width:300px' },
      h('div', { cls: 'card' }, h('div', { cls: 'row' }, tmp('Düse', 'noz'), tmp('Bett', 'bedI')), h('div', { cls: 'row', css: 'margin-top:8px' }, tmp('Kammer', 'cham'),
        h('div', { cls: 'f1' }, h('div', { cls: 'sm', text: 'Werkzeug' }), txt('div', 'm', function () { var a = A.active(); return a == null || a < 0 ? '–' : 'T' + a; }), txt('div', 'sm', function () { var a = A.active(); return a != null && a >= 0 ? (A.tool(a).type || '') : ''; })))),
      h('div', { cls: 'card f1' }, h('div', { cls: 'sm', text: 'Klipper' }), txt('div', 'm', function () { return A.klippy(); }), h('div', { cls: 'sm', css: 'margin-top:8px', text: 'Schicht' }), txt('div', 'm', function () { var l = A.layer(); return l.cur != null && l.total ? l.cur + ' / ' + l.total : '–'; })),
      pauseBtn(), btn('■ Abbruch', 'r', function () { if (LIVE) D.cancelPrint(); }, function () { return !A.printing(); })));
};
// Köpfe (Variante 2): acht kleine Karten
PG[1] = function () {
  var g = h('div', { cls: 'g2', css: 'grid-template-columns:repeat(4,1fr);grid-template-rows:1fr 1fr;height:100%' });
  nozzleDocks.forEach(function (i) {
    var c = h('div', { cls: 'card' }, h('div', { cls: 'row', css: 'align-items:center' }, h('span', { cls: 'big', css: 'font-size:18px', text: 'T' + i }), swatch(i), h('span', { css: 'flex:1' }), txt('span', 'tag', function () { return A.active() === i ? 'Einsatz' : ''; })),
      txt('div', '', function () { var t = A.tool(i); return (t.type || 'kein Filament') + (t.nozzle ? ' · ' + de(t.nozzle, 2) + ' mm' : ''); }),
      txt('div', 'sm', function () { var x = A.heater(String(i)); return (x.present ? de(x.temp, 0) + ' °C' + (x.target ? ' → ' + de(x.target, 0) : '') : '–') + ' · Dock ' + (i + 1); }),
      h('div', { cls: 'bar', css: 'margin-top:6px' }, bind(h('i'), function (e) { var t = A.tool(i); e.style.width = Math.max(0, Math.min(100, (t.remainingG || 0) / 10)) + '%'; e.style.background = t.colour || 'var(--pet)'; })),
      txt('div', 'sm', function () { var t = A.tool(i); return t.remainingG != null ? de(t.remainingG, 0) + ' g übrig' : ''; }));
    bind(c, function (e) { e.style.borderColor = A.active() === i ? 'var(--org)' : ''; e.style.opacity = A.tool(i).type ? '1' : '.5'; }); g.appendChild(c); });
  return g;
};
var step = 10;
function jog(axis, sign) { return function () { var w = A.locked(); if (w) return note(this_root, w); gcode('G91\nG1 ' + axis + (sign * step) + ' F' + (axis === 'Z' ? 3000 : 9000) + '\nG90'); }; }
var this_root = null;

// Bewegung (Variante 1)
PG[2] = function () {
  function j(label, ax, s) { var b = btn(label, '', jog(ax, s), function () { return A.locked(); }); b.style.height = '46px'; return b; }
  var stepRow = h('div', { cls: 'row', css: 'margin-top:6px' });
  [0.1, 1, 10, 50].forEach(function (s) { var b = btn(String(s).replace('.', ','), '', function () { step = s; Array.prototype.forEach.call(stepRow.children, function (n) { n.classList.remove('o'); }); b.classList.add('o'); }); if (s === step) b.classList.add('o'); b.style.flex = '1'; b.style.padding = '0'; stepRow.appendChild(b); });
  var home = btn('⌂', 'o', function () { var w = A.locked(); if (w) note(this_root, w); else if (LIVE) D.homeAll(); }, function () { return A.locked(); }); home.style.height = '46px';
  var pad = h('div', { cls: 'g2', css: 'grid-template-columns:repeat(3,1fr);margin-top:6px' }, h('div'), j('▲', 'Y', 1), h('div'), j('◀', 'X', -1), home, j('▶', 'X', 1), h('div'), j('▼', 'Y', -1), h('div'));
  return h('div', { cls: 'row', css: 'height:100%' },
    h('div', { cls: 'card', css: 'width:330px' }, h('div', { cls: 'sm', text: 'XY' }), pad, h('div', { cls: 'sm', css: 'margin-top:12px', text: 'Z' }), h('div', { cls: 'row', css: 'margin-top:6px' }, h('div', { cls: 'f1', css: 'display:flex' }, j('▲ Z+', 'Z', 1)), h('div', { cls: 'f1', css: 'display:flex' }, j('▼ Z−', 'Z', -1))), h('div', { cls: 'sm', css: 'margin-top:12px', text: 'Schritt (mm)' }), stepRow),
    h('div', { cls: 'col f1' }, camBox('K1', 'flex:1'), h('div', { cls: 'card row', css: 'align-items:center' },
      stat('X', function () { var p = A.pos(); return p ? de(p[0], 1) : '–'; }), stat('Y', function () { var p = A.pos(); return p ? de(p[1], 1) : '–'; }), stat('Z', function () { var p = A.pos(); return p ? de(p[2], 1) : '–'; }),
      stat('Zustand', function () { return LIVE ? (D.homed() === true ? 'referenziert' : D.homed() === false ? 'nicht referenziert' : '–') : 'Demo'; }),
      btn('Alle homen', '', function () { var w = A.locked(); if (w) note(this_root, w); else if (LIVE) D.homeAll(); }, function () { return A.locked(); }), btn('Motoren aus', '', function () { if (LIVE) D.motorsOff(); }, function () { return A.locked(); }))));
};
function setT(key, delta) { return function () { var w = A.offline(); if (w) return note(this_root, w); var x = A.heater(key), n = x.name || (LIVE ? D.heaterName(key) : null); if (!n) return; var t = delta === 0 ? 0 : Math.max(0, Math.min(LIVE ? D.maxTemp(key) : 300, (x.target || x.temp || 0) + delta)); gcode('SET_HEATER_TEMPERATURE HEATER=' + n + ' TARGET=' + t); }; }

// Temperaturen (Variante 2): Verlauf + Regler
var hist = { noz: [], bed: [] };
function sample() { var n = A.heater('noz'), b = A.heater('bedI'), t = Date.now(); [['noz', n], ['bed', b]].forEach(function (p) { var a = hist[p[0]]; if (p[1].temp != null && (!a.length || t - a[a.length - 1][0] > 4000)) a.push([t, p[1].temp]); while (a.length && t - a[0][0] > 600000) a.shift(); }); }
function line(a, col, w, hh, mx) { if (a.length < 2) return ''; var t0 = Date.now() - 600000; return '<polyline fill="none" stroke="' + col + '" stroke-width="2.5" points="' + a.map(function (p) { return ((p[0] - t0) / 600000 * w).toFixed(1) + ',' + (hh - p[1] / mx * hh).toFixed(1); }).join(' ') + '"/>'; }
PG[3] = function () {
  function card(l, key) { return h('div', { cls: 'card', css: 'flex:none' }, h('div', { cls: 'sm', text: l }), txt('div', 'big', function () { var x = A.heater(key); return x.present ? de(x.temp, 0) + ' °C' : '–'; }), txt('div', 'sm', function () { var x = A.heater(key); return x.target ? 'Soll ' + de(x.target, 0) + ' °C' : 'aus'; }),
    h('div', { cls: 'row', css: 'margin-top:6px' }, btn('−5', 'sml', setT(key, -5)), btn('+5', 'sml', setT(key, 5)), btn('aus', 'sml', setT(key, 0)))); }
  var gr = bind(h('div', { css: 'flex:1;min-height:0' }), function (e) { sample(); e.innerHTML = '<svg viewBox="0 0 800 260" preserveAspectRatio="none" style="width:100%;height:100%">' + line(hist.noz, '#ff8a2a', 800, 260, 300) + line(hist.bed, '#18b4bd', 800, 260, 120) + '</svg>'; });
  return h('div', { cls: 'row', css: 'height:100%' }, h('div', { cls: 'card', css: 'flex:3;min-width:0;display:flex;flex-direction:column' }, h('div', { cls: 'sm', text: 'Verlauf letzte 10 min (orange Düse, blau Bett)' }), gr),
    h('div', { cls: 'col f1' }, card('Bett', 'bedI'), card('Düse (aktives Werkzeug)', 'noz'), card('Kammer', 'cham')));
};
// Meldungen (Variante 1)
PG[4] = function () {
  var cons = bind(h('div', { cls: 'cons' }), function (e) { var L = A.log(), key = L.length + ':' + (L.length ? L[L.length - 1].message : ''); if (e.__k === key) return; e.__k = key; e.textContent = ''; L.forEach(function (l) { e.appendChild(h('div', { cls: l.kind === 'err' ? 'e' : l.kind === 'cmd' ? 'c' : '', text: l.message })); }); });
  return h('div', { cls: 'row', css: 'height:100%' },
    h('div', { cls: 'col f2' },
      bind(h('div', { cls: 'card row', css: 'align-items:center' }, txt('div', 'big f1', function () { return A.klippy(); }), txt('div', 'sm', function () { return A.stateText(); })), function (e) { e.style.borderLeft = '5px solid ' + (A.klippy() === 'Klipper bereit' && A.state() !== 'error' ? 'var(--ok)' : 'var(--err)'); }),
      h('div', { cls: 'card f1' }, h('div', { cls: 'sm', text: 'Konsole' }), h('div', { css: 'margin-top:6px' }, cons)),
      h('div', { cls: 'row' }, pauseBtn(), btn('Firmware-Neustart', '', function () { if (LIVE) D.firmwareRestart(); }, function () { return !A.conn(); }), btn('NOT-AUS', 'r', function () { if (LIVE) D.emergency(); }))),
    h('div', { cls: 'col f1' }, camBox('K1', 'flex:1'), camBox('K3', 'flex:1')));
};
// Mehr (kleine Kacheln)
PG[5] = function () {
  function tile(ic, label, fn, off) { var t = h('div', { cls: 'card', css: 'text-align:center;padding:16px 6px;cursor:pointer', onclick: function () { fn(); } }, h('div', { css: 'font-size:26px', text: ic }), txt('div', '', function () { return typeof label === 'function' ? label() : label; })); if (off) bind(t, function (e) { e.style.opacity = off() ? '.4' : '1'; }); return t; }
  function chk(f) { return function () { var w = A.locked(); if (w) note(this_root, w); else if (LIVE) f(); }; }
  return h('div', { cls: 'g2', css: 'grid-template-columns:repeat(6,1fr);align-content:start' },
    tile('💡', function () { return A.light() ? 'Licht aus' : 'Licht an'; }, function () { if (LIVE) D.toggleLight(); }, function () { return !A.lights(); }),
    tile('🌗', 'Hell / Dunkel', function () { this_theme(); }),
    tile('🎯', 'Selbsttest', chk(function () { D.selftest(); }), function () { return A.locked(); }),
    tile('🧽', 'Wischen / Spülen', function () { var w = LIVE ? D.wipeLocked() : null; if (w) note(this_root, w); else if (LIVE) D.wipe(); }, function () { return LIVE ? D.wipeLocked() : null; }),
    tile('⌂', 'Alle homen', chk(function () { D.homeAll(); }), function () { return A.locked(); }),
    tile('⏻', 'Motoren aus', chk(function () { D.motorsOff(); }), function () { return A.locked(); }),
    tile('⟳', 'Firmware-Neustart', function () { if (LIVE) D.firmwareRestart(); }, function () { return !A.conn(); }),
    h('div', { cls: 'card', css: 'text-align:center;padding:26px 6px;background:var(--err);color:#fff;font-weight:700;font-size:16px;cursor:pointer', text: 'NOT-AUS', onclick: function () { if (LIVE) D.emergency(); else note(this_root, 'Demo: kein Drucker verbunden'); } }));
};

// Dateien: Aufträge auf dem Drucker, antippen = drucken (mit Rückfrage)
var files = { list: null, err: null, at: 0, busy: false };
function loadFiles() { if (!LIVE || files.busy || Date.now() - files.at < 20000) return; files.busy = true; files.at = Date.now();
  Hh.request('GET', '/server/files/list?root=gcodes').then(function (r) { files.busy = false; if (r.ok && Array.isArray(r.result)) { files.list = r.result.slice().sort(function (a, b) { return (b.modified || 0) - (a.modified || 0); }); files.err = null; } else files.err = r.error || 'Keine Antwort'; }); }
PG[6] = function () {
  var box = bind(h('div'), function (e) { loadFiles(); var key = files.list ? files.list.length + ':' + (files.list[0] && files.list[0].path) : files.err || 'x'; if (e.__k === key + ':' + A.printing()) return; e.__k = key + ':' + A.printing(); e.textContent = '';
    if (!LIVE) { e.textContent = 'Demo: keine Verbindung zum Drucker'; return; }
    if (files.err) { e.textContent = 'Dateiliste nicht verfügbar: ' + files.err; return; }
    if (!files.list) { e.textContent = 'Lade Dateiliste …'; return; }
    if (!files.list.length) { e.textContent = 'Keine Aufträge auf dem Drucker.'; return; }
    var t = h('table', { cls: 'tbl' }, h('tr', {}, h('th', { text: 'Datei' }), h('th', { text: 'Geändert' }), h('th', { text: 'Größe' }), h('th', { text: '' })));
    files.list.slice(0, 40).forEach(function (f) { var b = btn('▶ Drucken', 'o sml', function () { if (LIVE) D.startPrint(f.path); }, function () { return A.locked(); });
      t.appendChild(h('tr', {}, h('td', { text: f.path }), h('td', { text: Hh.when(f.modified) }), h('td', { text: f.size != null ? de(f.size / 1048576, 1) + ' MB' : '' }), h('td', {}, b))); });
    e.appendChild(t); });
  return h('div', { cls: 'card', css: 'height:100%;overflow:auto' }, h('div', { cls: 'sm', text: 'Aufträge auf dem Drucker (neueste zuerst). Drucken ist nur im Leerlauf möglich.' }), box);
};
// Filament: acht Köpfe, Werkzeug holen
PG[7] = function () {
  var t = h('table', { cls: 'tbl' }, h('tr', {}, h('th', { text: 'Kopf' }), h('th', { text: 'Farbe' }), h('th', { text: 'Material' }), h('th', { text: 'Düse' }), h('th', { text: 'Rest' }), h('th', { text: 'Temp' }), h('th', { text: '' })));
  nozzleDocks.forEach(function (i) { t.appendChild(h('tr', {}, h('td', {}, h('b', { text: 'T' + i })), h('td', {}, swatch(i)), txt('td', '', function () { return A.tool(i).type || 'leer'; }), txt('td', '', function () { var n = A.tool(i).nozzle; return n ? de(n, 2) + ' mm' : '–'; }), txt('td', '', function () { var g = A.tool(i).remainingG; return g != null ? de(g, 0) + ' g' : '–'; }), txt('td', '', function () { var x = A.heater(String(i)); return x.present ? de(x.temp, 0) + ' °C' : '–'; }),
    h('td', {}, btn('Werkzeug holen', 'sml', function () { var w = A.locked(); if (w) return note(this_root, w); gcode('T' + i, 'Werkzeug T' + i); }, function () { return A.locked(); })))); });
  return h('div', { cls: 'card', css: 'height:100%;overflow:auto' }, h('div', { cls: 'sm', text: 'Filament und Düsen der acht Köpfe. Zuweisen und ACE-Steuerung folgen, sobald der Materialspeicher angebunden ist.' }), t);
};
// Kalibrieren: häufige Abläufe, alle mit Rückfrage
PG[8] = function () {
  function cal(ic, label, text, script) { return h('div', { cls: 'card', css: 'text-align:center;padding:18px 6px;cursor:pointer', onclick: function () { var w = A.locked(); if (w) return note(this_root, w); if (LIVE) D.act({ title: label + '?', text: text, script: script, ok: 'Ausführen' }); } }, h('div', { css: 'font-size:26px', text: ic }), h('div', { text: label }), h('div', { cls: 'sm', css: 'margin-top:4px', text: text })); }
  return h('div', { cls: 'g2', css: 'grid-template-columns:repeat(4,1fr);align-content:start' },
    cal('⌂', 'Alle Achsen homen', 'Wagen fahren zu den Endschaltern. Bauraum frei halten.', 'G28'),
    cal('📐', 'Delta kalibrieren', 'Misst Türme und Radius. Dauert mehrere Minuten.', 'G28\nDELTA_CALIBRATE'),
    cal('🛏', 'Bett messen', 'Misst das Druckbett (Mesh).', 'G28\nBED_MESH_CALIBRATE'),
    cal('💾', 'Mesh speichern', 'Speichert das Bett-Mesh und startet Klipper neu.', 'SAVE_CONFIG'),
    cal('🎯', 'Selbsttest Köpfe', 'Alle Köpfe holen und zurücklegen.', 'D5X_CALIBRATE_TOOLCHECK'),
    cal('🧽', 'Wischen / Spülen', 'Kopf fährt zur Reinigungsstation.', 'DX_PRIME_STATION'));
};
var this_host = null, this_theme = null, setSize = null;
// ---- shell ----
var root = host.shadowRoot, r = h('div', { id: 'r' }), cur = +(opts && opts.page || 0), pageEl = null, mainEl = null;
this_root = r; this_host = host;
this_theme = function () { setTheme(host.classList.contains('light') ? 'dark' : 'light'); };
function setTheme(t) { host.classList.toggle('light', t === 'light'); try { localStorage.setItem('bs-theme', t); } catch (e) {} }
var q = new URLSearchParams(opts && opts.search || '');
var saved = null; try { saved = localStorage.getItem('bs-theme'); } catch (e) {}
setTheme(q.get('theme') || saved || 'dark');
var SIZES = { klein: 2240, mittel: 1920, gross: 1600, riesig: 1360 }, size = 'riesig';
size = q.get('size') || 'riesig';
if (!SIZES[size]) size = 'riesig';
setSize = function (n) { size = n; fit(); };

var topbar = h('div', { cls: 'top' }, h('b', { text: 'DTC (5X)' }), bind(h('span'), function (e) { e.textContent = ''; e.appendChild(h('span', { cls: 'dot' + (A.conn() ? ' on' : '') })); e.appendChild(document.createTextNode(A.conn() ? 'verbunden' : 'nicht verbunden')); }),
  h('span', { cls: 'sp', css: 'flex:1' }), txt('span', '', function () { return A.stateText(); }), txt('span', '', function () { var x = A.heater('noz'); return 'Düse ' + (x.present ? de(x.temp, 0) : '–') + ' °C'; }), txt('span', '', function () { var x = A.heater('bedI'); return 'Bett ' + (x.present ? de(x.temp, 0) : '–') + ' °C'; }),   h('div', { cls: 'th', text: '☀ / 🌙', onclick: function () { this_theme(); } }));
var sizeBtn = null;
var shellBs = bs.slice(); bs = [];
var navEl = h('div', { cls: 'nav' }), noteEl = h('div', { cls: 'note' });
NAV.forEach(function (n, i) { var d = h('div', { onclick: function () { go(i); } }, h('i', { text: n[0] }), n[1]); if (i === 4) d.appendChild(h('span', { cls: 'bd', text: '!' })); navEl.appendChild(d); });
function go(i) {
  cur = i; bs = []; if (pageEl) pageEl.querySelectorAll('.camb').forEach(function (c) { if (c.stop) c.stop(); });
  if (mainEl) mainEl.remove(); mainEl = h('div', { cls: 'main' }); pageEl = PG[i](); mainEl.appendChild(pageEl); r.insertBefore(mainEl, navEl);
  Array.prototype.forEach.call(navEl.children, function (d, k) { d.classList.toggle('on', k === i); });
  tick(true);
}
function tick(force) {
  if (!force && !host.offsetWidth) { if (pageEl) pageEl.querySelectorAll('.camb').forEach(function (c) { if (c.stop) c.stop(); }); return; }
  shellBs.forEach(function (f) { try { f(); } catch (e) { console.error(e); } });
  bs.forEach(function (f) { try { f(); } catch (e) { console.error(e); } });
  var bad = LIVE && A.conn() && (D.klippy() !== 'ready' || A.state() === 'error'), bd = navEl.querySelector('.bd'); if (bd) bd.style.display = bad ? 'flex' : 'none';
}
r.appendChild(topbar); r.appendChild(navEl); r.appendChild(noteEl);
root.querySelector('.wrap').appendChild(r);
function fit() { var W = SIZES[size], H = Math.round(W * 9 / 16); r.style.width = W + 'px'; r.style.height = H + 'px'; var k = Math.min(host.clientWidth / W, host.clientHeight / H) || 1; r.style.transform = 'scale(' + k + ')'; }
if (window.ResizeObserver) new ResizeObserver(fit).observe(host); fit();
go(cur); setInterval(function () { tick(false); }, 700);

};
})();
