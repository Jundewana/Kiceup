"""Buffer: TikTok dan Facebook. Semua lewat transport tiruan; tidak ada yang dikirim sungguhan."""

import json
from datetime import datetime
from types import SimpleNamespace

import httpx
import pytest

from dalang import buffer
from dalang.panggung import tugas as panggung
from dalang.schemas import Format, Status

RAHASIA = "kunci-buffer-tes"
ENV = {"TIKTOK_BUFFER": RAHASIA}


def ch(service, nama, **x):
    return {"id": f"{service}-1", "name": nama, "displayName": nama, "service": service, "isDisconnected": False, "isLocked": False,
            "isQueuePaused": False, "externalLink": f"https://{service}.example/{nama}", **x}


class Tiruan:
    def __init__(self, kanal=None, buat=None, status="sent"):
        self.kanal = [ch("tiktok", "gangtes"), ch("twitter", "gangtes")] if kanal is None else kanal
        self.buat, self.status, self.posting, self.berkas = buat, status, [], []

    def __call__(self, r: httpx.Request) -> httpx.Response:
        assert r.headers["Authorization"] == f"Bearer {RAHASIA}" and r.url.host in ("api.buffer.com", "uploads.buffer.com")
        if r.url.host == "uploads.buffer.com":
            self.berkas.append(r)
            if r.method == "PATCH":
                selesai = int(r.headers["Upload-Offset"]) + len(r.content) == int(self.berkas[0].headers["Upload-Length"])
                return httpx.Response(200, json={"id": "aset-1"}) if selesai else httpx.Response(204)
            if "Content-Type" not in r.headers:
                return httpx.Response(201, headers={"Location": "/uploads/abc"})
            return httpx.Response(201, json={"id": f"aset-{len(self.berkas)}"})
        d = json.loads(r.content)
        if "createPost" in d["query"]:
            self.posting.append(d["variables"]["i"])
            if isinstance(self.buat, Exception):
                raise self.buat
            return httpx.Response(200, json={"data": {"createPost": self.buat or {"post": {"id": "pos-1", "status": "sending"}}}})
        if "account{" in d["query"]:
            return httpx.Response(200, json={"data": {"account": {"organizations": [{"id": "org-1", "name": "Tes"}]}}})
        if "channels(" in d["query"]:
            return httpx.Response(200, json={"data": {"channels": self.kanal}})
        return httpx.Response(200, json={"data": {"post": {"id": "pos-1", "status": self.status, "externalLink": "https://tiktok.example/v/1",
                                                          "error": {"message": "ditolak platform"}}}})

    def http(self):
        return httpx.Client(transport=httpx.MockTransport(self))


def tugas(status=Status.terjadwal, fmt=Format.reels_broll, **x):
    return SimpleNamespace(**{"id": "T01-01", "status": status, "format": fmt, "tanggal_tayang": "2027-01-05", "jam_tayang": "19:00",
                              "ig_media_id": "", "catatan": "", **x})


@pytest.fixture
def proyek(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "akun.yaml").write_text("akun_unggah:\n  tiktok: '@gangtes'\n  facebook: ''\n", encoding="utf-8")
    d = tmp_path / "data" / "tasks" / "T01-01"
    d.mkdir(parents=True)
    (d / "caption.json").write_text(json.dumps({"caption": "Hook.\n\nIsi.", "hashtags": ["#gang"]}), encoding="utf-8")
    v = tmp_path / "racik" / "output" / "T01-01"
    v.mkdir(parents=True)
    (v / "reel.mp4").write_bytes(b"video-satu")
    return tmp_path


def kirim(root, t=None, tiru=None, platform="tiktok", **x):
    tiru = tiru or Tiruan()
    return buffer.unggah(t or tugas(), platform, root, env=ENV, http=tiru.http(), tunggu=lambda s: None, **x), tiru


def test_terbit_ke_kanal_terdaftar_sekali_saja(proyek):
    h, tiru = kirim(proyek)
    assert (h["status"], h["url"]) == ("sent", "https://tiktok.example/v/1")
    p, = tiru.posting
    assert p["channelId"] == "tiktok-1" and p["mode"] == "shareNow" and p["metadata"] == {"tiktok": {"isAiGenerated": True}}
    assert p["assets"] == [{"video": {"id": "aset-1", "metadata": {"thumbnailOffset": 1600}}}] and p["text"] == "Hook.\n\nIsi.\n\n#gang"
    with pytest.raises(buffer.BufferGagal, match="sudah dikirim"):
        kirim(proyek)
    assert RAHASIA not in "".join(f.read_text(encoding="utf-8") for f in (proyek / "data").rglob("*.json"))


@pytest.mark.parametrize("kanal,pesan", [
    ([ch("tiktok", "oranglain")], "tidak ada di Buffer"), ([ch("twitter", "gangtes")], "tidak ada di Buffer"),
    ([ch("tiktok", "gangtes", isDisconnected=True)], "terputus"), ([ch("tiktok", "gangtes"), ch("tiktok", "gangtes")], "Ada 2 kanal")])
def test_kanal_lain_tidak_pernah_dipakai(proyek, kanal, pesan):
    tiru = Tiruan(kanal)
    with pytest.raises(buffer.BufferGagal, match=pesan):
        kirim(proyek, tiru=tiru)
    assert not tiru.berkas and not tiru.posting


def test_belum_terdaftar_atau_belum_disetujui_ditolak(proyek):
    tiru = Tiruan([ch("facebook", "Gang Tes")])
    with pytest.raises(buffer.BufferGagal, match="masih kosong"):
        kirim(proyek, tiru=tiru, platform="facebook")
    with pytest.raises(buffer.BufferGagal, match="sudah disetujui"):
        kirim(proyek, tugas(status=Status.siap_disetujui), tiru)
    with pytest.raises(buffer.BufferGagal, match="Dibatalkan"):
        kirim(proyek, tiru=(t2 := Tiruan()), konfirmasi=lambda s: False)
    assert not tiru.berkas and not t2.berkas


def test_jawaban_terbit_yang_hilang_tidak_diulang(proyek):
    with pytest.raises(buffer.HasilTakPasti):
        kirim(proyek, tiru=Tiruan(buat=httpx.ReadTimeout("putus")))
    with pytest.raises(buffer.BufferGagal, match="sudah dikirim"):
        kirim(proyek)


def test_penolakan_boleh_dicoba_lagi_dan_kunci_tidak_bocor(proyek):
    with pytest.raises(buffer.BufferGagal) as e:
        kirim(proyek, tiru=Tiruan(buat={"message": f"salah {RAHASIA}"}))
    assert RAHASIA not in str(e.value)
    with pytest.raises(buffer.BufferGagal, match="ditolak platform"):
        kirim(proyek, tiru=Tiruan(status="error"))
    assert kirim(proyek)[0]["status"] == "sent"


def test_berkas_besar_dikirim_bertahap(proyek, monkeypatch):
    monkeypatch.setattr(buffer, "SEPOTONG", 4)
    _, tiru = kirim(proyek)
    assert [r.method for r in tiru.berkas] == ["POST", "PATCH", "PATCH", "PATCH"]
    assert b"".join(r.content for r in tiru.berkas[1:]) == b"video-satu"


def test_facebook_dan_carousel(proyek):
    (proyek / "config" / "akun.yaml").write_text("akun_unggah: {facebook: 'Gang Tes'}\n", encoding="utf-8")
    for i in (1, 2):
        (proyek / "racik" / "output" / "T01-01" / f"gambar_0{i}.jpg").write_bytes(bytes([i]))
    _, tiru = kirim(proyek, tugas(fmt=Format.carousel), Tiruan([ch("facebook", "Gang Tes")]), "facebook")
    assert tiru.posting[0]["metadata"] == {"facebook": {"type": "post"}}
    assert tiru.posting[0]["assets"] == [{"image": {"id": "aset-1"}}, {"image": {"id": "aset-2"}}]


def test_otomatis_hanya_saat_jamnya_dan_akunnya_terdaftar(proyek):
    jam = datetime(2027, 1, 5, 19).timestamp()
    jalan = []
    pakai = lambda kini, t=None, env=ENV: buffer.otomatis(proyek, env=env, kini=kini, board=SimpleNamespace(list=lambda: [t or tugas()]),
                                                          jalankan=lambda *a: jalan.append(a[2:]))
    assert pakai(jam - 60) is None and pakai(jam + 25 * 3600) is None
    assert pakai(jam + 60, env={}) is None and pakai(jam + 60, env={**ENV, "BUFFER_OTOMATIS": "0"}) is None
    assert pakai(jam + 60, tugas(status=Status.dibatalkan)) is None
    assert pakai(jam + 60) == ("T01-01", "tiktok")                       # facebook belum terdaftar: tidak ikut
    assert pakai(jam + 90) is None                                      # tidak menyalakan proses kedua
    assert jalan == [("buffer-unggah", "T01-01", "tiktok", "--ya")]
    (proyek / "config" / "akun.yaml").write_text("akun_unggah: {tiktok: ''}\n", encoding="utf-8")
    assert pakai(jam + 3600) is None


def test_panggung_menampilkan_kanal_dari_pemeriksaan_terakhir(proyek):
    (proyek / ".env").write_text(f"TIKTOK_BUFFER={RAHASIA}\n", encoding="utf-8")
    assert panggung.tersambung(proyek) == []
    tiru = Tiruan([ch("tiktok", "gangtes"), ch("facebook", "Gang Tes")])
    buffer.segarkan(proyek, env=ENV, http=tiru.http(), kini=1000)
    assert panggung.tersambung(proyek) == ["TikTok", "Facebook"] and panggung.belum_didaftarkan(proyek) == ["Facebook"]
    butir = panggung._unggahan(tugas(), proyek, ["TikTok"])
    assert butir[-1] == {"platform": "TikTok", "terunggah": False, "privat": False, "url": ""}
    kirim(proyek)
    assert panggung._unggahan(tugas(), proyek, ["TikTok"])[-1]["terunggah"] is True
    assert RAHASIA not in (proyek / "data" / "logs" / "buffer_kanal.json").read_text(encoding="utf-8")
