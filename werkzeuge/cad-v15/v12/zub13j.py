"""D5X-TC v13j - Zubehoer (Entwurf, CAD-Welt): Reinigungsstation mit 2 Duesenwischern, Abstreiflippe und Auffangbehaelter mit Lichtschranke; Kameragehaeuse fuer USB-Module 38 x 38; Lage der 3 Kameras und der Beleuchtung.
Masse der Kaufteile (Wischer-Pad, Kameraplatine) sind ANGENOMMEN und am Teil zu pruefen."""
import math
import numpy as np
import cadquery as cq
from .norm12 import loc, cyl, box
Y0 = -320.0                                             # Mitte der Station vor dem Bett (Tuerseite), Bettrand R 220 + Wandern 61 -> mind. 39 Luft
Z_TOP = 12.0                                            # Oberseite Halterplatte; Wischer bis z 22, Lippe bis z 24, Duese wischt auf z 20
PAD = (22.0, 15.0, 10.0)                                # Silikon-Wischer (Bambu X1 / P1, Nachbau): ANGENOMMEN 22 x 15 x 10
BIN = dict(x0=-118.0, x1=-32.0, y0=Y0 - 28.0, y1=Y0 + 28.0, z0=-200.0, z1=10.0, w=2.0)
def station():
    P = []; a = lambda n, s, c: P.append(dict(name=n, shape=s, col=c, alpha=1.0))
    a("Pfosten_Profil_40x40", box(-20, 20, Y0 - 20, Y0 + 20, -290, Z_TOP - 8), "#C9CDD2")
    pl = box(-126, 62, Y0 - 34, Y0 + 34, Z_TOP - 8, Z_TOP).cut(box(BIN["x0"] - 0.5, BIN["x1"] + 0.5, BIN["y0"] - 0.5, BIN["y1"] + 0.5, Z_TOP - 9, Z_TOP + 1))
    for xc in (4.0, 36.0):
        pl = pl.fuse(box(xc - 13.5, xc + 13.5, Y0 - 10, Y0 + 10, Z_TOP, Z_TOP + 4).cut(box(xc - PAD[0] / 2 - 0.2, xc + PAD[0] / 2 + 0.2, Y0 - PAD[1] / 2 - 0.2, Y0 + PAD[1] / 2 + 0.2, Z_TOP, Z_TOP + 5)))
    pl = pl.fuse(box(-30, -18, Y0 - 30, Y0 + 30, Z_TOP, Z_TOP + 6).cut(box(-26.6, -23.4, Y0 - 31, Y0 + 31, Z_TOP, Z_TOP + 7)))          # Klemmnut fuer die Lippe
    for ys in (BIN["y0"] - 7.0, BIN["y1"] + 1.0):                                                                                      # Sensorhalter (Lichtschranke) unter der Platte
        pl = pl.fuse(box(-81, -69, ys, ys + 6.0, Z_TOP - 26, Z_TOP - 8).cut(cyl((-75, ys - 1, Z_TOP - 18), (-75, ys + 7, Z_TOP - 18), 2.6)))
    pl = pl.fuse(box(-24, 24, Y0 - 24, Y0 + 24, Z_TOP - 30, Z_TOP - 8).cut(box(-20.2, 20.2, Y0 - 20.2, Y0 + 20.2, Z_TOP - 31, Z_TOP - 8)))  # Schuh auf dem Pfosten
    a("Halter_gedruckt", pl.clean(), "#F0A85A")
    for i, xc in enumerate((4.0, 36.0)): a(f"Wischer_{i + 1}", box(xc - PAD[0] / 2, xc + PAD[0] / 2, Y0 - PAD[1] / 2, Y0 + PAD[1] / 2, Z_TOP, Z_TOP + PAD[2]), "#7D8794")
    a("Abstreiflippe_Silikon", box(-26.5, -23.5, Y0 - 26, Y0 + 26, Z_TOP, Z_TOP + 12), "#C0392B")
    b = BIN; w = b["w"]; bn = box(b["x0"], b["x1"], b["y0"], b["y1"], b["z0"], b["z1"]).cut(box(b["x0"] + w, b["x1"] - w, b["y0"] + w, b["y1"] - w, b["z0"] + w, b["z1"] + 1))
    bn = bn.fuse(box(b["x0"] - 4, b["x1"] + 4, b["y0"] - 4, b["y1"] + 4, Z_TOP, Z_TOP + 2).cut(box(b["x0"] + w, b["x1"] - w, b["y0"] + w, b["y1"] - w, Z_TOP - 1, Z_TOP + 3)))
    bn = bn.cut(cyl((-75, b["y0"] - 1, Z_TOP - 18), (-75, b["y1"] + 1, Z_TOP - 18), 3.5))
    a("Auffangbehaelter", bn.clean(), "#5DADE2")
    for i, ys in enumerate((BIN["y0"] - 7.0, BIN["y1"] + 1.0)): a(f"Lichtschranke_{i + 1}", cyl((-75, ys + 0.5, Z_TOP - 18), (-75, ys + 5.5, Z_TOP - 18), 2.5), "#2E4053")
    a("Fuss_gedruckt", box(-35, 35, Y0 - 35, Y0 + 35, -290, -282).cut(box(-20.2, 20.2, Y0 - 20.2, Y0 + 20.2, -291, -281)), "#F0A85A")
    return P
def kamera(pos=(0.0, 0.0, 0.0), ziel=(0.0, 0.0, -1.0), up=(0, 0, 1.0), name="K"):
    """Kameragehaeuse (gedruckt, ASA / PA-CF): 48 x 48 x 24 mit runden Kanten, Blende, Kugelkopf-Fuss mit Schraube M4; Platine 38 x 38 auf 4 Einschmelzgewinden M2.  Optische Achse = lokales +z."""
    P = []; z = np.asarray(ziel, float); z /= np.linalg.norm(z); x = np.cross(np.asarray(up, float), z); x /= np.linalg.norm(x); y = np.cross(z, x); R = np.column_stack([x, y, z]); L = loc(R, pos)
    body = cq.Workplane("XY").box(48, 48, 24).edges("|Z").fillet(7.0).faces(">Z").edges().fillet(2.0).val().translate(cq.Vector(0, 0, -12.0))
    body = body.cut(cyl((0, 0, -22), (0, 0, 1), 8.2)).cut(cq.Workplane("XY").box(40, 40, 18).val().translate(cq.Vector(0, 0, -14.0)))
    hood = cyl((0, 0, 0), (0, 0, 9), 12.0).cut(cyl((0, 0, -1), (0, 0, 10), 9.5)).cut(box(-13, 13, -13, -2, 3, 10))
    P.append(dict(name=name + "_Gehaeuse", shape=body.fuse(hood).clean().moved(L), col="#2C3E50", alpha=1.0))
    P.append(dict(name=name + "_Platine", shape=box(-19, 19, -19, 19, -17.6, -16.0).fuse(cyl((0, 0, -16), (0, 0, -2), 7.0)).moved(L), col="#1E8449", alpha=1.0))
    P.append(dict(name=name + "_Deckel", shape=cq.Workplane("XY").box(48, 48, 3).edges("|Z").fillet(7.0).val().translate(cq.Vector(0, 0, -25.5)).moved(L), col="#F0A85A", alpha=1.0))
    arm = box(-6, 6, 24, 40, -18, -6).fuse(cyl((-6, 40, -12), (6, 40, -12), 6.0)).fuse(box(-9, 9, 40, 46, -30, 6).fuse(box(-9, 9, 46, 52, -40, 16)))
    P.append(dict(name=name + "_Fuss", shape=arm.clean().moved(L), col="#F0A85A", alpha=1.0))
    return P
KAM = {"K1": ((-312.0, 180.0, 1060.0), "hinten links oben, zwischen Turm C und A: Übersicht Bett + Docks"), "K2": ((312.0, 180.0, 1060.0), "hinten rechts oben, zwischen Turm B und C: Übersicht Bett + Docks"),
       "K3": ((430.0, -380.0, 300.0), "vorn rechts in der Ecke, 300 über dem Bett: Düse und erste Schichten von der Seite")}
def kameras():
    P = []
    for nm, (p, _) in KAM.items(): P += kamera(np.array(p), np.array([0.0, 0.0, 60.0]) - np.array(p), name=nm)
    return P
