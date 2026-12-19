"""D5X-TC Studie v13m - Blaetter zum CAD-Huellmodell: klassischer Delta, festes Bett.   python3 -m v12.sheets_13m  ->  v12/out/D5X-TC_v13m_Delta_festes_Bett.pdf"""
import os, json, math
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon, Circle, Rectangle
from v5 import rend5 as R5
from . import frame12 as F, dwg12 as D, delta13m as M
OUT = F.OUT; NR = "D5X-13M-E"; TOT = 2
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC Studie v13m  |  Delta mit festem Bett, Kopf ohne Neigung", status="Studie – Entwurf v13j und CAD v12 unverändert", date="2026-12-03", **k)
c_ = lambda v, n=1: f"{v:.{n}f}".replace(".", ",")
def modell(tcp5=(0.0, 0.0, 150.0), tool=3):
    P = [p for p in M.fest() if p.get("slot") != tool]; Pm, g = M.beweglich(tcp5); return P + Pm
def blatt1(P, J):
    s = Sheet("Gesamtansichten und Außenmaße", NR + "-01", "1 : 10", 1, TOT, "Hüllmodell: Hauptkörper maßgenau, ohne Schrauben und Kleinteile")
    m = J["masse"]; m["rahmen"] = [int(2 * (M.XF + 20) + 0.5), int(M.YBP - M.YFP + 40 + 0.5)]; k = 0.1; lo = np.array([m["gesamt_x"][0], m["gesamt_y"][0], m["gesamt_z"][0]], float); hi = np.array([m["gesamt_x"][1], m["gesamt_y"][1], m["gesamt_z"][1]], float)
    zc = 0.5 * (lo[2] + hi[2]); yc = 0.5 * (lo[1] + hi[1]); cy = 182.0
    inner = [p for p in P if p["grp"] not in ("Anbauten", "Huelle")]
    def raum(V, ax_):
        e = np.array([1.0, 0, 0]) if ax_ == "x" else np.array([0, 1.0, 0]); z = np.array([0, 0, 1.0]); pp = lambda pts: [tuple(V.p2(q)) for q in pts]
        s.ax.add_patch(Polygon(pp([-210 * e, 210 * e, 210 * e + 500 * z, -210 * e + 500 * z]), closed=True, fc="#7FD48A", ec="#1E7B34", lw=0.4, alpha=0.5, zorder=40))
    V = D.view(s, 70, cy, k, "front", (0, 0, zc), 545, 830, inner, label="von vorn (Tür)"); raum(V, "x")
    V.dim((lo[0], lo[2]), (hi[0], lo[2]), -5, "h", text=f"{m['gesamt'][0]} mit Türgriffen (Rahmen {m['rahmen'][0]})"); V.dim((lo[0], lo[2]), (lo[0], hi[2]), -7, "v", text=f"{m['gesamt'][2]} (Rollen bis Schraubenköpfe am Deckel)")
    V = D.view(s, 208, cy, k, "right", (0, yc, zc), 700, 830, P, label="von rechts (Filamentbox, Tür, Schaltschrank als Umriss)"); raum(V, "y")
    V.dim((lo[1], lo[2]), (hi[1], lo[2]), -5, "h", text=f"{m['gesamt'][1]} mit Filamentbox und Schaltschrank (Rahmen {m['rahmen'][1]})")
    V = D.view(s, 346, cy, k, "top", (0, yc, 0), 545, 700, [p for p in inner if p["name"] not in ("Kopfplatte",) and not p["name"].startswith(("Kopfrahmen", "Schraube_"))], label="von oben (ohne Kopfplatte und Kopfrahmen)")
    s.ax.add_patch(Circle(tuple(V.p2((0, 0, 0))), 210 * k, fc="none", ec="#1E7B34", lw=0.6, ls="--", zorder=45))
    for n, a in M.TANG.items():
        q = V.p2(tuple((M.RT + 95) * F.U3(a) * np.array([1.0, 1.0 if n == "C" else 0.75, 1.0]))); s.text(q[0], q[1], "Turm " + n, 4.2, bold=True, ha="center", color="#C00000", z=80)
    q = V.p2((0, M.YFP - 75, 0)); s.text(q[0], q[1], "Front: Dockreihe über der Tür, 30 weiter innen als heute", 3.4, ha="center", z=80)
    kin = J["kin"]
    rows = [("Turmradius", "400", "390", c_(kin["RT"], 0)), ("Armlänge Gelenkmitte – Gelenkmitte", "570", "530", c_(kin["L"], 0)), ("Dockreihe und Frontwand nach innen", "0", "30", c_(kin["DX"], 0)),
            ("Wagenmitte tiefste / höchste Lage", "425 / 1299", "– / 1233", f"{M.ZC_LO} / {M.ZC_HI:.0f}"), ("Breite gesamt", "1048", "1031", str(m["gesamt"][0])), ("Tiefe Rahmen", "952", "912", str(m["rahmen"][1])),
            ("Tiefe mit Filamentbox und Schaltschrank", "1368", "1330", str(m["gesamt"][1])), ("Höhe Rollen bis Deckel", "1887", "1649", str(m["gesamt"][2]))]
    s.table(16, 93, (68, 24, 32, 24), rows, header=("Maß", "Stand v13j", "Schätzung 17:05", "CAD-Modell"), fs=4.0, rh=4.9, align=("left", "right", "right", "right"))
    s.note(16, 42, [f"Gegenüber Stand v13j: Breite {m['gesamt'][0] - 1048:+d}, Tiefe {m['gesamt'][1] - 1368:+d}, Höhe {m['gesamt'][2] - 1887:+d} mm.",
                    f"Gegenüber der Schätzung: Breite {m['gesamt'][0] - 1031:+d} (die Frontpfosten rücken an der schrägen Seitenwand mit nach innen),",
                    f"Tiefe {m['gesamt'][1] - 1330:+d}, Höhe {m['gesamt'][2] - 1649:+d}: in der Schätzung waren 26 mm doppelt gezählt, NEMA 23 kostet 15 statt 20,",
                    "die Arme sind 10 kürzer (Gelenkmitte 60 statt 45 hinter der Düse), die Gelenkebene liegt 6 höher.",
                    "Grün: Druckraum Ø 420 x 500. Kopf in der Lage Düse (0, 0, 150), Werkzeug T4 am Kopf."], fs=3.8, lh=4.2)
    s.note(172, 89, ["Aufbau des Modells", "• Rahmen, Pfosten, Türme, Boden- und Kopfplatte wie v12, neu bemaßt: Front 30 nach innen, Türme auf R 390, Rückwand 67 hinter Turm C,",
                     "  Seitenwände im gleichen Winkel (12,5°) und im gleichen Abstand zu den Türmen A / B wie heute.",
                     "• Festes Bett: PEI-Blech, Platte 8, Heizmatte, Dämmung, 3 Stützen auf der Bodenplatte. Boden 60 unter der Druckfläche (Annahme),",
                     "  Sockel wie heute (Grundrahmen 80 + Rollen 65).",
                     f"• Je Turm 1 Wagen auf 2 Schienen MGN15 (L {M.RAIL_L:.0f}), 2 Riemen neben dem Turm, 1 Welle quer vor dem Turmkopf in 2 Flanschlagern KFL08,",
                     "  1 Motor NEMA 23 Closed Loop (76 lang + Geber) parallel davor im Kopfraum, kurzer Zwischenriemen; gespannt wird unten an den Umlenkrollen.",
                     f"• Kopf: Gelenkplatte auf der Höhe wie v12 (Oberseite 171 über der Düse), Gabeln 20 hoch → Gelenkebene 191. Gelenkkreis r 60, Mitte {M.CX:.0f} hinter der Düse.",
                     "• 6 Arme: CFK-Rohr 10 x 6 mit Gelenkkopf igubal KCRM-06 an beiden Enden, in gedruckten Gabeln auf Zylinderstiften (wie Entwurf v13j).",
                     "• INDX, Träger, CPAP, Docks, Dockleiste, geparkte Werkzeuge, Bögen und Schläuche unverändert aus v12; die Dockseite ist um 30 verschoben.",
                     "• Anbauten mit den Maßen aus v12 als Hüllkörper. Nicht im Modell: Reinigungsstation, Kameras, Kabel, Schlauch zum Kopf, Eckverbinder, Schrauben."], fs=3.5, lh=4.0)
    return s
def blatt2(P, J):
    s = Sheet("Engstellen, Antrieb, Prüfergebnis", NR + "-02", "1 : 2,8 … 1 : 13", 2, TOT, "Abstände mit den Körpern gerechnet (BRepExtrema); Vorfilter 10 mm über Hüllquader")
    m = J["masse"]; zc = 0.5 * (m["gesamt_z"][0] + m["gesamt_z"][1]); yc = 0.5 * (m["gesamt_y"][0] + m["gesamt_y"][1])
    D.view(s, 62, 212, 0.075, R5.iso(-38, 20), (0, yc, zc), 620, 870, P, label="① Schrägbild von vorn links")
    # ---- Kopf im Dock
    tcp = (-312.0 + M.DX, -25.0, 518.0); kd = int(round((175.0 - tcp[1]) / 50.0)); Pd = [p for p in M.fest() if p.get("slot") != kd]; Pm, g = M.beweglich(tcp); tw_ = g["tK"]
    fl = lambda p: (p["grp"] == "Docks" and not p["name"].startswith("Filament")) or p["grp"] == "Kopf" or p["name"].startswith("Tuersturz")
    D.view(s, 166, 222, 0.33, "top", (tw_[0], tw_[1], 0), 125, (-125, 140), [p for p in Pd + Pm if fl(p)], label=f"② Kopf im Dock T{kd + 1} von oben (Arme ausgeblendet)")
    pr = J["pruefung"]["dock"]; a1 = pr["Gelenkplatte -> Docks: Fuehrungsbogen"]["min"]; a2 = pr["Gabel_Kopf -> Docks: Fuehrungsbogen"]["min"]; a3 = pr["Arm -> Docks: Fuehrungsbogen"]["min"]
    s.note(125, 174, ["Engste Stelle: Gelenkplatte ↔ Führungsbogen des Nachbar-", f"werkzeugs {c_(a1, 2)} mm; Gabeln {c_(a2)} mm, Arme {c_(a3)} mm.", "Die vorderen Gabeln stehen zwischen den Bögen der Nachbarn."], fs=3.7, lh=4.1)
    D.view(s, 264, 226, 0.3, "right", (0, tw_[1] - 15, 640.0), (-135, 135), (-140, 130), [p for p in Pd + Pm if fl(p) or p["grp"] == "Arme"], label="③ dieselbe Lage von rechts")
    # ---- Kopf am hinteren Rand vor Turm C
    tcp = (210.0, 0.0, 170.0); Pm2, g2 = M.beweglich(tcp); fc = lambda p: p["name"].endswith(("_C", "_C1", "_C2")) or p["grp"] == "Kopf" or p["grp"] == "Bett"
    D.view(s, 366, 218, 0.25, "right", (0, 300.0, 400.0), (-140, 100), (-230, 220), [p for p in M.fest() + Pm2 if fc(p) and not p["name"].startswith(("Wagen", "Fuehrungswagen", "Gabel_Wagen"))], label="④ Kopf am hinteren Rand")
    tl = J.get("turmluft", {})
    s.note(308, 156, ["Düse (0, 210, 170): Kopfgelenke 60 vor der Turmfläche.", f"Spanner, Rollen und Riemen liegen neben dem Turm → {c_(tl.get('min', 0))} mm Luft."], fs=3.7, lh=4.1)
    # ---- Turmkopf
    fa = lambda p: p["name"].endswith(("_C", "_C1", "_C2")) and p["grp"] in ("Antrieb", "Tuerme") or p["name"] in ("Kopfplatte", "Kopfrahmen_hinten")
    Pw = [dict(name=nm, shape=sh.moved(M.loc(t=(0, 0, M.ZC_HI))), col=F.COL["druck"] if not nm.startswith("Fuehr") else F.COL["rail"], alpha=1.0, grp="Wagen") for nm, sh in M.wagenteile("C")]
    D.view(s, 62, 97, 0.36, "front", (0, 0, M.Z_DRIVE - 45), 135, (-90, 95), [p for p in M.fest() if fa(p)] + Pw, label="⑤ Turmkopf C von vorn, Wagen in der höchsten Lage")
    D.view(s, 62, 38, 0.36, "top", (0, M.RT - 40, 0), 135, (-62, 50), [p for p in M.fest() if fa(p) and p["name"] not in ("Kopfplatte", "Kopfrahmen_hinten")], label="⑥ Turmkopf C von oben")
    # ---- Tabellen
    nice = lambda k: k.replace("->", "→").replace("Fuehrungsbogen", "Führungsbogen").replace(" (bewegt)", "").replace("Traeger", "Träger").replace("Gabel_Kopf", "Gabel am Kopf").replace("Gabel_Wagen", "Gabel am Wagen").replace("Tuerme", "Turm / Schienenträger").replace("_", " ")
    rows = []
    for art, nm in (("druck", "Druckraum"), ("dock", "Docks")):
        for k, r in sorted(J["pruefung"][art].items(), key=lambda kv: kv[1]["min"]):
            if "Achsabstand" in k: k = "Arm → Arm (Achsabstand − 21)"
            if "Gelenkplatte (bewegt)" in k or "Wagen (bewegt)" in k: k += " – Gelenkkopf über dem Gabelfuß, gewollt"
            rows.append((nm, nice(k), c_(r["min"], 1)))
    if tl: rows.append(("vor dem Turm", "Platte / Gabeln / Arme → Spanner, Rolle, Riemen, Schiene", c_(tl["min"], 1)))
    for k, v in sorted(J.get("wagen_turm", {}).items(), key=lambda kv: kv[1][0])[:3]: rows.append(("Wagen am Turm", nice(k), c_(v[0], 1)))
    for k, v in list(J.get("fest", {}).items())[:5:2]: rows.append(("feste Teile", nice(k), c_(v[0], 1)))
    s.table(118, 142, (27, 116, 13), rows, header=("Bereich", "Paarung (kleinster Abstand über alle Lagen)", "mm"), fs=3.8, rh=4.4, align=("left", "left", "right"))
    b = J["kin"]["bolzen"]; info = J.get("pruefung_info", {}); f0 = list(J.get("fest", {"x": [0]}).values())[0][0]
    s.note(282, 143, [f"Prüfung: {info.get('lagen', '–')} Lagen, {info.get('abstaende', '–')} Körperabstände.", "Druckraum: 6 Höhen, Rand R 210 in 24 Richtungen, R 105, Mitte, oben zusätzlich R 175 / 195.",
                      "Docks: alle 32 Lagen + 16 Zwischenlagen der Anfahrt.", f"Bewegte Teile: kein Kontakt, kleinster Abstand {c_(a1, 2)} mm. Was nicht in der Tabelle steht,", "ist weiter als 10 mm auseinander.",
                      "Nicht neu geprüft: INDX / Werkzeug gegen das eigene Dock (Lage wie in v12).", "",
                      f"Gelenkköpfe KCRM-06, Bolzen waagrecht: Kippwinkel an A / B {c_(b[0]['kipp'])}°, an C {c_(b[2]['kipp'])}°.", "Katalog 40°, nutzbar geschätzt 34 … 37° → am Muster messen.",
                      f"Armwinkel gegen die Senkrechte höchstens {c_(J['kin']['theta_max'])}°.", "",
                      "Was das CAD-Modell gegenüber der Schätzung geändert hat", "1. Riemen dürfen nicht vor dem Turm laufen: dort fährt der Kopf bis rund 50 mm an die",
                      "   Turmfläche (erster Aufbau: Kontakt). → Welle bei y 20, beide Riemen neben dem Turm.", "2. Motor koaxial an der Welle: an A / B stößt ein 76 langer Motor an den vorderen",
                      "   Kopfrahmen (56 lang hätte 16,5 mm Luft). → Motor parallel mit Zwischenriemen.", "3. Stehlager KP08 stoßen an A / B an den seitlichen Kopfrahmen. → Flanschlager",
                      f"   KFL08 an Wangen; Luft Konsole ↔ Kopfrahmen {c_(f0)} mm.", "4. Gelenkplatte vorn auf Fußbreite der Gabeln: 8,3 statt 6,4 mm zu den Bögen.",
                      "5. Kammerdecke an den drei Turmköpfen aussparen (wie heute)."], fs=3.7, lh=4.25)
    return s
def main():
    J = json.load(open(M.JS)); P = modell(); fn = os.path.join(OUT, "D5X-TC_v13m_Delta_festes_Bett.pdf")
    with PdfPages(fn) as pdf:
        for i, b in enumerate((blatt1, blatt2)): b(P, J).save(pdf, os.path.join(OUT, f"v13m_blatt{i + 1}.png"))
    print(fn)
if __name__ == "__main__":
    main()
