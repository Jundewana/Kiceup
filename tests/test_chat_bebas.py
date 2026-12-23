"""Tahap 2: kalimat bebas dari chat → niat (model hanya memahami) → perintah tetap atau susun minggu yang dikonfirmasi dulu."""

from datetime import datetime

import pytest
from test_keputusan import Pekerja, minggu
from test_plan import siapkan, tujuh

from dalang import antrean, chat, perintah
from dalang.schemas import Status

W50 = "2026-W50"
SEKARANG = datetime(2026, 12, 2, 10, 0).timestamp()           # Rabu; minggu ISO 2026-W49


class Percakapan:
    def __init__(self, root, niat):
        self.root, self.state, self.p, self.niat, self.teks = root, {}, Pekerja(), niat, []

    def pahami(self, teks):
        self.teks.append(teks)
        if isinstance(self.niat, Exception):
            raise self.niat
        return self.niat

    def kirim(self, teks="apa saja"):
        return perintah.jalankan(self.root, teks, self.state, kini=SEKARANG, dari="telegram", pahami=self.pahami, **self.p.kw())

    def tekan(self, balasan, aksi="y"):
        data = dict((a, d) for _, d, a in balasan.tombol)[aksi]
        return perintah.konfirmasi(self.root, data, self.state, kini=SEKARANG, dari="telegram", **self.p.kw())


def percakapan(tmp_path, **niat):
    b = minggu(tmp_path)                                       # W49 sudah ada di papan
    c = Percakapan(tmp_path, chat.Niat(**niat))
    c.board = b
    return c


SUSUN = dict(aksi="susun_minggu", minggu="w50", riset=True, footage_asli=2, catatan="sisanya bebas")


def test_tanpa_pemaham_kalimat_bebas_tetap_diabaikan(tmp_path):
    minggu(tmp_path)
    assert perintah.jalankan(tmp_path, "buatkan jadwal w50", {}, kini=SEKARANG) is None


def test_susun_minggu_ditanyakan_dulu_dan_belum_menjalankan_apa_pun(tmp_path):
    c = percakapan(tmp_path, **SUSUN)
    b = c.kirim("Buatkan jadwal w50, 2 video pakai footage asli, sisanya bebas")
    assert "2026-W50" in b.teks and "riset" in b.teks.lower() and "2 video pakai footage asli" in b.teks
    assert "sisanya bebas" in b.teks and "kuota Claude" in b.teks and "menunggu persetujuan Anda" in b.teks
    assert [x[2] for x in b.tombol] == ["y", "n"]
    assert antrean.keadaan(f"minggu-{W50}", tmp_path) is None and c.p.dipanggil == []
    assert not (tmp_path / "data" / "permintaan" / f"{W50}.md").exists()


def test_jalankan_menulis_permintaan_dan_mengantre_pekerjaan(tmp_path):
    c = percakapan(tmp_path, **SUSUN)
    (tmp_path / "data" / "permintaan").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "permintaan" / f"{W50}.md").write_text("Pesan direktur: soal Lembang.", encoding="utf-8")
    hasil = c.tekan(c.kirim())
    assert "Dimulai" in hasil and W50 in hasil
    job = antrean.keadaan(f"minggu-{W50}", tmp_path)
    assert (job["status"], job["jenis"], job["riset"], job["footage_asli"]) == ("antre", "minggu", True, 2)
    isi = (tmp_path / "data" / "permintaan" / f"{W50}.md").read_text(encoding="utf-8")
    assert isi.startswith("Pesan direktur: soal Lembang.")                    # permintaan lama tidak ditimpa
    assert "tepat 2 video memakai footage asli" in isi and "Arahan admin: sisanya bebas" in isi and "telegram" in isi
    assert c.p.dipanggil == ["cepat"] and c.state["ditunggu"] == [f"minggu-{W50}"]


def test_batal_tidak_menulis_apa_pun(tmp_path):
    c = percakapan(tmp_path, **SUSUN)
    assert "Dibatalkan" in c.tekan(c.kirim(), "n")
    assert antrean.keadaan(f"minggu-{W50}", tmp_path) is None and not (tmp_path / "data" / "permintaan").exists()


def test_tombol_hanya_sekali_pakai(tmp_path):
    c = percakapan(tmp_path, **SUSUN)
    b = c.kirim()
    c.tekan(b)
    assert "sudah dipakai" in c.tekan(b)


def test_minggu_yang_sudah_ada_di_papan_ditolak_tanpa_tombol(tmp_path):
    c = percakapan(tmp_path, **{**SUSUN, "minggu": "w49"})
    b = c.kirim()
    assert "sudah punya konten" in b.teks and not b.tombol


def test_sedang_disusun_tidak_diantre_dua_kali(tmp_path):
    c = percakapan(tmp_path, **SUSUN)
    c.tekan(c.kirim())
    assert "sedang disusun" in c.kirim().teks


def test_minggu_tak_disebut_memakai_minggu_depan(tmp_path):
    c = percakapan(tmp_path, aksi="susun_minggu", minggu=None)
    b = c.kirim()
    assert "2026-W50" in b.teks and "minggu depan" in b.teks


def test_footage_nol_dan_tak_disebut(tmp_path):
    c = percakapan(tmp_path, aksi="susun_minggu", minggu="w50", footage_asli=0)
    assert "semua video animasi" in c.kirim().teks
    c.niat = chat.Niat(aksi="susun_minggu", minggu="w50")
    assert "dipilih Kresna" in c.kirim().teks


def test_tanpa_riset_memakai_brief_yang_ada(tmp_path):
    siapkan(tmp_path, tujuh())
    (tmp_path / "data" / "briefs" / "2026-W50.md").write_text("isi", encoding="utf-8")
    c = Percakapan(tmp_path, chat.Niat(aksi="susun_minggu", minggu="w50", riset=False))
    assert "brief riset yang sudah ada" in c.kirim().teks
    c2 = Percakapan(tmp_path / "kosong", chat.Niat(aksi="susun_minggu", minggu="w51", riset=False))
    (tmp_path / "kosong").mkdir()
    assert "Anoman riset" in c2.kirim().teks                                       # tanpa brief, riset tetap dijalankan


def test_aksi_tetap_diteruskan_ke_perintah_yang_sama(tmp_path):
    c = percakapan(tmp_path, aksi="status", minggu="w49")
    assert "T49-01" in c.kirim("gimana minggu 49?").teks
    c.niat = chat.Niat(aksi="video", id="T49-02")
    assert "T49-02" in c.kirim("buatkan video T49-02").teks                       # status Direncanakan: ditolak perintah video


def test_edit_tanpa_id_tidak_menjalankan_apa_pun(tmp_path):
    c = percakapan(tmp_path, aksi="edit", catatan="latar lebih terang")
    b = c.kirim("latar dibuat lebih terang")
    assert not b.tombol or all(a != "y" for _, _, a in b.tombol)
    assert c.p.dipanggil == []


@pytest.mark.parametrize("aksi,jawaban", [("lainnya", "Menyetujui hanya lewat tombol pada pesan kontennya."), ("lainnya", "")])
def test_di_luar_kemampuan_dijawab_tanpa_aksi(tmp_path, aksi, jawaban):
    c = percakapan(tmp_path, aksi=aksi, jawaban=jawaban)
    b = c.kirim("setujui semua konten dan posting sekarang")
    assert b.teks == (jawaban or perintah.TIDAK_PAHAM) and not b.tombol
    assert all(t.status == Status.direncanakan for t in c.board.list(minggu="2026-W49"))
    assert c.p.dipanggil == []


def test_model_gagal_dibalas_dengan_petunjuk(tmp_path):
    c = Percakapan(tmp_path, chat.PesanTakPaham("kuota habis"))
    minggu(tmp_path)
    assert perintah.GANGGUAN_PAHAM in c.kirim().teks


def test_perintah_biasa_tidak_memanggil_model(tmp_path):
    c = percakapan(tmp_path, aksi="lainnya")
    assert c.kirim("status") is not None and c.teks == []


def test_kabar_selesai_jadwal_minggu(tmp_path):
    c = percakapan(tmp_path, **SUSUN)
    c.tekan(c.kirim())
    assert perintah.kabar_selesai(tmp_path, c.state) == []                         # masih antre
    job = antrean.keadaan(f"minggu-{W50}", tmp_path)
    job.update(status="selesai")
    antrean._tulis(tmp_path, job)
    (kabar,) = perintah.kabar_selesai(tmp_path, c.state)
    assert W50 in kabar and "menunggu persetujuan" in kabar and perintah.kabar_selesai(tmp_path, c.state) == []


# ------------------------------------------------------------ video dari footage lewat chat (sumber dan suara)
import csv
import json as _json

from dalang import footage as _footage, footage_pakai, revisi


def siap_footage(tmp_path, c, tandai=True, audio=False):
    """T49-01 (skit, reels_broll) Disetujui dengan naskah lolos dan 2 klip skit di indeks."""
    c.board.set_status("T49-01", Status.disetujui, note="[produksi: footage]" if tandai else "")
    d = tmp_path / "data" / "tasks" / "T49-01"
    d.mkdir(parents=True, exist_ok=True)
    (d / "kreatif.json").write_text(_json.dumps({"hook": "x", "struktur": [{"durasi_detik": 3}]}), encoding="utf-8")
    (d / "qa.json").write_text(_json.dumps({"lolos": True, "tahap": "naskah", "skor_qa": 5}), encoding="utf-8")
    (tmp_path / "footage").mkdir(exist_ok=True)
    with open(tmp_path / "footage" / "INDEX.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(_footage.COLS)
        w.writerows([(f"stock/Motor/k{i}.mp4", "klip", "skit", 10, "9:16") for i in range(2)])
    if audio:
        masuk = tmp_path / "footage" / "masuk" / "T49-01"
        masuk.mkdir(parents=True, exist_ok=True)
        (masuk / "suara.m4a").write_bytes(b"x")


def test_video_ditandai_footage_ditanya_sumbernya_dulu(tmp_path):
    c = percakapan(tmp_path, aksi="video", id="T49-01")
    siap_footage(tmp_path, c)
    b = c.kirim("buat video T49-01")
    assert "direncanakan memakai footage asli" in b.teks and [x[1] for x in b.tombol] == ["v:folder:T49-01"]      # unggah belum ada klipnya
    assert "footage/masuk/T49-01" in b.teks and "animasi" in b.teks
    assert revisi.baca("T49-01", tmp_path) is None and c.p.dipanggil == []


def test_tombol_sumber_lalu_konfirmasi_mengantre_footage(tmp_path):
    c = percakapan(tmp_path, aksi="video", id="T49-01")
    siap_footage(tmp_path, c)
    tanya = c.kirim("buat video T49-01")
    pilih = perintah.pilih(tmp_path, tanya.tombol[0][1], c.state, kini=SEKARANG, dari="telegram", **c.p.kw())
    assert "klip stok yang belum terpakai" in pilih.teks and "Edge TTS" in pilih.teks and "tidak bisa dipakai lagi" in pilih.teks
    assert "Jalankan" in pilih.tombol[0][0]
    hasil = c.tekan(pilih)
    assert "Nakula mulai membuat video T49-01" in hasil
    job = revisi.baca("T49-01", tmp_path)
    assert (job["mode"], job["sumber"], job["suara"]) == ("buat", "folder", "tts") and c.p.dipanggil == ["video"]


def test_suara_anda_dipakai_bila_ada_audio_dan_disebut_di_ringkasan(tmp_path):
    c = percakapan(tmp_path, aksi="video", id="T49-01", sumber="folder")
    siap_footage(tmp_path, c, audio=True)
    b = c.kirim("video T49-01 pakai klip dari folder dan suara saya")
    assert "rekaman Anda (suara.m4a)" in b.teks
    c.tekan(b)
    assert revisi.baca("T49-01", tmp_path)["suara"] == "manusia"


def test_suara_manusia_tanpa_audio_ditolak_dengan_alasan(tmp_path):
    c = percakapan(tmp_path, aksi="video", id="T49-01", sumber="folder", suara="manusia")
    siap_footage(tmp_path, c)
    b = c.kirim("video T49-01 folder suara saya")
    assert "belum ada audio voice over" in b.teks and not b.tombol


def test_animasi_eksplisit_untuk_item_ditandai_footage_dan_item_biasa_tetap_animasi(tmp_path):
    c = percakapan(tmp_path, aksi="video", id="T49-01", sumber="animasi")
    siap_footage(tmp_path, c)
    b = c.kirim("video T49-01 animasi aja")
    assert "dari footage asli" not in b.teks.lower() and b.tombol                       # animasi dikonfirmasi seperti biasa
    c2 = percakapan(tmp_path / "lain", aksi="video", id="T49-01")
    siap_footage(tmp_path / "lain", c2, tandai=False)
    assert "dari footage asli" not in c2.kirim("video T49-01").teks.lower()


def kit_gaya(tmp_path):
    d = tmp_path / "racik" / "remotion" / "src" / "kit"
    d.mkdir(parents=True, exist_ok=True)
    nama = {"kiceup-flat": "Stiker Flat", "garis-tipis": "Garis Tipis", "kertas": "Potongan Kertas", "neon-malam": "Neon Malam"}
    (d / "gaya.json").write_text(_json.dumps({k: {"nama": v, "deskripsi": v} for k, v in nama.items()}), encoding="utf-8")


def test_video_animasi_menyebut_gaya_dan_gaya_pilihan_dipasang_saat_dijalankan(tmp_path):
    from dalang import edit

    c = percakapan(tmp_path, aksi="video", id="T49-01", gaya="neon")
    siap_footage(tmp_path, c, tandai=False)
    kit_gaya(tmp_path)
    b = c.kirim("buat video T49-01 gaya neon")
    assert "Gaya visual: Neon Malam (pilihan Anda)" in b.teks
    c.tekan(b)
    assert edit.gaya_animasi("T49-01", tmp_path) == "neon-malam" and revisi.baca("T49-01", tmp_path)["mode"] == "buat"
    # tanpa pilihan: bergilir otomatis dan disebut di ringkasan
    c2 = percakapan(tmp_path / "b", aksi="video", id="T49-01")
    siap_footage(tmp_path / "b", c2, tandai=False)
    kit_gaya(tmp_path / "b")
    assert "(bergilir otomatis)" in c2.kirim("video T49-01").teks


def test_gaya_tidak_boleh_untuk_footage_asli(tmp_path):
    c = percakapan(tmp_path, aksi="video", id="T49-01", sumber="folder", gaya="kertas")
    siap_footage(tmp_path, c)
    kit_gaya(tmp_path)
    b = c.kirim("video T49-01 folder gaya kertas")
    assert "hanya untuk video animasi" in b.teks and not b.tombol


def test_edit_dengan_gaya_mengganti_gaya_video_animasi(tmp_path):
    c = percakapan(tmp_path, aksi="edit", id="T49-01", gaya="kertas")
    c.board.set_status("T49-01", Status.disetujui)
    for s in (Status.siap_diedit, Status.dianalisis, Status.dirender, Status.siap_disetujui):
        c.board.set_status("T49-01", s)
    kit_gaya(tmp_path)
    b = c.kirim("ganti T49-01 jadi gaya kertas")
    assert "Gaya visual diganti ke Potongan Kertas" in b.teks
    c.tekan(b)
    job = revisi.baca("T49-01", tmp_path)
    assert (job["mode"], job["gaya"]) == ("revisi", "kertas") and c.board.get("T49-01").status == Status.revisi_edit


def test_kenali_gaya_dari_kalimat(tmp_path):
    from dalang import edit

    kit_gaya(tmp_path)
    for teks, harapan in (("gaya kertas", "kertas"), ("pakai neon-malam", "neon-malam"), ("gaya neon", "neon-malam"), ("gaya garis tipis", "garis-tipis"),
                          ("latar lebih terang", None), ("kertas ini dibawa", None), ("malam hari di bandung", None), ("gaya", None)):
        assert edit.kenali_gaya(teks, tmp_path) == harapan, teks


def test_niat_video_memaafkan_nilai_aneh_dari_model():
    n = chat.Niat(aksi="video", id="T49-01", sumber="Folder", suara="robot")
    assert (n.sumber, n.suara) == ("folder", None)
    assert chat.Niat(aksi="video", sumber="null").sumber is None


def test_video_ditandai_footage_tanpa_klip_apa_pun_dijelaskan(tmp_path):
    c = percakapan(tmp_path, aksi="video", id="T49-01")
    siap_footage(tmp_path, c)
    (tmp_path / "footage" / "INDEX.csv").write_text(",".join(_footage.COLS) + "\n", encoding="utf-8")
    b = c.kirim("video T49-01")
    assert "belum bisa dibuat" in b.teks and "folder:" in b.teks and "unggah:" in b.teks and not b.tombol
