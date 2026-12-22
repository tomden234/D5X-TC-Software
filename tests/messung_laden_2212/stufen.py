"""Zeit und Speicher je Schritt (ohne Server): python stufen.py <repo> <gcode> [pruefen]"""
import os, sys, threading, time
sys.path.insert(0, sys.argv[1])
from pathlib import Path
PG = os.sysconf("SC_PAGE_SIZE")
def rss(): return int(open("/proc/self/statm").read().split()[1]) * PG / 1e6
peak = [0.0]
def watch():
    while True:
        peak[0] = max(peak[0], rss()); time.sleep(0.02)
from d5x_soak import phantom, timeline, checks, config, hub
from d5x_twin import load_machine
from d5x_twin.kinematics import Kinematics
try: from d5x_soak import laden
except ImportError: laden = None
kin = Kinematics(load_machine())
threading.Thread(target=watch, daemon=True).start()
base = rss(); total = 0.0
def stage(name, fn):
    global total
    peak[0] = rss(); t = time.time(); r = fn(); d = time.time() - t; total += d
    print(f"{name:28s} {d:7.1f} s   Spitze {peak[0]:7.0f} MB   danach {rss():7.0f} MB", flush=True); return r
print("Grundspeicher", round(base), "MB")
p = Path(sys.argv[2])
if "pruefen" in sys.argv:
    if laden: prog = stage("Prüfung: Datei lesen", lambda: laden.parse_i3(laden.Gcode(laden.read_gcode(p))))
    else:
        text = stage("Datei laden", lambda: phantom._gcode_from(p.read_bytes(), p.name)); prog = stage("Prüfung: Datei lesen", lambda: checks.parse_i3(text))
    chk = checks.Checker(config.load(), Path("/tmp/lib" + str(os.getpid())))
    f, m = stage("Prüfung: rechnen", lambda: chk.run(prog, seed=0)); print(len(f), {k: v for k, v in m.items() if k != "frames"})
else:
    if laden:
        g = stage("Datei laden", lambda: laden.Gcode(laden.read_gcode(p))); tl = stage("Ablauf rechnen", lambda: laden.build(g, kin))
        stage("Farben, Angaben", lambda: (timeline.filament_info(g.rest), hub.file_metadata(g.rest)))
    else:
        text = stage("Datei laden", lambda: phantom._gcode_from(p.read_bytes(), p.name)); tl = stage("Ablauf rechnen", lambda: timeline.build(text, kin))
        stage("Farben, Angaben", lambda: (timeline.filament_info(text), hub.file_metadata(text)))
    b = stage("Ablauf packen", lambda: tl.pack()); print(len(tl.t1), len(tl.path), len(tl.steps), tl.duration, len(b))
print("Summe", round(total, 1), "s")
