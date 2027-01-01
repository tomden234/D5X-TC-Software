"""Zählt die Werkzeugwechsel eines G-Codes (T<n>), rechnet die kleinstmögliche Zahl und was unsichtbare Teile ausmachen.
Aufruf: auswerten.py datei.gcode"""
import sys, re, json
from rechnung import optimum, simple_bound, changes
def lesen(pfad):
    """je Schicht: Reihenfolge der gewählten Werkzeuge und je Werkzeug die gedruckten Arten (;TYPE:)"""
    layers = []; cur = None; typ = ''; seq = []; druck = {}; T = re.compile(r'^T(\d+)\s*(;.*)?$'); start = None; roh = 0
    with open(pfad, errors='replace') as f:
        for l in f:
            c = l[0]
            if c == 'G':
                if l.startswith('G1') and ' E' in l and cur is not None:
                    e = l.split(' E', 1)[1].split()[0]
                    if not e.startswith('-') and (' X' in l or ' Y' in l) and float(e) > 0:
                        d = druck.setdefault(cur, {}); d[typ] = d.get(typ, 0) + float(e)
                        if not seq or seq[-1] != cur: seq.append(cur)
                elif l[:3] in ('G2 ', 'G3 '): raise SystemExit('Boegen nicht vorgesehen')
            elif c == ';':
                if l.startswith(';TYPE:'): typ = l[6:].strip()
                elif l.startswith(';LAYER_CHANGE'): layers.append((seq, druck)); seq = []; druck = {}
            elif c == 'T':
                m = T.match(l)
                if m:
                    n = int(m[1])
                    if cur is not None and n != cur: roh += 1
                    cur = n
            elif c == 'P' and l.startswith('PRINT_START'):
                m = re.search(r' TOOL=(\d+)', l); cur = int(m[1]) if m else cur
    layers.append((seq, druck)); return [x for x in layers if x[0]], roh
if __name__ == '__main__':
    layers, roh = lesen(sys.argv[1])
    sets = [set(s) for s, _ in layers]
    ist = changes([s for s, _ in layers]); first = layers[0][0]
    mehrfach = sum(len(s) != len(set(s)) for s, _ in layers)
    sichtbar = {'Outer wall', 'Top surface', 'Bottom surface', 'Overhang wall', 'Bridge', 'Gap infill', 'Support interface', 'Brim', 'Skirt'}
    ohne = [{t for t in d if any(k in sichtbar for k in d[t])} or set(d) for _, d in layers]
    r = dict(schichten=len(layers), T_befehle_mit_wechsel=roh, wechsel_mit_druck=ist, untergrenze_einfach=simple_bound(sets),
             kleinstmoeglich=optimum(sets, first), kleinstmoeglich_freie_erste_schicht=optimum(sets), schichten_mit_doppeltem_werkzeug=mehrfach,
             schichten_nach_werkzeugzahl={n: sum(len(s) == n for s in sets) for n in range(1, 9)},
             wechsel_nur_fuer_unsichtbares=ist - optimum(ohne))
    r['ueber_kleinstmoeglich_prozent'] = round(100 * (ist / r['kleinstmoeglich'] - 1), 2)
    print(json.dumps(r, indent=1, ensure_ascii=False))
