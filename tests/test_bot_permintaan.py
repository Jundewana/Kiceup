"""Permintaan baru dari chat: draf, tombol Buat, pilihan pembuka, dan bot Telegram menerima foto. Tanpa jaringan dan model."""

import json
import shutil
import subprocess

import pytest
from test_telegram import ADMIN, Fake, cb, env, msg  # noqa: F401

from dalang import asal, bot_permintaan as bp, permintaan, telegram_bot as tb
from dalang.board import Board
from dalang.schemas import Status

ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="butuh ffmpeg")


def foto(tmp_path, nama="a.jpg"):
    p = tmp_path / nama
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=64x80", "-frames:v", "1", str(p)], check=True)
    return p


def papan(tmp_path):
    return Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")


def token(balasan, aksi):
    return next(d for _, d, _ in balasan.tombol if d.endswith(f":{aksi}"))


def test_teks_saja_ditanya_dulu_lalu_dibuat(tmp_path):
    state, jalan = {}, []
    b = bp.teks(tmp_path, "/buat skit Ujang nyuci untuk liburan", state)
    assert "Tentang: skit" in b.teks and papan(tmp_path).list() == []          # belum ada yang dibuat
    hasil = bp.pilih(tmp_path, token(b, "y"), state, "telegram", pekerja_cepat=jalan.append)
    t = papan(tmp_path).list()[0]
    assert t.status == Status.disetujui and t.id in hasil.teks and jalan == [tmp_path]
    assert asal.baca(tmp_path)[t.id] == "telegram" and "draf_bahan" not in state
    assert "tidak berlaku" in bp.pilih(tmp_path, token(b, "y"), state).teks      # tombol lama tidak membuat dua kali
    assert len(papan(tmp_path).list()) == 1


def test_buat_kosong_lalu_pesan_berikutnya_jadi_isinya(tmp_path):
    state = {}
    assert "Mau buat apa" in bp.teks(tmp_path, "/buat", state).teks
    assert bp.teks(tmp_path, "status", state) is None                            # perintah tetap perintah
    assert "Tentang: skit" in bp.teks(tmp_path, "skit Ujang nyuci", state).teks


@pytest.mark.parametrize("isi", ["reels", "buatkan video dong", "video kayak gini https://youtu.be/abc12345678"])
def test_tanpa_topik_ditanya_dulu(tmp_path, isi):
    state = {}
    b = bp.teks(tmp_path, f"/buat {isi}", state)
    assert "Tentang apa" in b.teks and len(b.tombol) == 1                         # hanya Batal
    b = bp.teks(tmp_path, "skit Ujang nyuci", state)
    assert "Tentang: skit" in b.teks and state["draf_bahan"]["teks"] == f"{isi} skit Ujang nyuci"


def test_bantuan_muat_di_satu_pesan_discord():
    from dalang import perintah

    assert len(perintah.BANTUAN) < 1900
    assert all(f"{nama}" in perintah.BANTUAN for nama, _ in perintah.MENU if nama != "bantuan")


def test_pilar_tak_jelas_ditanyakan_lewat_tombol(tmp_path):
    state = {}
    b = bp.teks(tmp_path, "/buat ucapan selamat tahun baru", state)
    assert "seri yang mana" in b.teks and not any(d.endswith(":y") for _, d, _ in b.tombol)
    b = bp.pilih(tmp_path, token(b, "fakta"), state)
    assert "Tentang: fakta" in b.teks and token(b, "y")
    assert "tidak dibuat" in bp.pilih(tmp_path, token(b, "n"), state).teks
    assert bp.teks(tmp_path, "status", state) is None                            # perintah biasa tidak dirampas


@ffmpeg
def test_foto_dikumpulkan_dan_kurang_dari_tiga_tidak_bisa_jadi_video(tmp_path):
    state = {}
    bp.terima(tmp_path, state, foto(tmp_path), "IMG.png", "")
    assert "tulis maunya apa" in bp.ringkas(tmp_path, state).teks
    b = bp.teks(tmp_path, "video skit Ujang nyuci", state)
    assert "minimal 3 foto" in b.teks and not any(d.endswith(":y") for _, d, _ in b.tombol)
    bp.terima(tmp_path, state, foto(tmp_path), "b.jpg")
    bp.terima(tmp_path, state, foto(tmp_path), "c.jpg")
    b = bp.ringkas(tmp_path, state)
    assert "3 foto" in b.teks and token(b, "y") and token(b, "h")


@ffmpeg
def test_foto_apa_adanya_masuk_ke_folder_konten(tmp_path):
    state = {}
    bp.terima(tmp_path, state, foto(tmp_path), "a.jpg", "foto motor skit ini apa adanya")
    b = bp.ringkas(tmp_path, state)
    bp.pilih(tmp_path, token(b, "y"), state, "discord", pekerja_cepat=lambda r: None)
    t = papan(tmp_path).list()[0]
    assert t.format.value == "poster" and t.status == Status.disetujui
    assert [p.name for p in (tmp_path / "footage" / "masuk" / t.id).iterdir()] == ["foto_1.jpg"]


def test_berkas_selain_foto_video_ditolak(tmp_path):
    state = {}
    (tmp_path / "x.exe").write_bytes(b"MZ")
    bp.terima(tmp_path, state, tmp_path / "x.exe", "x.exe", "skit galon")
    assert "hanya foto atau video" in bp.ringkas(tmp_path, state).teks and not (tmp_path / "x.exe").exists()


def test_pembuka_dikirim_sebagai_tombol(tmp_path, monkeypatch):
    state = {}
    b = bp.teks(tmp_path, "/buat video skit Ujang", state)
    bp.pilih(tmp_path, token(b, "h"), state, "telegram", pekerja_cepat=lambda r: None)
    t = papan(tmp_path).list()[0]
    d = permintaan.baca(t.id, tmp_path)
    permintaan._simpan(t.id, {**d, "hook_opsi": ["Satu", "Dua"]}, tmp_path)
    assert bp.pembuka_menunggu(tmp_path, {}, "discord", ["telegram", "discord"]) == []     # hasil kembali ke peminta
    [(kunci, balasan)] = bp.pembuka_menunggu(tmp_path, {}, "telegram", ["telegram"])
    assert kunci == f"hook:{t.id}" and [d for _, d, _ in balasan.tombol] == [f"b:{t.id}:k0", f"b:{t.id}:k1"]
    assert bp.pembuka_menunggu(tmp_path, {kunci: "1"}) == []
    monkeypatch.setattr(permintaan, "pilih_hook", lambda i, n, r: ["Satu", "Dua"][n])
    assert "Dua" in bp.pilih(tmp_path, f"b:{t.id}:k1", state).teks


@ffmpeg
def test_telegram_menerima_foto_dan_membalas_sekali_per_album(env, monkeypatch):  # noqa: F811
    tg, root = env[1], env[5]
    monkeypatch.setattr(tg, "unduh", lambda file_id, tujuan: shutil.copy(foto(root, f"{file_id}.jpg"), tujuan))
    sumber = [{"update_id": i, "message": {"chat": {"id": int(ADMIN)}, "photo": [{"file_id": f"f{i}", "file_size": 10}],
                                           **({"caption": "video skit Ujang nyuci"} if i == 1 else {})}} for i in (1, 2, 3)]
    monkeypatch.setattr(tg, "updates", lambda offset, timeout: sumber)
    kirim = []
    monkeypatch.setattr(tg, "send", lambda text, **kw: kirim.append((text, kw)) or {"ok": True})
    tb.poll_once(tg, root, root / "data" / "bot" / "telegram.json")
    assert len(kirim) == 1 and "3 foto" in kirim[0][0]
    assert tb.load_state(root / "data" / "bot" / "telegram.json")["draf_bahan"]["teks"] == "video skit Ujang nyuci"


def test_telegram_foto_dari_chat_lain_ditolak(env, monkeypatch):  # noqa: F811
    tg, root = env[1], env[5]
    monkeypatch.setattr(tg, "unduh", lambda *a: pytest.fail("tidak boleh mengunduh"))
    state = tb.load_state(root / "s.json")
    up = {"update_id": 1, "message": {"chat": {"id": 999}, "photo": [{"file_id": "x"}]}}
    assert "ditolak" in tb.handle_update(up, root, tg, state) and "draf_bahan" not in state
