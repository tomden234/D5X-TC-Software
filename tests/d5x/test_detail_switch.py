"""Detailerkennung komplett aus (Tom, Issue 17, 21.12.2026).

Every entry point of the detail detection must ask the one switch (DetailSwitch.hpp) before it
touches a model: no timer work, no std::async worker, no mesh copy, no analysis while
d5x_detail_on is not "1". The C++ is not built here, so this test reads the sources: it finds each
entry function and checks that the gate comes before any work in its body.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
GUI = ROOT / "src" / "d5x" / "toolheads" / "gui"

# (file, function signature start, text that must come after the gate, if any)
ENTRIES = [
    ("DetailOverlay.cpp", "void render_detail_overlay(", "std::async"),
    ("DetailOverlay.cpp", "void render_purpose_colours(", "segmentation_of("),
    ("DetailOverlay.cpp", "int apply_purposes(", "segmentation_of("),
    ("ToolheadsBridge.cpp", "std::string ToolheadsBridge::auto_key()", "model.objects"),
    ("ToolheadsBridge.cpp", "ToolheadsBridge::AutoResult ToolheadsBridge::auto_analyse()", "analyse(1)"),
    ("ToolheadsBridge.cpp", "void ToolheadsBridge::analyse(int sensitivity)", "analyse_part("),
]


def body(text, signature):
    start = text.index(signature)
    i = text.index("\n{", start) + 1  # the body, not a default argument "= {}"
    depth = 0
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[i : j + 1]
    raise AssertionError("no end of " + signature)


def test_switch_is_off_unless_one():
    src = (GUI / "DetailSwitch.hpp").read_text(encoding="utf-8")
    assert 'DETAIL_SWITCH_KEY = "d5x_detail_on"' in src
    assert re.search(r'get\(DETAIL_SWITCH_KEY\)\s*==\s*"1"', src), "only the value 1 may switch it on"
    assert "BOOST_LOG_TRIVIAL(info)" in src, "the off state must be written to the log"


def test_every_entry_asks_the_switch_first():
    for name, signature, work in ENTRIES:
        b = body((GUI / name).read_text(encoding="utf-8"), signature)
        hits = [i for i in (b.find("detail_detection_on()"), b.find("detail_off()")) if i >= 0]
        assert hits, f"{signature}: no detail_detection_on() / detail_off() gate"
        gate = min(hits)
        if work in b:
            assert gate < b.index(work), f"{signature}: work ({work}) before the gate"


def test_timer_does_not_start_the_detection():
    b = body((GUI / "ToolheadsPanel.cpp").read_text(encoding="utf-8"), "void ToolheadsPanel::on_tick()")
    assert re.search(r"if\s*\(\+\+m_ticks % 4 == 0 && detail_detection_on\(\)\)", b), "auto_detect() runs only with the switch on"


def test_manual_analyse_is_blocked_with_a_message():
    src = (GUI / "ToolheadsBridge.cpp").read_text(encoding="utf-8")
    m = re.search(r'cmd == "analyse"\)\s*\{(.*?)\}', src, re.S)
    assert m and "detail_detection_on()" in m.group(1) and 'notify("detail_off")' in m.group(1)
    page = (ROOT / "resources" / "d5x" / "web" / "toolheads.html").read_text(encoding="utf-8")
    assert "detail_off:" in page and "state.detailOn === false" in page


def test_no_other_caller_of_the_detection():
    """relief, segmentation and wall analysis are only called from the gated functions"""
    calls = re.compile(r"\b(find_reliefs_all|segment|analyse_part)\(")
    for path in (ROOT / "src").rglob("*.cpp"):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith("src/d5x/toolheads/") and ("/tests/" in rel or "/tools/" in rel or "/gui/" not in rel):
            continue
        if not rel.startswith("src/d5x/"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for m in calls.finditer(text):
            line = text[: m.start()].count("\n") + 1
            ok = (rel, m.group(1)) in {
                ("src/d5x/toolheads/gui/DetailOverlay.cpp", "find_reliefs_all"),
                ("src/d5x/toolheads/gui/DetailOverlay.cpp", "segment"),
                ("src/d5x/toolheads/gui/ToolheadsBridge.cpp", "analyse_part"),
            }
            # other "segment(" in Orca are member calls (grid.segment, ...)
            if m.group(1) == "segment" and text[m.start() - 1] in ".>_":
                ok = True
            assert ok, f"{rel}:{line}: {m.group(1)}() outside the gated functions"


def test_tom_switch_auto_detail_0_still_counts():
    src = (GUI / "DetailOverlay.cpp").read_text(encoding="utf-8")
    m = re.search(r"static bool detail_off\(\)\s*\{(.*?)\n\}", src, re.S)
    assert m, "detail_off() from tom/detailerkennung-aus is kept"
    assert '"d5x_auto_detail") == "0"' in m.group(1) and "!detail_detection_on()" in m.group(1)
