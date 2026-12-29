"""Potongan lagu untuk satu adegan (`sisipan` di musik.json)."""
import subprocess

import numpy as np
import pytest

from racik import musik, paths


def _nada(f, hz, detik):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f={hz}:d={detik}", "-ar", "48000", "-ac", "2", str(f)], check=True)


def _puncak(y, sr, a, b):
    x = y[int(a * sr):int(b * sr), 0]
    return float(np.abs(np.fft.rfft(x)).argmax() * sr / len(x))


def test_sisipan_mengganti_musik_hanya_selama_adegannya(tmp_path):
    paths.apply_autoreels_paths()
    from autoreels.render.sfx import SR, _read

    _nada(tmp_path / "musik.wav", 300, 8)
    _nada(tmp_path / "lagu.wav", 1000, 5)
    musik._sisipkan(tmp_path / "musik.wav", [{"berkas": "lagu.wav", "t": 3, "lama": 2}], tmp_path, 8, True)
    y = _read(tmp_path / "musik.wav")
    assert [round(_puncak(y, SR, a, a + 1), -1) for a in (1, 3.5, 6)] == [300, 1000, 300]


def test_sisipan_tanpa_berkas_atau_salah_isi_ditolak(tmp_path):
    _nada(tmp_path / "musik.wav", 300, 2)
    with pytest.raises(musik.MusikGagal, match="tidak ada"):
        musik._sisipkan(tmp_path / "musik.wav", [{"berkas": "x.wav", "t": 0, "lama": 1}], tmp_path, 2, True)
    assert musik._cek({"sisipan": [{"berkas": "../x.wav", "t": 0, "lama": 1}]}, False)
    assert musik._cek({"sisipan": [{"berkas": "x.wav", "t": 0, "lama": 60}]}, False)
    assert musik._cek({"sisipan": [{"t": 0, "lama": 1}]}, False)
    assert not musik._cek({"sisipan": [{"berkas": "x.wav", "t": 0, "lama": 9}]}, False)


def test_pudar_dan_geser_hanya_mengenai_musik_latar(tmp_path):
    paths.apply_autoreels_paths()
    from autoreels.render.sfx import SR, _read

    _nada(tmp_path / "lagu.wav", 1000, 5)
    keras = {}
    for nama, tambahan in (("biasa", {}), ("kecil", {"pudar": [1, 1], "geser_db": -6})):
        _nada(tmp_path / f"{nama}.wav", 300, 10)
        score = {"sisipan": [{"berkas": "lagu.wav", "t": 4, "lama": 2}], **tambahan}
        assert not musik._cek(score, False) and musik.olah(tmp_path / f"{nama}.wav", score, tmp_path, 10, True)
        y = _read(tmp_path / f"{nama}.wav")
        keras[nama] = lambda a, b, y=y: float(np.sqrt((y[int(a * SR):int(b * SR)] ** 2).mean()))
    b, k = keras["biasa"], keras["kecil"]
    assert abs(k(2, 2.8) / b(2, 2.8) - 0.5) < 0.02                       # musik latar turun 6 dB
    assert abs(k(4.5, 5.5) / b(4.5, 5.5) - 1) < 0.02                     # potongan lagu tetap
    assert k(0, 0.2) < 0.2 * k(2, 2.8) and k(9.8, 10) < 0.2 * k(2, 2.8)  # masuk dan keluar pelan
    assert k(6.1, 6.3) < 0.4 * k(7.5, 8.5)
    assert musik._cek({"pudar": [1]}, False) and musik._cek({"geser_db": 6}, False)
