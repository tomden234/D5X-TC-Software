"""D5X-TC v13o - Zeichnungssatz, Blaetter 4 ... 9 (Kopf, Dock / Bett / Scheiben, Pruefung / Tempo, Zusatz Kippen, Zusatz Halter)."""
import os, json, math
import numpy as np
from matplotlib.patches import Polygon, Circle, Rectangle
from v5 import rend5 as R5
from . import frame12 as F, dwg12 as D, head12 as H, delta13o as M
from .sheets_13o import Sheet, NR, TOT, c_, name_de
OUT = F.OUT; RZ = H.RZ
def blatt4(P, j):
    s = Sheet("Kopf, Kugelgelenke, Werkzeugaufnahme", NR + "-04", "1 : 1 … 1 : 2,5", 4, TOT, "Düse 30 vor der Gelenkmitte (v13n: 60); spielfreie Gelenke aus Kaufteilen: Kugelbolzen + Pfanne + Zugfeder")
    Pm, g = M.beweglich((0.0, 0.0, 150.0)); kp = [p for p in Pm if p["grp"] == "Kopf"]; ar = [p for p in Pm if p["grp"] == "Arme"]
    D.view(s, 55, 222, 0.5, "top", (0, 34, 0), 95, (-70, 75), kp, label="① Kopf von oben: Platte CFK 5 voll")
    D.view(s, 55, 112, 0.5, "right", (0, 34, 150 + 100), (-80, 80), (-105, 105), kp, label="② Kopf von rechts")
    D.view(s, 142, 112, 0.5, "front", (0, 0, 150 + 100), 85, (-105, 105), kp, label="③ Kopf von vorn")
    c = [p for p in Pm if p["name"] in ("Kugelachse_Kopf_C", "Sattel_Kopf_C", "Arm_C1", "Arm_C2", "Feder_Kopf_C", "Gelenkplatte")]; cc = np.array([p for p in Pm if p["name"] == "Kugelachse_Kopf_C"][0]["shape"].Center().toTuple())
    D.view(s, 142, 226, 0.62, R5.iso(-150, 24), cc + np.array([0, 0, 22.0]), 52, (-28, 50), c, label="④ Gelenk: Kugelachse, Pfannen, Zugfeder")
    # Werkzeugaufnahme: Kopf in der Endlage an Dock 4 mit den Nachbarn
    tcp = (-311.5 + M.DX, 25.0, 518.0); Pd, gd = M.beweglich(tcp); FE = M.fest(); nb = [p for p in FE if p["grp"] == "Docks" and (p["name"] in ("Dockleiste",) or p["name"].endswith(("_T2", "_T3", "_T5", "_T6")))] + [p for p in FE if p["name"] == "Dockholm"]
    hd = [p for p in Pd if p["grp"] in ("Kopf", "Arme")]; tK = gd["tK"]
    D.view(s, 242, 224, 0.45, "top", (tK[0], tK[1] + 20, 0), 140, (-95, 75), nb + [p for p in hd if p["grp"] == "Kopf"], label="⑤ Werkzeugaufnahme an Dock 4 von oben (ohne Arme)")
    D.view(s, 242, 108, 0.4, "right", (0, tK[1] + 20, 518 + 110), (-110, 150), (-125, 150), [p for p in nb if p["name"].endswith(("_T3", "_T5")) or p["name"] in ("Dockleiste", "Dockholm")] + hd, label="⑥ Werkzeugaufnahme von rechts")
    g_ = j["gewicht"]; kn = g_["kopf"]; rows = [(name_de(a), str(b)) for a, b in kn.items()] + [("Summe v13o", str(sum(kn.values()))), ("zum Vergleich v13n / Stand v12", "999 / 1176")]
    s.table(326, 264, (64, 14), rows, header=("Kopf, bewegte Masse", "g"), fs=3.0, rh=3.6, align=("left", "right"))
    sp = g_["kopf_schwerpunkt"]; pr = j.get("pruefung", {}); dk = pr.get("dock", {}); rows = [(name_de(k_.replace("->", "→").replace(" (bewegt)", "").replace("Docks: ", "")).replace("Achsabstand - 21", "Achsen")[:58], c_(r["min"], 1)) for k_, r in sorted(dk.items(), key=lambda kv: kv[1]["min"])[:8]]
    s.table(326, 212, (64, 14), rows, header=("Werkzeugaufnahme, alle 8 Docks: kleinster Abstand", "mm"), fs=2.9, rh=3.4, align=("left", "right"))
    s.note(312, 176, [f"Schwerpunkt der bewegten Kopfmasse: {c_(sp[0], 0)} hinter der Düse, Gelenkmitte bei {M.CX:.0f} → Versatz {c_(M.CX - sp[0], 0)} mm (v13n: 20).",
                      "Die Düse kann nicht in die Plattenmitte: Im Dock stehen 50 neben dem Kopf die Führungsbögen und",
                      "Schläuche der Nachbarwerkzeuge. Die Platte endet 22 vor der Düse; die vorderen Kugeln der Türme A / B",
                      "liegen zwischen zwei Nachbarbögen (y ±23), die Arme steigen darüber hinweg.",
                      "Platte: CFK 5, voll; Fenster 30 x 26 für den CPAP-Schlauch, vorn 24 breit offen (v13n: 16).",
                      "Gelenk (12 Stück gleich): Kugelbolzen DIN 71803 C 10 in einem Abstandsbolzen M6 x 56 (Kugelmitten 80),",
                      "Pfanne gedruckt (iglidur) am CFK-Rohr 10 x 8, Öffnung zur Paarmitte. 2 Zugfedern je Armpaar halten die",
                      "Pfannen spielfrei auf den Kugeln. Nichts steht über die Platte über: Sättel und Bolzen liegen auf der Platte.",
                      "Schwenkbereich der Pfanne über ±60° (nötig: 32° quer, 66° längs).",
                      f"Kopfträger: ein Druckteil mit Dreieckfenstern, {kn.get('Kopftraeger gedruckt', 0)} g (v13n 74 g, v12 135 g); Vorschlag aus der",
                      "Topologieoptimierung auf Blatt 9.", "ANNAHMEN: INDX 300 g, Werkzeug 30 g, Kabelanteil 150 g."], fs=3.0, lh=3.5)
    return s
def blatt5(P, j):
    s = Sheet("Dock, Bett, Scheiben, Kabelkanäle", NR + "-05", "1 : 2 … 1 : 10", 5, TOT, "Dockleiste 400 direkt am Dockholm 40 x 40; Bett 10 über dem Boden mit 3 Stellschrauben; alle Scheiben Polycarbonat")
    FE = M.fest(); dk = [p for p in FE if p["grp"] == "Docks"] + [p for p in FE if p["name"] in ("Dockholm", "Knoten_Pfosten_VL_570", "Knoten_Pfosten_VR_570", "Ring_570_Seite_gerade_L", "Ring_570_Seite_gerade_R", "Pfosten_VL", "Pfosten_VR")]
    D.view(s, 98, 240, 0.2, "front", (0, 0, 640), 400, (-100, 160), dk, label="① Dock von vorn: Leiste 400, 8 Docks am Dockholm")
    D.view(s, 232, 236, 0.36, "right", (0, M.Y_DH + 50, 610), (-70, 110), (-80, 130), [p for p in dk if not p["name"].startswith(("Ring", "Pfosten", "Knoten")) and (p["name"].endswith("_T4") or p["name"].startswith("Dock"))], label="② Dock von rechts: Leiste direkt am Profil")
    bt = [p for p in FE if p["grp"] == "Bett" or p["name"] in ("Boden_PC_getoent", "Bodenholm_laengs_hinten", "Bodenholm_quer", "Bodenholm_laengs_vorn", "Knoten_Bodenkreuz_vorn", "Kabelkanal_Boden")]
    D.view(s, 98, 160, 0.34, "right", (0, -60, -55), (-245, 245), (-70, 60), bt, label="③ Bett von rechts")
    D.view(s, 232, 154, 1.0, "front", (0, -150, -30), 42, (-35, 34), [p for p in bt if not p["name"].startswith(("Kabel", "Knoten"))], label="④ Stellschraube M6 von oben, Druckfeder")
    kb = [p for p in FE if p["grp"] == "Kabel" or p["name"].startswith(("Dachholm", "Turm_", "Bodenholm", "Kopfrahmen_hinten", "Grundrahmen_hinten")) or p["name"].startswith("Motor_")]
    D.view(s, 48, 64, 0.052, R5.iso(-128, 24), (0, 0, 620), 560, 860, kb, label="⑤ Kabelkanäle 25 x 40")
    rows = []
    for p in FE:
        if p["grp"] != "Waende": continue
        b = p["mbase"].BoundingBox(); dm = sorted([b.xlen, b.ylen, b.zlen], reverse=True); form = "Sonderform nach DXF" if p["name"].startswith(("Deckel", "Boden")) else "Rechteck"
        rows.append((name_de(p["name"]), "PC getönt (dunkel)" if "Boden" in p["name"] else "PC klar", f"{dm[0]:.0f} x {dm[1]:.0f}", c_(dm[2], 0), form, c_(j["gewicht"]["waende_pc"].get(p["name"], 0.0), 2)))
    s.table(96, 104, (50, 30, 26, 12, 34, 12), rows, header=("Scheibe", "Werkstoff", "Maß (mm)", "Dicke", "Form", "kg"), fs=3.0, rh=3.5, align=("left", "left", "right", "right", "left", "right"))
    s.note(296, 264, ["Dock: Der Dockholm (40 x 40) sitzt direkt vor der Dockleiste auf Höhe 570 und ersetzt den Türsturz;",
                      "die Seitenringe liegen deshalb auf 570 statt 500. Die Dockhöhe ist unverändert (Düsen bei z 520):",
                      "volle Druckhöhe 500 bleibt. Die Winkelkonsolen entfallen.",
                      "Bett: 3 Senkschrauben M6 von oben durch die Bettplatte in Nutensteine der Bodenprofile, je eine",
                      "Druckfeder; Heizmatte und Dämmung sind an den 3 Stellen ausgespart. Der Boden liegt 34 höher als in v13n.",
                      "Polycarbonat hält dauernd rund 100 … 115 °C aus; unter dem Bett liegen 6 Dämmung und 10 Luft.",
                      "Scheiben: außen auf den Profilflächen, Linsenschrauben M5 in Nutensteine (Bohrung Ø 7 wegen der",
                      "Wärmedehnung: PC dehnt sich rund 0,065 mm je Meter und Kelvin). Die Türen schlagen auf den Pfosten an.",
                      "Zuschnitt: Rechtecke gesägt, Deckel und Boden als Sonderform gefräst (DXF liegt bei). PC wird",
                      "gefräst oder gesägt – Laserschnitt verfärbt die Kanten.",
                      "Einfache Verglasung, damit die Technik sichtbar bleibt; Innenscheiben auf den Profil-Innenflächen",
                      "sind möglich (der Kopf ist gegen diese Ebene geprüft) und halbieren etwa den Wärmeverlust.",
                      "Kabel: Kanal am Dach-Längsholm und am Querholm zu den 3 Motoren, außen an der Rückwand zum",
                      "Schaltschrank; unter dem Boden am Längsholm für Bettheizung und Fühler. Der Schlauch- und",
                      "Kabelstrang zum Kopf (Schlauchstudie) ist noch offen."], fs=3.0, lh=3.5)
    return s
def blatt6(P, j):
    s = Sheet("Prüfung mit den Körpern, Tempo", NR + "-06", "–", 6, TOT, "Kollisionsprüfung über alle Pflichtlagen und alle 8 Docks; Auslegung der Antriebe")
    pr = j.get("pruefung", {}); info = j.get("pruefung_info", {}); rows = []
    for art, nm in (("druck", "Druckraum"), ("dock", "Docks")):
        for k_, r in sorted(pr.get(art, {}).items(), key=lambda kv: kv[1]["min"])[:9]: rows.append((nm, name_de(k_.replace("->", "→").replace(" (bewegt)", "")).replace("Achsabstand - 21", "Achsen")[:60], c_(r["min"], 1), str(r["kontakt"]), name_de(r["bei"])[:74]))
    for k_, v in sorted(j.get("wand", {}).items(), key=lambda kv: kv[1][0])[:4]: rows.append(("Wandebene", name_de(k_.replace("->", "→")), c_(v[0], 1), "0", name_de(v[1])[:74]))
    for k_, v in sorted(j.get("feder", {}).items(), key=lambda kv: kv[1][0])[:4]: rows.append(("Zugfedern", name_de(k_.replace("->", "→")), c_(v[0], 1), "0", name_de(v[1])[:74]))
    tu = j.get("turm", {})
    if "kopf_vor_turm" in tu: rows.append(("vor dem Turm", "Platte / Kugelachsen / Arme → Schiene, Riemen, Spanner", c_(tu["kopf_vor_turm"][0], 1), "0", name_de(tu["kopf_vor_turm"][1])[:74]))
    s.table(14, 264, (22, 88, 12, 14, 112), rows, header=("Bereich", "Paarung", "mm", "Kontakte", "engste Stelle"), fs=2.8, rh=3.3, align=("left", "left", "right", "right", "left"))
    s.text(14, 268, f"Prüfung: {info.get('lagen', '–')} Lagen (Druckraum Ø 420 x 500 in 6 Höhen, 48 Docklagen), {info.get('abstaende', '–')} Körperabstände, kein Kontakt", 3.4, bold=True)
    d = j["dyn"]; rows = []
    for r in d["motoren"]:
        nm = r["motor"].replace(" - nur zum Vergleich", "")
        for zn in ("Mitte (R 105)", "R 175", "ganz (R 210)"): rows.append((nm if zn.startswith("Mitte") else "", zn, c_(r[f"a_max {zn}"] / 1000.0, 0), *[("–" if r[f"v {zn} a{a}"] < 1 else f"{r[f'v {zn} a{a}']:.0f}") for a in (10, 20)]))
    s.table(266, 264, (66, 22, 12, 18, 18), rows, header=("Motor an 48 V, Scheibe 22 Zähne", "Bereich", "a max", "v bei 10", "v bei 20"), fs=2.9, rh=3.5, align=("left", "left", "right", "right", "right"))
    ue = d["uebersetzung"]; st = d["stabkraft"]; pk = d["punkt"]; fr = st["ruhe_N"] + 20.0 * st["je_ms2_N"]
    s.note(266, 212, ["a max in m/s², v in mm/s bei 10 bzw. 20 m/s² (starre Körper, 0,7 x Haltemoment bis zur Eckdrehzahl,",
                      "darüber ~ 1/n, Sicherheit 2).",
                      f"Kopf {c_(d['masse_kopf_kg'], 2)} kg, Wagen {c_(d['masse_wagen_kg'], 2)} kg, Rotor wirkt am Riemen wie {c_(d['rotor_am_riemen_kg'], 2)} kg.",
                      f"Der Wagen läuft bis {c_(ue['Mitte (R 105)'], 2)}-mal (Mitte), {c_(ue['R 175'], 2)}-mal (R 175), {c_(ue['ganz (R 210)'], 2)}-mal (Rand) so schnell wie der Kopf.",
                      "Der schwerere Wagen HGH20HA kostet am Rand Tempo; die 20 längeren Arme gleichen das aus.",
                      f"Erste Eigenfrequenz aus dem Riemen (EA 70 kN ANGENOMMEN): {c_(d['eigenfrequenz_Hz']['min'], 0)} … {c_(d['eigenfrequenz_Hz']['max'], 0)} Hz → Input Shaper.",
                      f"Stabkraft {c_(st['ruhe_N'])} N in Ruhe + {c_(st['je_ms2_N'], 2)} N je m/s² → bei 20 m/s² {c_(fr, 0)} N.",
                      f"Zugfeder je Armpaar-Ende: mindestens 0,83 x Stabkraft = {c_(0.83 * fr, 0)} N, gewählt 45 N (Sicherheit 1,5).",
                      "Solange die Feder trägt, haben die Kugelgelenke kein Spiel – auch wenn ein Arm von Zug auf Druck wechselt.",
                      "Drucken: Die Schmelzleistung des INDX begrenzt (ANGABE rund 40 mm³/s, nicht gemessen):",
                      "rund 440 mm/s bei 0,2 x 0,45. 800 … 1000 mm/s sind Verfahrtempo.",
                      "Nicht gerechnet: Steifigkeit des Rahmens, Eigenformen der Türme, Reibung der Pfannen,",
                      "Wärmedehnung. Massen INDX / Werkzeug / Kabel sind Annahmen."], fs=3.0, lh=3.5)
    rows = [(k_, c_(v["auslastung"], 2), str(v["riemenkraft_N"]), str(v["v_wagen"])) for k_, v in pk.items()]
    s.table(14, 100, (86, 20, 22, 26), rows, header=("Betriebspunkt, Motor Closed Loop 2,0 Nm / 5 A", "Auslastung", "Riemen N", "Wagen mm/s"), fs=2.9, rh=3.4, align=("left", "right", "right", "right"))
    s.note(180, 100, ["Auslastung = benötigtes / nutzbares Moment (mit Sicherheit 2 ist 1,0 die Grenze der Tabelle oben; bis 2,0 ohne Reserve).",
                      "Gewählte Geometrie: Turmkreis 20 zur Front, Arme 540. Alternativen (je 10 mm mehr Bauhöhe):",
                      "  Turmkreis 40 / Arme 520: 20 niedriger, Rand 2,34-fach → langsamer am Rand, Schiene 960.",
                      "  Turmkreis 0 / Arme 560: 20 höher, Rand 1,40-fach → schneller am Rand, Schiene 870.",
                      "Treiber: 3 x Closed-Loop-Treiber für NEMA 23 (z. B. CL57T) an 48 V; Schritt / Richtung von der Steuerung."], fs=3.0, lh=3.5)
    return s
def blatt7(P, j):
    from . import kipp13o as K
    s = Sheet("ZUSATZ (Skizze): Kopf kippen – Türme", NR + "-07", "1 : 2,5 … 1 : 10", 7, TOT, "Gehäuse unverändert; je Turm 2 Wagen (je 1 Arm): 6 Achsen, der Kopf kippt um die Düsenspitze", zusatz=True)
    PK, q = K.teile(); n = "C"; tC = M.tw(n, (0, 0, 0)); y0 = float(tC[1]); zm = float(np.mean(q["zc"][4:6])); Zd = M.ZC_HI + 99.5
    near = lambda p, r: np.linalg.norm(np.array(p["shape"].Center().toTuple())[:2] - tC[:2]) < r
    hn = {nm for nm, _ in M.kopfteile()}; zmax = lambda p: p["shape"].BoundingBox().zmax; zmin = lambda p: p["shape"].BoundingBox().zmin
    kt = [p for p in PK if p["grp"] == "Kipp" and near(p, 190) and p["name"] not in hn and not p["name"].startswith("Arm ")] + [p for p in PK if p["name"] == "Turm_C"]
    D.view(s, 70, 226, 0.5, "top", (0, y0 - 45, 0), (-110, 110), (-85, 50), [p for p in kt if abs(p["shape"].Center().z - zm) < 60 or p["name"] in ("Turm_C", "Schienentraeger Flach 100 x 8") or p["name"].startswith(("Schiene", "Riemen"))], label="① Turm C von oben: 2 Schienen, Riemen 1 dazwischen, Riemen 2 daneben")
    D.view(s, 70, 138, 0.3, "front", (0, y0, Zd - 60), (-150, 200), (-170, 110), [p for p in kt if zmax(p) > Zd - 200], label="② Turmkopf von vorn: Motor 1 radial, Motor 2 tangential")
    D.view(s, 185, 138, 0.3, "right", (0, y0 - 80, Zd - 60), (-170, 130), (-170, 110), [p for p in kt if zmax(p) > Zd - 200], label="③ Turmkopf von der Seite")
    D.view(s, 70, 52, 0.3, "front", (0, y0, M.ZC_LO - 130), (-150, 200), (-90, 70), [p for p in kt if zmin(p) < M.ZC_LO - 60 and not p["name"].startswith(("Wagen", "Fuehrungs", "Kugelbolzen"))], label="④ Turmfuß von vorn: 2 Spanner")
    D.view(s, 222, 224, 0.07, "front", (0, 0, 620), 430, 830, [p for p in PK if p["grp"] not in ("Waende",)], label="⑤ Gesamt von vorn, Kopf 20° gekippt")
    D.view(s, 292, 224, 0.07, "right", (0, -30, 620), 480, 830, [p for p in PK if p["grp"] not in ("Waende",)], label="⑥ von rechts")
    s.note(238, 134, ["Aufbau je Turm (alle 3 gleich, A / B gespiegelt):",
                      "• Flach 100 x 8 als Schienenträger auf dem Profil 40 x 80, darauf 2 Schienen HGR15 im Abstand 64.",
                      "• 2 Wagen HGH15CA, je eine Platte mit Ausleger und EINEM Kugelbolzen (Arm links / Arm rechts).",
                      "• Riemen 1 läuft zwischen den Schienen hinter den Wagenplatten (wie in v13n) und treibt den linken Wagen;",
                      "  Motor 1 sitzt radial im Kopfraum in einer Laterne, Welle zweischnittig.",
                      "• Riemen 2 läuft neben dem Turm (Scheibenachse tangential) und treibt den rechten Wagen über eine",
                      "  Lasche; Motor 2 liegt tangential neben dem Turmkopf, Welle zweischnittig (Lager am Turm + Motorflansch).",
                      "  Seite: bei Turm A / B zur Front (dort weicht die gerade Wand zurück), bei Turm C frei wählbar.",
                      "• 2 Spanner unten: Spannschlitten mit Umlenkrolle und Spannschraube wie im Modell.",
                      "• Gelenke wie im Modell: Kugelbolzen + Pfanne + Zugfedern. Die beiden Wagen eines Turms stehen",
                      "  beim Kippen nur wenig versetzt (Tabelle Blatt 8) – die Feder gleicht das aus.",
                      "Steuerung: 6 Motoren / 6 Treiber, Kinematik als Hexapod mit Linearachsen (6 Freiheitsgrade, davon",
                      "5 genutzt). Klipper hat dafür keine fertige Kinematik – eigenes Modul nötig (wie für v12 geplant).",
                      "NICHT geprüft: Kollisionen (Wagen, Riemen 2, Motor 2 gegen Wand und Ringstreben; Kopf gegen Docks",
                      "in gekippter Lage), Steifigkeit, Tempo. Nur Skizze."], fs=3.0, lh=3.5)
    return s
def blatt8(P, j):
    from . import kipp13o as K
    s = Sheet("ZUSATZ (Skizze): Kippbereich, Gelenke, Kopfplatte", NR + "-08", "1 : 2,5", 8, TOT, "Was im unveränderten Gehäuse an Neigung geht – gerechnet mit der Kinematik des Modells", zusatz=True)
    mv, q = K.lage((100.0, 0.0, 150.0), 90.0, 20.0); Pk = [dict(name=nm, shape=sh, col=F.COL.get(col, col), alpha=1.0, grp="Kipp") for nm, sh, col in mv]; tK = RZ @ np.array([100.0, 0.0, 150.0])
    bett = [p for p in M.fest() if p["grp"] == "Bett" and not p["name"].startswith(("Stell", "Druck"))]
    D.view(s, 80, 200, 0.36, "right", (0, tK[1] + 20, 230), (-190, 190), (-240, 190), [p for p in Pk if not p["name"].startswith(("Wagen", "Fuehrungs", "Kugelbolzen"))] + bett, label="① Kopf 20° gekippt um die Düsenspitze (Düse 100 hinter der Mitte, Höhe 150), von rechts")
    D.view(s, 80, 70, 0.3, "front", (tK[0], 0, 180), (-200, 200), (-190, 170), [p for p in Pk if not p["name"].startswith(("Wagen", "Fuehrungs", "Kugelbolzen"))] + bett, label="② dieselbe Lage von vorn")
    kp = j.get("kipp", {}); rows = []
    LA = int(M.L_ARM); k20 = kp.get(f"L{LA}_kipp20", {}); k15 = kp.get(f"L{LA}_kipp15", {}); k10 = kp.get(f"L{LA}_kipp10", {}); b20 = k20.get("bis_R105", {})
    for L in (LA, 600):
        for t in (10, 15, 20):
            o = kp.get(f"L{L}_kipp{t}", {}); b = o.get("bis_R105", {}); jr = o.get("je_radius", {})
            rows.append((f"{L}", f"{t}°", f"Ø {2 * o.get('radius_voll', 0):.0f}", " / ".join(f"{jr[r][1]:.0f}" + ("" if jr[r][0] else "*") for r in ("0", "105", "175", "210") if r in jr), c_(b.get("dz_paar_max", 0), 0), c_(b.get("kegel_kopf", 0), 0), c_(b.get("kegel_wagen", 0), 0), f"{b.get('zc_min', 0):.0f} … {b.get('zc_max', 0):.0f}"))
    s.table(176, 262, (14, 14, 22, 44, 22, 22, 22, 30), rows, header=("Arme", "Neigung", "voll bis", "Armwinkel bei R 0 / 105 / 175 / 210", "Versatz Paar", "Kegel Kopf", "Kegel Wagen", "Wagenhöhen"), fs=3.0, rh=3.8, align=("right", "right", "right", "right", "right", "right", "right", "right"))
    s.note(176, 228, ["Lesart: Neigung in alle Richtungen (12 Richtungen), Düse an 37 Punkten je Höhe (0 / 250 / 500), Grenze Armwinkel 75° (* = dort überschritten oder nicht erreichbar).",
                      "„voll bis“ = größter Durchmesser der Druckfläche, auf dem die Neigung überall und in jede Richtung geht. Versatz Paar = Höhenunterschied der beiden Wagen eines Turms (mm).",
                      "Kegel = halber Öffnungswinkel, den das Gelenk am Kopf bzw. am Wagen braucht (Werte bis R 105).",
                      "",
                      f"Ergebnis im unveränderten Gehäuse (Arme {LA}): 20° gehen bis Ø {2 * k20.get('radius_voll', 0):.0f}, 15° bis Ø {2 * k15.get('radius_voll', 0):.0f}, 10° bis Ø {2 * k10.get('radius_voll', 0):.0f} der Druckfläche Ø 420.",
                      f"Mit Armen 600 gingen 20° auf der ganzen Fläche – dann wird der Drucker rund {600 - LA} mm höher (Wagenhöhen in der Tabelle). Das wäre eine Änderung am Gehäuse.",
                      "",
                      "Gelenke für den kippenden Kopf (spielfrei, Kaufteile):",
                      "• Empfehlung: dieselben Kugelgelenke wie im Modell (Kugelbolzen DIN 71803 + Pfanne + Zugfeder). Sie lassen über ±60° zu; nötig sind am Kopf bis " + f"{b20.get('kegel_kopf', 0):.0f}°, am Wagen bis {b20.get('kegel_wagen', 0):.0f}°.",
                      "  Die Feder je Armpaar funktioniert weiter, weil die beiden Wagen eines Turms höchstens rund " + f"{b20.get('dz_paar_max', 0):.0f} mm versetzt stehen (Feder längt sich um rund {math.hypot(80, b20.get('dz_paar_max', 0)) - 80:.0f} mm).",
                      "• Hephaist SRJ (Kugel-Wälzgelenk, vorgespannt, spielfrei, über MISUMI): sehr steif und genau, aber Schwenkwinkel nur ±30° – reicht am Wagen bis etwa 15° Neigung, am Kopf nicht.",
                      "• Magnetkugelgelenke: spielfrei, großer Winkel, aber die Haltekraft (typisch rund 15 N) reicht bei 20 m/s² nicht (Stabkraft bis rund 40 N) – nur mit zusätzlicher Feder.",
                      "• igubal-Gelenkköpfe (bisher): Spiel beim Lastwechsel, Kippwinkel um 30° – für den kippenden Kopf ungeeignet.",
                      "",
                      "Kopfplatte: bleibt wie im Modell (CFK 5, 3 Kugelachsen). Beim Kippen wandern die Arme über der Platte; Schlauchhalter und Kopfträger müssen dafür niedrig bleiben –",
                      "in dieser Skizze nicht geprüft. Die Werkzeugaufnahme bleibt ungekippt wie im Modell.",
                      "Zum Vergleich Stand v12 / v13j: dort kippte auch das Bett (zusammen bis 40°); hier bleibt das Bett fest, der Kopf allein bringt 15 … 20° im inneren Bereich."], fs=3.0, lh=3.55)
    return s
def blatt9(P, j):
    s = Sheet("ZUSATZ (Skizze): INDX-Halter, Topologieoptimierung", NR + "-09", "1 : 1", 9, TOT, "Dichtemethode (SIMP): steifste Form bei vorgegebenem Volumen; als Vorschlag für die Formgebung, nicht als Fertigungsteil", zusatz=True)
    tg = next((g for g in ("10", "14", "06") if os.path.exists(os.path.join(OUT, f"topo13o_{g}.npz"))), "10"); fn = os.path.join(OUT, f"topo13o_{tg}.npz"); t = j.get("topo_" + tg, {})
    if os.path.exists(fn):
        d = np.load(fn); rho = d["rho"]; h = float(d["h"]); x0, x1, y0, y1, z0, z1 = d["box"]
        def bild(img, ox, oy, w, hh, lab):
            s.ax.imshow(img, extent=(ox, ox + w, oy, oy + hh), cmap="Oranges", vmin=0, vmax=1.15, zorder=5, interpolation="nearest", aspect="auto"); s.ax.add_patch(Rectangle((ox, oy), w, hh, fc="none", ec="0.4", lw=0.4, zorder=6)); s.text(ox, oy + hh + 3, lab, 3.4, bold=True)
        sol = (rho > 0.5).astype(float)
        bild(sol.mean(axis=1).T[::-1] ** 0.5, 20, 100, x1 - x0, z1 - z0, "① von der Seite (x – z)")
        bild(sol.mean(axis=0).T[::-1] ** 0.5, 75, 100, y1 - y0, z1 - z0, "② von hinten (y – z)")
        bild(sol.mean(axis=2)[::-1] ** 0.5, 180, 180, y1 - y0, x1 - x0, "③ von oben (y – x)")
        try:
            import matplotlib; import matplotlib.pyplot as plt
            fg = plt.figure(figsize=(6, 8), dpi=150); ax = fg.add_subplot(111, projection="3d"); v = rho > 0.5; ax.voxels(v, facecolors="#E8963C", edgecolor="#8A5A20", linewidth=0.15); ax.set_box_aspect(v.shape); ax.view_init(18, -125); ax.set_axis_off()
            pn = os.path.join(OUT, f"topo13o_{tg}_3d.png"); fg.savefig(pn, bbox_inches="tight", transparent=False); plt.close(fg); im = plt.imread(pn); hh = 150.0; w = hh * im.shape[1] / im.shape[0]
            s.ax.imshow(im, extent=(285, 285 + w, 100, 100 + hh), zorder=5, aspect="auto"); s.text(285, 253, "④ räumlich (von hinten rechts)", 3.4, bold=True)
        except Exception as e: s.text(285, 200, "3D-Bild nicht erzeugt: " + str(e)[:60], 3.0)
    kp = [p for p in M.beweglich((0.0, 0.0, 0.0))[0] if p["name"] in ("Kopftraeger", "INDX_Smart_Head", "Gelenkplatte", "CPAP_Kanaele")]
    D.view(s, 222, 128, 0.4, R5.iso(-125, 18), (0, 45, 95), 70, 110, kp, label="⑤ zum Vergleich: Kopfträger des Modells")
    rows = []
    for g in ("14", "10", "06"):
        r = j.get("topo_" + g)
        if r: rows.append((f"{c_(100 * r['volumenanteil'], 0)} %", c_(r["volumen_cm3"]), c_(r["masse_g"], 0), c_(r["nachgiebigkeit_opt"] / 1000.0, 1), c_(r["nachgiebigkeit_traeger_modell"] / r["nachgiebigkeit_opt"], 1) + "-mal", "← Bilder" if g == tg else ""))
    if t: rows.append(("Kopfträger des Modells", c_(t["volumen_traeger_modell_cm3"]), c_(t["masse_traeger_modell_g"], 0), c_(t["nachgiebigkeit_traeger_modell"] / 1000.0, 1), "1,0-mal", "gleiches Netz"))
    s.table(196, 72, (40, 24, 20, 30, 30, 22), rows, header=("Volumenanteil", "Volumen cm³", "Masse g", "Nachgiebigkeit", "steifer als Modell", ""), fs=3.1, rh=3.9, align=("left", "right", "right", "right", "right", "left"))
    s.note(20, 64, [f"Rechnung: Netz {t.get('netz', '–')} Würfel mit {c_(t.get('kante', 0))} mm Kante, Volumenanteil {c_(100 * t.get('volumenanteil', 0), 0)} %, {t.get('iterationen', '–')} Schritte; Werkstoff linear, isotrop.",
                    f"Lasten: {t.get('lastfaelle', '–')}; eingespannt an den 4 Flanschaugen unter der Gelenkplatte.",
                    "Gesperrt: die Körper von INDX, CPAP-Kanal und Schlauch (+1,5 Luft). Fest vorgegeben: Augen um die 4 Schrauben M3 des INDX und die 4 Flanschaugen M4.",
                    "Ergebnis: Tabelle. Massen für PA-CF voll gedruckt; das Würfelnetz überschätzt dünne Wände (der Kopfträger des Modells wiegt als Körper 41 g, auf dem Netz mehr).",
                    "Nachgiebigkeit = Summe der Formänderungsarbeit der 3 Lastfälle in gleicher Einheit (kleiner = steifer) – nur zum Vergleich der Formen untereinander.",
                    "Verwendung: Die Form zeigt, wo Material trägt (Streben von den Schraubaugen zu den Flanschen) und wo es entfallen kann. Für den Druck wird die Form geglättet nachkonstruiert",
                    "(Mindestwandstärke, Einschmelzgewinde, Druckrichtung); die STL-Datei liegt als Vorlage bei. Programme dafür: z. B. Autodesk Fusion (Shape Optimization / Generative Design),",
                    "FreeCAD mit BESO oder Z88Arion; hier mit einer eigenen SIMP-Rechnung in Python gerechnet."], fs=3.1, lh=3.6)
    return s
