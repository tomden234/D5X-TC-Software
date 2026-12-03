# D5X: tests of the KI setup helper (AP5) - no network access.
# SPDX-License-Identifier: AGPL-3.0-or-later
import hashlib
import zipfile

import pytest

from d5x_segment import config, setup_env


def test_plan_on_empty_home(tmp_path, monkeypatch):
    monkeypatch.setenv("D5X_SEGMENT_HOME", str(tmp_path))
    assert setup_env.plan("cpu") == ["packages:cpu", "code", "weights"]
    assert config.data_dir() == tmp_path


def test_install_command_uv_and_pip(tmp_path):
    cmd = setup_env.install_command(["torch"], setup_env.TORCH_INDEX["cuda"], "uv.exe", "py.exe", tmp_path)
    assert cmd[:3] == ["uv.exe", "pip", "install"] and "--target" in cmd and cmd[-1] == "torch"
    assert cmd[cmd.index("--index-url") + 1].endswith("/cu128")
    cmd = setup_env.install_command(["numpy"], None, None, "py.exe", tmp_path)
    assert cmd[:4] == ["py.exe", "-m", "pip", "install"] and "--index-url" not in cmd


def test_extract_geosam2_filters_and_blocks_traversal(tmp_path):
    zp = tmp_path / "g.zip"
    with zipfile.ZipFile(zp, "w") as z:
        z.writestr("GeoSAM2-abc/sam2/__init__.py", "x")
        z.writestr("GeoSAM2-abc/sam2/configs/geosam2.yaml", "y")
        z.writestr("GeoSAM2-abc/LICENSE", "apache")
        z.writestr("GeoSAM2-abc/example/sample_00/mesh.glb", "big")
        z.writestr("GeoSAM2-abc/sam2/_C.pyd", "bin")
    n = setup_env.extract_geosam2(zp, tmp_path / "code")
    assert n == 3
    assert (tmp_path / "code" / "sam2" / "configs" / "geosam2.yaml").exists()
    assert not (tmp_path / "code" / "example").exists()
    evil = tmp_path / "e.zip"
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr("GeoSAM2-abc/sam2/../../../evil.py", "x")
    with pytest.raises(RuntimeError):
        setup_env.extract_geosam2(evil, tmp_path / "code2")


def test_sha256_and_pinned_weights(tmp_path):
    f = tmp_path / "a.bin"
    f.write_bytes(b"d5x")
    assert setup_env.sha256_of(f) == hashlib.sha256(b"d5x").hexdigest()
    size, sha = config.GEOSAM2_WEIGHTS["geosam2.pt"]
    assert size == 615627435 and len(sha) == 64
    assert config.GEOSAM2_HF_REVISION in setup_env.WEIGHTS_URL
    assert config.GEOSAM2_COMMIT in setup_env.CODE_URL
