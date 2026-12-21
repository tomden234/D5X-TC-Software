import json, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
J = lambda n: json.load(open(f'/home/user/gross/{n}.json'))
V = {f: J(f'vorher_{f}') for f in ('0.5', '0.9')}; N = {f: J(f'nachher2_{f}') for f in ('0.5', '0.9')}
A0, A1 = J('abbruch_vorher'), J('abbruch_nachher')
fig = plt.figure(figsize=(18, 13))
gs = fig.add_gridspec(3, 2, height_ratios=[1.1, 1.1, 0.55])
xs = [1, 5, 20, 100]
for c, f in enumerate(('0.5', '0.9')):
    a = fig.add_subplot(gs[0, c]); import numpy as np; i = np.arange(4)
    v = [V[f][f'x{x}']['bildzeit_max_ms'] for x in xs]; n = [N[f][f'x{x}']['bildzeit_max_ms'] for x in xs]
    a.bar(i - .2, v, .4, color='#c0392b', label='vorher'); a.bar(i + .2, n, .4, color='#008334', label='nachher')
    for k in range(4): a.text(i[k] - .2, v[k] + 20, f'{v[k]:.0f}', ha='center', fontsize=12); a.text(i[k] + .2, n[k] + 20, f'{n[k]:.0f}', ha='center', fontsize=12)
    a.set_xticks(i, [f'{x}×' for x in xs], fontsize=13); a.set_ylabel('längstes Bild in 10 s (ms)', fontsize=12)
    a.set_title(f'Längstes Bild, Druck bei {float(f)*100:.0f} % ({int(float(f)*1.2e6/1000)} Tsd. Linien gezeichnet)', fontsize=14); a.legend(fontsize=12); a.grid(axis='y', alpha=.3)
    a.axhline(100, color='gray', ls=':'); a.text(3.45, 105, '100 ms', color='gray')
a = fig.add_subplot(gs[1, 0]); i = np.arange(4)
v = [r['bis_neuer_start_geht_s'] for r in A0]; n = [r['bis_neuer_start_geht_s'] for r in A1]
lab = ['Abbruch in\nPrüfung 1', 'Abbruch beim\nDrucken 1', 'Abbruch in\nPrüfung 2', 'Abbruch beim\nDrucken 2']
a.bar(i - .2, v, .4, color='#c0392b', label='vorher'); a.bar(i + .2, n, .4, color='#008334', label='nachher')
for k in range(4): a.text(i[k] - .2, v[k] + .2, f'{v[k]:.1f} s', ha='center', fontsize=12); a.text(i[k] + .2, n[k] + .2, f'{n[k]:.1f} s', ha='center', fontsize=12)
a.axhline(2, color='gray', ls=':'); a.text(3.3, 2.2, 'Ziel 2 s', color='gray')
a.set_xticks(i, lab, fontsize=11); a.set_ylabel('bis der nächste Start geht (s)', fontsize=12); a.set_title('Hänger nach Druckabbruch (Twin, großes Projekt)', fontsize=14); a.legend(fontsize=12); a.grid(axis='y', alpha=.3)
a = fig.add_subplot(gs[1, 1]); a.axis('off')
a.text(0, 1, '\n'.join([
 'Testprojekt (erzeugt, wie MAJORASMASK): 8 Farben, 3000 Werkzeugwechsel,',
 '376 Schichten, 40 MB G-Code, 1,2 Mio. Linien, Ablauf 1,3 Mio. Stücke, 21,6 h Druck.',
 '',
 'Rechnung Neuzeichnen: 1,08 Mio. Linien × 18 Ecken = 19,4 Mio. Ecken',
 'in EINEM Bild → 1,7–1,8 s (Software-Grafik). Nachher je Bild höchstens',
 '60 000 Linien (Software) bzw. 200 000 (Grafikkarte) = 1,1 Mio. Ecken,',
 'der Rest kommt solange aus der groben Kopie (2 500 Zeilen).',
 '',
 'Abbruch: der Ablauf wurde erst ganz berechnet (8 s Cloud), erst dann',
 'war der Drucker frei. Jetzt wird alle 20 000 Zeilen nach Abbruch gefragt.',
 '',
 'Gemessen in der Cloud (4 Kerne, Software-Grafik SwiftShader),',
 'nicht auf Toms Laptop (nur 100-W-Netzteil). Vorher = twin 31771f5.']), va='top', fontsize=13, family='DejaVu Sans')
for c, (n, t) in enumerate((('vorher_0.9_leiste', 'Zeitleiste vorher: alles braun (Phasen übereinander gemalt)'), ('nachher2_0.9_leiste', 'Zeitleiste nachher: oben Farbe je Abschnitt, unten Phase'))):
    a = fig.add_subplot(gs[2, c]); a.imshow(Image.open(f'/home/user/gross/{n}.png').crop((0, 30, 2000, 90))); a.axis('off'); a.set_title(t, fontsize=13)
fig.suptitle('Twin mit großem Projekt (3000 Werkzeugwechsel, 8 Farben): vorher / nachher', fontsize=18)
fig.tight_layout(); fig.savefig('/home/user/gross/twin_gross_vorher_nachher.png', dpi=110)
