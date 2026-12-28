"""Welche Armlängen zeigt der Messkörper, wenn genau ein Turm falsch steht? python muster.py

v24 Form B (masse_v24.md): wirksame Armmitten, Mittelpunkt y -31,84, Radius 179,84, Winkel 217,55/322,45/90, Arm 465.
Der Drucker rechnet mit den Sollmaßen, ein Turm steht aber falsch. Danach werden wie bei der Bettkalibrierung
(DELTA_CALIBRATE ohne Probedruck) Endschalter, Radius und zwei Turmwinkel so angepasst, dass das Bett eben erscheint."""

import math

import numpy as np

MITTE_Y, RADIUS, ARM = -31.84, 179.84, 465.0
WINKEL = (217.55, 322.45, 90.0)
RICHTUNG = {"A": 220.0, "B": 320.0, "C": 90.0}  # Arme des Messkörpers = Türme
ENDE, SCHEIBE = 110.0, 30.0
TUERME = "ABC"


def tuerme(p):
    """p: je Turm Radius- und Winkelfehler (mm quer), Armlänge, Endschalter"""
    return [
        (
            (RADIUS + p[0][i]) * math.cos(a) - p[1][i] * math.sin(a),
            (RADIUS + p[0][i]) * math.sin(a) + p[1][i] * math.cos(a) + MITTE_Y,
            ARM + p[2][i],
            p[3][i],
        )
        for i, a in enumerate(math.radians(w) for w in WINKEL)
    ]


def wagen(t, x, y, z):
    return [
        z + math.sqrt(arm * arm - (x - tx) ** 2 - (y - ty) ** 2) - e
        for tx, ty, arm, e in t
    ]


def ort(t, h):
    """Düse aus Wagenhöhen: Newton, die Startwerte liegen nah genug"""
    v = np.array([0.0, 0.0, min(h) - ARM + 30])
    for _ in range(30):
        f, j = [], []
        for (tx, ty, arm, e), hi in zip(t, h):
            d = np.array([v[0] - tx, v[1] - ty, v[2] - (hi + e)])
            f.append(d @ d - arm * arm)
            j.append(2 * d)
        s = np.linalg.solve(np.array(j), np.array(f))
        v = v - s
        if abs(s).max() < 1e-10:
            break
    return v


NULL = [[0.0] * 3 for _ in range(4)]
PUNKTE = [(0.0, 0.0)] + [
    (r * math.cos(math.radians(w)), r * math.sin(math.radians(w)))
    for r in (100, 190)
    for w in range(0, 360, 30)
]


def fehler(art, turm, mm):
    p = [list(x) for x in NULL]
    p[art][turm] = mm
    return tuerme(p)


def firmware(q):
    return tuerme(
        [[q[3]] * 3, [q[4], q[5], 0.0], [0.0] * 3, [q[0], q[1], q[2]]]
    )


def kalibriert(echt):
    """Sollmaschine der Firmware so anpassen, dass sie das ebene Bett eben sieht (Gauß-Newton)"""
    q = np.zeros(6)
    hoehen = [wagen(echt, x, y, 0.0) for x, y in PUNKTE]

    def rest(q):
        t = firmware(q)
        return np.array([ort(t, h)[2] for h in hoehen])

    for _ in range(6):
        r = rest(q)
        j = np.column_stack(
            [(rest(q + d) - r) / 1e-3 for d in np.eye(6) * 1e-3]
        )
        q = q - np.linalg.lstsq(j, r, rcond=1e-6)[0]
    return firmware(q), abs(rest(q)).max()


def arme(echt, soll):
    """Abweichung (Endmaß minus Scheibendurchmesser) je Arm in mm"""
    aus = {}
    for n, w in RICHTUNG.items():
        c, s = math.cos(math.radians(w)), math.sin(math.radians(w))
        lage = [
            ort(echt, wagen(soll, r * c, r * s, 3.0))[:2] @ (c, s)
            for r in (ENDE, SCHEIBE)
        ]
        aus[n] = lage[0] - lage[1] - (ENDE - SCHEIBE)
    return aus


if __name__ == "__main__":
    print(f"Abweichung je Arm in mm, Soll {ENDE - SCHEIBE:.0f},00")
    for art, name in enumerate(
        (
            "Turm 0,5 mm weiter außen",
            "Turm 0,5 mm zur Seite",
            "Armpaar 0,3 mm länger",
        )
    ):
        for i in range(3):
            echt = fehler(art, i, 0.3 if art == 2 else 0.5)
            soll, rest = kalibriert(echt)
            roh, kal = arme(echt, tuerme(NULL)), arme(echt, soll)
            print(
                f"{name:24s} {TUERME[i]}   unkalibriert "
                + " ".join(f"{n} {v:+.3f}" for n, v in roh.items())
                + "   Bett, Radius und Winkel kalibriert "
                + " ".join(f"{n} {v + 0.0:+.3f}" for n, v in kal.items())
                + f"   (Bett dann noch {rest:.3f})"
            )

    # Was bleibt nach der Bettkalibrierung, wenn der Taster streut?
    rng = np.random.default_rng(1)
    hoehen = [wagen(tuerme(NULL), x, y, 0.0) for x, y in PUNKTE]
    j = np.column_stack(
        [
            [(ort(firmware(d), h)[2]) / 1e-3 for h in hoehen]
            for d in np.eye(6) * 1e-3
        ]
    )
    n = arme(tuerme(NULL), tuerme(NULL))
    a = np.column_stack(
        [
            [(arme(tuerme(NULL), firmware(d))[k] - n[k]) / 1e-3 for k in "ABC"]
            for d in np.eye(6) * 1e-3
        ]
    )
    q = -np.linalg.pinv(j) @ rng.normal(0, 0.02, (len(PUNKTE), 4000))
    d = a @ q
    print(
        f"Taster streut 0,02 mm, {len(PUNKTE)} Punkte: Arme streuen {d.std(axis=1).round(3)} mm, größter Abstand zum Mittel im Schnitt {abs(d - d.mean(axis=0)).max(axis=0).mean():.3f} mm"
    )
