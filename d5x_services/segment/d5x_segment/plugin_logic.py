# D5X: slicer plugin "Teile erkennen" (AP5) - logic without GUI, unit tested.
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Everything the plugin does that does not need OrcaSlicer: managing the part list (G2/G3),
mapping parts to tools T0..T7, computing the per-triangle paint states for the C++ hook,
building I2 requests and talking to the service process.

Paint states follow OrcaSlicer's ``EnforcerBlockerType``: 0 = not painted (the volume's own
filament), 1 = Extruder1 = T0, ..., 8 = Extruder8 = T7.
"""
from __future__ import annotations

import base64
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .i4 import MAX_TOOLS, object_entry

I2_VERSION = "0.1"
QUALITIES = ("fast", "normal", "high")
DEFAULT_CONFIG = {"quality": "normal", "device": "auto", "backend": "auto", "max_parts": 12,
                  "prepare_on_open": True}
NAME_MAX = 64


class PluginError(Exception):
    pass


# ---------------------------------------------------------------------------- config (G10)
def effective_config(stored_json: str | None) -> dict:
    """Merge the capability config stored by OrcaSlicer (JSON string) with the defaults and
    sanitise it. Unknown keys are dropped, invalid values fall back to the default."""
    cfg = dict(DEFAULT_CONFIG)
    try:
        stored = json.loads(stored_json) if stored_json else {}
    except (TypeError, ValueError):
        stored = {}
    if not isinstance(stored, dict):
        stored = {}
    if stored.get("quality") in QUALITIES:
        cfg["quality"] = stored["quality"]
    if stored.get("device") in ("auto", "cpu", "cuda"):
        cfg["device"] = stored["device"]
    if stored.get("backend") in ("auto", "cgal_sdf", "geosam2"):
        cfg["backend"] = stored["backend"]
    mp = stored.get("max_parts")
    if isinstance(mp, int) and 1 <= mp <= 64:
        cfg["max_parts"] = mp
    if isinstance(stored.get("prepare_on_open"), bool):
        cfg["prepare_on_open"] = stored["prepare_on_open"]
    return cfg


# ---------------------------------------------------------------------------- requests
def encode_mesh(vertices: np.ndarray, faces: np.ndarray) -> dict:
    v = np.ascontiguousarray(vertices, dtype="<f4")
    f = np.ascontiguousarray(faces, dtype="<i4")
    return {"vertices": {"dtype": "float32", "shape": list(v.shape), "data_b64": base64.b64encode(v.tobytes()).decode()},
            "faces": {"dtype": "int32", "shape": list(f.shape), "data_b64": base64.b64encode(f.tobytes()).decode()},
            "units": "mm"}


def encode_int32(arr: np.ndarray) -> str:
    """Base64 of a little-endian int32 array (part ids per triangle for the plugin page)."""
    return base64.b64encode(np.ascontiguousarray(arr, dtype="<i4").tobytes()).decode()


def build_request(mesh: dict, mode: str, cfg: dict, clicks: list[dict] | None = None,
                  request_id: str | None = None) -> dict:
    if mode not in ("click", "auto"):
        raise PluginError("mode must be click or auto")
    req = {"i2_version": I2_VERSION, "mesh": mesh, "mode": mode, "quality": cfg["quality"],
           "backend": cfg["backend"], "device": cfg["device"], "max_parts": int(cfg["max_parts"]),
           "labels_format": "binary"}
    if mode == "click":
        if not clicks:
            raise PluginError("a click is needed")
        req["clicks"] = [{"face": int(c["face"]), **({"point": [float(x) for x in c["point"]]} if c.get("point") else {}),
                          "positive": bool(c.get("positive", True))} for c in clicks]
    if request_id:
        req["request_id"] = request_id
    return req


def decode_labels(resp: dict) -> np.ndarray:
    lab = resp["labels"]
    if isinstance(lab, dict):
        dt = {"int32": "<i4", "int64": "<i8", "uint32": "<u4"}[lab["dtype"]]
        return np.frombuffer(base64.b64decode(lab["data_b64"]), dtype=dt).astype(np.int64)
    return np.asarray(lab, dtype=np.int64)


# ---------------------------------------------------------------------------- part list
@dataclass
class Part:
    id: int
    name: str
    name_source: str = "numbered"     # geometry | numbered | user
    tool: int | None = None           # 0..7 = T0..T7, None = keep the volume's filament
    source: dict = field(default_factory=dict)


class PartList:
    """Parts of ONE model volume: a part id per triangle plus names and tools."""

    def __init__(self, face_count: int):
        if face_count <= 0:
            raise PluginError("empty mesh")
        self.face_count = int(face_count)
        self.assign = np.zeros(self.face_count, dtype=np.int64)
        self.parts: dict[int, Part] = {}
        self._next_id = 1

    # -- results from the service
    def set_suggestions(self, resp: dict) -> list[Part]:
        """'Teile vorschlagen' (auto mode): replace everything by the suggested parts."""
        self._check(resp)
        labels = decode_labels(resp)
        self.assign = np.zeros(self.face_count, dtype=np.int64)
        self.parts.clear()
        self._next_id = 1
        out = []
        for seg in resp["segments"]:
            p = self._new_part(seg["name"], seg.get("name_source", "numbered"),
                               {"backend": resp.get("backend"), "mode": "auto", "quality": resp.get("quality")})
            self.assign[labels == seg["id"]] = p.id
            out.append(p)
        return out

    def add_click_result(self, resp: dict) -> Part | None:
        """'Klick aufs Teil': the selected segment becomes a new part (taken away from others)."""
        self._check(resp)
        sel = resp.get("selected_segment")
        if not sel:
            return None
        labels = decode_labels(resp)
        faces = labels == sel
        if not faces.any():
            return None
        seg = next((s for s in resp["segments"] if s["id"] == sel), {"name": None, "name_source": "numbered"})
        p = self._new_part(seg.get("name"), seg.get("name_source", "numbered"),
                           {"backend": resp.get("backend"), "mode": "click", "quality": resp.get("quality")})
        self.assign[faces] = p.id
        self._drop_empty()
        return p

    def _check(self, resp: dict) -> None:
        if resp.get("status") != "ok":
            err = resp.get("error", {})
            raise PluginError(f"{err.get('code', 'error')}: {err.get('message', '')}")
        if int(resp.get("face_count", -1)) != self.face_count:
            raise PluginError("result belongs to another mesh (face count differs)")

    def _new_part(self, name: str | None, source_kind: str, source: dict) -> Part:
        pid = self._next_id
        self._next_id += 1
        if not name or name.startswith("Teil "):
            name, source_kind = f"Teil {pid}", "numbered"
        p = Part(pid, self._unique(name), source_kind, None, source)
        self.parts[pid] = p
        return p

    def _unique(self, name: str, exclude: int | None = None) -> str:
        taken = {p.name for p in self.parts.values() if p.id != exclude}
        if name not in taken:
            return name
        i = 2
        while f"{name} ({i})" in taken:
            i += 1
        return f"{name} ({i})"

    def _drop_empty(self) -> None:
        used = set(np.unique(self.assign).tolist())
        for pid in [p for p in self.parts if p not in used]:
            del self.parts[pid]

    # -- user edits (G3)
    def rename(self, pid: int, name: str) -> Part:
        p = self._get(pid)
        name = " ".join(str(name).split())
        if not name:
            raise PluginError("Name darf nicht leer sein")
        if len(name) > NAME_MAX:
            raise PluginError(f"Name zu lang (max. {NAME_MAX} Zeichen)")
        p.name = self._unique(name, exclude=pid)
        p.name_source = "user"
        return p

    def set_tool(self, pid: int, tool: int | None) -> Part:
        p = self._get(pid)
        if tool is not None and not (isinstance(tool, int) and 0 <= tool < MAX_TOOLS):
            raise PluginError(f"Werkzeug muss T0..T{MAX_TOOLS - 1} sein")
        p.tool = tool
        return p

    def merge(self, keep: int, other: int) -> Part:
        a, b = self._get(keep), self._get(other)
        if a.id == b.id:
            return a
        self.assign[self.assign == b.id] = a.id
        del self.parts[b.id]
        return a

    def remove(self, pid: int) -> None:
        self._get(pid)
        self.assign[self.assign == pid] = 0
        del self.parts[pid]

    def _get(self, pid: int) -> Part:
        if pid not in self.parts:
            raise PluginError(f"unbekanntes Teil {pid}")
        return self.parts[pid]

    def auto_tools(self, first_tool: int = 0, tools: int = MAX_TOOLS) -> None:
        """Give every part without tool its own tool, largest part first (wraps after T7)."""
        sizes = np.bincount(self.assign, minlength=max(self.parts, default=0) + 1)
        order = sorted(self.parts.values(), key=lambda p: -sizes[p.id])
        t = first_tool
        for p in order:
            if p.tool is None:
                p.tool = t % tools
                t += 1

    # -- output
    def facet_states(self) -> np.ndarray:
        """Per-triangle EnforcerBlockerType for the C++ hook (0 = keep, t+1 = tool Tt)."""
        lut = np.zeros(max(self.parts, default=0) + 1, dtype=np.int64)
        for p in self.parts.values():
            lut[p.id] = 0 if p.tool is None else p.tool + 1
        return lut[self.assign]

    def used_tools(self) -> list[int]:
        return sorted({p.tool for p in self.parts.values() if p.tool is not None})

    def summary(self) -> list[dict]:
        counts = np.bincount(self.assign, minlength=max(self.parts, default=0) + 1)
        return [{"id": p.id, "name": p.name, "name_source": p.name_source, "tool": p.tool,
                 "face_count": int(counts[p.id])} for p in sorted(self.parts.values(), key=lambda p: p.id)]

    def i4_entry(self, object_index: int, object_name: str, volume_index: int, volume_name: str,
                 mesh_sha1: str | None = None) -> dict:
        parts = [{"id": p.id, "name": p.name, "name_source": p.name_source, "tool": p.tool}
                 for p in self.parts.values()]
        return object_entry(object_index, object_name, volume_index, volume_name, self.assign, parts,
                            mesh_sha1=mesh_sha1)


# ---------------------------------------------------------------------------- service process
class ServiceClient:
    """HTTP client for the local I2 service."""

    def __init__(self, port: int, token: str | None, timeout: float = 1800.0):
        self.base = f"http://127.0.0.1:{int(port)}"
        self.token = token
        self.timeout = timeout

    def _call(self, method: str, path: str, body: dict | None = None, timeout: float | None = None) -> dict:
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("X-D5X-Token", self.token)
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                return json.loads(exc.read().decode("utf-8"))
            except Exception:  # noqa: BLE001
                raise PluginError(f"HTTP {exc.code}") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise PluginError(f"Dienst nicht erreichbar: {exc}") from exc

    def health(self) -> dict:
        return self._call("GET", "/health", timeout=5)

    def backends(self) -> dict:
        return self._call("GET", "/backends", timeout=60)

    def segment(self, req: dict) -> dict:
        return self._call("POST", "/segment", req)

    def prepare(self, req: dict) -> dict:
        return self._call("POST", "/prepare", req)

    def shutdown(self) -> None:
        try:
            self._call("POST", "/shutdown", {}, timeout=5)
        except PluginError:
            pass


class ServiceProcess:
    """Starts ``python -m d5x_segment serve`` as a child process of the slicer (G4: no extra
    program for the user; the process ends with the plugin window or the slicer)."""

    def __init__(self, python: str, extra_paths: list[str], env_dir: str | None = None,
                 preload: str = "none"):
        self.python = python
        self.extra_paths = [p for p in extra_paths if p]
        self.env_dir = env_dir
        self.preload = preload
        self.proc: subprocess.Popen | None = None
        self.client: ServiceClient | None = None
        self.log: list[str] = []

    def command(self, token: str) -> list[str]:
        return [self.python, "-m", "d5x_segment", "serve", "--port", "0", "--token", token,
                "--preload", self.preload]

    def environment(self) -> dict:
        env = dict(os.environ)
        paths = list(self.extra_paths)
        if self.env_dir:
            paths.insert(0, self.env_dir)
        env["PYTHONPATH"] = os.pathsep.join(paths + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONUNBUFFERED"] = "1"
        env.pop("PYTHONHOME", None)
        return env

    def start(self, timeout: float = 60.0) -> ServiceClient:
        if self.proc and self.proc.poll() is None and self.client:
            return self.client
        token = secrets.token_urlsafe(24)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        self.proc = subprocess.Popen(self.command(token), env=self.environment(), stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                     creationflags=flags)
        port_box: dict = {}
        ready = threading.Event()

        def reader():
            assert self.proc and self.proc.stdout
            for line in self.proc.stdout:
                line = line.rstrip()
                self.log.append(line)
                del self.log[:-200]
                if line.startswith("D5X_SEGMENT_READY port="):
                    port_box["port"] = int(line.split("=", 1)[1])
                    ready.set()
            ready.set()

        threading.Thread(target=reader, daemon=True).start()
        if not ready.wait(timeout) or "port" not in port_box:
            self.stop()
            raise PluginError("Segmentierungsdienst startet nicht:\n" + "\n".join(self.log[-15:]))
        self.client = ServiceClient(port_box["port"], token)
        return self.client

    def stop(self) -> None:
        if self.client:
            self.client.shutdown()
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None
        self.client = None


def mesh_sha1(vertices: np.ndarray, faces: np.ndarray) -> str:
    import hashlib
    h = hashlib.sha1()
    h.update(np.ascontiguousarray(vertices, dtype="<f4").tobytes())
    h.update(np.ascontiguousarray(faces, dtype="<i4").tobytes())
    return h.hexdigest()


def sidecar_path(storage_dir: str, project_path: str, object_name: str) -> Path:
    """Where the plugin keeps part names until I4 is built into the 3MF writer (C++)."""
    import hashlib
    key = hashlib.sha1(f"{project_path}|{object_name}".encode("utf-8")).hexdigest()[:16]
    return Path(storage_dir) / "parts" / f"{key}.json"


def now_ms() -> int:
    return int(time.time() * 1000)
