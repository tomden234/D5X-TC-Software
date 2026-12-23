"""Muster eines verrutschten Endschalters für v24 und wie sicher der Check es erkennt: python muster.py
Braucht toleranz_v24.py, masse_v24.json und annahmen.json aus werkzeuge/toleranz-v24 (Zweig main): TOLERANZ=<Ordner>.
Gerechnet, nicht gemessen. Schreibt muster.json. Dauer: wenige Sekunden."""

import json
import os
import sys
from pathlib import Path

import numpy as np

HIER = Path(__file__).resolve().parent
ORDNER = Path(os.environ.get("TOLERANZ", "werkzeuge/toleranz-v24"))
sys.path[:0] = [str(ORDNER), str(HIER.parents[2] / "klippy/extras")]
import toleranz_v24  # noqa: E402
from d5x_turmcheck import judge, points  # noqa: E402

GRENZE = 0.12  # mm am Endschalter, wie in d5x_turmcheck.cfg
TASTER = 0.01  # mm, Streuung einer Berührung (angenommen)
SCHALTER = 0.01  # mm, Streuung eines Endschalters je Referenzfahrt (angenommen)
TURM_K = 3.0  # K, so viel wärmer oder kälter als die anderen ist ein Turm höchstens (angenommen)
ANZAHL = 20000


def hoehen(maschine, stellen, stoerung):
    """Änderung der angetippten Höhen A, B, C, Mitte: steigt die Düse, liegt der Tastpunkt tiefer."""
    return -maschine.fehler(stellen, stoerung)[0][:, 2]


def main():
    masse = json.loads((ORDNER / "masse_v24.json").read_text("utf-8"))
    werk = json.loads((ORDNER / "annahmen.json").read_text("utf-8"))
    werk = werk["werkstoffe"]
    # Richtung der Kugelachsen: so steht v24 auch in Klipper (tower_angles), siehe docs/d5x/Turm-Check.md
    winkel = [210.0, 330.0, 90.0]
    alles = {}
    wuerfel = np.random.default_rng(1)
    for form in "BA":
        maschine = toleranz_v24.Maschine(masse, form)
        stellen = np.array([(x, y, 0.0) for x, y in points(winkel, 150.0)])
        # Anstieg der Düse je 1 mm am Endschalter, dazu je 1 K an nur einem Turm
        anstieg, turm_1k = [], []
        for n in range(3):
            eins = [0.2 * (k == n) for k in range(3)]
            anstieg.append(
                -hoehen(maschine, stellen, {"z_schalter": eins}) / 0.2
            )
            al = werk["alpha"]["alu_profil"] * 1e-6
            hoch = maschine.z_ref - masse["bodenring_z"]
            warm = {
                "z_schalter": [al * hoch * (k == n) for k in range(3)],
                "teilung": [al * 1e3 * (k == n) for k in range(3)],
            }  # fmt: skip
            turm_1k.append(hoehen(maschine, stellen, warm))
        anstieg, turm_1k = np.array(anstieg), np.array(turm_1k)
        erg = alles["v24 Form " + form] = {}
        for n, turm in enumerate("ABC"):
            z = 0.2 * anstieg[n]
            erg["Endschalter %s 0,2 mm" % turm] = {
                "duese_steigt_a_b_c_mitte": [round(float(v), 3) for v in z],
                "gegen_die_mitte": [round(float(v), 3) for v in z[:3] - z[3]],
            }
        temp = toleranz_v24.temperaturen(werk, 55.0)
        kammer = hoehen(
            maschine, stellen, toleranz_v24.waerme(maschine, werk, temp)
        )
        _, mm, bogen = judge(list(kammer), anstieg)
        erg["Kammer 55 statt 20 °C"] = {
            "gegen_die_mitte": [round(float(-v), 3) for v in kammer[:3] - kammer[3]],
            "sieht_aus_wie_mm_am_endschalter": round(abs(mm), 3),
            "mitte_gegen_rand": round(bogen, 3),
        }  # fmt: skip
        # Zufall: Kammer zwischen kalt und 55 °C, Türme ungleich warm, Endschalter und Taster streuen. Wie im Check
        # zählt nur, was nach einer neuen Referenzfahrt noch da ist.
        for fehler in (0.0, 0.1, 0.15, 0.2, 0.3):
            alarm = richtig = 0
            for _ in range(ANZAHL):
                n = wuerfel.integers(3)

                def tippen(verrutscht):
                    schalter = wuerfel.normal(0.0, SCHALTER, 3)
                    schalter[n] += verrutscht
                    return wuerfel.normal(0.0, TASTER, 4) - schalter @ anstieg

                waerme = kammer * wuerfel.uniform()
                waerme += wuerfel.uniform(-TURM_K, TURM_K, 3) @ turm_1k
                d = waerme - tippen(0.0)
                a, b = (judge(list(d + tippen(fehler)), anstieg) for _ in "12")
                if min(abs(a[1]), abs(b[1])) < GRENZE:
                    continue
                alarm += 1
                richtig += a[0] == b[0] == n and min(a[1], b[1]) > 0
            erg["Fehler %.2f mm" % fehler] = {
                "alarm_prozent": round(100.0 * alarm / ANZAHL, 2),
                "davon_richtiger_turm_prozent": round(100.0 * richtig / alarm, 1)
                if alarm and fehler
                else None,
            }  # fmt: skip
    text = json.dumps(alles, ensure_ascii=False, indent=1)
    (HIER / "muster.json").write_text(text + "\n", "utf-8")
    print(text)


if __name__ == "__main__":
    main()
