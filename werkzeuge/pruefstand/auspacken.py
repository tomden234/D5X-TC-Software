"""Packt das Thingi10K-Paket schonend aus (niedrige Priorität für CPU und Platte, kurze Pausen).

Setzt dort fort, wo es aufgehört hat: vollständig ausgepackte Dateien werden übersprungen.
Danach wählt modelle_laden.py die freien Modelle aus, ohne erneut auszupacken.
"""
import ctypes
import glob
import os
import sys
import tarfile
import time

ROH = os.path.join(os.path.expanduser("~"), "Downloads", "D5X-Modelle-Rohdaten", "thingi10k_npz_extracted")
BLOBS = os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "hub", "datasets--Thingi10K--Thingi10K", "blobs")
GESAMT = 4085347936


def schonend():
    if sys.platform.startswith("win"):
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x00100000)  # PROCESS_MODE_BACKGROUND_BEGIN: CPU, Platte, Speicher niedrig


def main():
    schonend()
    archiv = next(p for p in glob.glob(os.path.join(BLOBS, "*")) if not p.endswith(".incomplete")
                  and os.path.getsize(p) == GESAMT)
    os.makedirs(ROH, exist_ok=True)
    n = neu = 0
    t0 = time.time()
    with tarfile.open(archiv, "r:gz") as tf:
        for m in tf:
            n += 1
            if n % 100 == 0:
                p = min(n / 10000, 1)
                print(f"\r[{'#' * int(p * 40):<40}] {100 * p:5.1f} %  {n} von ca. 10000", end="", flush=True)
            if not m.isfile():
                continue
            ziel = os.path.join(ROH, m.name)
            if os.path.isfile(ziel) and os.path.getsize(ziel) == m.size:
                continue
            tf.extract(m, ROH, filter="data")
            neu += 1
            time.sleep(0.01)  # Platte atmen lassen
    with open(os.path.join(ROH, ".complete"), "w") as fh:
        fh.write("unknown")  # thingi10k vertraut dieser Markierung und packt nicht erneut aus
    print(f"\nAusgepackt: {n} Einträge ({neu} neu)", flush=True)


if __name__ == "__main__":
    main()
