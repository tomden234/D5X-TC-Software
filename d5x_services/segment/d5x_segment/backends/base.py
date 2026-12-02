# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Backend interface shared by ``cgal_sdf`` and ``geosam2``."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..mesh import Mesh


class SegmentationError(Exception):
    """Error with an I2 error code (invalid_request, invalid_mesh, backend_unavailable, internal)."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class BackendResult:
    labels: np.ndarray                 # (M,) int, 0 = not assigned, >0 part ids (any numbering)
    selected: list[int] | None = None  # click mode: label ids that form the clicked part
    timing: dict = field(default_factory=dict)
    device: str = "cpu"
    info: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


class Backend:
    name = "base"
    version = "0"

    def availability(self) -> dict:  # pragma: no cover - interface
        raise NotImplementedError

    def run(self, mesh: Mesh, mode: str, clicks: list[dict], params: dict) -> BackendResult:  # pragma: no cover
        raise NotImplementedError
