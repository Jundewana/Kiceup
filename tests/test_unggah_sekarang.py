"""Tombol Unggah sekarang: hanya konten jadi, hanya akun terdaftar, tidak dua kali, dan benar-benar dijemput penjaga unggahan."""
import time

import pytest
from fastapi.testclient import TestClient

from dalang import buffer, kiriman, unggah_sekarang
from dalang.board import Board
from dalang.panggung import server
from dalang.schemas import Status, Task

ENV = {"BUFFER_API_KEY": "kunci-uji"}
KEPALA = {"X-Panggung": "1", "Origin": "http://localhost:8766", "Host": "localhost:8766"}
KINI = time.mktime((2027, 1, 6, 9, 30, 20, 0, 0, -1))          # Rabu, seminggu sebelum jadwalnya


def papan(root):
    return Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")


def siapkan(root, status, akun="tiktok: gangsakedap", tanggal="2027-01-12", video=True):
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "config" / "akun_saya.yaml").write_text("akun_unggah:\n" + (f"  {akun}\n" if akun else "  tiktok: ''\n"), encoding="utf-8")
    papan(root).add(Task(id="T02-01", minggu="2027-W02", pilar="skit", format="reels_broll", judul_kerja="uji", tanggal_tayang=tanggal,
                         jam_tayang="19:00", status=status))
    if video:
        f = root / "racik" / "output" / "T02-01" / "reel.mp4"
        f.parent.mkdir(parents=True)
        f.write_bytes(b"video")


def test_periksa_menyebut_akun_dan_tidak_menulis(tmp_path):
    siapkan(tmp_path, Status.siap_disetujui)
    r = unggah_sekarang.periksa("T02-01", tmp_path, env=ENV, kini=KINI)
    assert r["tujuan"] == [{"platform": "TikTok", "akun": "gangsakedap"}] and r["sekaligus_setuju"]
    t = papan(tmp_path).get("T02-01")
    assert (t.status, t.tanggal_tayang) == (Status.siap_disetujui, "2027-01-12")


@pytest.mark.parametrize("status", [Status.siap_disetujui, Status.terjadwal])
def test_dijemput_penjaga_sekali_saja(tmp_path, status):
    siapkan(tmp_path, status)
    perintah = []
    kirim = lambda kini: buffer.otomatis(tmp_path, env=ENV, kini=kini, board=papan(tmp_path), jalankan=lambda r, log, *a: perintah.append(a))
    assert kirim(KINI) is None                                  # jadwalnya belum tiba
    unggah_sekarang.jalankan("T02-01", "Panggung", tmp_path, env=ENV, kini=KINI)
    t = papan(tmp_path).get("T02-01")
    assert (t.status, t.tanggal_tayang, t.jam_tayang) == (Status.terjadwal, "2027-01-06", "09:30")
    assert kirim(KINI + 5) == ("T02-01", "tiktok") and kirim(KINI + 40) is None
    assert perintah == [("buffer-unggah", "T02-01", "tiktok", "--ya")]
    with pytest.raises(unggah_sekarang.KontenGagal, match="sudah masuk giliran"):      # ditekan dua kali
        unggah_sekarang.jalankan("T02-01", "Panggung", tmp_path, env=ENV, kini=KINI + 60)


@pytest.mark.parametrize("status", [Status.direncanakan, Status.disetujui, Status.dirender, Status.revisi_edit, Status.tayang, Status.dibatalkan])
def test_yang_belum_lolos_atau_sudah_tayang_ditolak(tmp_path, status):
    siapkan(tmp_path, status)
    with pytest.raises(unggah_sekarang.KontenGagal):
        unggah_sekarang.jalankan("T02-01", "Panggung", tmp_path, env=ENV, kini=KINI)
    assert papan(tmp_path).get("T02-01").status == status


@pytest.mark.parametrize("isi, env, pesan", [({"akun": ""}, ENV, "Belum ada akun"), ({}, {}, "belum tersambung"),
                                             ({}, {**ENV, "BUFFER_OTOMATIS": "0"}, "dimatikan"), ({"video": False}, ENV, "tidak ditemukan")])
def test_tanpa_akun_kunci_atau_berkas_ditolak(tmp_path, isi, env, pesan):
    siapkan(tmp_path, Status.siap_disetujui, **isi)
    with pytest.raises(unggah_sekarang.KontenGagal, match=pesan):
        unggah_sekarang.jalankan("T02-01", "Panggung", tmp_path, env=env, kini=KINI)
    assert papan(tmp_path).get("T02-01").status == Status.siap_disetujui


def test_konten_bersound_tren_tidak_dikirim(tmp_path, monkeypatch):
    siapkan(tmp_path, Status.terjadwal)
    monkeypatch.setattr(unggah_sekarang.audio_tren, "dipakai", lambda *_: True)
    with pytest.raises(unggah_sekarang.KontenGagal, match="sound tren"):
        unggah_sekarang.periksa("T02-01", tmp_path, env=ENV, kini=KINI)


def test_endpoint_dua_langkah(tmp_path, monkeypatch):
    siapkan(tmp_path, Status.siap_disetujui, tanggal="2099-01-12")
    monkeypatch.setattr(kiriman, "env_segar", lambda root: ENV)
    c = TestClient(server.create_app(root=tmp_path, otomatis=True), base_url="http://localhost:8766")   # tanpa `with`: penjaga tidak menyala
    kirim = lambda **isi: c.post("/api/unggah-sekarang", json={"id": "T02-01", **isi}, headers=KEPALA)
    assert c.post("/api/unggah-sekarang", json={"id": "T02-01", "yakin": True}).status_code == 403
    assert kirim().json()["tujuan"][0]["akun"] == "gangsakedap" and papan(tmp_path).get("T02-01").status == Status.siap_disetujui
    assert kirim(yakin=True).status_code == 200 and papan(tmp_path).get("T02-01").status == Status.terjadwal
    assert kirim(yakin=True).status_code == 409
