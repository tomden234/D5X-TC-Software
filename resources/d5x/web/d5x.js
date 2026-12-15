// D5XSlicer (DTC) - AP3: colours of the D5X theme in OrcaSlicer's local web pages and the start page
// in the layout "V3 Luftig". Added to every local page by src/d5x/theme/gui/WebTheme.cpp, which replaces
// the two placeholders below. License: AGPL-3.0.
(function () {
  "use strict";
  if (location.protocol !== "file:" || window.__d5xTheme) return;
  window.__d5xTheme = true;

  var color = /*D5X_COLORS*/{};
  var fonts = /*D5X_FONTS*/"";
  var tilting = /*D5X_TILTING*/false; // I1 allows tilting (bed fixed since 2026-12-03)
  if (!color.light || !color.dark) return;

  // Orca's globalapi.js reads the theme from the user agent as well.
  var dark = /\(dark\)/.test(navigator.userAgent);
  var c = dark ? color.dark : color.light;
  // Orca puts white text on the accent, the light petrol of the dark theme is too bright for that.
  var accent = color.light.accent2;
  var home = /\/web\/homepage\//.test(location.pathname);

  var css =
    "@font-face{font-family:'D5X Sans';font-weight:400;src:local('Source Sans Pro'),url('" + fonts + "/SourceSansPro-Regular.ttf')}" +
    "@font-face{font-family:'D5X Sans';font-weight:600 700;src:local('Source Sans Pro Semibold'),url('" + fonts + "/SourceSansPro-Semibold.ttf')}" +
    "*{font-family:'D5X Sans','Segoe UI',sans-serif!important}" +
    ":root{--main-color:" + accent + "!important;--main-color-hover:" + c.accent2 + "!important;" +
    "--main-color-fixed:" + c.accent2 + "!important;--bg-color:" + c.bg_panel + "!important;" +
    "--bg-color-secondary:" + c.bg_input + "!important;--bg-color-alt:" + c.bg_panel_alt + "!important;" +
    "--bg-color-sidebar:" + c.bg_panel + "!important;--fg-color-text:" + c.text + "!important;" +
    "--fg-color-label:" + c.text_muted + "!important;--fg-color-disabled:" + c.text_disabled + "!important;" +
    "--focus-bg-item:" + c.bg_selected + "!important;--focus-bg-box:" + c.accent2_soft + "!important;" +
    "--border-color:" + c.border + "!important;--button-fg-text:" + c.text + "!important;" +
    "--button-bg-normal:" + c.bg_hover + "!important;--button-bg-hover:" + c.border + "!important}";

  if (home) css +=
    "#RightBoard{background:" + c.bg_app + "!important}" +
    "#ContentBoard{padding:0 28px!important}" +
    // Start page "B": recent files left, big printer card right
    "#ContentBoard{display:grid!important;grid-template-columns:minmax(0,1fr) 340px;grid-template-rows:auto auto minmax(0,1fr);" +
    "column-gap:20px;align-content:start}" +
    "#ContentBoard>div:not([id]){display:none!important}" +
    "#d5xHello{grid-column:1;grid-row:1}#MenuArea{grid-column:1;grid-row:2}" +
    "#RecentFileArea{grid-column:1;grid-row:3;min-height:0}" +
    "#d5xPrinter{grid-column:2;grid-row:1/4;align-self:start;margin-top:14px;background:" + c.bg_panel + ";border-radius:14px;padding:24px}" +
    "#d5xPrinter .pIcon{width:72px;height:72px;border-radius:16px;background:" + c.accent2_soft + ";display:flex;align-items:center;justify-content:center}" +
    "#d5xPrinter .pIcon svg{width:40px;height:40px;stroke:" + c.accent2_text + "}" +
    "#d5xPrinter h2{font-size:24px;font-weight:700;margin:16px 0 4px;color:" + c.text + "}" +
    "#d5xPrinter p{font-size:14px;color:" + c.text_muted + ";margin:0 0 18px}" +
    "#d5xPrinter .pBtn{display:inline-block;padding:10px 18px;border-radius:8px;background:" + accent + ";color:" + c.text_on_accent + ";cursor:pointer;font-weight:600}" +
    "#d5xHello{margin:14px 6px 6px;flex:0 0 auto}" +
    "#d5xHello h1{font-size:30px;line-height:38px;font-weight:700;color:" + c.text + "}" +
    "#d5xHello p{font-size:15px;color:" + c.text_muted + "}" +
    "#MenuArea{height:auto!important;flex:0 0 auto!important;display:grid!important;grid-template-columns:1fr 1fr;gap:12px;margin:10px 0 14px}" +
    ".MenuItem{width:auto!important;height:92px!important;margin:0!important;border:0!important;border-radius:14px!important;" +
    "background:" + c.bg_panel + ";padding-left:16px!important;cursor:pointer}" +
    ".MenuItem:hover{background:" + c.accent2_soft + "!important}" +
    ".MenuItem .TextS1{font-weight:600}" +
    ".MenuDesc,.FileDate,.FileTime{color:" + c.text_muted + "!important}" +
    ".MenuIcon{width:44px;height:44px;border-radius:10px;align-items:center;margin-right:14px!important;background:" + c.accent2_soft + "}" +
    ".MenuIcon svg{width:24px;height:24px;stroke:" + c.accent2_text + "}" +
    ".MenuItem:first-child .MenuIcon{background:" + c.accent + "}" +
    ".MenuItem:first-child .MenuIcon svg{stroke:" + c.text_on_accent + "}" +
    "#RecentFileArea{background:" + c.bg_panel + ";border-radius:14px;padding:8px 16px;margin-top:0!important}" +
    ".FileItem img{border-radius:10px!important}";

  function addStyle() {
    if (!document.head) return false;
    if (document.getElementById("d5xStyle")) return true;
    var s = document.createElement("style");
    s.id = "d5xStyle";
    s.textContent = css;
    document.head.appendChild(s);
    return true;
  }
  if (!addStyle()) {
    var o = new MutationObserver(function () { if (addStyle()) o.disconnect(); });
    o.observe(document, { childList: true, subtree: true });
  }
  if (!home) return;

  var de = /[?&]lang=de/i.test(location.search);
  function t(german, english) { return de ? german : english; }
  function svg(path) {
    return '<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + path + "</svg>";
  }
  var ICON = {
    create: svg('<path d="M6 3h8l4 4v14H6zM14 3v4h4M12 11v6M9 14h6"/>'),
    open: svg('<path d="M3 6h6l2 2h10v11H3z"/>'),
    hub: svg('<path d="M4 4h16v12H4zM9 20h6M12 16v4"/>'),
    tilt: svg('<path d="M3 20h18M4 16l15-7M10 8l4-5 3 4"/>')
  };

  function card(area, icon, title, text, tab) {
    var item = document.createElement("div");
    item.className = "MenuItem";
    item.innerHTML = '<div class="MenuIcon">' + icon + '</div><div><div class="TextS1"></div><div class="MenuDesc"></div></div>';
    item.querySelector(".TextS1").textContent = title;
    item.querySelector(".MenuDesc").textContent = text;
    item.onclick = function () { SendSimpleCommand("d5x_open_tab:" + tab); };
    area.appendChild(item);
  }

  document.addEventListener("DOMContentLoaded", function () {
    var area = document.getElementById("MenuArea");
    if (!area || document.getElementById("d5xHello")) return;
    var hello = document.createElement("div");
    hello.id = "d5xHello";
    hello.innerHTML = "<h1></h1><p></p>";
    hello.firstChild.textContent = t("Willkommen bei DTC (5X)", "Welcome to DTC (5X)");
    hello.lastChild.textContent = t("Datei laden, Farben zuweisen, slicen.", "Load a file, assign colours, slice.");
    area.parentNode.insertBefore(hello, area);
    var icons = area.querySelectorAll(".MenuIcon");
    if (icons.length > 1) { icons[0].innerHTML = ICON.create; icons[1].innerHTML = ICON.open; }
    var pc = document.createElement("div");
    pc.id = "d5xPrinter";
    pc.innerHTML = '<div class="pIcon">' + ICON.hub + '</div><h2>DTC (5X)</h2><p></p><div class="pBtn"></div>';
    pc.querySelector("p").textContent = t("Dein Drucker: Kameras, Temperaturen, Werkzeugköpfe", "Your printer: cameras, temperatures, tool heads");
    pc.querySelector(".pBtn").textContent = t("Druckerzentrale öffnen", "Open printer hub");
    pc.onclick = function () { SendSimpleCommand("d5x_open_tab:d5x_printer_hub"); };
    area.parentNode.appendChild(pc);
    if (tilting) card(area, ICON.tilt, t("5 Achsen", "5 axes"), t("Überhänge prüfen und Kippen vorschlagen", "Check overhangs and propose tilting"), "d5x_five_axis");
  });
})();
