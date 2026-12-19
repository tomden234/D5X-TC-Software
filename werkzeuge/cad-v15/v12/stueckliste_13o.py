"""D5X-TC v13o - Stueckliste (Excel) und DXF der Sonderform-Scheiben.   python3 -m v12.stueckliste_13o"""
import os, json, math
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from . import delta13o as M, frame12 as F
OUT = F.OUT; AR = "Arial"
HF = Font(name=AR, bold=True, color="FFFFFF", size=10); HFILL = PatternFill("solid", fgColor="2F4B6E"); NF = Font(name=AR, size=10); BF = Font(name=AR, size=10, bold=True); INF = Font(name=AR, size=10, color="0000FF")
YF = PatternFill("solid", fgColor="FFFF00"); TH = Side(style="thin", color="B0B0B0"); BD = Border(left=TH, right=TH, top=TH, bottom=TH)
def de(s): return s.replace("ae", "ä").replace("oe", "ö").replace("ue", "ü").replace("_", " ").replace("qü", "que")
def kopf(ws, row, cols, widths):
    for i, (c, w) in enumerate(zip(cols, widths), 1):
        x = ws.cell(row=row, column=i, value=c); x.font = HF; x.fill = HFILL; x.alignment = Alignment(wrap_text=True, vertical="center"); x.border = BD; ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(row=row + 1, column=1)
def zeile(ws, r, vals, fmt=None, bold=False):
    for i, v in enumerate(vals, 1):
        x = ws.cell(row=r, column=i, value=v); x.font = BF if bold else NF; x.border = BD; x.alignment = Alignment(wrap_text=True, vertical="top")
        if fmt and fmt.get(i): x.number_format = fmt[i]
def dxf_scheiben(P):
    import ezdxf
    out = []
    for p in P:
        if p["name"] not in ("Deckel_PC", "Boden_PC_getoent"): continue
        doc = ezdxf.new("R2010"); msp = doc.modelspace(); f = cq.Workplane(obj=p["shape"]).faces("<Z").val(); n = 0
        for w in [f.outerWire()] + list(f.innerWires()):
            for e in w.Edges():
                if e.geomType() == "CIRCLE": c = e.arcCenter(); msp.add_circle((c.x, c.y), e.radius()); n += 1
                else: a, b = e.startPoint(), e.endPoint(); msp.add_line((a.x, a.y), (b.x, b.y)); n += 1
        fn = os.path.join(OUT, f"D5X-TC_v13o_{p['name']}.dxf"); doc.saveas(fn); out.append((fn, n))
    return out
def main():
    j = json.load(open(M.JS)); FE = M.fest(); Pm, g = M.beweglich((0.0, 0.0, 150.0)); wk = M.werkstoff; g_ = j["gewicht"]
    wb = Workbook()
    # ------------------------------------------------ Blatt 1: Kaufteile
    ws = wb.active; ws.title = "Kaufteile"
    ws["A1"] = "D5X-TC v13o – Stückliste Kauf- und Normteile (Stand 04.12.2026)"; ws["A1"].font = Font(name=AR, bold=True, size=13)
    ws["A2"] = "Gelb = bitte ausfüllen (Einzelpreis in €, brutto). Gesamt je Zeile und Summe rechnen sich selbst. Beispiel: 3 Stück x 12,50 € = 37,50 €. Lieferanten sind Vorschläge, Preise und Verfügbarkeit sind nicht geprüft."; ws["A2"].font = NF
    kopf(ws, 4, ["Pos", "Baugruppe", "Bezeichnung", "Ausführung / Norm", "Stück", "Einheit", "Lieferant (Vorschlag)", "Hinweis", "Einzelpreis €", "Gesamt €"], [6, 16, 38, 46, 8, 8, 30, 46, 13, 13])
    L40 = g_["profil_m"]["p40"]; L80 = g_["profil_m"]["p80"]; nk = len([p for p in FE if p["grp"] == "Verbinder"]); riemen = round(3 * (2 * (M.Z_DRIVE - M.Z_IDLER) + 150) / 1000.0, 1)
    kk = round(sum(max(p["mbase"].BoundingBox().xlen, p["mbase"].BoundingBox().ylen, p["mbase"].BoundingBox().zlen) for p in FE if p["grp"] == "Kabel") / 1000.0, 1)
    K = [("Rahmen", "Strebenprofil 40 x 40 L, Nut 10", "Bosch Rexroth 3 842 993 120, Zuschnitt gerade (Blatt Profile)", round(L40 + 0.05, 2), "m", "Bosch-Rexroth-Händler / Profilhandel mit Zuschnitt", "Zuschnittliste im Blatt Profile"),
         ("Rahmen", "Strebenprofil 40 x 80 L, Nut 10", "Bosch Rexroth 3 842 993 130, Zuschnitt gerade (Blatt Profile)", round(L80 + 0.05, 2), "m", "wie oben", "Türme, Grund- und Kopfrahmen, Boden- und Dachholme"),
         ("Rahmen", "Lenkrolle 50 mit Feststeller, Gewindezapfen M12", "Bauhöhe 65, Tragkraft je ≥ 60 kg", 4, "Stk", "Rollenhandel", "in die Stirnseite der Pfosten (Gewinde M12 schneiden)"),
         ("Rahmen", "Nutenstein Nut 10, M6", "Bosch Rexroth oder kompatibel", 220, "Stk", "Profilhandel", "GESCHÄTZT: Knoten, Laternen, Kanäle"),
         ("Rahmen", "Nutenstein Nut 10, M5", "Bosch Rexroth oder kompatibel", 180, "Stk", "Profilhandel", "GESCHÄTZT: Scheiben, Schienen (48), Dockleiste"),
         ("Rahmen", "Zylinderschraube ISO 4762 M6 x 16 / x 20, 8.8 verzinkt", "für Knoten in Nutensteine", 220, "Stk", "Schraubenhandel", "GESCHÄTZT"),
         ("Rahmen", "Einschmelzgewinde M6 / M5 / M4 / M3", "Messing, für alle Druckteile", 260, "Stk", "Schraubenhandel", "GESCHÄTZT: 120 x M6, 60 x M5, 50 x M4, 30 x M3"),
         ("Turm", "Profilschiene HGR20", f"L = {M.RAIL_L:.0f} mm, Bohrbild 60, Genauigkeit C / H", 3, "Stk", "HIWIN-Händler (z. B. Sorotec)", "Länge nach Maß bestellen; Endabstände symmetrisch"),
         ("Turm", "Führungswagen HGH20HA", "lang, Vorspannung Z0 oder ZA, mit Dichtung", 3, "Stk", "HIWIN-Händler", "0,39 kg; auf leichten Lauf prüfen"),
         ("Turm", "Zylinderschraube ISO 4762 M5 x 16", "Schienenbefestigung in Nutensteine M5", 48, "Stk", "Schraubenhandel", "16 je Schiene"),
         ("Turm", "Zahnriemen AT3, 10 breit, Stahlcord, offen", f"3 x {2 * (M.Z_DRIVE - M.Z_IDLER) + 150:.0f} mm", riemen, "m", "Antriebstechnik-Handel (z. B. Mädler)", "Meterware"),
         ("Turm", "Zahnriemenscheibe AT3, 22 Zähne, für Riemen 10, Bohrung 8", "mit Bordscheiben, Gewindestifte", 3, "Stk", "Antriebstechnik-Handel", "66 mm je Umdrehung"),
         ("Turm", "Umlenkrolle AT3, 22 Zähne, 2 Lager MR105, Bohrung 5", "oder Zahnscheibe ohne Nabe + 2 x MR105-2Z", 3, "Stk", "Antriebstechnik-Handel", "Achse: Passschraube / Zylinderstift 5 x 28"),
         ("Turm", "Schrittmotor NEMA 23 Closed Loop, 2,0 Nm, 5,0 A, 76 mm, Geber 1000", "StepperOnline 23HS30-5004D-E1000 oder gleichwertig", 3, "Stk", "StepperOnline", "Welle 8; 1,7 mH, 0,42 Ohm"),
         ("Turm", "Closed-Loop-Treiber für NEMA 23, 48 V", "z. B. CL57T", 3, "Stk", "StepperOnline", "Schritt / Richtung von der Steuerung"),
         ("Turm", "Wellenkupplung 8 / 8, spielfrei, D 25 x 25", "Klemmnabe, Elastomer oder Balg", 3, "Stk", "Antriebstechnik-Handel", ""),
         ("Turm", "Welle 8 h6 x 51", "Präzisionswelle, gehärtet", 3, "Stk", "Antriebstechnik-Handel", "Zuschnitt"),
         ("Turm", "Rillenkugellager 688-2Z (8 x 16 x 5)", "", 3, "Stk", "Wälzlagerhandel", "in der Laterne am Turm"),
         ("Turm", "Flanschlager KFL08", "Bohrung 8, 2 Loch", 3, "Stk", "Wälzlagerhandel", "motorseitig"),
         ("Turm", "Zylinderschraube ISO 4762 M5 x 40 + Scheibe", "Spannschraube Riemenspanner", 3, "Stk", "Schraubenhandel", ""),
         ("Arme / Gelenke", "Kugelbolzen DIN 71803 Form C, Kugel 10, Gewinde M6", "Stahl verzinkt oder Edelstahl, Kugel poliert", 12, "Stk", "Normteilehandel (z. B. Mädler, norelem)", "je 2 in einen Abstandsbolzen"),
         ("Arme / Gelenke", "Abstandsbolzen M6 innen / innen, SW 10, L = 56", "Stahl oder Alu", 6, "Stk", "Normteilehandel", "Länge so, dass die Kugelmitten 80 auseinander liegen – am Muster einstellen"),
         ("Arme / Gelenke", "CFK-Rohr 10 x 8, pultrudiert", f"6 x {M.L_ARM - 60:.0f} mm", round(6 * (M.L_ARM - 60) / 1000.0 + 0.2, 1), "m", "CFK-Handel (z. B. R&G, Carbon-Team)", "alle 6 auf gleiche Länge (Lehre), Pfannen einkleben"),
         ("Arme / Gelenke", "Zugfeder mit Ösen, rund 45 N bei 68 mm Einbaulänge", "Draht 0,8 … 1,0, Außen-Ø 6", 12, "Stk", "Federnhandel (z. B. Gutekunst)", "2 je Armpaar; Kraft am Muster abstimmen"),
         ("Arme / Gelenke", "Filament iglidur (Tribo-Filament) für die 12 Pfannen", "z. B. igus iglidur i150 / i180", 1, "Rolle", "igus", "kleinste Rolle reicht"),
         ("Kopf", "CFK-Platte 5 mm, quasiisotrop", "Zuschnitt 115 x 145, Kontur fräsen (DXF aus dem Modell)", 1, "Stk", "CFK-Handel mit Frässervice", "Gelenkplatte"),
         ("Kopf", "Bondtech INDX Smart Toolhead + 8 Passive Tools + 8 Docks", "wie v12", 1, "Satz", "Bondtech", "Massen sind ANNAHMEN (300 g / 30 g)"),
         ("Bett", "Aluminium-Gussplatte Ø 440 x 8, plangefräst", "EN AW-5083, 3 Senkbohrungen M6", 1, "Stk", "Alu-Zuschnitt (Ronde)", "Ausnahme von der Regel (Sonderteil Bett)"),
         ("Bett", "PEI-Federstahlblech Ø 440 + Magnetfolie", "", 1, "Stk", "3D-Druck-Handel / Sonderanfertigung", "Ausnahme von der Regel"),
         ("Bett", "Silikonheizmatte Ø 400, 230 V, mit Fühler, 3 Aussparungen Ø 18", "Leistung wie v12", 1, "Stk", "Heizmatten-Hersteller (Sonderanfertigung)", "Aussparungen bei R 150"),
         ("Bett", "Senkschraube ISO 10642 M6 x 35 + Druckfeder 14 x 1,5 x 25 + Nutenstein M6", "Stellschrauben", 3, "Satz", "Schraubenhandel / Federnhandel", ""),
         ("Bett", "Dämmmatte 6 mm, Ø 420", "Silikonschaum oder Keramikfaser", 1, "Stk", "Dichtungs- / Dämmstoffhandel", ""),
         ("Dock", "Flachaluminium 50 x 10 x 400", "EN AW-6060, Bohrbild wie v12", 1, "Stk", "Alu-Zuschnitt", "direkt am Dockholm, 4 x M5"),
         ("Kabel", "Verdrahtungskanal 25 x 40 geschlitzt mit Deckel", "", kk, "m", "Elektrohandel", "Dach längs / quer, Rückwand außen, unter dem Boden"),
         ("Scheiben", "Polycarbonat-Scheiben nach Blatt Scheiben PC", "klar 4 / 6 mm, Boden getönt 5 mm", 1, "Satz", "siehe Blatt Scheiben PC", ""),
         ("Scheiben", "Linsenschraube ISO 7380 M5 x 12 + Scheibe + Nutenstein M5", "Scheibenbefestigung, Teilung rund 150", 110, "Satz", "Schraubenhandel", "GESCHÄTZT"),
         ("Scheiben", "Türband, Griff, Magnetschnäpper, Dichtprofil", "", 1, "Satz", "Beschlaghandel", "2 Türen: 4 Bänder, 2 Griffe, 4 Schnäpper"),
         ("Anbauten", "Schaltschrank, Netzteile, Steuerung, Abluft, Filamentbox", "unverändert aus v12", 1, "Satz", "siehe Stückliste v12", "hier nicht neu aufgelistet")]
    r0 = 5
    for i, k in enumerate(K):
        r = r0 + i; zeile(ws, r, [i + 1, *k, None, f"=IF(I{r}=\"\",\"\",E{r}*I{r})"], fmt={9: "#,##0.00", 10: "#,##0.00"}); ws.cell(row=r, column=9).fill = YF; ws.cell(row=r, column=9).font = INF
    r = r0 + len(K); zeile(ws, r, ["", "", "Summe (nur ausgefüllte Zeilen)", "", "", "", "", "", "", f"=SUM(J{r0}:J{r - 1})"], fmt={10: "#,##0.00"}, bold=True)
    # ------------------------------------------------ Blatt 2: Profile
    ws = wb.create_sheet("Profile"); ws["A1"] = "Zuschnittliste Profile (gerade Schnitte)"; ws["A1"].font = Font(name=AR, bold=True, size=13)
    kopf(ws, 3, ["Profil", "Länge mm", "Stück", "Gesamt m", "kg je m", "Masse kg", "Verwendung"], [12, 12, 8, 12, 10, 12, 110]); cut = {}
    for p in FE:
        if "plen" in p: cut.setdefault(("40 x 80 L" if "40x80" in p["bez"] else "40 x 40 L", round(p["plen"], 1)), []).append(de(p["name"]))
    r = 4
    for (kd, L), v in sorted(cut.items(), key=lambda kv: (kv[0][0], -kv[0][1])):
        zeile(ws, r, [kd, L, len(v), f"=B{r}*C{r}/1000", 2.6 if "80" in kd else 1.5, f"=D{r}*E{r}", ", ".join(v)], fmt={2: "0.0", 4: "0.00", 6: "0.00"}); r += 1
    zeile(ws, r, ["Summe", "", f"=SUM(C4:C{r - 1})", f"=SUM(D4:D{r - 1})", "", f"=SUM(F4:F{r - 1})", "Quelle kg je m: Bosch-Rexroth-Katalog (40 x 40 L: 1,5; 40 x 80 L: 2,6)"], fmt={4: "0.00", 6: "0.00"}, bold=True)
    # ------------------------------------------------ Blatt 3: Druckteile
    ws = wb.create_sheet("Druckteile"); ws["A1"] = "Druckteile (Einschmelzgewinde in allen Teilen)"; ws["A1"].font = Font(name=AR, bold=True, size=13)
    kopf(ws, 3, ["Teil", "Stück", "Werkstoff", "Volumen cm³ (voll)", "Füllgrad", "Dichte g/cm³", "Masse je Stück g", "Masse gesamt g", "Hinweis"], [44, 8, 26, 16, 10, 12, 16, 16, 70]); grp = {}
    def auf(nm, sh, mat="PA-CF", fg=0.8, hin=""):
        import re
        key = re.sub(r"_(VR|VL|HR|HL|[ABC]|[LR]|T\d)(?=_|$)", "", nm); key = re.sub(r"_[LR]$", "", key); e = grp.setdefault(key, [0, 0.0, mat, fg, hin]); e[0] += 1; e[1] = max(e[1], sh.Volume() / 1000.0)
    for p in FE:
        if p["grp"] == "Verbinder": auf(p["name"], p["shape"], hin="Knoten, zweiteilig drucken (Teilung in der Profilmitte)")
        elif p["name"].startswith(("Laterne", "Spanngehaeuse", "Spannschlitten")): auf(p["name"], p["shape"], hin="Antrieb")
        elif p["name"].startswith(("Dock_T", "Dockflansch")): auf(p["name"], p["shape"], fg=1.0, hin="wie v12")
    for p in Pm:
        if p["name"].startswith(("Wagen_", "Sattel_Kopf", "Kopftraeger", "Schlauchhalter")): auf(p["name"], p["shape"], fg=0.8 if p["name"].startswith("Wagen") else 1.0, hin="Kopf / Wagen")
    grp["Pfanne am Arm (12 x)"] = [12, 1.6, "iglidur", 1.0, "auf das CFK-Rohr 10 x 8 kleben, Kugelsitz Ø 10 nacharbeiten"]
    r = 4
    for k, (n, v, mat, fg, hin) in sorted(grp.items()):
        zeile(ws, r, [de(k), n, mat, round(v, 1), fg, 1.2 if mat == "PA-CF" else 1.3, f"=D{r}*E{r}*F{r}", f"=G{r}*B{r}", hin], fmt={4: "0.0", 5: "0%", 7: "0", 8: "0"}); r += 1
    zeile(ws, r, ["Summe", f"=SUM(B4:B{r - 1})", "", "", "", "", "", f"=SUM(H4:H{r - 1})", "Volumen je Sorte = größtes Teil der Sorte (Knoten gleicher Lage unterscheiden sich leicht)"], fmt={8: "0"}, bold=True)
    # ------------------------------------------------ Blatt 4: Scheiben
    ws = wb.create_sheet("Scheiben PC"); ws["A1"] = "Scheiben aus Polycarbonat – Zuschnittliste für die Anfrage"; ws["A1"].font = Font(name=AR, bold=True, size=13)
    kopf(ws, 3, ["Scheibe", "Werkstoff", "Länge mm", "Breite mm", "Dicke mm", "Form", "Fläche m²", "Masse kg (1,20 g/cm³)", "Bearbeitung"], [30, 26, 12, 12, 10, 26, 12, 20, 70]); r = 4
    for p in FE:
        if p["grp"] != "Waende": continue
        b = p["mbase"].BoundingBox(); dm = sorted([b.xlen, b.ylen, b.zlen], reverse=True); sf = p["name"].startswith(("Deckel", "Boden"))
        zeile(ws, r, [de(p["name"]), "Polycarbonat getönt (rauch / dunkel)" if "Boden" in p["name"] else "Polycarbonat klar, UV-geschützt", round(dm[0]), round(dm[1]), round(dm[2]), "Sonderform nach DXF" if sf else "Rechteck",
                      round(p["shape"].Volume() / dm[2] / 1e6, 3) if sf else f"=C{r}*D{r}/1000000", f"=G{r}*E{r}*1.2", "Kontur fräsen nach DXF, Bohrungen Ø 7" if sf else "sägen, Kanten entgraten, Bohrungen Ø 7 nach Bohrbild"], fmt={7: "0.000", 8: "0.00"}); r += 1
    zeile(ws, r, ["Summe", "", "", "", "", "", f"=SUM(G4:G{r - 1})", f"=SUM(H4:H{r - 1})", ""], fmt={7: "0.000", 8: "0.00"}, bold=True); r += 2
    for t in ["Lieferant (Vorschlag): acrylglas-shop.com – Polycarbonat / Makrolon als Zuschnitt nach Maß mit Maßeingabe in mm und wählbarer Kantenbearbeitung; weitere Bearbeitung (Bohren usw.) auf Anfrage. Quelle: https://acrylglas-shop.com/polycarbonat-makrolon (abgerufen 03.12.2026).",
              "Preisangabe dort am 03.12.2026: Polycarbonat UV 3 mm farblos 56,05 € je m² (brutto) – Preise für 4 / 5 / 6 mm und für getöntes Material dort anfragen.",
              "Deckel und Boden sind Sonderformen (schräge Kanten, Ausschnitte für Türme und Pfosten): DXF-Dateien D5X-TC_v13o_Deckel_PC.dxf und D5X-TC_v13o_Boden_PC_getoent.dxf mitschicken und Fräsen anfragen.",
              "Polycarbonat wird gesägt oder gefräst; Laserschnitt verfärbt und versprödet die Kanten. Bohrungen 2 mm größer als die Schraube (Wärmedehnung rund 0,065 mm je m und K).",
              "Getöntes Polycarbonat gibt es als „rauch“ / „grau“ in wenigen Dicken – 5 mm prüfen, sonst 4 oder 6 mm nehmen (Boden liegt auf den Profilen)."]:
        ws.cell(row=r, column=1, value=t).font = NF; r += 1
    # ------------------------------------------------ Blatt 5: Gewicht
    ws = wb.create_sheet("Gewicht"); ws["A1"] = "Gewicht (aus dem CAD-Modell mit Werkstoff je Teil)"; ws["A1"].font = Font(name=AR, bold=True, size=13)
    kopf(ws, 3, ["Bestandteil", "kg", "Herkunft"], [84, 12, 50]); r = 4; a0 = r
    for k, v in g_["mechanik"].items(): zeile(ws, r, [de(k), v, "CAD-Modell"], fmt={2: "0.00"}); r += 1
    zeile(ws, r, ["Scheiben Polycarbonat (Blatt Scheiben PC)", g_["waende_summe"], "CAD-Modell"], fmt={2: "0.00"}); r += 1
    for k, v in g_["nicht_modelliert"].items(): zeile(ws, r, [de(k), v, "Schätzung / v12"], fmt={2: "0.00"}); r += 1
    zeile(ws, r, ["Drucker ohne Anbauten", f"=SUM(B{a0}:B{r - 1})", ""], fmt={2: "0.0"}, bold=True); rs = r; r += 1; b0 = r
    for k, v in g_["anbauten"].items(): zeile(ws, r, [de(k), v, "übernommen aus v12"], fmt={2: "0.00"}); r += 1
    zeile(ws, r, ["GESAMT leer (ohne Spulen)", f"=B{rs}+SUM(B{b0}:B{r - 1})", ""], fmt={2: "0.0"}, bold=True); r += 1
    zeile(ws, r, ["mit 8 Spulen (10 kg wie v12)", f"=B{r - 1}+10", ""], fmt={2: "0.0"}, bold=True)
    # ------------------------------------------------ Blatt 6: Teileliste Modell
    ws = wb.create_sheet("Teileliste Modell"); ws["A1"] = "Alle Körper des CAD-Modells mit Werkstoff (wie STEP-Datei)"; ws["A1"].font = Font(name=AR, bold=True, size=13)
    kopf(ws, 3, ["Gruppe", "Teil", "Bezeichnung", "Werkstoff", "Dichte g/cm³ (wirksam)", "Volumen cm³", "Masse kg"], [14, 36, 52, 52, 14, 14, 12]); r = 4
    for p in [q for q in FE if q.get("slot") != 3 and q["grp"] not in ("Huelle", "Anbauten")] + Pm:
        w, rho, m = wk(p); zeile(ws, r, [p["grp"], de(p["name"]), de(p.get("bez", "")), de(w), round(rho, 2), round(p["shape"].Volume() / 1000.0, 1), round(m, 3)], fmt={5: "0.00", 6: "0.0", 7: "0.000"}); r += 1
    zeile(ws, r, ["", "Summe", "", "", "", "", f"=SUM(G4:G{r - 1})"], fmt={7: "0.0"}, bold=True)
    fn = os.path.join(OUT, "D5X-TC_v13o_Stueckliste.xlsx"); wb.save(fn); print(fn); print(dxf_scheiben(FE))
if __name__ == "__main__":
    main()
