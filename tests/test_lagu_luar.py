"""Lagu dari tautan YouTube yang dipasang admin ke video (keputusan operator 15 Des 2026)."""
import json
import shutil
import subprocess
import time

import pytest

from dalang import audio_tren, lagu_luar

ID = "T01-01"
ADA_FFMPEG = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg tidak ada")


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def punya_audio(p) -> bool:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    return bool(r.stdout.strip())


@pytest.fixture
def root(tmp_path):
    publik = tmp_path / "racik" / "remotion" / "public" / ID
    keluar = tmp_path / "racik" / "output" / ID
    publik.mkdir(parents=True)
    keluar.mkdir(parents=True)
    ff("-f", "lavfi", "-i", "color=s=64x112:d=3", "-f", "lavfi", "-i", "sine=d=3", "-shortest", str(keluar / "reel.mp4"))
    ff("-f", "lavfi", "-i", "sine=f=300:d=1", str(publik / "narasi.wav"))
    (publik / "data.json").write_text(json.dumps({"durasi": 3.0, "audio": {"narasi": f"{ID}/narasi.wav", "musik": f"{ID}/musik.wav", "sfx": None}}),
                                      encoding="utf-8")
    return tmp_path


def unduh_palsu(root, judul="Lagu Uji", gagal=False):
    def jalankan(args):
        if gagal:
            return False, "", "ERROR: Video unavailable"
        keluar = next(a for a in args if "lagu_luar" in a).replace("%(ext)s", "m4a")
        ff("-f", "lavfi", "-i", "sine=f=440:d=6", "-c:a", "aac", keluar)
        return True, judul + "\n", ""
    return jalankan


@pytest.mark.parametrize("url", ["https://www.youtube.com/watch?v=abc123", "https://youtu.be/abc123", "https://music.youtube.com/watch?v=abc"])
def test_tautan_youtube_diterima(url):
    assert lagu_luar.tautan_sah(url) == url


@pytest.mark.parametrize("url", ["", "http://youtu.be/abc", "https://localhost/lagu", "https://contoh.com/a.mp3", "file:///c:/a.mp3",
                                 "https://youtube.com.jahat.example/x", "https://youtube.com/playlist?list=PLabc"])
def test_tautan_lain_ditolak(url):
    with pytest.raises(lagu_luar.LaguGagal):
        lagu_luar.tautan_sah(url)


@ADA_FFMPEG
def test_pasang_mengganti_reel_dan_menyimpan_asli(root):
    audio_tren.pakai(ID, True, root)                            # tanda sound tren dilepas karena lagunya sudah ada di video
    asli = (root / "racik" / "output" / ID / "reel.mp4").read_bytes()
    lagu_luar.pasang(ID, "https://youtu.be/abc123", root=root, jalankan=unduh_palsu(root))

    folder = root / "racik" / "output" / ID
    assert (folder / "reel_asli.mp4").read_bytes() == asli
    assert (folder / "reel.mp4").read_bytes() != asli and punya_audio(folder / "reel.mp4")
    s = lagu_luar.info(ID, root)
    assert s["dipasang"] and s["judul"] == "Lagu Uji" and s["url"] == "https://youtu.be/abc123"
    assert not audio_tren.dipakai(ID, root)                     # video siap diunggah otomatis bersama lagunya


@ADA_FFMPEG
def test_lepas_mengembalikan_video_asli(root):
    asli = (root / "racik" / "output" / ID / "reel.mp4").read_bytes()
    lagu_luar.pasang(ID, "https://youtu.be/abc123", root=root, jalankan=unduh_palsu(root))
    lagu_luar.lepas(ID, root)
    assert (root / "racik" / "output" / ID / "reel.mp4").read_bytes() == asli
    assert lagu_luar.info(ID, root) is None


@ADA_FFMPEG
def test_unduhan_gagal_tidak_mengubah_video(root):
    asli = (root / "racik" / "output" / ID / "reel.mp4").read_bytes()
    with pytest.raises(lagu_luar.LaguGagal, match="Video unavailable"):
        lagu_luar.pasang(ID, "https://youtu.be/abc123", root=root, jalankan=unduh_palsu(root, gagal=True))
    assert (root / "racik" / "output" / ID / "reel.mp4").read_bytes() == asli
    assert not (root / "racik" / "output" / ID / "reel_asli.mp4").exists() and lagu_luar.info(ID, root) is None


@ADA_FFMPEG
def test_render_baru_membuat_lagu_perlu_dipasang_ulang_tanpa_unduh(root):
    lagu_luar.pasang(ID, "https://youtu.be/abc123", root=root, jalankan=unduh_palsu(root))
    reel = root / "racik" / "output" / ID / "reel.mp4"
    time.sleep(1.1)
    ff("-f", "lavfi", "-i", "color=s=64x112:d=3:c=red", "-f", "lavfi", "-i", "sine=d=3", "-shortest", str(reel))     # video direvisi
    assert lagu_luar.info(ID, root)["dipasang"] is False
    render_baru = reel.read_bytes()

    def tak_boleh_unduh(args):
        raise AssertionError("tidak perlu mengunduh ulang")
    lagu_luar.pasang(ID, root=root, jalankan=tak_boleh_unduh)    # tanpa tautan = pakai lagu yang sudah diunduh
    assert lagu_luar.info(ID, root)["dipasang"] is True
    assert (root / "racik" / "output" / ID / "reel_asli.mp4").read_bytes() == render_baru       # asli = render terbaru, bukan yang lama


@ADA_FFMPEG
def test_mulai_dari_detik_tertentu_dicatat(root):
    lagu_luar.pasang(ID, "https://youtu.be/abc123", mulai=2.5, root=root, jalankan=unduh_palsu(root))
    assert lagu_luar.info(ID, root)["mulai"] == 2.5
    with pytest.raises(lagu_luar.LaguGagal, match="mulai"):
        lagu_luar.pasang(ID, mulai=-3, root=root, jalankan=unduh_palsu(root))


def lagu_berdetak(root, bpm=120, detik=8):
    """Lagu uji dengan ketukan jelas (klik tiap 60/bpm detik) di tempat unduhan lagu."""
    kerja = root / "racik" / "work" / ID
    kerja.mkdir(parents=True, exist_ok=True)
    jarak = 60 / bpm
    ff("-f", "lavfi", "-i", f"aevalsrc='if(lt(mod(t,{jarak}),0.03),sin(2*PI*1000*t),0)':d={detik}:s=22050", "-c:a", "aac", str(kerja / "lagu_luar.m4a"))


@ADA_FFMPEG
def test_ketukan_dibaca_dari_lagu_dan_dipotong_sesuai_durasi(root):
    lagu_berdetak(root, bpm=120)
    k = lagu_luar.ketukan(ID, root, mulai=0.0, durasi=6.0)
    assert 105 <= k["tempo"] <= 135 or 55 <= k["tempo"] <= 68      # librosa kadang memberi setengah tempo
    assert len(k["ketukan"]) >= 6 and all(0 <= t <= 6.0 for t in k["ketukan"])
    assert k["ketukan"] == sorted(k["ketukan"])


@ADA_FFMPEG
def test_pasang_mode_utama_membuang_narasi_dari_audio_akhir(root):
    lagu_luar.pasang(ID, "https://youtu.be/abc123", utama=True, root=root, jalankan=unduh_palsu(root))
    s = lagu_luar.info(ID, root)
    assert s["utama"] is True and s["dipasang"]
    assert punya_audio(root / "racik" / "output" / ID / "reel.mp4")
    trek = [(root / "narasi.wav", -1.0), (root / "sfx.wav", -6.0)]
    biasa = lagu_luar._saring(trek, 5.0, False)
    utama = lagu_luar._saring(trek, 5.0, True)
    assert "sidechaincompress" in biasa and "[3:a]" in biasa
    assert "sidechaincompress" not in utama and "[3:a]" not in utama      # tanpa narasi: hanya efek suara dan lagu
    assert [p.stem for p, _ in lagu_luar._dipakai(trek, True)] == ["sfx"]


@ADA_FFMPEG
def test_video_beraudio_sendiri_butuh_mode_utama(root):
    kode = root / "racik" / "remotion" / "src" / "videos" / ID
    kode.mkdir(parents=True)
    (kode / "Video.tsx").write_text("<Audio src='x.mp3' volume={0.5} />", encoding="utf-8")
    with pytest.raises(lagu_luar.LaguGagal, match="Lagu jadi suara utama"):
        lagu_luar.pasang(ID, "https://youtu.be/abc123", root=root, jalankan=unduh_palsu(root))
    s = lagu_luar.pasang(ID, "https://youtu.be/abc123", utama=True, root=root, jalankan=unduh_palsu(root))
    assert s["dipasang"] and s["utama"]


@ADA_FFMPEG
def test_atur_utama_mengubah_catatan_tanpa_unduh(root):
    lagu_luar.pasang(ID, "https://youtu.be/abc123", root=root, jalankan=unduh_palsu(root))
    assert lagu_luar.info(ID, root)["utama"] is False
    lagu_luar.atur_utama(ID, True, root)
    assert lagu_luar.info(ID, root)["utama"] is True and lagu_luar.info(ID, root)["dipasang"] is False   # perlu dipasang ulang


def test_blok_utama_kosong_tanpa_lagu_atau_bukan_mode_utama(root):
    assert lagu_luar.blok_utama(ID, root, 20.0) == ""
    (root / "data" / "tasks" / ID).mkdir(parents=True, exist_ok=True)
    (root / "data" / "tasks" / ID / "lagu_luar.json").write_text(json.dumps({"url": "https://youtu.be/a", "utama": False}), encoding="utf-8")
    assert lagu_luar.blok_utama(ID, root, 20.0) == ""


@ADA_FFMPEG
def test_blok_utama_memuat_ketukan_dan_larangan_menyalin_lirik(root):
    lagu_berdetak(root, bpm=120)
    (root / "data" / "tasks" / ID).mkdir(parents=True, exist_ok=True)
    (root / "data" / "tasks" / ID / "lagu_luar.json").write_text(
        json.dumps({"url": "https://youtu.be/a", "judul": "Huss", "mulai": 0.0, "utama": True}), encoding="utf-8")
    teks = lagu_luar.blok_utama(ID, root, 6.0)
    assert "Lagu jadi suara utama" in teks and "tempo" in teks and "narasi" in teks.lower() and "lirik" in teks.lower()
    assert "Huss" in teks and "2.53" in teks                         # judul dan detik-detik ketukan (klik tiap 0,5 dtk)


@ADA_FFMPEG
def test_pasang_bila_ada_memasang_lagu_yang_tercatat_sesudah_render(root):
    assert lagu_luar.pasang_bila_ada(ID, root) is False              # tanpa lagu: tidak ada yang terjadi
    lagu_luar.pasang(ID, "https://youtu.be/abc123", root=root, jalankan=unduh_palsu(root))
    assert lagu_luar.pasang_bila_ada(ID, root) is False              # sudah terpasang di video yang sekarang: tidak dobel
    time.sleep(1.1)
    ff("-f", "lavfi", "-i", "color=s=64x112:d=3:c=red", "-f", "lavfi", "-i", "sine=d=3", "-shortest", str(root / "racik" / "output" / ID / "reel.mp4"))
    assert lagu_luar.info(ID, root)["dipasang"] is False             # render baru
    assert lagu_luar.pasang_bila_ada(ID, root) is True               # lagu biasa (bukan hanya mode utama) ikut dipasang otomatis
    assert lagu_luar.info(ID, root)["dipasang"] is True


def test_lagu_panjang_boleh_diunduh(root):
    """T52-08: instrumen Sunda 55 menit dilewati diam-diam oleh batas durasi 15 menit."""
    dipakai = []

    def catat(args):
        dipakai.append(args)
        return unduh_palsu(root)(args)

    lagu_luar._unduh(ID, "https://youtu.be/abc123", root, catat)
    filter_ = dipakai[0][dipakai[0].index("--match-filter") + 1]
    assert int(filter_.split("<=?")[1]) >= 3 * 3600
    assert lagu_luar.MAKS_DETIK >= 3 * 3600


def test_unduhan_tanpa_berkas_menyebut_batasnya(root):
    with pytest.raises(lagu_luar.LaguGagal, match="3 jam"):
        lagu_luar._unduh(ID, "https://youtu.be/abc123", root, lambda args: (True, "Judul\n", ""))


@ADA_FFMPEG
def test_gagal_pasang_otomatis_tercatat_di_kartu(root):
    lagu_luar.pasang(ID, "https://youtu.be/abc123", root=root, jalankan=unduh_palsu(root))
    time.sleep(1.1)
    ff("-f", "lavfi", "-i", "color=s=64x112:d=3:c=red", "-f", "lavfi", "-i", "sine=d=3", "-shortest", str(root / "racik" / "output" / ID / "reel.mp4"))
    for f in (root / "racik" / "work" / ID).glob("lagu_luar.*"):
        f.unlink()
    with pytest.raises(lagu_luar.LaguGagal):
        lagu_luar.pasang_bila_ada(ID, root, jalankan=unduh_palsu(root, gagal=True))
    assert "Video unavailable" in lagu_luar.info(ID, root)["galat"]
    lagu_luar.pasang_bila_ada(ID, root, jalankan=unduh_palsu(root))
    assert not lagu_luar.info(ID, root).get("galat")                 # berhasil: pesan gagal hilang


@ADA_FFMPEG
def test_rencana_lagu_sebelum_video_dipasang_sesudah_render(root):
    (root / "racik" / "output" / ID / "reel.mp4").unlink()

    def tak_boleh_unduh(args):
        raise AssertionError("belum ada video: unduh ditunda sampai render")

    s = lagu_luar.pasang(ID, "https://youtu.be/abc123", mulai=3, volume=2, root=root, jalankan=tak_boleh_unduh)
    assert s["url"] and s["dipasang"] is False and s["menunggu_video"] is True and s["volume"] == 2
    ff("-f", "lavfi", "-i", "color=s=64x112:d=3", "-f", "lavfi", "-i", "sine=d=3", "-shortest", str(root / "racik" / "output" / ID / "reel.mp4"))
    assert lagu_luar.pasang_bila_ada(ID, root, jalankan=unduh_palsu(root)) is True
    s = lagu_luar.info(ID, root)
    assert s["dipasang"] and s["menunggu_video"] is False and s["mulai"] == 3 and s["volume"] == 2


def test_unduhan_tanpa_berkas_part_agar_tak_terkunci_antivirus_windows(root):
    dipakai = []

    def jalankan(args):
        dipakai.append(args)
        return unduh_palsu(root)(args)

    lagu_luar._unduh(ID, "https://youtu.be/abc123", root, jalankan)
    assert "--no-part" in dipakai[0] and "--file-access-retries" in dipakai[0]      # galat WinError 5 saat mengganti nama .part


def test_pasang_tanpa_video_hanya_mencatat_rencana(tmp_path):
    s = lagu_luar.pasang(ID, "https://youtu.be/abc123", root=tmp_path, jalankan=lambda a: (_ for _ in ()).throw(AssertionError("jangan unduh")))
    assert s["menunggu_video"] is True and s["dipasang"] is False
    lagu_luar.lepas(ID, tmp_path)
    assert lagu_luar.info(ID, tmp_path) is None


def test_volume_di_luar_rentang_ditolak(root):
    with pytest.raises(lagu_luar.LaguGagal, match="volume"):
        lagu_luar.pasang(ID, "https://youtu.be/abc123", volume=30, root=root, jalankan=unduh_palsu(root))


def test_volume_menggeser_tingkat_lagu_dan_fade_lebih_panjang():
    trek = [(__import__("pathlib").Path("narasi.wav"), 0.0)]
    biasa = lagu_luar._saring(trek, 20.0, False)
    keras = lagu_luar._saring(trek, 20.0, False, volume=4.0)
    assert f"volume={lagu_luar.LAGU_DB}dB" in biasa and f"volume={lagu_luar.LAGU_DB + 4.0}dB" in keras
    assert "afade=t=in:d=1.5" in biasa and "afade=t=out:st=17.5:d=2.5" in biasa      # muncul dan hilang perlahan


@ADA_FFMPEG
def test_blok_utama_mengunduh_lagu_bila_belum_ada(root):
    (root / "data" / "tasks" / ID).mkdir(parents=True, exist_ok=True)
    (root / "data" / "tasks" / ID / "lagu_luar.json").write_text(json.dumps({"url": "https://youtu.be/a", "utama": True}), encoding="utf-8")
    teks = lagu_luar.blok_utama(ID, root, 5.0, jalankan=unduh_palsu(root))
    assert "tempo" in teks and lagu_luar._berkas_lagu(ID, root) is not None


@ADA_FFMPEG
def test_kartu_sebelum_video_memuat_lagu(root):
    from types import SimpleNamespace

    from dalang.panggung import tugas
    from dalang.schemas import Format, Status

    (root / "racik" / "output" / ID / "reel.mp4").unlink()
    t = SimpleNamespace(id=ID, catatan="", format=Format.reels_broll)
    s = tugas._sound(t, None, Status.disetujui, root)
    assert s["awal"] is True and s["lagu"] is None
    assert tugas._sound(SimpleNamespace(id=ID, catatan="", format=Format.carousel), None, Status.disetujui, root) is None


@ADA_FFMPEG
def test_endpoint_panggung(root):
    from fastapi.testclient import TestClient

    from dalang.panggung import server

    (root / "data" / "logs").mkdir(parents=True, exist_ok=True)
    c = TestClient(server.create_app(root=root, events_file=root / "data" / "logs" / "events.jsonl", otomatis=True, host_boleh=("testserver",)))
    judul = {"X-Panggung": "1"}
    assert c.post("/api/lagu", json={"id": ID, "aksi": "lepas"}).status_code == 403
    assert c.post("/api/lagu", headers=judul, json={"id": ID, "aksi": "pasang", "url": "https://contoh.com/a.mp3"}).status_code == 409
    assert c.post("/api/lagu", headers=judul, json={"id": "T09-09", "aksi": "lepas"}).status_code == 404
    assert c.post("/api/lagu", headers=judul, json={"id": ID, "aksi": "hapus"}).status_code == 422
    assert c.post("/api/lagu", headers=judul, json={"id": ID, "aksi": "lepas"}).json() == {"lagu": None}


@ADA_FFMPEG
def test_pakai_sound_tren_tidak_melepas_lagu_luar(root):
    lagu_luar.pasang(ID, "https://youtu.be/abc123", root=root, jalankan=unduh_palsu(root))
    audio_tren.pakai(ID, True, root)
    s = lagu_luar.info(ID, root)
    assert s and s["dipasang"]                                   # lagu tetap menempel; sound tren hanya menandai unggah manual
    assert audio_tren.dipakai(ID, root)


@ADA_FFMPEG
def test_berkas_video_terkunci_memberi_pesan_jelas_dan_tak_meninggalkan_sisa(root, monkeypatch):
    from pathlib import Path

    lagu_luar.pasang(ID, "https://youtu.be/abc123", root=root, jalankan=unduh_palsu(root))
    asli_replace = Path.replace

    def terkunci(self, target):
        if str(target).endswith("reel.mp4"):
            raise PermissionError(5, "Access is denied")
        return asli_replace(self, target)

    monkeypatch.setattr(Path, "replace", terkunci)
    monkeypatch.setattr(lagu_luar, "TUNGGU_KUNCI", 0.0)
    with pytest.raises(lagu_luar.LaguGagal, match="dipakai program lain"):
        lagu_luar.lepas(ID, root)
    assert not list((root / "racik" / "output" / ID).glob("*.tmp.mp4"))


@pytest.mark.parametrize("url", ["https://www.youtube.com/shorts/Qi9zMpovu6Y", "https://youtube.com/live/abc123XYZ?feature=share",
                                 "https://www.youtube.com/embed/abc123XYZ", "https://www.youtube.com/watch?v=abc123&t=30s"])
def test_bentuk_tautan_video_lain_diterima(url):
    assert lagu_luar.tautan_sah(url) == url


@pytest.mark.parametrize("url", ["https://www.youtube.com/results?search_query=Kok+Masih+Rindu", "https://www.youtube.com/",
                                 "https://www.youtube.com/@akbarchalay", "https://www.youtube.com/watch", "https://youtu.be/",
                                 "https://www.youtube.com/channel/UC123"])
def test_halaman_pencarian_atau_kanal_ditolak_cepat_bukan_digantung(url):
    with pytest.raises(lagu_luar.LaguGagal, match="video"):
        lagu_luar.tautan_sah(url)


def test_batal_menghentikan_unduhan_yang_berjalan(root, monkeypatch):
    import sys
    import threading

    monkeypatch.setattr(lagu_luar, "_perintah_ytdlp", lambda args: [sys.executable, "-c", "import time; time.sleep(120)"])
    hasil = {}

    def kerja():
        try:
            lagu_luar.pasang(ID, "https://youtu.be/abc123", root=root)
        except lagu_luar.LaguGagal as e:
            hasil["galat"] = str(e)

    t = threading.Thread(target=kerja)
    t.start()
    for _ in range(100):                                        # tunggu prosesnya terdaftar
        if ID in lagu_luar._AKTIF:
            break
        time.sleep(0.1)
    assert lagu_luar.batal(ID) is True
    t.join(timeout=20)
    assert not t.is_alive() and "dibatalkan" in hasil["galat"].lower()
    assert ID not in lagu_luar._AKTIF and lagu_luar.info(ID, root) is None


def test_batal_tanpa_unduhan_berjalan_tidak_berbuat_apa_apa(root):
    assert lagu_luar.batal(ID) is False


@ADA_FFMPEG
def test_endpoint_batal(root):
    from fastapi.testclient import TestClient

    from dalang.panggung import server

    (root / "data" / "logs").mkdir(parents=True, exist_ok=True)
    c = TestClient(server.create_app(root=root, events_file=root / "data" / "logs" / "events.jsonl", otomatis=True, host_boleh=("testserver",)))
    assert c.post("/api/lagu", headers={"X-Panggung": "1"}, json={"id": ID, "aksi": "batal"}).json() == {"dibatalkan": False}


@ADA_FFMPEG
def test_hanya_potongan_sepanjang_video_yang_diunduh(root):
    """Lagu 12 jam yang dimulai di menit 15:50 tidak diunduh utuh: hanya [mulai, mulai + durasi video + sedikit]."""
    dipakai = []

    def catat(args):
        dipakai.append(args)
        return unduh_palsu(root)(args)

    lagu_luar.pasang(ID, "https://youtu.be/abc123", mulai=950.0, root=root, jalankan=catat)
    a = dipakai[0]
    assert a[a.index("--download-sections") + 1] == "*950-958"          # video 3 dtk + 5 dtk cadangan
    assert "--max-filesize" not in a and "!is_live" in a
    assert lagu_luar._potongan(ID, root) == (950.0, 958.0)
    assert lagu_luar._geser(ID, root, 950.0) == 0.0 and lagu_luar._geser(ID, root, 952.0) == 2.0


@ADA_FFMPEG
def test_potongan_dipakai_ulang_selama_masih_menutupi_dan_diunduh_lagi_bila_mulai_bergeser(root):
    n = []

    def catat(args):
        n.append(1)
        return unduh_palsu(root)(args)

    lagu_luar.pasang(ID, "https://youtu.be/abc123", mulai=950.0, root=root, jalankan=catat)
    lagu_luar.pasang(ID, volume=2.0, root=root, jalankan=catat)           # mulai sama: tanpa unduhan baru
    assert len(n) == 1
    lagu_luar.pasang(ID, mulai=1200.0, root=root, jalankan=catat)         # potongan lama tak menutupi detik 1200
    assert len(n) == 2 and lagu_luar._potongan(ID, root) == (1200.0, 1208.0)


def test_mulai_sampai_24_jam_diterima_lebih_dari_itu_ditolak(root):
    with pytest.raises(lagu_luar.LaguGagal, match="mulai"):
        lagu_luar.pasang(ID, mulai=lagu_luar.MAKS_MULAI + 1, root=root, jalankan=unduh_palsu(root))
