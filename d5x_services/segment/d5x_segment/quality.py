# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Quality levels (decision G10: selectable in the slicer settings).

``fast``    CPU fallback only (cgal_sdf), a few seconds, thickness-based parts.
``normal``  GeoSAM2 when it is fast enough on this machine (CUDA, or a single click on CPU),
            otherwise cgal_sdf.
``high``    GeoSAM2 whenever installed (also on CPU, slow), with all refinement steps.

Explicit ``backend`` in the request overrides the automatic choice.
"""
from __future__ import annotations

QUALITY_LEVELS = ("fast", "normal", "high")

PARAMS = {
    "fast": {"sdf_rays": 13, "sdf_clusters": 4, "smoothing_lambda": 0.30, "min_part_fraction": 0.02,
             "gs_points_per_side": 16, "gs_postprocess": False, "gs_opposite_seed": False,
             "gs_max_objects": 12},
    "normal": {"sdf_rays": 25, "sdf_clusters": 5, "smoothing_lambda": 0.26, "min_part_fraction": 0.01,
               "gs_points_per_side": 32, "gs_postprocess": True, "gs_opposite_seed": False,
               "gs_max_objects": 24},
    "high": {"sdf_rays": 40, "sdf_clusters": 6, "smoothing_lambda": 0.22, "min_part_fraction": 0.005,
             "gs_points_per_side": 64, "gs_postprocess": True, "gs_opposite_seed": True,
             "gs_max_objects": 48},
}


def resolve(quality: str, backend: str, mode: str, availability: dict) -> tuple[str, dict, list[str]]:
    """Pick the backend and its parameters. Returns (backend name, params, warnings)."""
    warnings: list[str] = []
    params = dict(PARAMS[quality])
    gs = availability.get("geosam2", {})
    gs_ok = bool(gs.get("available"))
    has_cuda = "cuda" in gs.get("devices", [])
    if backend != "auto":
        if backend == "geosam2" and not gs_ok:
            warnings.append("GeoSAM2 nicht installiert, Rückfall auf cgal_sdf: " + str(gs.get("reason", "")))
            return "cgal_sdf", params, warnings
        return backend, params, warnings
    if quality == "fast":
        return "cgal_sdf", params, warnings
    if quality == "normal":
        if gs_ok and (has_cuda or mode == "click"):
            return "geosam2", params, warnings
        if not gs_ok:
            warnings.append("GeoSAM2 nicht installiert, Rückfall auf cgal_sdf")
        return "cgal_sdf", params, warnings
    # high
    if gs_ok:
        if not has_cuda:
            warnings.append("GeoSAM2 läuft ohne CUDA auf der CPU (langsam)")
        return "geosam2", params, warnings
    warnings.append("GeoSAM2 nicht installiert, Rückfall auf cgal_sdf")
    return "cgal_sdf", params, warnings
