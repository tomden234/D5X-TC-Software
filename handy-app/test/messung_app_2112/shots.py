import json, sys, time
from playwright.sync_api import sync_playwright
OUT = sys.argv[1]; res = {}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    ctx = b.new_context(viewport={"width": 412, "height": 915}, device_scale_factor=2.625, locale="de-DE", is_mobile=True, has_touch=True)
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.goto("http://127.0.0.1:8766/dtc/"); time.sleep(6)
    tabs = pg.evaluate("[...document.querySelectorAll('nav.unten button')].map(b => b.dataset.id)")
    for t in tabs:
        pg.click(f"nav.unten button[data-id={t}]"); time.sleep(3)
        info = pg.evaluate("""() => { const se = document.scrollingElement; const main = document.querySelector('main') || document.body;
          const nav = document.querySelector('nav.unten'); const nr = nav ? nav.getBoundingClientRect() : null;
          const daumen = [...document.querySelectorAll('.daumen')].map(d => d.getBoundingClientRect()).filter(r => r.height > 0 && getComputedStyle(document.querySelector('.daumen')).position !== 'static');
          const scrollH = Math.max(se.scrollHeight, main.scrollHeight); 
          const werkz = [...document.querySelectorAll('[data-tool], .werkzeug, .wz')].map(e => e.getBoundingClientRect());
          const over = werkz.filter(w => daumen.some(d => w.bottom > d.top && w.top < d.bottom && w.right > d.left && w.left < d.right)).length;
          return {scrollHeight: scrollH, viewport: innerHeight, scroll_noetig: scrollH > innerHeight + 2, nav_top: nr && nr.top, daumen: daumen.length, werkzeuge: werkz.length, ueberdeckt: over,
                  text: document.body.innerText.slice(0, 400)}; }""")
        pg.screenshot(path=f"{OUT}/app_{t}.png"); res[t] = info; print(t, json.dumps({k: v for k, v in info.items() if k != 'text'}), flush=True)
    res["_fehler"] = errs
    b.close()
json.dump(res, open(f"{OUT}/app_messung.json", "w"), indent=1, ensure_ascii=False)
