# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schreibt den Fehlerkatalog der Fehlersimulation als Markdown (Prüfliste für Firmware und Slicer)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from d5x_soak.fault_catalog import CATALOG_LIST, CATEGORIES, SENSORS  # noqa: E402

REACT = {"warn": "Warnung", "pause": "Pause", "pause_retry": "Pause + Selbstbehebung", "cancel": "Abbruch", "estop": "Not-Halt"}


def main(out: str):
    L = ["# Fehlerkatalog Phantom-Drucker (Fehlersimulation)", "",
         "Nur Simulation. Jeder Fall: wie er beginnt, welche Sensoren ihn sehen können (ab welchem Wachstum, mit welcher Trefferquote je Sekunde), "
         "was die Firmware tun soll und was ohne Eingreifen passiert. Die Erkennung im Twin ist ein Modell; die echte Firmware muss dieselben Fälle "
         "mit denselben Reaktionen beherrschen.", "",
         "**Feste Regel für jede Pause (Twin und echter Drucker):** Nie mitten im Werkzeugwechsel anhalten. Wird während eines Wechsels ein "
         "Fehler erkannt, läuft der Wechsel samt Wischen normal zu Ende; erst danach pausiert der Drucker und fährt in die Parkposition. "
         "Ausgenommen ist nur der Not-Halt bei echter Gefahr (z. B. Thermal Runaway).", "",
         "Echter Drucker (Klipper, Entwurf, nicht getestet): Wechsel und Wischen gehören in EIN Makro (`D5X_TOOLCHANGE` in "
         "`klipper-konzept/macros.cfg`). Eine Pause über Moonraker (Kamera-Erkennung, Taster) wartet dann bis zum Makroende, danach "
         "`D5X_PAUSE_PARK`. Das Wechselmakro selbst ruft nie eine Pause auf; am Drucker mit einer Pause mitten im Wechsel prüfen.", "", f"{len(CATALOG_LIST)} Fälle in {len(CATEGORIES)} Gruppen. Sensoren:", ""]
    L += [f"- `{k}`: {v}" for k, v in SENSORS.items()]
    for cat, name in CATEGORIES.items():
        L += ["", f"## {name}", "", "| Fall (ID) | Schwere | Auslöser | Erkennung (Sensor ab Wachstum, p/s) | Soll-Reaktion | Ohne Eingreifen |", "| --- | --- | --- | --- | --- | --- |"]
        for f in CATALOG_LIST:
            if f["cat"] != cat:
                continue
            det = "; ".join(f"{d['sensor']} ab {int(d['at'] * 100)} % ({d['p']})" for d in f["det"])
            esc = f"nach {f['esc']} s: {f['esc_msg'].format(tool='n', car='n', cam='K')}" if f["esc"] else "kein Schaden"
            trig = "nächster Werkzeugwechsel" if f["trig"] == "toolchange" else ("Druck" if f["req"] == "printing" else "jederzeit")
            L.append(f"| {f['name']} (`{f['id']}`) | {f['sev']} | {trig} | {det} | {REACT[f['expect']]}, bis {f['ok_s']} s | {esc} |")
    L += ["", "## Bewertung", "", "ok: richtig erkannt, richtige Reaktion, in der Zeit. late: richtig, aber zu spät. weak: Reaktion zu schwach. harsh: zu hart. missed: Schaden eingetreten. unnoticed: harmloser Fehler unbemerkt abgeklungen.", ""]
    Path(out).write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "FEHLERKATALOG.md")
