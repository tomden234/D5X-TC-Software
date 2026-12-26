// Vergleichsbilder fuer den Zeichnen-Reiter: jedes Bild mit jedem Stil als PNG, wie der Stift es zeichnen wuerde.
// Aufruf: node bench.js <Ordner mit Bildern> <Zielordner> [stil,stil,...]   (braucht das Paket "playwright")
// Blatt A4, Stift 0,4 mm. Ausgabe je Bild/Stil: <bild>__<stil>.png und zeiten.json (Striche, Plotdauer, Rechenzeit).
// Meister: <bild>__meister.png mit lokalen Modellkarten, <bild>__meister-ohne.png ohne.
"use strict";
const fs = require("fs"), path = require("path");
const { chromium } = require("playwright");
const [IN, OUT, NUR] = process.argv.slice(2);
if (!OUT) { console.error("node bench.js <Bilder> <Ziel> [stile]"); process.exit(2); }
fs.mkdirSync(OUT, { recursive: true });
const WEB = path.join(__dirname, "..");
const KARTEN = path.join(IN, "..", "modelle", "karten");

function karte(name, art) {
  try {
    return "data:image/png;base64," + fs.readFileSync(path.join(KARTEN, name + "." + art + ".png")).toString("base64");
  } catch (e) {
    if (e.code !== "ENOENT") throw e;
    return null;
  }
}

(async () => {
  const browser = await chromium.launch();
  const pg = await browser.newPage();
  await pg.setContent("<!doctype html><meta charset=utf-8>");
  for (const f of ["png2plot.js", "stile.js", "assistent.js"]) await pg.addScriptTag({ path: path.join(WEB, f) });
  const bilder = fs.readdirSync(IN).filter(f => /\.(png|jpe?g)$/i.test(f)).sort();
  const alle = await pg.evaluate(() => window.ZeichnenStile.STILE.filter(s => s.preset).map(s => s.id));
  const stile = NUR ? NUR.split(",") : alle, zeiten = {};
  for (const datei of bilder) {
    const bildname = datei.replace(/\.\w+$/, "");
    const url = "data:image/" + (/png$/i.test(datei) ? "png" : "jpeg") + ";base64," + fs.readFileSync(path.join(IN, datei)).toString("base64");
    const varianten = [];
    for (const stil of stile) {
      if (stil === "meister") {
        const linien = karte(bildname, "linien"), maske = karte(bildname, "maske");
        if (linien || maske) varianten.push({ stil, linien, maske });
        varianten.push({ stil, ausgabe: "meister-ohne" });
      } else {
        varianten.push({ stil });
      }
    }
    for (const { stil, ausgabe, linien, maske } of varianten) {
      const r = await pg.evaluate(async ({ url, stil, linien, maske }) => {
        const P = window.D5XPlot || window.Png2Plot, S = window.ZeichnenStile;
        const im = new Image(); im.src = url; await im.decode();
        const o = S.optionen(stil, S.DICHTE_STANDARD, null);
        const f = o.detail / Math.max(im.width, im.height), w = Math.round(im.width * f), h = Math.round(im.height * f);
        const c = document.createElement("canvas"); c.width = w; c.height = h;
        const x = c.getContext("2d", { willReadFrequently: true });
        x.imageSmoothingQuality = "high"; x.drawImage(im, 0, 0, w, h);
        const img = P.grau(x.getImageData(0, 0, w, h).data, w, h);
        async function graukarte(url) {
          const karte = new Image(); karte.src = url; await karte.decode();
          x.clearRect(0, 0, w, h); x.drawImage(karte, 0, 0, w, h);
          return P.grau(x.getImageData(0, 0, w, h).data, w, h).g;
        }
        if (linien) o.linienkarte = await graukarte(linien);
        if (maske) o.maske = await graukarte(maske);
        if (o.schwauto) delete o.schwelle;
        o.rahmen = o.rahmen ? o.rahmenlaenge : 0;
        // A4 mit 10 mm Rand, 6 Pixel je mm, Stift 0,4 mm
        const px = 6, quer = w > h, bw = quer ? 297 : 210, bh = quer ? 210 : 297, k = Math.min((bw - 20) / w, (bh - 20) / h);
        const t0 = performance.now();
        const pfade = P.linienPlus(img, o);
        const rechnen = (performance.now() - t0) / 1000;
        const z = document.createElement("canvas"); z.width = bw * px; z.height = bh * px;
        const g = z.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, z.width, z.height);
        g.strokeStyle = "#111"; g.lineWidth = 0.4 * px; g.lineCap = g.lineJoin = "round";
        const ox = (bw - w * k) / 2, oy = (bh - h * k) / 2;
        const mm = P.platzieren(pfade, [h, w], w * k, 0, 0, 0);
        const plot = P.schaetzen(mm.length < 12000 ? P.reihenfolge(mm) : mm);
        for (const l of pfade) {
          g.beginPath(); g.moveTo((ox + l[0][0] * k) * px, (oy + l[0][1] * k) * px);
          for (let i = 1; i < l.length; i++) g.lineTo((ox + l[i][0] * k) * px, (oy + l[i][1] * k) * px);
          g.stroke();
        }
        return { png: z.toDataURL("image/png"), striche: pfade.length, meter: Math.round(plot.zeichenweg_mm / 100) / 10, plot_min: Math.round(plot.minuten * 10) / 10, rechnen: Math.round(rechnen * 100) / 100 };
      }, { url, stil, linien, maske });
      const name = bildname + "__" + (ausgabe || stil);
      fs.writeFileSync(path.join(OUT, name + ".png"), Buffer.from(r.png.split(",")[1], "base64"));
      zeiten[name] = { striche: r.striche, meter: r.meter, plot_min: r.plot_min, rechnen_s: r.rechnen };
      console.log(name, JSON.stringify(zeiten[name]));
    }
  }
  fs.writeFileSync(path.join(OUT, "zeiten.json"), JSON.stringify(zeiten, null, 1));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
