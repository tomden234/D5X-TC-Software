"""D5X-TC v12 - Normteile und Halbzeuge.
Hersteller-STEP (norm/): Bosch Rexroth 40x40L / 40x80L (Querschnitt aus dem Original, auf Laenge extrudiert), Winkel 40x40 mit Befestigungssatz,
Hiwin MGNR15 (Querschnitt aus dem Original, Bohrbild nach Katalog) und MGN15H.  Schrauben / Muttern / Scheiben: cq_warehouse (ISO-Masse).
Alles andere (NEMA 17, GT2, Lenkrolle, Nutenstein) nach Norm- / Datenblattmass modelliert - in der Stueckliste als solches gekennzeichnet.
Lokale Systeme: Profil / Schiene laengs +z ab z = 0; Schraube: Kopfauflage z = 0, Schaft nach -z."""
import math, os
import numpy as np
import cadquery as cq
from OCP.gp import gp_Trsf
from OCP.TopLoc import TopLoc_Location

NORM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "norm")
_c = {}

def loc(R=None, t=(0, 0, 0)):
    R = np.eye(3) if R is None else np.asarray(R, float); tr = gp_Trsf()
    tr.SetValues(R[0, 0], R[0, 1], R[0, 2], float(t[0]), R[1, 0], R[1, 1], R[1, 2], float(t[1]), R[2, 0], R[2, 1], R[2, 2], float(t[2]))
    return cq.Location(TopLoc_Location(tr))
def frame(o, ez, ex):
    """Lage: lokaler Ursprung -> o, lokales z -> ez, lokales x -> ex (wird orthogonalisiert).  -> (R, t)"""
    ez = np.asarray(ez, float); ez = ez / np.linalg.norm(ez); ex = np.asarray(ex, float); ex = ex - ez * (ex @ ez); ex = ex / np.linalg.norm(ex)
    return np.column_stack([ex, np.cross(ez, ex), ez]), np.asarray(o, float)
def box(x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, cq.Vector(x0, y0, z0))
def cyl(p0, p1, r):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); v = p1 - p0; L = np.linalg.norm(v)
    return cq.Solid.makeCylinder(r, L, cq.Vector(*p0), cq.Vector(*(v / L)))
def prism(poly, z0, z1): return cq.Workplane("XY").polyline([tuple(map(float, p)) for p in poly]).close().extrude(z1 - z0).translate((0, 0, z0)).val()
def cut(s, *tools):
    for t in tools: s = s.cut(t)
    return s
def fuse(s, *tools):
    for t in tools: s = s.fuse(t)
    return s.clean()

def _imp(fn):
    if fn not in _c: _c[fn] = cq.importers.importStep(os.path.join(NORM, fn))
    return _c[fn]
RV = np.array([[0, 1.0, 0], [0, 0, 1.0], [1.0, 0, 0]])        # Bosch-STEP (Achse x, 80 entlang y) -> lokal (Achse z, 80 entlang x)
PROF = {"40x40L": ("bosch_3842993120_40x40L_L1000_hoch.step", "3 842 993 120", 1.5), "40x80L": ("bosch_3842993130_40x80L_L1000_hoch.step", "3 842 993 130", 2.6)}
NX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "norm_x")      # Ersatz: Normteile als lokale Prototypen aus den STEP v12 (01.12.), wenn norm/ fehlt
def _nx(nm): return cq.Shape.importBrep(os.path.join(NX, nm + ".brep"))
def _have(fn): return os.path.exists(os.path.join(NORM, fn))
def _section(kind):
    k = ("sec", kind)
    if k not in _c and not _have(PROF[kind][0]):
        s = _nx("Turm_C" if kind == "40x80L" else "Pfosten_VR")
        _c[k] = max([f for f in s.Faces() if f.geomType() == "PLANE" and abs(f.Center().z) < 1e-6 and f.BoundingBox().zlen < 1e-6], key=lambda q: q.Area())
    if k not in _c:
        s = _imp(PROF[kind][0]).val()
        f = [f for f in s.Faces() if f.geomType() == "PLANE" and abs(f.Center().x) < 1e-6 and f.BoundingBox().xlen < 1e-6]
        _c[k] = max(f, key=lambda q: q.Area()).moved(loc(RV))
    return _c[k]
def profile(kind, L, m0=0.0, m1=0.0):
    """Bosch-Strebenprofil, Laenge L (Mittellinie) laengs +z.  m0 / m1: Gehrung in Grad um die lokale x-Achse am Anfang / Ende
    (Schnittebene durch den Mittelpunkt, Normale (0, sin m, cos m))."""
    k = ("prof", kind, round(L, 3), m0, m1)
    if k not in _c:
        ext = 45.0 if (m0 or m1) else 0.0
        s = cq.Solid.extrudeLinear(_section(kind), cq.Vector(0, 0, L + 2 * ext)).moved(loc(t=(0, 0, -ext)))
        for z, m, sg in ((0.0, m0, -1.0), (L, m1, 1.0)):
            if ext: s = s.cut(box(-100, 100, -100, 100, 0, sg * 200).moved(loc(np.array([[1, 0, 0], [0, math.cos(math.radians(m)), math.sin(math.radians(m))], [0, -math.sin(math.radians(m)), math.cos(math.radians(m))]]), (0, 0, z))))
        _c[k] = s
    return _c[k]

RH2 = np.array([[-1.0, 0, 0], [0, 0, 1.0], [0, 1.0, 0]])     # Hiwin-STEP (Schiene laengs y, Hoehe z) -> lokal (laengs z, Hoehe y), Drehung ohne Spiegelung
def rail(L, e=15.0):
    """Hiwin MGNR15: Querschnitt aus dem Hersteller-STEP, Bohrbild nach Katalog (Teilung 40, d 3,5, Senkung 6 x 4,5).  Lokal: laengs +z,
    Montageflaeche in der Ebene y = 0, Schiene nach +y (Hoehe 10), Breite x +-7,5."""
    k = ("rail", L, e)
    if k not in _c and not _have("hiwin_MGNR15_L1000.step"):
        f = max([f for f in _nx("Schiene_C1").Faces() if f.geomType() == "PLANE" and abs(f.Center().z) < 1e-6 and f.BoundingBox().zlen < 1e-6], key=lambda q: q.Area())
        r = cq.Solid.extrudeLinear(f, cq.Vector(0, 0, L))
        for i in range(int(round((L - 2 * e) / 40.0)) + 1):
            z = e + 40.0 * i; r = r.cut(cyl((0, -1, z), (0, 11, z), 1.75)).cut(cyl((0, 5.5, z), (0, 11, z), 3.0))
        _c[k] = r
    if k not in _c:
        s = _imp("hiwin_MGNR15_L1000.step").val()
        f = [f for f in s.Faces() if f.geomType() == "PLANE" and abs(f.Center().y) < 1e-6 and f.BoundingBox().ylen < 1e-6]
        f = max(f, key=lambda q: q.Area())                    # Stirnflaeche bei y = 0 (x +-7,5, z 0..10)
        r = cq.Solid.extrudeLinear(f, cq.Vector(0, L, 0))
        n = int(round((L - 2 * e) / 40.0)) + 1
        for i in range(n):
            y = e + 40.0 * i; r = r.cut(cyl((0, y, -1), (0, y, 11), 1.75)).cut(cyl((0, y, 5.5), (0, y, 11), 3.0))
        _c[k] = r.moved(loc(RH2))            # (x, y, z) -> (-x, z, y): laengs z, Hoehe y
    return _c[k]
def rail_holes(L, e=15.0): return [e + 40.0 * i for i in range(int(round((L - 2 * e) / 40.0)) + 1)]
def block():
    """Hiwin MGN15H (Hersteller-STEP).  Lokal: Schienenachse z, Mitte des Wagens im Ursprung (z), Montageflaeche der Schiene y = 0,
    Anschraubflaeche des Wagens y = 16; Gewinde 4 x M3 bei x +-12,5 / z +-12,5."""
    if "block" not in _c and not _have("hiwin_MGN15H_Z0.step"): _c["block"] = _nx("Fuehrungswagen_Bett_A_-25")
    if "block" not in _c:
        s = _imp("hiwin_MGN15H_Z0.step").val()
        _c["block"] = s.moved(loc(RH2, (0, 0, -29.0)))
    return _c["block"]
def winkel():
    """Bosch Winkel 40x40 mit Befestigungssatz 3 842 529 383 (Hersteller-STEP: Winkel + 2 Hammerschrauben M8 + 2 Bundmuttern).
    Ecke im Ursprung; Schenkel 1 liegt auf der Ebene z = 0 und laeuft nach -y (Schraube bei y -25), Schenkel 2 auf der Ebene y = 0 nach +z (Schraube bei z 25)."""
    if "winkel" not in _c and not _have("bosch_3842529383_Winkel40x40_Set.step"): _c["winkel"] = _nx("Winkel_Grundrahmen_vorn_L_oben")
    if "winkel" not in _c: _c["winkel"] = cq.Compound.makeCompound(_imp("bosch_3842529383_Winkel40x40_Set.step").solids().vals())
    return _c["winkel"]

_D = {"M2": 2.0, "M2.5": 2.5, "M3": 3.0, "M4": 4.0, "M5": 5.0, "M6": 6.0, "M8": 8.0, "M12": 12.0}
_HD = {"iso4762": {"M2": (3.8, 2.0), "M2.5": (4.5, 2.5), "M3": (5.5, 3.0), "M4": (7.0, 4.0), "M5": (8.5, 5.0), "M6": (10.0, 6.0), "M8": (13.0, 8.0), "M12": (18.0, 12.0)},
       "iso7380_1": {"M3": (5.7, 1.65), "M4": (7.6, 2.2), "M5": (9.5, 2.75), "M6": (10.5, 3.3), "M8": (14.0, 4.4), "M12": (21.0, 6.6)},
       "iso10642": {"M3": (6.72, 1.86), "M4": (8.96, 2.48), "M5": (11.2, 3.1), "M6": (13.44, 3.72), "M8": (17.92, 4.96), "M12": (26.88, 7.44)}}
_NUT = {"M2": (4.0, 1.6), "M2.5": (5.0, 2.0), "M3": (5.5, 2.4), "M4": (7.0, 3.2), "M5": (8.0, 4.7), "M6": (10.0, 5.2), "M8": (13.0, 6.8), "M12": (18.0, 10.8)}
def _screw_simple(size, length, typ):
    """Ersatz ohne cq_warehouse: Schraube nach ISO-Massen vereinfacht (ohne Gewinde, Innensechskant als Bohrung).  Lokal wie cq_warehouse: Kopfauflage z 0, Schaft nach -z."""
    d = _D[size]; dk, k = _HD[typ][size]
    if typ == "iso10642": return fuse(cq.Solid.makeCone(d / 2, dk / 2, k, cq.Vector(0, 0, -k), cq.Vector(0, 0, 1)), cyl((0, 0, -length), (0, 0, -k + 0.01), d / 2))
    h = fuse(cyl((0, 0, 0), (0, 0, k), dk / 2), cyl((0, 0, -length), (0, 0, 0.01), d / 2))
    return h.cut(cyl((0, 0, k * 0.45), (0, 0, k + 1), d * 0.42))
def screw(size, length, typ="iso4762"):
    try:
        from cq_warehouse.fastener import SocketHeadCapScrew
    except ImportError:
        k = ("scr", size, length, typ)
        if k not in _c: _c[k] = _screw_simple(size, length, typ)
        return _c[k]
    from cq_warehouse.fastener import SocketHeadCapScrew, CounterSunkScrew, ButtonHeadScrew
    k = ("scr", size, length, typ)
    if k not in _c:
        cls = dict(iso4762=SocketHeadCapScrew, iso10642=CounterSunkScrew, iso7380_1=ButtonHeadScrew)[typ]
        P = {"M2": "M2-0.4", "M2.5": "M2.5-0.45", "M3": "M3-0.5", "M4": "M4-0.7", "M5": "M5-0.8", "M6": "M6-1", "M8": "M8-1.25", "M12": "M12-1.75"}[size]
        _c[k] = cq.Compound.makeCompound(cls(size=P, length=length, fastener_type=typ, simple=True).Solids())
    return _c[k]
def nut(size, typ="iso4032"):
    try:
        from cq_warehouse.fastener import HexNut
    except ImportError:
        k = ("nut", size, typ)
        if k not in _c:
            sw, m = _NUT[size]; _c[k] = cq.Workplane("XY").polygon(6, sw / math.cos(math.pi / 6)).extrude(m).val().cut(cyl((0, 0, -1), (0, 0, m + 1), _D[size] / 2))
        return _c[k]
    from cq_warehouse.fastener import HexNut
    k = ("nut", size, typ)
    if k not in _c:
        P = {"M2": "M2-0.4", "M2.5": "M2.5-0.45", "M3": "M3-0.5", "M4": "M4-0.7", "M5": "M5-0.8", "M6": "M6-1", "M8": "M8-1.25", "M12": "M12-1.75"}[size]
        _c[k] = cq.Compound.makeCompound(HexNut(size=P, fastener_type=typ, simple=True).Solids())
    return _c[k]
WASH = {"M2": (2.2, 5.0, 0.3), "M2.5": (2.7, 6.0, 0.5), "M3": (3.2, 7.0, 0.5), "M4": (4.3, 9.0, 0.8), "M5": (5.3, 10.0, 1.0), "M6": (6.4, 12.0, 1.6), "M8": (8.4, 16.0, 1.6), "M12": (13.0, 24.0, 2.5)}
def washer(size):
    """Scheibe ISO 7089 (d1, d2, h).  Lokal: Auflage z = 0, Scheibe nach +z."""
    k = ("wsh", size)
    if k not in _c: d1, d2, h = WASH[size]; _c[k] = cyl((0, 0, 0), (0, 0, h), d2 / 2).cut(cyl((0, 0, -1), (0, 0, h + 1), d1 / 2))
    return _c[k]
WASH_T = {k: v[2] for k, v in WASH.items()}
def tnut(size="M8"):
    """Nutenstein Nut 10 (Bosch-Mass: Kopf 19 x 13,5 x 4,5 hinter den Nutflanken, Hals 9,8 breit) - nach Katalogmass modelliert.
    Lokal: Profilaussenflaeche z = 0, Nutenstein darunter (z < 0), Gewindeachse z."""
    k = ("tnut", size)
    if k not in _c:
        d = {"M8": 8.0, "M6": 6.0, "M5": 5.0, "M4": 4.0}[size]
        s = box(-9.5, 9.5, -6.75, 6.75, -10.5, -6.0).fuse(box(-9.5, 9.5, -4.9, 4.9, -6.0, -3.5)).clean().cut(cyl((0, 0, -11), (0, 0, 0), d / 2 * 0.85))
        _c[k] = s
    return _c[k]
def nema17(length=48.0, shaft=35.0):
    """Schrittmotor NEMA 17 (42,3 x 42,3 x 48, Zentrierbund 22 x 2, 4 x M3 auf 31 x 31) mit langer Welle 5 x 35 - nach Datenblattmassen modelliert.
    Lokal: Flanschflaeche z = 0, Welle nach +z, Gehaeuse nach -z."""
    k = ("nema", length, shaft)
    if k not in _c:
        b = cq.Workplane("XY").rect(42.3, 42.3).extrude(-length).edges("|Z").chamfer(4.5).val()
        b = b.fuse(cyl((0, 0, 0), (0, 0, 2.0), 11.0)).fuse(cyl((0, 0, 0), (0, 0, shaft), 2.5)).clean()
        for sx in (-1, 1):
            for sy in (-1, 1): b = b.cut(cyl((sx * 15.5, sy * 15.5, -4.5), (sx * 15.5, sy * 15.5, 0.1), 1.25))
        _c[k] = b.fuse(box(-8, 8, -27.0, -21.0, -length, -length + 10.0)).clean()          # Stecker JST-PH
    return _c[k]
def bearing(d=5.0, D=10.0, B=4.0):
    """Rillenkugellager (Standard MR105-2Z: 5 x 10 x 4) - nach Normmass.  Achse z, z 0 ... B."""
    k = ("brg", d, D, B)
    if k not in _c: _c[k] = cyl((0, 0, 0), (0, 0, B), D / 2).cut(cyl((0, 0, -1), (0, 0, B + 1), d / 2))
    return _c[k]
def pin(d=5.0, L=22.0):
    """Zylinderstift ISO 8734 (gehaertet), Achse z, z 0 ... L."""
    k = ("pin", d, L)
    if k not in _c: _c[k] = cyl((0, 0, 0), (0, 0, L), d / 2)
    return _c[k]
def pulley20():
    """Zahnriemenscheibe GT2 20 Zaehne, Bohrung 5, fuer Riemen 9 mm (Teilkreis 12,73, Bordscheiben 16) - nach Massbild modelliert.
    Lokal: Achse z; Nabe z 0..7,5, Bord 7,5..8,5, Zaehne 8,5..19, Bord 19..20 (Riemenmitte z 13,75)."""
    if "pul" not in _c:
        s = fuse(cyl((0, 0, 0), (0, 0, 8.5), 8.0), cyl((0, 0, 8.5), (0, 0, 19.0), 6.11), cyl((0, 0, 19.0), (0, 0, 20.0), 8.0))
        for i in range(20):
            a = 2 * math.pi * i / 20.0; s = s.cut(cyl((6.2 * math.cos(a), 6.2 * math.sin(a), 8.5), (6.2 * math.cos(a), 6.2 * math.sin(a), 19.0), 0.6))
        s = s.cut(cyl((0, 0, -1), (0, 0, 21), 2.5)).cut(cyl((0, 0, 3.75), (9, 0, 3.75), 1.25)).cut(cyl((0, 0, 3.75), (0, 9, 3.75), 1.25))
        _c["pul"] = s
    return _c["pul"]
def pulley_at3():
    """Zahnriemenscheibe AT3 mit 22 Zaehnen fuer Riemen 10 mm (Teilkreis 21,01, Kopfkreis 20,5, 2 Bordscheiben D 25), Bohrung 5 H7, Nabe D 16 mit 2 x M4 - nach Massbild modelliert, Zahnluecken nicht dargestellt.
    Lokal: Achse z; Nabe z 0..7, Bord 7..8,2, Zaehne 8,2..19,3, Bord 19,3..20,5 (Riemenmitte z 13,75)."""
    if "pat3" not in _c:
        s = fuse(cyl((0, 0, 0), (0, 0, 7.0), 8.0), cyl((0, 0, 7.0), (0, 0, 8.2), 12.5), cyl((0, 0, 8.2), (0, 0, 19.3), 10.25), cyl((0, 0, 19.3), (0, 0, 20.5), 12.5))
        _c["pat3"] = cut(s, cyl((0, 0, -1), (0, 0, 21.5), 2.5), cyl((0, 8.5, 3.5), (0, 2.0, 3.5), 1.65), cyl((8.5, 0, 3.5), (2.0, 0, 3.5), 1.65))
    return _c["pat3"]
def idler_at3():
    """Umlenkrolle: Zahnscheibe AT3 mit 22 Zaehnen (wie die Antriebsscheibe, ohne Nabe), 2 Kugellager MR105 eingepresst, Bohrung 5, Riemen 10 mm (Breite 14, Bord D 25).  Achse z, Mitte im Ursprung."""
    if "iat3" not in _c:
        s = fuse(cyl((0, 0, -7), (0, 0, -5.8), 12.5), cyl((0, 0, -5.8), (0, 0, 5.8), 10.25), cyl((0, 0, 5.8), (0, 0, 7), 12.5))
        _c["iat3"] = s.cut(cyl((0, 0, -8), (0, 0, 8), 2.5))
    return _c["iat3"]
def idler20():
    """Umlenkrolle GT2 20 Zaehne mit 2 Kugellagern, Bohrung 5, Riemen 9 mm (Breite 14, Bord 18) - nach Massbild modelliert.  Achse z, Mitte im Ursprung."""
    if "idl" not in _c:
        s = fuse(cyl((0, 0, -7), (0, 0, -6), 9.0), cyl((0, 0, -6), (0, 0, 6), 6.11), cyl((0, 0, 6), (0, 0, 7), 9.0))
        _c["idl"] = s.cut(cyl((0, 0, -8), (0, 0, 8), 2.5))
    return _c["idl"]
def caster():
    """Lenkrolle 50 mit Feststeller und Gewindezapfen M12 x 20, Bauhoehe 65 - nach Massbild modelliert.  Lokal: Anschraubflaeche z = 0, Rolle nach -z."""
    if "cast" not in _c:
        s = fuse(cyl((0, 0, 0), (0, 0, 18.0), 5.9), cyl((0, 0, -12.0), (0, 0, 0), 21.0), box(-15, 15, -3, 30, -42, -12), cyl((-11, 20, -40), (11, 20, -40), 25.0))
        _c["cast"] = s
    return _c["cast"]
def belt_loop(c, r=6.365, w=9.0, t=1.38):
    """Zahnriemen GT2-9 als geschlossene Schleife um zwei Scheiben im Achsabstand c (lokal: Scheiben bei z = 0 und z = c, Achsen laengs y, Riemen in der x-z-Ebene)."""
    k = ("belt", round(c, 2), r, w, t)
    if k not in _c:
        o = cq.Workplane("XZ").moveTo(-r - t, 0).lineTo(-r - t, c).threePointArc((0, c + r + t), (r + t, c)).lineTo(r + t, 0).threePointArc((0, -r - t), (-r - t, 0)).close()
        i = cq.Workplane("XZ").moveTo(-r, 0).lineTo(-r, c).threePointArc((0, c + r), (r, c)).lineTo(r, 0).threePointArc((0, -r), (-r, 0)).close()
        _c[k] = o.extrude(w / 2, both=True).cut(i.extrude(w / 2 + 1, both=True)).val()
    return _c[k]
