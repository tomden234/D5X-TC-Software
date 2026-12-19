"""Geometrische Detailerkennung für den D5X-Slicer (nur numpy).

Klassen je Dreieck:
  1 FLAECHE    ebene Fläche
  2 RUNDUNG    Verrundung/Hohlkehle mit kleinem Radius (Übergang zwischen Flächen)
  3 LOCH       Bohrung/Loch (konkave Zylinder- oder Kegelfläche, rundum) inkl. Lochgrund
  4 SCHRIFT    erhabene oder vertiefte Schrift (mehrere gleichartige Reliefteile)
  5 LOGO       erhabenes oder vertieftes Relief mit komplexer Kontur
  6 KRUEMMUNG  sonstige gekrümmte Fläche (große Radien, Freiform, Zapfen)
Ablauf (Details im Bericht, Abschnitt Methode):
  A) Ebenen: Dreiecke über Kanten mit Knickwinkel < a_flach verbinden, Ebenheit prüfen.
  B) Gekrümmte Stücke: restliche Dreiecke über Kanten < a_scharf verbinden.
     Je Stück Achse per Normalen-Kovarianz, Kreis/Kegel-Passung der Normalenlinien,
     vorzeichenbehafteter Radius (konkav < 0) und Umfangsabdeckung.
  C) Relief: Bereiche neben großen Basisebenen mit kleiner Höhe -> Schrift (Gruppe
     ähnlicher, nahe beieinander liegender Teile) oder Logo (komplexe Kontur).
  D) Lochgründe, Glätten unklarer Dreiecke.
"""
from __future__ import annotations

import numpy as np

KLASSEN = ["UNBEKANNT", "FLAECHE", "RUNDUNG", "LOCH", "SCHRIFT", "LOGO", "KRUEMMUNG"]
FLAECHE, RUNDUNG, LOCH, SCHRIFT, LOGO, KRUEMMUNG = 1, 2, 3, 4, 5, 6
FARBEN = {0: "#888888", 1: "#9aa5b1", 2: "#2f9e44", 3: "#1971c2", 4: "#e8590c",
          5: "#c2255c", 6: "#f2c94c"}

# name: (standard, min, max, ganzzahlig, log-skaliert, beschreibung)
PARAMETER = {
    "a_flach":          (0.5, 0.05, 5.0, False, True, "Knickwinkel [°], unter dem Dreiecke zur selben Ebene gehören"),
    "plan_tol":         (2.0, 0.2, 10.0, False, True, "max. Normalenabweichung [°] innerhalb einer Ebene"),
    "a_scharf":         (35.0, 8.0, 70.0, False, False, "Knickwinkel [°], ab dem eine Kante scharf ist"),
    "flaeche_min":      (1.0, 0.02, 50.0, False, True, "Mindestgröße [mm²] einer Ebene"),
    "facette_rand":     (0.45, 0.1, 0.95, False, False, "Anteil flacher Knicke am Rand, ab dem eine Ebene Facette sein kann"),
    "facette_verh":     (2.5, 1.0, 10.0, False, True, "max. Breite Facette / Breite Nachbarfacetten"),
    "basis_min_abs":    (40.0, 4.0, 1000.0, False, True, "Mindestgröße [mm²] einer Basisebene für Relief"),
    "basis_min_rel":    (0.01, 0.001, 0.2, False, True, "Mindestanteil an Gesamtfläche einer Basisebene"),
    "basis_insel_rel":  (0.25, 0.01, 1.0, False, True, "Taschenboden/Plateau zählt nur als Basis ab diesem Anteil der größten Ebene"),
    "rev_tol":          (0.06, 0.005, 0.3, False, True, "Streuung n·Achse für Dreh-Flächen"),
    "fit_tol":          (0.08, 0.005, 0.5, False, True, "rel. Restfehler der Kreis-Passung"),
    "loch_abdeckung":   (300.0, 150.0, 359.0, False, False, "Mindest-Umfang [°] für ein Loch"),
    "loch_dmax":        (40.0, 3.0, 200.0, False, True, "max. Lochdurchmesser [mm]"),
    "rund_rmax":        (6.0, 0.3, 30.0, False, True, "max. Radius [mm] einer Verrundung"),
    "rund_abdeckung":   (200.0, 45.0, 359.0, False, False, "max. Umfang [°] einer Verrundung"),
    "relief_hmin":      (0.12, 0.02, 1.0, False, True, "min. Reliefhöhe [mm]"),
    "relief_hmax":      (3.0, 0.4, 12.0, False, True, "max. Reliefhöhe [mm]"),
    "glyph_lmax":       (40.0, 3.0, 80.0, False, True, "max. Zeichengröße [mm]"),
    "text_nmin":        (2, 2, 8, True, False, "min. Zeichenzahl für Schrift"),
    "text_cv_max":      (0.6, 0.1, 2.0, False, False, "max. Größenstreuung der Zeichen"),
    "text_vielfalt":    (0.04, 0.0, 0.5, False, False, "min. Formvielfalt (gegen Noppenraster)"),
    "text_ausreisser":  (2.2, 1.1, 4.0, False, False, "max. Größenfaktor eines Zeichens zum Median"),
    "text_strich_tol":  (1.2, 0.1, 3.0, False, True, "max. rel. Abweichung der Strichbreite zum Median"),
    "text_linie":       (0.45, 0.05, 1.0, False, False, "max. Breite/Länge der Zeichenanordnung (Zeile statt Raster)"),
    "text_abstand":     (2.0, 0.6, 6.0, False, False, "max. Abstand Zeichen/Zeichengröße"),
    "logo_komplex":     (1.25, 0.8, 3.0, False, False, "min. Umfang / Umfang des umschließenden Rechtecks für Logos"),
    "logo_fuell":       (0.55, 0.1, 0.95, False, False, "max. Füllgrad im umschließenden Rechteck für Logos"),
    "logo_lmin":        (4.0, 0.5, 40.0, False, True, "min. Logogröße [mm]"),
    "logo_lmax":        (80.0, 8.0, 300.0, False, True, "max. Reliefgröße [mm]"),
    "zyl_rmin":         (6.0, 1.0, 100.0, False, True, "min. Radius [mm] einer gewölbten Basis für Schrift/Logo"),
    "glaetten":         (2, 0, 4, True, False, "Glättungsdurchgänge für unklare Dreiecke"),
    "basis_tol":        (0.03, 0.005, 0.3, False, True, "max. Höhe [mm] über der Basis, bis zu der eine Fläche im Buchstaben (Innenraum von P, O, A) zur Basis gehört"),
}


def standard_parameter() -> dict:
    return {k: v[0] for k, v in PARAMETER.items()}


# ----------------------------------------------------------- Hilfsfunktionen

def komponenten(n: int, a, b):
    """Zusammenhangskomponenten (vektorisiertes Union-Find). Gibt Labels 0..k-1."""
    p = np.arange(n)
    a = np.asarray(a)
    b = np.asarray(b)
    while len(a):
        ra, rb = p[a], p[b]
        m = ra != rb
        if not m.any():
            break
        a, b, ra, rb = a[m], b[m], ra[m], rb[m]
        lo = np.minimum(ra, rb)
        hi = np.maximum(ra, rb)
        p[hi] = lo
        while True:
            pp = p[p]
            if np.array_equal(pp, p):
                break
            p = pp
    _, lab = np.unique(p, return_inverse=True)
    return lab.reshape(-1)


def gsum(g, w, k):
    return np.bincount(g, weights=w, minlength=k)


def gruppen_median(g, wert, gewicht, k):
    """Gewichteter Median je Gruppe (NaN wenn leer)."""
    out = np.full(k, np.nan)
    if len(g) == 0:
        return out
    o = np.lexsort((wert, g))
    g, wert, gewicht = g[o], wert[o], gewicht[o]
    cs = np.cumsum(gewicht)
    start = np.r_[0, np.nonzero(np.diff(g))[0] + 1]
    ende = np.r_[start[1:], len(g)]
    vor = np.where(start > 0, cs[start - 1], 0.0)
    halb = vor + 0.5 * (cs[ende - 1] - vor)
    pos = np.searchsorted(cs, halb)
    pos = np.clip(pos, start, ende - 1)
    out[g[start]] = wert[pos]
    return out


def _basis(e):
    """Zwei Einheitsvektoren senkrecht zu e (k,3)."""
    hilf = np.where(np.abs(e[:, :1]) < 0.9, np.array([[1.0, 0, 0]]), np.array([[0, 1.0, 0]]))
    u = np.cross(e, hilf)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    w = np.cross(e, u)
    return u, w


# ----------------------------------------------------------------- Erkennung

def erkenne(g: dict, P: dict | None = None, skala: float = 1.0, details: bool = False):
    """g: vorbereitete Netzdaten (netz.vorbereiten). skala: Testfaktor für Konsistenz.
    Gibt labels (uint8 je Dreieck) und optional Merkmale zurück."""
    if P is None:
        P = standard_parameter()
    n_ = g["n"]
    a = g["a"] * skala * skala
    c = g["c"] * skala
    V = g["V"] * skala
    F = g["F"]
    ef = g["ef"]
    ang = g["ewinkel"].astype(np.float64)
    elen = g["elaenge"] * skala
    g = dict(g, elaenge=elen)
    m = len(F)
    labels = np.zeros(m, np.uint8)
    merkmale = {"loecher": [], "rundungen": [], "schrift": [], "logos": []}
    if m == 0:
        return (labels, merkmale) if details else labels
    f1, f2 = ef[:, 0], ef[:, 1]
    gesamt = a.sum()

    # ---- A) Ebenen
    reg = komponenten(m, f1[ang < P["a_flach"]], f2[ang < P["a_flach"]])
    kr = reg.max() + 1
    ra = gsum(reg, a, kr)
    mn = np.stack([gsum(reg, a * n_[:, i], kr) for i in range(3)], 1)
    mn_len = np.linalg.norm(mn, axis=1)
    mn_u = mn / np.maximum(mn_len, 1e-30)[:, None]
    abw = np.degrees(np.arccos(np.clip((n_ * mn_u[reg]).sum(1), -1, 1)))
    max_abw = np.zeros(kr)
    np.maximum.at(max_abw, reg, abw)
    eben = max_abw <= P["plan_tol"]
    rc = np.stack([gsum(reg, a * c[:, i], kr) for i in range(3)], 1) / np.maximum(ra, 1e-30)[:, None]
    # Facetten gekrümmter Flächen (z. B. Bohrungswand aus 16 Streifen) sind auch eben,
    # gehören aber zur Krümmung: viele flache Knicke am Rand und ähnlich breit wie die Nachbarn.
    grenze = reg[f1] != reg[f2]
    flach_k = grenze & (ang < P["a_scharf"])
    r1, r2, el = reg[f1], reg[f2], elen
    rand_ges = gsum(r1[grenze], el[grenze], kr) + gsum(r2[grenze], el[grenze], kr)
    rand_fl = gsum(r1[flach_k], el[flach_k], kr) + gsum(r2[flach_k], el[flach_k], kr)
    breite = np.where(rand_fl > 0, 2 * ra / np.maximum(rand_fl, 1e-30), np.inf)
    nb_breite = gruppen_median(np.r_[r1[flach_k], r2[flach_k]],
                               np.r_[breite[r2[flach_k]], breite[r1[flach_k]]],
                               np.r_[el[flach_k], el[flach_k]], kr)
    facette = (rand_fl >= P["facette_rand"] * np.maximum(rand_ges, 1e-30)) & (rand_fl > 0) & \
        (breite <= P["facette_verh"] * np.where(np.isnan(nb_breite), 0, nb_breite))
    gross_eben = eben & (ra >= P["flaeche_min"]) & ~facette
    # Radius-Einheit: ebene Regionen als Ganzes, sonst einzelnes Dreieck
    einheit = np.where(eben[reg], reg, kr + np.arange(m))
    ec = np.where(eben[reg][:, None], rc[reg], c)

    # ---- A2) Zylinder/Kegel aus unregelmäßigen Splitterdreiecken (CAD-Export): die Facetten
    # sind zu verschieden breit für die Facettenregel. Passt eine glatte Fläche (keine
    # scharfe Kante) aus mehreren Ebenen als Ganzes sauber auf eine Drehfläche, sind ihre
    # schmalen Ebenen Facetten. Keine Ebene darf dabei einen großen Teil der Fläche ausmachen.
    gm = ang < P["a_scharf"]
    glatt = komponenten(m, f1[gm], f2[gm])
    kg = glatt.max() + 1
    greg = np.zeros(kr, np.int64)
    greg[reg] = glatt  # Ebenen-Regionen liegen ganz in einer glatten Fläche (a_flach < a_scharf)
    ga = gsum(glatt, a, kg)
    n_ebenen = np.bincount(greg[gross_eben], minlength=kg)
    groesste_ebene = np.zeros(kg)
    np.maximum.at(groesste_ebene, greg[gross_eben], ra[gross_eben])
    kand_g = (n_ebenen >= 6) & (groesste_ebene <= 0.25 * ga)
    if kand_g.any():
        ti = np.nonzero(kand_g[glatt])[0]
        _, sg = np.unique(glatt[ti], return_inverse=True)
        sg = sg.reshape(-1)
        kk = sg.max() + 1
        swg = gsum(sg, a[ti], kk)
        d = _dreh_passung(sg, kk, a[ti], n_[ti], ec[ti], swg)
        passt = d["ok"] & (d["std"] <= P["rev_tol"]) & (d["rel"] <= min(P["fit_tol"], 0.07)) & (d["abdeckung"] >= P["rund_abdeckung"])
        facette_g = np.zeros(m, bool)
        # nur schmale Streifen (unter 20° des Umfangs); breite Flächen wie angesetzte Laschen bleiben
        facette_g[ti] = passt[sg] & (breite[reg[ti]] <= 0.35 * np.abs(d["R"][sg]))
        gross_eben &= ~np.bincount(reg[facette_g], minlength=kr).astype(bool)
    labels[gross_eben[reg]] = FLAECHE

    # ---- B) gekrümmte Stücke
    krumm = ~gross_eben[reg]
    km = krumm[f1] & krumm[f2] & (ang < P["a_scharf"])
    stueck = np.full(m, -1)
    idx_k = np.nonzero(krumm)[0]
    if len(idx_k):
        lokal = np.full(m, -1)
        lokal[idx_k] = np.arange(len(idx_k))
        lab = komponenten(len(idx_k), lokal[f1[km]], lokal[f2[km]])
        stueck[idx_k] = lab
    ks = stueck.max() + 1
    geo = None
    if ks > 0:
        geo = _krumm_stuecke(g, P, labels, merkmale, stueck, ks, krumm, km, einheit, ec,
                       n_, a, c, ang, f1, f2, eben, reg, ra)

    # ---- D1) Lochgründe: ebene Regionen, fast ganz von LOCH umrandet
    grenze = reg[f1] != reg[f2]
    if grenze.any():
        gf1, gf2, gl = f1[grenze], f2[grenze], elen[grenze]
        rand = gsum(reg[gf1], gl, kr) + gsum(reg[gf2], gl, kr)
        an_loch = gsum(reg[gf1], gl * (labels[gf2] == LOCH), kr) + gsum(reg[gf2], gl * (labels[gf1] == LOCH), kr)
        grund = eben & (rand > 0) & (an_loch >= 0.9 * rand) & (ra < 0.25 * gesamt)
        sel = grund[reg] & (labels != LOCH)
        labels[sel] = LOCH

    # ---- C) Relief: Schrift und Logos
    _relief(P, labels, merkmale, reg, kr, ra, eben, mn_u, rc, a, n_, V, F, f1, f2, elen, gesamt,
            ang, g["ekonkav"], geo, c)

    # ---- D2) unklare Dreiecke glätten
    for _ in range(int(P["glaetten"])):
        offen = labels == 0
        if not offen.any():
            break
        stimmen = np.zeros((m, 7))
        for x, y in ((f1, f2), (f2, f1)):
            s = offen[x] & (labels[y] > 0)
            np.add.at(stimmen, (x[s], labels[y[s]]), elen[s])
        best = stimmen.argmax(1)
        neu = offen & (stimmen.max(1) > 0)
        labels[neu] = best[neu]
    rest = labels == 0
    labels[rest & eben[reg]] = FLAECHE
    labels[rest & ~eben[reg]] = KRUEMMUNG

    if details:
        merkmale["duese"] = duesen_vorschlag(merkmale)
        return labels, merkmale
    return labels


def _krumm_stuecke(g, P, labels, merkmale, stueck, ks, krumm, km, einheit, ec,
                   n_, a, c, ang, f1, f2, eben, reg, ra):
    idx = np.nonzero(krumm)[0]
    s = stueck[idx]
    w = a[idx]
    nn = n_[idx]
    cc = ec[idx]  # Facetten-Mittelpunkt (ebene Region), sonst Dreiecksmittelpunkt
    sw = gsum(s, w, ks)
    anz = np.bincount(s, minlength=ks)

    # Kanten-Radius zwischen Einheiten (resolutionsunabhängig für Facetten)
    ke = km & (einheit[f1] != einheit[f2]) & (ang > 0.05)
    r_kante = np.full(ks, np.inf)
    if ke.any():
        e1, e2 = f1[ke], f2[ke]
        d = ec[e2] - ec[e1]
        rich = g["erichtung"][ke]
        d = d - (d * rich).sum(1, keepdims=True) * rich
        r = np.linalg.norm(d, axis=1) / np.radians(ang[ke])
        rm = gruppen_median(stueck[e1], r, g["elaenge"][ke], ks)
        r_kante = np.where(np.isnan(rm), np.inf, rm)

    d = _dreh_passung(s, ks, w, nn, cc, sw)
    ok, beste_std, rel, R, abdeckung = d["ok"], d["std"], d["rel"], d["R"], d["abdeckung"]
    e, u, v_, ox, oy = d["e"], d["u"], d["v"], d["ox"], d["oy"]

    dreh = ok & (beste_std <= P["rev_tol"]) & (rel <= P["fit_tol"]) & (anz >= 3)
    loch = dreh & (R < 0) & (abdeckung >= P["loch_abdeckung"]) & (2 * np.abs(R) <= P["loch_dmax"])
    radius = np.where(dreh, np.abs(R), r_kante)
    rund = ~loch & (radius <= P["rund_rmax"]) & ~(dreh & (abdeckung > P["rund_abdeckung"]))
    # Einzelstücke ohne Krümmungsinfo: kleine Ebenenreste -> Fläche
    leer = ~dreh & ~np.isfinite(r_kante)
    klasse = np.where(loch, LOCH, np.where(rund, RUNDUNG, KRUEMMUNG)).astype(np.uint8)
    klasse[leer] = 0
    neu = klasse[s]
    labels[idx] = neu
    # Reste aus ebenen (kleinen) Regionen ohne Krümmungsinfo
    labels[idx[(neu == 0) & eben[reg[idx]]]] = FLAECHE

    if P.get("_debug"):
        merkmale["_stuecke"] = dict(anz=anz, std=beste_std, rel=rel, R=R, abd=abdeckung, ok=ok, rk=r_kante, klasse=klasse)
    o3 = ox[:, None] * u + oy[:, None] * v_
    geo = {"stueck": stueck, "ks": ks, "dreh": dreh, "R": R, "e": e, "o3": o3, "flaeche": sw,
           "klasse": klasse}
    # Löcher zählen: Stücke auf derselben Achse (Bohrung + Senkung) sind ein Loch
    lk = np.nonzero(loch)[0][:300]
    if len(lk):
        el = e[lk] * np.sign(e[lk][:, 2:3] + 1e-9)
        ol = o3[lk]
        gleich_r = np.abs(el @ el.T) > 0.999
        d = ol[:, None, :] - ol[None, :, :]
        d = d - (d * el[:, None, :]).sum(2, keepdims=True) * el[:, None, :]
        nah = np.linalg.norm(d, axis=2) < 0.2 * np.minimum(np.abs(R[lk])[:, None], np.abs(R[lk])[None, :]) + 0.05
        ii, jj = np.nonzero(np.triu(gleich_r & nah, 1))
        gruppe = komponenten(len(lk), ii, jj)
        for z in np.unique(gruppe):
            t = lk[gruppe == z]
            k = t[np.argmin(np.abs(R[t]))]
            merkmale["loecher"].append({"d": round(float(2 * abs(R[k])), 3),
                                        "abdeckung": round(float(abdeckung[k]), 1),
                                        "achse": [round(float(x), 4) for x in e[k]], "teile": int(len(t))})
    for k in np.nonzero(rund)[0][:500]:
        merkmale["rundungen"].append({"r": round(float(radius[k]), 3), "flaeche": round(float(sw[k]), 2)})
    return geo




def _dreh_passung(s, ks, w, nn, cc, sw):
    """Dreh-Flächen-Passung je Gruppe s (0..ks-1): Achse e aus der Normalen-Kovarianz,
    Kreis der Normalenlinien in der Ebene senkrecht zu e, Radius R (konkav < 0),
    rel. Restfehler und Umfangsabdeckung [°]."""
    # Kovarianz der Normalen
    S = np.zeros((ks, 3, 3))
    for i in range(3):
        for j in range(i, 3):
            v = gsum(s, w * nn[:, i] * nn[:, j], ks) / np.maximum(sw, 1e-30)
            S[:, i, j] = v
            S[:, j, i] = v
    ew, ev = np.linalg.eigh(S)
    beste_e = None
    beste_std = None
    for k in (0, 2):
        e = ev[:, :, k]
        d = (nn * e[s]).sum(1)
        m1 = gsum(s, w * d, ks) / np.maximum(sw, 1e-30)
        m2 = gsum(s, w * d * d, ks) / np.maximum(sw, 1e-30)
        std = np.sqrt(np.maximum(m2 - m1 * m1, 0))
        if beste_e is None:
            beste_e, beste_std = e.copy(), std
        else:
            besser = std < beste_std
            beste_e[besser] = e[besser]
            beste_std = np.where(besser, std, beste_std)
    e = beste_e
    u, v_ = _basis(e)
    # 2D-Projektion
    eu, evv = u[s], v_[s]
    np_ = nn - (nn * e[s]).sum(1, keepdims=True) * e[s]
    npl = np.linalg.norm(np_, axis=1)
    gw = w * (npl > 0.05)
    dx = (np_ * eu).sum(1) / np.maximum(npl, 1e-12)
    dy = (np_ * evv).sum(1) / np.maximum(npl, 1e-12)
    px = (cc * eu).sum(1)
    py = (cc * evv).sum(1)
    # Punkt nächster Annäherung an alle Normalenlinien
    m11 = gsum(s, gw * (1 - dx * dx), ks)
    m12 = gsum(s, gw * (-dx * dy), ks)
    m22 = gsum(s, gw * (1 - dy * dy), ks)
    b1 = gsum(s, gw * ((1 - dx * dx) * px - dx * dy * py), ks)
    b2 = gsum(s, gw * (-dx * dy * px + (1 - dy * dy) * py), ks)
    det = m11 * m22 - m12 * m12
    sgw = gsum(s, gw, ks)
    ok = det > 1e-6 * np.maximum(sgw, 1e-30) ** 2
    dsafe = np.where(ok, det, 1.0)
    ox = (m22 * b1 - m12 * b2) / dsafe
    oy = (m11 * b2 - m12 * b1) / dsafe
    rx = px - ox[s]
    ry = py - oy[s]
    ri = rx * dx + ry * dy
    R = gsum(s, gw * ri, ks) / np.maximum(sgw, 1e-30)
    abst = np.abs(rx * dy - ry * dx)
    rest = np.sqrt(gsum(s, gw * abst * abst, ks) / np.maximum(sgw, 1e-30))
    rel = rest / np.maximum(np.abs(R), 1e-9)
    # Abdeckung
    th = np.degrees(np.arctan2(ry, rx))
    o = np.lexsort((th, s))
    so, tho = s[o], th[o]
    gueltig = gw[o] > 0
    so, tho = so[gueltig], tho[gueltig]
    abdeckung = np.zeros(ks)
    if len(so):
        start = np.r_[0, np.nonzero(np.diff(so))[0] + 1]
        ende = np.r_[start[1:], len(so)]
        luecke = np.diff(tho, append=0.0)
        luecke[ende - 1] = tho[start] + 360.0 - tho[ende - 1]
        maxl = np.maximum.reduceat(luecke, start)
        abdeckung[so[start]] = 360.0 - maxl
    return dict(ok=ok, std=beste_std, rel=rel, R=R, abdeckung=abdeckung, e=e, u=u, v=v_, ox=ox, oy=oy)



def _relief(P, labels, merkmale, reg, kr, ra, eben, mn_u, rc, a, n_, V, F, f1, f2, elen, gesamt, ang, konkav,
            geo, c):
    m = len(labels)
    basis_min = max(P["basis_min_abs"], P["basis_min_rel"] * gesamt)
    # Inseln: Ebenen, die ringsum nur konkav (Taschenboden) oder nur konvex (Plateau) begrenzt sind
    k = (reg[f1] != reg[f2]) & (ang >= 20)
    r1, r2, l = reg[f1[k]], reg[f2[k]], elen[k]
    rand = gsum(r1, l, kr) + gsum(r2, l, kr)
    rk = gsum(r1, l * konkav[k], kr) + gsum(r2, l * konkav[k], kr)
    insel = (rand > 0) & ((rk >= 0.95 * rand) | (rk <= 0.05 * rand))
    groesste = ra[eben].max() if eben.any() else 0
    basis_reg = eben & (ra >= basis_min) & ~(insel & (ra < P["basis_insel_rel"] * groesste))
    # Basis-Kennung je Dreieck: Ebene = Regionsnummer, Zylinder = kr + Stücknummer
    bid = np.where(basis_reg[reg], reg, -1)
    nbas = kr
    b_typ = np.zeros(kr, np.int8)
    b_n = mn_u.copy()
    b_p = rc.copy()
    b_R = np.zeros(kr)
    if geo is not None and P.get("zyl_basis", 1) >= 0.5:
        zb = geo["dreh"] & (geo["R"] > 0) & (geo["flaeche"] >= basis_min) & (geo["R"] >= P["zyl_rmin"]) \
            & (geo["klasse"] == KRUEMMUNG)
        st = geo["stueck"]
        sel = (st >= 0) & (bid < 0)
        sel[sel] = zb[st[sel]]
        bid[sel] = kr + st[sel]
        nbas = kr + geo["ks"]
        b_typ = np.r_[b_typ, np.ones(geo["ks"], np.int8)]
        b_n = np.vstack([b_n, geo["e"]])
        b_p = np.vstack([b_p, geo["o3"]])
        b_R = np.r_[b_R, geo["R"]]
    basis = bid >= 0
    kand = ~basis & (labels != LOCH)
    if not kand.any() or not basis.any():
        return
    idx = np.nonzero(kand)[0]
    lokal = np.full(m, -1)
    lokal[idx] = np.arange(len(idx))
    kk = kand[f1] & kand[f2]
    cl = komponenten(len(idx), lokal[f1[kk]], lokal[f2[kk]])
    kc = cl.max() + 1
    clus = np.full(m, -1)
    clus[idx] = cl
    # angrenzende Basis mit längster gemeinsamer Kante
    paare = []
    for x, y in ((f1, f2), (f2, f1)):
        s = kand[x] & basis[y]
        paare.append(np.stack([clus[x[s]], bid[y[s]], np.nonzero(s)[0]], 1))
    paare = np.concatenate(paare)
    if len(paare) == 0:
        return
    schl = paare[:, 0].astype(np.int64) * (nbas + 1) + paare[:, 1]
    us, inv = np.unique(schl, return_inverse=True)
    lsum = np.bincount(inv.reshape(-1), weights=elen[paare[:, 2]])
    uc = us // (nbas + 1)
    ur = us % (nbas + 1)
    o = np.lexsort((-lsum, uc))
    uc, ur = uc[o], ur[o]
    erst = np.r_[True, uc[1:] != uc[:-1]]
    cbasis = np.full(kc, -1)
    cbasis[uc[erst]] = ur[erst]
    hat = cbasis >= 0
    cb = np.where(hat, cbasis, 0)
    fc = clus[idx]
    bf = cb[fc]
    zyl = b_typ[bf] == 1
    # Höhen der Clusterpunkte über der Basis (Ebene: Abstand, Zylinder: Radius - R)
    hv = np.zeros((len(idx), 3))
    for j in range(3):
        P_ = V[F[idx, j]]
        d = P_ - b_p[bf]
        h_e = (d * b_n[bf]).sum(1)
        rad = d - (d * b_n[bf]).sum(1, keepdims=True) * b_n[bf]
        h_z = np.linalg.norm(rad, axis=1) - b_R[bf]
        hv[:, j] = np.where(zyl, h_z, h_e)
    # örtliche Basisnormale je Dreieck
    dc = c[idx] - b_p[bf]
    radc = dc - (dc * b_n[bf]).sum(1, keepdims=True) * b_n[bf]
    radc /= np.maximum(np.linalg.norm(radc, axis=1, keepdims=True), 1e-12)
    nloc = np.where(zyl[:, None], radc, b_n[bf])
    nsum = np.stack([gsum(fc, a[idx] * nloc[:, i], kc) for i in range(3)], 1)
    nbc = nsum / np.maximum(np.linalg.norm(nsum, axis=1, keepdims=True), 1e-12)
    hmax = np.full(kc, -np.inf)
    hmin = np.full(kc, np.inf)
    np.maximum.at(hmax, fc, hv.max(1))
    np.minimum.at(hmin, fc, hv.min(1))
    ausd = hmax - hmin
    vorz = np.where(np.abs(hmax) >= np.abs(hmin), 1, -1)
    # Lage in der (Tangential-)Ebene
    u, w = _basis(np.where(np.isfinite(nbc).all(1, keepdims=True), nbc, np.array([[0, 0, 1.0]])))
    pu = np.stack([((V[F[idx, j]]) * u[fc]).sum(1) for j in range(3)], 1)
    pw = np.stack([((V[F[idx, j]]) * w[fc]).sum(1) for j in range(3)], 1)
    umin = np.full(kc, np.inf); umax = np.full(kc, -np.inf)
    wmin = np.full(kc, np.inf); wmax = np.full(kc, -np.inf)
    np.minimum.at(umin, fc, pu.min(1)); np.maximum.at(umax, fc, pu.max(1))
    np.minimum.at(wmin, fc, pw.min(1)); np.maximum.at(wmax, fc, pw.max(1))
    L = np.hypot(umax - umin, wmax - wmin)
    cu = 0.5 * (umin + umax)
    cw = 0.5 * (wmin + wmax)
    # gedrehtes umschließendes Rechteck (Hauptachsen der Punkte in der Basisebene)
    gw_ = np.repeat(a[idx] / 3, 3)
    fc3 = np.repeat(fc, 3)
    U, W = pu.ravel(), pw.ravel()
    sg = gsum(fc3, gw_, kc)
    mu = gsum(fc3, gw_ * U, kc) / np.maximum(sg, 1e-30)
    mw = gsum(fc3, gw_ * W, kc) / np.maximum(sg, 1e-30)
    du, dw = U - mu[fc3], W - mw[fc3]
    suu = gsum(fc3, gw_ * du * du, kc); sww = gsum(fc3, gw_ * dw * dw, kc); suw = gsum(fc3, gw_ * du * dw, kc)
    phi = 0.5 * np.arctan2(2 * suw, suu - sww)
    cph, sph = np.cos(phi)[fc3], np.sin(phi)[fc3]
    p1 = du * cph + dw * sph
    p2 = -du * sph + dw * cph
    e1 = np.full(kc, -np.inf); e1n = np.full(kc, np.inf); e2 = np.full(kc, -np.inf); e2n = np.full(kc, np.inf)
    np.maximum.at(e1, fc3, p1); np.minimum.at(e1n, fc3, p1); np.maximum.at(e2, fc3, p2); np.minimum.at(e2n, fc3, p2)
    ext1, ext2 = e1 - e1n, e2 - e2n
    dn = np.abs((n_[idx] * nloc).sum(1))
    # Flächen auf Basishöhe (Innenraum von P, O, A; Insel in gravierter Schrift) gehören nicht zum Zeichen
    auf_basis = (np.abs(hv).max(1) <= P.get("basis_tol", 0.03)) & (dn > 0.95)
    afp = gsum(fc, a[idx] * ((dn > 0.95) & ~auf_basis), kc)
    awand = gsum(fc, a[idx] * (dn < 0.5), kc)
    umfang = awand / np.maximum(ausd, 1e-9)
    komplex = umfang / np.maximum(2 * (ext1 + ext2), 1e-9)
    fuell = afp / np.maximum(ext1 * ext2, 1e-12)
    strich = 2 * afp / np.maximum(umfang, 1e-12)
    gueltig = (hat & (ausd >= P["relief_hmin"]) & (ausd <= P["relief_hmax"]) & (afp > 0)
               & (awand > 0) & (L <= P["logo_lmax"]) & (L > 2 * ausd * 0.5))

    if P.get("_debug"):
        merkmale["_relief"] = [dict(i=int(k), basis=int(cbasis[k]), h=round(float(ausd[k]), 3), L=round(float(L[k]), 2),
                                    afp=round(float(afp[k]), 2), komplex=round(float(komplex[k]), 2), fuell=round(float(fuell[k]), 2), gueltig=bool(gueltig[k]),
                                    n=int((fc == k).sum())) for k in range(kc)]
    # Schrift: Gruppen ähnlicher, benachbarter Teile auf gleicher Basis
    ist_text = np.zeros(kc, bool)
    kandt = np.nonzero(gueltig & (L <= P["glyph_lmax"]))[0]
    if len(kandt) >= P["text_nmin"]:
        gruppe = cbasis[kandt] * 2 + (vorz[kandt] > 0)
        for gid in np.unique(gruppe):
            mitg = kandt[gruppe == gid]
            if len(mitg) < P["text_nmin"] or len(mitg) > 1500:
                continue
            x, y, l, h = cu[mitg], cw[mitg], L[mitg], ausd[mitg]
            dx = x[:, None] - x[None, :]
            dy = y[:, None] - y[None, :]
            dist = np.hypot(dx, dy)
            ref = np.maximum(l[:, None], l[None, :])
            hrat = np.maximum(h[:, None], h[None, :]) / np.maximum(np.minimum(h[:, None], h[None, :]), 1e-9)
            nah = (dist <= P["text_abstand"] * ref) & (hrat <= 1.6)
            np.fill_diagonal(nah, False)
            ii, jj = np.nonzero(np.triu(nah))
            lab = komponenten(len(mitg), ii, jj)
            for z in np.unique(lab):
                t = mitg[lab == z]
                if len(t) < P["text_nmin"]:
                    continue
                # Ausreißer (z. B. Logo neben der Schrift) herausnehmen: Größe und Strichbreite
                ml, ms = np.median(L[t]), np.median(strich[t])
                passt = ((L[t] <= ml * P["text_ausreisser"]) & (L[t] >= ml / P["text_ausreisser"])
                         & (np.abs(strich[t] / max(ms, 1e-9) - 1) <= P["text_strich_tol"]))
                t = t[passt]
                if len(t) < P["text_nmin"]:
                    continue
                if len(t) >= 3:
                    # Schrift steht in einer Zeile, Noppen/Raster füllen eine Fläche
                    xy = np.stack([cu[t], cw[t]], 1)
                    ev2 = np.linalg.eigvalsh(np.cov(xy.T))
                    if np.sqrt(max(ev2[0], 0) / max(ev2[1], 1e-12)) > P["text_linie"]:
                        continue
                cv = L[t].std() / max(L[t].mean(), 1e-9)
                vielfalt = afp[t].std() / max(afp[t].mean(), 1e-9)
                if cv <= P["text_cv_max"] and vielfalt >= P["text_vielfalt"]:
                    ist_text[t] = True
                    merkmale["schrift"].append({
                        "zeichen": int(len(t)), "hoehe_relief": round(float(np.median(ausd[t])), 3),
                        "groesse": round(float(np.median(L[t])), 2),
                        "strich": round(float(np.median(strich[t])), 3),
                        "erhaben": bool(vorz[t[0]] > 0)})
    ist_logo = gueltig & ~ist_text & ((komplex >= P["logo_komplex"]) | (fuell <= P["logo_fuell"])) & (L >= P["logo_lmin"])
    for k in np.nonzero(ist_logo)[0][:100]:
        merkmale["logos"].append({"groesse": round(float(L[k]), 2), "komplex": round(float(komplex[k]), 2), "fuell": round(float(fuell[k]), 2),
                                  "strich": round(float(strich[k]), 3), "erhaben": bool(vorz[k] > 0)})
    sel_t = ist_text[clus[idx]] & ~auf_basis
    sel_l = ist_logo[clus[idx]] & ~auf_basis
    labels[idx[sel_t]] = SCHRIFT
    labels[idx[sel_l]] = LOGO
    # Löcher, die nur an Schrift/Logo grenzen (z. B. Mitte eines Zahnrad-Logos), gehören zum Relief
    lo = labels == LOCH
    if lo.any() and (sel_t.any() or sel_l.any()):
        li = np.nonzero(lo)[0]
        lok = np.full(m, -1)
        lok[li] = np.arange(len(li))
        kk2 = lo[f1] & lo[f2]
        lc = komponenten(len(li), lok[f1[kk2]], lok[f2[kk2]])
        nl = lc.max() + 1
        an = np.zeros((nl, 7))
        for x, y in ((f1, f2), (f2, f1)):
            sx = lo[x] & ~lo[y]
            np.add.at(an, (lc[lok[x[sx]]], labels[y[sx]]), elen[sx])
        rel = an[:, SCHRIFT] + an[:, LOGO]
        uebern = rel >= 0.5 * an.sum(1)
        ziel = np.where(an[:, SCHRIFT] >= an[:, LOGO], SCHRIFT, LOGO)
        w_ = uebern[lc]
        labels[li[w_]] = ziel[lc[w_]]


DUESEN = [0.2, 0.25, 0.4, 0.6, 0.8, 1.0]


def duesen_vorschlag(merkmale: dict) -> dict:
    """Einfache Regel: feinste Strichbreite soll mindestens 2 Bahnen erlauben."""
    striche = [x["strich"] for x in merkmale.get("schrift", []) + merkmale.get("logos", []) if x["strich"] > 0]
    radien = [x["r"] for x in merkmale.get("rundungen", []) if x["r"] > 0]
    fein = min(striche) if striche else None
    duese_detail = None
    if fein:
        passend = [d for d in DUESEN if d <= fein / 2.0]
        duese_detail = passend[-1] if passend else DUESEN[0]
    return {"feinste_strichbreite": fein, "kleinster_radius": min(radien) if radien else None,
            "duese_details": duese_detail, "duese_rest": 0.6 if duese_detail else None}
