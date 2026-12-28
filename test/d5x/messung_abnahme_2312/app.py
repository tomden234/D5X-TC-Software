"""Abnahmeprotokoll in der Oberfläche: python app.py [Bildordner]

Startet Simulation, Moonraker und Webserver wie messung_sicherheit_2312/app.py und lässt app_test.js die Seite „Abnahme“
bedienen: leeres Blatt, 50 Werkzeugwechsel in der Simulation, Werte eintippen, volles Blatt. Die Uhr der Simulation läuft
ZEITRAFFER-mal schneller (Umgebungsvariable, sonst 8), damit das keine 10 Minuten dauert."""

import os
import pathlib
import sys

os.environ.setdefault(
    "SIM_MIKRO", "4"
)  # wie printer_sim.cfg: weniger Schritte, sonst schafft es der Rechner nicht
HIER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "messung_sicherheit_2312"))
if len(sys.argv) < 2:
    sys.argv.append(str(HIER / "bilder"))
import app  # noqa: E402

app.HIER = HIER
start = app.sim.start


def schnell(*args):
    start(*args)
    app.sim.zeit(float(os.environ.get("ZEITRAFFER", "8")))


app.sim.start = schnell

if __name__ == "__main__":
    sys.exit(app.main())
