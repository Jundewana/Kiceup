"""Tombol "Buat video": video baru dari naskah, lewat pekerja dan pengaman yang sama dengan revisi."""

import json

import pytest
from fastapi.testclient import TestClient
from test_revisi import JUDUL, Tiruan, tulis

from dalang import events, revisi
from dalang.board import Board
from dalang.panggung import server, tugas as tugas_mod
from dalang.schemas import Format, Pilar, Plan, PlanItem, Status

INDEX = """// Daftar video.
import React from 'react';
import {Video as T49_01} from './T49-01/Video';

export const VIDEO: Record<string, React.FC> = {
  'T49-01': T49_01,
};
"""
TID = "T50-01"


def berkas(tmp_path, *bagian):
    return tmp_path.joinpath(*bagian)


def video(tmp_path, *bagian):
    return berkas(tmp_path, "racik", "remotion", "src", "videos", *bagian)


def baca_index(tmp_path):
    return video(tmp_path, "index.ts").read_text(encoding="utf-8")


def siapkan(tmp_path, format=Format.reels_broll, naskah_lolos=True, setuju=True):
    (tmp_path / "data" / "logs").mkdir(parents=True)
    b = Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")
    b.add_plan(Plan(minggu="2026-W50", items=[PlanItem(pilar=Pilar.skit, format=format, judul_kerja="Drama pinjam motor",
                                                       tanggal_tayang="2026-12-07", jam_tayang="19:00", alasan="Slot default, uji buat")]))
    if setuju:
        b.set_status(TID, Status.disetujui)
    d = berkas(tmp_path, "data", "tasks", TID)
    tulis(d / "kreatif.json", json.dumps({"hook": "Butuh motor?", "struktur": [{"durasi_detik": 3}, {"durasi_detik": 17}]}))
    tulis(d / "qa.json", json.dumps({"lolos": naskah_lolos, "tahap": "naskah", "skor_qa": 5}))
    tulis(video(tmp_path, "index.ts"), INDEX)
    return b


class Pembuat(Tiruan):
    def perintah(self, args):
        if args[1] == "edit-siapkan":
            self.perintah_dijalankan.append("edit-siapkan")
            if self.gagal.get("edit-siapkan"):
                return False, self.gagal["edit-siapkan"].pop(0)
            tulis(self.root / "data" / "tasks" / self.tid / "narasi.txt", "Draf narasi.\n")
            tulis(self.root / "racik" / "remotion" / "public" / self.tid / "data.json", '{"versi": "draf"}')
            if self.board.get(self.tid).status == Status.disetujui:
                self.board.set_status(self.tid, Status.siap_diedit)
                self.board.set_status(self.tid, Status.dianalisis)
            return True, "ok"
        return super().perintah(args)


def tulis_video(caption=True, narasi=False):
    def a(f):
        tulis(f.video("Video.tsx"), "import React from 'react';\nexport const Video: React.FC = () => null; // jadi\n")
        if caption:
            tulis(f.root / "data" / "tasks" / f.tid / "caption.json", '{"caption": "baru", "hashtags": []}')
        if narasi:
            tulis(f.root / "data" / "tasks" / f.tid / "narasi.txt", "Narasi tulisan Claude.\n")
        return "Video dibuat."

    return a


def buat(tmp_path, b, f):
    revisi.antrekan_buat(TID, tmp_path)
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    return revisi.baca(TID, tmp_path)


def test_video_baru_sampai_siap_disetujui(tmp_path):
    b = siapkan(tmp_path)
    dilihat = []

    def periksa_bahan(f):
        dilihat.extend([f.video("Video.tsx").exists(), "'T50-01': T50_01," in baca_index(tmp_path)])
        return tulis_video(narasi=True)(f)

    f = Pembuat(tmp_path, b, [periksa_bahan], tid=TID)
    job = buat(tmp_path, b, f)
    assert job["status"] == "selesai", job["pesan"]
    assert b.get(TID).status == Status.siap_disetujui
    assert dilihat == [True, True]                                  # kerangka dan pendaftaran sudah ada sebelum Claude bekerja
    assert f.perintah_dijalankan == ["edit-siapkan", "animasi-prepare", "typecheck", "stills", "render", "qa"]
    assert "Drama pinjam motor" not in f.prompt[0] and "T50-01" in f.prompt[0] and "racik-animasi" in f.prompt[0]
    indeks = baca_index(tmp_path)
    assert "import {Video as T50_01} from './T50-01/Video';" in indeks and "'T49-01': T49_01," in indeks
    ev = events.read_events(tmp_path / "data" / "logs" / "events.jsonl")
    assert ("Kreatif", "Racik", "T50-01 video: naskah diterima") in [(e["dari"], e["ke"], e["aksi"]) for e in ev]


def test_tanpa_caption_diminta_lagi(tmp_path):
    b = siapkan(tmp_path)

    def hanya_caption(f):
        tulis(f.root / "data" / "tasks" / f.tid / "caption.json", '{"caption": "menyusul", "hashtags": []}')
        return "ok"

    f = Pembuat(tmp_path, b, [tulis_video(caption=False), hanya_caption], tid=TID)
    assert buat(tmp_path, b, f)["status"] == "selesai"
    assert "caption.json" in f.prompt[1] and f.perintah_dijalankan.count("render") == 1


@pytest.mark.parametrize("kasus", ["suara", "tidak_bisa", "tanpa_perubahan", "qa_menolak"])
def test_gagal_membersihkan_sisa_dan_bisa_diulang(tmp_path, kasus):
    b = siapkan(tmp_path)
    aksi = [tulis_video() if i == 0 else (lambda f: "SELESAI") for i in range(10)]
    if kasus == "tidak_bisa":
        aksi = [lambda f: "TIDAK BISA: bahan kurang"]
    if kasus == "tanpa_perubahan":
        aksi = [lambda f: "Sudah."]
    f = Pembuat(tmp_path, b, aksi, tid=TID)
    if kasus == "suara":
        f.gagal["edit-siapkan"] = ["internet mati"]
    if kasus == "qa_menolak":
        f.qa = [False] * 10
    job = buat(tmp_path, b, f)
    assert job["status"] == "gagal" and job["pesan"]
    assert not video(tmp_path, TID).exists() and baca_index(tmp_path) == INDEX
    assert not berkas(tmp_path, "data", "tasks", TID, "caption.json").exists()
    assert tugas_mod.hitung(tmp_path, "2026-W50")["tugas"][0]["revisi"]["status"] == "gagal"
    ulang = Pembuat(tmp_path, b, [tulis_video()], tid=TID)
    job = buat(tmp_path, b, ulang)
    assert job["status"] == "selesai", job["pesan"]


@pytest.mark.parametrize("siap, pesan", [
    (dict(setuju=False), "Direncanakan"),
    (dict(naskah_lolos=False), "naskah"),
    (dict(format=Format.poster), "poster"),
])
def test_antrekan_buat_menolak_yang_belum_siap(tmp_path, siap, pesan):
    siapkan(tmp_path, **siap)
    with pytest.raises(revisi.RevisiGagal, match=pesan):
        revisi.antrekan_buat(TID, tmp_path)


def test_item_footage_tidak_diam_diam_dibuat_animasi(tmp_path):
    b = siapkan(tmp_path)
    b.set_status(TID, Status.disetujui, note="[produksi: footage]")
    with pytest.raises(revisi.RevisiGagal, match="footage asli.*sumber klip"):
        revisi.antrekan_buat(TID, tmp_path)


# ------------------------------------------------------------ video dari footage asli
def klip_di_indeks(tmp_path, n=3, durasi=10):
    (tmp_path / "footage").mkdir(exist_ok=True)
    baris = ["file,deskripsi,tag,durasi_detik,orientasi"] + [f"stock/Motor/k{i}.mp4,klip {i},skit;skuter,{durasi},9:16" for i in range(n)]
    (tmp_path / "footage" / "INDEX.csv").write_text("\n".join(baris) + "\n", encoding="utf-8")


class PembuatFootage(Pembuat):
    """`edit-siapkan --footage` tiruan: memilih klip (mencatatnya terpakai) dan membuat data.json bermode footage."""

    def perintah(self, args):
        if args[1] == "edit-siapkan":
            from dalang import footage_pakai

            self.perintah_dijalankan.append("edit-siapkan")
            self.args_siapkan = list(args[2:])
            if self.gagal.get("edit-siapkan"):
                return False, self.gagal["edit-siapkan"].pop(0)
            footage_pakai.tandai(self.tid, ["stock/Motor/k0.mp4", "stock/Motor/k1.mp4"], self.root)
            tulis(self.root / "data" / "tasks" / self.tid / "narasi.txt", "Draf narasi.\n")
            tulis(self.root / "racik" / "remotion" / "public" / self.tid / "data.json", '{"mode": "footage", "alur": "narasi"}')
            if self.board.get(self.tid).status == Status.disetujui:
                self.board.set_status(self.tid, Status.siap_diedit)
                self.board.set_status(self.tid, Status.dianalisis)
            return True, "ok"
        return super().perintah(args)


def test_video_footage_memakai_prompt_dan_perintah_footage(tmp_path):
    b = siapkan(tmp_path)
    klip_di_indeks(tmp_path)
    f = PembuatFootage(tmp_path, b, [tulis_video(narasi=True)], tid=TID)
    revisi.antrekan_buat(TID, tmp_path, "folder")
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    job = revisi.baca(TID, tmp_path)
    assert job["status"] == "selesai", job["pesan"]
    assert f.args_siapkan == [TID, "--footage", "--sumber", "folder"]
    assert "footage-narasi" in f.perintah_dijalankan and "animasi-prepare" not in f.perintah_dijalankan     # suara ulang tidak merusak klip
    assert "footage asli" in f.prompt[0] and "racik-footage" in f.prompt[0] and "racik/remotion/.claude/skills/remotion-best-practices" in f.prompt[0]
    assert b.get(TID).status == Status.siap_disetujui
    from dalang import footage_pakai
    assert set(footage_pakai.terpakai(tmp_path).values()) == {TID}                # klip tetap terpakai sesudah berhasil


class PembuatSuaraManusia(PembuatFootage):
    """Seperti `edit-siapkan --footage --suara-manusia`: narasi.txt = transkripsi dan data.json bertanda suara manusia."""

    def perintah(self, args):
        if args[1] == "edit-siapkan":
            ok, isi = super().perintah(args)
            tulis(self.root / "data" / "tasks" / self.tid / "narasi.txt", "Transkripsi suara Arjun.\n")
            tulis(self.root / "racik" / "remotion" / "public" / self.tid / "data.json", '{"mode": "footage", "suara": "manusia"}')
            return ok, isi
        return super().perintah(args)


def taruh_suara(tmp_path, nama="suara.m4a"):
    masuk = tmp_path / "footage" / "masuk" / TID
    masuk.mkdir(parents=True, exist_ok=True)
    (masuk / nama).write_bytes(b"x")


def test_suara_manusia_perlu_berkas_audio(tmp_path):
    siapkan(tmp_path)
    klip_di_indeks(tmp_path)
    with pytest.raises(revisi.RevisiGagal, match="belum ada audio voice over"):
        revisi.antrekan_buat(TID, tmp_path, None, "manusia")
    with pytest.raises(revisi.RevisiGagal, match="belum ada audio voice over"):
        revisi.antrekan_buat(TID, tmp_path, "folder", "manusia")
    with pytest.raises(revisi.RevisiGagal, match="tidak dikenal"):
        revisi.antrekan_buat(TID, tmp_path, "folder", "robot")
    assert revisi.baca(TID, tmp_path) is None


def test_suara_manusia_memakai_flag_dan_prompt_khusus(tmp_path):
    b = siapkan(tmp_path)
    klip_di_indeks(tmp_path)
    taruh_suara(tmp_path)
    f = PembuatSuaraManusia(tmp_path, b, [tulis_video()], tid=TID)
    revisi.antrekan_buat(TID, tmp_path, "folder", "manusia")
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    job = revisi.baca(TID, tmp_path)
    assert job["status"] == "selesai", job["pesan"]
    assert f.args_siapkan == [TID, "--footage", "--sumber", "folder", "--suara-manusia"]
    assert "rekaman manusia (tetap)" in f.prompt[0] and f"data/tasks/{TID}/narasi.txt" in f.prompt[0]     # {id} terisi di catatan suara
    assert "footage-narasi" not in f.perintah_dijalankan                                                  # suara manusia tidak dibuat ulang


def test_narasi_suara_manusia_tidak_boleh_diubah_claude(tmp_path):
    b = siapkan(tmp_path)
    klip_di_indeks(tmp_path)
    taruh_suara(tmp_path)
    f = PembuatSuaraManusia(tmp_path, b, [tulis_video(narasi=True), lambda f: "SELESAI"], tid=TID)      # narasi ditulis ulang Claude
    revisi.antrekan_buat(TID, tmp_path, "folder", "manusia")
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    assert "tidak boleh diubah" in f.prompt[1] and "persis seperti semula" in f.prompt[1]
    assert (tmp_path / "data" / "tasks" / TID / "narasi.txt").read_text(encoding="utf-8") == "Transkripsi suara Arjun.\n"   # dipulihkan
    assert "footage-narasi" not in f.perintah_dijalankan


def test_naskah_dari_admin_tidak_boleh_diubah_saat_video_dibuat(tmp_path):
    b = siapkan(tmp_path)
    tulis(berkas(tmp_path, "data", "tasks", TID, "suara.json"), '{"naskah": true}')
    f = Pembuat(tmp_path, b, [tulis_video(narasi=True), lambda f: "SELESAI"], tid=TID)      # narasi ditulis ulang Claude
    job = buat(tmp_path, b, f)
    assert job["status"] == "selesai", job["pesan"]
    assert "naskah ditulis admin" in f.prompt[0] and "persis seperti semula" in f.prompt[1]
    assert "bukan naskah atau konsep Cepot" in f.prompt[0] and "caption.json" in f.prompt[0]   # T52-08: caption ikut naskah admin
    assert berkas(tmp_path, "data", "tasks", TID, "narasi.txt").read_text(encoding="utf-8") == "Draf narasi.\n"
    assert "animasi-prepare" not in f.perintah_dijalankan


def test_animasi_dengan_suara_sendiri_meneruskan_flag(tmp_path):
    b = siapkan(tmp_path)
    taruh_suara(tmp_path)
    tulis(berkas(tmp_path, "data", "tasks", TID, "suara.json"), '{"suara": "manusia"}')
    args = []

    class Rekam(Pembuat):
        def perintah(self, a):
            if a[1] == "edit-siapkan":
                args.extend(a[2:])
            return super().perintah(a)

    f = Rekam(tmp_path, b, [tulis_video()], tid=TID)
    assert buat(tmp_path, b, f)["status"] == "selesai"
    assert args == [TID, "--suara-manusia"] and "rekaman manusia (tetap)" in f.prompt[0]


def test_video_footage_gagal_melepas_klip(tmp_path):
    from dalang import footage_pakai

    b = siapkan(tmp_path)
    klip_di_indeks(tmp_path)
    f = PembuatFootage(tmp_path, b, [lambda f: "TIDAK BISA: klip tidak menunjukkan Lembang"], tid=TID)
    revisi.antrekan_buat(TID, tmp_path, "folder")
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    job = revisi.baca(TID, tmp_path)
    assert job["status"] == "gagal" and "Lembang" in job["pesan"]
    assert footage_pakai.terpakai(tmp_path) == {}                                 # video gagal: klip bebas untuk konten lain
    assert not video(tmp_path, TID).exists()


def test_antre_footage_ditolak_bila_klip_tidak_cukup_atau_sumber_salah(tmp_path):
    siapkan(tmp_path)
    klip_di_indeks(tmp_path, n=1)                                                 # 10 dtk untuk target 20 dtk
    with pytest.raises(revisi.RevisiGagal, match="kurang"):
        revisi.antrekan_buat(TID, tmp_path, "folder")
    with pytest.raises(revisi.RevisiGagal, match="footage/masuk/T50-01"):
        revisi.antrekan_buat(TID, tmp_path, "unggah")
    with pytest.raises(revisi.RevisiGagal, match="tidak dikenal"):
        revisi.antrekan_buat(TID, tmp_path, "internet")
    assert revisi.baca(TID, tmp_path) is None


def test_footage_hanya_untuk_format_yang_didukung(tmp_path):
    siapkan(tmp_path, format=Format.reels_bicara)
    klip_di_indeks(tmp_path)
    with pytest.raises(revisi.RevisiGagal, match="footage asli baru bisa"):
        revisi.antrekan_buat(TID, tmp_path, "folder")


def test_revisi_video_footage_memakai_prompt_dan_suara_footage(tmp_path):
    assert revisi.video_footage(TID, tmp_path) is False
    tulis(tmp_path / "racik" / "remotion" / "public" / TID / "data.json", '{"mode": "footage"}')
    assert revisi.video_footage(TID, tmp_path) is True
    tulis(tmp_path / "racik" / "remotion" / "public" / TID / "data.json", '{"mode": null}')
    assert revisi.video_footage(TID, tmp_path) is False and revisi.video_footage(TID, tmp_path, {"sumber": "folder"}) is True


def test_video_yang_sudah_ada_tidak_ditimpa(tmp_path):
    siapkan(tmp_path)
    tulis(video(tmp_path, TID, "Video.tsx"), "// buatan operator")
    with pytest.raises(revisi.RevisiGagal, match="sudah ada"):
        revisi.antrekan_buat(TID, tmp_path)
    assert tugas_mod.hitung(tmp_path, "2026-W50")["tugas"][0]["siap_video"] is False


def test_panggung_menawarkan_footage_dan_menerima_sumber_dan_suara(tmp_path):
    b = siapkan(tmp_path)
    b.set_status(TID, Status.disetujui, note="[produksi: footage]")
    klip_di_indeks(tmp_path)
    taruh_suara(tmp_path)                                  # hanya audio di footage/masuk: unggahan klip belum ada
    dipanggil = []
    c = TestClient(server.create_app(root=tmp_path, events_file=tmp_path / "data" / "logs" / "events.jsonl", otomatis=True,
                                     host_boleh=("testserver",), pekerja=lambda r: dipanggil.append("video"),
                                     pekerja_cepat=lambda r: dipanggil.append("cepat")))
    t = c.get("/api/tugas").json()["tugas"][0]
    assert t["siap_video"] is False                        # ditandai footage: tidak ada tombol animasi
    assert t["footage"] == {"folder": True, "unggah": False, "suara": "manusia", "rekaman": True, "ditandai": True}
    assert c.post("/api/kerja", json={"jenis": "video", "id": TID}, headers=JUDUL).status_code == 409        # tanpa sumber: ditolak
    r = c.post("/api/kerja", json={"jenis": "video", "id": TID, "sumber": "folder"}, headers=JUDUL)
    assert r.status_code == 200 and dipanggil == ["video"]
    job = revisi.baca(TID, tmp_path)
    assert (job["mode"], job["sumber"], job["suara"]) == ("buat", "folder", "manusia")                       # audio ada → suara Anda
    assert c.get("/api/tugas").json()["tugas"][0]["footage"] is None                                          # sedang dikerjakan: tombol hilang


def test_footage_bisa_disiapkan_ulang_sesudah_percobaan_gagal(tmp_path):
    """Percobaan yang gagal sesudah edit-siapkan meninggalkan status Dianalisis; percobaan berikutnya harus tetap jalan."""
    from dalang import edit

    b = siapkan(tmp_path)
    klip_di_indeks(tmp_path, n=6)
    for i in range(6):
        tulis(tmp_path / "footage" / "stock" / "Motor" / f"k{i}.mp4", "x")
    bagian = [{"urutan": n, "peran": p, "teks_layar": "Teks layar", "visual": "motor di jalan", "durasi_detik": 6}
              for n, p in enumerate(("hook", "isi", "cta"), 1)]
    tulis(tmp_path / "data" / "tasks" / TID / "kreatif.json", json.dumps(
        {"id": TID, "format": "reels_broll", "hook": "Butuh motor?", "struktur": bagian, "cta": "Chat WhatsApp",
         "caption": "Butuh motor di Bandung? Chat kami lewat komentar untuk cek ketersediaan.",
         "hashtag": ["#motor", "#bandung", "#gangsakedap", "#wisata", "#liburan"]}))
    b.set_status(TID, Status.siap_diedit)
    b.set_status(TID, Status.dianalisis)
    assert edit.siapkan(TID, root=tmp_path, board=b, jalankan_racik=False, log=lambda s: None)
    assert b.get(TID).status == Status.dianalisis


def test_tombol_buat_video(tmp_path):
    siapkan(tmp_path)
    dipanggil = []
    c = TestClient(server.create_app(root=tmp_path, events_file=tmp_path / "data" / "logs" / "events.jsonl", otomatis=True,
                                     host_boleh=("testserver",), pekerja=lambda r: dipanggil.append("video"),
                                     pekerja_cepat=lambda r: dipanggil.append("cepat")))
    r = c.post("/api/kerja", json={"jenis": "video", "id": TID}, headers=JUDUL)
    assert r.status_code == 200 and dipanggil == ["video"]
    t = c.get("/api/tugas").json()["tugas"][0]
    assert (t["revisi"]["mode"], t["revisi"]["status"], t["siap_video"]) == ("buat", "antre", False)


def test_coba_lagi_tanpa_video_membuat_ulang(tmp_path):
    # T52-09: pembuatan gagal memulihkan berkas ke keadaan tanpa video; revisi tidak punya apa-apa untuk diubah
    b = siapkan(tmp_path)
    for st in (Status.siap_diedit, Status.dianalisis, Status.dirender):
        b.set_status(TID, st)
    b.set_status(TID, Status.revisi_edit, note="QA render menolak; lihat qa.json", actor="qa")
    assert revisi.antrekan(TID, tmp_path)["mode"] == "buat"


def test_nakula_menolak_sesudah_qa_menolak_video_tidak_dibuang(tmp_path):
    # T52-10: video sudah jadi, QA menolak, Nakula menjawab TIDAK BISA: dulu semuanya dikembalikan ke keadaan kosong (caption hilang)
    b = siapkan(tmp_path)
    f = Pembuat(tmp_path, b, [tulis_video(narasi=True), lambda f: "SELESAI", lambda f: "TIDAK BISA: penyebabnya di naskah admin"], tid=TID)
    f.qa = [False]
    job = buat(tmp_path, b, f)
    assert job["status"] == "gagal" and "TIDAK BISA" in job["pesan"]
    assert f.video("Video.tsx").exists()
    assert (tmp_path / "data" / "tasks" / TID / "caption.json").exists()
    assert (tmp_path / "racik" / "output" / TID / "reel.mp4").exists()
    assert not revisi._cadangan(TID, tmp_path).exists()


def test_video_baru_3d_dan_kode_2d_dikembalikan(tmp_path):
    b = siapkan(tmp_path)

    def tulis_kode(isi):
        def a(f):
            tulis_video()(f)
            tulis(f.video("Video.tsx"), isi)
            return "ok"
        return a

    f = Pembuat(tmp_path, b, [tulis_kode("import {Judul} from '../../kit';\nexport const Video = () => <Judul />;\n"),
                              tulis_kode("import {Gang3D} from '../../kit3d';\nexport const Video = () => <Gang3D />;\n")], tid=TID)
    job = buat(tmp_path, b, f)
    assert job["status"] == "selesai", job["pesan"]
    assert "konten ini: 3D" in f.prompt[0] and "harus 3D" in f.prompt[1]
    assert f.perintah_dijalankan.count("render") == 1


def test_skit_dari_permintaan_boleh_memakai_resep_lucu(tmp_path):
    from dalang import resep

    siapkan(tmp_path)
    lucu, klip = revisi._isi_untuk_resep(TID, tmp_path, False)                # tanpa konsep dari Perencana
    assert lucu is True
    assert resep.cocok("aturan-gang", "reels_broll", "animasi", lucu=lucu, klip=klip) == ""
