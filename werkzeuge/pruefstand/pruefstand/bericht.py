"""Bericht für die Projektarbeit: Methode, Datensatz, Messwerte mit 95-%-Vertrauensbereich, Grafiken."""
from __future__ import annotations

import html
import json
import os
import time

import numpy as np

from .erkennung import KLASSEN, PARAMETER, FARBEN, erkenne
from .bewertung import iou_aus_matrix
from .abstimmung import ziel, schlechteste_liste
from . import bestand

B_BOOT = 1000


def _bootstrap_iou(Ms, rng):
    """95-%-Bereiche der Klassen-IoU und der mittleren IoU, Modelle als Stichprobeneinheit."""
    if len(Ms) == 0:
        return None
    Ms = np.asarray(Ms)
    n = len(Ms)
    idx = rng.integers(0, n, size=(B_BOOT, n))
    S = Ms.reshape(n, -1)[idx].sum(1).reshape(B_BOOT, len(KLASSEN), len(KLASSEN))
    tp = np.diagonal(S, axis1=1, axis2=2)
    nenner = S.sum(2) + S.sum(1) - tp
    with np.errstate(invalid="ignore", divide="ignore"):
        iou = np.where(nenner > 0, tp / nenner, np.nan)
    miou = np.nanmean(iou[:, 1:], axis=1)
    lo = np.nanpercentile(iou, 2.5, axis=0)
    hi = np.nanpercentile(iou, 97.5, axis=0)
    return {"klasse_lo": lo.tolist(), "klasse_hi": hi.tolist(),
            "miou_lo": float(np.nanpercentile(miou, 2.5)), "miou_hi": float(np.nanpercentile(miou, 97.5))}


def _pr(paare):
    """Präzision/Trefferquote/F1 aus (wahr, erkannt)-Paaren."""
    tp = sum(1 for w, e in paare if w and e)
    fp = sum(1 for w, e in paare if not w and e)
    fn = sum(1 for w, e in paare if w and not e)
    tn = sum(1 for w, e in paare if not w and not e)
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * r / (p + r) if p and r else None
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "praezision": p, "trefferquote": r, "f1": f1,
            "genauigkeit": (tp + tn) / max(len(paare), 1)}


def _objektebene(ergs, nach_id):
    s, l, r, loch = [], [], [], []
    for e in ergs:
        m = nach_id.get(e["id"])
        if not m or not m.wahrheit:
            continue
        z = e["zus"]
        s.append((bool(m.meta.get("schrift")), z["schrift"]))
        l.append((bool(m.meta.get("logo")), z["logo"]))
        r.append((bool(m.meta.get("rundungen")), z["rundungen"]))
        loch.append((int(m.meta.get("loecher", 0)), int(z.get("loecher", 0))))
    loch_exakt = sum(1 for w, e in loch if w == e) / max(len(loch), 1)
    return {"schrift": _pr(s), "logo": _pr(l), "rundungen": _pr(r),
            "loecher_anzahl_exakt": loch_exakt, "loecher_n": len(loch)}


def sammle(lauf, je, pro_modell, nach_id):
    rng = np.random.default_rng(0)
    train = set(i for i in lauf.ok_ids if not nach_id[i].test)
    out = {"zeit": time.strftime("%Y-%m-%d %H:%M"), "stunden": lauf.stunden, "kerne": lauf.kerne,
           "generationen": lauf.gen, "neustarts": lauf.neustarts, "verlauf": lauf.verlauf,
           "parameter_standard": {k: v[0] for k, v in PARAMETER.items()},
           "parameter_bester": lauf.bester["P"], "auswertung": {}}
    for name, j in (("standard", 0), ("bester", 1)):
        ergs = je[j]
        for teil in ("train", "test"):
            sub = [e for e in ergs if (e["id"] in train) == (teil == "train")]
            z = ziel(sub)
            Ms = [e["M"] for e in sub if "M" in e]
            z["vertrauen"] = _bootstrap_iou(Ms, rng)
            z["objekt"] = _objektebene(sub, nach_id)
            z["n_modelle"] = len(sub)
            z["n_synth"] = len(Ms)
            z["n_mark"] = sum(1 for e in sub if e.get("mk") is not None)
            z["n_kons"] = sum(1 for e in sub if e.get("k") is not None)
            out["auswertung"][f"{name}_{teil}"] = z
    out["schlechteste"] = schlechteste_liste(je[1], nach_id, 40)
    # Datensatz
    quellen, lizenzen, fehler = {}, {}, []
    for m in lauf.modelle:
        quellen[m.quelle] = quellen.get(m.quelle, 0) + 1
        lz = m.meta.get("license") or ("synthetisch (eigene Erzeugung)" if m.wahrheit else "unbekannt/eigen")
        lizenzen[lz] = lizenzen.get(lz, 0) + 1
        if m.fehler:
            fehler.append({"id": m.id, "fehler": m.fehler})
    zeiten = [r["zeit"] / 2 for r in pro_modell.values() if "zeit" in r]
    dreiecke = [r["dreiecke"] for r in pro_modell.values() if "dreiecke" in r]
    out["datensatz"] = {"quellen": quellen, "lizenzen": lizenzen, "uebersprungen": fehler,
                        "n_ok": len(lauf.ok_ids), "n_train": len(train), "n_test": len(lauf.ok_ids) - len(train),
                        "markiert": len(lauf.markierungen)}
    out["laufzeit"] = {"median_s": float(np.median(zeiten)) if zeiten else None,
                       "p95_s": float(np.percentile(zeiten, 95)) if zeiten else None,
                       "dreiecke_median": int(np.median(dreiecke)) if dreiecke else None,
                       "dreiecke_max": int(max(dreiecke)) if dreiecke else None}
    return out


# ----------------------------------------------------------------- Grafik

def svg_linien(reihen, breite=760, hoehe=260, ymin=None, ymax=None, xtitel="", ytitel=""):
    alle = [y for _, pts, _ in reihen for _, y in pts if y is not None]
    xs = [x for _, pts, _ in reihen for x, _ in pts]
    if not alle or not xs:
        return "<p><i>keine Daten</i></p>"
    y0 = min(alle) if ymin is None else ymin
    y1 = max(alle) if ymax is None else ymax
    if y1 - y0 < 1e-6:
        y1 = y0 + 1e-3
    x0, x1 = min(xs), max(xs) or 1
    if x1 == x0:
        x1 = x0 + 1
    L, R, T, B = 50, 10, 10, 30
    def px(x): return L + (x - x0) / (x1 - x0) * (breite - L - R)
    def py(y): return T + (1 - (y - y0) / (y1 - y0)) * (hoehe - T - B)
    teile = [f'<svg viewBox="0 0 {breite} {hoehe}" width="100%" style="max-width:{breite}px">']
    for i in range(5):
        y = y0 + (y1 - y0) * i / 4
        teile.append(f'<line x1="{L}" x2="{breite-R}" y1="{py(y):.1f}" y2="{py(y):.1f}" stroke="#ddd"/>')
        teile.append(f'<text x="{L-4}" y="{py(y)+4:.1f}" font-size="10" text-anchor="end">{y:.3f}</text>')
    teile.append(f'<text x="{breite/2}" y="{hoehe-4}" font-size="11" text-anchor="middle">{html.escape(xtitel)}</text>')
    for name, pts, farbe in reihen:
        p = " ".join(f"{px(x):.1f},{py(y):.1f}" for x, y in pts if y is not None)
        teile.append(f'<polyline fill="none" stroke="{farbe}" stroke-width="2" points="{p}"/>')
    lx = L + 10
    for name, _, farbe in reihen:
        teile.append(f'<rect x="{lx}" y="{T+4}" width="10" height="10" fill="{farbe}"/>'
                     f'<text x="{lx+14}" y="{T+13}" font-size="11">{html.escape(name)}</text>')
        lx += 14 + 7 * len(name) + 20
    teile.append("</svg>")
    return "".join(teile)


def svg_klassen(std, best, vertrauen, breite=760, hoehe=280):
    L, B, T = 40, 40, 14
    k = len(KLASSEN) - 1
    bw = (breite - L - 10) / k
    def py(v): return T + (1 - v) * (hoehe - T - B)
    t = [f'<svg viewBox="0 0 {breite} {hoehe}" width="100%" style="max-width:{breite}px">']
    for i in range(6):
        v = i / 5
        t.append(f'<line x1="{L}" x2="{breite-10}" y1="{py(v):.1f}" y2="{py(v):.1f}" stroke="#ddd"/>'
                 f'<text x="{L-4}" y="{py(v)+4:.1f}" font-size="10" text-anchor="end">{v*100:.0f}%</text>')
    for j in range(1, k + 1):
        x = L + (j - 1) * bw
        for s, (werte, farbe) in enumerate(((std, "#adb5bd"), (best, FARBEN[j]))):
            v = werte[j] if werte and werte[j] is not None else 0
            xx = x + 8 + s * (bw - 16) / 2
            t.append(f'<rect x="{xx:.1f}" y="{py(v):.1f}" width="{(bw-20)/2:.1f}" height="{py(0)-py(v):.1f}" fill="{farbe}"/>'
                     f'<text x="{xx+(bw-20)/4:.1f}" y="{py(v)-3:.1f}" font-size="10" text-anchor="middle">{v*100:.1f}</text>')
        if vertrauen:
            lo, hi = vertrauen["klasse_lo"][j], vertrauen["klasse_hi"][j]
            if lo == lo and hi == hi:
                xx = x + 8 + (bw - 16) / 2 + (bw - 20) / 4
                t.append(f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{py(lo):.1f}" y2="{py(hi):.1f}" stroke="#000" stroke-width="1.5"/>')
        t.append(f'<text x="{x+bw/2:.1f}" y="{hoehe-B+16}" font-size="11" text-anchor="middle">{KLASSEN[j]}</text>')
    t.append(f'<rect x="{L+10}" y="{hoehe-14}" width="10" height="10" fill="#adb5bd"/><text x="{L+24}" y="{hoehe-5}" font-size="11">Standard</text>'
             f'<rect x="{L+100}" y="{hoehe-14}" width="10" height="10" fill="#2f9e44"/><text x="{L+114}" y="{hoehe-5}" font-size="11">abgestimmt (Testdaten, Strich = 95-%-Bereich)</text>')
    t.append("</svg>")
    return "".join(t)


def tabelle_matrix(M):
    M = np.asarray(M)
    zeilen = M.sum(1, keepdims=True)
    P = np.where(zeilen > 0, M / np.maximum(zeilen, 1e-30), 0)
    t = ['<table class="m"><tr><th>wahr \\ erkannt</th>' + "".join(f"<th>{k}</th>" for k in KLASSEN[1:]) + "</tr>"]
    for i in range(1, len(KLASSEN)):
        if zeilen[i, 0] <= 0:
            continue
        t.append(f"<tr><th>{KLASSEN[i]}</th>")
        for j in range(1, len(KLASSEN)):
            v = P[i, j]
            farbe = f"rgba(47,158,68,{v:.2f})" if i == j else f"rgba(224,49,49,{min(1, v*3):.2f})"
            t.append(f'<td style="background:{farbe}">{v*100:.1f}</td>')
        t.append("</tr>")
    t.append("</table>")
    return "".join(t)


def svg_modell(V, F, labels, groesse=220, max_dreiecke=2500):
    """Kleines Vorschaubild (Schrägansicht, Maler-Algorithmus)."""
    V = np.asarray(V, float)
    F = np.asarray(F)
    if len(F) > max_dreiecke:
        sel = np.random.default_rng(0).choice(len(F), max_dreiecke, replace=False)
        F, labels = F[sel], labels[sel]
    V = V - V.mean(0)
    a, b = np.radians(35), np.radians(-30)
    Rz = np.array([[np.cos(b), -np.sin(b), 0], [np.sin(b), np.cos(b), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    W = V @ (Rx @ Rz).T
    s = (groesse - 10) / max(np.ptp(W[:, 0]), np.ptp(W[:, 1]), 1e-9)
    tri = W[F]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)
    licht = 0.35 + 0.65 * np.abs(n @ np.array([0.3, -0.5, 0.8]) / np.linalg.norm([0.3, -0.5, 0.8]))
    o = np.argsort(tri[:, :, 2].mean(1))
    t = [f'<svg viewBox="0 0 {groesse} {groesse}" width="{groesse}" height="{groesse}">']
    for i in o:
        p = tri[i]
        farbe = FARBEN.get(int(labels[i]), "#888")
        r, g, bb = int(farbe[1:3], 16), int(farbe[3:5], 16), int(farbe[5:7], 16)
        l = licht[i]
        f = f"rgb({int(r*l)},{int(g*l)},{int(bb*l)})"
        pts = " ".join(f"{groesse/2 + x*s:.1f},{groesse/2 - y*s:.1f}" for x, y, _ in p)
        t.append(f'<polygon points="{pts}" fill="{f}" stroke="{f}" stroke-width="0.3"/>')
    t.append("</svg>")
    return "".join(t)


def _f(v, p=1, proz=True):
    if v is None or (isinstance(v, float) and v != v):
        return "–"
    return f"{v*100:.{p}f} %" if proz else f"{v:.{p}f}"


def schreibe(wurzel, d):
    A = d["auswertung"]
    bt, st = A["bester_test"], A["standard_test"]
    btr = A["bester_train"]
    teile = []
    teile.append(f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">
<title>Prüfstand Detailerkennung – Bericht</title><style>
body{{font-family:Segoe UI,Arial,sans-serif;max-width:980px;margin:24px auto;color:#1d2a33;line-height:1.45;padding:0 16px}}
h1{{color:#0b6e75}} h2{{border-bottom:2px solid #f08c00;padding-bottom:4px;margin-top:34px}}
table{{border-collapse:collapse;margin:10px 0}} td,th{{border:1px solid #ccd;padding:4px 8px;font-size:13px}}
th{{background:#eef3f5}} table.m td{{text-align:right;min-width:60px}} .kl{{font-size:12px;color:#556}}
.kacheln{{display:flex;flex-wrap:wrap;gap:12px}} .kachel{{border:1px solid #ccd;border-radius:8px;padding:8px;width:228px;font-size:12px}}
.gross{{font-size:28px;font-weight:600;color:#0b6e75}}</style></head><body>
<h1>Prüfstand Detailerkennung – Bericht</h1>
<p class="kl">DTC (5X) · Hendrik Schuster &amp; Tom Denner · Rudolf-Diesel-Fachschule Nürnberg · erstellt {d['zeit']}</p>
<h2>1 Ergebnis in Kürze</h2>
<table><tr><th>Kennzahl (Testdaten, nie zum Abstimmen benutzt)</th><th>Standard</th><th>abgestimmt</th></tr>
<tr><td>Mittlere IoU über alle Klassen (synthetische Teile, exakte Wahrheit)</td><td>{_f(_miou(st))}</td><td><b>{_f(_miou(bt))}</b> (95 %: {_f((bt.get('vertrauen') or {}).get('miou_lo'))} – {_f((bt.get('vertrauen') or {}).get('miou_hi'))})</td></tr>
<tr><td>Übereinstimmung mit Toms Markierungen</td><td>{_f(st.get('mark'))}</td><td><b>{_f(bt.get('mark'))}</b> (n = {bt.get('n_mark')})</td></tr>
<tr><td>Konsistenz bei Unterteilung/Skalierung (echte Modelle)</td><td>{_f(st.get('kons'))}</td><td><b>{_f(bt.get('kons'))}</b> (n = {bt.get('n_kons')})</td></tr>
<tr><td>Gesamtwert (gewichtet)</td><td>{_f(st.get('gesamt'))}</td><td><b>{_f(bt.get('gesamt'))}</b></td></tr>
<tr><td>Gesamtwert auf Trainingsdaten (zum Vergleich, Überanpassung erkennen)</td><td>{_f(A['standard_train'].get('gesamt'))}</td><td>{_f(btr.get('gesamt'))}</td></tr>
</table>""")
    teile.append("<h2>2 Genauigkeit je Klasse</h2>")
    teile.append(svg_klassen(st.get("iou"), bt.get("iou"), bt.get("vertrauen")))
    teile.append("<p class='kl'>IoU (Intersection over Union) = richtig erkannte Fläche / (richtig + falsch erkannt + übersehen), flächengewichtet über alle Dreiecke der Testteile. Vertrauensbereich per Bootstrap (1000 Ziehungen, Modell als Einheit).</p>")
    if bt.get("M"):
        teile.append("<h3>Verwechslungsmatrix (Testdaten, abgestimmt, Zeilen = Wahrheit, Anteil der Fläche in %)</h3>")
        teile.append(tabelle_matrix(bt["M"]))
    o = bt.get("objekt") or {}
    teile.append("<h3>Auf Teile-Ebene (Testteile): erkennt das Programm, <i>ob</i> etwas da ist?</h3><table><tr><th>Merkmal</th><th>Präzision</th><th>Trefferquote</th><th>F1</th><th>richtig gesamt</th></tr>")
    for k in ("schrift", "logo", "rundungen"):
        x = o.get(k) or {}
        teile.append(f"<tr><td>{k}</td><td>{_f(x.get('praezision'))}</td><td>{_f(x.get('trefferquote'))}</td><td>{_f(x.get('f1'))}</td><td>{_f(x.get('genauigkeit'))}</td></tr>")
    teile.append(f"<tr><td>Lochanzahl exakt</td><td colspan=4>{_f(o.get('loecher_anzahl_exakt'))} von {o.get('loecher_n')} Teilen</td></tr></table>")

    teile.append("<h2>3 Verlauf der Abstimmung</h2>")
    v = d.get("verlauf") or []
    teile.append(svg_linien([
        ("bester (Training)", [(p["t"] / 3600, p["bester_train"]) for p in v], "#0b6e75"),
        ("bester (Test)", [(p["t"] / 3600, p["bester_test"]) for p in v], "#f08c00"),
        ("geprüfter Kandidat", [(p["t"] / 3600, p["kandidat"]) for p in v], "#adb5bd")], xtitel="Stunden"))
    teile.append(f"<p class='kl'>{d['generationen']} Generationen, {d['neustarts']} Neustarts, {d['kerne']} Prozesse, geplante Dauer {d['stunden']} h.</p>")

    ds = d["datensatz"]
    teile.append("<h2>4 Datensatz</h2><table><tr><th>Quelle</th><th>Modelle</th></tr>" +
                 "".join(f"<tr><td>{html.escape(k)}</td><td>{n}</td></tr>" for k, n in ds["quellen"].items()) + "</table>")
    teile.append(f"<p>Nutzbar: {ds['n_ok']} (Training {ds['n_train']}, Test {ds['n_test']}, feste 70/30-Aufteilung per Prüfsumme des Namens). Von Tom markiert: {ds['markiert']}. Übersprungen: {len(ds['uebersprungen'])}.</p>")
    teile.append("<table><tr><th>Lizenz</th><th>Modelle</th></tr>" +
                 "".join(f"<tr><td>{html.escape(str(k))}</td><td>{n}</td></tr>" for k, n in sorted(ds["lizenzen"].items(), key=lambda x: -x[1])) + "</table>")
    lz = d["laufzeit"]
    teile.append(f"<p class='kl'>Rechenzeit je Modell und Parametersatz: Median {_f(lz['median_s'], 3, False)} s, 95 % unter {_f(lz['p95_s'], 3, False)} s (Median {lz['dreiecke_median']} Dreiecke, max. {lz['dreiecke_max']}).</p>")

    teile.append("<h2>5 Parameter</h2><table><tr><th>Parameter</th><th>Bedeutung</th><th>Standard</th><th>abgestimmt</th></tr>")
    for k, (std, lo, hi, ganz, log, text) in PARAMETER.items():
        b = d["parameter_bester"].get(k)
        teile.append(f"<tr><td>{k}</td><td>{html.escape(text)}</td><td>{std}</td><td><b>{b:.4g}</b></td></tr>")
    teile.append("</table>")

    teile.append("<h2>6 Schlechteste Fälle (abgestimmt)</h2><div class='kacheln'>")
    for z in d["schlechteste"][:24]:
        bild = ""
        try:
            g = bestand.lade_vorbereitet(wurzel, z["id"])
            lab = erkenne(g, d["parameter_bester"])
            bild = svg_modell(g["V"], g["F"], lab)
        except Exception:
            pass
        teile.append(f"<div class='kachel'>{bild}<br><b>{html.escape(z['id'])}</b><br>Wert {z['wert']:.3f} · {html.escape(z['grund'])}{' · Test' if z['test'] else ''}</div>")
    teile.append("</div><p class='kl'>Farben: " + " ".join(
        f"<span style='background:{FARBEN[i]};padding:1px 6px;border-radius:3px;color:#fff'>{KLASSEN[i]}</span>" for i in range(1, 7)) + "</p>")

    teile.append(METHODE)
    teile.append("</body></html>")
    pfad = os.path.join(wurzel, "ergebnisse", "bericht.html")
    with open(pfad, "w", encoding="utf-8") as fh:
        fh.write("".join(teile))
    return pfad


def _miou(z):
    iou = z.get("iou")
    if not iou:
        return None
    w = [x for x in iou[1:] if x is not None]
    return float(np.mean(w)) if w else None


METHODE = """
<h2>7 Methode</h2>
<h3>7.1 Erkennung (reine Geometrie, keine KI)</h3>
<ol>
<li><b>Vorbereitung:</b> Punkte verschweißen (Toleranz 10<sup>-7</sup> der Diagonale), entartete und doppelte Dreiecke entfernen, Kanten-Nachbarschaft, Knickwinkel und konvex/konkav je Kante berechnen.</li>
<li><b>Ebenen:</b> Dreiecke, deren Knickwinkel unter <i>a_flach</i> liegt, bilden Regionen. Eine Region ist eben, wenn keine Normale mehr als <i>plan_tol</i> vom Mittel abweicht. Facetten gekrümmter Flächen (z. B. eine Bohrung aus 16 Streifen) werden erkannt, weil ihr Rand überwiegend aus flachen Knicken besteht und sie ähnlich breit wie ihre Nachbarn sind.</li>
<li><b>Gekrümmte Stücke:</b> übrige Dreiecke werden über Kanten unter <i>a_scharf</i> verbunden. Je Stück: Achse aus der Kovarianz der Normalen, Drehflächen-Test (Streuung von n·Achse), Kreis-Passung der Normalenlinien (Kleinste Quadrate) liefert vorzeichenbehafteten Radius (konkav &lt; 0) und Umfangsabdeckung. Konkav + fast rundum + Durchmesser ≤ <i>loch_dmax</i> → LOCH; kleiner Radius ≤ <i>rund_rmax</i> → RUNDUNG; sonst KRÜMMUNG. Für Nicht-Drehflächen wird der Radius aus Knickwinkel und Facettenbreite geschätzt (unabhängig von der Vernetzungsdichte).</li>
<li><b>Relief:</b> Alles außer großen Basisebenen und Löchern wird zu Inseln verbunden. Je Insel: angrenzende Basisebene, Höhe über/unter ihr, Größe, Grundfläche, Umfang. Kleine Höhe → Relief. Mehrere ähnlich große, nahe beieinander liegende, aber unterschiedlich geformte Inseln → SCHRIFT (das schließt gleichförmige Noppenraster aus). Einzelne Inseln mit komplexer Kontur (Umfang/√Fläche hoch) → LOGO.</li>
<li><b>Nacharbeit:</b> Lochgründe (ebene Regionen fast ganz von LOCH umrandet) werden LOCH; verbleibende unklare Dreiecke übernehmen die Klasse ihrer Nachbarn.</li>
</ol>
<h3>7.2 Wahrheit und Bewertung</h3>
<ul>
<li><b>Synthetische Teile</b> (Platten, verrundete Platten, Scheiben, Winkel mit Hohlkehle, Gehäuse mit Tasche, Rippen, Noppenraster) werden per CSG erzeugt; jedes Dreieck weiß, aus welchem Werkzeug es stammt (Bohrer, Schrift, Logo, Grundkörper). Damit gibt es eine exakte Wahrheit je Dreieck. Schrift in Strich- und Blockschrift, Logos (Stern, Zahnrad, Blitz, Ring, Flocke, Baum), Löcher mit 12–96 Segmenten, Sacklöcher, Senkungen, zufällige Lage im Raum.</li>
<li><b>Echte Modelle</b> (Thingi10K, nur freie Lizenzen) haben keine Wahrheit je Dreieck. Bewertet werden (a) Toms Markierungen (Schrift ja/nein, Logo ja/nein, Rundungen ja/nein, Anzahl Löcher) und (b) Konsistenz: die Erkennung muss bei 1→4-unterteiltem Netz und bei 0,8-/1,25-facher Größe dieselben Klassen liefern.</li>
<li><b>Gesamtwert</b> = 0,55 · synthetisch (Hälfte mittlere IoU je Modell, Hälfte IoU je Klasse über alle) + 0,30 · Markierungen + 0,15 · Konsistenz; fehlende Teile werden herausgerechnet.</li>
<li><b>Training/Test:</b> feste 70/30-Aufteilung. Abgestimmt wird nur auf Training; alle Testzahlen sind unabhängig (kein Durchsickern).</li>
</ul>
<h3>7.3 Abstimmung</h3>
<p>CMA-ES (Covariance Matrix Adaptation Evolution Strategy, Hansen 2016) im auf [0,1] normierten Parameterraum (Winkel/Größen logarithmisch). Jede Generation bewertet alle Kandidaten auf derselben Zufallsstichprobe (fairer Vergleich). Alle 6 Generationen werden Mittelpunkt und bester Kandidat auf dem gesamten Trainingssatz geprüft; nur dort wird der Bestwert übernommen. Bei Stillstand Neustart mit doppelter Population (IPOP). Am Ende Vergleich Standard gegen Bestwert auf Training und Test.</p>
<h3>7.4 Grenzen</h3>
<ul><li>Schrift auf gekrümmten Flächen wird nicht als Schrift erkannt (Basis muss eben sein).</li>
<li>Synthetische Teile sind CAD-ähnlich; organische Modelle (Figuren) werden nur über Konsistenz und Markierungen geprüft.</li>
<li>Modelle über 400 000 Dreiecke werden übersprungen.</li></ul>
"""
