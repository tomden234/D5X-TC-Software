"""D5X-TC Konzept v11 - Rendering: Spulen oben nach Art eines Bambu AMS, nach den Skizzen des Nutzers vom 30.11.
D5X_VAR=v11 (Stand 09:50): gerade Front ueber die ganze Breite, EINE Einheit mit allen 8 Spulen in einer Reihe.
D5X_VAR=v10 (Stand 09:27): 3 Einheiten (links 2, vorn ueber der Tuer 4, rechts 2) an Front und schraegen Seiten.
Jede Einheit: Wanne, klarer Klappdeckel, Spulen auf je 2 Rollen, Einzug je Spule zur Kammerseite, Heizmodul (PTC + Luefter).
Basis ist das CAD-Modell v10; die hohen Trockenboxen und die Schlauchfuehrung von v10 werden entfernt.  Nur Darstellung, nichts nachgerechnet.
D5X_VAR=v10 python3 -m v7.render11"""
import os, sys
import numpy as np
from . import machine7 as P, cad7
from . import sheets7 as S7
from v5 import rend5
Z0, HT, HL = 825.0, 110.0, 235.0           # Unterkante, Wannenhoehe, Gesamthoehe mit Deckel
SR, SW, PT = 100.0, 67.0, 92.0             # Spule Radius / Breite, Teilung
ZS = Z0 + 125.0                            # Spulenmitte (liegt auf Rollen)
FEED_F, FEED_S = 60.0, 30.0                # Tiefe der Einzugszone innen: vorn / seitlich
TUB, LID = "#3A3D42", "#BFD9EA"
def unit(add, name, c, t, n, length, e_out, feed, als, tools, cols, spools):
    """Einheit an einer Wand: c = Punkt auf der Wand-Innenflaeche (Laengsmitte), t entlang, n nach aussen; e_out = Spulenmitte vor der Innenflaeche."""
    d_in, d_out = e_out - SR - feed, e_out + SR + 20.0; dep = d_out - d_in; m = c + n * (d_in + d_out) / 2
    add(f"{name}_Wanne", "box", cad7.obox(m, t, n, length, dep, Z0, Z0 + HT).cut(cad7.obox(m, t, n, length - 8, dep - 8, Z0 + 4, Z0 + HT + 5)), TUB)
    add(f"{name}_Deckel_klar", "box_tuer", cad7.obox(m, t, n, length, dep, Z0 + HT, Z0 + HL).cut(cad7.obox(m, t, n, length - 6, dep - 6, Z0 + HT - 5, Z0 + HL - 3)), LID, 0.3)
    add(f"{name}_Heizmodul_PTC_Luefter", "box", cad7.obox(c + n * (d_out - 26), t, n, min(length - 60, 520), 36, Z0 + 6, Z0 + 44), "heat")
    add(f"{name}_Abluftklappe", "box", cad7.obox(c + n * (d_out - 14) + t * (length / 2 - 34), t, n, 36, 20, Z0 + HL - 8, Z0 + HL + 6), "motor")
    for al, k, col in zip(als, tools, cols):
        cs = c + t * al + n * e_out
        a = np.array([*(cs - t * SW / 2), ZS]); b = np.array([*(cs + t * SW / 2), ZS])
        add(f"{name}_Spule_T{k+1}", "spule", cad7.cyl(a, b, SR).cut(cad7.cyl(a - (b - a) * 0.1, b + (b - a) * 0.1, 26.0)), col)
        for sg in (-1, 1):
            r0 = cs + n * sg * 62.0; add(f"{name}_Rolle_T{k+1}_{'ia'[sg > 0]}", "box", cad7.cyl((*(r0 - t * 36), Z0 + 22.0), (*(r0 + t * 36), Z0 + 22.0), 9.0), "steel")
        f = cs - n * (SR + feed / 2)
        add(f"{name}_Einzug_T{k+1}", "halter", cad7.obox(f, t, n, 34, feed - 8, Z0 + 30, Z0 + 78), "hold")
        spools[k] = np.array([f[0], f[1], Z0])
def build():
    parts, info = cad7.build("ref")
    drop = ("box", "box_tuer", "spule", "spule_res", "tube", "tube_aktiv", "tube_fest", "halter")
    parts = [p for p in parts if p["grp"] not in drop and p["name"] not in ("Ring_vorn_links_1000", "Ring_vorn_rechts_1000")]     # der Ring z 1000 an den schraegen Seiten muesste versetzt werden
    def add(name, grp, shape, col, alpha=1.0): parts.append(dict(name=name, grp=grp, shape=shape, col=cad7.COL.get(col, col), alpha=alpha))
    spools = {}; B_, O_ = cad7.COL["spool"], cad7.COL["spool2"]
    y_in = P.Y_ROW - 22.0                                            # Innenkante der vorderen Einheit, knapp vor der Dockreihe
    if P.V11: unit(add, "AMS", np.array([0.0, y_in]), np.array([1.0, 0.0]), np.array([0.0, -1.0]), P.AMS11[0], FEED_F + SR, FEED_F, tuple((k - 3.5) * PT for k in range(8)), tuple(range(8)), (B_,) * 4 + (O_,) * 4, spools)
    else: unit(add, "AMS_vorn", np.array([0.0, y_in]), np.array([1.0, 0.0]), np.array([0.0, -1.0]), 420.0, FEED_F + SR, FEED_F, (-1.5 * PT, -0.5 * PT, 0.5 * PT, 1.5 * PT), (2, 3, 4, 5), (B_, B_, O_, O_), spools)
    for side, fi, ia, ib, tools, col in (() if P.V11 else (("links", 3, 3, 2, (0, 1), B_), ("rechts", 5, 4, 5, (7, 6), O_))):
        a, b = P.HI[ia], P.HI[ib]; t = (b - a) / np.linalg.norm(b - a); n = P.U(P.FACES[fi][0])
        unit(add, f"AMS_{side}", a + t * 95.0, t, n, 190.0, 85.0, FEED_S, (-44.0, 44.0), tools, (col, col), spools)
    d = np.array([0.0, -0.643, 0.766])                               # Richtung am Ende des Fuehrungsbogens (nach vorn oben)
    for k in range(P.N_TOOLS):
        x = P.xk(cad7.slot_of(k)); O = spools[k]; up = np.array([O[0], O[1], Z0 + 40.0])
        if k == info["tool"]:
            B = np.array([info["tcp7"][0], info["tcp7"][1] - 52.6, info["tcp7"][2] + 199.6])
            pts = [B, B + d * 60, np.array([-15.0, -200.0, 560.0]), np.array([(x + O[0]) / 2, -335.0, 750.0]), np.array([O[0], O[1], Z0 - 30]), up]; r = 60.0
        else:
            B = np.array([x, P.Y_ROW - 52.6, P.Z_TIP + 199.6])
            pts = [B, B + d * 40, np.array([0.35 * x + 0.65 * O[0], 0.35 * (B[1] - 26) + 0.65 * O[1], Z0 - 38.0]), np.array([O[0], O[1], Z0 - 6]), up]; r = 32.0
        F = cad7.fillet3(pts, r)
        add(f"Schlauch_T{k+1}", "tube", cad7.tube(F[::2] + [F[-1]], 2.5), cad7.TCOL[k])
    return parts
def main():
    S7.TITLE = ("D5X-TC Konzept v11  |  gerade Front, eine beheizte Spuleneinheit oben mit 8 Spulen in einer Reihe" if P.V11 else "D5X-TC Konzept v11  |  3 beheizte Spuleneinheiten oben (wie AMS): 2 links, 4 über der Tür, 2 rechts"); S7.VAR = "v11 (Konzept)"; S7.NS = 1
    parts = build()
    s = S7.Sheet("Rendering Spulen oben", "D5X-710", "–", 1, "nach deiner Skizze – nur Anordnung, noch nichts nachgerechnet")
    k = 1 / 9.5
    v = S7.View4(s, (16 + 880 * k, 30 + 700 * k), k, rend5.iso(-32.0, 22.0), "Von vorn links", (16, 282)); v.render(parts, (-880, 880, -700, 1700), None)
    NOP = lambda p: p["grp"] not in ("paneel", "tuer")
    k2 = 1 / 6.0
    f = S7.View4(s, (218 + 580 * k2, 124 - 420 * k2), k2, "front", "Von vorn, oberer Teil (Türen ausgeblendet)", (218, 282)); f.render(parts, (-580, 580, 420, 1290), NOP)
    f.leader((230, 0, Z0 + HL - 20), 22, 26, "klarer Klappdeckel, gedichtet", 4.2); f.leader((-300, 0, Z0 + 26), -40, -20, "Wanne mit Rollen,\nHeizmodul hinten", 4.2)
    if P.V11: f.dim((-P.AMS11[0] / 2, 0, Z0 + HL + 30), (P.AMS11[0] / 2, 0, Z0 + HL + 30), 3, "h", text=f"{P.AMS11[0]:.0f}")
    t = S7.View4(s, (218 + 580 * k2, 42 + 680 * k2), k2, "top", "Von oben, Frontbereich (ohne Haube)", (196, 39)); t.render(parts, (-580, 580, -680, -160), lambda p: NOP(p) and p["grp"] not in ("haube",) and not p["name"].startswith(("Deckel", "Kopfplatte", "Kammerdecke", "Kopfring", "Blende")), clip=1200.0)
    t.leader((-300, P.Y_ROW - 52, 1100), -62, 10, "Einzug je Spule,\nSchlauch direkt ins Tool", 4.2, color="#2F5FB3"); t.leader((230, P.Y_ROW - 22 - 262, 1100), 24, -11, "Heizmodul\n(PTC + Lüfter)", 4.2, color="#A03030")
    if P.V11: t.dim((P.HI[3][0], P.Y_F, 1100), (P.HI[4][0], P.Y_F, 1100), 26, "h", text=f"Front innen {P.HI[4][0]-P.HI[3][0]:.0f}")
    fn = os.path.join(cad7.OUT, "D5X-TC_v11_Konzept_Rendering.png"); s.fig.savefig(fn, dpi=190); print(fn)
if __name__ == "__main__": main()
