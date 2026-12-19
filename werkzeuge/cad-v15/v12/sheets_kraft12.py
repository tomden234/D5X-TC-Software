"""D5X-TC v12 - Zeichnungen zur Kraftstudie (vor der Aenderung am CAD): Gelenkoptionen A / B, weitere Moeglichkeiten, Kopf-Werkstoffe, Antrieb, Kraftpruefung.
D5X_VAR=v12 python3 -m v12.sheets_kraft12   ->  v12/out/D5X-TC_v12_Kraftstudie_Zeichnungen.pdf      (liest kraft12.json und kopf_fe12.json)"""
import os, sys, json, math
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import matplotlib; matplotlib.use("Agg")
from matplotlib.patches import Polygon, Circle, Rectangle
from matplotlib.backends.backend_pdf import PdfPages
from .dwg12 import Sheet as _Sheet, view, single, PM
O = os.path.join(os.path.dirname(__file__), "out"); K = json.load(open(os.path.join(O, "kraft12.json"))); FE = json.load(open(os.path.join(O, "kopf_fe12.json")))
TOT = 5; NR = "D5X-12-KS"; RED = "#C00000"
ALU, STEEL, BRONZE, PEEK, MAG, CFK, PLAST, SPR = "#C9D3DE", "#E3E5E8", "#D9B36C", "#F1E3B0", "#8C8F96", "#3A3A3A", "#F0A85A", "#2E7D32"
def Sheet(title, no, scale, sub=""): return _Sheet(title, f"{NR}-{no:02d}", scale, no, TOT, sub, line="D5X-TC v12  |  Kraftstudie: Gelenke, Kopf, Antrieb", status="Studie – keine Änderung am CAD-Stand v12", date="2026-12-01")
def c(v): return f"{v:.1f}".replace(".", ",")
def tr(pts, org, k, rot=0.0):
    a = math.radians(rot); R = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]]); P = np.asarray(pts, float) @ R.T; return P * k + np.asarray(org, float)      # rot > 0: nach rechts geschwenkt
def poly(s, pts, org, k, rot=0.0, fc="w", hatch=None, ec="k", lw=0.35, z=10, alpha=1.0): s.ax.add_patch(Polygon(tr(pts, org, k, rot), closed=True, fc=fc, ec=ec, lw=lw, hatch=hatch, zorder=z, alpha=alpha))
def both(s, pts, org, k, rot=0.0, **kw):
    poly(s, pts, org, k, rot, **kw); poly(s, [(-x, y) for x, y in pts], org, k, rot, **kw)
def circ(s, r, org, k, **kw): s.ax.add_patch(Circle(org, r * k, **kw))
def line(s, p, q, org, k, rot=0.0, **kw): P = tr([p, q], org, k, rot); s.ax.plot(P[:, 0], P[:, 1], **kw)
def arc(R, a0, a1, n=14): return [(R * math.sin(math.radians(a)), R * math.cos(math.radians(a))) for a in np.linspace(a0, a1, n)]          # Polwinkel ab +z (Armachse)
def spring(s, p, q, n=9, amp=2.0, **kw):
    p, q = np.asarray(p, float), np.asarray(q, float); d = q - p; L = np.linalg.norm(d); t = d / L; nn = np.array([-t[1], t[0]]); pts = [p, p + t * 0.12 * L]
    for i in range(n * 2): pts.append(p + t * (0.12 + 0.76 * (i + 0.5) / (n * 2)) * L + nn * amp * (1 if i % 2 else -1))
    pts += [p + t * 0.88 * L, q]; P = np.array(pts); s.ax.plot(P[:, 0], P[:, 1], **kw)
def lead(s, p, q, txt, fs=3.7, ha="left", color="k"):
    s.ax.annotate(txt, xy=p, xytext=q, fontsize=fs, ha=ha, va="center", color=color, zorder=80, arrowprops=dict(arrowstyle="-", lw=0.25, color=color, shrinkA=1, shrinkB=0))
def axisline(s, org, k, rot, z0, z1): line(s, (0, z0), (0, z1), org, k, rot, color="0.35", lw=0.25, ls=(0, (9, 2, 1.5, 2)), zorder=40)
def stud(s, org, k, Rb, rn, e, rsh, boss=13.0, plate_w=30.0, plate_dz=1.0, label=True, ptilt=0.0, ptop=10.0, lower=0.0):
    """Kugel + Hals + Schulter + Gewinde, darunter Platte / Auge (geschnitten).  Bolzenachse senkrecht.
    ptilt: Gelenkplatte des Kopfes, um ptilt Grad gegen die Bolzenachse geneigt (Oberseite ptop unter der Kugelmitte); lower: gestrichelt die tiefer gesetzte Oberseite."""
    zn = -math.sqrt(Rb ** 2 - rn ** 2)
    if ptilt:
        poly(s, [(-11, -ptop), (plate_w + 6, -ptop), (plate_w + 6, -ptop - 8), (-11, -ptop - 8)], org, k, -ptilt, fc=ALU, hatch="////", z=4)
        poly(s, [(-boss / 2, -e), (boss / 2, -e), (boss / 2, -e - 9), (-boss / 2, -e - 9)], org, k, fc=ALU, hatch="////", z=3, lw=0.2)
        if lower: line(s, (-11, -ptop - lower), (plate_w + 6, -ptop - lower), org, k, -ptilt, color=RED, lw=0.5, ls=(0, (5, 2)), zorder=45)
    else:
        poly(s, [(-plate_w, -e - plate_dz), (plate_w, -e - plate_dz), (plate_w, -e - 11), (-plate_w, -e - 11)], org, k, fc=ALU, hatch="////", z=4)
        poly(s, [(-boss / 2 - 0.0, -e), (boss / 2, -e), (boss / 2, -e - plate_dz), (-boss / 2, -e - plate_dz)], org, k, fc=ALU, hatch="////", z=4)
    poly(s, [(-2.5, -e), (2.5, -e), (2.5, -e - 9), (-2.5, -e - 9)], org, k, fc=STEEL, z=6)
    for i in range(7): line(s, (-2.5, -e - 0.8 - i * 1.2), (2.5, -e - 1.4 - i * 1.2), org, k, color="0.3", lw=0.2, zorder=7)
    poly(s, [(-rn, zn), (rn, zn), (rn, -e + 2.0), (rsh, -e + 2.0), (rsh, -e), (-rsh, -e), (-rsh, -e + 2.0), (-rn, -e + 2.0)] if rsh > rn else [(-rn, zn), (rn, zn), (rn, -e), (-rn, -e)], org, k, fc=STEEL, z=6)
    circ(s, Rb, org, k, fc=STEEL, ec="k", lw=0.4, zorder=8); s.ax.plot([org[0] - 1.2, org[0] + 1.2], [org[1], org[1]], color="k", lw=0.25, zorder=41); s.ax.plot([org[0], org[0]], [org[1] - 1.2, org[1] + 1.2], color="k", lw=0.25, zorder=41)
def tube(s, org, k, rot, z0, z1):
    both(s, [(4, z0), (5, z0), (5, z1), (4, z1)], org, k, rot, fc=CFK, z=12)
    P = tr([(-6.5, z1 - 1), (-2, z1 + 1), (2, z1 - 1), (6.5, z1 + 1)], org, k, rot); s.ax.plot(P[:, 0], P[:, 1], color="k", lw=0.3, zorder=30)

# ================================================================ Blatt 1: Option A
CUP = [(-5.05, 11.7), (5.05, 11.7), (5.05, 3.93), (5.11, 3.85), (6.6, 3.85), (8, 5.25), (8, 16), (4, 16), (4, 28), (-4, 28), (-4, 16), (-8, 16), (-8, 5.25), (-6.6, 3.85), (-5.11, 3.85), (-5.05, 3.93)]
def joint_A(s, org, k, th, ra, za, rc, zc, head=False, lift=0.0, ptilt=0.0):
    """lift: Kugelmitte um lift hoeher ueber der Platte (laengerer Sockel)."""
    e = 9.0 + lift
    stud(s, org, k, 6.35, 3.0, e, 5.6, plate_w=24.0, plate_dz=1.0 + lift, ptilt=ptilt)
    both(s, [(3.2, -9.0), (ra + 1.5, -za), (ra + 1.5, -za - 1.2), (5.6, -10.2), (3.2, -10.2)], org, k, fc=STEEL, hatch="\\\\\\\\", z=9)            # Federteller unter der Bolzenschulter
    poly(s, CUP, org, k, th, fc=ALU, hatch="////", z=14); both(s, [(1.5, 6.6), (5.0, 6.6), (5.0, 11.6), (1.5, 11.6)], org, k, th, fc=MAG, z=15); tube(s, org, k, th, 16, zc + 6)
    both(s, [(5.0, zc - 1.5), (rc + 1.5, zc - 1.5), (rc + 1.5, zc + 1.5), (5.0, zc + 1.5)], org, k, th, fc=ALU, hatch="////", z=16); axisline(s, org, k, th, -4, zc + 10); axisline(s, org, k, 0, -22, 12)
    for sg in (-1, 1):
        p = tr([(sg * ra, -za)], org, k)[0]; q = tr([(sg * rc, zc)], org, k, th)[0]; spring(s, p, q, color=SPR, lw=0.55, zorder=20)
    return e
def blatt1(pdf):
    s = Sheet("Gelenk Option A – Magnetsitz mit Federkorb", 1, "2 : 1", "Kugel 12,7 und Pfanne wie v12, dazu 3 Zugfedern je Gelenk zwischen Federteller (am Bolzen) und Bund (am Arm)")
    A = K["A_federkorb"]; W = K["winkel"]; thC, thE = max(W["wagen_max"]), max(W["kopf_max"]); k = 2.0
    s.text(15, 279, "Option A – Magnetsitz mit Federkorb: Schnitt durch das Gelenk, gerade und voll geschwenkt", 7.5, bold=True)
    # Wagen gerade
    o1 = (62, 170); joint_A(s, o1, k, 0, 18, 3, 18, 30); s.text(20, 268, "① Wagen-Gelenk, gerade", 5.5, bold=True)
    lead(s, tr([(18, 14)], o1, k)[0], (o1[0] + 48, o1[1] + 38), "Zugfeder, 3 Stück auf Ø 36\n(im Schnitt 2 sichtbar)", color=SPR)
    lead(s, tr([(15, 30)], o1, k)[0], (o1[0] + 48, o1[1] + 70), "Bund am Armrohr, 30 vor der Kugelmitte"); lead(s, tr([(14, -4.5)], o1, k)[0], (o1[0] + 50, o1[1] - 22), "Federteller (Stahl 1,2), unter der\nBolzenschulter geklemmt")
    lead(s, tr([(7, 10)], o1, k)[0], (o1[0] - 46, o1[1] + 40), "Pfanne + Ringmagnet\n10 x 3 x 5 wie v12", ha="left"); lead(s, tr([(-4, -3)], o1, k)[0], (o1[0] - 44, o1[1] - 18), "Kugel 12,7", ha="left")
    # Wagen geschwenkt
    o2 = (180, 170); joint_A(s, o2, k, thC, 18, 3, 18, 30); s.text(140, 268, f"② Wagen-Gelenk, {c(thC)}° geschwenkt (größter Winkel am Wagen)", 5.5, bold=True)
    a = A["wagen_D36"]; s.text(140, 263, f"Federlänge {c(a['L_min'])} … {c(a['L_max'])} (Einbau {c(a['L_einbau'])}); kleinster Abstand Feder / Pfanne {c(a['freiraum']['feder_pfanne'])} mm", 4.0)
    # Kopf geschwenkt
    o3 = (300, 170); joint_A(s, o3, k, thE, 20, 3, 20, 30, ptilt=30.0); s.text(262, 268, f"③ Kopf-Gelenk, {c(thE)}° geschwenkt – Federkorb Ø 40", 5.5, bold=True, color=RED)
    b = A["kopf_D40"]; s.text(262, 263, f"Bolzen 30° zur Platte geneigt, Arm bis 8° flach über der Platte: Bund taucht {c(-b['freiraum']['bund_platte'])} mm ein", 4.0, color=RED)
    q = tr([(20, 30)], o3, k, thE)[0]; circ(s, 3.2, q, 1.0, fc="none", ec=RED, lw=0.7, zorder=70); lead(s, (q[0] + 3, q[1] - 2), (q[0] - 4, q[1] - 30), "Bund und Feder stoßen an die\nGelenkplatte (Oberseite 10\nunter der Kugelmitte)", color=RED, ha="right")
    rows = [("Haltekraft der 3 Federn (Vorspannung je 12 N, 0,5 N/mm)", f"{c(a['halt_min'])} … {c(a['halt_max'])} N", f"{c(b['halt_min'])} … {c(b['halt_max'])} N"),
            ("+ Magnet (v12: 7 N gerechnet; Topfsitz 10 x 6: ca. 15 N)", "7 … 15 N", "7 … 15 N"), ("= Haltekraft gegen Abheben", "42 … 51 N", "41 … 51 N"),
            ("Federweg über den Schwenkbereich", f"{c(a['L_min'])} … {c(a['L_max'])} mm", f"{c(b['L_min'])} … {c(b['L_max'])} mm"),
            ("Querkraft / Rückstellmoment der Federn", f"≤ {c(a['quer_max'])} N / {a['moment_max_Nmm']:.0f} Nmm", f"≤ {c(b['quer_max'])} N / {b['moment_max_Nmm']:.0f} Nmm"),
            ("Kleinster Freiraum Feder – Pfanne / Feder – Kugel", f"{c(a['freiraum']['feder_pfanne'])} / {c(a['freiraum']['feder_kugel'])} mm", f"{c(b['freiraum']['feder_pfanne'])} / {c(b['freiraum']['feder_kugel'])} mm"),
            ("Bund gegen Gelenkplatte", "–", f"{c(b['freiraum']['bund_platte'])} mm (Kollision)"), ("Nachbar-Federkorb am Kopf (Bund – Bund)", "–", f"{c(b['freiraum']['bund_bund'])} mm frei")]
    s.text(15, 104, "Rechenwerte über alle 5677 Lagen (Druckfläche Ø 420, z 0 … 500, Neigung nach Soll, Andocken)", 4.6, bold=True)
    s.table(15, 100, (92, 42, 46), rows, header=("", "Wagen, Korb Ø 36", "Kopf, Korb Ø 40"), fs=3.9, rh=5.0)
    L = K["lasten"]["v12 (Alu-Platte, Alu-Traeger, INDX 345 g lt. Bondtech)"]
    s.note(204, 104, [f"Bedarf (Kopf v12, 1,59 kg): Armzug bis {c(L['ruhe_geneigt'][0])} N in Ruhe (geneigt),", f"{c(L['a5'][0])} N bei 5 m/s², {c(L['a10'][0])} N bei 10 m/s²; Druck bis {c(-L['a10'][1])} N.",
                      "→ Option A hält bei 5 m/s² mit Sicherheit 1,4 … 1,7, bei 10 m/s² nur 1,0 … 1,2.", "", "Bewegung: am Wagen frei (Freiraum ≥ 2 mm). Am Kopf nur, wenn die Kugel 9 mm",
                      "höher über der Platte sitzt (Ø 40) – das ändert Bolzen und Plattenhöhe.", "", "Schwachpunkt Feder: der Weg von 17 … 22 auf 46 … 51 mm passt in keine",
                      "Stahl-Zugfeder, die im kürzesten Zustand noch Platz hat (Schubspannung", "> 1000 N/mm²). Machbar nur mit Seilzug zum Federteller und langer Feder",
                      "am Armrohr – 36 Seile und Federn – oder mit Gummiringen (altern warm).", "", "Urteil: Notlösung für die Wagen-Gelenke, am Kopf nicht empfehlenswert."], fs=4.0, lh=3.9)
    s.save(pdf, os.path.join(O, "ks_blatt1.png"))

# ================================================================ Blatt 2: Option B
def joint_B(s, org, k, th, Rb, rn, e, gam, rsh=5.0, ptilt=0.0, lower=0.0):
    stud(s, org, k, Rb, rn, e, rsh, plate_w=18.0, boss=2 * rsh + 2, ptilt=ptilt, lower=lower)
    g = math.radians(gam); zc_ = -Rb * math.sin(g); ro = Rb + 3.0; rh = Rb + 1.8; zt = Rb * 0.55          # Haltering (Bronze): Kontaktzone Aequator ... gam dahinter
    ring = arc(Rb, 90 + gam, 90, 6) + [(Rb + 0.15, 1.0), (rh, 1.0), (rh, 4.5), (ro, 4.5), (ro, -0.6), (Rb * math.cos(g) + 1.5, zc_ - 1.5), (Rb * math.cos(g) + 0.25, zc_ - 1.5)]
    both(s, ring, org, k, th, fc=BRONZE, hatch="\\\\\\\\", z=16)
    seat = arc(Rb, 22, 58, 8) + [(Rb + 0.1, Rb * math.cos(math.radians(58))), (Rb + 0.1, zt + 3.2), (Rb * math.sin(math.radians(22)), zt + 3.2)]
    both(s, seat, org, k, th, fc=PEEK, hatch="....", z=15)
    both(s, [(1.5, zt + 3.2), (Rb + 0.1, zt + 3.2), (Rb + 0.1, zt + 4.0), (1.5, zt + 4.0)], org, k, th, fc="#6D7C8C", z=15)                         # Wellfeder
    hs = [(-(Rb + 0.15), 1.0), (-rh, 1.0), (-rh, zt + 9.0), (-4, zt + 9.0), (-4, zt + 21), (4, zt + 21), (4, zt + 9.0), (rh, zt + 9.0), (rh, 1.0), (Rb + 0.15, 1.0), (Rb + 0.15, zt + 4.0), (-(Rb + 0.15), zt + 4.0)]
    poly(s, hs, org, k, th, fc=ALU, hatch="////", z=14); tube(s, org, k, th, zt + 9.0, zt + 18); axisline(s, org, k, th, -5, zt + 22); axisline(s, org, k, 0, -e - 13, Rb + 6)
    return zt
def blatt2(pdf):
    s = Sheet("Gelenk Option B – geschlossenes Kugelgelenk", 2, "3 : 1", "Kugel am Bolzen, Gehäuse am Arm; Haltering greift hinter den Äquator der Kugel, Sitzring federnd angestellt")
    B = K["B_geschlossen"]; W = K["winkel"]; thC, thE = max(W["wagen_max"]), max(W["kopf_max"]); k = 3.0; bk, bw, b0, b4 = B["kopf_16_Hals5"], B["wagen_12,7_Hals6_v12-Bolzen"], B["kopf_12,7_Hals6_v12-Bolzen"], B["kopf_12,7_Hals4"]; HP = K["huelle_platte"]["abstand_mm"]
    s.text(15, 279, "Option B – geschlossenes, spielfrei angestelltes Kugelgelenk: Schnitt gerade und voll geschwenkt", 7.5, bold=True)
    o1 = (66, 182); zt = joint_B(s, o1, k, 0, 8.0, 2.5, 11.0, 15.0, ptilt=30.0, lower=3.0); s.text(20, 271, "① Kopf-Gelenk: Kugel Ø 16, Hals Ø 5, gerade", 5.5, bold=True)
    lead(s, tr([(11.5, 2.5)], o1, k)[0], (o1[0] + 44, o1[1] + 22), "Haltering Bronze Ø 22, Feingewinde\nM20 x 0,75, nach dem Einstellen\ngesichert", fs=3.6)
    lead(s, tr([(6.0, 6.3)], o1, k)[0], (o1[0] + 44, o1[1] + 40), "Sitzring PEEK / iglidur", fs=3.6); lead(s, tr([(5.0, zt + 3.6)], o1, k)[0], (o1[0] + 44, o1[1] + 54), "Wellfeder (leichte Anstellung 5 … 10 N,\nHub 0,02 bis Festanschlag)", fs=3.6)
    lead(s, tr([(-9.5, 10)], o1, k)[0], (o1[0] - 50, o1[1] + 50), "Gehäuse Alu,\nZapfen Ø 8 ins\nCFK-Rohr", fs=3.6); lead(s, tr([(-2.5, -9.4)], o1, k)[0], (o1[0] - 50, o1[1] - 30), "Hals Ø 5,\nSchulter 11 unter\nder Kugelmitte", fs=3.6)
    lead(s, tr([(-7.8, -1.2)], o1, k)[0], (o1[0] - 50, o1[1] - 4), f"Halterand 15° hinter dem Äquator:\nÜberdeckung {c(bk['ueberdeckung_radial'])} mm im Radius", fs=3.6)
    o2 = (196, 182); joint_B(s, o2, k, thE, 8.0, 2.5, 11.0, 15.0, ptilt=30.0, lower=3.0); s.text(150, 271, f"② Kopf-Gelenk Ø 16, {c(thE)}° geschwenkt", 5.5, bold=True)
    s.text(150, 266, f"Winkelreserve Hals / Haltering {c(bk['winkelreserve'])}°. Haltering taucht {c(-HP['B Kugel 16, schlanker Haltering D 22'])} mm in die Platte → Oberseite 3 tiefer (rot gestrichelt)", 4.0, color=RED)
    o3 = (322, 182); joint_B(s, o3, k, thC, 6.35, 3.0, 9.0, 19.0, rsh=5.6); s.text(272, 271, f"③ Wagen-Gelenk: Kugel 12,7 (Bolzen v12), {c(thC)}° geschwenkt", 5.5, bold=True)
    s.text(272, 266, f"Halterand 19°; Winkelreserve {c(bw['winkelreserve'])}°; Nase zur Schulter {c(bw['abstand_nase_schulter'])} mm", 4.0)
    rows = [("Kugel / Hals", "Ø 16 / Ø 5 (neuer Bolzen)", "Ø 12,7 / Ø 4 (neuer Bolzen)", "Ø 12,7 / Ø 6 (Bolzen v12)", "Ø 12,7 / Ø 6 (Bolzen v12)"), ("größter Schwenkwinkel in allen Lagen", f"{c(thE)}°", f"{c(thE)}°", f"{c(thC)}°", f"{c(thE)}°"),
            ("Halterand hinter dem Äquator / Überdeckung", f"15° / {c(bk['ueberdeckung_radial'])} mm", f"14° / {c(b4['ueberdeckung_radial'])} mm", f"19° / {c(bw['ueberdeckung_radial'])} mm", f"8° / {c(b0['ueberdeckung_radial'])} mm"),
            ("Winkelreserve bis zum Anschlag", f"{c(bk['winkelreserve'])}°", f"{c(b4['winkelreserve'])}°", f"{c(bw['winkelreserve'])}°", f"{c(b0['winkelreserve'])}°"),
            ("Tragkraft Halterand (Flächenpressung 30 N/mm²)", f"{bk['F_halterand_N']} N", f"{b4['F_halterand_N']} N", f"{bw['F_halterand_N']} N", f"{b0['F_halterand_N']} N"),
            ("Tragkraft Bolzenhals (Biegung, 400 N/mm²)", f"{bk['F_hals_N']} N", f"{b4['F_hals_N']} N", f"{bw['F_hals_N']} N", f"{b0['F_hals_N']} N"),
            ("Reibmoment je 10 N Armzug (μ 0,12)", f"{c(bk['reibmoment_je_10N_Nmm'])} Nmm", f"{c(b4['reibmoment_je_10N_Nmm'])} Nmm", f"{c(bw['reibmoment_je_10N_Nmm'])} Nmm", "–"),
            ("Abstand Haltering / Gelenkplatte v12", f"{c(HP['B Kugel 16, schlanker Haltering D 22'])} mm → Platte 3 tiefer", f"{c(HP['B Kugel 12,7 Hals 4, Haltering D 19'])} mm (knapp frei)", "frei (Wagen)", "–"), ("Urteil", "geeignet (Empfehlung)", "geeignet, Platte bleibt", "geeignet", "nicht geeignet")]
    s.text(15, 108, "Rechenwerte", 4.6, bold=True); s.table(15, 104, (62, 40, 38, 36, 36), rows, header=("", "Kopf: Kugel 16", "Kopf: Kugel 12,7 / Hals 4", "Wagen: Kugel 12,7", "Kopf mit Bolzen v12"), fs=3.7, rh=4.7)
    L = K["lasten"]["v12 (Alu-Platte, Alu-Traeger, INDX 345 g lt. Bondtech)"]
    s.note(232, 106, [f"Bedarf: Zug bis {c(L['a10'][0])} N, Druck bis {c(-L['a10'][1])} N bei 10 m/s² (Kopf v12).", "→ Tragkraft 220 … 400 N und mehr: Sicherheit 5 … 10,", "auch beim Werkzeugwechsel.", "",
                      "Bewegung: Winkel frei in allen 5677 Lagen, Reserve 4 … 6°.", "Aber: der Arm liegt bis auf 8° flach über der Gelenkplatte.", "Der Haltering Ø 22 taucht dann 1 mm ein → Plattenoberseite", "3 mm tiefer setzen (Gelenkebene bleibt). Mit Kugel 12,7 und",
                      "Hals Ø 4 passt es ohne Plattenänderung (0,5 mm Luft).", "", "Spielfrei: Haltering auf Anlage drehen und sichern; Wellfeder", "hält den Sitzring an der Kugel (Festanschlag 0,02 dahinter).", "",
                      "Sonderdrehteile: 12 Gehäuse, 12 Halteringe, 6 Bolzen."], fs=3.9, lh=3.7)
    s.save(pdf, os.path.join(O, "ks_blatt2.png"))

# ================================================================ Blatt 3: weitere Moeglichkeiten + Vergleich
def blatt3(pdf):
    s = Sheet("Gelenke – weitere Möglichkeiten und Vergleich", 3, "2 : 1 / Schema", "C Kreuzgelenk mit Miniaturlagern, D großes Magnetgelenk, E Gewichtsausgleich; Kräfte aller Optionen")
    s.text(15, 279, "Weitere Möglichkeiten", 7.5, bold=True); k = 2.0
    # C Kreuzgelenk: Ansicht in Richtung Achse 1 (links) und in Richtung Achse 2 (rechts)
    s.text(20, 268, "C  Kreuzgelenk mit 4 Rillenkugellagern + Drehlager im Arm (Schema, 2 : 1)", 5.5, bold=True)
    for (ox, ttl, side) in ((56, "Blick längs Achse 1", 0), (150, "Blick längs Achse 2", 1)):
        o = (ox, 200); s.text(ox - 22, 166, ttl, 4.2)
        poly(s, [(-16, -10), (16, -10), (16, -14), (-16, -14)], o, k, fc=ALU, hatch="////", z=4)
        if side == 0:
            both(s, [(7, -10), (11, -10), (11, 4), (7, 4)], o, k, fc=ALU, z=6); poly(s, [(-7, -3), (7, -3), (7, 3), (-7, 3)], o, k, fc=STEEL, z=8)            # Gabel an der Platte, Kreuz
            for sg in (-1, 1): poly(s, [(sg * 7, -2), (sg * 11, -2), (sg * 11, 2), (sg * 7, 2)], o, k, fc="#6D7C8C", z=9)
            line(s, (-14, 0), (14, 0), o, k, color="0.35", lw=0.25, ls=(0, (9, 2, 1.5, 2)), zorder=40); circ(s, 2.0, o, k, fc="#6D7C8C", ec="k", lw=0.3, zorder=10)
            poly(s, [(-3, 0), (3, 0), (3, 14), (4, 14), (4, 26), (-4, 26), (-4, 14), (-3, 14)], o, k, 25, fc=ALU, z=7, alpha=0.9); tube(s, o, k, 25, 26, 33); axisline(s, o, k, 25, 0, 37)
            lead(s, tr([(11, 1)], o, k)[0], (o[0] + 32, o[1] - 12), "Achse 2 (plattenfest),\n2 Lager MR84 in der Gabel", fs=3.5); lead(s, tr([(0, 20)], o, k, 25)[0], (o[0] + 34, o[1] + 30), "Drehlager im Arm\n(2 x MR105, nur an\neinem Armende)", fs=3.5)
        else:
            poly(s, [(-3.5, -10), (3.5, -10), (3.5, 3), (-3.5, 3)], o, k, fc=ALU, z=6); circ(s, 3.0, o, k, fc=STEEL, ec="k", lw=0.3, zorder=8)
            both(s, [(4, -3), (7, -3), (7, 14), (4, 14)], o, k, 0, fc=ALU, z=7); poly(s, [(-7, 10), (7, 10), (7, 14), (4, 14), (4, 26), (-4, 26), (-4, 14), (-7, 14)], o, k, fc=ALU, z=7); tube(s, o, k, 0, 26, 33)
            line(s, (-12, 0), (12, 0), o, k, color="0.35", lw=0.25, ls=(0, (9, 2, 1.5, 2)), zorder=40); axisline(s, o, k, 0, -6, 37)
            for sg in (-1, 1): poly(s, [(sg * 4, -2), (sg * 7, -2), (sg * 7, 2), (sg * 4, 2)], o, k, fc="#6D7C8C", z=9)
            lead(s, tr([(7, 1)], o, k)[0], (o[0] + 26, o[1] + 12), "Achse 1 (am Arm),\n2 Lager MR84", fs=3.5)
    Cc = K["C_kreuzgelenk"]; bE = max(r["beta_max"] for r in Cc["kopf"]); aE = max(max(abs(x) for x in r["alpha"]) for r in Cc["kopf"]); bC = max(r["beta_max"] for r in Cc["wagen"]); aC = max(max(abs(x) for x in r["alpha"]) for r in Cc["wagen"])
    s.note(20, 150, [f"Nötige Winkel bei bester Ausrichtung der Achse 2: Kopf ±{c(aE)}° um Achse 2 und ±{c(bE)}° um Achse 1,", f"Wagen ±{c(aC)}° / ±{c(bC)}°. Eine Gabel mit 60° Freigang um Achse 1 reicht; Achse 2 ist bis ±80° frei.",
                     "Tragkraft: MR84 (4 x 8 x 3) statisch ca. 140 N je Lager (Katalog-Richtwert) → 2 Lager, Sicherheit 2: ca. 140 N.", "Spielfrei durch angestellte Lagerpaare, fast keine Reibung, sehr steif. Masse je Gelenk etwa wie heute (ca. 20 g).",
                     "Aufwand: 12 Kreuze, 24 Gabeln, 60 Lager; Ausrichtung jeder Achse 2 ist Teil der Geometrie (liegt in kraft12.json)."], fs=3.9, lh=3.8)
    # D grosses Magnetgelenk
    o = (290, 202); s.text(232, 268, "D  Großes Magnetgelenk: Kugel 19,05 im Topfmagnet-Sitz (2 : 1)", 5.5, bold=True); Rb = 9.525; e = 13.0
    stud(s, o, k, Rb, 3.0, e, 5.6, plate_w=24.0); rsi, rso, rm, Lm, bt = 7.8, 12.0, 7.5, 8.0, 3.0; g0 = 0.2; zs = math.sqrt(Rb ** 2 - rsi ** 2); zf = Rb + g0
    pot = [(rsi, zs), (rso, zs), (rso, zf + Lm + bt), (-rso, zf + Lm + bt), (-rso, zs), (-rsi, zs), (-rsi, zf + Lm), (rsi, zf + Lm)]
    poly(s, pot, o, k, 20, fc=STEEL, hatch="\\\\\\\\", z=14); poly(s, [(-rm, zf), (rm, zf), (rm, zf + Lm), (-rm, zf + Lm)], o, k, 20, fc=MAG, z=15)
    poly(s, [(-4, zf + Lm + bt), (4, zf + Lm + bt), (4, zf + Lm + bt + 10), (-4, zf + Lm + bt + 10)], o, k, 20, fc=ALU, hatch="////", z=13); tube(s, o, k, 20, zf + Lm + bt, zf + Lm + bt + 9); axisline(s, o, k, 20, 0, zf + Lm + bt + 12)
    lead(s, tr([(4, zf + 4)], o, k, 20)[0], (o[0] + 44, o[1] + 44), "Scheibenmagnet 15 x 8\nN45SH", fs=3.5); lead(s, tr([(rso, zf + 4)], o, k, 20)[0], (o[0] + 50, o[1] + 22), "Stahltopf Ø 24,\nKugel sitzt auf der Topfkante", fs=3.5)
    Dm = K["D_magnet_gross"]; rows = [(n.replace(" - ", ": "), f"{c(v['modell_N'])}", f"{c(v['erwartet_N'])}", f"{c(v['kugel_g'])} + {c(v['topf_magnet_g'])}") for n, v in Dm.items() if isinstance(v, dict)]
    s.table(232, 148, (74, 24, 26, 44), rows, header=("Magnetsitz (0,1 mm abgehoben)", "Modell N", "erwartet N", "Kugel + Topf g"), fs=3.7, rh=4.6)
    s.text(232, 122, "erwartet = Modell × 0,75 (Abgleich mit Katalogwert, keine Sättigung im Modell) × 0,93 (80 °C).", 3.6, color="0.3")
    # Vergleich
    L = K["lasten"]["v12 (Alu-Platte, Alu-Traeger, INDX 345 g lt. Bondtech)"]; Ll = K["lasten"]["leichter Kopf (Platte 0,20 kg, Traeger 0,10 kg)"]; E = K["E_gewichtsausgleich"]
    s.text(15, 116, f"Vergleich – Bedarf: Zug {c(L['a5'][0])} N bei 5 m/s², {c(L['a10'][0])} N bei 10 m/s² (leichter Kopf: {c(Ll['a5'][0])} / {c(Ll['a10'][0])} N); Druck fast gleich groß; Werkzeugwechsel zusätzlich bis 1,5 N je N am Werkzeug", 4.4, bold=True)
    rows = [("v12: Ringmagnet 10 x 3 x 5", "7 N", "0,2", "frei bis 95°", "–", "trägt nicht einmal das Kopfgewicht bei geneigtem Kopf"),
            ("A  Magnetsitz + Federkorb", "41 … 51 N", "1,4 … 1,7", "Wagen frei; Kopf nur mit 9 mm\nhöherem Bolzensockel", "+36 Federn", "Federweg zu groß für Stahlfedern; Notlösung am Wagen"),
            ("B  geschlossenes Kugelgelenk", "≥ 400 N", "> 10", "Winkel frei (Reserve 4 … 6°);\nKopfplatte 3 mm tiefer oder Kugel 12,7 / Hals 4", "Kopf +8 g je Gelenk", "empfohlen: einfach, formschlüssig, spielfrei einstellbar"),
            ("C  Kreuzgelenk mit Lagern", "ca. 140 N", "ca. 5", f"frei (±{c(aE)}° / ±{c(bE)}° nötig)", "etwa wie heute", "technisch am besten (keine Reibung), aber viele Teile"),
            ("D  Magnet groß, Kugel 19 / 25", f"{c(Dm['Kugel 19,05 - Scheibe 15 x 8 im Topf D 24']['erwartet_N'])} / {c(Dm['Kugel 25,4 - Scheibe 20 x 10 im Topf D 32']['erwartet_N'])} N", "1,3 / 2,4", "Winkel frei; Topf Ø 24 taucht 1 mm in die Platte", "+0,7 … 1,8 kg gesamt", "zu schwer; der schwerere Kopf braucht wieder mehr Haltekraft"),
            ("E  Gewichtsausgleich (Federzug 45 N zur Decke)", f"Restzug {c(E['45 N']['zug_a5_max'])} N bei 5 m/s²", "–", "frei", "Federzug + Seil", "senkt den Zug nur von 29 auf 17 N, macht ihn nicht zu Druck – allein keine Lösung"),
            ("Kaufteile: Gelenkköpfe, Winkelgelenke DIN 71802", "> 500 N", "–", "nur ±13 … 25°", "–", "Schwenkwinkel reicht nicht (nötig 52° / 38°)")]
    s.table(15, 111, (62, 34, 22, 50, 34, 118), rows, header=("Option", "Haltekraft gegen Zug", "Sicherheit\nbei 5 m/s²", "Bewegung (52° Kopf / 38° Wagen)", "Mehrmasse", "Bemerkung"), fs=3.7, rh=4.4)
    s.save(pdf, os.path.join(O, "ks_blatt3.png"))

# ================================================================ Blatt 4: Kopf-Werkstoffe
def blatt4(pdf):
    import cadquery as cq
    from . import kopf_fe12 as KF, head12 as H
    s = Sheet("Kopf – Platte und Träger: Werkstoffe", 4, "1 : 2 / 2 : 1", "FE-Vergleich (Eigenfrequenz des Kopfes bei starren Armen), Bolzenbefestigung in Kunststoff und in CFK-Sandwich")
    s.text(15, 279, "Kopf: Bauweisen im Vergleich (FE, Tetraeder 2. Ordnung, INDX als 0,405-kg-Block)", 7.5, bold=True)
    u = (0.7071, -0.7071, 0.0); Pt = PM(u, (0.4082, 0.4082, 0.8165)); Pb = PM(u, (-0.4082, -0.4082, 0.8165)); ref = (50.0, 0.0, 120.0)
    view(s, 78, 205, 0.36, Pt, ref, 150, 120, single(KF.clean_plate(10.0), "#B9C4D0", fine=False) + single(H.carrier(), "#8FB0E0", fine=False), label="① Stand v12: Platte 10 + Träger, Alu 7075 (0,83 kg)")
    view(s, 186, 205, 0.36, Pb, ref, 150, 120, single(KF.concept_plate(5.0, 22.0, 4.0), "#F0A85A", fine=False) + single(KF.concept_carrier(8.0, H.M.H_FRAME - 32.0), "#F5C48A", fine=False), label="② Konzept gedruckt: Haut 5 + Rippen 22, Träger Wand 8 (von unten)")
    # Detail Bolzenbefestigung
    k = 2.0; o = (262, 236); s.text(232, 268, "③ Bolzen in gedruckter Platte: Durchgangsschraube mit Stützhülse (2 : 1)", 5.0, bold=True)
    poly(s, [(-15, -9), (15, -9), (15, -14), (9, -14), (9, -31), (-9, -31), (-9, -14), (-15, -14)], o, k, fc=PLAST, hatch="....", z=4)
    both(s, [(2.6, -9), (5.0, -9), (5.0, -31), (2.6, -31)], o, k, fc=STEEL, hatch="\\\\\\\\", z=6); poly(s, [(-2.5, -9), (2.5, -9), (2.5, -38), (-2.5, -38)], o, k, fc=STEEL, z=7)
    poly(s, [(-7.5, -31), (7.5, -31), (7.5, -32.2), (-7.5, -32.2)], o, k, fc=STEEL, z=7); poly(s, [(-4.5, -32.2), (4.5, -32.2), (4.5, -36.4), (-4.5, -36.4)], o, k, fc="#9AA3AD", z=8)
    poly(s, [(-2.5, -5.8), (2.5, -5.8), (2.5, -7), (5.6, -7), (5.6, -9), (-5.6, -9), (-5.6, -7), (-2.5, -7)], o, k, fc=STEEL, z=7); circ(s, 8.0, o, k, fc=STEEL, ec="k", lw=0.4, zorder=8)
    lead(s, tr([(4, -20)], o, k)[0], (o[0] + 36, o[1] - 34), "Stützhülse Stahl 10 x 5,2 x 22:\ndie Vorspannung läuft durch\ndie Hülse, nicht durch Nylon", fs=3.5); lead(s, tr([(6, -32)], o, k)[0], (o[0] + 36, o[1] - 66), "Scheibe Ø 15 +\nSicherungsmutter M5", fs=3.5)
    lead(s, tr([(-12, -20)], o, k)[0], (o[0] - 22, o[1] - 70), "Butzen Ø 18 unter\njedem Bolzen", fs=3.5, ha="right")
    o = (366, 236); s.text(336, 262, "④ CFK-Sandwich mit Hartpunkt", 5.0, bold=True)
    poly(s, [(-17, -9.5), (17, -9.5), (17, -10.5), (-17, -10.5)], o, k, fc=CFK, z=5); poly(s, [(-17, -18.5), (17, -18.5), (17, -19.5), (-17, -19.5)], o, k, fc=CFK, z=5); poly(s, [(-17, -10.5), (17, -10.5), (17, -18.5), (-17, -18.5)], o, k, fc="#F4F1E6", hatch="xxx", z=4)
    poly(s, [(-8, -9), (8, -9), (8, -9.5), (6, -9.5), (6, -19.5), (-6, -19.5), (-6, -9.5), (-8, -9.5)], o, k, fc=ALU, hatch="////", z=6); poly(s, [(-2.5, -9), (2.5, -9), (2.5, -18), (-2.5, -18)], o, k, fc=STEEL, z=7)
    poly(s, [(-2.5, -5.8), (2.5, -5.8), (2.5, -7), (5.6, -7), (5.6, -9), (-5.6, -9), (-5.6, -7), (-2.5, -7)], o, k, fc=STEEL, z=7); circ(s, 8.0, o, k, fc=STEEL, ec="k", lw=0.4, zorder=8)
    lead(s, tr([(7, -14)], o, k)[0], (o[0] + 8, o[1] - 56), "Alu-Buchse Ø 12 mit Bund,\nM5, mit Epoxid in beide\nDecklagen geklebt", fs=3.5); lead(s, tr([(-15, -14.5)], o, k)[0], (o[0] - 14, o[1] - 56), "Kern 8 (Schaum / Wabe),\nDecklagen CFK 2 x 1 mm", fs=3.5, ha="right")
    # Tabelle
    def r(key, name, bem):
        v = FE[key]; m = v["masse_kg"]; return (name, f"{(m['plate'] + m['carrier']) * 1000:.0f} g", f"{v['f_Hz'][0]:.0f} Hz", f"{c(v['duese_um_je_ms2_y'])} µm", bem)
    PA, PW, GF, CF, PP, AL = "PA12 SLS (20 Grad C)", "PA12 SLS (60 Grad C, E halbiert - Annahme)", "PA12-GF SLS (PA 3200 GF)", "PA-CF FDM (E 5 GPa in der Schichtebene)", "PPA-CF / PPS-CF FDM (E 8 GPa)", "Alu 7075"
    SW = "CFK-Sandwich 10 (2 x 1 mm CFK, Kern 8) - Ersatzwerte"; TA = "Alu 7075 mit Taschen (Haut 3, Rippen 3 / 25) - Ersatzwerte"
    rows = [r(f"v12 | Platte: {AL} | Traeger: {AL}", "① v12: Platte + Träger Alu 7075", "Ausgangslage – steif, aber schwer"),
            r(f"v12 | Platte: {TA} | Traeger: {AL}", "Platte Alu mit Taschen (Haut 3, Rippen), Träger Alu", "einfachster Schritt, keine neuen Verfahren"),
            r(f"v12 | Platte: {SW} | Traeger: {AL}", "Platte CFK-Sandwich 10, Träger Alu", "beste Platte: −0,46 kg; Kernschub nicht im Modell"),
            r(f"wand8 | Platte: {SW} | Traeger: {PP}", "Platte CFK-Sandwich, Träger PPA-CF / PPS-CF gedruckt (Wand 8)", "leichteste Lösung, die steif genug bleibt (Empfehlung)"),
            r(f"wand8 | Platte: {SW} | Traeger: {GF}", "Platte CFK-Sandwich, Träger PA12-GF SLS (Wand 8)", "grenzwertig"),
            r(f"v12 | Platte: Magnesium AZ31 | Traeger: Magnesium AZ31", "Platte + Träger Magnesium, Geometrie v12", "möglich, aber teuer zu fräsen"),
            r(f"v12 | Platte: {PA} | Traeger: {PA}", "Geometrie v12 komplett PA12 SLS", "zu weich"),
            r(f"rippen22 | Platte: {PA} | Traeger: {PA}", "② verrippt, komplett PA12 SLS", "zu weich (liegt im Bereich der Antriebsschwingung)"),
            r(f"rippen22 | Platte: {PW} | Traeger: {PW}", "② verrippt, PA12 SLS bei 60 °C (E halbiert, Annahme)", "zu weich"),
            r(f"rippen22 | Platte: {GF} | Traeger: {GF}", "② verrippt, PA12-GF SLS", "knapp"),
            r(f"rippen22 | Platte: {CF} | Traeger: {CF}", "② verrippt, PA-CF FDM (E 5 GPa)", "Funktionsmuster / Prototyp"),
            r(f"rippen22 | Platte: {PP} | Traeger: {PP}", "② verrippt, PPA-CF / PPS-CF FDM (E 8 GPa)", "brauchbar bis etwa 5 m/s²")]
    s.text(15, 138, "Ziel: Eigenfrequenz des Kopfes deutlich über der Antriebsschwingung (33 … 58 Hz mit Stahlcord-Riemen) – also ≥ 100 Hz", 4.4, bold=True)
    s.table(15, 133, (96, 26, 30, 36, 72), rows, header=("Bauweise", "Platte + Träger", "1. Eigenfrequenz", "Düse je 1 m/s² quer", "Urteil"), fs=3.7, rh=4.3)
    s.note(280, 133, ["Bolzen in Kunststoff: nötige Schraubenkraft ca. 250 N", "dauernd (Kippmoment des schräg ziehenden Arms, S 2).", "Einschmelzgewinde M5 hält das kalt, aber die Vorspannung",
                      "kriecht bei 50 … 60 °C weg → Durchgangsschraube mit", "Stützhülse (③) oder Einsatz mit Bund von der Gegenseite.", "", "INDX-Kopf selbst: nicht verkleinerbar (Bondtech-Einheit,",
                      "345 g mit Werkzeug, ca. 152 hoch). Kleiner wird nur der", "Träger – oder die Gelenkebene rückt tiefer (neue Kinematik).", "", "E-Module der Kunststoffe sind Datenblatt-Richtwerte;",
                      "FDM quer zur Schicht deutlich weniger."], fs=3.8, lh=3.7)
    s.save(pdf, os.path.join(O, "ks_blatt4.png"))

# ================================================================ Blatt 5: Antrieb + Kraftpruefung
def blatt5(pdf):
    s = Sheet("Antrieb und Kraftprüfung des ganzen Druckers", 5, "–", "Riemen mit Datenblattwerten, Motor NEMA 17 60 mm, alle Lastpfade: Last gegen Tragfähigkeit")
    s.text(15, 279, "Riemen und Motor (NEMA 17, 60 mm, 0,83 Nm, 48 V; Kopf v12 1,59 kg / leichter Kopf 1,06 kg)", 7.0, bold=True)
    rows = []
    for r in K["riemen"]:
        rows.append((r["riemen"], f"{r['EA_kN']:.0f} kN", f"{r['Fzul_N']:.0f} N" if r["Fzul_N"] else "–", f"{r['scheibe'].replace('.', ',')}", f"{r['mm_je_U']:.0f} mm", f"{r['k_motor_N_mm']:.0f}", f"{r['f_mit_motor_v12'][0]:.0f} … {r['f_mit_motor_v12'][1]:.0f}", f"{r['f_mit_motor_leicht'][0]:.0f} … {r['f_mit_motor_leicht'][1]:.0f}",
                     f"{r['a_sinnvoll_v12'][0]:.0f} … {r['a_sinnvoll_v12'][1]:.0f}", f"{r['a_max_motor']:.0f}" if r["a_max_motor"] else "< 3000"))
    s.table(15, 273, (58, 22, 20, 30, 18, 24, 30, 30, 40, 30), rows, header=("Riemen", "Dehnsteifig-\nkeit c_spez", "zul. Zug", "kleinste Scheibe", "Weg je U", "Motorfeder\nN/mm", "1. Eigenfrequenz\nKopf v12, Hz", "1. Eigenfrequenz\nleichter Kopf, Hz", "sinnvolle Beschleunigung\nmm/s² (Kopf v12)", "Motorgrenze\nmm/s² (S 2)"), fs=3.7, rh=4.3)
    s.note(322, 273, ["Empfehlung: BRECO AT3, 10 mm, Stahlcord,", "Meterware, Scheibe 22 Zähne.", "8-mal steifer als GT2 9 mm; die Eigen-", "frequenz steigt von 14 … 25 auf 33 … 50 Hz.",
                      "Danach ist nicht mehr der Riemen die", "weichste Feder, sondern das Magnetfeld", "des Schrittmotors – größere Scheiben", "(AT5, ATL5) machen es deshalb schlechter.",
                      "PU-Riemen: Einsatz bis 80 °C."], fs=3.8, lh=3.7)
    s.text(15, 214, "Kraftprüfung: alle Lastpfade", 7.0, bold=True)
    col = {"NICHT TRAGFÄHIG": "#F6C7C7", "KRITISCH": "#F6C7C7", "ZU WEICH": "#FBE3B5", "PRÜFEN": "#FBE3B5", "OFFEN": "#FBE3B5", "GRENZE": "#FBE3B5", "NICHT GEPRÜFT": "#E6E6E6"}
    import textwrap
    rows, fills = [], []
    for a in K["audit"]:
        rows.append(tuple("\n".join(textwrap.wrap(str(a[kk]), w)) for kk, w in (("stelle", 34), ("last", 40), ("tragfaehigkeit", 46), ("sicherheit", 12), ("urteil", 17), ("bemerkung", 74)))); fills.append(col.get(a["urteil"], "white"))
    s.table(15, 209, (56, 66, 76, 20, 30, 142), rows, header=("Stelle", "Last", "Tragfähigkeit", "Sicherheit", "Urteil", "Bemerkung"), fs=3.35, rh=3.25, fills=fills)
    s.save(pdf, os.path.join(O, "ks_blatt5.png"))
def main():
        fn = os.path.join(O, "D5X-TC_v12_Kraftstudie_Zeichnungen.pdf"); which = [int(a) for a in sys.argv[1:]] or [1, 2, 3, 4, 5]
        with PdfPages(fn if len(which) == 5 else os.path.join(O, "ks_test.pdf")) as pdf:
            for i in which: globals()[f"blatt{i}"](pdf); print("Blatt", i, flush=True)

if __name__ == "__main__": main()
