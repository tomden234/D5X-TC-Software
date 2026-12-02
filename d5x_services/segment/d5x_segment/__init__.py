# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""D5X segmentation service ("KI-Teileerkennung", work package AP5, interface I2).

    from d5x_segment import segment
    response = segment({"i2_version": "0.1", "mode": "auto", "mesh": {...}})

Backends: ``geosam2`` (GeoSAM2, Apache-2.0, click -> part, CPU or CUDA) and ``cgal_sdf``
(Shape Diameter Function, CPU fallback, no model). See README.md.
"""
__version__ = "0.1.0"

from .schema import I2_VERSION  # noqa: E402
from .api import segment, health  # noqa: E402

__all__ = ["segment", "health", "I2_VERSION", "__version__"]
