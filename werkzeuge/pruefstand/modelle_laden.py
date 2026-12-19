"""Lädt freie Modelle aus Thingi10K (Zhou & Jacobson 2016) in modelle/thingi10k.

Nur Lizenzen, die Weitergabe und Bearbeitung erlauben (Public Domain, CC-BY, CC-BY-SA, GPL, LGPL, BSD).
Ausgeschlossen: "Non-Commercial" und "No Derivatives".

  pip install thingi10k          (einmalig, braucht Toms Ja)
  python modelle_laden.py --anzahl 2000
Ziel: Downloads\D5X-Modelle (ca. 2000 Modelle). Das Gesamtpaket landet vorher in
Downloads\D5X-Modelle-Rohdaten und darf danach gelöscht werden.
"""
import argparse
import collections
import json
import os
import random
import shutil

import numpy as np

WURZEL = os.path.dirname(os.path.abspath(__file__))


def frei(lizenz: str) -> bool:
    l = (lizenz or "").lower()
    if "non-commercial" in l or "noncommercial" in l or "no derivatives" in l or "noderivatives" in l:
        return False
    return any(x in l for x in ("public domain", "creative commons", "gpl", "bsd", "cc0"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--anzahl", type=int, default=2000)
    ap.add_argument("--max-dreiecke", type=int, default=400_000)
    ap.add_argument("--min-dreiecke", type=int, default=200)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--ziel", default=os.path.join(os.path.expanduser("~"), "Downloads", "D5X-Modelle"))
    ap.add_argument("--cache", default=os.path.join(os.path.expanduser("~"), "Downloads", "D5X-Modelle-Rohdaten"),
                    help="Gesamtpaket Thingi10K (kann nach dem Laden gelöscht werden)")
    a = ap.parse_args()

    import thingi10k
    thingi10k.init(variant="npz", cache_dir=a.cache)
    alle = list(thingi10k.dataset(num_facets=(a.min_dreiecke, a.max_dreiecke)))
    lizenzen = collections.Counter(e["license"] for e in alle)
    print("Lizenzen im Datensatz:")
    for k, n in lizenzen.most_common():
        print(f"  {n:5d}  {'frei ' if frei(k) else 'NEIN '} {k}")
    gut = [e for e in alle if frei(e["license"])]
    # je "Thing" nur ein Modell (keine Fast-Duplikate), gleichmäßig über Kategorien
    rng = random.Random(a.seed)
    rng.shuffle(gut)
    je_thing, nach_kat = set(), collections.defaultdict(list)
    for e in gut:
        if e["thing_id"] in je_thing:
            continue
        je_thing.add(e["thing_id"])
        nach_kat[e.get("category") or "?"].append(e)
    wahl = []
    while len(wahl) < a.anzahl and any(nach_kat.values()):
        for k in list(nach_kat):
            if nach_kat[k] and len(wahl) < a.anzahl:
                wahl.append(nach_kat[k].pop())
    ziel = a.ziel
    os.makedirs(ziel, exist_ok=True)
    katalog = []
    for e in wahl:
        name = f"{e['file_id']}.npz"
        quelle = e["file_path"]
        if str(quelle).endswith(".npz"):
            shutil.copyfile(quelle, os.path.join(ziel, name))
        else:
            V, F = thingi10k.load_file(quelle)
            np.savez_compressed(os.path.join(ziel, name), vertices=V, facets=F)
        katalog.append({"datei": name, "file_id": int(e["file_id"]), "thing_id": int(e["thing_id"]),
                        "license": e["license"], "author": e.get("author"), "name": e.get("name"),
                        "category": e.get("category"), "num_facets": int(e.get("num_facets") or 0)})
    with open(os.path.join(ziel, "katalog.json"), "w", encoding="utf-8") as fh:
        json.dump(katalog, fh, ensure_ascii=False, indent=0)
    groesse = sum(os.path.getsize(os.path.join(ziel, k["datei"])) for k in katalog) / 1e9
    print(f"{len(katalog)} Modelle in {ziel}, {groesse:.2f} GB (Lizenzen und Autoren in katalog.json)")


if __name__ == "__main__":
    main()
