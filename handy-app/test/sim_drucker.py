# SPDX-License-Identifier: AGPL-3.0-or-later
# Testumgebung für die Handy-App: ECHTES Moonraker, davor ein nachgebildetes Klippy (kein Drucker, keine Bewegung),
# vier Testkameras und die App unter http://127.0.0.1:8766/dtc/. Damit lassen sich Druckauftrag, Warteschlange
# (job_queue), Licht und Verbindungsabbruch prüfen, ohne Klipper zu bauen. ALLES SIMULIERT.
#
#   git clone --depth 1 https://github.com/Arksine/moonraker.git <ordner>
#   python3 -m venv <env> && <env>/bin/pip install -r <ordner>/scripts/moonraker-requirements.txt pillow
#   <env>/bin/python handy-app/test/sim_drucker.py --moonraker <ordner> [--daten <ordner>] [--schnell]
#
# Steuern über G-Code (POST /printer/gcode/script): SIM P=0.62 (Fortschritt), SIM STATE=complete|standby,
# SIM AUS (Moonraker meldet Drucker weg), SIM AN. Für die Meldungen: SIM LAYER=1 (feste Schicht), SIM ZEILE <Text> (Ausgabe
# eines Makros), SIM FEHLER <Text>, SIM NOTAUS <Text>, SIM ACE <Text> (Filament leer), SIM KAMERA <Text> (Fehlererkennung),
# SIM ALARM <Kamera|AUS> (Alarm der Fehlererkennung, für den Flugschreiber).
import argparse
import asyncio
import base64
import io
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image, ImageDraw

APP = Path(__file__).resolve().parents[1]
DAUER = 11520.0          # 3 h 12 min je Druck
SCHICHTEN = 800
TOOLS = [0, 1, 2, 3, 6, 7, 8, 9]
FARBEN = ["#E8ECEE", "#F2B705", "#D9283F", "#159E8C", "#5B6670", "#141414", "#F08C32", "#8250B9", "#5BAE6A", "#C9CCCE"]
DUESEN = [0.25, 0.5, 0.5, 0.5, None, None, 0.5, 0.5, 0.5, 1.0]


def hex6(c):
    return c.lstrip("#")


class Klippy:
    def __init__(self, gcodes):
        self.gcodes = gcodes
        self.state, self.datei, self.p0, self.t0, self.pause_p = "standby", "", 0.0, time.time(), 0.0
        self.licht, self.faktor, self.bett, self.duese = True, 1.0, 0.0, 0.0
        self.werkzeug = 1
        self.subs = []            # (writer, template, objects)
        self.gsubs = []
        self.aus = False
        self.schicht, self.fehler, self.notaus, self.ace, self.kamera = None, "", "", {}, ""
        self.alarm = False
        self.stoss, self.warnen, self.fern = None, True, {}   # Anstoß-Wächter; fern: Methode -> (writer, Vorlage)

    # ---------- Zustand ----------
    def p(self):
        if self.state == "printing":
            return min(1.0, self.p0 + (time.time() - self.t0) / DAUER)
        return self.pause_p if self.state == "paused" else (1.0 if self.state == "complete" else self.p0)

    def status(self):
        p = self.p()
        if self.state == "printing" and p >= 1.0:
            self.state = "complete"
        an = self.state in ("printing", "paused")
        layer = max(1, int(p * SCHICHTEN)) if self.state != "standby" else None
        layer = self.schicht or layer
        temp = lambda soll, grund: round(soll - 0.3 + math.sin(time.time() / 3) * 0.3, 2) if soll else grund
        s = {
            "webhooks": {"state": "shutdown", "state_message": self.notaus} if self.notaus
            else {"state": "ready", "state_message": "Printer is ready"},
            "configfile": {"config": {"virtual_sdcard": {"path": str(self.gcodes)}}, "settings": {}},
            "print_stats": {"state": self.state, "filename": self.datei if self.state != "standby" else "",
                            "print_duration": round(p * DAUER, 1) if self.state != "standby" else 0.0,
                            "total_duration": round(p * DAUER + 60, 1) if self.state != "standby" else 0.0,
                            "message": self.fehler if self.state == "error" else "", "filament_used": p * 1000,
                            "info": {"current_layer": layer, "total_layer": SCHICHTEN if layer else None}},
            "virtual_sdcard": {"progress": round(p, 4), "is_active": self.state == "printing", "file_position": int(p * 1e6),
                               "file_path": None, "file_size": 0},
            "display_status": {"progress": round(p, 4), "message": None},
            "toolhead": {"extruder": "extruder", "homed_axes": "xyz", "position": [0, 0, 10 + p * 100, 0]},
            "gcode_move": {"speed_factor": self.faktor},
            "heater_bed": {"temperature": temp(self.bett, 23.0), "target": self.bett, "power": 0.3 if self.bett else 0},
            "extruder": {"temperature": temp(self.duese, 24.0), "target": self.duese, "power": 0.3 if self.duese else 0},
            "pause_resume": {"is_paused": self.state == "paused"},
            "idle_timeout": {"state": "Printing" if an else "Ready"},
            "temperature_sensor kammer": {"temperature": 38.0 if an else 23.0, "measured_min_temp": 20, "measured_max_temp": 40},
            "gcode_macro LICHT": {"an": 1 if self.licht else 0},
            "output_pin licht_dock": {"value": 0.6 if self.licht else 0.0},
            "output_pin licht_ring": {"value": 0.6 if self.licht else 0.0},
            "output_pin licht_decke": {"value": 0.6 if self.licht else 0.0},
            "d5x_kinematics": {"tool": self.werkzeug, "tool_known": True},
            "d5x_ace": {"active_head": self.werkzeug, "pen_tool": 5, "empty_tools": [4], "empty": [False] * 10,
                        "heads": [{"color": hex6(FARBEN[i]), "material": "" if i in (4, 5) else "PLA",
                                   "nozzle": DUESEN[i], "remaining_g": None} for i in range(10)], "alert": self.ace},
            "d5x_fehlererkennung": {"last_event": self.kamera, "alarm": {"K1": self.alarm}},
            "d5x_anstoss": {"an": True, "warnen": self.warnen, "grenze_g": 400.0, "gemessen": False,
                            "anzahl": self.stoss["nummer"] if self.stoss else 0, "alert": self.stoss},
            "motion_report": {"live_position": [round(60 * math.cos(time.time()), 2), round(60 * math.sin(time.time()), 2),
                                                round(10 + p * 100, 2), 0], "live_velocity": 60.0 if an else 0.0},
        }
        return s

    @staticmethod
    def auswahl(s, objs):
        out = {}
        for name, felder in objs.items():
            if name in s:
                out[name] = s[name] if felder is None else {f: s[name][f] for f in felder if f in s[name]}
        return out

    def drucken(self, datei):
        if self.state in ("printing", "paused"):
            raise RuntimeError("SD busy")
        if not (self.gcodes / datei).is_file():
            raise RuntimeError(f"Unable to open file {datei}")
        self.state, self.datei, self.p0, self.t0 = "printing", datei, 0.0, time.time()
        self.bett, self.duese = 60.0, 220.0

    def gcode(self, script):
        for zeile in script.strip().splitlines():
            teile = zeile.split()
            if not teile:
                continue
            cmd = teile[0].upper()
            par = dict(x.split("=", 1) for x in teile[1:] if "=" in x)
            if cmd == "SDCARD_PRINT_FILE":
                self.drucken(zeile.split("FILENAME=", 1)[1].strip().strip('"'))
            elif cmd == "PAUSE":
                self.pause()
            elif cmd == "RESUME":
                self.weiter()
            elif cmd == "CANCEL_PRINT":
                self.stopp()
            elif cmd == "M220":
                self.faktor = float(teile[1][1:]) / 100
            elif cmd == "M140":
                self.bett = float(teile[1][1:])
            elif cmd == "SET_HEATER_TEMPERATURE":
                if par.get("HEATER") == "extruder":
                    self.duese = float(par.get("TARGET", 0))
            elif cmd == "LICHT_UMSCHALTEN":
                self.licht = not self.licht
            elif cmd == "LICHT":
                self.licht = float(par.get("WERT", 0.6)) > 0
            elif cmd == "DX_ANSTOSS" and "WARNEN" in par:
                self.warnen = par["WARNEN"] == "1"
            elif cmd == "SIM":
                if "P" in par:
                    self.p0, self.t0, self.pause_p = float(par["P"]), time.time(), float(par["P"])
                if "STATE" in par:
                    self.state = par["STATE"]
                    if self.state in ("complete", "standby"):
                        self.bett = self.duese = 0.0
                if "LAYER" in par:
                    self.schicht = int(par["LAYER"]) or None
                art, text = (teile[1:2] or [""])[0], " ".join(teile[2:])
                if art == "ZEILE":
                    self.ausgeben(text)
                elif art == "FEHLER":
                    self.p0, self.fehler, self.state = self.p(), text, "error"
                elif art == "NOTAUS":
                    self.notaus = text or "Shutdown due to webhooks request"
                elif art == "ACE":
                    self.ace = {"reason": "runout", "head": self.werkzeug, "message": text, "time": time.time()}
                elif art == "KAMERA":
                    self.kamera = text
                elif art == "STOSS":
                    self.anstossen(int(text or 900))
                elif art == "ALARM":
                    self.alarm = text != "AUS"
                if teile[1:2] == ["AUS"]:
                    self.aus = True
                if teile[1:2] == ["AN"]:
                    self.aus, self.notaus = False, ""

    def anstossen(self, gramm):
        """Wie klippy/extras/d5x_anstoss.py: Meldung im Status und Aufruf des Flugschreibers, der Druck läuft weiter."""
        if not self.warnen:
            return
        nr = self.stoss["nummer"] + 1 if self.stoss else 1
        text = f"T{self.werkzeug}, {gramm} g. Der Druck läuft weiter. Die Grenze (400 g) ist noch nicht gemessen."
        self.stoss = {"nummer": nr, "zeit": time.strftime("%Y-%m-%d %H:%M:%S"), "kraft_g": gramm, "message": text}
        if "d5x_flug_stoss" in self.fern:
            w, vorlage = self.fern["d5x_flug_stoss"]
            w.write(json.dumps(dict(vorlage, params={"grund": "Stoß gespürt: " + text, "vor_s": 0.5, "kraft_g": gramm})).encode() + b"\x03")

    def ausgeben(self, text):
        for w, vorlage in list(self.gsubs):
            if w.is_closing():
                self.gsubs.remove((w, vorlage))
            else:
                w.write(json.dumps(dict(vorlage, params={"response": text})).encode() + b"\x03")

    def pause(self):
        if self.state == "printing":
            self.pause_p, self.state = self.p(), "paused"

    def weiter(self):
        if self.state == "paused":
            self.p0, self.t0, self.state = self.pause_p, time.time(), "printing"

    def stopp(self):
        if self.state in ("printing", "paused"):
            self.p0 = self.p()
            self.state, self.bett, self.duese = "cancelled", 0.0, 0.0

    # ---------- Protokoll (JSON + 0x03) ----------
    async def client(self, reader, writer):
        try:
            while True:
                data = await reader.readuntil(b"\x03")
                req = json.loads(data[:-1])
                if "id" not in req:
                    continue
                if self.aus and "SIM AN" not in json.dumps(req):   # weg ist weg: neue Verbindungen bekommen keine Antwort
                    writer.close()
                    return
                try:
                    result = self.antwort(writer, req["method"], req.get("params") or {})
                    msg = {"id": req["id"], "result": result}
                except Exception as e:            # Fehler wie Klipper melden
                    msg = {"id": req["id"], "error": {"error": "WebRequestError", "message": str(e)}}
                writer.write(json.dumps(msg).encode() + b"\x03")
                await writer.drain()
                if self.aus:
                    writer.close()
                    return
        except (asyncio.IncompleteReadError, ConnectionError, ConnectionResetError):
            pass

    def antwort(self, writer, methode, par):
        s = self.status()
        if methode == "info":
            return {"state": "ready", "state_message": "Printer is ready", "software_version": "sim-handyapp",
                    "klipper_path": str(APP), "python_path": sys.executable, "process_id": os.getpid(), "user_id": os.getuid(),
                    "group_id": os.getgid(), "hostname": "sim", "cpu_info": "sim", "log_file": "/tmp/klippy.log", "config_file": ""}
        if methode == "list_endpoints":
            return {"endpoints": ["info", "emergency_stop", "register_remote_method", "list_endpoints", "gcode/help",
                                  "gcode/script", "gcode/subscribe_output", "objects/list", "objects/query", "objects/subscribe",
                                  "pause_resume/pause", "pause_resume/resume", "pause_resume/cancel"]}
        if methode == "gcode/script":
            self.gcode(par.get("script", ""))
            return {}
        if methode in ("pause_resume/pause", "pause_resume/resume", "pause_resume/cancel"):
            {"pause_resume/pause": self.pause, "pause_resume/resume": self.weiter, "pause_resume/cancel": self.stopp}[methode]()
            return {}
        if methode == "emergency_stop":
            self.stopp()
            return {}
        if methode == "gcode/subscribe_output":
            self.gsubs.append((writer, par.get("response_template", {})))
            return {}
        if methode == "register_remote_method":
            self.fern[par["remote_method"]] = (writer, par.get("response_template", {}))
            return {}
        if methode == "objects/list":
            return {"objects": list(s)}
        if methode == "objects/query":
            return {"eventtime": time.monotonic(), "status": self.auswahl(s, par.get("objects", {}))}
        if methode == "objects/subscribe":
            objs = par.get("objects", {})
            self.subs = [x for x in self.subs if x[0] is not writer or x[1] != par.get("response_template")]
            self.subs.append((writer, par.get("response_template", {}), objs))
            return {"eventtime": time.monotonic(), "status": self.auswahl(s, objs)}
        return {}

    async def schicken(self):
        while True:
            await asyncio.sleep(0.5)
            s = self.status()
            for w, vorlage, objs in list(self.subs):
                if w.is_closing():
                    self.subs.remove((w, vorlage, objs))
                    continue
                msg = dict(vorlage, params={"eventtime": time.monotonic(), "status": self.auswahl(s, objs)})
                try:
                    w.write(json.dumps(msg).encode() + b"\x03")
                except ConnectionError:
                    pass


# ---------- Testdateien mit Vorschaubild ----------
def maske(size=300):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = size / 300
    P = lambda pts: [(x * k, y * k) for x, y in pts]
    d.polygon(P([(60, 60), (150, 30), (240, 60), (215, 190), (150, 280), (85, 190)]), fill=(122, 58, 157, 255))
    d.polygon(P([(60, 60), (30, 15), (105, 40)]), fill=(46, 160, 110, 255))
    d.polygon(P([(240, 60), (270, 15), (195, 40)]), fill=(46, 160, 110, 255))
    d.ellipse(P([(75, 110), (130, 150)]), fill=(240, 140, 58, 255))
    d.ellipse(P([(170, 110), (225, 150)]), fill=(240, 140, 58, 255))
    d.ellipse(P([(98, 122), (115, 139)]), fill=(30, 110, 60, 255))
    d.ellipse(P([(185, 122), (202, 139)]), fill=(30, 110, 60, 255))
    d.polygon(P([(135, 180), (165, 180), (150, 260)]), fill=(217, 168, 26, 255))
    return im


def wuerfel(farbe, size=300):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = size / 300
    P = lambda pts: [(x * k, y * k) for x, y in pts]
    d.polygon(P([(150, 40), (260, 100), (150, 160), (40, 100)]), fill=farbe)
    d.polygon(P([(40, 100), (150, 160), (150, 270), (40, 210)]), fill=tuple(int(c * .7) for c in farbe[:3]) + (255,))
    d.polygon(P([(260, 100), (150, 160), (150, 270), (260, 210)]), fill=tuple(int(c * .5) for c in farbe[:3]) + (255,))
    return im


def gcode_datei(pfad, bild, sekunden, werkzeuge):
    buf = io.BytesIO()
    bild.save(buf, "PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    zeilen = [f"; thumbnail begin {bild.width}x{bild.height} {len(b64)}"] + \
             ["; " + b64[i:i + 78] for i in range(0, len(b64), 78)] + ["; thumbnail end", ""]
    stunden, rest = divmod(int(sekunden), 3600)
    inhalt = ["; generated by OrcaSlicer 2.3.0 on 2026-12-22 at 10:00:00", ""] + zeilen + \
             [f"; total layers count = {SCHICHTEN}", "G28", "G1 X10 Y10 Z0.2 F3000", "",
              f"; estimated printing time (normal mode) = {stunden}h {rest // 60}m {rest % 60}s",
              "; filament used [g] = 84.2", "; filament used [mm] = 27600",
              "; referenced_tools = " + ",".join(map(str, werkzeuge)), "; filament_type = PLA"]
    pfad.write_text("\n".join(inhalt) + "\n", encoding="utf-8")


# ---------- Kameras + App ----------
def kamerabild(name, t):
    im = Image.new("RGB", (640, 360), (60, 66, 70))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 640, 110], fill=(38, 44, 48))
    for i, f in enumerate(FARBEN):
        d.rectangle([205 + i * 23, 40, 221 + i * 23, 92], fill=f)
    for x0 in (60, 580):
        d.line([(x0, 0), (320 + (x0 - 320) * 0.25, 220)], fill=(150, 160, 165), width=9)
    d.ellipse([220, 150, 420, 330], fill=(214, 180, 112))
    d.ellipse([300 + 20 * math.sin(t), 215, 340 + 20 * math.sin(t), 255], fill=(235, 238, 240))
    d.text((14, 330), f"{name} - Testbild", fill=(255, 255, 255))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=70)
    return buf.getvalue()


class Web(SimpleHTTPRequestHandler):
    mr_port = 7125

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(APP), **kw)

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        if self.path.startswith("/cam/"):
            self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def do_GET(self):
        pfad = self.path.split("?")[0]
        if pfad == "/dtc/verbindung.json":
            return self.senden("application/json", json.dumps({"base": f"http://127.0.0.1:{self.mr_port}"}).encode())
        if pfad.startswith("/cam/"):
            _, _, name, art = pfad.split("/")
            if art == "snapshot":
                return self.senden("image/jpeg", kamerabild(name, time.time()))
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=bild")
            super().end_headers()
            try:
                while True:
                    j = kamerabild(name, time.time())
                    self.wfile.write(b"--bild\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(j) + j + b"\r\n")
                    time.sleep(0.5)
            except (BrokenPipeError, ConnectionResetError):
                return
        if pfad == "/dtc":
            self.send_response(301)
            self.send_header("Location", "/dtc/")
            return super().end_headers()
        if pfad.startswith("/dtc/"):
            self.path = self.path[4:]
        return super().do_GET()

    def senden(self, typ, daten):
        self.send_response(200)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(daten)))
        self.end_headers()
        self.wfile.write(daten)


KONFIG = """[server]
host: 127.0.0.1
port: {mr}
klippy_uds_address: {daten}/comms/klippy.sock

[authorization]
trusted_clients:
  127.0.0.0/8
cors_domains:
  http://127.0.0.1:{web}
{cors}
[file_manager]
queue_gcode_uploads: True

[job_queue]
load_on_startup: False
automatic_transition: False

[history]
[octoprint_compat]
"""


async def los(args):
    daten = Path(args.daten or tempfile.mkdtemp(prefix="dtc_sim_"))
    for u in ("comms", "config", "gcodes", "logs", "database"):
        (daten / u).mkdir(parents=True, exist_ok=True)
    gcodes = daten / "gcodes"
    gcode_datei(gcodes / "Majoras_Maske.gcode", maske(), DAUER, [0, 1, 2, 3, 6, 7, 8, 9])
    gcode_datei(gcodes / "Halter.gcode", wuerfel((59, 178, 176, 255)), 2700, [1])
    gcode_datei(gcodes / "Benchy.gcode", wuerfel((240, 140, 58, 255)), 3600, [2, 3])
    gcode_datei(gcodes / "Logo_Zeichnung.gcode", wuerfel((225, 230, 232, 255)), 420, [5])
    for i, n in enumerate(("Logo_Zeichnung", "Benchy", "Halter", "Majoras_Maske")):     # Reihenfolge: Maske zuletzt
        os.utime(gcodes / f"{n}.gcode", (time.time() - 3600 * (3 - i),) * 2)

    konfig = KONFIG.format(mr=args.mr_port, web=args.web_port, daten=daten, cors="".join(f"  {c}\n" for c in args.cors))
    for nr, name in enumerate(("Uebersicht", "Docks", "Erste Schicht", "Station"), 1):
        konfig += (f"\n[webcam K{nr} {name}]\nstream_url: http://127.0.0.1:{args.web_port}/cam/K{nr}/stream\n"
                   f"snapshot_url: http://127.0.0.1:{args.web_port}/cam/K{nr}/snapshot\ntarget_fps: 2\n")
    for zusatz in args.konfig:
        konfig += "\n" + Path(zusatz).read_text()
    (daten / "config" / "moonraker.conf").write_text(konfig)

    k = Klippy(gcodes)
    sock = daten / "comms" / "klippy.sock"
    if sock.exists():
        sock.unlink()
    server = await asyncio.start_unix_server(k.client, path=str(sock), limit=1 << 24)
    Web.mr_port = args.mr_port
    web = ThreadingHTTPServer(("127.0.0.1", args.web_port), Web)
    web.daemon_threads = True
    threading.Thread(target=web.serve_forever, daemon=True).start()
    mr = subprocess.Popen([sys.executable, str(Path(args.moonraker) / "moonraker" / "moonraker.py"), "-d", str(daten),
                           "-l", str(daten / "logs" / "moonraker.log")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    stopp = asyncio.Event()
    for s in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(s, stopp.set)
    if args.schnell:
        k.drucken("Majoras_Maske.gcode")
        k.gcode("SIM P=0.62")
    print(f"App: http://127.0.0.1:{args.web_port}/dtc/   Moonraker: {args.mr_port}   Daten: {daten}", flush=True)
    aufgabe = asyncio.create_task(k.schicken())
    await stopp.wait()
    aufgabe.cancel()
    mr.terminate()                    # zuerst Moonraker, sonst wartet der Klippy-Server auf dessen Verbindung
    mr.wait(10)
    server.close()
    web.shutdown()
    if not args.daten:
        shutil.rmtree(daten, ignore_errors=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--moonraker", required=True, help="Ordner mit dem Moonraker-Quelltext")
    ap.add_argument("--daten", help="Datenordner (sonst temporär)")
    ap.add_argument("--mr-port", type=int, default=7125)
    ap.add_argument("--web-port", type=int, default=8766)
    ap.add_argument("--cors", action="append", default=[], help="weitere erlaubte Herkunft der App")
    ap.add_argument("--konfig", action="append", default=[], help="Datei, die an moonraker.conf angehängt wird")
    ap.add_argument("--schnell", action="store_true", help="Start mit laufendem Druck bei 62 %")
    asyncio.run(los(ap.parse_args()))
