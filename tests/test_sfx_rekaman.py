"""Efek suara rekaman (paket Sonniss) menggantikan bunyi sintesis bila berkasnya tercatat dan ada."""

import shutil

import numpy as np
import pytest

from autoreels.musik_sintesis import SFX_KINDS, sfx_track, validate_score
from autoreels.render.sfx import SR, _write
from racik import musik, sfx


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


def test_nyerosot_sepanjang_geraknya():
    for lama in (0.6, 1.4):
        keras = np.abs(sfx_track([{"t": 1.0, "jenis": "nyerosot", "lama": lama}], 4.0)[:, 0])
        aktif = np.nonzero(keras > 0.01)[0] / SR
        assert aktif[0] == pytest.approx(1.0, abs=0.1) and aktif[-1] == pytest.approx(1.0 + lama, abs=0.1)
    assert musik._cek({"sfx": [{"t": 1, "jenis": "nyerosot", "lama": 1.4}]}, False) == []
    assert musik._cek({"sfx": [{"t": 1, "jenis": "nyerosot", "lama": 9}]}, False)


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


def test_semua_jenis_berbunyi_tanpa_rekaman():
    for jenis in SFX_KINDS:
        assert np.abs(sfx_track([{"t": 0.5, "jenis": jenis}], 3.0)).max() > 0.1, jenis
    keras = np.abs(sfx_track([{"t": 1.0, "jenis": "jatuh", "lama": 1.5}], 4.0)[:, 0])
    aktif = np.nonzero(keras > 0.01)[0] / SR
    assert aktif[0] == pytest.approx(1.0, abs=0.1) and aktif[-1] == pytest.approx(2.5, abs=0.12)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="butuh ffmpeg")
def test_bunyi_cc0_ikut_git_dan_terpakai():
    ada = sfx.bank()
    for jenis in ("gedebuk", "chat", "turun", "level", "salah"):
        assert ada[jenis] and np.abs(sfx_track([{"t": 0.2, "jenis": jenis}], 2.0, ada)).max() > 0.3, jenis
    assert all("CC0" in b["lisensi"] for b in sfx._baris(sfx.DIR) if b["berkas"].startswith("cc0/"))
