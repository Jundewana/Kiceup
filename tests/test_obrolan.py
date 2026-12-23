"""Obrolan media sosial di brief Riset: platform yang diizinkan, tanggal dari tautan, basi, dan data pribadi."""

from datetime import date

import pytest

from dalang import brief
from tests.test_brief import tulis, varian

TIKTOK_BARU = "https://www.tiktok.com/@akun/video/7708258551516377145"       # 2026-11-15
TIKTOK_LAMA = "https://www.tiktok.com/@akun/video/7522050419900615944"       # 2025-07-01
X_BARU = "https://x.com/akun/status/2124367267230646395"                     # 2026-11-22
IG = "https://www.instagram.com/p/ContohPos/"


def obrolan(**kw):
    o = {"platform": "tiktok", "jenis": "pertanyaan", "teks": "Wisatawan bertanya apakah motor bisa diambil dekat stasiun.",
         "sumber": [TIKTOK_BARU], "bukti": "sedang", "pilar": "skit"}
    o.update(kw)
    return o


def muat(tmp_path, *daftar, **lain):
    return brief.parse(tulis(tmp_path, varian(obrolan=list(daftar), **lain)))[0]


@pytest.mark.parametrize("url, harap", [
    (TIKTOK_BARU, date(2026, 11, 15)), (TIKTOK_LAMA, date(2025, 7, 1)), (X_BARU, date(2026, 11, 22)),
    ("https://twitter.com/akun/status/2124367267230646395?s=20", date(2026, 11, 22)),
    (IG, None), ("https://www.youtube.com/watch?v=abc", None), ("https://www.tiktok.com/discover/sewa-motor", None),
    ("https://x.com/akun", None), ("https://x.com/akun/status/123", None),
])
def test_tanggal_dari_tautan(url, harap):
    assert brief.tanggal_dari_url(url) == harap


def test_obrolan_sah_dan_bisa_dirujuk(tmp_path):
    rek = [{"ide": "Reels jawab pertanyaan titik ambil motor", "pilar": "skit", "format": "reels_broll", "hook_contoh": "Ambil di mana?",
            "alasan": "Banyak ditanyakan", "rujukan": ["obrolan.0"]}]
    b = muat(tmp_path, obrolan(), obrolan(platform="instagram", sumber=[IG], bukti="lemah", jenis="format"), rekomendasi=rek)
    assert [o.platform.value for o in b.obrolan] == ["tiktok", "instagram"] and b.rekomendasi[0].rujukan == ["obrolan.0"]


@pytest.mark.parametrize("ubah, pesan", [
    (dict(platform="youtube"), "bukan tautan youtube"),                       # platform tidak cocok dengan tautan
    (dict(sumber=["https://contoh.id/artikel"]), "bukan tautan tiktok"),
    (dict(sumber=[TIKTOK_LAMA]), "basi"),
    (dict(tanggal_sumber="2026-11-29"), "tidak cocok dengan tautan"),
    (dict(platform="instagram", sumber=[IG], bukti="sedang"), "lemah"),       # tanggal tak diketahui
    (dict(platform="youtube", sumber=["https://youtu.be/abc"], tanggal_sumber="2025-01-10", bukti="lemah"), "basi"),
    (dict(teks="Akun @budi_bandung mengeluh motor telat diantar."), "data pribadi"),
    (dict(teks="Penanya meninggalkan nomor 0812-3456-7890 di komentar."), "data pribadi"),
    (dict(platform="reddit", sumber=["https://www.reddit.com/r/indonesia/x"]), "platform"),
])
def test_obrolan_ditolak(tmp_path, ubah, pesan):
    with pytest.raises(brief.BriefError, match=pesan):
        muat(tmp_path, obrolan(**ubah))


@pytest.mark.parametrize("url", ["https://www.threads.com/@akun/post/ContohPos", "https://www.threads.net/@akun/post/ContohPos"])
def test_threads_diterima_sebagai_bukti_lemah(tmp_path, url):
    b = muat(tmp_path, obrolan(platform="threads", sumber=[url], bukti="lemah", jenis="keluhan"))
    assert b.obrolan[0].platform.value == "threads"


@pytest.mark.parametrize("ubah, pesan", [
    (dict(sumber=["https://www.instagram.com/p/x/"]), "bukan tautan threads"),
    (dict(bukti="sedang"), "lemah"),                                          # tanggal tak diketahui
    (dict(tanggal_sumber="2025-01-10"), "basi"),
])
def test_threads_tunduk_pada_aturan_yang_sama(tmp_path, ubah, pesan):
    isi = dict(platform="threads", sumber=["https://www.threads.com/@akun/post/ContohPos"], bukti="lemah")
    with pytest.raises(brief.BriefError, match=pesan):
        muat(tmp_path, obrolan(**{**isi, **ubah}))


def test_tanggal_dari_tautan_boleh_ditulis_ulang_dan_angka_biasa_bukan_data_pribadi(tmp_path):
    b = muat(tmp_path, obrolan(tanggal_sumber="2026-11-15", teks="Tercatat 15.904 wisatawan disebut pada unggahan 2026-11-15."))
    assert b.obrolan[0].tanggal_sumber == "2026-11-15"


@pytest.mark.parametrize("url", ["https://medium.com/@a/tren", "https://dev.to/a/tren", "https://news.ycombinator.com/item?id=1",
                                 "https://old.reddit.com/r/x", "https://nama.substack.com/p/x"])
def test_forum_luar_negeri_ditolak_di_bagian_mana_pun(tmp_path, url):
    d = varian()
    d["tren_format"][0]["sumber"] = [url]
    with pytest.raises(brief.BriefError, match="tidak dipakai"):
        brief.parse(tulis(tmp_path, d))


def test_obrolan_saja_tetap_wajib_rekomendasi_dan_maks_lima(tmp_path):
    with pytest.raises(brief.BriefError, match="rekomendasi"):
        muat(tmp_path, obrolan(), tren_format=[], momen_musiman=[], rekomendasi=[])
    with pytest.raises(brief.BriefError, match="obrolan maks 5"):
        muat(tmp_path, *[obrolan() for _ in range(6)])
