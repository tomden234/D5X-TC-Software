"""D5X-TC v11 - Gesamtbaugruppe: alle Baugruppen in einer Stellung, Gesamt-STEP, Aussenmasse, Gesamtstueckliste.   D5X_VAR=v11 python3 -m v11.total11 [--step] [--xlsx]"""
import os, sys, importlib
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
from . import frame11 as F
BG = (("frame", "BG1 Rahmen und Tuerme"), ("head", "BG2 Kopf, Wagen, Docks"), ("spool", "BG3 Spuleneinheit"), ("bed", "BG4a Bett"), ("chamber", "BG4b Kammer"), ("elec", "BG4c E-Box, Abluft, Heizung"))
def build(pose="ref"):
    P = []
    for m, nm in BG:
        mod = importlib.import_module("v11." + m + "11"); A = mod.build(pose) if m in ("head", "bed") else mod.build()
        for p in A.parts: p["bg"] = nm; p["grp0"] = p["grp"]; p["grp"] = nm.split(" ")[0] + " " + p["grp"]
        P += A.parts
    return P
def bbox(P, flt=None):
    b = np.array([[c.xmin, c.ymin, c.zmin, c.xmax, c.ymax, c.zmax] for c in (p["shape"].BoundingBox() for p in P if flt is None or flt(p))])
    return b[:, :3].min(0), b[:, 3:].max(0)
def bom_all(P):
    rows = []
    for m, nm in BG:
        for i, (k, v) in enumerate(F.bom([p for p in P if p["bg"] == nm])): rows.append((nm, i + 1, len(v), k[0], k[1] or "", k[2] or "", k[3] or "", k[4] or ""))
    return rows
if __name__ == "__main__":
    P = build(); lo, hi = bbox(P); print(len(P), "Teile,", len({p["mkey"] for p in P}), "Koerper; aussen", np.round(lo, 1), np.round(hi, 1), "->", np.round(hi - lo, 1))
    lo2, hi2 = bbox(P, lambda p: "Scheibe_" not in p["name"]); print("Kopfplatte OK", F.Z_TOPP + F.T_TP, "Boden", F.Z_CAST)
    for m, nm in BG: print(f"{sum(1 for p in P if p['bg'] == nm):5d}  {nm}")
    if "--step" in sys.argv:
        fn = os.path.join(F.OUT, "D5X-TC_v11_Gesamt.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v11_Gesamt") / 1e6, 1), "MB")
    if "--xlsx" in sys.argv:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        wb = Workbook(); ws = wb.active; ws.title = "Stueckliste v11"; hd = ("Baugruppe", "Pos.", "Stueck", "Benennung", "Norm / Bestell-Nr.", "Mass / Hinweis", "Werkstoff", "CAD-Quelle")
        ws.append(hd); rows = bom_all(P)
        for r in rows: ws.append(r)
        n = len(rows) + 1; ws.append(("Summe Einzelteile", None, f"=SUM(C2:C{n})"))
        ar = Font(name="Arial", size=10)
        for row in ws.iter_rows():
            for c in row: c.font = ar; c.alignment = Alignment(vertical="top", wrap_text=c.column in (4, 5, 6, 7))
        for c in ws[1]: c.font = Font(name="Arial", size=10, bold=True); c.fill = PatternFill("solid", fgColor="D9E1F2")
        for c in ws[n + 1]: c.font = Font(name="Arial", size=10, bold=True)
        for col, w in zip("ABCDEFGH", (30, 6, 8, 62, 38, 44, 40, 34)): ws.column_dimensions[col].width = w
        ws.freeze_panes = "A2"; ws.auto_filter.ref = f"A1:H{n}"
        w2 = wb.create_sheet("Hinweise")
        for t in ("Stueckliste aus dem CAD-Modell v11 (Stand 30.11.2026), je Baugruppe wie in den Zeichnungssaetzen.",
                  "CAD-Quelle 'Huellkoerper (Platzreservierung)': Typ noch offen, wird mit der Elektroplanung festgelegt.",
                  "Bezugsquellen, Teilenummern und Preise sind hier nicht enthalten (folgt mit der Einkaufsliste).",
                  "Summe Einzelteile = Formel ueber Spalte C."): w2.append((t,))
        for row in w2.iter_rows():
            for c in row: c.font = ar
        w2.column_dimensions["A"].width = 120
        fn = os.path.join(F.OUT, "D5X-TC_v11_Stueckliste.xlsx"); wb.save(fn); print(fn, len(rows), "Zeilen")
