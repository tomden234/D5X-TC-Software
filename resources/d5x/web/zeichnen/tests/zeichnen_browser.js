// Browser check of the tab "Zeichnen" (all three steps, check, start window, while drawing) with a slicer stand-in.
// Needs Node with the package "playwright" and a Chromium. Call: node zeichnen_browser.js <photo> <line art> <folder for screenshots>
"use strict";
const path = require("path"), url = require("url"), fs = require("fs");
const { chromium } = require("playwright");
const SEITE = url.pathToFileURL(path.join(__dirname, "..", "index.html")).href;
const [FOTO, STRICH, OUT] = process.argv.slice(2);
if (!OUT) { console.error("node zeichnen_browser.js <photo> <line art> <folder>"); process.exit(2); }
fs.mkdirSync(OUT, { recursive: true });

// camera pictures of the phantom printer (K1 + K2) looking at the bed with a turned A4 sheet, computed in the page with vogel.js
function kameraBilder([cx, cy, grad]) {
  const V = window.Vogel, c = Math.cos(grad * Math.PI / 180), s = Math.sin(grad * Math.PI / 180);
  const muster = (x, y) => { const dx = x - cx, dy = y - cy, u = dx * c + dy * s, v = -dx * s + dy * c;
    if (Math.abs(u) <= 148.5 && Math.abs(v) <= 105) return [236, 234, 228]; return V.bettMuster(x, y); };
  const bilder = {};
  V.PHANTOM_KAMERAS.forEach(k => { const cam = V.phantomKamera(k, [640, 360]); const px = V.testKamerabild(cam, muster);
    const cv = document.createElement("canvas"); cv.width = 640; cv.height = 360; cv.getContext("2d").putImageData(new ImageData(px, 640, 360), 0, 0);
    bilder[k.id] = cv.toDataURL("image/png"); });
  window.D5XDraw.kameras({ bilder, kameras: V.PHANTOM_KAMERAS, quelle: "phantom" });
}

(async () => {
  const fehler = [], schief = [];
  function pruefe(name, ok, mehr) { console.log((ok ? "ok    " : "FEHLT ") + name + (mehr === undefined ? "" : "  " + JSON.stringify(mehr))); if (!ok) schief.push(name); }
  const browser = await chromium.launch();
  const pg = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  await pg.addInitScript(() => { window.__an = []; window.wx = { postMessage: m => window.__an.push(JSON.parse(m)) }; });
  pg.on("pageerror", e => fehler.push(e.message));
  pg.on("requestfailed", r => fehler.push("nicht geladen: " + r.url().slice(0, 160)));
  pg.on("console", m => { if (m.type() === "error") fehler.push(m.text()); });
  const bild = n => pg.screenshot({ path: path.join(OUT, n + ".png") });
  const warte = ms => pg.waitForTimeout(ms);
  const ruhig = () => pg.waitForFunction(() => !document.getElementById("stildaten").textContent.startsWith("rechnet") && !/^$/.test(document.getElementById("dauer").textContent), null, { timeout: 60000 });
  const befehle = c => pg.evaluate(c => window.__an.filter(m => m.cmd === c), c);
  const tab = () => pg.getAttribute("#seite", "data-tab");

  await pg.goto(SEITE); await warte(600);
  pruefe("start: ready gemeldet", (await befehle("ready")).length === 1);
  pruefe("start: Weiter gesperrt", await pg.isDisabled("#weiter"));
  await bild("01_laden");

  await pg.setInputFiles("#datei", FOTO); await ruhig();
  pruefe("Bild geladen: vorbereiten sichtbar", await pg.isVisible("#ansicht-vorb"));
  await pg.click("#ausschnitt button[data-a=a4]"); await ruhig();
  await pg.click("#fassungen button[data-fassung=kontrast]"); await ruhig();
  await bild("02_vorbereiten");
  await pg.click("#ausschnitt button[data-a=ganz]"); await pg.click("#fassungen button[data-fassung=original]"); await ruhig();

  await pg.click("#weiter"); await warte(3500); await ruhig();
  pruefe("Schritt Stil", (await tab()) === "linien");
  pruefe("Stil Empfohlen mit Zeit", /min/.test(await pg.textContent("#stildaten")), await pg.textContent("#stildaten"));
  await bild("03_stil_empfohlen");
  for (const id of ["schraffur", "kupfer", "spirale", "punkte", "kreuzstich"]) {
    await pg.click(`#streifen button[data-stil=${id}]`); await warte(300); await ruhig();
    pruefe("Stil " + id, /Striche/.test(await pg.textContent("#stildaten")), await pg.textContent("#stildaten"));
    await bild("04_stil_" + id);
  }
  await pg.click("#mehrstile");
  pruefe("Mehr zeigt Strich, Wellen, Kritzel", await pg.isVisible("#streifen button[data-stil=kritzel]"));
  await pg.click("#streifen button[data-stil=kupfer]"); await warte(300); await ruhig();
  const vorher = await pg.textContent("#stildaten");
  await pg.fill("#dichte", "20"); await warte(400); await ruhig();
  pruefe("Dichte-Regler wirkt", vorher !== await pg.textContent("#stildaten"), [vorher, await pg.textContent("#stildaten")]);
  await pg.fill("#dichte", "50"); await warte(400); await ruhig();

  await pg.click("#farbart button[data-f=drei]"); await warte(600); await ruhig();
  await bild("05_drei_farben");

  await pg.evaluate(kameraBilder, [40, -25, 14]); await warte(2500);
  await pg.click("#weiter"); await warte(1500);
  pruefe("Schritt Blatt", (await tab()) === "lage");
  const blatt = await pg.textContent("#blattstand");
  pruefe("Blatt gefunden", /Blatt erkannt: (DIN )?A4/.test(blatt), blatt);
  pruefe("im Kreis, Weiter frei", !(await pg.isDisabled("#weiter")), await pg.textContent("#meldung"));
  await bild("06_blatt_drei_farben");
  await pg.click("#zurueck"); await pg.click("#farbart button[data-f=eins]"); await warte(600); await ruhig();
  await pg.click("#weiter"); await warte(800);

  // extras: text, shape, QR, signature, frame
  await pg.click("#zusatzkarte button[data-neu=text]"); await pg.fill("#ei-wort", "DTC (5X)"); await pg.click("#ei-ok"); await warte(400);
  await pg.click("#zusatzkarte button[data-neu=form]"); await pg.click("#ei-formen button[data-form=herz]"); await pg.click("#ei-ok"); await warte(300);
  await pg.click("#zusatzkarte button[data-neu=qr]"); await pg.fill("#ei-adresse", "https://github.com/tomden234/D5X-TC-Software"); await pg.click("#ei-ok"); await warte(300);
  await pg.click("#zusatzkarte button[data-neu=unterschrift]");
  const f = await pg.locator("#ei-feld").boundingBox();
  await pg.mouse.move(f.x + 40, f.y + f.height * 0.6); await pg.mouse.down();
  for (let i = 1; i <= 60; i++) await pg.mouse.move(f.x + 40 + i * (f.width - 80) / 60, f.y + f.height * (0.55 + 0.2 * Math.sin(i / 4)));
  await pg.mouse.up(); await pg.click("#ei-ok"); await warte(300);
  pruefe("vier Zusaetze in der Liste", (await pg.locator("#elementliste li").count()) === 4);
  await pg.selectOption("#rahmen", "doppelt"); await warte(400);
  // move them apart with the number fields
  const lagen = [[-70, -135, 90], [90, -120, 35], [-150, 0, 45], [60, 140, 70]];
  for (let i = 0; i < 4; i++) {
    await pg.click(`#elementliste li:nth-child(${i + 1}) button.name`);
    await pg.fill("#x0", String(lagen[i][0])); await pg.fill("#y0", String(lagen[i][1])); await pg.fill("#breite", String(lagen[i][2])); await warte(200);
  }
  await warte(500);
  await bild("07_zusaetze");

  // pens
  await pg.click('#docks [data-dock="4"]'); await warte(200);
  pruefe("Dock T4: neuer Stift S1", (await pg.textContent("#stiftwahl")) === "S1 in Dock T4" && await pg.isDisabled('#docks [data-dock="0"]'));
  await pg.click("#stiftraus"); await warte(200);
  pruefe("S1 wieder raus", (await pg.textContent("#stiftwahl")) === "S0 in Dock T7" && await pg.isHidden("#stiftraus"));
  await pg.selectOption("#stift", "fineliner"); await pg.click("#stiftneu");
  await pg.fill("#s_name", "Gelstift blau"); await pg.fill("#s_spitze", "2"); await pg.locator("#s_spitze").blur(); await warte(300);
  pruefe("eigener Stift angelegt", (await pg.locator("#stift option").count()) === 4);
  await bild("08_stift");
  await pg.selectOption("#stift", "kuli"); await warte(300);

  // check with playback
  if (await pg.isDisabled("#weiter")) pruefe("Weiter vor Pruefen frei", false, await pg.textContent("#meldung"));
  await pg.click("#weiter"); await warte(800);
  pruefe("Schritt Pruefen mit Zeitleiste", await pg.isVisible("#zeitleiste"));
  await pg.click("#vs-tempo"); await pg.click("#vs-tempo"); await pg.click("#vs-spiel"); await warte(2500); await pg.click("#vs-spiel");
  await bild("09_pruefen");

  await pg.click("#senden"); await warte(400);
  pruefe("Startfenster offen", await pg.isVisible("#startfenster"));
  await bild("10_startfenster");
  pruefe("Starten gesperrt ohne Stift-Haken", await pg.isDisabled("#sf-starten"));
  await pg.check("#sf-stift"); await pg.click("#sf-starten"); await warte(200);
  const s = (await befehle("send"))[0];
  pruefe("send mit confirmed", !!s && s.confirmed === true && /\.gcode$/.test(s.name), s && s.name);
  const g = s ? s.gcode : "";
  pruefe("G-Code: Plot-Start, Stifthoehen, kein Heizen", /D5X_PLOT_START STIFT=7 PRINT_MIN=/.test(g) && /VARIABLE=z_down VALUE=0\.5/.test(g) && /VARIABLE=z_up VALUE=3/.test(g) && !/\bM10[49]\b|SET_HEATER/.test(g));
  await pg.evaluate(() => window.D5XDraw.gesendet(true, "gestartet")); await warte(300);
  pruefe("Ansicht beim Zeichnen", await pg.isVisible("#ansicht-live"));
  await pg.evaluate(kameraBilder, [40, -25, 14]);
  await pg.evaluate(n => window.D5XDraw.status({ state: "printing", progress: 0.4, position: Math.round(n * 0.4), message: "" }), g.length);
  await warte(600);
  await bild("11_zeichnet");
  await pg.click("#lv-pause"); await warte(200);
  pruefe("Pause schickt steuern", (await befehle("steuern")).some(m => m.was === "pause"));
  await pg.evaluate(n => window.D5XDraw.status({ state: "paused", progress: 0.5, position: Math.round(n * 0.5), message: "Stift wechseln: Schwarz" }), g.length);
  pruefe("Stiftwechsel-Hinweis", await pg.isVisible("#lv-banner"));
  await bild("12_stiftwechsel");
  await pg.evaluate(() => window.D5XDraw.status({ state: "", fremd: true }));
  pruefe("anderer Druck: nichts zu pausieren oder stoppen",
    await pg.isDisabled("#lv-pause") && await pg.isDisabled("#lv-stopp") && /etwas anderes/.test(await pg.textContent("#lv-rest")));
  await pg.evaluate(n => window.D5XDraw.status({ state: "complete", progress: 1, position: n }), g.length);
  pruefe("Fertig mit Knopf", await pg.isVisible("#lv-fertig"), await pg.textContent("#lv-rest"));
  await pg.click("#lv-fertig"); await warte(400);
  pruefe("danach zurueck zum Laden", await pg.isVisible("#ansicht-laden"));

  // line art, dark theme, settings survive a reload
  await pg.setInputFiles("#datei", STRICH); await ruhig();
  await pg.click("#weiter"); await warte(2500); await ruhig();
  pruefe("Strichbild: Strich empfohlen", /Strich/.test(await pg.textContent("#autohilfe")), await pg.textContent("#autohilfe"));
  await pg.evaluate(() => window.D5XDraw.theme(true)); await warte(500);
  await bild("13_dunkel_strichbild");
  await pg.click("#weiter"); await warte(1500);
  await bild("14_dunkel_blatt");
  await warte(900);
  const set = (await befehle("settings")).pop();
  pruefe("Einstellungen gemeldet", !!set && /"stifte"/.test(set.data));

  // smaller window as on the laptop with the slicer's own bars
  await pg.setViewportSize({ width: 1100, height: 650 }); await warte(500);
  await bild("15_klein");

  // without a slicer: saving downloads, nothing crashes
  const frei = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  frei.on("pageerror", e => fehler.push("ohne Slicer: " + e.message));
  await frei.goto(SEITE + "?demo=1"); await frei.waitForTimeout(3000);
  await frei.click("#weiter"); await frei.waitForTimeout(1500); await frei.click("#weiter"); await frei.waitForTimeout(800);
  const dl = frei.waitForEvent("download", { timeout: 15000 }).then(d => d.suggestedFilename(), () => null);
  await frei.click("#speichern");
  pruefe("ohne Slicer: G-Code-Datei", /\.gcode$/.test(await dl || ""));

  // three pens: the start window names the colour that is drawn first, not the chosen pen
  await frei.click('#schritte button[data-tab="linien"]'); await frei.click("#farbart button[data-f=drei]"); await frei.waitForTimeout(2500);
  await frei.click("#weiter"); await frei.waitForTimeout(800); await frei.click("#weiter"); await frei.waitForTimeout(800);
  await frei.click("#senden"); await frei.waitForTimeout(400);
  const liste = await frei.textContent("#sf-liste");
  pruefe("Startfenster nennt die erste Farbe", /Stift S0 in Dock T7: (Cyan|Magenta|Schwarz)/.test(liste), liste);

  await browser.close();
  pruefe("keine JS-Fehler", !fehler.length, fehler.slice(0, 5));
  console.log(schief.length ? schief.length + " Punkte fehlen" : "zeichnen browser ok");
  process.exit(schief.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
