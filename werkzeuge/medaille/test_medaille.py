"""python -m pytest werkzeuge/medaille (braucht shapely, trimesh, mapbox_earcut, matplotlib)."""
import math
import zipfile

import medaille


def test_deckschicht_ist_voll_und_ohne_ueberlappung():
    f = medaille.flaechen()
    assert sorted(f) == sorted(medaille.FARBEN)
    assert math.isclose(sum(g.area for g in f.values()), math.pi * medaille.R**2, rel_tol=1e-3)
    namen = list(f)
    assert all(f[a].intersection(f[b]).area < 1e-6 for i, a in enumerate(namen) for b in namen[i + 1:])


def test_jedes_erreichbare_werkzeug_hat_ein_dichtes_teil(tmp_path):
    netze = medaille.schreiben(tmp_path / "m.3mf")
    assert sorted(platz for platz, _, _ in medaille.FARBEN.values()) == list(range(1, 9))
    assert {dock for _, dock, _ in medaille.FARBEN.values()} == {"T0", "T1", "T2", "T3", "T6", "T7", "T8", "T9"}
    assert all(t.is_watertight for m in netze.values() for t in m.split(only_watertight=False))
    namen = zipfile.ZipFile(tmp_path / "m.3mf").namelist()
    assert {"3D/3dmodel.model", "Metadata/model_settings.config", "Metadata/layer_config_ranges.xml"} <= set(namen)
