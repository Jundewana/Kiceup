"""Kalimat sehari-hari admin yang ditemukan salah lewat simulasi obrolan (9 Des 2026). Tanpa model dan tanpa jaringan."""
from datetime import datetime, timedelta

import pytest
from test_percakapan import obrolan, video_jadi  # noqa: F401 - `obrolan` adalah fixture
from test_perintah import naskah_lolos, tulis_json

from dalang import chat, perintah
from dalang.schemas import Status


@pytest.fixture(autouse=True)
def _pratinjau(monkeypatch):
    monkeypatch.setattr(perintah.keputusan, "pratinjau", lambda reel, root, tid: reel)


def punya_naskah(o, tid="T49-01"):
    o.board.set_status(tid, Status.disetujui)
    naskah_lolos(o.root, tid)
    tulis_json(o.root / "data" / "tasks" / tid / "kreatif.json",
               {"id": tid, "hook": "Motor siap?", "caption": "Caption naskah " + tid, "hashtag": ["#bandung"],
                "struktur": [{"urutan": 1, "peran": "hook", "teks_layar": "Motor siap?"}], "naskah_bicara": None})


def poster_jadi(o, tid="T49-03"):
    d = o.root / "racik" / "output" / tid
    d.mkdir(parents=True, exist_ok=True)
    (d / "gambar_01.jpg").write_bytes(b"g")


# ---- yang berbahaya: bertanya tidak boleh menulis ulang naskah
@pytest.mark.parametrize("teks", ["liat naskah T49-01", "naskahnya T49-01 apa", "coba baca caption T49-01"])
def test_minta_lihat_naskah_hanya_menampilkan(obrolan, teks):  # noqa: F811
    punya_naskah(obrolan)
    obrolan.niat = chat.Niat(aksi="naskah", id="T49-01")
    b = obrolan.kirim(teks)
    assert "Motor siap?" in b.teks or "Caption naskah T49-01" in b.teks
    assert obrolan.p.dipanggil == [] and obrolan.ditanya == []


def test_naskah_yang_sudah_ada_tidak_ditulis_ulang_tanpa_tombol(obrolan):  # noqa: F811
    punya_naskah(obrolan)
    obrolan.niat = chat.Niat(aksi="naskah", id="T49-01")
    b = obrolan.kirim("yang t49-01 dong")
    assert "sudah punya naskah" in b.teks and [d for _, d, _ in b.tombol] == ["q:naskah:T49-01"] and obrolan.p.dipanggil == []


def test_yang_itu_juga_mengulang_permintaan_video_bukan_menulis_naskah(obrolan):  # noqa: F811
    punya_naskah(obrolan, "T49-01")
    punya_naskah(obrolan, "T49-02")
    obrolan.niat = chat.Niat(aksi="video", id="T49-01")
    obrolan.kirim("bikinin video T49-01 dong")
    obrolan.niat = chat.Niat(aksi="naskah", id="T49-02")
    b = obrolan.kirim("yang t49-02 juga")
    assert "video T49-02" in b.teks and {a for _, _, a in b.tombol} == {"y", "n"} and obrolan.p.dipanggil == []


# ---- jawaban atas pertanyaan "Jalankan?"
@pytest.mark.parametrize("teks", ["ga jadi deh", "gak usah", "batal", "jangan dulu", "tolong jangan dihapus"])
def test_urung_lewat_ketikan_membatalkan_yang_ditanyakan(obrolan, teks):  # noqa: F811
    punya_naskah(obrolan)
    obrolan.niat = chat.Niat(aksi="video", id="T49-01")
    obrolan.kirim("bikinin video T49-01")
    b = obrolan.kirim(teks)
    assert "tidak jadi" in b.teks.lower() and not obrolan.state["konfirmasi"]


@pytest.mark.parametrize("teks", ["gas", "oke jalanin", "iya"])
def test_setuju_lewat_ketikan_diarahkan_ke_tombol(obrolan, teks):  # noqa: F811
    punya_naskah(obrolan)
    obrolan.niat = chat.Niat(aksi="video", id="T49-01")
    obrolan.kirim("bikinin video T49-01")
    b = obrolan.kirim(teks)
    assert "tombol" in b.teks and obrolan.state["konfirmasi"] and obrolan.p.dipanggil == []


# ---- melihat hasil dengan berbagai cara bicara
@pytest.mark.parametrize("teks", ["liat juga dong", "tingali videona", "yang T49-02 mana", "mana hasil T49-02", "videonya T49-02 mana",
                                  "kirim video T49-02"])
def test_berbagai_cara_minta_lihat_hasil(obrolan, teks):  # noqa: F811
    video_jadi(obrolan)
    obrolan.kirim("progress T49-02")
    b = obrolan.kirim(teks)
    assert b.video is not None and "T49-02" in b.teks and obrolan.ditanya == []


@pytest.mark.parametrize("teks", ["coba liat gambarnya", "kalo yang poster?"])
def test_minta_gambar_sesudah_membahas_video_mengirim_posternya(obrolan, teks):  # noqa: F811
    video_jadi(obrolan)
    poster_jadi(obrolan)
    obrolan.kirim("progress T49-02")
    b = obrolan.kirim(teks)
    assert len(b.gambar) == 1 and "T49-03" in b.teks


def test_batalkan_konten_tidak_disamakan_dengan_hapus(obrolan):  # noqa: F811
    sebelum = (obrolan.root / "data" / "board.csv").read_bytes()
    b = obrolan.kirim("batalin T49-02 dong")
    assert "Dibatalkan: T49-02" in b.teks and [a for _, _, a in b.tombol] == ["y", "n"] and obrolan.ditanya == []
    assert (obrolan.root / "data" / "board.csv").read_bytes() == sebelum    # belum ada yang berubah sebelum tombol
    obrolan.tekan(b)
    assert obrolan.board.get("T49-02").status == Status.dibatalkan and obrolan.board.get("T49-01").status != Status.dibatalkan


def test_claude_diberi_tahu_permintaan_revisinya(obrolan):  # noqa: F811
    from dalang import konsultasi

    tulis_json(obrolan.root / "data" / "tasks" / "T49-01" / "revisi.json",
               {"id": "T49-01", "mode": "revisi", "status": "selesai", "catatan": "pakai tokoh 3d"})
    assert "pakai tokoh 3d" in konsultasi.bahan("kenapa T49-01 direvisi?", obrolan.root)


# ---- jadwal, ringkasan, unggah
def test_besok_tayang_apa_dijawab_dari_papan(obrolan):  # noqa: F811
    besok = datetime.fromisoformat(obrolan.board.get("T49-02").tanggal_tayang)
    obrolan.kini = (besok - timedelta(days=1)).timestamp() + 36000
    obrolan.niat = chat.Niat(aksi="status", minggu="w01")
    b = obrolan.kirim("besok tayang apa")
    assert "T49-02" in b.teks and obrolan.ditanya == []
    obrolan.kini -= 20 * 86400
    assert "Tidak ada yang tayang" in obrolan.kirim("hari ini tayang apa").teks


@pytest.mark.parametrize("teks", ["yang belum jadi apa aja", "naon wae nu can beres", "apa yang belum beres"])
def test_yang_belum_jadi_dirinci(obrolan, teks):  # noqa: F811
    video_jadi(obrolan)
    b = obrolan.kirim(teks)
    assert "T49-01" in b.teks and "T49-02" not in b.teks and obrolan.ditanya == []


def test_hari_ini_ngapain_merangkum_pekerjaan_hari_itu(obrolan):  # noqa: F811
    video_jadi(obrolan)
    b = obrolan.kirim("hari ini ngapain aja kamu")
    assert "Video T49-02" in b.teks and obrolan.ditanya == []


@pytest.mark.parametrize("teks", ["upload sekarang T49-02", "postingin T49-02 dong", "tayangin yang T49-02"])
def test_minta_unggah_dijawab_terus_terang(obrolan, teks):  # noqa: F811
    video_jadi(obrolan)
    obrolan.niat = chat.Niat(aksi="naskah", id="T49-02")
    b = obrolan.kirim(teks)
    assert "belum bisa" in b.teks and "dalang unggah T49-02" in b.teks and obrolan.p.dipanggil == []


# ---- ubah jadwal dan judul bukan revisi video
@pytest.mark.parametrize("teks, nilai", [("T49-02 jadwalnya pindah jam 8 malem", "20:00"), ("geser jam tayang T49-02 ke jam 9", "09:00"),
                                         ("mundurin T49-02 ke tanggal 6 jam 8 malem", "-06")])
def test_pindah_jadwal_menjadi_ubah_dengan_konfirmasi(obrolan, teks, nilai):  # noqa: F811
    video_jadi(obrolan)
    obrolan.niat = chat.Niat(aksi="edit", id="T49-02", catatan=teks)
    sebelum = (obrolan.root / "data" / "board.csv").read_bytes()
    b = obrolan.kirim(teks)
    assert b.teks.startswith("Ubah T49-02") and nilai in b.teks and "Nakula" not in b.teks
    assert (obrolan.root / "data" / "board.csv").read_bytes() == sebelum


def test_ganti_judul_diarahkan_ke_perintah_ubah(obrolan):  # noqa: F811
    obrolan.niat = chat.Niat(aksi="edit", id="T49-01")
    assert "ubah T49-01 judul" in obrolan.kirim("ganti judul T49-01 dong").teks


@pytest.mark.parametrize("teks", ["teks di video T49-02 geser ke atas", "T49-02 jam bukanya digedein"])
def test_revisi_tampilan_tidak_dikira_pindah_jadwal(obrolan, teks):  # noqa: F811
    video_jadi(obrolan)
    obrolan.niat = chat.Niat(aksi="edit", id="T49-02", catatan=teks)
    assert "Nakula merevisi" in obrolan.kirim(teks).teks
