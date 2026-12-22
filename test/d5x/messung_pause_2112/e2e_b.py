"""Ende-zu-Ende in der Cloud-Simulation (Kalico + Sim-MCUs): Pause in der Vorbereitung parkt (hoch, dann hinten),
Duese 150 C, Weiter kehrt an die Stelle zurueck und der Druck laeuft weiter."""

import json
import socket
import time
import urllib.request

SOCK = "/home/user/sim/printer_data/comms/klippy.sock"


def rpc(method, params=None):
    s = socket.socket(socket.AF_UNIX)
    s.connect(SOCK)
    s.settimeout(30)
    s.sendall(
        json.dumps({"id": 1, "method": method, "params": params or {}}).encode()
        + b"\x03"
    )
    buf = b""
    while not buf.endswith(b"\x03"):
        buf += s.recv(65536)
    s.close()
    return json.loads(buf[:-1].decode())


def st():
    r = rpc(
        "objects/query",
        {
            "objects": {
                "toolhead": ["position", "homed_axes"],
                "extruder": ["target", "temperature"],
                "print_stats": ["state"],
                "motion_report": ["live_position"],
                "virtual_sdcard": ["file_position"],
                "heater_bed": ["target", "temperature"],
            }
        },
    )["result"]["status"]
    return r


def post(path):
    urllib.request.urlopen(
        urllib.request.Request("http://127.0.0.1:80" + path, method="POST"),
        timeout=30,
    ).read()


log = []


def sample(tag):
    s = st()
    p = s["motion_report"]["live_position"]
    row = {
        "t": round(time.time() - T0, 1),
        "tag": tag,
        "x": round(p[0], 1),
        "y": round(p[1], 1),
        "z": round(p[2], 1),
        "duese_soll": s["extruder"]["target"],
        "duese_ist": round(s["extruder"]["temperature"], 1),
        "zustand": s["print_stats"]["state"],
        "homed": s["toolhead"]["homed_axes"],
    }
    log.append(row)
    return row


post("/printer/print/start?filename=DTC_Test_Benchy_3Lagen.gcode")
T0 = time.time()
# Fall B: Halt, waehrend der Job auf die Duesentemperatur wartet
while time.time() - T0 < 600:
    r = sample("vorbereitung")
    time.sleep(0.3)
    if r["duese_soll"] > 150 and r["duese_ist"] < r["duese_soll"] - 5:
        break
print("Fall B Halt bei", log[-1], flush=True)
rpc("d5x/hold", {"on": 1})
hb = time.time()
while time.time() - hb < 20:
    sample("gehalten_heizen")
    time.sleep(0.1)
rpc("d5x/hold", {"on": 0})
rb = time.time()
while time.time() - rb < 240:
    sample("weiter_heizen")
    time.sleep(0.1)
rpc("d5x/stop", {})
json.dump(log, open("/home/user/pausetest/e2e_b_log.json", "w"), indent=0)
print("weiter letzte:", log[-1])
