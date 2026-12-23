"""Revisi otomatis: antrean, pipeline (Claude tiruan + perintah tiruan), pemulihan, izin, dan sambungan Panggung."""

import json
import os
import threading
import time

import pytest
from fastapi.testclient import TestClient

from dalang import revisi
from dalang.board import Board
from dalang.panggung import server
from dalang.schemas import Format, Pilar, Plan, PlanItem, Status

JUDUL = {"X-Panggung": "1"}


def tulis(p, teks):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(teks, encoding="utf-8")


def siapkan(tmp_path, n=1):
    """Papan berisi n video berstatus Revisi edit lengkap dengan bahan Racik."""
    (tmp_path / "data" / "logs").mkdir(parents=True)
    b = Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")
    items = [PlanItem(pilar=Pilar.lore, format=Format.reels_bicara, judul_kerja=f"Video nomor {i}", tanggal_tayang=f"2026-12-0{i}",
                      jam_tayang="19:00", alasan="Slot default, uji revisi") for i in range(1, n + 1)]
    b.add_plan(Plan(minggu="2026-W49", items=items))
    for i in range(1, n + 1):
        tid = f"T49-0{i}"
        for s in (Status.disetujui, Status.siap_diedit, Status.dianalisis, Status.dirender, Status.siap_disetujui):
            b.set_status(tid, s)
        b.set_status(tid, Status.revisi_edit, note="revisi admin: pembawa acara berjilbab")
        d = tmp_path / "data" / "tasks" / tid
        tulis(d / "kreatif.json", json.dumps({"hook": "Kenal Kiceup?", "struktur": [{"durasi_detik": 3}, {"durasi_detik": 27}]}))
        tulis(d / "narasi.txt", "Narasi lama.\n")
        tulis(d / "caption.json", '{"caption": "lama", "hashtags": []}')
        tulis(d / "qa.json", '{"lolos": true, "skor_qa": 5}')
        tulis(tmp_path / "racik" / "remotion" / "src" / "videos" / tid / "Video.tsx", "import React from 'react';\n// lama\n")
        tulis(tmp_path / "racik" / "remotion" / "public" / tid / "data.json", '{"versi": "lama"}')
        tulis(tmp_path / "racik" / "work" / tid / "musik.json", '{"bpm": 100}')
        tulis(tmp_path / "racik" / "output" / tid / "reel.mp4", "reel lama")
    return b


class Tiruan:
    """Claude dan perintah tiruan. `aksi` = daftar fungsi per panggilan Claude yang boleh mengubah file lalu mengembalikan jawaban."""

    def __init__(self, root, board, aksi, tid="T49-01"):
        self.root, self.board, self.aksi, self.tid = root, board, list(aksi), tid
        self.prompt, self.sesi, self.perintah_dijalankan = [], [], []
        self.gagal = {}            # nama perintah → daftar keluaran gagal (dipakai berurutan)
        self.qa = []               # daftar bool lolos per panggilan QA (default lolos)

    def claude(self, prompt, task_id, sesi):
        self.prompt.append(prompt)
        self.sesi.append(sesi)
        self.tid = task_id
        a = self.aksi.pop(0) if self.aksi else (lambda t: "SELESAI")
        return a(self), "sesi-1"

    def video(self, *bagian):
        return self.root.joinpath("racik", "remotion", "src", "videos", self.tid, *bagian)

    def perintah(self, args):
        nama = args[1]
        self.perintah_dijalankan.append(nama)
        if self.gagal.get(nama):
            return False, self.gagal[nama].pop(0)
        if nama == "render":
            tulis(self.root / "racik" / "output" / self.tid / "reel.mp4", "reel baru")
        if nama == "animasi-prepare":
            tulis(self.root / "racik" / "remotion" / "public" / self.tid / "data.json", '{"versi": "baru"}')
        if nama == "qa":
            lolos = self.qa.pop(0) if self.qa else True
            tulis(self.root / "data" / "tasks" / self.tid / "qa.json",
                  json.dumps({"lolos": lolos, "skor_qa": 5 if lolos else 2, "masalah": [] if lolos else ["fakta: klaim karangan"]}))
            self.board.set_status(self.tid, Status.siap_disetujui if lolos else Status.revisi_edit, actor="QA")
        return True, "ok"


def ubah_video(isi="// baru"):
    def a(f):
        tulis(f.video("Video.tsx"), f"import React from 'react';\n{isi}\n")
        return "Sudah diubah."

    return a


def jalankan(tmp_path, b, tiruan, tid="T49-01"):
    revisi.antrekan(tid, tmp_path, "pembawa acara berjilbab")
    revisi.kerjakan_antrean(tmp_path, tiruan.claude, tiruan.perintah)
    return revisi.baca(tid, tmp_path)


def baca(tmp_path, *bagian):
    return tmp_path.joinpath(*bagian).read_text(encoding="utf-8")


def kit_gaya(tmp_path):
    tulis(tmp_path / "racik" / "remotion" / "src" / "kit" / "gaya.json",
          json.dumps({"kiceup-flat": {"nama": "Stiker Flat", "deskripsi": "stiker"}, "kertas": {"nama": "Potongan Kertas", "deskripsi": "kertas kraft bertekstur"}}))


def test_revisi_ganti_gaya_membuat_ulang_data_dengan_gaya_baru_lalu_claude_menulis_ulang(tmp_path):
    b = siapkan(tmp_path)
    kit_gaya(tmp_path)
    f = Tiruan(tmp_path, b, [ubah_video()])
    revisi.antrekan("T49-01", tmp_path, "", gaya="kertas")
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    job = revisi.baca("T49-01", tmp_path)
    assert job["status"] == "selesai", job["pesan"]
    assert f.perintah_dijalankan[0] == "animasi-prepare" and "Potongan Kertas" in job["catatan"]      # data.json dibuat ulang lebih dulu
    assert baca(tmp_path, "data", "tasks", "T49-01", "gaya_animasi.txt").strip() == "kertas"
    assert "Gaya visual video ini: `kertas`" in f.prompt[0] and "kertas kraft bertekstur" in f.prompt[0]


def test_ganti_gaya_ditolak_bila_gaya_tak_dikenal_atau_video_footage(tmp_path):
    siapkan(tmp_path)
    kit_gaya(tmp_path)
    with pytest.raises(revisi.RevisiGagal, match="tidak ada; pilihan"):
        revisi.antrekan("T49-01", tmp_path, "", gaya="neon-lampu")
    tulis(tmp_path / "racik" / "remotion" / "public" / "T49-01" / "data.json", '{"mode": "footage"}')
    with pytest.raises(revisi.RevisiGagal, match="video footage"):
        revisi.antrekan("T49-01", tmp_path, "", gaya="kertas")


def test_ganti_gaya_yang_gagal_memulihkan_gaya_lama(tmp_path):
    b = siapkan(tmp_path)
    kit_gaya(tmp_path)
    tulis(tmp_path / "data" / "tasks" / "T49-01" / "gaya_animasi.txt", "kiceup-flat\n")
    f = Tiruan(tmp_path, b, [lambda f: "TIDAK BISA: bahan kurang"])
    revisi.antrekan("T49-01", tmp_path, "", gaya="kertas")
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    assert revisi.baca("T49-01", tmp_path)["status"] == "gagal"
    assert baca(tmp_path, "data", "tasks", "T49-01", "gaya_animasi.txt").strip() == "kiceup-flat"     # tidak setengah berganti


def test_tautan_contoh_di_catatan_diunduh_program_dan_polanya_masuk_prompt(tmp_path, monkeypatch):
    from dalang import referensi

    b = siapkan(tmp_path)
    monkeypatch.setattr(referensi, "siapkan", lambda url, root, **kw: {
        "lembar": "referensi/youtu-be-1234abcd/lembar.jpg", "durasi": 9.0, "shot": 3, "rata_shot": 3.0, "potongan_per_10_detik": 2.2,
        "waktu_frame": [0.0], "ucapan": [{"text": "huss huss"}]})
    f = Tiruan(tmp_path, b, [ubah_video()])
    revisi.antrekan("T49-01", tmp_path, "buat animasi seperti https://youtu.be/abc123 tapi versi skit motor")
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    assert revisi.baca("T49-01", tmp_path)["status"] == "selesai"
    assert "referensi/youtu-be-1234abcd/lembar.jpg" in f.prompt[0] and "POLANYA" in f.prompt[0] and "versi skit motor" in f.prompt[0]


def test_tautan_contoh_gagal_diunduh_tidak_menggagalkan_revisi(tmp_path, monkeypatch):
    from dalang import referensi

    b = siapkan(tmp_path)

    def gagal(url, root, **kw):
        raise referensi.ReferensiGagal("login required")

    monkeypatch.setattr(referensi, "siapkan", gagal)
    f = Tiruan(tmp_path, b, [ubah_video()])
    revisi.antrekan("T49-01", tmp_path, "seperti https://www.instagram.com/reel/x/ tapi skit")
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    assert revisi.baca("T49-01", tmp_path)["status"] == "selesai"
    assert "login required" in f.prompt[0] and "jangan menjawab TIDAK BISA" in f.prompt[0]


@pytest.mark.parametrize("teks,detik", [("buat durasi boleh semenit", 60), ("sampai 1 menit ya", 60), ("maks 45 detik", 45),
                                         ("2 menit", 120), ("5 menit", 180), ("tambah 3 detik", None), ("ganti warna", None), ("1,5 menit", 90)])
def test_durasi_diminta_dibaca_dari_catatan(teks, detik):
    assert revisi.durasi_diminta(teks) == detik


def test_durasi_diminta_melonggarkan_batas_dan_dicatat_untuk_qa(tmp_path):
    b = siapkan(tmp_path)
    f = Tiruan(tmp_path, b, [ubah_video()])
    revisi.antrekan("T49-01", tmp_path, "buat versi panjang, durasi boleh semenit")
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    assert revisi.baca("T49-01", tmp_path)["status"] == "selesai"
    assert "63" in f.prompt[0] and "narasi.txt" in f.prompt[0] and "semenit" in f.prompt[0].lower()      # batas atas 60 + 3 dtk, narasi boleh ditulis ulang
    assert (tmp_path / "data" / "tasks" / "T49-01" / "durasi_diminta.txt").read_text(encoding="utf-8").strip() == "60"


def test_tautan_contoh_melewati_resep_bawaan_konten(tmp_path, monkeypatch):
    from dalang import referensi

    b = siapkan(tmp_path)
    monkeypatch.setattr(referensi, "siapkan", lambda url, root, **kw: {
        "lembar": "referensi/x/lembar.jpg", "durasi": 9.0, "shot": 3, "rata_shot": 3.0, "potongan_per_10_detik": 2.2, "waktu_frame": [0.0], "ucapan": []})

    def tak_boleh(*a, **k):
        raise AssertionError("resep bawaan tidak boleh dipilih bila ada video contoh")

    monkeypatch.setattr(revisi.resep, "untuk", tak_boleh)
    f = Tiruan(tmp_path, b, [ubah_video()])
    revisi.antrekan("T49-01", tmp_path, "seperti https://youtu.be/abc123 tapi skit motor")
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    job = revisi.baca("T49-01", tmp_path)
    assert job["status"] == "selesai", job["pesan"]
    assert "Tanpa resep" in f.prompt[0] and "video contoh" in f.prompt[0]


def test_video_contoh_tidak_menyalakan_mode_utama_sendiri(tmp_path, monkeypatch):
    from dalang import lagu_luar, referensi

    b = siapkan(tmp_path)
    monkeypatch.setattr(referensi, "siapkan", lambda url, root, **kw: {
        "lembar": "referensi/x/lembar.jpg", "durasi": 9.0, "shot": 3, "rata_shot": 3.0, "potongan_per_10_detik": 2.2, "waktu_frame": [0.0], "ucapan": []})
    monkeypatch.setattr(lagu_luar, "info", lambda tid, root: {"url": "https://youtu.be/a", "utama": False, "dipasang": True})

    dipanggil = []
    monkeypatch.setattr(lagu_luar, "atur_utama", lambda *a, **k: dipanggil.append(a))
    f = Tiruan(tmp_path, b, [ubah_video()])
    revisi.antrekan("T49-01", tmp_path, "seperti https://youtu.be/abc123 tapi skit")
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    assert revisi.baca("T49-01", tmp_path)["status"] == "selesai"
    assert dipanggil == []                                       # narasi admin tidak dibisukan diam-diam


def test_lagu_utama_memberi_ketukan_ke_prompt_dan_dipasang_sesudah_render(tmp_path, monkeypatch):
    from dalang import lagu_luar

    b = siapkan(tmp_path)
    monkeypatch.setattr(lagu_luar, "blok_utama", lambda tid, root, durasi: "\n## Lagu jadi suara utama\nKETUKAN 0.5 1.0\n"
                        if tid == "T49-01" else "")
    dipasang = []
    monkeypatch.setattr(lagu_luar, "pasang_bila_ada", lambda tid, root: dipasang.append(tid) or True)
    f = Tiruan(tmp_path, b, [ubah_video()])
    jalankan(tmp_path, b, f)
    assert revisi.baca("T49-01", tmp_path)["status"] == "selesai"
    assert "KETUKAN 0.5 1.0" in f.prompt[0]
    assert dipasang == ["T49-01"] and f.perintah_dijalankan.index("render") < f.perintah_dijalankan.index("qa")


def test_revisi_tanpa_tautan_tidak_memuat_bagian_referensi(tmp_path):
    b = siapkan(tmp_path)
    f = Tiruan(tmp_path, b, [ubah_video()])
    jalankan(tmp_path, b, f)
    assert "Referensi dari tautan admin" not in f.prompt[0]


def test_revisi_berhasil_sampai_siap_disetujui(tmp_path):
    b = siapkan(tmp_path)
    f = Tiruan(tmp_path, b, [ubah_video()])
    job = jalankan(tmp_path, b, f)
    assert job["status"] == "selesai" and b.get("T49-01").status == Status.siap_disetujui
    assert f.perintah_dijalankan == ["typecheck", "stills", "render", "qa"]
    assert len(f.prompt) == 2 and f.sesi == [None, "sesi-1"]                      # ubah, lalu periksa frame di sesi yang sama
    assert "pembawa acara berjilbab" in f.prompt[0] and "27" in f.prompt[0] and "lembar_stills.jpg" in f.prompt[1]
    assert not (tmp_path / "data" / "logs" / "revisi.lock").exists()


def test_narasi_berubah_membuat_suara_lagi(tmp_path):
    b = siapkan(tmp_path)

    def ubah_narasi(f):
        tulis(f.root / "data" / "tasks" / f.tid / "narasi.txt", "Narasi baru.\n")
        return "ok"

    f = Tiruan(tmp_path, b, [ubah_narasi])
    assert jalankan(tmp_path, b, f)["status"] == "selesai"
    assert f.perintah_dijalankan == ["animasi-prepare", "typecheck", "stills", "render", "qa"]


def test_galat_cek_tipe_dikirim_balik_ke_claude(tmp_path):
    b = siapkan(tmp_path)
    f = Tiruan(tmp_path, b, [ubah_video("// rusak"), ubah_video("// diperbaiki")])
    f.gagal["typecheck"] = ["Video.tsx(2,1): error TS1005"]
    assert jalankan(tmp_path, b, f)["status"] == "selesai"
    assert "TS1005" in f.prompt[1] and f.perintah_dijalankan.count("render") == 1


@pytest.mark.parametrize("kasus", ["habis", "tidak_bisa", "tanpa_perubahan", "claude_error", "qa_menolak"])
def test_kegagalan_mengembalikan_semua_file(tmp_path, kasus):
    b = siapkan(tmp_path)
    aksi = [ubah_video(f"// coba {i}") for i in range(10)]
    if kasus == "tidak_bisa":
        aksi = [lambda f: "TIDAK BISA: perlu mengubah kit bersama"]
    if kasus == "tanpa_perubahan":
        aksi = [lambda f: "Sudah sesuai."]
    if kasus == "claude_error":
        def meledak(f):
            tulis(f.video("Baru.tsx"), "x")
            raise revisi.RevisiGagal("kuota habis")
        aksi = [meledak]
    f = Tiruan(tmp_path, b, aksi)
    if kasus == "habis":
        f.gagal["typecheck"] = ["error"] * 10
    if kasus == "qa_menolak":
        f.qa = [False] * 10
    job = jalankan(tmp_path, b, f)
    assert job["status"] == "gagal" and job["pesan"]
    assert b.get("T49-01").status == Status.revisi_edit
    assert "// lama" in baca(tmp_path, "racik", "remotion", "src", "videos", "T49-01", "Video.tsx")
    assert not (tmp_path / "racik" / "remotion" / "src" / "videos" / "T49-01" / "Baru.tsx").exists()
    assert baca(tmp_path, "racik", "output", "T49-01", "reel.mp4") == "reel lama"
    assert json.loads(baca(tmp_path, "data", "tasks", "T49-01", "qa.json"))["lolos"] is True
    assert len(f.prompt) <= revisi.MAKS_PANGGILAN
    if kasus == "tidak_bisa":
        assert "kit bersama" in job["pesan"] and "render" not in f.perintah_dijalankan


def test_qa_menolak_lalu_diperbaiki(tmp_path):
    b = siapkan(tmp_path)
    f = Tiruan(tmp_path, b, [ubah_video("// a"), lambda f: "SELESAI", ubah_video("// b")])
    f.qa = [False, True]
    assert jalankan(tmp_path, b, f)["status"] == "selesai"
    assert "klaim karangan" in f.prompt[2] and f.perintah_dijalankan.count("render") == 2


def test_perbaikan_di_percobaan_terakhir_tetap_dirender_dan_diperiksa_qa(tmp_path):
    b = siapkan(tmp_path)
    f = Tiruan(tmp_path, b, [ubah_video(f"// {i}") for i in range(revisi.MAKS_PANGGILAN)])
    f.gagal["typecheck"] = ["error"] * (revisi.MAKS_PANGGILAN - 1)          # baru bersih di percobaan terakhir
    assert jalankan(tmp_path, b, f)["status"] == "selesai"
    assert len(f.prompt) == revisi.MAKS_PANGGILAN and f.perintah_dijalankan[-2:] == ["render", "qa"]


@pytest.mark.parametrize("baris", ["import fs from 'fs';","import x from '../../../../.env';", "const y = require('child_process');",
                                   "fetch('https://contoh.example/a');"])
def test_kode_di_luar_batas_tidak_dirender(tmp_path, baris):
    b = siapkan(tmp_path)
    f = Tiruan(tmp_path, b, [ubah_video(baris)] + [lambda f: "ok"] * 10)
    assert jalankan(tmp_path, b, f)["status"] == "gagal"
    assert not {"typecheck", "stills", "render"} & set(f.perintah_dijalankan)


def test_impor_3d_diizinkan_tetapi_useframe_tidak(tmp_path):
    siapkan(tmp_path)
    video = tmp_path / "racik" / "remotion" / "src" / "videos" / "T49-01" / "Video.tsx"
    sah = ("import * as THREE from 'three';\nimport {ThreeCanvas} from '@remotion/three';\n"
           "import {useThree} from '@react-three/fiber';\nimport {Panggung3D} from '../../kit3d';\n// useFrame dilarang\n")
    video.write_text(sah, encoding="utf-8")
    assert revisi.cek_kode("T49-01", tmp_path) == ""
    video.write_text(sah + "useFrame(() => {});\n", encoding="utf-8")
    assert "useFrame" in revisi.cek_kode("T49-01", tmp_path)
    video.write_text("import {Effect} from 'three/examples/jsm/loaders/GLTFLoader';\n", encoding="utf-8")
    assert "tidak diizinkan" in revisi.cek_kode("T49-01", tmp_path)
    for paket, boleh in (("@remotion/transitions", True), ("@remotion/transitions/fade", True), ("@remotion/shapes", True),
                         ("@remotion/captions", False), ("@remotion/fonts", False), ("@remotion/media", False), ("fs", False)):
        assert bool(revisi.IMPOR_SAH.match(paket)) is boleh, paket


def test_status_diubah_orang_lain_menghentikan_pekerjaan(tmp_path):
    b = siapkan(tmp_path)

    def batalkan(f):
        f.board.cancel(f.tid, "operator")
        return ubah_video()(f)

    f = Tiruan(tmp_path, b, [batalkan])
    assert jalankan(tmp_path, b, f)["status"] == "gagal"
    assert b.get("T49-01").status == Status.dibatalkan and "render" not in f.perintah_dijalankan


def test_antrean_satu_per_satu_dan_hanya_satu_pekerja(tmp_path):
    b = siapkan(tmp_path, n=2)
    f = Tiruan(tmp_path, b, [])
    urutan = []

    def claude(prompt, task_id, sesi):
        urutan.append(task_id)
        assert revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah) is None        # pekerja kedua ditolak
        f.tid = task_id
        if sesi is None:
            ubah_video()(f)
        return "ok", "s"

    revisi.antrekan("T49-01", tmp_path, "a")
    revisi.antrekan("T49-02", tmp_path, "b")
    assert revisi.kerjakan_antrean(tmp_path, claude, f.perintah) == ["T49-01", "T49-02"]
    assert urutan == ["T49-01", "T49-01", "T49-02", "T49-02"]


def test_keadaan_basi_dan_antrean_ganda(tmp_path):
    siapkan(tmp_path)
    revisi.antrekan("T49-01", tmp_path, "pertama")
    assert revisi.antrekan("T49-01", tmp_path, "kedua")["catatan"] == "pertama"       # tidak digandakan
    assert revisi.keadaan("T49-01", tmp_path)["status"] == "antre"
    assert revisi.keadaan("T49-01", tmp_path, kini=time.time() + 120)["status"] == "gagal"
    p = tmp_path / "data" / "tasks" / "T49-01" / "revisi.json"
    p.write_text(json.dumps({**revisi.baca("T49-01", tmp_path), "status": "bekerja"}), encoding="utf-8")
    assert revisi.keadaan("T49-01", tmp_path)["status"] == "gagal"                    # tidak ada pekerja hidup
    kunci = tmp_path / "data" / "logs" / "revisi.lock"
    kunci.write_text("1", encoding="utf-8")
    assert revisi.keadaan("T49-01", tmp_path)["status"] == "bekerja"
    os.utime(kunci, (time.time() - 300, time.time() - 300))
    assert revisi.keadaan("T49-01", tmp_path)["status"] == "gagal"


def test_catatan_dari_terminal_terbaca_pekerja_revisi(tmp_path):
    # `dalang ubah <ID> "Revisi edit" --catatan x` dulu menyimpan catatan tanpa awalan → "tidak ada catatan revisi" (T03-01, 11 Des)
    assert revisi.tandai_catatan("ikuti ritme") == "revisi operator: ikuti ritme"
    assert revisi.tandai_catatan("revisi admin: x") == "revisi admin: x" and revisi.tandai_catatan("") == ""
    b = siapkan(tmp_path)
    for s in (Status.dirender, Status.siap_disetujui):
        b.set_status("T49-01", s)
    b.set_status("T49-01", Status.revisi_edit, note=revisi.tandai_catatan("potong lebih cepat"), actor="operator")
    assert revisi.catatan_dari_papan("T49-01", tmp_path) == "potong lebih cepat"


def test_coba_lagi_sesudah_ditolak_qa_tanpa_catatan(tmp_path):
    # T52-09: Coba lagi = "tidak ada catatan revisi" karena qa.json sudah dipulihkan ke hasil naskah (tanpa masalah)
    from test_keputusan import minggu

    b = minggu(tmp_path)
    for s in (Status.disetujui, Status.siap_diedit, Status.dianalisis, Status.dirender):
        b.set_status("T49-01", s)
    b.set_status("T49-01", Status.revisi_edit, note="QA render menolak; lihat qa.json", actor="qa")
    assert revisi.antrekan("T49-01", tmp_path)["catatan"] == revisi.CATATAN_ULANG_QA


def test_antrekan_menolak_status_lain_dan_id_aneh(tmp_path):
    b = siapkan(tmp_path)
    with pytest.raises(revisi.RevisiGagal):
        revisi.antrekan("../x", tmp_path, "a")
    b.set_status("T49-01", Status.dirender)
    b.set_status("T49-01", Status.siap_disetujui)
    with pytest.raises(revisi.RevisiGagal, match="Siap disetujui"):
        revisi.antrekan("T49-01", tmp_path, "a")


def test_sisa_pekerjaan_terputus_dipulihkan_dulu(tmp_path):
    b = siapkan(tmp_path)
    revisi.cadangkan("T49-01", tmp_path)
    video = tmp_path / "racik" / "remotion" / "src" / "videos" / "T49-01" / "Video.tsx"
    video.write_text("setengah jadi", encoding="utf-8")
    dilihat = []

    def periksa(f):
        dilihat.append(video.read_text(encoding="utf-8"))
        return ubah_video()(f)

    assert jalankan(tmp_path, b, Tiruan(tmp_path, b, [periksa]))["status"] == "selesai"
    assert "// lama" in dilihat[0]


def test_perintah_claude_dibatasi(tmp_path):
    cmd = revisi.perintah_claude("claude", "T49-06", None, "sonnet")
    teks = " ".join(cmd)
    for bendera in ("--restricted", "--safe-mode", "--strict-mcp-config", "dontAsk", "--permission-prompts none"):
        assert bendera in teks
    assert cmd[cmd.index("--tools") + 1] == "Read,Glob,Grep,Edit,Write"
    izin = [x for x in cmd if x.startswith("Edit(")]
    assert izin and all("T49-06" in x for x in izin) and "Read(./.env)" in cmd
    assert "bypassPermissions" not in teks and "--resume" not in cmd
    assert revisi.perintah_claude("claude", "T49-06", "abc", "sonnet")[-2:] == ["--resume", "abc"]


def test_claude_asli_memakai_effort_dan_mencatat_pemakaian(tmp_path, monkeypatch):
    from dalang import banding_model

    (tmp_path / "data" / "tasks" / "T52-02").mkdir(parents=True)
    dipanggil = {}

    class Hasil:
        returncode, stderr = 0, ""
        stdout = json.dumps({"result": "ok", "session_id": "s1", "num_turns": 7, "duration_ms": 90000,
                             "total_cost_usd": 1.25, "usage": {"input_tokens": 10, "output_tokens": 500}})

    def jalankan(cmd, **kw):
        dipanggil["cmd"] = cmd
        return Hasil()

    monkeypatch.setattr(revisi.shutil, "which", lambda _: "claude")
    monkeypatch.setattr(revisi.subprocess, "run", jalankan)
    monkeypatch.setenv("REVISI_MODEL", "claude-opus-5-5")
    monkeypatch.setenv("REVISI_EFFORT", "medium")
    assert revisi.claude_asli(tmp_path)("p", "T52-02", None) == ("ok", "s1")
    cmd = dipanggil["cmd"]
    assert cmd[cmd.index("--model") + 1] == "claude-opus-5-5" and cmd[cmd.index("--effort") + 1] == "medium"
    [c] = banding_model.baca("T52-02", tmp_path)
    assert (c["model"], c["effort"], c["giliran"], c["detik"], c["token_keluar"]) == ("claude-opus-5-5", "medium", 7, 90.0, 500)
    # folder minggu (jalur rencana) tidak dibuatkan catatan
    revisi.claude_asli(tmp_path)("p", "2026-W52", None)
    assert not (tmp_path / "data" / "tasks" / "2026-W52").exists()


def test_lingkungan_claude_tanpa_rahasia():
    asal = {"PATH": "x", "ANTHROPIC_API_KEY": "a", "GROQ_API_KEY": "b", "TELEGRAM_BOT_TOKEN": "c", "CLAUDECODE": "1",
            "CLAUDE_CONFIG_DIR": "d", "GOOGLE_SERVICE_ACCOUNT_JSON": "e", "USERPROFILE": "u"}
    assert revisi.lingkungan_claude(asal) == {"PATH": "x", "CLAUDE_CONFIG_DIR": "d", "USERPROFILE": "u"}


def test_permintaan_bisa_diubah_saat_mengulang(tmp_path):
    """Permintaan yang ditolak ("TIDAK BISA") harus bisa diganti; mengulang yang sama pasti gagal lagi."""
    b = siapkan(tmp_path)
    c, dipanggil = klien_ulang(tmp_path)
    r = c.post("/api/revisi", json={"id": "T49-01", "catatan": "  warna kerudung   hijau "}, headers=JUDUL)
    assert r.status_code == 200 and dipanggil
    assert revisi.baca("T49-01", tmp_path)["catatan"] == "warna kerudung hijau"
    assert b.get("T49-01").catatan.endswith("revisi admin: warna kerudung hijau")
    sedang = c.post("/api/revisi", json={"id": "T49-01", "catatan": "ganti lagi"}, headers=JUDUL)
    assert sedang.status_code == 409 and "ganti lagi" not in b.get("T49-01").catatan      # sedang dikerjakan: tidak diubah


def test_permintaan_baru_hanya_untuk_revisi_edit(tmp_path):
    b = siapkan(tmp_path)
    b.set_status("T49-01", Status.dirender)
    b.set_status("T49-01", Status.siap_disetujui)
    c, dipanggil = klien_ulang(tmp_path)
    r = c.post("/api/revisi", json={"id": "T49-01", "catatan": "x"}, headers=JUDUL)
    assert r.status_code == 409 and dipanggil == [] and "revisi admin: x" not in b.get("T49-01").catatan
    assert c.post("/api/revisi", json={"id": "T49-99", "catatan": "x"}, headers=JUDUL).status_code == 409


def klien_ulang(tmp_path):
    return klien(tmp_path, otomatis=True)


def test_papan_aman_ditulis_bersamaan(tmp_path):
    b = siapkan(tmp_path, n=4)

    def catat(tid):
        sendiri = Board(b.path, b.log_path)
        for i in range(15):
            sendiri.set_status(tid, Status.revisi_edit, note=f"n{i}")

    benang = [threading.Thread(target=catat, args=(f"T49-0{i}",)) for i in range(1, 5)]
    for t in benang:
        t.start()
    for t in benang:
        t.join()
    assert all(t.catatan.endswith("n14") and "n0 |" in t.catatan for t in b.list())


def klien(tmp_path, **kw):
    dipanggil = []
    app = server.create_app(root=tmp_path, events_file=tmp_path / "data" / "logs" / "events.jsonl",
                            host_boleh=("testserver",), pekerja=lambda root: dipanggil.append(root), **kw)
    return TestClient(app), dipanggil


def siap_diputuskan(tmp_path):
    b = siapkan(tmp_path)
    b.set_status("T49-01", Status.dirender)
    b.set_status("T49-01", Status.siap_disetujui)
    return b


def test_tombol_revisi_memanggil_pekerja(tmp_path):
    siap_diputuskan(tmp_path)
    c, dipanggil = klien(tmp_path, otomatis=True)
    r = c.post("/api/putusan", json={"jenis": "tayang", "id": "T49-01", "putusan": "revisi", "catatan": "ganti warna"}, headers=JUDUL)
    assert r.status_code == 200 and r.json()["revisi"] == "antre" and dipanggil == [tmp_path]
    t = c.get("/api/tugas").json()["tugas"][0]
    assert t["revisi"]["status"] == "antre" and t["revisi"]["catatan"] == "ganti warna"


def test_tanpa_otomatis_hanya_mengubah_papan(tmp_path):
    siap_diputuskan(tmp_path)
    c, dipanggil = klien(tmp_path)
    r = c.post("/api/putusan", json={"jenis": "tayang", "id": "T49-01", "putusan": "revisi", "catatan": "x"}, headers=JUDUL)
    assert r.status_code == 200 and dipanggil == [] and revisi.baca("T49-01", tmp_path) is None
    assert c.post("/api/revisi", json={"id": "T49-01"}, headers=JUDUL).status_code == 409


def test_coba_lagi_dijaga_seperti_putusan(tmp_path):
    siapkan(tmp_path)
    c, dipanggil = klien(tmp_path, otomatis=True)
    assert c.post("/api/revisi", json={"id": "T49-01"}).status_code == 403
    assert c.post("/api/revisi", json={"id": "T49-01"}, headers={**JUDUL, "Origin": "https://jahat.example"}).status_code == 403
    assert c.post("/api/revisi", json={}, headers=JUDUL).status_code == 422
    assert dipanggil == []
    assert c.post("/api/revisi", json={"id": "T49-01"}, headers=JUDUL).status_code == 200
    assert revisi.baca("T49-01", tmp_path)["catatan"] == "pembawa acara berjilbab"      # catatan diambil dari papan
    c2, _ = klien(tmp_path, otomatis=True, replay=[])
    assert c2.post("/api/revisi", json={"id": "T49-01"}, headers=JUDUL).status_code == 409
