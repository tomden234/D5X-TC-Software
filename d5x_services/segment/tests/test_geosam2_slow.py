# D5X: GeoSAM2 end-to-end test (AP5). Slow on CPU (minutes) -> only with D5X_RUN_SLOW=1.
# SPDX-License-Identifier: AGPL-3.0-or-later
import numpy as np
import pytest

from conftest import SLOW, need
from d5x_segment import segment
from d5x_segment.backends import get_backend
from d5x_segment.mesh import mesh_to_i2

pytestmark = pytest.mark.skipif(not SLOW, reason="set D5X_RUN_SLOW=1 (GeoSAM2 on CPU takes minutes)")


def test_click_on_pin_selects_pin():
    need("manifold3d")
    if not get_backend("geosam2").availability()["available"]:
        pytest.skip("GeoSAM2 not installed")
    from d5x_segment import testmodels
    m = testmodels.cube_cylinder()
    c = m.face_centroids
    area = m.face_areas
    pin = (np.hypot(c[:, 0] - 10, c[:, 1] - 10) < 4.2) & (c[:, 2] > 20.0)
    # a click on the side of the pin / on a side of the cube (a click on the flat top cap of the
    # pin selects only that cap - SAM's finer granularity, measured 2026-12-02)
    pin_side = int(np.flatnonzero(pin & (np.abs(c[:, 2] - 35) < 6))[0])
    cube_side = int(np.flatnonzero((c[:, 2] < 19) & (np.abs(m.face_normals[:, 1] + 1) < 1e-6))[0])
    for face, want in ((pin_side, pin), (cube_side, ~pin)):
        res = segment({"i2_version": "0.1", "mesh": mesh_to_i2(m), "mode": "click", "quality": "high",
                       "backend": "geosam2", "clicks": [{"face": face}], "labels_format": "list"},
                      strict_schema=True)
        assert res["status"] == "ok", res.get("error")
        sel = np.asarray(res["labels"]) == res["selected_segment"]
        assert area[sel & want].sum() > 0.8 * area[want].sum()
        assert area[sel & ~want].sum() < 0.1 * area[~want].sum()
