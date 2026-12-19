"""D5X-TC v5 - Zeichnungssatz, Blaetter 6-10."""
import json, math, os
import numpy as np
from matplotlib.patches import Rectangle, Circle, FancyBboxPatch
from . import machine5 as M, cad5 as cad4, rend5 as rend4, study5 as S5
from .dwg5 import Sheet, View4, PH, DS
from .sheets5 import P, NOPAN, N, RED, BLUE, GRN, HJ, OUT, XS, XE, arrow, head_mass, de


# ------------------------------------------------------------------------------------------------ Blatt 6
def sheet6(pdf):
    s = Sheet("Kippbett 3-PRS mit Infinity Bed", "D5X5-ZB-06", "1:5", 6, N, "Bett zentriert unter dem Delta, fährt kein Z: nur ±15° Kippen über drei kurze Spindeln; Modulmaße bleiben Annahme")
    parts, info = P("ref"); k = 0.2
    BD = lambda p: p["grp"] in ("bett", "turm") or p["name"].startswith(("Rutsche", "Auswurf", "Dock_T", "Dockleiste", "Werkzeug_T"))
    vt = View4(s, (24 + 350 * k, 198), k, "top", "Draufsicht (waagerecht)  1:5", (24, 278))
    vt.render(parts, (-350, 440, -360, 360), BD, clip=60.0 + 400)
    A, B = vt.p2((-M.PX / 2, -M.PY / 2, 0)), vt.p2((M.PX / 2, M.PY / 2, 0))
    s.ax.add_patch(Rectangle(A, B[0] - A[0], B[1] - A[1], fill=False, ec=RED, lw=0.6, ls=PH, zorder=60))
    ex, ey, eh = M.BED_ENV
    vt.dim((-ex / 2, -ey / 2, 0), (ex / 2, -ey / 2, 0), -5, "h", fs=4.2, text="332,9 Hüllraum (Annahme)")
    vt.dim((ex / 2, -ey / 2, 0), (ex / 2, ey / 2, 0), 5, "v", fs=4.2, text="377,4 Bandrichtung")
    vt.dim((-M.PX / 2, M.PY / 2, 0), (M.PX / 2, M.PY / 2, 0), 2.5, "h", fs=4.0, color=RED, text="254")
    vt.dim((-M.PX / 2, -M.PY / 2, 0), (-M.PX / 2, M.PY / 2, 0), -2.5, "v", fs=4.0, color=RED, text="235")
    vt.cross((0, 0, 0), 18)
    vt.circle((0, 0), M.BED_RS, lw=0.3, ls=DS, z=62)
    vt.leader((M.BED_RS * math.cos(math.radians(55)), M.BED_RS * math.sin(math.radians(55)), 0), 10, 12, "Kugelkreis r 270\num die gemeinsame Mitte", fs=3.9)
    vt.leader((M.X_ROW - 30, M.tool_y(7) + 16, 0), -6, 20, "Docks: 90 mm neben\ndem Hüllraum", fs=3.9)
    vt.label((0, -ey / 2 - 60, 0), "Band läuft nach vorn ↓  Rutsche + Behälter", fs=4.0, color="0.3")
    for i, n in enumerate("ABC"):
        u, t = cad4.tw_axes(i); vt.label((M.TOW_R - 30) * u + 70 * t, n, fs=7, bold=True)
    FB = lambda p: p["grp"] == "bett" or p["name"].startswith(("Turm_", "Schiene_", "Rutsche", "Auswurf", "Grundplatte", "Kammerboden", "Dock_T", "Werkzeug_T", "Dockleiste"))
    for i, (pose, title) in enumerate((("ref", "Vorderansicht waagerecht  1:5"), ("bett_links", "15° zu den Docks gekippt  1:5"))):
        parts2, inf2 = P(pose)
        v = View4(s, (196 + 350 * k, (190, 96)[i] + 330 * k), k, "front", title, (196, (278, 184)[i]))
        v.render(parts2, (-350, 500, -330, 90), FB)
        if i == 0:
            v.zlevel(0.0, 180, 470, "Z0 Band", fs=4.0)
            v.dim((490, 0, -80 - M.Q_MAX), (490, 0, -80 + M.Q_MAX), 3, "v", fs=4.0, text="±72 Beinhub")
            v.leader((270, 0, -60), 16, 22, "Strebe 60, Kugel 5/8\"", fs=3.9)
            v.leader((cad4.tw_pt(2, -64, 10, -200)[0], 0, -200), -34, -16, "Spindel SFU1204, BK10,\nMotor mit Bremse\nunter der Grundplatte", fs=3.9)
        else:
            q = inf2["q"]
            s.text(268, 184, f"Beinhub A {q[0]:+.0f}  B {q[1]:+.0f}  C {q[2]:+.0f} mm", 4.0, color="0.25")
    rows = [("Modul", "BIQU × FOXLT Infinity Bed P1 (Förderband, 110 °C, eigener 230-V-Regler)"),
            ("Hüllraum", "332,9 × 377,4 × 91,4 = Paketmaß laut Handbuch → Obergrenze. Das Gerät wird nicht vorab gekauft:"),
            ("", "Bettstern mit Langlöchern ±15 mm und Distanzstücken, Befestigung nach Lieferung bohren"),
            ("Lage", "Druckfläche 254 × 235 mittig unter dem Delta (v4: 58 mm versetzt)"),
            ("3-PRS", "Kugeln r 270 um die Mitte, 20 unter Band; Strebe 60; drei gleich lange Ausleger"),
            ("Kippung", "±15° allseitig; dazu Kopf 20–35° (Karte auf Blatt 3)"),
            ("Z-Bewegung", "keine – das Bett bleibt auf Z0, nur die drei Beine fahren ±72 mm"),
            ("Antrieb", "3 × SFU1204, 365 lang, BK10 unten (fest-frei), NEMA17 mit Bremse"),
            ("Auswurf", "Band fördert nach vorn über die Rutsche in den Behälter")]
    s.table(24, 112, [22, 138], rows, header=("Kippbett", ""), fs=4.1, rh=3.6, bold_first=True)
    s.note(196, 70, ["• Die Bettkippung war auch in v4 ±15° rundum; durch die Zentrierung sind jetzt die drei", "  Ausleger gleich lang und die Kopfneigung ist um die Mitte symmetrisch.",
                     "• Kleinste Abstände im CAD bei 15° Kippung: Bett / Bettschlitten 9–25 mm, Bett / Docks > 60 mm.",
                     "• Die Bettschlitten sitzen an den Türmen (R 400), ihre Ausleger reichen 130 mm zum Kugelkreis.",
                     "• Risiko bleibt: reale Modulmaße und Befestigungspunkte unbekannt."], title="Hinweise", fs=4.0, lh=3.15)
    s.save(pdf, os.path.join(OUT, "Blatt_06.png"))


# ------------------------------------------------------------------------------------------------ Blatt 7
def sheet7(pdf):
    s = Sheet("Kammer: Heizung, Abluft mit Filter, E-Box", "D5X5-ZB-07", "1:13 / 1:5", 7, N, "Heizlüfter im Druckraum, Abluft durch HEPA + Aktivkohle nach außen, Elektronik flach an der rechten Wand")
    parts, info = P("ref"); k = 1 / 13
    vf = View4(s, (24 + 690 * k, 124 + 460 * k), k, "front", "Schnitt von vorn (Front entfernt)  1:13", (24, 278))
    vf.render(parts, (-690, 610, -460, 1430), NOPAN, clip=M.Y_IN - 12)
    def zone(x0, z0, x1, z1, fc, a=0.25):
        p0, p1 = vf.p2((x0, 0, z0)), vf.p2((x1, 0, z1))
        s.ax.add_patch(Rectangle(p0, p1[0] - p0[0], p1[1] - p0[1], fc=fc, ec="none", alpha=a, zorder=55))
    zone(M.XL_IN, M.Z_FLOOR + 30, M.XR_IN, M.Z_CEIL, "#F4B183", 0.18); zone(M.X_BAY, M.Z_BAY0 + 20, M.XL_IN, M.Z_BAY1, "#F4B183", 0.18)
    zone(M.XL_IN - 40, M.Z_CEIL + 20, M.XR_IN + 40, M.Z_TOP, "#BDD7EE", 0.45); zone(M.X_CAB, M.Z_FLOOR + 10, M.XL_MAIN, M.Z_BAY0 - 40, "#BDD7EE", 0.35)
    A_ = lambda a, b, c=RED, ls="-": arrow(s, vf.p2((a[0], 0, a[1])), vf.p2((b[0], 0, b[1])), color=c, lw=0.9, ms=6, ls=ls)
    A_((250, -180), (250, 200)); A_((300, -150), (120, 60)); A_((220, 900), (380, 1130), GRN); A_((M.XR_IN + 5, 1155), (M.XR_OUT + 90, 1155), GRN)
    vf.label((60, 0, 800), "Kammer ≤ 60 °C", fs=5.0, bold=True, color="#843C0C"); vf.label((60, 0, M.Z_CEIL + 50), "Antriebsraum (Raumluft)", fs=3.9, color=BLUE)
    vf.label((-500, 0, -150), "Trockner-\nschrank\n(Raumluft)", fs=3.8, color=BLUE)
    vf.leader((290, 0, -230), 22, -22, "2 × PTC-Heizlüfter\n300 W, Rückwand", fs=3.9, color=RED)
    vf.leader((M.FILTER[0] + 30, 0, 1230), -30, 9, "Filterkassette HEPA H13 + Aktivkohle", fs=3.9, color=GRN)
    vf.leader((M.XR_OUT + 80, 0, 1155), 2, -14, "Abluft", fs=3.9, color=GRN)
    vf.leader((-285, 0, -210), 30, -22, "Zuluftklappe (gefiltert)\nin der Rückwand", fs=3.9, color=GRN)
    vf.leader((M.EBOX[0] + 55, 0, 500), 6, -44, "E-Box", fs=4.2)
    vf.leader((-440, 0, 960), -12, 26, "Schlauchschacht:\nTeil der Kammer", fs=3.9, color="#843C0C")
    vr = View4(s, (140 + 460 * k, 124 + 460 * k), k, "right", "Ansicht von rechts  1:13", (140, 278))
    vr.render(parts, (-460, 460, -460, 1430), NOPAN)
    e = M.EBOX
    vr.dim((0, e[2], e[4]), (0, e[3], e[4]), -3, "h", fs=4.0, text="360"); vr.dim((0, e[3], e[4]), (0, e[3], e[5]), 3, "v", fs=4.0, text="700")
    ve = View4(s, (222 - e[2] * 0.2 + 2, 128 - e[4] * 0.2), 0.2, "right", "E-Box, Deckel ab  1:5", (222, 278))
    ve.render(parts, (e[2] - 8, e[3] + 8, e[4] - 8, e[5] + 8), lambda p: p["grp"] == "ebox" and "Gehaeuse" not in p["name"])
    A, B = ve.p2((0, e[2], e[4])), ve.p2((0, e[3], e[5]))
    s.ax.add_patch(Rectangle(A, B[0] - A[0], B[1] - A[1], fill=False, ec="k", lw=0.6, zorder=40))
    for (yy, zz, t) in ((107, 890, "Netzteil\n48 V 350 W"), (237, 890, "Netzteil\n24 V 350 W"), (345, 935, "5 V"), (145, 630, "Octopus Max EZ\n10 Treiber"), (320, 660, "CPAP-Treiber\nSSR Heizung"),
                        (215, 405, "Schütz K1, PNOZ,\nSicherungen, Klemmen")):
        ve.label((0, yy, zz), t, fs=3.9, color="white" if "Schütz" in t else "k")
    f = M.FILTER; k3 = 1 / 3
    vd = View4(s, (24 - (f[0] - 60) * k3, 36 - (f[2] - 20) * k3), k3, "top", "Detail Abluft: Kassette innen, Lüfter in der Wand  1:3", (24, 106))
    vd.render(parts, (f[0] - 60, M.XR_OUT + 40, f[2] - 20, f[3] + 20), lambda p: p["grp"] in ("abluft", "rahmen", "ring") or p["name"].startswith(("Seitenwand_rechts",)), clip=f[5] + 30)
    vd.leader((f[0] + 17, (f[2] + f[3]) / 2, 0), -14, 10, "HEPA H13", fs=3.9); vd.leader((f[0] + 48, (f[2] + f[3]) / 2 - 30, 0), 40, -16, "Aktivkohle", fs=3.9)
    vd.leader((M.XR_IN + 20, (f[2] + f[3]) / 2, 0), 26, 12, "Lüfter 140 in der Wand,\nKlappe außen", fs=3.9); vd.dim((f[0], f[2], 0), (f[1], f[2], 0), -3, "h", fs=4.0, text="60")
    vd.dim((f[0], f[2], 0), (f[0], f[3], 0), -3, "v", fs=4.0, text="150")
    h0, h1 = M.HEATER[0][0], M.HEATER[1][1]
    vh = View4(s, (128 - (h0 - 30) * k3, 42 - (M.Y_IN - 110) * k3), k3, "top", "Detail Heizlüfter an der Rückwand  1:3", (128, 106))
    vh.render(parts, (h0 - 30, h1 + 60, M.Y_IN - 110, M.Y_IN + 50), lambda p: p["grp"] in ("heizung", "rahmen", "ring") or p["name"].startswith(("Rueckwand", "Kammerboden")), clip=M.Z_FLOOR + 200)
    vh.leader(((h0 + M.HEATER[0][1]) / 2, M.Y_IN - 40, 0), -10, -20, "PTC-Heizlüfter 300 W,\nbläst nach vorn unter das Bett", fs=3.9)
    ch = M.chamber(); UA = ch["UA"]
    rows = [("Kammer innen", f"{ch['dims'][0]:.0f} × {ch['dims'][1]:.0f} × {ch['dims'][2]:.0f} mm + Schacht = {de(ch['V'], 2)} m³ (v4: 0,79)"),
            ("Verlust 60 °C / 20 °C", f"ca. {ch['Q60']:.0f} W (Wände U 1,35, Tür U 2,8, Fugen, Wärmebrücken)"),
            ("Heizung", "2 × 300 W PTC-Heizlüfter im Druckraum, Thermosicherung, SSR"),
            ("Aufheizen 20 → 60 °C", "ca. 60–70 min (mit Bettheizung schneller)"),
            ("Eigenwärme Bett + INDX", f"ca. 310 W → ohne Heizung ca. {20 + 310 / UA:.0f} °C in der Kammer"),
            ("Abluft / Kühlen", "Lüfter 140 mm, ca. 60–90 m³/h durch die Kassette → hält 35 °C für PLA"),
            ("Filter", "Kassette 150 × 150: HEPA H13 (34 mm) + Aktivkohle (24 mm), innen vor dem Lüfter"),
            ("Bauteilkühlung", "CPAP WS7040 im Antriebsraum, Schlauch ID 15 im Versorgungsstrang (Blatt 4)"),
            ("Trockner", "stehen außerhalb der Kammer im Schrank; Schläuche laufen durch den Schachtboden")]
    y = s.table(298, 270, [32, 78], rows, header=("Wärme und Luft (Abschätzung)", ""), fs=3.9, rh=3.5, bold_first=True)
    rows2 = [("E-Box rechts hinten", "360 × 700 × 110, an Pfosten/Gürtel geschraubt, Kühlluft von unten nach oben"),
             ("darin", "Netzteile 48 / 24 / 5 V, 1 × Octopus Max EZ (6 Delta + 3 Bett + Band = 10 Treiber),"), ("", "SSR Heizung, CPAP-Treiber, Schütz K1, Sicherheitsrelais, Sicherungen"),
             ("Antriebsraum oben", "Raspberry Pi 5 + INDX Link Board (USB + Link-Kabel zusammen ≤ 2 m), CPAP-Gebläse"),
             ("Kabelwege", "E-Box → Antriebsraum durch die Wand oben (0,4 m); Bettmotoren unter der Grundplatte")]
    y = s.table(298, y - 5, [32, 78], rows2, header=("Elektronik-Aufteilung", ""), fs=3.9, rh=3.5, bold_first=True)
    s.note(298, y - 6, ["• Heizen: Umluft im Druckraum, Abluftklappe zu.", "• Kühlen/Filtern: Abluftlüfter saugt Kammerluft durch die Kassette nach",
                        "  außen, Zuluft kommt gefiltert durch die Klappe hinten links unten.", "• Filterwechsel durch die obere Tür: Kassette nach innen herausziehen.",
                        "• Alle Motoren, die Elektronik und die Trockner liegen außerhalb der", "  beheizten Kammer."], title="Betrieb", fs=3.9, lh=3.1)
    s.save(pdf, os.path.join(OUT, "Blatt_07.png"))


# ------------------------------------------------------------------------------------------------ Blatt 8
def ebox(s, x, y, w, h, title, lines, fc="#F2F2F2", fs=4.3):
    s.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.5", fc=fc, ec="k", lw=0.5, zorder=10))
    s.text(x + 1.5, y + h - 3.2, title, 5.2, bold=True)
    for i, ln in enumerate(lines): s.text(x + 1.5, y + h - 7.4 - i * 3.3, ln, fs)


def wire(s, pts, color="k", lw=0.9, label=None, lxy=None):
    Pn = np.asarray(pts, float)
    s.ax.plot(Pn[:, 0], Pn[:, 1], color=color, lw=lw, zorder=8, solid_capstyle="round")
    if label: s.text(lxy[0], lxy[1], label, 4.0, color=color, ha="center", va="bottom")


def sheet8(pdf):
    s = Sheet("Elektrik-Übersicht (Blockschaltbild)", "D5X5-ZB-08", "–", 8, N, "Energie, Steuerung (Klipper), Sicherheit; ein Board in der E-Box, Pi und INDX-Link im Antriebsraum")
    P48, P24, USB, SAF, AC = "#C00000", "#E46C0A", "#7030A0", "#00B050", "#7F7F7F"
    ebox(s, 24, 236, 40, 34, "Netz 230 V", ["Hauptschalter", "LS 16 A, FI 30 mA", "Netzfilter"], "#EDEDED")
    ebox(s, 74, 236, 44, 34, "Schütz K1", ["schaltet 48 V, Heizung,", "Bett-Netzteil ab", "(über PNOZ)"], "#E2F0D9")
    ebox(s, 130, 254, 54, 16, "Netzteil 48 V 350 W", ["6 Delta- + 3 Bettmotoren"], "#FBE5D6")
    ebox(s, 130, 234, 54, 16, "Netzteil 24 V 350 W", ["INDX, Logik, Lüfter, Bremsen, CPAP"], "#FBE5D6")
    ebox(s, 130, 214, 54, 16, "Netzteil 5 V / 5 A", ["Raspberry Pi 5"], "#FBE5D6")
    ebox(s, 196, 246, 58, 24, "SSR Kammerheizung", ["2 × 300 W PTC-Heizlüfter 230 V", "Thermosicherung je Heizer"], "#FBE5D6")
    ebox(s, 196, 218, 58, 24, "Infinity Bed", ["eigenes 230-V-Gerät mit Regler;", "über K1, Schnittstelle offen"], "#FBE5D6")
    ebox(s, 266, 232, 60, 38, "E-Box (rechte Wand, hinten)", ["Netzteile, Octopus, SSR, K1,", "PNOZ, Sicherungen, CPAP-Treiber", "360 × 700 × 110", "Kühlluft unten → oben"], "#F2F2F2")
    wire(s, [(64, 253), (74, 253)], AC, 1.2); wire(s, [(118, 262), (130, 262)], AC); wire(s, [(124, 262), (124, 242), (130, 242)], AC); wire(s, [(124, 242), (124, 222), (130, 222)], AC)
    wire(s, [(118, 248), (190, 248), (190, 258), (196, 258)], AC); wire(s, [(190, 248), (190, 230), (196, 230)], AC)
    ebox(s, 24, 160, 58, 40, "Raspberry Pi 5 (Klipper/Kalico)", ["Antriebsraum über der Decke", "Moonraker / Mainsail", "PentaSlicer-Ausgabe:", "Gelenkraum-G-Code 9 Achsen"], "#DEEBF7")
    ebox(s, 94, 150, 42, 26, "INDX Link Board", ["USB 0,2 m am Pi", "Link-Kabel 1,78 m", "zum Kopf (≤ 2 m gesamt)"], "#DEEBF7")
    ebox(s, 150, 150, 76, 50, "Octopus Max EZ (10 Treiber)", ["in der E-Box, USB 1,5 m zum Pi", "6 × TMC5160 Delta A1…C2 (48 V)", "3 × TMC5160 Bett U V W (48 V)", "1 × TMC2209 Förderband",
                                                                 "9 × Bremse 24 V, 9 Endschalter", "SSR Heizung, Abluft-, Umluftlüfter", "Fühler Kammer oben/unten, Tür, Not-Halt-Meldung"], "#DEEBF7")
    ebox(s, 240, 160, 60, 40, "CPAP-Bauteilkühlung", ["Gebläse WS7040 24 V + Treiber", "PWM vom Octopus", "Schlauch ID 15 zum Kopf", "Ansaugung Kammer/Raum"], "#FFF2CC")
    ebox(s, 314, 150, 66, 50, "INDX Smart Head", ["8 Werkzeuge", "Induktionsheizung im Kopf", "IR-Temperaturmessung", "Wägezelle (Antasten)", "", "Versorgung 24 V und Daten", "über das Link-Kabel"], "#FFF2CC")
    wire(s, [(82, 165), (94, 165)], USB, 1.0, "USB", (88, 166)); wire(s, [(82, 190), (150, 190)], USB, 1.0, "USB", (116, 191))
    wire(s, [(136, 168), (142, 168), (142, 208), (347, 208), (347, 200)], USB, 1.2, "Link-Kabel im Versorgungsstrang (durch die Kammerdecke, mit CPAP-Schlauch)", (245, 208.8))
    wire(s, [(226, 180), (240, 180)], P24, 1.0, "PWM", (233, 181))
    ebox(s, 24, 96, 84, 40, "Delta-Antriebe (6×)", ["NEMA17 48 V mit Federdruckbremse", "Scheibe 20Z, GT2 9 mm, Hub 760 mm", "A1 A2 B1 B2 C1 C2", "Endschalter je Schiene oben", "fahren Z 0…500 und die Kopfneigung"], "#FFFFFF")
    ebox(s, 120, 96, 84, 40, "Bett 3-PRS (3×)", ["NEMA17 + Federdruckbremse", "SFU1204, Steigung 4, Hub ±72", "unter der Grundplatte", "nur Kippen ±15°, kein Z"], "#FFFFFF")
    ebox(s, 216, 96, 84, 40, "Kammer / Luft", ["Heizlüfter 2 × 300 W (SSR)", "Abluftlüfter 140 (PWM) + Klappe", "Fühler oben/unten, Übertemperatur", "Zuluftklappe (Stellmotor oder Feder)"], "#FFFFFF")
    ebox(s, 312, 96, 68, 40, "Infinity Bed", ["Bandmotor, Bettheizung, NTC", "eigener Regler (WLAN/LAN):", "Band zuerst per Relais an der", "Clean-Taste; Regelung nach", "Lieferung klären"], "#FFFFFF")
    wire(s, [(165, 150), (165, 143), (66, 143), (66, 136)], P48, 1.0, "6 × Motor, Bremse, Endschalter", (112, 143.5))
    wire(s, [(185, 150), (185, 141), (162, 141), (162, 136)], P48, 1.0)
    wire(s, [(215, 150), (215, 143), (258, 143), (258, 136)], P24, 1.0); wire(s, [(222, 150), (222, 146), (346, 146), (346, 136)], P24, 1.0, "Relais", (300, 146.5))
    ebox(s, 24, 52, 104, 34, "Sicherheitskreis", ["2 × Not-Halt (vorn, E-Box) → PNOZ → K1 aus", "Türkontakte oben/unten → Pause, Wartung über K1",
                                                  "Thermosicherungen in den Heizlüftern, Rauchmelder", "alle 9 Bremsen fallen bei Spannungsausfall ein"], "#E2F0D9")
    ebox(s, 138, 52, 104, 34, "Kabelwege", ["Versorgungsstrang Kopf → Decke (Link + CPAP), Federzug", "Antriebsraum: 6 Delta-Motoren, Endschalter, Pi, Link",
                                            "E-Box ↔ Antriebsraum: 0,4 m durch die Wand oben", "Bettmotoren: unter der Grundplatte nach rechts"], "#F2F2F2")
    for i, (c, t) in enumerate(((AC, "230 V"), (P48, "48 V / Motor"), (P24, "24 V / Signal"), (USB, "USB / Link"))):
        s.ax.plot([340, 350], [270 - i * 5, 270 - i * 5], color=c, lw=1.4); s.text(353, 270 - i * 5, t, 4.6)
    s.text(340, 278, "Legende", 6.0, bold=True)
    s.note(254, 82, ["Elektrik unverändert gegenüber v4: ein Board (10 Treiber), E-Box an der", "rechten Seitenwand, Bremsen an allen 9 Achsen.",
                     "Netzseite, Not-Halt und Schutzleiter durch eine Elektrofachkraft prüfen lassen."], fs=4.1, lh=3.2)
    s.save(pdf, os.path.join(OUT, "Blatt_08.png"))


# ------------------------------------------------------------------------------------------------ Blatt 9
def sheet9(pdf):
    s = Sheet("CNC: Dreieck (Effektor), INDX-Träger, Führungsbogen", "D5X5-ZB-09", "1:1,25 / 1:1,5", 9, N, "D5X5-CNC-10 Dreieck 7075-T651, 10 mm  |  D5X5-CNC-11 INDX-Träger 7075  |  D5X5-3D-12 Führungsbogen PA-CF")
    pl = cad4.effector_plate(); ca = cad4.indx_carrier(); bw = cad4.bow_shape()
    k = 0.8
    pp = [dict(name="U", grp="x", shape=pl, col="#E9B5AA", alpha=1.0)]
    vt = View4(s, (30 + 110 * k, 166), k, "top", "CNC-10 Draufsicht  1:1,25  (Finger links = Dockseite)", (24, 278))
    vt.render(pp, (-110, 86, -110, 110), None)
    zb = M.H_FRAME - 20
    vs = View4(s, (30 + 110 * k, 26 - (zb - 16) * k), k, "front", "CNC-10 Seitenansicht  1:1,25", (24, 54))
    vs.render(pp, (-110, 86, zb - 16, zb + 18), None)
    names = cad4.HX.names; axE = np.array(HJ["axE"]); rows = []
    for j, n in enumerate(names):
        x, y = M.EFF_J[j]
        vt.cross((x, y, 0), 7); vt.label((x, y, 0), n, fs=5.2, bold=True, dx=(8 if x > 0 else -8), dy=(6 if y > 0 else -6))
        a = axE[j]; tl = math.degrees(math.acos(abs(a[2]))); az = math.degrees(math.atan2(a[1], a[0])) % 360
        rows.append((n, de(x, 2), ("+" if y > 0 else "") + de(y, 2), de(tl), de(az)))
    vt.cross((0, 0, 0), 9); vt.label((0, 0, 0), "Düsen-\nachse", fs=4.0, dx=-1, dy=-9)
    bb = pl.BoundingBox()
    vt.dim((bb.xmin, -104, 0), (bb.xmax, -104, 0), -5, "h", fs=4.4, text=f"{bb.xmax-bb.xmin:.0f}")
    vt.dim((bb.xmax, bb.ymin, 0), (bb.xmax, bb.ymax, 0), 6, "v", fs=4.4, text=f"{bb.ymax-bb.ymin:.0f}")
    vt.dim((M.EFF_J[1][0], 104, 0), (0, 104, 0), 4, "h", fs=4.0, text="88,8")
    vt.dim((0, 104, 0), (M.EFF_J[5][0], 104, 0), 4, "h", fs=4.0, text="65")
    vt.dim((-100, -10, 0), (-100, 10, 0), -4, "v", fs=4.0, text="20 Spalt")
    vt.dim((-88.8, -23.8, 0), (-88.8, 23.8, 0), -13, "v", fs=4.0, text="47,6 (A2–B1)")
    vt.dim((65, -65, 0), (65, 65, 0), 16, "v", fs=4.0, text="130 (C1–C2)")
    vt.dim((-120, -37, 0), (-30, -37, 0), -30, "h", fs=4.0, text="Spalt 90 lang, offen nach vorn")
    vt.leader((36, 0, 0), 34, 30, "Fenster 34 × 28 (CPAP, Kabel)", fs=3.9)
    vt.leader((36, 44, 0), 38, 30, "Fenster 30 × 34", fs=3.9)
    vt.leader((-36, 23.5, 0), -12, 44, "Tasche 44 × 12, 7 tief", fs=3.9)
    vt.leader((-20, -33.5, 0), 10, -44, "Rippe 7 × 12 unter dem Finger", fs=3.9)
    vs.dim((80, 0, zb), (80, 0, zb + 10), 5, "v", fs=4.0, text="10"); vs.dim((90, 0, zb + 10), (90, 0, zb + 14), 12, "v", fs=4.0, text="4 Auge")
    vs.dim((-112, 0, zb - 12), (-112, 0, zb), -4, "v", fs=4.0, text="12 Rippe")
    y = s.table(196, 270, [10, 18, 18, 16, 18], rows, header=("Pkt", "x", "y", "Neigung", "Azimut"), fs=4.5, rh=3.9, align=["left", "right", "right", "right", "right"])
    s.note(196, y - 4, ["Ursprung = Düsenachse, +x = weg von den Docks. Je Punkt Gewinde M6 × 12", "in der Kugelachse: Neigung zur Senkrechten, Azimut der Kugelseite",
                        "(0° = +x, gegen den Uhrzeiger). Auge Ø16 × 4. Winkeltoleranz ±0,5°.", "Die sechs Punkte liegen dreizählig symmetrisch auf R 91,9 um die Düse."], fs=4.1, lh=3.2)
    kc = 1 / 1.5
    pc = [dict(name="T", grp="x", shape=ca, col="#9DB7DD", alpha=1.0)]
    v1 = View4(s, (292 - 30 * kc, 262 - 190 * kc), kc, "front", "CNC-11 Seite  1:1,5", (282, 278)); v1.render(pc, (30, 90, 8, 184), None)
    v2 = View4(s, (372, 262 - 190 * kc), kc, "right", "CNC-11 von hinten  1:1,5", (342, 278)); v2.render(pc, (-54, 54, 8, 184), None)
    v1.dim((35.4, 0, 14), (74, 0, 14), -4, "h", fs=4.0, text="38,6"); v1.dim((84, 0, 14), (84, 0, M.H_FRAME - 20), 3, "v", fs=4.0, text=f"{M.H_FRAME-34:.0f}")
    v1.leader((35.4, 0, 38), -6, 16, "4 × M3, Bild 20 × 15\n(wie MGN12H)", fs=3.8)
    v2.dim((0, -50, M.H_FRAME - 20), (0, 50, M.H_FRAME - 20), 4, "h", fs=4.0, text="100 Flansch")
    pb = [dict(name="B", grp="x", shape=bw, col="#F2B84B", alpha=1.0)]
    v3 = View4(s, (338 + 96 * kc, 44 - 100 * kc), kc, "front", "3D-12 Führungsbogen  1:1,5", (338, 122)); v3.render(pb, (-96, 10, 100, 204), None)
    be, bd = M.bow_end()
    v3.dim((-be[0], 0, 100), (0, 0, 100), -3, "h", fs=4.0, text=f"{be[0]:.0f}"); v3.dim((8, 0, M.TOOL_H), (8, 0, be[1]), 3, "v", fs=4.0, text=f"{be[1]-M.TOOL_H:.0f}")
    v3.leader((-18, 0, 160), -30, -14, f"R{M.BOW_R:.0f} über {M.BOW_ANG:.0f}°,\nRohr 8 × 4,2", fs=3.8); v3.leader((-65, 0, 184), 10, 10, "60 gerade, 25° steigend", fs=3.8)
    v3.leader((0, 0, M.TOOL_H - 4), -30, -2, "Klemme am\nWerkzeugkopf", fs=3.8)
    hm = head_mass()
    rows2 = [("CNC-10", "Dreieck", "EN AW-7075-T651, 10 mm", "1", f"{hm['plate']*1000:.0f} g"), ("CNC-11", "INDX-Träger", "EN AW-7075", "1", f"{hm['carrier']*1000:.0f} g"),
             ("3D-12", "Führungsbogen", "PA-CF gedruckt, PTFE-Einlage", "8", "ca. 10 g, je Werkzeug einer"),
             ("Kauf", "Kugel 1/2\" mit Bolzen M6", "Stahl gehärtet", "12", "6 Effektor + 6 Wagen"), ("Kauf", f"Kugelpfanne ±{HJ['coneE']:.0f}°", "Sonderpfanne, Muster", "12", "mit Vorspannfeder"),
             ("Kauf", "CFK-Rohr 10 × 8", f"Gelenkabstand {M.ARM_L:.0f}", "6", "auf ±0,02 gleich lang")]
    y2 = s.table(196, 128, [14, 30, 44, 8, 40], rows2, header=("Teil", "Benennung", "Werkstoff", "Stk", "Bemerkung"), fs=4.0, rh=3.6)
    s.note(196, y2 - 6, ["Allgemeintoleranzen ISO 2768-mK, Kanten gebrochen 0,3; eloxiert schwarz.", "Plattenoberseite eben 0,05; Kugelaugen in einer Aufspannung.",
                         "Vor x = 8 gibt es nur die beiden Finger (je 27 breit) mit dem Spalt dazwischen.",
                         "Träger: Anschraubbild des INDX-Schlittens (MGN12H-Muster), Flansch von unten an das Dreieck (4 × M4).",
                         "Vor der Fertigung: Bolzenachsen aus hexa5.json übernehmen, Gelenkmuster prüfen, Bogenklemme am echten Werkzeug anpassen."], title="Fertigung", fs=4.0, lh=3.15)
    s.save(pdf, os.path.join(OUT, "Blatt_09.png"))


# ------------------------------------------------------------------------------------------------ Blatt 10
def sheet10(pdf):
    s = Sheet("Prüfbericht v5", "D5X5-ZB-10", "–", 10, N, "Umsetzung der Rückmeldung, Abstandsprüfung am CAD-Zwilling, offene Punkte")
    G_, Y_, R_ = "#E2F0D9", "#FFF2CC", "#F8D7D2"
    tj = HJ["tube"]
    rows = [("Filamentführung wie bei Prusa", "Feste Halter, gleich lange Schläuche (850 mm), freie Bögen. Keine Rollen, kein Tänzergewicht, keine Schlaufen außen.", "umgesetzt,\nMuster nötig"),
            ("Schläuche nach vorn weg, nicht nach\nhinten durch den Drucker", "Jedes Werkzeug trägt einen Führungsbogen R60, der den Schlauch zur Dockseite wegführt. Die Bögen laufen in einem Schacht hinter den Docks\n(8 Gassen). Kein Schlauch kreuzt einen Arm: Luft zum Arm in allen zulässigen Posen ≥ " + f"{tj['act_arm'][0]:.0f} mm.", "umgesetzt"),
            ("Dreieck lassen", "Symmetrisches Dreieck, sechs Gelenke dreizählig um die Düse. Vorn zwei Finger mit 20 mm Spalt für den eigenen Bogen, keine Brücke.", "umgesetzt"),
            ("Bett zentrieren", "Bettmitte = Delta-Mitte = Düsenachse. Bettkippung ±15° rundum (war in v4 gleich); die Kopfneigung ist jetzt symmetrisch um die Mitte.", "umgesetzt"),
            ("Kopfhalter symmetrisch", "Gelenke symmetrisch. Zum G-Code: Der Slicer rechnet nur Düsenspitze und Richtung; die Umrechnung auf sechs Wagen ist für jede Gelenklage\ndieselbe Funktion. Symmetrie verbessert aber die Genauigkeit: Fehlerverstärkung " + f"{de(HJ['amp_med'])} / {de(HJ['amp_max'])} statt 4,5 / 7,3 (v4).", "umgesetzt"),
            ("Schwerpunkt nicht vorn", "Düse in der Mitte der Gelenke (v4: 102 mm davor). Schwerpunkt des Kopfs ca. 20 mm hinter der Düse (INDX-Körper).", "umgesetzt"),
            ("Folge: Neigung zur Dockseite", "Im linken Streifen des Betts (ca. 60 mm) kann der Kopf unter z 300 kaum zu den Docks hin neigen (Karte Blatt 3). Dort neigt das Bett.", "Einschrän-\nkung"),
            ("Folge: Maschine größer", f"Türme auf R 400 (Wagengelenke bleiben R 290), Arme 570, Gelenkebene 200: {M.XR_OUT-M.XL_OUT:.0f} × {M.Y_B-M.Y_F:.0f} × {M.HEIGHT:.0f} mm (v4: 821 × 794 × 1783, mit Regal 1061 breit).", "Einschrän-\nkung"),
            ("unverändert aus v4", "Z 500 über den Delta, Docks z 250, gerades Andocken, E-Box rechts hinten, Heizung im Druckraum, Abluft mit HEPA + Aktivkohle, CPAP, Türteilung.", "übernommen")]
    fills = [Y_, G_, G_, G_, G_, G_, R_, R_, G_]
    y = s.table(18, 281, [62, 286, 30], rows, header=("Deine Rückmeldung", "Umsetzung in v5", "Stand"), fs=5.1, rh=4.3, fills=fills)
    cr = json.load(open(os.path.join(OUT, "clash_report_v5.json")))
    names = {"ref": "Düse z 150, Mitte", "unten": "Düse auf dem Band, Mitte", "oben": "Düse z 500, Mitte", "kipp": "Kopf 30° + Bett 12°", "kipp_seite": "Kopf 30° seitlich + Bett 15°",
             "kipp_dock": "Kopf 20° zu den Docks, x −127, z 320", "rand_links": "linker Rand vorn, z 125", "ecke_vl": "Ecke vorn links, z 0", "ecke_hr": "Ecke hinten rechts, z 500, 20°",
             "ecke_vr": "Ecke vorn rechts, z 250, 20°", "ecke_hl": "Ecke hinten links, z 500, 20°", "dock0": "Kopf am Dock T0", "dock3": "Kopf am Dock T3", "dock7": "Kopf am Dock T7",
             "vor_dock3": "Vorposition T3", "leer_vor4": "leerer Kopf vor T4", "bett_links": "Bett 15° zu den Docks", "bett_rechts": "Bett 15° nach rechts", "bett_vorn": "Bett 15° nach vorn",
             "bett_hinten": "Bett 15° nach hinten", "bett_schraeg": "Bett 15° schräg vorn links"}
    crow = []
    for pz, r in cr.items():
        m = r["min"]
        txt = f"{m[1]} / {m[2]}".replace("_", " ")
        crow.append((names.get(pz, pz), de(m[0]), txt[:56], f"{r['theta_max']:.0f}°"))
    half = (len(crow) + 1) // 2
    yy = y - 8
    s.text(18, yy + 3, "Abstandsprüfung am CAD-Zwilling (kleinster Abstand bewegter gegen feste Teile, mm)", 6.0, bold=True)
    for i, part in enumerate((crow[:half], crow[half:])):
        s.table(18 + i * 191, yy - 1, [52, 12, 106, 17], part, header=("Pose", "min", "zwischen", "Armwinkel"), fs=4.6, rh=4.0, align=["left", "right", "left", "right"])
    y3 = yy - 1 - (half + 1) * 4.0 - 6
    allmin = sorted((r["min"][0], pz) for pz, r in cr.items() if r["min"][0] > 1.0)
    s.note(18, y3, [f"Keine Durchdringung in {len(cr)} Posen. 0,3 mm = Düse auf dem Band (gewollt). Kleinste echte Abstände: 6 mm zwischen den Fingern und dem Bogen des Werkzeugs, das gegriffen wird (Spalt 20, Bogen 8);",
                    f"am Dock kleinster Abstand {de(min(cr[p]['min'][0] for p in ('dock0', 'dock3', 'dock7')))} mm (Kopf / Nachbarwerkzeug, Teilung 50). Schlauchmodell (v5/study5.py, {tj['n']} Formen): Andocken ≥ {tj['dock'][0]:.0f} mm, aktiver Schlauch zum Arm ≥ {tj['act_arm'][0]:.0f} mm,",
                    f"aktiver Schlauch zu geparkten Schläuchen ≥ {tj['act_tube'][0]:.0f} mm, Kopf senkrecht am linken Rand gegen die Dockseite ≥ {tj['print'][0]:.0f} mm."], fs=4.8, lh=3.8)
    s.note(18, y3 - 17, ["1. Schlauchbögen am Muster prüfen: eine Gasse, ein Werkzeug mit Führungsbogen, Halter. Das Modell rechnet den Schlauch als Biegestab; Reibung, Verdrehung und Schwingen beim schnellen Fahren fehlen.",
                         "2. Führungsbogen: Klemmung am INDX-Werkzeug und Kraft auf die Werkzeugaufnahme (Hebel 89 mm) am echten Teil prüfen; der Einlauf sitzt oben am Werkzeug.",
                         "3. Infinity Bed: Modulmaße, Befestigung und Regler unbekannt – größtes Risiko. Vor der Fertigung des Bettsterns mindestens Maßblatt oder Fotos vom Hersteller besorgen.",
                         f"4. Kugelpfannen ±{HJ['coneE']:.0f}° und Vorspannfedern bemustern; sonst Kopfneigung auf 25–30° begrenzen.",
                         "5. INDX ist von Bondtech für XY-Kopf-Kinematiken beschrieben; Werkzeugwechsel als eigene Gelenkraum-Folgen aus dem PentaSlicer, zuerst am Tisch testen.",
                         "6. Neigungsgrenze zur Dockseite (Blatt 3) in den PentaSlicer übernehmen. Wer sie kleiner will: Docks 35 mm weiter nach außen kostet 35 mm Breite und ca. 30 mm Höhe.",
                         "7. Wagen-Ausleger 110 mm (Türme R 400, Gelenke R 290): Steifigkeit rechnen. Versorgungsstrang (Link-Kabel + CPAP) braucht bei 500 mm Z einen Federzug.",
                         "8. Stückliste, Klipper, PentaSlicer und Präsentation sind noch nicht auf v5 – nach deiner Freigabe der Zeichnungen."], title="Offene Punkte", fs=4.8, lh=3.8)
    s.save(pdf, os.path.join(OUT, "Blatt_10.png"))


SHEETS = {6: sheet6, 7: sheet7, 8: sheet8, 9: sheet9, 10: sheet10}
