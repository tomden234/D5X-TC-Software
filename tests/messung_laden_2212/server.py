"""Ganzer Weg über den Server: hochladen, bis der Ablauf da ist, bis die Prüfung fertig ist; Speicher des Servers.
python server.py <repo> <gcode> <ausgabe.json> [port]"""
import http.client, json, os, subprocess, sys, tempfile, threading, time, urllib.request
repo, gc, out = sys.argv[1:4]; port = int(sys.argv[4]) if len(sys.argv) > 4 else 7311
B = f"http://127.0.0.1:{port}"; tmp = tempfile.mkdtemp()
log = open(out + ".log", "w")
srv = subprocess.Popen([sys.executable, "-c", f"""
import sys; sys.path.insert(0, {repo!r})
from pathlib import Path; import uvicorn
from d5x_soak import config, phantom
app = phantom.create_app(config.load(), Path({tmp!r}), time_scale=1.0)
uvicorn.run(app, host='127.0.0.1', port={port}, log_level='warning')"""], stdout=log, stderr=log, cwd=tmp)
def get(p): return json.loads(urllib.request.urlopen(B + p, timeout=600).read())
peak, rss, stop, ant = {"x": 0.0}, 0.0, False, []
PG = os.sysconf("SC_PAGE_SIZE") / 1e6
def mem():
    while not stop:
        try: r = int(open(f"/proc/{srv.pid}/statm").read().split()[1]) * PG
        except OSError: return
        peak["x"] = max(peak["x"], r); time.sleep(0.02)
def antwort():                      # wie lange braucht der Server für eine einfache Frage, während er rechnet
    while not stop:
        t = time.time()
        try: get("/server/info")
        except OSError: return
        ant.append(time.time() - t); time.sleep(0.1)
try:
    for _ in range(600):
        try: get("/server/info"); break
        except OSError: time.sleep(0.2)
    r = {"grund_mb": round(int(open(f"/proc/{srv.pid}/statm").read().split()[1]) * PG)}
    threading.Thread(target=mem, daemon=True).start(); threading.Thread(target=antwort, daemon=True).start()
    data = open(gc, "rb").read(); b = "XxGRENZExX"
    head = f'--{b}\r\nContent-Disposition: form-data; name="print"\r\n\r\ntrue\r\n--{b}\r\nContent-Disposition: form-data; name="file"; filename="gross.gcode"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()
    t0 = time.time()
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=600)
    c.request("POST", "/server/files/upload", head + data + f"\r\n--{b}--\r\n".encode(), {"Content-Type": "multipart/form-data; boundary=" + b})
    assert c.getresponse().status == 200
    r["hochladen_s"], r["spitze_hochladen_mb"] = round(time.time() - t0, 1), round(peak["x"])
    while not get("/phantom/live").get("key"): time.sleep(0.1)
    r["bis_ablauf_s"], r["spitze_ablauf_mb"] = round(time.time() - t0, 1), round(peak["x"])
    while True:
        j = get("/phantom/jobs"); j = (j.get("jobs") or j)[0] if isinstance(j, dict) else j[0]
        if j.get("checked"): break
        if j.get("error"): r["fehler"] = j["error"]; break
        time.sleep(0.2)
    r["bis_pruefung_s"], r["spitze_mb"] = round(time.time() - t0, 1), round(peak["x"])
    r["laengste_antwort_s"] = round(max(ant), 2)
    r["auftrag"] = {k: v for k, v in j.items() if k not in ("start", "end", "start_ts", "end_ts", "key", "check_s", "progress", "sim_s", "print_s", "state", "wait")}
    json.dump(r, open(out, "w"), indent=1, ensure_ascii=False); r.pop("auftrag"); print(json.dumps(r))
finally:
    stop = True; srv.terminate()
