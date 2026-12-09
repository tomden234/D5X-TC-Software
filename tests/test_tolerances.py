# SPDX-License-Identifier: AGPL-3.0-or-later
"""Toleranzen und Störungen des Phantom-Druckers (realism.py, alles Annahmen): ideal = alter Zustand, realistic = streut."""
import numpy as np

from d5x_soak import realism as RL


def test_ideal_has_no_disturbance():
    m = RL.Machine(1, "ideal")
    assert m.endstop() == 0.0 and m.mechanics(chamber_k=40, dt_s=3600)["total_mm"] == 0.0
    assert m.toolchange(2)["extra_s"] == 0.0 and m.extrusion(1, 5)["flow"] == 1.0
    t = 25.0
    for _ in range(200):
        t, shown = m.heat_step("extruder", t, 200.0, 25.0, 25.0, 1.0)
    assert abs(t - 200.0) < 0.1 and t == shown and t <= 200.0


def test_calibration_scatter_and_outliers():
    m = RL.Machine(2)
    probes = np.array([m.probe() for _ in range(5000)])
    assert 0.008 < probes.std() < 0.03 and (abs(probes) > 0.1).mean() > 0.005          # Fehlantastungen kommen vor
    mesh = m.bed_mesh()
    assert mesh["range_mm"] > 0.05 and mesh["points"] == 37
    offs = [m.tool_offset([0.1, -0.1, 0.05]) for _ in range(2000)]
    assert 0.01 < np.mean([b for _, b in offs]) < 0.08 and np.std([v[0] for v, _ in offs]) > 0.01
    assert m.tool_offset_drift(250.0) > m.tool_offset_drift(100.0) > 0.0


def test_toolchange_retries_and_wear_never_pause():
    m = RL.Machine(3)
    r = [m.toolchange(i % 8) for i in range(3000)]
    assert 0.005 < np.mean([x["retries"] > 0 for x in r]) < 0.03
    assert all(x["extra_s"] > 0 for x in r) and m.tc_count == 3000 and m.tc_fail >= 0
    assert np.std([x["err_mm"][0] for x in r[-500:]]) > np.std([x["err_mm"][0] for x in r[:200]]) * 0.9      # Verschleiß: streut mehr
    assert all("pause" not in x for x in r)                                                              # nur Zusatzzeit/Meldung


def test_mechanics_stiffness_heat_resonance():
    m = RL.Machine(4)
    soft = m.mechanics(accel=6000, z_mm=400)["deflect_mm"]
    assert soft > m.mechanics(accel=1000, z_mm=0)["deflect_mm"]
    m.mechanics(chamber_k=50, dt_s=7200)
    assert m.mechanics()["thermal_mm"] > 0.1                                                             # Alu-Turm dehnt sich
    on = m.mechanics(freq_hz=RL.TOL["resonance_hz"])["ringing_mm"]
    assert on > 5 * m.mechanics(freq_hz=5.0)["ringing_mm"]


def test_heater_overshoot_ripple_noise_draft():
    m = RL.Machine(5)
    t, peak, shown = 25.0, 0.0, []
    for i in range(600):
        t, s = m.heat_step("extruder", t, 210.0, 25.0, 25.0, 1.0, fan=0.0)
        peak = max(peak, t)
        if i > 400:
            shown.append(s)
    assert 210.5 < peak < 220.0 and abs(np.mean(shown) - 210.0) < 1.0 and np.std(shown) > 0.1
    assert m.heat_step("extruder", 210.0, 210.0, 25.0, 25.0, 500.0)[0] > 0                                # große Zeitschritte bleiben stabil


def test_extrusion_spool_flow_and_pa():
    m = RL.Machine(6)
    spools = [m.spool(i) for i in range(8)]
    assert all(1.6 < s["d_mm"] < 1.9 for s in spools)
    flows = [m.extrusion(i, 8.0, pos_mm=100.0)["flow"] for i in range(8)]
    assert 0.9 < min(flows) and max(flows) < 1.1 and np.std(flows) > 0.003
    assert m.extrusion(0, 8.0)["pa_error_s"] != 0.0 and abs(m.extrusion(0, 8.0)["corner_mm3"]) < 5.0
    wet = [RL.Machine(s, "realistic") for s in range(40)]
    assert any(any(x.spool(i)["wet"] for i in range(8)) for x in wet)


def test_hub_status_and_command(tmp_path):
    from fastapi.testclient import TestClient

    from d5x_soak import config, phantom
    app = phantom.create_app(config.load(), tmp_path / "work", time_scale=50.0, data_dir=tmp_path / "data")
    with TestClient(app) as c:
        c.post("/printer/gcode/script", json={"script": "DX_REALISM MODE=ideal"})
        o = c.get("/printer/objects/query?d5x_realism").json()["result"]["status"]["d5x_realism"]
        assert o["mode"] == "ideal" and o["assumed"] is True
        c.post("/printer/gcode/script", json={"script": "DX_REALISM MODE=realistic"})
        assert c.get("/printer/objects/query?d5x_realism").json()["result"]["status"]["d5x_realism"]["mode"] == "realistic"


def test_heater_display_settles_on_target_despite_sensor_error():
    """1.1 Fühler: Klipper regelt den Fühlerwert aufs Soll. Auch bei größtem Fühlerfehler (±1,5 K) kommt die Anzeige
    in die Warte-Toleranz von M190 (1 K) und M109 (3 K); die wahre Temperatur liegt um den Fühlerfehler daneben."""
    for off in (-1.5, 1.5):
        m = RL.Machine(7)
        for name, target, tau, tol in (("heater_bed", 60.0, 120.0, 1.0), ("extruder", 220.0, 25.0, 3.0)):
            m.sensor_off[name] = off
            t, shown = 25.0, 25.0
            seen = []
            for _ in range(3000):
                t, shown = m.heat_step(name, t, target, 25.0, tau, 1.0)
                seen.append(shown)
            late = seen[-600:]
            assert max(abs(s - target) for s in late) < tol, (name, off, min(late), max(late))
            assert abs((t + off) - target) < 0.8                 # wahre Temperatur = Soll minus Fühlerfehler
