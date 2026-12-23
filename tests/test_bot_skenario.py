"""Skenario obrolan bot dari pemakaian sungguhan (Discord, 17 Des 2026): tambah konten, ID yang sudah dihapus, naskah panjang.

Semua dikenali program tanpa model (pemaham dibuat gagal bila dipanggil) dan tetap ditanya dulu lewat tombol."""
from datetime import datetime

import pytest
from test_keputusan import Pekerja, ke_tayang, minggu
from test_perintah import naskah_lolos

from dalang import arsip, perintah, tambah_chat
from dalang.schemas import Status

KINI = datetime(2026, 12, 3, 11, 21).timestamp()                # Kamis minggu W49 (papan uji = 2026-W49)


class Chat:
    def __init__(self, root):
        self.root, self.state, self.p, self.ditanya = root, {}, Pekerja(), []

    def pahami(self, teks):
        from dalang import chat
        self.ditanya.append(teks)
        return chat.Niat(aksi="lainnya", jawaban="(model)")

    def kirim(self, teks):
        return perintah.jalankan(self.root, teks, self.state, kini=KINI, dari="discord", pahami=self.pahami, **self.p.kw())

    def tekan(self, b, aksi="y"):
        return perintah.konfirmasi(self.root, dict((a, d) for _, d, a in b.tombol)[aksi], self.state, kini=KINI, **self.p.kw())


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setattr(perintah.konsultasi, "aktif", lambda: False)
    k = Chat(tmp_path)
    k.board = minggu(tmp_path)
    return k


# ---------------------------------------------------------------- tambah konten
def test_tangkapan_layar_tambah_konten_w52_ditanya_kurangnya(c):
    b = c.kirim("buatkan dong 1 tambahan konten untuk w49")
    assert "Konten baru untuk 2026-W49" in b.teks and "pilar" in b.teks and "format" in b.teks and "ide" in b.teks
    assert not b.tombol and not c.ditanya                           # bukan tawaran "Video T52-05" lagi
    b = c.kirim("skit poster, cek jas hujan sebelum touring")
    assert b.tombol and "T49-08" in b.teks and "poster" in b.teks and "Cek jas hujan" in b.teks.replace("cek", "Cek")
    assert "berhasil" not in b.teks
    hasil = c.tekan(b)
    assert "T49-08 ditambahkan" in hasil
    t = c.board.get("T49-08")
    assert t.pilar.value == "skit" and t.format.value == "poster" and t.status == Status.direncanakan


@pytest.mark.parametrize("teks, harap", [
    ("tambahin konten w49 poster skit soal motor mogok di tanjakan", {"format": "poster", "pilar": "skit"}),
    ("bikin 1 carousel fakta tentang tahapan irigasi sawah untuk w49", {"format": "carousel", "pilar": "fakta"}),
    ("tambah postingan baru w49 reels skit, idenya: wisatawan bingung cari motor di stasiun, kamis jam 12 siang",
     {"format": "reels_broll", "pilar": "skit", "tanggal": "2026-12-03", "jam": "12:00"}),
    ("tolong buatin konten baru minggu ini story skit soal helm wajib dipakai, hari sabtu jam 10 pagi",
     {"format": "story", "tanggal": "2026-12-05", "jam": "10:00"}),
])
def test_tambah_dalam_satu_kalimat_langsung_ditanya_jalankan(c, teks, harap):
    b = c.kirim(teks)
    assert b.tombol and "Jalankan?" in b.teks and not c.ditanya, b.teks
    isi = next(iter(c.state["konfirmasi"].values()))["isi"]
    for k, v in harap.items():
        assert isi[k] == v, (k, isi)


def test_tambah_dengan_footage(c):
    b = c.kirim("tambah konten w49 reels skit pakai footage asli, soal antar motor ke hotel")
    assert "footage asli" in b.teks and b.tombol


def test_jadwal_bawaan_slot_kosong_mulai_hari_ini(c):
    terpakai = {(t.tanggal_tayang, t.jam_tayang) for t in c.board.list()}
    tg, jam = tambah_chat.slot_bawaan("2026-W49", terpakai, datetime.fromtimestamp(KINI).date())
    assert tg >= "2026-12-03" and (tg, jam) not in terpakai


def test_draf_tambah_bisa_dibatalkan(c):
    c.kirim("tambah konten baru w49")
    assert "tidak jadi" in c.kirim("gak jadi deh").teks
    assert "tambah_draf" not in c.state


def test_draf_ditinggal_bila_admin_bicara_hal_lain(c):
    c.kirim("tambah konten baru w49")
    b = c.kirim("status w49")
    assert "Minggu 2026-W49" in b.teks and "tambah_draf" not in c.state


def test_minta_ide_bukan_tambah_konten(c):
    c.kirim("kasih ide dong buat konten musim hujan")
    assert "tambah_draf" not in c.state                               # diteruskan ke pemaham, tidak membuka draf


def test_draf_tidak_menelan_pesan_yang_hanya_menyebut_minggu_atau_nomor(c):
    c.kirim("tambah konten baru w49")
    b = c.kirim("jadwal minggu depan isinya apa aja?")
    assert "tambah_draf" not in c.state and "Masih perlu" not in b.teks
    c.kirim("tambah konten baru w49")
    b = c.kirim("T49-01 tolong teksnya dibesarin")
    assert "tambah_draf" not in c.state and "Masih perlu" not in (b.teks if b else "")


def test_buat_video_untuk_konten_yang_ada_bukan_tambah(c):
    c.kirim("buat video T49-03 dong")
    assert c.ditanya                                                  # diteruskan ke pemaham (video konten lama)


def test_judul_instansi_nyata_ditolak_lalu_bisa_diperbaiki(c):
    c.kirim("tambah konten baru w49 poster skit")
    b = c.kirim("bupati nyuri galon tadi malam")
    assert not b.tombol and "batal" in b.teks
    b = c.kirim("judulnya: Ujang nyuci pakai sampo")
    assert b.tombol, b.teks


def test_konten_baru_jadi_bahan_rujukan_berikutnya(c):
    b = c.kirim("tambahin konten w49 poster skit soal motor mogok di tanjakan")
    c.tekan(b)
    assert perintah.ingatan.konten_terakhir(c.state, KINI) == "T49-08"


# ---------------------------------------------------------------- ID yang sudah dihapus & penomoran
def test_id_yang_sudah_dihapus_dijelaskan(c):
    arsip.hapus("T49-07", "uji", c.root)
    for teks in ("untuk t49-07", "/video T49-07", "bikinin naskah t49-07"):
        b = c.kirim(teks)
        assert "sudah dihapus" in b.teks and "pulihkan" in b.teks, teks


def test_nomor_baru_tidak_memakai_nomor_yang_diarsipkan(c):
    arsip.hapus("T49-07", "uji", c.root)
    b = c.kirim("tambahin konten w49 poster skit soal motor mogok di tanjakan")
    assert "T49-08" in b.teks                                        # 07 dicadangkan supaya bisa dipulihkan


# ---------------------------------------------------------------- naskah panjang lewat revisi
def test_naskah_panjang_muat_di_revisi(c):
    ke_tayang(c.root, c.board, "T49-02")
    naskah_lolos(c.root, "T49-02")
    panjang = " ".join(["Ayam itu nyebrang jalan karena mau sewa motor di Bandung biar cepat sampai."] * 8)
    b = c.kirim(f"/naskah T49-02 ganti: {panjang}")
    assert b.tombol and "Ganti narasi persis" in b.teks
    assert len(next(iter(c.state["konfirmasi"].values()))["catatan"]) > 300


@pytest.mark.parametrize("teks, judul", [
    ("bikin 1 carousel fakta tentang tahapan irigasi sawah untuk w49", "tahapan irigasi sawah"),
    ("tolong buatin konten baru minggu ini story skit soal helm wajib dipakai, hari sabtu jam 10 pagi", "helm wajib dipakai"),
    ("tambah konten w49 reels skit soal antar motor ke hotel pakai footage asli", "antar motor ke hotel"),
])
def test_jadwal_tidak_ikut_masuk_judul(teks, judul):
    assert tambah_chat.urai(teks, datetime.fromtimestamp(KINI).date())["judul"] == judul


# ---------------------------------------------------------------- percakapan Discord 18 Des 2026: bot harus bertanya, bukan menyerah
IDE_BRIEF = {"judul": "Reels b-roll tenang dari atas motor saat Bandung mendung atau selepas hujan", "hook": "Hujan bukan alasan batal",
             "alasan": "Reels suasana selepas hujan menonjol di akun Bandung.", "minggu_brief": "2026-W49"}


@pytest.fixture
def ide(monkeypatch):
    panggilan = []
    monkeypatch.setattr(tambah_chat, "ide_dari_brief", lambda *a: panggilan.append(a) or IDE_BRIEF)
    return panggilan


def test_buatkan_konten_untuk_id_yang_tidak_ada_ditanya_kurangnya(c):
    b = c.kirim("buatkan saya konten untuk t49-12")
    assert "Konten baru untuk 2026-W49" in b.teks and "tanggal tayang" in b.teks and "pilar" in b.teks and "format" in b.teks
    assert not b.tombol and not c.ditanya


def test_mau_bikin_konten_tanpa_rincian_ditanya_dan_bukan_dijadikan_judul(c):
    b = c.kirim("mau bikin konten bang")
    assert "Masih perlu" in b.teks and not b.tombol and not c.ditanya
    b = c.kirim("mau bikin konten bang")                                       # diulang saat draf hidup: tetap bukan judul
    assert "ide atau judulnya" in b.teks and not b.tombol
    b = c.kirim("buat skit dan buat 12 desember")
    assert "pilar skit" in b.teks and "2026-12-12" in b.teks and "format" in b.teks and "ide atau judulnya" in b.teks
    assert not b.tombol


def test_bertanya_bertahap_tanggal_dari_jawaban_menentukan_minggu(c, ide):
    c.kirim("buatkan saya konten baru")
    b = c.kirim("12 des")                                                      # Sabtu minggu depan (W50)
    assert "Konten baru untuk 2026-W50" in b.teks and "2026-12-12" in b.teks and "tanggal tayang" not in b.teks
    b = c.kirim("skit reels, idenya anda pilih")
    assert b.tombol and "2026-W50" in b.teks and "2026-12-12" in b.teks
    assert "Reels b-roll tenang" in b.teks and "brief tren" in b.teks          # ide dari brief, bukan kalimat obrolan
    assert ide and ide[0][1:5] == ("2026-W50", "skit", "reels_broll", "animasi")


def test_isian_berlabel_dan_idenya_diserahkan_ke_dalang(c, ide):
    b = c.kirim("konten baru w49, format : reels pilar : skit, judul anda carikan sendiri sesuai trend, tanngal 5 des jam 4")
    assert b.tombol and not c.ditanya
    assert "2026-12-05" in b.teks and "16:00" in b.teks and "skit" in b.teks and "reels_broll" in b.teks and "Reels b-roll tenang" in b.teks


def test_ide_bebas_tanpa_brief_yang_cocok_menanyakan_idenya(c, monkeypatch):
    monkeypatch.setattr(tambah_chat, "ide_dari_brief", lambda *a: None)
    b = c.kirim("konten baru w49 skit reels, idenya anda pilih, 5 des")
    assert not b.tombol and "Belum ada ide di brief" in b.teks and "tambah_draf" in c.state
    b = c.kirim("cek jas hujan sebelum touring")
    assert b.tombol and "cek jas hujan sebelum touring" in b.teks.lower()


def test_ide_dari_brief_memilih_yang_cocok_dan_belum_terpakai(tmp_path, monkeypatch):
    from types import SimpleNamespace as N

    from dalang import brief as brief_mod

    def rek(ide, pilar, format_, footage=False):
        return N(ide=ide, pilar=N(value=pilar), format=N(value=format_), hook_contoh="hook", alasan="alasan", butuh_footage_asli=footage)
    (tmp_path / "data" / "briefs").mkdir(parents=True)
    (tmp_path / "data" / "briefs" / "2026-W52.md").write_text("x", encoding="utf-8")
    daftar = [rek("Carousel turun di stasiun, lalu apa?", "skit", "carousel"), rek("Short tempat unik di Bandung.", "skit", "reels_broll", True),
              rek("Reels mendung selepas hujan di Bandung.", "skit", "reels_broll"), rek("Apa itu RAB.", "fakta", "reels_broll")]
    monkeypatch.setattr(brief_mod, "parse", lambda *a, **k: (N(rekomendasi=daftar), ""))
    h = tambah_chat.ide_dari_brief(tmp_path, "2026-W52", "skit", "reels_broll", "animasi", [])
    assert h["judul"] == "Reels mendung selepas hujan di Bandung." and h["minggu_brief"] == "2026-W52"      # bukan carousel, bukan yang butuh footage asli
    assert tambah_chat.ide_dari_brief(tmp_path, "2026-W52", "skit", "reels_broll", "animasi", ["Reels mendung selepas hujan di Bandung."]) is None
    assert tambah_chat.ide_dari_brief(tmp_path, "2026-W52", "skit", "reels_broll", "footage", [])["judul"].startswith("Short tempat")
    assert tambah_chat.ide_dari_brief(tmp_path, "2026-W52", "skit", "carousel", "animasi", [])["judul"].startswith("Carousel")


def test_urai_jam_empat_tanpa_keterangan_sore_dan_tanggal_bulan():
    from datetime import date
    h = date(2026, 12, 18)
    assert tambah_chat.urai("jam 4", h)["jam"] == "16:00" and tambah_chat.urai("jam 4 pagi", h)["jam"] == "04:00"
    assert tambah_chat.urai("23 des", h) == {"tanggal": "2026-12-23", "minggu": "2026-W52"}
    assert tambah_chat.urai("2 jan", h)["tanggal"] == "2027-01-02"
