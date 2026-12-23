#!/usr/bin/env python3
"""Vorführ-Medaille (Idee 9): 50 mm, ein Körper und eine farbige Deckschicht, jedes Werkzeug ist nur einmal dran.

  pip install shapely trimesh mapbox_earcut matplotlib
  python werkzeuge/medaille/medaille.py medaille.3mf

Die 3MF im DTC-Slicer öffnen: ein Objekt mit 8 Teilen, jedes schon seinem Platz zugewiesen.
"""
import math
import sys
import zipfile

import trimesh
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from shapely import affinity
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.ops import unary_union

R, HOEHE, DECK = 25.0, 2.52, 0.18                 # Deckschicht 0,18: mehr erlaubt die 0,25-Düse nicht
EINSTELLUNGEN = {                                 # fest am Objekt, damit die Vorführung unter 10 Minuten bleibt
    "layer_height": "0.18", "wall_loops": "1", "top_shell_layers": "2", "bottom_shell_layers": "2", "top_shell_thickness": "0",
    "bottom_shell_thickness": "0", "sparse_infill_density": "10%", "brim_type": "no_brim",
}
KERN = 0.36                                       # darunter druckt nur die 1,0-Düse: doppelt so hohe Schichten, spart 2 Minuten
RING_INNEN, KREIS = 18.6, 17.4                    # farbiger Ring ab 18,6; petrolfarbener Kreis 17,4 bis 18,6 (1,0-Düse)
WORT = "HENDRIK SCHUSTER  ·  TOM DENNER  ·  "
# Slicer-Platz 1..8 = Dock T0-T3, T6-T9 (Maschinenprofil). Die 0,25-Düse (T0) bekommt die kleinste Fläche mit feiner Schrift. T4 ist leer, der Stift T5 erreicht sein Dock in CAD v23 nicht.
FARBEN = {                                        # Teil: (Slicer-Platz, Dock, Farbe)
    "weiss": (6, "T7", "#F7F7F5"), "rot": (2, "T1", "#E2231A"), "orange": (3, "T2", "#FF8A1C"),
    "gelb": (4, "T3", "#FFD21F"), "gruen": (5, "T6", "#2FD14A"), "blau": (1, "T0", "#1B3FE0"),
    "lila": (7, "T8", "#6A1FC4"), "petrol": (8, "T9", "#0F5A60"),
}


def text(s, groesse, familie="DejaVu Sans", **stil):
    """Text als Fläche, mittig um (0, 0). Löcher (z. B. im D) bleiben Löcher."""
    pfad = TextPath((0, 0), s, size=groesse, prop=FontProperties(family=familie, **stil))
    flaeche = Polygon()
    for ring in sorted((Polygon(p).buffer(0) for p in pfad.to_polygons() if len(p) > 2), key=lambda g: -g.area):
        flaeche = flaeche.symmetric_difference(ring)
    if flaeche.is_empty:
        return flaeche
    x0, y0, x1, y1 = flaeche.bounds
    return affinity.translate(flaeche, -(x0 + x1) / 2, -(y0 + y1) / 2)


def sektor(i, n=6):
    """i-tes Stück ab 12 Uhr, im Uhrzeigersinn."""
    w = [math.radians(90 - (i + k / 24) * 360 / n) for k in range(25)]
    return Polygon([(0, 0)] + [(2 * R * math.cos(a), 2 * R * math.sin(a)) for a in w])


def flaechen():
    """Die Deckschicht: Farbe -> Fläche. Die Flächen überlappen nicht und füllen die Scheibe."""
    scheibe, innen, kreis = (Point(0, 0).buffer(r, 256) for r in (R, RING_INNEN, KREIS))
    namen = []
    for i, z in enumerate(WORT):
        if z.strip():
            g = affinity.translate(text(z, 3.9, weight="bold"), 0, (R + RING_INNEN) / 2)
            namen.append(affinity.rotate(g, -i * 360 / len(WORT), origin=(0, 0)))
    namen = unary_union(namen)
    dtc = affinity.translate(text("DTC", 10.2, weight="bold"), 0, 4.8)
    x5 = affinity.translate(text("(5X)", 5.6, weight="bold"), 0, -2.9)
    gruss = affinity.translate(text("Für dich", 5.0, "DejaVu Serif", style="italic", weight="bold"), 0, -10.0)
    ring = scheibe.difference(innen).difference(namen)
    f = {name: ring.intersection(sektor(i)) for i, name in enumerate(("rot", "orange", "gelb", "gruen", "blau", "lila"))}
    f["petrol"] = unary_union([innen.difference(kreis), dtc])
    f["orange"] = unary_union([f["orange"], x5])
    f["blau"] = unary_union([f["blau"], gruss])
    f["weiss"] = unary_union([kreis.difference(unary_union([dtc, x5, gruss])), namen])
    return f


def koerper(flaeche, z0, z1):
    teile = flaeche.geoms if isinstance(flaeche, MultiPolygon) or hasattr(flaeche, "geoms") else [flaeche]
    netze = []
    for p in teile:
        if isinstance(p, Polygon) and p.area > 0.01:
            m = trimesh.creation.extrude_polygon(p, z1 - z0)
            m.apply_translation((0, 0, z0))
            netze.append(m)
    return trimesh.util.concatenate(netze)


def teile():
    f = flaechen()
    netze = {name: koerper(f[name], HOEHE - DECK, HOEHE) for name in FARBEN}
    unten = koerper(Point(0, 0).buffer(R, 256), 0, HOEHE - DECK)
    netze["petrol"] = trimesh.util.concatenate([unten, netze["petrol"]])
    return netze


NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
      'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021"')
TYPEN = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
         '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
RELS = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel-1" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')


def schreiben(ziel):
    netze = teile()
    objekte, bauteile, einstellungen = [], [], []
    for nr, name in enumerate(FARBEN, 1):
        m, (platz, dock, _) = netze[name], FARBEN[name]
        punkte = "".join('<vertex x="%.4f" y="%.4f" z="%.4f"/>' % tuple(v) for v in m.vertices)
        dreiecke = "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(d) for d in m.faces)
        objekte.append(f'<object id="{nr}" type="model"><mesh><vertices>{punkte}</vertices><triangles>{dreiecke}</triangles></mesh></object>')
        bauteile.append(f'<component objectid="{nr}"/>')
        einstellungen.append(f'<part id="{nr}" subtype="normal_part"><metadata key="name" value="{name} {dock}"/>'
                             f'<metadata key="extruder" value="{platz}"/></part>')
    n = len(FARBEN) + 1
    modell = (f'<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" {NS}>'
              '<metadata name="Application">BambuStudio-2.3.1</metadata><metadata name="BambuStudio:3mfVersion">1</metadata>'
              f'<resources>{"".join(objekte)}<object id="{n}" type="model"><components>{"".join(bauteile)}</components></object>'
              f'</resources><build><item objectid="{n}" printable="1"/></build></model>')
    config = (f'<?xml version="1.0" encoding="UTF-8"?><config><object id="{n}"><metadata key="name" value="Medaille"/>'
              f'<metadata key="extruder" value="8"/>'
              + "".join(f'<metadata key="{k}" value="{v}"/>' for k, v in EINSTELLUNGEN.items())
              + f'{"".join(einstellungen)}</object></config>')
    with zipfile.ZipFile(ziel, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", TYPEN)
        z.writestr("_rels/.rels", RELS)
        z.writestr("3D/3dmodel.model", modell)
        z.writestr("Metadata/model_settings.config", config)
        z.writestr("Metadata/layer_config_ranges.xml",
                   '<?xml version="1.0" encoding="utf-8"?><objects><object id="1">'
                   f'<range min_z="{DECK}" max_z="{HOEHE - DECK}"><option opt_key="extruder">0</option>'
                   f'<option opt_key="layer_height">{KERN}</option></range></object></objects>')
    return netze


if __name__ == "__main__":
    ziel = sys.argv[1] if len(sys.argv) > 1 else "medaille.3mf"
    netze = schreiben(ziel)
    gramm = sum(m.volume for m in netze.values()) * 1.24e-3
    print(ziel, "Teile:", len(netze), "Gewicht voll: %.1f g" % gramm, "dicht:", all(m.is_watertight for m in netze.values()))
