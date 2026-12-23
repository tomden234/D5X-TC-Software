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


def test_a_finding_or_a_miss_is_never_rolled_again(monkeypatch, tmp_path):
    for seen in ({"alarm": {"art": "part"}}, {"eingespielt": True, "alarm": None}):
        for end in ("zeit", "abbruch: timed out"):
            calls = []
            monkeypatch.setattr(pr, "trial", lambda out, *a: calls.append(out) or dict(seen, ende=end))
            res = pr.trial_again(tmp_path, 1, "gut", 7199, 2.0, 1)
            assert len(calls) == 1 and res["ende"] == end and "vorher" not in res


def test_finding_survives_a_timeout_right_after_it(monkeypatch, tmp_path):
    """The whole trial() with a mocked printer: the finding is there, the next question runs into a timeout."""
    def call(port, path, *a, **k):
        if "pause_resume" in path:
            raise TimeoutError("timed out")
        if path == "/phantom/sollbild":
            return ('{"found": {"art": "part"}, "found_layer": 3}', None)
        return ('{"state": {}}', None)

    class Server:
        def __init__(self, *a, **k):
            pass

        def terminate(self):
            pass

        def wait(self, t=None):
            pass

    monkeypatch.setattr(pr, "call", call)
    monkeypatch.setattr(pr, "snapshot", lambda *a, **k: True)
    monkeypatch.setattr(pr, "upload", lambda *a: None)
    monkeypatch.setattr(pr, "layer_now", lambda port: (3, "printing"))
    monkeypatch.setattr(pr.subprocess, "Popen", Server)
    monkeypatch.setattr(pr.time, "sleep", lambda s: None)
    res = pr.trial(tmp_path, 1, "gut", 7199, 2.0)
    assert res["alarm"] == {"art": "part"} and res["alarm_schicht"] == 3 and res["ende"].startswith("abbruch")
    assert not pr.timed_out(res)
