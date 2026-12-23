# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fast reading of large G-code files for the phantom printer (issue 85, package R).

timeline.build and checks.parse_i3 go through a file line by line in Python: about 100 s and 6.7 GB for 212 MB.
Nearly all of these lines are plain moves (G0 to G3 with X Y Z E F). They are read here in blocks with numpy; every
other line, and every move that is not written in the plain form, still goes through the line-by-line rules.

The results are the same to the last bit as those of the two functions, tests/test_laden.py compares them.
Whoever changes the rules in timeline.build or checks.parse_i3 changes them here too: that test fails otherwise.
"""
from __future__ import annotations

import io
import math
import re
import zipfile
from pathlib import Path

import numpy as np

from . import timeline
from .checks import KNOWN_G, Program
from .checks import WORD as CHECK_WORD
from .checks import parse_i3 as parse_i3_lines
from .timeline import HEAT, PRINT, TRAVEL, V_TRAVEL, WORD, XY_EVERY, Cancelled, Timeline

BLOCK = 4 << 20                 # bytes read in one go
SMALL = 24                      # fewer moves than this between two commands: line by line is quicker
MAX_DIGITS = 15                 # up to here digits / 10^n is the correctly rounded number, as float() gives it
X, Y, Z, E, F = range(5)
_COL = np.full(256, -1, np.int8)
for _i, _c in enumerate(b"XYZEF"):
    _COL[_c] = _i
_COL[ord("I")], _COL[ord("J")] = 5, 6            # arc centres: read, not used
_POW10 = 10.0 ** np.arange(MAX_DIGITS + 1)
_START = ("PRINT_START", "START_PRINT")


def read_gcode(path: Path, plate: int = 1) -> bytes:
    """The G-code of a file, also out of a .gcode.3mf (Metadata/plate_<n>.gcode)."""
    data = Path(path).read_bytes()
    return unpack(data, Path(path).name, plate)


def unpack(data: bytes, name: str, plate: int = 1) -> bytes:
    if data[:2] != b"PK":
        return data
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".gcode")]
        want = f"Metadata/plate_{plate}.gcode"
        pick = want if want in names else (names[0] if names else None)
        if not pick:
            raise ValueError(f"{name}: keine G-Code-Datei im Archiv")
        return z.read(pick)


class Gcode:
    """A G-code file: the bytes, and all lines that are not moves.

    cmds: (moves before it, line number, text) of every command that is not a move
    rest: the text without the moves (comments, settings of the slicer, commands)"""

    def __init__(self, data: bytes):
        self.data = data
        # characters that str.splitlines() also takes as a line end: such a file is read line by line
        self.odd = data.count(b"\r") != data.count(b"\r\n") or any(
            c in data for c in (b"\x0b", b"\x0c", b"\x1c", b"\x1d", b"\x1e", b"\xc2\x85", b"\xe2\x80\xa8", b"\xe2\x80\xa9"))
        self.cmds: list[tuple[int, int, str]] = []
        self.moves = 0
        if self.odd:
            self.rest = self.text()
        else:
            self._scan()

    def text(self) -> str:
        return self.data.decode("utf-8", errors="replace")

    def blocks(self):
        """(offset, bytes as an array, line number of its first line): blocks that end with a line."""
        data, a, n, line = self.data, 0, len(self.data), 1
        while a < n:
            b = min(a + BLOCK, n)
            if b < n:
                k = data.rfind(b"\n", a, b)
                if k < 0:                                # one line longer than a block
                    k = data.find(b"\n", b)
                b = n if k < 0 else k + 1
            arr = np.frombuffer(data, np.uint8, b - a, a)
            yield a, arr, line
            line += int(np.count_nonzero(arr == 10))
            a = b

    def _scan(self):
        rest, moves = [], 0
        for off, arr, line in self.blocks():
            s, e = _lines(arr)
            mv = _is_move(arr, s, e)
            before = moves + np.cumsum(mv)
            other = ~mv & (e > s)
            keep = other.copy()                          # comments behind moves belong to the text as well
            semi = np.flatnonzero(arr == 59)
            keep[np.searchsorted(e, semi, side="left")] = True
            idx = np.flatnonzero(keep)
            command = (other & (arr[np.minimum(s, len(arr) - 1)] != 59))[idx].tolist()
            for i, a, b, c, m in zip(idx.tolist(), (s[idx] + off).tolist(), (e[idx] + off).tolist(), command, before[idx].tolist()):
                raw = self.data[a:b].decode("utf-8", errors="replace")
                rest.append(raw)
                if c:
                    t = raw.split(";")[0].strip()
                    if t:
                        self.cmds.append((m, line + i, t.upper()))
            moves += int(np.count_nonzero(mv))
        self.moves = moves
        self.rest = "\n".join(rest) + "\n"


def _lines(a: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """First byte and end (without the line end) of every line of a block."""
    e = np.flatnonzero(a == 10)
    if len(a) and a[-1] != 10:
        e = np.append(e, len(a))
    s = np.empty_like(e)
    if len(e):
        s[0] = 0
        s[1:] = e[:-1] + 1
    return s, e


def _is_move(a, s, e) -> np.ndarray:
    """Lines that begin with G0, G1, G2 or G3 and a space."""
    ok = e - s >= 3
    i = np.where(ok, s, 0)
    if len(a) < 3:
        return np.zeros(len(s), bool)
    return ok & (a[i] == 71) & (a[i + 1] >= 48) & (a[i + 1] <= 51) & (a[i + 2] == 32)


def _moves(a: np.ndarray):
    """The moves of one block: (values n x 5 for X Y Z E F with nan = not given, plain, index of the line, start, end).
    plain False: something else is written in the line, it has to be read by the line rules."""
    s, e = _lines(a)
    idx = np.flatnonzero(_is_move(a, s, e))
    s, e = s[idx], e[idx]
    n = len(idx)
    val = np.full((n, 5), np.nan)
    good = np.ones(n, bool)
    if not n:
        return val, good, idx, s, e
    end = e.copy()
    semi = np.flatnonzero(a == 59)
    if len(semi):                                        # the first comment sign of each line ends it
        k = np.searchsorted(s, semi, side="right") - 1
        hit = k >= 0
        k, semi = k[hit], semi[hit]
        hit = semi < e[k]
        np.minimum.at(end, k[hit], semi[hit])
    cr = a[end - 1] == 13
    end -= cr
    # words begin behind a space; the next space or the end of the line closes them
    sp = np.flatnonzero(a == 32)
    row = np.searchsorted(s, sp, side="right") - 1
    hit = (row >= 0) & (sp < end[row])
    sp, row = sp[hit], row[hit]
    last = np.empty(len(sp), bool)
    last[-1:] = True
    last[:-1] = row[1:] != row[:-1]
    stop = np.empty_like(sp)
    stop[:-1] = sp[1:]
    stop[last] = end[row[last]]
    word = stop > sp + 1                                 # else: two spaces, or a space at the end
    pos, stop, row = sp[word] + 1, stop[word], row[word]
    col = _COL[a[pos]]
    fine = col >= 0
    pos += 1
    c = a[np.minimum(pos, len(a) - 1)]
    neg = c == 45
    pos += neg | (c == 43)
    size = stop - pos
    fine &= (size > 0) & (size <= MAX_DIGITS + 1)
    num = np.zeros(len(pos), np.int64)
    digits = np.zeros(len(pos), np.int8)
    frac = np.zeros(len(pos), np.int8)
    dot = np.zeros(len(pos), bool)
    act = np.flatnonzero(fine)
    j = 0
    while len(act):
        c = a[pos[act] + j]
        d = c - np.uint8(48)                             # wraps round for anything below "0"
        isd = d < 10
        if isd.all():
            num[act] = num[act] * 10 + d
            digits[act] += 1
            frac[act] += dot[act]
        else:
            i = act[isd]
            num[i] = num[i] * 10 + d[isd]
            digits[i] += 1
            frac[i] += dot[i]
            k = act[~isd]
            isdot = (c[~isd] == 46) & ~dot[k]
            dot[k[isdot]] = True
            fine[k[~isdot]] = False
        j += 1
        act = act[size[act] > j]
    fine &= (digits > 0) & (digits <= MAX_DIGITS)
    v = num / _POW10[np.minimum(frac, MAX_DIGITS)]
    v[neg] = -v[neg]
    use = fine & (col < 5)
    val[row[use], col[use]] = v[use]
    good[row[~fine]] = False
    good &= (np.bincount(row * 7 + np.maximum(col, 0), minlength=n * 7).reshape(n, 7) < 2).all(1)      # a letter given twice
    return val, good, idx, s, e


def _fill(v: np.ndarray, first: float) -> np.ndarray:
    """Every nan gets the last given value before it."""
    have = ~np.isnan(v)
    i = np.where(have, np.arange(1, len(v) + 1), 0)
    np.maximum.accumulate(i, out=i)
    return np.concatenate(([first], v))[i]


def _steps(n: int, first: float, changes: list) -> np.ndarray:
    """n values: `first`, and from each (row, value) of changes on that value."""
    at = np.array([0] + [r for r, _ in changes] + [n])
    return np.repeat(np.array([first] + [v for _, v in changes], float), np.diff(at))


class _Column:
    """A list for appending single rows and whole arrays, kept as one array (a Python number needs four times as much).
    size: rows to expect; memory that is not written to is not taken from the system."""

    def __init__(self, dtype, width: int = 0, size: int = 0):
        self.a, self.n = np.empty((max(size, 1024), width) if width else max(size, 1024), dtype), 0

    def __len__(self):
        return self.n

    def _room(self, count: int) -> int:
        """Make room for count rows; returns the first of them."""
        k = self.n
        self.n += count
        if self.n > len(self.a):
            new = np.empty((max(self.n, len(self.a) * 5 // 4), *self.a.shape[1:]), self.a.dtype)
            new[:k] = self.a[:k]
            self.a = new
        return k

    def append(self, v):
        k = self._room(1)                                # may replace self.a
        self.a[k] = v

    def extend(self, v):
        k = self._room(len(v))
        self.a[k:self.n] = v

    def take(self) -> np.ndarray:
        """All rows; the column is empty afterwards."""
        out, self.a, self.n = self.a[:self.n], self.a[:0], 0
        return out


class Builder(timeline.Builder):
    """The builder of the timeline with arrays instead of lists of numbers."""

    def __init__(self, kin, limits: dict | None = None, size: int = 0):
        super().__init__(kin, limits)
        size += size // 16                               # room for the tool changes
        self.P, self.V, self.A, self.D = _Column(float, 3, size), _Column(float, 0, size), _Column(float, 0, size), _Column(float, 0, size)
        self.K, self.T, self.S = _Column(np.uint8, 0, size), _Column(np.int8, 0, size), _Column(np.int32, 0, size)
        self.path = _Column(np.float32, 8, size)

    def _with_start(self) -> np.ndarray:
        """The end points of all segments behind the start point, moved up by one row in the same memory."""
        P, n = self.P, len(self.P)
        P.append(self.start)
        for b in range(n, 0, -BLOCK):
            a = max(b - BLOCK, 0)
            P.a[a + 1:b + 1] = P.a[a:b]                  # numpy copes with the overlap
        P.a[0] = self.start
        return P.take()

    def finish(self) -> Timeline:
        """timeline.Builder.finish, block by block and with the look-ahead loops on whole arrays."""
        n = len(self.P)
        P = self._with_start()
        V, A, D = self.V.take(), self.A.take(), self.D.take()
        d, v = np.empty(n), np.zeros(n + 1)
        jd = self.lim["square_corner_velocity"] ** 2 * (math.sqrt(2.0) - 1.0) / self.lim["max_accel"]
        step = 1 << 18
        for a in range(0, n, step):
            b = min(a + step, n)
            d[a:b] = np.linalg.norm(np.diff(P[a:b + 1], axis=0), axis=1)
        for a in range(0, n - 1, step):                  # corner between the segments i and i + 1
            b = min(a + step, n - 1)
            dd = d[a:b + 1]
            u = np.diff(P[a:b + 2], axis=0) / np.maximum(dd, 1e-12)[:, None]
            c = np.clip(-(u[1:] * u[:-1]).sum(1), -1.0, 1.0)
            s = np.sqrt(0.5 * (1.0 - c))
            with np.errstate(divide="ignore"):
                v2 = np.where(s < 1.0 - 1e-9, s / np.maximum(1.0 - s, 1e-9) * jd * np.minimum(A[a + 1:b + 1], A[a:b]), np.inf)
            v2 = np.minimum(v2, np.minimum(V[a + 1:b + 1], V[a:b]) ** 2)
            v2[(dd[1:] < 1e-9) | (dd[:-1] < 1e-9)] = 0.0
            v[a + 1:b + 1] = v2
        grow = 2.0 * A * d
        _limit(v, grow, 1)
        _limit(v, grow, -1)
        del grow
        t1, trap = np.empty(n), np.zeros((n, 4), np.float32)
        for a in range(0, n, step):
            b = min(a + step, n)
            v_, d_, A_ = v[a:b + 1], d[a:b], A[a:b]
            v0, v1 = np.sqrt(v_[:-1]), np.sqrt(v_[1:])
            vc = np.sqrt(np.minimum(V[a:b] ** 2, 0.5 * (v_[:-1] + v_[1:]) + A_ * d_))
            vc = np.maximum(vc, np.maximum(v0, v1))
            da, dd = (vc ** 2 - v0 ** 2) / (2 * A_), (vc ** 2 - v1 ** 2) / (2 * A_)
            dur = (vc - v0) / A_ + (vc - v1) / A_ + np.maximum(d_ - da - dd, 0.0) / np.maximum(vc, 1e-9)
            still = d_ < 1e-9
            dur[still] = D[a:b][still]
            v0[still] = vc[still] = v1[still] = 0.0
            t1[a:b] = dur
            trap[a:b] = np.column_stack([v0, vc, v1, A_])
        del V, A, D, d, v
        np.cumsum(t1, out=t1)

        def t_of(seg: int) -> float:
            return 0.0 if seg <= 0 else float(t1[min(seg, n) - 1])

        S = self.S.take()
        if n and int(S.max()) > 65535:                   # the page reads the step as uint16; same error as in timeline
            raise OverflowError(f"Python integer {int(S.max())} out of bounds for uint16")
        steps = [{"label": s["label"], "phase": s["phase"], "t": round(t_of(s["seg"]), 3)} for s in self.steps]
        return Timeline(P=P, t1=t1, trap=trap, tool=self.T.take(), kind=self.K.take(), step=S.astype(np.uint16), steps=steps,
                        probes=[[round(t_of(s), 3), x, y] for s, x, y in self.probes],
                        heat=[(t_of(s), line) for s, line in self.heat], waits=[(t_of(s), kind) for s, kind in self.waits],
                        path=self.path.take(), duration=float(t1[-1]) if n else 0.0, start_end=t_of(self.start_end),
                        cal_tools=list(self.cal_tools), obj_ranges={k: [list(r) for r in v] for k, v in self.obj_ranges.items()},
                        obj_segs={k: [list(r) for r in v] for k, v in self.obj_segs.items()})


def _limit(v: np.ndarray, grow: np.ndarray, way: int):
    """Look-ahead: no joint faster than its neighbour allows. way 1: v[i+1] <= v[i] + grow[i] from the front,
    -1: v[i] <= v[i+1] + grow[i] from the back. Same values as the loop over all segments: only the joints that are too
    fast are followed, all chains at the same time."""
    n = len(grow)
    a, b = (v[:-1], v[1:]) if way > 0 else (v[1:], v[:-1])          # b is limited by a
    act = np.concatenate([np.flatnonzero(a[k:k + BLOCK] + grow[k:k + BLOCK] < b[k:k + BLOCK]) + k for k in range(0, n, BLOCK)]) if n else np.zeros(0, int)
    while len(act) > 64:
        w = a[act] + grow[act]
        low = w < b[act]
        act = act[low]
        b[act] = w[low]
        act = act + way                                  # the lowered joint may now limit the next one
        act = act[(act >= 0) & (act < n)]
    for i in (act if way > 0 else act[::-1]).tolist():
        while 0 <= i < n:
            w = float(a[i]) + float(grow[i])
            if not w < b[i]:
                break
            b[i] = w
            i += way


class _Reader:
    """timeline.build: the state of the file while it is read."""

    def __init__(self, g: Gcode, kin, start, tool):
        self.g, self.b = g, Builder(kin, size=g.moves)
        b = self.b
        if start is not None:
            b.start = b.pos = tuple(float(v) for v in start)
        b.tool = tool
        self.gpos = [0.0, 0.0, 10.0]
        self.rel, self.erel, self.e_abs, self.feed, self.accel = False, False, 0.0, 100.0, None
        self.has_start = any(s.startswith(_START) for _, _, s in g.cmds)
        self.started = not self.has_start
        self.wanted, self.away = None, False
        m = re.search(r"TOTAL_LAYER=(\d+)", g.rest)
        self.layers = int(m.group(1)) if m else 0
        self.layer = self.changes = 0

    def label(self) -> str:
        b = self.b
        t = f" mit T{b.tool}" if b.tool >= 0 else ""
        return (f"Drucken{t}: Schicht {self.layer}" + (f"/{self.layers}" if self.layers else "")) if self.layer else f"Drucken{t}"

    def prime_follows(self, i: int, through_t: bool = False) -> bool:
        cmds = self.g.cmds
        at = cmds[i][0]
        for m, _, s in cmds[i + 1:i + 40]:
            if m != at:                                  # a move comes first
                return False
            if s.startswith("D5X_PRIME_STATION"):
                return True
            if re.match(r"(G[0123]\s|PRINT_END|END_PRINT)", s) or (not through_t and re.fullmatch(r"T\d+", s)):
                return False
        return False

    # ------------------------------------------------------------------ moves
    def move_line(self, s: str):
        w = {k: float(v) for k, v in WORD.findall(s[2:])}
        self.move(*(w.get(c) for c in "XYZEF"))

    def move(self, x, y, z, e, f):
        """One move, None = not given (timeline.build, the branch for G0 to G3)."""
        b, gpos = self.b, self.gpos
        if f is not None:
            self.feed = f / 60.0
        new = [g if v is None else g + v if self.rel else v for g, v in zip(gpos, (x, y, z))]
        de = 0.0
        if e is not None:
            de = e if self.erel else e - self.e_abs
            self.e_abs = self.e_abs + e if self.erel else e
        xy = x is not None or y is not None
        if not (xy or z is not None):
            return
        if not self.started:
            self.gpos = new
            return
        extrude = de > 0 and (new[0] != gpos[0] or new[1] != gpos[1])
        if extrude and b.tool < 0:
            b.change(self.wanted if self.wanted is not None else 0)
            self.away = True
        if self.away and (xy or extrude):
            to = gpos if extrude else new
            b.step("Zurück zum Druckteil", "change")
            b.leave_station()
            b.move((to[0], to[1], max(to[2], b.z_safe)), V_TRAVEL, TRAVEL)
            b.move((to[0], to[1], to[2] if extrude else new[2]), 60.0, TRAVEL)
            self.away = False
            b.step(self.label(), "print")
            if not extrude:
                self.gpos = new
                return
        elif self.away:
            self.gpos = new
            return
        if extrude:
            if not b.steps or b.steps[-1]["phase"] != "print":
                b.step(self.label(), "print")
            p0 = b.pos
            b.move(new, self.feed, PRINT, self.accel)
            if b.pos != p0:
                b.path.append((*p0, *b.pos, len(b.P) - 1, max(b.tool, 0)))
                b.part_top = max(b.part_top, b.pos[2])
                self.mark_object(1)
        else:
            b.move(new, self.feed, TRAVEL, self.accel)
        self.gpos = new

    def mark_object(self, count: int):
        """The last `count` rows of the path belong to the object of the file that is open."""
        b = self.b
        if b.obj is None:
            return
        r, end = b.obj_ranges.setdefault(b.obj, []), len(b.path)
        if r and r[-1][1] == end - count:
            r[-1][1] = end
        else:
            r.append([end - count, end])

    def plain(self) -> bool:
        b = self.b
        return self.started and not self.away and not self.rel and b.tool >= 0 and bool(b.steps) and b.steps[-1]["phase"] == "print"

    def rows(self, val: np.ndarray, light: list):
        """The moves between two commands. light: (row, text) of the commands in between that change only the
        acceleration or the heat list."""
        k, n, li = 0, len(val), 0
        while k < n and (n - k < SMALL or not self.plain()):
            while li < len(light) and light[li][0] <= k:
                self.light(light[li][1])
                li += 1
            self.move(*(None if v != v else v for v in val[k].tolist()))
            k += 1
        light = [(r - k, s) for r, s in light[li:]]
        if k < n and not self.bulk(val[k:], light):
            for i in range(k, n):
                while light and light[0][0] <= i - k:
                    self.light(light.pop(0)[1])
                self.move(*(None if v != v else v for v in val[i].tolist()))
        if k == n or light and light[-1][0] >= n - k:    # behind the last move
            for r, s in light:
                if r >= n - k:
                    self.light(s)

    def bulk(self, val: np.ndarray, light: list) -> bool:
        """Many moves at once; False: nothing done, they have to be taken one by one."""
        b, lim = self.b, self.b.lim
        n = len(val)
        have = ~np.isnan(val)
        feed = _fill(val[:, F] / 60.0, self.feed)
        de = np.where(have[:, E], val[:, E], 0.0)
        if self.erel:
            e_abs = float(np.add.accumulate(np.concatenate(([self.e_abs], val[have[:, E], E])))[-1])
        else:
            full = np.concatenate(([self.e_abs], _fill(val[:, E], self.e_abs)))
            e_abs = float(full[-1])
            de = np.where(have[:, E], full[1:] - full[:-1], 0.0)
        go = have[:, :3].any(1)
        p = np.column_stack([_fill(val[:, c], self.gpos[c]) for c in (X, Y, Z)])
        prev = np.concatenate(([self.gpos], p[:-1]))
        extrude = (de > 0) & ((p[:, 0] != prev[:, 0]) | (p[:, 1] != prev[:, 1])) & go
        q = np.concatenate(([b.pos], p[:-1]))
        gap = np.abs(p - q).max(1)
        if ((gap > 0) & (gap < 2e-6)).any():             # steps below the smallest one the builder takes
            return False
        keep = go & (gap > 0)
        accel, changed = min(self.accel or lim["max_accel"], lim["max_accel"]), []
        base, count = len(b.P), np.concatenate(([0], np.cumsum(keep)))
        for r, s in light:
            if r >= n:
                break
            if HEAT.match(s):
                b.heat.append((base + int(count[r]), s))
            else:
                self.light(s)
                changed.append((r, min(self.accel or lim["max_accel"], lim["max_accel"])))
        m = int(count[-1])
        if m:
            P, ex = p[keep], extrude[keep]
            q = np.concatenate(([b.pos], P[:-1]))
            b.P.extend(P)
            b.V.extend(np.minimum(np.maximum(feed[keep], 0.1), lim["max_velocity"]))
            b.A.extend(_steps(n, accel, changed)[keep])
            b.K.extend(np.where(ex, PRINT, TRAVEL).astype(np.uint8))
            b.T.extend(np.full(m, b.tool, np.int8))
            b.S.extend(np.full(m, len(b.steps) - 1, np.int32))
            b.D.extend(np.zeros(m))
            b.pos = tuple(P[-1].tolist())
            i = np.flatnonzero(ex)
            if len(i):
                path = np.empty((len(i), 8), np.float32)
                path[:, 0:3], path[:, 3:6], path[:, 6], path[:, 7] = q[i], P[i], base + i, max(b.tool, 0)
                b.path.extend(path)
                b.part_top = max(b.part_top, float(P[i, 2].max()))
                self.mark_object(len(i))
        self.gpos, self.feed, self.e_abs = p[-1].tolist(), float(feed[-1]), e_abs
        return True

    # ------------------------------------------------------------------ commands
    @staticmethod
    def is_light(s: str) -> bool:
        return s.startswith(("M204", "SET_VELOCITY_LIMIT")) or bool(HEAT.match(s)) and not s.startswith(("M190", "M109", *_START))

    def light(self, s: str):
        if HEAT.match(s):
            self.b.heat.append((len(self.b.P), s))
            return
        m = re.search(r"\bACCEL=([0-9.]+)", s) or (re.search(r"\b[SPT]([0-9.]+)", s[4:]) if s.startswith("M204") else None)
        if m:
            self.accel = float(m.group(1)) or None

    def command(self, i: int, s: str):
        """Every other line, in the order of timeline.build."""
        b = self.b
        if s.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
            self.move_line(s)
        elif s.startswith("EXCLUDE_OBJECT_START"):
            m = re.search(r"\bNAME=(\S+)", s)
            b.obj = m.group(1) if m else None
            if b.obj is not None:
                b.obj_segs.setdefault(b.obj.upper(), []).append([len(b.P), len(b.P)])
        elif s.startswith("EXCLUDE_OBJECT_END"):
            if b.obj is not None and b.obj_segs.get(b.obj.upper()):
                b.obj_segs[b.obj.upper()][-1][1] = len(b.P)
            b.obj = None
        elif re.fullmatch(r"T\d+", s):
            self.tool_line(i, int(s[1:]))
        elif s.startswith(("NOZZLE_XY_CHECK", "D5X_EDDY_CHECK")):
            self.xy_line(s)
        elif re.fullmatch(r"(PAUSE|M600|M601|D5X_PAUSE_PARK)(\s.*)?", s):
            if self.started and len(b.P):
                b.pause_park("Filamentwechsel (M600)" if s.startswith("M600") else "Pause")
                self.away = True
        elif s.startswith("D5X_PRIME_STATION"):
            self.prime_line(s)
        else:
            self.other_line(i, s)

    def tool_line(self, i: int, t: int):
        b = self.b
        if t not in b.active:
            raise ValueError(f"T{t} ist keine Druckduese")
        if not self.started:
            self.wanted = t
        elif b.change(t):
            self.changes += 1
            if XY_EVERY and self.changes >= XY_EVERY:
                b.xy_check([b.tool], auto=True)
                self.changes = 0
            if not self.prime_follows(i):
                b.wipe(10.0, "wipe")
            self.away = True

    def xy_line(self, s: str):
        b = self.b
        if not self.started or "CALIBRATE=1" in s or "MODE=CALIBRATE" in s:
            return
        m = re.search(r"\bT=([0-9,]+|ALL|CUR)", s)
        sel = m.group(1) if m else "CUR"
        tools = list(b.active) if sel == "ALL" else ([max(b.tool, 0)] if sel == "CUR" else [int(v) for v in sel.split(",") if v])
        if any(t not in b.active for t in tools):
            raise ValueError("Keine Druckduese fuer XY-Pruefung")
        b.xy_check(tools, how="eddy" if s.startswith("D5X_EDDY_CHECK") else "pin")
        self.changes, self.away = 0, True

    def prime_line(self, s: str):
        b = self.b
        if not self.started:
            return
        m = re.search(r"\bTOOL=(\d+)", s)
        t = int(m.group(1)) if m else max(b.tool, 0)
        m = re.search(r"\bMM3=([0-9.]+)", s)
        if t not in b.active:
            raise ValueError(f"T{t} ist keine Druckduese")
        b.change(t)
        if b.tool < 0:
            b.change(0)
        temp = re.search(r"\bTEMP=([0-9.]+)", s)
        if temp:
            b.heat.append((len(b.P), f"M104 T{b.tool} S{temp.group(1)}"))
        in_start = b.steps and b.steps[-1]["phase"] == "start" and not len(b.path)
        b.wipe(float(m.group(1)) if m else 10.0, "start" if in_start else "wipe")
        if in_start:
            b.start_end = len(b.P)
        self.away = True

    def other_line(self, i: int, s: str):
        b = self.b
        if HEAT.match(s):
            b.heat.append((len(b.P), s))
            if s.startswith(("M190", "M109")) and not s.startswith(("M190 R", "M109 R")):
                b.waits.append((len(b.P), "bed" if s.startswith("M190") else "tool"))
        if s.startswith(_START):
            m = re.search(r"\bTOOL=(\d+)", s)
            tool = int(m.group(1)) if m else (self.wanted if self.wanted is not None else 0)
            self.started = True
            if tool not in b.active:
                raise ValueError(f"T{tool} ist keine Druckduese")
            lines = [c for _, _, c in self.g.cmds]
            b.start_sequence(tool, None if self.prime_follows(i, through_t=True) else 10.0, timeline.used_tools(lines), timeline.print_area(lines))
            b.start_end = len(b.P)
            self.away = True
        elif s.startswith(("PRINT_END", "END_PRINT")):
            if self.started and len(b.P):
                b.end_sequence()
                b.heat.append((len(b.P), "TURN_OFF_HEATERS"))
        elif s == "G28" or s.startswith("G28 "):
            if self.started and not self.has_start:
                b.homing("start")
                self.away = True
        elif s.startswith("G4 "):
            w = {k: float(v) for k, v in WORD.findall(s[2:])}
            if self.started:
                b.dwell(w.get("P", 0.0) / 1000.0 + w.get("S", 0.0))
        elif s in ("G90", "G91"):
            self.rel = s == "G91"
        elif s in ("M82", "M83"):
            self.erel = s == "M83"
        elif s.startswith("G92"):
            self.e_abs = {k: float(v) for k, v in WORD.findall(s[3:])}.get("E", self.e_abs)
        elif s.startswith(("M204", "SET_VELOCITY_LIMIT")):
            self.light(s)
        elif s.startswith("SET_PRINT_STATS_INFO"):
            m = re.search(r"CURRENT_LAYER=(\d+)", s)
            if m:
                self.layer = int(m.group(1))
                if b.steps and b.steps[-1]["phase"] == "print":
                    b.step(self.label(), "print")
            elif (m := re.search(r"TOTAL_LAYER=(\d+)", s)):
                self.layers = int(m.group(1))


def _needs_moves_for_area(g: Gcode) -> bool:
    """True when neither PRINT_START nor the object outlines tell the print area: only the moves do."""
    start = [s for _, _, s in g.cmds if s.startswith(_START)]
    return bool(start) and not any(len(timeline.FIRST_LAYER.findall(s)) == 2 for s in start) and not any(
        s.startswith("EXCLUDE_OBJECT_DEFINE") and timeline.POLYGON.search(s) for _, _, s in g.cmds)


def _walk(g: Gcode, move_rows, odd_move, command, is_light, stop=None, progress=None):
    """Go through the file in its order: move_rows(values, line numbers, light) for the plain moves between two
    commands, odd_move(line number, text) for a move in another form, command(index, line number, text) for the rest."""
    cmds, c, done = g.cmds, 0, 0                         # next command, moves before this block
    size = max(len(g.data), 1)
    for off, arr, line in g.blocks():
        if stop is not None and stop():
            raise Cancelled()
        if progress is not None:
            progress(off / size)
        val, good, idx, s, e = _moves(arr)
        n, k = len(idx), 0
        odd = np.flatnonzero(~good).tolist() + [n]
        o, light = 0, []
        c_end = c
        while c_end < len(cmds) and cmds[c_end][0] < done + n:
            c_end += 1
        while True:
            # up to the next command that is more than a light one, or the next odd move
            while c < c_end and cmds[c][0] - done <= odd[o] and is_light(cmds[c][2]):
                light.append((cmds[c][0] - done - k, cmds[c][2]))
                c += 1
            at = cmds[c][0] - done if c < c_end else n
            end = min(at, odd[o])
            if end > k or light:
                move_rows(val[k:end], idx[k:end] + line, light)
                light, k = [], end
            if c < c_end and at <= odd[o]:
                command(c, cmds[c][1], cmds[c][2])
                c += 1
            elif odd[o] < n:
                i = odd[o]
                raw = arr[s[i]:e[i]].tobytes().decode("utf-8", errors="replace")
                odd_move(line + int(idx[i]), raw.split(";")[0].strip().upper())
                k, o = i + 1, o + 1
            else:
                break
        done += n
    for i in range(c, len(cmds)):                        # commands behind the last move
        command(i, cmds[i][1], cmds[i][2])


def build(g: Gcode, kin, start: tuple | None = None, tool: int = -1, stop=None, progress=None) -> Timeline:
    """timeline.build for a file that is already open as Gcode."""
    if g.odd or _needs_moves_for_area(g):
        return timeline.build(g.text(), kin, start, tool, stop=stop, progress=progress)
    r = _Reader(g, kin, start, tool)
    _walk(g, lambda val, _no, light: r.rows(val, light), lambda _no, s: r.command(0, s), lambda i, _no, s: r.command(i, s), r.is_light, stop, progress)
    return r.b.finish()


# ---------------------------------------------------------------------- the check
class _Poses:
    """checks.parse_i3: the state of the file while it is read."""

    def __init__(self, size: int):
        self.pose, self.n = np.zeros((size, 7), order="F"), 0      # by column: untouched tilt columns take no memory
        self.cur = dict.fromkeys("XYABPQ", 0.0) | {"Z": 10.0}
        self.f, self.tool, self.rel, self.erel, self.e = 100.0, 0, False, False, 0.0
        self.tilt = self.any_tilt = self.seen_t = False
        self.total, self.changes, self.stations = 0.0, 0, 0
        self.accel, self.acc_now, self.bad = None, float("nan"), []
        self.fs, self.ts, self.ex, self.ln, self.acs = (_Column(t, 0, size) for t in (float, int, bool, int, float))

    def rows(self, val, no, light):
        if not len(val):
            for _, s in light:
                self.line(0, s)
            return
        if self.rel or self.tilt or len(val) < SMALL:
            i = 0
            for k, (row, n) in enumerate(zip(val.tolist(), no.tolist())):
                while i < len(light) and light[i][0] <= k:
                    self.line(0, light[i][1])
                    i += 1
                self.move({c: v for c, v in zip("XYZEF", row) if v == v}, n)
            for _, s in light[i:]:
                self.line(0, s)
            return
        have = ~np.isnan(val)
        n = len(val)
        f = _fill(val[:, F] / 60.0, self.f)
        ev = val[have[:, E], E]
        de = np.zeros(n)
        if self.erel:
            de[have[:, E]] = ev
            self.e = float(np.add.accumulate(np.concatenate(([self.e], ev)))[-1])
        elif len(ev):
            de[have[:, E]] = np.diff(ev, prepend=self.e)
            self.e = float(ev[-1])
        self.total = float(np.add.accumulate(np.concatenate(([self.total], de[have[:, E]])))[-1])
        go = have[:, :3].any(1)
        p = np.column_stack([_fill(val[:, c], self.cur["XYZ"[c]]) for c in (X, Y, Z)])
        now, changed = self.acc_now, []
        for r, s in light:
            self.line(0, s)
            changed.append((r, self.acc_now))
        self.cur.update(zip("XYZ", p[-1].tolist()))
        self.f = float(f[-1])
        m = int(np.count_nonzero(go))
        self.pose[self.n:self.n + m, :3] = p[go]
        self.n += m
        self.fs.extend(f[go])
        self.ts.extend(np.full(m, self.tool))
        self.ex.extend(de[go] > 0)
        self.ln.extend(no[go])
        self.acs.extend(_steps(n, now, changed)[go])

    @staticmethod
    def is_light(s: str) -> bool:
        """Lines without influence on the moves next to them, but for the acceleration."""
        return bool(re.match(r"M(?!8[23]\b)\d+", s)) or s.startswith(("SET_VELOCITY_LIMIT", "SET_PRINT_STATS_INFO", "EXCLUDE_OBJECT"))

    def move(self, w: dict, no: int):
        if "F" in w:
            self.f = w["F"] / 60.0
        de = 0.0
        if "E" in w:
            de = w["E"] if self.erel else w["E"] - self.e
            self.e = self.e + de if self.erel else w["E"]
            self.total += de
        moved, cur = False, self.cur
        for k in "XYZABPQ":
            if k in w and (self.tilt or k in "XYZ"):
                cur[k] = cur[k] + w[k] if self.rel else w[k]
                moved = True
        if moved:
            for k, c in enumerate("XYZABPQ"):
                if cur[c] != 0.0 or k < 3:
                    self.pose[self.n, k] = cur[c]
            self.n += 1
            self.fs.append(self.f)
            self.ts.append(self.tool)
            self.ex.append(de > 0)
            self.ln.append(no)
            self.acs.append(self.acc_now)

    def line(self, no: int, s: str):
        if s.startswith("D5X_TILT"):
            self.tilt = "ON" in s
            self.any_tilt |= self.tilt
            if not self.tilt:
                self.cur.update(A=0.0, B=0.0, P=0.0, Q=0.0)
            return
        if s.startswith("D5X_PRIME_STATION"):
            self.stations += 1
            return
        if s.startswith("PRINT_START"):
            m = re.search(r"\bTOOL=(\d+)", s)
            self.tool = int(m.group(1)) if m else self.tool
            return
        if re.fullmatch(r"T\d+", s):
            n = int(s[1:])
            if n > 7:
                self.bad.append((no, s))
                return
            self.changes += n != self.tool or not self.seen_t
            self.seen_t, self.tool = True, n
            return
        m = re.match(r"G(\d+)(?:\.\d+)?(?![A-Z0-9_])", s)
        if not m:
            a = re.match(r"M204\b.*?\b[SPT]([\d.]+)", s) or re.match(r"SET_VELOCITY_LIMIT\b.*?\bACCEL=([\d.]+)", s)
            if a:
                self.accel = max(self.accel or 0.0, float(a.group(1)))
                self.acc_now = float(a.group(1))
            if re.match(r"M82\b", s):
                self.erel = False
            elif re.match(r"M83\b", s):
                self.erel = True
            elif not re.match(r"[A-Z_][A-Z0-9_]*", s):
                self.bad.append((no, s[:60]))
            return
        g, w = int(m.group(1)), {}
        if g not in KNOWN_G:
            self.bad.append((no, s[:60]))
            return
        try:
            w = {k: float(v) for k, v in CHECK_WORD.findall(s[m.end():])}
        except ValueError:
            self.bad.append((no, s[:60]))
        if any(not math.isfinite(v) for v in w.values()) or (g in (0, 1) and len(s.split()) - 1 != len(w)):
            self.bad.append((no, s[:60]))
            return
        if g in (90, 91):
            self.rel = g == 91
        elif g == 92:
            self.e = w.get("E", self.e)
        elif g in (0, 1, 2, 3):
            self.move(w, no)

    def program(self) -> Program:
        return Program(self.pose[:self.n], self.fs.take(), self.ts.take(), self.ex.take(), self.ln.take(), self.total, self.changes,
                       self.stations, self.any_tilt, self.bad, self.accel, self.acs.take())


def parse_i3(g: Gcode) -> Program:
    """checks.parse_i3 for a file that is already open as Gcode."""
    if g.odd:
        return parse_i3_lines(g.text())
    p = _Poses(g.moves + len(g.cmds))
    _walk(g, p.rows, p.line, lambda _i, no, s: p.line(no, s), p.is_light)
    return p.program()
