# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Main backend ``geosam2``: promptable 3D part segmentation with GeoSAM2.

GeoSAM2 (VAST-AI-Research, Apache-2.0, CVPR 2026; contains Meta's SAM2, Apache-2.0, see the
NOTICE file of GeoSAM2) is used unmodified from its repository checkout; this adapter replaces
the Linux/Blender parts of the reference pipeline:

* rendering: ``render.py`` (Embree ray casting) instead of Blender, frames are handed to the
  video predictor in memory (no EXR/WebP files);
* lifting 2D masks to faces: exact face-id voting from the ray caster instead of GeoSAM2's
  point re-projection (which needs a JIT-compiled C++ extension);
* post-processing: vectorised region cleanup (``mesh.merge_small_regions``).

Devices: CUDA (NVIDIA, e.g. Tom's RTX 4070 Mobile) with bf16 autocast as in GeoSAM2's
``init_env``, otherwise CPU (float32, optional bf16 autocast).
"""
from __future__ import annotations

import contextlib
import importlib.util
import sys
import threading
import time
import types
from collections import OrderedDict

import numpy as np

from .. import config
from ..mesh import Mesh, label_components, merge_small_regions, relabel_consecutive
from ..raycast import have_embree
from ..render import Views, render_views
from .base import Backend, BackendResult, SegmentationError

NAME = "geosam2"
VERSION = f"GeoSAM2 {config.GEOSAM2_COMMIT[:9]} + D5X adapter 0.1"
_CFG = "configs/geosam2.yaml"


class GeoSam2Backend(Backend):
    name = NAME
    version = VERSION

    def __init__(self) -> None:
        self._avail: dict | None = None
        self._lock = threading.Lock()
        self._torch = None
        self._predictors: dict[str, object] = {}
        self._image_models: dict[str, object] = {}
        self._views: OrderedDict[str, Views] = OrderedDict()
        self._frames: OrderedDict[str, tuple] = OrderedDict()
        self._features: OrderedDict[tuple, dict] = OrderedDict()
        self._current_key: str | None = None
        self.load_seconds: dict[str, float] = {}

    # ------------------------------------------------------------------ availability
    def availability(self) -> dict:
        if self._avail is not None:
            out = dict(self._avail)
            out["loaded_devices"] = sorted(self._predictors)
            return out
        repo = config.geosam2_repo()
        ckpt = config.geosam2_checkpoint()
        missing = [m for m in ("torch", "torchvision", "hydra", "omegaconf", "iopath", "cv2", "PIL")
                   if importlib.util.find_spec(m) is None]
        reason = []
        if missing:
            reason.append("missing Python packages: " + ", ".join(missing))
        if repo is None:
            reason.append("GeoSAM2 code not found (D5X_GEOSAM2_REPO)")
        if ckpt is None:
            reason.append("GeoSAM2 weights not found (D5X_GEOSAM2_CKPT)")
        if not have_embree():
            reason.append("embreex missing (renderer)")
        devices: list[str] = []
        torch_version = None
        if "torch" not in missing:
            import torch
            torch_version = torch.__version__
            devices.append("cpu")
            if torch.cuda.is_available():
                devices.append("cuda")
        self._avail = {"available": not reason, "reason": "; ".join(reason), "devices": devices,
                       "torch": torch_version, "repo": str(repo) if repo else None,
                       "checkpoint": str(ckpt) if ckpt else None, "implementation": "pytorch"}
        return self.availability()

    # ------------------------------------------------------------------ model loading
    def _import(self):
        if self._torch is None:
            repo = str(config.geosam2_repo())
            if repo not in sys.path:
                sys.path.insert(0, repo)
            import torch
            import sam2  # noqa: F401  (initialises the Hydra config module)
            import sam2.sam2_video_predictor_geosam2 as svp
            svp.load_video_frame_geosam2 = self._load_frames  # in-memory frames instead of files
            self._torch = torch
        return self._torch

    def _device(self, requested: str) -> str:
        avail = self.availability()
        if requested == "cuda" and "cuda" not in avail["devices"]:
            raise SegmentationError("backend_unavailable", "CUDA requested but not available")
        if requested in ("cpu", "cuda"):
            return requested
        return "cuda" if "cuda" in avail["devices"] else "cpu"

    def _predictor(self, device: str):
        if device not in self._predictors:
            torch = self._import()
            from sam2.build_sam import build_sam2_video_predictor_geosam2
            t0 = time.perf_counter()
            pred = build_sam2_video_predictor_geosam2(_CFG, str(config.geosam2_checkpoint()), device=device)
            pred._get_image_feature = types.MethodType(_cached_get_image_feature(self), pred)
            # The predictor stores the mask memory in bfloat16 (made for CUDA autocast). Without
            # autocast (CPU, float32) the memory attention would mix dtypes: cast its inputs back.
            pred.memory_attention.register_forward_pre_hook(_float32_inputs_hook(torch), with_kwargs=True)
            self._predictors[device] = pred
            self.load_seconds[f"video_{device}"] = time.perf_counter() - t0
            del torch
        return self._predictors[device]

    def _image_model(self, device: str):
        if device not in self._image_models:
            self._import()
            from sam2.build_sam import build_sam2
            t0 = time.perf_counter()
            self._image_models[device] = build_sam2(_CFG, str(config.geosam2_checkpoint()), device=device,
                                                    apply_postprocessing=False)
            self.load_seconds[f"image_{device}"] = time.perf_counter() - t0
        return self._image_models[device]

    def preload(self, device: str = "auto", auto_mode: bool = False) -> dict:
        """Load the model(s) ahead of the first request (the plugin calls this in the background)."""
        dev = self._device(device)
        self._predictor(dev)
        if auto_mode:
            self._image_model(dev)
        return dict(self.load_seconds)

    # ------------------------------------------------------------------ frames
    def _get_views(self, mesh: Mesh, timing: dict) -> Views:
        if mesh.key in self._views:
            self._views.move_to_end(mesh.key)
            timing["render"] = 0.0
            return self._views[mesh.key]
        t0 = time.perf_counter()
        views = render_views(mesh, resolution=1024)
        timing["render"] = time.perf_counter() - t0
        self._views[mesh.key] = views
        while len(self._views) > 2:
            old, _ = self._views.popitem(last=False)
            self._frames.pop(old, None)
            for k in [k for k in self._features if k[0] == old]:
                self._features.pop(k)
        return views

    def _load_frames(self, video_path, image_size, offload_video_to_cpu, img_mean=(0.485, 0.456, 0.406),
                     img_std=(0.229, 0.224, 0.225), async_loading_frames=False, compute_device=None,
                     video_id_list=None):
        """Replacement for sam2.utils.misc.load_video_frame_geosam2 (same return values)."""
        torch = self._torch
        key = str(video_path)
        views = self._views[key]
        if key not in self._frames:
            rgb = torch.from_numpy(views.normal_rgb).permute(0, 3, 1, 2).float() / 255.0
            if rgb.shape[-1] != image_size:
                rgb = torch.nn.functional.interpolate(rgb, size=(image_size, image_size), mode="bilinear",
                                                      align_corners=False)
            mean = torch.tensor(img_mean, dtype=torch.float32)[None, :, None, None]
            std = torch.tensor(img_std, dtype=torch.float32)[None, :, None, None]
            images = (rgb - mean) / std
            pos = torch.from_numpy(views.pos).permute(0, 3, 1, 2).contiguous().float()
            self._frames[key] = (images, pos)
        images, pos = self._frames[key]
        idx = list(video_id_list) if video_id_list is not None else list(range(images.shape[0]))
        images, pos = images[idx], pos[idx]
        if not offload_video_to_cpu and compute_device is not None:
            images = images.to(compute_device)
            pos = pos.to(compute_device)
        # GeoSAM2 feeds the normal map both as "image" and as "norm_map"
        return images, pos, images, views.resolution, views.resolution

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _click_point(mesh: Mesh, click: dict) -> np.ndarray:
        if click.get("point") is not None:
            return np.asarray(click["point"], dtype=np.float64)
        return mesh.face_centroids[int(click["face"])]

    def _visible(self, views: Views, view: int, face: int, p_norm: np.ndarray, mesh: Mesh) -> tuple[bool, float, float, float]:
        u, v, z = views.project(p_norm, view)
        res = views.resolution
        if not (0 <= u < res and 0 <= v < res) or z <= 0:
            return False, u, v, 0.0
        fid = int(views.face_id[view, int(v), int(u)])
        depth = float(views.depth[view, int(v), int(u)])
        ok = fid == face or abs(depth - z) < 4e-3
        n = mesh.face_normals[face]
        to_cam = views.c2w[view][:3, 3] - p_norm
        facing = abs(float(n @ to_cam) / max(np.linalg.norm(to_cam), 1e-12))
        margin = min(u, v, res - u, res - v) / res
        return ok, u, v, facing * min(1.0, margin * 10)

    def _best_view(self, views: Views, mesh: Mesh, click: dict) -> tuple[int, bool]:
        p = views.to_normalized(self._click_point(mesh, click))
        scores = []
        for view in range(len(views.c2w)):
            ok, _, _, score = self._visible(views, view, int(click["face"]), p, mesh)
            scores.append((ok, score, view))
        visible = [s for s in scores if s[0]]
        if visible:
            return max(visible, key=lambda s: s[1])[2], True
        return max(scores, key=lambda s: s[1])[2], False

    @staticmethod
    def _vote(mesh: Mesh, views: Views, label_maps: dict[int, np.ndarray], n_labels: int) -> np.ndarray:
        """(M, n_labels + 1) pixel votes per face and label (column 0 = background)."""
        m = mesh.face_count
        votes = np.zeros((m, n_labels + 1), dtype=np.int64)
        for v, lab in label_maps.items():
            fid = views.face_id[v]
            vis = fid >= 0
            idx = fid[vis].astype(np.int64) * (n_labels + 1) + lab[vis].astype(np.int64)
            votes += np.bincount(idx, minlength=m * (n_labels + 1)).reshape(m, n_labels + 1)
        return votes

    @staticmethod
    def _fill_unseen(mesh: Mesh, labels: np.ndarray, known: np.ndarray) -> np.ndarray:
        """Give faces without votes the most frequent label of their known neighbours."""
        pairs = mesh.adjacency[0]
        labels = labels.copy()
        known = known.copy()
        for _ in range(200):
            if known.all():
                break
            a, b = pairs[:, 0], pairs[:, 1]
            src = np.concatenate([a, b])
            dst = np.concatenate([b, a])
            sel = known[src] & ~known[dst]
            if not sel.any():
                break
            # majority by sorting (dst, label) pairs
            d, l = dst[sel], labels[src[sel]]
            order = np.lexsort((l, d))
            d, l = d[order], l[order]
            key_change = np.r_[True, (d[1:] != d[:-1]) | (l[1:] != l[:-1])]
            starts = np.flatnonzero(key_change)
            counts = np.diff(np.r_[starts, len(d)])
            dd, ll = d[starts], l[starts]
            best = {}
            for face, lab, cnt in zip(dd.tolist(), ll.tolist(), counts.tolist()):
                if cnt > best.get(face, (0, 0))[0]:
                    best[face] = (cnt, lab)
            faces = np.fromiter(best.keys(), dtype=np.int64)
            labels[faces] = np.fromiter((v[1] for v in best.values()), dtype=labels.dtype)
            known[faces] = True
        return labels

    @staticmethod
    def _grid_mask(alpha: np.ndarray, per_side: int) -> np.ndarray:
        """Sparse prompt-point mask: about per_side^2 foreground pixels on a regular grid."""
        ys, xs = np.nonzero(alpha)
        if len(ys) == 0:
            return alpha
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        step = max(1, int(max(y1 - y0, x1 - x0) / per_side))
        grid = np.zeros_like(alpha)
        grid[y0 + step // 2:y1:step, x0 + step // 2:x1:step] = True
        out = grid & alpha
        return out if out.any() else alpha

    def _autocast(self, device: str, params: dict):
        torch = self._torch
        if device == "cuda":
            return torch.autocast("cuda", dtype=torch.bfloat16)
        if params.get("gs_cpu_bf16"):
            return torch.autocast("cpu", dtype=torch.bfloat16)
        return contextlib.nullcontext()

    # ------------------------------------------------------------------ run
    def run(self, mesh: Mesh, mode: str, clicks: list[dict], params: dict) -> BackendResult:
        avail = self.availability()
        if not avail["available"]:
            raise SegmentationError("backend_unavailable", "geosam2: " + avail["reason"])
        timing: dict = {}
        with self._lock:
            device = self._device(params.get("device", "auto"))
            t0 = time.perf_counter()
            predictor = self._predictor(device)
            if mode == "auto":
                self._image_model(device)
            timing["model_load"] = time.perf_counter() - t0
            views = self._get_views(mesh, timing)
            torch = self._torch
            if device == "cpu":
                torch.set_num_threads(max(1, torch.get_num_threads()))
            with torch.inference_mode(), self._autocast(device, params):
                if mode == "click":
                    labels, selected, warns = self._run_click(mesh, views, predictor, clicks, params, timing)
                else:
                    labels, warns = self._run_auto(mesh, views, predictor, device, params, timing)
                    selected = None
        info = {"views": len(views.c2w), "resolution": views.resolution,
                "torch_threads": int(self._torch.get_num_threads()),
                "cpu_bf16": bool(params.get("gs_cpu_bf16")) and device == "cpu"}
        return BackendResult(labels=labels, selected=selected, timing=timing, device=device, info=info,
                             warnings=warns)

    def prepare(self, mesh: Mesh, params: dict) -> dict:
        """Render the views and compute the image features of all 12 views ahead of the first click
        (the slicer starts this as soon as an object is chosen; on CPU it is the slow part)."""
        avail = self.availability()
        if not avail["available"]:
            raise SegmentationError("backend_unavailable", "geosam2: " + avail["reason"])
        timing: dict = {}
        with self._lock:
            device = self._device(params.get("device", "auto"))
            t0 = time.perf_counter()
            predictor = self._predictor(device)
            timing["model_load"] = time.perf_counter() - t0
            self._get_views(mesh, timing)
            torch = self._torch
            t1 = time.perf_counter()
            with torch.inference_mode(), self._autocast(device, params):
                state = self._init_state(predictor, mesh, timing)
                for f in range(12):
                    predictor._get_image_feature(state, f, 1)
            timing["features"] = time.perf_counter() - t1
        return {"device": device, "timing": timing}

    def _init_state(self, predictor, mesh: Mesh, timing: dict):
        t0 = time.perf_counter()
        self._current_key = mesh.key
        state = predictor.init_state(video_path=mesh.key, video_id_list=list(range(12)))
        timing["init_state"] = timing.get("init_state", 0.0) + time.perf_counter() - t0
        return state

    def _run_click(self, mesh: Mesh, views: Views, predictor, clicks: list[dict], params: dict, timing: dict):
        warns: list[str] = []
        positive = [c for c in clicks if c.get("positive", True)]
        if not positive:
            raise SegmentationError("invalid_request", "click mode needs at least one positive click")
        view, seen = self._best_view(views, mesh, positive[0])
        if not seen:
            warns.append("Klickpunkt in keiner der 12 Ansichten sichtbar (verdeckt); Ergebnis unsicher")
        pts, lbl = [], []
        for c in clicks:
            p = views.to_normalized(self._click_point(mesh, c))
            ok, u, v, _ = self._visible(views, view, int(c["face"]), p, mesh)
            if ok or c is positive[0]:
                pts.append([u, v])
                lbl.append(1 if c.get("positive", True) else 0)
            else:
                warns.append(f"Klick auf Dreieck {c['face']} in Ansicht {view} nicht sichtbar, ignoriert")
        state = self._init_state(predictor, mesh, timing)
        t0 = time.perf_counter()
        predictor.add_new_points_or_box(state, frame_idx=view, obj_id=1,
                                        points=np.asarray(pts, dtype=np.float32),
                                        labels=np.asarray(lbl, dtype=np.int32))
        masks: dict[int, np.ndarray] = {}
        for fidx, _obj_ids, logits in predictor.propagate_in_video_v2(state, start_frame_idx=view):
            masks[int(fidx)] = (logits[0, 0] > 0.0).float().cpu().numpy().astype(np.uint8)
        timing["propagate"] = time.perf_counter() - t0
        t1 = time.perf_counter()
        votes = self._vote(mesh, views, masks, 1)
        total = votes.sum(axis=1)
        known = total > 0
        part = np.zeros(mesh.face_count, dtype=np.int64)
        part[known] = (votes[known, 1] * 2 > total[known]).astype(np.int64)
        part = self._fill_unseen(mesh, part, known)
        if params.get("gs_postprocess", True):
            part = _clean_binary(mesh, part, positive[0]["face"], float(params.get("min_part_fraction", 0.01)))
        if part[positive[0]["face"]] == 0:
            warns.append("Das Modell hat das angeklickte Dreieck nicht ins Teil übernommen")
        timing["lift"] = time.perf_counter() - t1
        return part, ([1] if part.any() else []), warns

    def _run_auto(self, mesh: Mesh, views: Views, predictor, device: str, params: dict, timing: dict):
        warns: list[str] = []
        torch = self._torch
        from sam2.automatic_mask_generator_geosam2 import SAM2AutomaticMaskGenerator
        gen = SAM2AutomaticMaskGenerator(model=self._image_model(device), points_per_batch=64,
                                         pred_iou_thresh=0.7, stability_score_thresh=0.7,
                                         stability_score_offset=0.7, crop_n_layers=0, box_nms_thresh=0.7,
                                         crop_n_points_downscale_factor=2, min_mask_region_area=25.0,
                                         use_m2m=True)
        seeds = [0, 6] if params.get("gs_opposite_seed") else [0]
        per_side = int(params.get("gs_points_per_side", 32))
        max_obj = int(params.get("gs_max_objects", 24))
        res = views.resolution
        best_logit = {v: np.full((res, res), 0.0, dtype=np.float32) for v in range(12)}
        best_obj = {v: np.zeros((res, res), dtype=np.int32) for v in range(12)}
        next_id = 1
        timing["auto_masks"] = 0.0
        timing["propagate"] = 0.0
        for sv in seeds:
            t0 = time.perf_counter()
            np.random.seed(3)
            free = views.alpha[sv] & (best_obj[sv] == 0)
            if free.sum() < 0.02 * views.alpha[sv].sum():
                continue
            anns = gen.generate(views.shading_rgb(sv), torch.from_numpy(views.pos[sv]).permute(2, 0, 1).float(),
                                views.normal_rgb[sv], self._grid_mask(free, per_side))
            anns = sorted(anns, key=lambda a: a["area"], reverse=True)[:max_obj]
            timing["auto_masks"] += time.perf_counter() - t0
            if not anns:
                continue
            t1 = time.perf_counter()
            state = self._init_state(predictor, mesh, timing)
            ids = []
            for a in anns:
                predictor.add_new_points_or_box(state, frame_idx=sv, obj_id=next_id,
                                                points=np.asarray(a["point_coords"], dtype=np.float32),
                                                labels=np.ones(len(a["point_coords"]), dtype=np.int32))
                ids.append(next_id)
                next_id += 1
            for fidx, obj_ids, logits in predictor.propagate_in_video_v2(state, start_frame_idx=sv):
                lg = logits[:, 0].float().cpu().numpy()            # (O, H, W)
                arg = lg.argmax(axis=0)
                mx = lg.max(axis=0)
                upd = mx > best_logit[int(fidx)]
                best_logit[int(fidx)][upd] = mx[upd]
                best_obj[int(fidx)][upd] = np.asarray(obj_ids, dtype=np.int32)[arg[upd]]
            timing["propagate"] += time.perf_counter() - t1
        if next_id == 1:
            warns.append("GeoSAM2 hat keine Teile gefunden")
            return np.ones(mesh.face_count, dtype=np.int64), warns
        t2 = time.perf_counter()
        votes = self._vote(mesh, views, best_obj, next_id - 1)
        fg = votes[:, 1:]
        known = fg.sum(axis=1) > 0
        labels = np.zeros(mesh.face_count, dtype=np.int64)
        labels[known] = fg[known].argmax(axis=1) + 1
        labels = self._fill_unseen(mesh, labels, known)
        labels = label_components(mesh, labels) + 1
        if params.get("gs_postprocess", True):
            labels = merge_small_regions(mesh, labels, float(params.get("min_part_fraction", 0.01))
                                         * mesh.face_areas.sum(), max_regions=int(params.get("max_parts", 16)))
        timing["lift"] = time.perf_counter() - t2
        return relabel_consecutive(labels), warns


def _clean_binary(mesh: Mesh, part: np.ndarray, clicked_face: int, min_fraction: float) -> np.ndarray:
    """Remove small islands/holes and keep the component under the click plus big extra pieces."""
    areas = mesh.face_areas
    total = areas.sum()
    for _ in range(3):
        comp = label_components(mesh, part)
        ca = np.bincount(comp, weights=areas)
        small = ca < min_fraction * total
        if not small.any():
            break
        flip = small[comp]
        part = np.where(flip, 1 - part, part)
    comp = label_components(mesh, part)
    ca = np.bincount(comp, weights=areas)
    if part[clicked_face]:
        main = comp[clicked_face]
        keep = (part == 1) & ((comp == main) | (ca[comp] >= 0.25 * ca[main]))
        part = keep.astype(np.int64)
    return part


def _float32_inputs_hook(torch):
    def cast(x):
        if isinstance(x, torch.Tensor) and x.is_floating_point() and x.dtype != torch.float32:
            return x.float()
        if isinstance(x, (list, tuple)):
            return type(x)(cast(i) for i in x)
        return x

    def hook(module, args, kwargs):
        if torch.is_autocast_enabled("cpu") or torch.is_autocast_enabled("cuda"):
            return None
        return tuple(cast(a) for a in args), {k: cast(v) for k, v in kwargs.items()}

    return hook


def _cached_get_image_feature(backend: GeoSam2Backend):
    """Variant of SAM2VideoPredictor._get_image_feature that keeps the backbone features of all
    12 views per mesh, so the second and further clicks skip the image encoders."""

    def _get_image_feature(self, inference_state, frame_idx, batch_size):
        cache_key = (backend._current_key, str(inference_state["device"]))
        cache = backend._features.setdefault(cache_key, {})
        if frame_idx in cache:
            image, backbone_out = cache[frame_idx]
        else:
            device = inference_state["device"]
            image = inference_state["images"][frame_idx].to(device).float().unsqueeze(0)
            pos_map = inference_state["pos_maps"][frame_idx].to(device).float().unsqueeze(0)
            norm_map = inference_state["norm_maps"][frame_idx].to(device).float().unsqueeze(0)
            backbone_out = self.forward_image(image, pos_map, norm_map)
            cache[frame_idx] = (image, backbone_out)
        expanded_image = image.expand(batch_size, -1, -1, -1)
        expanded_backbone_out = {
            "backbone_fpn": backbone_out["backbone_fpn"].copy(),
            "vision_pos_enc": backbone_out["vision_pos_enc"].copy(),
        }
        for i, feat in enumerate(expanded_backbone_out["backbone_fpn"]):
            expanded_backbone_out["backbone_fpn"][i] = feat.expand(batch_size, -1, -1, -1)
        for i, pos in enumerate(expanded_backbone_out["vision_pos_enc"]):
            expanded_backbone_out["vision_pos_enc"][i] = pos.expand(batch_size, -1, -1, -1)
        features = self._prepare_backbone_features(expanded_backbone_out)
        return (expanded_image,) + features

    return _get_image_feature
