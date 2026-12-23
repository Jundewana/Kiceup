"""Halaman Sambungan: login YouTube dari Panggung. Google ditiru; token tidak pernah sampai ke halaman."""
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from test_youtube import Tiruan

from dalang.panggung import youtube_web


def jaga(request: Request):
    if request.headers.get("x-panggung") != "1":
        raise HTTPException(403, "Header X-Panggung wajib.")


@pytest.fixture
def alat(tmp_path, monkeypatch):
    for nama in ("client_id_yt", "client_secret_yt", "YOUTUBE_REFRESH_TOKEN", "YOUTUBE_CHANNEL_ID", "YOUTUBE_PRIVASI"):
        monkeypatch.setenv(nama, "")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "akun.yaml").write_text("akun_unggah:\n  youtube: '@kanaltes'\njalur_unggah: {youtube: langsung}\n", encoding="utf-8")
    (tmp_path / ".env").write_text("client_id_yt=id-tes\nclient_secret_yt=rahasia-tes\n", encoding="utf-8")

    def buat(tiruan):
        app = FastAPI()
        youtube_web.pasang(app, tmp_path, jaga, ("localhost",), tiruan.http)
        return TestClient(app, base_url="http://localhost:8766", follow_redirects=False)

    return tmp_path, buat


H = {"X-Panggung": "1"}


def mulai(c):
    alamat = c.post("/api/youtube/masuk", headers=H, json={}).json()["alamat"]
    q = parse_qs(urlsplit(alamat).query)
    assert q["redirect_uri"] == ["http://localhost:8766/youtube/balik"] and "rahasia-tes" not in alamat
    return q["state"][0]


def test_login_disimpan_hanya_sesudah_dibenarkan(alat):
    root, buat = alat
    c = buat(Tiruan())
    assert c.get("/api/youtube").json()["tersambung"] is False
    r = c.get("/youtube/balik", params={"state": mulai(c), "code": "kode"})
    assert r.status_code == 303 and r.headers["location"] == "/#sambungan"
    s = c.get("/api/youtube")
    assert s.json()["calon"] == {"nama": "Kanal Tes", "handle": "@kanaltes"} or s.json()["calon"]["nama"] == "Kanal Tes"
    assert "refresh-baru" not in s.text and "REFRESH" not in (root / ".env").read_text(encoding="utf-8")
    assert c.post("/api/youtube/simpan", headers=H, json={"pakai": True}).json() == {"tersimpan": True}
    assert "YOUTUBE_REFRESH_TOKEN=refresh-baru" in (root / ".env").read_text(encoding="utf-8")
    s = c.get("/api/youtube").json()
    assert s["tersambung"] is True and s["nama"] == "Kanal Tes" and s["calon"] is None


def test_balik_tanpa_login_yang_dimulai_ditolak_dan_akun_di_luar_daftar_tidak_disimpan(alat):
    root, buat = alat
    c = buat(Tiruan(handle="@gangsakedap"))
    assert c.get("/youtube/balik", params={"state": "karangan", "code": "x"}).status_code == 403
    assert c.post("/api/youtube/masuk", json={}).status_code == 403
    c.get("/youtube/balik", params={"state": mulai(c), "code": "kode"})
    s = c.get("/api/youtube").json()
    assert "bukan akun terdaftar" in s["galat"] and s["calon"] is None
    assert c.post("/api/youtube/simpan", headers=H, json={"pakai": True}).status_code == 409
