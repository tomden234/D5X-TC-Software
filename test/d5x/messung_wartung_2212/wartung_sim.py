"""Wartungszähler gegen den G-Code prüfen, in der Klipper-Simulation (simuliert, kein echter Drucker).

    python wartung_sim.py HOME_DER_SIM [FAKTOR]

HOME_DER_SIM ist das $HOME von `install.sh --sim` (klipper/, klipper-sim-mcu/). Startet die zwei virtuellen Platinen und
Klipper selbst, ohne Moonraker, druckt ein Testteil mit allen 8 Düsen, bricht Klipper im zweiten Druck mit SIGKILL ab
und startet es neu. Schreibt wartung_sim.json neben dieses Skript."""

import json
import math
import os
import pathlib
import re
import shutil
import signal
import socket
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
HOME = pathlib.Path(sys.argv[1]).resolve()
FACTOR = sys.argv[2] if len(sys.argv) > 2 else "20"
KLIPPER, BOARD = HOME / "klipper", HOME / "klipper-sim-mcu"
DATA = HOME / "printer_data"
SOCK = "/tmp/d5x_wartung_sim.sock"
FIL_AREA = math.pi * (1.75 / 2) ** 2
NOZZLES = (0, 1, 2, 3, 6, 7, 8, 9)
WIDTH = {0: 0.25, 9: 1.0}  # T1-T3, T6-T8: 0,5 mm


# ---------------------------------------------------------------- test part
def make_gcode(path, layers):
    out = [
        "M83",
        "PRINT_START BED_TEMP=40 EXTRUDER_TEMP=210 TOOL=0 TOOLS=0,1,2,3,6,7,8,9 PRINT_MIN=-60,-60 PRINT_MAX=60,60",
    ]
    order = list(NOZZLES)
    for layer in range(layers):
        z = 0.2 * (layer + 1)
        for t in order:
            r = 15.0 + 4 * t
            e = WIDTH.get(t, 0.5) * 0.2 * (2 * math.pi * r / 48) / FIL_AREA
            out += ["T%d" % t, "T%d" % t]  # the second one is no change
            out += ["D5X_PRIME_STATION TOOL=%d MM3=10.5 TYPE=PLA" % t]
            out += [
                "G1 X%.3f Y0 F9000" % r,
                "G1 Z%.2f F3000" % z,
                "G1 E0.8 F1800",
            ]
            for k in range(1, 48 * 3 + 1):
                a = 2 * math.pi * k / 48
                out.append(
                    "G1 X%.3f Y%.3f E%.5f F4800"
                    % (r * math.cos(a), r * math.sin(a), e)
                )
            out += ["G1 E-0.8 F1800", "G92 E0", "G1 Z%.2f F3000" % (z + 1)]
        order.reverse()  # the last tool of a layer starts the next one
    out += ["PRINT_END"]
    path.write_text("\n".join(out) + "\n")


def expected(path):
    """Reads only the text of the G-code: changes and mm per tool."""
    changes, mm = dict.fromkeys(NOZZLES, 0), dict.fromkeys(NOZZLES, 0.0)
    tool = None
    for line in path.read_text().splitlines():
        start = re.match(r"PRINT_START .*\bTOOL=(\d+)", line)
        pick = re.match(r"T(\d+)$", line)
        if start or pick:
            new = int((start or pick).group(1))
            if new != tool:
                changes[new] += 1
                tool = new
        elif line.startswith("G1 "):
            e = re.search(r"E(-?[\d.]+)", line)
            if e:
                mm[tool] += float(e.group(1))
    return changes, mm


# ---------------------------------------------------------------- simulation
class Sim:
    def __init__(self):
        self.procs, self.klippy, self.sock = [], None, None

    def boards(self):
        env = dict(
            os.environ,
            HOME=str(HOME),
            LD_PRELOAD=str(BOARD / "out/zeitraffer.so"),
        )
        for board in ("kraken", "octopus"):
            env["D5X_SIM_RIG"] = str(
                BOARD / ("deploy/d5x/sim/rig_%s.txt" % board)
            )
            self.procs.append(
                subprocess.Popen(
                    [
                        str(BOARD / "out/klipper.elf"),
                        "-I",
                        "/tmp/klipper_sim_" + board,
                    ],
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            )
        time.sleep(1)

    def start(self):
        if os.path.exists(SOCK):
            os.unlink(SOCK)
        env = dict(
            os.environ,
            HOME=str(HOME),
            LD_PRELOAD=str(BOARD / "out/zeitraffer.so"),
        )
        cmd = [sys.executable, "-m", "klippy", str(DATA / "config/printer.cfg")]
        cmd += ["-l", str(DATA / "logs/klippy.log"), "-a", SOCK]
        self.klippy = subprocess.Popen(
            cmd,
            cwd=KLIPPER,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.connect()

    def connect(self):
        end = time.time() + 90
        while time.time() < end:
            time.sleep(0.5)
            try:
                self.sock = socket.socket(socket.AF_UNIX)
                self.sock.connect(SOCK)
                self.buf = b""
                info = self.ask("info")
            except OSError:
                continue
            if info["state"] == "ready":
                return
            if info["state"] in ("error", "shutdown"):
                raise SystemExit(info["state_message"])
        raise SystemExit("Klipper wurde nicht bereit")

    def ask(self, method, **params):
        self.sock.settimeout(600)
        self.sock.sendall(
            json.dumps({"id": 1, "method": method, "params": params}).encode()
            + b"\x03"
        )
        while b"\x03" not in self.buf:
            data = self.sock.recv(65536)
            if not data:
                raise OSError("closed")
            self.buf += data
        msg, self.buf = self.buf.split(b"\x03", 1)
        msg = json.loads(msg)
        if "error" in msg:
            raise RuntimeError(msg["error"])
        return msg["result"]

    def gcode(self, script):
        return self.ask("gcode/script", script=script)

    def status(self, *names):
        return self.ask("objects/query", objects=dict.fromkeys(names))["status"]

    def print_file(self, name, until=None):
        self.gcode("SDCARD_PRINT_FILE FILENAME=" + name)
        while True:
            time.sleep(0.3)
            st = self.status("print_stats", "d5x_wartung", "webhooks")
            state = st["print_stats"]["state"]
            if st["webhooks"]["state"] != "ready" or state in (
                "error",
                "cancelled",
            ):
                raise SystemExit(
                    "Abbruch: %s"
                    % (st["print_stats"]["message"] or st["webhooks"])
                )
            if state == "complete" or (until is not None and until(st)):
                return st

    def restart(self):
        try:
            self.gcode("RESTART")
        except (OSError, RuntimeError):
            pass  # Klipper closes the connection while it restarts
        time.sleep(3)
        self.connect()

    def kill(self):
        self.klippy.send_signal(signal.SIGKILL)
        self.klippy.wait()

    def close(self):
        for p in [self.klippy] + self.procs:
            if p is not None and p.poll() is None:
                p.terminate()


def setup():
    shutil.rmtree(DATA, ignore_errors=True)
    for d in ("config", "logs", "gcodes"):
        (DATA / d).mkdir(parents=True)
    for f in (KLIPPER / "config/d5x").iterdir():
        shutil.copy(f, DATA / "config")
    cfg = (KLIPPER / "deploy/d5x/config/printer_sim.cfg").read_text(
        encoding="utf-8"
    )
    (DATA / "config/printer.cfg").write_text(
        cfg + "\n[include d5x_wartung.cfg]\n", encoding="utf-8"
    )
    # taught station points as in install.sh --sim; head empty, last tool T0
    station = "station_limit=100000 prime_x=-125.0 prime_y=-285.0 prime_z=23.0 wipe_start_x=-46.0 wipe_start_y=-285.0"
    station += (
        " wipe_start_z=23.0 wipe_end_x=-14.0 wipe_end_y=-285.0 wipe_end_z=23.0"
    )
    lines = ["d5x_" + kv.replace("=", " = ") for kv in station.split()]
    lines += ["dx_tool = 0", "dx_tool_docked = 1"]
    (DATA / "config/d5x_variables.cfg").write_text(
        "[Variables]\n" + "\n".join(lines) + "\n"
    )


def tools_only(st):
    keys = ("wechsel", "filament_mm", "druck_s", "spule")
    return {
        t: {k: v[k] for k in keys}
        for t, v in st["d5x_wartung"]["werkzeuge"].items()
    }


def main():
    setup()
    make_gcode(DATA / "gcodes/teil.gcode", 3)
    changes, mm = expected(DATA / "gcodes/teil.gcode")
    subprocess.run([str(BOARD / "out/zeitraffer_set"), FACTOR], check=True)
    sim, res = Sim(), {"simuliert": True, "zeitfaktor": float(FACTOR)}
    try:
        sim.boards()
        sim.start()
        for t in NOZZLES:
            sim.gcode("DX_SPULE T=%d GRAMM=1000" % t)
        t0 = time.time()
        st = sim.print_file("teil.gcode")
        job, w = st["d5x_wartung"]["druck"], st["d5x_wartung"]
        table = {}
        for t in NOZZLES:
            n = "T%d" % t
            spool = w["werkzeuge"][n]["spule"]
            table[n] = {
                "wechsel_gcode": changes[t],
                "wechsel_gezaehlt": job["wechsel"][n],
                "gcode_mm": round(mm[t], 3),
                "gezaehlt_mm": round(job["datei_mm"][n], 3),
                "abweichung_prozent": round(
                    100 * (job["datei_mm"][n] / mm[t] - 1), 4
                ),
                "makro_mm": round(job["makro_mm"][n], 3),
                "druck_s": round(job["druck_s"][n], 1),
                "spule_verbraucht_mm": round(
                    spool["voll_mm"] - spool["rest_mm"], 3
                ),
            }
        res["druck_1"] = {
            "dauer_echt_s": round(time.time() - t0, 1),
            "je_werkzeug": table,
            "docks": w["docks"],
            "druckzeit_klipper_s": round(
                st["print_stats"]["print_duration"], 1
            ),
            "druckzeit_summe_s": round(sum(job["druck_s"].values()), 1),
            "filament_klipper_mm": round(st["print_stats"]["filament_used"], 3),
            "filament_summe_mm": round(
                sum(job["datei_mm"].values()) + sum(job["makro_mm"].values()), 3
            ),
        }
        before = tools_only(sim.status("d5x_wartung"))

        # killed one second after the end of the print
        time.sleep(1)
        sim.kill()
        sim.start()
        res["kill_nach_druck_gleich"] = (
            tools_only(sim.status("d5x_wartung")) == before
        )

        # orderly restart like the button in Mainsail
        sim.restart()
        after = tools_only(sim.status("d5x_wartung"))
        res["neustart_nach_druck_gleich"] = after == before
        if after != before:
            res["neustart_vorher_nachher"] = [before, after]

        # hard kill in the middle of a print
        def far(st):
            return (
                sum(st["d5x_wartung"]["druck"]["wechsel"].values()) >= 6
                and st["d5x_wartung"]["druck"]["datei_mm"]["T7"] > 5
            )

        st = sim.print_file("teil.gcode", far)
        sim.kill()
        sim.start()
        a, b = tools_only(st), tools_only(sim.status("d5x_wartung"))
        res["kill_im_druck"] = {
            "wechsel_gleich": all(
                a[t]["wechsel"] == b[t]["wechsel"] for t in a
            ),
            "filament_verlust_mm": round(
                sum(a[t]["filament_mm"] - b[t]["filament_mm"] for t in a), 3
            ),
            "druckzeit_verlust_s": round(
                sum(a[t]["druck_s"] - b[t]["druck_s"] for t in a), 1
            ),
        }
    finally:
        sim.close()
        subprocess.run([str(BOARD / "out/zeitraffer_set"), "1"], check=False)
    d1 = res["druck_1"]
    ok = all(
        r["wechsel_gcode"] == r["wechsel_gezaehlt"]
        and abs(r["abweichung_prozent"]) <= 1.0
        for r in d1["je_werkzeug"].values()
    )
    res["bestanden"] = (
        ok
        and res["neustart_nach_druck_gleich"]
        and res["kill_nach_druck_gleich"]
        and res["kill_im_druck"]["wechsel_gleich"]
    )
    (HERE / "wartung_sim.json").write_text(
        json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(res, indent=1, ensure_ascii=False))


main()
