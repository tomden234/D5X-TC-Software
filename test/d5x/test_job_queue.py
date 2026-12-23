"""Issue 66 (22.12.): Ein Druck, der während eines Drucks geschickt wird, kommt in die Warteschlange.

install.sh behält eine vorhandene moonraker.conf und ergänzt die Warteschlange darin."""

import configparser
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OLD = """[server]
port: 7125

[file_manager]
enable_object_processing: False

[history]
"""


def snippet():
    s = (ROOT / "deploy/d5x/install.sh").read_text()
    m = re.search(
        r"# job-queue-begin[^\n]*\n(.*?)# job-queue-end", s, re.DOTALL
    )
    return m.group(1)


def parse(path):
    p = configparser.ConfigParser(strict=True, inline_comment_prefixes=("#",))
    p.read_string(path.read_text())
    return p


def upgrade(tmp_path, text):
    (tmp_path / "config").mkdir(exist_ok=True)
    conf = tmp_path / "config/moonraker.conf"
    conf.write_text(text)
    for _ in range(2):  # running install.sh again changes nothing
        subprocess.run(
            ["bash", "-euo", "pipefail", "-c", snippet()],
            env={"DATA": str(tmp_path), "PATH": "/usr/bin:/bin"},
            check=True,
        )
    return parse(conf)


def test_queue_is_added_to_an_existing_config(tmp_path):
    for text in (OLD, "[server]\nport: 7125\n"):
        p = upgrade(tmp_path, text)
        assert p.getboolean("file_manager", "queue_gcode_uploads")
        assert not p.getboolean("job_queue", "automatic_transition")
        assert not p.getboolean("job_queue", "load_on_startup")


def test_shipped_config_has_the_queue_and_stays(tmp_path):
    shipped = ROOT / "deploy/d5x/config/moonraker.conf"
    p = upgrade(tmp_path, shipped.read_text())
    assert p.getboolean("file_manager", "queue_gcode_uploads")
    assert not p.getboolean("job_queue", "automatic_transition")
    assert (
        tmp_path / "config/moonraker.conf"
    ).read_text() == shipped.read_text()


def test_unsafe_values_are_forced(tmp_path):
    bad = (
        "[file_manager]\nqueue_gcode_uploads: False\n\n"
        "[job_queue]\nautomatic_transition = True  # by hand\n"
        "load_on_startup: true\njob_transition_delay: 2\n\n[history]\n"
    )
    p = upgrade(tmp_path, bad)  # parser is strict: no key may appear twice
    assert p.getboolean("file_manager", "queue_gcode_uploads")
    assert not p.getboolean("job_queue", "automatic_transition")
    assert not p.getboolean("job_queue", "load_on_startup")
    assert p.get("job_queue", "job_transition_delay") == "2"
    assert p.has_section("history")
