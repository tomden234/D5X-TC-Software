"""Netz laden und vorbereiten (nur numpy).

Liest STL (binär/ASCII), OBJ, OFF, 3MF und NPZ (Thingi10K-Format: vertices/facets).
`vorbereiten` verschweißt Punkte, entfernt entartete Dreiecke und berechnet alles,
was die Erkennung braucht und nicht von Parametern abhängt (Kanten, Winkel, ...).
Das Ergebnis wird als .npz im Cache gespeichert, damit das Abstimmen schnell bleibt.
"""
from __future__ import annotations

import io
import os
import re
import struct
import zipfile
import xml.etree.ElementTree as ET

import numpy as np


# ----------------------------------------------------------------- Laden

def lade_netz(pfad: str):
    """Gibt (V float64 (n,3), F int64 (m,3)) zurück."""
    endung = os.path.splitext(pfad)[1].lower()
    if endung == ".npz":
        with np.load(pfad) as d:
            v = d["vertices"] if "vertices" in d else d["V"]
            f = d["facets"] if "facets" in d else d["F"]
            return np.asarray(v, np.float64), _dreiecke(np.asarray(f, np.int64))
    with open(pfad, "rb") as fh:
        daten = fh.read()
    if endung == ".stl":
        return _lade_stl(daten)
    if endung == ".obj":
        return _lade_obj(daten.decode("utf-8", "replace"))
    if endung == ".off":
        return _lade_off(daten.decode("utf-8", "replace"))
    if endung == ".3mf":
        return _lade_3mf(daten)
    raise ValueError(f"Format nicht unterstützt: {endung}")


def _dreiecke(f):
    """Polygone (Quads etc.) in Dreiecke zerlegen."""
    if f.ndim == 2 and f.shape[1] == 3:
        return f
    if f.ndim == 2 and f.shape[1] > 3:
        teile = [f[:, [0, i, i + 1]] for i in range(1, f.shape[1] - 1)]
        return np.concatenate(teile)
    raise ValueError("Unbekanntes Flächenformat")


def _lade_stl(daten: bytes):
    if len(daten) >= 84:
        n = struct.unpack("<I", daten[80:84])[0]
        if 84 + 50 * n == len(daten) and n > 0:
            dt = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
            rec = np.frombuffer(daten, dtype=dt, count=n, offset=84)
            v = rec["v"].reshape(-1, 3).astype(np.float64)
            return v, np.arange(len(v), dtype=np.int64).reshape(-1, 3)
    text = daten.decode("latin-1")
    zahlen = re.findall(r"vertex\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)", text)
    if not zahlen:
        raise ValueError("STL leer oder defekt")
    v = np.array(zahlen, dtype=np.float64)
    v = v[: len(v) // 3 * 3]
    return v, np.arange(len(v), dtype=np.int64).reshape(-1, 3)


def _lade_obj(text: str):
    vs, fs = [], []
    for zeile in text.splitlines():
        if zeile.startswith("v "):
            vs.append([float(x) for x in zeile.split()[1:4]])
        elif zeile.startswith("f "):
            idx = [int(t.split("/")[0]) for t in zeile.split()[1:]]
            idx = [i - 1 if i > 0 else len(vs) + i for i in idx]
            for i in range(1, len(idx) - 1):
                fs.append([idx[0], idx[i], idx[i + 1]])
    return np.array(vs, np.float64), np.array(fs, np.int64).reshape(-1, 3)


def _lade_off(text: str):
    tok = [t for z in text.splitlines() for t in z.split("#")[0].split()]
    if tok[0].upper().endswith("OFF"):
        tok = tok[1:]
    nv, nf = int(tok[0]), int(tok[1])
    p = 3
    v = np.array(tok[p : p + 3 * nv], np.float64).reshape(-1, 3)
    p += 3 * nv
    fs = []
    for _ in range(nf):
        k = int(tok[p])
        idx = [int(x) for x in tok[p + 1 : p + 1 + k]]
        p += 1 + k
        for i in range(1, k - 1):
            fs.append([idx[0], idx[i], idx[i + 1]])
    return v, np.array(fs, np.int64).reshape(-1, 3)


def _lade_3mf(daten: bytes):
    vs, fs, basis = [], [], 0
    with zipfile.ZipFile(io.BytesIO(daten)) as z:
        for name in z.namelist():
            if not name.lower().endswith(".model"):
                continue
            wurzel = ET.fromstring(z.read(name))
            for mesh in wurzel.iter():
                if not mesh.tag.endswith("mesh"):
                    continue
                v = [(float(e.get("x")), float(e.get("y")), float(e.get("z")))
                     for e in mesh.iter() if e.tag.endswith("vertex")]
                f = [(int(e.get("v1")) + basis, int(e.get("v2")) + basis, int(e.get("v3")) + basis)
                     for e in mesh.iter() if e.tag.endswith("triangle")]
                vs += v
                fs += f
                basis += len(v)
    return np.array(vs, np.float64), np.array(fs, np.int64).reshape(-1, 3)


def speichere_stl(pfad: str, V, F):
    V = np.asarray(V, np.float32)
    F = np.asarray(F)
    tri = V[F]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)
    dt = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec = np.zeros(len(F), dtype=dt)
    rec["n"] = n
    rec["v"] = tri
    with open(pfad, "wb") as fh:
        fh.write(b"D5X Pruefstand".ljust(80, b" "))
        fh.write(struct.pack("<I", len(F)))
        fh.write(rec.tobytes())


# ------------------------------------------------------------ Vorbereiten

def verschweissen(V, F):
    V = np.asarray(V, np.float64)
    F = np.asarray(F, np.int64)
    F_orig = F
    if len(V) == 0 or len(F) == 0:
        raise ValueError("leeres Netz")
    ok = np.isfinite(V).all(axis=1)
    if not ok.all():
        F = F[ok[F].all(axis=1)]
    diag = float(np.linalg.norm(np.nanmax(V[ok], 0) - np.nanmin(V[ok], 0)))
    tol = max(diag * 1e-7, 1e-9)
    q = np.round(np.where(ok[:, None], V, 0) / tol).astype(np.int64)
    _, erst, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    V2 = V[erst]
    F2 = inv[F]
    gut = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])
    idx = np.nonzero(gut)[0]
    F2 = F2[gut]
    # doppelte Dreiecke entfernen
    s = np.sort(F2, axis=1)
    _, ein = np.unique(s, axis=0, return_index=True)
    ein = np.sort(ein)
    # Original-Index: Position im übergebenen F (vor Entfernen ungültiger Punkte)
    if not ok.all():
        alt = np.nonzero(np.asarray(ok)[np.asarray(F_orig)].all(axis=1))[0]
        idx = alt[idx]
    return V2, F2[ein], idx[ein]


def vorbereiten(V, F) -> dict:
    """Parameterunabhängige Geometriedaten. Alle Größen in mm."""
    V, F, orig = verschweissen(V, F)
    tri = V[F]
    kreuz = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    flaeche2 = np.linalg.norm(kreuz, axis=1)
    diag = float(np.linalg.norm(V.max(0) - V.min(0)))
    gut = flaeche2 > (diag * 1e-9) ** 2
    F = F[gut]
    orig = orig[gut]
    tri = tri[gut]
    kreuz = kreuz[gut]
    flaeche2 = flaeche2[gut]
    n = kreuz / flaeche2[:, None]
    a = 0.5 * flaeche2
    c = tri.mean(axis=1)
    m = len(F)

    # Kanten -> Dreieckspaare
    e = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    e.sort(axis=1)
    fid = np.repeat(np.arange(m), 3)
    key = e[:, 0] * (len(V) + 1) + e[:, 1]
    ordnung = np.argsort(key, kind="stable")
    key_s = key[ordnung]
    fid_s = fid[ordnung]
    e_s = e[ordnung]
    gleich = key_s[1:] == key_s[:-1]
    # Paare aus aufeinanderfolgenden gleichen Schlüsseln (bei >2 Dreiecken je Kante: Kette)
    i = np.nonzero(gleich)[0]
    f1 = fid_s[i]
    f2 = fid_s[i + 1]
    kv = e_s[i]
    # Randkanten zählen
    start = np.r_[True, ~gleich]
    gruppen = np.cumsum(start) - 1
    anzahl = np.bincount(gruppen)
    randkanten = int((anzahl == 1).sum())
    nichtmanifold = int((anzahl > 2).sum())

    cosw = np.clip((n[f1] * n[f2]).sum(1), -1.0, 1.0)
    winkel = np.degrees(np.arccos(cosw)).astype(np.float32)
    konkav = ((n[f1] * (c[f2] - c[f1])).sum(1) > 0)
    kvec = V[kv[:, 1]] - V[kv[:, 0]]
    klaenge = np.linalg.norm(kvec, axis=1)
    krichtung = kvec / np.maximum(klaenge[:, None], 1e-20)

    return {
        "V": V.astype(np.float64),
        "F": F.astype(np.int32),
        "n": n.astype(np.float64),
        "a": a.astype(np.float64),
        "c": c.astype(np.float64),
        "ef": np.stack([f1, f2], 1).astype(np.int32),
        "ev": kv.astype(np.int32),
        "ewinkel": winkel,
        "ekonkav": konkav,
        "elaenge": klaenge.astype(np.float64),
        "erichtung": krichtung.astype(np.float64),
        "orig": orig.astype(np.int64),
        "info": np.array([randkanten, nichtmanifold, m, len(V)], np.int64),
    }


def unterteilen(V, F, eltern=None):
    """1->4 Unterteilung (Kantenmittelpunkte). Liefert V, F und Eltern-Index je neuem Dreieck."""
    V = np.asarray(V, np.float64)
    F = np.asarray(F, np.int64)
    e = F[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    e.sort(axis=1)
    uk, inv = np.unique(e, axis=0, return_inverse=True)
    inv = inv.reshape(-1, 3) + len(V)
    mid = 0.5 * (V[uk[:, 0]] + V[uk[:, 1]])
    V2 = np.vstack([V, mid])
    a, b, c = F[:, 0], F[:, 1], F[:, 2]
    ab, bc, ca = inv[:, 0], inv[:, 1], inv[:, 2]
    F2 = np.concatenate([
        np.stack([a, ab, ca], 1), np.stack([ab, b, bc], 1),
        np.stack([ca, bc, c], 1), np.stack([ab, bc, ca], 1)])
    p = np.tile(np.arange(len(F)), 4)
    return V2, F2, p


def speichere_cache(pfad: str, daten: dict):
    tmp = pfad + ".tmp.npz"
    np.savez(tmp, **daten)
    os.replace(tmp, pfad)


def lade_cache(pfad: str) -> dict:
    with np.load(pfad) as d:
        return {k: d[k] for k in d.files}
