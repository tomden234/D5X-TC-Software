"""Upload bis Ablauf da (Wiedergabe beginnt) und bis Prüfung fertig, Phantom-Twin."""
import json, sys, time, urllib.request
B, GC = sys.argv[1], sys.argv[2]
def get(p): return json.loads(urllib.request.urlopen(B + p, timeout=60).read())
data = open(GC, "rb").read(); bnd = "ZZZ"
body = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"print\"\r\n\r\ntrue\r\n--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"gross.gcode\"\r\n\r\n").encode() + data + f"\r\n--{bnd}--\r\n".encode()
t0 = time.time()
urllib.request.urlopen(urllib.request.Request(B + "/server/files/upload", data=body, headers={"Content-Type": "multipart/form-data; boundary=" + bnd}), timeout=600).read()
t_up = time.time() - t0; calc = []
while True:
    j = get("/phantom/live").get("job") or {}
    if j.get("calc") is not None: calc.append((round(time.time() - t0, 1), j["calc"]))
    if j.get("state") in ("druckt", "wartet"): break
    time.sleep(0.25)
t_tl = time.time() - t0
while not (get("/phantom/live").get("job") or {}).get("checked"):
    if time.time() - t0 > 900: break
    time.sleep(0.5)
t_chk = time.time() - t0
urllib.request.urlopen(urllib.request.Request(B + "/phantom/stop", method="POST", data=b""), timeout=60).read()
r = {"hochladen_s": round(t_up, 1), "bis_ablauf_da_s": round(t_tl, 1), "bis_pruefung_fertig_s": round(t_chk, 1), "fortschritt_proben": calc[:: max(1, len(calc) // 8)]}
print(json.dumps(r, ensure_ascii=False))
