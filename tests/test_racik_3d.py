"""Video 3D dirender dengan mesin gambar yang sanggup WebGL; video 2D tetap seperti semula."""

import pytest

from racik import cli, paths


@pytest.mark.parametrize("isi, gl", [
    ("import {Panggung3D} from '../../kit3d';", "vulkan"),
    ("import {ThreeCanvas} from '@remotion/three';", "vulkan"),
    ("import {Label} from '../../kit';\n// gaya 3d semu dengan SVG", None),
])
def test_mesin_gambar_dari_isi_video(tmp_path, monkeypatch, isi, gl):
    folder = tmp_path / "src" / "videos" / "T99-01"
    folder.mkdir(parents=True)
    (folder / "Video.tsx").write_text("export const Video = () => null;", encoding="utf-8")
    (folder / "Adegan.tsx").write_text(isi, encoding="utf-8")
    monkeypatch.setattr(paths, "REMOTION", tmp_path)
    monkeypatch.delenv("RACIK_GL_3D", raising=False)
    assert cli.gl_3d("T99-01") == gl
    if gl:
        monkeypatch.setenv("RACIK_GL_3D", "swangle")
        assert cli.gl_3d("T99-01") == "swangle"
