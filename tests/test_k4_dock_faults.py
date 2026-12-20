# SPDX-License-Identifier: AGPL-3.0-or-later
"""Camera K4 (tool station) in the fault detection: the dock faults are seen by K4 as well, so a dark or frozen
K1/K3 no longer blinds the detection at the docks."""

from d5x_soak.fault_catalog import CATALOG, SENSORS
from d5x_soak.faults import FaultEngine
from d5x_twin import load_machine

DOCK_FAULTS = ("dock_ooze", "tc_dock_miss", "tc_wrong_tool")


def test_dock_faults_list_k4_first():
    for fid in DOCK_FAULTS:
        assert CATALOG[fid]["cams"][0] == "K4", fid
    assert "K4" in SENSORS["cam_ai"]


def test_k4_is_a_machine_camera():
    raw = load_machine().raw
    assert any(c.get("id") == "K4" for c in raw.get("cameras", [])) or "K4" in str(raw.get("cameras"))


def test_dark_k1_and_k3_keep_k4():
    f = FaultEngine.__new__(FaultEngine)
    f.items = [{"id": cid, "params": {"cam": cam}, "state": "active", "progress": 1.0}
               for cid, cam in ((next(k for k, v in CATALOG.items() if v["cam"] == "dark"), "K1"),
                                (next(k for k, v in CATALOG.items() if v["cam"] == "dark"), "K3"))]
    assert FaultEngine._healthy_cams(f, CATALOG["dock_ooze"], None) == ["K4"]
    assert FaultEngine._healthy_cams(f, CATALOG["nozzle_blob"], None) == []        # K1/K3 only: blind, as before
