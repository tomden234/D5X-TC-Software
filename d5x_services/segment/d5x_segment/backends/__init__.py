# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Backend registry. Backends are created lazily and kept for the lifetime of the process
(the GeoSAM2 model stays loaded between requests)."""
from __future__ import annotations

from .base import Backend, BackendResult, SegmentationError

_INSTANCES: dict[str, Backend] = {}

BACKEND_NAMES = ("cgal_sdf", "geosam2")


def get_backend(name: str) -> Backend:
    if name not in BACKEND_NAMES:
        raise SegmentationError("invalid_request", f"unknown backend {name!r}")
    if name not in _INSTANCES:
        if name == "cgal_sdf":
            from .cgal_sdf import CgalSdfBackend
            _INSTANCES[name] = CgalSdfBackend()
        else:
            from .geosam2 import GeoSam2Backend
            _INSTANCES[name] = GeoSam2Backend()
    return _INSTANCES[name]


def availability() -> dict:
    out = {}
    for name in BACKEND_NAMES:
        try:
            out[name] = get_backend(name).availability()
        except Exception as exc:  # pragma: no cover - defensive
            out[name] = {"available": False, "reason": f"{type(exc).__name__}: {exc}"}
    return out


__all__ = ["Backend", "BackendResult", "SegmentationError", "get_backend", "availability", "BACKEND_NAMES"]
