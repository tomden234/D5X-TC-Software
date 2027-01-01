"""Python-Nachbau der Orca-Sortierung (gleiche Kosten zwischen allen Werkzeugen) und exakte Untergrenze (DP)."""
from itertools import permutations
from functools import lru_cache

@lru_cache(None)
def forecast(start, cur, nxt):
    def cnt(seq, p):
        c = 0
        for e in seq:
            if p is not None and p != e: c += 1
            p = e
        return c, p
    best = None
    for a in permutations(cur):
        c1, p = cnt(a, start)
        # Kosten: jede Folge hat gleich viele Uebergaenge -> nur die Wechselzahl entscheidet
        c2 = min((cnt(b, p)[0] for b in permutations(nxt)), default=0)
        if best is None or c1 + c2 < best[0]: best = (c1 + c2, a)
    return best[1]

@lru_cache(None)
def hamilton(start, cur):
    """solve_extruder_order mit lauter gleichen Gewichten, Bit fuer Bit wie im C++"""
    INF = float('inf'); al = list(cur); add = False
    if start is not None:
        if start in al:
            i = al.index(start); al[0], al[i] = al[i], al[0]
        else: al.insert(0, start); add = True
    else: start = al[0]
    n = len(al); N = 1 << n
    cache = [[INF]*n for _ in range(N)]; prev = [[-1]*n for _ in range(N)]
    cache[1][0] = 0
    for s in range(1, N, 2):
        for t in range(n):
            if s >> t & 1:
                for m in range(n):
                    if s >> m & 1:
                        v = cache[s-(1 << t)][m] + 45
                        if v < cache[s][t]: cache[s][t] = v; prev[s][t] = m
    cost = INF; dst = 0
    for d in range(n):
        if al[d] != start and cost > cache[N-1][d]: cost = cache[N-1][d]; dst = d
    path = []; s = N-1; c = dst
    while c != -1:
        path.append(al[c]); m = prev[s][c]; s -= 1 << c; c = m
    if add: path.pop()
    return tuple(reversed(path))

def orca(sets, first=None):
    out = []; cur = None
    for i, s in enumerate(sets):
        s = tuple(sorted(s))
        if i == 0 and first: seq = tuple(first)
        elif len(s) == 1: seq = s
        else:
            nx = tuple(sorted(sets[i+1])) if i+1 < len(sets) else ()
            seq = forecast(cur, s, nx) if len(s) <= 5 and len(nx) <= 5 else hamilton(cur, s)
        out.append(seq)
        if seq: cur = seq[-1]
    return out

def changes(seqs):
    c = 0; p = None
    for s in seqs:
        for t in s:
            if p is not None and p != t: c += 1
            p = t
    return c

def optimum(sets, first=None):
    """exakt kleinste Wechselzahl, wenn jede Schicht jedes Werkzeug genau einmal nimmt"""
    st = {None: 0}
    for i, s in enumerate(sets):
        s = set(s)
        if not s: continue
        new = {}
        if i == 0 and first: ends = [(first[0], first[-1])]
        elif len(s) == 1: t = next(iter(s)); ends = [(t, t)]
        else: ends = [(a, b) for a in s for b in s if a != b]
        for a, b in ends:
            for p, c in st.items():
                v = c + len(s) - 1 + (p is not None and p != a)
                if v < new.get(b, 1e9): new[b] = v
        st = new
    return min(st.values())

def simple_bound(sets): return sum(len(s)-1 for s in sets if s)
