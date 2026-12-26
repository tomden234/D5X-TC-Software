// Vergleichsbilder fuer den Zeichnen-Reiter: jedes Bild mit jedem Stil als PNG, wie der Stift es zeichnen wuerde.
// Aufruf: node bench.js <Ordner mit Bildern> <Zielordner> [stil,stil,...]   (braucht das Paket "playwright")
// Blatt A4, Stift 0,4 mm. Ausgabe je Bild/Stil: <bild>__<stil>.png und zeiten.json (Striche, Meter, Plotdauer, Rechenzeit).
"use strict";
const fs = require("fs"), path = require("path");
const { chromium } = require("playwright");
const [IN, OUT, NUR] = process.argv.slice(2);
if (!OUT) { console.error("node bench.js <Bilder> <Ziel> [stile]"); process.exit(2); }
fs.mkdirSync(OUT, { recursive: true });
const WEB = path.join(__dirname, "..");
const KARTEN = path.join(IN, "..", "modelle", "karten");

function dateiUrl(p) {
  if (!fs.existsSync(p)) return null;
  return "data:image/" + (/png$/i.test(p) ? "png" : "jpeg") + ";base64," + fs.readFileSync(p).toString("base64");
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
    const basis = datei.replace(/\.\w+$/, "");
    const url = dateiUrl(path.join(IN, datei));
    const linienUrl = dateiUrl(path.join(KARTEN, basis + ".linien.png"));
    const maskeUrl = dateiUrl(path.join(KARTEN, basis + ".maske.png"));
    const laeufe = [];
    for (const stil of stile) {
      if (stil === "meister" && (linienUrl || maskeUrl)) {
        laeufe.push({ stil: "meister", suffix: "meister", linienUrl, maskeUrl });
        if (!stile.includes("meister-ohne")) laeufe.push({ stil: "meister", suffix: "meister-ohne", linienUrl: null, maskeUrl: null });
      } else if (stil === "meister-ohne") {
        laeufe.push({ stil: "meister", suffix: "meister-ohne", linienUrl: null, maskeUrl: null });
      } else {
        laeufe.push({ stil, suffix: stil, linienUrl: null, maskeUrl: null });
      }
    }
    for (const lauf of laeufe) {
      const r = await pg.evaluate(async ({ url, stil, linienUrl, maskeUrl }) => {
        const P = window.D5XPlot || window.Png2Plot, S = window.ZeichnenStile;
        async function ladeGrau(src, tw, th) {
          const im = new Image(); im.src = src; await im.decode();
          const w = tw || im.width, h = th || im.height;
          const c = document.createElement("canvas"); c.width = w; c.height = h;
          const x = c.getContext("2d"); x.imageSmoothingQuality = "high"; x.drawImage(im, 0, 0, w, h);
          return P.grau(x.getImageData(0, 0, w, h).data, w, h);
        }
        const im = new Image(); im.src = url; await im.decode();
        const o = S.optionen(stil, S.DICHTE_STANDARD, null);
        const f = o.detail / Math.max(im.width, im.height), w = Math.round(im.width * f), h = Math.round(im.height * f);
        const c = document.createElement("canvas"); c.width = w; c.height = h;
        const x = c.getContext("2d"); x.imageSmoothingQuality = "high"; x.drawImage(im, 0, 0, w, h);
        const img = P.grau(x.getImageData(0, 0, w, h).data, w, h);
        if (linienUrl) o.linienkarte = (await ladeGrau(linienUrl, w, h)).g;
        if (maskeUrl) o.maske = (await ladeGrau(maskeUrl, w, h)).g;
        if (o.schwauto) delete o.schwelle;
        o.rahmen = o.rahmen ? o.rahmenlaenge : 0;
        const t0 = performance.now();
        const linien = P.linienPlus(img, o);
        const rechnen = (performance.now() - t0) / 1000;
        // A4 mit 10 mm Rand, 6 Pixel je mm, Stift 0,4 mm
        const px = 6, quer = w > h, bw = quer ? 297 : 210, bh = quer ? 210 : 297, k = Math.min((bw - 20) / w, (bh - 20) / h);
        const z = document.createElement("canvas"); z.width = bw * px; z.height = bh * px;
        const g = z.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, z.width, z.height);
        g.strokeStyle = "#111"; g.lineWidth = 0.4 * px; g.lineCap = g.lineJoin = "round";
        const ox = (bw - w * k) / 2, oy = (bh - h * k) / 2;
        let weg = 0;
        for (const l of linien) {
          g.beginPath(); g.moveTo((ox + l[0][0] * k) * px, (oy + l[0][1] * k) * px);
          for (let i = 1; i < l.length; i++) { g.lineTo((ox + l[i][0] * k) * px, (oy + l[i][1] * k) * px); weg += Math.hypot(l[i][0] - l[i - 1][0], l[i][1] - l[i - 1][1]) * k; }
          g.stroke();
        }
        const mm = P.platzieren(linien, [h, w], w * k, 0, 0, 0);
        const sch = P.schaetzen(mm.length < 12000 ? P.reihenfolge(mm) : mm);
        return { png: z.toDataURL("image/png"), striche: linien.length, meter: Math.round(weg / 100) / 10, plot_min: Math.round(sch.minuten * 10) / 10, rechnen: Math.round(rechnen * 10) / 10 };
      }, { url, stil: lauf.stil, linienUrl: lauf.linienUrl, maskeUrl: lauf.maskeUrl });
      const name = basis + "__" + lauf.suffix;
      fs.writeFileSync(path.join(OUT, name + ".png"), Buffer.from(r.png.split(",")[1], "base64"));
      zeiten[name] = { striche: r.striche, meter: r.meter, plot_min: r.plot_min, rechnen_s: r.rechnen };
      console.log(name, JSON.stringify(zeiten[name]));
    }
  }
  fs.writeFileSync(path.join(OUT, "zeiten.json"), JSON.stringify(zeiten, null, 1));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
