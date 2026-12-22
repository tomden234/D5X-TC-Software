"""Druck mit simulierten ACE in der Klipper-Simulation: Filament-Ende bei jedem der 8 Werkzeuge.

    python ace_druck.py SOCKET GCODE_ORDNER FALL [Zeitfaktor-Befehl ...]

SOCKET ist der Klipper-Socket (klippy.sock) einer laufenden Simulation (deploy/d5x/install.sh --sim). Es wird nur
ueber diesen Socket gearbeitet, wie es Moonraker tut. FALL:
  ende      ein Druck mit T0-T3, T6-T9; jedem Werkzeug geht mitten im Druck das Filament aus
  ersatz    T3 geht das Filament aus, T6 hat das gleiche Filament und druckt weiter
  wechselfehler  wie ersatz, aber der Wechsel auf T6 bricht ab
  andere    T7 geht das Filament aus, waehrend T1 druckt; Pause erst, wenn T7 gebraucht wird
  start     ein Fach ist schon vor dem Druck leer
  stoerung  Filament klemmt; danach antwortet die ACE nicht mehr
"""

import json
import pathlib
import socket
import sys
import time

TOOLS = [0, 1, 2, 3, 6, 7, 8, 9]


class Klipper:
    def __init__(self, path):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.connect(path)
        self.buf, self.id, self.console = b"", 0, []
        self.answers = {}
        self.printed, self.worst = 0, 0.0
        self.call(
            "gcode/subscribe_output", response_template={"method": "console"}
        )

    def send(self, method, **params):
        self.id += 1
        msg = {"id": self.id, "method": method, "params": params}
        self.s.sendall(json.dumps(msg).encode() + b"\x03")
        return self.id

    def read(self, timeout):
        self.s.settimeout(timeout)
        try:
            self.buf += self.s.recv(1 << 20)
        except TimeoutError:
            return
        *msgs, self.buf = self.buf.split(b"\x03")
        for m in map(json.loads, msgs):
            if m.get("method") == "console":
                self.console.append(m["params"]["response"])
            elif "id" in m:
                self.answers[m["id"]] = m

    def call(self, method, timeout=900, **params):
        n, end = self.send(method, **params), time.time() + timeout
        while n not in self.answers:
            if time.time() > end:
                raise SystemExit("keine Antwort auf %s %s" % (method, params))
            self.read(1.0)
        m = self.answers.pop(n)
        return m.get("result", m.get("error"))

    def gcode(self, script):
        return self.call("gcode/script", script=script)

    def status(self, *objects):
        got = self.call("objects/query", objects={o: None for o in objects})
        return got["status"]

    def check_line(self, m):
        """Where filament comes out near the bed, the nozzle must be on the outline of one of the squares."""
        x, y, z = m["live_position"][:3]
        if m["live_extruder_velocity"] < 0.01 or z > 5.0:
            return
        self.printed += 1
        # distance to the nearest square of job(): 20 mm, every 30 mm in x and every 40 mm in y
        off = min(
            abs(max(abs(x - cx), abs(y - cy)) - 10.0)
            for cx in (-50, -20, 10, 40)
            for cy in (-20, 20)
        )
        self.worst = max(self.worst, off)

    def wait(self, what, test, timeout=600):
        end = time.time() + timeout
        while time.time() < end:
            s = self.status(
                "print_stats", "d5x_ace", "gcode_move", "d5x_kinematics",
                "pause_resume", "extruder", "motion_report",
            )  # fmt: skip
            if s["print_stats"]["info"]["current_layer"]:  # not in PRINT_START
                self.check_line(s["motion_report"])
            if test(s):
                return s
            if s["print_stats"]["state"] == "error" and what != "Faecher voll":
                print("\n".join(self.console[-15:]))
                raise SystemExit("Druckfehler: %s" % s["print_stats"])
            self.read(0.02)
        print("\n".join(self.console[-15:]))
        raise SystemExit("Zeitgrenze: " + what)


def job(tools, layers=1, sides=40, start=None):
    """Like the slicer: PRINT_START, then T<n> and D5X_PRIME_STATION before every tool, a square per tool and layer."""
    out = [
        "SET_PRINT_STATS_INFO TOTAL_LAYER=%d" % layers,
        "PRINT_START BED=30 CHAMBER=0 EXTRUDER=200 TOOL=%d TOOLS=%s"
        % (tools[0], ",".join(map(str, start or tools))),
    ]
    current = tools[0]
    for layer in range(layers):
        z = 0.2 + 0.2 * layer
        out += [
            ";LAYER_CHANGE",
            "G92 E0",
            "SET_PRINT_STATS_INFO CURRENT_LAYER=%d" % (layer + 1),
        ]
        for k, t in enumerate(tools):
            if t != current or (layer == 0 and k == 0):
                if t != current:
                    out.append("T%d" % t)
                out.append(
                    "D5X_PRIME_STATION TOOL=%d TEMP=200 MM3=10.5 TYPE=PLA" % t
                )
                current = t
            x0, y0 = -60 + 30 * (k % 4), -30 + 40 * (k // 4)
            out += ["G90", "G1 X%g Y%g F9000" % (x0, y0), "G1 Z%g F3000" % z]
            corners = [(20, 0), (20, 20), (0, 20), (0, 0)]
            for i in range(sides):
                dx, dy = corners[i % 4]
                out.append("G1 X%g Y%g E1 F2400" % (x0 + dx, y0 + dy))
    return "\n".join(out + ["PRINT_END", ""])


def main():
    k, folder, case = Klipper(sys.argv[1]), sys.argv[2], sys.argv[3]
    res = {"fall": case}

    def begin(text):
        pathlib.Path(folder, case + ".gcode").write_text(text)
        k.gcode("D5X_ACE_REMAP RESET=1")
        for h in TOOLS:
            k.gcode("D5X_ACE_MOCK HEAD=%d REFILL=1 ERROR=none" % h)
        k.wait("Faecher voll", lambda s: not any(s["d5x_ace"]["empty"]))
        k.gcode("SDCARD_RESET_FILE")
        k.console.clear()
        k.send(
            "gcode/script", script="SDCARD_PRINT_FILE FILENAME=%s.gcode" % case
        )

    def printing_with(tool, z=5.0):
        return lambda s: (
            s["print_stats"]["state"] == "printing"
            and s["d5x_ace"]["active_head"] == tool
            and s["gcode_move"]["gcode_position"][2] < z
            and s["print_stats"]["info"]["current_layer"]
        )

    def paused(s):
        return s["print_stats"]["state"] == "paused"

    def finish():
        s = k.wait("Ende", lambda s: s["print_stats"]["state"] == "complete")
        res["ende"] = s["print_stats"]["state"]
        res["messpunkte_beim_drucken"] = k.printed
        res["groesste_abweichung_mm"] = round(k.worst, 3)
        res["filament_mm"] = round(s["print_stats"]["filament_used"], 1)

    if case == "ende":
        begin(job(TOOLS))
        res["werkzeuge"] = []
        for t in TOOLS:
            k.wait("T%d druckt" % t, printing_with(t))
            k.gcode("D5X_ACE_MOCK HEAD=%d REMAIN=8" % t)
            s = k.wait("Pause T%d" % t, paused)
            row = {
                "werkzeug": "T%d" % t,
                "meldung": s["d5x_ace"]["alert"]["message"],
                "grund": s["d5x_ace"]["alert"]["reason"],
                "konsole": any(c.startswith("!! ACE: T%d" % t) for c in k.console),
            }  # fmt: skip
            k.wait(
                "Parken", lambda s: s["gcode_move"]["gcode_position"][1] == 150
            )
            refused = k.gcode("RESUME")
            row["weiter_ohne_filament"] = (refused or {}).get("message")
            still = k.status("print_stats")["print_stats"]["state"]
            row["bleibt_pausiert"] = still == "paused"
            k.gcode("D5X_ACE_MOCK HEAD=%d REFILL=1" % t)
            k.wait("Fach voll", lambda s, t=t: not s["d5x_ace"]["empty"][t])
            row["weiter"] = k.gcode("RESUME") == {}
            k.wait("T%d druckt weiter" % t, printing_with(t))
            res["werkzeuge"].append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
        finish()
        res["pausen"] = sum(c.startswith("!! ACE") for c in k.console)
    elif case == "ersatz":
        begin(job([3, 1], layers=3))
        for h in (3, 6):
            k.gcode("D5X_HEAD_SET HEAD=%d MATERIAL=PLA COLOR=FF0000" % h)
        k.wait("T3 druckt", printing_with(3))
        k.gcode("D5X_ACE_MOCK HEAD=3 REMAIN=8")
        s = k.wait("T6 uebernimmt", printing_with(6))
        res["meldung"] = s["d5x_ace"]["alert"]["message"]
        res["zuordnung"] = s["d5x_ace"]["remap"]
        k.wait("T1 druckt", printing_with(1))
        k.wait("naechste Schicht wieder mit T6", printing_with(6))
        finish()
        for h in (3, 6):
            k.gcode('D5X_HEAD_SET HEAD=%d MATERIAL="" COLOR=""' % h)
    elif case == "wechselfehler":
        begin(job([3, 1]))
        for h in (3, 6):
            k.gcode("D5X_HEAD_SET HEAD=%d MATERIAL=PLA COLOR=FF0000" % h)
        k.wait("T3 druckt", printing_with(3))
        limit = (
            "SET_GCODE_VARIABLE MACRO=DX_PRIME_STATION VARIABLE=mm3_max VALUE="
        )
        k.gcode(limit + "1")  # the station refuses: the change stops half-way
        k.gcode("D5X_ACE_MOCK HEAD=3 REMAIN=8")
        s = k.wait("Pause", paused)
        res["meldung"] = s["d5x_ace"]["alert"]["message"]
        k.gcode(limit + "60")
        res["weiter"] = k.gcode("RESUME") == {}
        k.wait("T6 druckt", printing_with(6))
        finish()
        for h in (3, 6):
            k.gcode('D5X_HEAD_SET HEAD=%d MATERIAL="" COLOR=""' % h)
    elif case == "andere":
        begin(job([1, 7]))
        k.wait("T1 druckt", printing_with(1))
        k.gcode("D5X_ACE_MOCK HEAD=7 REMAIN=0")
        s = k.wait("Meldung", lambda s: s["d5x_ace"]["has_alert"])
        res["meldung"] = s["d5x_ace"]["alert"]["message"]
        res["druckt_weiter"] = s["print_stats"]["state"] == "printing"
        s = k.wait("Pause", paused)
        res["pause"] = s["d5x_ace"]["alert"]["message"]
        res["kopf_in_der_pause"] = s["d5x_ace"]["active_head"]
        k.gcode("D5X_ACE_MOCK HEAD=7 REFILL=1")
        k.wait("Fach voll", lambda s: not s["d5x_ace"]["empty"][7])
        res["weiter"] = k.gcode("RESUME") == {}
        k.wait("T7 druckt", printing_with(7))
        finish()
    elif case == "start":
        pathlib.Path(folder, "start.gcode").write_text(job([2, 8]))
        k.gcode("SDCARD_RESET_FILE")
        k.gcode("D5X_ACE_MOCK HEAD=8 REMAIN=0")
        k.wait("Fach leer", lambda s: s["d5x_ace"]["empty"][8])
        k.gcode("SDCARD_PRINT_FILE FILENAME=start.gcode")
        end = time.time() + 30
        while time.time() < end:
            s = k.status("print_stats", "extruder", "heater_bed")
            if s["print_stats"]["state"] == "error":
                break
            time.sleep(0.2)
        res["zustand"] = s["print_stats"]["state"]
        res["meldung"] = s["print_stats"]["message"]
        res["heizt"] = [s["extruder"]["target"], s["heater_bed"]["target"]]
        k.gcode("D5X_ACE_MOCK HEAD=8 REFILL=1")
    elif case == "stoerung":
        begin(job([2, 8]))
        k.wait("T2 druckt", printing_with(2))
        k.gcode("D5X_ACE_MOCK HEAD=2 ERROR=stuck_error")
        s = k.wait("Pause", paused)
        res["klemmt"] = s["d5x_ace"]["alert"]["message"]
        res["weiter_mit_stoerung"] = k.gcode("RESUME").get("message")
        k.gcode("D5X_ACE_MOCK HEAD=2 ERROR=none")
        k.wait("frei", lambda s: "error" not in s["d5x_ace"]["lane_state"][2])
        res["weiter"] = k.gcode("RESUME") == {}
        k.wait("T8 druckt", printing_with(8))
        k.gcode("D5X_ACE_MOCK HEAD=8 SILENT=1")
        s = k.wait("Pause", paused)
        res["stumm"] = s["d5x_ace"]["alert"]["message"]
        res["weiter_ohne_ace"] = k.gcode("RESUME").get("message")
        k.gcode("D5X_ACE_MOCK HEAD=8 SILENT=0")
        k.wait("wieder da", lambda s: all(s["d5x_ace"]["connected"]))
        k.wait("Fach", lambda s: s["d5x_ace"]["lane_state"][8] != "unknown")
        res["weiter_mit_ace"] = k.gcode("RESUME") == {}
        finish()
    print(json.dumps(res, ensure_ascii=False, indent=1))


main()
