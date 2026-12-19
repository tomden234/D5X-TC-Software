"""D5X-TC Entwurf v13b - Delta: EIN Riemenspanner je Turm fuer beide Riemen (NUR Entwurf / Machbarkeit, aendert frame12 nicht).
   D5X_VAR=v12 python3 -m v12.rev13b_delta [--step]      Rahmen BG1 mit Spannwaage -> Teileliste / STEP
   D5X_VAR=v12 python3 -m v12.rev13b_delta rechnung      Kraefte, Spannung je Umdrehung -> out/rev13b_delta.json
Prinzip (Turm lokal, z ab Z_IDLER; hinter und neben dem Turm ist kein Platz - Kammerwand / Seitenscheiben):
 - Die beiden Spannschlitten (v12, unveraendert) haengen an Zugstangen M5 (statt Gewindestift M5 x 35), die durch die Bruecke des Spannbocks nach unten gehen.
 - Darunter liegt die Spannwaage (Alu 8 / 16, U-Form, offen zum Turm): Seitenholme zu den Zugstangen, vorderer Holm vor den Schienen.
   Sie haengt mit einem Bolzen D 5 in Richtung y am Spannwagen und kann um diesen Bolzen kippen -> beide Riemen bekommen dieselbe Kraft (Waage).
 - Der Spannwagen laeuft auf zwei Fuehrungswagen MGN15H auf den vorhandenen Turmschienen (Totbereich zwischen Bettschlitten und Delta-Wagen)
   und nimmt das Kippmoment der Waage um x auf.  EINE Druckschraube M6 (Spannschraube) im Gegenhalter oben drueckt ihn nach unten = beide Riemen spannen.
 - Nach dem Spannen werden die Kontermuttern M5 (wie v12) unter der Bruecke von Hand angelegt und angezogen: danach haelt jeder Schlitten so steif wie in v12;
   die Waage traegt nur noch die Grundspannung.
 - Aenderung an Kaufteilen: Schienentraeger 2 x Gewinde M5 zusaetzlich (zwischen den Schienen); je Turm 2 Fuehrungswagen MGN15H mehr auf den Schienen."""
import math, os, sys, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from . import frame12 as F, norm12 as N
from .norm12 import box, cyl, cut, fuse
from .frame12 import OUT, tw, tower_frame, EZ
ZI = F.Z_IDLER
X_ROD = F.PUL_X                      # Zugstangen bei x +-66, y 0
Z_W = (-86.0, -78.0)                 # Seitenholme der Waage, 8 dick
Y_W = (44.5, 51.5)                   # vorderer Holm der Waage (vor dem Spannwagen)
Z_WF = (-90.0, -74.0)                # vorderer Holm 16 hoch
X_OUT, X_IN = 74.0, 58.0             # Seitenholme
Z_PIN = -82.0                        # Bolzen D 5 in y-Richtung
Z_BLK = -72.0                        # Mitte der Fuehrungswagen MGN15H (Turm lokal, ab ZI)
Z_SW = (-94.0, -48.0)                # Spannwagen
Y_SW = (36.0, 44.0)
Y_SCR = 40.0                         # Spannschraube bei (0, 40)
Z_GH = (-42.0, -28.0)                # Gegenhalter
GH_SCR = ((-10.0, -35.0), (10.0, -35.0))       # M5 in den Schienentraeger (x, z)
KS = {"M5": (11.0, 4.8), "M6": (12.5, 5.5)}     # Kugelscheibe + Kegelpfanne DIN 6319 C + D: Aussen-D, Hoehe zusammen (Naeherung)
_c = {}
def waage():
    """Spannwaage (Turm lokal): U offen zum Turm - Seitenholme 16 x 8 von y -9 bis zum vorderen Holm, vorderer Holm 7 x 16 (y 44,5 ... 51,5);
    D 6 fuer die Zugstangen, D 5,1 in y fuer den Bolzen."""
    if "w" not in _c:
        w = None
        for s in (-1, 1):
            leg = box(min(s * X_IN, s * X_OUT), max(s * X_IN, s * X_OUT), -9.0, Y_W[1], Z_W[0], Z_W[1]); w = leg if w is None else w.fuse(leg)
        w = w.fuse(box(-X_OUT, X_OUT, Y_W[0], Y_W[1], Z_WF[0], Z_WF[1])).clean()
        try: w = cq.Workplane("XY").add(w).edges("|Z").fillet(3.0).val()
        except Exception: pass
        for s in (-1, 1): w = w.cut(cyl((s * X_ROD, 0, Z_W[0] - 1), (s * X_ROD, 0, Z_W[1] + 1), 3.0))
        _c["w"] = w.cut(cyl((0, Y_W[0] - 1, Z_PIN), (0, Y_W[1] + 1, Z_PIN), 2.55)).clean()
    return _c["w"]
def spannwagen():
    """Spannwagen (6082): Platte 82 x 8 x 46 auf zwei MGN15H (je 4 x M3), vorne unten Lasche fuer den Bolzen (Waage dazwischen); Druckflaeche oben bei (0, 40)."""
    if "s" not in _c:
        p = box(-41, 41, Y_SW[0], Y_SW[1], Z_SW[0], Z_SW[1])
        p = p.fuse(box(-6, 6, Y_SW[1], 56.0, Z_SW[0], Z_SW[0] + 4.0)).fuse(box(-6, 6, 52.0, 56.0, Z_SW[0], Z_WF[1]))
        p = p.cut(box(-7, 7, Y_SW[1] - 0.01, 52.0, Z_WF[0] - 0.5, Z_WF[1] + 0.5).cut(box(-50, 50, 0, 60, -200, Z_SW[0] + 4.0)))      # Platz fuer den Holm der Waage
        p = p.cut(cyl((0, Y_SW[0] - 1, Z_PIN), (0, 57, Z_PIN), 2.5))
        for sx in (-1, 1):
            for dx in (-12.5, 12.5):
                for dz in (-12.5, 12.5): p = p.cut(cyl((sx * F.RAIL_X + dx, Y_SW[0] - 1, Z_BLK + dz), (sx * F.RAIL_X + dx, Y_SW[1] + 1, Z_BLK + dz), 1.7))
        _c["s"] = p.clean()
    return _c["s"]
def gegenhalter():
    """Gegenhalter oben (6082): Block 30 x 28 x 14 zwischen den Schienen, 2 x M5 in den Schienentraeger, Gewinde M6 senkrecht bei (0, 40) fuer die Spannschraube."""
    if "g" not in _c:
        g = box(-15, 15, 20, 48, Z_GH[0], Z_GH[1]).cut(cyl((0, Y_SCR, Z_GH[0] - 1), (0, Y_SCR, Z_GH[1] + 1), 2.5))
        for x, z in GH_SCR: g = cut(g, cyl((x, 19, z), (x, 49, z), 2.75), cyl((x, 38, z), (x, 49, z), 4.75))
        _c["g"] = g.clean()
    return _c["g"]
def ksp(size):
    D, h = KS[size]; d = {"M5": 5.3, "M6": 6.4}[size]; return cyl((0, 0, 0), (0, 0, h), D / 2).cut(cyl((0, 0, -1), (0, 0, h + 1), d / 2))
def parts(n):
    return [(f"Spannwaage_{n}", waage(), "cnc", f"Spannwaage Turm {n} (gleicht beide Riemen aus)", "", "EN AW-6082 T6, gefraest", "148 x 60,5 x 16; 2 x D 6, D 5,1 H8 quer"),
            (f"Spannwagen_{n}", spannwagen(), "cncr", f"Spannwagen Turm {n} (auf 2 x MGN15H)", "", "EN AW-6082 T6, gefraest", "82 x 20 x 46; 8 x D 3,4; D 5 H7 quer"),
            (f"Gegenhalter_{n}", gegenhalter(), "cnc", f"Gegenhalter Turm {n}", "", "EN AW-6082 T6, gefraest", "30 x 28 x 14; M6 senkrecht; 2 x D 5,5 mit Senkung D 9,5 x 10")]
def build(base=None):
    """Rahmen BG1 (frame12) mit Spannwaage: Gewindestifte M5 x 35 entfallen, Schienentraeger mit 2 x M5 zusaetzlich."""
    A = base or F.build()
    A.parts = [p for p in A.parts if not p["name"].startswith(("Spannbolzen_",))]
    car = None
    for p in list(A.parts):
        if p["name"].startswith("Schienentraeger_"):
            if car is None:
                car = p["mbase"]
                for x, z in GH_SCR: car = car.cut(cyl((x, 10, ZI + z), (x, 22, ZI + z), 2.1))           # Kernloch M5 (Gewinde M5 x 8 durch)
            p["mbase"] = car; p["shape"] = car.moved(N.loc(p["mR"], p["mt"])); p["dim"] += "; + 2 x M5 fuer den Gegenhalter (v13b)"
    for n in F.TOW:
        R, t = tower_frame(n); t0 = t + EZ * ZI; L = lambda q: tw(n, (q[0], q[1], ZI + q[2])); ey = R[:, 1]; ex = R[:, 0]
        for nm, sh, col, bz, nrm, mat, dim in parts(n): A.add(nm, "Antrieb", sh, R, t0, col=col, key=nm.split("_")[0], bez=bz, norm=nrm, mat=mat, dim=dim)
        for s in (-1, 1):
            sd = "12"[s > 0]
            A.add(f"Fuehrungswagen_Spanner_{n}{sd}", "Antrieb", N.block(), R, L((s * F.RAIL_X, 20.0, Z_BLK)), col="rail", key="blkS", bez="Fuehrungswagen MGN15H (Spannwagen)", norm="HIWIN MGN15HZ0HM", mat="Stahl gehaertet", src="Hersteller-STEP")
            for dx in (-12.5, 12.5):
                for dz in (-12.5, 12.5): A.screw(f"Schraube_Spannwagen_{n}{sd}_{dx:.0f}_{dz:.0f}", "M3", 12, L((s * F.RAIL_X + dx, Y_SW[1], Z_BLK + dz)), ey, wash=False)
            A.at(f"Zugstange_{n}{sd}", "Antrieb", N.pin(5.0, 90.0), L((s * X_ROD, 0, -107.0)), EZ, ex, col="scr", bez="Gewindestange M5 x 90 (oben in den Spannschlitten eingeklebt)", norm="DIN 976-1 M5 x 90 8.8", mat="Stahl verzinkt", src="Normmass modelliert")
            A.at(f"Kugelscheibe_Zugstange_{n}{sd}", "Antrieb", ksp("M5"), L((s * X_ROD, 0, Z_W[0])), -EZ, ex, col="steel", bez="Kugelscheibe + Kegelpfanne M5", norm="DIN 6319 C 5,3 + D 6,4", mat="Stahl verguetet", src="Normmass (Naeherung)")
            A.nut(f"Mutter_Zugstange_{n}{sd}", "M5", L((s * X_ROD, 0, Z_W[0] - KS["M5"][1])), -EZ)
        A.at(f"Bolzen_Waage_{n}", "Antrieb", N.pin(5.0, 22.0), L((0, Y_SW[0] - 1.0, Z_PIN)), ey, ex, col="steel", bez="Zylinderstift 5 m6 x 22 (Bolzen der Waage)", norm="ISO 8734 5x22", mat="Stahl gehaertet", src="Normmass modelliert")
        A.at(f"Spannschraube_{n}", "Antrieb", N.pin(6.0, 30.0), L((0, Y_SCR, Z_SW[1] + 0.0)), EZ, ex, col="scr", bez="Gewindestift M6 x 30 mit Kegelkuppe (Spannschraube, drueckt auf den Spannwagen)", norm="ISO 4027 M6x30 45H", mat="Stahl", src="Normmass modelliert")
        A.nut(f"Kontermutter_Spannschraube_{n}", "M6", L((0, Y_SCR, Z_GH[1])), EZ)
        for x, z in GH_SCR: A.screw(f"Schraube_Gegenhalter_{n}_{x:.0f}", "M5", 25, L((x, 38.0, z)), ey, wash=False)
    return A
# ---------------------------------------------------------------- Rechnung
def rechnung(T_strang=80.0, EA=0.10e6, L_riemen=2200.0, pitch=1.0):
    """Kraefte an Waage und Spannwagen, Spannung je Umdrehung.  Riemen BRECO AT3 10 Stahlcord (EA 100 kN), Zuschnitt 2200, Vorspannung T_strang je Trum."""
    F_rolle = 2 * T_strang; F_st = 2 * F_rolle
    dT_mm = EA * 2.0 / L_riemen                                                       # Rolle 1 mm -> Schleife 2 mm laenger -> jeder Trum + EA * 2 / L
    M_kipp = F_st * Y_SCR / 1000.0                                                    # Nm um x (Zugstangen y 0, Spannschraube y 40) -> Fuehrungswagen
    W_front = (Y_W[1] - Y_W[0]) * (Z_WF[1] - Z_WF[0]) ** 2 / 6; M_front = F_rolle * X_ROD           # Holm vorn am Bolzen
    W_side = (X_OUT - X_IN) * (Z_W[1] - Z_W[0]) ** 2 / 6; M_side = F_rolle * Y_W[0]
    tau_pin = F_st / (2 * math.pi * 2.5 ** 2)
    o = dict(vorspannung_je_trum_N=T_strang, rollenkraft_N=F_rolle, summe_beide_riemen_N=F_st, spannschraube_N=F_st, kippmoment_fuehrungswagen_Nm=round(M_kipp, 1),
             MGN15H_zul_statisch_Nm="M_R / M_P je Wagen laut HIWIN-Katalog im zweistelligen Nm-Bereich - am Katalog pruefen", weg_je_umdrehung_mm=pitch,
             trumkraft_je_umdrehung_N=round(pitch * dT_mm, 0), trumkraft_je_viertelumdrehung_N=round(pitch * dT_mm / 4, 0), spannweg_noetig_mm=round(T_strang / dT_mm, 2),
             spannung_holm_vorn_MPa=round(M_front / W_front, 1), spannung_seitenholm_MPa=round(M_side / W_side, 1), scherung_bolzen_MPa=round(tau_pin, 1),
             hinweis="Kontermuttern unter der Bruecke nach dem Spannen anlegen: Wechsellast laeuft dann wie in v12 ueber die Bruecke")
    os.makedirs(OUT, exist_ok=True); json.dump(o, open(os.path.join(OUT, "rev13b_delta.json"), "w"), ensure_ascii=False, indent=1); return o
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "rechnung": print(json.dumps(rechnung(), indent=1, ensure_ascii=False)); sys.exit()
    import time; t0 = time.time(); A = build(); print(len(A.parts), "Teile", round(time.time() - t0, 1), "s")
    if "--step" in sys.argv: fn = os.path.join(OUT, "D5X-TC_v13b_BG1_Spannrahmen.step"); print("STEP", round(F.to_step(A.parts, fn, "D5X-TC_v13b_BG1") / 1e6, 2), "MB")
