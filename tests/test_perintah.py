"""Tahap 1: perintah tetap dari Telegram/Discord. Hanya daftar perintah; yang memakai kuota Claude dikonfirmasi dulu;
persetujuan tidak bisa lewat perintah."""

import json

import pytest
from test_keputusan import Pekerja, ke_tayang, minggu

from dalang import antrean, asal, perintah, revisi
from dalang.schemas import Status

W = "2026-W49"


def tulis_json(p, d):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d), encoding="utf-8")


def naskah_lolos(tmp_path, tid):
    d = tmp_path / "data" / "tasks" / tid
    tulis_json(d / "kreatif.json", {"hook": "x", "struktur": [{"durasi_detik": 3}]})
    tulis_json(d / "qa.json", {"lolos": True, "tahap": "naskah", "skor_qa": 5})


def test_minggu_yang_sudah_lewat_ditolak_sebelum_riset(tmp_path):
    from datetime import datetime

    b = perintah.jalankan(tmp_path, "/senin w50", {}, kini=datetime(2026, 12, 15, 9).timestamp())
    assert "sudah lewat" in b.teks and "2026-W51" in b.teks and not b.tombol


class Chat:
    """Satu percakapan admin dengan Dalang."""

    def __init__(self, tmp_path):
        self.root, self.state, self.p, self.kini = tmp_path, {}, Pekerja(), 1000.0

    def kirim(self, teks):
        return perintah.jalankan(self.root, teks, self.state, kini=self.kini, **self.p.kw())

    def tekan(self, balasan, aksi="y"):
        data = dict((a, d) for _, d, a in balasan.tombol)[aksi]
        return perintah.konfirmasi(self.root, data, self.state, kini=self.kini, **self.p.kw())


@pytest.fixture
def chat(tmp_path):
    b = minggu(tmp_path)
    c = Chat(tmp_path)
    c.board = b
    return c


def disetujui(chat, tid="T49-02", naskah=True):
    chat.board.set_status(tid, Status.disetujui)
    if naskah:
        naskah_lolos(chat.root, tid)


@pytest.mark.parametrize("teks", ["pesan acak", "tolong dong", "", "   "])
def test_bukan_perintah_diabaikan(chat, teks):
    assert chat.kirim(teks) is None


@pytest.mark.parametrize("teks", ["/entah", "!musnahkan semua"])
def test_perintah_tak_dikenal_diberi_petunjuk(chat, teks):
    assert "bantuan" in chat.kirim(teks).teks.lower()


@pytest.mark.parametrize("teks", ["/bantuan", "bantuan", "!bantuan", "/help", "/start"])
def test_bantuan_menyebut_perintah_dan_bahwa_persetujuan_lewat_tombol(chat, teks):
    t = chat.kirim(teks).teks
    for kata in ("status", "naskah", "video", "revisi", "ulang", "kirim", "tombol"):
        assert kata in t


@pytest.mark.parametrize("teks", ["/setuju T49-02", "setuju T49-02", "/batal T49-02", "/approve T49-02"])
def test_tidak_ada_perintah_yang_menyetujui(chat, teks):
    balasan = chat.kirim(teks)
    assert balasan is None or not balasan.tombol
    assert chat.board.get("T49-02").status == Status.direncanakan


def test_status_menyebut_tiap_konten_dan_pekerjaannya(chat):
    disetujui(chat, naskah=False)
    antrean.antrekan("naskah", "T49-02", chat.root)
    t = chat.kirim("/status").teks
    assert "T49-01" in t and "Direncanakan" in t and "T49-02" in t and "menunggu giliran" in t and W in t


def test_naskah_langsung_dikerjakan_tanpa_konfirmasi(chat):
    disetujui(chat, naskah=False)
    b = chat.kirim("/naskah t49-02")
    assert not b.tombol and "T49-02" in b.teks and chat.p.dipanggil == ["cepat"]
    assert [j["kunci"] for j in antrean.semua(chat.root)] == ["naskah-T49-02"]


def test_naskah_yang_selesai_dikabarkan_sekali(chat):
    disetujui(chat, naskah=False)
    chat.kirim("/naskah T49-02")
    assert perintah.kabar_selesai(chat.root, chat.state) == []
    p = chat.root / "data" / "jobs" / "naskah-T49-02.json"
    tulis_json(p, {**json.loads(p.read_text(encoding="utf-8")), "status": "selesai"})
    (kabar,) = perintah.kabar_selesai(chat.root, chat.state)
    assert "T49-02" in kabar and "selesai" in kabar and perintah.kabar_selesai(chat.root, chat.state) == []


def test_video_dikonfirmasi_dulu(chat):
    disetujui(chat)
    b = chat.kirim("/video T49-02")
    assert "kuota" in b.teks.lower() and [a for _, _, a in b.tombol] == ["y", "n"]
    assert revisi.baca("T49-02", chat.root) is None and chat.p.dipanggil == []          # belum dikerjakan
    assert all(len(d.encode()) <= 64 for _, d, _ in b.tombol)
    pesan = chat.tekan(b)
    assert "T49-02" in pesan and revisi.baca("T49-02", chat.root)["mode"] == "buat" and chat.p.dipanggil == ["video"]
    assert "sudah" in chat.tekan(b).lower() and chat.p.dipanggil == ["video"]           # sekali pakai


def test_konfirmasi_bisa_dibatalkan(chat):
    disetujui(chat)
    b = chat.kirim("/video T49-02")
    assert "dibatalkan" in chat.tekan(b, "n").lower()
    assert revisi.baca("T49-02", chat.root) is None


def test_konfirmasi_kedaluwarsa(chat):
    disetujui(chat)
    b = chat.kirim("/video T49-02")
    chat.kini += perintah.BERLAKU + 1
    assert "kedaluwarsa" in chat.tekan(b).lower() and revisi.baca("T49-02", chat.root) is None


def test_keadaan_berubah_sebelum_dikonfirmasi(chat):
    disetujui(chat)
    b = chat.kirim("/video T49-02")
    chat.board.cancel("T49-02", "operator")
    assert "berubah" in chat.tekan(b).lower() and chat.p.dipanggil == []


@pytest.mark.parametrize("teks, pesan", [
    ("/video T49-99", "tidak ada"), ("/video ../x", "ID"), ("/video T49-02", "Direncanakan"),
    ("/naskah T49-02", "Direncanakan"), ("/revisi T49-02", "Direncanakan"), ("/revisi T49-02 ganti", "Direncanakan"),
])
def test_perintah_yang_tidak_bisa_dijelaskan(chat, teks, pesan):
    b = chat.kirim(teks)
    assert pesan in b.teks and not b.tombol and chat.p.dipanggil == []


def test_revisi_video_yang_menunggu_persetujuan(chat):
    ke_tayang(chat.root, chat.board, "T49-02")
    b = chat.kirim("/revisi T49-02 warna lebih   terang")
    assert "warna lebih terang" in b.teks and chat.board.get("T49-02").status == Status.siap_disetujui
    chat.tekan(b)
    t = chat.board.get("T49-02")
    assert t.status == Status.revisi_edit and "warna lebih terang" in t.catatan
    assert revisi.baca("T49-02", chat.root)["catatan"] == "warna lebih terang" and chat.p.dipanggil == ["video"]


@pytest.mark.parametrize("awal", [Status.terjadwal, Status.revisi_edit])
def test_revisi_boleh_dari_terjadwal_atau_revisi_edit(chat, awal):
    ke_tayang(chat.root, chat.board, "T49-02")
    chat.board.set_status("T49-02", awal)
    chat.tekan(chat.kirim("/revisi T49-02 ganti latar"))
    assert chat.board.get("T49-02").status == Status.revisi_edit and revisi.baca("T49-02", chat.root)["catatan"] == "ganti latar"


def test_video_dirender_ulang_sebelum_dikonfirmasi(chat):
    reel = ke_tayang(chat.root, chat.board, "T49-02")
    b = chat.kirim("/revisi T49-02 ganti latar")
    reel.write_bytes(b"render baru")
    assert "berubah" in chat.tekan(b).lower() and chat.board.get("T49-02").status == Status.siap_disetujui


def test_ulang_naskah_langsung_ulang_video_dikonfirmasi(chat):
    disetujui(chat, "T49-02", naskah=False)
    tulis_json(chat.root / "data" / "jobs" / "naskah-T49-02.json", {"kunci": "naskah-T49-02", "jenis": "naskah", "sasaran": "T49-02",
               "status": "gagal", "pesan": "kuota habis", "diminta": 1})
    assert not chat.kirim("/ulang T49-02").tombol and chat.p.dipanggil == ["cepat"]
    disetujui(chat, "T49-03")
    tulis_json(chat.root / "data" / "tasks" / "T49-03" / "revisi.json", {"id": "T49-03", "mode": "buat", "status": "gagal",
               "pesan": "kuota habis", "diminta": 1})
    b = chat.kirim("/ulang T49-03")
    assert b.tombol
    chat.tekan(b)
    assert revisi.baca("T49-03", chat.root)["status"] == "antre"


def test_ulang_permintaan_yang_ditolak_minta_diganti(chat):
    ke_tayang(chat.root, chat.board, "T49-02")
    chat.board.set_status("T49-02", Status.revisi_edit)
    tulis_json(chat.root / "data" / "tasks" / "T49-02" / "revisi.json", {"id": "T49-02", "mode": "revisi", "status": "gagal",
               "pesan": "TIDAK BISA: fakta belum dikonfirmasi", "diminta": 1})
    b = chat.kirim("/ulang T49-02")
    assert not b.tombol and "/edit T49-02" in b.teks


def test_ulang_tanpa_kegagalan(chat):
    assert "tidak ada" in chat.kirim("/ulang T49-02").teks


# ------------------------------------------------------------ menu, templat, dan pilihan
def test_edit_sama_dengan_revisi(chat):
    ke_tayang(chat.root, chat.board, "T49-02")
    chat.tekan(chat.kirim("/edit T49-02 latar lebih terang"))
    assert revisi.baca("T49-02", chat.root)["catatan"] == "latar lebih terang"


def test_menu_hanya_berisi_perintah_yang_dikenal():
    nama = [n for n, _ in perintah.MENU]
    assert nama == ["status", "senin", "tanya", "naskah", "lagu", "video", "edit", "ulang", "loloskan", "kirim", "buat", "tambah", "ubah", "batalkan", "hapus", "pulihkan",
                    "pelajaran", "bantuan"]
    assert all(n in perintah.KATA and 3 <= len(d) <= 100 for n, d in perintah.MENU)


def test_tanpa_id_menawarkan_pilihan_konten(chat):
    disetujui(chat, "T49-02")
    disetujui(chat, "T49-03", naskah=False)
    b = chat.kirim("/video")
    assert [(d, a) for _, d, a in b.tombol] == [("q:video:T49-02", "pilih")]
    assert b.tombol[0][0].startswith("T49-02") and "video T49-02" in b.teks
    assert [d for _, d, _ in chat.kirim("/naskah").tombol] == ["q:naskah:T49-02", "q:naskah:T49-03"]
    assert all(len(d.encode()) <= 64 for _, d, _ in b.tombol)
    assert chat.p.dipanggil == []


def test_tanpa_pilihan_dijelaskan(chat):
    b = chat.kirim("/edit")
    assert not b.tombol and "Tidak ada" in b.teks


def pilih(chat, data):
    return perintah.pilih(chat.root, data, chat.state, kini=chat.kini, **chat.p.kw())


def test_memilih_konten_menjalankan_perintahnya(chat):
    disetujui(chat, "T49-02")
    b = pilih(chat, "q:video:T49-02")
    assert [a for _, _, a in b.tombol] == ["y", "n"]                       # tetap dikonfirmasi
    assert pilih(chat, "q:hapus:T49-02").teks and pilih(chat, "sembarang").tombol == []


def test_memilih_edit_meminta_catatan(chat):
    ke_tayang(chat.root, chat.board, "T49-02")
    b = pilih(chat, "q:revisi:T49-02")
    assert b.minta_catatan == "T49-02" and not b.tombol and "edit T49-02" in b.teks
    assert chat.kirim("/edit T49-02").minta_catatan == "T49-02"


def test_hasil_dikirim_ke_platform_peminta(chat):
    ke_tayang(chat.root, chat.board, "T49-02")
    b = perintah.jalankan(chat.root, "/edit T49-02 ganti", chat.state, dari="discord", **chat.p.kw())
    assert asal.baca(chat.root) == {}                                      # belum diminta sampai dikonfirmasi
    perintah.konfirmasi(chat.root, b.tombol[0][1], chat.state, dari="discord", **chat.p.kw())
    assert asal.baca(chat.root) == {"T49-02": "discord"}


def test_naskah_dari_chat_mencatat_peminta(chat):
    disetujui(chat, naskah=False)
    perintah.jalankan(chat.root, "naskah T49-02", chat.state, dari="telegram", **chat.p.kw())
    assert asal.baca(chat.root) == {"T49-02": "telegram"}


def test_kirim_membawa_yang_menunggu_ke_platform_ini(chat):
    ke_tayang(chat.root, chat.board, "T49-02")
    asal.catat(chat.root, "T49-02", "discord")
    perintah.jalankan(chat.root, "kirim", chat.state, dari="telegram", **chat.p.kw())
    assert asal.baca(chat.root)["T49-02"] == "telegram"


def test_kirim_ulang_yang_menunggu(chat):
    chat.state["terkirim"] = {"rencana:T49-01": "abc", "gagal:x": "1"}
    b = chat.kirim("/kirim")
    assert chat.state["terkirim"] == {"gagal:x": "1"} and "7" in b.teks
