"""Video referensi (keputusan operator 2026-12-03): diunduh ke referensi/ untuk dianalisis, tidak pernah menjadi footage."""

import json
import shutil
import subprocess

import pytest

from dalang import footage, footage_pakai, referensi


def unduhan_palsu(video=b"video referensi"):
    panggilan = []

    def jalankan(args):
        panggilan.append(args)
        tujuan = args[args.index("-o") + 1].replace("%(ext)s", "mp4")
        from pathlib import Path

        Path(tujuan).parent.mkdir(parents=True, exist_ok=True)
        Path(tujuan).write_bytes(video)
        return True, ""

    return jalankan, panggilan


def test_unduh_satu_video_ke_folder_referensi_tanpa_login_dan_playlist(tmp_path):
    jalankan, panggilan = unduhan_palsu()
    video = referensi.unduh("https://www.youtube.com/shorts/abc123", tmp_path, jalankan=jalankan)
    assert video.is_relative_to(tmp_path / "referensi") and video.read_bytes() == b"video referensi"
    args = panggilan[0]
    assert "--no-playlist" in args and "--ignore-config" in args and not any("cookies" in a for a in args)


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://x/y", "bukan url", "-o/tmp/x", "https://"])
def test_hanya_tautan_http_yang_diterima(tmp_path, url):
    with pytest.raises(referensi.ReferensiGagal):
        referensi.unduh(url, tmp_path, jalankan=lambda a: (True, ""))


def test_unduhan_gagal_dijelaskan(tmp_path):
    with pytest.raises(referensi.ReferensiGagal, match="login required"):
        referensi.unduh("https://www.instagram.com/reel/x/", tmp_path, jalankan=lambda a: (False, "ERROR: login required"))


def test_footage_tidak_boleh_menunjuk_ke_referensi(tmp_path):
    (tmp_path / "footage").mkdir()
    baris = ["file,deskripsi,tag,durasi_detik,orientasi", "../referensi/a/video.mp4,x,skit,10,9:16", "stock/ok.mp4,x,skit,10,9:16"]
    (tmp_path / "footage" / "INDEX.csv").write_text("\n".join(baris) + "\n", encoding="utf-8")
    assert [k.file for k in footage.load_index(tmp_path)] == ["stock/ok.mp4"]


def test_salinan_video_referensi_ditolak_sebagai_unggahan(tmp_path, monkeypatch):
    jalankan, _ = unduhan_palsu()
    video = referensi.unduh("https://youtu.be/abc", tmp_path, jalankan=jalankan)
    masuk = tmp_path / "footage" / "masuk" / "T51-01"
    masuk.mkdir(parents=True)
    shutil.copy2(video, masuk / "klip_saya.mp4")
    monkeypatch.setattr(footage, "probe", lambda p: (30.0, "9:16"))
    with pytest.raises(footage_pakai.FootageGagal, match="video referensi"):
        footage_pakai.pilih("T51-01", "skit", 20, "unggah", tmp_path)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="butuh ffmpeg")
def test_analisis_mengukur_durasi_dan_potongan(tmp_path):
    video = tmp_path / "referensi" / "uji" / "video.mp4"
    video.parent.mkdir(parents=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=360x640:d=2", "-f", "lavfi", "-i",
                    "color=blue:s=360x640:d=2", "-filter_complex", "[0][1]concat=n=2:v=1:a=0", str(video)], check=True)
    a = referensi.analisis(video, transkrip=None)
    assert 3.8 <= a["durasi"] <= 4.2 and a["orientasi"] == "9:16"
    assert len(a["potongan"]) == 1 and 1.8 <= a["potongan"][0] <= 2.2 and a["shot"] == 2
    assert (video.parent / "lembar.jpg").stat().st_size > 1000
    assert json.loads((video.parent / "analisis.json").read_text(encoding="utf-8"))["shot"] == 2


# ---------------------------------------------- referensi otomatis dari catatan revisi (keputusan operator 15 Des 2026)
@pytest.mark.parametrize("teks,url", [
    ("buat seperti ini https://youtube.com/shorts/Qi9zMpovu6Y tapi versi skit", "https://youtube.com/shorts/Qi9zMpovu6Y"),
    ("lihat (https://www.tiktok.com/@a/video/123).", "https://www.tiktok.com/@a/video/123"),
    ("https://youtu.be/abc, lalu https://www.instagram.com/reel/x/", "https://youtu.be/abc"),     # hanya satu: tidak ada unduhan massal
])
def test_tautan_dalam_catatan_diambil_satu(teks, url):
    assert referensi.tautan_dalam(teks) == url


@pytest.mark.parametrize("teks", ["tanpa tautan", "https://contoh.com/video.mp4", "http://localhost:8766/x", "file:///c:/a.mp4"])
def test_tautan_lain_bukan_referensi(teks):
    assert referensi.tautan_dalam(teks) is None


def test_siapkan_mengunduh_sekali_dan_memakai_ulang(tmp_path, monkeypatch):
    jalankan, panggilan = unduhan_palsu()
    diukur = []

    def analisis_palsu(video, **kw):
        diukur.append(video)
        (video.parent / "lembar.jpg").write_bytes(b"x")
        hasil = {"durasi": 12.0, "orientasi": "9:16", "potongan": [2.0, 5.0], "shot": 3, "rata_shot": 4.0, "potongan_per_10_detik": 1.7,
                 "waktu_frame": [0.0, 0.5], "ucapan": [{"start": 0.0, "end": 1.0, "text": "halo"}]}
        (video.parent / "analisis.json").write_text(json.dumps(hasil), encoding="utf-8")      # seperti analisis() yang asli
        return hasil

    monkeypatch.setattr(referensi, "analisis", analisis_palsu)
    a = referensi.siapkan("https://youtu.be/abc", tmp_path, jalankan=jalankan)
    b = referensi.siapkan("https://youtu.be/abc", tmp_path, jalankan=jalankan)
    assert len(panggilan) == 1 and len(diukur) == 1                    # unduhan dan pengukuran tidak diulang
    assert a["lembar"].endswith("lembar.jpg") and not a["lembar"].startswith("/") and b["shot"] == 3


def test_blok_prompt_hanya_pola_dan_menyebut_berkas_yang_dibaca():
    info = {"lembar": "referensi/youtube-com-1234abcd/lembar.jpg", "durasi": 12.0, "shot": 3, "rata_shot": 4.0, "potongan_per_10_detik": 1.7,
            "waktu_frame": [0.0, 0.5], "ucapan": [{"start": 0.0, "end": 1.0, "text": "halo dunia"}]}
    t = referensi.blok_prompt(info)
    assert "referensi/youtube-com-1234abcd/lembar.jpg" in t and "halo dunia" in t and "1,7" in t
    assert "POLANYA" in t and "JANGAN" in t and "tokoh" in t


def test_blok_prompt_audio_referensi_bukan_narasi_bahasa_inggris():
    info = {"lembar": "referensi/x/lembar.jpg", "durasi": 12.0, "shot": 3, "rata_shot": 4.0, "potongan_per_10_detik": 1.7, "waktu_frame": [0.0], "ucapan": []}
    t = referensi.blok_prompt(info)
    assert "tetap audio inggris" in t and "pakai audio itu" in t           # frasa admin yang salah dibaca dulu
    assert "BUKAN narasi" in t and "jangan mengganti bahasa narasi" in t


def test_blok_gagal_tidak_membuat_nakula_menyerah():
    t = referensi.blok_gagal("login required")
    assert "login required" in t and "jangan menjawab TIDAK BISA" in t
