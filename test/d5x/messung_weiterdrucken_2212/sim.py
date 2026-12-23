"""Klipper-Simulation der Cloud starten, hart beenden (wie Stromausfall) und die wirkliche Kopfposition mitschreiben.
Umgebung wie deploy/d5x/install.sh --sim, nur ohne Dienste: SIM_BASIS enthält klipper, mcu (virtuelle Boards) und
printer_data. SIM_LAUF=<Name> gibt jedem Lauf eigene Daten, Boards und Uhr, so laufen mehrere nebeneinander.
16 Mikroschritte wie am Drucker (printer_sim.cfg hat 4 wegen des Zeitraffers 100x), Schritt = 0,02 mm. Die Position kommt aus den gezählten Schritten der virtuellen Boards (.dtc-sim/tower_steps), nicht
aus dem, was Klipper glaubt."""

import json
import math
import mmap
import os
import pathlib
import shutil
import signal
import socket
import struct
import subprocess
import sys
import time

BASE = pathlib.Path(os.environ.get("SIM_BASIS", "/home/user/sim/home"))
RUN = os.environ.get("SIM_LAUF", "a")
HOME = BASE.parent / "laeufe" / RUN
MICRO = int(os.environ.get("SIM_MIKRO", "16"))
PY = os.environ.get("SIM_PY", "/home/user/sim/env/bin/python")
SOCK = str(HOME / "printer_data/comms/klippy.sock")
STEPS = HOME / ".dtc-sim/tower_steps"
ZEIT = "/dev/shm/d5x_zeit_" + RUN
# Maße aus printer_v15.cfg
ANG = (210.0, 330.0, 90.0)
STEP = 66.0 / 200 / MICRO
END_Z, ARM, JOINT = 1262.0, 540.0, 191.0
EFF = [-63.30127, 39.641016, -23.30127, -29.641016, 23.30127, -29.641016,
       63.30127, 39.641016, 40, 80, -40, 80]  # fmt: skip

PROCS = []


def env():
    e = dict(os.environ, HOME=str(HOME), D5X_ZEIT=ZEIT)
    e["LD_PRELOAD"] = str(BASE / "mcu/out/zeitraffer.so")
    return e


def zeit(x):
    subprocess.run([str(BASE / "mcu/out/zeitraffer_set"), str(x)], check=True, env=dict(os.environ, D5X_ZEIT=ZEIT),
                   stdout=subprocess.DEVNULL)  # fmt: skip


def setup():
    """Eigene Kopie von printer_data, Boards mit eigenem Anschluss."""
    shutil.rmtree(HOME, ignore_errors=True)
    data = HOME / "printer_data"
    for d in ("logs", "gcodes", "comms"):
        (data / d).mkdir(parents=True)
    shutil.copytree(BASE / "printer_data/config", data / "config")
    cfg = (data / "config/printer.cfg").read_text()
    cfg = cfg.replace("/tmp/klipper_sim_", "/tmp/klipper_sim_%s_" % RUN)
    cfg = cfg.replace("microsteps: 4 ", "microsteps: %d " % MICRO)
    (data / "config/printer.cfg").write_text(cfg)
    for board in ("kraken", "octopus"):
        rig = (BASE / ("mcu/deploy/d5x/sim/rig_%s.txt" % board)).read_text()
        rig = rig.replace(" 485\n", " %d\n" % (485 * MICRO // 4))
        (HOME / ("rig_%s.txt" % board)).write_text(rig)


def start(log="klippy.log"):
    for board in ("kraken", "octopus"):
        e = env()
        e["D5X_SIM_RIG"] = str(HOME / ("rig_%s.txt" % board))
        PROCS.append(subprocess.Popen([str(BASE / "mcu/out/klipper.elf"), "-I", "/tmp/klipper_sim_%s_%s" % (RUN, board)], env=e,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))  # fmt: skip
    time.sleep(1.0)
    pathlib.Path(SOCK).unlink(missing_ok=True)
    data = HOME / "printer_data"
    PROCS.append(subprocess.Popen(
        [PY, "-m", "klippy", str(data / "config/printer.cfg"), "-l", str(data / "logs" / log), "-a", SOCK],
        cwd=BASE / "klipper", env=env(), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT))  # fmt: skip
    for _ in range(120):
        time.sleep(0.5)
        try:
            info = rpc("info")["result"]
        except OSError:
            continue
        if info["state"] == "ready":
            return
        if info["state"] in ("error", "shutdown"):
            raise RuntimeError(info["state_message"])
    raise RuntimeError("Klipper startet nicht")


def kill():
    """Stromausfall: alles gleichzeitig weg, ohne Aufräumen (SIGKILL an Klipper und beide Boards)."""
    for p in PROCS:
        os.kill(p.pid, signal.SIGKILL)
    for p in PROCS:
        p.wait()
    PROCS.clear()


def kill_motors():
    """Nur das Board der Türme: 24 V weg, der Rechner läuft noch kurz weiter."""
    os.kill(PROCS[0].pid, signal.SIGKILL)


def rpc(method, params=None, timeout=600):
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(timeout)
    s.connect(SOCK)
    try:
        s.sendall(
            json.dumps(
                {"id": 1, "method": method, "params": params or {}}
            ).encode()
            + b"\x03"
        )
        buf = b""
        while not buf.endswith(b"\x03"):
            d = s.recv(65536)
            if not d:
                raise OSError("Verbindung weg")
            buf += d
    finally:
        s.close()
    return json.loads(buf[:-1].decode())


def gcode(script):
    return rpc("gcode/script", {"script": script})


def status(**objs):
    return rpc("objects/query", {"objects": {k: v for k, v in objs.items()}})[
        "result"
    ]["status"]


def _centers():
    r, t = 280.0, 40.0
    out = []
    for i, a in enumerate(ANG):
        a = math.radians(a)
        for s in (-1, 1):
            # Wagenpunkt, relativ zum Kopfpunkt desselben Arms
            cx = r * math.cos(a) - s * t * math.sin(a)
            cy = r * math.sin(a) + s * t * math.cos(a) - 20.0
            out.append((i, s, cx, cy))
    return out


def _tower_xy():
    """Je Turm Wagenpunkt minus Kopfpunkt (beide Arme gleich, weil der Kopf waagrecht bleibt)."""
    cs = _centers()
    res = []
    for i in range(3):
        ex, ey = EFF[4 * i], EFF[4 * i + 1]
        fx, fy = EFF[4 * i + 2], EFF[4 * i + 3]
        two = [c for c in cs if c[0] == i]
        best = min(
            ((abs(math.hypot(a[2] - b[2], a[3] - b[3]) - math.hypot(ex - fx, ey - fy)), a, b)
             for a in two for b in two if a is not b),
            key=lambda q: math.hypot((q[1][2] - q[2][2]) - (ex - fx), (q[1][3] - q[2][3]) - (ey - fy)),
        )  # fmt: skip
        res.append((best[1][2] - ex, best[1][3] - ey))
    return res


TOWERS = _tower_xy()


def head(steps):
    """Düsenspitze aus den drei Wagenhöhen (Schnitt dreier Kugeln)."""
    import numpy as np

    z = [END_Z - s * STEP for s in steps]
    p = np.array([[TOWERS[i][0], TOWERS[i][1], z[i] - JOINT] for i in range(3)])
    ex = p[1] - p[0]
    d = np.linalg.norm(ex)
    ex = ex / d
    i = ex @ (p[2] - p[0])
    ey = p[2] - p[0] - i * ex
    ey = ey / np.linalg.norm(ey)
    ez = np.cross(ex, ey)
    j = ey @ (p[2] - p[0])
    x = d / 2
    y = (i * i + j * j) / (2 * j) - i / j * x
    h = math.sqrt(max(0.0, ARM**2 - x * x - y * y))
    a, b = p[0] + x * ex + y * ey + h * ez, p[0] + x * ex + y * ey - h * ez
    return tuple(float(v) for v in (a if a[2] < b[2] else b))


def steps():
    return struct.unpack("<3q", STEPS.read_bytes())


class Recorder:
    """Schreibt die Wagenstellungen mehrere tausendmal je Sekunde mit (nur Änderungen), als eigener Prozess."""

    def __init__(self):
        self.path = HOME / "weg.bin"

    def start(self):
        self.path.write_bytes(b"")
        self.proc = subprocess.Popen([PY, __file__, str(STEPS), str(self.path)])

    def stop(self):
        self.proc.terminate()
        self.proc.wait()
        data = self.path.read_bytes()
        rows = struct.iter_unpack("<d3q", data[: len(data) // 32 * 32])
        return [(r[0], r[1:]) for r in rows]


def record(src, dst):
    while not os.path.exists(src):
        time.sleep(0.1)
    with (
        open(src, "rb") as f,
        mmap.mmap(f.fileno(), 24, prot=mmap.PROT_READ) as m,
        open(dst, "ab", 0) as out,
    ):
        last, buf, saved = None, [], time.time()
        while True:
            b = m[:24]
            now = time.time()
            if (
                b != last and b == m[:24]
            ):  # nicht mitten in einem Schritt gelesen
                last = b
                buf.append(struct.pack("<d", now) + b)
            if now - saved > 0.05 and buf:
                out.write(b"".join(buf))
                buf, saved = [], now
            time.sleep(0.0001)


if __name__ == "__main__":
    record(*sys.argv[1:3])
