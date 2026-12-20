"""DTC (5X) Fehlererkennung, Schritt 4: Modell prüfen (Konfusionsmatrix, ROC, Schwellen) und ganze Drucke bewerten.

    python eval.py arbeit\\lauf1\\modell.pt arbeit\\split.csv --teil test --out arbeit\\eval1
    python eval.py arbeit\\lauf1\\modell.pt --drucke D:\\d5x_daten\\drucke --out arbeit\\eval1
                   [--mask-k1 "x0,y0,x1,y1; ..."] [--mask-k2 "..."]

Teil 1 (Bildebene, Testmenge): Konfusionsmatrix, Treffer je Klasse, ROC „Fehler gegen ok“ (P(Fehler) = 1 - P(ok))
mit Fläche (AUC), AUC je Fehlerklasse, Schwellentabelle 0,30 … 0,90 (erkannt / Fehlalarm), Bilder
konfusion.png und roc.png, eval_bericht.json.
Teil 2 (--drucke): Bildfolgen ganzer Drucke <ordner>/<druck>/K1_<t>.jpg, K2_<t>.jpg, info.json {klasse, fehler_ab}
-> bewertungen.csv (druck,kamera,t,score,fehler_klasse,fehler_ab) für auswertung.py --csv (pro Druck,
Abstimmung über die Zeit, 2 Kameras). Ausblendzonen werden vor dem Modell geschwärzt wie im Drucker.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

from gemeinsam import (KLASSEN, Fortschritt, hardware, hardware_args, json_speichern, lade_bild, lade_modell,
                       lies_manifest, normiere, schreibe_csv)


def bewerte_pfade(netz, meta, pfade, device, masken_je=None, bs=32, schritt="eval"):
    """-> Wahrscheinlichkeiten (n, Klassen). masken_je: Liste (je Pfad) von Rechteck-Listen oder None."""
    import torch
    out = []
    fs = Fortschritt(schritt, len(pfade))
    with torch.no_grad():
        for a in range(0, len(pfade), bs):
            xs = [normiere(torch.from_numpy(lade_bild(p, meta["groesse"], masken_je[a + i] if masken_je else None)))
                  for i, p in enumerate(pfade[a:a + bs])]
            out.append(torch.softmax(netz(torch.stack(xs).to(device)), 1).cpu().numpy())
            fs.melde(min(len(pfade), a + bs), f"{min(len(pfade), a + bs)} von {len(pfade)} Bildern")
    return np.concatenate(out) if out else np.zeros((0, len(meta["klassen"])))


def roc(score, positiv):
    """-> (fpr, tpr, schwellen, auc) ohne sklearn."""
    o = np.argsort(-score, kind="mergesort")
    s, y = score[o], positiv[o].astype(np.float64)
    P, N = y.sum(), (1 - y).sum()
    if P == 0 or N == 0:
        return np.array([0, 1.0]), np.array([0, 1.0]), np.array([1.0, 0.0]), None
    tps, fps = np.cumsum(y), np.cumsum(1 - y)
    letzte = np.r_[np.where(np.diff(s))[0], len(s) - 1]
    tpr = np.r_[0, tps[letzte] / P]
    fpr = np.r_[0, fps[letzte] / N]
    return fpr, tpr, np.r_[1.0 + 1e-9, s[letzte]], float(np.trapezoid(tpr, fpr) if hasattr(np, "trapezoid") else np.trapz(tpr, fpr))


def schwellentabelle(p_fehler, ist_fehler):
    zeilen = []
    for s in np.arange(0.30, 0.91, 0.05):
        zeilen.append(dict(schwelle=round(float(s), 2),
                           erkannt=float((p_fehler[ist_fehler] >= s).mean()) if ist_fehler.any() else None,
                           fehlalarm=float((p_fehler[~ist_fehler] >= s).mean()) if (~ist_fehler).any() else None))
    return zeilen


def bild_konfusion(m, klassen, pfad):
    from PIL import Image, ImageDraw
    n, z = len(klassen), 64
    rand = 120
    im = Image.new("RGB", (rand + n * z + 10, rand + n * z + 10), "white")
    d = ImageDraw.Draw(im)
    zeilen_summe = np.maximum(m.sum(1, keepdims=True), 1)
    for i in range(n):
        d.text((5, rand + i * z + z // 2 - 5), klassen[i][:14], fill="black")
        d.text((rand + i * z + 4, rand - 20 - (i % 2) * 14), klassen[i][:10], fill="black")
        for j in range(n):
            a = m[i, j] / zeilen_summe[i, 0]
            farbe = (int(255 - 200 * a), int(255 - 120 * a), int(255 - 60 * a))
            d.rectangle([rand + j * z, rand + i * z, rand + (j + 1) * z - 1, rand + (i + 1) * z - 1], fill=farbe, outline="grey")
            d.text((rand + j * z + 8, rand + i * z + z // 2 - 5), f"{int(m[i, j])}", fill="black")
    d.text((5, 5), "Konfusionsmatrix: Zeile = wahr, Spalte = erkannt", fill="black")
    im.save(pfad)


def bild_roc(kurven, pfad):
    from PIL import Image, ImageDraw
    g, r = 360, 40
    im = Image.new("RGB", (g + 2 * r + 160, g + 2 * r), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([r, r, r + g, r + g], outline="black")
    d.line([r, r + g, r + g, r], fill=(200, 200, 200))
    farben = [(0, 90, 110), (230, 120, 20), (60, 160, 60), (160, 40, 40), (90, 60, 160), (120, 120, 120)]
    for k, (name, fpr, tpr, auc) in enumerate(kurven):
        pkt = [(r + float(x) * g, r + g - float(y) * g) for x, y in zip(fpr, tpr)]
        if len(pkt) > 1:
            d.line(pkt, fill=farben[k % len(farben)], width=2)
        d.text((r + g + 10, r + 14 * k), f"{name} AUC {auc:.3f}" if auc is not None else f"{name} -", fill=farben[k % len(farben)])
    d.text((r, r + g + 8), "Fehlalarm-Anteil (ok-Bilder)", fill="black")
    d.text((5, 8), "ROC: erkannt (Fehlerbilder) gegen Fehlalarm", fill="black")
    im.save(pfad)


def lies_masken(a):
    from gemeinsam import KLASSEN as _  # noqa: F401  (nur damit gemeinsam geladen ist)
    m = {}
    for c in ("K1", "K2"):
        t = getattr(a, "mask_" + c.lower())
        m[c] = []
        for teil in (t or "").split(";"):
            if teil.strip():
                v = [float(x) for x in teil.split(",")]
                if len(v) != 4:
                    raise SystemExit(f"--mask-{c.lower()}: vier Werte je Rechteck")
                m[c].append(tuple(v))
    return m


def drucke_bewerten(netz, meta, ordner, device, masken, out):
    zeilen, pfade, mj = [], [], []
    for d in sorted(p for p in Path(ordner).iterdir() if p.is_dir()):
        info = json.loads((d / "info.json").read_text(encoding="utf-8")) if (d / "info.json").exists() else {}
        for b in sorted(d.iterdir()):
            if b.suffix.lower() not in (".jpg", ".jpeg", ".png") or "_" not in b.stem:
                continue
            kam, t = b.stem.split("_", 1)
            try:
                t = float(t)
            except ValueError:
                continue
            zeilen.append(dict(druck=d.name, kamera=kam.upper(), t=t, fehler_klasse=info.get("klasse") or "",
                               fehler_ab="" if info.get("fehler_ab") is None else info["fehler_ab"]))
            pfade.append(str(b))
            mj.append(masken.get(kam.upper(), []))
    p = bewerte_pfade(netz, meta, pfade, device, mj, schritt="drucke")
    ok = meta["klassen"].index("ok")
    for z, pz in zip(zeilen, p):
        z["score"] = round(float(1 - pz[ok]), 4)
        z["klasse_erkannt"] = meta["klassen"][int(np.argmax(pz))]
    schreibe_csv(Path(out) / "bewertungen.csv", zeilen,
                 ["druck", "kamera", "t", "score", "fehler_klasse", "fehler_ab", "klasse_erkannt"])
    return len({z["druck"] for z in zeilen}), len(zeilen)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("modell")
    ap.add_argument("split", nargs="?")
    ap.add_argument("--teil", default="test")
    ap.add_argument("--drucke", help="Ordner mit ganzen Drucken (Bildfolgen) -> bewertungen.csv")
    ap.add_argument("--out", default="arbeit/eval")
    ap.add_argument("--mask-k1", default="")
    ap.add_argument("--mask-k2", default="")
    hardware_args(ap)
    a = ap.parse_args(argv)
    if not a.split and not a.drucke:
        ap.error("split.csv oder --drucke angeben")
    device = hardware(a.device, a.threads, a.niedrige_last)
    netz, meta = lade_modell(a.modell)
    netz.to(device)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    bericht = dict(modell=str(Path(a.modell).resolve()), klassen=meta["klassen"])
    if a.split:
        zeilen = [z for z in lies_manifest(a.split) if z.get("teil", a.teil) == a.teil]
        kl = meta["klassen"]
        zeilen = [z for z in zeilen if z["klasse"] in kl]
        y = np.array([kl.index(z["klasse"]) for z in zeilen])
        p = bewerte_pfade(netz, meta, [z["pfad"] for z in zeilen], device)
        n = len(kl)
        m = np.zeros((n, n), int)
        for yi, pi in zip(y, p.argmax(1)):
            m[yi, pi] += 1
        ok = kl.index("ok")
        p_fehler = 1 - p[:, ok]
        ist_fehler = y != ok
        kurven = []
        fpr, tpr, _, auc = roc(p_fehler, ist_fehler)
        kurven.append(("Fehler gesamt", fpr, tpr, auc))
        auc_je = {}
        for i, k in enumerate(kl):
            if k == "ok" or not (y == i).any():
                continue
            sel = (y == i) | (y == ok)
            f2, t2, _, a2 = roc(p_fehler[sel], y[sel] == i)
            auc_je[k] = a2
            kurven.append((k, f2, t2, a2))
        bild_konfusion(m, kl, out / "konfusion.png")
        bild_roc(kurven, out / "roc.png")
        bericht.update(teil=a.teil, bilder=len(zeilen), konfusion=m.tolist(),
                       treffer_je_klasse={k: (float(m[i, i] / m[i].sum()) if m[i].sum() else None) for i, k in enumerate(kl)},
                       genauigkeit=float(np.trace(m) / max(1, m.sum())), auc_fehler=auc, auc_je_klasse=auc_je,
                       schwellen=schwellentabelle(p_fehler, ist_fehler))
        print(f"{a.teil}: {len(zeilen)} Bilder, Genauigkeit {bericht['genauigkeit']:.3f}, AUC Fehler/ok "
              f"{auc if auc is not None else float('nan'):.3f}")
        for s in bericht["schwellen"][::2]:
            print(f"  Schwelle {s['schwelle']:.2f}: erkannt {s['erkannt'] or 0:.3f}, Fehlalarm {s['fehlalarm'] or 0:.3f}")
    if a.drucke:
        nd, nb = drucke_bewerten(netz, meta, a.drucke, device, lies_masken(a), out)
        bericht.update(drucke=nd, druckbilder=nb, bewertungen=str(out / "bewertungen.csv"))
        print(f"{nd} Drucke, {nb} Bilder bewertet -> {out / 'bewertungen.csv'}  (weiter mit auswertung.py --csv)")
    json_speichern(out / "eval_bericht.json", bericht)
    return 0


if __name__ == "__main__":
    sys.exit(main())
