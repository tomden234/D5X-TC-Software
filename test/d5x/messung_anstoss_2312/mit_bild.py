"""Ganze Kette: Klipper-Simulation mit Anstoß-Wächter -> echtes Moonraker mit Flugschreiber -> Bild vom Stoß.

    SIM_BASIS=... SIM_PY=... D5X_MOONRAKER=<Quelltext> D5X_SIM_PYTHON=<Python mit dessen Paketen> \
    D5X_FLUG=<moonraker/d5x_flug.py der App> python mit_bild.py     schreibt ergebnis_mit_bild.json

Die Kamera ist nachgebildet: jedes Bild trägt nur seine Uhrzeit. So lässt sich prüfen, ob das gespeicherte Bild wirklich
vom Stoß ist."""

import http.server
import io
import json
import os
import pathlib
import subprocess
import sys
import threading
import time
import urllib.request

from PIL import Image

HIER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "messung_weiterdrucken_2212"))
os.environ["SIM_LAUF"] = "anstoss_bild"
import sim  # noqa: E402
import testteil  # noqa: E402

MR = pathlib.Path(os.environ["D5X_MOONRAKER"])
PORT, KAMERA = 7391, 7392
VORHER = """SAVE_VARIABLE VARIABLE=d5x_top_ok VALUE=1
SAVE_VARIABLE VARIABLE=d5x_cal_day VALUE=2461397
D5X_SET_TOOL T=1
SAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=1"""


class Kamera(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        b = io.BytesIO()
        exif = Image.Exif()
        exif[0x010E] = repr(time.time())
        Image.new("RGB", (64, 36), (40, 90, 95)).save(b, "JPEG", exif=exif)
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.end_headers()
        self.wfile.write(b.getvalue())

    def log_message(self, *a):
        pass


def ruf(pfad):
    with urllib.request.urlopen(
        "http://127.0.0.1:%d%s" % (PORT, pfad), timeout=5
    ) as r:
        return r.read()


def warte(f, was, limit=30):
    ende = time.time() + limit
    while time.time() < ende:
        try:
            wert = f()
            if wert:
                return wert
        except OSError:
            pass
        time.sleep(0.1)
    raise RuntimeError("Zeit um: " + was)


def stand():
    return sim.status(print_stats=None)["print_stats"]


def main():
    sim.setup()
    daten = sim.HOME / "printer_data"
    cfg = daten / "config/printer.cfg"
    cfg.write_text(cfg.read_text().replace("\n[include d5x_cad_v23.cfg]", ""))
    testteil.write(daten / "gcodes/k.gcode", 6)
    (daten / "config/moonraker.conf").write_text(
        "[server]\nhost: 127.0.0.1\nport: %d\nklippy_uds_address: %s\n"
        "[authorization]\ntrusted_clients:\n 127.0.0.1\n"
        "[machine]\nprovider: none\nvalidate_service: False\n"
        "[d5x_flug]\ncameras: K1=http://127.0.0.1:%d/bild\n"
        % (PORT, sim.SOCK, KAMERA)
    )
    teil = MR / "moonraker/components/d5x_flug.py"
    teil.write_bytes(pathlib.Path(os.environ["D5X_FLUG"]).read_bytes())
    server = http.server.ThreadingHTTPServer(("127.0.0.1", KAMERA), Kamera)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    sim.zeit(1)
    sim.start()
    mr = subprocess.Popen(
        [os.environ["D5X_SIM_PYTHON"], str(MR / "moonraker/moonraker.py"),
         "-d", str(daten), "-l", str(daten / "logs/moonraker.log")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )  # fmt: skip
    try:
        warte(
            lambda: (
                json.loads(ruf("/server/info"))["result"]["klippy_state"]
                == "ready"
            ),
            "Moonraker",
        )
        time.sleep(2)  # erst danach verfolgt Moonraker den Druckzustand
        sim.zeit(10)
        sim.gcode(VORHER)
        sim.gcode("SDCARD_PRINT_FILE FILENAME=k.gcode")
        warte(lambda: (stand()["info"].get("current_layer") or 0) >= 2, "2")
        sim.zeit(1)  # die Uhr des Flugschreibers läuft immer 1x
        time.sleep(3)
        stoss = time.time()
        sim.gcode("DX_SIM_STOSS GRAMM=900")
        warte(
            lambda: sim.status(d5x_anstoss=None)["d5x_anstoss"]["anzahl"],
            "Warnung",
        )
        warnung = time.time() - stoss
        flug = warte(
            lambda: json.loads(ruf("/server/d5x/flug"))["result"]["fluege"],
            "Flug",
        )[0]
        gespeichert, danach = time.time() - stoss, stand()["state"]
        d = json.loads(ruf("/server/files/d5x_flug/%s/daten.json" % flug["id"]))
        t, datei = [b for b in d["bilder"]["K1"] if b[0] <= d["anstoss"]["t"]][
            -1
        ]
        bild = Image.open(
            io.BytesIO(
                ruf("/server/files/d5x_flug/%s/%s" % (flug["id"], datei))
            )
        )
        sim.zeit(10)
        ende = warte(lambda: stand()["state"] != "printing", "Druckende", 60)
        r = {
            "flug": flug,
            "warnung_nach_s": round(warnung, 2),
            "aufnahme_nach_s": round(gespeichert, 2),
            "bild_gegen_stoss_s": round(
                float(bild.getexif()[0x010E]) - stoss, 2
            ),
            "bilder_nach_dem_stoss": sum(
                b[0] > d["anstoss"]["t"] for b in d["bilder"]["K1"]
            ),
            "kraft_in_den_werten": sum(
                p["kraft"] is not None for p in d["proben"]
            ),
            "druck_nach_dem_stoss": danach,
            "ende": ende and stand()["state"],
        }
    finally:
        mr.terminate()
        mr.wait(20)
        sim.kill()
        teil.unlink(missing_ok=True)
        server.shutdown()
    text = json.dumps(r, ensure_ascii=False, indent=1)
    print(text)
    (HIER / "ergebnis_mit_bild.json").write_text(text + "\n", encoding="utf-8")


main()
