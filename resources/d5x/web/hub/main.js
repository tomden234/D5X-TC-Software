// D5XSlicer (DTC) - Druckerzentrale: frame (left rail, banner), navigation and the messages of the slicer. License: AGPL-3.0.
(function () {
  "use strict";
  var H = window.H, D = H.D, W = H.W, el = H.el;
  var PAGES = [["uebersicht", "Übersicht", "grid"], ["kameras", "Kameras", "camera"], ["druckstatus", "Druckstatus", "printer"], ["werkzeuge", "Werkzeuge & Filament", "tool"],
    ["temperaturen", "Temperaturen", "thermo"], ["bewegung", "Bewegung", "move"], ["konsole", "Konsole", "term"], ["verlauf", "Verlauf", "hist"], ["kalibrieren", "Kalibrieren", "target"], ["fehler", "Fehler", "warn"], ["einstellungen", "Einstellungen", "gear"]];
  // Touch screen of the printer (13 inch) as last menu item. Set to false to switch it off in the slicer (the printer has its own screen).
  var SHOW_BILDSCHIRM = true;
  if (SHOW_BILDSCHIRM) PAGES.push(["bildschirm", "Bildschirm", "grid"]);
  var frame = H.view(), page = H.view(), built = null, pending = 0;

  function render() {
    pending = 0;
    frame.run();
    page.run();
    if (W.fullView) W.fullView.run();
    if (H.ui.drawerView) H.ui.drawerView.run();
  }
  H.refresh = function () { if (!pending) pending = setTimeout(render, 40); };

  // ---------- section "Kalibrieren": built by calib.js, mounted once and then only shown or hidden ----------
  var calib = { mounted: false, shown: false };
  var api = {
    request: function (method, path, body, timeoutMs) {
      return H.request(method, path, body === null ? undefined : body, timeoutMs).then(function (r) { return { ok: r.ok, status: r.status, body: r.body, error: r.error }; });
    },
    open: function (what, tool) { D.open(what, tool === null ? undefined : tool); },
    confirm: function (title, text, yesLabel) { return H.dialog({ title: String(title || ""), text: String(text || ""), ok: yesLabel ? String(yesLabel) : "Ja" }); },
    toast: function (kind, text) { H.toast(String(text || ""), kind); },
    hello: function () { return D.hello; },
    el: H.el
  };
  function calibCall(name) {
    var c = window.D5XCalib;
    if (!c || typeof c[name] !== "function") return false;
    try { c[name].apply(c, Array.prototype.slice.call(arguments, 1)); } catch (e) { console.error(e); }
    return true;
  }
  function showCalib(on) {
    var box = document.getElementById("calib");
    box.hidden = !on;
    document.getElementById("pagehost").hidden = on;
    if (on && !calib.mounted) {
      calib.mounted = calibCall("mount", box, api);
      if (!calib.mounted) { box.textContent = ""; box.appendChild(el("div", { "class": "waiting", text: "Der Bereich „Kalibrieren“ konnte nicht geladen werden (calib.js fehlt)." })); }
      else if (D.st) calibCall("update", D.st);
    }
    if (calib.mounted && calib.shown !== on) calibCall("visible", on);
    calib.shown = on;
  }

  // ---------- section "Fehler": the fault simulation of the phantom printer, its own page in a frame ----------
  var fault = { src: "", asked: "", ok: false };
  function showFault(on) {
    var box = document.getElementById("fault");
    box.hidden = !on;
    if (on) faultUpdate();
  }
  function faultNote(text) {
    var box = document.getElementById("fault");
    fault.src = "";
    if (box.textContent === text && !box.querySelector("iframe")) return;
    box.textContent = "";
    box.appendChild(el("div", { "class": "waiting", text: text }));
  }
  function faultUpdate() {
    var box = document.getElementById("fault");
    if (box.hidden) return;
    if (!D.connected()) { fault.asked = ""; return faultNote("Nicht mit dem Drucker verbunden."); }
    var base = D.base().replace(/\/+$/, ""), src = base + "/fehler?eingebettet=1&theme=" + document.documentElement.dataset.theme;
    if (fault.asked !== base) {
      fault.asked = base; fault.ok = false;
      faultNote("Suche die Fehlersimulation …");
      H.request("GET", "/phantom/faults").then(function (r) {
        if (fault.asked !== base) return;
        // a real Klipper answers every unknown path with its web page (HTML): only a JSON answer is the fault simulation
        fault.ok = r.ok && r.body && typeof r.body === "object";
        if (fault.ok) faultUpdate();
        else faultNote(r.ok || r.status === 404 ? "Fehler einspielen geht nur im Phantom-Drucker (digitaler Zwilling), nicht an Klipper. Stelle den Drucker auf den Phantom-Drucker um, dann erscheint hier die Fehlersimulation."
          : "Die Fehlersimulation antwortet nicht. Bitte den Bereich noch einmal öffnen.");
      });
      return;
    }
    if (!fault.ok || fault.src === src) return;
    fault.src = src;
    box.textContent = "";
    box.appendChild(el("iframe", { src: src, title: "Fehlersimulation" }));
  }

  function showScreen(on) {
    var box = document.getElementById("screen");
    box.hidden = !on;
    if (on) {
      document.getElementById("pagehost").hidden = true;
      if (window.D5X_mountScreen) window.D5X_mountScreen(box, { search: "theme=" + document.documentElement.dataset.theme });
      else box.textContent = "Der Bildschirm konnte nicht geladen werden (bildschirm.js fehlt).";
    }
  }

  H.go = function (id, keep) {
    if (!PAGES.some(function (p) { return p[0] === id; })) id = "uebersicht";
    var main = document.getElementById("main"), host = document.getElementById("pagehost");
    var top = keep ? main.scrollTop : 0;
    W.closeDrawer(); W.closeFull(); W.stopImages(host);
    if (document.activeElement && main.contains(document.activeElement)) document.activeElement.blur();
    D.page = id; built = D.gen;
    page = H.view();
    host.textContent = "";
    if (id !== "kalibrieren" && id !== "fehler" && id !== "bildschirm") {
      var node = H.pages[id](page);
      node.classList.add("page");
      host.appendChild(node);
    }
    showCalib(id === "kalibrieren");
    if (id === "fehler") { if (!keep) fault.asked = ""; document.getElementById("pagehost").hidden = true; }
    showFault(id === "fehler");
    showScreen(id === "bildschirm");
    main.scrollTop = top;
    D.pageChanged();
    render();
    // charts need their size, which exists only after the page is in the document
    H.refresh();
  };

  function buildRail() {
    var rail = document.getElementById("rail");
    var sim = el("span", { "class": "simbadge", text: "Simulation", title: "Verbunden mit dem Phantom-Drucker (digitaler Zwilling). Alle Werte sind simuliert." });
    frame.on(function () { sim.style.display = D.sim() ? "" : "none"; });
    H.add(rail, el("div", { "class": "h" }, el("span", { text: "Druckerzentrale" })));
    H.add(rail, el("div", { style: "padding:0 10px 6px" }, sim));
    frame.on(function () { sim.parentNode.style.display = D.sim() ? "" : "none"; });
    PAGES.forEach(function (p) {
      var count = el("span", { "class": "count" });
      var b = el("button", { type: "button", "class": "navb", "data-page": p[0], title: p[1], onclick: function () { H.go(p[0]); D.setOpt("page", p[0]); } }, H.ic(p[2]), el("span", { text: p[1] }), count);
      frame.on(function () {
        H.cls(b, "navb" + (D.page === p[0] ? " on" : ""));
        H.attr(b, "aria-current", D.page === p[0] ? "page" : null);
        var n = 0;
        if (p[0] === "konsole") {
          if (D.page === "konsole" && D.log.length) D.logSeen = D.log[D.log.length - 1].time;
          n = D.log.filter(function (l) { return l.time > D.logSeen && l.kind !== "cmd"; }).length;
        }
        if (p[0] === "kalibrieren" && D.calRunning()) n = "läuft";
        if (p[0] === "fehler" && faultsNow.length) n = "!";
        count.style.display = n ? "" : "none";
        H.text(count, n > 99 ? "99+" : String(n));
      });
      H.add(rail, b);
    });
    var name = el("b"), link = el("div"), klippy = el("div"), print = el("div");
    frame.on(function () {
      H.text(name, D.printerName());
      H.text(link, D.base().replace(/^https?:\/\//, "") || "keine Adresse");
      H.text(klippy, D.klippyText());
      H.text(print, D.connected() && D.printState() ? D.stateText() + (D.printing() && D.progress() !== null ? " · " + W.pct() : "") : "");
    });
    H.add(rail, el("div", { "class": "foot" }, name, link, klippy, print));
  }

  function buildBanner() {
    var box = H.block(frame, {}, function () {
      return [!!D.hello, D.connected(), D.klippy(), D.st && D.st.link, D.connected() && D.klippy() !== "ready" ? D.val("webhooks", "state_message") : "", D.printState() === "paused"];
    }, function (b) {
      if (!D.hello) return null;
      if (!D.connected()) return el("div", { "class": "bn" }, H.ic("link"), el("span", { "class": "msg" }, el("b", { text: "Nicht mit dem Drucker verbunden. " }), el("span", { "class": "muted", text: (D.st && D.st.link) || "" })),
        H.button(b, { cls: "sm pet", label: "Verbinden" }, function () { H.send("connect", D.hello.selected !== undefined ? { printer: D.hello.selected } : {}); }),
        H.button(b, { cls: "sm", label: "Einstellungen" }, function () { H.go("einstellungen"); }));
      var k = D.klippy();
      if (k && k !== "ready") return el("div", { "class": "bn err" }, H.ic("warn"), el("span", { "class": "msg" }, el("b", { text: D.klippyText() + ". " }), el("span", { text: String(D.val("webhooks", "state_message") || "") })),
        H.button(b, { cls: "sm danger", label: "Firmware neu starten" }, D.firmwareRestart));
      return null;
    });
    document.getElementById("banner").appendChild(box);
    var what = el("span"), alarm = el("div", { "class": "bn err" }, H.ic("warn"), el("span", { "class": "msg" }, el("b", { text: "Fehler! " }), what),
      el("button", { type: "button", "class": "btn sm danger", text: "Zum Fehlerfenster", onclick: function () { H.go("fehler"); } }));
    frame.on(function () { alarm.style.display = faultsNow.length && D.page !== "fehler" ? "" : "none"; H.text(what, faultsNow.join(", ")); });
    document.getElementById("banner").appendChild(alarm);
    // the slicer reports the progress of a file it is sending to the printer
    var pct = el("span"), up = el("div", { "class": "bn" }, H.ic("link"), el("span", { "class": "msg" }, el("b", { text: "Datei wird zum Drucker übertragen … " }), pct));
    frame.on(function () { var u = D.st && D.st.upload, on = typeof u === "number"; up.style.display = on ? "" : "none"; if (on) H.text(pct, u + " %"); });
    document.getElementById("banner").appendChild(up);
  }

  function theme(dark) {
    var t = dark ? "dark" : "light";
    if (document.documentElement.dataset.theme !== t) { document.documentElement.dataset.theme = t; H.refresh(); }
  }

  var printer = "";
  H.on("hello", function (m) {
    var first = !D.hello;
    D.hello = m;
    theme(!!m.dark);
    faultUpdate();
    var key = String(m.selected) + "|" + (m.base || "");
    var changed = !first && key !== printer;
    printer = key;
    if (changed) { D.reset(); D.st = null; H.closeModal(false); }
    if (first) H.go(String(D.opt("page", "uebersicht")));
    else if (changed) H.go(D.page);
    H.refresh();
  });
  H.on("state", function (m) {
    var was = D.connected(), base = D.st && D.st.base;
    if (D.st && base && m.base && m.base !== base) { D.reset(); H.closeModal(false); }
    D.st = m;
    if (calib.mounted) calibCall("update", m);
    faultUpdate();
    if (was && !D.connected()) D.reset(), D.st = m;
    if (D.hello && built !== D.gen && !H.typingIn(document.getElementById("pagehost"))) H.go(D.page, true);
    H.refresh();
  });
  // ---------- running faults of the phantom printer: banner on every page, mark in the rail ----------
  var faultsNow = [];
  function pollFaults() {
    if (!D.hello || !D.connected() || !D.sim()) { if (faultsNow.length) { faultsNow = []; H.refresh(); } return; }
    H.request("GET", "/phantom/faults").then(function (r) {
      var s = r.ok && r.body && r.body.state, a = (s && s.active || []).filter(function (f) { return f.state !== "pending" && f.state !== "armed"; });
      var names = a.map(function (f) { return f.name; });
      if (names.join("|") !== faultsNow.join("|")) { faultsNow = names; H.refresh(); }
    });
  }
  setInterval(pollFaults, 2500);

  H.on("toast", function (m) { H.toast(String(m.text || ""), m.kind); });

  // ---------- start ----------
  document.documentElement.dataset.theme = /\(dark\)/.test(navigator.userAgent) ? "dark" : "light";
  buildRail();
  buildBanner();
  document.getElementById("estop").addEventListener("click", D.emergency);
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    if (document.getElementById("modal").className) H.closeModal(false);
    else if (document.getElementById("full").className) W.closeFull();
    else W.closeDrawer();
  });
  window.addEventListener("resize", function () { H.refresh(); });
  D.start();
  render();
  if (window.wx && window.wx.postMessage) {
    H.send("ready");
    var ready = setInterval(function () { if (D.hello) clearInterval(ready); else H.send("ready"); }, 500);
  } else {
    var tries = 0;
    var wait = setInterval(function () {          // the bridge may appear a moment after the page
      if (window.wx && window.wx.postMessage) { clearInterval(wait); H.send("ready"); var r = setInterval(function () { if (D.hello) clearInterval(r); else H.send("ready"); }, 500); }
      else if (++tries === 6) document.getElementById("pagehost").firstChild.textContent = "Diese Seite läuft nur im DTC (5X) Slicer (keine Verbindung zum Slicer).";
    }, 500);
  }
}());
