"""Zeitraffer der Simulation (deploy/d5x/sim/zeitraffer.c, Tom 21.12. Issue 43: 5x = nur die Zeit 5x schneller).
Prüft mit einem Python-Prozess unter LD_PRELOAD: Uhr läuft X-mal so schnell, Schlafen dauert 1/X, Faktorwechsel
ohne Sprung, ohne Datei normale Zeit. Braucht gcc, sonst übersprungen."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SRC = (
    Path(__file__).resolve().parents[2]
    / "deploy"
    / "d5x"
    / "sim"
    / "zeitraffer.c"
)
PROBE = r"""
import time, sys
a = time.monotonic(); w = time.time(); time.sleep(1.0); b = time.monotonic()
print(b - a, time.time() - w)   # time.time: Wanduhr, nicht umgestellt
"""


@pytest.fixture(scope="module")
def lib(tmp_path_factory):
    if not shutil.which("gcc"):
        pytest.skip("gcc fehlt")
    d = tmp_path_factory.mktemp("zr")
    so, tool = d / "zeitraffer.so", d / "zeitraffer_set"
    subprocess.run(
        ["gcc", "-O2", "-shared", "-fPIC", "-o", str(so), str(SRC), "-ldl"],
        check=True,
    )
    subprocess.run(
        ["gcc", "-O2", "-DZR_MAIN", "-o", str(tool), str(SRC), "-ldl"],
        check=True,
    )
    return so, tool, d / "zeit"


def run(so, zeit, code=PROBE):
    env = dict(os.environ, LD_PRELOAD=str(so), D5X_ZEIT=str(zeit))
    out = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    return [float(x) for x in out]


def test_ohne_faktor_normale_zeit(lib):
    so, tool, zeit = lib
    virt, real = run(so, zeit)
    assert abs(virt - 1.0) < 0.1 and abs(real - 1.0) < 0.1


def test_faktor_5_uhr_und_schlafen(lib):
    so, tool, zeit = lib
    env = dict(os.environ, D5X_ZEIT=str(zeit))
    subprocess.run([str(tool), "5"], env=env, check=True)
    virt, real = run(so, zeit)
    assert abs(virt - 1.0) < 0.1  # das Programm schläft 1 s seiner Zeit
    assert 0.15 < real < 0.35  # in Wanduhr 1/5 s
    subprocess.run([str(tool), "1"], env=env, check=True)


def test_wechsel_ohne_sprung(lib):
    so, tool, zeit = lib
    env = dict(os.environ, D5X_ZEIT=str(zeit))
    code = (
        "import time, subprocess, sys\nt=[]\nfor x in ('1','5','20','1'):\n"
        f"    subprocess.run([{str(tool)!r}, x])\n    a=time.monotonic(); time.sleep(0.05); t.append(time.monotonic()-a)\n"
        "print(min(t), max(t))"
    )
    lo, hi = run(so, zeit, code)
    assert lo > 0.04 and hi < 0.2  # nie rückwärts, nie ein großer Sprung
