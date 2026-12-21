import json, time, urllib.request
from playwright.sync_api import sync_playwright
M="http://127.0.0.1:80"; TW="http://127.0.0.1:8766"
def get(u): return json.loads(urllib.request.urlopen(u, timeout=10).read())
def post(u): return urllib.request.urlopen(urllib.request.Request(u, method="POST", data=b""), timeout=30).read()
for _ in range(60):
    if get(M+"/printer/objects/query?print_stats=state")["result"]["status"]["print_stats"]["state"] not in ("printing","paused"): break
    time.sleep(2)
import sys; OUTJ = sys.argv[1]; SHOT = sys.argv[2]
post(M+"/printer/print/start?filename=gross.gcode")
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--use-angle=swiftshader","--enable-unsafe-swiftshader"])
    pg = b.new_page(viewport={"width":1366,"height":768}, device_scale_factor=2)
    pg.goto(TW+"/?ansicht=bett"); time.sleep(4)
    pg.evaluate("""() => { window._g = []; const orig = timedPath; timedPath = function(s, n) { const r = orig(s, n);
      try { if (s && s.path && part.S) { const [job, c, a] = s.path; const i = a*8, d=part.S; const dir=[0,1,2].map(j=>d[i+3+j]-d[i+j]); const l2=dir.reduce((x,y)=>x+y*y,0);
        let f = l2>0 ? Math.min(1,Math.max(0,dir.reduce((x,y,j)=>x+(n[j]-d[i+j])*y,0)/l2)) : 0; const gap = Math.hypot(...dir.map((y,j)=>d[i+j]+f*y-s.p[j]));
        const gn = Math.hypot(...[0,1,2].map(j=>n[j]-s.p[j]));
        window._g.push([performance.now()|0, c, a, +gap.toFixed(2), +gn.toFixed(2), s.p.map(v=>+v.toFixed(1)), [0,1,2].map(j=>+d[i+j].toFixed(1)), pathFault ? (pathFault.confirmed?2:1) : 0]); if (window._g.length>20000) window._g.shift(); } } catch(e) {}
      return r; }; }""")
    t0=time.time(); sw=False
    while time.time()-t0 < 330:
        e=get(M+"/printer/objects/query?extruder=temperature,target")["result"]["status"]["extruder"]
        if not sw and e["target"]>0: post(TW+"/phantom/speed?x=5"); sw=True
        time.sleep(3)
    pg.screenshot(path=SHOT); g = pg.evaluate("window._g"); b.close()
post(M+"/printer/print/cancel")
json.dump(g, open(OUTJ,"w"))
conf = [x for x in g if x[7]==2]
print(len(g), "confirmed", len(conf)); print(conf[:5])
big=[x for x in g if x[3]>3]; print("gap>3", len(big)); print(big[:15])
