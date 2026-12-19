"""D5X-TC v12 - Kreuzgelenk der Delta-Arme (Option C der Gelenkstudie, Stand 01.12.): Koerper und Lage.
Gelenk-System der Grundgabel: Ursprung = Gelenkmitte, x = feste Achse 2, z = Mittelachse a (zeigt zum Arm).  System der Armgabel: z = Armrichtung, y = Achse 1 des Kreuzes.
Aufbau wie ein Kardan-Kreuz: Kreuzstueck aus einem Stueck mit 4 Zapfen D 4, Lager MR74-2Z von aussen in den Wangen (gefuegt mit Loctite 648).  Der Arm dreht in sich:
Armgabel mit Lagergehaeuse (2 x 685-2Z, Sicherungsring DIN 472-11), Armzapfen mit Klebezapfen D 8 fuer das CFK-Rohr 10 x 8.
Am Wagen: Grundgabel mit Zentrierzapfen D 7 und M4 (Schraube von hinten durch den Wagen), Stift D 2 gegen Verdrehen.
Am Kopf: Gabelfuss (Wangen + Fuss 3 dick auf der CFK-Platte, 2 x M3 von unten) - fuer jedes der 6 Gelenke eigene Geometrie (3 Formen + Spiegelbilder)."""
import os, json, math
import numpy as np
import cadquery as cq
from .norm12 import loc, box, cyl, prism, cut, fuse
CE = 13.0          # Gelenkmitte ueber der Anlageflaeche der Grundgabel (Wagen)
ZT = 17.5          # Armgabel: Bruecke z 14 ... 17,5, Gehaeuse ab 17,5
Z_END = 34.0       # Gelenkmitte -> Rohranfang
T_FOOT = 3.0       # Fussdicke des Gabelfusses auf der Kopfplatte
_c = {}
JS = os.path.join(os.path.dirname(__file__), "out", "kraft12.json")
def axes():
    if "W" not in _c: _c["W"] = json.load(open(JS))["C_kreuzgelenk"]
    return _c["W"]
def ring(d, D, B, c=(0, 0, 0), ax=(0, 0, 1)):
    a = np.asarray(ax, float); c = np.asarray(c, float); return cyl(c - a * B / 2, c + a * B / 2, D / 2).cut(cyl(c - a * (B / 2 + 1), c + a * (B / 2 + 1), d / 2))
def frames(a, w, u):
    """Grundgabel (z = a, x = w), Kreuz, Armgabel fuer die Armrichtung u.  -> (R_base, R_cross, R_fork, alpha, beta) in Grad."""
    a = a / np.linalg.norm(a); w = w - (w @ a) * a; w = w / np.linalg.norm(w); v = np.cross(a, w); al = math.atan2(u @ v, u @ a); zc = a * math.cos(al) + v * math.sin(al); yc = np.cross(zc, w)
    be = math.asin(max(-1.0, min(1.0, float(u @ w)))); return np.column_stack([w, v, a]), np.column_stack([w, yc, zc]), np.column_stack([np.cross(yc, u), yc, u]), math.degrees(al), math.degrees(be)
def _cheeks(zlow):
    f = None
    for s in (-1, 1):
        ch = box(min(s * 6, s * 9), max(s * 6, s * 9), -3.0, 3.0, zlow, 0.0).fuse(cyl((s * 6, 0, 0), (s * 9, 0, 0), 4.2)); f = ch if f is None else f.fuse(ch)
    return f
def grundgabel():
    """Grundgabel am Wagen (7075): 2 Wangen 3 mit Lagersitz D 7 H7, Bruecke 2,4, Zentrierzapfen D 7 h7 x 5 mit M4 x 7, Bohrung D 2 fuer den Stift (Lage der Achse 2)."""
    if "gg" not in _c:
        f = _cheeks(-CE).fuse(box(-9, 9, -4.2, 4.2, -CE, -CE + 2.4)).fuse(cyl((0, 0, -CE - 5.0), (0, 0, -CE), 3.5)).clean()
        _c["gg"] = cut(f, cyl((-9.5, 0, 0), (9.5, 0, 0), 3.5), cyl((0, 0, -CE - 5.5), (0, 0, -CE + 2.0), 1.65), cyl((-7.0, 0, -CE - 0.5), (-7.0, 0, -CE + 2.0), 1.0))
    return _c["gg"]
def kreuz():
    """Kreuzstueck (42CrMo4 verguetet): Mitte 11 x 8 x 7, 4 Zapfen D 4 h6 mit Bund D 5 (Anlage der Lagerinnenringe)."""
    if "kr" not in _c:
        _c["kr"] = fuse(box(-5.5, 5.5, -4.0, 4.0, -3.5, 3.5), cyl((-6.2, 0, 0), (6.2, 0, 0), 2.5), cyl((-8.9, 0, 0), (8.9, 0, 0), 2.0), cyl((0, -4.7, 0), (0, 4.7, 0), 2.5), cyl((0, -7.4, 0), (0, 7.4, 0), 2.0)).clean()
    return _c["kr"]
def armgabel():
    """Armgabel (7075): 2 Wangen 3 mit Lagersitz D 7 H7, Bruecke, Lagergehaeuse D 14 x 14,5 mit Bohrung 11 H7 x 13,5 und Nut fuer Sicherungsring DIN 472-11; Durchgang D 6,4 fuer Schraube + Scheibe."""
    if "ag" not in _c:
        f = None
        for s in (-1, 1):
            ch = box(-3.0, 3.0, min(s * 4.5, s * 7.5), max(s * 4.5, s * 7.5), 0.0, ZT).fuse(cyl((0, s * 4.5, 0), (0, s * 7.5, 0), 4.2)); f = ch if f is None else f.fuse(ch)
        f = f.fuse(box(-4.5, 4.5, -7.5, 7.5, 14.0, ZT)).fuse(cyl((0, 0, ZT), (0, 0, 32.0), 7.0)).clean()
        _c["ag"] = cut(f, cyl((0, -8.0, 0), (0, 8.0, 0), 3.5), cyl((0, 0, 18.5), (0, 0, 32.1), 5.5), cyl((0, 0, 13.9), (0, 0, 18.6), 3.2), ring(11.0, 11.6, 1.1, (0, 0, 31.05)))
    return _c["ag"]
def armzapfen():
    """Armzapfen (1.4305): Lagersitz D 5 h6 x 12, Bund D 6,5, Flansch D 10 x 1,4 (Rohranschlag), Klebezapfen D 8 x 10 mit Rillen, M3 x 6 im Lagerende.  System der Armgabel."""
    if "az" not in _c:
        f = fuse(cyl((0, 0, 18.5), (0, 0, 30.5), 2.5), cyl((0, 0, 30.5), (0, 0, 32.6), 3.25), cyl((0, 0, 32.6), (0, 0, Z_END), 5.0), cyl((0, 0, Z_END), (0, 0, Z_END + 10.0), 4.0))
        _c["az"] = f.cut(cyl((0, 0, 18.4), (0, 0, 25.5), 1.25))
    return _c["az"]
def tube(L):
    if ("tu", L) not in _c: _c[("tu", L)] = cyl((0, 0, 0), (0, 0, L), 5.0).cut(cyl((0, 0, -1), (0, 0, L + 1), 4.0))
    return _c[("tu", L)]
def gabelfuss(c, a, w, zpt, lug=11.5):
    """Gabelfuss am Kopf (7075), im Kopf-System: Wangen wie die Grundgabel, entlang -a bis auf die Platte (Oberkante zpt) verlaengert, Fuss T_FOOT dick mit 2 Laschen (M3 von unten).
    c = Gelenkmitte, a = Mittelachse, w = Achse 2.  -> (Koerper, [Schraubenpunkte auf der Plattenoberseite])"""
    Rb = frames(np.asarray(a, float), np.asarray(w, float), np.asarray(a, float))[0]; c = np.asarray(c, float); az = Rb[:, 2]
    ch = _cheeks(-45.0).moved(loc(Rb, c)).cut(box(c[0] - 80, c[0] + 80, c[1] - 80, c[1] + 80, zpt - 80, zpt))
    pts = []
    for sx in (-9.0, -6.0, 6.0, 9.0):
        for sy in (-3.0, 3.0):
            q0 = c + Rb @ np.array([sx, sy, 0.0]); t = (zpt - q0[2]) / az[2]; pts.append((q0 + az * t)[:2])
    pts = np.array(pts); m = pts.mean(0); e = Rb[:2, 0] / np.linalg.norm(Rb[:2, 0]); scr = [m + e * lug, m - e * lug]
    from .frame12 import hull2
    ang = np.linspace(0, 2 * math.pi, 16, endpoint=False); cloud = [p + 2.5 * np.array([math.cos(t), math.sin(t)]) for p in pts for t in ang] + [p + 4.5 * np.array([math.cos(t), math.sin(t)]) for p in scr for t in ang]
    pad = prism([tuple(p) for p in hull2(np.array(cloud))], zpt, zpt + T_FOOT)
    f = pad.fuse(ch).clean().cut(cyl(c - Rb[:, 0] * 9.5, c + Rb[:, 0] * 9.5, 3.5))
    for p in scr: f = f.cut(cyl((p[0], p[1], zpt - 1), (p[0], p[1], zpt + T_FOOT + 1), 1.25))
    return f, [np.array([p[0], p[1], zpt]) for p in scr]
BEZ = dict(
    gg=dict(bez="Grundgabel des Arm-Kreuzgelenks (Wagen)", mat="EN AW-7075 T6, gefraest", dim="18 x 8,4 x 17,2 + Zapfen D 7 h7 x 5; 2 x D 7 H7; M4 x 7; D 2 fuer Stift"),
    kr=dict(bez="Kreuzstueck des Arm-Kreuzgelenks, 4 Zapfen D 4 h6", mat="42CrMo4 verguetet, gedreht / gefraest, Zapfen geschliffen", dim="Mitte 11 x 8 x 7; Zapfen 17,8 / 14,8 ueber alles; Bund D 5"),
    ag=dict(bez="Armgabel mit Lagergehaeuse D 14", mat="EN AW-7075 T6, gefraest / gedreht", dim="15 x 14 x 36,2; 2 x D 7 H7; Bohrung 11 H7 x 13,5, Nut 11,6 x 1,1"),
    az=dict(bez="Armzapfen D 5 h6 mit Klebezapfen D 8", mat="1.4305, gedreht", dim="D 10 x 25,5; M3 x 6; Klebezapfen mit 3 Rillen 0,2 (Epoxid)"),
    mr74=dict(bez="Rillenkugellager MR74-2Z (4 x 7 x 2,5), in die Wange gefuegt (Loctite 648)", norm="MR74-2Z", mat="Waelzlagerstahl", src="Normmass modelliert"),
    b685=dict(bez="Rillenkugellager 685-2Z (5 x 11 x 5), Drehlager des Arms", norm="DIN 625 685-2Z", mat="Waelzlagerstahl", src="Normmass modelliert"),
    dra=dict(bez="Distanzring 11 / 9,6 x 2 (zwischen den Aussenringen)", mat="1.4305, gedreht", dim="planparallel 0,02"),
    dri=dict(bez="Distanzring 6,6 / 5 x 2 (zwischen den Innenringen)", mat="1.4305, gedreht", dim="planparallel 0,02"),
    sr11=dict(bez="Sicherungsring fuer Bohrung 11 x 1", norm="DIN 472 11x1", mat="Federstahl", src="Normmass modelliert"))
def place(A, nm, grp, c, Rk, Rf, ex_hint):
    """Kreuz, Armgabel, Armzapfen, Lager, Ringe, Schraube eines Gelenks in die Baugruppe A setzen (c = Gelenkmitte Welt, Rk / Rf = Lage Kreuz / Armgabel)."""
    u = Rf[:, 2]
    A.add(f"Kreuzstueck_{nm}", grp, kreuz(), Rk, c, col="steel", key="akr", **BEZ["kr"])
    A.add(f"Armgabel_{nm}", grp, armgabel(), Rf, c, col="cnc", key="aag", **BEZ["ag"])
    A.add(f"Armzapfen_{nm}", grp, armzapfen(), Rf, c, col="steel", key="aaz", **BEZ["az"])
    for sg in (-1, 1):
        A.at(f"Lager_MR74_{nm}_x{sg}", grp, ring(4.0, 7.0, 2.5), c + sg * 7.45 * Rk[:, 0], Rk[:, 0], u, col="rail", key="mr74", **BEZ["mr74"])
        A.at(f"Lager_MR74_{nm}_y{sg}", grp, ring(4.0, 7.0, 2.5), c + sg * 5.95 * Rk[:, 1], Rk[:, 1], u, col="rail", key="mr74", **BEZ["mr74"])
    for k, z in enumerate((21.0, 28.0)): A.at(f"Lager_685_{nm}_{k}", grp, ring(5.0, 11.0, 5.0), c + z * u, u, Rf[:, 0], col="rail", key="b685", **BEZ["b685"])
    A.at(f"Distanzring_aussen_{nm}", grp, ring(9.6, 11.0, 2.0), c + 24.5 * u, u, Rf[:, 0], col="steel", key="adra", **BEZ["dra"])
    A.at(f"Distanzring_innen_{nm}", grp, ring(5.0, 6.6, 2.0), c + 24.5 * u, u, Rf[:, 0], col="steel", key="adri", **BEZ["dri"])
    A.at(f"Sicherungsring_11_{nm}", grp, ring(9.2, 11.6, 1.0), c + 31.05 * u, u, Rf[:, 0], col="steel", key="asr11", **BEZ["sr11"])
    A.screw(f"Schraube_Armzapfen_{nm}", "M3", 6, c + 18.5 * u, -u, "iso7380_1", grp=grp)
