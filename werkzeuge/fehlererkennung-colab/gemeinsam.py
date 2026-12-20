"""DTC (5X) Fehlererkennung (Aufgabe 6): gemeinsame Teile der Skripte.

Klassen, Bildliste (manifest.csv), Bild laden/augmentieren, kleines MobileNet-ähnliches Netz (PyTorch),
Hardware-Schalter (--device cpu|gpu --threads N --niedrige-last) und Fortschritt als Einzeiler.
torch wird nur geladen, wo es gebraucht wird (daten_pruefen/split laufen ohne).
"""
import csv
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path

KLASSEN = ["ok", "spaghetti", "abloesung", "layer_shift", "unterextrusion", "klumpen"]
BILD_ENDUNGEN = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
MANIFEST_FELDER = ["pfad", "klasse", "druck", "kamera", "t"]


# ------------------------------------------------------------------ Bildliste
def druck_aus_pfad(rel: Path):
    """Druck-Gruppe: daten/<klasse>/<druck>/<bild> -> <druck>; daten/<klasse>/<druck>__<rest>.jpg -> <druck>;
    sonst None (Bild ohne Druck-Zuordnung, wird beim Aufteilen einzeln behandelt und gemeldet)."""
    teile = rel.parts
    if len(teile) >= 3:
        return teile[1]
    stem = rel.stem
    if "__" in stem:
        return stem.split("__", 1)[0]
    return None


def kamera_zeit_aus_name(stem: str):
    """'K1_000120' -> ('K1', 120.0); sonst ('', '')."""
    for teil in (stem.split("__")[-1],):
        b = teil.split("_")
        if len(b) >= 2 and b[0].upper() in ("K1", "K2", "K3", "K4"):
            try:
                return b[0].upper(), float(b[1])
            except ValueError:
                return b[0].upper(), ""
    return "", ""


def finde_bilder(wurzel):
    """daten/<klasse>/... -> Liste von dict(pfad, klasse, druck, kamera, t). Unbekannte Ordner werden übergangen."""
    wurzel = Path(wurzel)
    out = []
    for p in sorted(wurzel.rglob("*")):
        if p.suffix.lower() not in BILD_ENDUNGEN or not p.is_file():
            continue
        rel = p.relative_to(wurzel)
        if len(rel.parts) < 2:
            continue
        kl = rel.parts[0].lower()
        kam, t = kamera_zeit_aus_name(p.stem)
        out.append(dict(pfad=rel.as_posix(), klasse=kl, druck=druck_aus_pfad(rel) or "", kamera=kam, t=t))
    return out


def lies_manifest(pfad):
    with open(pfad, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def schreibe_csv(pfad, zeilen, felder):
    Path(pfad).parent.mkdir(parents=True, exist_ok=True)
    with open(pfad, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=felder, extrasaction="ignore")
        w.writeheader()
        w.writerows(zeilen)


def datei_hash(pfad, n=1 << 20):
    h = hashlib.sha1()
    with open(pfad, "rb") as f:
        while True:
            b = f.read(n)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------ Hardware / Last
def hardware(device="cpu", threads=2, niedrige_last=True):
    """Stellt torch-Threads, Gerät und (optional) niedrige Prozess-Priorität ein. -> torch.device"""
    import torch
    if niedrige_last:
        threads = max(1, min(threads, 2))
        senke_prioritaet()
    torch.set_num_threads(max(1, threads))
    try:
        torch.set_num_interop_threads(1)
    except RuntimeError:
        pass
    if device == "gpu":
        if torch.cuda.is_available():
            return torch.device("cuda")
        print("Hinweis: --device gpu gewählt, aber keine CUDA-Grafikkarte gefunden -> CPU", flush=True)
    return torch.device("cpu")


def senke_prioritaet():
    """Windows: 'niedriger als normal'; Linux/macOS: nice 10. Fehler werden ignoriert."""
    try:
        if sys.platform == "win32":
            import ctypes
            k = ctypes.windll.kernel32
            k.SetPriorityClass(k.GetCurrentProcess(), 0x00004000)   # BELOW_NORMAL_PRIORITY_CLASS
        else:
            os.nice(10)
    except Exception:
        pass


def hardware_args(ap, threads=2):
    ap.add_argument("--device", choices=["cpu", "gpu"], default="cpu", help="Standard cpu; gpu nur wenn CUDA da ist")
    ap.add_argument("--threads", type=int, default=threads, help="CPU-Threads (Standard %(default)s)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--niedrige-last", dest="niedrige_last", action="store_true", default=True,
                   help="Standard: höchstens 2 Threads, niedrige Priorität")
    g.add_argument("--hohe-last", dest="niedrige_last", action="store_false",
                   help="alle --threads, normale Priorität (nachts auf Toms Laptop erlaubt)")


def seeds(seed):
    random.seed(seed)
    try:
        import numpy as np
        np.random.seed(seed)
    except ImportError:
        pass
    try:
        import torch
        torch.manual_seed(seed)
    except ImportError:
        pass


class Fortschritt:
    """Einzeiler: '12:03:44 | train | Epoche 3/20 | 45 % | Verlust 0.412 | Rest ~6 min'."""

    def __init__(self, schritt, gesamt, alle_s=5.0, aus=sys.stdout):
        self.schritt, self.gesamt, self.alle_s, self.aus = schritt, max(1, gesamt), alle_s, aus
        self.t0 = self.tl = time.time()

    def melde(self, i, text="", erzwingen=False):
        now = time.time()
        if not erzwingen and now - self.tl < self.alle_s and i < self.gesamt:
            return
        self.tl = now
        anteil = min(1.0, i / self.gesamt)
        rest = (now - self.t0) / anteil * (1 - anteil) if anteil > 0 else 0
        print(f"{time.strftime('%H:%M:%S')} | {self.schritt} | {anteil * 100:3.0f} % | {text} | Rest ~{rest / 60:.0f} min",
              file=self.aus, flush=True)


# ------------------------------------------------------------------ Bilder
def lade_bild(pfad, groesse, masken=None):
    """-> float32-Array (3, g, g) 0..1. masken: Rechtecke (x0, y0, x1, y1) als Anteil, werden geschwärzt."""
    import numpy as np
    from PIL import Image
    with Image.open(pfad) as im:
        im = im.convert("RGB").resize((groesse, groesse), Image.BILINEAR)
        a = np.asarray(im, dtype=np.float32) / 255.0
    if masken:
        a = a.copy()
        for x0, y0, x1, y1 in masken:
            a[int(y0 * groesse):int(round(y1 * groesse)), int(x0 * groesse):int(round(x1 * groesse))] = 0.0
    return a.transpose(2, 0, 1)


def augmentiere(x, rng):
    """Helligkeit ±25 %, Kontrast ±15 %, Drehung ±8° (kleine Schritte), Zuschnitt 85–100 %, waagerecht spiegeln.
    x: torch-Tensor (3, H, W)."""
    import torch
    import torch.nn.functional as F
    c, h, w = x.shape
    x = x * (1 + rng.uniform(-0.25, 0.25))
    m = x.mean()
    x = (x - m) * (1 + rng.uniform(-0.15, 0.15)) + m
    if rng.random() < 0.5:
        x = torch.flip(x, dims=[2])
    s = rng.uniform(0.85, 1.0)
    a = rng.uniform(-8, 8) * 3.14159265 / 180
    tx, ty = rng.uniform(-(1 - s), 1 - s), rng.uniform(-(1 - s), 1 - s)
    import math
    theta = torch.tensor([[s * math.cos(a), -s * math.sin(a), tx], [s * math.sin(a), s * math.cos(a), ty]],
                         dtype=x.dtype).unsqueeze(0)
    grid = F.affine_grid(theta, (1, c, h, w), align_corners=False)
    x = F.grid_sample(x.unsqueeze(0), grid, padding_mode="reflection", align_corners=False)[0]
    return x.clamp(0, 1)


MITTEL = (0.45, 0.45, 0.45)
STREUUNG = (0.25, 0.25, 0.25)


# ------------------------------------------------------------------ Netz
def baue_netz(n_klassen=len(KLASSEN), breite=1.0):
    """Kleines MobileNet-ähnliches Netz: 3x3-Faltung, 5 tiefenweise trennbare Blöcke, globales Mittel, Dropout,
    linear. Bei 160 px etwa 0,06 GFLOP je Bild, ~48 000 Gewichte (bei breite 1.0)."""
    import torch.nn as nn

    def kn(c):
        return max(8, int(c * breite + 0.5))

    def dw(cin, cout, s):
        return [nn.Conv2d(cin, cin, 3, s, 1, groups=cin, bias=False), nn.BatchNorm2d(cin), nn.ReLU(inplace=True),
                nn.Conv2d(cin, cout, 1, 1, 0, bias=False), nn.BatchNorm2d(cout), nn.ReLU(inplace=True)]

    k = [kn(16), kn(32), kn(64), kn(96), kn(128), kn(160)]
    schichten = [nn.Conv2d(3, k[0], 3, 2, 1, bias=False), nn.BatchNorm2d(k[0]), nn.ReLU(inplace=True)]
    for i in range(5):
        schichten += dw(k[i], k[i + 1], 2)
    schichten += [nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Dropout(0.2), nn.Linear(k[5], n_klassen)]
    return nn.Sequential(*schichten)


def speichere_modell(pfad, netz, meta):
    import torch
    torch.save({"zustand": netz.state_dict(), "meta": meta}, pfad)


def lade_modell(pfad):
    import torch
    d = torch.load(pfad, map_location="cpu", weights_only=False)
    meta = d["meta"]
    netz = baue_netz(len(meta["klassen"]), meta.get("breite", 1.0))
    netz.load_state_dict(d["zustand"])
    netz.eval()
    return netz, meta


def normiere(x):
    """x: torch-Tensor (..., 3, H, W) 0..1 -> normiert."""
    import torch
    m = torch.tensor(MITTEL, dtype=x.dtype).view(3, 1, 1)
    s = torch.tensor(STREUUNG, dtype=x.dtype).view(3, 1, 1)
    return (x - m) / s


def json_speichern(pfad, obj):
    Path(pfad).parent.mkdir(parents=True, exist_ok=True)
    Path(pfad).write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
