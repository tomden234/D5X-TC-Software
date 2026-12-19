"""D5X-TC Studie v13n - Blaetter: Gehaeuse buendig an den Tuermen, Riemen vor den Schienen, leichter Kopf, Gewichte, Tempo.   python3 -m v12.sheets_13n  ->  v12/out/D5X-TC_v13n_Schnell_und_schmal.pdf"""
import os, json, math
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon, Circle, Rectangle
from v5 import rend5 as R5
from . import frame12 as F, dwg12 as D, delta13n as M, delta13m as M0
OUT = F.OUT; NR = "D5X-13N-E"; TOT = 2
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC Studie v13n  |  festes Bett, Kopf ohne Neigung, auf Tempo ausgelegt", status="Studie – Entwurf v13j und CAD v12 unverändert", date="2026-12-03", **k)
c_ = lambda v, n=1: f"{v:.{n}f}".replace(".", ",")
def blatt1(P, J):
    s = Sheet("Gehäuse, Außenmaße, Gewicht", NR + "-01", "1 : 10", 1, TOT, "Wände bündig an den Türmen, vorn gerade in der Flucht der Filamentbox")
    m = J["masse"]; k = 0.1; lo = np.array([m["gesamt_x"][0], m["gesamt_y"][0], m["gesamt_z"][0]], float); hi = np.array([m["gesamt_x"][1], m["gesamt_y"][1], m["gesamt_z"][1]], float)
    zc = 0.5 * (lo[2] + hi[2]); yc = 0.5 * (lo[1] + hi[1]); cy = 196.0; inner = [p for p in P if p["grp"] not in ("Anbauten", "Huelle")]
    V = D.view(s, 64, cy, k, "top", (0, yc, 0), 470, 700, [p for p in inner if p["name"] not in ("Kopfplatte",) and not p["name"].startswith(("Kopfrahmen", "Schraube_"))], label="von oben (ohne Kopfplatte und Kopfrahmen)")
    pp = lambda pts: [tuple(V.p2((q[0], q[1], 0))) for q in pts]
    s.ax.add_patch(Polygon(pp(F.OUTLINE), closed=True, fc="none", ec="0.45", lw=0.5, ls=":", zorder=44)); s.ax.add_patch(Polygon(pp(M0.OUTLINE), closed=True, fc="none", ec="#C0392B", lw=0.6, ls="--", zorder=45))
    s.ax.add_patch(Circle(tuple(V.p2((0, 0, 0))), 210 * k, fc="none", ec="#1E7B34", lw=0.6, ls="--", zorder=46))
    for n, a in M.M0.TANG.items():
        q = V.p2(tuple((M.RT + (60 if n == "C" else 30)) * F.U3(a) + np.array([(-70 if n == "A" else 70 if n == "B" else 0), 0, 0]))); s.text(q[0], q[1], n, 4.6, bold=True, ha="center", color="#C00000", z=80)
    s.note(16, cy - 74, ["Rot gestrichelt: Rahmen der Studie v13m. Grau gepunktet: Stand v12 / v13j.", f"Knick an Turm A / B, schräge Wand {c_(m['winkel_schraeg'])}°, hinten {m['hinten_breit']} breit."], fs=3.4, lh=3.8)
    V = D.view(s, 172, cy, k, "front", (0, 0, zc), 430, 830, inner, label="von vorn")
    V.dim((lo[0], lo[2]), (hi[0], lo[2]), -5, "h", text=f"{m['gesamt'][0]} größte Breite (Rumpf mit Außenhaut {m['rumpf_mit_haut'][0]})"); V.dim((lo[0], lo[2]), (lo[0], hi[2]), -7, "v", text=f"{m['gesamt'][2]}")
    V = D.view(s, 292, cy, k, "right", (0, yc, zc), 660, 830, P, label="von rechts (Anbauten als Umriss)")
    V.dim((lo[1], lo[2]), (hi[1], lo[2]), -5, "h", text=f"{m['gesamt'][1]} mit Filamentbox und Schaltschrank (Rahmen {m['rahmen'][1]})")
    rows = [("Breite gesamt", "1048", "1020", str(m["gesamt"][0])), ("Rumpf Breite x Tiefe (Profile)", "1014 x 951", "986 x 911", f"{m['rahmen'][0]} x {m['rahmen'][1]}"), ("Tiefe mit Filamentbox + Schaltschrank", "1368", "1328", str(m["gesamt"][1])),
            ("Höhe Rollen bis Deckel", "1887", "1614", str(m["gesamt"][2])), ("Grundfläche Rumpf (m²)", c_(_flaeche(F.OUTLINE), 2), c_(_flaeche(M0.OUTLINE), 2), c_(_flaeche(M.OUTLINE), 2))]
    s.table(16, 112, (52, 18, 18, 16), rows, header=("Maß", "v13j", "v13m", "v13n"), fs=3.3, rh=4.0, align=("left", "right", "right", "right"))
    g = J["gewicht"]; mech = g["mechanik"]; kf = g["kammer_fest"]; W = g["waende"]; A_, B_, C_ = list(W.keys()); st = g["stand_v12"]
    rows = [(k_.split(" (")[0][:64], c_(v)) for k_, v in mech.items()] + [(k_.split(" (")[0], c_(v)) for k_, v in kf.items()]
    s.table(16, 78, (92, 14), rows, header=("Bestandteil (ohne Wände, ohne Anbauten)", "kg"), fs=3.2, rh=3.75, align=("left", "right"))
    s.text(16, 81.5, f"Summe {c_(sum(mech.values()) + sum(kf.values()))} kg; Profile {c_(g['profil_m']['p40'])} m 40 x 40 und {c_(g['profil_m']['p80'])} m 40 x 80 (Stand v12: {c_(st['profile'])} kg Profile)", 3.4, bold=True)
    rows = []
    for nm in (A_, B_, C_):
        rows.append((nm, " + ".join(f"{c_(v)}" for v in W[nm]["teile"].values()), c_(W[nm]["summe"]), c_(g["gesamt"][nm]["drucker_ohne_anbauten"]), c_(g["gesamt"][nm]["gesamt_leer"])))
    rows.append(("Stand v12 (Alu 2 + 2, Seitenscheiben PC, Hubbett)", "–", c_(st["kammer"]), c_(st["gesamt_leer"] - 21.9 - 38.6 - 3.3), c_(st["gesamt_leer"])))
    s.table(132, 96, (88, 40, 18, 28, 28), rows, header=("Wände (Seiten, Rückwand, Front oben); Türen immer Plexiglas 6", "Teile kg", "Wände kg", "Drucker ohne Anbauten", "gesamt, leer"), fs=3.25, rh=4.6, align=("left", "right", "right", "right", "right"))
    fl = g["flaechen"]; an = g["anbauten"]
    s.note(132, 68, [f"„gesamt, leer“ = Drucker + Schaltschrank mit Abluft und Netzteilen ({c_(list(an.values())[0])}) + Filamentbox ohne Spulen ({c_(list(an.values())[1])}) + Kabel / Bedienung ({c_(list(an.values())[2])}).",
                     f"Wandflächen: außen {c_(fl['aussen_m2'], 2)} m², innen {c_(fl['innen_m2'], 2)} m², Tür {c_(fl['tuer_m2'], 2)} m². Je 0,5 mm Alu-Blechdicke (innen und außen zusammen) ±{c_((fl['aussen_m2'] + fl['innen_m2']) * 0.5 * 2.7)} kg;",
                     f"je 1 mm Plexiglas (innen und außen zusammen) ±{c_((fl['aussen_m2'] + fl['innen_m2']) * 1.19)} kg. Plexiglas (PMMA) erweicht ab rund 100 °C und dehnt sich 2,5 mm je Meter bei 35 K – in v12 war deshalb PC gewählt (gleiches Gewicht).",
                     "Aus dem CAD-Modell: Profile, Platten, Schienen, Antrieb, Kopf, Bett. Übernommen aus v12: Schaltschrank, Filamentbox, Docks, Kabel. Geschätzt: Verbinder und Schrauben.",
                     "Bodenplatte 10 und Kopfplatte 6 sind unverändert dick; Bodenplatte 6 statt 10 spart weitere 6,5 kg.",
                     "Werkstoffe: Jedes Teil hat Werkstoff und Dichte (Teileliste; in der STEP-Datei als Eigenschaft). Die Profile sind Aluminium – als Stahl gerechnet wögen sie 123 statt 42 kg.",
                     "Hüllkörper (Filamentbox, Schaltschrank, Türen, Außenhaut) liegen in einer eigenen STEP-Datei und dürfen im CAD nicht mitgewogen werden."], fs=3.2, lh=3.7)
    return s
def _flaeche(Pp):
    xs = np.array(Pp); return 0.5 * abs(float(np.dot(xs[:, 0], np.roll(xs[:, 1], -1)) - np.dot(xs[:, 1], np.roll(xs[:, 0], -1)))) / 1e6
def blatt2(P, J):
    s = Sheet("Riemen vor den Schienen, Kopf, Tempo", NR + "-02", "1 : 2 … 1 : 4", 2, TOT, "Ein Riemen je Turm mittig zwischen den Schienen; Kopf: Gelenkrahmen und Träger aus einem Druckteil")
    FE = M.fest(); fa = lambda p: p["name"].endswith(("_C", "_C1", "_C2")) and p["grp"] in ("Antrieb", "Tuerme")
    Pw = lambda zc: [dict(name=nm, shape=sh.moved(M.loc(t=(0, 0, zc))), col=F.COL["druck"] if not nm.startswith("Fuehr") else F.COL["rail"], alpha=1.0, grp="Wagen") for nm, sh in M.wagenteile("C")]
    D.view(s, 62, 236, 0.33, "right", (0, M.RT - 95, M.Z_DRIVE - 40), (-150, 140), (-110, 60), [p for p in FE if fa(p) or p["name"] in ("Kopfplatte",)] + Pw(M.ZC_HI), label="① Turmkopf C von der Seite, Wagen in der höchsten Lage")
    D.view(s, 62, 152, 0.55, "top", (0, M.RT - 40, 0), 85, (-45, 60), [p for p in FE if fa(p) and p["name"].startswith(("Turm", "Schiene", "Zahnriemen"))] + [q for q in Pw(800.0) if not q["name"].startswith("Gabel")], label="② Schnitt von oben: Riemen zwischen den Schienen, hinter der Wagenplatte")
    D.view(s, 62, 66, 0.33, "right", (0, M.RT - 60, M.Z_IDLER + 40), (-150, 140), (-110, 110), [p for p in FE if fa(p)] + Pw(M.ZC_LO), label="③ Turmfuß C: Umlenkrolle mit Spanner, Wagen in der tiefsten Lage")
    Pm, g = M.beweglich((0.0, 0.0, 150.0)); tK = g["tK"]; kp = [p for p in Pm if p["grp"] == "Kopf"]
    D.view(s, 176, 222, 0.42, "top", (tK[0], tK[1] + 55, 0), 105, (-95, 95), kp, label="④ Kopf von oben: Gelenkrahmen, 6 Gabeln")
    D.view(s, 176, 120, 0.42, "right", (0, tK[1] + 55, 150 + 100), (-95, 95), (-105, 100), kp, label="⑤ Kopf von rechts")
    gw = J["gewicht"]; kn = gw["kopf"]; ko = gw["kopf_v12"]; rows = [(a.replace("Kopftraeger", "Kopfträger").replace("Kanaele", "Kanäle"), str(b)) for a, b in kn.items()] + [("Summe neu", str(sum(kn.values())))]
    s.table(232, 262, (58, 12), rows, header=("Kopf neu (bewegte Masse)", "g"), fs=3.2, rh=3.8, align=("left", "right"))
    rows = [(a.replace("Kopftraeger", "Kopfträger").replace("fuesse", "füße").replace("Kanaele", "Kanäle"), str(b)) for a, b in ko.items()] + [("Summe Stand v12", str(sum(ko.values())))]
    s.table(232, 212, (58, 12), rows, header=("zum Vergleich: Stand v12", "g"), fs=3.2, rh=3.8, align=("left", "right"))
    d = J["dyn"]; rows = []
    for r in d["motoren"]:
        nm = r["motor"].replace(" - nur zum Vergleich", "")
        for zn in ("Mitte (R 105)", "R 175", "ganz (R 210)"):
            rows.append((nm if zn.startswith("Mitte") else "", zn, c_(r[f"a_max {zn}"] / 1000.0, 0), *[("–" if r[f"v {zn} a{a}"] < 1 else f"{r[f'v {zn} a{a}']:.0f}") for a in (10, 20)]))
    s.table(307, 262, (46, 18, 9, 14, 14), rows, header=("Motor an 48 V, Scheibe 22 Zähne", "Bereich", "a max", "v bei 10", "v bei 20"), fs=2.9, rh=3.75, align=("left", "left", "right", "right", "right"))
    pk = d["punkt"]; ue = d["uebersetzung"]
    s.note(232, 166, ["Tempo (Modell wie Dynamikstudie v12: starre Körper, nutzbares Moment 0,7 x Haltemoment bis zur Eckdrehzahl, darüber ~ 1/n, Sicherheit 2):",
                      f"• Kopf {c_(d['masse_kopf_kg'], 2)} kg (v12: {c_(d['masse_kopf_v12_kg'], 2)}), Wagen {c_(d['masse_wagen_kg'], 2)} kg, Rotor des NEMA 23 wirkt am Riemen wie {c_(d['rotor_am_riemen_kg'], 2)} kg.",
                      f"• Der Wagen läuft bis {c_(ue['Mitte (R 105)'], 2)}-mal (Mitte), {c_(ue['R 175'], 2)}-mal (R 175) und {c_(ue['ganz (R 210)'], 2)}-mal (Rand) so schnell wie der Kopf – der Rand bestimmt die Grenze.",
                      "• a max in m/s², v in mm/s bei 10 bzw. 20 m/s². Mit dem Closed-Loop-Motor 2,0 Nm / 5 A: 1000 mm/s bis etwa R 175 bei 10 m/s²,",
                      "  in der Mitte auch bei 20 m/s²; am äußersten Rand 570 … 830 mm/s. Der NEMA 17 reicht für dieses Ziel nicht.",
                      f"• Riemenkraft bei 1000 mm/s und 20 m/s² höchstens {pk['1000 mm/s, 20 m/s2, ganz (R 210)']['riemenkraft_N']} N; Stabkraft {c_(d['stabkraft']['ruhe_N'])} N in Ruhe + {c_(d['stabkraft']['je_ms2_N'], 2)} N je m/s².",
                      f"• Erste Eigenfrequenz aus dem Riemen (AT3-10 Stahlcord, EA 70 kN ANGENOMMEN): {c_(d['eigenfrequenz_Hz']['min'], 0)} … {c_(d['eigenfrequenz_Hz']['max'], 0)} Hz → Input Shaper nötig.",
                      "• Drucken: Die Schmelzleistung begrenzt. Bei 40 mm³/s (Angabe von Bondtech zum INDX, nicht gemessen) sind das 440 mm/s bei 0,2 x 0,45",
                      "  und 1000 mm/s nur bei 0,1 x 0,4. 800 … 1000 mm/s sind also Verfahr- und Leerfahrtempo.",
                      f"• Ab rund {c_(d['stabkraft']['ruhe_N'] / d['stabkraft']['je_ms2_N'], 1)} m/s² wechseln einzelne Arme von Zug auf Druck: Das Spiel der igubal-Gelenkköpfe wird dann sichtbar – am Muster messen.",
                      "", "Antrieb: Motor → spielfreie Kupplung → Welle Ø 8 in Lager 688 (am Turm) und Flanschlager KFL08 → Scheibe 22 Zähne dazwischen (zweischnittig).",
                      "Alles liegt vor dem Turm innerhalb x ±38; hinter der Wagenplatte bis y 36, der Spanner bis y 40. Der Kopf kommt bis y 50 heran.",
                      "Schienen auf x ±30 statt ±25, damit die Scheibe Ø 25 zwischen die Führungswagen passt (3 mm Luft je Seite)."], fs=3.1, lh=3.55)
    pr = J.get("pruefung", {}); rows = []
    for art, nm in (("druck", "Druckraum"), ("dock", "Docks")):
        for k_, r in sorted(pr.get(art, {}).items(), key=lambda kv: kv[1]["min"])[:6]:
            if "Gelenkrahmen (bewegt)" in k_ or "Wagen (bewegt)" in k_: continue
            rows.append((nm, k_.replace("->", "→").replace("Fuehrungsbogen", "Führungsbogen").replace(" (bewegt)", "").replace("Traeger", "Träger").replace("Gabel_Kopf", "Gabel am Kopf").replace("Gabel_Wagen", "Gabel am Wagen").replace("Achsabstand - 21", "Achsen").replace("_", " ")[:52], c_(r["min"], 1)))
    for k_, v in sorted(J.get("wand", {}).items(), key=lambda kv: kv[1][0])[:4]: rows.append(("Wand", k_.replace("->", "→").replace("_", " "), c_(v[0], 1)))
    tu = J.get("turm", {})
    if "kopf_vor_turm" in tu: rows.append(("vor dem Turm", "Rahmen / Gabeln / Arme → Spanner, Riemen, Schienen", c_(tu["kopf_vor_turm"][0], 1)))
    s.table(232, 92, (22, 80, 12), rows, header=("Bereich", "kleinster Abstand über alle Lagen (Körper)", "mm"), fs=3.0, rh=3.5, align=("left", "left", "right"))
    info = J.get("pruefung_info", {}); s.text(232, 95.5, f"Prüfung: {info.get('lagen', '–')} Lagen, {info.get('abstaende', '–')} Körperabstände", 3.3, bold=True)
    return s
def main():
    J = json.load(open(M.JS)); P = [p for p in M.fest() if p.get("slot") != 3] + M.beweglich((0.0, 0.0, 150.0))[0]; fn = os.path.join(OUT, "D5X-TC_v13n_Schnell_und_schmal.pdf")
    with PdfPages(fn) as pdf:
        for i, b in enumerate((blatt1, blatt2)): b(P, J).save(pdf, os.path.join(OUT, f"v13n_blatt{i + 1}.png"))
    print(fn)
if __name__ == "__main__":
    main()
