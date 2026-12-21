"""Issue 17 Punkt 15: Bild -> Stiftlinien, sechs Verfahren im Vergleich (Python + OpenCV, nur Studie).
Ausgabe je Bild und Verfahren: Linien in mm (Breite 180 mm), Kennzahlen, Vorschau. python verfahren.py <bild...>"""
import sys, math, json, time
import numpy as np, cv2
W_MM, PEN = 180.0, 0.5            # Zeichnungsbreite, Strichbreite
V_DRAW, V_TRAVEL, T_LIFT = 60.0, 150.0, 0.4   # mm/s, mm/s, s je Absetzen (Annahmen)

def laden(p, w=360):
    g = cv2.imread(p, cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255.0
    h = int(round(g.shape[0] * w / g.shape[1])); return cv2.resize(g, (w, h), interpolation=cv2.INTER_AREA)

def px2mm(lines, g):
    s = W_MM / g.shape[1]; return [np.asarray(l, np.float32) * s for l in lines if len(l) > 1]

# ---------- Verfahren
def konturen(g):
    """M1 Kanten (Canny) -> Konturzuege, vereinfacht (Douglas-Peucker 0,5 px)"""
    e = cv2.Canny((g * 255).astype(np.uint8), 40, 120)
    cs, _ = cv2.findContours(e, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    out = []
    for c in cs:
        if cv2.arcLength(c, False) < 6: continue
        a = cv2.approxPolyDP(c, 0.5, False)[:, 0, :].astype(np.float32); out.append(a)
    return out
def schraffur(g, abstand=4.0):
    """M2 Kreuzschraffur: bis 4 Lagen (0, 90, 45, 135 Grad), je dunkler desto mehr Lagen"""
    gb = cv2.GaussianBlur(g, (0, 0), 1.5); h, w = g.shape; out = []
    for k, (ang, thr) in enumerate(((0, .8), (90, .6), (45, .4), (135, .2))):
        a = math.radians(ang); d = np.array([math.cos(a), math.sin(a)]); n = np.array([-d[1], d[0]])
        R = math.hypot(w, h); c = np.array([w / 2, h / 2])
        for o in np.arange(-R / 2, R / 2, abstand):
            t = np.arange(-R / 2, R / 2, 0.5); P = c + n * o + t[:, None] * d
            ok = (P[:, 0] >= 0) & (P[:, 0] < w - 1) & (P[:, 1] >= 0) & (P[:, 1] < h - 1)
            v = np.zeros(len(P), bool); Pi = P[ok].astype(int); v[ok] = gb[Pi[:, 1], Pi[:, 0]] < thr
            # Laeufe von v als Linien
            idx = np.flatnonzero(np.diff(np.r_[0, v.astype(int), 0]))
            for s, e in zip(idx[::2], idx[1::2]):
                if e - s > 3: out.append(P[[s, e - 1]].astype(np.float32))
    return out
def wellen(g, abstand=4.0, amp=1.8, per=1.2):
    """M3 Wellenlinien: waagrechte Zeilen, Ausschlag und Frequenz nach Dunkelheit (wie png2plot.js 'Wellen')"""
    gb = cv2.GaussianBlur(g, (0, 0), 1.5); h, w = g.shape; out = []
    for y in np.arange(abstand / 2, h - 1, abstand):
        x = np.arange(0, w - 1, 0.25); dk = 1 - gb[int(y), x.astype(int)]
        ph = np.cumsum(2 * math.pi / per * dk * 0.25 + 1e-3); yy = y + amp * dk * np.sin(ph)
        out.append(np.c_[x, yy].astype(np.float32))
    return out
def spirale(g, abstand=4.0, amp=1.8, per=1.0):
    """M4 eine Spirale von innen nach aussen, moduliert wie M3: ein einziger Strich ohne Absetzen"""
    gb = cv2.GaussianBlur(g, (0, 0), 1.5); h, w = g.shape; c = np.array([w / 2, h / 2]); rmax = math.hypot(w, h) / 2
    th = 0.0; pts = []; ph = 0.0; inside_any = False
    while True:
        r = abstand * th / (2 * math.pi)
        if r > rmax: break
        p = c + r * np.array([math.cos(th), math.sin(th)])
        if 0 <= p[0] < w - 1 and 0 <= p[1] < h - 1:
            dk = 1 - gb[int(p[1]), int(p[0])]; ph += 2 * math.pi / per * dk * 0.25
            q = c + (r + amp * dk * math.sin(ph)) * np.array([math.cos(th), math.sin(th)]); pts.append(q)
        else:
            if len(pts) > 1: yield_l = True
            pts.append(None)
        th += 0.25 / max(r, 1.0)
    out, cur = [], []
    for p in pts:
        if p is None:
            if len(cur) > 1: out.append(np.asarray(cur, np.float32))
            cur = []
        else: cur.append(p)
    if len(cur) > 1: out.append(np.asarray(cur, np.float32))
    return out
def tsp(g, n=12000, seed=1):
    """M5 TSP-Linie: Punkte nach Dunkelheit verteilt, zu einem Weg verbunden (naechster Nachbar + 2-opt kurz)"""
    rng = np.random.default_rng(seed); gb = cv2.GaussianBlur(g, (0, 0), 1.0); h, w = g.shape
    p = (1 - gb).ravel() ** 2.2; p /= p.sum(); idx = rng.choice(len(p), n, p=p)
    P = np.c_[idx % w, idx // w].astype(np.float32) + rng.random((n, 2), dtype=np.float32)
    from scipy.spatial import cKDTree
    used = np.zeros(n, bool); order = [0]; used[0] = True; tree = cKDTree(P)
    for _ in range(n - 1):
        k = 8
        while True:
            d, j = tree.query(P[order[-1]], k=min(k, n))
            j = [x for x in np.atleast_1d(j) if not used[x]]
            if j: break
            if k >= n: j = [np.flatnonzero(~used)[0]]; break
            k *= 4
        order.append(j[0]); used[j[0]] = True
    return [P[order]]
def xdog(g):
    """M6 XDoG-Strichbild (Kanten wie gezeichnet) -> Skelett -> Zuege"""
    gb1 = cv2.GaussianBlur(g, (0, 0), 1.0); gb2 = cv2.GaussianBlur(g, (0, 0), 1.6)
    d = gb1 - 0.98 * gb2; e = (d < -0.01).astype(np.uint8) * 255
    e = cv2.morphologyEx(e, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    sk = cv2.ximgproc.thinning(e) if hasattr(cv2, "ximgproc") else e
    cs, _ = cv2.findContours(sk, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    return [cv2.approxPolyDP(c, 0.6, False)[:, 0, :].astype(np.float32) for c in cs if cv2.arcLength(c, False) > 8]
VERF = [("M1 Konturen", konturen), ("M2 Kreuzschraffur", schraffur), ("M3 Wellenlinien", wellen), ("M4 Spirale", spirale), ("M5 TSP-Linie", tsp), ("M6 XDoG-Strich", xdog)]

# ---------- Reihenfolge, Kennzahlen, Vorschau
def ordnen(L):
    """naechster Nachbar ueber Anfang/Ende, Zuege duerfen umgedreht werden"""
    if not L: return L
    rest = list(range(len(L))); out = []; pos = np.zeros(2, np.float32)
    S = np.array([l[0] for l in L]); E = np.array([l[-1] for l in L])
    alive = np.ones(len(L), bool)
    for _ in range(len(L)):
        ds = np.linalg.norm(S - pos, axis=1); de = np.linalg.norm(E - pos, axis=1); ds[~alive] = de[~alive] = 1e18
        i = int(np.argmin(np.minimum(ds, de))); l = L[i] if ds[i] <= de[i] else L[i][::-1]
        out.append(l); alive[i] = False; pos = l[-1]
    return out
def kennzahlen(L):
    zeichnen = sum(float(np.linalg.norm(np.diff(l, axis=0), axis=1).sum()) for l in L)
    leer = sum(float(np.linalg.norm(L[i + 1][0] - L[i][-1])) for i in range(len(L) - 1))
    t = zeichnen / V_DRAW + leer / V_TRAVEL + len(L) * T_LIFT
    return dict(striche=len(L), zeichnen_m=round(zeichnen / 1000, 2), leerweg_m=round(leer / 1000, 2), zeit_min=round(t / 60, 1))
def rendern(L, shape_mm, px_mm=4):
    h = int(shape_mm[1] * px_mm); w = int(shape_mm[0] * px_mm); im = np.full((h, w), 255, np.uint8)
    for l in L: cv2.polylines(im, [np.round(l * px_mm).astype(np.int32)], False, 0, max(1, int(round(PEN * px_mm))), cv2.LINE_AA)
    return im
def aehnlich(im, g):
    """Grauwert-Aehnlichkeit: beide auf 1,5 mm unscharf, Korrelation"""
    a = cv2.resize(im.astype(np.float32) / 255, (g.shape[1], g.shape[0]), interpolation=cv2.INTER_AREA)
    a = cv2.GaussianBlur(a, (0, 0), 1.5); b = cv2.GaussianBlur(g, (0, 0), 1.5)
    return round(float(np.corrcoef(a.ravel(), b.ravel())[0, 1]), 3)

if __name__ == "__main__":
    res = {}
    for p in sys.argv[1:]:
        g = laden(p); name = p.rsplit("/", 1)[-1].split(".")[0]; res[name] = {}
        size = (W_MM, W_MM * g.shape[0] / g.shape[1]); tiles = []
        for vn, f in VERF:
            t0 = time.time(); L = ordnen(px2mm(f(g), g)); dt = time.time() - t0
            im = rendern(L, size); k = kennzahlen(L); k["aehnlich"] = aehnlich(im, g); k["rechenzeit_s"] = round(dt, 1)
            res[name][vn] = k; cv2.imwrite("%s_%s.png" % (name, vn.split()[0]), im)
            t = cv2.resize(im, (360, int(360 * im.shape[0] / im.shape[1])), interpolation=cv2.INTER_AREA)
            t = cv2.copyMakeBorder(t, 34, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
            cv2.putText(t, vn, (6, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, 0, 1, cv2.LINE_AA)
            cv2.putText(t, "%d Striche, %.0f min, Aehnl. %.2f" % (k["striche"], k["zeit_min"], k["aehnlich"]), (6, 29), cv2.FONT_HERSHEY_SIMPLEX, 0.4, 60, 1, cv2.LINE_AA)
            tiles.append(t); print(name, vn, k, flush=True)
        o = cv2.resize((g * 255).astype(np.uint8), (360, tiles[0].shape[0] - 38)); o = cv2.copyMakeBorder(o, 34, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
        cv2.putText(o, "Vorlage", (6, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, 0, 1, cv2.LINE_AA)
        hmax = max(t.shape[0] for t in tiles + [o]); pad = lambda t: cv2.copyMakeBorder(t, 0, hmax - t.shape[0], 0, 0, cv2.BORDER_CONSTANT, value=255)
        row1 = np.hstack([pad(o)] + [pad(t) for t in tiles[:3]]); row2 = np.hstack([pad(np.full_like(o, 255))] + [pad(t) for t in tiles[3:]])
        cv2.imwrite("vergleich_%s.png" % name, np.vstack([row1, row2]))
    json.dump(res, open("vergleich.json", "w"), indent=1, ensure_ascii=False)
