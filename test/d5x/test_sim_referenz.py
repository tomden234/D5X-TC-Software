"""Issue 66 (22.12.): Referenzfahrt der Simulation bei 100x und bei kurzen Aussetzern des PC (klippy/extras/d5x_sim.py)."""

import struct
import time
from types import SimpleNamespace

from klippy.extras import d5x_sim


def zeit_datei(path, x):
    now = time.monotonic()
    path.write_bytes(struct.pack("<IIddd", 2, d5x_sim.ZEIT_MAGIC, now, now, x))
    return str(path)


def test_factor_changes_without_a_jump(tmp_path):
    p = zeit_datei(tmp_path / "zeit", 1.0)
    assert d5x_sim.swap_factor(lambda x: 10.0, p) == 1.0
    seq, _, real0, virt0, x = struct.unpack(
        "<IIddd", (tmp_path / "zeit").read_bytes()
    )
    assert seq == 4 and x == 10.0 and abs(real0 - virt0) < 1e-6


def test_no_time_lapse_file_is_no_error(tmp_path):
    assert d5x_sim.swap_factor(lambda x: 10.0, str(tmp_path / "fehlt")) is None


def test_reference_comes_from_the_real_carriages(tmp_path, monkeypatch):
    p = tmp_path / "tower_steps"
    p.write_bytes(struct.pack("<3q", 0, 0, 10))
    monkeypatch.setattr(d5x_sim, "TOWER_FILE", str(p))
    commanded = {"a": 1262.0, "b": 1255.0, "c": 1262.0}

    def rail(name):
        s = SimpleNamespace(
            get_name=lambda: name,
            get_step_dist=lambda: 0.0825,
            get_commanded_position=lambda: commanded[name],
        )
        return SimpleNamespace(
            get_steppers=lambda: [s],
            get_homing_info=lambda: SimpleNamespace(position_endstop=1262.0),
        )

    adj = {}
    state = SimpleNamespace(
        homing_successful=True, set_stepper_adjustment=adj.__setitem__
    )
    d5x_sim.D5XSim._true_reference(None, state, [rail(n) for n in "abc"])
    assert "a" not in adj
    assert abs(adj["b"] - 7.0) < 1e-9 and abs(adj["c"] + 0.825) < 1e-9
