"""DTC (5X) Fehlererkennung, Schritt 3: Training (PyTorch, Standard CPU und niedrige Last).

    python train.py arbeit\\split.csv --out arbeit\\lauf1 [--epochen 30] [--groesse 160]
                    [--device cpu|gpu] [--threads 2] [--niedrige-last | --hohe-last] [--weiter]

Kleines MobileNet-ähnliches Netz (gemeinsam.baue_netz), Klassengewichte gegen Ungleichverteilung,
Augmentierung (Helligkeit, Kontrast, Drehung ±8°, Zuschnitt, Spiegeln), AdamW + Kosinus-Lernrate,
Early Stopping auf der Prüfmenge (val): Maß = mittlere Trefferquote der Fehlerklassen minus 2 × Fehlalarm
auf ok-Bildern. Speichert nach jeder Epoche letzter.pt (Fortsetzen mit --weiter nach Abbruch/Neustart),
das beste Modell als modell.pt, verlauf.csv und train_bericht.json. Fortschritt als Einzeiler.
"""
import argparse
import csv
import json
import random
import sys
import time
from pathlib import Path

import numpy as np

from gemeinsam import (KLASSEN, Fortschritt, augmentiere, baue_netz, hardware, hardware_args, json_speichern,
                       lade_bild, lies_manifest, normiere, seeds, speichere_modell)


class Bilder:
    """Bilder eines Teils, einmal geladen und als uint8 im Speicher (5000 Bilder à 160 px ≈ 0,4 GB)."""

    def __init__(self, zeilen, groesse, klassen):
        self.zeilen, self.groesse, self.klassen = zeilen, groesse, klassen
        self.y = np.array([klassen.index(z["klasse"]) for z in zeilen], np.int64)
        self.cache = [None] * len(zeilen)

    def __len__(self):
        return len(self.zeilen)

    def x(self, i):
        if self.cache[i] is None:
            self.cache[i] = (lade_bild(self.zeilen[i]["pfad"], self.groesse) * 255 + 0.5).astype(np.uint8)
        return self.cache[i]


def stapel(daten, idx, rng=None):
    import torch
    xs = []
    for i in idx:
        x = torch.from_numpy(daten.x(i).astype(np.float32) / 255.0)
        if rng is not None:
            x = augmentiere(x, rng)
        xs.append(normiere(x))
    return torch.stack(xs), torch.from_numpy(daten.y[idx])


def klassengewichte(y, n):
    h = np.bincount(y, minlength=n).astype(np.float64)
    w = np.where(h > 0, (h.sum() / np.maximum(h, 1)) ** 0.5, 0.0)       # Wurzel: dämpft extreme Gewichte
    return w / w[h > 0].mean()


def vorhersage(netz, daten, device, bs=64):
    import torch
    netz.eval()
    out = []
    with torch.no_grad():
        for a in range(0, len(daten), bs):
            x, _ = stapel(daten, np.arange(a, min(len(daten), a + bs)))
            out.append(torch.softmax(netz(x.to(device)), 1).cpu().numpy())
    return np.concatenate(out) if out else np.zeros((0, len(daten.klassen)))


def kennzahlen(p, y, klassen, schwelle=0.5):
    """Treffer je Klasse (Top-1), Fehlalarm = ok-Bild mit P(Fehler) >= schwelle, Maß für Early Stopping."""
    ok = klassen.index("ok") if "ok" in klassen else None
    vorh = p.argmax(1)
    treffer = {k: float((vorh[y == i] == i).mean()) if (y == i).any() else None for i, k in enumerate(klassen)}
    fehler_klassen = [v for k, v in treffer.items() if k != "ok" and v is not None]
    fa = None
    erkannt = None
    if ok is not None:
        p_fehler = 1 - p[:, ok]
        if (y == ok).any():
            fa = float((p_fehler[y == ok] >= schwelle).mean())
        if (y != ok).any():
            erkannt = float((p_fehler[y != ok] >= schwelle).mean())
    mass = (np.mean(fehler_klassen) if fehler_klassen else 0.0) - 2 * (fa or 0.0)
    return dict(treffer_je_klasse=treffer, fehler_erkannt=erkannt, fehlalarm_ok=fa,
                genauigkeit=float((vorh == y).mean()) if len(y) else None, mass=float(mass))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("split")
    ap.add_argument("--out", default="arbeit/lauf1")
    ap.add_argument("--epochen", type=int, default=30)
    ap.add_argument("--geduld", type=int, default=6, help="Early Stopping: Epochen ohne Verbesserung")
    ap.add_argument("--groesse", type=int, default=160)
    ap.add_argument("--breite", type=float, default=1.0)
    ap.add_argument("--stapel", type=int, default=32)
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--max-bilder", type=int, default=0, help="nur für Probeläufe: höchstens so viele Trainingsbilder")
    ap.add_argument("--weiter", action="store_true", help="von letzter.pt fortsetzen")
    hardware_args(ap)
    a = ap.parse_args(argv)
    import torch
    seeds(a.seed)
    device = hardware(a.device, a.threads, a.niedrige_last)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    zeilen = lies_manifest(a.split)
    klassen = [k for k in KLASSEN if any(z["klasse"] == k for z in zeilen)]
    teile = {t: [z for z in zeilen if z["teil"] == t] for t in ("train", "val", "test")}
    if a.max_bilder:
        random.Random(a.seed).shuffle(teile["train"])
        teile["train"] = teile["train"][:a.max_bilder]
    tr, va = Bilder(teile["train"], a.groesse, klassen), Bilder(teile["val"], a.groesse, klassen)
    if len(tr) == 0 or len(va) == 0:
        print("FEHLER: Trainings- oder Prüfmenge leer (split.py prüfen)")
        return 2
    netz = baue_netz(len(klassen), a.breite).to(device)
    w = torch.tensor(klassengewichte(tr.y, len(klassen)), dtype=torch.float32, device=device)
    verlust_fn = torch.nn.CrossEntropyLoss(weight=w, label_smoothing=0.05)
    opt = torch.optim.AdamW(netz.parameters(), lr=a.lr, weight_decay=1e-4)
    plan = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, a.epochen))
    start, bestes, ohne, verlauf = 0, -1e9, 0, []
    meta = dict(klassen=klassen, groesse=a.groesse, breite=a.breite, mittel=[0.45] * 3, streuung=[0.25] * 3,
                seed=a.seed, split=str(Path(a.split).resolve()), device=str(device), threads=torch.get_num_threads())
    if a.weiter and (out / "letzter.pt").exists():
        d = torch.load(out / "letzter.pt", map_location="cpu", weights_only=False)
        netz.load_state_dict(d["netz"])
        opt.load_state_dict(d["opt"])
        plan.load_state_dict(d["plan"])
        start, bestes, ohne, verlauf = d["epoche"], d["bestes"], d["ohne"], d["verlauf"]
        random.setstate(d["py_rng"])
        print(f"fortgesetzt nach Epoche {start}")
    rng = random.Random(a.seed + start)
    schritte = (len(tr) + a.stapel - 1) // a.stapel
    fs = Fortschritt("train", (a.epochen - start) * schritte)
    t0 = time.time()
    for ep in range(start, a.epochen):
        netz.train()
        idx = np.random.default_rng(a.seed + ep).permutation(len(tr))
        summe = 0.0
        for s in range(schritte):
            x, y = stapel(tr, idx[s * a.stapel:(s + 1) * a.stapel], rng)
            opt.zero_grad()
            v = verlust_fn(netz(x.to(device)), y.to(device))
            v.backward()
            opt.step()
            summe += float(v.detach())
            fs.melde((ep - start) * schritte + s + 1, f"Epoche {ep + 1}/{a.epochen} | Verlust {summe / (s + 1):.3f}")
        plan.step()
        k = kennzahlen(vorhersage(netz, va, device), va.y, klassen)
        zeile = dict(epoche=ep + 1, verlust=round(summe / schritte, 4), val_mass=round(k["mass"], 4),
                     val_fehler_erkannt=k["fehler_erkannt"], val_fehlalarm_ok=k["fehlalarm_ok"],
                     val_genauigkeit=k["genauigkeit"], sekunden=round(time.time() - t0, 1))
        verlauf.append(zeile)
        if k["mass"] > bestes + 1e-4:
            bestes, ohne = k["mass"], 0
            speichere_modell(out / "modell.pt", netz, dict(meta, epoche=ep + 1, val=k))
        else:
            ohne += 1
        torch.save(dict(netz=netz.state_dict(), opt=opt.state_dict(), plan=plan.state_dict(), epoche=ep + 1,
                        bestes=bestes, ohne=ohne, verlauf=verlauf, py_rng=random.getstate()), out / "letzter.pt")
        print(f"{time.strftime('%H:%M:%S')} | train | Epoche {ep + 1}/{a.epochen} fertig | val Maß {k['mass']:.3f} "
              f"| erkannt {k['fehler_erkannt'] or 0:.2f} | Fehlalarm {k['fehlalarm_ok'] or 0:.3f}"
              f"{' | neues bestes Modell' if ohne == 0 else ''}", flush=True)
        if ohne >= a.geduld:
            print(f"Early Stopping: {a.geduld} Epochen ohne Verbesserung")
            break
    with open(out / "verlauf.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(verlauf[0]))
        wr.writeheader()
        wr.writerows(verlauf)
    json_speichern(out / "train_bericht.json", dict(meta, bestes_mass=bestes, epochen=len(verlauf),
                                                     bilder=dict(train=len(tr), val=len(va)),
                                                     klassengewichte=[round(float(x), 3) for x in w.cpu()],
                                                     dauer_s=round(time.time() - t0, 1), verlauf=verlauf))
    print("bestes Modell ->", out / "modell.pt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
