"""main.py: pintu utama proyek (pilih Python, teruskan perintah, jalankan Panggung, periksa lingkungan)."""

import os

import pytest

import main


@pytest.fixture
def rekam(monkeypatch):
    """Tangkap perintah yang akan dijalankan alih-alih menjalankannya."""
    dipanggil, dibuka = [], []
    monkeypatch.setattr(main, "jalankan", lambda perintah, cwd=main.ROOT: dipanggil.append((perintah, cwd)) or 0)
    monkeypatch.setattr(main, "jalankan_server", lambda perintah, url, buka: dipanggil.append((perintah, url, buka)) or 0)
    monkeypatch.setattr(main, "buka_browser", dibuka.append)
    monkeypatch.setattr(main, "panggung_hidup", lambda url: False)
    monkeypatch.setattr(main, "mulai_bot", lambda py: None)
    return dipanggil, dibuka


def test_panggung_dibuka_di_brave_bila_terpasang(tmp_path, monkeypatch):
    brave = tmp_path / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe"
    brave.parent.mkdir(parents=True)
    brave.write_bytes(b"")
    dijalankan, bawaan = [], []
    monkeypatch.setattr(main.subprocess, "Popen", lambda perintah, **k: dijalankan.append(perintah))
    monkeypatch.setattr(main.webbrowser, "open", bawaan.append)
    main.buka_browser("http://localhost:8766", {"ProgramFiles": str(tmp_path)})
    assert dijalankan == [[str(brave), "http://localhost:8766"]] and bawaan == []
    main.buka_browser("http://localhost:8766", {"ProgramFiles": str(tmp_path / "kosong")})
    assert bawaan == ["http://localhost:8766"]


def python_di(folder):
    p = folder / ".venv" / ("Scripts" if os.name == "nt" else "bin") / ("python.exe" if os.name == "nt" else "python")
    p.parent.mkdir(parents=True)
    p.write_bytes(b"")
    return p


def test_pilih_python_dari_override_lalu_venv_lokal(tmp_path):
    akar = tmp_path / "dalang_kiceup"
    akar.mkdir()
    assert main.cari_python(akar, {}) is None
    tetangga = python_di(tmp_path / "proyek lama")
    assert main.cari_python(akar, {}) is None      # folder tetangga tidak dipakai lagi
    lokal = python_di(akar)
    assert main.cari_python(akar, {}) == lokal
    assert main.cari_python(akar, {"DALANG_PYTHON": str(tetangga)}) == tetangga
    assert main.cari_python(akar, {"DALANG_PYTHON": str(tmp_path / "tidak-ada")}) == lokal


def test_tanpa_argumen_membuka_panggung(rekam):
    assert main.utama([]) == 0
    perintah, url, buka = rekam[0][0]
    assert perintah[1:] == ["-m", "dalang.cli", "panggung", "--port", "8766"]
    assert url == "http://localhost:8766" and buka is True


def test_pilihan_web_diteruskan(rekam):
    main.utama(["web", "--port", "9000", "--contoh", "--tanpa-otomatis", "--tanpa-browser"])
    perintah, url, buka = rekam[0][0]
    assert perintah[1:] == ["-m", "dalang.cli", "panggung", "--port", "9000", "--contoh", "--tanpa-otomatis"]
    assert url == "http://localhost:9000" and buka is False


def test_panggung_yang_sudah_jalan_hanya_dibuka(rekam, monkeypatch, capsys):
    monkeypatch.setattr(main, "panggung_hidup", lambda url: True)
    assert main.utama([]) == 0
    assert rekam == ([], ["http://localhost:8766"]) and "sudah jalan" in capsys.readouterr().out


@pytest.mark.parametrize("masuk, keluar", [
    (["dalang", "qa", "T49-06", "--cek"], ["-m", "dalang.cli", "qa", "T49-06", "--cek"]),
    (["dalang", "--help"], ["-m", "dalang.cli", "--help"]),
    (["racik", "stills", "T49-06"], ["-m", "racik.cli", "stills", "T49-06"]),
    (["status"], ["-m", "dalang.cli", "status"]),
    (["revisi", "T49-06"], ["-m", "dalang.cli", "revisi", "T49-06"]),
    (["telegram"], ["-m", "dalang.cli", "bot"]),
    (["bot", "--dry-run"], ["-m", "dalang.cli", "bot", "--dry-run"]),
])
def test_perintah_diteruskan_apa_adanya(rekam, masuk, keluar):
    assert main.utama(masuk) == 0
    assert rekam[0][0][0][1:] == keluar


@pytest.mark.parametrize("pilihan, jalan", [([], 1), (["--tanpa-bot"], 0), (["--contoh"], 0), (["--replay", "2026-W49"], 0)])
def test_bot_ikut_menyala_bersama_panggung_asli(rekam, monkeypatch, pilihan, jalan):
    dinyalakan = []
    monkeypatch.setattr(main, "mulai_bot", lambda py: dinyalakan.append(py))
    main.utama(["web", *pilihan])
    assert len(dinyalakan) == jalan


@pytest.mark.parametrize("terisi, jalan", [
    ({"TELEGRAM_BOT_TOKEN", "TELEGRAM_ADMIN_CHAT_ID"}, True), ({"DISCORD_BOT_TOKEN", "DISCORD_ADMIN_USER_ID"}, True),
    ({"TELEGRAM_BOT_TOKEN"}, False), (set(), False), (None, False),
])
def test_bot_hanya_dinyalakan_bila_kunci_lengkap(monkeypatch, terisi, jalan):
    dipanggil = []
    monkeypatch.setattr(main, "env_terisi", lambda *a: terisi)
    monkeypatch.setattr(main.subprocess, "Popen", lambda perintah, **kw: dipanggil.append(perintah) or "proses")
    assert (main.mulai_bot("py") == "proses") is jalan
    assert dipanggil == ([["py", "-m", "dalang.cli", "bot"]] if jalan else [])


def test_tes_menjalankan_python_dan_panggung(rekam, monkeypatch):
    monkeypatch.setattr(main.shutil, "which", lambda n: f"/bin/{n}")
    assert main.utama(["tes"]) == 0
    (py, akar), (npm, folder) = rekam[0]
    assert py[1:] == ["-m", "pytest", "tests", "-q"] and akar == main.ROOT
    assert npm[1:] == ["test"] and folder == main.FRONTEND


def test_perintah_tak_dikenal(rekam, capsys):
    assert main.utama(["entah"]) == 2
    assert "entah" in capsys.readouterr().out and rekam[0] == []


def test_bantuan_menyebut_semua_perintah(capsys):
    assert main.utama(["bantuan"]) == 0
    keluar = capsys.readouterr().out
    for nama in ("web", "periksa", "status", "revisi", "tes", "bangun-web", "bot", "--tanpa-bot", "dalang", "racik"):
        assert nama in keluar


def test_baca_env_hanya_nama_yang_terisi(tmp_path):
    (tmp_path / ".env").write_text("# komentar\nGROQ_API_KEY=rahasia-123\nGEMINI_API_KEY=\nIG_TARGET=test   # test|production\n"
                                   "TELEGRAM_BOT_TOKEN=   # isi\n", encoding="utf-8")
    assert main.env_terisi(tmp_path) == {"GROQ_API_KEY", "IG_TARGET"}
    assert main.env_terisi(tmp_path / "kosong") is None


def test_periksa_tidak_menampilkan_nilai_rahasia(tmp_path, capsys, monkeypatch):
    (tmp_path / ".env").write_text("GROQ_API_KEY=rahasia-123\nANTHROPIC_API_KEY=kunci-lain-456\n", encoding="utf-8")
    monkeypatch.setattr(main.shutil, "which", lambda n: None)
    assert main.periksa(tmp_path) == 1                       # Node, FFmpeg, dan berkas proyek tidak ada
    keluar = capsys.readouterr().out
    assert "rahasia-123" not in keluar and "kunci-lain-456" not in keluar
    assert "ANTHROPIC_API_KEY" in keluar and "GEMINI_API_KEY" in keluar and "[KURANG]" in keluar


def test_lingkungan_anak_menemukan_kedua_paket():
    env = main.lingkungan({"PYTHONPATH": "lama"})
    bagian = env["PYTHONPATH"].split(os.pathsep)
    assert bagian[:2] == [str(main.ROOT), str(main.ROOT / "racik")] and bagian[-1] == "lama" and env["PYTHONUTF8"] == "1"
