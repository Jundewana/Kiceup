"""Facebook langsung lewat Meta. Semua lewat transport tiruan; tidak ada yang dikirim sungguhan."""

import json
from datetime import datetime
from types import SimpleNamespace
from urllib.parse import parse_qs

import httpx
import pytest

from dalang import facebook, gatotkaca, kiriman
from dalang.panggung import meta_web
from dalang.panggung import tugas as panggung
from dalang.schemas import Format, Status

PENGGUNA, HALAMAN = "token-pengguna-tes", "token-halaman-tes"
ENV = {"AccessToken_FP_FB": PENGGUNA}
SEMUA_IZIN = [{"permission": i, "status": "granted"} for i in facebook.IZIN]
JPEG = bytes.fromhex("ffd8ffc0001108054604380301110002110003110000ffd9")       # 1080 x 1350


def hal(nama="Gang Tes", **x):
    return {"id": "111", "name": nama, "access_token": HALAMAN, "tasks": ["CREATE_CONTENT"], **x}


class Tiruan:
    def __init__(self, halaman=None, izin=SEMUA_IZIN, status=None, terbit=None, alamat="https://rupload.facebook.com/video-upload/v27.0/vid-1"):
        self.halaman, self.izin, self.terbit, self.alamat, self.kirim = [hal()] if halaman is None else halaman, izin, terbit, alamat, []
        self.status = status or {"video_status": "ready", "publishing_phase": {"status": "complete"}}

    def __call__(self, r: httpx.Request) -> httpx.Response:
        assert r.url.host in ("graph.facebook.com", "graph-video.facebook.com", "rupload.facebook.com") and "token-" not in str(r.url)
        jalur, token = r.url.path.split("/", 2)[-1], r.headers["Authorization"].removeprefix("OAuth ")
        if r.method == "GET":
            if token == HALAMAN and jalur == "me/accounts":
                return httpx.Response(400, json={"error": {"message": "nonexisting field (accounts)", "code": 100}})
            isi = {"me/accounts": {"data": self.halaman}, "me/permissions": {"data": self.izin}, "me": hal(),
                   "vid-1": {"status": self.status, "permalink_url": "/reel/vid-1"}}[jalur]
            return httpx.Response(200, json=isi)
        assert token == HALAMAN
        self.kirim.append(r)
        if r.url.host == "rupload.facebook.com":
            return httpx.Response(200, json={"success": True})
        if b"upload_phase=start" in r.content:
            return httpx.Response(200, json={"video_id": "vid-1", "upload_url": self.alamat})
        if b"upload_phase=finish" in r.content or jalur == "111/feed" or jalur == "111/videos":
            if isinstance(self.terbit, Exception):
                raise self.terbit
            if self.terbit:
                return self.terbit
        return httpx.Response(200, json={"success": True} if b"upload_phase=finish" in r.content else {"id": "vid-1" if "videos" in jalur else f"pos-{len(self.kirim)}"})

    def http(self):
        return httpx.Client(transport=httpx.MockTransport(self))


def tugas(status=Status.terjadwal, fmt=Format.reels_broll, **x):
    return SimpleNamespace(**{"id": "T01-01", "status": status, "format": fmt, "tanggal_tayang": "2027-01-05", "jam_tayang": "19:00",
                              "ig_media_id": "", "catatan": "", **x})


@pytest.fixture
def proyek(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "akun.yaml").write_text("akun_unggah:\n  facebook: Gang Tes\n  instagram: gangtes.id\njalur_unggah: {facebook: langsung, instagram: langsung}\n", encoding="utf-8")
    d = tmp_path / "data" / "tasks" / "T01-01"
    d.mkdir(parents=True)
    (d / "caption.json").write_text(json.dumps({"caption": "Hook.\n\nIsi.", "hashtags": ["#gang"]}), encoding="utf-8")
    v = tmp_path / "racik" / "output" / "T01-01"
    v.mkdir(parents=True)
    (v / "reel.mp4").write_bytes(b"video-satu")
    return tmp_path


def kirim(root, t=None, tiru=None, detik=20, env=ENV, **x):
    tiru = tiru or Tiruan()
    ciri = {"codec": "h264", "audio": "aac", "detik": detik, "fps": 30, "mb": 5, "lebar": 1080}
    return facebook.unggah(t or tugas(), root, env=env, http=tiru.http(), probe=lambda p: ciri, tunggu=lambda s: None, **x), tiru


def test_reels_langsung_ke_halaman_terdaftar_sekali_saja(proyek):
    h, tiru = kirim(proyek)
    assert (h["status"], h["url"], h["jenis"]) == ("sent", "https://www.facebook.com/reel/vid-1", "reels")
    mulai, berkas, selesai = tiru.kirim
    assert berkas.content == b"video-satu" and berkas.headers["file_size"] == "10" and berkas.headers["offset"] == "0"
    isi = {k: v[0] for k, v in parse_qs(selesai.content.decode()).items()}
    assert isi == {"upload_phase": "finish", "video_id": "vid-1", "video_state": "PUBLISHED", "description": "Hook.\n\nIsi.\n\n#gang"}
    with pytest.raises(facebook.FacebookGagal, match="sudah dikirim"):
        kirim(proyek)
    assert "token-" not in "".join(f.read_text(encoding="utf-8") for f in (proyek / "data").rglob("*.json"))


def test_video_panjang_story_dan_foto(proyek):
    h, tiru = kirim(proyek, detik=150)
    assert h["jenis"] == "video" and [r.url.host for r in tiru.kirim] == ["graph-video.facebook.com"] and b"video-satu" in tiru.kirim[0].content
    (proyek / "data" / "tasks" / "T01-01" / "facebook.json").unlink()
    _, tiru = kirim(proyek, tugas(fmt=Format.story))
    assert all(r.url.path.endswith("/video_stories") for r in (tiru.kirim[0], tiru.kirim[2]))
    with pytest.raises(gatotkaca.UnggahGagal, match="durasi"):
        kirim(proyek, tugas(fmt=Format.story), detik=61)
    for i in (1, 2):
        (proyek / "racik" / "output" / "T01-01" / f"gambar_0{i}.jpg").write_bytes(JPEG + bytes([i]))
    _, tiru = kirim(proyek, tugas(fmt=Format.carousel))
    assert [r.url.path.rsplit("/", 1)[1] for r in tiru.kirim] == ["photos", "photos", "feed"] and b'name="published"' in tiru.kirim[0].content
    isi = parse_qs(tiru.kirim[2].content.decode())
    assert isi["attached_media[0]"] == ['{"media_fbid": "pos-1"}'] and isi["attached_media[1]"] == ['{"media_fbid": "pos-2"}']


@pytest.mark.parametrize("halaman, izin, pesan", [
    ([hal("Halaman Lain")], SEMUA_IZIN, "tidak dipegang"), ([], SEMUA_IZIN, "tidak memegang Halaman"),
    ([hal(), hal(id="222")], SEMUA_IZIN, "Ada 2 Halaman"), ([hal()], SEMUA_IZIN[:2], "pages_manage_posts"),
    ([hal(tasks=["ANALYZE"])], SEMUA_IZIN, "tidak boleh membuat konten")])
def test_halaman_lain_atau_izin_kurang_ditolak(proyek, halaman, izin, pesan):
    tiru = Tiruan(halaman, izin)
    with pytest.raises(facebook.FacebookGagal, match=pesan):
        kirim(proyek, tiru=tiru)
    assert not tiru.kirim


def test_ditolak_sebelum_mengirim(proyek):
    for t, x, pesan in ((tugas(status=Status.siap_disetujui), {}, "sudah disetujui"), (None, {"konfirmasi": lambda s: False}, "Dibatalkan"),
                        (None, {"env": {}}, "belum ada")):
        tiru = Tiruan()
        with pytest.raises(facebook.FacebookGagal, match=pesan):
            kirim(proyek, t, tiru, **x)
        assert not tiru.kirim
    jahat = Tiruan(alamat="https://rupload.facebook.com.jahat.example/x")
    with pytest.raises(facebook.FacebookGagal, match="alamat unggah"):
        kirim(proyek, tiru=jahat)
    assert len(jahat.kirim) == 1                                         # token tidak pergi ke alamat itu
    (proyek / "config" / "akun.yaml").write_text("akun_unggah: {facebook: ''}\njalur_unggah: {facebook: langsung}\n", encoding="utf-8")
    with pytest.raises(facebook.FacebookGagal, match="belum didaftarkan"):
        kirim(proyek)


def test_token_halaman_dipakai_langsung(proyek):
    assert kirim(proyek, env={"AccessToken_FP_FB": HALAMAN})[0]["status"] == "sent"


@pytest.mark.parametrize("terbit", [httpx.ReadTimeout("putus"), httpx.Response(500, json={"error": {"message": "x", "code": 1}})])
def test_hasil_terbit_yang_tidak_diketahui_tidak_diulang(proyek, terbit):
    with pytest.raises(facebook.HasilTakPasti):
        kirim(proyek, tiru=Tiruan(terbit=terbit))
    with pytest.raises(facebook.FacebookGagal, match="sudah dikirim"):
        kirim(proyek)
    assert otomatis(proyek, 60) is None


def test_penolakan_meta_boleh_dicoba_lagi_dan_token_tidak_bocor(proyek):
    with pytest.raises(facebook.FacebookGagal) as e:
        kirim(proyek, tiru=Tiruan(terbit=httpx.Response(400, json={"error": {"message": f"salah {HALAMAN}", "code": 100}})))
    assert HALAMAN not in str(e.value)
    rusak = {"video_status": "error", "processing_phase": {"status": "error", "error": {"message": "Resolution too low"}}}
    with pytest.raises(facebook.FacebookGagal, match="Resolution too low"):
        kirim(proyek, tiru=Tiruan(status=rusak))
    assert kirim(proyek)[0]["status"] == "sent"


def otomatis(root, lewat, t=None, env=ENV, jalan=None):
    return facebook.otomatis(root, env=env, kini=datetime(2027, 1, 5, 19).timestamp() + lewat, board=SimpleNamespace(list=lambda: [t or tugas()]),
                             jalankan=lambda *a: (jalan if jalan is not None else []).append(a[2:]))


def test_otomatis_saat_jam_tayang_dan_menyusul_paling_lama_sehari(proyek):
    jalan = []
    assert otomatis(proyek, -60) is None and otomatis(proyek, 25 * 3600) is None
    assert otomatis(proyek, 60, env={}) is None and otomatis(proyek, 60, env={**ENV, "FACEBOOK_OTOMATIS": "0"}) is None
    assert otomatis(proyek, 60, tugas(status=Status.dibatalkan)) is None
    assert otomatis(proyek, 23 * 3600, jalan=jalan) == ("T01-01", "facebook") and jalan == [("facebook-unggah", "T01-01", "--ya")]
    assert otomatis(proyek, 23 * 3600 + 60) is None


def test_token_mati_dijelaskan_dan_token_baru_langsung_diperiksa(proyek):
    mati = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(400, json={"error": {"message": "expired", "code": 190}})))
    d = facebook.segarkan(proyek, env=ENV, http=mati, kini=1000)
    assert not d["kanal"]["tersambung"] and "kedaluwarsa" in d["kanal"]["masalah"]
    (proyek / ".env").write_text("AccessToken_FP_FB=baru\n", encoding="utf-8")
    assert panggung.tersambung(proyek) == []
    d = facebook.segarkan(proyek, env={"AccessToken_FP_FB": "token-baru"}, http=Tiruan().http(), kini=1001)
    assert d["kanal"]["siap"] and panggung.tersambung(proyek) == ["Facebook"] and panggung.belum_didaftarkan(proyek) == []
    kirim(proyek)
    assert panggung._unggahan(tugas(), proyek, ["Facebook"])[-1] == {"platform": "Facebook", "terunggah": True, "privat": False,
                                                                    "url": "https://www.facebook.com/reel/vid-1"}


def test_status_instagram_dari_meta(proyek, monkeypatch):
    monkeypatch.setattr(gatotkaca.shutil, "which", lambda n: n)
    env = {"IG_USER_ID": "9", "IG_ACCESS_TOKEN": "token-ig-tes"}
    izin = [{"permission": p, "status": "granted"} for p in gatotkaca.IZIN_DIBUTUHKAN]
    jawab = lambda nama: httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"data": izin} if r.url.path.endswith("permissions") else {"username": nama})))
    assert panggung.instagram(proyek) is None                            # belum pernah diperiksa: jangan menebak
    meta_web.segarkan_instagram(proyek, env, jawab("gangtes.id"), kini=1000)
    assert panggung.instagram(proyek) == {"tersambung": True, "siap": True, "masalah": "", "akun": "@gangtes.id"}
    meta_web.segarkan_instagram(proyek, env, jawab("akunlain"), kini=9000)
    assert panggung.instagram(proyek)["siap"] is False and "bukan akun terdaftar" in panggung.instagram(proyek)["masalah"]
    assert "token-ig-tes" not in (proyek / "data" / "logs" / "instagram_kanal.json").read_text(encoding="utf-8")


def test_env_terbaru_menang_atas_lingkungan_proses(tmp_path, monkeypatch):
    monkeypatch.setenv("AccessToken_FP_FB", "lama")
    (tmp_path / ".env").write_text("AccessToken_FP_FB=baru\nKOSONG=\n", encoding="utf-8")
    assert kiriman.env_segar(tmp_path)["AccessToken_FP_FB"] == "baru"


# ---------------------------------------------------------------- tukar_token_fb
BAHAN = {"FB_APP_ID": "42", "FB_APP_SECRET": "secret-app-tes", "FB_USER_TOKEN": "token-pendek-tes"}
RAHASIA = ("secret-app-tes", "token-pendek-tes", "token-panjang-tes", HALAMAN)
SAH = {"is_valid": True, "type": "PAGE", "profile_id": "111", "app_id": "42", "expires_at": 0, "scopes": list(facebook.IZIN),
       "data_access_expires_at": 1800000000}


def tukar(root, cek=SAH, halaman=None, env=BAHAN, tukar_jawab=None):
    def jawab(r):
        jalur, izin = r.url.path.split("/", 2)[-1], r.headers["Authorization"]
        assert r.url.host == "graph.facebook.com" and jalur in ("oauth/access_token", "me/accounts", "me/permissions", "debug_token")
        if jalur == "oauth/access_token":
            isi = {k: v[0] for k, v in parse_qs(r.content.decode()).items()}
            assert r.url.query == b"" and isi == {"grant_type": "fb_exchange_token", "client_id": "42", "client_secret": "secret-app-tes",
                                                  "fb_exchange_token": "token-pendek-tes"}
            return tukar_jawab or httpx.Response(200, json={"access_token": "token-panjang-tes"})
        if jalur == "debug_token":
            assert izin == "OAuth 42|secret-app-tes" and r.url.params["input_token"] == HALAMAN
            return httpx.Response(200, json={"data": cek})
        assert izin == "OAuth token-panjang-tes"
        return httpx.Response(200, json={"data": SEMUA_IZIN if jalur == "me/permissions" else halaman or [hal("Lain", id="222", access_token="x"), hal()]})

    return facebook.tukar_token(root, env=env, http=httpx.Client(transport=httpx.MockTransport(jawab)))


@pytest.fixture
def siap_tukar(proyek):
    (proyek / "config" / "akun.yaml").write_text('akun_unggah: {facebook: "111"}\njalur_unggah: {facebook: langsung}\n', encoding="utf-8")
    (proyek / ".env").write_bytes(b"LAIN=1\r\nAccessToken_FP_FB=lama\r\nFB_USER_TOKEN=token-pendek-tes\r\nFB_APP_ID=42\r\n")
    return proyek


def test_tukar_token_menyimpan_token_halaman_dan_mengosongkan_token_pengguna(siap_tukar):
    h = tukar(siap_tukar)
    assert h == {"nama": "Gang Tes", "id": "111", "akses_data_sampai": 1800000000}
    assert (siap_tukar / ".env").read_bytes() == f"LAIN=1\r\nAccessToken_FP_FB={HALAMAN}\r\nFB_USER_TOKEN=\r\nFB_APP_ID=42\r\n".encode()


@pytest.mark.parametrize("x, pesan", [
    ({"cek": {**SAH, "expires_at": 1800000000}}, "masa berlaku"), ({"cek": {k: v for k, v in SAH.items() if k != "expires_at"}}, "masa berlaku"),
    ({"cek": {**SAH, "is_valid": False}}, "tidak sah"), ({"cek": {**SAH, "type": "USER"}}, "bukan token Halaman"),
    ({"cek": {**SAH, "profile_id": "222"}}, "bukan token Halaman"), ({"cek": {**SAH, "app_id": "7"}}, "FB_APP_ID"),
    ({"cek": {**SAH, "scopes": ["pages_show_list"]}}, "pages_manage_posts"), ({"halaman": [hal(id="222")]}, "tidak dipegang"),
    ({"env": {**BAHAN, "FB_APP_SECRET": ""}}, "FB_APP_SECRET"),
    ({"tukar_jawab": httpx.Response(400, json={"error": {"code": 190, "message": "expired token-pendek-tes"}})}, "kedaluwarsa"),
    ({"tukar_jawab": httpx.Response(400, json={"error": {"code": 1, "message": "salah secret-app-tes token-pendek-tes"}})}, "Meta menolak")])
def test_tukar_token_yang_tidak_cocok_tidak_mengubah_env(siap_tukar, x, pesan):
    lama = (siap_tukar / ".env").read_bytes()
    with pytest.raises(facebook.FacebookGagal, match=pesan) as e:
        tukar(siap_tukar, **x)
    assert (siap_tukar / ".env").read_bytes() == lama and not any(r in str(e.value) for r in RAHASIA)
