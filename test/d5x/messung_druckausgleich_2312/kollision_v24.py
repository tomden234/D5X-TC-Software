"""Stößt der Kopf am Messplatz des Druckausgleichs an? Geprüft mit den CAD-Teilen von v24 (Form B, Endstand 23.12.2026).

    python kollision_v24.py MODELL STEPS ZWISCHEN      schreibt kollision_v24.json

MODELL    v24/endstand/Modell/m24b_final.pkl (alle festen Teile, eigene Datei des CAD-Threads)
STEPS     Ordner mit den ausgepackten Baugruppen aus v24/endstand/STEP/DTC-5X_v24_Baugruppen.zip (Kopf, Wagen, Arme)
ZWISCHEN  leerer Ordner für die Netze, der zweite Lauf ist damit schneller

Braucht cadquery und python-fcl (eigene venv, nicht die von Klipper). Geprüft wird der ganze Weg von
_DX_DRUCKAUSGLEICH_PLATZ: vor jedem der 8 Docks auf Dockhöhe hinüber zum Fallschacht, dort senkrecht hinunter, dann das
Hin und Her beim Messen. Der Kopf ist vollständig, mit Werkzeug, Kanälen, Armen und Wagen."""

import collections
import io
import json
import math
import multiprocessing
import pathlib
import pickle
import sys

import fcl
import numpy as np

HIER = pathlib.Path(__file__).resolve().parent
SCHACHT = (-198.5, -148.6)  # eject_x, eject_y in config/d5x/d5x_station.cfg
MESSEN_Z = 23.0 + 12.0  # eject_z + height in d5x_druckausgleich.cfg
SEITE = 2.0  # REACH_MM in d5x_druckausgleich.py
DOCK_Z, DOCK_Y = 510.0, -161.0  # vor dem Dock, nach dem Ausfahren
DOCKS = dict(zip((0, 1, 2, 3, 6, 7, 8, 9), range(-147, 148, 42)))
NAHE = 6.0  # mm, weiter weg wird nicht gemessen
CAD_POSE = (0.0, 0.0, 250.0)  # so steht der Kopf in den STEP-Dateien
# Gelenkmitten aus v24/masse_v24.md: am Wagen, am Kopf (von der Düse aus), Richtung der Kugelachse
WAGEN = {"A": (-181.55, -138.94), "B": (181.55, -138.94), "C": (0.0, 216.0)}
KOPF = {"A": (-38.97, 2.5), "B": (38.97, 2.5), "C": (0.0, 68.0)}
ACHSE = {"A": 210.0, "B": 330.0, "C": 90.0}
ARM, GELENK_Z, KUGEL = 465.0, 164.0, 34.5
# liegt am Wagen an oder steht nicht in der Kammer
OHNE = ("PEI_Blech", "Rolle_", "ACE2", "Haube", "Schrank_", "Klemme_", "Verdr")
FUEHRT = ("Schiene_", "Turm_", "Riemen", "Gurt", "Zahnriemen")


def netz(form):
    v, t = form.tessellate(0.2, 0.6)
    return np.array([(p.x, p.y, p.z) for p in v]), np.array(t, np.int32)


def feste_teile(modell):
    import cadquery

    zeilen, formen = pickle.loads(pathlib.Path(modell).read_bytes())
    teile = []
    for p in zeilen:
        if p["name"].startswith(OHNE) or p["grp"] in (
            "ACE",
            "Schaltschrank",
            "Klemmen",
            "Steuerung",
            "Haube",
        ):
            continue
        form = cadquery.Shape.importBrep(io.BytesIO(formen[p["shape"][1]]))
        if form.BoundingBox().zmin < 1230 and form.BoundingBox().zmax > -110:
            teile.append((p["name"], *netz(form)))
    return teile


def step_lesen(datei):
    """[(Name, Form)] mit den Namen aus der STEP-Datei."""
    import cadquery
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDataStd import TDataStd_Name
    from OCP.TDF import TDF_Label, TDF_LabelSequence
    from OCP.TDocStd import TDocStd_Document
    from OCP.TopLoc import TopLoc_Location
    from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ShapeTool

    dokument = TDocStd_Document(TCollection_ExtendedString("x"))
    leser = STEPCAFControl_Reader()
    leser.SetNameMode(True)
    leser.ReadFile(str(datei))
    leser.Transfer(dokument)
    werkzeug = XCAFDoc_DocumentTool.ShapeTool_s(dokument.Main())
    alle = []

    def name(marke):
        n = TDataStd_Name()
        if marke.FindAttribute(TDataStd_Name.GetID_s(), n):
            return n.Get().ToExtString()
        return "?"

    def hinein(marke, lage, heisst):
        if XCAFDoc_ShapeTool.IsReference_s(marke):
            ziel = TDF_Label()
            XCAFDoc_ShapeTool.GetReferredShape_s(marke, ziel)
            weiter = lage.Multiplied(XCAFDoc_ShapeTool.GetLocation_s(marke))
            hinein(ziel, weiter, name(marke))
        elif XCAFDoc_ShapeTool.IsAssembly_s(marke):
            kinder = TDF_LabelSequence()
            XCAFDoc_ShapeTool.GetComponents_s(marke, kinder)
            for i in range(1, kinder.Length() + 1):
                hinein(kinder.Value(i), lage, heisst)
        else:
            form = XCAFDoc_ShapeTool.GetShape_s(marke).Located(lage)
            alle.append((heisst, cadquery.Shape.cast(form)))

    frei = TDF_LabelSequence()
    werkzeug.GetFreeShapes(frei)
    for i in range(1, frei.Length() + 1):
        hinein(frei.Value(i), TopLoc_Location(), "")
    return alle


def bewegte_teile(ordner):
    teile = []
    for gruppe in ("Kopf", "Wagen", "Arme"):
        datei = next(pathlib.Path(ordner).glob("*_%s_1.step" % gruppe))
        teile += [(gruppe, n, *netz(form)) for n, form in step_lesen(datei)]
    return teile


def zwischen(ordner, name, rechnen):
    datei = pathlib.Path(ordner) / name
    if not datei.exists():
        datei.write_bytes(pickle.dumps(rechnen()))
    return pickle.loads(datei.read_bytes())


def wagen_z(duese, n):
    d = math.hypot(
        duese[0] + KOPF[n][0] - WAGEN[n][0], duese[1] + KOPF[n][1] - WAGEN[n][1]
    )
    return duese[2] + GELENK_Z + math.sqrt(ARM**2 - d**2)


def lage(gruppe, name, mitte, duese):
    """(Drehung, Verschiebung) eines Teils, wenn die Düse dort steht."""
    if gruppe == "Kopf" or name.startswith("Feder_Kopf"):
        return np.eye(3), np.subtract(duese, CAD_POSE)
    turm = next(t[0] for t in name.split("_") if t[0] in "ABC" and len(t) <= 2)
    if not name.startswith("Arm_"):
        hoch = wagen_z(duese, turm) - wagen_z(CAD_POSE, turm)
        return np.eye(3), np.array([0.0, 0.0, hoch])
    enden = []
    for q in (CAD_POSE, duese):
        unten = np.add(q, (*KOPF[turm], GELENK_Z))
        enden.append((unten, np.array([*WAGEN[turm], wagen_z(q, turm)])))
    (k0, w0), (k1, w1) = enden
    a, b = (w0 - k0) / ARM, (w1 - k1) / ARM
    v = np.cross(a, b)
    kreuz = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    dreh = np.eye(3) + kreuz + kreuz @ kreuz / (1.0 + a @ b)
    w = math.radians(ACHSE[turm])
    neben = KUGEL * np.array([-math.sin(w), math.cos(w), 0.0])
    if (mitte - (k0 + w0) / 2.0) @ neben < 0:
        neben = -neben
    return dreh, k1 + neben - dreh @ (k0 + neben)


def stellungen():
    x, y = SCHACHT
    for t, dock in DOCKS.items():
        for f in np.linspace(0.0, 1.0, 7):
            yield (
                "hinueber",
                t,
                (dock + (x - dock) * f, DOCK_Y + (y - DOCK_Y) * f, DOCK_Z),
            )
    for z in [*range(490, 80, -20), 80, 70, 60, 50, 45, 40]:
        yield "hinunter", None, (x, y, float(z))
    for dx in (-SEITE, 0.0, SEITE):
        for dy in (-SEITE, 0.0, SEITE):
            yield "messen", None, (x + dx, y + dy, MESSEN_Z)


def koerper(v, t):
    b = fcl.BVHModel()
    b.beginModel(len(v), len(t))
    b.addSubModel(v, t)
    b.endModel()
    return b


def pruefen(auftrag):
    ordner, i, n = auftrag
    fest = zwischen(ordner, "fest.pkl", None)
    bewegt = [
        (g, name, v, koerper(v, t), (v.min(0) + v.max(0)) / 2.0)
        for g, name, v, t in zwischen(ordner, "bewegt.pkl", None)
    ]
    kisten = np.array([[v.min(0), v.max(0)] for _, v, _ in fest])
    objekte, eng = {}, {}
    for weg, dock, duese in list(stellungen())[i::n]:
        for gruppe, name, v, form, mitte in bewegt:
            dreh, schub = lage(gruppe, name, mitte, duese)
            w = v @ dreh.T + schub
            nah = np.all(kisten[:, 0] < w.max(0) + NAHE, axis=1)
            nah &= np.all(kisten[:, 1] > w.min(0) - NAHE, axis=1)
            for j in np.flatnonzero(nah):
                teil = fest[j][0]
                if dock is not None and "_T%d" % dock in teil:
                    continue  # das eigene Dock ist leer, sein Werkzeug hängt am Kopf
                if gruppe == "Wagen" and teil.startswith(FUEHRT):
                    continue
                if j not in objekte:
                    objekte[j] = fcl.CollisionObject(koerper(*fest[j][1:]))
                mm = fcl.distance(
                    fcl.CollisionObject(form, fcl.Transform(dreh, schub)),
                    objekte[j],
                )
                art = "Kopf und Arme" if gruppe != "Wagen" else "Wagen"
                neu = (round(max(0.0, mm), 1), name, teil)
                eng[weg, art] = min(eng.get((weg, art), (99.0,)), neu)
    return eng


def main():
    modell, steps, ordner = sys.argv[1:4]
    zwischen(ordner, "fest.pkl", lambda: feste_teile(modell))
    zwischen(ordner, "bewegt.pkl", lambda: bewegte_teile(steps))
    with multiprocessing.Pool(4) as pool:
        teile = pool.map(pruefen, [(ordner, i, 4) for i in range(4)])
    eng = collections.defaultdict(lambda: (NAHE, "", ""))
    for teil in teile:
        for schluessel, wert in teil.items():
            eng[schluessel] = min(eng[schluessel], wert)
    ergebnis = {
        "stellungen": len(list(stellungen())),
        "messplatz": [*SCHACHT, MESSEN_Z],
        "kleinster_abstand_mm": {
            weg: {
                art: list(eng[weg, art])
                if eng[weg, art][1]
                else "über %g" % NAHE
                for art in ("Kopf und Arme", "Wagen")
            }
            for weg in ("hinueber", "hinunter", "messen")
        },
    }
    print(json.dumps(ergebnis, ensure_ascii=False, indent=1))
    (HIER / "kollision_v24.json").write_text(
        json.dumps(ergebnis, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
