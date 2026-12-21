"""Tom 21.12.2026: der Twin zeichnet hoechstens 120 Bilder/s (Anzeige und Zeichenschleife)."""
import pathlib, re

PAGE = pathlib.Path(__file__).resolve().parents[1] / "d5x_soak" / "phantom_view.html"


def test_default_120_and_skip_before_work():
    s = PAGE.read_text(encoding="utf-8")
    assert re.search(r"Q\.has\('fps'\)[^;]*: 120,", s), "Standard muss 120 sein"
    body = s[s.index("function frame(tn) {"):]
    gate = body.index("if (tn < frameDue - 1) { requestAnimationFrame(frame); return; }")
    assert gate < body.index("clockStep("), "das Auslassen muss vor jeder Arbeit kommen"
    assert gate < body.index("scene(VP"), "das Auslassen muss vor dem Zeichnen kommen"
