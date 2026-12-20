"""DTC (5X) Fehlererkennung, Schritt 1: Daten prüfen und Bildliste (manifest.csv) schreiben.

    python daten_pruefen.py D:\\d5x_daten\\bilder --out D:\\d5x_daten\\arbeit

Erwartet <wurzel>/<klasse>/<druck>/<Kamera>_<t>.jpg (oder <wurzel>/<klasse>/<druck>__<name>.jpg).
Prüft: kaputte/leere Bilder, doppelte Bilder (gleicher Inhalt, SHA-1), Bilder in mehreren Klassen,
unbekannte Klassenordner, Auflösungen, Klassenverteilung, Drucke je Klasse, Bilder ohne Druck-Zuordnung.
Schreibt manifest.csv (nur gültige, eindeutige Bilder) und daten_pruefung.json. Rückgabe 0 = ok,
1 = Warnungen (trotzdem nutzbar), 2 = nicht nutzbar (z. B. eine Klasse fehlt ganz).
"""
import argparse
import collections
import sys
from pathlib import Path

from gemeinsam import KLASSEN, MANIFEST_FELDER, datei_hash, finde_bilder, json_speichern, schreibe_csv


def pruefe(wurzel, min_bilder=20, min_drucke=3):
    from PIL import Image
    wurzel = Path(wurzel)
    alle = finde_bilder(wurzel)
    unbekannt = collections.Counter(b["klasse"] for b in alle if b["klasse"] not in KLASSEN)
    kaputt, aufl, gut = [], collections.Counter(), []
    hash_zu = {}
    doppelt, quer = [], []
    for b in alle:
        if b["klasse"] not in KLASSEN:
            continue
        p = wurzel / b["pfad"]
        try:
            if p.stat().st_size == 0:
                raise OSError("leer")
            with Image.open(p) as im:
                im.verify()
            with Image.open(p) as im:
                aufl[f"{im.size[0]}x{im.size[1]}"] += 1
        except Exception as e:                                  # noqa: BLE001 - jedes kaputte Bild melden
            kaputt.append(dict(pfad=b["pfad"], fehler=str(e)[:80]))
            continue
        h = datei_hash(p)
        if h in hash_zu:
            erst = hash_zu[h]
            (quer if erst["klasse"] != b["klasse"] else doppelt).append(dict(pfad=b["pfad"], gleich_wie=erst["pfad"]))
            continue
        hash_zu[h] = b
        gut.append(b)
    je_klasse = collections.Counter(b["klasse"] for b in gut)
    drucke = {k: len({b["druck"] for b in gut if b["klasse"] == k and b["druck"]}) for k in KLASSEN}
    ohne_druck = sum(1 for b in gut if not b["druck"])
    warn, fehler = [], []
    for k in KLASSEN:
        if je_klasse[k] == 0:
            fehler.append(f"Klasse {k}: keine Bilder")
        elif je_klasse[k] < min_bilder:
            warn.append(f"Klasse {k}: nur {je_klasse[k]} Bilder (< {min_bilder})")
        if 0 < drucke[k] < min_drucke:
            warn.append(f"Klasse {k}: nur {drucke[k]} Drucke - Aufteilung nach Druck wird ungenau")
    if ohne_druck:
        warn.append(f"{ohne_druck} Bilder ohne Druck-Zuordnung: werden einzeln aufgeteilt (Leck-Gefahr bei Bildfolgen)")
    if kaputt:
        warn.append(f"{len(kaputt)} kaputte Bilder übergangen")
    if doppelt:
        warn.append(f"{len(doppelt)} doppelte Bilder übergangen")
    if quer:
        warn.append(f"{len(quer)} Bilder liegen in zwei Klassen - Etiketten prüfen (übergangen)")
    if unbekannt:
        warn.append("unbekannte Ordner übergangen: " + ", ".join(f"{k} ({n})" for k, n in unbekannt.items()))
    if je_klasse and max(je_klasse.values()) > 10 * max(1, min(v for v in je_klasse.values() if v)):
        warn.append("starke Ungleichverteilung (> 10:1): Klassengewichte im Training sind an")
    bericht = dict(wurzel=str(wurzel), bilder_gefunden=len(alle), bilder_gueltig=len(gut),
                   je_klasse=dict(je_klasse), drucke_je_klasse=drucke, ohne_druck=ohne_druck,
                   aufloesungen=dict(aufl.most_common(10)), kaputt=kaputt[:50], doppelt=doppelt[:50],
                   in_zwei_klassen=quer[:50], unbekannte_ordner=dict(unbekannt), warnungen=warn, fehler=fehler)
    return gut, bericht


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("wurzel")
    ap.add_argument("--out", default="arbeit")
    ap.add_argument("--min-bilder", type=int, default=20)
    a = ap.parse_args(argv)
    gut, ber = pruefe(a.wurzel, a.min_bilder)
    out = Path(a.out)
    for b in gut:
        b["pfad"] = str((Path(a.wurzel) / b["pfad"]).resolve())
    schreibe_csv(out / "manifest.csv", gut, MANIFEST_FELDER)
    json_speichern(out / "daten_pruefung.json", ber)
    print(f"{ber['bilder_gueltig']} von {ber['bilder_gefunden']} Bildern gültig; je Klasse: "
          + ", ".join(f"{k} {ber['je_klasse'].get(k, 0)} ({ber['drucke_je_klasse'][k]} Drucke)" for k in KLASSEN))
    for w in ber["warnungen"]:
        print("Warnung:", w)
    for f in ber["fehler"]:
        print("FEHLER:", f)
    print("->", out / "manifest.csv")
    return 2 if ber["fehler"] else (1 if ber["warnungen"] else 0)


if __name__ == "__main__":
    sys.exit(main())
