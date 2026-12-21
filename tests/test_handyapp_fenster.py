"""Handy-App-Fenster (Tom 21.12.): ein Skript, der Twin-Link nutzt es unter Windows."""
from pathlib import Path
import subprocess
from fastapi.testclient import TestClient
import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_one_script_with_size_check():
    assert not (ROOT / "tools" / "handyapp_fenster.ps1").exists()
    s = (ROOT / "tools" / "handy_app.ps1").read_text(encoding="utf-8")
    assert "DTC5X-App-Fenster" in s                      # eigenes Edge-Profil (Twin-Profil blieb schwarz)
    assert "Chrome_RenderWidgetHostHWND" in s and "GetDpiForWindow" in s and "412 * $s" in s and "915 * $s" in s
    assert "klipper_start.ps1" in s                      # Twin wird gestartet, wenn er noch nicht läuft


def test_link_uses_endpoint_then_popup():
    s = (ROOT / "d5x_soak" / "phantom_view.html").read_text(encoding="utf-8")
    assert "fetch('/phantom/app/fenster', {method: 'POST'})" in s
    assert "window.open('/dtc/', 'dtc_app'" in s        # Rückfall außerhalb von Windows


def _app(tmp_path, monkeypatch, nt):
    from d5x_twin import klipper_view
    (tmp_path / "index.html").write_text("<html></html>")
    monkeypatch.setenv("D5X_APP_DIR", str(tmp_path))
    calls = []
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: calls.append(a[0]))
    monkeypatch.setattr(klipper_view, "is_windows", lambda: nt)
    return (lambda: klipper_view.create_app("http://127.0.0.1:9", tmp_path / "d", 8766)), calls


def test_endpoint_windows_starts_script(tmp_path, monkeypatch):
    make, calls = _app(tmp_path, monkeypatch, True)
    c = TestClient(make())
    assert c.get("/phantom/app").json()["fenster"] is True
    assert c.post("/phantom/app/fenster").json() == {"ok": True}
    assert calls and calls[0][0] == "powershell" and calls[0][-1].endswith("handy_app.ps1")


def test_endpoint_elsewhere_popup(tmp_path, monkeypatch):
    make, calls = _app(tmp_path, monkeypatch, False)
    c = TestClient(make())
    assert c.post("/phantom/app/fenster").json()["ok"] is False and not calls


def test_watcher_does_not_end_twin_when_nothing_was_open():
    # Tom 21.12.: Twin-Server lief 2 min nach dem Slicer-Start nicht mehr (Waechter: 120 s warten, dann 15 s -> alles beendet)
    s = (ROOT / "tools" / "dtc_aufraeumen.ps1").read_text(encoding="utf-8")
    assert "$warOffen" in s and "Waechter endet, nichts beendet" in s
    assert "DTC5X-App-Fenster" in s                     # neues Profil der Handy-App zaehlt als offen
    assert '"D5XSlicer"' in s


def test_klipper_start_python_not_fixed_path_only():
    s = (ROOT / "tools" / "klipper_start.ps1").read_text(encoding="utf-8")
    assert "$env:D5X_PYTHON" in s and "klipper_start.log" in s
