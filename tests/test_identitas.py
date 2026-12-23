"""Sistem identitas: pita dan sampul dari config, giliran gaya video, catatan (bukan penolakan), cover_url, dan bar status."""
import shutil

import pytest

from dalang import edit, gambar, identitas, sampul
from dalang.board import Board
from dalang.panggung import tugas
from dalang.schemas import Status, Task

ROOT = identitas.ROOT


def tulis(root, rel, isi):
    f = root / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(isi, encoding="utf-8")


@pytest.fixture
def root(tmp_path):
    for nama in ("akun.yaml", "desain.yaml"):
        tulis(tmp_path, f"config/{nama}", (ROOT / "config" / nama).read_text(encoding="utf-8"))
    return tmp_path


def baris(root, tid="T02-01", format_="reels_broll", status=Status.terjadwal, pilar="skit"):
    papan = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    papan.add(Task(id=tid, minggu="2027-W02", pilar=pilar, format=format_, judul_kerja="Judul <uji>", tanggal_tayang="2027-01-12",
                   jam_tayang="10:00", status=status))
    return papan.get(tid)


def test_identitas_per_pilar_dan_mati_tanpa_config(root, tmp_path_factory):
    skit, fakta = identitas.muat("skit", root), identitas.muat("fakta", root)
    assert (skit["aksen"], fakta["aksen"]) == ("#12B76A", "#FF4D3D")
    assert skit["akun"] == fakta["akun"] == "@gangsakedap.id" and skit["pita"] == fakta["pita"]
    assert identitas.muat("skit", tmp_path_factory.mktemp("kosong")) is None


def test_catatan_font_warna_dan_pita_untuk_gambar(root):
    tulis(root, "racik/desain/tugas/T02-02/halaman_01.html",
          "<style>body{font-family:Inter;background:#00AACC;color:#FFFFFF}h1{font-family:'Anton';color:#12B76A}</style>")
    catatan = identitas.periksa("T02-02", "fakta", "carousel", root)
    assert any("pita logo" in c for c in catatan) and any("Inter" in c and "Anton" not in c.split("(")[-1] for c in catatan)
    assert any("#00AACC" in c and "#12B76A" not in c for c in catatan)
    tulis(root, "racik/work/T02-02/pita.html", "<div></div>")
    tulis(root, "racik/desain/tugas/T02-02/halaman_01.html", "<style>body{font-family:Jakarta;background:#FF4D3D}</style>")
    assert identitas.periksa("T02-02", "fakta", "carousel", root) == []


def test_catatan_gaya_video_di_luar_identitas(root):
    tulis(root, "data/tasks/T02-03/gaya_animasi.txt", "neon-malam\n")
    assert "neon-malam" in identitas.periksa("T02-03", "skit", "reels_broll", root)[0]
    tulis(root, "data/tasks/T02-03/gaya_animasi.txt", "kertas\n")
    assert identitas.periksa("T02-03", "skit", "reels_broll", root) == []


def test_giliran_gaya_otomatis_hanya_gaya_identitas_pilihan_operator_tetap_bebas(root):
    shutil.copytree(ROOT / "racik" / "remotion" / "src" / "kit", root / "racik" / "remotion" / "src" / "kit")
    pilihan = {edit.gaya_animasi(f"T02-0{n}", root) for n in range(1, 8)}
    assert pilihan == set(identitas.aturan(root)["gaya_video"])
    assert edit.gaya_animasi("T02-09", root, "neon-malam") == "neon-malam" == edit.gaya_animasi("T02-09", root)


def test_pita_ditempel_program_dan_logo_tidak_diserahkan_ke_model(root):
    tulis(root, "data/tasks/T02-05/kreatif.json", '{"struktur": [{"teks_layar": "Halo Bandung"}], "caption": "c", "hashtag": []}')
    isi = gambar.siapkan(baris(root, "T02-05", "poster", Status.disetujui), root)
    pita = (root / "racik/work/T02-05/pita.html").read_text(encoding="utf-8")
    assert isi["brand"]["logo"] is None and isi["identitas"]["pita_mulai_y"] == 1350 - 154
    assert "@gangsakedap" in pita and "top:1196px" in pita and "<img" not in pita       # belum ada logo: tanpa gambar rusak
    assert "racik/work/T02-05/pita.html" in gambar.sasaran("T02-05")


def test_pita_memakai_logo_bila_sudah_ada(root):
    f = root / "config" / "akun.yaml"
    f.write_text(f.read_text(encoding="utf-8").replace('file: "" ', 'file: "assets/logo/logo.png" '), encoding="utf-8")
    ident = identitas.muat("skit", root)
    assert ident["logo"] == "racik/assets/logo/logo.png" and '<img src="/racik/assets/logo/logo.png"' in identitas.pita_html(ident, "/racik/assets/logo/logo.png", 0)


def test_sampul_adalah_frame_hook_dari_videonya(root):
    import cv2
    import numpy as np

    t = baris(root)
    with pytest.raises(sampul.SampulGagal, match="belum ada"):
        sampul.buat(t, root)
    video = root / "racik" / "output" / t.id / "reel.mp4"
    video.parent.mkdir(parents=True)
    tulis_video = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 10, (108, 192))
    corak = (np.indices((192, 108)).sum(axis=0) // 8 % 2 * 255).astype(np.uint8)
    for i in range(40):                                              # polos, lalu "teks hook" mulai detik 2
        tulis_video.write(cv2.cvtColor(corak if i >= 20 else np.full((192, 108), 90, np.uint8), cv2.COLOR_GRAY2BGR))
    tulis_video.release()
    hasil = sampul.buat(t, root)
    assert hasil == sampul.berkas(t.id, root) and cv2.imread(str(hasil)).std() > 60          # bukan frame polos


def test_sampul_ikut_diunggah_hanya_untuk_reels(root):
    from dalang import gatotkaca

    reels, story = baris(root), baris(root, "T02-04", "story")
    for t in (reels, story):
        tulis(root, f"racik/output/{t.id}/reel.mp4", "x")
    assert gatotkaca.kumpulkan(reels, root).sampul is None
    for t in (reels, story):
        tulis(root, f"racik/output/{t.id}/sampul.jpg", "x")
    assert gatotkaca.kumpulkan(reels, root).sampul == sampul.berkas(reels.id, root) and gatotkaca.kumpulkan(story, root).sampul is None


def test_konten_disetujui_tidak_punya_tahap_berikutnya_walau_skit_tanpa_data_json(root):
    t = baris(root)
    tulis(root, f"data/tasks/{t.id}/kreatif.json", "{}")
    tulis(root, f"data/tasks/{t.id}/skit.json", "{}")
    tulis(root, f"racik/output/{t.id}/reel.mp4", "x")
    tahap, _ = tugas.tahap_tugas(t, root)
    assert [s["state"] for s in tahap] == ["done"] * 6
