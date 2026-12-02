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
    face = int(np.argmax(c[:, 2]))
    res = segment({"i2_version": "0.1", "mesh": mesh_to_i2(m), "mode": "click", "quality": "high",
                   "backend": "geosam2", "clicks": [{"face": face}], "labels_format": "list"}, strict_schema=True)
    assert res["status"] == "ok", res.get("error")
    labels = np.asarray(res["labels"])
    sel = labels == res["selected_segment"]
    pin = (np.hypot(c[:, 0] - 10, c[:, 1] - 10) < 4.2) & (c[:, 2] > 20.0)
    area = m.face_areas
    # most of the pin area selected, almost nothing of the cube
    assert area[sel & pin].sum() > 0.8 * area[pin].sum()
    assert area[sel & ~pin].sum() < 0.1 * area[~pin].sum()
