"""Sicherheitstest in der Klipper-Simulation: python messen.py [Fall ...]   (ohne Angabe alle, nacheinander)

Nutzt sim.py von messung_weiterdrucken_2212 (SIM_BASIS, SIM_PY wie dort). Die Temperaturen kommen hier vom Wärmemodell der
virtuellen Platine und alle Schutzfunktionen stehen wie am Drucker: Abgeschaltet hat also wirklich der Schutz von Klipper.
Der Kopf fällt in der Simulation frei (ohne Reibung), solange weder Motor noch Bremse hält. Die Bremszeit ist eingestellt,
nicht gemessen: Geprüft wird, ob die Messung den eingestellten Fall wiederfindet."""

import json
import os
import pathlib
import sys
import time

HIER = pathlib.Path(__file__).parent
sys.path.insert(0, str(HIER.parent / "messung_weiterdrucken_2212"))

# BERECHNET=1: Temperaturen wie in der Simulation auf dem Laptop (d5x_sim.py rechnet sie und hält selbst an)
BERECHNET = os.environ.get("BERECHNET") == "1"
ECHT = """
[danger_options]
temp_ignore_limits: False
[d5x_sim]
ideal_heating: False
[verify_heater extruder]
max_error: 120
check_gain_time: 20
[verify_heater heater_bed]
max_error: 120
check_gain_time: 60
"""


def frei(ms):
    return round(9810 / 2 * (ms / 1000.0) ** 2, 1)


def warte(sim, bis, sekunden):
    ende = time.time() + sekunden
    while time.time() < ende:
        try:
            if bis():
                return True
        except (OSError, KeyError):
            pass
        time.sleep(0.1)
    return False


def main(fall):
    os.environ["SIM_LAUF"] = ("rechnet_" if BERECHNET else "sicher_") + fall
    import sim

    def ok(script):
        r = sim.gcode(script)
        if "error" in r:
            raise RuntimeError(script + ": " + str(r["error"]))

    def stand():
        return sim.status(d5x_sicherheit=None)["d5x_sicherheit"]

    def aus():
        return sim.rpc("info")["result"]["state"] == "shutdown"

    sim.setup()
    with open(sim.HOME / "printer_data/config/printer.cfg", "a") as f:
        f.write("" if BERECHNET else ECHT)
    sim.start()
    try:
        name, _, zahl = fall.partition("_")
        if name in ("abschalten", "notstopp", "notaus", "strom", "bewegt"):
            ms = float(zahl)
            ok("G28")
            ok("G1 X0 Y0 Z250 F6000")
            ok("DX_SIM_FEHLER ART=bremse BREMSE_MS=%g" % ms)
            time.sleep(0.5)
            test = "abschalten" if name == "bewegt" else name
            ok("DX_SICHER_START TEST=" + test)
            soll = frei(ms)
            if name == "abschalten":
                ok("M84")
                soll = frei(
                    max(0.0, ms - 250.0)
                )  # M84: 150 ms aus d5x_bremse.cfg und 100 ms von Klipper
            elif name == "bewegt":
                ok("G1 Z240 F600")
                soll = None
            elif name == "notstopp":
                sim.rpc("emergency_stop")
            elif name == "notaus":
                # Schütz fällt ab, der Meldekontakt hält Klipper an (d5x_bremse.cfg)
                ok("DX_SIM_FEHLER ART=notaus")
                assert warte(sim, aus, 10), "roter Knopf hat nicht angehalten"
                ok("DX_SIM_FEHLER ART=start")
            else:
                ok("DX_SIM_FEHLER ART=netz")
                assert warte(sim, aus, 10), "DC-OK hat nicht angehalten"
            if name in ("notstopp", "notaus", "strom"):
                time.sleep(1.0)
                sim.kill()
                sim.start("klippy2.log")
            ok("G28")
            erg = stand()["ergebnisse"][test]
        else:
            heizer = {"bett": "heater_bed", "duese": "extruder"}[zahl]
            soll = None
            if name == "fuehler":
                ok("DX_SICHER_FUEHLER HEATER=" + heizer)
                time.sleep(4.0)
                ok("DX_SIM_FEHLER ART=fuehler HEATER=" + heizer)
            elif name == "defekt":
                # Gegenprobe: ohne den Schutz der Platine muss der Test durchfallen
                sim.kill()
                p = sim.HOME / "printer_data/config/printer.cfg"
                p.write_text(
                    p.read_text().replace(
                        "temp_ignore_limits: False", "temp_ignore_limits: True"
                    )
                )
                sim.start("klippy2.log")
                ok("DX_SICHER_FUEHLER HEATER=" + heizer)
                time.sleep(2.0)
                ok("DX_SIM_FEHLER ART=fuehler HEATER=" + heizer)
            else:
                ok("DX_SICHER_GRENZE HEATER=%s MAX=50" % heizer)
            schluessel = (
                "uebertemp " if name == "uebertemp" else "fuehler "
            ) + heizer
            assert warte(
                sim, lambda: schluessel in stand()["ergebnisse"], 60
            ), "kein Ergebnis"
            erg = stand()["ergebnisse"][schluessel]
            erg["klipper"] = sim.rpc("info")["result"]["state"]
        erg.pop("t")
        zeile = {"soll_mm": soll, **erg}
        print(fall, json.dumps(zeile, ensure_ascii=False), flush=True)
        if BERECHNET:
            return
        (HIER / "teil").mkdir(exist_ok=True)
        (HIER / "teil" / (fall + ".json")).write_text(json.dumps(zeile))
    finally:
        sim.kill()


FAELLE = (
    "abschalten_150 abschalten_300 bewegt_100 notstopp_50 notstopp_150 notaus_150 strom_150 "
    "fuehler_bett fuehler_duese uebertemp_bett uebertemp_duese defekt_bett"
).split()

if __name__ == "__main__":
    if len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        import subprocess
        from concurrent.futures import ThreadPoolExecutor

        faelle = sys.argv[1:] or FAELLE
        with ThreadPoolExecutor(3) as pool:
            list(
                pool.map(
                    lambda f: subprocess.run(
                        [sys.executable, __file__, f], check=True
                    ),
                    faelle,
                )
            )
        teile = {
            f: json.loads((HIER / "teil" / (f + ".json")).read_text())
            for f in faelle
        }
        (HIER / "ergebnis.json").write_text(
            json.dumps(teile, indent=1, ensure_ascii=False) + "\n"
        )
