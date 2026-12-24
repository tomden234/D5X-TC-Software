# SPDX-License-Identifier: AGPL-3.0-or-later
"""Collision checks with simple cubes (synthetic geometry cache), and - if converted - the real CAD."""
import json

import numpy as np
import pytest
import trimesh

from d5x_twin import Kinematics, Reachability, load_machine
from d5x_twin.cad_import import default_cache_dir
from d5x_twin.geometry import Scene

REF = load_machine().geometry["reference_pose"]["tcp"][2]


def _save(cache, name, mesh):
    np.savez(cache / "bodies" / f"{name}.npz", full_v=mesh.vertices, full_f=mesh.faces, hull_v=mesh.vertices, hull_f=mesh.faces)


@pytest.fixture(scope="module")
def scene(tmp_path_factory):
    cache = tmp_path_factory.mktemp("geo")
    (cache / "bodies").mkdir()
    head = trimesh.creation.box((40, 40, 40))
    head.apply_translation((0, 0, REF + 20 + 3.5))          # body 3.5 mm above the nozzle tip (ref pose)
    nozzle = trimesh.creation.cone(2.0, 6.0)                 # apex up -> flip so the apex is the tip at the reference z
    nozzle.apply_transform(trimesh.transformations.rotation_matrix(np.pi, (1, 0, 0)))
    nozzle.apply_translation((0, 0, REF + 6))
    _save(cache, "head", trimesh.util.concatenate([head, nozzle]))
    bed = trimesh.creation.box((440, 440, 8))
    bed.apply_translation((0, 0, -4))
    _save(cache, "bed", bed)
    wall = trimesh.creation.box((20, 900, 1200))
    wall.apply_translation((470, 0, 400))
    _save(cache, "static", wall)
    (cache / "report.json").write_text(json.dumps({"synthetic": True}))
    return Scene(Kinematics(load_machine()), cache, mode="full")


def test_reference_free(scene):
    st = scene.kin.state((0, 0, 150))
    r = scene.check(st)
    assert r["pairs"] == []


def test_head_crashes_into_bed(scene):
    st = scene.kin.state((0, 0, -10))
    assert any(p["a"] == "head" and p["b"] == "bed" and p["kind"] == "collision" for p in scene.check(st)["pairs"])


def test_nozzle_close_to_bed_is_fine_but_body_clearance_counts(scene):
    assert scene.check(scene.kin.state((0, 0, 0.2)))["pairs"] == []
    # with 6 mm clearance the head body (3.7 mm above the bed) is reported
    old = scene.clearance
    scene.clearance = 6.0
    p = scene.check(scene.kin.state((0, 0, 0.2)))["pairs"]
    scene.clearance = old
    assert any(x["kind"] == "clearance" for x in p)


def test_printed_part_and_wall(scene):
    part = trimesh.creation.box((30, 30, 60))
    part.apply_translation((60, 0, 30))                      # 60 mm high block next to the nozzle
    st = scene.kin.state((40, 0, 20))                        # head body overlaps the block
    pairs = scene.check(st, printed_part=part)["pairs"]
    assert any(x["b"] == "part" for x in pairs)
    assert not any(x["b"] == "part" for x in scene.check(scene.kin.state((-60, 0, 20)), printed_part=part)["pairs"])


def test_reachability_reports_collision(scene):
    R = Reachability(scene.kin, scene)
    assert R.reachable((0, 0, 0.2), collision=True).ok
    r = R.reachable((0, 0, -0.5), collision=True)           # below the print surface: volume + collision
    assert {"build_volume", "collision"} <= {x["code"] for x in r.reasons}


REAL = default_cache_dir()


@pytest.mark.skipif(not (REAL / "report.json").exists(), reason="CAD not converted (d5x-twin convert-cad)")
def test_real_cad_reference_pose_free_and_crash_found():
    kin = Kinematics(load_machine())
    sc = Scene(kin, REAL, mode="hull")
    assert sc.check(kin.state((0, 0, 150)))["pairs"] == []
    assert any(p["kind"] == "collision" for p in sc.check(kin.state((0, 0, -5)))["pairs"])
