# SPDX-License-Identifier: AGPL-3.0-or-later
"""Skipped parts (EXCLUDE_OBJECT) are not played any more (Hendrik, 18.12.2026).

Klipper drops every later move inside a skipped object; the head goes straight from the last move before the object's
block to the first move after it. The twin did the same only on screen (the rows were hidden), the head still drove
all the moves of the part. Here the blocks of the object after the current segment are cut out of the timeline and
each is replaced by one travel move. Times before the cut stay as they are, so the playback goes on without a jump."""
from __future__ import annotations

import numpy as np

from d5x_soak import timeline
from d5x_soak.pause import _join, _slice


def blocks_after(tl, names, seg: int) -> list[list[int]]:
    """Segment ranges [a, b) of the objects `names` that are still to come after segment `seg` (merged, sorted).
    A block the head is in at the moment is cut after the running segment."""
    segs = getattr(tl, "obj_segs", None) or {}
    out = []
    for n in names:
        for a, b in segs.get(str(n).upper(), []):
            a = max(int(a), seg + 1)
            if b > a:
                out.append([a, int(b)])
    out.sort()
    merged = []
    for a, b in out:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def without(tl, kin, names, t: float):
    """The timeline with the rest of the objects `names` left out from time t on. None: nothing to leave out."""
    seg = int(tl.at(t)["seg"])
    cut = blocks_after(tl, names, seg)
    n = len(tl.t1)
    cut = [[a, min(b, n)] for a, b in cut if a < n]
    if not cut:
        return None
    pieces, pos, travel = [], 0, []
    for a, b in cut:
        pieces.append(_slice(tl, pos, a))
        bld = timeline.Builder(kin)
        bld.start = bld.pos = tuple(float(v) for v in tl.P[a])
        bld.tool = int(tl.tool[a])
        bld.step("Teil übersprungen: weiter zum nächsten Teil", "print")
        end = tuple(float(v) for v in tl.P[b])
        bld.move(end, timeline.V_TRAVEL, timeline.TRAVEL)
        travel.append(len(bld.P))
        if len(bld.P):
            way = bld.finish()
            pieces.append(_slice(way, 0, len(way.t1)))
        pos = b
    pieces.append(_slice(tl, pos, n))
    new = _join(pieces, tl)
    # object blocks and rows of the new timeline: shift what lies after a cut, drop what was cut
    removed = np.zeros(n + 1, np.int64)
    added = np.zeros(n + 1, np.int64)
    for (a, b), k in zip(cut, travel):
        removed[b:] += b - a
        added[b:] += k
    new.obj_segs = {}
    for k, rs in (getattr(tl, "obj_segs", None) or {}).items():
        keep = []
        for a, b in rs:
            if any(ca <= a and b <= cb for ca, cb in cut):
                continue
            keep.append([int(a - removed[a] + added[a]), int(b - removed[b] + added[b])])
        new.obj_segs[k] = keep
    new.obj_ranges = _rows_by_object(new, new.path[:, 6].astype(np.int64)) if len(new.path) else {}

    def moved(w: float) -> float | None:                 # a time of the old timeline in the new one
        j = int(np.searchsorted(tl.t1, w, side="left"))
        if any(a <= j < b for a, b in cut):
            return None                                   # inside a cut block: gone
        k = j - int(removed[j]) + int(added[j])
        return (float(new.t1[k - 1]) if k > 0 else 0.0) + (w - (float(tl.t1[j - 1]) if j > 0 else 0.0))
    new.waits = [(m, kind) for w, kind in getattr(tl, "waits", []) for m in [moved(w)] if m is not None]
    return new


def _rows_by_object(new, seg_of) -> dict:
    """Rows of `new.path` per object, from the object blocks of the new timeline."""
    out = {}
    for k, rs in (getattr(new, "obj_segs", None) or {}).items():
        r = []
        for a, b in rs:
            idx = np.nonzero((seg_of >= a) & (seg_of < b))[0]
            if len(idx):
                lo, hi = int(idx[0]), int(idx[-1]) + 1
                if r and r[-1][1] == lo:
                    r[-1][1] = hi
                else:
                    r.append([lo, hi])
        if r:
            out[k] = r
    return out
