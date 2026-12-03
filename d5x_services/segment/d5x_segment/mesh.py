# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Triangle mesh container and the geometry helpers shared by all backends.

The face order of the input mesh is never changed: every backend returns one label per input
face, in input order, because the slicer writes the labels back per triangle (TriangleSelector).
Vertices are only welded internally to build the face adjacency (STL files are triangle soups).
"""
from __future__ import annotations

import base64
import hashlib
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from scipy import sparse
from scipy.sparse import csgraph

_DTYPES = {"float32": "<f4", "float64": "<f8", "int32": "<i4", "int64": "<i8", "uint32": "<u4"}


class MeshError(ValueError):
    """Invalid mesh input (maps to I2 error code ``invalid_mesh``)."""


def decode_array(value: Any, *, cols: int | None, kind: str, name: str) -> np.ndarray:
    """Decode an I2 array: either nested JSON lists or {dtype, shape, data_b64} (little endian)."""
    if isinstance(value, dict):
        try:
            dtype = _DTYPES[value["dtype"]]
            shape = tuple(int(s) for s in value["shape"])
            raw = base64.b64decode(value["data_b64"], validate=True)
        except (KeyError, ValueError, TypeError) as exc:
            raise MeshError(f"{name}: invalid binary array ({exc})") from exc
        if len(raw) % np.dtype(dtype).itemsize:
            raise MeshError(f"{name}: data length is not a multiple of the element size")
        arr = np.frombuffer(raw, dtype=dtype)
        if arr.size != int(np.prod(shape)):
            raise MeshError(f"{name}: data length {arr.size} does not match shape {list(shape)}")
        arr = arr.reshape(shape)
    else:
        try:
            arr = np.asarray(value, dtype=np.float64 if kind == "f" else np.int64)
        except (ValueError, TypeError) as exc:
            raise MeshError(f"{name}: not a numeric array ({exc})") from exc
    if cols is not None and (arr.ndim != 2 or arr.shape[1] != cols):
        raise MeshError(f"{name}: expected shape (n, {cols}), got {list(arr.shape)}")
    if kind == "f":
        arr = arr.astype(np.float64, copy=False)
        if not np.all(np.isfinite(arr)):
            raise MeshError(f"{name}: contains NaN or infinite values")
    else:
        if arr.dtype.kind not in "iu":
            raise MeshError(f"{name}: expected integers")
        arr = arr.astype(np.int64, copy=False)
    return arr


def encode_array(arr: np.ndarray, dtype: str = "int32") -> dict:
    """Encode a numpy array as an I2 binary array (little endian, base64)."""
    data = np.ascontiguousarray(arr, dtype=_DTYPES[dtype])
    return {"dtype": dtype, "shape": list(data.shape),
            "data_b64": base64.b64encode(data.tobytes()).decode("ascii")}


@dataclass
class Mesh:
    """Indexed triangle mesh in millimetres (slicer coordinates, Z up)."""

    vertices: np.ndarray  # (N, 3) float64
    faces: np.ndarray     # (M, 3) int64, input order is preserved
    _cache: dict = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        self.vertices = np.ascontiguousarray(self.vertices, dtype=np.float64)
        self.faces = np.ascontiguousarray(self.faces, dtype=np.int64)
        if self.vertices.ndim != 2 or self.vertices.shape[1] != 3:
            raise MeshError("vertices must have shape (n, 3)")
        if self.faces.ndim != 2 or self.faces.shape[1] != 3:
            raise MeshError("faces must have shape (m, 3)")
        if len(self.faces) == 0:
            raise MeshError("mesh has no faces")
        if self.faces.min() < 0 or self.faces.max() >= len(self.vertices):
            raise MeshError("face index out of range")

    # ------------------------------------------------------------------ identity
    @property
    def key(self) -> str:
        """Content hash, used to cache per-mesh results (SDF values, renders, model features)."""
        if "key" not in self._cache:
            h = hashlib.sha1()
            h.update(np.ascontiguousarray(self.vertices, dtype="<f8").tobytes())
            h.update(np.ascontiguousarray(self.faces, dtype="<i8").tobytes())
            self._cache["key"] = h.hexdigest()
        return self._cache["key"]

    @property
    def face_count(self) -> int:
        return int(len(self.faces))

    # ------------------------------------------------------------------ geometry
    @property
    def triangles(self) -> np.ndarray:
        """(M, 3, 3) corner positions."""
        if "triangles" not in self._cache:
            self._cache["triangles"] = self.vertices[self.faces]
        return self._cache["triangles"]

    @property
    def face_normals_raw(self) -> np.ndarray:
        if "normals_raw" not in self._cache:
            t = self.triangles
            self._cache["normals_raw"] = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        return self._cache["normals_raw"]

    @property
    def face_areas(self) -> np.ndarray:
        if "areas" not in self._cache:
            self._cache["areas"] = 0.5 * np.linalg.norm(self.face_normals_raw, axis=1)
        return self._cache["areas"]

    @property
    def face_normals(self) -> np.ndarray:
        """Unit face normals; degenerate faces get (0, 0, 0)."""
        if "normals" not in self._cache:
            n = self.face_normals_raw
            length = np.linalg.norm(n, axis=1, keepdims=True)
            with np.errstate(invalid="ignore", divide="ignore"):
                unit = np.where(length > 1e-20, n / np.maximum(length, 1e-300), 0.0)
            self._cache["normals"] = unit
        return self._cache["normals"]

    @property
    def face_centroids(self) -> np.ndarray:
        if "centroids" not in self._cache:
            self._cache["centroids"] = self.triangles.mean(axis=1)
        return self._cache["centroids"]

    @property
    def bounds(self) -> np.ndarray:
        return np.array([self.vertices.min(axis=0), self.vertices.max(axis=0)])

    @property
    def scale(self) -> float:
        """Bounding box diagonal (mm), the reference length for all tolerances."""
        b = self.bounds
        return float(max(np.linalg.norm(b[1] - b[0]), 1e-9))

    # ------------------------------------------------------------------ topology
    @property
    def welded_faces(self) -> np.ndarray:
        """Faces re-indexed onto welded vertices (duplicates within 1e-6 * diagonal merged)."""
        if "welded" not in self._cache:
            tol = 1e-6 * self.scale
            q = np.round(self.vertices / tol).astype(np.int64)
            _, inverse = np.unique(q, axis=0, return_inverse=True)
            self._cache["welded"] = inverse.reshape(-1)[self.faces]
        return self._cache["welded"]

    @property
    def adjacency(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Face adjacency over shared edges: (pairs (E, 2), shared edge vertex ids (E, 2), edge lengths (E,)).

        Non-manifold edges (more than two faces) connect every pair of their faces.
        """
        if "adjacency" not in self._cache:
            f = self.welded_faces
            m = len(f)
            edges = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
            face_of_edge = np.tile(np.arange(m), 3)
            edges_sorted = np.sort(edges, axis=1)
            order = np.lexsort((edges_sorted[:, 1], edges_sorted[:, 0]))
            es = edges_sorted[order]
            fs = face_of_edge[order]
            # group boundaries of identical edges
            new_group = np.ones(len(es), dtype=bool)
            new_group[1:] = np.any(es[1:] != es[:-1], axis=1)
            group_id = np.cumsum(new_group) - 1
            starts = np.flatnonzero(new_group)
            counts = np.diff(np.append(starts, len(es)))
            pairs = []
            pair_edges = []
            # common case: exactly two faces per edge
            two = counts == 2
            s2 = starts[two]
            pairs.append(np.stack([fs[s2], fs[s2 + 1]], axis=1))
            pair_edges.append(es[s2])
            # non-manifold edges: all pairs
            for s, c in zip(starts[counts > 2], counts[counts > 2]):
                idx = fs[s:s + c]
                for i in range(c):
                    for j in range(i + 1, c):
                        pairs.append(np.array([[idx[i], idx[j]]]))
                        pair_edges.append(es[s][None, :])
            del group_id
            pairs_arr = np.concatenate(pairs) if pairs else np.zeros((0, 2), dtype=np.int64)
            edges_arr = np.concatenate(pair_edges) if pair_edges else np.zeros((0, 2), dtype=np.int64)
            keep = pairs_arr[:, 0] != pairs_arr[:, 1]
            pairs_arr, edges_arr = pairs_arr[keep], edges_arr[keep]
            # edge length from the original (unwelded) positions of the welded ids
            welded_pos = np.zeros((int(f.max()) + 1, 3))
            welded_pos[f.reshape(-1)] = self.vertices[self.faces.reshape(-1)]
            lengths = np.linalg.norm(welded_pos[edges_arr[:, 0]] - welded_pos[edges_arr[:, 1]], axis=1)
            self._cache["adjacency"] = (pairs_arr.astype(np.int64), edges_arr.astype(np.int64), lengths)
        return self._cache["adjacency"]

    def adjacency_matrix(self, mask: np.ndarray | None = None) -> sparse.csr_matrix:
        """Symmetric face adjacency matrix; ``mask`` (per pair) keeps only selected pairs."""
        pairs = self.adjacency[0]
        if mask is not None:
            pairs = pairs[mask]
        m = self.face_count
        data = np.ones(len(pairs) * 2, dtype=np.int8)
        rows = np.concatenate([pairs[:, 0], pairs[:, 1]])
        cols = np.concatenate([pairs[:, 1], pairs[:, 0]])
        return sparse.csr_matrix((data, (rows, cols)), shape=(m, m))

    def shells(self) -> np.ndarray:
        """Connected component (shell) id per face."""
        if "shells" not in self._cache:
            _, comp = csgraph.connected_components(self.adjacency_matrix(), directed=False)
            self._cache["shells"] = comp
        return self._cache["shells"]

    def dihedral(self) -> tuple[np.ndarray, np.ndarray]:
        """Per adjacency pair: angle between the face normals [rad] and a concavity flag."""
        if "dihedral" not in self._cache:
            pairs = self.adjacency[0]
            n = self.face_normals
            c = self.face_centroids
            cosang = np.clip(np.einsum("ij,ij->i", n[pairs[:, 0]], n[pairs[:, 1]]), -1.0, 1.0)
            angle = np.arccos(cosang)
            # concave if the neighbour lies on the positive side of the face plane
            d = np.einsum("ij,ij->i", n[pairs[:, 0]], c[pairs[:, 1]] - c[pairs[:, 0]])
            concave = d > 1e-9 * self.scale
            self._cache["dihedral"] = (angle, concave)
        return self._cache["dihedral"]


def mesh_from_i2(obj: dict) -> Mesh:
    """Build a Mesh from the I2 ``mesh`` object."""
    if not isinstance(obj, dict):
        raise MeshError("mesh must be an object")
    vertices = decode_array(obj.get("vertices"), cols=3, kind="f", name="mesh.vertices")
    faces = decode_array(obj.get("faces"), cols=3, kind="i", name="mesh.faces")
    return Mesh(vertices, faces)


def mesh_to_i2(mesh: Mesh, binary: bool = True) -> dict:
    """Serialize a Mesh as an I2 ``mesh`` object."""
    if binary:
        return {"vertices": encode_array(mesh.vertices, "float32"),
                "faces": encode_array(mesh.faces, "int32"), "units": "mm"}
    return {"vertices": mesh.vertices.tolist(), "faces": mesh.faces.tolist(), "units": "mm"}


def label_components(mesh: Mesh, labels: np.ndarray) -> np.ndarray:
    """Split labels into connected components (faces with equal label sharing an edge)."""
    pairs = mesh.adjacency[0]
    same = labels[pairs[:, 0]] == labels[pairs[:, 1]]
    _, comp = csgraph.connected_components(mesh.adjacency_matrix(same), directed=False)
    return comp


def relabel_consecutive(labels: np.ndarray, keep_zero: bool = True) -> np.ndarray:
    """Map labels to 1..K in order of first appearance; 0 stays 0 when ``keep_zero``."""
    out = np.zeros_like(labels)
    uniq, first = np.unique(labels, return_index=True)
    order = uniq[np.argsort(first)]
    next_id = 1
    for value in order:
        if keep_zero and value == 0:
            continue
        out[labels == value] = next_id
        next_id += 1
    return out


def merge_small_regions(mesh: Mesh, labels: np.ndarray, min_area: float,
                        max_regions: int | None = None, protect: set[int] | None = None) -> np.ndarray:
    """Merge regions smaller than ``min_area`` (and, if needed, the smallest ones until at most
    ``max_regions`` remain) into the neighbour with the longest shared boundary.

    Regions are connected components of equal labels; label 0 is treated like any other region.
    ``protect`` lists region labels that must survive (e.g. the clicked part).
    """
    # Work on connected regions; remember which regions contain protected (input) labels.
    protected_faces = np.isin(labels, list(protect)) if protect else np.zeros(len(labels), bool)
    labels = label_components(mesh, labels) + 1
    pairs, _, lengths = mesh.adjacency
    areas = mesh.face_areas
    frozen: set[int] = set(np.unique(labels[protected_faces]).tolist())
    for _ in range(10000):
        ids, inv = np.unique(labels, return_inverse=True)
        count = len(ids)
        if count <= 1:
            break
        region_area = np.bincount(inv, weights=areas)
        movable = np.array([int(i) not in frozen for i in ids])
        small = (region_area < min_area) & movable
        if not small.any():
            if max_regions is None or count <= max_regions or not movable.any():
                break
            cand = np.flatnonzero(movable)
            small[cand[np.argmin(region_area[cand])]] = True
        la, lb = inv[pairs[:, 0]], inv[pairs[:, 1]]
        diff = la != lb
        border = sparse.coo_matrix((np.concatenate([lengths[diff], lengths[diff]]),
                                    (np.concatenate([la[diff], lb[diff]]),
                                     np.concatenate([lb[diff], la[diff]]))),
                                   shape=(count, count)).tocsr()
        parent = np.arange(count)

        def find(x: int) -> int:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        merged_any = False
        for c in np.flatnonzero(small)[np.argsort(region_area[small])]:
            row = border.getrow(c)
            if row.nnz == 0:
                # isolated shell: cannot merge, keep it as its own part
                frozen.add(int(ids[c]))
                continue
            target = int(row.indices[np.argmax(row.data)])
            rc, rt = find(int(c)), find(target)
            if rc != rt:
                # the root of a frozen region must stay a frozen id
                if int(ids[rc]) in frozen:
                    rc, rt = rt, rc
                parent[rc] = rt
                merged_any = True
        if not merged_any:
            break
        roots = np.array([find(i) for i in range(count)])
        labels = ids[roots][inv]
    return labels
