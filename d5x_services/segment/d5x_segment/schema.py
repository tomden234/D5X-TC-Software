# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""I2 JSON schema access and validation.

Uses ``jsonschema`` when installed (tests, development). Inside the slicer the service only does
the structural checks in ``api.py`` so that ``jsonschema`` is not a runtime dependency.
"""
from __future__ import annotations

import json
from functools import lru_cache
from importlib import resources

I2_VERSION = "0.1"


@lru_cache(maxsize=1)
def i2_schema() -> dict:
    text = resources.files(__package__).joinpath("schemas/i2_segment.schema.json").read_text(encoding="utf-8")
    return json.loads(text)


def _validator(defname: str):
    try:
        import jsonschema
    except ImportError:  # pragma: no cover - optional dependency
        return None
    schema = dict(i2_schema())
    schema = {**schema, "$ref": f"#/$defs/{defname}"}
    schema.pop("anyOf", None)
    cls = jsonschema.validators.validator_for(schema)
    return cls(schema)


def validation_errors(obj: dict, defname: str) -> list[str] | None:
    """List of schema violations, [] if valid, None if jsonschema is not installed."""
    v = _validator(defname)
    if v is None:
        return None
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}"
            for e in sorted(v.iter_errors(obj), key=lambda e: list(e.absolute_path))]
