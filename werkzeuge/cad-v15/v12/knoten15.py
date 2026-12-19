"""D5X-TC v15 - Rahmenverbindungen (ersetzt die Eckbloecke von v14).
Regeln: Profile stossen stumpf aneinander.  Rechtwinklige Stoesse: Bosch-Winkel 40 x 40 mit Befestigungssatz in der Wandebene bzw. im Sockel / Dach.
Schraege Stoesse (Knick an Turm A / B, hintere Ecken): gedruckter Stirnblock - fuellt genau den Keil zwischen dem gerade gesaegten Profilende und dem Pfosten / Turm, steht nirgends ueber die
Profilflaechen; am Profilende mit M12 in der Kernbohrung verschraubt, am Pfosten / Turm mit M6 in Nutensteine (Ohren ueber und unter der Strebe).  Turmfuss: Fussplatte Stahl 8 (Laserteil).
Jede Schraube, jeder Nutenstein und jede Bohrung ist im Modell."""
import math
import numpy as np
import cadquery as cq
from . import norm12 as N, frame12 as F
from .norm12 import loc, frame, box, cyl, prism, fuse, cut
EZ = np.array([0.0, 0.0, 1.0])
DR = dict(mat="PA-CF gedruckt, 100 % gefuellt", src="Druckteil")
def hxy(p):
    b = p["bez"]; return (40.0, 40.0) if "80x80" in b else (40.0, 20.0) if "40x80" in b else (20.0, 20.0)
def obox(p, g=0.0, z0=None, z1=None):
    hx, hy = hxy(p); L = p["plen"]; z0 = 0.0 if z0 is None else max(0.0, z0); z1 = L if z1 is None else min(L, z1)
    return box(-hx - g, hx + g, -hy - g, hy + g, z0, z1).moved(loc(p["mR"], p["mt"]))
def _slots(h): return (0.0,) if h < 30 else (-20.0, 20.0)
def on_slot(p, P, tol=1.6, rand=9.0):
    """Weltpunkt P auf einer Profilflaeche ueber einer Nut -> (Normale, Nutrichtung) oder None."""
    l = p["mR"].T @ (np.asarray(P, float) - p["mt"]); hx, hy = hxy(p); R = p["mR"]
    if not (rand < l[2] < p["plen"] - rand): return None
    if abs(abs(l[0]) - hx) < 0.35 and abs(l[1]) <= hy and min(abs(l[1] - s) for s in _slots(hy)) < tol: return np.sign(l[0]) * R[:, 0], R[:, 2]
    if abs(abs(l[1]) - hy) < 0.35 and abs(l[0]) <= hx and min(abs(l[0] - s) for s in _slots(hx)) < tol: return np.sign(l[1]) * R[:, 1], R[:, 2]
    return None
def ende(M, end):
    R, t, L = M["mR"], M["mt"], M["plen"]; a = R[:, 2] * (1.0 if end else -1.0); return t + R[:, 2] * (L if end else 0.0), a
def ray_box(o, d, p, g=0.0):
    """Strahl o + s d gegen den Huellquader des Profils p -> kleinstes s > 0 oder None."""
    R = p["mR"]; lo_ = R.T @ (np.asarray(o, float) - p["mt"]); ld = R.T @ np.asarray(d, float); hx, hy = hxy(p); lo = np.array([-hx - g, -hy - g, 0.0]); hi = np.array([hx + g, hy + g, p["plen"]]); t0, t1 = -1e9, 1e9
    for k in range(3):
        if abs(ld[k]) < 1e-12:
            if lo_[k] < lo[k] or lo_[k] > hi[k]: return None
            continue
        a, b = (lo[k] - lo_[k]) / ld[k], (hi[k] - lo_[k]) / ld[k]; t0 = max(t0, min(a, b)); t1 = min(t1, max(a, b))
    return t0 if (t1 >= t0 and t0 > -1e-6) else None
def _vol(a, b):
    try: return a.intersect(b).Volume()
    except Exception: return 0.0
def _bb(s): b = s.BoundingBox(); return np.array([b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax])
def _olap(a, b, g=0.0): return bool(np.all(a[:3] - g <= b[3:]) and np.all(b[:3] - g <= a[3:]))
class Bau:
    """haelt Profile, Sperrkoerper und Grenzen; erzeugt die Verbinder in A."""
    def __init__(self, A, PR, aussen_poly, innen_poly, zb, zt, zsock, zdach, pip):
        self.A, self.PR, self.ao, self.ai, self.zb, self.zt, self.zsock, self.zdach, self.pip = A, PR, aussen_poly, innen_poly, zb, zt, zsock, zdach, pip
        self.sperr = []; self.n = 0; self.log = []; self.aussen = prism(aussen_poly, zb, zt); self.teile = []
    def sperre(self, shape, name=""): self.sperr.append((_bb(shape), shape, name))
    def _frei(self, sh, skip=()):
        b = _bb(sh)
        for nm, p in self.PR.items():
            if nm in skip: continue
            ob = obox(p, -0.05)
            if _olap(b, _bb(ob)) and _vol(sh, ob) > 2.0: return nm
        for bb, s, nm in self.sperr:
            if _olap(b, bb) and _vol(sh, s) > 2.0: return nm or "Sperrkoerper"
        return None
    def _lage(self, pts):
        """'wand' (zwischen Innen- und Aussenflaeche der Profile), 'sockel', 'dach', 'kammer' oder None (ausserhalb)."""
        if any((not self.pip(q, self.ao)) or q[2] < self.zb - 0.2 or q[2] > self.zt + 0.2 for q in pts): return None
        if all(not self.pip(q, self.ai) for q in pts): return "wand"
        if all(q[2] <= self.zsock + 0.2 for q in pts): return "sockel"
        if all(q[2] >= self.zdach - 0.2 for q in pts): return "dach"
        return "kammer"
    # ------------------------------------------------------------ rechtwinkliger Stoss: Bosch-Winkel
    def winkel(self, mn, end, cn, soll=2, erlaubt=("wand", "sockel", "dach"), verbot=()):
        M, C = self.PR[mn], self.PR[cn]; E, a = ende(M, end); R = M["mR"]; hx, hy = hxy(M); kand = []
        for nl, h, ax, lats in ((R[:, 0], hx, R[:, 1], _slots(hy)), (-R[:, 0], hx, R[:, 1], _slots(hy)), (R[:, 1], hy, R[:, 0], _slots(hx)), (-R[:, 1], hy, R[:, 0], _slots(hx))):
            for s in lats:
                O = E + nl * h + ax * s
                if on_slot(C, O + nl * 25.0) is None or on_slot(M, O - a * 25.0, rand=6.0) is None: continue
                Rw, tw = frame(O, nl, np.cross(a, nl)); kb = box(-19, 19, -36, -0.3, 0.3, 36).moved(loc(Rw, tw)); pts = [Rw @ np.array([x, y, z]) + tw for x in (-18.5, 18.5) for y in (-35.5, -0.5) for z in (0.5, 35.5)]; lg = self._lage(pts)
                if lg is None or lg not in erlaubt or tuple(np.round(nl, 2)) in [tuple(np.round(v, 2)) for v in verbot]: continue
                kand.append((0 if lg == "wand" else 1 if lg in ("sockel", "dach") else 2, -abs(float(nl @ EZ)), O, nl, kb, lg))
        kand.sort(key=lambda k: (k[0], k[1])); got = 0
        for pr, _, O, nl, kb, lg in kand:
            if got >= soll: break
            hit = self._frei(kb, skip=(mn, cn))
            if hit: continue
            self.n += 1; nm = f"Winkel_{mn}_{'E' if end else 'A'}{got + 1}"; self.A.winkel(nm, O, nl, a); self.A.parts[-1].update(src="Kaufteil", stoss=(mn, cn), lage=lg); self.sperre(kb, nm); got += 1
        self.log.append((mn, end, cn, "Winkel", got, soll)); return got
    # ------------------------------------------------------------ schraeger Stoss: gedruckter Stirnblock
    def stirnblock(self, mn, end, cns, ohr="hoch", seite=None, zohr=(True, True), smax=150.0, text=""):
        """Stirnblock zwischen dem Ende der Strebe mn und den Traegern cns.  ohr = 'hoch': Ohren ueber / unter der Strebe an den Nuten senkrechter Traeger;
        ohr = 'seite': Lasche neben der Strebe an einem waagrechten Traeger (seite = Richtung entlang der Traegerflaeche)."""
        A = self.A; M = self.PR[mn]; E, a = ende(M, end); R = M["mR"]; hx, hy = hxy(M); x0 = R[:, 0]; y0 = np.cross(a, x0); Rb = np.column_stack([x0, y0, a]); Cs = [self.PR[c] for c in cns]
        def treffer(lx, ly):
            o = E + x0 * lx + y0 * ly; ts = [ray_box(o, a, c) for c in Cs]; ts = [t for t in ts if t is not None]; return min(ts) if ts else None
        hits = [treffer(lx, ly) for ly in np.linspace(-hy + 0.2, hy - 0.2, 21) for lx in np.linspace(-hx + 0.2, hx - 0.2, 21 if abs(x0[2]) < 0.5 else 3)]; hh = [h for h in hits if h is not None]; S = min(smax, max(hh) + 0.5)
        body = box(-hx, hx, -hy, hy, 0.0, S).moved(loc(Rb, E))
        for nm, p in self.PR.items():
            if nm == mn: continue
            ob = obox(p, 0.1)
            if _olap(_bb(body), _bb(ob)): body = body.cut(ob)
        body = body.intersect(self.aussen); sol = body.Solids(); probe = [E + a * 0.7 + y0 * ly for ly in (0.0, -hy + 2, hy - 2, -hy / 2, hy / 2)]
        body = max(sol, key=lambda s: (sum(s.isInside(cq.Vector(*q)) for q in probe), s.Volume()))
        zc = float(E[2]); hz = hx if abs(x0[2]) > 0.9 else hy; zlo, zhi = zc - hz, zc + hz; scr = []; tools = []
        # ---- Stirnschrauben M12 in die Kernbohrungen der Strebe (Kopf in einer Tasche auf der Traegerseite)
        nax = 0
        for lx in _slots(hx):
            th = treffer(lx, 0.0)
            if th is None or th < 12.5: continue
            o = E + x0 * lx + a * 6.0; tools += [cyl(E + x0 * lx - a * 1.0, o + a * 0.5, 6.6), cyl(o, o + a * (S + 2.0), 11.5)]; scr.append(("ax", o, a)); nax += 1
        # ---- Ohren / Laschen
        noh = 0
        if ohr == "hoch":
            for c in Cs:
                Rc = c["mR"]; chx, chy = hxy(c)
                if abs(Rc[2, 2]) < 0.9: continue
                for nl, h, ax, lats in ((Rc[:, 0], chx, Rc[:, 1], _slots(chy)), (-Rc[:, 0], chx, Rc[:, 1], _slots(chy)), (Rc[:, 1], chy, Rc[:, 0], _slots(chx)), (-Rc[:, 1], chy, Rc[:, 0], _slots(chx))):
                    for s in lats:
                        q = c["mt"] + nl * h + ax * s; q = np.array([q[0], q[1], zc])
                        if sum(body.isInside(cq.Vector(*(q + nl * 3.5 + ax * d))) for d in (-9.0, 0.0, 9.0)) < 3: continue
                        Ro = np.column_stack([ax, np.cross(EZ, ax), EZ])
                        if np.cross(EZ, ax) @ nl < 0: Ro = np.column_stack([-ax, np.cross(EZ, -ax), EZ])
                        for ob_, (z0, z1) in zip(zohr, ((zhi, zhi + 26.0), (zlo - 26.0, zlo))):
                            if not ob_ or z0 < c["mt"][2] + 1.0 or z1 > c["mt"][2] + c["plen"] - 1.0 or z0 < self.zb - 0.1 or z1 > self.zt + 0.1: continue
                            e = None
                            for hw in (14.0, 10.0):                    # Ohr 28 breit; wo daneben etwas sitzt (Laterne, Schiene), 20 breit
                                e_ = box(-hw, hw, 0.1, 8.0, z0, z1).moved(loc(Ro, np.array([q[0], q[1], 0.0]))).intersect(self.aussen)
                                if e_.Volume() >= 0.8 * 2 * hw * 7.9 * 26 and not self._frei(e_, skip=(mn,)): e = e_; break
                            if e is None: continue
                            zm = 0.5 * (z0 + z1); pf = np.array([q[0], q[1], zm]); body = body.fuse(e); tools.append(cyl(pf - nl * 1.0, pf + nl * 9.0, 3.3)); scr.append(("nut", pf, nl, EZ, 8.0)); noh += 1; self.sperre(e, mn + "_Ohr")
        else:
            c = Cs[0]; th = treffer(0.0, 0.0); ph = E + a * th; r = on_face(c, ph); nl = r[0]; sd = np.asarray(seite, float); sd = sd - (sd @ nl) * nl; sd /= np.linalg.norm(sd); up = np.cross(nl, sd)
            if up[2] < 0: up = -up
            # Punkt auf der Traegerflaeche am Rand der Strebe
            edge = max((E + y0 * ly for ly in (-hy, hy)), key=lambda q: float(q @ sd)); t_e = ray_box(edge - a * 60.0, a, c); pe = edge - a * 60.0 + a * t_e; cz = c["mt"][2] if abs(c["mR"][2, 2]) < 0.9 else zc; chx, chy = hxy(c); hzc = chx if abs(c["mR"][:, 0][2]) > 0.9 else chy
            z0, z1 = min(zlo, cz - hzc), max(zhi, cz + hzc); w = np.cross(sd, nl); sgn = 1.0 if w[2] > 0 else -1.0; Rf = np.column_stack([sd, nl, w])
            p0 = np.array([pe[0], pe[1], 0.0]); e = box(-10.0, 34.0, 0.1, 8.0, min(sgn * z0, sgn * z1), max(sgn * z0, sgn * z1)).moved(loc(Rf, p0))
            e = e.intersect(self.aussen)
            for nm, p in self.PR.items():
                ob = obox(p, 0.1)
                if _olap(_bb(e), _bb(ob)): e = e.cut(ob)
            e = max(e.Solids(), key=lambda s: s.Volume()); body = body.fuse(e)
            slz = [cz + s for s in _slots(hzc)]
            for zs in slz:
                pf = np.array([pe[0], pe[1], zs]) + sd * 19.0
                if on_slot(c, pf) is None: continue
                tools.append(cyl(pf - nl * 1.0, pf + nl * 9.0, 3.3)); scr.append(("nut", pf, nl, c["mR"][:, 2], 8.0)); noh += 1
            self.sperre(e, mn + "_Lasche")
        for t_ in tools: body = body.cut(t_)
        bbb = _bb(body)
        for (b_, sh_, nm_) in self.sperr:                    # v15: gegen schon gesetzte Stirnbloecke / Ohren anderer Stoesse freischneiden (Nachbarn am Turm A / B)
            if (nm_.startswith("Stirnblock_") or nm_.endswith(("_Ohr", "_Lasche"))) and nm_ not in (mn + "_Ohr", mn + "_Lasche") and _olap(bbb, b_):
                try:
                    if body.intersect(sh_).Volume() > 0.5: body = body.cut(sh_)
                except Exception: pass
        if len(body.Solids()) > 1: body = max(body.Solids(), key=lambda s_: s_.Volume())
        body = body.clean(); nm = f"Stirnblock_{mn}_{'E' if end else 'A'}"
        A.add(nm, "Verbinder", body, col="druck", bez=f"Stirnblock (gedruckt) fuer den schraegen Stoss {mn} -> {' / '.join(cns)}: {nax} x M12 in die Kernbohrung der Strebe, {noh} x M6 in Nutensteine" + (", " + text if text else ""), **DR)
        A.parts[-1].update(stoss=(mn, tuple(cns)), nax=nax, noh=noh); self.teile.append(A.parts[-1]); self.sperre(body, nm); k = 0
        for s in scr:
            k += 1
            if s[0] == "ax": A.screw(f"Schraube_{nm}_{k}", "M12", 25, s[1], s[2], "iso7380_1", False)
            else: A.slot_joint(f"Schraube_{nm}_{k}", "M6", 16, s[1], s[2], s[3], s[4])
        self.log.append((mn, end, tuple(cns), "Stirnblock", nax, noh)); return A.parts[-1]
    # ------------------------------------------------------------ Turmfuss: Fussplatte Stahl 8, gelasert
    def fussplatte(self, tn, cns, t=8.0, n=4, rmax=62.0):
        A = self.A; T = self.PR[tn]; R = T["mR"]; c0 = T["mt"]; z1 = float(c0[2]); z0 = z1 - t; hx, hy = hxy(T); fp = [(c0 + R[:, 0] * sx * (hx + 3.0) + R[:, 1] * sy * (hy + 3.0))[:2] for sx in (-1, 1) for sy in (-1, 1)]; kand = []
        def dist_fp(q):
            l = R.T @ (np.array([q[0], q[1], z1]) - c0); dx = max(abs(l[0]) - hx, 0.0); dy = max(abs(l[1]) - hy, 0.0); return math.hypot(dx, dy) if (dx > 0 or dy > 0) else -min(hx - abs(l[0]), hy - abs(l[1]))
        for cn in cns:
            c = self.PR[cn]; Rc = c["mR"]; chx, chy = hxy(c)
            for nl, h, ax, lats in ((Rc[:, 0], chx, Rc[:, 1], _slots(chy)), (-Rc[:, 0], chx, Rc[:, 1], _slots(chy)), (Rc[:, 1], chy, Rc[:, 0], _slots(chx)), (-Rc[:, 1], chy, Rc[:, 0], _slots(chx))):
                if nl[2] < 0.9: continue
                for s in lats:
                    for zl in np.arange(10.0, c["plen"] - 9.9, 2.5):
                        q = c["mt"] + nl * h + ax * s + Rc[:, 2] * zl; d = dist_fp(q)
                        if abs(q[2] - z0) > 0.3 or d < 13.0 or d > rmax: continue
                        if not all(self.pip(q[:2] + 11.0 * np.array([math.cos(w), math.sin(w)]), self.ao) for w in np.arange(0, 6.28, 0.785)): continue
                        kand.append((q, Rc[:, 2], cn))
        if not kand: self.log.append((tn, 0, tuple(cns), "Fussplatte", 0, 0)); return None
        # n Punkte moeglichst gleichmaessig um den Turm
        ang = lambda q: math.atan2(*(R.T @ (q - c0))[[1, 0]]); sel = []
        for k in range(n):
            best = None
            for q, al, cn in kand:
                if any(np.linalg.norm(q - s[0]) < 26.0 for s in sel): continue
                sc = min([abs((ang(q) - ang(s[0]) + math.pi) % (2 * math.pi) - math.pi) for s in sel] or [9.0]) - 0.004 * dist_fp(q)
                if best is None or sc > best[0]: best = (sc, q, al, cn)
            if best is None: break
            sel.append(best[1:])
        pts = list(fp)
        for q, al, cn in sel: pts += [q[:2] + 13.0 * np.array([math.cos(w), math.sin(w)]) for w in np.arange(0, 6.28, 0.39)]
        pl = prism(F.hull2(pts), z0, z1).intersect(self.aussen)
        for nm, p in self.PR.items():
            if nm == tn or p["mt"][2] > z0 + 0.1 and abs(p["mR"][2, 2]) > 0.9: pass
            ob = obox(p, 0.15)
            if nm != tn and _olap(_bb(pl), _bb(ob)) and _vol(pl, ob) > 1.0: pl = pl.cut(ob)
        pl = max(pl.Solids(), key=lambda s: s.Volume())
        for q, al, cn in sel: pl = pl.cut(cyl(q - EZ * 1, q + EZ * (t + 1), 4.5)).cut(cq.Solid.makeCone(4.5, 9.0, 4.6, cq.Vector(q[0], q[1], z1 - 4.5), cq.Vector(0, 0, 1)))
        for lx in _slots(hx):
            q = c0 + R[:, 0] * lx; pl = pl.cut(cyl((q[0], q[1], z0 - 1), (q[0], q[1], z1 + 1), 6.6)).cut(cq.Solid.makeCone(13.0, 6.6, 6.5, cq.Vector(q[0], q[1], z0 - 0.1), cq.Vector(0, 0, 1)))
        nm = f"Fussplatte_{tn}"; A.add(nm, "Verbinder", pl.clean(), col="#6F7780", bez=f"Fussplatte unter {tn}: Stahl S235 8 mm, Laserteil verzinkt; 2 x Senkung M12 (in die Kernbohrungen des Turms), {len(sel)} x Senkung M8 (Nutensteine im Sockel)", mat="Stahl S235 verzinkt", src="Fertigungsteil (Laserblech)")
        A.parts[-1].update(wk="stahl", stoss=(tn, tuple(cns))); self.teile.append(A.parts[-1])
        for k, (q, al, cn) in enumerate(sel): A.slot_joint(f"Schraube_{nm}_{k + 1}", "M8", 20, q, EZ, al, t, typ="iso10642")
        for k, lx in enumerate(_slots(hx)): q = c0 + R[:, 0] * lx; A.screw(f"Schraube_{nm}_Turm_{k + 1}", "M12", 30, (q[0], q[1], z0), -EZ, "iso10642", False)
        self.sperre(box(-200, 200, -200, 200, z0, z1).moved(loc(t=(c0[0], c0[1], 0))).intersect(pl), nm); self.log.append((tn, 0, tuple(cns), "Fussplatte", 2, len(sel))); return A.parts[-1]
def on_face(p, P, tol=0.6):
    """Flaeche des Profils p, auf der der Weltpunkt P liegt -> (Normale, Nutrichtung)."""
    l = p["mR"].T @ (np.asarray(P, float) - p["mt"]); hx, hy = hxy(p); R = p["mR"]
    if abs(abs(l[0]) - hx) < tol: return np.sign(l[0]) * R[:, 0], R[:, 2]
    if abs(abs(l[1]) - hy) < tol: return np.sign(l[1]) * R[:, 1], R[:, 2]
    if l[2] < tol: return -R[:, 2], R[:, 0]
    return R[:, 2], R[:, 0]
def pip(pt, poly):
    x, y = pt[0], pt[1]; ins = False; n = len(poly)
    for i in range(n):
        x1, y1 = poly[i][:2]; x2, y2 = poly[(i + 1) % n][:2]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: ins = not ins
    return ins
def anlegen(p_fix, p_guess, kind, up, Cs, g):
    """Endpunkt einer Strebe (von p_fix nach p_guess gerichtet) so, dass ihr gerade gesaegtes Ende den Traegern Cs bis auf g nahe kommt."""
    p_fix = np.asarray(p_fix, float); p_guess = np.asarray(p_guess, float); a = (p_guess - p_fix) / np.linalg.norm(p_guess - p_fix); R, t = frame(p_guess, a, up); hx, hy = (40.0, 20.0) if "40x80" in kind else (20.0, 20.0); best = None
    for lx in np.linspace(-hx, hx, 5):
        for ly in np.linspace(-hy, hy, 41):
            o = p_guess + R[:, 0] * lx + R[:, 1] * ly
            for c in Cs:
                th = ray_box(o, a, c)
                if th is not None and (best is None or th < best): best = th
    assert best is not None, "kein Traeger in Verlaengerung der Strebe"
    return p_guess + a * (best - g)
