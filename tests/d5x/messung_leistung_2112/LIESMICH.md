# Messung Slicer-Leistung 21.12.2026 (Cloud)

Ergebnis: Mit der Detailerkennung aus rechnet der Slicer je Laden/Verschieben eines großen Teils 0 s statt bis 2,9 s und braucht 0 MB statt bis 620 MB zusätzlich (8 Teile: bis ca. 5 GB).

- Gemessen in der Cloud (4 Kerne, ohne GPU) mit synthetischen Kugeln, nicht auf Toms Laptop (100-W-Netzteil).
- `bench.cpp`: Relief-Erkennung + Zweck-Segmentierung aus `src/d5x/toolheads` (echter Code), dazu die Mesh-Kopie, die vorher im UI-Thread lief.
- `bbox.cpp`: was die Objektleiste vorher alle 400 ms je Objekt rechnete (jede Ecke transformieren).
- Bauen: `g++ -O2 -std=c++17 -include cstring -I shim -I ../../../src -I ../../../deps_src -I <eigen-3.4.0> bench.cpp ../../../src/d5x/toolheads/{Relief,Holes,Curves,Segmentation}.cpp -o bench`, dann `./bench 707 beide` (n² · 2 Dreiecke).
- Nicht gemessen: die Wanddicken-Analyse (`analyse_part`, AABB-Strahlen), die im UI-Thread lief; sie braucht libslic3r.
