# -*- coding: utf-8 -*-
# WERKZEUG-/DUESENBELEGUNG (Tom, dauerhaft): T0 0,25 mm · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm
"""Auslegung_Heizmatte_230V.pdf aus heizmatte_ergebnis.json, kurven.json und einkauf_v24.P.  Aufruf: python3 auslegung_pdf.py <Zielordner>"""
import json, sys
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import A4; from reportlab.lib.units import mm; from reportlab.lib import colors
from reportlab.platypus import *; from reportlab.lib.styles import ParagraphStyle as PS
from reportlab.pdfbase import pdfmetrics; from reportlab.pdfbase.ttfonts import TTFont
from daten_v24 import BELEGUNG
from einkauf_v24 import P, B
ZIEL = sys.argv[1] if len(sys.argv) > 1 else "."
E = json.load(open("heizmatte_ergebnis.json")); K = json.load(open("kurven.json")); F = E["fehlerfall"]
d = lambda x, n=1: f"{x:.{n}f}".replace(".", ",")
D = "/usr/share/fonts/truetype/liberation/LiberationSans-"
pdfmetrics.registerFont(TTFont("L", D + "Regular.ttf")); pdfmetrics.registerFont(TTFont("LB", D + "Bold.ttf")); pdfmetrics.registerFontFamily("L", normal="L", bold="LB", italic="L", boldItalic="LB")
PET = colors.HexColor("#0F4C5C"); INK = "#22303A"; GR = "#5B6B75"
BL, OR, AQ = "#257de0", "#f47230", "#00b894"
# ---- Bilder
plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 9, "text.color": INK, "axes.labelcolor": GR, "xtick.color": GR, "ytick.color": GR, "axes.edgecolor": "#C9D1D6", "axes.spines.top": False, "axes.spines.right": False})
def achse(ax): ax.grid(axis="y", color="#E6EBEE", lw=.8); ax.set_axisbelow(True); ax.tick_params(length=0)
a = K["auf"]; t = [x[0] / 60 for x in a]
fig, ax = plt.subplots(figsize=(7.1, 2.9)); achse(ax)
for sp, c, n in ((1, OR, "Fühler der Matte"), (6, BL, "Druckfläche Mitte"), (7, AQ, "Druckfläche am Rand")): ax.plot(t, [x[sp] for x in a], color=c, lw=2, label=n)
tn, tb = E["850W_Kammer25_auf120"]["t_ntc_min"], E["850W_Kammer25_auf120"]["t_bereit_min"]
for tt, tx, yy, va in ((tn, f"Fühler auf 120 °C\nnach {d(tn)} min", 40, "center"), (tb, f"gleichmäßig warm\nnach {d(tb)} min", 62, "center")):
    ax.axvline(tt, color="#8A979F", lw=1, ls=(0, (3, 2))); ax.text(tt + .15, yy, tx, fontsize=8.5, va=va)
ax.set_xlim(0, 16); ax.set_ylim(0, 135); ax.set_xlabel("Zeit in Minuten"); ax.set_ylabel("Temperatur in °C"); ax.legend(frameon=False, loc="lower right", fontsize=8.5)
fig.tight_layout(); fig.savefig("bild_auf.png", dpi=220); plt.close(fig)
a = K["fehler"]; t = [x[0] / 60 for x in a]; f = F["Kammer60_253V"]
fig, ax = plt.subplots(figsize=(7.1, 3.1)); achse(ax)
for sp, c, n in ((5, OR, "Matte Mitte"), (2, BL, "Bettplatte Mitte"), (4, AQ, "Rand, Ort von -F5 und -F7")): ax.plot(t, [x[sp] for x in a], color=c, lw=2, label=n)
ax.axhline(150, color="#8A979F", lw=1, ls=(0, (3, 2))); ax.text(4.9, 151.5, "Matte dauerhaft bis 150 °C", fontsize=8, color=GR)
for x0, x1, n in ((f["F7_125"]["t_s"], f["F7_135"]["t_s"], "-F7 trennt"), (f["F5_147"]["t_s"], f["F5_152"]["t_s"], "-F5 trennt")):
    ax.axvspan(x0 / 60, x1 / 60, color="#E9EEF1", lw=0); ax.text((x0 + x1) / 120, 223, n, ha="center", fontsize=8.5, fontweight="bold")
ax.set_xlim(0, 7); ax.set_ylim(110, 230); ax.set_xlabel("Minuten nach dem Fehler"); ax.set_ylabel("Temperatur in °C"); ax.legend(frameon=False, loc="lower right", fontsize=8.5)
fig.tight_layout(); fig.savefig("bild_fehler.png", dpi=220); plt.close(fig)
# ---- Text
N = PS("n", fontName="L", fontSize=9.6, leading=13.2, textColor=colors.HexColor(INK), spaceAfter=5); KL = PS("k", parent=N, fontSize=8.2, leading=10.6, spaceAfter=0); KH = PS("kh", parent=KL, fontName="LB", textColor=colors.white)
H = PS("h", parent=N, fontName="LB", fontSize=12.5, leading=16, textColor=PET, spaceBefore=9, spaceAfter=4); T = PS("t", parent=H, fontSize=18, leading=22, spaceBefore=0)
BU = PS("b", parent=N, leftIndent=11, bulletIndent=1, spaceAfter=2.5); BI = PS("bi", parent=KL, textColor=colors.HexColor(GR), spaceAfter=7)
S = []; p = lambda x, s=N: S.append(Paragraph(x, s)); b = lambda x: S.append(Paragraph(x, BU, bulletText="•"))
def tab(kopf, zeilen, br, fett=(), summe=False):
    dd = [[Paragraph(x, KH) for x in kopf]] + [[Paragraph(str(x), KL) for x in z] for z in zeilen]
    q = Table(dd, colWidths=[x * mm for x in br], repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), PET), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 1), (-1, -1), .4, colors.HexColor("#C9D1D6")), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.4), ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if summe: st.append(("NOSPLIT", (0, -3), (-1, -1))); st.append(("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E3EEF1")))
    q.setStyle(TableStyle(st)); S.append(q); S.append(Spacer(1, 6))
def link(u, t): return f'<link href="{u}" color="#1F5FBF">{t}</link>'
def kasten(x, fc="#FDECEC", ec="#C0392B"):
    q = Table([[Paragraph(x, N)]], colWidths=[174 * mm]); q.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(fc)), ("BOX", (0, 0), (-1, -1), .8, colors.HexColor(ec)), ("LEFTPADDING", (0, 0), (-1, -1), 7), ("TOPPADDING", (0, 0), (-1, -1), 5)])); S.append(q); S.append(Spacer(1, 6))
p6 = [x for x in P if len(x) > 1 and x[10] == "x"]; summe = sum(x[3] * x[5] for x in p6)
e, e6, e8 = E["850W_Kammer25_auf120"], E["850W_Kammer60_auf120"], E["800W_Kammer25_auf120"]; el = E["elektrik"]

p("Heizmatte 230 V für v24: Auslegung", T)
p("DTC (5X) / D5X-TC, Stand 23.12.2026. Aufgabe 6 aus Toms Liste (Issue 147). Entwurf, nicht zur Ausführung freigegeben.", BI)
p("<b>Belegung (Tom, dauerhaft):</b> " + BELEGUNG)
kasten("<b>230 V im Metallrahmen, Lebensgefahr.</b> Eine Elektrofachkraft muss den Aufbau vor der ersten Inbetriebnahme prüfen und das Ergebnis mit einem Protokoll festhalten (DGUV Vorschrift 3, § 5; DIN VDE 0100-600). Diese Unterlage ersetzt die Prüfung nicht.")
p("1  Ergebnis", H)
b(f"<b>Matte:</b> Ø 400 mm, 230 V, 850 W, ein Heizkreis. Das sind {d(el['I_230'])} A und {d(el['W_cm2'],2)} W/cm².")
b(f"<b>Aufheizen auf 120 °C:</b> Der Fühler ist nach {d(e['t_ntc_min'])} Minuten warm, die Druckfläche nach rund {d(e['t_bereit_min'],0)} Minuten gleichmäßig. Mit einer auf 60 °C vorgeheizten Kammer sind es {d(e6['t_ntc_min'])} und {d(e6['t_bereit_min'])} Minuten. Gerechnet, nicht gemessen.")
b("<b>Übertemperatur:</b> zwei Stufen ohne Software. -F7 schaltet bei 130 °C über das Schütz -K1 ab. -F5 trennt bei 152 °C endgültig, auch wenn -K1 klebt.")
b("<b>Schutzleiter:</b> Bettplatte über die gelb-grüne Ader der Heizleitung und über eine zweite, eigene Leitung. Davor sitzt der FI/LS-Schalter mit 30 mA.")
b(f"<b>Kosten:</b> {d(summe,2)} € brutto für alle Teile dieser Aufgabe, ohne Versand (Abschnitt 6).")
p("<b>Abweichung von v23:</b> Dort waren zwei Heizzonen gezeichnet. Die belegte Matte hat nur einen Heizkreis, und Toms heutige printer_v15.cfg kennt auch nur einen. Der Randabfall ist mit einem Kreis klein genug (Abschnitt 2). Das spart ein Halbleiterrelais, einen Fühler und drei Leitungen.")

p("2  Leistung und Aufheizzeit", H)
p(f"Gerechnet mit der Bettplatte aus v24: Aluguss Ø 440 × 8 mm ({d(E['masse_platte_kg'],2)} kg), Matte Ø 400, PEI-Blech 0,8 mm, Dämmung 6 mm darunter. Zusammen speichern sie {E['waermekapazitaet_J_K']/1000:.1f} kJ je Kelvin.".replace(".7 kJ", ",7 kJ"))
S.append(Image("bild_auf.png", 170 * mm, 170 * mm * 2.9 / 7.1)); p("Bild 1: Aufheizen von 20 auf 120 °C mit 850 W, Kammer 25 °C.", BI)
tab(["Fall (Ziel 120 °C)", "Fühler warm", "Fläche gleichmäßig", "Leistung zum Halten", "Rand kühler als Mitte"], [
    [n, d(E[k]["t_ntc_min"]) + " min", d(E[k]["t_bereit_min"]) + " min", d(E[k]["halteleistung_W"], 0) + " W", d(E[k]["rand_diff_ruhe_K"]) + " K"] for n, k in (("850 W, Kammer 25 °C", "850W_Kammer25_auf120"), ("850 W, Kammer 60 °C", "850W_Kammer60_auf120"), ("800 W, Kammer 25 °C", "800W_Kammer25_auf120"), ("800 W, Kammer 60 °C", "800W_Kammer60_auf120"))], [46, 28, 34, 34, 32])
b("Für PLA und PETG geht es schneller: Der Fühler erreicht 60 °C nach 2,1 und 80 °C nach 3,7 Minuten.")
b(f"Netzspannung 207 bis 253 V: {d(E['850W_207V_auf120']['t_ntc_min'])} bis {d(E['850W_253V_auf120']['t_ntc_min'])} Minuten. Mit 30 % weniger oder 50 % mehr Wärmeverlust: {d(E['850W_Verlust_x0.7']['t_ntc_min'])} bis {d(E['850W_Verlust_x1.5']['t_ntc_min'])} Minuten.")
b(f"Die Druckfläche liegt bei 120 °C am Fühler in der Mitte nur bei {d(e['oberfl_ruhe'],0)} bis {d(e6['oberfl_ruhe'],0)} °C. Braucht das Material wirklich 120 °C an der Oberfläche, reicht der Abstand zu -F7 dafür nicht.")
b("800 W genügen auch. 850 W ist die Matte, für die ein Preis vorliegt. Alle Teile sind dafür ausgelegt.")

p("3  Schutz gegen Übertemperatur", H)
p("Der wahrscheinlichste gefährliche Fehler ist ein durchlegiertes Halbleiterrelais: Es bleibt an, und die Software kann nichts tun. Die Stufen liegen deshalb so hintereinander:")
tab(["Temperatur", "Was passiert", "Wirkt über"], [
    ["bis 120 °C", "normaler Betrieb", "Regelung in Klipper"], ["125 °C", "Klipper schaltet ab (max_temp in Toms printer_v15.cfg)", "Software"],
    ["130 ± 5 °C", "<b>-F7</b> öffnet, -K1 fällt ab: Bett, Kammerheizer und Motoren stromlos, die Bremsen halten. Wieder an nur mit der Start-Taste, wenn die Platte unter etwa 110 °C ist", "Not-Halt-Kreis, 24 V, ohne Software"],
    ["152 °C (Auslösung 147 bis 152)", "<b>-F5</b> brennt durch und trennt die Matte endgültig", "direkt in der Heizleitung, ohne Software und ohne -K1"]], [36, 88, 50])
S.append(Image("bild_fehler.png", 166 * mm, 166 * mm * 3.1 / 7.1)); p("Bild 2: Fehlerfall ohne Abschaltung, ungünstigster Fall mit 253 V und Kammer 60 °C, Start bei 120 °C. Grau: Zeitraum, in dem die Stufe auslöst.", BI)
def sp(k, w): v = [F[c][k][w] for c in ("Kammer25_230V", "Kammer25_253V", "Kammer60_230V", "Kammer60_253V")]; return min(v), max(v)
def zeile(n, k1, k2):
    tt = (sp(k1, "t_s")[0] / 60, sp(k2, "t_s")[1] / 60); return [n, f"{d(tt[0])} bis {d(tt[1])} min", f"{d(max(sp(k2,'platte_mitte')),0)} °C", f"{d(max(sp(k2,'matte')),0)} °C"]
oh = [F[c]["ohne_Schutz_2h"] for c in ("Kammer25_230V", "Kammer25_253V", "Kammer60_230V", "Kammer60_253V")]
tab(["Relais bleibt an, Start bei 120 °C", "schaltet ab nach", "Platte höchstens", "Matte höchstens"], [zeile("Stufe 1 (-F7) wirkt", "F7_125", "F7_135"), zeile("nur Stufe 2 (-F5) wirkt", "F5_147", "F5_152"), ["ohne Schutz, nach 2 Stunden", "gar nicht", f"{d(min(x['platte'] for x in oh),0)} bis {d(max(x['platte'] for x in oh),0)} °C", f"{d(min(x['matte'] for x in oh),0)} bis {d(max(x['matte'] for x in oh),0)} °C"]], [58, 40, 38, 38])
b("<b>Einbauort:</b> Beide sitzen unten auf dem 20 mm breiten Plattenrand, den die Matte frei lässt. -F7 wird mit M4 eingeschraubt (höchstens 6 mm tief), -F5 mit einem Bügel angedrückt und gegen die Platte isoliert.")
b("<b>Warum 152 und nicht 142 °C:</b> Wenn -F7 auslöst, erreicht der Rand noch bis zu 142 °C. Eine Sicherung für 142 °C würde dabei mit durchbrennen.")
b("<b>Nach einem Auslösen von -F5</b> die Matte prüfen und im Zweifel ersetzen, denn sie ist dauerhaft nur für 150 °C angegeben. Auch nach einem Auslösen von -F7 zuerst die Ursache suchen. Die zulässige Dauertemperatur von -F5 vor dem Kauf im Datenblatt prüfen.")

p("4  Schutzleiter und Schutz bei Berührung", H)
b(f"<b>Regel:</b> Im TN-Netz mit 230 V muss ein Fehler in höchstens 0,4 s abschalten (DIN VDE 0100-410). Der Schutzleiter muss bis 16 mm² so dick sein wie der Außenleiter (DIN VDE 0100-540). {link('https://www2.htw-dresden.de/~rogler/free/schutzmassnahmen.pdf','Quelle HTW Dresden')}")
b("<b>Umsetzung:</b> Leitung 3G1,5 mm² mit gelb-grüner Ader an einer eigenen Schraube M5 an der Bettplatte, mit Zahnscheibe auf blankem Alu. Dazu eine zweite Leitung 4 mm² von der Platte zum Erdungspunkt am Rahmen, falls sich die erste löst. 2,5 mm² reichen nur mechanisch geschützt. " + link('https://content.voltimum.com/de/127004/235030_erder_und_schutzpotentialausgleich.pdf', 'Quelle Voltimum'))
b("<b>Rahmen und Bleche:</b> Eloxal und Lack isolieren. Jedes Blech braucht eine blanke Stelle mit Kontaktscheibe oder ein Erdungsband. Die Liste steht im Stromlaufplan v24, Blatt 3.")
b(f"<b>Abschaltbedingung:</b> B16 löst bei 80 A sicher sofort aus. Die Schleife darf an der Steckdose höchstens {d(el['Zs_max_B16_Ohm'],2)} Ω haben, mit üblichem Zuschlag {d(el['Zs_mit_Zuschlag_2_3_Ohm'],1)} Ω. Das Gerät selbst trägt {d(el['R_Schleife_Geraet_Ohm'],2)} Ω bei. Der FI-Teil mit 30 mA schaltet zusätzlich ab. Beides muss die Fachkraft messen. " + link('https://library.e.abb.com/public/6983e9b09999403e8fc73a64422e87cd/9AKK107991A7511_Rev_C_16_Kabel_und_Leitungsdimensionierung_DE_ElektroSpicker_032021.pdf', 'Quelle ABB'))
b("<b>Ableitstrom:</b> Netzteil, Matte, ACE und Mini-PC zusammen sollten unter 9 mA bleiben, sonst löst der FI ungewollt aus. Das lässt sich erst am Gerät messen.")

p("5  Schaltglied, Leitungen und Absicherung", H)
tab(["Teil", "Belastung", "ausgelegt auf", "Bewertung"], [
    ["Halbleiterrelais -K2, RS1A23D25", f"{d(el['I_253'])} A bei 253 V", "25 A, 230 V, schaltet im Nulldurchgang", f"höchstens {d(el['SSR_Verlust_W'])} W Wärme, auf der Alu-Rückwand rund 10 K. Kein eigener Kühlkörper nötig (gerechnet)"],
    ["Schütz -K1, Finder 22.34", f"{d(el['I_253'])} A, schaltet selten", "25 A je Kontakt", "trennt das Bett bei Not-Halt und Übertemperatur"],
    ["Leitung im Schrank bis -F9: 2,5 mm² H07V2-K", "bis 11,4 A", "19,8 A bei 55 °C im Schrank (Verlegeart B2, DIN VDE 0298-4)", "passt zu B16. 1,5 mm² PVC dürfte bei 40 °C nur 13,1 A führen (EN 60204-1). Hinter -F9 reichen 1,5 mm²"],
    ["Leitung zum Bett SiHF-J 3G1,5", f"{d(el['I_253'])} A", "bis 180 °C", f"{d(el['dU_3m_1_5mm2_V'],1)} V Abfall auf 3 m"],
    ["Feinsicherung -F9, FF 6,3 A", f"{d(el['I_253'])} A", "6,3 A, superflink", "schützt -K2 bei Kurzschluss: verträgt 525 A²s. Eine flinke 6,3-A-Sicherung lässt rund 53 A²s durch; Wert für FF anfordern. Schaltet nur bis 1,5 kA"],
    ["FI/LS -F1, B16, 30 mA, Typ A", "ganze Maschine 2,6 kW, 11,4 A", "16 A", "keine weiteren großen Verbraucher an derselben Haussicherung"]], [43, 34, 41, 56])

p("6  Teile und Preise", H)
z = [[x[0], x[1] + ("<br/>" + x[2] if x[2] else ""), f"{x[3]} {x[4]}", d(x[5], 2), d(x[3] * x[5], 2), link(x[8], x[7]) if x[8] else x[7] + (" (Schätzung)" if x[6] != B else "")] for x in p6]
z.append(["<b>Summe</b>", "", "", "", f"<b>{d(summe,2)}</b>", "€ brutto, ohne Versand"])
tab(["Kennz.", "Teil", "Menge", "Einzel €", "Gesamt €", "Quelle, Stand 23.12.2026"], z, [17, 76, 17, 16, 17, 31], summe=True)
p("-K1 und -F1 schützen auch den Rest der Maschine und stehen in der Einkaufsliste v24 nur einmal. Bestellt wurde nichts.")
p("<b>Anfragetext für die Matte:</b> Silikonheizmatte rund Ø 400 mm, 230 V, 850 W, ein Heizkreis, NTC 100k (B 3950) eingebaut, Klebefläche für Aluminium, drei Aussparungen Ø 18 mm für Stellschrauben nach Zeichnung, dauerhaft bis mindestens 150 °C, verstärkte Isolierung, Anschlusslitzen 500 mm. Bitte Prüfspannung, Ableitstrom und CE-Unterlagen nennen.")

p("7  Annahmen und was noch offen ist", H)
b("Angenommen sind: Dämmung 6 mm mit 0,045 W/mK, Übergang Platte zu PEI-Blech 400 W/m²K, Matte 1,5 mm dick, Thermoschalter 40 s träge. Die Rechnung liegt als heizmatte_rechnung.py bei.")
b("Im CAD fehlen noch: Bohrung M4 für -F7, Bügel für -F5, Schraube M5 für den Schutzleiter und die drei Aussparungen der Matte. Das zweite Halbleiterrelais entfällt dort.")
b("Zwei Zonen gehen später, falls der Rand doch zu kalt ist: Sondermatte, zweites -K2 und -F9. Der Ausgang HE1 ist frei, sofern Tom ihn nicht für den Kammerheizer nutzt.")
b("Die Leitungslängen (Bett 1,3 m, Thermoschalter 1,1 m) gelten für v24 mit geraden Seiten.")
p("<b>Prüfliste vor der ersten Inbetriebnahme (Elektrofachkraft):</b>")
for x in ("Sichtprüfung, Zugentlastung und Berührschutz aller 230-V-Teile.", "Schutzleiterwiderstand jedes Metallteils, Richtwert höchstens 0,3 Ω (Prüfliste 8 des Projekts).", "Isolationswiderstand, mindestens 1 MΩ, Matte kalt und warm.", "Schleifenwiderstand und Kurzschlussstrom an der Steckdose, Auslösezeit und Auslösestrom des FI.", "-F7 mit Heißluft auslösen: -K1 muss abfallen und aus bleiben.", "Bett auf 120 °C heizen: Temperatur von -K2 und der Leitungen messen, Ableitstrom messen."): b(x)
p("Weitere Quellen: " + link("https://vorschriften.bgn-branchenwissen.de/daten/dguv/3/5.htm", "DGUV Vorschrift 3, § 5") + ", " + link("https://www.forum-verlag.com/fachwissen/elektrosicherheit-und-elektrotechnik/pruefen-von-maschinen-nach-din-en-60204-1-vde-0113-1-uebergangsfrist-pruefprotokoll-und-grenzwerte", "Prüfungen nach DIN EN 60204-1") + ", " + link("https://www.gavazziautomation.com/de-be/produkt/RS1A23D25", "Datenblatt RS1A23D25 (EN 60947-4-3)") + ". Die Normtexte selbst lagen nicht vor, zitiert ist nach diesen Unterlagen.", BI)
def fuss(c, doc):
    c.setFont("L", 7.5); c.setFillColor(colors.HexColor(GR)); c.drawString(18 * mm, 10 * mm, "Heizmatte 230 V für v24 · Stand 23.12.2026 · Entwurf, vor Inbetriebnahme durch Elektrofachkraft prüfen"); c.drawRightString(192 * mm, 10 * mm, f"Seite {doc.page}")
SimpleDocTemplate(f"{ZIEL}/Auslegung_Heizmatte_230V.pdf", pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=15 * mm, bottomMargin=17 * mm, title="Heizmatte 230 V für v24: Auslegung", author="DTC (5X)").build(S, onFirstPage=fuss, onLaterPages=fuss)
