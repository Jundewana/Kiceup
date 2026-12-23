"""Endpoint hapus/pulihkan Panggung: pratinjau tanpa mengubah, hapus hanya dengan yakin=true dan header Panggung."""
from fastapi.testclient import TestClient

from dalang.board import Board
from dalang.panggung import server
from dalang.schemas import Task

KEPALA = {"X-Panggung": "1", "Origin": "http://localhost:8766", "Host": "localhost:8766"}


def klien(tmp_path):
    Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log").add(Task(
        id="T02-01", minggu="2027-W02", pilar="skit", format="reels_broll", judul_kerja="uji", tanggal_tayang="2027-01-11",
        jam_tayang="12:00", status="Disetujui"))
    return TestClient(server.create_app(root=tmp_path), base_url="http://localhost:8766")


def ids(tmp_path):
    return [t.id for t in Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log").list()]


def test_pratinjau_lalu_hapus_lalu_pulihkan(tmp_path):
    c = klien(tmp_path)
    r = c.post("/api/hapus", json={"sasaran": "T02-01"}, headers=KEPALA)
    assert r.status_code == 200 and r.json()["konten"][0]["id"] == "T02-01" and ids(tmp_path) == ["T02-01"]
    r = c.post("/api/hapus", json={"sasaran": "T02-01", "yakin": True}, headers=KEPALA)
    assert r.status_code == 200 and ids(tmp_path) == []
    arsip = c.get("/api/arsip").json()["arsip"]
    assert arsip[0]["konten"] == ["T02-01"]
    assert c.post("/api/pulihkan", json={"nama": arsip[0]["nama"]}, headers=KEPALA).status_code == 200
    assert ids(tmp_path) == ["T02-01"]


def test_tanpa_header_panggung_atau_dari_situs_lain_ditolak(tmp_path):
    c = klien(tmp_path)
    for kepala in ({}, {**KEPALA, "Origin": "http://jahat.example"}):
        assert c.post("/api/hapus", json={"sasaran": "T02-01", "yakin": True}, headers=kepala).status_code == 403
    assert ids(tmp_path) == ["T02-01"]


def test_hapus_selamanya_lewat_panggung(tmp_path):
    c = klien(tmp_path)
    nama = c.post("/api/hapus", json={"sasaran": "T02-01", "yakin": True}, headers=KEPALA).json()["arsip"]
    assert c.post("/api/musnahkan", json={"nama": nama, "ketik": "ya"}, headers=KEPALA).status_code == 409
    assert c.post("/api/musnahkan", json={"nama": nama, "ketik": "T02-01"}).status_code == 403          # tanpa header Panggung
    assert c.post("/api/musnahkan", json={"nama": nama, "ketik": "T02-01"}, headers=KEPALA).status_code == 200
    assert c.get("/api/arsip").json()["arsip"] == []


def test_buat_dan_ubah_konten_lewat_panggung(tmp_path):
    c = klien(tmp_path)
    baru = {"minggu": "2027-W02", "pilar": "skit", "format": "poster", "tanggal": "2027-01-13", "jam": "10:00", "judul": "Lihat langit dulu"}
    assert c.post("/api/konten-baru", json=baru).status_code == 403
    assert c.post("/api/konten-baru", json={**baru, "tanggal": "2027-02-01"}, headers=KEPALA).status_code == 409
    assert c.post("/api/konten-baru", json=baru, headers=KEPALA).json()["id"] == "T02-02"
    isi = {"id": "T02-02", "perubahan": {"jam": "19:00"}}
    assert c.post("/api/konten-ubah", json=isi, headers=KEPALA).json()["status_baru"] == "Direncanakan"
    jam = lambda: Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log").get("T02-02").jam_tayang
    assert jam() == "10:00"                                                     # pratinjau tidak menulis
    assert c.post("/api/konten-ubah", json={**isi, "yakin": True}, headers=KEPALA).status_code == 200 and jam() == "19:00"


def test_yakin_harus_benar_benar_true(tmp_path):
    c = klien(tmp_path)
    c.post("/api/hapus", json={"sasaran": "T02-01", "yakin": "true"}, headers=KEPALA)
    assert ids(tmp_path) == ["T02-01"]
