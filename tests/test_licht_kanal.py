"""LICHT KANAL=… im Twin wie das Makro LICHT in Klipper (config/d5x/d5x_lights.cfg).

Vorher schaltete der Twin bei jedem LICHT-Befehl die ganze Szene (alle an / alle aus);
die Handy-App schaltet aber einzelne Kanäle (Station, K1, K2, Kammer) – Tom, Issue 43.
"""
from test_hub import client, gcode, objects  # noqa: F401  (Fixture)

PINS = ("light_station", "light_cam_k1", "light_cam_k2", "light_chamber")


def stand(c):
    st = objects(c, *("output_pin " + p for p in PINS))
    return {p: st["output_pin " + p]["value"] for p in PINS}


def test_licht_kanal_schaltet_nur_diesen_kanal(client):
    c, _ = client
    gcode(c, "LICHT WERT=0")
    assert set(stand(c).values()) == {0.0}
    gcode(c, "LICHT KANAL=k2 WERT=0.6")
    assert stand(c) == {"light_station": 0.0, "light_cam_k1": 0.0, "light_cam_k2": 0.6, "light_chamber": 0.0}
    gcode(c, "LICHT KANAL=kammer WERT=0.8")
    gcode(c, "LICHT KANAL=k2 WERT=0")
    assert stand(c) == {"light_station": 0.0, "light_cam_k1": 0.0, "light_cam_k2": 0.0, "light_chamber": 0.8}
    gcode(c, "LICHT KANAL=kamera WERT=0.5")
    assert stand(c)["light_cam_k1"] == stand(c)["light_cam_k2"] == 0.5
    gcode(c, "LICHT KANAL=alle WERT=0.3")
    assert set(stand(c).values()) == {0.3}


def test_licht_ohne_kanal_und_umschalten_wie_bisher(client):
    c, _ = client
    gcode(c, "LICHT")
    assert stand(c) == dict(zip(PINS, (0.2, 0.2, 0.2, 0.6)))           # Szene normal
    gcode(c, "LICHT_UMSCHALTEN")
    assert set(stand(c).values()) == {0.0}
    gcode(c, "LICHT_UMSCHALTEN")
    assert stand(c) == dict(zip(PINS, (0.2, 0.2, 0.2, 0.6)))


def test_licht_unbekannter_kanal_meldet_fehler(client):
    c, _ = client
    r = gcode(c, "LICHT KANAL=garage WERT=1")
    assert r.status_code >= 400 and "unbekannter Kanal" in r.text
