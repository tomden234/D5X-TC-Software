"""DTC (5X) Fehlererkennung, Schritt 6: Modell für den Drucker ausgeben (ONNX für Obico/onnxruntime, Numpy ohne torch).

    python export.py arbeit\\lauf1\\modell.pt --out arbeit\\export [--onnx] [--npz]

--npz   (Standard) Gewichte mit eingerechneter BatchNorm als modell.npz + modell.json (Klassen, Größe, Normierung).
        Läuft mit numpy_vorwaerts() unten auch auf dem Mini-PC ohne torch (bewerten.py nutzt das).
--onnx  modell.onnx (braucht das Paket onnx; fehlt es, Hinweis statt Abbruch).
Prüft immer: Numpy-Ergebnis = PyTorch-Ergebnis (größte Abweichung wird ausgegeben, Grenze 1e-4).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np


# ------------------------------------------------------------------ Numpy-Vorwärtsrechnung (ohne torch)
def _pad(x, p=1):
    return np.pad(x, ((0, 0), (0, 0), (p, p), (p, p)))


def _conv3x3(x, w, b, s):
    """volle 3x3-Faltung, x (N, C, H, W), w (O, C, 3, 3)"""
    xp = _pad(x)
    n, c, h, w_ = x.shape
    ho, wo = (h - 1) // s + 1, (w_ - 1) // s + 1
    out = np.zeros((n, w.shape[0], ho, wo), np.float32)
    for i in range(3):
        for j in range(3):
            patch = xp[:, :, i:i + s * ho:s, j:j + s * wo:s]
            out += np.einsum("nchw,oc->nohw", patch, w[:, :, i, j], optimize=True)
    return out + b[None, :, None, None]


def _dw3x3(x, w, b, s):
    """tiefenweise 3x3-Faltung, w (C, 1, 3, 3)"""
    xp = _pad(x)
    n, c, h, w_ = x.shape
    ho, wo = (h - 1) // s + 1, (w_ - 1) // s + 1
    out = np.zeros((n, c, ho, wo), np.float32)
    for i in range(3):
        for j in range(3):
            out += xp[:, :, i:i + s * ho:s, j:j + s * wo:s] * w[None, :, 0, i, j, None, None]
    return out + b[None, :, None, None]


def numpy_vorwaerts(gew, x):
    """gew: dict aus modell.npz, x: (N, 3, g, g) normiert -> Wahrscheinlichkeiten (N, Klassen)."""
    x = x.astype(np.float32)
    x = np.maximum(_conv3x3(x, gew["c0_w"], gew["c0_b"], 2), 0)
    i = 1
    while f"d{i}_w" in gew:
        x = np.maximum(_dw3x3(x, gew[f"d{i}_w"], gew[f"d{i}_b"], 2), 0)
        x = np.maximum(np.einsum("nchw,oc->nohw", x, gew[f"p{i}_w"][:, :, 0, 0], optimize=True)
                       + gew[f"p{i}_b"][None, :, None, None], 0)
        i += 1
    x = x.mean(axis=(2, 3))
    z = x @ gew["fc_w"].T + gew["fc_b"]
    z = z - z.max(1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(1, keepdims=True)


# ------------------------------------------------------------------ Export
def falte_bn(conv, bn):
    import torch
    w = conv.weight.detach().double()
    g = bn.weight.detach().double() / torch.sqrt(bn.running_var.detach().double() + bn.eps)
    w2 = w * g.view(-1, 1, 1, 1)
    b2 = bn.bias.detach().double() - bn.running_mean.detach().double() * g
    return w2.float().numpy(), b2.float().numpy()


def gewichte(netz):
    import torch.nn as nn
    mods = list(netz)
    gew = {}
    convs = [(i, m) for i, m in enumerate(mods) if isinstance(m, nn.Conv2d)]
    i0, c0 = convs[0]
    gew["c0_w"], gew["c0_b"] = falte_bn(c0, mods[i0 + 1])
    k = 1
    for (ia, a), (ib, b) in zip(convs[1::2], convs[2::2]):
        gew[f"d{k}_w"], gew[f"d{k}_b"] = falte_bn(a, mods[ia + 1])
        gew[f"p{k}_w"], gew[f"p{k}_b"] = falte_bn(b, mods[ib + 1])
        k += 1
    lin = [m for m in mods if isinstance(m, nn.Linear)][0]
    gew["fc_w"], gew["fc_b"] = lin.weight.detach().numpy().copy(), lin.bias.detach().numpy().copy()
    return gew


def pruefe_gleich(netz, gew, groesse, n=4, seed=0):
    import torch
    x = np.random.default_rng(seed).normal(0, 1, (n, 3, groesse, groesse)).astype(np.float32)
    with torch.no_grad():
        p_t = torch.softmax(netz(torch.from_numpy(x)), 1).numpy()
    p_n = numpy_vorwaerts(gew, x)
    return float(np.abs(p_t - p_n).max())


def main(argv=None):
    from gemeinsam import json_speichern, lade_modell
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("modell")
    ap.add_argument("--out", default="arbeit/export")
    ap.add_argument("--onnx", action="store_true")
    ap.add_argument("--npz", action="store_true", default=True)
    a = ap.parse_args(argv)
    import torch
    torch.set_num_threads(1)
    netz, meta = lade_modell(a.modell)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    gew = gewichte(netz)
    abw = pruefe_gleich(netz, gew, meta["groesse"])
    np.savez_compressed(out / "modell.npz", **gew)
    info = dict(klassen=meta["klassen"], groesse=meta["groesse"], mittel=meta.get("mittel", [0.45] * 3),
                streuung=meta.get("streuung", [0.25] * 3), abweichung_numpy_torch=abw,
                ausgabe="Wahrscheinlichkeit je Klasse; Score für Klipper = 1 - P(ok)")
    json_speichern(out / "modell.json", info)
    print(f"modell.npz + modell.json -> {out}  (Numpy gegen PyTorch: größte Abweichung {abw:.2e})")
    if abw > 1e-4:
        print("FEHLER: Numpy-Ergebnis weicht ab")
        return 2
    if a.onnx:
        try:
            import onnx  # noqa: F401
        except ImportError:
            print("Hinweis: Paket onnx fehlt -> kein modell.onnx. Am Laptop in der venv: pip install onnx  [Ja nötig, nur wenn Obico/onnxruntime genutzt wird]")
            return 0
        torch.onnx.export(netz, torch.zeros(1, 3, meta["groesse"], meta["groesse"]), str(out / "modell.onnx"),
                          input_names=["bild"], output_names=["logits"], dynamic_axes={"bild": {0: "n"}, "logits": {0: "n"}},
                          dynamo=False)
        print("modell.onnx ->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
