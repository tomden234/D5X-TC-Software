"""Bewertung: Wahrheit je Dreieck (synthetisch), Markierungen von Tom, Konsistenz."""
from __future__ import annotations

import numpy as np

from .erkennung import KLASSEN, erkenne, LOCH, SCHRIFT, LOGO, RUNDUNG

NK = len(KLASSEN)


def verwechslung(wahr, erkannt, gewicht):
    """Flächengewichtete Verwechslungsmatrix [wahr, erkannt] (NK x NK)."""
    m = np.zeros((NK, NK))
    np.add.at(m, (wahr.astype(int), erkannt.astype(int)), gewicht)
    return m


def iou_aus_matrix(m):
    tp = np.diag(m)
    fn = m.sum(1) - tp
    fp = m.sum(0) - tp
    nenner = tp + fn + fp
    iou = np.where(nenner > 0, tp / np.maximum(nenner, 1e-30), np.nan)
    iou[0] = np.nan
    return iou


def modell_wert_wahrheit(m):
    """Mittlere IoU über die Klassen, die im Modell vorkommen oder fälschlich erkannt wurden."""
    iou = iou_aus_matrix(m)
    return float(np.nanmean(iou[1:])) if np.isfinite(iou[1:]).any() else 1.0


def zusammenfassung(labels, merkmale_oder_none=None):
    """Objektebene: was hat die Erkennung gefunden (für Toms Markierungen)."""
    out = {"schrift": bool((labels == SCHRIFT).any()), "logo": bool((labels == LOGO).any()),
           "rundungen": bool((labels == RUNDUNG).any())}
    if merkmale_oder_none is not None:
        out["loecher"] = len(merkmale_oder_none.get("loecher", []))
    return out


def wert_markierung(erkannt: dict, mark: dict):
    """Vergleich mit Toms Häkchen. Gibt Wert 0..1 und Einzelergebnisse."""
    teile = {}
    for k in ("schrift", "logo", "rundungen"):
        if k in mark and mark[k] is not None:
            teile[k] = 1.0 if bool(mark[k]) == bool(erkannt.get(k)) else 0.0
    if mark.get("loecher") is not None:
        t, d = int(mark["loecher"]), int(erkannt.get("loecher", 0))
        teile["loecher"] = 1.0 - abs(t - d) / max(t, d, 1)
    if not teile:
        return None, teile
    return float(np.mean(list(teile.values()))), teile


def konsistenz(g, g_unterteilt, P):
    """Übereinstimmung der Labels (flächengewichtet) bei:
    a) 1->4 unterteiltem Netz, b) 0,8- und 1,25-facher Größe.
    1.0 = Erkennung hängt nicht von Vernetzung/kleiner Skalierung ab."""
    basis, mm = erkenne(g, P, details=True)
    werte = []
    a = g["a"]
    if g_unterteilt is not None:
        lu = erkenne(g_unterteilt, P)
        el = g_unterteilt["eltern"]
        au = g_unterteilt["a"]
        werte.append(float((au * (lu == basis[el])).sum() / au.sum()))
    for s in (0.8, 1.25):
        ls = erkenne(g, P, skala=s)
        werte.append(float((a * (ls == basis)).sum() / a.sum()))
    return float(np.mean(werte)), basis, mm
