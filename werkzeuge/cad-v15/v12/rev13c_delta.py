"""D5X-TC Entwurf v13c - Delta: gemeinsamer Riemenspanner je Turm, vereinfacht (NUR Entwurf / Machbarkeit, aendert frame12 nicht).
   D5X_VAR=v12 python3 -m v12.rev13c_delta            Rahmen BG1 mit Spannwaage v13c -> Teileliste
   D5X_VAR=v12 python3 -m v12.rev13c_delta rechnung   Kraefte, Torsionssteg -> out/rev13c_delta.json
   D5X_VAR=v12 python3 -m v12.rev13c_delta pruefung   rahmen / umfeld / kopf / bett wie chk_rev13b_delta -> out/chk_rev13c_delta.json
Gegenueber v13b:
 - Spannwaage und Spannwagen sind EIN gefraestes Teil.  Der Bolzen D 5 (Drehachse der Waage) entfaellt: die Waage haengt an einem Torsionssteg
   1,2 x 30 x 8 (x, z, y) am Wagenteil.  Der Steg verdreht sich um y (Ausgleich der Riemenlaengen +-0,75 mm Rollenweg = +-0,65 Grad) und ist um x steif
   (nimmt das Kippmoment aus dem Versatz Zugstangen y 0 / Spannschraube y 40 auf).
 - Gegenhalter gedruckt (PA-CF, Gewindeeinsatz M6) statt gefraest.
 - v12-Spannboecke und -Spannschlitten bleiben (Gewindestift M5 x 35 -> Gewindestange M5 x 90); nach dem Spannen werden die v12-Kontermuttern unter
   der Bruecke angelegt - der Betrieb laeuft dann wie in v12 ueber die Bruecke, die Waage haelt nur die Grundspannung."""
import math, os, sys, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from . import frame12 as F, norm12 as N, rev13b_delta as RD
from .norm12 import box, cyl, cut, fuse
from .frame12 import OUT, tw, tower_frame, EZ
ZI = F.Z_IDLER; X_ROD = F.PUL_X
PLATE = dict(x=41.0, y=(36.0, 44.0), z=(-94.0, -48.0))            # Wagenteil auf 2 x MGN15H (wie v13b Spannwagen)
STEG = dict(t=1.2, y=(44.0, 52.0), z=(-94.0, -64.0))              # Torsionssteg in x = 0
BEAM = dict(x=74.0, y=(52.0, 57.0), z=(-94.0, -64.0))             # vorderer Holm der Waage (Vorderkante 57: Luft zu den Armen, v13b 51,5)
ARM = dict(x=(58.0, 74.0), y=(-9.0, 57.0), z=(-86.0, -78.0))      # Seitenholme zu den Zugstangen
_c = {}
def spannwaage():
    """EIN Teil (EN AW-7075 T6 oder 6082 T6, 3-Achs gefraest): Wagenteil + Torsionssteg + Waage.  Turm lokal, z ab Z_IDLER."""
    if "w" not in _c:
        p = box(-PLATE["x"], PLATE["x"], *PLATE["y"], *PLATE["z"])
        steg = box(-STEG["t"] / 2, STEG["t"] / 2, STEG["y"][0] - 0.01, STEG["y"][1] + 0.01, *STEG["z"])
        beam = box(-BEAM["x"], BEAM["x"], *BEAM["y"], *BEAM["z"])
        arms = None
        for s in (-1, 1):
            a = box(min(s * ARM["x"][0], s * ARM["x"][1]), max(s * ARM["x"][0], s * ARM["x"][1]), *ARM["y"], *ARM["z"]); arms = a if arms is None else arms.fuse(a)
        w = beam.fuse(arms).clean()
        try: w = cq.Workplane("XY").add(w).edges("|Z").fillet(3.0).val()
        except Exception: pass
        for s in (-1, 1): w = w.cut(cyl((s * X_ROD, 0, ARM["z"][0] - 1), (s * X_ROD, 0, ARM["z"][1] + 1), 3.0))
        f = p.fuse(steg).fuse(w).clean()
        for sx in (-1, 1):
            for dx in (-12.5, 12.5):
                for dz in (-12.5, 12.5): f = f.cut(cyl((sx * F.RAIL_X + dx, PLATE["y"][0] - 1, RD.Z_BLK + dz), (sx * F.RAIL_X + dx, PLATE["y"][1] + 1, RD.Z_BLK + dz), 1.7))
        for sx in (-1, 1): f = f.cut(cyl((sx * 20.0, BEAM["y"][0] - 1, -79.0), (sx * 20.0, BEAM["y"][1] + 1, -79.0), 1.25))     # 2 x M3: Transportsicherung / Ausrichtstift beim Fraesen
        _c["w"] = f.clean()
    return _c["w"]
def gegenhalter():
    """Gegenhalter gedruckt (PA-CF): wie v13b 30 x 28 x 14, Gewindeeinsatz M6 x 12,7 senkrecht bei (0, 40), 2 x M5 in den Schienentraeger."""
    return RD.gegenhalter()
NEW = ("Spannwaage_", "Gegenhalter_", "Fuehrungswagen_Spanner_", "Schraube_Spannwagen_", "Zugstange_", "Kugelscheibe_", "Mutter_Zugstange", "Spannschraube_", "Kontermutter_Spannschraube", "Schraube_Gegenhalter")
def build(base=None):
    A = RD.build(base)
    A.parts = [p for p in A.parts if not p["name"].startswith(("Spannwaage_", "Spannwagen_", "Bolzen_Waage_"))]      # v13b-Waage, -Wagen und Bolzen raus
    for p in A.parts:
        if p["name"].startswith("Gegenhalter_"): p["bez"] = p["bez"] + " (v13c gedruckt)"; p["mat"] = "PA-CF gedruckt, Gewindeeinsatz M6 x 12,7 (Messing)"
    for n in F.TOW:
        R, t = tower_frame(n); t0 = t + EZ * ZI
        A.add(f"Spannwaage_{n}", "Antrieb", spannwaage(), R, t0, col="cnc", key="sw13c", bez=f"Spannwaage v13c Turm {n} (Wagenteil + Torsionssteg + Waage, einteilig)", mat="EN AW-7075 T6 (oder 6082 T6), 3-Achs gefraest",
              dim="148 x 66 x 46; Steg 1,2 x 30 x 8; 8 x D 3,4 (MGN15H); 2 x D 6 (Zugstangen)")
    return A
def rechnung(T_strang=80.0, EA=0.10e6, L_riemen=2200.0, dL=1.5):
    """Torsionssteg: Ausgleichswinkel, Kraftunterschied durch die Stegsteifigkeit, Spannungen.  dL = groesster Laengenunterschied der beiden Riemen (halbe Zahnteilung AT3)."""
    G, E = 26.9e3, 71.7e3; t, b, l = STEG["t"], STEG["z"][1] - STEG["z"][0], STEG["y"][1] - STEG["y"][0]
    J = b * t ** 3 / 3.0 * (1 - 0.63 * t / b); kt = G * J / l                       # Nmm / rad
    w = dL / 4.0; th = w / X_ROD                                                     # Schleife L um dL laenger -> Rolle L dL/2 tiefer als R -> Waage dreht +-dL/4 je Seite
    dF_rolle = kt * th / X_ROD; dT = dF_rolle / 2.0                                  # Rollenkraft-Unterschied, je Trum
    tau = G * th * t / l
    F_st = 4 * T_strang; M_kipp = F_st * 40.0                                        # Nmm um x (Spannschraube y 40 / Zugstangen y 0) -> MGN15H
    M_steg = 2 * T_strang * 2 * (STEG["y"][1] + (BEAM["y"][1] - BEAM["y"][0]) / 2.0)   # Biegung des Stegs um x: Zugstangen y 0, Steg-Mitte ~ y 50
    I = t * b ** 3 / 12.0; sig = M_steg * (b / 2) / I; phi = M_steg * l / (E * I)
    o = dict(trum_vorspannung_N=T_strang, laengenunterschied_mm=dL, rollenweg_je_seite_mm=round(w, 2), drehwinkel_waage_grad=round(math.degrees(th), 2),
             stegsteifigkeit_Nmm_je_rad=round(kt, 0), kraftunterschied_je_trum_N=round(dT, 1), kraftunterschied_prozent=round(100 * dT / T_strang, 1),
             schub_steg_MPa=round(tau, 0), biegespannung_steg_MPa=round(sig, 0), neigung_waage_um_x_grad=round(math.degrees(phi), 3), weg_zugstange_durch_steg_mm=round(phi * 56.0, 3),
             ohne_ausgleich_trumkraft_unterschied_N=round(EA * dL / L_riemen, 0), kippmoment_MGN15H_Nm=round(M_kipp / 1000.0, 1),
             hinweis="Ohne Waage (starres Joch) wuerde ein Laengenunterschied von einer halben Zahnteilung die Trumkraefte um den Wert ohne_ausgleich verschieben.")
    json.dump(o, open(os.path.join(OUT, "rev13c_delta.json"), "w"), ensure_ascii=False, indent=1); return o
def pruefung(what=("rahmen", "umfeld", "kopf", "bett")):
    from . import chk_rev13b_delta as CK
    CK.RD = sys.modules[__name__]; CK.NEW = NEW; CK.JS = os.path.join(OUT, "chk_rev13c_delta.json")
    for w in what: getattr(CK, w)()
if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "rechnung": print(json.dumps(rechnung(), indent=1, ensure_ascii=False)); sys.exit()
    if a and a[0] == "pruefung": pruefung(tuple(a[1:]) or ("rahmen", "umfeld", "kopf", "bett")); sys.exit()
    import time; t0 = time.time(); A = build(); print(len(A.parts), "Teile", round(time.time() - t0, 1), "s")
