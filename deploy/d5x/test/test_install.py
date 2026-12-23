"""install.sh ohne Container: eigene Werte bleiben, neue Abschnitte kommen dazu (Paket N, Issue 85)."""

import re
import subprocess
from pathlib import Path

import pytest

DEPLOY = Path(__file__).resolve().parents[1]


def part(name):
    s = (DEPLOY / "install.sh").read_text()
    return re.search(
        rf"# {name}-begin[^\n]*\n(.*?)# {name}-end", s, re.DOTALL
    ).group(1)


class Pc:
    def __init__(self, tmp):
        self.home = tmp
        self.ship = tmp / "klipper/config/d5x"
        self.conf = tmp / "printer_data/config"
        self.ship.mkdir(parents=True)
        self.conf.mkdir(parents=True)
        for n in ("d5x_a.cfg", "printer_v15.cfg", "head_hull_v15.json"):
            (self.ship / n).write_text("alt\n")

    def install(self, sim=0):
        subprocess.run(
            [
                "bash",
                "-euo",
                "pipefail",
                "-c",
                f"SIM={sim}\n" + part("config"),
            ],
            env={
                "HOME": str(self.home),
                "DATA": str(self.home / "printer_data"),
                "PATH": "/usr/bin:/bin",
            },
            check=True,
        )

    def read(self, n):
        return (self.conf / n).read_text()


@pytest.fixture
def pc(tmp_path):
    return Pc(tmp_path)


def test_unchanged_file_is_updated(pc):
    pc.install()
    assert pc.read("d5x_a.cfg") == "alt\n"
    (pc.ship / "d5x_a.cfg").write_text("neu\n")
    (pc.ship / "d5x_ace.cfg").write_text("spaeter dazu\n")
    pc.install()
    assert pc.read("d5x_a.cfg") == "neu\n"
    assert pc.read("d5x_ace.cfg") == "spaeter dazu\n"
    assert not (pc.conf / "neu").exists()


def test_own_values_stay_and_new_version_lies_beside(pc):
    pc.install()
    (pc.conf / "printer_v15.cfg").write_text("run_current: 2.1\n")
    pc.install()
    assert pc.read("printer_v15.cfg") == "run_current: 2.1\n"
    assert not (pc.conf / "neu").exists()
    (pc.ship / "printer_v15.cfg").write_text("neu\n")
    for _ in range(2):  # as long as it is not merged it stays visible
        pc.install()
        assert pc.read("printer_v15.cfg") == "run_current: 2.1\n"
        assert pc.read("neu/printer_v15.cfg") == "neu\n"
    (pc.conf / "printer_v15.cfg").write_text("neu\n")  # taken over by hand
    pc.install()
    assert not (pc.conf / "neu").exists()


def test_simulation_always_takes_the_shipped_files(pc):
    pc.install(sim=1)
    (pc.conf / "d5x_a.cfg").write_text("verstellt\n")
    pc.install(sim=1)
    assert pc.read("d5x_a.cfg") == "alt\n"


def test_later_sections_and_components_are_added_once(tmp_path):
    components = tmp_path / "moonraker/moonraker/components"
    components.mkdir(parents=True)
    (tmp_path / "klipper/moonraker/components").mkdir(parents=True)
    (tmp_path / "klipper/moonraker/components/d5x_neu.py").write_text("")
    ship = tmp_path / "klipper/deploy/d5x/config/moonraker.conf"
    ship.parent.mkdir(parents=True)
    ship.write_text(
        "[server]\nport: 7125\n\n[d5x_restzeit]\nan: True\n\n[history]\n"
    )
    conf = tmp_path / "moonraker.conf"
    conf.write_text("[server]\nport: 9999\n[history]\n")
    for _ in range(2):
        subprocess.run(
            [
                "bash",
                "-euo",
                "pipefail",
                "-c",
                part("sections") + part("restzeit"),
            ],
            env={
                "HOME": str(tmp_path),
                "C": str(conf),
                "PATH": "/usr/bin:/bin",
            },
            check=True,
        )
    s = conf.read_text()
    assert s.count("[d5x_restzeit]\nan: True") == 1
    assert s.count("[server]") == s.count("[history]") == 1
    assert s.count("[d5x_neu]") == 1 and (components / "d5x_neu.py").exists()
    assert "port: 9999" in s and "7125" not in s


def test_every_section_of_the_printer_template_exists():
    """[tmc2160 ...] is no Klipper section: the filled-in file would never have started."""
    root = DEPLOY.parents[1]
    s = (DEPLOY / "config/printer_drucker.cfg").read_text()
    known = {"include", "mcu", "printer", "stepper_a", "stepper_b", "stepper_c"}
    known |= {p.stem for p in (root / "klippy/extras").glob("*.py")}
    known |= {p.stem for p in (root / "klippy/kinematics").glob("*.py")}
    used = set(re.findall(r"^\[(\w+)", s, re.MULTILINE))
    assert used - known - {"d5x_kinematics"} == set()
