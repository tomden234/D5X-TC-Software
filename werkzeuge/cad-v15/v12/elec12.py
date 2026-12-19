"""D5X-TC v12 - Baugruppe 4c: Schaltschrank (an der Rueckwand, mit echten Bauteilen), Abluftfilter, Kammerheizer, CPAP.   D5X_VAR=v12 python3 -m v12.elec12 [--step]
Schrank 400 x 960 x 150 an den Ringen 500 / 1080 der Rueckwand.  Geraete mit Typ und Datenblattmassen als Koerper (Gehaeusemasse, Befestigungspunkte); Stromkreise, Lastmanagement und Fuehlerliste siehe UEBERGABE_v12.md und sheets_bg4c / sheets_bg5.
Achtung: key= nur fuer Teile mit identischem Grundkoerper vergeben (der Zeichnungs-Renderer cacht das Netz je key)."""
import math, os, sys
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from . import norm12 as N, frame12 as F, chamber12 as K
from .norm12 import loc, frame, box, cyl, prism, cut, fuse
from .frame12 import Asm, EZ, hole, COL, OUT
from v7 import machine7 as P7

W0 = K.T_I + K.WD + K.T_O + 4.0                               # Rueckwand der Anbaugehaeuse: 4 vor dem Aussenblech (Distanzscheiben, frei von den Linsenkoepfen)
UC = K.WALL["H"]["L"] / 2                                      # Mitte der Rueckwand (Wand lokal u; u waechst von aussen gesehen nach rechts = Welt -x)
EB = (UC - 200.0, UC + 200.0, 150.0, 1110.0, 150.0)            # Schaltschrank: u0, u1, z0, z1, Tiefe
FI = (UC + 10.0, UC + 310.0, 1118.0, 1418.0, 140.0)            # Filtergehaeuse darueber links (Welt x -310 ... -10)
U_DUCT, Z_DUCT = UC + 160.0, 1250.0                            # Abluftdurchbruch in der Rueckwand (Welt x -160)
T_S = 1.5
COL.update(ebox="#7C8794", cover="#59626E", el="#7FBF8C", psu="#B8BCC2", psu2="#C9A227", filt="#E9E4D4", coal="#3A3A3A", heat="#C0504D", pcb="#2E7D4F", din="#E8E8E4", ssr="#3A3A3A", duct="#9AA3AD", wago="#8E949B")
_c = {}
def shell(u0, u1, z0, z1, d, mounts, duct=None, wins=()):
    """Gehaeuse Stahlblech 1,5 (Wand lokal): offen nach aussen, Rahmen 14 fuer den Deckel (8 x Kernloch M4), Rueckwand mit Bohrungen D 9."""
    w1 = W0 + d
    f = box(u0, u1, z0, z1, W0, w1).cut(box(u0 + T_S, u1 - T_S, z0 + T_S, z1 - T_S, W0 + T_S, w1 + 1)).fuse(box(u0, u1, z0, z1, w1 - T_S, w1).cut(box(u0 + 14, u1 - 14, z0 + 14, z1 - 14, w1 - 3, w1 + 1))).clean()
    for (u, z) in mounts: f = f.cut(cyl((u, z, W0 - 1), (u, z, W0 + 3), 4.5))
    for (u, z) in cover_holes(u0, u1, z0, z1): f = f.cut(cyl((u, z, w1 - 3), (u, z, w1 + 1), 1.65))
    if duct: f = f.cut(cyl((duct[0], duct[1], W0 - 1), (duct[0], duct[1], W0 + 3), K.D_DUCT / 2))
    for (a, b, c, e) in wins: f = f.cut(box(a, b, c, e, W0 - 1, W0 + 3))
    return f
def cover_holes(u0, u1, z0, z1): return [(u, z) for u in (u0 + 7, (u0 + u1) / 2, u1 - 7) for z in (z0 + 7, z1 - 7)] + [(u, (z0 + z1) / 2) for u in (u0 + 7, u1 - 7)]
def cover(u0, u1, z0, z1, d, fan=None):
    w1 = W0 + d; f = box(u0 - 2, u1 + 2, z0 - 2, z1 + 2, w1, w1 + T_S)
    for (u, z) in cover_holes(u0, u1, z0, z1): f = f.cut(cyl((u, z, w1 - 1), (u, z, w1 + 3), 2.25))
    for fn in ([fan] if (fan and not isinstance(fan[0], tuple)) else (fan or [])):
        f = f.cut(cyl((fn[0], fn[1], w1 - 1), (fn[0], fn[1], w1 + 3), 58.0))
        for du in (-52.5, 52.5):
            for dz in (-52.5, 52.5): f = f.cut(cyl((fn[0] + du, fn[1] + dz, w1 - 1), (fn[0] + du, fn[1] + dz, w1 + 3), 2.25))
    return f
EB_M = [(u, z) for u in (UC - 170.0, UC + 170.0) for z in F.RINGS]; FI_M = [(u, F.Z_TOPP - 20.0) for u in (FI[0] + 50.0, FI[1] - 50.0)]      # Schrank: Ringe 500 / 1080; Filter: obere Nut des Kopfrahmens
PL = (EB[0] + 15, EB[1] - 15, EB[2] + 20, EB[3] - 20); PL_W = W0 + T_S + 5.5                 # Montageplatte 2 auf 6 Buchsen 5,5
CAM_WIN = (PL[0] + 4.0, PL[0] + 66.0, 869.0, 931.0)                                           # Fenster fuer die Kameratasche K1 (Welt x +150, z 900)
CAB_WIN = (PL[0] + 61.0, PL[0] + 101.0, 200.0, 240.0)                                        # Kabeldurchgang in den Kabelschacht der Rueckwand (BG 5)
def pl_holes(): return [(u, z) for u in (PL[0] + 12, PL[1] - 12) for z in (PL[2] + 12, (PL[2] + PL[3]) / 2, PL[3] - 45)]
def montageplatte(holes=()):
    f = box(PL[0], PL[1], PL[2], PL[3], PL_W, PL_W + 2.0)
    for (u, z) in pl_holes(): f = f.cut(cyl((u, z, PL_W - 1), (u, z, PL_W + 3), 2.75))
    for (a, b, c, e) in (CAM_WIN, CAB_WIN): f = f.cut(box(a - 2, b + 2, c - 2, e + 2, PL_W - 1, PL_W + 3))
    for (u, z, d) in holes: f = f.cut(cyl((u, z, PL_W - 1), (u, z, PL_W + 3), d / 2))
    return f
def buchse(): return cyl((0, 0, 0), (0, 0, 5.5), 5.0).cut(cyl((0, 0, -1), (0, 0, 7), 2.1))
def distanz(): return cyl((0, 0, 0), (0, 0, 4.0), 10.0).cut(cyl((0, 0, -1), (0, 0, 5), 4.5))
def stutzen():
    """Abluftstutzen D 80 x 1,5 mit Flansch D 110 auf der Innenseite des Innenblechs (Wand lokal, Achse w), reicht 3 in das Filtergehaeuse."""
    return fuse(cyl((0, 0, -2.0), (0, 0, W0 + T_S + 3.0), 40.0), cyl((0, 0, -2.0), (0, 0, 0.0), 55.0)).cut(cyl((0, 0, -3), (0, 0, W0 + 10), 38.5))

# ---------------------------------------------------------------- Geraete (Datenblattmasse; lokal: a entlang u, b entlang z, h aus der Montageplatte heraus)
def psu_edge(L, H, T):
    """Schaltnetzteil hochkant auf der Schmalseite L x T (seitliche Befestigungsgewinde M4), Hoehe H aus der Platte: Gehaeuse mit Klemmenblock und Lueftungsfeld."""
    f = box(0, L, 0, T, 0, H).cut(box(-1, 14, 2, T - 2, 8, H - 8)).fuse(box(2, 12, 3, T - 3, 12, H - 12))
    for x in (0.2 * L, 0.8 * L): f = f.cut(cyl((x, T / 2, -1), (x, T / 2, 5.0), 1.65))
    return f
def pcb(L, B, holes, th=1.6, comp=12.0):
    """Leiterplatte L x B mit Bauteilhuelle (comp hoch) und Befestigungsbohrungen."""
    f = box(0, L, 0, B, 0, th).fuse(box(4, L - 4, 4, B - 4, th, th + comp))
    for (x, y, d) in holes: f = f.cut(cyl((x, y, -1), (x, y, th + comp + 1), d / 2 + 1.6)).fuse(box(x - 3, x + 3, y - 3, y + 3, 0, th)).cut(cyl((x, y, -1), (x, y, th + 1), d / 2))
    return f.clean()
def standoff(h=10.0, d=3.0): return cq.Workplane("XY").polygon(6, 5.5 / math.cos(math.pi / 6)).extrude(h).val().cut(cyl((0, 0, -1), (0, 0, h + 1), d / 2 - 0.25))
def din_dev(w, hgt, dep, nose=45.0):
    """Reiheneinbaugeraet: Breite w, Hoehe hgt, Tiefe dep ab Schienenoberkante, Front 45 hoch (lokal: a 0 ... w, b mittig auf der Schiene, h ab Schienen-Oberkante)."""
    return fuse(box(0, w, -hgt / 2, hgt / 2, 0, dep - 22.0), box(0, w, -nose / 2, nose / 2, dep - 22.0, dep)).cut(box(-1, w + 1, -17.6, 17.6, -1, 0.0))
BOARDS = dict(
    kraken=dict(L=200.0, B=113.0, holes=[(3.5 + i * 193.0, 3.5 + j * 106.0, 3.2) for i in (0, 1) for j in (0, 1)], bez="Hauptplatine A1: BIGTREETECH Kraken V1.1 (8 x TMC2160, 24 - 60 V) - 6 Delta-Antriebe mit 48 V", norm="BIGTREETECH Kraken V1.1 (200 x 113, Lochbild 193 x 106)"),
    octo_pro=dict(L=160.0, B=100.0, holes=[(5.0 + i * 150.0, 5.0 + j * 90.0, 3.2) for i in (0, 1) for j in (0, 1)], bez="Hauptplatine A2: BIGTREETECH Octopus Pro V1.1 mit 3 x TMC2209 - Bettantrieb, Bett- und Kammerheizung, Luefter, Fuehler", norm="BIGTREETECH Octopus Pro V1.1 (160 x 100, Lochbild 150 x 90)"),
    octo=dict(L=160.0, B=100.0, holes=[(5.0 + i * 150.0, 5.0 + j * 90.0, 3.2) for i in (0, 1) for j in (0, 1)], bez="Hauptplatine A3: BIGTREETECH Octopus V1.1 mit 8 x TMC2209 - 8 Einzuege, 4 Abteilheizungen, 4 Abteilluefter, Fuehler der Filamentbox", norm="BIGTREETECH Octopus V1.1 (160 x 100, Lochbild 150 x 90)"),
    pi=dict(L=85.0, B=56.0, holes=[(3.5 + i * 58.0, 3.5 + j * 49.0, 2.7) for i in (0, 1) for j in (0, 1)], bez="Rechner A4: Raspberry Pi 5 (8 GB) mit Active Cooler - Klipper-Host, 2 x CSI (Kameras), HDMI (Display)", norm="Raspberry Pi 5 8 GB + Active Cooler (85 x 56, Lochbild 58 x 49, M2,5)"),
    link=dict(L=60.0, B=40.0, holes=[(4.0 + i * 52.0, 4.0 + j * 32.0, 3.2) for i in (0, 1) for j in (0, 1)], bez="A5: Bondtech INDX Link Board (USB-C zum Rechner, Link-Kabel XT30 2+2 zum Kopf, 24 V / ca. 60 W)", norm="Bondtech INDX Link Board (Teil des INDX Development Kit; Platinenmass 60 x 40 ANGENOMMEN)"))
PLATE_HOLES = []
def build():
    A = Asm(); H_ = K.WALL["H"]; kh = dict(R=H_["R"], t=H_["o"]); HK = "Massbild nach Datenblatt modelliert"
    def wb(name, grp, shape, col, bez, norm="", src=HK, **kw): A.add(name, grp, shape, col=col, bez=bez, norm=norm, src=src, **kh, **kw)
    def bx(name, grp, u0, u1, z0, z1, w0, w1, col, bez, **kw): wb(name, grp, box(u0, u1, z0, z1, w0, w1), col, bez, **kw)
    u0, u1, z0, z1, d = EB; w1 = W0 + d; pw = PL_W + 2.0; a0, b0 = PL[0], PL[2]
    def P3(a, b, h=0.0): return K.wl("H", a0 + a, b0 + b, pw + h)
    def dev(name, grp, shape, a, b, col, bez, norm="", **kw): A.add(name, grp, shape, R=H_["R"], t=H_["R"] @ np.array([a0 + a, b0 + b, pw]) + H_["o"], col=col, bez=bez, norm=norm, src=HK, **kw)
    holes = []
    # ---- Platinen auf Abstandsbolzen M3 x 10 (Bolzen von hinten mit M3 x 6 an der Montageplatte, Platine von vorn mit M3 x 6)
    so = standoff()
    for key, (a, b) in (("kraken", (10.0, 505.0)), ("pi", (232.0, 562.0)), ("link", (232.0, 508.0)), ("octo_pro", (10.0, 350.0)), ("octo", (192.0, 350.0))):
        B = BOARDS[key]; dev(f"Platine_{key}", "Steuerung", pcb(B["L"], B["B"], B["holes"]).moved(loc(t=(0, 0, 10.0))), a, b, "pcb", B["bez"], B["norm"])
        for i, (x, y, dd) in enumerate(B["holes"]):
            sz = "M2.5" if dd < 3 else "M3"; holes.append((a0 + a + x, b0 + b + y, 2.9 if dd < 3 else 3.4))
            A.at(f"Abstandsbolzen_{key}_{i}", "Steuerung", so, P3(a + x, b + y), H_["n"], EZ, col="steel", key="so", bez="Abstandsbolzen Sechskant SW 5,5 x 10, Innengewinde beidseitig (M3 bzw. M2,5)", norm="Katalogteil Messing vernickelt", src=HK)
            ty = dict(typ="iso4762", wash=False) if sz == "M2.5" else dict(typ="iso7380_1")
            A.screw(f"Schraube_Platine_{key}_{i}", sz, 6, P3(a + x, b + y, 11.6), H_["n"], grp="Steuerung", **ty); A.screw(f"Schraube_Bolzen_{key}_{i}", sz, 6, K.wl("H", a0 + a + x, b0 + b + y, PL_W), -H_["n"], grp="Steuerung", **ty)
    # ---- Netzteile hochkant (seitliche Gewinde M4, von hinten durch die Montageplatte)
    for nm, L_, Hh, T, a, b, bez, norm in (("G1", 215.0, 115.0, 30.0, 10.0, 270.0, "Netzteil G1: 48 V / 7,3 A - Motorspannung der 6 Delta-Antriebe (Kraken)", "MEAN WELL LRS-350-48 (215 x 115 x 30)"),
                                           ("G2", 215.0, 115.0, 30.0, 10.0, 225.0, "Netzteil G2: 24 V / 14,6 A - Elektronik, Bettantrieb mit Bremsen, Einzuege, INDX", "MEAN WELL LRS-350-24 (215 x 115 x 30)"),
                                           ("G4", 215.0, 115.0, 30.0, 10.0, 180.0, "Netzteil G4: 24 V / 8,8 A - Luefter, CPAP-Geblaese, Beleuchtung", "MEAN WELL LRS-200-24 (215 x 115 x 30)"),
                                           ("G3", 218.0, 105.0, 63.5, 10.0, 100.0, "Netzteil G3: 24 V / 25 A - Heizungen der 4 Trockenabteile (4 x 100 W) mit Reserve", "MEAN WELL LRS-600-24 (218 x 105 x 63,5)"),
                                           ("G5", 99.0, 97.0, 30.0, 250.0, 270.0, "Netzteil G5: 5 V / 14 A - Raspberry Pi 5 (5,1 V einstellen), USB-Geraete", "MEAN WELL LRS-75-5 (99 x 97 x 30)"),
                                           ("G6", 99.0, 82.0, 30.0, 250.0, 225.0, "Netzteil G6: 12 V / 4,2 A - Display 13,3 Zoll (12 V / 0,5 A), Reserve", "MEAN WELL LRS-50-12 (99 x 82 x 30)")):
        dev(f"Netzteil_{nm}", "Netzteile", psu_edge(L_, Hh, T), a, b, "psu2", bez, norm)
        for i, x in enumerate((0.2 * L_, 0.8 * L_)):
            holes.append((a0 + a + x, b0 + b + T / 2, 4.5)); A.screw(f"Schraube_Netzteil_{nm}_{i}", "M4", 6, K.wl("H", a0 + a + x, b0 + b + T / 2, PL_W), -H_["n"], "iso7380_1", grp="Netzteile")
    # ---- Tragschienen und Reiheneinbaugeraete
    for j, (bz, ar0, ar1) in enumerate(((850.0, 15.0, 355.0), (715.0, 75.0, 355.0))):
        wb(f"Tragschiene_{j + 1}", "Schaltgeraete", cut(box(a0 + ar0, a0 + ar1, b0 + bz - 17.5, b0 + bz + 17.5, pw, pw + 7.5).cut(box(a0 + ar0 - 1, a0 + ar1 + 1, b0 + bz - 12.5, b0 + bz + 12.5, pw + 1.5, pw + 8)), *[cyl((a0 + a, b0 + bz, pw - 1), (a0 + a, b0 + bz, pw + 3), 2.25) for a in (ar0 + 20, (ar0 + ar1) / 2, ar1 - 20)]), "steel", f"Tragschiene TS 35 x 7,5, L = {ar1 - ar0:.0f}", norm="EN 60715 TH 35-7,5, gelocht")
        for i, a in enumerate((ar0 + 20, (ar0 + ar1) / 2, ar1 - 20)): holes.append((a0 + a, b0 + bz, 4.5)); A.screw(f"Schraube_Tragschiene_{j + 1}_{i}", "M4", 8, P3(a, bz, 1.5), H_["n"], "iso7380_1", grp="Schaltgeraete"); A.nut(f"Mutter_Tragschiene_{j + 1}_{i}", "M4", K.wl("H", a0 + a, b0 + bz, PL_W), -H_["n"], grp="Schaltgeraete")
    R1 = [("Q0", 36.0, 85.0, 70.0, "din", "Hauptschalter Q0: Lasttrennschalter 2-polig 32 A, abschliessbar", "Reiheneinbau 2 TE, z. B. Hager SBN232"),
          ("F0", 36.0, 85.0, 70.0, "din", "F0: FI/LS-Schalter 2-polig C16 / 30 mA Typ A - Gesamtschutz (Ueberlast, Kurzschluss, Fehlerstrom)", "Reiheneinbau 2 TE, z. B. Hager ADS916D"),
          ("F1", 17.6, 85.0, 70.0, "din", "F1: Leitungsschutzschalter B6 - Bettheizung (2 Zonen, 1200 W)", "Reiheneinbau 1 TE, 6 kA, B6"),
          ("F2", 17.6, 85.0, 70.0, "din", "F2: Leitungsschutzschalter B6 - Kammerheizer (2 x 400 W)", "Reiheneinbau 1 TE, 6 kA, B6"),
          ("F3", 17.6, 85.0, 70.0, "din", "F3: Leitungsschutzschalter C6 - Netzteile G1 / G2 (ueber Einschaltstrombegrenzer)", "Reiheneinbau 1 TE, 6 kA, C6"),
          ("F4", 17.6, 85.0, 70.0, "din", "F4: Leitungsschutzschalter C6 - Netzteile G3 ... G6 (ueber Einschaltstrombegrenzer)", "Reiheneinbau 1 TE, 6 kA, C6"),
          ("Q1", 17.6, 84.0, 60.0, "din", "Q1: Installationsschuetz 25 A, 2 Schliesser, Spule 24 V DC - trennt alle 230-V-Heizkreise (Not-Halt, Waechter der Steuerung)", "Finder 22.32.0.024.4340"),
          ("T1", 35.0, 90.0, 54.5, "din", "T1: Einschaltstrombegrenzer 16 A (23 A Spitze, Ueberbrueckungsrelais) vor allen Netzteilen - sanfter Anlauf", "MEAN WELL ICL-16R (35 x 90 x 54,5)")]
    a = 22.0
    for nm, w, hg, dp, col, bez, norm in R1: dev(f"Geraet_{nm}", "Schaltgeraete", din_dev(w, hg, dp).moved(loc(t=(0, 0, 7.5))), a, 850.0, col, bez, norm, key=("dd", w, hg, dp)); a += w + 0.4
    wago = din_dev(5.2, 48.5, 32.9, 30.0)
    def klemmen(pref, n, a, bz, bez, norm, col="wago"):
        for i in range(n): dev(f"Klemme_{pref}_{i + 1:02d}", "Klemmen", wago.moved(loc(t=(0, 0, 7.5))), a + i * 5.2, bz, col, bez, norm, key=("wago", col))
        return a + n * 5.2
    a = klemmen("X1", 14, a + 6.0, 850.0, "Klemmenleiste X1 (Netz): Durchgangsklemmen 2,5 mm2 - L / N / PE Einspeisung und Abgaenge", "WAGO TOPJOB S 2002-1201 (grau), 2002-1204 (blau), 2002-1207 (PE)")
    R2 = [("K1", "K1: Halbleiterrelais 230 V / 15 A, Nullpunkt schaltend, Eingang 24 V DC - Bett Zone 1 (400 W)"), ("K2", "K2: Halbleiterrelais - Bett Zone 2 (800 W)"), ("K3", "K3: Halbleiterrelais - Kammerheizer links (400 W)"), ("K4", "K4: Halbleiterrelais - Kammerheizer rechts (400 W)")]
    a = 82.0
    for nm, bez in R2: dev(f"Geraet_{nm}", "Schaltgeraete", din_dev(22.5, 96.0, 100.0).moved(loc(t=(0, 0, 7.5))), a, 715.0, "ssr", bez + " (Reiheneinbau mit Kuehlkoerper)", "Finder 77.11.9.024.8250 (22,5 breit; Masse 96 x 100 am Datenblatt pruefen)", key="ssr"); a += 22.9
    a = klemmen("X2", 10, a + 5.0, 715.0, "Klemmenleiste X2 (Heizkreise 230 V): Bett Zone 1 / Zone 2, Kammerheizer links / rechts, PE", "WAGO TOPJOB S 2002-1201 / 2002-1207")
    a = klemmen("X3", 12, a + 5.0, 715.0, "Klemmenleiste X3: Sicherungsklemmen fuer Flachsicherungen - Abgaenge 48 V / 24 V / 12 V / 5 V einzeln abgesichert", "WAGO TOPJOB S 2002-1681 (Breite 6,2 - hier 5,2 gezeichnet)", col="#B0703A")
    a = klemmen("X4", 12, a + 5.0, 715.0, "Klemmenleiste X4: 0 V / Schirm / Signale (Not-Halt, Tuerkontakt, Freigabe Q1)", "WAGO TOPJOB S 2002-1201")
    # ---- Verdrahtungskanaele
    for j, bz in enumerate((778.0, 652.0, 482.0, 325.0)):
        bx(f"Verdrahtungskanal_{j + 1}", "Verdrahtung", a0 + 8, a0 + 362, b0 + bz - 12.5, b0 + bz + 12.5, pw, pw + 40.0, "duct", "Verdrahtungskanal 25 x 40, geschlitzt, mit Deckel, L = 354", norm="Katalogteil 25 x 40, PVC-frei (PC/ABS), grau")
    bx("Fuehler_Schrank", "Sensoren", a0 + 320, a0 + 326, b0 + 880, b0 + 905, pw, pw + 6, "steel", "Temperaturfuehler NTC 100k im Schaltschrank (oben, an der Montageplatte) - regelt den Schranklüfter, Abschaltung bei 55 Grad C", norm="Kaufteil NTC 100k B3950 mit Ringoese M3")
    # ---- Gehaeuse, Deckel mit Filterluefter (unten, blaest ein) und Austrittsfilter (oben)
    fan_in, fan_out = (u0 + 300.0, z0 + 110.0), (u0 + 300.0, z1 - 100.0)
    KV_U = (u0 + 40, u0 + 80, u0 + 120, u0 + 160, u0 + 200)
    sh = cut(shell(u0, u1, z0, z1, d, EB_M, wins=(CAM_WIN, CAB_WIN)), box(K.ODUCT[0] + 6, K.ODUCT[1] - 6, z1 - 3, z1 + 1, W0 + 3.0, W0 + 32.0), box(u0 + 252, u0 + 298, z0 - 1, z0 + 3, W0 + 82.0, W0 + 113.0), *[cyl((uu, z0 - 1, W0 + 100.0), (uu, z0 + 3, W0 + 100.0), 10.25) for uu in KV_U])
    wb("Schrank_Gehaeuse", "Schrank", sh, "ebox", "Schaltschrank-Gehaeuse 400 x 960 x 150, Stahlblech 1,5 geschweisst, pulverbeschichtet", mat="DC01, 1,5 mm", dim="4 x D 9 (Rueckwand), 8 x M4 (Rahmen), 6 Einpressbuchsen M5, Fenster 62 x 62 (Kamera) und 40 x 40 (Kabel unten), Ausschnitt 48 x 29 im Dach (Kabel nach oben), 5 x M20 im Boden", src="Fertigungsteil")
    wb("Schrank_Deckel", "Schrank", cover(u0, u1, z0, z1, d, [fan_in, fan_out]), "cover", "Schaltschrank-Deckel 404 x 964, Stahlblech 1,5, 2 Ausschnitte D 116 fuer Filterluefter / Austrittsfilter", mat="DC01, 1,5 mm", dim="8 x D 4,5; Dichtung 10 x 2 umlaufend", src="Fertigungsteil")
    wb("Schrank_Montageplatte", "Schrank", montageplatte(holes), "psu", "Montageplatte 370 x 920 x 2, verzinkt, Bohrbild nach STEP", mat="DX51D+Z, 2 mm", dim=f"6 x D 5,5; {len(holes)} Bohrungen fuer Geraete; Fenster 66 x 66 und 104 x 44", src="Fertigungsteil")
    for i, (u, z) in enumerate(pl_holes()):
        A.at(f"Schrank_Buchse_{i}", "Schrank", buchse(), K.wl("H", u, z, W0 + T_S), H_["n"], EZ, col="steel", key="bu", bez="Einpressbuchse M5 x 5,5", norm="Katalogteil M5, Laenge 5,5", mat="Stahl verzinkt", src="Massbild modelliert")
        A.screw(f"Schraube_Montageplatte_{i}", "M5", 6, K.wl("H", u, z, PL_W + 2.0), H_["n"], "iso7380_1")
    for i, (u, z) in enumerate(EB_M):
        A.at(f"Schrank_Distanz_{i}", "Schrank", distanz(), K.wl("H", u, z, W0 - 4.0), H_["n"], EZ, col="steel", key="di", bez="Distanzscheibe D 20 x 4, Bohrung 9", mat="EN AW-6082", dim="D 20 x 4")
        A.slot_joint(f"Schraube_Schrank_{i}", "M8", 16, K.wl("H", u, z, K.T_I + K.WD), H_["n"], H_["t"], K.T_O + 4.0 + T_S, typ="iso7380_1")
    for i, (u, z) in enumerate(cover_holes(u0, u1, z0, z1)): A.screw(f"Schraube_Schrank_Deckel_{i}", "M4", 8, K.wl("H", u, z, w1 + T_S), H_["n"], "iso7380_1")
    for nm, (fu, fz), bez in (("Filterluefter", fan_in, "Filterluefter 120 x 120 x 25, 24 V, mit Filtermatte G3 und Schutzgitter - blaest unten Raumluft ein (geregelt ueber den Schrankfuehler)"), ("Austrittsfilter", fan_out, "Austrittsfilter 120 mit Filtermatte G3 - Abluft oben")):
        bx(nm, "Schrank", fu - 60, fu + 60, fz - 60, fz + 60, w1 - T_S - (25.5 if nm == "Filterluefter" else 6.0), w1 - T_S - 0.5, "motor" if nm == "Filterluefter" else "filt", bez, norm="Katalogteil (Luefter z. B. ebm-papst 4414 F, 24 V)")
        bx(nm + "_Gitter", "Schrank", fu - 62, fu + 62, fz - 62, fz + 62, w1 + T_S, w1 + T_S + 8.0, "cover", "Aussengitter 124 x 124 mit Filtermatte, Kunststoff, geklipst", norm="Katalogteil")
    kv = fuse(cyl((0, 0, -8), (0, 0, 0), 9.9), cyl((0, 0, 0), (0, 0, 5), 12.0), cyl((0, 0, 5), (0, 0, 24), 11.0)).cut(cyl((0, 0, -9), (0, 0, 25), 5.5))
    for i, uu in enumerate(KV_U): A.at(f"Kabelverschraubung_Schrank_{i}", "Schrank", kv, K.wl("H", uu, z0, W0 + 100.0), -EZ, H_["t"], col="#3A3A3A", key="kv", bez="Kabelverschraubung M20 x 1,5 mit Gegenmutter (Schrankboden)", norm="Katalogteil, PA, IP68, Klemmbereich 6 - 12", src=HK)
    wb("Geraetestecker_C20", "Schrank", fuse(box(u0 + 252.5, u0 + 297.5, z0 + 1.5, z0 + 28.0, W0 + 82.5, W0 + 112.5), box(u0 + 245, u0 + 305, z0 - 3.0, z0, W0 + 78.0, W0 + 117.0)), "#1E1E1E", "Netzeingang: Geraetestecker C20 (16 A) mit Flansch, im Schrankboden; Netzleitung C19 - Schuko 3 x 1,5 mm2", norm="Kaltgeraete-Einbaustecker IEC 60320 C20, 16 A / 250 V, Schraubflansch")
    # ---- Abluftfilter (ueber dem Schrank, an der oberen Nut des Kopfrahmens)
    fu0, fu1, fz0, fz1, fd = FI; fw1 = W0 + fd; fan = ((fu0 + fu1) / 2, fz0 + 150.0)
    wb("Filter_Gehaeuse", "Abluft", shell(fu0, fu1, fz0, fz1, fd, FI_M, (U_DUCT, Z_DUCT)), "ebox", "Filtergehaeuse 300 x 300 x 140, Stahlblech 1,5", mat="DC01, 1,5 mm, pulverbeschichtet", dim="2 x D 9, D 82 (Stutzen), 8 x M4", src="Fertigungsteil")
    wb("Filter_Deckel", "Abluft", cover(fu0, fu1, fz0, fz1, fd, fan), "cover", "Filterdeckel 304 x 304 mit Luefteroeffnung D 116", mat="DC01, 1,5 mm", dim="8 x D 4,5; 4 x D 4,5 auf 105 x 105", src="Fertigungsteil")
    A.at("Abluftstutzen", "Abluft", stutzen(), K.wl("H", U_DUCT, Z_DUCT, 0), H_["n"], EZ, col="steel", bez="Abluftstutzen D 80 x 1,5 mit Flansch D 110, L 55", mat="1.4301", dim="Flansch innen am Innenblech, 4 Blindniete 4 x 8")
    bx("Filter_HEPA", "Abluft", fu0 + 8, fu1 - 8, fz0 + 8, fz1 - 8, W0 + 24, W0 + 64, "filt", "Filterkassette HEPA H13, 284 x 284 x 40 (einsetzbar)", norm="Kaufteil H13 nach Mass", src="Huellkoerper")
    bx("Filter_Aktivkohle", "Abluft", fu0 + 8, fu1 - 8, fz0 + 8, fz1 - 8, W0 + 66, W0 + 106, "coal", "Filterkassette Aktivkohle, 284 x 284 x 40 (einsetzbar)", norm="Kaufteil nach Mass", src="Huellkoerper")
    bx("Abluft_Luefter", "Abluft", fan[0] - 60, fan[0] + 60, fan[1] - 60, fan[1] + 60, fw1 - T_S - 26.5, fw1 - T_S - 1.0, "motor", "Axialluefter 120 x 120 x 25, 24 V, am Filterdeckel (Abluft, geregelt)", norm="Katalogteil (z. B. ebm-papst 4414 F)")
    bx("Fuehler_Abluft", "Sensoren", U_DUCT - 3, U_DUCT + 3, Z_DUCT - 36, Z_DUCT - 30, W0 + 4, W0 + 22, "steel", "Temperaturfuehler NTC 100k im Abluftstutzen (Ablufttemperatur, Filterschutz)", norm="Kaufteil NTC 100k B3950, D 3 x 25")
    for i, (u, z) in enumerate(FI_M):
        A.at(f"Filter_Distanz_{i}", "Abluft", cyl((0, 0, 0), (0, 0, 6.0), 10.0).cut(cyl((0, 0, -1), (0, 0, 7), 4.5)), K.wl("H", u, z, W0 - 6.0), H_["n"], EZ, col="steel", key="di6", bez="Distanzscheibe D 20 x 6, Bohrung 9", mat="EN AW-6082", dim="D 20 x 6")
        A.slot_joint(f"Schraube_Filter_{i}", "M8", 16, K.wl("H", u, z, K.T_I + K.WD), H_["n"], H_["t"], 6.0 + T_S, typ="iso7380_1")
    for i, (u, z) in enumerate(cover_holes(fu0, fu1, fz0, fz1)): A.screw(f"Schraube_Filter_Deckel_{i}", "M4", 8, K.wl("H", u, z, fw1 + T_S), H_["n"], "iso7380_1")
    # ---- Kammerheizer an der Rueckwand innen, CPAP-Geblaese im Kopfraum
    for sd, uu in (("links", K.HEAT_U[1]), ("rechts", K.HEAT_U[0])):
        bx(f"Kammerheizer_{sd}", "Heizung", uu - 65, uu + 65, -250.0, -110.0, -56.0, -6.0, "heat", "PTC-Umluftheizer 230 V / 400 W mit Luefter und Uebertemperaturschutz (130 x 140 x 50), an der Rueckwand unten", norm="Kaufteil (Typ bei der Bestellung festlegen; Masse pruefen)", src="Huellkoerper")
        bx(f"Fuehler_Kammerheizer_{sd}", "Sensoren", uu - 3, uu + 3, -104.0, -80.0, -30.0, -24.0, "steel", "Temperaturfuehler NTC 100k am Ausblas des Kammerheizers (Uebertemperatur, Regelung)", norm="Kaufteil NTC 100k B3950, D 3 x 25")
    A.add("CPAP_Geblaese", "Kopfraum", fuse(cyl((-150, 250, 1366), (-150, 250, 1406), 36.0), box(-150, -100, 262, 286, 1374, 1398)), col="motor", bez="Radialgeblaese 24 V (CPAP, Bauart 7040, buerstenlos mit Regler) fuer die Bauteilkuehlung, im Kopfraum ueber der Decke", norm="Kaufteil WS7040-24 mit Treiber", src="Huellkoerper")
    PLATE_HOLES[:] = holes
    return A
if __name__ == "__main__":
    A = build(); P = A.parts; print(len(P), "Teile")
    for (k, v) in F.bom(P): print(f"{len(v):4d}  {k[0]} | {k[1]} | {k[2]}")
    if "--step" in sys.argv: fn = os.path.join(OUT, "D5X-TC_v12_BG4c_Schaltschrank_Filter_Heizung.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v12_BG4c_Schaltschrank_Filter_Heizung") / 1e6, 2), "MB")
