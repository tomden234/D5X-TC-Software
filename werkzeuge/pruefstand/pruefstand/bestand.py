"""Modellbestand: findet Modelle, verwaltet Cache, Lizenzen und Training/Test-Aufteilung."""
from __future__ import annotations

import hashlib
import json
import os
import time

import numpy as np

from . import netz

ENDUNGEN = (".stl", ".obj", ".off", ".3mf", ".npz")
MAX_DREIECKE = 400_000          # größere Modelle werden übersprungen (im Bericht vermerkt)
MAX_DREIECKE_UNTERTEILT = 60_000  # Konsistenztest mit 1->4-Unterteilung nur bis hier


class Modell:
    __slots__ = ("id", "pfad", "quelle", "wahrheit", "meta", "test", "dreiecke", "fehler")

    def __init__(self, id, pfad, quelle, wahrheit=None, meta=None):
        self.id = id
        self.pfad = pfad
        self.quelle = quelle
        self.wahrheit = wahrheit
        self.meta = meta or {}
        h = int(hashlib.sha1(id.encode()).hexdigest()[:8], 16)
        self.test = (h % 100) < 30   # feste 70/30-Aufteilung
        self.dreiecke = None
        self.fehler = None

    def info(self):
        return {"id": self.id, "quelle": self.quelle, "test": self.test, "dreiecke": self.dreiecke,
                "wahrheit": self.wahrheit is not None, "fehler": self.fehler,
                "lizenz": self.meta.get("license") or self.meta.get("lizenz"),
                "name": self.meta.get("name") or self.meta.get("wort") or self.meta.get("typ")}


DOWNLOAD_ORDNER = os.path.join(os.path.expanduser("~"), "Downloads", "D5X-Modelle")


def quell_ordner(wurzel: str):
    """Unterordner von modelle/ plus Downloads/D5X-Modelle (bzw. D5X_MODELLE) als Quelle 'thingi10k'."""
    out = []
    ordner = os.path.join(wurzel, "modelle")
    for quelle in sorted(os.listdir(ordner)) if os.path.isdir(ordner) else []:
        if os.path.isdir(os.path.join(ordner, quelle)):
            out.append((quelle, os.path.join(ordner, quelle)))
    extra = os.environ.get("D5X_MODELLE") or DOWNLOAD_ORDNER
    if os.path.isdir(extra) and all(os.path.abspath(p) != os.path.abspath(extra) for _, p in out):
        out = [(q, p) for q, p in out if q != "thingi10k"] + [("thingi10k", extra)]
    return out


def finde_modelle(wurzel: str) -> list[Modell]:
    """modelle/synthetisch (mit Wahrheit), Thingi10K (+ katalog.json), modelle/eigene."""
    out = []
    for quelle, qpfad in quell_ordner(wurzel):
        katalog = {}
        kpfad = os.path.join(qpfad, "katalog.json")
        if os.path.exists(kpfad):
            with open(kpfad, encoding="utf-8") as fh:
                katalog = {str(e["datei"]): e for e in json.load(fh)}
        for wurzel2, _, dateien in os.walk(qpfad):
            for d in sorted(dateien):
                if not d.lower().endswith(ENDUNGEN) or d.endswith(".wahrheit.npz"):
                    continue
                pfad = os.path.join(wurzel2, d)
                basis = os.path.splitext(d)[0]
                mid = f"{quelle}/{basis}"
                wpfad = os.path.join(wurzel2, basis + ".wahrheit.npz")
                meta = katalog.get(d, {})
                jpfad = os.path.join(wurzel2, basis + ".json")
                if not meta and os.path.exists(jpfad):
                    try:
                        with open(jpfad, encoding="utf-8") as fh:
                            meta = json.load(fh)
                    except Exception:
                        meta = {}
                out.append(Modell(mid, pfad, quelle, wpfad if os.path.exists(wpfad) else None, meta))
    return out


def cache_ordner(wurzel):
    """Cache nicht im Nextcloud-Ordner: Umgebungsvariable D5X_CACHE, unter Windows sonst %LOCALAPPDATA%."""
    if os.environ.get("D5X_CACHE"):
        return os.environ["D5X_CACHE"]
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return os.path.join(os.environ["LOCALAPPDATA"], "D5X-Pruefstand", "cache")
    return os.path.join(wurzel, "cache")


def cache_pfad(wurzel, mid, art=""):
    sicher = mid.replace("/", "__").replace("\\", "__")
    return os.path.join(cache_ordner(wurzel), sicher + art + ".npz")


def bereite_vor(wurzel: str, m: Modell) -> dict:
    """Lädt das Modell, bereitet es vor (mit Cache). Gibt kurze Info zurück."""
    p = cache_pfad(wurzel, m.id)
    if os.path.exists(p) and os.path.getmtime(p) >= os.path.getmtime(m.pfad):
        with np.load(p) as d:
            info = d["info"]
        return {"dreiecke": int(info[2]), "neu": False}
    t = time.time()
    V, F = netz.lade_netz(m.pfad)
    if len(F) > MAX_DREIECKE:
        raise ValueError(f"zu groß ({len(F)} Dreiecke)")
    g = netz.vorbereiten(V, F)
    if len(g["F"]) < 4:
        raise ValueError("leer nach Bereinigung")
    if m.wahrheit:
        with np.load(m.wahrheit) as d:
            w = d["labels"]
        g["wahrheit"] = w[g["orig"]].astype(np.uint8)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    netz.speichere_cache(p, g)
    if len(g["F"]) <= MAX_DREIECKE_UNTERTEILT:
        V2, F2, el = netz.unterteilen(g["V"], g["F"])
        gu = netz.vorbereiten(V2, F2)
        gu["eltern"] = el[gu["orig"]]
        gu = {k: gu[k] for k in ("V", "F", "n", "a", "c", "ef", "ewinkel", "elaenge", "erichtung", "eltern", "info", "ekonkav", "ev", "orig")}
        netz.speichere_cache(cache_pfad(wurzel, m.id, ".u"), gu)
    return {"dreiecke": int(len(g["F"])), "neu": True, "zeit": time.time() - t}


def lade_vorbereitet(wurzel, mid, unterteilt=False):
    p = cache_pfad(wurzel, mid, ".u" if unterteilt else "")
    if not os.path.exists(p):
        return None
    return netz.lade_cache(p)
