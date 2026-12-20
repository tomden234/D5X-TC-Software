"""DTC (5X) Fehlererkennung, Schritt 2: Aufteilung 70/15/15 nach DRUCK (nicht nach Bild), ohne Leck.

    python split.py arbeit\\manifest.csv --out arbeit\\split.csv [--seed 7] [--anteile 70,15,15]

Alle Bilder eines Drucks landen im selben Teil (Training, Prüfung während des Trainings = val, Test). Je Klasse
werden die Drucke für sich gemischt und aufgeteilt, damit jede Klasse in allen drei Teilen vorkommt.
Bilder ohne Druck-Zuordnung zählen als eigener Druck. Gleicher Seed -> gleiche Aufteilung.
"""
import argparse
import collections
import random
import sys

from gemeinsam import MANIFEST_FELDER, KLASSEN, lies_manifest, schreibe_csv, json_speichern


def teile_auf(zeilen, anteile=(70, 15, 15), seed=7):
    gruppen = collections.OrderedDict()
    for i, z in enumerate(zeilen):
        key = (z["klasse"], z["druck"] or f"_einzeln_{i}")
        gruppen.setdefault(key, []).append(z)
    je_klasse = collections.defaultdict(list)
    for (kl, dr), zs in gruppen.items():
        je_klasse[kl].append((dr, zs))
    rng = random.Random(seed)
    s = sum(anteile)
    teil_von = {}
    for kl in sorted(je_klasse):
        drucke = sorted(je_klasse[kl], key=lambda x: x[0])
        rng.shuffle(drucke)
        n = len(drucke)
        n_test = max(1, round(n * anteile[2] / s)) if n >= 3 else 0
        n_val = max(1, round(n * anteile[1] / s)) if n >= 3 else (1 if n == 2 else 0)
        for j, (dr, zs) in enumerate(drucke):
            teil = "test" if j < n_test else ("val" if j < n_test + n_val else "train")
            teil_von[(kl, dr)] = teil
    out = []
    for (kl, dr), zs in gruppen.items():
        for z in zs:
            out.append(dict(z, teil=teil_von[(kl, dr)]))
    return out


def leck_pruefung(zeilen):
    """-> Liste der Drucke, die in mehr als einem Teil vorkommen (soll leer sein)."""
    wo = collections.defaultdict(set)
    for z in zeilen:
        if z["druck"]:
            wo[(z["klasse"], z["druck"])].add(z["teil"])
    return [f"{k[0]}/{k[1]}" for k, v in wo.items() if len(v) > 1]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest")
    ap.add_argument("--out", default="arbeit/split.csv")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--anteile", default="70,15,15")
    a = ap.parse_args(argv)
    anteile = tuple(int(x) for x in a.anteile.split(","))
    zeilen = teile_auf(lies_manifest(a.manifest), anteile, a.seed)
    leck = leck_pruefung(zeilen)
    if leck:
        print("FEHLER: Drucke in mehreren Teilen:", leck[:10])
        return 2
    schreibe_csv(a.out, zeilen, MANIFEST_FELDER + ["teil"])
    tab = collections.Counter((z["teil"], z["klasse"]) for z in zeilen)
    uebersicht = {t: {k: tab[(t, k)] for k in KLASSEN} for t in ("train", "val", "test")}
    json_speichern(a.out.rsplit(".", 1)[0] + "_uebersicht.json", dict(seed=a.seed, anteile=anteile, bilder=uebersicht))
    for t in ("train", "val", "test"):
        print(f"{t:5s}: " + ", ".join(f"{k} {uebersicht[t][k]}" for k in KLASSEN))
    print("kein Leck (jeder Druck in genau einem Teil) ->", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
