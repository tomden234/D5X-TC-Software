#!/usr/bin/env python3
"""DTC (5X) Fehlererkennung, Schritt 5: Auswertung PRO DRUCK (Abstimmung über die Zeit, 2 Kameras),
Totzeit nach Werkzeugwechsel/Pause/Düsen-XY, Ausblendzonen, Kalibrierung auf <= 1 Fehlalarm je 50 Drucke.

    python auswertung.py --sim [--drucke 600] [--json sim_6.json] [--md SIMULATION_6.md]
    python auswertung.py --csv bewertungen.csv [--ereignisse ereignisse.csv] [--json echt.json]

Logik wie das Klipper-Modul klipper/extras/d5x_fehlererkennung.py (Aufgabe 6): Alarm einer Kamera = k der letzten
n angenommenen Bewertungen >= Schwelle; pause_2cam pausiert nur, wenn beide Kameras einig sind (eigene Werte
*_2cam), sonst Meldung; Totzeit: Bewertungen verwerfen und Fenster leeren (D5X_ERROR_DEADTIME). Rechnung je Druck
mit numpy (gleiches Ergebnis wie Bild für Bild, siehe Test), damit das Raster in Sekunden durchläuft.

Treffer   = Druck mit Fehler und Aktion höchstens max_latenz s nach Fehlerbeginn
Fehlalarm = Druck mit Aktion vor dem Fehler oder ohne Fehler (gezählt je Druck)

--sim: Simulation, KEINE Messung. Annahmen (in OFFENE_ANNAHMEN.md, Zeile „Fehlererkennung Simulation 6“):
  wie BERICHT_2.4 (Einzelbild 63 % Treffer, 3 % Fehlalarm, ρ 0,85, kurze Störphasen) und zusätzlich
  - 60 % der Drucke mit mehreren Werkzeugen, Wechsel alle 3–15 min: 30–50 s Störung (Kopf an der Dockreihe,
    Spülstrang, Wischen), latent +1,0…2,5 σ, K1 in 80 %, K2 in 60 % der Wechsel sichtbar,
  - 10 % der Drucke mit Pause + Fortsetzen: 40–60 s Störung auf beiden Kameras,
  - 30 % der Drucke mit Düsen-XY-Prüfung im Druck: 60–100 s Störung auf K2 (Station im Bild),
  - Dockreihe/Station/geparkter Kopf im Bild: 40 % der Drucke auf K1, 25 % auf K2 je 1–3 Abschnitte 5–20 min mit
    +0,5…1,2 σ; Ausblendzonen nehmen 85 % davon weg und kosten 5 % (Spaghetti, K1) bzw. 2 % Sichtbarkeit der Fehler.
"""
import argparse
import collections
import csv
import json
import math
import os
import sys
from statistics import NormalDist

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, "klipper_6", "extras"), os.path.join(os.path.dirname(HERE), "klipper", "extras")):
    if os.path.exists(os.path.join(_p, "d5x_fehlererkennung.py")):
        sys.path.insert(0, _p)
        break
from d5x_fehlererkennung import cam_alarm, decide  # noqa: E402,F401  (für Tests/Gegenprobe)

KLASSEN = ["spaghetti", "abloesung", "layer_shift", "unterextrusion", "klumpen"]
SICHT = {"spaghetti": (0.80, 0.75), "abloesung": (0.65, 0.70), "layer_shift": (0.55, 0.60),
         "unterextrusion": (0.45, 0.40), "klumpen": (0.62, 0.58)}
FA_BILD, RHO, DT = 0.03, 0.85, 10.0
START_DELAY = 120.0
TOT = dict(wechsel=45.0, fortsetzen=60.0, xy=120.0)          # Totzeit in s je Ereignis (cfg deadtime_s, ...)

# Stand heute (d5x_fehlererkennung.cfg aus JETZT): (schwelle, votes, window)
VORHER = dict(einzel=(0.6, 18, 24), zwei=(0.7, 3, 5))


def _ar1(rng, n, rho):
    e = rng.standard_normal(n)
    x = np.empty(n)
    x[0] = e[0]
    s = math.sqrt(1 - rho * rho)
    for i in range(1, n):
        x[i] = rho * x[i - 1] + s * e[i]
    return x


def simuliere(n_drucke=600, seed=1, anteil_fehler=0.5):
    """-> Liste von Drucken dict(klasse, ab, t, roh{K1,K2}, dock{K1,K2}, ereignisse[(t, art)], sicht_maske{K1,K2})
    roh = latente Bewertung ohne die Dock-/Stationsanteile, dock = Zusatz, den die Ausblendzonen zu 85 % entfernen."""
    rng = np.random.default_rng(seed)
    nd = NormalDist()
    z_ref = nd.inv_cdf(1 - FA_BILD)
    out = []
    for _ in range(n_drucke):
        dauer = rng.uniform(1.0, 6.0) * 3600
        n = int(dauer / DT)
        t = np.arange(n) * DT
        fehler = rng.random() < anteil_fehler
        kl = KLASSEN[rng.integers(len(KLASSEN))] if fehler else ""
        ab = rng.uniform(0.15, 0.9) * dauer if fehler else None
        ereignisse = []
        if rng.random() < 0.6:                                   # mehrere Werkzeuge
            tt = rng.uniform(180, 900)
            while tt < dauer - 60:
                ereignisse.append((tt, "wechsel", rng.uniform(30, 50)))
                tt += rng.uniform(180, 900)
        if rng.random() < 0.10:
            ereignisse.append((rng.uniform(0.2, 0.9) * dauer, "fortsetzen", rng.uniform(40, 60)))
        if rng.random() < 0.30:
            ereignisse.append((rng.uniform(0.2, 0.9) * dauer, "xy", rng.uniform(60, 100)))
        ereignisse.sort()
        roh, dock, sicht_m = {}, {}, {}
        for ci, cam in enumerate(("K1", "K2")):
            lat = _ar1(rng, n, RHO)
            if rng.random() < 0.10:                              # kurze Störphase wie 2.4
                a = rng.integers(0, n)
                lat[a:a + int(rng.uniform(3, 12))] += rng.uniform(1.0, 2.0)
            for te, art, dauer_e in ereignisse:
                sichtbar = {"wechsel": (0.8, 0.6), "fortsetzen": (1.0, 1.0), "xy": (0.0, 1.0)}[art][ci]
                if rng.random() < sichtbar:
                    i0 = int(te / DT)
                    lat[i0:i0 + max(1, int(round(dauer_e / DT)))] += rng.uniform(1.0, 2.5)
            d = np.zeros(n)
            if rng.random() < (0.40, 0.25)[ci]:
                for _ in range(rng.integers(1, 4)):
                    a = rng.integers(0, n)
                    d[a:a + int(rng.uniform(30, 120))] += rng.uniform(0.5, 1.2)
            f = np.zeros(n)
            m_kosten = 1.0
            if fehler:
                p = SICHT[kl][ci]
                f[int(ab / DT):] = z_ref - nd.inv_cdf(1 - p)
                m_kosten = 1 - (0.05 if (kl == "spaghetti" and cam == "K1") else 0.02)
            roh[cam] = lat + f
            dock[cam] = d
            sicht_m[cam] = (f, m_kosten, p if fehler else None)
        out.append(dict(klasse=kl, ab=ab, t=t, roh=roh, dock=dock, ereignisse=ereignisse, fehlerteil=sicht_m, z_ref=z_ref))
    return out


def _score(lat, z_ref):
    return 1 / (1 + np.exp(-(lat - z_ref) * 1.6 - math.log(0.6 / 0.4)))


def scores_fuer(d, masken):
    """Bewertungen 0..1 je Kamera; mit Ausblendzonen: Dockanteil * 0,15 und Fehler-Sichtbarkeit etwas geringer."""
    nd = NormalDist()
    s = {}
    for cam in ("K1", "K2"):
        lat = d["roh"][cam].copy()
        if masken:
            f, kosten, p = d["fehlerteil"][cam]
            if p is not None:
                lat -= f
                lat += np.where(f != 0, d["z_ref"] - nd.inv_cdf(1 - p * kosten), 0.0)
            lat += 0.15 * d["dock"][cam]
        else:
            lat += d["dock"][cam]
        s[cam] = _score(lat, d["z_ref"])
    return s


def lies_csv(pfad, ereignis_pfad=None):
    g = collections.OrderedDict()
    with open(pfad, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            d = g.setdefault(r["druck"], dict(klasse=r.get("fehler_klasse") or "", ab=None, rows=[]))
            if r.get("fehler_ab"):
                d["ab"] = float(r["fehler_ab"])
            d["rows"].append((float(r["t"]), r["kamera"].upper(), float(r["score"])))
    ev = collections.defaultdict(list)
    if ereignis_pfad:
        with open(ereignis_pfad, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                ev[r["druck"]].append((float(r["t"]), r["art"], 0.0))
    drucke = []
    for name, d in g.items():
        ts = sorted({t for t, _, _ in d["rows"]})
        idx = {t: i for i, t in enumerate(ts)}
        sc = {c: np.full(len(ts), np.nan) for c in ("K1", "K2")}
        for t, c, s in d["rows"]:
            if c in sc:
                sc[c][idx[t]] = s
        drucke.append(dict(name=name, klasse=d["klasse"], ab=d["ab"], t=np.array(ts), scores=sc, ereignisse=sorted(ev[name])))
    return drucke


# ------------------------------------------------------------------ Logik je Druck (vektorisiert)
def angenommen_und_abschnitt(t, ereignisse, totzeit):
    """-> (angenommen bool[n], abschnitt int[n]): Totzeit verwirft Bilder und leert das Fenster (neuer Abschnitt)."""
    ang = np.ones(len(t), bool)
    abschnitt = np.zeros(len(t), int)
    if not totzeit:
        return ang, abschnitt
    for i, (te, art, _) in enumerate(ereignisse):
        ang &= ~((t >= te) & (t < te + TOT.get(art, TOT["wechsel"])))
        abschnitt += (t >= te).astype(int)
    return ang, abschnitt


def alarm_reihe(s, ang, abschnitt, schwelle, k, n):
    """Alarm je Bild (nur angenommene Bilder zählen; Fenster der letzten n angenommenen im selben Abschnitt).
    Für nicht angenommene Bilder: False (Klipper wertet in der Totzeit nicht aus)."""
    out = np.zeros(len(s), bool)
    idx = np.where(ang & ~np.isnan(s))[0]
    if len(idx) == 0:
        return out
    hit = (s[idx] >= schwelle).astype(int)
    cs = np.r_[0, np.cumsum(hit)]
    ab = abschnitt[idx]
    erst = np.r_[0, np.where(np.diff(ab))[0] + 1]
    start_j = np.repeat(erst, np.diff(np.r_[erst, len(idx)]))
    j = np.arange(len(idx))
    lo = np.maximum(j + 1 - n, start_j)
    out[idx] = (cs[j + 1] - cs[lo]) >= k
    return out


def spiele(d, scores, mode, einzel, zwei, totzeit):
    """-> (t_meldung_oder_pause, t_pause) erste Zeiten (None = keine)."""
    t = d["t"]
    ang, abschnitt = angenommen_und_abschnitt(t, d.get("ereignisse", []), totzeit)
    bereit = t >= START_DELAY
    a1 = {c: alarm_reihe(scores[c], ang, abschnitt, *einzel) for c in ("K1", "K2")}
    on = {c: ~np.isnan(scores[c]) for c in ("K1", "K2")}
    if mode == "pause_2cam":
        a2 = {c: alarm_reihe(scores[c], ang, abschnitt, *zwei) for c in ("K1", "K2")}
        beide_on = on["K1"] & on["K2"]
        pause = bereit & ang & beide_on & a2["K1"] & a2["K2"]
    elif mode == "pause_1cam":
        pause = bereit & ang & ((a1["K1"] & on["K1"]) | (a1["K2"] & on["K2"]))
    else:
        pause = np.zeros(len(t), bool)
    meldung = pause | (bereit & ang & ((a1["K1"] & on["K1"]) | (a1["K2"] & on["K2"])))
    if mode == "off":
        meldung[:] = False
    tm = t[np.argmax(meldung)] if meldung.any() else None
    tp = t[np.argmax(pause)] if pause.any() else None
    return tm, tp


def bewerte(t_act, ab, max_latenz):
    if t_act is None:
        return False, False, None
    if ab is None or t_act < ab:
        return True, False, None
    lat = t_act - ab
    return False, lat <= max_latenz, lat


def auswerten(drucke, mode="pause_2cam", einzel=VORHER["einzel"], zwei=VORHER["zwei"], totzeit=False, masken=False,
              art="pause", latenzen=(300.0, 600.0), cache=None):
    fa = 0
    pro = {}
    for i, d in enumerate(drucke):
        key = (i, masken)
        if "scores" in d:
            sc = d["scores"]
        elif cache is not None and key in cache:
            sc = cache[key]
        else:
            sc = scores_fuer(d, masken)
            if cache is not None:
                cache[key] = sc
        tm, tp = spiele(d, sc, mode, einzel, zwei, totzeit)
        ta = tp if art == "pause" else tm
        vor, _, lat = bewerte(ta, d["ab"], 1e18)
        fa += int(vor)
        if d["klasse"]:
            p = pro.setdefault(d["klasse"], dict(n=0, lat=[]))
            p["n"] += 1
            if lat is not None:
                p["lat"].append(lat)
    n_f = sum(p["n"] for p in pro.values())
    r = dict(fehlalarm=fa / max(1, len(drucke)), drucke=len(drucke))
    for L in latenzen:
        r[f"treffer_{int(L / 60)}min"] = sum(sum(1 for x in p["lat"] if x <= L) for p in pro.values()) / max(1, n_f)
    r["klassen"] = {k: dict(n=p["n"], **{f"treffer_{int(L / 60)}min": sum(1 for x in p["lat"] if x <= L) / max(1, p["n"]) for L in latenzen},
                            latenz_median_s=float(np.median(p["lat"])) if p["lat"] else None)
                    for k, p in sorted(pro.items(), key=lambda kv: KLASSEN.index(kv[0]) if kv[0] in KLASSEN else 99)}
    return r


RASTER_ZWEI = [(s, k, n) for s in (0.6, 0.7, 0.8) for k, n in ((3, 5), (4, 6), (5, 8), (6, 9), (8, 12), (10, 15), (12, 18))]
RASTER_EINZEL = [(s, k, n) for s in (0.6, 0.7, 0.8) for k, n in ((12, 18), (18, 24), (24, 30))]


def kalibriere(drucke, fa_max=0.02, totzeit=True, masken=True, cache=None, ziel="treffer_10min"):
    """Beste pause_2cam-Werte (zwei) bei Fehlalarm <= fa_max; dann beste Meldungs-Werte (einzel) bei <= fa_max."""
    best_z = None
    for z in RASTER_ZWEI:
        r = auswerten(drucke, "pause_2cam", VORHER["einzel"], z, totzeit, masken, "pause", cache=cache)
        if r["fehlalarm"] <= fa_max and (best_z is None or (r[ziel], r["treffer_5min"]) > (best_z[1][ziel], best_z[1]["treffer_5min"])):
            best_z = (z, r)
    best_e = None
    for e in RASTER_EINZEL:
        r = auswerten(drucke, "warn", e, best_z[0] if best_z else VORHER["zwei"], totzeit, masken, "meldung", cache=cache)
        if r["fehlalarm"] <= fa_max and (best_e is None or r[ziel] > best_e[1][ziel]):
            best_e = (e, r)
    return (best_z[0] if best_z else None), (best_e[0] if best_e else None)


def zeile(name, r):
    return (f"| {name} | {r['treffer_5min'] * 100:.1f} % | {r['treffer_10min'] * 100:.1f} % | "
            f"{r['fehlalarm'] * 100:.1f} % | {r['fehlalarm'] * 50:.1f} |")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv")
    ap.add_argument("--ereignisse", help="CSV druck,t,art (wechsel|fortsetzen|xy) aus dem Druckprotokoll für die Totzeit")
    ap.add_argument("--sim", action="store_true")
    ap.add_argument("--drucke", type=int, default=600)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--fa-max", type=float, default=0.02, help="Ziel Fehlalarm je Druck (0,02 = 1 je 50 Drucke)")
    ap.add_argument("--json")
    ap.add_argument("--md")
    a = ap.parse_args(argv)
    if not a.csv and not a.sim:
        ap.error("--csv oder --sim")
    if a.sim:
        kal = simuliere(a.drucke, a.seed)
        pruef = simuliere(a.drucke, a.seed + 100)            # unabhängige Prüfmenge für die kalibrierten Werte
    else:
        kal = pruef = lies_csv(a.csv, a.ereignisse)
    ck, cp = {}, {}
    zwei, einzel = kalibriere(kal, a.fa_max, cache=ck)
    zwei = zwei or VORHER["zwei"]
    einzel = einzel or VORHER["einzel"]
    faelle = [
        ("vorher: Stand JETZT (2 Kameras 3 von 5 ≥ 0,7)", dict(totzeit=False, masken=False)),
        ("+ Totzeit (Wechsel 45 s, Fortsetzen 60 s, Düsen-XY 120 s)", dict(totzeit=True, masken=False)),
        ("+ Ausblendzonen (ohne Totzeit)", dict(totzeit=False, masken=True)),
        ("+ Totzeit + Ausblendzonen", dict(totzeit=True, masken=True)),
        (f"nachher: + kalibriert (2 Kameras {zwei[1]} von {zwei[2]} ≥ {zwei[0]})", dict(totzeit=True, masken=True, zwei=zwei)),
    ]
    out = dict(quelle="simulation" if a.sim else a.csv, drucke=len(pruef), fa_ziel=a.fa_max,
               kalibriert=dict(zwei=zwei, einzel=einzel), pause={}, meldung={})
    md = ["| Verfahren (Pause, `pause_2cam`) | Treffer ≤ 5 min | Treffer ≤ 10 min | Fehlalarm je Druck | Fehlalarme je 50 Drucke |",
          "|---|---|---|---|---|"]
    for name, f in faelle:
        r = auswerten(pruef, "pause_2cam", VORHER["einzel"], f.get("zwei", VORHER["zwei"]), f["totzeit"], f["masken"], "pause", cache=cp)
        out["pause"][name] = r
        md.append(zeile(name, r))
    md += ["", "| Verfahren (Meldung, `warn`) | Treffer ≤ 5 min | Treffer ≤ 10 min | Meldung ohne Fehler je Druck | je 50 Drucke |",
           "|---|---|---|---|---|"]
    for name, f, e in (("vorher: 1 Kamera 18 von 24 ≥ 0,6", dict(totzeit=False, masken=False), VORHER["einzel"]),
                       ("+ Totzeit + Ausblendzonen", dict(totzeit=True, masken=True), VORHER["einzel"]),
                       (f"nachher: + kalibriert ({einzel[1]} von {einzel[2]} ≥ {einzel[0]})", dict(totzeit=True, masken=True), einzel)):
        r = auswerten(pruef, "warn", e, zwei, f["totzeit"], f["masken"], "meldung", cache=cp)
        out["meldung"][name] = r
        md.append(zeile(name, r))
    r_n = out["pause"][faelle[-1][0]]
    md += ["", "Je Fehlerklasse (nachher, Pause):", "", "| Klasse | n | Treffer ≤ 5 min | Treffer ≤ 10 min | Latenz Median |", "|---|---|---|---|---|"]
    for k, v in r_n["klassen"].items():
        md.append(f"| {k} | {v['n']} | {v['treffer_5min'] * 100:.1f} % | {v['treffer_10min'] * 100:.1f} % | "
                  f"{v['latenz_median_s']:.0f} s |" if v["latenz_median_s"] is not None else f"| {k} | {v['n']} | 0 % | 0 % | – |")
    text = "\n".join(md)
    print(text)
    print(f"\nkalibriert auf Fehlalarm <= {a.fa_max * 100:.0f} %: threshold_2cam {zwei[0]}, votes_2cam {zwei[1]}, window_2cam {zwei[2]}; "
          f"threshold {einzel[0]}, votes {einzel[1]}, window {einzel[2]}")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1, ensure_ascii=False)
    if a.md:
        with open(a.md, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    return out


if __name__ == "__main__":
    main()
