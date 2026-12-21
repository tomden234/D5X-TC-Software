"""Start of the slicer (Tom 2026-12-21: about 4 minutes): every start phase writes one log line, and a second start
does not wait for ever on an old instance that hangs while it closes."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = (ROOT / "src/slic3r/GUI/GUI_App.cpp").read_text(encoding="utf-8")
INST = (ROOT / "src/slic3r/GUI/InstanceCheck.cpp").read_text(encoding="utf-8")
PS = (ROOT / "scripts/d5x/leistung_messen.ps1").read_text(encoding="utf-8")


def test_start_phases_are_logged_in_order():
    body = APP[APP.index("bool GUI_App::on_init_inner()"):]
    phases = re.findall(r'D5X_START_MARK\("([^"]+)"\)', body)
    want = ["OnInit", "Konfiguration laden", "Plugins laden", "Plugins initialisiert", "Profile laden", "Profile geladen",
            "Hauptfenster bauen", "Hauptfenster gebaut", "aktuelle Profile laden", "Plugins automatisch geladen",
            "Hauptfenster sichtbar", "erster Leerlauf (bedienbar)"]
    assert [p for p in phases if p in want][:len(want)] == want
    assert '"D5X Start: " << phase << " nach "' in APP


def test_measuring_script_reads_the_phase_lines():
    assert "D5X Start: (.+) nach (\\d+) ms" in PS and "startphasen_$Name.csv" in PS


def test_second_start_does_not_block_on_a_hanging_instance():
    assert "SendMessageTimeout(orca_slicer_hwnd, WM_COPYDATA" in INST and "SMTO_ABORTIFHUNG" in INST
    assert "if (!instance_check_internal::send_message(cla.cl_string, lock_name))" in INST
