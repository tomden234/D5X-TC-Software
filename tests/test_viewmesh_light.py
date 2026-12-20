# SPDX-License-Identifier: AGPL-3.0-or-later
"""Leichtes Anzeigemodell fuer Rechner ohne Grafikkarte (viewmesh.light): gleiche Koerper, viel weniger Dreiecke."""
import json
import struct

import numpy as np
import pytest

from d5x_twin import viewmesh


def _sphere(n=40, r=30.0, at=(0.0, 0.0, 0.0)):
    """Kugel aus n x 2n Feldern: 4 n^2 Dreiecke."""
    t = np.linspace(0, np.pi, n + 1)
    f = np.linspace(0, 2 * np.pi, 2 * n + 1)
    T, P = np.meshgrid(t, f, indexing="ij")
    V = np.stack([np.sin(T) * np.cos(P), np.sin(T) * np.sin(P), np.cos(T)], axis=-1).reshape(-1, 3) * r + np.asarray(at)
    F = []
    for i in range(n):
        for j in range(2 * n):
            a = i * (2 * n + 1) + j
            b = a + 2 * n + 1
            F += [(a, b, a + 1), (a + 1, b, b + 1)]
    return V.astype(np.float32), np.asarray(F, np.int32)


def _packed(bodies):
    """Wie viewmesh.pack(), aber ohne Kinematik: nur der Aufbau der Datei."""
    heads, bufs, at, tris = [], [], 0, 0
    for layer, mat, arm, V, F in bodies:
        v, n, f = viewmesh.smooth(V, F)
        n4 = np.zeros((len(n), 4), np.int8)
        n4[:, :3] = n
        blob = v.astype("<f4").tobytes() + n4.tobytes() + f.astype("<u4").tobytes()
        heads.append({"layer": layer, "mat": mat, "arm": arm, "nv": len(v), "nf": len(f), "at": at})
        bufs.append(blob)
        at += len(blob)
        tris += len(f)
    h = json.dumps({"version": viewmesh.VERSION, "cad": "test", "tool": True, "triangles": tris, "materials": viewmesh.MATERIALS,
                    "kin": {}, "bodies": heads}, separators=(",", ":")).encode("utf-8")
    h += b" " * (-(len(h) + 4) % 4)
    return b"".join([struct.pack("<I", len(h)), h, *bufs])


def test_cluster_reduces_many_small_parts():
    # 30 kleine Kugeln: der Kantenabbau kommt bei vielen Einzelteilen nicht weit, das Gitter schon
    parts = [_sphere(8, 3.0, (20.0 * i, 0.0, 0.0)) for i in range(30)]
    V = np.concatenate([p[0] for p in parts])
    F = np.concatenate([p[1] + sum(len(q[0]) for q in parts[:i]) for i, p in enumerate(parts)])
    v, f = viewmesh._cluster(V, F, 400)
    assert 4 <= len(f) <= 400
    assert f.max() < len(v) and f.min() >= 0
    assert np.all(f[:, 0] != f[:, 1]) and np.all(f[:, 1] != f[:, 2]) and np.all(f[:, 0] != f[:, 2])


def test_light_keeps_bodies_and_reduces():
    pytest.importorskip("trimesh")
    full = _packed([("frame", "profile", 1000, *_sphere(40, 200.0)), ("equipment", "light", 0, *_sphere(40, 80.0, (300, 0, 0))),
                    ("head", "alu", 0, *_sphere(40, 40.0, (0, 0, 300))), ("tool", "filament", 0, *_sphere(30, 15.0, (0, 0, 250)))])
    head = viewmesh.header(full)
    data = viewmesh.light(full)
    h = viewmesh.header(data)
    assert h["light"] is True and h["full_triangles"] == head["triangles"]
    layers = [b["layer"] for b in h["bodies"]]
    assert layers == ["frame", "equipment", "head", "tool", "toolfar"]            # the tool twice: on the head and coarse in the docks
    assert [b["mat"] for b in h["bodies"]][:4] == [b["mat"] for b in head["bodies"]]
    assert h["bodies"][0]["arm"] == 1000                                          # the single frame bodies of the view "Kopf" stay
    by = {b["layer"]: b["nf"] for b in h["bodies"]}
    full_by = {b["layer"]: b["nf"] for b in head["bodies"]}
    assert by["frame"] <= full_by["frame"] * 0.15 and by["equipment"] <= full_by["equipment"] * 0.15
    assert by["head"] <= full_by["head"] * 0.4 and by["toolfar"] < by["tool"]
    assert h["triangles"] == sum(b["nf"] for b in h["bodies"]) < head["triangles"] * 0.35
    # the file can be read as the page reads it: every buffer lies inside the file
    base = 4 + struct.unpack_from("<I", data)[0]
    for b in h["bodies"]:
        end = base + b["at"] + 16 * b["nv"] + 12 * b["nf"]
        assert end <= len(data)
        idx = np.frombuffer(data, "<u4", 3 * b["nf"], base + b["at"] + 16 * b["nv"])
        assert idx.max() < b["nv"]
