# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fast G-code reader: plain moves (G0/G1 with X Y Z E F) go through numpy, every other line is handed out as text."""
from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

BLOCK = 16 * 2 ** 20
FELD = {ord(c): i for i, c in enumerate("XYZEF")}
_GUT = np.zeros(256, bool)
_GUT[[ord(c) for c in "0123456789.+- \t\rXYZEF"]] = True
_ZIFFER = np.zeros(256, bool)
_ZIFFER[[ord(c) for c in "0123456789"]] = True
_BUCHST = np.zeros(256, bool)
_BUCHST[list(FELD)] = True
_LEER = np.zeros(256, bool)
_LEER[[32, 9, 13]] = True


@dataclass
class Block:
    zeile: np.ndarray        # line number of every plain move
    wert: np.ndarray         # n x 5: X Y Z E F, nan = not in the line
    text: list               # [(line number, text)] of all other lines that matter
    ende: int                # last line number of the block


def _oeffne(pfad: Path):
    if zipfile.is_zipfile(pfad):                             # .gcode.3mf
        z = zipfile.ZipFile(pfad)
        n = sorted(x for x in z.namelist() if x.lower().endswith(".gcode"))
        if not n:
            raise ValueError("keine G-Code-Datei im Archiv")
        return z.open(n[0])
    return open(pfad, "rb")


def bloecke(pfad, groesse: int = BLOCK):
    """The file in blocks of whole lines."""
    nr, rest = 1, b""
    with _oeffne(Path(pfad)) as f:
        while True:
            teil = f.read(groesse)
            if not teil:
                break
            k = teil.rfind(b"\n")
            if k < 0:
                rest += teil
                continue
            b = zerlege(rest + teil[:k + 1], nr)
            rest, nr = teil[k + 1:], b.ende + 1
            yield b
    if rest:
        yield zerlege(rest + b"\n", nr)


def zerlege(buf: bytes, nr: int) -> Block:
    a = np.frombuffer(buf, np.uint8)
    nl = np.flatnonzero(a == 10)
    start = np.concatenate(([0], nl[:-1] + 1))
    c0, c1, c2 = a[start], a[np.minimum(start + 1, nl)], a[np.minimum(start + 2, nl)]
    fahrt = (c0 == 71) & ((c1 == 48) | (c1 == 49)) & (c2 == 32)
    # a comment ends the move
    schluss = nl.copy()
    semi = np.flatnonzero(a == 59)
    if len(semi):
        zl, erste = np.unique(np.searchsorted(nl, semi), return_index=True)
        schluss[zl] = semi[erste]
    b = _koerper(a, start, schluss, fahrt)
    # everything unusual leaves the fast path
    vor, nach = np.empty_like(b), np.empty_like(b)
    vor[0], vor[1:] = 32, b[:-1]
    nach[-1], nach[:-1] = 32, b[1:]
    bu, zi = _BUCHST[b], _ZIFFER[b]
    punkt, vz = b == 46, (b == 45) | (b == 43)
    schlecht = ~_GUT[b]
    schlecht |= bu & (~_LEER[vor] | ~(_ZIFFER[nach] | (nach == 46) | (nach == 45) | (nach == 43)))
    schlecht |= vz & (~_BUCHST[vor] | ~(_ZIFFER[nach] | (nach == 46)))
    schlecht |= punkt & ~(_ZIFFER[vor] | _ZIFFER[nach])
    schlecht |= (zi | punkt) & _LEER[vor]
    raus = np.flatnonzero(schlecht)
    pos, pk = np.flatnonzero(bu), np.flatnonzero(punkt)
    if len(pk) > 1:                                          # 1.2.3
        wort = np.searchsorted(pos, pk)
        raus = np.concatenate((raus, pk[1:][wort[1:] == wort[:-1]]))
    if len(raus):
        fahrt[np.unique(np.searchsorted(nl, raus))] = False
        b = _koerper(a, start, schluss, fahrt)
        bu = _BUCHST[b]
        pos = np.flatnonzero(bu)
    zeile_von = np.searchsorted(nl, pos)
    zahl = np.fromstring(np.where(bu, 32, b).astype(np.uint8).tobytes(), sep=" ") if len(pos) else np.empty(0)
    if len(zahl) != len(pos):
        raise ValueError(f"Zahlen nicht lesbar ab Zeile {nr}")
    reihe = np.cumsum(fahrt) - 1
    wert = np.full((int(fahrt.sum()), 5), np.nan)
    feld = np.zeros(256, np.int8)
    for c, i in FELD.items():
        feld[c] = i
    wert[reihe[zeile_von], feld[b[pos]]] = zahl
    # other lines: skip empty ones, SET_VELOCITY_LIMIT and comments that say nothing about the check
    k = np.isin(c1, [ord(c) for c in "TWHZ"]) | ((c1 == 32) & (c2 == ord("n")))
    c4 = a[np.minimum(start + 4, nl)]
    andere = ~fahrt & (nl > start) & ((c0 != 59) | k) & ~((c0 == 83) & (c2 == 84) & (c4 == 86))
    text = []
    for i in np.flatnonzero(andere).tolist():
        s = buf[start[i]:nl[i]].decode("utf-8", "replace").strip()
        if s:
            text.append((nr + i, s))
    return Block(np.flatnonzero(fahrt) + nr, wert, text, nr + len(nl) - 1)


def _koerper(a, start, schluss, fahrt):
    """The bytes behind 'G1' of the move lines, blanks everywhere else."""
    d = np.zeros(len(a) + 1, np.int8)
    d[start[fahrt] + 2] += 1
    d[schluss[fahrt]] -= 1
    return np.where(np.cumsum(d[:-1], dtype=np.int8).astype(bool), a, 32).astype(np.uint8)
