"""Halaman Mulai: login Claude, kunci, dan pendaftaran akun. Tidak ada jaringan dan tidak ada jendela sungguhan."""

import json
import os
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from dalang import claude_teks, gatotkaca, llm, pendaftaran
from dalang.panggung import mulai_web, server

ASLI = httpx.Client
KEPALA = {"X-Panggung": "1"}
RAHASIA = "kunci-rahasia-tes-123456"


@pytest.fixture
def klien(tmp_path, monkeypatch):
    for n in (*mulai_web.KUNCI, "TIKTOK_BUFFER"):
        monkeypatch.setenv(n, "")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "akun.yaml").write_text("akun_unggah: {tiktok: ''}\n", encoding="utf-8")
    monkeypatch.setattr(claude_teks, "status", lambda *a: {"ada": True, "masuk": False, "paket": ""})
    return TestClient(server.create_app(root=tmp_path, dist=tmp_path), base_url="http://localhost"), tmp_path


def balas(status=200, isi=None):
    return lambda **k: ASLI(transport=httpx.MockTransport(lambda r: httpx.Response(status, json=isi or {})))


def test_status_claude_tanpa_data_pribadi():
    jawab = json.dumps({"loggedIn": True, "email": "rahasia@contoh.id", "orgName": "Kantor", "subscriptionType": "pro"})
    lihat = lambda keluar, cari: claude_teks.status(lambda *a, **k: SimpleNamespace(stdout=keluar, stderr="", returncode=0), cari)
    assert lihat(jawab, lambda n: "claude") == {"ada": True, "masuk": True, "paket": "pro"}
    assert lihat("rusak", lambda n: "claude") == {"ada": True, "masuk": False, "paket": ""}
    assert lihat("", lambda n: None)["ada"] is False


def test_masuk_claude_memakai_perintah_resmi_tanpa_kunci(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", RAHASIA)
    monkeypatch.setattr(claude_teks, "JENDELA_BARU", 16)
    panggil = []
    claude_teks.buka_masuk(lambda cmd, **k: panggil.append((cmd, k)), lambda n: "claude.exe")
    (cmd, k), = panggil
    assert cmd == ["claude.exe", "auth", "login"] and "ANTHROPIC_API_KEY" not in k["env"]
    with pytest.raises(claude_teks.ClaudeGagal, match="belum terpasang"):
        claude_teks.buka_masuk(None, lambda n: None)


def test_kunci_diperiksa_disimpan_dan_tidak_dikirim_balik(klien, monkeypatch):
    c, root = klien
    monkeypatch.setattr(server.httpx, "Client", balas(400))
    kirim = lambda nama, nilai: c.post("/api/mulai/kunci", json={"nama": nama, "nilai": nilai}, headers=KEPALA)
    assert kirim("GEMINI_API_KEY", RAHASIA).status_code == 422 and not (root / ".env").exists()      # ditolak Google: tidak disimpan
    monkeypatch.setattr(server.httpx, "Client", balas())
    assert kirim("GEMINI_API_KEY", RAHASIA).json() == {"tersimpan": True}
    assert f"GEMINI_API_KEY={RAHASIA}" in (root / ".env").read_text(encoding="utf-8") and os.environ["GEMINI_API_KEY"] == RAHASIA
    d = c.get("/api/mulai")
    assert d.json()["kunci"]["GEMINI_API_KEY"] is True and RAHASIA not in d.text


@pytest.mark.parametrize("nama,nilai", [("ANTHROPIC_API_KEY", RAHASIA), ("IG_TARGET", "production-aja"), ("GROQ_API_KEY", "a b c d e f g h"),
                                        ("GROQ_API_KEY", "abcdefghijk\nIG_TARGET=production"), ("GROQ_API_KEY", "")])
def test_kunci_lain_dan_isi_berbahaya_ditolak(klien, nama, nilai):
    c, root = klien
    assert c.post("/api/mulai/kunci", json={"nama": nama, "nilai": nilai}, headers=KEPALA).status_code == 422
    assert not (root / ".env").exists()


def test_semua_perubahan_butuh_halaman_lokal(klien):
    c, root = klien
    for alamat in ("mulai/claude", "mulai/kunci", "mulai/akun", "atur/minta", "atur/putuskan", "atur/urungkan", "atur/gambar", "atur/gambar/putuskan"):
        assert c.post(f"/api/{alamat}", json={}).status_code == 403
        assert c.post(f"/api/{alamat}", json={}, headers={**KEPALA, "Origin": "https://jahat.example"}).status_code == 403


def test_pilih_akun_dan_jalur(klien):
    c, root = klien
    pilih = lambda **x: c.post("/api/mulai/akun", json=x, headers=KEPALA)
    assert pilih(platform="tiktok", akun="@KantorTes", jalur="buffer").status_code == 200
    assert pilih(platform="facebook", akun="12345", jalur="langsung").status_code == 200
    assert (gatotkaca.akun_terdaftar(root, "tiktok"), gatotkaca.jalur(root, "tiktok")) == ("kantortes", "buffer")
    assert gatotkaca.jalur(root, "facebook") == "langsung"
    for salah in ({"platform": "twitter", "akun": "x", "jalur": "buffer"}, {"platform": "tiktok", "akun": "x", "jalur": "langsung"},
                  {"platform": "facebook", "akun": "Nama", "jalur": "langsung"}, {"platform": "instagram", "akun": "a\nb", "jalur": "buffer"}):
        assert pilih(**salah).status_code == 422
    assert pilih(platform="tiktok", akun="", jalur="buffer").status_code == 200 and gatotkaca.akun_terdaftar(root, "tiktok") == ""


def test_pendaftaran_rusak_tidak_ditimpa(tmp_path):
    p = tmp_path / "config" / gatotkaca.AKUN_SAYA
    p.parent.mkdir()
    p.write_text("- rusak", encoding="utf-8")
    with pytest.raises(pendaftaran.PendaftaranGagal, match="rusak"):
        pendaftaran.simpan(tmp_path, "tiktok", "a", "buffer")
    assert p.read_text(encoding="utf-8") == "- rusak"


def test_tanpa_kunci_gratis_agen_memakai_login_claude(monkeypatch):
    for n in ("KREATIF_MODEL", "DALANG_DEFAULT_MODEL", "KREATIF_FALLBACK_MODEL", "LLM_FALLBACK_MODEL"):
        monkeypatch.setenv(n, "")
    monkeypatch.setattr(llm.shutil, "which", lambda n: "claude")
    monkeypatch.setattr(llm, "kunci_gemini", lambda: [])
    assert llm.models_for("kreatif") == ["claude-cli/sonnet"]
    monkeypatch.setattr(llm, "kunci_gemini", lambda: ["ada"])
    assert llm.models_for("kreatif")[0].startswith("gemini/")


def test_susun_jadwal_seminggu_dari_panggung(tmp_path):
    from datetime import date, timedelta

    jalan = []
    c = TestClient(server.create_app(root=tmp_path, dist=tmp_path, otomatis=True, pekerja_cepat=lambda r: jalan.append(r)), base_url="http://localhost")
    r = c.post("/api/kerja", json={"jenis": "minggu", "minggu": "depan"}, headers=KEPALA)
    y, w, _ = (date.today() + timedelta(days=7)).isocalendar()
    assert r.json()["sasaran"] == f"{y}-W{w:02d}" and jalan
    assert c.post("/api/kerja", json={"jenis": "minggu", "minggu": "kapan-kapan"}, headers=KEPALA).status_code == 422
