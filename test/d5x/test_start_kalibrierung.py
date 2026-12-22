"""Tom 21.12. (Issue 43, Klipper/Druckablauf):
- „Taster-Kalibrierung nur am Start, nie mitten im Druck“: DX_CAL_* lehnen ab, sobald PRINT_START fertig ist.
- „Turmabweichung 0,4 mm: stoppen oder korrigieren“: die Simulation meldete 0,4 mm (Grenze 0,15) und druckte weiter.
  Jetzt: einmal neu messen, dann Druck mit klarer Meldung abbrechen (Heizungen aus).
Offline-Prüfung der Makro-Vorlagen (jinja2 wie Klipper)."""

import configparser
from pathlib import Path

import jinja2

BASE = Path(__file__).resolve().parents[2] / "config/d5x"


def macro(name, files=("d5x_calibrate.cfg",)):
    c = configparser.RawConfigParser(strict=False)
    c.read([str(BASE / f) for f in files], encoding="utf-8")
    return c.get("gcode_macro " + name, "gcode")


def run(name, params=None, printer=None, files=("d5x_calibrate.cfg",)):
    env = jinja2.Environment("{%", "%}", "{", "}", extensions=["jinja2.ext.do"])
    tpl = env.from_string(
        "\n".join(l.split("  #")[0] for l in macro(name, files).splitlines())
    )
    err = []
    out = tpl.render(
        params=params or {},
        printer=printer or {},
        action_raise_error=lambda m: err.append(m) or "",
    )
    return [l.strip() for l in out.splitlines() if l.strip()], err


def st(state, started, layer=None):
    return {
        "print_stats": {"state": state, "info": {"current_layer": layer}},
        "gcode_macro _DX_START": {"started": started},
    }


def test_kalibrierung_im_start_erlaubt():
    assert (
        run("_DX_NUR_AM_START", {"NAME": "DX_CAL_CENTER"}, st("printing", 0))[1]
        == []
    )
    assert (
        run("_DX_NUR_AM_START", {"NAME": "DX_CAL_CENTER"}, st("standby", 1))[1]
        == []
    )  # Leerlauf: immer erlaubt
    assert (
        run("_DX_NUR_AM_START", {"NAME": "DX_CAL_CENTER"}, st("complete", 1))[1]
        == []
    )


def test_kalibrierung_mitten_im_druck_abgelehnt():
    for state in ("printing", "paused"):
        err = run("_DX_NUR_AM_START", {"NAME": "DX_CAL_MESH"}, st(state, 1))[1]
        assert (
            err
            and "nicht mitten im Druck" in err[0]
            and "DX_CAL_MESH" in err[0]
        )
    assert run(
        "_DX_NUR_AM_START", {"NAME": "DX_CAL_TOP"}, st("printing", 0, layer=3)
    )[1]  # Schicht > 0 auch ohne Merker


def test_alle_taster_kalibrierungen_haben_die_sperre():
    for name in (
        "DX_CAL_TOWER",
        "DX_CAL_TOP",
        "DX_CAL_CENTER",
        "DX_CAL_BED",
        "DX_CAL_MESH",
    ):
        assert "_DX_NUR_AM_START NAME=" + name in macro(name), name
    assert "_DX_NUR_AM_START NAME=DX_CAL_ONE" in macro(
        "DX_CAL_ONE", ("d5x_macros.cfg",)
    )
    ps = macro("PRINT_START", ("d5x_macros.cfg",))
    assert (
        ps.index("VARIABLE=started VALUE=0")
        < ps.index("_DX_TOP_START")
        < ps.index("DX_CAL_CENTER")
        < ps.index("VARIABLE=started VALUE=1")
    )
    assert "VARIABLE=started VALUE=0" in macro("PRINT_END", ("d5x_macros.cfg",))
    assert "VARIABLE=started VALUE=0" in macro(
        "DX_PLOT_START", ("d5x_pen.cfg",)
    )


def top(ok, spread):
    return {
        "save_variables": {
            "variables": {"d5x_top_ok": ok, "d5x_top_spread": spread}
        },
        "gcode_macro _DX_CAL": {"spread_max": 0.15},
    }


def test_turm_ok_misst_nicht_nochmal():
    out, err = run("_DX_TOP_RETRY", printer=top(1, 0.02))
    assert out == ["_DX_TOP_FINAL"] and not err
    assert run("_DX_TOP_FINAL", printer=top(1, 0.02)) == ([], [])


def test_turm_04mm_misst_nochmal_und_bricht_dann_ab():
    out, err = run("_DX_TOP_RETRY", printer=top(0, 0.4))
    assert (
        any(l.startswith("RESPOND TYPE=error") and "0.4 mm" in l for l in out)
        and "DX_CAL_TOP" in out
        and out[-1] == "_DX_TOP_FINAL"
    )
    out, err = run("_DX_TOP_FINAL", printer=top(0, 0.4))
    assert (
        out == ["TURN_OFF_HEATERS"]
        and err
        and err[0].startswith("Druck abgebrochen")
        and "0.4 mm" in err[0]
        and "0.15" in err[0]
    )


def test_print_start_nutzt_die_pruefung():
    assert "_DX_TOP_START" in macro("PRINT_START", ("d5x_macros.cfg",))
    assert [
        l.strip() for l in macro("_DX_TOP_START").splitlines() if l.strip()
    ] == ["DX_CAL_TOP", "_DX_TOP_RETRY"]
