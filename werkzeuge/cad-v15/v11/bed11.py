"""D5X-TC v11 - Baugruppe 4a: Bett mit 3-PRS-Kippantrieb.   D5X_VAR=v11 python3 -m v11.bed11 [--step] [pose]
3 Bettschlitten auf den Turmschienen (je 2 x MGN15H), Kugelgewindetrieb SFU1204 mit Festlager FK10 auf der Bodenplatte und Bremsmotor darunter,
Strebe 60 (Drehgelenk am Schlitten, Winkelgelenk DIN 71802 am Bettstern), Bettstern mit 3 Kugelboecken, Infinity Bed als Huellkoerper (Annahme)."""
import math, os, sys
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
import cadquery as cq
from v7 import cad7 as C7
from . import norm11 as N, frame11 as F
from .norm11 import loc, frame, box, cyl, prism, cut, fuse
from .frame11 import Asm, EZ, tw, tower_frame, hole, COL, OUT

M = C7.M; RZ = C7.RZ
SS = dict(A=-1.0, B=1.0, C=-1.0)                 # Seite der Spindel am Turm (wie v5 ... v10)
X_SCR, Y_SCR = 68.0, M.SCREW_D                   # Spindelachse im Turmsystem: x = +-68 (v10: 64 - der Flansch des FK10 stuende im Turmprofil), y = 10
Y_HNG = F.TOW_R0 - M.BED_RR                      # Drehgelenk des Schlittens: y = 130 (R 270)
LS = M.BED_LS; EH = M.BED_ENV[2]
Z_PL = F.Z_FLOOR + F.T_BP                        # OK Bodenplatte -290
R_POST = (212.0, 228.0)                          # Kugelbock am Bettstern (radial); Nase daneben bis R 282, Kugelzapfen tangential, Kugelmitte R 270
COL.update(bed="#55585E", pei="#E2C36B")
_c = {}
def ball(r, c=(0, 0, 0)): return cq.Solid.makeSphere(r, cq.Vector(*map(float, c)), cq.Vector(0, 0, 1), -90, 90, 360)

def schlitten(ss):
    """Bettschlitten (7075, Turm lokal, z = 0 in Hoehe des Drehgelenks): Platte auf 2 MGN15H, Arm mit Gabel fuer das Drehgelenk, Mutternkonsole fuer SFU1204."""
    f = fuse(box(-44, 44, 36, 46, -2, 72), box(ss * 44, ss * 90, 36, 46, 40, 72), box(ss * 46, ss * 90, -12, 36, 52, 64),
             box(-12, 12, 46, Y_HNG - 11, -12, 12), box(-4, 4, 46, 108, 12, 46), box(-16, 16, Y_HNG - 16, Y_HNG - 11, -12, 12),
             box(-16, -9, Y_HNG - 11, Y_HNG + 9, -12, 12), box(9, 16, Y_HNG - 11, Y_HNG + 9, -12, 12))
    f = cut(f, cyl((-20, Y_HNG, 0), (20, Y_HNG, 0), 4.0), cyl((ss * X_SCR, Y_SCR, 40), (ss * X_SCR, Y_SCR, 70), 11.2))
    for a in (45, 135, 225, 315): f = f.cut(cyl((ss * X_SCR + 16 * math.cos(math.radians(a)), Y_SCR + 16 * math.sin(math.radians(a)), 50), (ss * X_SCR + 16 * math.cos(math.radians(a)), Y_SCR + 16 * math.sin(math.radians(a)), 66), 1.65))
    f = f.cut(prism([(ss * 81.0, -13.0), (ss * 91.0, -13.0), (ss * 91.0, -3.5)], 50, 66))          # Fase 9 x 8,5 an der Konsolenecke: 3 mm Luft zum Innenblech der Seitenwand (Turm A / B)
    for sx in (-25, 25):
        for dx in (-12.5, 12.5):
            for z in (22.5, 47.5): f = cut(f, cyl((sx + dx, 30, z), (sx + dx, 50, z), 1.7), cyl((sx + dx, 42.5, z), (sx + dx, 50, z), 3.25))
    return f
def auge():
    """Gelenkauge der Strebe (Stahl): Bohrung 8 H7 quer, Gewindezapfen M8 x 12.  Lokal: Drehachse x durch den Ursprung, Strebe nach +z."""
    if "auge" not in _c: _c["auge"] = fuse(cyl((-8.8, 0, 0), (8.8, 0, 0), 9.0), cyl((0, 0, 5), (0, 0, 22), 6.0), cyl((0, 0, 22), (0, 0, 34), 4.0)).cut(cyl((-10, 0, 0), (10, 0, 0), 4.0))
    return _c["auge"]
def pfanne():
    """Kugelpfanne DIN 71805 B13 mit Innengewinde M8 (Winkelgelenk DIN 71802 CS13) - Massbild modelliert.  Lokal: Kugelmitte bei z = 60, Gewinde nach -z."""
    if "pf" not in _c: _c["pf"] = fuse(cyl((0, 0, 22), (0, 0, 50), 7.5), ball(11.0, (0, 0, LS))).cut(ball(6.6, (0, 0, LS))).cut(cyl((0, 0, 21), (0, 0, 35), 3.4)).cut(cyl((0, 0, LS), (0, 14, LS), 7.2))
    return _c["pf"]
def zapfen():
    """Kugelzapfen DIN 71803 C13, M8 x 11 - Massbild modelliert.  Lokal: Kugelmitte im Ursprung, Zapfen nach +z (Anlage bei z = 15)."""
    if "kz" not in _c: _c["kz"] = fuse(ball(6.5), cyl((0, 0, 4), (0, 0, 10), 4.0), cyl((0, 0, 10), (0, 0, 15), 7.0), cyl((0, 0, 15), (0, 0, 26), 4.0))
    return _c["kz"]
def stern():
    """Bettstern (Alu 10, gefraest) im Bett-System (v5-Lage: Turm C bei +x): Platte unter dem Bett + 3 Kugelboecke.  Bock R 212 ... 228 (unten aussen abgeschraegt:
    frei vom Schlitten bei gekipptem Bett), Nase neben der Strebe (tangential +15 ... +31) bis R 282; Kugelzapfen M8 tangential in der Nase, Kugelmitte R 270 / z BED_ZS."""
    if "st" not in _c:
        pts = []
        for phi in M.TOW_ANG:
            u = np.array([math.cos(math.radians(phi)), math.sin(math.radians(phi))]); t = np.array([-u[1], u[0]]); pts += [u * R_POST[1] + t * 40, u * R_POST[1] - t * 34]
        pts += [np.array([sx * 168.0, sy * 141.0]) for sx in (-1, 1) for sy in (-1, 1)]          # Auflagen fuer die 4 Langloecher des Betts
        f = prism(F.hull2(pts), -EH - 10.0, -EH); zs = M.BED_ZS
        for phi in M.TOW_ANG:
            u = np.array([math.cos(math.radians(phi)), math.sin(math.radians(phi)), 0.0]); t = np.array([-u[1], u[0], 0.0]); R = np.column_stack([u, t, EZ])
            post = cq.Workplane("XZ").polyline([(R_POST[0], -EH), (R_POST[0] + 8, -EH), (R_POST[1], -42), (R_POST[1], zs + 12), (R_POST[0], zs + 12)]).close().extrude(-47.0).translate((0, -16, 0)).val()
            nose = box(R_POST[1] - 1, 282, 15, 31, zs - 12, zs + 12).cut(cyl((270, 14, zs), (270, 27, zs), 3.4))
            f = f.fuse(post.moved(loc(R))).fuse(nose.moved(loc(R)))
        f = f.clean()
        for sx in (-1, 1):
            for sy in (-1, 1): f = f.cut(box(sx * 150 - 12, sx * 150 + 12, sy * 130 - 3.3, sy * 130 + 3.3, -EH - 11, -EH + 1))        # Langloecher fuer das Bett (Lochbild Annahme, verstellbar)
        f = f.cut(cq.Workplane("XY").rect(180, 150).extrude(12).translate((0, 0, -EH - 11)).edges("|Z").fillet(20).val())
        _c["st"] = f
    return _c["st"]
def sfu_nut():
    """Kugelgewindemutter SFU1204-3 (D 22, Flansch 42 x 8 mit Abflachung 30, Lochkreis 32, L 35) - Datenblattmasse.  Lokal: Flanschauflage z = 0, Koerper nach -z, Flansch nach +z."""
    if "nut" not in _c:
        f = fuse(cyl((0, 0, -27), (0, 0, 8), 11.0), cyl((0, 0, 0), (0, 0, 8), 21.0)).cut(cyl((0, 0, -28), (0, 0, 9), 5.0))
        for a in (45, 135, 225, 315): f = f.cut(cyl((16 * math.cos(math.radians(a)), 16 * math.sin(math.radians(a)), -1), (16 * math.cos(math.radians(a)), 16 * math.sin(math.radians(a)), 9), 2.25))
        _c["nut"] = f.cut(box(15, 30, -30, 30, -1, 9)).cut(box(-30, -15, -30, 30, -1, 9))
    return _c["nut"]
L_SCR = 345.0
def spindel():
    """Kugelgewindespindel SFU1204 (D 12, Steigung 4), Gewinde 345, Lagerzapfen D 10 x 39 mit M10 x 1, Antriebszapfen D 8 x 15.  Lokal: OK Bodenplatte z = 0, Spindel nach +z."""
    if "sp" not in _c: _c["sp"] = fuse(cyl((0, 0, 27), (0, 0, 27 + L_SCR), 6.0), cyl((0, 0, -12), (0, 0, 27), 5.0), cyl((0, 0, -22), (0, 0, -12), 4.0))
    return _c["sp"]
def fk10():
    """Festlagereinheit FK10 (Flansch 52 x 10, Lochkreis 42, 4 x D 5,5; Gehaeuse D 34) - Datenblattmasse.  Lokal: Auflage z = 0 (auf der Bodenplatte), nach +z."""
    if "fk" not in _c:
        f = fuse(cyl((0, 0, 0), (0, 0, 10), 26.0), cyl((0, 0, 10), (0, 0, 27), 16.0)).cut(cyl((0, 0, -1), (0, 0, 28), 5.0))
        for a in (45, 135, 225, 315): f = f.cut(cyl((21 * math.cos(math.radians(a)), 21 * math.sin(math.radians(a)), -1), (21 * math.cos(math.radians(a)), 21 * math.sin(math.radians(a)), 11), 2.75))
        _c["fk"] = f
    return _c["fk"]
def laterne():
    """Motorlaterne (lokal: UK Bodenplatte z = 0, nach -z): Flansch 56 x 56 x 6 an der Platte (4 x M4 von unten, 42 x 42), 4 Stege in den Seitenmitten, Boden 5 mit NEMA-17-Bild."""
    if "lat" not in _c:
        f = fuse(box(-28, 28, -28, 28, -6, 0), box(-25, 25, -25, 25, -40, -35), box(-6, 6, 22, 28, -36, -5), box(-6, 6, -28, -22, -36, -5), box(22, 28, -6, 6, -36, -5), box(-28, -22, -6, 6, -36, -5))
        f = cut(f, cyl((0, 0, -41), (0, 0, -30), 11.1), cyl((0, 0, -7), (0, 0, 1), 12.0))
        for dx in (-15.5, 15.5):
            for dy in (-15.5, 15.5): f = f.cut(cyl((dx, dy, -41), (dx, dy, -34), 1.75))
        for dx in (-21.0, 21.0):
            for dy in (-21.0, 21.0): f = f.cut(cyl((dx, dy, -7), (dx, dy, 1), 2.25))
        _c["lat"] = f
    return _c["lat"]
def build(pose="ref"):
    A = Asm(); sp = C7.POSES[pose]; bd = C7.BED.solve(sp["bed"][0] - 90.0, sp["bed"][1], 0.0); Rb = RZ @ bd["R"]; pb = RZ @ bd["p"]
    A.info = dict(zh=[float(z) for z in bd["zh"]], q=[float(q) for q in bd["q"]], pose=pose)
    ex_, ey_, eh = M.BED_ENV[1], M.BED_ENV[0], EH
    A.add("Infinity_Bed_Huellkoerper", "Bett", box(-ex_ / 2, ex_ / 2, -ey_ / 2, ey_ / 2, -eh, -4.0), Rb, pb, col="bed", bez="BIQU x FOXLT Infinity Bed - Huellkoerper 377,4 x 332,9 x 91,4 (ANNAHME, Geraet nicht vorab gekauft)", norm="Kaufteil", src="Huellkoerper (Annahme)")
    A.add("Foerderband_Druckflaeche", "Bett", box(-ex_ / 2 + 2, ex_ / 2 - 2, -M.PY / 2, M.PY / 2, -4.0, 0.0), Rb, pb, col="pei", bez="Druckflaeche auf dem Band 254 x 235 (Referenz)", norm="-", src="Referenzkoerper")
    A.add("Bettstern", "Bett", stern(), Rb, pb, col="cnc", bez="Bettstern 10 mit 3 Kugelboecken", mat="EN AW-5083, gefraest (Platte 10, Boecke angefraest oder verschraubt)", dim="Boecke R 212 ... 228 mit Nase bis R 282; 3 x M8 tangential, 4 Langloecher 6,6 x 24 auf 300 x 260")
    sc = {s: schlitten(s) for s in (-1.0, 1.0)}
    for i, n in enumerate("ABC"):
        ss = SS[n]; R, _ = tower_frame(n); ex, ey = R[:, 0], R[:, 1]; zh = float(bd["zh"][i]); S = RZ @ bd["S"][i]; ph = tw(n, (0, Y_HNG, zh)); e = (S - ph) / np.linalg.norm(S - ph)
        assert abs(np.linalg.norm(S - ph) - LS) < 1e-6
        A.add(f"Bettschlitten_{n}", "Bettantrieb", sc[ss], R, tw(n, (0, 0, zh)), col="cnc", key=("bs", ss), bez=f"Bettschlitten {'rechts' if ss > 0 else 'links'}", mat="EN AW-7075 T6, gefraest", dim="130 x 154 x 84; Gabel 18 / D 8 H7, Mutternsitz D 22,4")
        for sx in (-25, 25):
            A.add(f"Fuehrungswagen_Bett_{n}_{sx}", "Bettantrieb", N.block(), R, tw(n, (sx, 20, zh + 35)), col="rail", bez="Fuehrungswagen MGN15H, Vorspannung Z0", norm="HIWIN MGN15HZ0HM", mat="Stahl gehaertet", src="Hersteller-STEP")
            for dx in (-12.5, 12.5):
                for z in (22.5, 47.5): A.screw(f"Schraube_Bettschlitten_{n}_{sx}_{dx:.0f}_{z:.0f}", "M3", 8, tw(n, (sx + dx, 42.5, zh + z)), ey, wash=False)
        # Strebe: Auge + Kugelpfanne, Stift im Schlitten, Kugelzapfen im Bock
        A.at(f"Strebe_Auge_{n}", "Bettantrieb", auge(), ph, e, ex, col="steel", key="auge", bez="Gelenkauge 18 breit, Bohrung 8 H7, Zapfen M8 x 12", mat="C45 / 1.4305, gedreht und gefraest", dim="Mitte Bohrung - Schulter 22")
        A.at(f"Strebe_Pfanne_{n}", "Bettantrieb", pfanne(), ph, e, -ey, col="steel", key="pf", bez="Kugelpfanne DIN 71805 B13, M8 (Winkelgelenk DIN 71802 CS13)", norm="DIN 71805 B13 M8", mat="Stahl verzinkt", src="Massbild modelliert")
        tb = Rb @ (np.array([-math.sin(math.radians(M.TOW_ANG[i])), math.cos(math.radians(M.TOW_ANG[i])), 0.0]))          # Tangente im Bett-System -> Welt
        A.at(f"Kugelzapfen_{n}", "Bett", zapfen(), S, tb, Rb[:, 2], col="steel", key="kz", bez="Kugelzapfen DIN 71803 C13, M8 (tangential in der Nase des Bocks)", norm="DIN 71803 C13 M8", mat="Stahl verzinkt", src="Massbild modelliert")
        A.at(f"Gelenkstift_{n}", "Bettantrieb", N.pin(8.0, 32.0), tw(n, (-16, Y_HNG, zh)), ex, ey, col="steel", bez="Zylinderstift 8 m6 x 32, gehaertet (Presssitz in der Gabel, Auge laeuft auf dem Stift)", norm="ISO 8734 8x32", mat="Stahl gehaertet", src="Normmass modelliert")
        # Spindeltrieb
        c = tw(n, (ss * X_SCR, Y_SCR, 0))[:2]; pz = lambda z: np.array([c[0], c[1], z])
        A.add(f"Spindel_{n}", "Bettantrieb", spindel(), R, pz(Z_PL), col="steel", key="spi", bez=f"Kugelgewindespindel SFU1204, Gewinde {L_SCR:.0f}, Zapfen fuer FK10 / Kupplung", norm="SFU1204 C7, Endenbearbeitung FK10", mat="Waelzlagerstahl", src="Datenblattmasse modelliert")
        A.add(f"Mutter_SFU_{n}", "Bettantrieb", sfu_nut(), R, pz(zh + 64.0), col="steel", key="sfun", bez="Kugelgewindemutter SFU1204-3", norm="SFU1204-3", mat="Waelzlagerstahl", src="Datenblattmasse modelliert")
        for a in (45, 135, 225, 315): A.screw(f"Schraube_Mutter_{n}_{a}", "M4", 12, pz(zh + 72.0) + R @ np.array([16 * math.cos(math.radians(a)), 16 * math.sin(math.radians(a)), 0]), EZ, wash=False)
        A.add(f"Festlager_FK10_{n}", "Bettantrieb", fk10(), R, pz(Z_PL), col="rail", key="fk", bez="Festlagereinheit FK10 (Flanschbauform)", norm="FK10", mat="Stahl bruniert", src="Datenblattmasse modelliert")
        for a in (45, 135, 225, 315): A.screw(f"Schraube_FK10_{n}_{a}", "M5", 16, pz(Z_PL + 10.0) + R @ np.array([21 * math.cos(math.radians(a)), 21 * math.sin(math.radians(a)), 0]), EZ, wash=False)
        zm = F.Z_FLOOR - 40.0
        A.add(f"Kupplung_{n}", "Bettantrieb", cyl((0, 0, -27), (0, 0, -2), 9.5).cut(cyl((0, 0, -28), (0, 0, -14), 2.5)).cut(cyl((0, 0, -14), (0, 0, -1), 4.0)), R, pz(F.Z_FLOOR), col="cncr", key="kup", bez="Klemmkupplung 5 / 8, D 19 x 25, spielfrei", norm="Katalogteil", mat="Alu", src="Massbild modelliert")
        _, _, Rl = F.bed_drive(n)
        A.at(f"Motor_Bett_{n}", "Bettantrieb", N.nema17(48.0, 24.0).fuse(cyl((0, 0, -78), (0, 0, -48), 20.0)), pz(zm), EZ, Rl[:, 0], col="motor", key="mbr", bez="Schrittmotor NEMA 17, 48 mm, mit Federkraftbremse 24 V (haelt das Bett stromlos)", norm="NEMA 17 mit Bremse", src="Datenblattmasse modelliert")
        A.add(f"Motorlaterne_{n}", "Bettantrieb", laterne(), Rl, pz(F.Z_FLOOR), col="cnc", key="lat", bez="Motorlaterne 56 x 56 x 40", mat="EN AW-6082 T6, gefraest (oder PA12-CF gedruckt)", dim="Flansch 6 mit 4 x D 4,5 (42 x 42), Boden 5 mit D 22,2 und 4 x D 3,5 (31 x 31)")
        for dx in (-15.5, 15.5):
            for dy in (-15.5, 15.5): A.screw(f"Schraube_Motor_Bett_{n}_{dx:.0f}_{dy:.0f}", "M3", 10, pz(zm + 5.0) + Rl @ np.array([dx, dy, 0.0]), EZ)
        for dx in (-21.0, 21.0):
            for dy in (-21.0, 21.0): A.screw(f"Schraube_Laterne_{n}_{dx:.0f}_{dy:.0f}", "M4", 12, pz(F.Z_FLOOR - 6.0) + Rl @ np.array([dx, dy, 0.0]), -EZ)
    return A

if __name__ == "__main__":
    import time; t0 = time.time(); pose = next((a for a in sys.argv[1:] if a in C7.POSES), "ref")
    A = build(pose); P = A.parts
    print(len(P), "Teile,", len({p["mkey"] for p in P}), "verschiedene Koerper;", round(time.time() - t0, 1), "s; zh", [round(z, 1) for z in A.info["zh"]])
    for (k, v) in F.bom(P): print(f"{len(v):4d}  {k[0][:80]} | {k[1]} | {k[2]}")
    if "--step" in sys.argv:
        fn = os.path.join(OUT, "D5X-TC_v11_BG4a_Bett.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v11_BG4a_Bett") / 1e6, 2), "MB")
