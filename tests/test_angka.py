"""Angka di seri `fakta` hanya boleh yang tercatat beserta sumbernya; skit dan lore fiksi, angkanya bebas."""

import pytest
import yaml

from dalang import fakta


@pytest.fixture
def akar(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "fakta.yaml").write_text(yaml.safe_dump({"terverifikasi": [
        {"teks": "Gurita punya 3 jantung.", "sumber": "https://contoh.id/gurita", "tanggal_cek": "2026-12-23"},
        {"teks": "Semut tidur 250 kali sehari."}]}), encoding="utf-8")        # tanpa sumber: tidak dihitung
    return tmp_path


def ditolak(teks, akar, pilar="fakta"):
    return any("angka" in x for x in fakta.cek_teks(teks, akar, pilar=pilar))


@pytest.mark.parametrize("teks", [
    "Cuma 1 jam.", "Naik 50% tiap malam.", "Jaraknya 25 km.", "Ada 300 orang.", "Sampai dalam sepuluh menit.", "Tiga jam penuh.",
    "Gurita punya 9 jantung.", "Semut tidur 250 kali sehari.", "Sejak 2012 begitu."])
def test_angka_tanpa_sumber_ditolak_di_seri_fakta(teks, akar):
    assert ditolak(teks, akar)
    assert not ditolak(teks, akar, "skit") and not ditolak(teks, akar, "lore")


@pytest.mark.parametrize("teks", [
    "Gurita punya 3 jantung.", "halaman 1: GURITA", "2", "2/5", "1. Lihat\n2) Catat", "#fakta2026", "Satu orang percaya, Euis tidak.",
    "halaman 2: Kata Ujang / 1 / Buka galon"])
def test_angka_bersumber_dan_penomoran_boleh(teks, akar):
    assert not ditolak(teks, akar)


def test_tanpa_berkas_fakta_semua_angka_ditolak(tmp_path):
    assert ditolak("Gurita punya 3 jantung.", tmp_path)
