"""Messkörper für das Abnahmeprotokoll (Issue 147, Punkt 18): python messkoerper.py

Scheibe mit drei Armen, je ein Arm genau in Richtung eines Turms (v24, Form B). Schreibt messkoerper_v24.step und .3mf nach
ui/, die Seite „Abnahme“ bietet sie zum Herunterladen an. Braucht cadquery. Andere Türme: TURM ändern, neu laufen lassen.

Gemessen wird mit einem Messschieber (150 mm reichen): vom Ende des Arms bis zur gegenüberliegenden Seite der Scheibe.
Dieses Maß minus Scheibendurchmesser ist die Armlänge."""

import math
import pathlib
import zipfile

import cadquery as cq

TURM = {"A": 220.0, "B": 320.0, "C": 90.0}  # Grad, v24 Form B
SCHEIBE = 60.0  # Durchmesser, hier wird die Rundheit gemessen
LOCH = 20.0
ENDE = 110.0  # Mitte bis zur Endfläche eines Arms
BREITE = 14.0
KOPF = (20.0, 24.0)  # Endstück: Länge in Armrichtung, Breite
KOPFLOCH = 10.0
HOEHE = 6.0
SCHEIBE_HOEHE = 12.0  # höher als die Arme: so lässt sich der Durchmesser in jeder Richtung messen
FASE = 0.6  # unten rundum: die breitgedrückte erste Schicht stört die Messung sonst
SCHRIFT = 0.8  # Tiefe der Buchstaben

ARM = ENDE - SCHEIBE / 2  # Sollmaß im Protokoll: 80 mm
UEBER_ALLES = ENDE + SCHEIBE / 2  # Maß am Messschieber: 140 mm


def koerper():
    k = cq.Workplane("XY").circle(SCHEIBE / 2).extrude(SCHEIBE_HOEHE)
    for w in TURM.values():
        arm = (
            cq.Workplane("XY")
            .rect(ENDE - KOPF[0] / 2, BREITE, centered=(False, True))
            .extrude(HOEHE)
        )
        ende = (
            cq.Workplane("XY")
            .center(ENDE - KOPF[0] / 2, 0)
            .rect(*KOPF)
            .extrude(HOEHE)
        )
        k = k.union(arm.union(ende).rotate((0, 0, 0), (0, 0, 1), w))
    k = k.faces("<Z").edges().chamfer(FASE)
    k = k.cut(cq.Workplane("XY").circle(LOCH / 2).extrude(SCHEIBE_HOEHE))
    for name, w in TURM.items():
        c, s = math.cos(math.radians(w)), math.sin(math.radians(w))
        r = ENDE - KOPF[0] / 2
        k = k.cut(
            cq.Workplane("XY")
            .center(r * c, r * s)
            .circle(KOPFLOCH / 2)
            .extrude(HOEHE)
        )
        r = (SCHEIBE / 2 + ENDE - KOPF[0]) / 2
        k = k.cut(
            cq.Workplane("XY", origin=(r * c, r * s, HOEHE - SCHRIFT)).text(
                name, 11, SCHRIFT, kind="bold"
            )
        )
    return k


TYPEN = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\
<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>
"""
BEZUG = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\
<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\
</Relationships>
"""
MODELL = """<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="de-DE" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
<resources><object id="1" name="Messkoerper v24" type="model"><mesh>
<vertices>
%s
</vertices>
<triangles>
%s
</triangles>
</mesh></object></resources>
<build><item objectid="1"/></build>
</model>
"""


def netz(k):
    """Dreiecke mit gemeinsamen Ecken (der 3MF-Export von cadquery lässt die Flächen getrennt, das Netz wäre offen)"""
    punkte, dreiecke = k.val().tessellate(0.01, 0.05)
    nummer, neu = {}, []
    for p in punkte:
        neu.append(
            nummer.setdefault(
                tuple(round(v, 4) + 0.0 for v in p.toTuple()), len(nummer)
            )
        )
    drei = [tuple(neu[i] for i in d) for d in dreiecke]
    return list(nummer), [d for d in drei if len(set(d)) == 3]


def schreibe_3mf(k, datei):
    ecken, dreiecke = netz(k)
    modell = MODELL % (
        "\n".join(
            f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>'
            for x, y, z in ecken
        ),
        "\n".join(
            f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in dreiecke
        ),
    )
    with zipfile.ZipFile(datei, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in (
            ("[Content_Types].xml", TYPEN),
            ("_rels/.rels", BEZUG),
            ("3D/3dmodel.model", modell),
        ):
            z.writestr(
                zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)),
                text,
                zipfile.ZIP_DEFLATED,
            )


if __name__ == "__main__":
    ziel = pathlib.Path(__file__).parent / "ui"
    k = koerper()
    assert k.solids().size() == 1 and k.val().isValid()
    cq.exporters.export(k, str(ziel / "messkoerper_v24.step"))
    schreibe_3mf(k, ziel / "messkoerper_v24.3mf")
    b = k.val().BoundingBox()
    print(
        f"{b.xlen:.1f} x {b.ylen:.1f} x {b.zlen:.1f} mm, {k.val().Volume() / 1000:.1f} cm³"
    )
