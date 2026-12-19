"""D5X-TC v11 - Gesamtzeichnung (Ansichten, Aussenmasse, Pruefprotokoll).   D5X_VAR=v11 python3 -m v11.sheets_total"""
import os, sys, json
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame11 as F, total11 as T, dwg11 as D, chamber11 as K, elec11 as E
from .dwg11 import view
from v5 import rend5 as R

TOT = 2; NR = "D5X-11-GES"
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v11  |  Gesamtbaugruppe", **k)
def f0(v): return f"{v:.0f}"
def blatt1(P, info):
    lo, hi = info["lo"], info["hi"]
    s = Sheet("Gesamtbaugruppe – Ansichten und Außenmaße", NR + "-01", "1 : 12,5", 1, TOT, "Stellung: Kopf in der Mitte, Bett eben; alle Baugruppen 1 … 4c")
    k = 0.08; zc = (lo[2] + hi[2]) / 2
    V = view(s, 78, 190, k, "front", (0, 0, zc), 640, (lo[2] - zc - 20, hi[2] - zc + 20), P, label="von vorn")
    V.dim((lo[0], lo[2]), (hi[0], lo[2]), -5, "h", text=f"{f0(hi[0] - lo[0])} (über Filter und E-Box)"); V.dim((lo[0], lo[2]), (lo[0], hi[2]), -8, "v", text=f0(hi[2] - lo[2]))
    V.dim((-F.XF - 20, hi[2]), (F.XF + 20, hi[2]), 5, "h", text=f"Rahmen {f0(2 * F.XF + 40)}")
    V = view(s, 200, 190, k, "right", (0, (lo[1] + hi[1]) / 2, zc), 640, (lo[2] - zc - 20, hi[2] - zc + 20), P, label="von rechts")
    V.dim((lo[1], lo[2]), (hi[1], lo[2]), -8, "h", text=f"{f0(hi[1] - lo[1])} (mit Spuleneinheit)"); V.dim((F.YFP - 20, hi[2]), (F.YBP + 20, hi[2]), 5, "h", text=f"Rahmen {f0(F.YBP - F.YFP + 40)}")
    for z, t in ((F.Z_CAST, "Boden"), (0, "Druckebene 0"), (F.Z_TOPP + F.T_TP, "OK Kopfplatte")): V.zlevel(z, lo[1], hi[1] + 40, f"{t} ({f0(z - F.Z_CAST)})", fs=3.3)
    V = view(s, 78, 60, k, "top", (0, (lo[1] + hi[1]) / 2, 0), 640, 620, P); s.text(22, 104, "von oben", 6.2, bold=True)
    V = view(s, 322, 160, 0.085, R.iso(-38, 20), (0, -80, zc), 900, 1100, P, label="Schrägbild von vorn links")
    s.note(150, 96, [f"Außenmaße über alles: {f0(hi[0] - lo[0])} breit x {f0(hi[1] - lo[1])} tief x {f0(hi[2] - lo[2])} hoch (Rollen bis Kopfplatte; Schraubenköpfe eingeschlossen).",
                     f"Rahmen allein: {f0(2 * F.XF + 40)} x {f0(F.YBP - F.YFP + 40)}; Spuleneinheit ragt {f0(F.YFP - 20 - lo[1])} vor die Rahmenfront; Tür und Klappe schwenken nach links aus.",
                     f"Teile im Modell: {info['n']} ({info['nb']} verschiedene Körper).  Druckraum 254 x 235 x 500, 8 Tools, Bett kippt ±15°.",
                     "Koordinaten: Tür / Docks bei −y, z = 0 Druckebene, Türme C hinten (90°), A vorn links (210°), B vorn rechts (330°)."], "Daten", fs=3.6, lh=3.6)
    return s
def blatt2(P, info):
    s = Sheet("Gesamtbaugruppe – Prüfung und Änderungen", NR + "-02", "–", 2, TOT, "Durchdringungsprüfung: Boolesche Schnittmenge aller Teilepaare mit überlappenden Hüllquadern, Schwelle 0,5 mm³")
    rows = [(nm, sum(1 for p in P if p["bg"] == nm), fn) for (m, nm), fn in zip(T.BG, ("BG1_Rahmen_Tuerme", "BG2_Kopf_Wagen_Docks", "BG3_Spuleneinheit", "BG4a_Bett", "BG4b_Kammer_Tueren", "BG4c_EBox_Filter_Heizung"))]
    s.table(14, 282, (70, 16, 80), rows, header=("Baugruppe", "Teile", "Dateien (PDF / STEP)"), fs=3.8, rh=5.0, align=("left", "right", "left"))
    chk = info.get("checks", [])
    s.table(200, 282, (58, 44, 96), chk, header=("Prüflauf", "Stellungen", "Ergebnis"), fs=3.6, rh=5.0, align=("left", "left", "left"))
    s.note(16, 232, ["BG 1 Bodenplatte Stand C: zusätzlich je Bettantrieb Ø 14, 4 x M5 (Lochkreis 42), 4 x M4 (42 x 42) und 14 x Gewinde M4 für die Bodenlaschen der Innenbleche.",
                     "BG 1 Turmanker C: langer Schenkel 59 (bündig mit der Ringaußenfläche).",
                     "BG 3 Spuleneinheit: Abluftöffnung und Abluftklappe an der rechten Seitenwand 50 weiter vorn (frei vom Füllfeld der Kammerwand).",
                     "BG 4a Bettschlitten: Fase 9 x 8,5 an der Mutternkonsole (3 mm Luft zum Innenblech an Turm A / B)."], "Änderungen gegenüber den zuerst gelieferten Einzelständen (in diesem Satz enthalten)", fs=3.6, lh=3.6)
    s.note(16, 196, ["Gewollte Eingriffe, die die Prüfung meldet: Kugelgewindemutter / Spindel, Gelenkauge / Kugelpfanne, Kugelzapfengewinde im Bettstern, Schraubengewinde in Kernlöchern.",
                     "Nicht geprüft / nicht modelliert: Kabel, CPAP-Schlauch, Filament-Schläuche (eigene Schlauchstudie), Kabelverschraubungen, Befestigung der Kammerheizer.",
                     "Annahmen: BIQU x FOXLT Infinity Bed nur als Hüllkörper 377 x 333 x 91 (nicht vermessen), Lochbild am Bettstern als Langlöcher; Bondtech INDX nach Referenz-STEP 1.19",
                     "(Lochbild am Kopf und Docklage daran abgenommen – am realen Teil prüfen); elektrische Geräte, Filter, Heizer, Gebläse als Platzreservierung.",
                     "Schlauchstudie v11 (Länge 1075, Stützdraht): aufrecht 108 Stellungen ohne Arm-Kontakt, 2 Turm-Kontakte; gekippt 432: 2 Arm-, 37 Turm-Kontakte, 12 mit geparktem Tool;",
                     "Biegeradius < 25 mm in 45 Stellungen. Halterteilung 92 → 70 / 50 ändert daran praktisch nichts (Turm-Kontakte 41 / 41) – Teilung 92 bleibt. Stand wie v10.",
                     "STEP-Dateien sind mit OpenCascade geschrieben und rückgelesen; der Import in SolidCraft ist nicht geprüft."], "Hinweise und offene Punkte", fs=3.6, lh=3.6)
    return s
SHEETS = [blatt1, blatt2]
if __name__ == "__main__":
    P = T.build(); lo, hi = T.bbox(P); info = dict(lo=lo, hi=hi, n=len(P), nb=len({p["mkey"] for p in P}))
    fj = os.path.join(F.OUT, "checks_v11.json")
    if os.path.exists(fj): info["checks"] = [tuple(r) for r in json.load(open(fj))]
    sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(range(1, TOT + 1)); fn = os.path.join(F.OUT, "D5X-TC_v11_Gesamtzeichnung.pdf" if len(sel) == TOT else "ges_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, info).save(pdf, os.path.join(F.OUT, f"ges_blatt{i}.png")); print("Blatt", i)
    print(fn)
