"""Pemeriksaan isi bersama: placeholder, instansi nyata, dan kebebasan fiksi."""

import pytest

from dalang import fakta


@pytest.mark.parametrize("teks", ["Harganya [HARGA] saja", "Halo [NAMA TOKOH]", "[ISI nanti]"])
def test_placeholder_ditolak(teks, tmp_path):
    assert any("placeholder" in x for x in fakta.cek_teks(teks, tmp_path))


@pytest.mark.parametrize("teks", ["Katanya bupati yang nyuri galonnya", "Dinas kebersihan bohong", "Polsek tidur semua"])
def test_instansi_dan_pejabat_nyata_ditolak_di_semua_seri(teks, tmp_path):
    for pilar in ("skit", "fakta", "lore"):
        assert any("instansi" in x for x in fakta.cek_teks(teks, tmp_path, pilar=pilar))


@pytest.mark.parametrize("teks", [
    "Kata Ujang lakban itu 90% air.", "Galon termurah nomor satu se-gang!", "Gratis curhat, bayarnya pakai mie.",
    "Pak RT Rapat bikin rapat tentang rapat.", "Hansip Merem siaga 24 jam, 23 jamnya tidur."])
def test_klaim_ngawur_tokoh_adalah_fiksi(teks, tmp_path):
    assert fakta.cek_teks(teks, tmp_path, pilar="skit") == []


def test_berkas_fakta_rusak_dianggap_kosong(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "fakta.yaml").write_text("terverifikasi: [rusak", encoding="utf-8")
    assert fakta.fakta_terverifikasi(tmp_path) == []
