"""D5X-TC v12 - Gesamtzeichnung (Ansichten, Aussenmasse, Pruefprotokoll).   D5X_VAR=v12 python3 -m v12.sheets_total"""
import os, sys, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame12 as F, total12 as T, dwg12 as D, chamber12 as K, elec12 as E
from .dwg12 import view
from v5 import rend5 as R

TOT = 2; NR = "D5X-12-GES"
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v12  |  Gesamtbaugruppe", **k)
def f0(v): return f"{v:.0f}"
def blatt1(P, info):
    lo, hi = info["lo"], info["hi"]
    s = Sheet("Gesamtbaugruppe – Ansichten und Außenmaße", NR + "-01", "1 : 12,5", 1, TOT, "Stellung: Kopf in der Mitte, Bett eben; Baugruppen 1 … 5; Kammer Variante A (Seiten unten klar)")
    k = 0.08; zc = (lo[2] + hi[2]) / 2
    V = view(s, 78, 190, k, "front", (0, 0, zc), 640, (lo[2] - zc - 20, hi[2] - zc + 20), P, label="von vorn")
    V.dim((lo[0], lo[2]), (hi[0], lo[2]), -5, "h", text=f"{f0(hi[0] - lo[0])}"); V.dim((lo[0], lo[2]), (lo[0], hi[2]), -8, "v", text=f0(hi[2] - lo[2]))
    V.dim((-F.XF - 20, hi[2]), (F.XF + 20, hi[2]), 5, "h", text=f"Rahmen {f0(2 * F.XF + 40)}")
    V = view(s, 200, 190, k, "right", (0, (lo[1] + hi[1]) / 2, zc), 640, (lo[2] - zc - 20, hi[2] - zc + 20), P, label="von rechts")
    V.dim((lo[1], lo[2]), (hi[1], lo[2]), -8, "h", text=f"{f0(hi[1] - lo[1])} (Filamentbox bis Schaltschrank)"); V.dim((F.YFP - 20, hi[2]), (F.YBP + 20, hi[2]), 5, "h", text=f"Rahmen {f0(F.YBP - F.YFP + 40)}")
    for z, t in ((F.Z_CAST, "Boden"), (0, "Druckebene 0"), (F.Z_TOPP + F.T_TP, "OK Kopfplatte")): V.zlevel(z, lo[1], hi[1] + 40, f"{t} ({f0(z - F.Z_CAST)})", fs=3.3)
    V = view(s, 78, 62, 0.066, "top", (0, (lo[1] + hi[1]) / 2, 0), 640, 700, P); s.text(22, 108, "von oben, 1 : 15", 6.2, bold=True)
    V = view(s, 322, 160, 0.085, R.iso(-38, 20), (0, -80, zc), 900, 1100, P, label="Schrägbild von vorn links")
    s.note(150, 96, [f"Außenmaße über alles: {f0(hi[0] - lo[0])} breit x {f0(hi[1] - lo[1])} tief x {f0(hi[2] - lo[2])} hoch (Rollen bis Kopfplatte; Schraubenköpfe eingeschlossen).",
                     f"Rahmen allein: {f0(2 * F.XF + 40)} x {f0(F.YBP - F.YFP + 40)}; Filamentbox ragt {f0(F.YFP - 20 - lo[1])} vor die Rahmenfront, Schaltschrank {f0(hi[1] - F.YBP - 20)} hinter den Rahmen; Seiten ohne Anbauten.",
                     f"Teile im Modell: {info['n']} ({info['nb']} verschiedene Körper).  Druckfläche Ø 420 (Platte Ø 440) x 500 hoch, 8 Tools, Bett kippt ±30°, Bett bis 120 °C.",
                     "Koordinaten: Tür / Docks bei −y, z = 0 Druckebene, Türme C hinten (90°), A vorn links (210°), B vorn rechts (330°)."], "Daten", fs=3.6, lh=3.6)
    return s
def blatt2(P, info):
    s = Sheet("Gesamtbaugruppe – Prüfung und Änderungen", NR + "-02", "–", 2, TOT, "Durchdringungsprüfung: Boolesche Schnittmenge aller Teilepaare mit überlappenden Hüllquadern, Schwelle 0,5 mm³")
    rows = [(nm, sum(1 for p in P if p["bg"] == nm), fn) for (m, nm), fn in zip(T.BG, ("BG1_Rahmen_Tuerme", "BG2_Kopf_Wagen_Docks", "BG3_Filamentbox", "BG4a_Bett", "BG4b_Kammer_Variante_A (und _B)", "BG4c_Schaltschrank", "BG5_Kabel_Fuehler"))]
    s.table(14, 282, (70, 16, 80), rows, header=("Baugruppe", "Teile", "Dateien (PDF / STEP)"), fs=3.8, rh=5.0, align=("left", "right", "left"))
    chk = info.get("checks", [])
    s.table(200, 282, (58, 44, 96), chk, header=("Prüflauf", "Stellungen", "Ergebnis"), fs=3.6, rh=5.0, align=("left", "left", "left"))
    s.note(16, 222, ["BG 1 Rahmen: Bodenplatte mit neuem Bohrbild (Spindeln direkt vor den Türmen, Bodenlaschen, Kabelschlitz 28 x 20 unter dem Kabelschacht).",
                     "BG 2 Kopf: Gelenkebene 185 über der Düse (INDX 15 höher), Bolzensitz am Wagen 30°, CPAP-Kanäle und Schlauchhalter statt der Lüfterkanäle, Plattenfenster 40 x 28.",
                     "BG 3 Filamentbox: 4 Abteile x 2 Spulen mit Trennwänden, je Abteil Heizung 24 V / 100 W, Lüfter, Silikagel-Schublade, Feuchtefühler; 8 motorische Einzüge.",
                     "BG 4a Rundbett: Platte Ø 440 (Druckfläche Ø 420), 120 °C, 2 Heizzonen (400 + 800 W), Magnete in der Platte, Spindeln direkt vor den Türmen; Förderband und Teilefach entfallen.",
                     "BG 4b Kammer: Abluft und Kabel an der Rückwand, Seiten ohne Anbauten (Variante A unten klar, B gedämmt), Kameras K1 / K2 in Taschen hinter Glas, Display 13,3 Zoll oben mittig.",
                     "BG 4c Schaltschrank 400 x 960 x 150 an der Rückwand mit realen Geräten (3 Boards, Pi 5, INDX Link Board, 6 Netzteile, Schutz- und Schaltgeräte, Klemmen, Filterlüfter).",
                     "BG 5 (neu): Kabelschacht, Außenkanal, Haube, Eckkanal, Kanäle im Kopfraum, Kopfversorgung, Fühler, Not-Halt, Türkontakte, Beleuchtung."], "Änderungen v11 → v12", fs=3.6, lh=3.6)
    s.note(16, 172, ["Gegenüber den zuerst gelieferten v12-Einzelständen geändert (in diesem Satz enthalten): BG 3 Kabelverschraubungen 28 weiter hinten (münden in den Kabelraum des Füllfelds);",
                     "BG 4b obere Wanddurchführung, Durchbrüche zum Eckkanal, Bohrungen für Einnietmuttern, Bohrung Not-Halt, Deckenöffnungen; BG 4c Ausschnitt im Schrankdach; BG 1 Kabelschlitz.",
                     "Stand 01.12.: Kreuzgelenke mit Kugellagern an Kopf, Wagen und Bett (statt Magnetkugel- und Winkelgelenken); Gelenkplatte und Kopfträger aus CFK; Bett bis 30° (Spindel 316, neue Schlitten);",
                     "Riemen AT3-10 Stahlcord auf 22 Zähnen, Motoren NEMA 17 60 mm, Umlenkrollen 15 tiefer. Bauhöhe unverändert."], "Nachträge", fs=3.6, lh=3.6)
    s.note(16, 150, ["Gewollte Eingriffe, die die Prüfung meldet: Kugelgewindemutter / Spindel, Gewindestift im Spannschlitten, Schraubengewinde in Kernlöchern.",
                     "Kopfversorgung (Nabelschnur) und Bett-Wellschlauch sind nur in der Grundstellung modelliert; ihr Verhalten beim Verfahren und Kippen ist nicht geprüft.",
                     "Die Schlauchstudie der 8 Filamentschläuche (Stand v10) ist für den um 15 mm tieferen Kopf und das Rundbett nicht wiederholt.",
                     "Annahmen (am Datenblatt / Teil prüfen): Außenmaß Display 331 x 202 x 15, INDX Link Board 60 x 40, Halbleiterrelais, PTC-Heizer von Kammer und Filamentbox, Not-Halt-Einbautiefe,",
                     "LED-Leisten für 85 °C; Bondtech INDX nach Referenz-STEP 1.19. Zusatz-Controller A6 für die drei Motorfühler ist im Schaltschrank noch nicht platziert.",
                     "Kamerabild und KI-Fehlererkennung bei gekipptem Bett / Kopf sind nicht erprobt. Federstahlbleche Ø 440: kein Serienmaß, siehe Bauteilliste (Blatt Bettbeläge).",
                     "STEP-Dateien sind mit OpenCascade geschrieben; der Import in SolidCraft ist nicht geprüft."], "Hinweise und offene Punkte", fs=3.6, lh=3.6)
    return s
SHEETS = [blatt1, blatt2]
if __name__ == "__main__":
    P = T.build(); lo, hi = T.bbox(P); info = dict(lo=lo, hi=hi, n=len(P), nb=len({p["mkey"] for p in P}))
    fj = os.path.join(F.OUT, "checks_v12.json")
    if os.path.exists(fj): info["checks"] = [tuple(r) for r in json.load(open(fj))]
    sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(range(1, TOT + 1)); fn = os.path.join(F.OUT, "D5X-TC_v12_Gesamtzeichnung.pdf" if len(sel) == TOT else "ges_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, info).save(pdf, os.path.join(F.OUT, f"ges_blatt{i}.png")); print("Blatt", i)
    print(fn)
