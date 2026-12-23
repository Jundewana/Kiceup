"""Efek suara rekaman (paket Sonniss) menggantikan bunyi sintesis bila berkasnya tercatat dan ada."""

import shutil

import numpy as np
import pytest

from autoreels.musik_sintesis import SFX_KINDS, sfx_track, validate_score
from autoreels.render.sfx import SR, _write
from racik import sfx


def _bunyi(path, hening=0.0, detik=0.2):
    """Nada dengan puncak di tengah, didahului `hening` detik sunyi."""
    n = int(SR * detik)
    t = np.arange(n) / SR
    mono = np.sin(2 * np.pi * 440 * t) * np.sin(np.pi * t / detik)
    mono = np.concatenate([np.zeros(int(SR * hening)), mono])
    _write(path, np.stack([mono, mono], axis=1))


def test_jenis_baru_sah_dan_berbunyi_tanpa_rekaman():
    peristiwa = [{"t": 0.5, "jenis": "kertas"}, {"t": 1.5, "jenis": "lucu"}]
    assert {"kertas", "lucu"} <= set(SFX_KINDS)
    assert validate_score({"bpm": 100, "sfx": peristiwa}) == []
    assert np.abs(sfx_track(peristiwa, 3.0)).max() > 0.1


def test_bank_hanya_memuat_berkas_yang_tercatat(tmp_path):
    (tmp_path / "rekaman").mkdir()
    for nama in ("pop_1.wav", "liar.wav"):
        _bunyi(tmp_path / "rekaman" / nama)
    (tmp_path / "LICENSES.csv").write_text(
        "berkas,jenis,asal\nrekaman/pop_1.wav,pop,A.wav\nrekaman/hilang.wav,pop,B.wav\n", encoding="utf-8")
    assert sfx.bank(tmp_path) == {"pop": [tmp_path / "rekaman" / "pop_1.wav"]}


def test_varian_bergantian_dan_puncak_whoosh_tepat_di_titik(tmp_path):
    pendek, panjang = tmp_path / "a.wav", tmp_path / "b.wav"
    _bunyi(pendek, detik=0.2)
    _bunyi(panjang, detik=0.6)
    trek = sfx_track([{"t": 1.0, "jenis": "whoosh"}, {"t": 3.0, "jenis": "whoosh"}], 5.0,
                     {"whoosh": [pendek, panjang]})
    keras = np.abs(trek[:, 0])
    for t, detik in ((1.0, 0.2), (3.0, 0.6)):
        awal, akhir = int((t - 0.5) * SR), int((t + 0.5) * SR)
        aktif = np.nonzero(keras[awal:akhir] > 0.05)[0]
        assert abs((awal + keras[awal:akhir].argmax()) / SR - t) < 0.02
        assert (aktif[-1] - aktif[0]) / SR == pytest.approx(detik, abs=0.08)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="butuh ffmpeg")
def test_siapkan_memotong_hening_awal_dari_paket(tmp_path):
    paket, tujuan = tmp_path / "paket", tmp_path / "sfx"
    _bunyi(paket / "Pustaka A" / "Pop.wav", hening=0.4)
    tujuan.mkdir()
    (tujuan / "LICENSES.csv").write_text(
        "berkas,jenis,asal\nrekaman/pop_1.wav,pop,Pustaka A/Pop.wav\nrekaman/x.wav,pop,Tidak/Ada.wav\n", encoding="utf-8")
    dibuat, hilang = sfx.siapkan(paket, tujuan)
    assert dibuat == ["rekaman/pop_1.wav"] and hilang == ["Tidak/Ada.wav"]
    data = sfx_track([{"t": 0.0, "jenis": "pop"}], 1.0, sfx.bank(tujuan))
    assert np.nonzero(np.abs(data[:, 0]) > 0.05)[0][0] / SR < 0.05
