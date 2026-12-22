# Browser check of the drawing assistant (Tom 2026-12-21). Needs python playwright with Chrome.
# Call: python assistent_browser.py <line-art picture> <photo> <output folder for screenshots>
import asyncio, json, sys, time, pathlib
from playwright.async_api import async_playwright
SEITE = (pathlib.Path(__file__).resolve().parent.parent / "index.html").as_uri()
STRICH, FOTO, OUT = sys.argv[1], sys.argv[2], sys.argv[3].rstrip("/") + "/"
# camera pictures of the phantom printer (K1 + K2) looking at the bed with a turned A4 sheet, computed in the page with vogel.js
KAM_JS = """([cx, cy, grad]) => {
  const V = window.Vogel, c = Math.cos(grad*Math.PI/180), s = Math.sin(grad*Math.PI/180);
  const muster = (x, y) => { const dx = x-cx, dy = y-cy, u = dx*c+dy*s, v = -dx*s+dy*c;
    if (Math.abs(u) <= 148.5 && Math.abs(v) <= 105) return [236, 234, 228]; return V.bettMuster(x, y); };
  const bilder = {};
  V.PHANTOM_KAMERAS.forEach(k => { const cam = V.phantomKamera(k, [640, 360]); const px = V.testKamerabild(cam, muster);
    const cv = document.createElement('canvas'); cv.width = 640; cv.height = 360; cv.getContext('2d').putImageData(new ImageData(px, 640, 360), 0, 0);
    bilder[k.id] = cv.toDataURL('image/png'); });
  window.D5XDraw.kameras({ bilder, kameras: V.PHANTOM_KAMERAS, quelle: 'phantom' });
}"""
async def main():
    fehler = []; erg = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        pg = await b.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        await pg.add_init_script("window.wx = { postMessage: function (m) { (window.__an = window.__an || []).push(m); } };")
        pg.on("pageerror", lambda e: fehler.append(str(e)))
        await pg.goto(SEITE); await pg.wait_for_timeout(500)
        erg["start_weiter_gesperrt"] = await pg.is_disabled("#weiter")
        # 1 line art
        await pg.set_input_files("#datei", STRICH); await pg.wait_for_timeout(2500)
        erg["strich_schritt"] = await pg.get_attribute("#seite", "data-tab")
        erg["strich_hilfe"] = await pg.text_content("#autohilfe")
        erg["strich_arten"] = await pg.evaluate("[...document.querySelectorAll('button[data-art][aria-pressed=true]')].map(b=>b.dataset.art)")
        await pg.screenshot(path=OUT + "1_strichbild_schritt2.png")
        # 2 photo
        t = time.time()
        await pg.set_input_files("#datei", FOTO); await pg.wait_for_timeout(4000)
        erg["foto_hilfe"] = await pg.text_content("#autohilfe")
        erg["foto_arten"] = await pg.evaluate("[...document.querySelectorAll('button[data-art][aria-pressed=true]')].map(b=>b.dataset.art)")
        erg["foto_auto_gewaehlt"] = await pg.get_attribute("#verfahren button[data-v=auto]", "aria-checked")
        await pg.screenshot(path=OUT + "2_foto_schritt2.png")
        # manual override: Strichbild, then back to auto
        await pg.click("#verfahren button[data-v=xdog]"); await pg.wait_for_timeout(2500)
        erg["manuell_xdog"] = await pg.evaluate("[...document.querySelectorAll('button[data-art][aria-pressed=true]')].map(b=>b.dataset.art)")
        await pg.click("#verfahren button[data-v=eigen]"); await pg.wait_for_timeout(300)
        erg["eigen_fein_offen"] = await pg.evaluate("document.getElementById('fein').open")
        await pg.click("#verfahren button[data-v=auto]"); await pg.wait_for_timeout(3500)
        erg["zurueck_auto"] = await pg.evaluate("[...document.querySelectorAll('button[data-art][aria-pressed=true]')].map(b=>b.dataset.art)")
        # 3 camera with sheet, then step 3 -> placed automatically
        await pg.evaluate(KAM_JS, [40, -25, 14]); await pg.wait_for_timeout(4000)
        erg["kamera"] = await pg.text_content("#kamerastand")
        await pg.click("#weiter"); await pg.wait_for_timeout(1500)
        erg["schritt3"] = await pg.get_attribute("#seite", "data-tab")
        erg["blatt"] = await pg.text_content("#blattstand")
        erg["felder"] = await pg.evaluate("['x0','y0','breite','dreh'].map(i=>document.getElementById(i).value)")
        erg["meldung"] = await pg.text_content("#meldung")
        erg["speichern_frei"] = not await pg.is_disabled("#speichern")
        await pg.screenshot(path=OUT + "3_blatt_gefunden.png")
        # sheet moved: button finds it again
        await pg.evaluate(KAM_JS, [-15, 12, -30]); await pg.wait_for_timeout(4000)
        await pg.click("#blattfinden"); await pg.wait_for_timeout(300)
        erg["blatt2_wartet"] = await pg.text_content("#blattstand")      # C1: the button asks the slicer for a fresh picture
        erg["blatt2_frage"] = await pg.evaluate("(window.__an || []).some(m => JSON.parse(m).cmd === 'kameras')")
        await pg.evaluate(KAM_JS, [-15, 12, -30]); await pg.wait_for_timeout(1500)     # ... and the slicer answers
        erg["blatt2"] = await pg.text_content("#blattstand")
        erg["felder2"] = await pg.evaluate("['x0','y0','breite','dreh'].map(i=>document.getElementById(i).value)")
        await pg.screenshot(path=OUT + "4_blatt_verschoben.png")
        # no sheet
        await pg.evaluate(KAM_JS, [999, 999, 0]); await pg.wait_for_timeout(4000)
        await pg.click("#blattfinden"); await pg.wait_for_timeout(300)
        await pg.evaluate(KAM_JS, [999, 999, 0]); await pg.wait_for_timeout(800)
        erg["ohne_blatt"] = await pg.text_content("#blattstand")
        # dark theme screenshot of step 2
        await pg.click("#zurueck"); await pg.evaluate("window.D5XDraw.theme(true)"); await pg.wait_for_timeout(400)
        await pg.screenshot(path=OUT + "5_dunkel_schritt2.png")
        await b.close()
    erg["js_fehler"] = fehler
    print(json.dumps(erg, ensure_ascii=False, indent=1))
asyncio.run(main())
