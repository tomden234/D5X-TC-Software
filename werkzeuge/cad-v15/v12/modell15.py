"""D5X-TC v15 - Gesamtmodell: Mechanik (delta15) + Huelle / Tueren / Schrauben (huelle15) + Anbauten (anbau15) + Elektrik (elek15).
python3 -m v12.modell15 bau | pruef | dock | durch | gewicht | export"""
import os, sys, json, math, time, inspect
import numpy as np
import cadquery as cq
from . import norm12 as N, frame12 as F, delta15 as D, g15 as G, huelle15 as HU, anbau15 as AN, elek15 as EL, gelenk13c as GC, delta13n as M1, head12 as H
from .norm12 import loc, frame, box, cyl
EZ = G.EZ; OUT = F.OUT; JS = D.JS; _c = {}
def _save(k, v): d = json.load(open(JS)); d[k] = v; json.dump(d, open(JS, "w"), indent=1, ensure_ascii=False)
CACHE = os.path.join(OUT, "fest15.pkl")
def _dump(P, du, path):
    """feste Teile zwischenspeichern (Koerper als BREP), damit pruef / durch / gewicht / export nicht jedes Mal 6 min neu bauen."""
    import pickle, io; sh = {}; rows = []
    def key(s):
        if id(s) not in sh: b = io.BytesIO(); s.exportBrep(b); sh[id(s)] = b.getvalue()
        return id(s)
    for p in P: rows.append({k: (("__s", key(v)) if isinstance(v, cq.Shape) else v) for k, v in p.items()})
    pickle.dump((rows, sh, du), open(path, "wb"), protocol=4)
def _load(path):
    import pickle, io; rows, sh, du = pickle.load(open(path, "rb")); S = {}
    def get(k):
        if k not in S:
            s = cq.Shape.importBrep(io.BytesIO(sh[k])); so = s.Solids() if not isinstance(s, cq.Solid) else [s]; S[k] = so[0] if len(so) == 1 and s.ShapeType() != "Solid" and False else s
        return S[k]
    return [{k: (get(v[1]) if isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], str) and v[0] == "__s" else v) for k, v in p.items()} for p in rows], du
def fest():
    """alle festen Teile des Druckers (Ausschnitte der Anbauten in Scheiben und Boden sind eingearbeitet)."""
    if "fest" in _c: return _c["fest"]
    if os.path.exists(CACHE) and os.environ.get("D5X_NEU") != "1" and os.path.getmtime(CACHE) > max(os.path.getmtime(os.path.join(os.path.dirname(__file__), f + ".py")) for f in ("delta15", "g15", "huelle15", "anbau15", "elek15", "knoten15")):
        _c["fest"], _c["durchgaenge"] = _load(CACHE); print(len(_c["fest"]), "feste Teile aus dem Zwischenspeicher", flush=True); return _c["fest"]
    t0 = time.time(); P0 = [dict(p) for p in D.fest()]; PH = HU.build(); PS = HU.schrauben(); PA, C1 = AN.build(); PE, C2 = EL.build(); P = P0 + PH + PS + PA + PE; by = {p["name"]: p for p in P}
    for C in (C1, C2):
        for nm, tools in C.items():
            for nm2 in ((nm, nm.replace("Wand_PC_", "Wand_AV_")) if nm.startswith("Wand_PC_") else (nm,)):          # v15: Aussenwand je Seite geteilt (unten PC klar, oben Alu-Verbund) - Ausschnitte gelten fuer beide
                if nm2 not in by: continue
                p = by[nm2]; sh = p["shape"]; b0 = HU.GCbb(sh); m = 0
                for t in tools:
                    if HU.olap(b0, HU.GCbb(t)): sh = sh.cut(t); m += 1
                if m: p["shape"] = sh; p["mbase"] = sh; p["mR"] = np.eye(3); p["mt"] = np.zeros(3)
    PN, DU = HU.nach(P); P += PN; _c["durchgaenge"] = DU; _save("stoesse", [[mn, int(end), list(cn) if isinstance(cn, (list, tuple)) else cn, art, int(n1), int(n2)] for mn, end, cn, art, n1, n2 in D._c.get("stoesse", [])])
    names = {}
    for p in P:
        if p["name"] in names: names[p["name"]] += 1; p["name"] = f"{p['name']}_{names[p['name']]}"
        else: names[p["name"]] = 1
        p.setdefault("src", "Fertigungsteil")
    _c["fest"] = P; print(len(P), "feste Teile", round(time.time() - t0, 1), "s", flush=True); _dump(P, _c["durchgaenge"], CACHE); return P
def beweglich(tcp5=(0.0, 0.0, 150.0)):
    """bewegte Teile (Kopf, Wagen, Arme, Federn) mit ihren Schrauben."""
    Pm, g = D.beweglich(tcp5); A = G.Asm(); tK = g["tK"]; RZ = D.RZ; Bj = D.kopf()
    for i, n in enumerate("ABC"):
        m = 0.5 * (Bj[2 * i] + Bj[2 * i + 1]); R, t = frame(RZ @ np.array([m[0], m[1], D.H_J]), EZ, D.AX[n]); x0, x1 = (-28.0, 4.0) if n == "A" else (-4.0, 28.0) if n == "B" else (-22.0, 22.0)
        for j, x in enumerate((x0 + 6.0, x1 - 6.0)): A.screw(f"Schraube_Sattel_{n}{j + 1}", "M4", 12, R @ np.array([x, 0.0, -20.0 - D.T_GP]) + t + tK, -EZ, "iso7380_1", False)
        Rt, tt = D.tframe(n); s = D.SR[n]; zc = g["zc"][i]
        for j, (dx, dz) in enumerate(((-16, -25), (16, -25), (-16, 25), (16, 25))): A.screw(f"Schraube_Wagen_{n}{j + 1}", "M5", 12, D.tw(n, (20.0 * s + dx, 50.0, zc + dz)), Rt[:, 1], "iso4762", False)
        for j, (y, z) in enumerate(D.KLEMM_SCR): A.screw(f"Schraube_Riemenklemme_{n}{j + 1}", "M4", 16, D.tw(n, (-16.0 * s, y, zc + z)), Rt[:, 0] * (-s), "iso4762", False)
    for j, (x, y) in enumerate(((H.X_PAD + 12.0, 35.0), (52.0, 35.0), (H.X_PAD + 12.0, -35.0), (52.0, -35.0))): A.screw(f"Schraube_Kopftraeger_{j + 1}", "M4", 12, RZ @ np.array([x, y, H.Z_PT]) + tK, EZ, "iso7380_1", False)
    for p in A.parts: p["grp"] = "Schrauben"; p["beweglich"] = True
    for p in Pm: p["beweglich"] = True; p.setdefault("src", "Fertigungsteil")
    return Pm + A.parts, g
def modell(tcp5=(0.0, 0.0, 150.0), tool=3): return [p for p in fest() if p.get("slot") != tool] + beweglich(tcp5)[0]
INNEN = ("Rahmen", "Tuerme", "Verbinder", "Antrieb", "Bett", "Docks", "Huelle", "Reinigung", "Kameras", "Licht", "Kammerheizung", "CPAP")     # Innenwaende: ueber die Pruefkoerper Innenhaut_* (Gruppe Huelle, 6 mm vor den Profil-Innenflaechen) erfasst - die gelochten Platten selbst machen die Abstandsrechnung sehr langsam
def stat():
    """feste Teile fuer die Kollisionspruefung: alles im Innenraum (ohne Schrauben, Dichtungen, Aussenanbauten; die Scheiben sind ueber die Innenhaut-Ebenen erfasst)."""
    out = []
    for p in fest():
        nm = p["name"]
        if p.get("beweglich") or nm in ("Leitung_Bett",): continue          # Leitung_Bett liegt ganz unter dem Boden / aussen
        if p["grp"] in INNEN or nm.startswith(("Schlauchhalter_T", "Schlauchbogen_innen", "Abluftstutzen", "Abluftklappe", "Klappenservo", "Fuehler_", "Endschalter_", "Leitung_", "Kabelkanal_Dach", "Kabelkanal_Seite", "Tueranschlag", "Tuerkontakt_")): out.append(p)
    return out
_vt = {}
def _dist_sicher(a, b):
    """Abstand zweier Koerper; meldet der Loeser 0 (kommt bei verschmolzenen Rohrkoerpern faelschlich vor), wird ueber die Netzpunkte nachgerechnet (auf rund 1 mm genau, zur sicheren Seite): nur wenn die Netze weiter als 3 mm auseinander liegen, gilt der Netzabstand - 1."""
    d = _dist_roh(a, b)
    if d > 0.05: return d
    from scipy.spatial import cKDTree
    if id(b) not in _vt: _vt[id(b)] = cKDTree(np.array([(v.x, v.y, v.z) for v in b.tessellate(1.0, 0.4)[0]]))
    va = np.array([(v.x, v.y, v.z) for v in a.tessellate(2.0, 0.6)[0]]); dd = float(_vt[id(b)].query(va)[0].min())
    return d if dd < 3.0 else dd - 1.0
_dist_roh = GC._dist
def pruef():
    sx = AN.STATION_X; D.STATION_POSEN[:] = [(AN.Y0S, -x, z) for x, z in ((sx[0], 30.0), (sx[0], 23.0), (0.5 * (sx[0] + sx[1]), 23.0), (sx[1], 23.0), (sx[2], 23.0), (sx[3], 23.0), (sx[3], 40.0))]; D.STAT = stat; fest(); r = D.pruef(); return r
def dock():
    """Werkzeugwechsel ausdruecklich: an jedem der 8 Docks den ganzen Anfahrweg (Schritte 6,5) - Arme, Federn, Kugelachsen, Saettel, Gelenkplatte gegen die 7 geparkten Werkzeuge, ihre Fuehrungsboegen, Docks und Schlaeuche."""
    t0 = time.time(); DK = [p for p in fest() if p["grp"] == "Docks" and ("slot" in p or "dock" in p)]; db = [np.r_[GC._bb(p["shape"])[0], GC._bb(p["shape"])[1]] for p in DK]; res = {}; KT = D.kopfteile()
    for k in range(8):
        yk = 175.0 - 50.0 * k; r = {}
        for x5 in np.arange(-281.5, -156.4, 6.5):
            tcp = (float(x5), yk, 518.0); g = D.lage(tcp); tK = g["tK"]; MV = []
            for j in range(6): R, t = g["arms"][j]; MV.append(("Arm", D.arm(-1 if j % 2 == 0 else 1).moved(loc(R, t))))
            for nm, sh in D.federn(g): MV.append(("Zugfeder", sh))
            for nm, sh in KT:
                if nm.startswith(("Kugelachse", "Sattel", "Gelenkplatte")): MV.append((nm.split("_")[0], sh.moved(loc(t=tK))))
            for kl, sh in MV:
                b = np.r_[GC._bb(sh)[0], GC._bb(sh)[1]]
                for p, bb in zip(DK, db):
                    if p.get("slot", p.get("dock")) == k: continue
                    if D._gap(b, bb) > 45.0: continue
                    d = GC._dist(sh, p["shape"]); kk = f"{kl} / {p['name'].split('_T')[0]}"
                    if d < r.get(kk, (9e9,))[0]: r[kk] = (round(d, 2), p["name"], round(float(x5) - (-281.5), 1))
        res[f"T{k + 1}"] = {kk: dict(min=v[0], gegen=v[1], weg=v[2]) for kk, v in sorted(r.items(), key=lambda kv: kv[1][0])}; print(f"T{k + 1}", [(kk, v[0], v[1], v[2]) for kk, v in sorted(r.items(), key=lambda kv: kv[1][0])[:5]], round(time.time() - t0), "s", flush=True)
    _save("dock", res); return res
def durch(grenze=2.0):
    """Durchdringung aller festen Teile + bewegte in der Grundstellung: Paare mit ueberlappenden Huellquadern, gemeinsames Volumen > grenze mm3.  Ausgenommen: Schrauben / Nutensteine / Muttern (Gewinde, Bohrungen nicht ausgeschnitten),
    Dichtband und Daemmung (weich; die Daemmung ist in huelle15.nach um alle Teile ausgeschnitten), Teile mit Sitz (Lager, Einschmelzgewinde), ideale Schlaeuche / Leitungen."""
    t0 = time.time(); P = [p for p in modell() if p["grp"] not in ("Schrauben", "Dichtung", "Huelle", "Daemmung") and not p["name"].startswith(("Leitung_", "Kopfleitung", "Filamentschlauch", "Schlauchbogen", "CPAP_Schlauch", "Feder_", "FB_Spule")) and "Nutenstein" not in p["name"]]
    bb = np.array([np.r_[GC._bb(p["shape"])[0], GC._bb(p["shape"])[1]] for p in P]); n = len(P); out = []; npair = 0; order = np.argsort(bb[:, 0])
    for ii in range(n):
        i = order[ii]
        for jj in range(ii + 1, n):
            j = order[jj]
            if bb[j, 0] > bb[i, 3] - 0.2: break
            if np.any(bb[j, :3] > bb[i, 3:] - 0.2) or np.any(bb[i, :3] > bb[j, 3:] - 0.2): continue
            a, b = P[i], P[j]
            if a["name"].startswith("FB_") and b["name"].startswith("FB_") and "Enddeckel" not in a["name"] + b["name"]: continue            # Filamentbox in sich: Stand v12, dort geprueft
            npair += 1; v = GC._vol(a["shape"], b["shape"])
            if v > grenze: out.append((round(v, 1), a["name"], b["name"]))
    out.sort(reverse=True); _save("durch", dict(paare=npair, teile=n, treffer=[dict(mm3=v, a=a, b=b) for v, a, b in out], sekunden=round(time.time() - t0)))
    print(n, "Teile,", npair, "Paare,", len(out), "Durchdringungen", round(time.time() - t0), "s"); [print(f"  {v:10.1f}  {a}  /  {b}") for v, a, b in out[:80]]; return out
exec(inspect.getsource(M1.to_step_mat).replace("werkstoff(p)", "G.wk(p)"), globals())
def bau():
    P = modell(); lo, hi = D.M0.bbox(P); import collections
    m = dict(teile=len(P), gesamt=[round(float(v), 1) for v in (hi - lo)], x=[round(float(lo[0]), 1), round(float(hi[0]), 1)], y=[round(float(lo[1]), 1), round(float(hi[1]), 1)], z=[round(float(lo[2]), 1), round(float(hi[2]), 1)], gruppen=dict(collections.Counter(p["grp"] for p in P)),
             verschiedene=len({p["mkey"] for p in P}))
    lo1, hi1 = D.M0.bbox(P, lambda p: p["grp"] in ("Rahmen", "Waende", "Tueren", "Tuerme", "Verbinder")); m["rumpf"] = [round(float(v), 1) for v in (hi1 - lo1)]; m["rumpf_x"] = [round(float(lo1[0]), 1), round(float(hi1[0]), 1)]
    _save("bau", m); print(json.dumps(m, ensure_ascii=False)); return P
def gewicht():
    P = [p for p in modell() if not p["name"].startswith(("Werkzeug_am", "Fuehrungsbogen_Kopf"))]; g = {}; bad = []
    for p in P:
        try: w = G.wk(p)[2]
        except KeyError as e: bad.append(str(e)); w = 0.0
        g[p["grp"]] = g.get(p["grp"], 0.0) + w
    assert not bad, bad[:5]
    ZU = {"Drucker (Rahmen, Mechanik, Huelle)": ("Rahmen", "Tuerme", "Verbinder", "Antrieb", "Bett", "Docks", "Kopf", "Wagen", "Arme", "Waende", "Tueren", "Dichtung", "Innenwand"), "Daemmung (Steinwolle Wand, Decke, Boden)": ("Daemmung",), "Schrauben, Nutensteine, Muttern (im Modell)": ("Schrauben",),
          "Filamentbox leer (mit Holmen, Luefter, Durchfuehrungen)": ("Filamentbox",), "Schaltschrank mit Geraeten": ("Schaltschrank", "Steuerung", "Netzteile", "Schaltgeraete", "Klemmen"), "Reinigungsstation": ("Reinigung",), "Kammerheizung (1 Heizluefter)": ("Kammerheizung",),
          "Abluftfilter, CPAP": ("Abluft", "CPAP"), "Kameras, Licht, Display, Not-Halt, Fuehler": ("Kameras", "Licht", "Bedienung", "Sensoren"), "Kabelkanaele, Leitungen (im Modell)": ("Kabel",)}
    out = {k: round(sum(g.get(x, 0.0) for x in v), 2) for k, v in ZU.items()}; rest = set(g) - {x for v in ZU.values() for x in v} - {"Huelle"}; assert not rest, rest
    nm = {"Verdrahtung im Schaltschrank, Aderendhuelsen, Stecker (geschaetzt)": 2.5, "Einschmelzgewinde ca. 320 Stueck, Kleinteile Wagen / Kopf / INDX-Befestigung, Kabelbinder (geschaetzt)": 0.9, "Silikagel 4 x 200 g": 0.8, "Netzleitung, USB- und Signalleitungen ausserhalb der gezeigten Wege (geschaetzt)": 1.2}
    L40 = sum(p["plen"] for p in P if "plen" in p and "40x40" in p["bez"]) / 1000.0; L80 = sum(p["plen"] for p in P if "plen" in p and "40x80" in p["bez"]) / 1000.0; L88 = sum(p["plen"] for p in P if "plen" in p and "80x80" in p["bez"]) / 1000.0
    e = dict(gruppen={k: round(v, 2) for k, v in sorted(g.items(), key=lambda kv: -kv[1])}, zusammen=out, nicht_modelliert=nm, modell_kg=round(sum(g.values()), 1), gesamt_leer=round(sum(g.values()) + sum(nm.values()), 1), mit_8_spulen=round(sum(g.values()) + sum(nm.values()) + 10.0, 1),
             profil_m=dict(p40=round(L40, 2), p80=round(L80, 2), p8080=round(L88, 2)), kopf={k: round(v * 1000) for k, v in D.kopfmasse().items()}, wagen={k: round(v * 1000) for k, v in D.wagenmasse().items()})
    _save("gewicht15", e); print(json.dumps(e, indent=1, ensure_ascii=False)); return e
def export():
    P = modell(); real = [p for p in P if p["grp"] != "Huelle" and p.get("src") != "Huellkoerper"]; t0 = time.time()
    a = to_step_mat(real, os.path.join(OUT, "D5X-TC_v15_Modell_mit_Werkstoffen.step"), "D5X-TC_v15"); rows = []
    f = lambda v, n=3: f"{v:.{n}f}".replace(".", ",")
    with open(os.path.join(OUT, "D5X-TC_v15_Teileliste_Werkstoffe.csv"), "w", encoding="utf-8-sig") as fh:
        fh.write("Gruppe;Teil;Bezeichnung;Werkstoff;Dichte g/cm3 (wirksam);Volumen cm3;Masse kg;Herkunft\n")
        for p in real: w, rho, m = G.wk(p); rows.append((p["grp"], w, m)); fh.write(f"{p['grp']};{p['name']};{G.de(p['bez'])};{w};{f(rho, 2)};{f(p['shape'].Volume() / 1e3, 1)};{f(m)};{p.get('src', '')}\n")
        fh.write(f";;;;;Summe Teile im Modell;{f(sum(r[2] for r in rows))};\n")
    by = {}
    for r in rows: by[r[1]] = by.get(r[1], 0.0) + r[2]
    e = dict(teile=len(real), mit_werkstoff=a[1], werkstoffe=a[2], mb=round(a[0] / 1e6, 1), masse_modell_kg=round(sum(r[2] for r in rows), 1), je_werkstoff={k: round(v, 2) for k, v in sorted(by.items(), key=lambda kv: -kv[1])[:40]}); _save("export15", e)
    print("STEP", e["mb"], "MB,", a[1], "Koerper mit Werkstoff,", a[2], "Werkstoffe; Masse", e["masse_modell_kg"], "kg;", round(time.time() - t0), "s")
if __name__ == "__main__":
    for cmd in (sys.argv[1:] or ["bau"]): print("=====", cmd, flush=True); globals()[cmd]()
