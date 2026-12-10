#!/usr/bin/env python3
"""DTC (5X) - Fehlererkennung K1/K2: Auswertung Treffer / Fehlalarm je Fehlerklasse.

Spielt Kamera-Bewertungen (Score je Bild) Druck fuer Druck durch dieselbe
Logik wie das Klipper-Modul (cam_alarm + decide aus d5x_fehlererkennung.py)
und zaehlt je Fehlerklasse:
  Treffer   = Druck mit Fehler, Aktion innerhalb max_latenz_s nach Fehlerbeginn
  Fehlalarm = Druck mit Aktion VOR dem Fehler bzw. ohne Fehler
Eingabe:
  --csv datei.csv   echte Bewertungen (Teil 3): Spalten
                    druck,kamera,t,score,fehler_klasse,fehler_ab
                    (fehler_klasse/fehler_ab leer = fehlerfreier Druck)
  --sim             Simulation (Annahmen unten, KEINE Messung)
Nur CPU, ein Kern, Laufzeit wenige Sekunden.
"""
import argparse
import collections
import csv
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'klipper', 'extras'))
from d5x_fehlererkennung import cam_alarm, decide  # noqa: E402

KLASSEN = ['spaghetti', 'abloesung', 'layer_shift', 'unterextrusion', 'klumpen']

# ---- Simulations-Annahmen (vorsichtig, in OFFENE_ANNAHMEN.md) -------------
# Einzelbild-Trefferquote je Klasse und Kamera bei Schwelle 0,6, so gewaehlt,
# dass der Mittelwert ueber alle Fehlerbilder ~63 % ergibt (Stand heute).
SICHT = {  # Klasse: (K1, K2)
    'spaghetti': (0.80, 0.75), 'abloesung': (0.65, 0.70), 'layer_shift': (0.55, 0.60),
    'unterextrusion': (0.45, 0.40), 'klumpen': (0.62, 0.58)}
FA_BILD = 0.03      # Einzelbild-Fehlalarm bei Schwelle 0,6 (angenommen)
RHO = 0.85          # Korrelation aufeinanderfolgender Bilder (AR(1), 10 s Abstand)
SCHWELLE_REF = 0.6


def _ar1(rng, n, rho):
    e = rng.standard_normal(n)
    x = np.empty(n)
    x[0] = e[0]
    s = math.sqrt(1 - rho * rho)
    for i in range(1, n):
        x[i] = rho * x[i - 1] + s * e[i]
    return x


def _probit(p):
    # Umkehrung der Normalverteilung (genau genug fuer 0.01..0.99)
    from statistics import NormalDist
    return NormalDist().inv_cdf(p)


def simuliere(n_drucke=600, anteil_fehler=0.5, dt=10.0, seed=1):
    """-> Liste von Drucken: dict(klasse, ab, t, scores{K1, K2})"""
    rng = np.random.default_rng(seed)
    z_ref = _probit(1 - FA_BILD)               # Latent-Schwelle, die 0,6 entspricht
    drucke = []
    for d in range(n_drucke):
        dauer = rng.uniform(1.0, 6.0) * 3600
        n = int(dauer / dt)
        t = np.arange(n) * dt
        fehler = rng.random() < anteil_fehler
        klasse = KLASSEN[rng.integers(len(KLASSEN))] if fehler else ''
        ab = rng.uniform(0.15, 0.9) * dauer if fehler else None
        scores = {}
        for ci, cam in enumerate(('K1', 'K2')):
            lat = _ar1(rng, n, RHO)
            # Teile (z. B. Faeden) sehen manchmal laenger "fehlerhaft" aus: Stoerphasen
            if rng.random() < 0.10:
                a = rng.integers(0, n)
                lat[a:a + int(rng.uniform(3, 12))] += rng.uniform(1.0, 2.0)
            if fehler:
                i0 = int(ab / dt)
                p = SICHT[klasse][ci]
                lat[i0:] += z_ref - _probit(1 - p)     # verschiebt so, dass P(> z_ref) = p
            # Latent -> Score 0..1, Schwelle z_ref entspricht Score 0,6
            sc = 1 / (1 + np.exp(-(lat - z_ref) * 1.6 - math.log(0.6 / 0.4)))
            scores[cam] = sc
        drucke.append(dict(klasse=klasse, ab=ab, t=t, scores=scores))
    return drucke


def lies_csv(pfad):
    g = collections.OrderedDict()
    with open(pfad, newline='') as f:
        for r in csv.DictReader(f):
            d = g.setdefault(r['druck'], dict(klasse=r.get('fehler_klasse') or '', ab=None, rows=[]))
            if r.get('fehler_ab'):
                d['ab'] = float(r['fehler_ab'])
            d['rows'].append((float(r['t']), r['kamera'].upper(), float(r['score'])))
    drucke = []
    for d in g.values():
        ts = sorted({t for t, _, _ in d['rows']})
        idx = {t: i for i, t in enumerate(ts)}
        sc = {c: np.full(len(ts), np.nan) for c in ('K1', 'K2')}
        for t, c, s in d['rows']:
            if c in sc:
                sc[c][idx[t]] = s
        drucke.append(dict(klasse=d['klasse'], ab=d['ab'], t=np.array(ts), scores=sc))
    return drucke


EINZEL = (0.6, 18, 24)    # Standard fuer eine Kamera allein (threshold, votes, window)


def spiele(druck, mode, schwelle, k, n, start_delay=120.0, max_latenz=300.0, einzel=None):
    """Klipper-Logik Bild fuer Bild -> erste Zeit einer Meldung (warn/pause) und einer Pause.
    pause_2cam: (schwelle, k, n) gelten fuer die Einigkeit, einzel fuer Meldungen."""
    if mode == 'pause_2cam':
        s1, k1, n1 = einzel or EINZEL
    else:
        s1, k1, n1 = schwelle, k, n
    hist = {c: collections.deque(maxlen=max(n, n1)) for c in druck['scores']}
    ab = druck['ab']
    t_any = t_pause = None
    for i, t in enumerate(druck['t']):
        online = {}
        for c, arr in druck['scores'].items():
            s = arr[i]
            online[c] = not math.isnan(s)
            if online[c]:
                hist[c].append(s)
        if t < start_delay:
            continue
        alarms = {c: cam_alarm(hist[c], s1, k1, n1) for c in hist}
        alarms2 = {c: cam_alarm(hist[c], schwelle, k, n) for c in hist}
        act = decide(mode, alarms, online, alarms2)
        if act and t_any is None:
            t_any = t
        if act == 'pause' and t_pause is None:
            t_pause = t
        if t_pause is not None or (ab is not None and t > ab + max_latenz):
            break
    return t_any, t_pause


def _bewerte(t_act, ab, max_latenz):
    """-> (fehlalarm, treffer, latenz)"""
    if t_act is None:
        return False, False, None
    if ab is None or t_act < ab:
        return True, False, None
    lat = t_act - ab
    return False, lat <= max_latenz, lat


def auswerten(drucke, mode, schwelle, k, n, max_latenz=300.0, art='pause'):
    """art = 'pause' (nur Pausen zaehlen) oder 'meldung' (Warnung oder Pause)."""
    pro = {}
    fa = nd = 0
    for d in drucke:
        t_any, t_pause = spiele(d, mode, schwelle, k, n, max_latenz=max_latenz)
        vor, hit, lat = _bewerte(t_pause if art == 'pause' else t_any, d['ab'], max_latenz)
        nd += 1
        fa += int(vor)
        if d['klasse']:
            p = pro.setdefault(d['klasse'], dict(n=0, treffer=0, lat=[]))
            p['n'] += 1
            p['treffer'] += int(hit)
            if hit:
                p['lat'].append(lat)
    ges_n = sum(p['n'] for p in pro.values())
    ges_t = sum(p['treffer'] for p in pro.values())
    return dict(treffer=ges_t / max(ges_n, 1), fehlalarm=fa / max(nd, 1),
                klassen={kl: dict(n=p['n'], treffer=p['treffer'] / max(p['n'], 1),
                                  latenz_s=float(np.median(p['lat'])) if p['lat'] else None)
                         for kl, p in sorted(pro.items(), key=lambda x: KLASSEN.index(x[0]) if x[0] in KLASSEN else 99)})


def einzelbild(drucke, schwelle=SCHWELLE_REF, cam='K1'):
    """Heutiger Massstab: Einzelbild-Trefferquote auf Fehlerbildern, Fehlalarm auf guten Bildern."""
    hit = tot = fa = gut = 0
    for d in drucke:
        s = d['scores'][cam]
        t = d['t']
        bad = (t >= d['ab']) if d['ab'] is not None else np.zeros(len(t), bool)
        ok = ~np.isnan(s)
        hit += int(np.sum((s >= schwelle) & bad & ok))
        tot += int(np.sum(bad & ok))
        fa += int(np.sum((s >= schwelle) & ~bad & ok))
        gut += int(np.sum(~bad & ok))
    return hit / max(tot, 1), fa / max(gut, 1)


def suche(drucke, mode, fa_max=0.05, max_latenz=300.0, art='pause'):
    best = None
    rows = []
    # Fenster bis 30 Bilder (= 5 min bei 10 s): Fehler bleiben sichtbar, Stoerungen nicht
    for schwelle in (0.5, 0.6, 0.7, 0.8):
        for k, n in ((1, 1), (3, 5), (6, 10), (9, 12), (12, 18), (15, 18), (18, 24), (24, 30)):
            r = auswerten(drucke, mode, schwelle, k, n, max_latenz=max_latenz, art=art)
            rows.append((schwelle, k, n, r['treffer'], r['fehlalarm']))
            if r['fehlalarm'] <= fa_max and (best is None or r['treffer'] > best[1]['treffer']):
                best = ((schwelle, k, n), r)
    return best, rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--csv')
    ap.add_argument('--sim', action='store_true')
    ap.add_argument('--drucke', type=int, default=600)
    ap.add_argument('--json', help='Ergebnis als JSON speichern')
    ap.add_argument('--max-latenz', type=float, default=300.0, help='Treffer nur bis so viele s nach Fehlerbeginn')
    a = ap.parse_args(argv)
    if not a.csv and not a.sim:
        ap.error('--csv oder --sim')
    drucke = lies_csv(a.csv) if a.csv else simuliere(a.drucke)
    out = dict(quelle='simulation' if a.sim else a.csv, drucke=len(drucke), max_latenz_s=a.max_latenz)
    out['einzelbild_K1'] = dict(zip(('treffer', 'fehlalarm'), einzelbild(drucke)))
    out['heute_1bild_1cam'] = auswerten(drucke, 'pause_1cam', 0.6, 1, 1, max_latenz=a.max_latenz)
    out['modi'] = {}
    for mode, art in (('warn', 'meldung'), ('pause_1cam', 'pause'), ('pause_2cam', 'pause')):
        best, rows = suche(drucke, mode, max_latenz=a.max_latenz, art=art)
        if best and mode == 'pause_2cam':
            best[1]['meldungen'] = auswerten(drucke, mode, *best[0], max_latenz=a.max_latenz, art='meldung')
        out['modi'][mode] = dict(art=art, beste=dict(schwelle=best[0][0], votes=best[0][1], window=best[0][2],
                                            **best[1]) if best else None,
                                 raster=[dict(schwelle=s, votes=k, window=n, treffer=t, fehlalarm=f)
                                         for s, k, n, t, f in rows])
    if a.json:
        with open(a.json, 'w') as f:
            json.dump(out, f, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != 'modi'}, indent=1)[:2000])
    for m, v in out['modi'].items():
        print(m, json.dumps(v['beste'], indent=1) if v['beste'] else 'keine Einstellung <= 5 % Fehlalarm')
    return out


if __name__ == '__main__':
    main()
