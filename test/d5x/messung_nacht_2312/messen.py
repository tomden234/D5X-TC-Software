"""Nachtmodus gegen Klipper-Simulation und echtes Moonraker: python messen.py uhr|hand|pause|ende [...]

Die Uhr des Rechners bleibt echt, der Nachtbeginn liegt nur wenige Minuten entfernt. Der Druckstart läuft im Zeitraffer 10x,
ab der ersten Linie läuft alles 1:1, sonst passten Druckzeit und Uhrzeit nicht zusammen. Umgebung wie
messung_weiterdrucken_2212, dazu MOONRAKER_DIR (Kopie von Moonraker, d5x_*.py werden hineinkopiert) und MOON_PY."""

import datetime
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.request
import zoneinfo

HIER = pathlib.Path(__file__).resolve().parent
WURZEL = HIER.parents[2]
FAELLE = ("uhr", "hand", "pause", "ende")
BERLIN = zoneinfo.ZoneInfo("Europe/Berlin")
MOON = pathlib.Path(os.environ.get("MOONRAKER_DIR", "/home/user/moonraker"))
MOON_PY = os.environ.get("MOON_PY", "/home/user/menv/bin/python")
CONF = """[server]
host: 127.0.0.1
port: %d
klippy_uds_address: %s
[authorization]
trusted_clients:
    127.0.0.0/8
[machine]
provider: none
validate_service: False
[history]
[d5x_restzeit]
[d5x_nacht]
"""


class Drucker:
    """Simulation und Moonraker eines Laufs"""

    def __init__(self, name, port):
        os.environ["SIM_LAUF"] = name
        os.environ.setdefault("SIM_MIKRO", "4")
        sys.path[:0] = [
            str(HIER.parent / "messung_weiterdrucken_2212"),
            str(HIER.parent / "messung_restzeit_2212"),
        ]
        import sim

        self.sim, self.url, self.port = sim, "http://127.0.0.1:%d/" % port, port
        self.moon = None
        for f in (WURZEL / "moonraker/components").glob("d5x_*.py"):
            shutil.copy(f, MOON / "moonraker/components")
        sim.setup()
        self.data = sim.HOME / "printer_data"
        (self.data / "config/moonraker.conf").write_text(
            CONF % (port, sim.SOCK)
        )

    def __enter__(self):
        self.sim.zeit(1)
        self.sim.start()
        self.moonraker()
        self.sim.gcode(
            "D5X_SET_TOOL T=0\nSAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=1"
        )
        return self

    def moonraker(self):
        self.moon = subprocess.Popen(
            [MOON_PY, str(MOON / "moonraker/moonraker.py"), "-d", self.data],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(60):
            time.sleep(0.5)
            try:
                if self.api("server/info")["klippy_state"] == "ready":
                    return
            except OSError:
                pass
        raise RuntimeError("Moonraker startet nicht")

    def __exit__(self, *_):
        self.moon.terminate()
        self.moon.wait()
        self.sim.kill()

    def api(self, path, body=None):
        r = urllib.request.Request(
            self.url + path,
            None if body is None else json.dumps(body).encode(),
            {"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(r, timeout=900) as a:
            return json.loads(a.read())["result"]

    def tempo(self):
        s = self.sim.status(gcode_move=["speed_factor"], print_stats=None)
        return round(s["gcode_move"]["speed_factor"] * 100), s["print_stats"]

    def drucken(self, schichten, wechsel=False):
        """Druck starten und bis zur ersten Linie vorspulen"""
        import probedrucke as pd

        def plan(n):
            r = [("r", 0, 0, 40 - 0.5 * i, 40) for i in range(3)]
            return [(7 if wechsel and n > 4 else 0, r)]

        pd.write(str(self.data / "gcodes/nacht.gcode"), schichten, plan)
        time.sleep(1.5)

    def los(self):
        self.sim.zeit(10)
        self.api("printer/print/start?filename=nacht.gcode", {})
        while not self.tempo()[1]["print_duration"] > 0:
            time.sleep(0.05)
        self.sim.zeit(1)


def nacht(d, minuten):
    """Nacht von der nächsten vollen Minute (mindestens 25 s entfernt) an, minuten lang"""
    t = datetime.datetime.now(BERLIN) + datetime.timedelta(seconds=85)
    von = t.replace(second=0, microsecond=0)
    bis = von + datetime.timedelta(minutes=minuten)
    d.api("server/d5x/nacht", {"an": True, "von": von.strftime("%H:%M"), "bis": bis.strftime("%H:%M")})  # fmt: skip
    return von.timestamp(), bis.timestamp()


def lauf(fall):
    erg = {"fall": fall}
    with Drucker("nacht_" + fall, 7140 + FAELLE.index(fall)) as d:
        d.drucken({"uhr": 10, "ende": 6}.get(fall, 40), fall == "uhr")
        d.los()
        a, b = nacht(d, 1 if fall != "ende" else 5)
        weg, alt, vorher = [], None, None
        fertig = wieder = False
        t0 = time.time()
        while time.time() < t0 + 420:
            time.sleep(0.1)
            t, (f, ps) = time.time(), d.tempo()
            if f != alt:
                weg.append((f, round(t - a, 1), round(t - b, 1)))
                alt = f
            if vorher is None and t > t0 + 5:
                vorher = d.api("server/d5x/nacht")
            if fall == "hand" and f == 50 and t > a + 15:
                d.api("printer/gcode/script", {"script": "M220 S80"})
            if fall == "pause" and not fertig and f == 50 and t > a + 15:
                d.api("printer/print/pause", {})
                fertig = True
            if fall == "pause" and fertig and not wieder and t > b + 5:
                erg["in_der_pause"] = d.tempo()[0]
                d.sim.zeit(10)
                d.api("printer/print/resume", {})
                d.sim.zeit(1)
                wieder = True
            if ps["state"] in ("complete", "error", "cancelled"):
                break
            if fall in ("hand", "pause") and t > b + (25 if fall == "hand" else 60):  # fmt: skip
                break
        erg.update(wechsel=weg, zustand=ps["state"], meldung=ps["message"])
        erg["stand"] = d.api("server/d5x/nacht")["stand"]
        if fall == "uhr":
            erg["vorhergesagt_minus_wahr_s"] = round(vorher["fertig"] - t, 1)
            erg["schnell_minus_wahr_s"] = round(vorher["fertig_normal"] - t, 1)
            erg["druck_s"] = round(ps["print_duration"])
        if fall == "ende":
            time.sleep(4)
            erg["tempo_nach_dem_druck"] = d.tempo()[0]
    return erg


if __name__ == "__main__":
    if len(sys.argv) == 2:
        print(json.dumps(lauf(sys.argv[1]), ensure_ascii=False))
    else:
        p = [
            subprocess.Popen(
                [sys.executable, __file__, f], stdout=subprocess.PIPE, text=True
            )
            for f in sys.argv[1:] or FAELLE
        ]
        out = [json.loads(q.communicate()[0].strip().split("\n")[-1]) for q in p]  # fmt: skip
        (HIER / "ergebnis.json").write_text(
            json.dumps(out, indent=1, ensure_ascii=False) + "\n"
        )
        print(json.dumps(out, indent=1, ensure_ascii=False))
