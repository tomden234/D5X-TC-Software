"""Große Aufträge laden in Teilen (Tom 21.12.): erster Teil sofort, ganze Datei im Arbeitsprozess."""
from d5x_twin import klipper_view as kv


def test_first_part_cuts_at_line_end_and_keeps_small_files_whole():
    small = "G1 X1 Y1\n" * 10
    assert kv.first_part(small) is None
    big = "G1 X1.000 Y2.000 E0.1\n" * (kv.FIRST_PART // 10)
    head = kv.first_part(big)
    assert head is not None and head.endswith("\n") and len(head) <= kv.FIRST_PART
    assert big.startswith(head)


def test_toolpath_of_first_part_matches_start_of_whole_file():
    lines = ["T1", "M83"] + ["G1 X%d Y%d E0.1" % (i % 200, i % 150) for i in range(4000)]
    text = "\n".join(lines) + "\n"
    cut = text.rfind("\n", 0, len(text) // 3) + 1
    rows_h, offs_h, _ = kv.parse_toolpath(text[:cut], {})
    rows_w, offs_w, _ = kv.parse_toolpath(text, {})
    assert 0 < len(rows_h) < len(rows_w)
    assert (rows_w[:len(rows_h)] == rows_h).all() and (offs_w[:len(offs_h)] == offs_h).all()


def test_worker_runs_in_thread_when_no_pool(monkeypatch):
    monkeypatch.setitem(kv._POOL, "pool", None)
    assert kv.in_worker(pow, 2, 5) == 32
