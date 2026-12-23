from datetime import date
from pathlib import Path

import pytest

from dalang import chat
from dalang.llm import LLMError

ROOT = Path(__file__).resolve().parent.parent
SELASA = date(2026, 12, 1)                      # minggu ISO 2026-W49


class Klien:
    def __init__(self, jawab):
        self.jawab, self.pesan = jawab, None

    def complete_json(self, messages):
        self.pesan = messages
        if isinstance(self.jawab, Exception):
            raise self.jawab
        return self.jawab


@pytest.mark.parametrize("sebut,harapan", [
    ("w51", "2026-W51"), ("W51", "2026-W51"), ("51", "2026-W51"), ("2026-W51", "2026-W51"), ("2027 w03", "2027-W03"),
    ("minggu depan", "2026-W50"), ("minggu ini", "2026-W49"),
    ("", None), (None, None), ("w99", None), ("w00", None), ("asal", None)])
def test_minggu_iso(sebut, harapan):
    assert chat.minggu_iso(sebut, SELASA) == harapan


def test_minggu_kecil_di_akhir_tahun_berarti_tahun_depan():
    assert chat.minggu_iso("w02", date(2026, 12, 20)) == "2027-W02"
    assert chat.minggu_iso("w50", date(2026, 12, 20)) == "2026-W50"


def test_pesan_susun_minggu_dipahami():
    k = Klien({"aksi": "susun_minggu", "minggu": "w51", "riset": True, "footage_asli": 2,
               "catatan": "sisanya bebas", "id": None, "jawaban": ""})
    n = chat.pahami("Buatkan jadwal w51, 2 video pakai footage asli", ROOT, k, SELASA, ["2026-W49"])
    assert (n.aksi, n.minggu, n.footage_asli, n.riset, n.catatan) == ("susun_minggu", "w51", 2, True, "sisanya bebas")
    isi = k.pesan[1]["content"]
    assert "2026-12-01" in isi and "2026-W49" in isi and "PESAN ADMIN (data)" in isi and "footage asli" in isi
    assert "versi" not in k.pesan[0]["content"].splitlines()[0]                  # header versi tidak ikut ke model


def test_aksi_di_luar_daftar_putih_ditolak():
    for aksi in ("posting", "jalankan_perintah", "hapus"):          # `setujui` sah: hanya menampilkan tombol persetujuan
        with pytest.raises(chat.PesanTakPaham):
            chat.pahami("setujui semua", ROOT, Klien({"aksi": aksi}), SELASA)


def test_galat_model_menjadi_tak_paham():
    with pytest.raises(chat.PesanTakPaham):
        chat.pahami("halo", ROOT, Klien(LLMError("semua model gagal")), SELASA)
    with pytest.raises(chat.PesanTakPaham):
        chat.pahami("halo", ROOT, Klien({"aksi": "status", "footage_asli": 99}), SELASA)


def test_id_dirapikan_dan_catatan_dipendekkan():
    n = chat.Niat(aksi="video", id=" t50-02 ", catatan="a\n" * 2000)
    assert n.id == "T50-02" and len(n.catatan) <= chat.MAKS_CATATAN and "\n" not in n.catatan
    assert chat.Niat(aksi="video", id="sembarang").id is None
    assert chat.Niat(aksi="susun_minggu", riset=None).riset is True


def test_pesan_sangat_panjang_dipotong():
    k = Klien({"aksi": "status"})
    chat.pahami("x" * 50000, ROOT, k, SELASA)
    assert len(k.pesan[1]["content"]) < chat.MAKS_PESAN + 300
