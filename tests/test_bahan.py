"""Cepot melihat bahan: gambar dikirim di dalam pesan (tanpa alat), hasilnya disimpan dan dipakai ulang."""
import json
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from dalang import bahan, footage_pakai, kuota

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="butuh ffmpeg")


@pytest.fixture
def root(tmp_path, monkeypatch):
    asli = shutil.which
    monkeypatch.setattr(bahan.shutil, "which", lambda n: "claude" if n == "claude" else asli(n))
    monkeypatch.setattr(kuota, "jeda", lambda r: None)
    folder = footage_pakai.folder_unggah("T01-01", tmp_path)
    folder.mkdir(parents=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=900x1600", "-frames:v", "1", str(folder / "a.jpg")], check=True)
    (folder / "foto_a.mp4").write_bytes(b"klip buatan program")
    return tmp_path


def jawab(teks, catatan):
    def jalankan(cmd, **kw):
        catatan.append((cmd, kw))
        baris = [{"type": "system"}, {"type": "result", "result": teks, "is_error": False, "usage": {"input_tokens": 10}}]
        return SimpleNamespace(stdout="\n".join(map(json.dumps, baris)), stderr="", returncode=0)

    return jalankan


def test_gambar_dikirim_tanpa_alat_dan_hasilnya_dipakai_ulang(root):
    catatan = []
    teks = json.dumps({"ringkasan": "bidang merah", "berkas": [{"nama": "a.jpg", "isi": "merah"}], "peringatan": ["a.jpg polos"]})
    hasil = bahan.lihat("T01-01", root, "promo", jawab(teks, catatan))
    assert hasil["ringkasan"] == "bidang merah" and hasil["peringatan"] == ["a.jpg polos"]
    cmd, kw = catatan[0]
    assert cmd[cmd.index("--tools") + 1] == "" and "ANTHROPIC_API_KEY" not in kw["env"]
    isi = json.loads(kw["input"])["message"]["content"]
    assert [b["type"] for b in isi] == ["text", "text", "image"] and isi[1]["text"] == "Berkas: a.jpg"   # klip foto_ tidak dobel
    assert bahan.lihat("T01-01", root, "promo", jawab(teks, catatan)) == hasil and len(catatan) == 1
    assert "bahan" in (root / "data" / "logs" / "cost.csv").read_text(encoding="utf-8")


def test_tanpa_bahan_atau_jawaban_rusak_tidak_menggagalkan(root):
    catatan = []
    assert bahan.lihat("T01-02", root, "", jawab("{}", catatan)) == {} and not catatan
    assert bahan.lihat("T01-01", root, "", jawab("maaf, tidak bisa", catatan)) == {}
    assert bahan.baca("T01-01", root) == {}


def test_video_contoh_dibedah_dari_lembar_frame_tanpa_alat(root):
    (root / "lembar.jpg").write_bytes(b"jpeg")
    catatan = []
    info = {"lembar": "lembar.jpg", "durasi": 20, "shot": 4, "waktu_frame": [0.0], "ucapan": [{"text": "huss huss"}]}
    teks = json.dumps({"pembuka": "teriakan", "susunan": ["a", "b"], "daya_tarik": "diulang"})
    hasil = bahan.bedah_contoh("T01-01", "https://youtu.be/x", root, "", jawab(teks, catatan), siapkan=lambda u, r: info)
    assert hasil["susunan"] == ["a", "b"] and bahan.baca_contoh("T01-01", root) == hasil
    cmd, kw = catatan[0]
    assert cmd[cmd.index("--tools") + 1] == "" and "huss huss" in kw["input"]
    assert bahan.bedah_contoh("T01-01", "https://youtu.be/x", root, "", jawab(teks, catatan), siapkan=None) == hasil and len(catatan) == 1
