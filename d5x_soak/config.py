# SPDX-License-Identifier: AGPL-3.0-or-later
"""Configuration and the guards of the endurance run."""
from __future__ import annotations

import os
import tomllib
from pathlib import Path
from urllib.parse import urlparse

DEFAULT = Path(__file__).with_name("soak.toml")
LOCAL = {"127.0.0.1", "localhost", "::1"}
FORBIDDEN_KEYS = ("moonraker", "printer_url", "printer_host", "klipper_url", "api_key", "token")
# Never changed by any stage (DT3: only Tom decides)
SAFETY_KEYS = {"clearance", "cone_eff", "cone_car", "theta_max", "chamber_temp_max", "dry_run", "bed_tilt_max", "tilt_max",
               "head_tilt_max", "arm_angle_max", "effector_cone_limit", "carriage_cone_limit", "error_amplification_max"}


class GuardError(RuntimeError):
    pass


def load(path=None, **over) -> dict:
    cfg = tomllib.loads(DEFAULT.read_text(encoding="utf-8"))
    if path:
        for k, v in tomllib.loads(Path(path).read_text(encoding="utf-8")).items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    cfg.update({k: v for k, v in over.items() if v is not None})
    guard(cfg)
    return cfg


def _walk(d, pre=""):
    for k, v in d.items():
        if isinstance(v, dict):
            yield from _walk(v, pre + k + ".")
        else:
            yield pre + k, v


def guard(cfg: dict) -> None:
    """Simulation only: mode must be twin, no printer address anywhere."""
    if cfg.get("mode") != "twin":
        raise GuardError("mode ist nicht 'twin': der Dauerlauf laeuft nur in der Simulation")
    if os.environ.get("D5X_MOONRAKER_URL"):
        raise GuardError("D5X_MOONRAKER_URL ist gesetzt: der Dauerlauf darf keinen Drucker kennen")
    for key, v in _walk(cfg):
        if any(f in key.lower() for f in FORBIDDEN_KEYS):
            raise GuardError(f"Druckerangabe in der Konfiguration gesperrt: {key}")
        if isinstance(v, str) and "://" in v and urlparse(v).hostname not in LOCAL:
            raise GuardError(f"Netzwerkadresse gesperrt: {key}")
    if cfg.get("stage") not in (0, 1, 2):
        raise GuardError("stage muss 0, 1 oder 2 sein")
    if not 0 < float(cfg.get("hours", 0)) <= 72:
        raise GuardError("hours muss zwischen 0 und 72 liegen")


def inside(root: Path, p: Path) -> Path:
    """Path guard: files are only written below the work directory."""
    q = Path(p).resolve()
    if not q.is_relative_to(Path(root).resolve()):
        raise GuardError(f"Schreibzugriff ausserhalb des Arbeitsordners: {q}")
    return q
