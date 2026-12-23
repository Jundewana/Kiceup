"""Batalkan rencana dari chat dan tahun pada minggu (laporan operator 14 Des 2026)."""
from datetime import date

import pytest
from test_keputusan import minggu
from test_perintah import Chat

from dalang import antrean, chat, perintah
from dalang.schemas import Status

HARI = date(2026, 12, 14)
W = "2026-W49"


@pytest.fixture
def obrol(tmp_path):
    b = minggu(tmp_path)
    c = Chat(tmp_path)
    c.board = b
    return c


def bebas(c, teks):
    """Kalimat tanpa tanda perintah: hanya diurai bila bot memasang pemaham, tetapi yang jelas tidak boleh sampai ke model."""
    return perintah.jalankan(c.root, teks, c.state, kini=c.kini, pahami=lambda t: pytest.fail("tidak perlu model"), **c.p.kw())


def aktif(c):
    return [t.id for t in c.board.list(minggu=W) if t.status != Status.dibatalkan]


@pytest.fixture
def pekerja_hidup(monkeypatch):
    """Tanpa ini pekerjaan "bekerja" di tes dianggap ditinggal mati (tidak ada pekerja yang memegang gembok)."""
    monkeypatch.setattr(antrean, "keadaan", lambda kunci, root, kini=None: antrean._baca_json(antrean._berkas(kunci, root)))


@pytest.mark.parametrize("teks", [f"/batalkan {W}", "/batalkan W49", "/batalkan w49 2026", "tolong batalkan rencana w49",
                                  "batalin jadwal minggu w49 dong"])
def test_batalkan_satu_minggu_lewat_tombol(obrol, teks):
    ids = aktif(obrol)
    b = obrol.kirim(teks) if teks.startswith("/") else bebas(obrol, teks)
    assert [a for _, _, a in b.tombol] == ["y", "n"] and aktif(obrol) == ids          # ditanya dulu
    assert "Dibatalkan" in obrol.tekan(b) or aktif(obrol) == []
    assert aktif(obrol) == []


def test_tidak_jadi_membiarkan_rencana(obrol):
    ids = aktif(obrol)
    b = obrol.kirim("/batalkan W49")
    assert "tidak jadi dibatalkan" in obrol.tekan(b, "n") and aktif(obrol) == ids


def test_batalkan_tanpa_sasaran_tidak_dianggap_perintah(obrol):
    b = obrol.kirim("batalkan")                                                       # itu urung, bukan batalkan rencana
    assert b is None or not b.tombol


def test_menghentikan_jadwal_yang_sedang_disusun(obrol, pekerja_hidup):
    antrean.antrekan("minggu", "2027-W05", obrol.root)
    b = bebas(obrol, "tolong batalkan rencana 205")                                   # salah ketik: hanya satu yang disusun
    assert b.teks.startswith("Maksudnya 2027-W05")
    assert "dihentikan" in obrol.tekan(b)
    assert antrean.keadaan("minggu-2027-W05", obrol.root)["status"] == "dibatalkan"


def test_yang_sedang_jalan_berhenti_sebelum_langkah_berikutnya(tmp_path, pekerja_hidup):
    antrean.antrekan("minggu", "2027-W05", tmp_path)
    dipanggil = []

    def perintah_tiruan(args, *a, **kw):
        dipanggil.append(args)
        antrean.batalkan("minggu-2027-W05", tmp_path)                                  # admin membatalkan saat langkah pertama jalan
        return 0, ""

    job = antrean.keadaan("minggu-2027-W05", tmp_path)
    antrean.kerjakan(job, tmp_path, perintah=perintah_tiruan, claude=lambda *a, **kw: pytest.fail("Claude tidak boleh dipanggil"))
    assert len(dipanggil) == 1
    assert antrean.keadaan("minggu-2027-W05", tmp_path)["status"] == "dibatalkan"


def test_minggu_yang_sedang_dihentikan_tidak_diantrekan_ulang(tmp_path, pekerja_hidup):
    antrean.antrekan("minggu", "2027-W05", tmp_path)
    job = antrean.keadaan("minggu-2027-W05", tmp_path)
    antrean._tulis(tmp_path, {**job, "status": "bekerja"})
    assert antrean.batalkan("minggu-2027-W05", tmp_path)
    with pytest.raises(antrean.AntreanGagal):
        antrean.antrekan("minggu", "2027-W05", tmp_path)
    antrean._tulis(tmp_path, {**job, "status": "dibatalkan"})
    assert antrean.antrekan("minggu", "2027-W05", tmp_path)["status"] == "antre"
    assert not antrean.diminta_batal("minggu-2027-W05", tmp_path)


@pytest.mark.parametrize("sebut, hasil", [("w05 2027", "2027-W05"), ("2027 w05", "2027-W05"), ("w53 2026", "2026-W53"),
                                          ("2027-W05", "2027-W05"), ("w53 2027", None)])
def test_tahun_sebelum_atau_sesudah_minggu(sebut, hasil):
    assert chat.minggu_iso(sebut, HARI) == hasil


def test_minggu_yang_tidak_ada_dijelaskan(obrol):
    obrol.kini = 1797206400.0                                                          # 14 Des 2026
    b = obrol.kirim("/senin buatkan w53 2027")
    assert "2027 tidak punya minggu 53" in b.teks and "2026-W53" in b.teks and not b.tombol
