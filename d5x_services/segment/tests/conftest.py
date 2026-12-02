# D5X: tests of the segmentation service (AP5).
# SPDX-License-Identifier: AGPL-3.0-or-later
import os
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from d5x_segment.mesh import Mesh  # noqa: E402


def box_mesh(size=(1.0, 1.0, 1.0), offset=(0.0, 0.0, 0.0)) -> Mesh:
    sx, sy, sz = size
    v = np.array([[0, 0, 0], [sx, 0, 0], [sx, sy, 0], [0, sy, 0],
                  [0, 0, sz], [sx, 0, sz], [sx, sy, sz], [0, sy, sz]], dtype=float) + np.asarray(offset)
    f = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4],
                  [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    return Mesh(v, f)


@pytest.fixture
def cube():
    return box_mesh((10.0, 10.0, 10.0))


def need(module: str):
    return pytest.importorskip(module)


SLOW = os.environ.get("D5X_RUN_SLOW") == "1"
