# SPDX-License-Identifier: AGPL-3.0-or-later
"""The series repeats a print that ran into a timeout."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import sollbild_pruefstand as pr  # noqa: E402


def run(monkeypatch, tmp_path, ends, repeats=1):
    folders = []

    def fake(out, seed, kind, port, tempo):
        folders.append(out)
        return {"seed": seed, "ende": ends[len(folders) - 1]}

    monkeypatch.setattr(pr, "trial", fake)
    return pr.trial_again(tmp_path, 1, "gut", 7199, 2.0, repeats), folders


def test_repeat_after_timeout(monkeypatch, tmp_path):
    res, folders = run(monkeypatch, tmp_path, ["zeit", "complete"])
    assert res["ende"] == "complete" and res["vorher"] == ["zeit"]
    assert folders == [tmp_path, tmp_path / "wiederholung_1"]


def test_no_repeat_without_timeout(monkeypatch, tmp_path):
    for end in ("complete", "pausiert", "error", "abbruch: kein Kamerabild"):
        res, folders = run(monkeypatch, tmp_path, [end])
        assert res["ende"] == end and "vorher" not in res and len(folders) == 1


def test_gives_up_after_the_repeats(monkeypatch, tmp_path):
    res, folders = run(monkeypatch, tmp_path, ["abbruch: timed out", "zeit"])
    assert res["ende"] == "zeit" and res["vorher"] == ["abbruch: timed out"] and len(folders) == 2
