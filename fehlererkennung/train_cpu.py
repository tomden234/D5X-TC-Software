#!/usr/bin/env python3
"""DTC (5X) - Fehlererkennung: kleines Bildmodell nur mit CPU (numpy + Pillow).

Fuer Teil 3 (Laptop): Twin-Renderbilder + freie Datensaetze (Kaggle/Roboflow,
dort erreichbar) in Ordner je Klasse legen und trainieren:
    daten/ok/*.jpg  daten/spaghetti/*.jpg  daten/abloesung/*.jpg ...
    python3 train_cpu.py train daten modell.npz          # trainiert + Bericht je Klasse
    python3 train_cpu.py score modell.npz aufnahmen.csv bewertungen.csv
        aufnahmen.csv: druck,kamera,t,bild,fehler_klasse,fehler_ab
        -> bewertungen.csv fuer auswertung.py --csv
Merkmale: Gradienten-Richtungen (HOG-artig, 4x4 Zellen), Farb- und
Kantendichte; Klassifikator: Softmax-Regression (numpy). Ein Kern, kleine
Bilder (128 px) -> geringe Last, keine GPU, kein Download.
Das ist eine Grundlinie; ein vortrainiertes Netz (z. B. MobileNet ueber
onnxruntime) kann in merkmale() ersetzt werden.
"""
import csv
import json
import os
import sys

import numpy as np
from PIL import Image

GROESSE = 128
ZELLEN = 4
RICHTUNGEN = 9


def merkmale(pfad_oder_bild):
    im = pfad_oder_bild if isinstance(pfad_oder_bild, Image.Image) else Image.open(pfad_oder_bild)
    im = im.convert('RGB').resize((GROESSE, GROESSE))
    a = np.asarray(im, dtype=np.float32) / 255.0
    g = a.mean(axis=2)
    gx = np.zeros_like(g)
    gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]
    gy[1:-1, :] = g[2:, :] - g[:-2, :]
    mag = np.hypot(gx, gy)
    ang = (np.arctan2(gy, gx) % np.pi) / np.pi * RICHTUNGEN
    b = np.minimum(ang.astype(int), RICHTUNGEN - 1)
    c = GROESSE // ZELLEN
    f = []
    for i in range(ZELLEN):
        for j in range(ZELLEN):
            m = mag[i * c:(i + 1) * c, j * c:(j + 1) * c].ravel()
            bb = b[i * c:(i + 1) * c, j * c:(j + 1) * c].ravel()
            h = np.bincount(bb, weights=m, minlength=RICHTUNGEN)
            f.append(h / (np.linalg.norm(h) + 1e-6))
            f.append([float((m > 0.1).mean())])                       # Kantendichte
    hsv = np.asarray(im.convert('HSV'), dtype=np.float32) / 255.0
    for k in range(3):
        f.append(np.histogram(hsv[:, :, k], bins=8, range=(0, 1))[0] / float(GROESSE * GROESSE))
    return np.concatenate([np.ravel(x) for x in f]).astype(np.float32)


def lade_ordner(wurzel):
    klassen = sorted(d for d in os.listdir(wurzel) if os.path.isdir(os.path.join(wurzel, d)))
    if 'ok' in klassen:
        klassen.remove('ok')
        klassen.insert(0, 'ok')
    X, y = [], []
    for ci, k in enumerate(klassen):
        for fn in sorted(os.listdir(os.path.join(wurzel, k))):
            if fn.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                X.append(merkmale(os.path.join(wurzel, k, fn)))
                y.append(ci)
    return np.array(X), np.array(y), klassen


def trainiere(X, y, n_kl, epochen=300, lr=0.5, l2=1e-3, seed=0):
    mu, sd = X.mean(0), X.std(0) + 1e-6
    Z = (X - mu) / sd
    rng = np.random.default_rng(seed)
    W = rng.normal(0, 0.01, (Z.shape[1], n_kl)).astype(np.float32)
    b = np.zeros(n_kl, np.float32)
    Y = np.eye(n_kl)[y]
    gew = (len(y) / (n_kl * np.maximum(np.bincount(y, minlength=n_kl), 1)))[y][:, None]   # Klassen ausgleichen
    for _ in range(epochen):
        P = softmax(Z @ W + b)
        G = (P - Y) * gew / len(y)
        W -= lr * (Z.T @ G + l2 * W)
        b -= lr * G.sum(0)
    return dict(W=W, b=b, mu=mu, sd=sd)


def softmax(z):
    z = z - z.max(1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(1, keepdims=True)


def vorhersage(m, X):
    return softmax(((X - m['mu']) / m['sd']) @ m['W'] + m['b'])


def bericht(P, y, klassen, schwelle=0.5):
    """Treffer je Fehlerklasse (Bild als Fehler erkannt) und Fehlalarm auf ok-Bildern."""
    fehler = 1.0 - P[:, 0]
    out = {'fehlalarm_ok': float((fehler[y == 0] >= schwelle).mean()) if (y == 0).any() else None}
    for ci, k in enumerate(klassen[1:], start=1):
        sel = y == ci
        if sel.any():
            out[k] = dict(n=int(sel.sum()), erkannt=float((fehler[sel] >= schwelle).mean()),
                          klasse_richtig=float((P[sel].argmax(1) == ci).mean()))
    return out


def cmd_train(ordner, modell, test_anteil=0.25, seed=0):
    X, y, klassen = lade_ordner(ordner)
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(y))
    nt = int(len(y) * test_anteil)
    te, tr = idx[:nt], idx[nt:]
    m = trainiere(X[tr], y[tr], len(klassen))
    rep = bericht(vorhersage(m, X[te]), y[te], klassen)
    m = trainiere(X, y, len(klassen))                     # Endmodell mit allen Bildern
    np.savez(modell, klassen=np.array(klassen), **m)
    print(json.dumps(dict(bilder=len(y), test=int(nt), bericht=rep), indent=1))
    return rep


def lade_modell(pfad):
    d = np.load(pfad)
    return {k: d[k] for k in ('W', 'b', 'mu', 'sd')}, [str(k) for k in d['klassen']]


def bewerte(m, klassen, bild):
    p = vorhersage(m, merkmale(bild)[None, :])[0]
    ci = int(p[1:].argmax()) + 1 if len(p) > 1 else 0
    return float(1.0 - p[0]), klassen[ci]


def cmd_score(modell, aufnahmen, ziel):
    m, klassen = lade_modell(modell)
    basis = os.path.dirname(os.path.abspath(aufnahmen))
    with open(aufnahmen, newline='') as f, open(ziel, 'w', newline='') as g:
        w = csv.writer(g)
        w.writerow(['druck', 'kamera', 't', 'score', 'klasse_vorhersage', 'fehler_klasse', 'fehler_ab'])
        for r in csv.DictReader(f):
            s, k = bewerte(m, klassen, os.path.join(basis, r['bild']))
            w.writerow([r['druck'], r['kamera'], r['t'], '%.4f' % s, k, r.get('fehler_klasse', ''), r.get('fehler_ab', '')])


if __name__ == '__main__':
    try:
        os.nice(19)
    except OSError:
        pass
    if len(sys.argv) >= 4 and sys.argv[1] == 'train':
        cmd_train(sys.argv[2], sys.argv[3])
    elif len(sys.argv) >= 5 and sys.argv[1] == 'score':
        cmd_score(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        print(__doc__)
        sys.exit(2)
