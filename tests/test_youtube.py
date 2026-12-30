"""YouTube: login sekali, unggah privat ke kanal yang ditetapkan, dan baca statistik. Semua lewat transport tiruan."""

import json
from datetime import date, datetime
from types import SimpleNamespace

import httpx
import pytest

from dalang import sadewa, youtube
from dalang.panggung import tugas as panggung
from dalang.schemas import Format, Status

ENV = {"client_id_yt": "id-tes", "client_secret_yt": "rahasia-tes", "YOUTUBE_REFRESH_TOKEN": "refresh-tes",
       "YOUTUBE_CHANNEL_ID": "UC_tes"}


class Tiruan:
    def __init__(self, kanal="UC_tes", handle="@kanaltes"):
        self.kanal, self.handle, self.kirim = kanal, handle, []

    def __call__(self, r: httpx.Request) -> httpx.Response:
        self.kirim.append(r)
        url = str(r.url)
        if "oauth2.googleapis.com/token" in url:
            return httpx.Response(200, json={"access_token": "akses", "refresh_token": "refresh-baru"})
        if "/youtube/v3/channels" in url:
            return httpx.Response(200, json={"items": [{"id": self.kanal, "snippet": {"title": "Kanal Tes", "customUrl": self.handle}}]})
        if "/upload/youtube/v3/videos" in url and r.method == "POST":
            return httpx.Response(200, headers={"Location": "https://upload.example/sesi"})
        if url.startswith("https://upload.example/"):
            return httpx.Response(200, json={"id": "vid123"})
        if "/youtube/v3/videos" in url:
            return httpx.Response(200, json={"items": [{"snippet": {"channelId": self.kanal}, "status": {"privacyStatus": "private"},
                                                        "statistics": {"viewCount": "7", "likeCount": "2", "commentCount": "0"}}]})
        if "/youtube/v3/thumbnails/set" in url:
            return httpx.Response(200, json={"items": []})
        if "youtubeanalytics.googleapis.com" in url:
            return httpx.Response(200, json={"columnHeaders": [{"name": "averageViewPercentage"}], "rows": [[41.5]]})
        return httpx.Response(404, json={"error": {"message": "tidak dikenal"}})

    def http(self):
        return httpx.Client(transport=httpx.MockTransport(self))


def tugas(status=Status.terjadwal, fmt=Format.reels_broll):
    return SimpleNamespace(id="T01-01", status=status, format=fmt, judul_kerja="Judul", minggu="2027-W01")


@pytest.fixture
def proyek(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "akun.yaml").write_text("akun_unggah:\n  youtube: '@kanaltes'\njalur_unggah: {youtube: langsung}\n", encoding="utf-8")
    d = tmp_path / "data" / "tasks" / "T01-01"
    d.mkdir(parents=True)
    (d / "caption.json").write_text(json.dumps({"caption": "Hook <kuat> di sini\nIsi.", "hashtags": ["#bandung"]}), encoding="utf-8")
    video = tmp_path / "racik" / "output" / "T01-01"
    video.mkdir(parents=True)
    (video / "reel.mp4").write_bytes(b"video-satu")
    return tmp_path


def test_unggah_selalu_privat_dan_dicatat_sekali(proyek):
    t = Tiruan()
    hasil = youtube.unggah(tugas(), proyek, env=ENV, http=t.http())
    assert hasil["video_id"] == "vid123"
    sesi = next(r for r in t.kirim if "/upload/youtube/v3/videos" in str(r.url))
    badan = json.loads(sesi.content)
    assert badan["status"] == {"privacyStatus": "private", "selfDeclaredMadeForKids": False}
    assert badan["snippet"]["title"] == "Hook kuat di sini"
    assert "#bandung" in badan["snippet"]["description"] and "#Shorts" in badan["snippet"]["description"]
    assert next(r for r in t.kirim if r.method == "PUT").content == b"video-satu"
    with pytest.raises(youtube.YouTubeGagal, match="sudah diunggah"):
        youtube.unggah(tugas(), proyek, env=ENV, http=t.http())
    (proyek / "racik" / "output" / "T01-01" / "reel.mp4").write_bytes(b"video-revisi")
    assert youtube.unggah(tugas(), proyek, env=ENV, http=t.http())["video_id"] == "vid123"


@pytest.mark.parametrize("t_, pesan", [(tugas(Status.siap_disetujui), "disetujui"), (tugas(fmt=Format.carousel), "video")])
def test_yang_belum_disetujui_dan_bukan_video_ditolak(proyek, t_, pesan):
    with pytest.raises(youtube.YouTubeGagal, match=pesan):
        youtube.unggah(t_, proyek, env=ENV, http=Tiruan().http())


def test_kanal_lain_ditolak_dan_tanpa_login_menyebut_nama_variabel(proyek):
    lain = Tiruan(kanal="UC_lain")
    with pytest.raises(youtube.YouTubeGagal, match="kanal"):
        youtube.unggah(tugas(), proyek, env=ENV, http=lain.http())
    assert not [r for r in lain.kirim if r.method == "PUT"]
    with pytest.raises(youtube.YouTubeGagal, match="YOUTUBE_REFRESH_TOKEN") as e:
        youtube.unggah(tugas(), proyek, env={**ENV, "YOUTUBE_REFRESH_TOKEN": ""}, http=Tiruan().http())
    assert "rahasia-tes" not in str(e.value)


def test_dry_run_tidak_menyentuh_jaringan(proyek):
    t = Tiruan()
    hasil = youtube.unggah(tugas(), proyek, env={}, http=t.http(), dry_run=True)
    assert hasil["judul"] == "Hook kuat di sini" and t.kirim == []


def test_masuk_menyimpan_token_di_env_tanpa_mengubah_baris_lain(proyek):
    env_file = proyek / ".env"
    env_file.write_bytes(b"client_id_yt=id-tes\r\nLAIN=1\r\nYOUTUBE_REFRESH_TOKEN=lama\r\n")
    ambil = lambda alamat_izin, port_server: "kode-dari-peramban"
    nama = youtube.masuk(proyek, env=ENV, http=Tiruan().http(), ambil_kode=ambil, konfirmasi=lambda s: True)
    assert nama == "Kanal Tes"
    isi = env_file.read_bytes()
    assert b"LAIN=1\r\n" in isi and b"YOUTUBE_REFRESH_TOKEN=refresh-baru" in isi and b"lama" not in isi
    assert b"YOUTUBE_CHANNEL_ID=UC_tes" in isi


@pytest.mark.parametrize("handle, setuju, pesan", [("@kanal_kantor", True, "bukan akun terdaftar"), ("@kanaltes", False, "Dibatalkan")])
def test_masuk_menolak_kanal_di_luar_daftar_atau_tidak_dikonfirmasi(proyek, handle, setuju, pesan):
    (proyek / ".env").write_text("A=1\n", encoding="utf-8")
    with pytest.raises(youtube.YouTubeGagal, match=pesan):
        youtube.masuk(proyek, env=ENV, http=Tiruan(handle=handle).http(), ambil_kode=lambda a, b: "kode",
                      konfirmasi=lambda s: setuju)
    assert (proyek / ".env").read_text(encoding="utf-8") == "A=1\n"


def test_tautkan_dan_insights_menyimpan_cuplikan_dan_ringkasan(proyek):
    t = Tiruan()
    youtube.tautkan("T01-01", "vid999", proyek, env=ENV, http=t.http())
    c = youtube.insights("T01-01", proyek, env=ENV, http=t.http(), hari_ini=date(2027, 1, 10))
    assert c["views"] == 7 and c["likes"] == 2 and c["averageViewPercentage"] == 41.5 and c["privasi"] == "private"
    ringkasan = sadewa.tulis_ringkasan(proyek).read_text(encoding="utf-8")
    assert "| YouTube | 7 | - | 2 | 0 | - | - | - | 41.5 |" in ringkasan


def test_otomatis_saat_jam_tayang_dan_menyusul_paling_lama_sehari(proyek):
    jam, jalan = datetime(2027, 1, 5, 19).timestamp(), []

    def pakai(kini, t=None, env=ENV):
        papan = SimpleNamespace(list=lambda: [t or jadwal()])
        return youtube.otomatis(proyek, env=env, kini=kini, board=papan, jalankan=lambda *a: jalan.append(a[2:]))

    def jadwal(**x):
        return SimpleNamespace(**{**vars(tugas(**x)), "tanggal_tayang": "2027-01-05", "jam_tayang": "19:00"})

    assert pakai(jam - 60) is None                                        # sudah disetujui, tetapi jamnya belum tiba
    assert pakai(jam + 24 * 3600 + 60) is None                            # terlewat lebih dari sehari
    for t in (jadwal(fmt=Format.poster), jadwal(status=Status.siap_disetujui), jadwal(status=Status.dibatalkan)):
        assert pakai(jam + 60, t) is None
    assert pakai(jam + 60, env={**ENV, "YOUTUBE_REFRESH_TOKEN": ""}) is None and pakai(jam + 60, env={**ENV, "YOUTUBE_OTOMATIS": "0"}) is None
    assert pakai(jam + 23 * 3600) == ("T01-01", "youtube")                # terlewat 23 jam: langsung menyusul
    assert pakai(jam + 23 * 3600 + 60) is None                            # tidak menyalakan proses kedua
    assert pakai(jam + 23.6 * 3600, jadwal(status=Status.tayang)) == ("T01-01", "youtube")     # gagal = dicoba lagi, walau IG sudah tayang
    assert jalan == [("youtube-unggah", "T01-01", "--ya")] * 2
    (proyek / "data" / "logs" / "youtube_otomatis.json").unlink()
    (proyek / "data" / "tasks" / "T01-01" / "youtube.json").write_text('{"video_id": "vid123"}', encoding="utf-8")
    assert pakai(jam + 60) is None                                        # sudah terunggah
    (proyek / "data" / "tasks" / "T01-01" / "youtube.json").unlink()
    (proyek / "config" / "akun.yaml").write_text("akun_unggah: {youtube: ''}\njalur_unggah: {youtube: langsung}\n", encoding="utf-8")
    assert pakai(jam + 60) is None                                        # kanal tidak terdaftar


@pytest.mark.parametrize("galat, sesudah, hasil", [
    (httpx.ReadTimeout("putus"), 200, "vid123"),                          # jawaban hilang, tetapi videonya sudah utuh di Google
    (httpx.ReadTimeout("putus"), 308, youtube.YouTubeGagal),              # belum utuh: boleh diulang
    (httpx.WriteError("putus"), None, youtube.YouTubeGagal),
    (httpx.ReadTimeout("putus"), None, youtube.HasilTakPasti),            # tidak diketahui: jangan diulang
])
def test_jawaban_unggah_yang_hilang_tidak_membuat_video_ganda(proyek, galat, sesudah, hasil):
    class Putus(Tiruan):
        def __call__(self, r):
            if r.method != "PUT":
                return super().__call__(r)
            self.kirim.append(r)
            if "Content-Range" not in r.headers:
                raise galat
            if sesudah is None:
                raise httpx.ConnectError("mati")
            return httpx.Response(sesudah, json={"id": "vid123"})

    tiru = Putus()
    if hasil == "vid123":
        assert youtube.unggah(tugas(), proyek, env=ENV, http=tiru.http())["video_id"] == "vid123"
        return
    with pytest.raises(youtube.YouTubeGagal) as e:
        youtube.unggah(tugas(), proyek, env=ENV, http=tiru.http())
    assert type(e.value) is hasil
    lagi = Tiruan()
    if hasil is youtube.HasilTakPasti:
        with pytest.raises(youtube.HasilTakPasti, match="mungkin sudah terunggah"):
            youtube.unggah(tugas(), proyek, env=ENV, http=lagi.http())
        assert lagi.kirim == []
    else:
        assert youtube.unggah(tugas(), proyek, env=ENV, http=lagi.http())["video_id"] == "vid123"


def test_menyetujui_tidak_langsung_mengunggah(tmp_path, monkeypatch):
    from dalang import persetujuan, revisi

    monkeypatch.setattr(revisi, "jalankan_terpisah", lambda *a, **k: pytest.fail("persetujuan tidak boleh memicu unggahan"))
    papan = SimpleNamespace(path=youtube.ROOT / "data" / "board.csv", get=lambda i: tugas(Status.siap_disetujui),
                            set_status=lambda *a, **k: tugas())
    persetujuan.putuskan_tayang(papan, "T01-01", True, "Panggung")


def test_panggung_tahu_platform_tersambung_dan_tempat_terunggah(proyek):
    t = SimpleNamespace(**vars(tugas(status=Status.tayang)), ig_media_id="17900", catatan="diunggah: https://www.instagram.com/reel/abc/.")
    assert panggung.tersambung(proyek) == []
    assert [u["platform"] for u in panggung._unggahan(t, proyek, [])] == ["Instagram"]
    (proyek / ".env").write_text("YOUTUBE_REFRESH_TOKEN=r\nYOUTUBE_CHANNEL_ID=UC_tes\n", encoding="utf-8")
    assert panggung.tersambung(proyek) == ["YouTube"]
    ig, yt = panggung._unggahan(t, proyek, ["YouTube"])
    assert ig == {"platform": "Instagram", "terunggah": True, "privat": False, "url": "https://www.instagram.com/reel/abc/"}
    assert yt == {"platform": "YouTube", "terunggah": False, "privat": False, "url": ""}
    (proyek / "data" / "tasks" / "T01-01" / "youtube.json").write_text(json.dumps({"video_id": "vid123"}), encoding="utf-8")
    yt = panggung._unggahan(t, proyek, ["YouTube"])[1]
    assert yt == {"platform": "YouTube", "terunggah": True, "privat": True,
                  "url": "https://youtu.be/vid123"}


def test_privasi_mengikuti_env_dan_yang_salah_ditolak(proyek):
    t = Tiruan()
    hasil = youtube.unggah(tugas(), proyek, env={**ENV, "YOUTUBE_PRIVASI": "Public"}, http=t.http())
    sesi = next(r for r in t.kirim if "/upload/youtube/v3/videos" in str(r.url))
    assert json.loads(sesi.content)["status"]["privacyStatus"] == "public" and hasil["diminta"] == "public"
    assert json.loads((proyek / "data" / "tasks" / "T01-01" / "youtube.json").read_text(encoding="utf-8"))["privasi"] == "public"    # tiruan tidak menyebut status: dipakai yang diminta
    (proyek / "racik" / "output" / "T01-01" / "reel.mp4").write_bytes(b"video-dua")   # video sama = ditolak lebih dulu
    lain = Tiruan()
    with pytest.raises(youtube.YouTubeGagal, match="YOUTUBE_PRIVASI"):
        youtube.unggah(tugas(), proyek, env={**ENV, "YOUTUBE_PRIVASI": "umum"}, http=lain.http())
    assert not [r for r in lain.kirim if r.method == "PUT"]


def test_sampul_frame_hook_ikut_dipasang_dan_kegagalannya_tidak_menggagalkan_unggahan(proyek):
    (proyek / "racik" / "output" / "T01-01" / "sampul.jpg").write_bytes(b"jpeg-hook")
    t = Tiruan()
    assert youtube.unggah(tugas(), proyek, env=ENV, http=t.http())["sampul"] == ""
    kirim = next(r for r in t.kirim if "thumbnails/set" in str(r.url))
    assert kirim.content == b"jpeg-hook" and "videoId=vid123" in str(kirim.url)

    def tolak(r):
        return httpx.Response(403, json={"error": {"message": "kanal belum terverifikasi"}}) if "thumbnails" in str(r.url) else t(r)

    alasan = youtube.pasang_sampul("T01-01", proyek, env=ENV, http=httpx.Client(transport=httpx.MockTransport(tolak)))
    assert "terverifikasi" in alasan


def test_judul_dari_hook_bukan_caption(tmp_path):
    d = tmp_path / "data" / "tasks" / "T01-01"
    d.mkdir(parents=True)
    (d / "caption.json").write_text('{"caption": "Caption panjang yang bukan judul", "hashtags": ["#a"]}', encoding="utf-8")
    t = SimpleNamespace(id="T01-01", judul_kerja="Judul kerja")
    assert youtube._judul_dan_uraian(t, tmp_path)[0] == "Caption panjang yang bukan judul"
    (d / "kreatif.json").write_text('{"hook": "Resolusi saya cuma satu!"}', encoding="utf-8")
    judul, uraian = youtube._judul_dan_uraian(t, tmp_path)
    assert judul == "Resolusi saya cuma satu!" and uraian.startswith("Caption panjang")
