"""Ritme potong vs resep: rentang, penilaian, blok prompt, ritme.json, catatan QA, dan pengukurnya pada video nyata."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from dalang import ritme


def _root(tmp_path: Path, nama: str = "cepat", per10=(8, 12)) -> Path:
    (tmp_path / "racik" / "resep").mkdir(parents=True)
    (tmp_path / "racik" / "resep" / f"{nama}.yaml").write_text(
        f"nama: {nama}\nritme: {{potong_per_10_dtk: [{per10[0]}, {per10[1]}]}}\n", encoding="utf-8")
    reel = tmp_path / "racik" / "output" / "T01-01" / "reel.mp4"
    reel.parent.mkdir(parents=True)
    reel.write_bytes(b"bukan video")
    return tmp_path


def test_rentang_mengikuti_durasi():
    assert ritme.rentang({"potong_per_10_dtk": [8, 12]}, 17.1) == (13, 21)
    assert ritme.rentang({"potong_per_10_dtk": [2, 3]}, 16.8) == (3, 6)


def test_nilai_toleransi_satu_dan_jauh():
    assert ritme.nilai(4, (13, 21)) == ("lambat", True)        # T03-01: meme-cepat hanya 4 potongan
    assert ritme.nilai(2, (3, 6)) == ("pas", False)            # T03-02: selisih satu = pas (pendeteksi bisa meleset satu)
    assert ritme.nilai(9, (13, 21)) == ("lambat", False)       # kurang, tapi tidak jauh: hanya catatan
    assert ritme.nilai(40, (13, 21)) == ("cepat", True)
    assert ritme.nilai(23, (13, 21)) == ("cepat", False)


def test_blok_prompt_berisi_angka(tmp_path):
    root = _root(tmp_path)
    blok = ritme.blok_prompt("cepat", 17.1, root)
    assert "13–21 potongan" in blok and "8–12" in blok
    assert ritme.blok_prompt("tidak-ada", 17.1, root) == ""


def test_periksa_menulis_ritme_json_dan_memakai_ulang(tmp_path, monkeypatch):
    root = _root(tmp_path)
    panggil = []
    monkeypatch.setattr(ritme, "hitung_potongan", lambda v: panggil.append(v) or (4, 17.1))
    h = ritme.periksa("T01-01", root, "cepat")
    assert h["potongan"] == 4 and h["target"] == [13, 21] and h["status"] == "lambat" and h["jauh"]
    simpan = json.loads((root / "data" / "tasks" / "T01-01" / "ritme.json").read_text(encoding="utf-8"))
    assert simpan["resep"] == "cepat"
    ritme.periksa("T01-01", root, "cepat")
    assert len(panggil) == 1                                    # video sama: tidak diukur ulang
    assert "Ritme potong jauh dari resep" in ritme.galat(h)


def test_resep_dari_berkas_bila_papan_tidak_ada(tmp_path, monkeypatch):
    root = _root(tmp_path)
    (root / "data" / "tasks" / "T01-01").mkdir(parents=True)
    (root / "data" / "tasks" / "T01-01" / "resep.txt").write_text("cepat\n", encoding="utf-8")
    assert ritme.resep_tugas("T01-01", root) == "cepat"
    monkeypatch.setattr(ritme, "hitung_potongan", lambda v: (15, 17.0))
    assert ritme.catatan_qa("T01-01", root) == []               # pas: tanpa catatan


def test_catatan_qa_bila_meleset_dan_aman_bila_gagal(tmp_path, monkeypatch):
    root = _root(tmp_path)
    (root / "data" / "tasks" / "T01-01").mkdir(parents=True)
    (root / "data" / "tasks" / "T01-01" / "resep.txt").write_text("cepat\n", encoding="utf-8")
    monkeypatch.setattr(ritme, "hitung_potongan", lambda v: (4, 17.1))
    [c] = ritme.catatan_qa("T01-01", root)
    assert c.startswith("ritme potong: 4 potongan") and "terlalu sedikit" in c

    def rusak(v):
        raise ritme.RitmeGagal("pengukur tidak ada")
    (root / "data" / "tasks" / "T01-01" / "ritme.json").unlink()
    monkeypatch.setattr(ritme, "hitung_potongan", rusak)
    assert ritme.catatan_qa("T01-01", root) == []               # pengukur gagal: tidak diperiksa, tidak menggagalkan QA


def test_tanpa_resep_atau_tanpa_video_tidak_diperiksa(tmp_path):
    root = _root(tmp_path)
    assert ritme.periksa("T09-09", root, "cepat") is None       # tidak ada reel.mp4
    assert ritme.periksa("T01-01", root) is None                # tidak ada resep


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg tidak ada")
def test_pengukur_menghitung_potongan_video_nyata(tmp_path):
    video = tmp_path / "tiga.mp4"
    warna = ["red", "green", "blue"]
    masuk = sum((["-f", "lavfi", "-i", f"color=c={w}:s=180x320:d=2:r=30"] for w in warna), [])
    subprocess.run(["ffmpeg", "-y", "-v", "error", *masuk, "-filter_complex", "[0][1][2]concat=n=3:v=1:a=0",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    n, durasi = ritme.hitung_potongan(video)
    assert n == 2 and abs(durasi - 6.0) < 0.2


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg tidak ada")
def test_video_rusak_tidak_menggagalkan_tetapi_tercatat(tmp_path):
    root = _root(tmp_path)                                      # reel.mp4 berisi teks
    assert ritme.periksa("T01-01", root, "cepat") is None
    assert "ritme potong tidak bisa diukur" in (root / "data" / "logs" / "events.jsonl").read_text(encoding="utf-8")
