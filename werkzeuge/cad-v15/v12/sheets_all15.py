"""D5X-TC v15 - Zeichnungssatz blattweise rendern (je Blatt ein PDF) und zusammenfuegen.   python3 -m v12.sheets_all15 [Blattnummern ...] | merge"""
import os, sys
from matplotlib.backends.backend_pdf import PdfPages
from . import sheets_15 as S, sheets_15_b as SB, frame12 as F
OUT = F.OUT; B = [S.blatt1, S.blatt2, S.blatt3, S.blatt4, S.blatt5, S.blatt6, S.blatt7, S.blatt8, SB.blatt9, SB.blatt10, SB.blatt11, SB.blatt12, SB.blatt13, SB.blatt14, SB.blatt15, SB.blatt16]
def merge():
    from pypdf import PdfWriter
    w = PdfWriter(); fehlt = []
    for i in range(1, 17):
        fn = os.path.join(OUT, f"v15_blatt{i}.pdf")
        if os.path.exists(fn): w.append(fn)
        else: fehlt.append(i)
    fn = os.path.join(OUT, "D5X-TC_v15_Zeichnungen.pdf"); w.write(fn); print(fn, len(w.pages), "Blatt", "fehlt:" if fehlt else "", fehlt or "")
if __name__ == "__main__":
    if sys.argv[1:] == ["merge"]: merge()
    else:
        j = S.J(); P = S.teile()
        for i in [int(a) for a in sys.argv[1:]]:
            try:
                with PdfPages(os.path.join(OUT, f"v15_blatt{i}.pdf")) as pdf: B[i - 1](P, j).save(pdf, os.path.join(OUT, f"v15_blatt{i}.png"))
                print("Blatt", i, flush=True)
            except Exception as e:
                import traceback; traceback.print_exc(); print("FEHLER Blatt", i, e, flush=True)
