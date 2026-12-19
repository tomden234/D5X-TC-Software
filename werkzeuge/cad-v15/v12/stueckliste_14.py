"""D5X-TC v14 - Stueckliste (Excel) aus dem Modell + DXF aller Scheiben.   python3 -m v12.stueckliste_14"""
import os, json, math, collections
import numpy as np
import cadquery as cq
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from . import delta14 as D, g14 as G, modell14 as M, frame12 as F, elek14 as EL
OUT = F.OUT; AR = "Arial"; de = G.de
HF = Font(name=AR, bold=True, color="FFFFFF", size=10); HFILL = PatternFill("solid", fgColor="2F4B6E"); NF = Font(name=AR, size=10); BF = Font(name=AR, size=10, bold=True); TF = Font(name=AR, bold=True, size=13)
YF = PatternFill("solid", fgColor="FFFF00"); TH = Side(style="thin", color="B0B0B0"); BD = Border(left=TH, right=TH, top=TH, bottom=TH)
def kopf(ws, row, cols, widths):
    for i, (c, w) in enumerate(zip(cols, widths), 1):
        x = ws.cell(row=row, column=i, value=c); x.font = HF; x.fill = HFILL; x.alignment = Alignment(wrap_text=True, vertical="center"); x.border = BD; ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(row=row + 1, column=1)
def zeile(ws, r, vals, fmt=None, bold=False, gelb=()):
    for i, v in enumerate(vals, 1):
        x = ws.cell(row=r, column=i, value=v); x.font = BF if bold else NF; x.border = BD; x.alignment = Alignment(wrap_text=True, vertical="top")
        if fmt and fmt.get(i): x.number_format = fmt[i]
        if i in gelb: x.fill = YF
LIEF = [("Arducam B0201", "Welectron", "https://www.welectron.com/Arducam-B0201-1080P-Low-Light-Wide-Angle-USB-Camera-Module-with-Microphone-for-Computer_1", "A1"), ("Arducam B0200", "Welectron (+ Objektiv LN003 6 mm)", "https://www.welectron.com/Arducam-B0200-1080P-Low-Light-Wide-Angle-USB-Camera-Module-with-Microphone-for-Computer_1", "A2 + A3"),
        ("COB 320 LED/m", "LED-Trading (Streifen) / LLV-Shop (Profil LAP-01)", "https://www.led-trading.de/shop/cob-led-streifen-24v-320-led-cri90-ip65-nanobeschichtet-624", "B1 + B2"), ("Bambu Lab A1 Nozzle Wiper", "3DJake", "https://www.3djake.de/bambu-lab/heatbed-nozzle-wiper?sai=44799", "C1"),
        ("Adafruit 2167", "Eckstein", "https://eckstein-shop.de/Adafruit-IR-Break-Beam-Sensors-with-Premium-Wire-Header-Ends-3mm-LEDs-EN", "C3"), ("Sunon MF40202V2", "Reichelt", "https://www.reichelt.de/de/de/shop/produkt/axialluefter_40x40x20mm_24v_13_1m_h_21dba-260665", "E1"),
        ("Abstreiflippe Silikon VMQ", "IR Dichtungstechnik (Silikonplatte 50 - 60 Shore)", "https://www.ir-dichtungstechnik.de/gewerbe/de/gummiplatte-matte/silikon-50-60-shore-vmq-mvq/", "C2"), ("BIQU Panda Breath", "BIQU / 3DJake", "https://biqu.equipment/products/biqu-panda-breath-smart-chamber-heater", ""),
        ("MEAN WELL", "Reichelt / Mouser", "", ""), ("BIGTREETECH", "BIQU / 3DJake", "", ""), ("STEPPERONLINE", "StepperOnline", "", ""), ("NEMA 23 Closed Loop", "StepperOnline (23HS30-5004D-E1000 o. gl.)", "", ""), ("HGR20", "HIWIN-Haendler (z. B. Sorotec)", "", ""), ("HGH20HA", "HIWIN-Haendler", "", ""),
        ("WAGO", "Elektrogrosshandel / Reichelt", "", ""), ("Finder", "Elektrogrosshandel / Reichelt", "", ""), ("Reiheneinbaugeraet", "Elektrogrosshandel", "", ""), ("Bondtech", "Bondtech (INDX-Paket)", "https://www.bondtech.se/product/bondtech-indx-toolhead/", ""), ("INDX", "Bondtech (INDX-Paket)", "https://www.bondtech.se/product/bondtech-indx-toolhead/", ""),
        ("Waveshare", "Welectron / BerryBase", "", ""), ("Polycarbonat", "acrylglas-shop.com (Zuschnitt nach Mass, Bohrungen auf Anfrage)", "https://acrylglas-shop.com/polycarbonat-makrolon", ""), ("Strebenprofil", "Bosch-Rexroth-Haendler / Profilhandel mit Zuschnitt", "", ""), ("Nutenstein", "Profilhandel", "", ""),
        ("Zahnriemen", "Antriebstechnik-Handel (z. B. Maedler)", "", ""), ("Zahnriemenscheibe", "Antriebstechnik-Handel", "", ""), ("Umlenkrolle", "Antriebstechnik-Handel", "", ""), ("Kugelbolzen", "Normteilehandel (DIN 71803)", "", ""), ("schraube", "Schraubenhandel", "", ""), ("Scheibe ISO", "Schraubenhandel", "", ""), ("mutter", "Schraubenhandel", "", "")]
def lief(txt):
    for key, li, link, ha in LIEF:
        if key.lower() in txt.lower(): return li, link, ha
    return "", "", ""
ELG = ("Schaltschrank", "Steuerung", "Netzteile", "Schaltgeraete", "Klemmen", "Sensoren", "Kabel", "Licht", "Kameras", "Bedienung", "Kammerheizung", "CPAP", "Abluft")
BEZ = [("Gelenkplatte", "Gelenkplatte CFK 5, Kontur gefräst nach DXF"), ("Kugelachse", "Kugelachse: Abstandsbolzen M6 innen / innen SW 10 x 56 + 2 Kugelbolzen DIN 71803 C 10"), ("Sattel_Kopf", "Sattel der Kugelachse am Kopf (gedruckt, 2 x M4)"), ("Kopftraeger", "Kopfträger (gedruckt, 4 x M4 an der Gelenkplatte)"),
       ("INDX_Smart_Head", "Bondtech INDX Smart Toolhead"), ("CPAP_Kanaele", "CPAP-Kanäle am Kopf (gedruckt)"), ("CPAP_Schlauch_Kopf", "Silikonschlauch 13 x 16 am Kopf"), ("Schlauchhalter_Kopf", "Schlauchhalter am Kopf (gedruckt)"), ("Wagen_", "Delta-Wagen (gedruckt) mit Riemenklemme und Sattel der Kugelachse"),
       ("Fuehrungswagen", "Führungswagen HGH20HA"), ("Feder_", "Zugfeder 45 N mit Ösen (je Armpaar oben und unten)"), ("Arm_", "Arm: CFK-Rohr 10 x 8, 540 über die Kugelmitten, 2 Pfannen (gedruckt, iglidur) eingeklebt"), ("Fuehrungsbogen_T", "Führungsbogen am Werkzeug (gedruckt)"), ("Dockflansch", "Dockflansch (gedruckt)"), ("Dock_T", "INDX-Dock (gedruckt)")]
KAUF = ("Arm_", "Feder_", "PEI_Blech", "Heizmatte", "Daemmung_Bett", "Werkzeug_T", "Filamentschlauch", "INDX_Smart_Head", "Kugelachse", "Fuehrungswagen", "CPAP_Schlauch_Kopf", "FB_Welle", "FB_Trennwand_Daemmung")
DRUCK = ("Dock_T", "Dockflansch", "Fuehrungsbogen", "CPAP_Kanaele", "Kopftraeger", "Sattel_Kopf", "Schlauchhalter_Kopf", "Wagen_")
def bez14(p):
    b = p.get("bez", p["name"])
    if b == p["name"] or p["name"].startswith(("Arm_", "Feder_", "Fuehrungsbogen_T", "Dockflansch", "Dock_T")):
        for pre, t in BEZ:
            if p["name"].startswith(pre): return t
    return de(b)
def klasse(p):
    b = p.get("bez", ""); w = p.get("wk", ""); src = p.get("src", "")
    if "plen" in p: return "Profile"
    if p["grp"] == "Schrauben": return "Normteile"
    if p["grp"] == "Sensoren": return "Elektrik"
    if p["name"].startswith(KAUF): return "Kaufteile"
    if p["name"].startswith(DRUCK): return "Druckteile"
    if src == "Druckteil" or w in ("druck", "druck80", "asa") or "gedruckt" in (b + p.get("mat", "")).lower(): return "Druckteile"
    if w in ("pc", "pct", "blech") or src.startswith(("Zuschnitt", "Fertigungsteil")) and not src.startswith("Fertigungsteil (3D"): return "Fertigungsteile"
    if p["grp"] in ELG or any(k in b for k in ("Luefter", "Heizmodul", "Sensor", "Fuehler", "Schrittmotor NEMA 14", "Klemmenleiste", "Kabel")): return "Elektrik"
    return "Kaufteile"
def dxf_platte(p, fn):
    """groesste ebene Flaeche der Platte als DXF (Linien + Kreise) in ihrer eigenen Ebene."""
    import ezdxf
    fs = sorted(p["shape"].Faces(), key=lambda f: -f.Area()); f = fs[0]; nrm = f.normalAt(); nv = np.array([nrm.x, nrm.y, nrm.z]); ex = np.cross(G.EZ, nv); ex = np.array([1.0, 0, 0]) if np.linalg.norm(ex) < 1e-6 else ex / np.linalg.norm(ex); ey = np.cross(nv, ex)
    c = f.Center(); o = np.array([c.x, c.y, c.z]); to2 = lambda v: (float((np.array([v.x, v.y, v.z]) - o) @ ex), float((np.array([v.x, v.y, v.z]) - o) @ ey)); doc = ezdxf.new("R2010"); msp = doc.modelspace(); n = 0
    for w in [f.outerWire()] + list(f.innerWires()):
        for e in w.Edges():
            if e.geomType() == "CIRCLE" and e.IsClosed(): msp.add_circle(to2(e.arcCenter()), e.radius()); n += 1
            else: msp.add_line(to2(e.startPoint()), to2(e.endPoint())); n += 1
    doc.saveas(fn); return n
def main():
    j = json.load(open(D.JS)); P = [p for p in M.modell() if p["grp"] != "Huelle" and p.get("src") != "Huellkoerper" and not p["name"].startswith(("Werkzeug_am", "Fuehrungsbogen_Kopf"))]; wb = Workbook(); gw = j["gewicht14"]
    agg = collections.OrderedDict()
    for p in P:
        if "plen" in p: continue
        k = (klasse(p), bez14(p), de(p.get("norm", "") or p.get("mat", "") or p.get("dim", "")))
        a = agg.setdefault(k, dict(n=0, kg=0.0, grp=collections.Counter(), wkn=G.wk(p)[0], dim=p.get("dim", ""), ex=p["name"])); a["n"] += 1; a["kg"] += G.wk(p)[2]; a["grp"][p["grp"] if not p["name"].startswith("FB_") else "Filamentbox"] += 1
    # ---------------- Uebersicht
    ws = wb.active; ws.title = "Uebersicht"; ws["A1"] = "D5X-TC v14 – Stückliste aus dem Detail-CAD (Stand 04.12.2026)"; ws["A1"].font = TF
    txt = ["Alle Stückzahlen und Massen kommen direkt aus dem CAD-Modell (jede Schraube ist ein Körper). Was nicht als Körper modelliert ist, steht im Blatt „Zusatz“.",
           "Gelbe Zellen bitte ausfüllen: Einzelpreis in € (brutto). „Gesamt €“ und die Summen rechnen sich selbst. Beispiel: 3 Stück × 12,50 € = 37,50 €.",
           "Lieferanten sind Vorschläge. Die Links der Positionen A1 … E1 stammen aus eurer Datei D5X-TC_Hardware-Auswahl.md; Preise und Verfügbarkeit sind nicht geprüft.",
           "ANGENOMMEN (am Teil prüfen): Außenmaß des Panda Breath (290 × 220 × 44), Maß der Düsenwischer (22 × 15 × 10), Masse von INDX-Kopf (300 g) und Werkzeug (30 g), Mini-PC 112 × 112 × 40, USB-Hub."]
    for i, t in enumerate(txt): ws.cell(row=3 + i, column=1, value=t).font = NF
    kopf(ws, 9, ["Blatt", "Inhalt", "Positionen", "Stück", "Masse kg", "Summe € (aus dem Blatt)"], [22, 62, 12, 10, 12, 22]); r = 10; BL = ["Kaufteile", "Elektrik", "Normteile", "Druckteile", "Fertigungsteile"]; INH = dict(Kaufteile="Mechanik: Schienen, Antrieb, Lager, Riemen, Beschläge, INDX", Elektrik="Schaltschrank, Netzteile, Platinen, Fühler, Licht, Kameras, Heizung, Lüfter, Leitungen",
               Normteile="Schrauben, Muttern, Scheiben, Nutensteine", Druckteile="alle 3D-Druckteile", Fertigungsteile="Polycarbonat-Scheiben, Bleche, Alu-Zuschnitte, CFK-Platte, Bettplatte, Rollen")
    cnt = {b: (sum(1 for k in agg if k[0] == b), sum(a["n"] for k, a in agg.items() if k[0] == b), sum(a["kg"] for k, a in agg.items() if k[0] == b)) for b in BL}
    for b in BL: zeile(ws, r, [b, INH[b], cnt[b][0], cnt[b][1], round(cnt[b][2], 2), f"='{b}'!J{cnt[b][0] + 6}" if b != "Druckteile" else "–"], {5: "0.00", 6: "#,##0.00"}); r += 1
    npr = len([p for p in P if "plen" in p]); zeile(ws, r, ["Profile", "Zuschnittliste 40 × 40 / 40 × 80", "", npr, round(sum(G.wk(p)[2] for p in P if "plen" in p), 2), "–"], {5: "0.00"}); r += 1
    zeile(ws, r, ["Summe im Modell", "", f"=SUM(C10:C{r - 1})", f"=SUM(D10:D{r - 1})", f"=SUM(E10:E{r - 1})", f"=SUM(F10:F{r - 3})+F{r - 4 + 3 - 3 + 0}*0"], {5: "0.00", 6: "#,##0.00"}, bold=True)
    ws.cell(row=r, column=6, value="=F10+F11+F12+F14"); ws.cell(row=r, column=6).number_format = "#,##0.00"
    ws.cell(row=r + 2, column=1, value=f"Gewicht leer {gw['gesamt_leer']:.1f} kg (Modell {gw['modell_kg']:.1f} kg + nicht modelliert {sum(gw['nicht_modelliert'].values()):.1f} kg), mit 8 Spulen {gw['mit_8_spulen']:.1f} kg.".replace(".", ",")).font = BF
    # ---------------- Blaetter aus dem Modell
    for b in BL:
        ws = wb.create_sheet(b); ws["A1"] = f"D5X-TC v14 – {b}"; ws["A1"].font = TF; ws["A2"] = "Gelb = Einzelpreis € eintragen (Beispiel 12,50)."; ws["A2"].font = NF
        kopf(ws, 4, ["Pos", "Baugruppe", "Bezeichnung", "Ausführung / Norm / Werkstoff", "Stück", "Masse je Stück kg", "Masse gesamt kg", "Lieferant (Vorschlag) / Link", "Einzelpreis €", "Gesamt €", "Hardware-Auswahl", "Beispiel im Modell"], [6, 16, 58, 44, 8, 11, 11, 44, 12, 13, 12, 30])
        rows = sorted([(k, a) for k, a in agg.items() if k[0] == b], key=lambda ka: (ka[1]["grp"].most_common(1)[0][0], ka[0][1])); r = 5
        for i, (k, a) in enumerate(rows, 1):
            li, link, ha = lief(k[1] + " " + k[2]); zeile(ws, r, [i, de(a["grp"].most_common(1)[0][0]), k[1], k[2] or de(a["wkn"]), a["n"], round(a["kg"] / a["n"], 4), round(a["kg"], 3), (li + ("  " + link if link else "")), None, f"=E{r}*I{r}", ha, a["ex"]], {6: "0.0000", 7: "0.000", 9: "#,##0.00", 10: "#,##0.00"}, gelb=(9,) if b != "Druckteile" else ())
            r += 1
        zeile(ws, r, ["", "", "Summe", "", f"=SUM(E5:E{r - 1})", "", f"=SUM(G5:G{r - 1})", "", "", f"=SUM(J5:J{r - 1})", "", ""], {7: "0.000", 10: "#,##0.00"}, bold=True)
        assert r == len(rows) + 5
    # ---------------- Profile
    ws = wb.create_sheet("Profile"); ws["A1"] = "Zuschnittliste Profile (alle Schnitte gerade, 90°)"; ws["A1"].font = TF
    kopf(ws, 3, ["Profil", "Länge mm", "Stück", "Verwendung", "Meter gesamt", "Masse gesamt kg"], [34, 12, 8, 90, 13, 14]); pr = collections.OrderedDict()
    for p in P:
        if "plen" in p: kk = ("40 x 80 L" if "40x80" in p["bez"] else "40 x 40 L", round(p["plen"], 1)); a = pr.setdefault(kk, [0, [], 0.0]); a[0] += 1; a[1].append(de(p["name"])); a[2] += G.wk(p)[2]
    r = 4
    for (kind, L), (n, nm, kg) in sorted(pr.items(), key=lambda kv: (kv[0][0], -kv[0][1])): zeile(ws, r, [f"Strebenprofil {kind}, Nut 10 (Bosch Rexroth)", L, n, ", ".join(nm), f"=B{r}*C{r}/1000", round(kg, 2)], {2: "0.0", 5: "0.00", 6: "0.00"}); r += 1
    zeile(ws, r, ["Summe", "", f"=SUM(C4:C{r - 1})", "", f"=SUM(E4:E{r - 1})", f"=SUM(F4:F{r - 1})"], {5: "0.00", 6: "0.00"}, bold=True)
    ws.cell(row=r + 2, column=1, value="Bestellnummern: 40 × 40 L = 3 842 993 120, 40 × 80 L = 3 842 993 130 (Stangenware / Zuschnitt). Die Pfosten bekommen stirnseitig ein Gewinde M12 für die Lenkrollen; die Holme der Filamentbox je 2 Querbohrungen D 8,5.").font = NF
    # ---------------- Zusatz
    ws = wb.create_sheet("Zusatz"); ws["A1"] = "Nicht als Körper im Modell – bitte mitbestellen"; ws["A1"].font = TF
    kopf(ws, 3, ["Pos", "Bereich", "Bezeichnung", "Ausführung", "Menge", "Einheit", "Lieferant (Vorschlag) / Link", "Einzelpreis €", "Gesamt €", "Hardware-Auswahl"], [6, 16, 50, 56, 9, 8, 50, 12, 13, 12])
    ltg = {p["name"]: p.get("laenge", 0.0) / 1000.0 for p in P if "laenge" in p}; riemen = round(3 * (2 * (D.Z_DRIVE - D.Z_IDLER) + 150) / 1000.0, 1); kk = round(sum(max(p["mbase"].BoundingBox().xlen, p["mbase"].BoundingBox().ylen, p["mbase"].BoundingBox().zlen) for p in P if p["name"].startswith(("Kabelkanal", "Verdrahtungskanal"))) / 1000.0, 1)
    db = round(sum(max(p["mbase"].BoundingBox().xlen, p["mbase"].BoundingBox().ylen, p["mbase"].BoundingBox().zlen) for p in P if p["name"].startswith("Dichtband")) / 1000.0, 1)
    Z = [("Druckteile", "Einschmelzgewinde M3 / M4 / M5 / M6 (Messing)", "für alle Druckteile, GESCHÄTZT: 60 × M3, 80 × M4, 90 × M5, 90 × M6", 320, "Stk", "Schraubenhandel (ruthex o. gl.)", ""),
         ("Kopf", "Bondtech INDX: Smart Toolhead + 8 passive Werkzeuge + Link Board + Docks", "Paket nach Bondtech; im Modell als Körper, Befestigung 4 × M3 nach Bondtech-Zeichnung", 1, "Satz", "Bondtech  https://www.bondtech.se/product/bondtech-indx-toolhead/", ""),
         ("Turm", "Zahnriemen AT3, 10 breit, Stahlcord, offen (Meterware)", f"3 × {2 * (D.Z_DRIVE - D.Z_IDLER) + 150:.0f} mm", riemen, "m", "Antriebstechnik-Handel", ""), ("Filament", "PTFE-Schlauch 4 × 2", "8 × ca. 1,6 m (Bogen zum Werkzeug) + 8 × 0,2 m", 14.5, "m", "3D-Druck-Handel", ""),
         ("Elektrik", "Motorleitung 4 × 0,75 mm² geschirmt, schleppkettentauglich", "3 Türme, je ca. 2,5 m", round(sum(v for k, v in ltg.items() if "Motor" in k) + 3 * 1.6, 1), "m", "Elektrohandel", ""), ("Elektrik", "Geberleitung 4 × 2 × 0,14 geschirmt (Closed Loop)", "3 Türme", round(sum(v for k, v in ltg.items() if "Motor" in k) + 3 * 1.6, 1), "m", "StepperOnline (Verlängerung zum Motor)", ""),
         ("Elektrik", "Silikonleitung 1,5 mm² (Bettheizung) und 0,75 mm² (Licht, Lüfter, Fühler)", "hitzefest bis 180 °C im Bauraum", 25, "m", "Reichelt  https://www.reichelt.de/de/de/shop/produkt/silikonkabel_0_75_mm_2_m_schwarz_rot-149542", "B3"),
         ("Elektrik", "USB-2.0-Verlängerung A-Stecker / A-Buchse 2 m, geschirmt", "je Kamera 1", 3, "Stk", "Reichelt  https://www.reichelt.de/de/de/shop/produkt/usb_2_0_kabel_a_stecker_auf_a_buchse_2_m-162590", "A4"),
         ("Elektrik", "Verdrahtungskanal 25 × 40 / 25 × 25 (Meterware, im Modell als Stücke)", "Summe der Stücke im Modell", kk, "m", "Elektrohandel", ""), ("Elektrik", "Schaltschrank-Verdrahtung: H07V-K 1,5 / 0,75 mm², Aderendhülsen, Flachsicherungen, Beschriftung", "nach Stromlaufplan (Blatt 9 der Zeichnungen)", 1, "Satz", "Elektrohandel", ""),
         ("Elektrik", "Netzleitung 3 × 1,5 mm² mit Kupplung C19, 2 m", "zum Gerätestecker C20", 1, "Stk", "Elektrohandel", ""), ("Elektrik", "I²C-Multiplexer TCA9548A", "für 4 × SHT31 an A3 (nur 2 Adressen)", 1, "Stk", "BerryBase  https://www.berrybase.de/en/adafruit-tca9548a-i2c-multiplexer", "E3"),
         ("Elektrik", "Thermosicherung 152 °C für die Bettheizung + Halter", "in Reihe zur Heizmatte, je Zone", 2, "Stk", "Elektrohandel", ""), ("Hülle", "Dichtband EPDM 15 × 1 selbstklebend (im Modell als Streifen)", "Summe der Streifen im Modell", db, "m", "Dichtungshandel", ""),
         ("Hülle", "Abdeckprofil für Nut 10 (Kunststoff, Meterware)", "für die offenen Innennuten der 4 Pfosten (dichtet die Nut am Boden ab) und nach Wunsch der Türme / Ringe", 12, "m", "Profilhandel", ""),
         ("Hülle", "Türdichtung EPDM-Hohlprofil 10 × 4 selbstklebend", "umlaufend um die Türöffnung", 3.5, "m", "Dichtungshandel", ""), ("Hülle", "Acrylat-Klebeband 19 × 1 (Eckleisten) + Silikon neutral (Bodenfugen an den Knoten)", "", 1, "Satz", "Baumarkt / Klebstoffhandel", ""),
         ("Kameras", "Kalibriertafel ChArUco DIN A4 auf Alu-Verbund 3 mm matt", "Vorlage aus AP14, 100 % drucken und nachmessen", 1, "Stk", "Posterlia  https://www.posterlia.de/poster/foto-auf-alu-dibond.html", "A5"),
         ("Filamentbox", "Silikagel-Perlen 2 – 4 mm, orange (Indikator)", "4 × 200 g", 0.8, "kg", "3D-Druck-Handel", ""), ("Filamentbox", "Beschlagsatz Deckelstützen: 8 × M4 × 16, 8 Stoppmuttern, Silikonstreifen 0,5", "für die 4 gedruckten Stützen", 1, "Satz", "Schraubenhandel", "D1"),
         ("Station", "PTFE-Folie selbstklebend 0,25 mm (Auskleidung Fallschacht)", "ca. 300 × 100", 1, "Stk", "Dichtungshandel", ""), ("Station", "Messingbürste (optional, 2. Stufe)", "nur ≤ 0,5 mm Überdeckung fahren (Messingdüsen)", 1, "Stk", "Meltbro  https://meltbro.de/1x-messing-buerste-messingbuerste-metallbuerste-reinigung-des-hotends-3d-drucker.html", "C (optional)")]
    r = 4
    for i, (a, b, c, d, e, f, g) in enumerate(Z, 1): zeile(ws, r, [i, a, b, c, d, e, f, None, f"=E{r}*H{r}", g], {8: "#,##0.00", 9: "#,##0.00"}, gelb=(8,)); r += 1
    zeile(ws, r, ["", "", "Summe", "", "", "", "", "", f"=SUM(I4:I{r - 1})", ""], {9: "#,##0.00"}, bold=True)
    # ---------------- Gewicht
    ws = wb.create_sheet("Gewicht"); ws["A1"] = "Gewicht (leer, ohne Spulen) – aus dem Modell, mit Werkstoff je Teil"; ws["A1"].font = TF; kopf(ws, 3, ["Bereich", "kg"], [86, 12]); r = 4
    for k, v in gw["zusammen"].items(): zeile(ws, r, [de(k), v], {2: "0.00"}); r += 1
    r0 = r
    for k, v in gw["nicht_modelliert"].items(): zeile(ws, r, ["nicht modelliert: " + de(k), v], {2: "0.00"}); r += 1
    zeile(ws, r, ["GESAMT leer", f"=SUM(B4:B{r - 1})"], {2: "0.0"}, bold=True); zeile(ws, r + 1, ["mit 8 Spulen (10 kg)", f"=B{r}+10"], {2: "0.0"}, bold=True)
    r += 3; kopf(ws, r, ["Gruppe im Modell", "kg"], [86, 12]); ws.freeze_panes = None; r += 1
    for k, v in gw["gruppen"].items(): zeile(ws, r, [de(k), v], {2: "0.00"}); r += 1
    # ---------------- Scheiben (DXF)
    ws = wb.create_sheet("Scheiben DXF"); ws["A1"] = "Scheiben und Platten – Zuschnitt nach DXF (Ordner Scheiben_DXF)"; ws["A1"].font = TF; kopf(ws, 3, ["Teil", "Werkstoff", "Maß ca. (Hüllmaß) mm", "Dicke", "Masse kg", "DXF", "Elemente"], [34, 34, 26, 8, 10, 50, 10]); r = 4
    os.makedirs(os.path.join(OUT, "dxf14"), exist_ok=True)
    for p in P:
        if not (p.get("wk") in ("pc", "pct") and p["grp"] in ("Waende", "Tueren")) and p["name"] not in ("Gelenkplatte", "Schrank_Montageplatte"): continue
        fn = os.path.join(OUT, "dxf14", f"D5X-TC_v14_{p['name']}.dxf"); n = dxf_platte(p, fn); f = sorted(p["shape"].Faces(), key=lambda q: -q.Area())[0]; bb = p["shape"].BoundingBox(); dims = sorted([bb.xlen, bb.ylen, bb.zlen]); th = round(p["shape"].Volume() / f.Area(), 1)
        zeile(ws, r, [de(p["name"]), de(G.wk(p)[0]), f"{math.hypot(bb.xlen, bb.ylen) if bb.zlen > 50 and min(bb.xlen, bb.ylen) > 8 else dims[2]:.0f} × {dims[1] if bb.zlen < 50 else bb.zlen:.0f}", th, round(G.wk(p)[2], 2), os.path.basename(fn), n], {4: "0.0", 5: "0.00"}); r += 1
    for i, t in enumerate(["Lieferant (Vorschlag): acrylglas-shop.com – Polycarbonat / Makrolon als Zuschnitt nach Maß; Bohrungen und Sonderformen nach DXF auf Anfrage. Quelle: https://acrylglas-shop.com/polycarbonat-makrolon (abgerufen 03.12.2026).",
                           "Polycarbonat sägen oder fräsen, nicht lasern (Kanten verfärben und verspröden). Bohrungen D 5,8 für M5: 0,8 Luft für die Wärmedehnung (0,065 mm je m und K → bei 1,5 m und 35 K rund 3,4 mm; Schrauben nur handfest, Scheibe arbeitet im Dichtband).",
                           "Getöntes Polycarbonat (Boden) gibt es in wenigen Dicken – 5 mm prüfen, sonst 4 oder 6 mm (Boden liegt auf den Profilen)."]): ws.cell(row=r + 1 + i, column=1, value=t).font = NF
    # ---------------- Teileliste
    ws = wb.create_sheet("Teileliste Modell"); kopf(ws, 1, ["Nr", "Gruppe", "Teil (Name im STEP)", "Bezeichnung", "Werkstoff", "Dichte g/cm³ (wirksam)", "Volumen cm³", "Masse kg", "Herkunft"], [7, 16, 44, 70, 44, 12, 12, 11, 24])
    for i, p in enumerate(P, 1): w, rho, m = G.wk(p); zeile(ws, i + 1, [i, de(p["grp"]), p["name"], bez14(p), de(w), round(rho, 2), round(p["shape"].Volume() / 1e3, 2), round(m, 4), de(p.get("src", ""))], {6: "0.00", 7: "0.00", 8: "0.0000"})
    zeile(ws, len(P) + 2, ["", "", "", "", "", "", "Summe", f"=SUM(H2:H{len(P) + 1})", ""], {8: "0.00"}, bold=True)
    fn = os.path.join(OUT, "D5X-TC_v14_Stueckliste.xlsx"); wb.save(fn); print(fn, {b: cnt[b] for b in BL}, "Profile", npr, "Teile", len(P))
if __name__ == "__main__": main()
