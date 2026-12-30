"""Gatotkaca: unggah konten yang sudah disetujui ke akun Instagram TES lewat API resmi Meta. Meta dipalsukan dengan MockTransport."""

import subprocess
import json
import shutil
import struct
import urllib.error
import urllib.parse
import urllib.request

import httpx
import pytest
import yaml
from typer.testing import CliRunner

from dalang import gatotkaca
from dalang.board import Board
from dalang.cli import app
from dalang.schemas import Format, Pilar, Plan, PlanItem, Status

UID, TOKEN = "17841400000", "TOK-RAHASIA-123"
ENV = {"IG_TARGET": "test", "IG_TEST_USER_ID": UID, "IG_TEST_ACCESS_TOKEN": TOKEN}


def jpeg(lebar=1080, tinggi=1350, ekstra=0) -> bytes:
    """JPEG minimal (hanya SOI, SOF0, EOI): cukup untuk dibaca ukurannya."""
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, tinggi, lebar, 1) + b"\x01\x11\x00"
    return b"\xff\xd8" + sof + b"\x00" * ekstra + b"\xff\xd9"


def siapkan(tmp_path, format=Format.reels_broll, n_gambar=0, status=Status.terjadwal, caption=True):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "akun.yaml").write_text(yaml.safe_dump({"instagram": {"main": "@gangsakedap"}, "akun_unggah": {"instagram": "@akun_decoy"},
                                                                    "jalur_unggah": {"instagram": "langsung"}}),
                                                    encoding="utf-8")
    b = Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")
    b.add_plan(Plan(minggu="2026-W49", items=[PlanItem(pilar=Pilar.skit, format=format, judul_kerja="Ujang benerin galon",
                    tanggal_tayang="2026-12-01", jam_tayang="19:00", alasan="Slot default, uji unggah")]))
    jalur = [Status.disetujui, Status.siap_diedit, Status.dianalisis, Status.dirender, Status.siap_disetujui, Status.terjadwal]
    for s in jalur[:jalur.index(status) + 1]:
        b.set_status("T49-01", s)
    keluar = tmp_path / "racik" / "output" / "T49-01"
    keluar.mkdir(parents=True)
    if n_gambar:
        for i in range(1, n_gambar + 1):
            (keluar / f"gambar_{i:02d}.jpg").write_bytes(jpeg())
    else:
        (keluar / "reel.mp4").write_bytes(b"video-palsu")
    if caption:
        d = tmp_path / "data" / "tasks" / "T49-01"
        d.mkdir(parents=True, exist_ok=True)
        (d / "caption.json").write_text(json.dumps({"caption": "Turun di Stasiun Bandung?\nTag temen kamu.",
                                                    "hashtags": ["#gangsakedap", "#bandung"]}), encoding="utf-8")
    return b


class TunnelPalsu:
    ditutup = False

    def __init__(self, port):
        self.port = port

    def __enter__(self):
        return "https://palsu.trycloudflare.com"

    def __exit__(self, *a):
        TunnelPalsu.ditutup = True


def probe_baik(path):
    if str(path).endswith(".mp4"):
        return {"codec": "h264", "audio": "aac", "lebar": 1080, "tinggi": 1920, "fps": 30.0, "detik": 20.0, "mb": 9.0}
    return {}


class Meta:
    """Meta palsu: mencatat permintaan dan menjawab seperlunya."""

    def __init__(self, username="akun_decoy", status=("IN_PROGRESS", "FINISHED"), publish_gagal=False):
        self.log, self.username, self.status, self.publish_gagal, self.n = [], username, list(status), publish_gagal, 0
        self.kiriman, self.host_kirim = [], "rupload.facebook.com"
        self.http = httpx.Client(transport=httpx.MockTransport(self.handler))

    def handler(self, req):
        if req.url.host == "rupload.facebook.com":
            self.kiriman.append((req.url.path, req.headers["authorization"], req.headers["file_size"], req.content))
            return httpx.Response(200, json={"success": True})
        data = dict(urllib.parse.parse_qsl(req.content.decode())) if req.method == "POST" else dict(req.url.params)
        self.log.append((req.method, req.url.path.split("/", 2)[2], data))
        jalur = req.url.path.split("/", 2)[2]
        if req.method == "GET" and jalur == UID:
            return httpx.Response(200, json={"username": self.username, "id": UID})
        if req.method == "POST" and jalur == f"{UID}/media":
            self.n += 1
            langsung = {"uri": f"https://{self.host_kirim}/ig-api-upload/v27.0/C{self.n}"} if data.get("upload_type") == "resumable" else {}
            return httpx.Response(200, json={"id": f"C{self.n}", **langsung})
        if req.method == "GET" and jalur.startswith("C"):
            s = self.status.pop(0) if len(self.status) > 1 else self.status[0]
            return httpx.Response(200, json={"status_code": s, "id": jalur})
        if req.method == "POST" and jalur == f"{UID}/media_publish":
            if self.publish_gagal:
                return httpx.Response(400, json={"error": {"message": "Media ID is not available", "code": 9007, "error_subcode": 2207027}})
            return httpx.Response(200, json={"id": "M1"})
        if req.method == "GET" and jalur == "M1":
            return httpx.Response(200, json={"permalink": "https://www.instagram.com/p/abc/"})
        return httpx.Response(404, json={"error": {"message": f"tidak dikenal: {jalur}"}})

    def pos(self, akhiran):
        return [(j, d) for m, j, d in self.log if m == "POST" and j.endswith(akhiran)]


def jalankan(tmp_path, meta, **kw):
    kw.setdefault("env", ENV)
    return gatotkaca.unggah(Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log").get("T49-01"), tmp_path,
                            http=meta.http, tunnel=TunnelPalsu, remux=lambda src, dst: shutil.copyfile(src, dst), probe=probe_baik,
                            tidur=lambda s: None, **kw)


# ------------------------------------------------------------ konfigurasi
def test_hanya_akun_tes_yang_diizinkan():
    k = gatotkaca.konfigurasi(ENV)
    assert (k.user_id, k.token, k.host) == (UID, TOKEN, "graph.facebook.com")
    with pytest.raises(gatotkaca.UnggahGagal, match="production"):
        gatotkaca.konfigurasi({**ENV, "IG_TARGET": "production", "IG_USER_ID": "1", "IG_ACCESS_TOKEN": "x"})
    with pytest.raises(gatotkaca.UnggahGagal, match="IG_TARGET"):
        gatotkaca.konfigurasi({**ENV, "IG_TARGET": "ngawur"})


def test_variabel_kurang_disebut_namanya_bukan_nilainya():
    with pytest.raises(gatotkaca.UnggahGagal) as e:
        gatotkaca.konfigurasi({"IG_TARGET": "test", "IG_TEST_USER_ID": UID})
    assert "IG_TEST_ACCESS_TOKEN" in str(e.value) and UID not in str(e.value)


# ------------------------------------------------------------ syarat konten
@pytest.mark.parametrize("status", [Status.siap_disetujui, Status.dirender])
def test_hanya_konten_terjadwal_diunggah(tmp_path, status):
    siapkan(tmp_path, status=status)
    meta = Meta()
    with pytest.raises(gatotkaca.UnggahGagal, match="Terjadwal"):
        jalankan(tmp_path, meta)
    assert meta.log == []                                   # tidak ada permintaan ke Meta sama sekali


def test_tanpa_hasil_atau_caption_ditolak(tmp_path):
    siapkan(tmp_path, caption=False)
    with pytest.raises(gatotkaca.UnggahGagal, match="caption"):
        jalankan(tmp_path, Meta())
    shutil.rmtree(tmp_path / "racik" / "output")
    (tmp_path / "data" / "tasks" / "T49-01").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "tasks" / "T49-01" / "caption.json").write_text(json.dumps({"caption": "x", "hashtags": []}), encoding="utf-8")
    with pytest.raises(gatotkaca.UnggahGagal, match="belum ada"):
        jalankan(tmp_path, Meta())


def test_caption_terlalu_panjang_atau_hashtag_kebanyakan(tmp_path):
    siapkan(tmp_path)
    d = tmp_path / "data" / "tasks" / "T49-01" / "caption.json"
    d.write_text(json.dumps({"caption": "x" * 2300, "hashtags": []}), encoding="utf-8")
    with pytest.raises(gatotkaca.UnggahGagal, match="2200"):
        jalankan(tmp_path, Meta())
    d.write_text(json.dumps({"caption": "x", "hashtags": [f"#t{i}" for i in range(31)]}), encoding="utf-8")
    with pytest.raises(gatotkaca.UnggahGagal, match="30"):
        jalankan(tmp_path, Meta())


# ------------------------------------------------------------ keamanan akun
@pytest.mark.parametrize("username", ["akun_kantor_lama", "gangsakedap"])
def test_akun_di_luar_daftar_tidak_pernah_dipakai(tmp_path, username):
    siapkan(tmp_path)
    meta = Meta(username=username)
    with pytest.raises(gatotkaca.UnggahGagal, match="bukan akun terdaftar"):
        jalankan(tmp_path, meta)
    assert meta.pos("/media") == [] and meta.pos("/media_publish") == []


def test_daftar_akun_kosong_menolak_semua(tmp_path):
    siapkan(tmp_path)
    (tmp_path / "config" / "akun.yaml").write_text(yaml.safe_dump({"akun_unggah": {"instagram": ""}, "jalur_unggah": {"instagram": "langsung"}}), encoding="utf-8")
    meta = Meta()
    with pytest.raises(gatotkaca.UnggahGagal, match="belum didaftarkan"):
        jalankan(tmp_path, meta)
    assert meta.pos("/media") == [] and meta.pos("/media_publish") == []


def test_dry_run_tidak_menyentuh_jaringan(tmp_path):
    siapkan(tmp_path)
    meta = Meta()
    r = jalankan(tmp_path, meta, dry_run=True)
    assert meta.log == [] and r["jenis"] == "reels" and r["caption"].startswith("Turun di Stasiun Bandung?")
    assert Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log").get("T49-01").status == Status.terjadwal


# ------------------------------------------------------------ alur unggah per format
def papan(tmp_path):
    return Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log").get("T49-01")


def test_reels_diunggah_dan_dicatat_di_papan(tmp_path):
    siapkan(tmp_path)
    meta = Meta()
    r = jalankan(tmp_path, meta)
    (_, buat), = meta.pos("/media")
    assert buat["media_type"] == "REELS" and buat["upload_type"] == "resumable" and "video_url" not in buat
    assert buat["caption"] == "Turun di Stasiun Bandung?\nTag temen kamu.\n\n#gangsakedap #bandung" and buat["access_token"] == TOKEN
    assert meta.pos("/media_publish")[0][1]["creation_id"] == "C1"
    t = papan(tmp_path)
    assert (t.status, t.ig_media_id) == (Status.tayang, "M1") and "akun_decoy" in t.catatan
    assert r["media_id"] == "M1" and r["permalink"].startswith("https://www.instagram.com/")
    (jalur, izin, ukuran, isi), = meta.kiriman                # berkasnya sendiri yang dikirim, tanpa tunnel
    assert jalur.endswith("/C1") and izin == f"OAuth {TOKEN}" and int(ukuran) == len(isi) > 0


def test_video_tidak_dikirim_ke_server_selain_meta(tmp_path):
    siapkan(tmp_path)
    meta = Meta()
    meta.host_kirim = "rupload.facebook.com.jahat.example"
    with pytest.raises(gatotkaca.UnggahGagal, match="alamat unggah"):
        jalankan(tmp_path, meta)
    assert meta.kiriman == [] and meta.pos("/media_publish") == [] and papan(tmp_path).status == Status.terjadwal


def test_token_tidak_tertulis_di_berkas_atau_catatan(tmp_path):
    siapkan(tmp_path)
    jalankan(tmp_path, Meta())
    for p in tmp_path.rglob("*"):
        if p.is_file() and p.suffix in {".json", ".csv", ".log", ".jsonl"}:
            assert TOKEN not in p.read_text(encoding="utf-8", errors="ignore"), p


def test_poster_satu_foto(tmp_path):
    siapkan(tmp_path, Format.poster, n_gambar=1)
    meta = Meta()
    jalankan(tmp_path, meta)
    (_, buat), = meta.pos("/media")
    assert "media_type" not in buat and buat["image_url"].endswith(".jpg") and "Tag temen kamu" in buat["caption"]


def test_carousel_anak_lalu_induk(tmp_path):
    siapkan(tmp_path, Format.carousel, n_gambar=3)
    meta = Meta()
    jalankan(tmp_path, meta)
    buat = [d for _, d in meta.pos("/media")]
    assert [d.get("is_carousel_item") for d in buat[:3]] == ["true"] * 3 and all("caption" not in d for d in buat[:3])
    assert buat[3]["media_type"] == "CAROUSEL" and buat[3]["children"] == "C1,C2,C3" and "Tag temen kamu" in buat[3]["caption"]
    assert meta.pos("/media_publish")[0][1]["creation_id"] == "C4"


def test_carousel_butuh_minimal_dua_halaman(tmp_path):
    siapkan(tmp_path, Format.carousel, n_gambar=1)
    with pytest.raises(gatotkaca.UnggahGagal, match="2"):
        jalankan(tmp_path, Meta())


def test_story_tanpa_caption(tmp_path):
    siapkan(tmp_path, Format.story)
    meta = Meta()
    jalankan(tmp_path, meta)
    (_, buat), = meta.pos("/media")
    assert buat["media_type"] == "STORIES" and "caption" not in buat and len(meta.kiriman) == 1


# ------------------------------------------------------------ kegagalan
def test_container_error_tidak_diterbitkan_dan_papan_tetap(tmp_path):
    siapkan(tmp_path)
    meta = Meta(status=("IN_PROGRESS", "ERROR"))
    with pytest.raises(gatotkaca.UnggahGagal, match="ERROR"):
        jalankan(tmp_path, meta)
    assert meta.pos("/media_publish") == [] and papan(tmp_path).status == Status.terjadwal


def test_container_tak_kunjung_selesai(tmp_path):
    siapkan(tmp_path)
    meta = Meta(status=("IN_PROGRESS",))
    with pytest.raises(gatotkaca.UnggahGagal, match="belum selesai"):
        jalankan(tmp_path, meta)
    assert meta.pos("/media_publish") == []


def test_penolakan_meta_dijelaskan_tanpa_token(tmp_path):
    siapkan(tmp_path)
    with pytest.raises(gatotkaca.UnggahGagal) as e:
        jalankan(tmp_path, Meta(publish_gagal=True))
    assert "Media ID is not available" in str(e.value) and "2207027" in str(e.value) and TOKEN not in str(e.value)
    assert papan(tmp_path).status == Status.terjadwal


def test_sudah_diterbitkan_tetapi_papan_belum_diperbarui_tidak_diposting_dua_kali(tmp_path):
    siapkan(tmp_path)
    d = tmp_path / "data" / "tasks" / "T49-01"
    (d / "unggah.json").write_text(json.dumps({"user": "akun_decoy", "container": ["C1"], "media_id": "M9"}), encoding="utf-8")
    meta = Meta()
    r = jalankan(tmp_path, meta)
    assert meta.pos("/media") == [] and meta.pos("/media_publish") == []
    assert r["media_id"] == "M9" and (papan(tmp_path).status, papan(tmp_path).ig_media_id) == (Status.tayang, "M9")


# ------------------------------------------------------------ syarat media Meta
def periksa(m, **probe):
    gatotkaca.periksa_media(m, probe=lambda p: {**probe_baik("a.mp4"), **probe})


def test_video_yang_tidak_memenuhi_syarat_ditolak(tmp_path):
    v = tmp_path / "reel.mp4"
    v.write_bytes(b"x")
    m = gatotkaca.Media("reels", [v])
    periksa(m)
    for ubah, kata in [({"codec": "vp9"}, "H.264"), ({"audio": "opus"}, "AAC"), ({"detik": 1.0}, "durasi"), ({"detik": 1000.0}, "durasi"),
                       ({"fps": 15.0}, "fps"), ({"mb": 400.0}, "300"), ({"lebar": 2400}, "1920")]:
        with pytest.raises(gatotkaca.UnggahGagal, match=kata):
            periksa(m, **ubah)
    with pytest.raises(gatotkaca.UnggahGagal, match="60"):
        periksa(gatotkaca.Media("story", [v]), detik=90.0)


def test_foto_yang_tidak_memenuhi_syarat_ditolak(tmp_path):
    def f(nama, isi):
        p = tmp_path / nama
        p.write_bytes(isi)
        return gatotkaca.Media("foto", [p])

    periksa(f("ok.jpg", jpeg()))
    for m, kata in [(f("png.jpg", b"\x89PNG\r\n"), "JPEG"), (f("lebar.jpg", jpeg(2000, 1000)), "1440"),
                    (f("kecil.jpg", jpeg(200, 250)), "320"), (f("gepeng.jpg", jpeg(1000, 400)), "rasio"),
                    (f("tinggi.jpg", jpeg(500, 1000)), "rasio"), (f("besar.jpg", jpeg(ekstra=9 * 1024 * 1024)), "8 MB")]:
        with pytest.raises(gatotkaca.UnggahGagal, match=kata):
            periksa(m)


# ------------------------------------------------------------ penyaji berkas dan tunnel
def test_penyaji_hanya_melayani_berkas_dengan_alamat_acak(tmp_path):
    src = tmp_path / "a.jpg"
    src.write_bytes(b"isi-foto")
    with gatotkaca.Penyaji() as p:
        nama = p.tambah(src)
        url = f"http://127.0.0.1:{p.port}/{p.token}/{nama}"
        assert urllib.request.urlopen(url).read() == b"isi-foto"
        assert urllib.request.urlopen(urllib.request.Request(url, method="HEAD")).status == 200
        assert nama != "a.jpg" and p.token not in nama
        for salah in (f"http://127.0.0.1:{p.port}/", f"http://127.0.0.1:{p.port}/{p.token}/", f"http://127.0.0.1:{p.port}/salah/{nama}",
                      f"http://127.0.0.1:{p.port}/{p.token}/../a.jpg"):
            with pytest.raises(urllib.error.HTTPError):
                urllib.request.urlopen(salah)
    with pytest.raises(urllib.error.URLError):
        urllib.request.urlopen(url, timeout=2)                    # ditutup bersama konteksnya


def test_alamat_tunnel_dibaca_dari_keluaran_cloudflared():
    assert gatotkaca.cari_url("2026 INF |  https://tabel-kata-acak.trycloudflare.com  |") == "https://tabel-kata-acak.trycloudflare.com"
    assert gatotkaca.cari_url("INF Starting tunnel") is None


def test_tanda_siap_tunnel_dari_keluaran_cloudflared_bukan_dns_lokal():
    assert gatotkaca.tunnel_terdaftar("2026-12-02T03:00:00Z INF Registered tunnel connection connIndex=0 location=sin12")
    assert not gatotkaca.tunnel_terdaftar("INF Requesting new quick Tunnel on trycloudflare.com...")


def test_cloudflared_belum_terpasang_dijelaskan(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda nama: None)
    with pytest.raises(gatotkaca.UnggahGagal, match="winget install"):
        gatotkaca.Cloudflared(8000).__enter__()


# ------------------------------------------------------------ izin token
def meta_izin(izin):
    def h(req):
        if req.url.path.endswith("/me/permissions"):
            return httpx.Response(200, json={"data": [{"permission": p, "status": s} for p, s in izin.items()]})
        return httpx.Response(400, json={"error": {"message": "(#100) tidak dikenal"}})

    return httpx.Client(transport=httpx.MockTransport(h))


def test_izin_token_dibaca_dan_yang_kurang_disebut():
    izin = gatotkaca.izin_token(ENV, http=meta_izin({"instagram_basic": "granted", "instagram_content_publish": "granted", "public_profile": "granted"}))
    assert izin["instagram_content_publish"] == "granted"
    assert gatotkaca.izin_kurang(izin) == {"instagram_manage_insights": "membaca Insights"}
    lengkap = {**izin, "instagram_manage_insights": "granted"}
    assert gatotkaca.izin_kurang(lengkap) == {}
    assert gatotkaca.izin_kurang({**lengkap, "instagram_basic": "declined"}) == {"instagram_basic": "membaca akun dan media"}   # ditolak = kurang


def test_izin_token_tidak_terbaca_bukan_berarti_kurang():
    """Token Halaman tidak punya /me/permissions: jangan menuduh izin kurang, katakan tidak bisa diperiksa."""
    assert gatotkaca.izin_token(ENV, http=meta_izin({}).__class__(transport=httpx.MockTransport(lambda r: httpx.Response(400, json={"error": {"message": "x"}})))) is None


# ------------------------------------------------------------ perintah
def test_perintah_unggah_dry_run(tmp_path, monkeypatch):
    siapkan(tmp_path)
    monkeypatch.setattr(gatotkaca, "ROOT", tmp_path)
    monkeypatch.setattr(gatotkaca, "_ffprobe", probe_baik)          # video uji hanya berkas palsu
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    r = CliRunner().invoke(app, ["unggah", "T49-01", "--dry-run"])
    assert r.exit_code == 0, r.output
    assert "REELS" in r.output.upper() and "dry-run" in r.output.lower() and TOKEN not in r.output


# ------------------------------------------------------------ jadwal otomatis
def _jam(teks):
    from datetime import datetime

    return datetime.fromisoformat(teks).timestamp()


def test_otomatis_mengunggah_yang_jamnya_tiba_atau_terlewat_paling_lama_sehari(tmp_path):
    b = siapkan(tmp_path)                                               # jadwal 2026-12-01 19:00
    jalan = []
    panggil = lambda teks, env=ENV: gatotkaca.otomatis(tmp_path, env=env, kini=_jam(teks), board=b,
                                                       jalankan=lambda *a: jalan.append(a[2:]))
    assert panggil("2026-12-01T18:59") is None                          # belum waktunya
    assert panggil("2026-12-02T19:01") is None                          # terlewat lebih dari sehari
    assert panggil("2026-12-02T06:00", env={**ENV, "GATOTKACA_OTOMATIS": "0"}) is None
    assert panggil("2026-12-02T06:00", env={**ENV, "IG_TARGET": "production"}) is None
    assert panggil("2026-12-02T06:00") == "T49-01"
    assert jalan == [("unggah", "T49-01", "--ya")]


def test_otomatis_memberi_jeda_dan_berhenti_sesudah_tiga_percobaan(tmp_path):
    b = siapkan(tmp_path)
    awal, jalan = _jam("2026-12-01T19:00"), []
    panggil = lambda menit: gatotkaca.otomatis(tmp_path, env=ENV, kini=awal + menit * 60, board=b, jalankan=lambda *a: jalan.append(a))
    assert [panggil(m) for m in (0, 5, 31, 62, 93)] == ["T49-01", None, "T49-01", "T49-01", None]


def test_otomatis_tidak_mengulang_bila_perintah_terbit_sudah_terkirim(tmp_path):
    b = siapkan(tmp_path)
    with pytest.raises(gatotkaca.UnggahGagal):
        jalankan(tmp_path, Meta(publish_gagal=True))
    assert gatotkaca.jatuh_tempo(tmp_path, b, _jam("2026-12-01T20:00")) == []


def test_satu_konten_tidak_diunggah_dua_proses_sekaligus(tmp_path):
    b = siapkan(tmp_path)
    kunci = tmp_path / "data" / "logs" / "unggah-T49-01.lock"
    kunci.write_text("", encoding="utf-8")
    meta = Meta()
    with pytest.raises(gatotkaca.UnggahGagal, match="sedang diunggah"):
        jalankan(tmp_path, meta)
    assert meta.log == []
    assert gatotkaca.otomatis(tmp_path, env=ENV, board=b, kini=kunci.stat().st_mtime, jalankan=lambda *a: None) is None


def test_nama_variabel_tanpa_test_diterima():
    k = gatotkaca.konfigurasi({"IG_USER_ID": UID, "IG_ACCESS_TOKEN": TOKEN})
    assert (k.target, k.user_id, k.token) == ("test", UID, TOKEN)


@pytest.mark.parametrize("hz, jadi", [(96000, 48000), (44100, 44100)])
def test_suara_disesuaikan_dengan_batas_meta(tmp_path, hz, jadi):
    src, dst = tmp_path / "a.mp4", tmp_path / "b.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=s=320x568:r=30:d=1", "-f", "lavfi", "-i", "sine=d=1",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", str(hz), str(src)], check=True)
    gatotkaca._remux(src, dst)
    assert gatotkaca._ffprobe(src)["hz"] == hz and gatotkaca._ffprobe(dst)["hz"] == jadi
