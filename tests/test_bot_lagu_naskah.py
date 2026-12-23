"""Bot: lagu YouTube dan naskah admin lewat perintah dan kalimat biasa (17 Des 2026). Selalu ditanya dulu; dikenali program."""
import pytest
from test_keputusan import Pekerja, ke_tayang, minggu
from test_perintah import naskah_lolos

from dalang import lagu_luar, naskah_suara, perintah
from dalang.schemas import Status

URL = "https://youtu.be/abc123"


class Chat:
    def __init__(self, root):
        self.root, self.state, self.p, self.kini, self.ditanya = root, {}, Pekerja(), 1000.0, []

    def pahami(self, teks):
        self.ditanya.append(teks)
        from dalang import chat
        return chat.Niat(aksi="lainnya", jawaban="(model)")

    def kirim(self, teks):
        return perintah.jalankan(self.root, teks, self.state, kini=self.kini, pahami=self.pahami, **self.p.kw())

    def tekan(self, balasan, aksi="y"):
        data = dict((a, d) for _, d, a in balasan.tombol)[aksi]
        return perintah.konfirmasi(self.root, data, self.state, kini=self.kini, **self.p.kw())


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setattr(perintah.konsultasi, "aktif", lambda: False)
    k = Chat(tmp_path)
    k.board = minggu(tmp_path)
    return k


def test_lagu_ditetapkan_sebelum_video_lewat_perintah(c):
    b = c.kirim(f"/lagu T49-01 {URL} mulai 4:00 volume -2")
    assert "Jalankan?" in b.teks and "240" in b.teks and "-2 dB" in b.teks and "dipasang otomatis" in b.teks
    assert lagu_luar.info("T49-01", c.root) is None                   # belum ditekan: belum ada yang berubah
    assert "ditetapkan" in c.tekan(b)
    s = lagu_luar.info("T49-01", c.root)
    assert s["url"] == URL and s["mulai"] == 240 and s["volume"] == -2 and s["menunggu_video"]


def test_tombol_batal_tidak_menetapkan_lagu(c):
    c.tekan(c.kirim(f"lagu T49-01 {URL}"), "n")
    assert lagu_luar.info("T49-01", c.root) is None


@pytest.mark.parametrize("teks", ["/lagu T49-01 https://www.youtube.com/results?search_query=lagu", "/lagu T49-01 mulai 90000 " + URL])
def test_tautan_atau_angka_salah_ditolak_tanpa_tombol(c, teks):
    b = c.kirim(teks)
    assert not b.tombol


def test_lagu_tanpa_id_diberi_cara(c):
    assert "lagu ID" in c.kirim("/lagu").teks


def test_lagu_untuk_poster_ditolak(c, monkeypatch):
    monkeypatch.setattr(perintah.tugas_mod, "FORMAT_VIDEO", {"reels_bicara"})
    assert "hanya untuk video" in c.kirim(f"/lagu T49-01 {URL}").teks


def test_kalimat_biasa_dengan_tautan_jadi_lagu(c):
    b = c.kirim(f"pasang lagu ini ke T49-01 {URL} mulai menit 4, narasinya tetap kedengeran")
    assert b.tombol and "240" in b.teks and "narasi tetap terdengar" in b.teks and not c.ditanya
    c.tekan(b)
    assert lagu_luar.info("T49-01", c.root)["utama"] is False


def test_kecilin_lagunya_merujuk_konten_terakhir(c):
    c.tekan(c.kirim(f"lagu T49-01 {URL} volume +2"))
    b = c.kirim("kecilin lagunya dong")                              # tanpa ID: konten yang terakhir dibahas
    assert b.tombol and "-2 dB" in b.teks and "lebih kecil" in b.teks and not c.ditanya
    c.tekan(b)
    assert lagu_luar.info("T49-01", c.root)["volume"] == -2


def test_musik_tanpa_lagu_luar_tetap_ke_pemaham(c):
    c.kirim("T49-03 musiknya kecilin, latarnya terlalu ramai")
    assert c.ditanya                                                  # musik bawaan = revisi biasa, bukan lagu luar


def test_hapus_lagunya_melepas_lagu_bukan_mengarsipkan(c):
    c.tekan(c.kirim(f"lagu T49-01 {URL}"))
    b = c.kirim("hapus lagunya T49-01")
    assert "Lepas lagu" in b.teks and b.tombol
    assert "dilepas" in c.tekan(b)
    assert lagu_luar.info("T49-01", c.root) is None and c.board.get("T49-01").status == Status.direncanakan


def test_lagu_dipasang_di_belakang_lalu_dikabarkan(c, monkeypatch):
    ke_tayang(c.root, c.board, "T49-01")
    dipanggil = []
    monkeypatch.setattr(perintah, "_latar", lambda kerja: kerja())
    monkeypatch.setattr(perintah.lagu_luar, "pasang", lambda tid, url=None, root=None, **kw: dipanggil.append((tid, url, kw)) or {"judul": "Instrumen"})
    b = c.kirim(f"/lagu T49-01 {URL} utama")
    assert "Dipasang ke video sekarang" in b.teks
    assert "Saya kabari" in c.tekan(b)
    assert dipanggil == [("T49-01", URL, {"utama": True})]
    assert any("terpasang di T49-01" in k for k in perintah.kabar_selesai(c.root, c.state))


def test_lagu_gagal_dipasang_dikabarkan(c, monkeypatch):
    ke_tayang(c.root, c.board, "T49-01")
    monkeypatch.setattr(perintah, "_latar", lambda kerja: kerja())

    def gagal(*a, **k):
        raise lagu_luar.LaguGagal("Unduhan lagu gagal: video tidak tersedia")
    monkeypatch.setattr(perintah.lagu_luar, "pasang", gagal)
    c.tekan(c.kirim(f"/lagu T49-01 {URL}"))
    assert any("gagal dipasang" in k and "tidak tersedia" in k for k in perintah.kabar_selesai(c.root, c.state))


NASKAH = "Ayam itu nyebrang jalan karena mau sewa motor di Bandung, katanya biar cepat sampai Lembang"


def siap_naskah(c, tid="T49-02"):
    c.board.set_status(tid, Status.disetujui)
    naskah_lolos(c.root, tid)


def test_naskah_admin_lewat_perintah_disimpan_dan_dikunci(c):
    siap_naskah(c)
    b = c.kirim(f"/naskah T49-02 ganti: {NASKAH}")
    assert "Simpan?" in b.teks and NASKAH in b.teks
    assert not naskah_suara.dikunci("T49-02", c.root)
    assert "dikunci" in c.tekan(b)
    assert naskah_suara.dikunci("T49-02", c.root)
    assert (c.root / "data" / "tasks" / "T49-02" / "narasi.txt").read_text(encoding="utf-8").strip() == NASKAH
    assert "cepat" not in c.p.dipanggil                               # Cepot tidak disuruh menulis


def test_naskah_dikirim_di_pesan_berikutnya(c):
    siap_naskah(c)
    assert "pesan berikutnya" in c.kirim("/naskah T49-02 ganti").teks
    b = c.kirim(NASKAH)
    assert b.tombol and not c.ditanya
    c.tekan(b)
    assert naskah_suara.dikunci("T49-02", c.root)


def test_naskah_ditunggu_bisa_diurungkan(c):
    siap_naskah(c)
    c.kirim("/naskah T49-02 ganti")
    assert "tidak diganti" in c.kirim("gak jadi").teks
    assert not naskah_suara.dikunci("T49-02", c.root)


def test_kalimat_biasa_ganti_naskah(c):
    siap_naskah(c)
    b = c.kirim(f"ganti naskah T49-02 jadi: {NASKAH}")
    assert b.tombol and NASKAH in b.teks and not c.ditanya


def test_ganti_naskah_jadi_lebih_lucu_bukan_naskah(c):
    siap_naskah(c)
    c.kirim("ganti naskah T49-02 jadi lebih lucu")
    assert c.ditanya                                                  # arahan, bukan kalimat yang diucapkan


def test_naskah_bermasalah_diberi_peringatan(c):
    siap_naskah(c)
    b = c.kirim("/naskah T49-02 ganti: Katanya bupati sendiri yang nyuri air galon di kosan")
    assert "Perhatian" in b.teks and b.tombol


def test_naskah_terlalu_pendek_ditolak(c):
    siap_naskah(c)
    b = c.kirim("/naskah T49-02 ganti: halo")
    assert "kata" in b.teks and not b.tombol


def test_naskah_saat_video_sudah_ada_lewat_revisi(c):
    ke_tayang(c.root, c.board, "T49-02")
    naskah_lolos(c.root, "T49-02")
    b = c.kirim("/naskah T49-02 ganti: Motor siap, tinggal gas ke Lembang")
    assert b.tombol and "Ganti narasi persis" in b.teks              # pertanyaan revisi biasa (kuota Claude, ditanya dulu)


def test_naskah_tanpa_kata_tambahan_tetap_cepot(c):
    siap_naskah(c, "T49-03")
    c.kirim("/naskah T49-03")
    assert "cepat" in c.p.dipanggil


def test_menu_dan_bantuan_menyebut_lagu():
    assert "lagu" in dict(perintah.MENU)
    assert "lagu ID" in perintah.BANTUAN and "naskah ID ganti" in perintah.BANTUAN


def test_loloskan_ditanya_dulu_lalu_menunggu_persetujuan_tayang(tmp_path, monkeypatch):
    import json

    b = minggu(tmp_path)
    for s in (Status.disetujui, Status.siap_diedit, Status.dianalisis, Status.dirender):
        b.set_status("T49-01", s)
    b.set_status("T49-01", Status.revisi_edit, note="QA render menolak", actor="qa")
    d = tmp_path / "data" / "tasks" / "T49-01"
    d.mkdir(parents=True, exist_ok=True)
    (d / "qa.json").write_text(json.dumps({"lolos": False, "tahap": "render", "masalah": ["klaim tak terverifikasi: Josjis"], "cek_otomatis": []}), encoding="utf-8")
    k = tmp_path / "racik" / "output" / "T49-01"
    k.mkdir(parents=True, exist_ok=True)
    (k / "reel.mp4").write_bytes(b"x")
    c = Chat(tmp_path)
    tanya = c.kirim("loloskan T49-01")
    assert tanya.tombol and "Loloskan T49-01" in tanya.teks
    assert b.get("T49-01").status == Status.revisi_edit            # belum diubah sebelum tombol
    assert "diloloskan" in c.tekan(tanya)
    assert b.get("T49-01").status == Status.siap_disetujui


def test_loloskan_ditolak_bila_bukan_penolakan_qa(tmp_path):
    minggu(tmp_path)
    c = Chat(tmp_path)
    assert "belum bisa diloloskan" in c.kirim("loloskan T49-01").teks
