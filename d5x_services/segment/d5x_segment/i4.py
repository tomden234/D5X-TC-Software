# D5X: segmentation service (AP5, interface I4 draft: part names in the 3MF project).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Draft of the I4 extension for detected parts (proposal by AP5, decided by Tom).

The colours themselves stay in OrcaSlicer's own per-triangle attribute ``paint_color`` (unchanged
format, readable by Orca/Bambu). D5X adds ONE extra file to the 3MF archive:

    Metadata/D5X/segments.json

with, per painted object volume, the part names (G3: named or numbered, renamed by the user),
the tool per part (T0..T7) and the part id of every triangle (run-length encoded), so that the
names still belong to the right triangles after reopening the project. Unknown files in
``Metadata/`` are ignored by Orca, so projects stay compatible both ways.
"""
from __future__ import annotations

import base64
import json
import zipfile
from pathlib import Path

import numpy as np

I4_SEGMENTS_VERSION = "0.1"
ARCHIVE_PATH = "Metadata/D5X/segments.json"
MAX_TOOLS = 8


def rle_encode(labels: np.ndarray) -> str:
    """Run-length encoding of per-face part ids: base64 of little-endian uint32 pairs (value, run)."""
    labels = np.asarray(labels, dtype=np.int64)
    if labels.size == 0:
        return ""
    change = np.flatnonzero(np.r_[True, labels[1:] != labels[:-1]])
    runs = np.diff(np.r_[change, labels.size])
    pairs = np.stack([labels[change], runs], axis=1).astype("<u4")
    return base64.b64encode(pairs.tobytes()).decode("ascii")


def rle_decode(data: str, face_count: int) -> np.ndarray:
    if not data:
        out = np.zeros(0, dtype=np.int64)
    else:
        pairs = np.frombuffer(base64.b64decode(data), dtype="<u4").reshape(-1, 2).astype(np.int64)
        out = np.repeat(pairs[:, 0], pairs[:, 1])
    if out.size != face_count:
        raise ValueError(f"RLE length {out.size} does not match face_count {face_count}")
    return out


def object_entry(object_index: int, object_name: str, volume_index: int, volume_name: str,
                 labels: np.ndarray, parts: list[dict], mesh_sha1: str | None = None,
                 source: dict | None = None) -> dict:
    """One painted volume. ``parts``: dicts with id, name, name_source, tool (0..7 or None)."""
    labels = np.asarray(labels, dtype=np.int64)
    counts = np.bincount(labels, minlength=max([p["id"] for p in parts], default=0) + 1)
    seg = []
    for p in parts:
        tool = p.get("tool")
        if tool is not None and not 0 <= int(tool) < MAX_TOOLS:
            raise ValueError(f"tool {tool} outside T0..T{MAX_TOOLS - 1}")
        seg.append({"id": int(p["id"]), "name": str(p["name"]), "name_source": p.get("name_source", "numbered"),
                    "tool": None if tool is None else int(tool), "face_count": int(counts[p["id"]])})
    entry = {"object_index": int(object_index), "object_name": object_name, "volume_index": int(volume_index),
             "volume_name": volume_name, "face_count": int(labels.size), "segments": seg,
             "labels_rle": rle_encode(labels)}
    if mesh_sha1:
        entry["mesh_sha1"] = mesh_sha1
    if source:
        entry["source"] = source
    return entry


def make_document(objects: list[dict], generator: str = "D5XSlicer AP5 'Teile erkennen' 0.1") -> dict:
    return {"d5x_i4_segments_version": I4_SEGMENTS_VERSION, "generator": generator, "objects": objects}


def validate_document(doc: dict) -> list[str]:
    """Structural check of a segments document; returns a list of problems (empty = valid)."""
    errs = []
    if doc.get("d5x_i4_segments_version") != I4_SEGMENTS_VERSION:
        errs.append("d5x_i4_segments_version must be " + I4_SEGMENTS_VERSION)
    objs = doc.get("objects")
    if not isinstance(objs, list):
        return errs + ["objects must be a list"]
    seen = set()
    for i, o in enumerate(objs):
        key = (o.get("object_index"), o.get("volume_index"))
        if key in seen:
            errs.append(f"objects[{i}]: duplicate object/volume {key}")
        seen.add(key)
        try:
            labels = rle_decode(o.get("labels_rle", ""), int(o.get("face_count", -1)))
        except Exception as exc:  # noqa: BLE001
            errs.append(f"objects[{i}]: {exc}")
            continue
        ids = {s.get("id") for s in o.get("segments", [])}
        used = set(np.unique(labels).tolist()) - {0}
        if used - ids:
            errs.append(f"objects[{i}]: labels without segment entry: {sorted(used - ids)}")
        for s in o.get("segments", []):
            t = s.get("tool")
            if t is not None and not (isinstance(t, int) and 0 <= t < MAX_TOOLS):
                errs.append(f"objects[{i}] segment {s.get('id')}: tool must be 0..7 or null")
            if not str(s.get("name", "")).strip():
                errs.append(f"objects[{i}] segment {s.get('id')}: empty name")
    return errs


def write_to_3mf(src: str | Path, dst: str | Path, doc: dict) -> None:
    """Copy a 3MF and add/replace ``Metadata/D5X/segments.json`` (all other entries unchanged)."""
    errs = validate_document(doc)
    if errs:
        raise ValueError("invalid I4 segments document: " + "; ".join(errs))
    src, dst = Path(src), Path(dst)
    tmp = dst.with_suffix(dst.suffix + ".tmp")
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            if item.filename == ARCHIVE_PATH:
                continue
            zout.writestr(item, zin.read(item.filename))
        zout.writestr(ARCHIVE_PATH, json.dumps(doc, ensure_ascii=False, indent=1))
    tmp.replace(dst)


def read_from_3mf(path: str | Path) -> dict | None:
    with zipfile.ZipFile(path) as z:
        if ARCHIVE_PATH not in z.namelist():
            return None
        return json.loads(z.read(ARCHIVE_PATH).decode("utf-8"))
