"""D5X-TC v7 - Zeichnungssatz (A3) aus dem CAD-Zwilling.  python3 -m v7.sheets7 [blattnummern]"""
import json, math, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle, FancyArrowPatch
from . import machine7 as P
from . import cad7
from v5 import rend5, dwg5
from v5.dwg5 import View4
from v3.dwg3 import W, H, PH, DS
M = cad7.M; OUT = cad7.OUT; VAR = P.VAR; NS = 8
def J(name):
    fn = os.path.join(OUT, name); return json.load(open(fn)) if os.path.exists(fn) else {}
ST = J(f"study_{VAR}_tube.json"); SM = J(f"study_{VAR}_map.json"); CL = J(f"clash_report_{VAR}.json")
KIN = ST.get("kin", {}); TB = ST.get("tube", {})
T10 = J(f"tube10_{VAR}.json").get("sum", {})
if P.TOP: KIN = SM.get("kin", {})
APEX = max(T10.get("park", {}).get("apex", [0]))
def de(x, n=2): return f"{x:.{n}f}".replace(".", ",")
TITLE = {"v7": "D5X-TC v7  |  Sechseck, Docks vorn (freie Neigung), 2 Trockenboxen vorn links / rechts", "v8": "D5X-TC v8  |  wie v7, überarbeitet (siehe Blatt 8)",
         "v9": "D5X-TC v9  |  INDX 60 vor der Plattenmitte, Arme 570, Schläuche frei (Blatt 8)",
         "v10": "D5X-TC v10  |  Schläuche in Bögen von oben, kurze Front, Wanne am Boden (Blatt 8)", "v11": "D5X-TC v11 (Konzept)"}[VAR]
class Sheet(dwg5.Sheet):
    def __init__(self, title, number, scale, no, subtitle=""):
        self.fig = plt.figure(figsize=(W / 25.4, H / 25.4)); self.ax = ax = self.fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, W); ax.set_ylim(0, H); ax.set_aspect("equal"); ax.axis("off")
        ax.add_patch(Rectangle((10, 10), W - 20, H - 20, fill=False, lw=0.8, zorder=95))
        x0, y0, w, h = W - 10 - 150, 10, 150, 26
        ax.add_patch(Rectangle((x0, y0), w, h, fc="white", ec="k", lw=0.6, zorder=90))
        for xx in (x0 + 96, x0 + 122): ax.plot([xx, xx], [y0, y0 + h], color="k", lw=0.3, zorder=91)
        ax.plot([x0, x0 + w], [y0 + 13, y0 + 13], color="k", lw=0.3, zorder=91)
        Tx = lambda x, y, s, fs=5.5, **k: ax.text(x, y, s, fontsize=fs, zorder=92, va="center", **k)
        Tx(x0 + 2, y0 + 21.5, title, 9.0, fontweight="bold"); Tx(x0 + 2, y0 + 16, subtitle, 4.4, color="0.25")
        Tx(x0 + 2, y0 + 8.5, TITLE, 4.6); Tx(x0 + 2, y0 + 3.5, f"Entwurf {VAR} – zur Rückmeldung", 5.0, color="#C00000")
        Tx(x0 + 98, y0 + 19.5, number, 6.5, fontweight="bold"); Tx(x0 + 98, y0 + 15, "Maßstab " + scale, 4.6)
        Tx(x0 + 98, y0 + 8.5, "2026-11-30", 5.0); Tx(x0 + 98, y0 + 3.5, "Maße in mm", 4.6)
        Tx(x0 + 124, y0 + 19.5, f"Blatt {no} / {NS}", 6.5, fontweight="bold"); Tx(x0 + 124, y0 + 6.5, "A3", 9, color="0.5"); self.no = no
def adim(v, A, B, off, text=None, fs=4.4, color="k"):
    a, b = v.p2(A), v.p2(B); d = (b - a) / np.linalg.norm(b - a); n = np.array([-d[1], d[0]]) * off; p, q = a + n, b + n
    for e in (a, b): v.ax.plot([e[0], e[0] + n[0] * 1.08], [e[1], e[1] + n[1] * 1.08], color=color, lw=0.18, zorder=65)
    v.ax.add_patch(FancyArrowPatch(p, q, arrowstyle="<|-|>", mutation_scale=3.2, lw=0.25, color=color, zorder=66, shrinkA=0, shrinkB=0))
    rot = math.degrees(math.atan2(d[1], d[0])); rot = rot + 180 if (rot > 90 or rot <= -90) else rot
    m = (p + q) / 2 + np.array([-d[1], d[0]]) * (0.9 if off > 0 else -0.9)
    v.ax.text(m[0], m[1], text if text is not None else f"{np.linalg.norm(b - a) / v.k:.0f}", fontsize=fs, ha="center", va="center", rotation=rot, color=color, zorder=67, bbox=dict(fc="white", ec="none", pad=0.15, alpha=0.85))
def level(v, P0, du, txt, fs=4.2, color="0.25"):
    q = v.p2(P0); v.ax.plot([q[0], q[0] + du], [q[1], q[1]], color=color, lw=0.2, ls=(0, (6, 2)), zorder=64)
    v.ax.text(q[0] + du + (0.8 if du > 0 else -0.8), q[1], txt, fontsize=fs, color=color, ha="left" if du > 0 else "right", va="center", zorder=66)
def vline(v, Pts, **kw): return v.line(np.asarray(Pts, float), **kw)
NOPAN = lambda p: p["grp"] not in ("paneel", "tuer")
INNER = lambda p: p["grp"] not in ("paneel", "tuer", "haube")
_b = {}
def B(pose="ref", full=True):
    if (pose, full) not in _b: _b[(pose, full)] = cad7.build(pose, full)
    return _b[(pose, full)]
xl, xr, yf, yr = P.HO[:, 0].min(), P.HO[:, 0].max(), P.HO[:, 1].min(), P.HO[:, 1].max()
FIX = [cad7.plen(cad7.tube_fixed(k)) / 1000 for k in range(P.N_TOOLS)]; FIXT = f"{de(min(FIX),2)} … {de(max(FIX),2)} m"
V8 = P.V8; V9 = P.V9; V10 = P.V10
_tv = [v for nm in ("unten", "oben") for v in SM.get("tilt", {}).get(nm, {}).values() if isinstance(v, (int, float))] or [0, 0]
TILT_TXT = f"{de(min(_tv),1).replace(',0','')} … {max(_tv):.0f}°"
DATA = [
    ("Grundform", "Sechseck, Basis folgt der Kontur (6 Rollen)"),
    ("Außen über alles", f"{P.BB[1]-P.BB[0]:.0f} × {P.BB[3]-P.BB[2]:.0f} × {P.HEIGHT:.0f}"),
    ("Hülle / belegte Fläche", f"{xr-xl:.0f} × {yr-yf:.0f};  {de(P.A_HEX)} / {de(P.A_ALL)} m²"),
    ("Kammer", f"≈ {de(P.A_IN*(P.Z_CEIL-P.Z_FLOOR)/1000,2)} m³, innen z {P.Z_FLOOR+30:.0f} … {P.Z_CEIL:.0f}"),
    ("Druckraum", f"{P.PX:.0f} × {P.PY:.0f} × {P.PZ:.0f}, Bett 3-PRS ± 15°, mittig"),
    ("Delta", f"Türme R {P.TOW_R:.0f}, Wagengelenke R 290 ± 40, Arme {P.ARM_L:.0f}"),
    ("Wagenhub / Armwinkel", f"{KIN.get('zc',[0,0])[0]:.0f} … {KIN.get('zc',[0,0])[1]:.0f};  max. {de(KIN.get('theta',0),1)}°"),
    ("Kopf", f"Dreieck wie v5, INDX {P.E_OFF:.0f} vor der Plattenmitte (zur Tür)" if V9 else "v5 unverändert (Dreieck, 6 Gelenke, Führungsbogen je Tool)"),
    ("Docks", f"{P.N_SLOTS} Plätze ({P.N_TOOLS} belegt), Teilung {P.PITCH:.0f}, Reihe y {de(P.Y_ROW,1)}, Düsen z {P.Z_TIP:.0f}"),
    ("Neigung Kopf", (f"{TILT_TXT}: Ecken {de(cad7.KH,1).replace(',0','')} / {de(cad7.KV,1)}°, Mitte 35° (Karte Blatt 8)" if V9 else "27,5 … 35° im ganzen Druckraum (Karte Blatt 8)")),
    ("Filament", f"2 Trockenboxen, je {P.BOX_USED} Spulen + {P.BOX_N-P.BOX_USED} Reserveplatz"),
    ("Schlauch je Tool", (f"fest {FIXT} an der Wand + frei {de(P.TUBE_L/1000,2)} m im Bogen, von oben ins Tool" if V10 else f"fest {FIXT} + frei 0,85 m + Bogen 0,13 m" + (", ohne Trennbleche" if V9 else ""))),
    ("Türen", f"Front {P.HI[4][0]-P.HI[3][0]:.0f} breit: unten z {P.Z_DOOR[0]:.0f} … {P.Z_DOOR[1]:.0f}, oben {P.Z_DOOR[2]:.0f} … {P.Z_DOOR[3]:.0f}"),
    ("Elektrik", f"E-Box {P.EBOX[0]:.0f} × {P.EBOX[3]-P.EBOX[2]:.0f} × {P.EBOX[1]:.0f} hinten rechts"),
]

def sheet1(pdf):
    s = Sheet("Übersicht", "D5X-700", "1 : 13", 1, "Isometrien des CAD-Modells, Kenndaten")
    parts, info = B("ref"); k = 1 / 13.0
    for (az, ox, lab) in ((-32.0, 16, "von vorn links"), (148.0, 160, "von hinten rechts")):
        v = View4(s, (ox + 900 * k, 44 + 700 * k), k, rend5.iso(az, 22.0), f"Isometrie {lab}", (ox, 280)); v.render(parts, (-900, 900, -700, 1700), None)
    x0 = 304
    s.text(x0, 280, f"Kenndaten {VAR}", 6.4, bold=True)
    y = s.table(x0, 276, (30, 74), DATA, fs=4.2, rh=3.6, bold_first=True)
    if V10:
        s.text(x0, y - 6, "Was sich gegenüber v9 ändert", 6.0, bold=True)
        s.note(x0, y - 11.5, [
            "• Filament wie in deiner Skizze: je Seite 4 Schläuche",
            "   innen an der schrägen Wand hoch, im Bogen über die",
            "   Reihe und von oben ins Tool (Blatt 5).",
            "• Am Tool nur noch ein kurzer, steiler Führungsbogen",
            "   (53 statt 89 mm nach vorn), Platte vorn geschlitzt.",
            "• Frontwand 121 mm näher an der Dockreihe: schräge",
            f"   Seiten innen {P.face_frame(5)[3]:.0f} statt 402 lang, Tiefe {P.BB[3]-P.BB[2]:.0f}",
            "   statt 1089. Dockleiste auf 2 Konsolen am Türsturz.",
            f"• Teilewanne {P.TRAY[0]:.0f} × {P.TRAY[1]:.0f} × {P.TRAY[2]:.0f} steht auf dem Kammer-",
            "   boden vor dem Bett.",
            "• Unverändert: Kopf-Kinematik, Arme 570, Höhe,",
            "   Neigung, 8 Dockplätze.",
        ], fs=4.3, lh=3.5)
    elif V9:
        s.text(x0, y - 6, "Was sich gegenüber v8 ändert", 6.0, bold=True)
        s.note(x0, y - 11.5, [
            f"• INDX sitzt {P.E_OFF:.0f} mm vor der Plattenmitte (zur Tür): die",
            "   Platte ragt vorn kaum noch über die Düse, und der",
            f"   Kopf greift {P.E_OFF:.0f} mm weniger weit zum Dock.",
            f"• Arme {P.ARM_L:.0f} statt 660, Dockreihe 25 zurück:",
            f"   Höhe {P.HEIGHT:.0f} statt 1951, Tiefe {P.BB[3]-P.BB[2]:.0f} statt 1120.",
            f"• Neigung {TILT_TXT} statt 27,5 … 35°: in den Ecken",
            "   begrenzen die Gelenkwinkel der kurzen Arme.",
            "• Keine Trennbleche mehr: die Schläuche hängen frei",
            "   über der Dockreihe (wie beim Prusa XL).",
            f"• Teilewanne {P.TRAY[0]:.0f} × {P.TRAY[1]:.0f} × {P.TRAY[2]:.0f} vorn am Bett statt",
            "   der großen Wanne am Boden.",
            f"• Wagen fahren bis z {KIN.get('zc',[0,0])[0]:.0f} herunter (v8: 665); 8 Dockplätze.",
            "• Bett-Hüllraum im Modell gedreht: 377 in Bandrichtung.",
        ], fs=4.3, lh=3.5)
    elif V8:
        s.text(x0, y - 6, "Was sich gegenüber v7 ändert", 6.0, bold=True)
        s.note(x0, y - 11.5, [
            "• Wandrichtungen neu gerechnet: Seitenwände fast parallel",
            "   (12,5°), schräge Wände 22,5° steiler. Die Hülle ist",
            f"   {xr-xl:.0f} statt 1069 breit, über alles {P.BB[1]-P.BB[0]:.0f} statt 1069.",
            "• Dockreihe mit 10 Plätzen: Tool 9 und 10 nachrüstbar,",
            "   passend zum 5. Spulenplatz je Box. Arme 660.",
            "• Kopfplatte Alu 6 mm als Scheibe über den 3 Türmen.",
            "• Abstreifer + Abfallschacht und Düsen-Offset-Sensor",
            "   vor dem Bett, Aktivkohle-Umluftfilter in der Kammer.",
            "• Riemen 12 statt 9 mm (Stückliste).",
            "• Preis: Höhe + 10; die Rückseite ist jetzt 605 breit.",
        ], fs=4.3, lh=3.5)
    else:
        s.text(x0, y - 6, "Was sich gegenüber v6 ändert", 6.0, bold=True)
        s.note(x0, y - 11.5, [
            "• Dockreihe 90 mm weiter vorn, Arme 650 statt 570:",
            "   der Kopf neigt jetzt auch am vorderen Bettrand frei.",
            "• Seitenwände bei 366 statt 310: hintere Bettecken frei.",
            "• Filament vorn links und rechts neben der Tür: je eine",
            "   schmale Trockenbox mit 5 Plätzen (4 belegt).",
            f"• Schlauch fest nur noch {FIXT.replace(' m','')} m (v6: 1,1 … 1,5 m).",
            "• Basis als Sechseck mit 6 Rollen.",
            "• Preis dafür: Tiefe + 91, Höhe + 78, Kammer größer.",
        ], fs=4.3, lh=3.5)
    s.save(pdf, os.path.join(OUT, f"{VAR}_blatt1.png"))

def sheet2(pdf):
    s = Sheet("Draufsicht", "D5X-701", "1 : 5", 2, "Schnitt oberhalb der Dockreihe (z 700)")
    parts, info = B("ref"); k = 0.2
    v = View4(s, (128, 47 - P.BB[2] * k), k, "top", "Draufsicht, geschnitten auf z 700   1 : 5", (16, 282))
    v.render(parts, (-560, 560, -640, 510), lambda p: p["grp"] not in ("haube",) and not p["name"].startswith("Deckel"), clip=700.0)
    Z = 700.0
    v.leader((30, 400, Z), 50, 16, ("Turm C, 2 × MGN15, Riemen GT2 12 mm" if V8 else "Turm C, 2 × MGN15, Riemen GT2 9 mm"), 4.2); v.leader(tuple(P.U(210) * 400) + (Z,), -42, 26, "Turm A", 4.2); v.leader(tuple(P.U(330) * 400) + (Z,), 40, 14, "Turm B", 4.2)
    cL = P.BOX_L.mean(axis=0); cR = P.BOX_R.mean(axis=0); cE = P.EB.mean(axis=0); cF = P.FL.mean(axis=0)
    v.leader((cL[0], cL[1], Z), -18, -14, "Trockenbox links\n(Tools 1 – 4, 5. Platz frei)", 4.2, color="#1F6FA8")
    v.leader((cR[0], cR[1], Z), 18, -14, "Trockenbox rechts\n(Tools 5 – 8, 5. Platz frei)", 4.2, color="#B8651B")
    v.leader((cE[0], cE[1], Z), 22, 10, f"E-Box {P.EBOX[0]:.0f} × {P.EBOX[3]-P.EBOX[2]:.0f} × {P.EBOX[1]:.0f}", 4.2, color="#3B7F4B")
    v.leader((cF[0], cF[1], Z), -20, 22, "Abluft: Lüfter + HEPA + Aktiv-\nkohle (oben, z 870 … 1300,\nhier weggeschnitten)", 4.2, color="#5F7F3F")
    v.leader((P.xk(P.N_SLOTS - 1) + 12, P.Y_ROW, Z), 78, 8, f"{P.N_TOOLS} INDX-Tools, Reihe y {de(P.Y_ROW,1)}", 4.2)
    if V10: v.leader(tuple(P.holder7(P.N_SLOTS - 1)[:2]) + (Z,), 70, -14, f"4 Schläuche je Seite innen an der\nschrägen Wand, Halter auf z {P.Z_H:.0f}", 4.2, color="#2F5FB3")
    else: v.leader((P.xk(P.N_SLOTS - 1), (P.Y_LANE + P.Y_F) / 2, Z), 82, -6, ("freie Schlaufen, Halter im Türsturz" if V9 else "Schlauchgassen, Halter im Türsturz"), 4.2, color="#2F5FB3")
    v.leader((0, P.Y_F - 22, Z), -60, -9, f"Tür {P.HI[4][0]-P.HI[3][0]:.0f} breit (unten Bett, oben Service)", 4.2, color="#1F4E79")
    v.leader((60, 60, Z), 40, 96, ("Kopf in Bettmitte (Pose Düse z 150)" if V9 else "Kopf v5 in Bettmitte (Pose Düse z 150)"), 4.2)
    if V9: v.leader((-100, -P.BED_ENV[1] / 2 - 30, Z), -88, -9, f"Teilewanne {P.TRAY[0]:.0f} × {P.TRAY[1]:.0f} × {P.TRAY[2]:.0f}\n" + ("auf dem Kammerboden" if V10 else "am Bett (kippt mit)"), 4.2)
    else: v.leader((-150, -230, Z), -62, -50, "Teilewanne unter der Dockreihe", 4.2)
    v.label((0, -40, Z), f"Druckfläche {P.PX:.0f} × {P.PY:.0f}", 4.2, dy=-10)
    v.dim((P.BB[0], yf), (P.BB[1], yf), -14, "h", text=f"{P.BB[1]-P.BB[0]:.0f}"); v.dim((P.BB[1], P.BB[2]), (P.BB[1], P.BB[3]), 12, "v", text=f"{P.BB[3]-P.BB[2]:.0f}")
    v.dim(P.HI[3], P.HI[4], 3.5, "h", text=f"{P.HI[4][0]-P.HI[3][0]:.0f}")
    adim(v, P.HI[2], P.HI[1], 3.5); adim(v, P.HI[5], P.HI[4], 3.5); adim(v, P.HI[1], P.HI[0], 3.0)
    for a, d_, t in ((P.SIDE_ANG, P.D_S, f"Seitenwand {P.D_S:.0f}"), (P.DIAG_ANG, P.D_DIAG, f"Wand {P.D_DIAG:.0f}")):
        vline(v, [(0, 0), P.U(a) * d_], color="0.3", lw=0.25, ls=DS, z=70); v.label(tuple(P.U(a) * d_ * 0.72), t, 4.0, rot=(a if a < 90 else a - 360), dy=1.7, color="0.2")
    vline(v, [(25, yf - 30), (25, yf - 8)], color="k", lw=0.7, ls=(0, (8, 2, 1.5, 2)), z=70); vline(v, [(25, yr + 6), (25, yr + 18)], color="k", lw=0.7, ls=(0, (8, 2, 1.5, 2)), z=70)
    v.label((25, yf - 24), "A", 6, dx=3, bold=True); v.label((25, yr + 16), "A", 6, dx=3, bold=True)
    x0 = 262
    s.text(x0, 280, "Flächen der Hülle (innen)", 6.2, bold=True)
    rows = [(n, f"{P.face_frame(i)[3]:.0f}", f"{P.FACES[i][1]:.0f}", t) for i, n, t in ((4, "Front", "Tür, Docks direkt dahinter" if V10 else "Tür, Docks, freie Schläuche" if V9 else "Tür, Docks, Schlauchgassen"), (3, "vorn links", "Turm A, Trockenbox L" + (", Schläuche T1 – T4" if V10 else "") if V10 else "Turm A dahinter, Trockenbox L"), (5, "vorn rechts", "Turm B, Trockenbox R, Schläuche T5 – T8" if V10 else "Turm B dahinter, Trockenbox R"),
            (2, "hinten links", "frei: Abluftfilter, Spulenlager"), (0, "hinten rechts", "E-Box"), (1, "hinten", "Turm C dahinter"))]
    y = s.table(x0, 276, (24, 16, 22, 84), rows, header=("Seite", "Länge", "Abstand Mitte", "Nutzung"), fs=4.3, rh=3.7, bold_first=True)
    s.text(x0, y - 6, "Warum diese Maße", 6.2, bold=True)
    s.note(x0, y - 11.5, [
        *((f"• Dockreihe bei y {de(P.Y_ROW,1)}: die Platte sitzt {P.E_OFF:.0f} mm hinter der Düse, deshalb reichen 65 statt 90 mm Vorverlegung;",
           ("   der Führungsbogen am Tool ist nur noch 53 statt 89 mm lang." if V10 else "   am nächsten kommt der Reihe jetzt der eigene Führungsbogen (≥ 24 mm bei 20° zur Tür).")) if V9 else
          (f"• Dockreihe bei y {de(P.Y_ROW,1)}: bei 30° Neigung zur Tür reicht der Kopf am vorderen Bettrand bis y −312;",
           "   dazu 8 mm Luft und der Werkzeugkörper. 60 mm weniger ergäben nur 17,5°.")),
        (f"• Frontwand y {de(P.Y_F,1)} = Reihe + Führungsbogen 53 + 57 zum Aufrichten des Schlauchs: 121 mm weniger Tiefe als v9." if V10 else
         f"• Frontwand y {de(P.Y_F,1)} = Reihe + Führungsbogen 89 + Schlaufe {P.E_LOOP:.0f} + Halter {P.HOLD_GAP:.0f}."),
        (f"• Schräge Wände bei {P.D_DIAG:.0f} unter 45°: Dockleiste (± {P.LANE_HALF+15:.0f}) und Türme A / B + 45 müssen dahinter passen; innen nur noch {P.face_frame(5)[3]:.0f} lang (Trockenbox 244)." if V10 else
         f"• Schräge Wände bei {P.D_DIAG:.0f}: die {P.N_SLOTS} {'Schläuche' if V9 else 'Gassen'} (± {P.LANE_HALF:.0f}) müssen an der Frontwand zwischen die schrägen Seiten passen."),
        (f"• Seitenwände bei {P.D_S:.0f} mit Normale {de(P.SIDE_ANG,1)}°: gleichzeitig Grenze für den Schwenkraum ({'erreichbare' if V9 else '30°'} Neigung) und für die Türme A / B." if V8 else
         f"• Seitenwände bei {P.D_S:.0f}: Kopfgelenke + Arm in den hinteren Bettecken bei voller Neigung (bei 350 nur 20°)."),
        f"• Türme bei R {P.TOW_R:.0f}; die Wagengelenke sitzen wie in v5 auf R 290 (Ausleger {P.C_OFF:.0f}).",
    ] + ([f"• Wandrichtungen aus v7/hull8.py: kleinste Gesamtbreite über alle Sechsecke um Schwenkraum, Türme, {'Schläuche' if V9 else 'Gassen'}, Boxen."] if V8 else []), fs=4.3, lh=3.5)
    s.save(pdf, os.path.join(OUT, f"{VAR}_blatt2.png"))

def sheet3(pdf):
    s = Sheet("Ansicht und Schnitt", "D5X-702", "1 : 10", 3, "Vorderansicht ohne Türen / Paneele, Schnitt A–A")
    parts, info = B("ref"); k = 0.1
    f = View4(s, (84, 92), k, "front", "Ansicht von vorn (Türen und Paneele ausgeblendet)   1 : 10", (16, 280)); f.render(parts, (-640, 640, -460, 1520), NOPAN)
    f.dim((xl, P.Z_CAST), (xr, P.Z_CAST), -6, "h", text=f"{xr-xl:.0f}")
    f.dim((xl, P.Z_CAST), (xl, P.Z_TOP + 3), -10, "v")
    f.dim((P.HI[3][0], P.Z_TOP), (P.HI[4][0], P.Z_TOP), 5, "h", text=f"{P.HI[4][0]-P.HI[3][0]:.0f}")
    for z, t in ((P.Z_DOOR[1] + 20, "Türsturz z 500"), (P.Z_TIP, f"Düsen geparkt z {P.Z_TIP:.0f}"), (0, "Bett z 0"), (P.Z_CEIL, f"Decke z {P.Z_CEIL:.0f}"), (P.spool_z(P.BOX_N - 1), "5. Spulenplatz")):
        level(f, (xr + 60, 0, z), 10, t)
    f.leader((P.BB[0] + 60, 0, 300), -4, -40, "Trockenbox L\n4 Spulen + Reserve", 4.2, color="#1F6FA8")
    a = View4(s, (252, 92), k, "right", "Schnitt A–A (Blick von rechts)   1 : 10", (186, 280)); a.render(parts, (-640, 510, -460, 1520), NOPAN, clip=60.0)
    a.dim((0, yf, P.Z_CAST), (0, yr, P.Z_CAST), -6, "h", text=f"{yr-yf:.0f}"); a.dim((0, yf, P.Z_CAST), (0, yf, P.Z_TOP + 3), -10, "v")
    a.dim((0, P.Y_F, P.Z_TOP), (0, P.Y_ROW, P.Z_TOP), 5, "h", text=f"{P.Y_ROW-P.Y_F:.0f}"); a.dim((0, P.Y_ROW, P.Z_TOP), (0, 0, P.Z_TOP), 5, "h", text=de(-P.Y_ROW, 1)); a.dim((0, 0, P.Z_TOP), (0, P.R_C, P.Z_TOP), 5, "h")
    a.dim((0, yf, P.Z_DOOR[0]), (0, yf, P.Z_DOOR[1]), -4, "v"); a.dim((0, yf, P.Z_DOOR[2]), (0, yf, P.Z_DOOR[3]), -4, "v")
    if V10: a.leader((0, P.Y_ROW, 1120), -14, 30, f"Schlauchbögen von den Seitenwänden,\nScheitel bis z {APEX:.0f}", 4.2, color="#2F5FB3")
    else: a.leader((0, P.Y_HOLD - 30, 760), 14, 44, "freie Schlaufe, Scheitel z 995", 4.2, color="#2F5FB3")
    a.leader((0, P.Y_ROW, P.Z_TIP + 60), *((-8, -34) if V9 else (20, -22)), "Dockreihe", 4.2); (a.leader((0, -P.BED_ENV[1] / 2 - 48, P.Z_FLOOR + 60), -16, -22, "Teilewanne am Boden", 4.2) if V10 else a.leader((0, -P.BED_ENV[1] / 2 - 30, -40), -14, -30, "Teilewanne am Bett", 4.2)) if V9 else a.leader((0, -300, P.Z_FLOOR + 70), 6, -18, "Teilewanne", 4.2)
    a.leader((0, 400, 800), 12, 10, "Turm C", 4.2); a.leader((0, 0, 150 + 200), 26, 16, "Kopf, Düse z 150", 4.2)
    x0 = 322
    s.text(x0, 280, "Höhen", 6.2, bold=True)
    y = s.table(x0, 276, (44, 40), [
        ("Rollen / Basis", f"z {P.Z_CAST:.0f} … {P.Z_FLOOR:.0f}"), ("Kammerboden", f"z {P.Z_FLOOR+30:.0f}"), ("Bettfläche", "z 0  (445 über Boden)"),
        ("untere Tür", f"z {P.Z_DOOR[0]:.0f} … {P.Z_DOOR[1]:.0f}"), (("Türsturz mit Dockkonsolen", "z 480 … 520") if V10 else ("Türsturz mit Haltern", "z 480 … 520")), ("Düsen geparkt", f"z {P.Z_TIP:.0f}  ({P.Z_TIP-P.Z_CAST:.0f} über Boden)"),
        ("Servicetür", f"z {P.Z_DOOR[2]:.0f} … {P.Z_DOOR[3]:.0f}"), (("Schlauchhalter / Bogenscheitel", f"z {P.Z_H:.0f} / bis z {APEX:.0f}") if V10 else ("Schlaufen-Scheitel", "z 995")), ("Wagen (Gelenk)", f"z {KIN.get('zc',[0,0])[0]:.0f} … {KIN.get('zc',[0,0])[1]:.0f}"),
        ("Kammerdecke", f"z {P.Z_CEIL:.0f}"), ("Antriebe (über der Decke)", f"z {P.Z_DRIVE:.0f}"), ("Oberkante", f"z {P.Z_TOP+3:.0f}  →  Höhe {P.HEIGHT:.0f}"),
    ], fs=4.3, rh=3.7, bold_first=True)
    s.text(x0, y - 6, "Aufbau", 6.2, bold=True)
    s.note(x0, y - 11.5, [
        "• Rahmen: 6 Pfosten 40 × 40, Ringe auf z −280 / 500 / 1000 /",
        f"   {P.RING_Z[2]:.0f} und Kopfring; Grundrahmen 40 × 80.",
        "• 3 Türme 40 × 80 innen, je 4-mal am Rahmen verankert.",
        "• Motoren der 6 Wagen sitzen über der isolierten Decke,",
        "   also außerhalb der beheizten Kammer.",
        "• Bett: 3 Spindeln SFU1204 an den Türmen, Motoren mit",
        "   Bremse im Grundrahmen.",
        "• Kammer: 2 Umluftheizer unten hinten, Abluft oben links.",
    ], fs=4.3, lh=3.5)
    s.save(pdf, os.path.join(OUT, f"{VAR}_blatt3.png"))

def sheet4(pdf):
    s = Sheet("Delta und Kopf", "D5X-703", "1 : 2 / 1 : 8", 4, (f"Hexapod-Kinematik, Kopf mit INDX {P.E_OFF:.0f} vor der Plattenmitte" if V9 else "Hexapod-Kinematik, Kopf v5 mit INDX (vereinfacht dargestellt)")); E = P.E_OFF
    parts, info = B("ref"); HK = lambda p: p["grp"] in ("kopf", "hexa") and not p["name"].startswith(("Wagen_", "Fuehrungswagen_", "Kugel_Wagen"))
    k = 0.5
    f = View4(s, (84, 60 - 120 * k), k, "front", "Kopf von vorn   1 : 2", (16, 280)); f.render(parts, (-135, 135, 120, 480), HK)
    f.dim((-88.8, 0, 480), (88.8, 0, 480), -4, "h", text="177,6"); f.dim((-135, 0, 150), (-135, 0, 350), -6, "v", text="200")
    f.leader((0, 0, 152), 30, -8, "Düsenspitze", 4.2); f.leader((60, 0, 345), 26, 10, "Effektor-Dreieck 10 mm,\nGelenkebene 200 über der Düse", 4.2)
    a = View4(s, (235, 60 - 120 * k), k, "right", "Kopf von rechts   1 : 2", (166, 280)); a.render(parts, (-140, 135 + (35 if V9 else 0), 120, 480), HK)
    if V10: a.leader((0, -50, 150 + 196), -12, 34, "Führungsbogen kurz und steil (40°):\nSchlauch steigt vor der Platte nach oben", 4.2, color="#B8651B")
    else: a.leader((0, -89, 150 + 195), -8, 30, "Führungsbogen: Schlauch geht\nnach vorn (zur Tür) weg", 4.2, color="#B8651B"); a.leader((0, 40, 240), 22, -16, "INDX Smart Head", 4.2); a.leader((0, -2, 200), -30, -22, "Werkzeug", 4.2)
    a.dim((0, -88.8 + E, 480), (0, 65 + E, 480), -4, "h", text="153,8")
    if V9: a.dim((0, 0, 135), (0, E, 135), 3, "h", text=f"{E:.0f}"); a.leader((0, E, 342), 44, -22, f"Plattenmitte {E:.0f} mm\nhinter der Düse", 4.2)
    t = View4(s, (352, 228), 1 / 3.0, "top", "Kopf von oben   1 : 3", (312, 280)); t.render(parts, (-135, 135, -135 + (30 if V9 else 0), 135 + (30 if V9 else 0)), HK, clip=420.0)
    d = View4(s, (352, 110), 1 / 8.0, "top", "Delta von oben   1 : 8", (312, 172)); d.render(parts, (-440, 440, -330, 440), lambda p: p["grp"] in ("kopf", "hexa", "turm"), clip=1100.0)
    s.text(312, 62, "Kinematik", 6.0, bold=True)
    s.table(312, 58, (44, 50), [
        ("Türme / Wagengelenke", f"R {P.TOW_R:.0f} / R 290 ± {P.P_CAR:.0f}"), ("Arme", f"6 × CFK 10 × 8, {P.ARM_L:.0f} lang"),
        ("Gelenke Kopf", "R 65 radial, ± 65 tangential" + (f"; Düse {E:.0f} vor der Mitte" if V9 else "")), ("Wagenhub", f"{KIN.get('zc',[0,0])[0]:.0f} … {KIN.get('zc',[0,0])[1]:.0f}"),
        ("Armwinkel / Kegel", f"{de(KIN.get('theta',0),1)}°;  {de(KIN.get('coneE',0),1)}° / {de(KIN.get('coneC',0),1)}°"),
    ], fs=4.2, rh=3.6, bold_first=True)
    s.save(pdf, os.path.join(OUT, f"{VAR}_blatt4.png"))

SHEETS = {1: sheet1, 2: sheet2, 3: sheet3, 4: sheet4}
def main():
    from . import sheets7b
    SHEETS.update(sheets7b.SHEETS)
    sel = [int(a) for a in sys.argv[1].split(",")] if len(sys.argv) > 1 else sorted(SHEETS)
    fn = os.path.join(OUT, f"D5X-TC_{VAR}_Zeichnungssatz.pdf" if len(sel) == len(SHEETS) else f"{VAR}_teil.pdf")
    with PdfPages(fn) as pdf:
        for n in sel: SHEETS[n](pdf); print("Blatt", n, flush=True)
    print(fn)
if __name__ == "__main__": main()
