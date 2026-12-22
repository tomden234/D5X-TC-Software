"""Tom 21.12. (Issue 43, App: "Knöpfe steuern wirklich, Makro LICHT_UMSCHALTEN"): die Handy-App sendet LICHT_UMSCHALTEN
und LICHT KANAL=.. WERT=..; im Klipper-Satz gab es beide nicht (Klipper: Unknown command). Offline-Prüfung der Vorlagen."""

import configparser
from pathlib import Path

import jinja2

BASE = Path(__file__).resolve().parents[2] / "config/d5x"
PINS = ["light_station", "light_cam_k1", "light_cam_k2", "light_chamber"]


def run(name, params, values):
    c = configparser.RawConfigParser()
    c.read([str(BASE / "d5x_lights.cfg")], encoding="utf-8")
    env = jinja2.Environment("{%", "%}", "{", "}", extensions=["jinja2.ext.do"])
    tpl = env.from_string(
        "\n".join(l.split("#")[0] for l in c.get(name, "gcode").splitlines())
    )
    printer = {"output_pin " + p: {"value": v} for p, v in zip(PINS, values)}
    err = []
    out = tpl.render(
        params=params,
        printer=printer,
        action_raise_error=lambda m: err.append(m) or "",
    )
    return [l.strip() for l in out.splitlines() if l.strip()], err


def test_umschalten_aus_wenn_irgendein_licht_an():
    assert run("gcode_macro LICHT_UMSCHALTEN", {}, [0, 0, 0, 0.6])[0] == [
        "LICHT WERT=0"
    ]


def test_umschalten_an_wenn_alles_aus():
    assert run("gcode_macro LICHT_UMSCHALTEN", {}, [0, 0, 0, 0])[0] == ["LICHT"]


def test_licht_szene_an_und_aus():
    assert run("gcode_macro LICHT", {}, [0] * 4)[0] == [
        "DX_LIGHT_SCENE NAME=normal"
    ]
    assert run("gcode_macro LICHT", {"WERT": "0"}, [0] * 4)[0] == [
        "DX_LIGHT_SCENE NAME=off"
    ]


def test_einzelne_kanaele_auch_alte_app_namen():
    assert run(
        "gcode_macro LICHT", {"KANAL": "kammer", "WERT": "0.8"}, [0] * 4
    )[0] == ["DX_LIGHT CHANNEL=light_chamber VALUE=0.8"]
    assert run("gcode_macro LICHT", {"KANAL": "decke", "WERT": "0"}, [0] * 4)[
        0
    ] == ["DX_LIGHT CHANNEL=light_chamber VALUE=0.0"]
    assert run("gcode_macro LICHT", {"KANAL": "ring", "WERT": "0.3"}, [0] * 4)[
        0
    ] == [
        "DX_LIGHT CHANNEL=light_cam_k1 VALUE=0.3",
        "DX_LIGHT CHANNEL=light_cam_k2 VALUE=0.3",
    ]


def test_unbekannter_kanal_meldet_fehler():
    assert run("gcode_macro LICHT", {"KANAL": "quatsch"}, [0] * 4)[1]
