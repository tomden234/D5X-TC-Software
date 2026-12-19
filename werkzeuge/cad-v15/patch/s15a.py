import re
fn = "/home/claude/w/v12/sheets_15.py"; t = open(fn).read()
def rep(a, b, n=1):
    global t
    assert a in t, a[:90]; t = t.replace(a, b, n)
def fun(name, src):
    global t
    i = t.index(f"def {name}("); j = t.index("\ndef ", i + 5); t = t[:i] + src.strip("\n") + t[j:]
rep('status="Option: nur Zeichnung, nicht im CAD-Modell" if zusatz else "Detail-CAD v14 – mit den Körpern geprüft, Freigabe offen"', 'status="Option: nur Zeichnung, nicht im CAD-Modell" if zusatz else "Detail-CAD v15 – mit den Körpern geprüft, Freigabe offen"')
rep('ROOF = ("Dachholm", "Kopfrahmen", "Kabelkanal_Dach", "Knoten_Dach", "Deckel", "CPAP", "Schlauchanker", "Leitung_", "Knoten_Pfosten", "Knoten_Turm")', 'ROOF = ("Dachholm", "Kopfrahmen", "Kabelkanal_Dach", "Deckel", "Deckenblech", "Deckenwinkel", "Daemmung_Decke", "CPAP", "Schlauchanker", "Leitung_", "Stirnblock_Dach", "Stirnblock_Kopf", "Winkel_Dach", "Winkel_Kopf", "Licht_Decke")\nIST = lambda p, n: re.search(rf"_{n}(\\d|_|$)", p["name"]) is not None')
rep("import os, sys, json, math\n", "import os, sys, json, math, re\n")
# ---------------- Blatt 1
rep('"Vollversion mit allen Anbauten: Hülle geschlossen, Türen, Filamentbox, Schaltschrank, Abluft, Reinigungsstation, Kameras, Licht, Kammerheizung")', '"v15: Hülle gedämmt (unten Doppelscheibe, oben Steinwolle), eine Türklappe, Rahmen mit Winkeln und Stirnblöcken, Heberollen, 3 Kameras, 1 Kammerheizer")')
rep('[p for p in Q if not p["name"].startswith(ROOF) and p["grp"] not in ("Waende",)], label="③ von oben (ohne Dach)")', '[p for p in Q if not p["name"].startswith(ROOF) and p["grp"] not in ("Waende", "Daemmung", "Innenwand")], label="③ von oben (ohne Dach und Wände)")')
rep('g = j["gewicht14"]; rows = [(de(k_), c_(v, 1))', 'g = j["gewicht15"]; rows = [(de(k_), c_(v, 1))')
rep('("Profile 40 x 40 / 40 x 80", f"{c_(g[\'profil_m\'][\'p40\'], 2)} m / {c_(g[\'profil_m\'][\'p80\'], 2)} m"),', '("Profile 40 x 40 / 40 x 80 / 80 x 80", f"{c_(g[\'profil_m\'][\'p40\'], 2)} / {c_(g[\'profil_m\'][\'p80\'], 2)} / {c_(g[\'profil_m\'].get(\'p8080\', 0.78), 2)} m"),')
rep('header=("Kennwert", "v14")', 'header=("Kennwert", "v15")')
i = t.index('    s.note(150, 68, ["Breite 795,5'); j = t.index("    return s", i)
t = t[:i] + '''    s.note(150, 68, [f"Breite {c_(b['gesamt'][0])}: Türscharniere links, Verschlussgriffe rechts. Höhe {c_(b['gesamt'][2])}: Heberollen 102 + Rollenplatte 8 (v14: Lenkrolle 65).",
                     "Gegenüber v14 neu (Auftrag 04.12.): Wände unten Doppelscheibe Polycarbonat, oben Alu-Verbund + 40 Steinwolle + Innenblech; Decke und Boden gedämmt;",
                     "eine Türklappe (links angeschlagen, Silikondichtung, 2 Kompressionsverschlüsse rechts); Rahmen stumpf gestoßen mit Bosch-Winkeln, Stirnblöcken,",
                     "Fußplatten; Bodenquerholm 80 x 80; Heberollen; Riemenspanner M8 mit gelagerter Umlenkscheibe; Riemenklemmen am Wagen; Motorlüfter; 2 Anschlagstifte",
                     "am Bett; 3 Kameras (K3 tief, waagrecht); Licht: Dockleiste 420, 2 Seitenleisten, Deckenleuchte; 1 Kammerheizer hinten; mobiler Not-Halt.",
                     "Kinematik, Kopf, Gelenke, Docks unverändert aus v13o / v14."], fs=3.0, lh=3.5)
''' + t[j:]
# ---------------- Blatt 2
fun("blatt2", r'''
def blatt2(P, j):
    s = Sheet("Rahmen: Profile, Stöße, Winkel, Stirnblöcke, Fußplatten, Heberollen", NR + "-02", "1 : 3 … 1 : 10", 2, TOT, "alle Profile 90° geschnitten und stumpf gestoßen; rechtwinklige Stöße: Bosch-Winkel 40 x 40; schräge Stöße: gedruckter Stirnblock (M12 axial + M6)")
    FR = [p for p in P if p["grp"] in ("Rahmen", "Verbinder", "Tuerme") or (p["grp"] == "Schrauben" and p["name"].startswith(("Schraube_Stirnblock", "Schraube_Fussplatte", "Schraube_Rollenplatte", "Schraube_Heberolle", "Schraube_Schiene")))]
    DW.view(s, 60, 205, 0.1, "top", (0, -10, 0), 420, 450, [p for p in FR if p["shape"].BoundingBox().zmax < D.Z_PROF0 + 60 and p["shape"].BoundingBox().zmin > D.Z_BASE - 5 and p["grp"] != "Tuerme"], label="① Boden von oben (Grundrahmen, Querholm 80 x 80, Längsholme)")
    DW.view(s, 150, 205, 0.1, "top", (0, -10, 0), 420, 450, [p for p in FR if p["shape"].BoundingBox().zmin > D.Z_FR - 90 and p["grp"] != "Tuerme"], label="② Dach von oben (Kopfrahmen, Dachholme)")
    V = DW.view(s, 248, 225, 1 / 3.0, R5.iso(35, 25), (-345, -219, -55), 150, 120, FR, label="③ Turmfuß A: Fußplatte, Stirnblöcke"); mark(s, V, (-300, -219, -31), "Querholm 80 x 80", 14, 12)
    DW.view(s, 362, 225, 1 / 3.0, R5.iso(-140, 25), (-345, -219, 570), 150, 120, FR + [p for p in P if p["grp"] == "Antrieb"], label="④ Turm A am Ring 570 (von außen): Stirnblöcke mit Ohren")
    DW.view(s, 248, 125, 1 / 3.0, R5.iso(40, 28), (0, D.Y_CROSS, -70), 150, 110, FR, label="⑤ Querholm / Längsholme: Winkel 40 x 40")
    V = DW.view(s, 362, 125, 1 / 3.0, R5.iso(-35, 18), (370, -413.5, -140), 150, 110, FR, label="⑥ Ecke vorn rechts: Rollenplatte, Heberolle"); mark(s, V, (370, -413.5, -200), "FOOT MASTER GD-80F", -30, -6)
    pr = {}
    for p in P:
        if "plen" in p: kk = ("80 x 80" if "80x80" in p["bez"] else "40 x 80" if "40x80" in p["bez"] else "40 x 40", round(p["plen"], 1)); a = pr.setdefault(kk, [0, []]); a[0] += 1; a[1].append(de(p["name"]))
    rows = [(k_[0], c_(k_[1]), str(v[0]), ", ".join(v[1])[:150]) for k_, v in sorted(pr.items(), key=lambda kv: (kv[0][0], -kv[0][1]))]
    s.table(14, 132, (14, 14, 9, 146), [r[:3] + (r[3][:118],) for r in rows], header=("Profil", "Länge", "Stück", "Verwendung"), fs=2.5, rh=3.0, align=("left", "right", "right", "left"))
    st = j.get("stoesse", []); nw = sum(1 for p in P if p["name"].startswith("Winkel_")); nsb = sum(1 for p in P if p["name"].startswith("Stirnblock_")); nax = sum(r[4] for r in st if r[3] == "Stirnblock"); noh = sum(r[5] for r in st if r[3] == "Stirnblock")
    s.note(204, 82, [f"{nw} Winkel 40 x 40 (Bosch Rexroth 3 842 529 383, Set mit 2 Hammerschrauben M8 + Bundmuttern): in der Wandebene bzw. im Sockel / Dach; jeder Sitz ist gegen alle anderen Teile geprüft.",
                    f"{nsb} Stirnblöcke (PA-CF) an den schrägen Stößen: füllen genau den Keil zwischen gerade geschnittenem Profilende und schrägem Träger – keine Lücke. {nax} x M12 x 25 axial in die Kernbohrung, {noh} x M6 x 16 durch die Ohren in Nutensteine.",
                    "3 Fußplatten (Stahl 8, Laserteil): Turm steht stumpf darauf, 2 x M12 von unten in seine Kernbohrungen, Senkschrauben M8 in die Nutensteine der Holme. 4 Rollenplatten (Stahl 8) unter den Ecken.",
                    "Montage: Boden → Pfosten / Türme → Ringe → Kopfrahmen → Dach; alle Winkel und Ohren sind von innen bzw. von der offenen Seite mit dem Schlüssel erreichbar. Liste aller Stöße: Stückliste, Blatt „Stöße“.",
                    "Heberollen FOOT MASTER GD-80F (Platte 90 x 90, Lochbild 70 x 70): Rolle zum Fahren, Stellfuß per Rändelrad zum Abstellen und Ausrichten.",
                    "Offen: Kernbohrung der Profile für Gewinde M12 am Reststück prüfen (Kernloch 10,2); Steifigkeit des Rahmens nicht gerechnet – die verschraubten Platten wirken als Schubfelder."], fs=2.9, lh=3.4)
    return s
''')
# ---------------- Blatt 3
fun("blatt3", r'''
def blatt3(P, j):
    s = Sheet("Hülle: Doppelscheibe unten, Dämmung oben, Decke, Boden", NR + "-03", "1 : 1 … 1 : 10", 3, TOT, "unten Polycarbonat 4 + 40 Luft + Polycarbonat 3 (durchsichtig); oben Alu-Verbund 4 + 40 Steinwolle + Alu-Innenblech 1; Decke 40, Boden 80 Steinwolle")
    HG = ("Waende", "Tueren", "Dichtung", "Innenwand", "Daemmung"); HP = [p for p in P if p["grp"] in HG]; FRM = [p for p in P if p["grp"] in ("Rahmen", "Verbinder", "Tuerme")]
    FARB = lambda p: dict(p, alpha=1.0, col="#D9C98A" if p["grp"] == "Daemmung" else "#5DADE2" if p.get("wk") in ("pc", "pct") else p["col"])
    cut = lambda z0, z1: (lambda p: p["shape"].BoundingBox().zmin < z1 and p["shape"].BoundingBox().zmax > z0); bx = lambda p: p["shape"].BoundingBox()
    S1 = [FARB(p) for p in HP if cut(290, 310)(p) and "Boden" not in p["name"]] + [p for p in FRM if cut(290, 310)(p)]; S2 = [FARB(p) for p in HP if cut(790, 810)(p)] + [p for p in FRM if cut(790, 810)(p)]
    DW.view(s, 50, 232, 0.085, "top", (0, -10, 0), 430, 460, S1, label="① Schnitt z 300: Doppelscheibe")
    DW.view(s, 50, 182, 0.085, "top", (0, -10, 0), 430, 460, S2, label="② Schnitt z 800: Dämmung")
    V = DW.view(s, 118, 238, 1.0, "top", (G.XS + 2, G.YK + 6, 0), 50, 34, [p for p in S1 if bx(p).xmax > 300], label="③ Knick am Turm B, z 300 (1 : 1)")
    mark(s, V, (G.XS + 22.5, G.YK - 14, 300), "PC 4 auf Dichtband", 6, -8); mark(s, V, (G.XS - 22.0, G.YK - 14, 300), "Innenscheibe PC 3", -6, -8)
    V = DW.view(s, 185, 238, 1.0, "top", (G.XB - 6, G.YBP - 4, 0), 60, 36, [p for p in S2 if bx(p).xmax > 180 and bx(p).ymax > 300], label="④ Ecke hinten rechts, z 800 (1 : 1)")
    mark(s, V, (G.XB - 60, G.YBP + 22.5, 800), "Alu-Verbund 4", -4, 9); mark(s, V, (G.XB - 60, G.YBP, 800), "Steinwolle 40", -8, -3); mark(s, V, (G.XB - 60, G.YBP - 20.5, 800), "Innenblech Alu 1", -4, -10)
    QW = [FARB(p) for p in HP if bx(p).xmin < -140 and bx(p).xmax > -160 and bx(p).ymax > 330 and cut(520, 640)(p)] + [p for p in FRM if bx(p).xmin < -140 and bx(p).xmax > -160 and bx(p).ymax > 330 and cut(520, 640)(p)]
    V = DW.view(s, 258, 222, 0.9, "right", (-150, G.YBP, 578), 70, 96, QW, label="⑤ Rückwand bei x −150: Stoß am Ring 570 (1 : 1,1)")
    mark(s, V, (-150, G.YBP + 22.5, 625), "Alu-Verbund 4", 8, 6); mark(s, V, (-150, G.YBP + 26, 590), "H-Stoßprofil", 10, 0); mark(s, V, (-150, G.YBP + 22.5, 545), "Polycarbonat 4", 8, -6); mark(s, V, (-150, G.YBP, 620), "Steinwolle 40", -22, 12); mark(s, V, (-150, G.YBP - 21.5, 535), "Innenscheibe PC 3", -8, -8); mark(s, V, (-150, G.YBP - 24, 610), "Innenblech Alu 1", -10, 2)
    QB = lambda z0, z1: [FARB(p) for p in HP if bx(p).xmin < 160 and bx(p).xmax > 140 and bx(p).ymin < -250 and cut(z0, z1)(p)] + [p for p in FRM if bx(p).xmin < 160 and bx(p).xmax > 140 and bx(p).ymin < -250 and cut(z0, z1)(p)]
    V = DW.view(s, 118, 168, 0.5, "right", (150, -335, -70), 230, 110, QB(-125, -15), label="⑥ Boden bei x 150 (1 : 2)")
    mark(s, V, (150, -330, -29), "Boden PC 5 getönt", 10, 10); mark(s, V, (150, -330, -70), "Steinwolle 80", 0, -26); mark(s, V, (150, -300, -112.5), "Bodenblech Alu 1,5", 20, -8); mark(s, V, (150, -219, -70), "Querholm 80 x 80", 14, 14)
    V = DW.view(s, 118, 105, 0.5, "right", (150, -335, 1368), 230, 110, QB(1315, 1412), label="⑦ Decke bei x 150 (1 : 2)")
    mark(s, V, (150, -330, 1408), "Deckel Alu-Verbund 4", 10, 8); mark(s, V, (150, -330, 1383), "Steinwolle 40", 0, -24); mark(s, V, (150, -300, 1362.5), "Deckenblech Alu 1", 20, -12)
    rows = []
    for p in P:
        if p.get("wk") in ("pc", "pct", "av", "aluin") and p["grp"] in ("Waende", "Tueren", "Innenwand"):
            bb = bx(p); f = sorted(p["shape"].Faces(), key=lambda q: -q.Area())[0]; th = p["shape"].Volume() / f.Area(); rows.append((de(p["name"]), {"pc": "PC klar", "pct": "PC getönt", "av": "Alu-Verbund", "aluin": "Alu-Blech"}[p["wk"]], c_(th, 1 if th < 2 else 0), f"{math.hypot(bb.xlen, bb.ylen) if bb.zlen > 50 else max(bb.xlen, bb.ylen):.0f} x {bb.zlen if bb.zlen > 50 else min(bb.xlen, bb.ylen):.0f}", c_(G.wk(p)[2], 2)))
    s.table(302, 262, (42, 19, 9, 22, 11), rows, header=("Platte", "Werkstoff", "Dicke", "Hüllmaß", "kg"), fs=2.45, rh=2.85, align=("left", "left", "right", "right", "right"))
    w = j.get("waerme", {})
    s.note(14, 66, ["Aufbau Wand: außen wie v14 auf Dichtband verschraubt, aber in Höhe 590 geteilt (H-Stoßprofil): unten Polycarbonat klar, oben Alu-Verbund. Innen auf den Profil-Innenflächen: unten Polycarbonat 3 (steht im U-Profil am Boden),",
                    "oben Alu-Blech 1; beide überlappen am Ring 570 und teilen sich dort eine Schraubreihe. Dazwischen unten 40 mm stehende Luft, oben Steinwolle 40 (WLG 040, nicht brennbar), um Streben und Verbinder ausgeschnitten.",
                    "Decke: Deckenblech Alu 1 unter den Dachholmen, 40 Steinwolle zwischen den Holmen, Deckel Alu-Verbund. Boden: PC 5 getönt, darunter 80 Steinwolle im Sockel auf dem Bodenblech Alu 1,5 (schließt den Sockel).",
                    f"Wärmeverlust rund {c_(w.get('UA_W_je_K', 0))} W/K (v14: 20,6) – davon {c_(100 * w.get('anteil_waermebruecken', 0), 0)} % über die Alu-Profile, die innen und außen nur von der Haut bedeckt sind (Blatt 10). Verbesserung später möglich: Dämmstreifen 3 mm zwischen Profil und Innenhaut.",
                    "Durchgänge in Innenhaut und Decke (Leitungen, Schläuche, Abluftstutzen) sind im Modell ausgeschnitten: Stückliste, Blatt „Durchgänge“; Tüllen / Kantenschutz vorsehen. Alu-Verbund hat einen PE-Kern (bis rund 70 – 80 °C): liegt außen hinter der Dämmung.",
                    "DXF aller Platten und Bleche mit Bohrbild im Ordner Scheiben_DXF. Polycarbonat und Alu-Verbund sägen / fräsen; Bohrungen D 5,8 für M5 (Wärmedehnung)."], fs=2.9, lh=3.4)
    return s
''')
# ---------------- Blatt 4
fun("blatt4", r'''
def blatt4(P, j):
    s = Sheet("Tür: eine Klappe, Scharniere links, Verschlüsse rechts, Silikondichtung", NR + "-04", "1 : 1 … 1 : 8", 4, TOT, "ein Flügel PC 6 über die ganze Front mit Innenscheibe PC 3 (Doppelscheibe); 3 Aushängescharniere am linken Pfosten; 2 Kompressionsverschlüsse rechts")
    T_ = [p for p in P if p["grp"] == "Tueren" or p["name"].startswith(("Schraube_Scharnier", "Schraube_Griff", "Mutter_Scharnier", "Schraube_Tueranschlag", "Schraube_Tuer", "Tuerkontakt"))]; FRM = [p for p in P if p["grp"] in ("Rahmen", "Verbinder")]; bx = lambda p: p["shape"].BoundingBox()
    V = DW.view(s, 70, 180, 0.125, "front", (0, 0, 355), 420, 470, opak([p for p in T_ if p["name"].startswith(("Tuer_PC", "Tuer_Innen"))], "#BFE3F2") + [p for p in T_ if not p["name"].startswith(("Tuer_PC", "Tuer_Innen"))] + [p for p in FRM if bx(p).ymin < -390], label="① Tür von vorn (1 : 8)")
    V.dim((-390, HU.Z_T0), (390, HU.Z_T0), -5, "h", text=f"{2 * G.XS + 40:.0f}"); V.dim((-390, HU.Z_T0), (-390, HU.Z_T1), -5, "v", text=c_(HU.Z_T1 - HU.Z_T0))
    for z in (20.0, 355.0, 690.0): mark(s, V, (-383, 0, z), f"Scharnier z {z:.0f}", -9, 3, fs=2.8)
    for z in (150.0, 600.0): mark(s, V, (G.XS - 32, 0, z), f"Verschluss z {z:.0f}", 12, 6, fs=2.8)
    mark(s, V, (G.XS - 32, 0, 375), "Bügelgriff 128", 12, -4); mark(s, V, (250, 0, 770), "Türkontakt (Reed)", 12, 8); mark(s, V, (0, 0, 400), "Innenscheibe PC 3 mit Abstandsrahmen 20", 10, 30)
    R1 = [p for p in P if (p["grp"] in ("Tueren", "Rahmen", "Dichtung", "Waende", "Innenwand") or p["name"].startswith(("Schraube_Scharnier", "Mutter_Scharnier"))) and bx(p).xmin < -330 and bx(p).zmin < 60 and bx(p).zmax > -20]
    V = DW.view(s, 195, 232, 1.0, "top", (-372, HU.Y_FF - 4, 0), 44, 30, opak(R1), label="② Scharnier links unten, von oben (1 : 1)")
    mark(s, V, (-(HU.XS + 13), HU.Y_TUER - 13, 20), "Achse 7 vor der Tür", -6, -9); mark(s, V, (-(HU.XS - 14), HU.Y_FF - 1, 20), "Silikon-Dichtprofil", 10, 12)
    R6 = [p for p in P if (p["grp"] in ("Tueren", "Rahmen", "Dichtung", "Waende", "Innenwand") or p["name"].startswith("Schraube_Tuer")) and bx(p).xmax > 300 and bx(p).zmin < 170 and bx(p).zmax > 130]
    V = DW.view(s, 262, 232, 1.0, "top", (G.XS - 16, HU.Y_FF - 2, 0), 64, 44, opak(R6), label="③ Verschluss rechts bei z 150, von oben (1 : 1)")
    mark(s, V, (G.XS - 32, HU.Y_TUER - HU.T_TUER - 20, 150), "Knebelgriff", -8, -8); mark(s, V, (G.XS - 20, HU.Y_TUER + 15.5, 150), "Zunge hinter dem Schließblech", -26, 12); mark(s, V, (G.XS - 14, HU.Y_FF - 1, 150), "Silikon-Dichtprofil", 10, -10)
    R2 = [p for p in P if (p["grp"] in ("Tueren", "Rahmen", "Dichtung", "Waende", "Sensoren", "Verbinder", "Innenwand", "Daemmung") or p["name"].startswith(("Schraube_Tueranschlag", "Schraube_Front", "Tragholm", "FB_Wanne"))) and bx(p).zmax > 740 and bx(p).zmin < 840 and bx(p).ymin < -380]
    V = DW.view(s, 195, 150, 1.0, "right", (250, HU.Y_FF - 8, 792), 44, 44, [p for p in opak(R2) if bx(p).xmin < 262 and bx(p).xmax > 236], label="④ Schnitt oben bei x 250 (1 : 1)")
    mark(s, V, (250, HU.Y_FF + 1, 775), "Anschlagwinkel 20 x 20 x 2", 12, -14); mark(s, V, (250, HU.Y_TUER - 3, 770), "Türflügel PC 6", -12, -14); mark(s, V, (250, HU.Y_FF - 3, 800), "Frontplatte oben Alu-Verbund 4", -14, 10)
    R3 = [p for p in P if (p["grp"] in ("Tueren", "Rahmen", "Dichtung", "Waende")) and bx(p).zmin < -20 and bx(p).ymin < -380 and bx(p).xmin < 162 and bx(p).xmax > 138]
    V = DW.view(s, 262, 150, 1.0, "right", (150, HU.Y_FF - 8, -62), 44, 44, opak(R3), label="⑤ Schnitt unten bei x 150 (1 : 1)"); mark(s, V, (150, HU.Y_FF - 1, -56), "Silikon-Dichtprofil", 12, -8)
    R7 = [p for p in P if (p["grp"] in ("Tueren", "Rahmen", "Dichtung") ) and bx(p).zmin < 420 and bx(p).zmax > 400 and bx(p).ymin < -390 and bx(p).xmax > 150]
    V = DW.view(s, 350, 196, 0.5, "top", (270, HU.Y_FF + 4, 0), 250, 90, opak(R7), label="⑥ Schnitt z 410, rechte Hälfte (1 : 2)"); mark(s, V, (200, HU.Y_TUER + 21.5, 410), "Innenscheibe PC 3", -8, 12); mark(s, V, (200, HU.Y_TUER + 10, 410), "20 Luft", 6, 18); mark(s, V, (G.XS - 55, HU.Y_TUER + 10, 410), "Abstandsrahmen 20 x 10", 10, 22)
    rows = [(f"Türflügel PC 6, {2 * G.XS + 40:.0f} x {HU.Z_T1 - HU.Z_T0:.1f}".replace(".", ","), "1"), ("Innenscheibe PC 3 + Abstandsrahmen Alu-Rohr 20 x 10", "1 + 1"), ("Aushängescharnier (Profil 40 / Fläche 6)", "3"), ("Kompressionsverschluss mit Knebel (Southco E3 o. gl.)", "2"), ("Schließblech Edelstahl 3, M6 in die Pfostennut", "2"), ("Bügelgriff 128, M5", "1"),
            ("Türdichtung Silikon-Hohlprofil 10 x 4", "3,4 m"), ("Anschlagwinkel Alu 20 x 20 x 2 + 2 Eckstücke", "1"), ("Türkontakt Reed + Magnet", "1")]
    s.table(322, 262, (70, 14), rows, header=("Tür: Teil", "Stück"), fs=2.9, rh=3.4, align=("left", "right"))
    s.note(14, 60, ["Eine Klappe statt zwei Flügel: links 3 Aushängescharniere, rechts 2 Kompressionsverschlüsse (Vierteldrehung, ziehen den Flügel 4 … 6 mm auf die Dichtung). Die Mittelleiste und die Magnete entfallen.",
                    "Dichtlinie geschlossen um die Öffnung: Silikon-Hohlprofil 10 x 4 (bis 200 °C) an beiden Pfosten, unten auf dem Grundrahmen, oben auf dem Anschlagwinkel. Lichte Öffnung 700 x 811.",
                    "Doppelscheibe: Innenscheibe PC 3 auf einem verklebten Abstandsrahmen aus Alu-Rohr 20 x 10 (20 mm Luft) – der Rahmen steift den Flügel aus; Trockenmittelbeutel in den Zwischenraum.",
                    "Die Klappe schwenkt 780 mm nach links aus. Türoberkante 781: 4 Luft unter dem Tragholm der Filamentbox. Aushängen: Scharnierstifte ziehen.",
                    "Türkontakt (Reed am Anschlag oben) geht auf Q2 / die Steuerung. Offen: Bei 780 Breite liegt der Flügel oben und unten in der Mitte nur über seine Steifigkeit an – beim Bau prüfen, notfalls 3. Verschluss oben.",
                    "Scharnier- und Verschlussmaße sind Katalogmaße einer üblichen Bauart – am gekauften Teil prüfen (3 Ausschnitte 27 x 32, 2 Bohrungen D 20,5, Zungenlänge)."], fs=2.9, lh=3.4)
    return s
''')
# ---------------- Blatt 5
fun("blatt5", r'''
def blatt5(P, j):
    s = Sheet("Turm: Schiene, Riemen, Antrieb, Spanner, Riemenklemme, Motorlüfter", NR + "-05", "1 : 1,5 … 1 : 8", 5, TOT, "v15: Spanner mit M8 und Umlenkscheibe auf Welle 8 in 2 Lagern 688; Riemenenden unter 2 Klemmplatten am Wagen (8 x M4, von vorn erreichbar); Umluftlüfter je Motor")
    n = "C"; bx = lambda p: p["shape"].BoundingBox(); nah = lambda p: abs(bx(p).center.x) < 130 and bx(p).center.y > 215
    T_ = [p for p in P if (p["grp"] in ("Tuerme", "Antrieb", "Wagen", "Sensoren") and IST(p, n)) or (p["grp"] == "Schrauben" and nah(p) and p["name"].startswith(("Schraube_Schiene", "Schraube_Spann", "Schraube_Motor", "Schraube_Laterne", "Schraube_Flansch", "Schraube_Wagen", "Schraube_Riemenklemme"))) or p["name"] in ("Dachholm_laengs",)] + [p for p in P if p["name"].startswith(("Arm_C", "Kugelachse_Wagen_C", "Fuehrungswagen_C", "Feder_Wagen_C"))]
    DW.view(s, 45, 165, 0.125, "front", (0, 0, 860), 150, 560, T_, label="① Turm C von vorn (1 : 8)")
    DW.view(s, 105, 165, 0.125, "right", (0, 320, 860), 170, 560, T_, label="② von rechts")
    V = DW.view(s, 195, 222, 1 / 1.5, R5.iso(40, 22), (0, 320, D.Z_DRIVE), 100, 75, T_, label="③ Antrieb oben (1 : 1,5)")
    mark(s, V, D.tw(n, (-20.0 * D.SR[n], D.Y_MOT + 40, D.Z_DRIVE)), "NEMA 23 Closed Loop, 4 x M5 x 16", 10, 12); mark(s, V, D.tw(n, (-20.0 * D.SR[n], 50, D.Z_DRIVE + 20)), "KFL08, 2 x M4", -16, 14); mark(s, V, D.tw(n, (20.0 * D.SR[n], 30, D.RAIL_Z0 + D.RAIL_L - 4)), "Endschalter", 14, -4)
    V = DW.view(s, 300, 222, 1 / 1.5, R5.iso(140, 18), (0, 330, D.Z_DRIVE - 10), 100, 75, T_, label="④ Motorlüfter 60 x 60 mit Haube (1 : 1,5)")
    V = DW.view(s, 195, 128, 1 / 1.5, R5.iso(40, 22), (0, 335, D.Z_IDLER - 30), 100, 95, T_, label="⑤ Spanner unten (1 : 1,5)")
    mark(s, V, D.tw(n, (-20.0 * D.SR[n], 30, D.Z_IDLER)), "Scheibe 22 Z auf Welle 8, 2 x Lager 688", 14, 14); mark(s, V, D.tw(n, (-20.0 * D.SR[n], 30, D.Z_IDLER - 70)), "Spannschraube M8 x 65 + Kontermutter", 14, -4); mark(s, V, D.tw(n, (20.0 * D.SR[n], 12, D.Z_IDLER - 100)), "Spannanker: 3 x M6 in Nutensteine", 12, -12)
    g = D.lage((0.0, 0.0, 150.0)); zc = g["zc"][2]
    V = DW.view(s, 300, 128, 1 / 1.5, R5.iso(35, 20), (0, 300, zc), 100, 95, T_, label="⑥ Wagen: Riemenklemmen, Kugelachse (1 : 1,5)"); mark(s, V, D.tw(n, (20.0 * D.SR[n] + 16, 50, zc + 25)), "4 x M5 x 12 in den HGH20HA", 12, 12)
    mark(s, V, D.tw(n, (-16.0 * D.SR[n], 28, zc + 3)), "Klemmplatte oben, 4 x M4 x 16", -14, 16); mark(s, V, D.tw(n, (-16.0 * D.SR[n], 28, zc - 30)), "Klemmplatte unten, 4 x M4 x 16", -14, -14)
    ns = sum(1 for p in P if p["name"].startswith("Schraube_Schiene_C") and "Nutenstein" not in p["name"])
    rows = [("Profilschiene HGR20, L 910", "1", "M5 x 16 in Nutensteine, Bohrbild 60", str(ns)), ("Führungswagen HGH20HA", "1", "M5 x 12 (Wagenplatte)", "4"), ("Zahnriemen AT3-10 Stahlcord", "2,03 m", "2 Klemmplatten am Wagen (gezahnt)", "8 x M4"), ("Antriebslaterne (gedruckt)", "1", "M6 x 16 in die Turmnut / M6 x 14 unter den Dachholm", "2 / 2"),
            ("Motor NEMA 23 Closed Loop 2,0 Nm", "1", "M5 x 16 in Einschmelzgewinde", "4"), ("Flanschlager KFL08 + Lager 688", "1 + 1", "M4 x 12", "2"), ("Spannanker + Spannschlitten (gedruckt PA-CF)", "1 + 1", "M6 x 14 in Nutensteine (Anker), M6 Führung (Schlitten)", "3 / 1"),
            ("Spannschraube M8 x 65 + Mutter M8", "1", "zieht den Schlitten nach unten, gekontert", "–"), ("Umlenkscheibe AT3 22 Zähne, Welle 8 x 40, 2 x Lager 688", "1", "Welle beidseitig im Schlitten gelagert", "–"), ("Motorlüfter 60 x 60 x 25, 24 V + Haube", "1", "M4 x 20 in Einschmelzgewinde der Haube", "4"), ("Endschalter (Mikroschalter)", "1", "Halter in der Turmnut", "1")]
    s.table(14, 100, (62, 14, 76, 14), rows, header=("je Turm", "Stück", "Befestigung", "Stück"), fs=2.7, rh=3.3, align=("left", "right", "left", "right"))
    s.note(190, 72, [f"Schiene z {D.RAIL_Z0:.0f} … {D.RAIL_Z0 + D.RAIL_L:.0f}; Wagenmitte fährt {D.ZC_LO:.0f} … {D.ZC_HI:.0f}; Wellenmitte {D.Z_DRIVE:.0f}; Umlenkscheibe {D.Z_IDLER:.0f}.",
                     "Spanner neu: Spannschraube M8 (statt M5), Umlenkscheibe läuft auf einer Welle 8 in 2 Rillenkugellagern 688 im Schlitten (zweischnittig) statt auf einer Achsschraube. Spannen von vorn mit Schlüssel 13, danach kontern.",
                     "Riemenenden: je Ende eine gezahnte Klemmplatte (rund 10 Zähne im Eingriff) vor einer glatten Anlage am Wagen; 4 x M4 x 16 je Platte in Einschmelzgewinde, von der Riemenseite her erreichbar – der Riemen lässt sich ohne Ausbau des Wagens nachsetzen.",
                     "Motorlüftung: 60-mm-Lüfter mit Haube bläst Kammerluft über den Motor (Umluft, kein Loch nach außen). Rund 10 W Verlust je Motor: mit erzwungener Strömung rund 65 °C am Gehäuse bei 55 °C Kammer (Schätzung); Fühler am Motor überwacht.",
                     "Kinematik, Schienen, Antrieb wie v13o / v14 (dort geprüft)."], fs=2.9, lh=3.4)
    return s
''')
# ---------------- Blatt 7
rep('p["name"].startswith(("Lichtschranke", "Schalter_Schublade", "Licht_Station"))]', 'p["name"].startswith(("Lichtschranke", "Schalter_Schublade", "Licht_Dock", "Anschlagstift"))]')
rep('"am Boden vorn links unter der Dockreihe; Düse wischt auf z 23; Pellets fallen durch Boden und Sockel in die Schublade (von außen entleerbar)")', '"am Boden vorn links unter der Dockreihe, 65 mm vor der Bettkante; Düse wischt auf z 23; Pellets fallen durch Boden und Sockel in die Schublade")')
rep('("LED-Leiste 250 unter dem Dockholm (Kanal light_station)", "1", "B1 / B2")]', '("LED-Leiste 420 unter dem Dockholm (Kanal light_dock) beleuchtet auch die Station", "1", "B1 / B2")]')
rep('f"Erreichbar: Wagen C steht dort bei z {D.lage((AN.Y0S, -xs[0], 23.0))[\'zc\'][2]:.0f} (unterste Lage {D.ZC_LO:.0f}). Weiter vorn als y {AN.Y0S:.0f} geht auf Düsenhöhe 23 nicht.",', 'f"Zur Frage „kommt der Drucker da hin?“: ja. Wagen C steht dort bei z {D.lage((AN.Y0S, -xs[0], 23.0))[\'zc\'][2]:.0f} (unterste Lage {D.ZC_LO:.0f}); alle 7 Lagen der Station sind mit den Körpern geprüft (Blatt 14).",\n                      f"Die Wischer liegen {-D.B.R_PLATE - AN.Y0S if hasattr(D.B, \'R_PLATE\') else 65:.0f} mm vor der Bettkante. Näher ans Bett geht nicht: unter der Bettkante liegt der Querholm 80 x 80, der Fallschacht muss davor durch den Boden. Der Schacht ist deshalb hinten kürzer (Flansch 12 vor dem Holm).",')
rep('"„Reinigungsturm“: Weil das Bett fest ist, sitzt die Station jetzt am Boden statt auf einem Pfosten; zum Düsenwechsel fährt der Kopf von der Dockhöhe 518 herunter (rund 0,5 s)."]', '"Bett: 2 Anschlagstifte D 3 hinten (bei 50° und 130°, R 215) – das PEI-Blech hat dort 2 Kerben und vorn eine Grifflasche: Blech hinten an die Stifte legen und ablassen."]')
# ---------------- Blatt 8
rep('neu: sitzt vor der Frontscheibe auf 2 eigenen Holmen, Silikagel-Lüfter, Deckelstützen")', 'v15: Deckel mit Friktionsscharnieren (halten in jeder Stellung) und Bügelgriff")')
rep('("Deckelstütze mit 2 Rasten (Ideenliste 1, D1)", "4")', '("Friktionsscharnier Ganter GN 437-ZD-40-40 (2 Nm) / Bügelgriff 64 je Deckel", f"{sum(1 for p in P if p.get(\'mkey\') and str(p[\'mkey\']).startswith(\\"(\'fsch\\"))} / 4")')
rep('g = j["gewicht14"]["zusammen"]["Filamentbox leer (mit Holmen, Luefter, Durchfuehrungen)"]', 'g = j["gewicht15"]["zusammen"]["Filamentbox leer (mit Holmen, Luefter, Durchfuehrungen)"]')
rep('"Die Frontscheibe läuft hinter der Box durch – die Kammer bleibt dort zu. Durch die Scheibe gehen nur', '"Die Frontplatte (Alu-Verbund, dahinter Dämmung und Innenblech) läuft hinter der Box durch – die Kammer bleibt dort zu. Durch die Wand gehen nur')
rep('"Tiefe der Box 280: der Drucker wird damit 1314 tief. Breite der Box 780 + Schraubenköpfe = wie der Rumpf."]', '"Deckel: Friktionsscharniere mit einstellbarem Reibmoment statt der Stützen – der Deckel bleibt in jeder Stellung stehen; Bügelgriff vorn an jedem Deckel. Tiefe der Box 280: der Drucker ist damit 1311 tief."]')
rep('os.path.join(OUT, "v14_test.pdf")', 'os.path.join(OUT, "v15_test.pdf")'); rep('f"v14_blatt{i + 1}.png"', 'f"v15_blatt{i + 1}.png"')
open(fn, "w").write(t)
