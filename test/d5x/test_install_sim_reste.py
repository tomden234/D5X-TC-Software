"""install.sh ohne --sim auf einem PC, auf dem vorher --sim lief: nichts von der Simulation bleibt wirksam."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INSTALL = (ROOT / "deploy/d5x/install.sh").read_text()
CLEAN = "new_freq = self.clock_covariance / self.time_variance\n"
PATCHED = "new_freq = self.mcu_freq\n"


def real_install(home, check=True):
    marker = re.search(r"^CLOCK_SIM=.*$", INSTALL, re.MULTILINE).group(0)
    block = re.search(
        r"# sim-reste-begin[^\n]*\n(.*?)# sim-reste-end", INSTALL, re.DOTALL
    ).group(1)
    tools = home / "bin"
    tools.mkdir(exist_ok=True)
    sudo = tools / "sudo"
    sudo.write_text('#!/bin/sh\necho "$@" >> "$HOME/sudo.log"\n')
    sudo.chmod(0o755)
    return subprocess.run(
        ["bash", "-euo", "pipefail", "-c", marker + "\n" + block],
        env={
            "HOME": str(home),
            "DATA": str(home / "printer_data"),
            "SIM": "0",
            "UNITDIR": str(home / "units"),
            "PATH": str(tools) + ":/usr/bin:/bin",
        },
        check=check,
        capture_output=True,
        text=True,
    )


def make(home, cfg, clocksync=CLEAN):
    conf = home / "printer_data/config"
    conf.mkdir(parents=True)
    (home / "klipper/klippy").mkdir(parents=True)
    (home / "units").mkdir()
    (conf / "printer.cfg").write_text(cfg)
    (conf / "d5x_variables.cfg").write_text("[Variables]\nd5x_prime_x = 1\n")
    (home / "klipper/klippy/clocksync.py").write_text(clocksync)
    return conf, home / "klipper/klippy/clocksync.py"


def test_after_sim_everything_of_the_simulation_goes(tmp_path):
    sim_cfg = (ROOT / "deploy/d5x/config/printer_sim.cfg").read_text()
    conf, cs = make(tmp_path, sim_cfg, PATCHED)
    Path(str(cs) + ".real").write_text(CLEAN)
    (tmp_path / "units/sim-mcu-kraken.service").write_text("")
    real_install(tmp_path)
    # no printer.cfg left: the following step of install.sh copies printer_drucker.cfg
    assert not (conf / "printer.cfg").exists()
    assert not (conf / "d5x_variables.cfg").exists()
    assert next(conf.glob("printer.cfg.sim-*")).read_text() == sim_cfg
    assert next(conf.glob("d5x_variables.cfg.sim-*")).exists()
    assert cs.read_text() == CLEAN
    assert "disable --now sim-mcu-kraken" in (tmp_path / "sudo.log").read_text()


def test_a_real_printer_is_left_alone(tmp_path):
    cfg = (ROOT / "deploy/d5x/config/printer_drucker.cfg").read_text()
    conf, cs = make(tmp_path, cfg)
    real_install(tmp_path)
    assert (conf / "printer.cfg").read_text() == cfg
    assert (conf / "d5x_variables.cfg").exists()
    assert cs.read_text() == CLEAN
    assert not (tmp_path / "sudo.log").exists()


def test_patched_clock_without_a_copy_stops_the_install(tmp_path):
    _, cs = make(tmp_path, "[printer]\n", PATCHED)
    r = real_install(tmp_path, check=False)
    assert r.returncode == 1 and "FEHLER" in r.stderr


def test_the_marker_fits_the_patches_and_not_the_original():
    marker = re.search(r"^CLOCK_SIM='(.*)'$", INSTALL, re.MULTILINE).group(1)
    original = (ROOT / "klippy/clocksync.py").read_text()
    assert not re.search(marker, original)
    for new in ("queries_pending <= 400", "new_freq = self.mcu_freq"):
        assert re.search(marker, new)
    patch = (ROOT / "deploy/d5x/sim/patch_heizen.py").read_text()
    assert "# D5X simulation" in patch
