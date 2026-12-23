"""Reihenfolge Motoren/Bremsen bei G28: python messen.py vorher|nachher [d5x_bremse.cfg]

Startet die Klipper-Simulation (sim.py von messung_weiterdrucken_2212) und schreibt mit, wann Klipper die drei
Treiber und die Bremse schaltet (Zeiten im Zeitplan der Platinen). Ergebnis in ergebnis.json neben dieser Datei.
Alles simuliert: Die virtuellen Motoren haben kein Gewicht, der Weg nach unten ist gerechnet."""

import json
import os
import pathlib
import shutil
import sys
import time

HIER = pathlib.Path(__file__).parent
sys.path.insert(0, str(HIER.parent / "messung_weiterdrucken_2212"))
FALL = sys.argv[1]
os.environ["SIM_LAUF"] = "bremse_" + FALL
import sim  # noqa: E402

SCHREIBER = r"""
import json, os

class Mitschrift:
    def __init__(self, config):
        self.f = open(config.get("path"), "w")
        printer = config.get_printer()
        printer.register_event_handler("klippy:connect", lambda: self.hook(printer))

    def note(self, name, t, on):
        self.f.write(json.dumps([name, t, bool(on)]) + "\n")
        self.f.flush()

    def hook(self, printer):
        lines = printer.lookup_object("stepper_enable")
        for s in ("stepper_a", "stepper_b", "stepper_c"):
            lines.lookup_enable(s).register_state_callback(
                lambda t, on, s=s: self.note(s, t, on))
        pin = printer.lookup_object("output_pin dx_bremse").mcu_pin
        orig = pin.set_digital
        def set_digital(t, v):
            self.note("bremse", t, v)
            orig(t, v)
        pin.set_digital = set_digital

def load_config(config):
    return Mitschrift(config)
"""


def main():
    sim.setup()
    conf = sim.HOME / "printer_data/config"
    if len(sys.argv) > 2:
        shutil.copy(sys.argv[2], conf / "d5x_bremse.cfg")
    log = sim.HOME / "schalten.jsonl"
    (sim.BASE / "klipper/klippy/extras/d5x_mitschrift.py").write_text(SCHREIBER)
    with open(conf / "printer.cfg", "a") as f:
        f.write("\n[d5x_mitschrift]\npath: %s\n" % log)
    sim.start()
    try:
        for script in ("G28", "M84", "G28"):
            print(script, sim.gcode(script).get("error", "ok"))
        time.sleep(1.0)
    finally:
        sim.kill()
    rows = [json.loads(z) for z in log.read_text().splitlines()]
    out, an = [], {}
    for name, t, on in rows:
        if name != "bremse":
            an[name] = t if on else None
            if on and out and out[-1]["motoren"] is None:
                out[-1]["motoren"] = t  # erst nach der Bremse eingeschaltet
        elif on:
            alle = len(an) == 3 and None not in an.values()
            out.append(
                {"bremse": t, "motoren": max(an.values()) if alle else None}
            )
    werte = []
    for n, e in enumerate(out):
        ms = (e["bremse"] - e["motoren"]) * 1000.0
        frei = max(0.0, -ms / 1000.0)
        werte.append(
            {
                "g28": n + 1,
                "motoren_vor_bremse_ms": round(ms, 1),
                "freier_fall_hoechstens_mm": round(9810 / 2 * frei**2, 1),
            }
        )
    print(json.dumps(werte))
    ziel = HIER / "ergebnis.json"
    alt = json.loads(ziel.read_text()) if ziel.exists() else {}
    alt[FALL] = werte
    ziel.write_text(json.dumps(alt, indent=1) + "\n")


if __name__ == "__main__":
    main()
