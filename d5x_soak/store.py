# SPDX-License-Identifier: AGPL-3.0-or-later
"""One truth: protokoll.jsonl (append only). state.json, live.json and heartbeat.json are derived views."""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from datetime import datetime
from pathlib import Path


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()

    def path(self, name) -> Path:
        return self.root / name

    def log(self, typ: str, **kw) -> dict:
        rec = {"zeit": now(), "t": round(time.time(), 2), "typ": typ, **kw}
        with self.lock, open(self.path("protokoll.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    def write(self, name: str, data) -> None:
        tmp = self.path(f"{name}.{threading.get_ident()}.tmp")
        tmp.write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False), encoding="utf-8")
        for k in range(20):                                # Windows: a reader may hold the file for a moment
            try:
                os.replace(tmp, self.path(name))
                return
            except PermissionError:
                time.sleep(0.05)
        tmp.unlink(missing_ok=True)

    def read(self, name, default=None):
        for _ in range(5):
            try:
                return json.loads(self.path(name).read_text(encoding="utf-8"))
            except FileNotFoundError:
                return default
            except (json.JSONDecodeError, PermissionError):
                time.sleep(0.03)
        return default

    def events(self, run: str | None = None) -> list[dict]:
        p = self.path("protokoll.jsonl")
        if not p.exists():
            return []
        out = []
        for ln in p.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(ln))
            except json.JSONDecodeError:                   # half written last line
                continue
        if run == "last":
            run = next((e["run"] for e in reversed(out) if e["typ"] == "start"), None)
        return [e for e in out if run is None or e.get("run") == run]


def stop_reason(cfg: dict, s: dict, root: Path, disk_free_gb: float, mem_free_gb: float, t: float | None = None) -> str | None:
    """Automatic stop criteria (pure function of the state)."""
    c = cfg["stop"]
    t = time.time() if t is None else t
    if cfg.get("mode") != "twin":
        return "Modus ist nicht twin"
    if (Path(root) / "STOP").exists():
        return "Datei STOP gefunden"
    if t >= s["end_t"]:
        return "Zeit abgelaufen"
    rep = [k for k, v in s.get("after_fix", {}).items() if v >= c["same_signature"]]
    if rep:
        return f"Signatur {rep[0]} {c['same_signature']}-mal nach Korrekturversuch"
    last = s.get("last_results", [])[-c["error_window"]:]
    if len(last) >= c["error_window"] and sum(last) / len(last) > c["error_rate"]:
        return f"Fehlerrate {100 * sum(last) / len(last):.0f} % in den letzten {len(last)} Runden"
    inj = s.get("injection") or {}
    if inj and inj.get("rate", 1) < 1:
        return "Fehlerinjektion nicht vollständig erkannt: " + ", ".join(inj.get("missed", []))
    if inj.get("rejected"):
        return "Gute Referenzaufträge abgelehnt: " + ", ".join(inj["rejected"])
    if s.get("regression", {}).get("lost"):
        return "Regressionsfall nicht mehr erkannt: " + ", ".join(s["regression"]["lost"][:3])
    if disk_free_gb < c["disk_free_gb"]:
        return f"freier Speicherplatz {disk_free_gb:.1f} GB"
    if mem_free_gb < c["mem_free_gb"]:
        return f"freier Arbeitsspeicher {mem_free_gb:.1f} GB"
    if s.get("service_failures", 0) >= c["service_failures"]:
        return "Slicer oder Twin fällt wiederholt aus"
    return None


def mem_free_gb() -> float:
    if os.name != "nt":
        return 99.0
    import ctypes

    class M(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in "abcdefg"]
    m = M()
    m.len = ctypes.sizeof(M)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.b / 2 ** 30


def cpu_load(seconds: float = 5.0) -> float:
    """Share of busy CPU time over the next seconds (0..1), 0 where it cannot be read. Checked before a run."""
    if sys.platform != "win32":
        return 0.0
    import ctypes

    def read():
        t = [ctypes.c_ulonglong() for _ in range(3)]
        ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(x) for x in t))
        return t[0].value, t[1].value + t[2].value      # idle, kernel (with idle) + user
    i0, a0 = read()
    time.sleep(seconds)
    i1, a1 = read()
    return 1.0 - (i1 - i0) / max(1, a1 - a0)
