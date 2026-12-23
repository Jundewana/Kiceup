"""Voice over: naskah admin (saran, ubah, tulis sendiri), pilihan suara, dan rekaman dari Panggung."""

import json
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from dalang import naskah_suara, revisi
from dalang.board import Board
from dalang.panggung import server
from dalang.schemas import Format, Pilar, Plan, PlanItem, Status
from racik import voice

JUDUL = {"X-Panggung": "1"}
SARAN = "Mang Galon bocor lagi, dan Ujang yakin bisa benerin."


def tulis(p, teks):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(teks, encoding="utf-8")


@pytest.fixture
def root(tmp_path):
    """Satu video story berstatus Disetujui dengan naskah Cepot yang lolos QA."""
    (tmp_path / "data" / "logs").mkdir(parents=True)
    b = Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")
    b.add_plan(Plan(minggu="2026-W49", items=[PlanItem(pilar=Pilar.skit, format=Format.story, judul_kerja="Video uji",
                                                       tanggal_tayang="2026-12-01", jam_tayang="19:00", alasan="Slot uji suara")]))
    b.set_status("T49-01", Status.disetujui)
    d = tmp_path / "data" / "tasks" / "T49-01"
    tulis(d / "kreatif.json", json.dumps({"naskah": "x"}))
    tulis(d / "narasi.txt", SARAN + "\n")
    tulis(d / "qa.json", '{"lolos": true}')
    return tmp_path


def narasi(root):
    return (root / "data" / "tasks" / "T49-01" / "narasi.txt").read_text(encoding="utf-8").strip()


def test_naskah_yang_diubah_admin_tersimpan_dan_dikunci(root):
    info = naskah_suara.simpan("T49-01", "  Motor siap dipakai keliling Bandung hari ini.  ", root)
    assert narasi(root) == "Motor siap dipakai keliling Bandung hari ini."
    assert info["diubah"] and naskah_suara.dikunci("T49-01", root)


def test_saran_cepot_bisa_dikembalikan(root):
    naskah_suara.simpan("T49-01", "Motor siap dipakai keliling Bandung.", root)
    info = naskah_suara.pakai_saran("T49-01", root)
    assert not info["diubah"] and info["teks"] == info["saran"] and not naskah_suara.dikunci("T49-01", root)


def test_klaim_diperingatkan_tanpa_menyimpan(root):
    hasil = naskah_suara.periksa("Katanya bupati yang nyuri air galonnya.", root)
    assert any("instansi" in p for p in hasil["peringatan"]) and hasil["detik"] > 0
    assert narasi(root) == SARAN


@pytest.mark.parametrize("teks", ["", "Halo Bandung", "kata " * 370])
def test_naskah_terlalu_pendek_atau_panjang_ditolak(root, teks):
    with pytest.raises(naskah_suara.NaskahGagal):
        naskah_suara.simpan("T49-01", teks, root)
    assert narasi(root) == SARAN


def test_video_yang_sudah_jadi_tidak_bisa_diubah_naskahnya(root):
    tulis(root / "racik" / "remotion" / "src" / "videos" / "T49-01" / "Video.tsx", "// jadi")
    assert not naskah_suara.boleh("T49-01", root)
    with pytest.raises(naskah_suara.NaskahGagal):
        naskah_suara.simpan("T49-01", "Motor siap dipakai keliling Bandung.", root)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="butuh ffmpeg")
def test_rekaman_disimpan_dan_dipakai_untuk_video_animasi(root, tmp_path):
    asal = tmp_path / "rekam.webm"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=duration=4", "-c:a", "libopus", str(asal)], check=True)
    info = naskah_suara.simpan_rekaman("T49-01", asal.read_bytes(), root)
    assert info["rekaman"] and info["suara"] == "manusia"
    assert revisi.suara_bawaan("T49-01", root) == "manusia"
    job = revisi.antrekan_buat("T49-01", root)
    assert job["suara"] == "manusia" and "sumber" not in job


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="butuh ffmpeg")
def test_bisa_kembali_ke_suara_ai_tanpa_menghapus_rekaman(root, tmp_path):
    asal = tmp_path / "rekam.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=duration=4", str(asal)], check=True)
    naskah_suara.simpan_rekaman("T49-01", asal.read_bytes(), root)
    info = naskah_suara.pilih_suara("T49-01", "tts", root)
    assert info["suara"] == "tts" and info["rekaman"]
    assert revisi.suara_bawaan("T49-01", root, "unggah") == "tts"


def test_berkas_bukan_audio_ditolak(root):
    with pytest.raises(naskah_suara.NaskahGagal):
        naskah_suara.simpan_rekaman("T49-01", b"bukan audio sama sekali", root)
    assert not (root / "footage" / "masuk" / "T49-01").exists() or not list((root / "footage" / "masuk" / "T49-01").iterdir())


def test_endpoint_panggung(root):
    c = TestClient(server.create_app(root=root, events_file=root / "data" / "logs" / "events.jsonl", otomatis=True,
                                     host_boleh=("testserver",)))
    assert c.get("/api/suara/T49-01").json()["teks"] == SARAN
    r = c.post("/api/suara", headers=JUDUL, json={"id": "T49-01", "aksi": "simpan", "teks": "Motor siap keliling Bandung."})
    assert r.status_code == 200 and r.json()["diubah"]
    assert c.post("/api/suara", json={"id": "T49-01", "aksi": "simpan", "teks": "x"}).status_code == 403
    assert c.post("/api/suara", headers=JUDUL, json={"id": "T49-01", "aksi": "simpan", "teks": "x"}).status_code == 409
    assert c.get("/api/tugas?minggu=2026-W49").json()["tugas"][0]["voice"] is True


# ------------------------------------------------------------ teks layar mengikuti naskah yang diketik
def didengar(teks):
    return [{"start": i * 0.5, "end": i * 0.5 + 0.4, "text": w} for i, w in enumerate(teks.split())]


def test_ejaan_naskah_dipakai_bila_rekaman_sesuai(root):
    hasil = voice.pakai_ejaan("Sewa motor di Cipanas, Bandung.", {"kata": didengar("sewa motor di ci panas bandung"), "teks": "x"})
    assert hasil["teks"] == "Sewa motor di Cipanas, Bandung." and [k["text"] for k in hasil["kata"]][-2:] == ["Cipanas,", "Bandung."]


def test_transkripsi_dipakai_bila_ucapan_berbeda_atau_menambah_klaim(root):
    naskah = "Sewa motor di Bandung hari ini juga bisa."
    for ucapan in ("halo semua apa kabar pagi ini", "sewa motor 9 di bandung hari ini juga bisa"):
        asli = {"kata": didengar(ucapan), "teks": ucapan}
        assert voice.pakai_ejaan(naskah, asli) is asli
