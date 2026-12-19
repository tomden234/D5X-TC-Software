"""D5X-TC v15 - gemeinsame Helfer (v15: Werkstoffe Alu-Verbund, Steinwolle, Innenblech; Wandteilung Z_SPLIT)
Grundlage: v14 - gemeinsame Helfer: Wand-Koordinaten, Werkstoffe, Vorschau.   (Basis: delta15 = Mechanik v13o mit geschlossenen Knoten, Ring oben 1080)"""
import os, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from . import norm12 as N, frame12 as F, delta15 as D
from .norm12 import loc, frame, box, cyl, prism, fuse, cut
EZ = np.array([0.0, 0.0, 1.0]); OUT = F.OUT
ZB, ZT, ZF = D.Z_BASE, D.Z_TOPP, D.Z_FR
XS, YFP, YK, XB, YBP = D.XS, D.YFP, D.YK, D.XB, D.YBP
T_PC, T_TUER, T_FLR, T_BAND = 4.0, 6.0, 5.0, 1.0
T_IN, T_AL, T_BB = 3.0, 1.0, 1.5                    # Innenscheibe PC unten, Innenblech Alu oben / Decke, Bodenblech unter dem Sockel
Z_SPLIT = D.RINGS[0] + 20.0                         # Teilung der Waende: darunter Doppelscheibe klar, darueber gedaemmt (Oberkante Ring 570)
SEGN = [nm for nm, i in D.SEG]                      # Seite_gerade_R, Seite_schraeg_R, Rueckwand, Seite_schraeg_L, Seite_gerade_L, Front
def W(i):
    """Wand i: Ursprung auf der Profil-Aussenflaeche am Segmentanfang, u entlang der Wand, w nach aussen."""
    if isinstance(i, str): i = SEGN.index(i)
    a, b, d, n = D.seg(i); return dict(o=np.r_[a + n * 20.0, 0.0], d=np.r_[d, 0.0], n=np.r_[n, 0.0], L=float(np.linalg.norm(b - a)), R=np.column_stack([np.r_[d, 0.0], EZ, np.r_[n, 0.0]]))
def wl(i, u, z, w=0.0): q = W(i); return q["o"] + q["d"] * u + q["n"] * w + EZ * z
def wbox(i, u0, u1, z0, z1, w0, w1):
    """Quader in Wandkoordinaten (u, z, w) als Koerper in der Welt."""
    q = W(i); return box(u0, u1, z0, z1, w0, w1).moved(loc(q["R"], q["o"]))
def off(o): return [np.array(p, float) for p in D._poly_off(D.CL, o)]
# ---------------------------------------------------------------- Werkstoffe: (Bezeichnung, Dichte g/cm3) oder feste Masse kg
WKS = dict(pc=("Polycarbonat klar (Makrolon GP o. gl.)", 1.20), pct=("Polycarbonat getoent (grau 7 %)", 1.20), alu=("Aluminium EN AW-5754 / 6060", 2.70), stahl=("Stahl verzinkt", 7.85), va=("Edelstahl 1.4301", 7.90), blech=("Stahlblech DC01 pulverbeschichtet", 7.85),
           druck=("PA-CF gedruckt", 1.20), druck80=("PA-CF gedruckt (80 % gefuellt)", 0.96), asa=("ASA / PC-CF gedruckt", 1.10), epdm=("EPDM-Dichtband / Moosgummi", 0.50), silikon=("Silikon VMQ", 1.20), ptfe=("PTFE", 2.15), kupfer=("Leitung Cu / PVC bzw. Silikon (wirksam)", 3.0),
           pvc=("Verdrahtungskanal PC/ABS (hohl, wirksam)", 0.35), fr4=("Leiterplatte bestueckt (wirksam)", 1.9), filter=("Filtermedium (wirksam)", 0.25), zink=("Zinkdruckguss", 6.7), messing=("Messing", 8.5), glas=("Glas", 2.5), schaum=("Daemmstoff", 0.15), led=("LED-Leiste im Aluprofil (wirksam)", 1.1),
           av=("Alu-Verbundplatte 4 mm (2 x Alu 0,3 + PE-Kern, z. B. Dibond), anthrazit", 1.19), wolle=("Steinwolle-Platte WLG 040, nicht brennbar A1, rund 40 kg/m3", 0.04), aluin=("Aluminiumblech EN AW-5005 1,0 mm", 2.70))
KGR = [("Doppelrad-Satz", 0.020), ("Filamentsensor: Mikroschalter", 0.003), ("Klemmenleiste X20", 0.25), ("PTC-Heizmodul 24 V", 0.12), ("NEMA 14 rund", 0.11), ("SHT31", 0.003), ("Temperaturfuehler NTC", 0.002), ("Rillenkugellager 688", 0.004),
       ("Scheibenmagnet", 0.0007), ("Kabeltuelle", 0.003), ("Kabelverschraubung", 0.015), ("Nutenstein", 0.011), ("Lenkrolle", 0.58)]
WKR = [("Laufrolle 22 x 72", "druck"), ("Welle 8 h9", "stahl"), ("Tragschiene", "stahl"), ("Scharnier 30 x 36", "va"), ("Silikagel-Schublade", "druck"), ("Einzugsgehaeuse", "druck"), ("Deckel des Einzugs", "druck")]
def wk(p):
    """-> (Werkstoff, wirksame Dichte, Masse kg).  Reihenfolge: ausdrueckliche Angabe am Teil (wk / kg), Tabelle der Mechanik (delta15.WK), Regeln nach Bezeichnung / Werkstofftext."""
    V = max(p["shape"].Volume(), 1e-9) / 1e6
    if p.get("grp") == "Huelle" or p.get("src") == "Huellkoerper" or "Referenz" in p.get("bez", ""): return "kein Bauteil (Pruefgrenze / Referenz)", 0.0, 0.0
    if "kg" in p: return p.get("wkn") or p.get("mat") or p.get("norm") or "Kaufteil", p["kg"] / V, p["kg"]
    if "wk" in p: nm, rho = WKS[p["wk"]]; return nm, rho, V * rho
    try: return D.werkstoff(p)
    except KeyError: pass
    b0 = p.get("bez", "")
    for key, m in KGR:
        if key in b0: return (b0.split(":")[0].split(" (")[0][:60] + " (Kaufteil)"), m / V, m
    for key, k in WKR:
        if key in b0: nm, rho = WKS[k]; return nm, rho, V * rho
    b = (p.get("bez", "") + " " + p.get("mat", "") + " " + p.get("norm", "")).lower()
    for keys, k in ((("schraube", "nutenstein", "mutter", "scheibe iso", "iso 4762", "iso 7380", "iso 10642", "gewindestift", "hammerschraube"), "stahl"), (("1.4301", "edelstahl"), "va"), (("en aw", "alu "), "alu"), (("dc01", "dx51", "stahlblech"), "blech"),
                    (("polycarbonat", "pc 3", "pc 4"), "pc"), (("daemm", "aerogel"), "schaum"), (("gedruckt", "pa-cf", "pa12", "pps", "asa"), "druck"), (("silikon",), "silikon"), (("ptfe",), "ptfe"), (("messing",), "messing"), (("stahl",), "stahl")):
        if any(s in b for s in keys): nm, rho = WKS[k]; return nm, rho, V * rho
    raise KeyError("kein Werkstoff: " + p["name"] + " | " + p.get("bez", ""))
class Asm(F.Asm):
    """wie frame12.Asm, zusaetzlich wk= (Werkstoffschluessel), kg= (feste Masse), beliebige weitere Merkmale am Teil."""
    def add(self, name, grp, base, R=None, t=(0, 0, 0), col="prof", bez=None, norm="", mat="", src="Fertigungsteil", dim="", key=None, alpha=1.0, **extra):
        F.Asm.add(self, name, grp, base, R, t, col, bez, norm, mat, src, dim, key, alpha); self.parts[-1].update(extra)
def T(A, **k): A.parts[-1].update(k); return A.parts[-1]
def de(s): return s.replace("ae", "ä").replace("oe", "ö").replace("ue", "ü").replace("Ae", "Ä").replace("Oe", "Ö").replace("Ue", "Ü").replace("qü", "que").replace("Qü", "Que").replace("Ärogel", "Aerogel").replace("Aü", "Aue").replace("aü", "aue").replace("eü", "eue").replace("_", " ").replace("Phönix", "Phoenix").replace("SIL QRSKUVOOIM12", "SIL_QRSKUVOOIM12").replace("zürst", "zuerst").replace("manüll", "manuell").replace("aktüll", "aktuell").replace("eventüll", "eventuell")
def pip(pt, poly):
    x, y = pt[0], pt[1]; ins = False; n = len(poly)
    for i in range(n):
        x1, y1 = poly[i][:2]; x2, y2 = poly[(i + 1) % n][:2]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: ins = not ins
    return ins
def rohr(pts, r):
    """Leitung / Schlauch als Verbund aus Zylindern und Kugeln an den Knicken (nicht verschmolzen: der Abstandsloeser rechnet damit zuverlaessig)."""
    P = [np.asarray(p, float) for p in pts]; S = []
    for a, b in zip(P[:-1], P[1:]):
        if np.linalg.norm(b - a) > 1e-6: S.append(cyl(a, b, r))
    for b in P[1:-1]: S.append(cq.Workplane("XY").sphere(r).val().moved(loc(t=b)))
    return cq.Compound.makeCompound(S)
def vorschau(P, fn, views, titel="Vorschau"):
    """Schnelles Kontrollbild: views = [(cx, cy, k, pm, ref, hu, hv, filter)]"""
    from . import dwg12 as DW
    s = DW.Sheet(titel, "D5X-15-V", "-", 1, 1, "", line="Vorschau", status="", date="")
    for (cx, cy, k, pm, ref, hu, hv, flt) in views: DW.view(s, cx, cy, k, pm, ref, hu, hv, [p for p in P if flt is None or flt(p)], label="")
    s.fig.savefig(fn, dpi=110)
    import matplotlib.pyplot as plt; plt.close(s.fig)
