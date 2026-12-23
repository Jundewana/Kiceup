"""Dalang: pintu utama proyek.

    python main.py              buka Panggung (dasbor web) di http://localhost:8766
    python main.py periksa      cek apakah komputer ini siap
    python main.py bantuan      daftar semua perintah

Hanya memakai pustaka bawaan Python, jadi bisa dijalankan dengan Python mana pun. Pekerjaan sesungguhnya diteruskan ke
Python lingkungan proyek (lihat `cari_python`) sebagai proses terpisah.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "dalang" / "panggung" / "frontend"
PORT = 8766

BANTUAN = """Dalang: orkestrator agen media sosial

Pemakaian: python main.py [perintah] [pilihan]

  web           (bawaan) Panggung, dasbor web jalur kerja agen
                  --port 8766         port lokal
                  --contoh            putar data contoh, tanpa menyentuh data asli
                  --replay 2026-W49   putar ulang satu minggu
                  --tanpa-otomatis    tombol Revisi tidak menjalankan Claude Code
                  --tanpa-browser     jangan membuka browser
                  --tanpa-bot         jangan menyalakan bot Telegram/Discord
  periksa       cek Python, Node, FFmpeg, kunci API, dan berkas yang dibutuhkan
  status        ringkasan papan tugas
  revisi <ID>   revisi otomatis satu video (Claude Code + render + QA)
  bot           bot persetujuan Telegram/Discord saja (--dry-run: tampilkan tanpa mengirim)
  tes           semua tes (Python dan Panggung)
  bangun-web    bangun ulang tampilan Panggung sesudah kodenya diubah
  dalang ...    semua perintah orkestrator   (python main.py dalang --help)
  racik ...     semua perintah editor video  (python main.py racik --help)
"""

# modul Python → dipakai untuk apa (True = wajib untuk membuka Panggung)
MODUL = {"typer": ("CLI", True), "pydantic": ("skema data", True), "yaml": ("konfigurasi", True), "dotenv": (".env", True),
         "fastapi": ("Panggung", True), "uvicorn": ("Panggung", True), "litellm": ("agen Kreatif dan QA", False),
         "edge_tts": ("suara narasi", False), "discord": ("bot Discord", False), "autoreels": ("editor video Racik", False),
         "pytest": ("tes", False)}
PROGRAM = {"node": "Node.js: render video", "npm": "Node.js: bangun Panggung", "ffmpeg": "FFmpeg: video dan audio",
           "ffprobe": "FFmpeg: pemeriksaan video", "claude": "Claude Code: tombol Revisi dan slash command"}
KUNCI = {"BUFFER_API_KEY": "unggah jalur mudah", "GEMINI_API_KEY": "suara dan naskah", "GROQ_API_KEY": "agen QA", "TELEGRAM_BOT_TOKEN": "bot Telegram",
         "TELEGRAM_ADMIN_CHAT_ID": "bot Telegram", "DISCORD_BOT_TOKEN": "bot Discord", "DISCORD_ADMIN_USER_ID": "bot Discord"}
KUNCI_BOT = (("TELEGRAM_BOT_TOKEN", "TELEGRAM_ADMIN_CHAT_ID"), ("DISCORD_BOT_TOKEN", "DISCORD_ADMIN_USER_ID"))


# ---------------------------------------------------------------- Python & proses
def cari_python(akar: Path = ROOT, env: dict | None = None) -> Path | None:
    """Python proyek: DALANG_PYTHON, lalu .venv di folder ini, lalu .venv di folder ini saja."""
    env = os.environ if env is None else env
    bagian = ("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")
    calon = [Path(env["DALANG_PYTHON"])] if env.get("DALANG_PYTHON") else []
    calon += [akar.joinpath(".venv", *bagian)]
    return next((p for p in calon if p.is_file()), None)


def lingkungan(env: dict | None = None) -> dict:
    env = dict(os.environ if env is None else env)
    jalur = [str(ROOT), str(ROOT / "racik")] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])
    return {**env, "PYTHONPATH": os.pathsep.join(jalur), "PYTHONUTF8": "1"}


def jalankan(perintah: list[str], cwd: Path = ROOT) -> int:
    try:
        return subprocess.call(perintah, cwd=cwd, env=lingkungan())
    except KeyboardInterrupt:
        return 0


def panggung_hidup(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/api/info", timeout=1) as r:
            return "mode" in json.load(r)
    except (OSError, ValueError):
        return False


def buka_browser(url: str, env: dict | None = None) -> None:
    """Brave bila terpasang (dipakai operator; browser bawaan Windows bisa lain sehingga Panggung terbuka dobel)."""
    env = os.environ if env is None else env
    for kunci in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if env.get(kunci):
            exe = Path(env[kunci]) / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe"
            if exe.is_file():
                subprocess.Popen([str(exe), url])
                return
    webbrowser.open(url)


def jalankan_server(perintah: list[str], url: str, buka: bool) -> int:
    """Jalankan server Panggung; buka browser begitu server menjawab. Ctrl+C menghentikannya."""
    proses = subprocess.Popen(perintah, cwd=ROOT, env=lingkungan())

    def tunggu_lalu_buka() -> None:
        batas = time.monotonic() + 60
        while proses.poll() is None and time.monotonic() < batas:
            if panggung_hidup(url):
                buka_browser(url)
                return
            time.sleep(0.5)

    if buka:
        threading.Thread(target=tunggu_lalu_buka, daemon=True).start()
    try:
        return proses.wait()
    except KeyboardInterrupt:
        try:
            proses.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proses.terminate()
        return 0


def mulai_bot(py: str) -> subprocess.Popen | None:
    """Nyalakan bot persetujuan di samping Panggung bila kunci Telegram atau Discord lengkap. Ctrl+C menghentikan keduanya."""
    terisi = env_terisi() or set()
    if not any(set(pasangan) <= terisi for pasangan in KUNCI_BOT):
        print("Bot Telegram/Discord tidak dinyalakan (kuncinya di .env belum lengkap).")
        return None
    return subprocess.Popen([py, "-m", "dalang.cli", "bot"], cwd=ROOT, env=lingkungan())


def hentikan(proses) -> None:
    """Beri bot waktu melepas kuncinya (ia ikut menerima Ctrl+C), baru dipaksa berhenti."""
    if proses is None or not hasattr(proses, "wait"):
        return
    try:
        proses.wait(timeout=5)
    except (subprocess.TimeoutExpired, KeyboardInterrupt):
        proses.terminate()


# ---------------------------------------------------------------- periksa
def env_terisi(akar: Path = ROOT) -> set[str] | None:
    """Nama variabel di .env yang berisi nilai. Nilainya tidak pernah dikembalikan atau ditampilkan. None = tak ada .env."""
    p = akar / ".env"
    if not p.is_file():
        return None
    terisi = set()
    for baris in p.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        nama, sama, nilai = baris.partition("=")
        if sama and not nama.lstrip().startswith("#") and nilai.split(" #")[0].strip() and not nilai.strip().startswith("#"):
            terisi.add(nama.strip())
    return terisi


def _modul_ada(python: str) -> dict[str, bool]:
    kode = f"import importlib.util as u, json; print(json.dumps({{m: u.find_spec(m) is not None for m in {list(MODUL)!r}}}))"
    try:
        r = subprocess.run([python, "-c", kode], capture_output=True, text=True, env=lingkungan(), timeout=60, cwd=ROOT)
        return json.loads(r.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def periksa(akar: Path = ROOT) -> int:
    """Cetak kesiapan komputer. Kode keluar 1 bila ada yang wajib tetapi kurang."""
    kurang_wajib = 0

    def baris(ada: bool, nama: str, guna: str, wajib: bool = False) -> None:
        nonlocal kurang_wajib
        kurang_wajib += (not ada) and wajib
        tanda = "[OK]    " if ada else "[KURANG]" if wajib else "[opsi]  "
        print(f"  {tanda} {nama:<26} {guna}")

    python = str(cari_python(akar) or sys.executable)
    print(f"Python proyek: {python}")
    modul = _modul_ada(python)
    for nama, (guna, wajib) in MODUL.items():
        baris(modul.get(nama, False), nama, guna, wajib)

    print("\nProgram")
    for nama, guna in PROGRAM.items():
        baris(shutil.which(nama) is not None, nama, guna, wajib=nama in ("node", "ffmpeg", "ffprobe"))

    print("\nBerkas proyek")
    baris((akar / "config" / "akun.yaml").is_file(), "config/akun.yaml", "fakta brand", True)
    baris((akar / "dalang" / "panggung" / "frontend" / "dist" / "index.html").is_file(), "tampilan Panggung",
          "bila kurang: python main.py bangun-web", True)
    baris((akar / "racik" / "remotion" / "node_modules" / "remotion").is_dir(), "paket Remotion", "racik/remotion/node_modules")

    print("\nKunci di .env (hanya diperiksa terisi atau tidak)")
    terisi = env_terisi(akar)
    if terisi is None:
        print("  [opsi]   .env belum ada: salin .env.example menjadi .env, lalu isi.")
        terisi = set()
    for nama, guna in KUNCI.items():
        baris(nama in terisi, nama, guna)
    if "ANTHROPIC_API_KEY" in terisi or os.environ.get("ANTHROPIC_API_KEY"):
        print("  [AWAS]   ANTHROPIC_API_KEY terisi: Claude Code akan memakai API berbayar, bukan kuota Pro. Kosongkan.")

    print(f"\n{'Siap membuka Panggung.' if not kurang_wajib else f'{kurang_wajib} hal wajib belum ada.'}")
    return 1 if kurang_wajib else 0


# ---------------------------------------------------------------- perintah
def _web(py: str, argumen: list[str]) -> int:
    p = argparse.ArgumentParser(prog="python main.py web")
    p.add_argument("--port", type=int, default=PORT)
    p.add_argument("--contoh", action="store_true")
    p.add_argument("--replay")
    p.add_argument("--tanpa-otomatis", action="store_true")
    p.add_argument("--tanpa-browser", action="store_true")
    p.add_argument("--tanpa-bot", action="store_true")
    a = p.parse_args(argumen)
    url = f"http://localhost:{a.port}"
    if panggung_hidup(url):
        print(f"Panggung sudah jalan di {url}")
        if not a.tanpa_browser:
            buka_browser(url)
        return 0
    perintah = [py, "-m", "dalang.cli", "panggung", "--port", str(a.port)]
    perintah += (["--contoh"] if a.contoh else []) + (["--replay", a.replay] if a.replay else [])
    perintah += ["--tanpa-otomatis"] if a.tanpa_otomatis else []
    bot = None if (a.tanpa_bot or a.contoh or a.replay) else mulai_bot(py)     # data rekaan tidak dikirim ke ponsel
    try:
        return jalankan_server(perintah, url, not a.tanpa_browser)
    finally:
        hentikan(bot)


def utama(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    nama, sisa = (argv[0], argv[1:]) if argv else ("web", [])
    if nama in ("bantuan", "-h", "--help"):
        print(BANTUAN)
        return 0
    if nama.startswith("--"):                      # `python main.py --contoh` = web dengan pilihan
        nama, sisa = "web", argv
    py = str(cari_python() or sys.executable)

    if nama == "web":
        return _web(py, sisa)
    if nama == "periksa":
        return periksa()
    if nama in ("dalang", "racik"):
        return jalankan([py, "-m", f"{nama}.cli", *sisa])
    if nama in ("status", "revisi", "bot", "telegram"):        # "telegram" = nama lama untuk "bot"
        return jalankan([py, "-m", "dalang.cli", "bot" if nama == "telegram" else nama, *sisa])
    if nama in ("tes", "bangun-web"):
        npm = shutil.which("npm")
        if nama == "tes":
            kode = jalankan([py, "-m", "pytest", "tests", "-q"])
            return (jalankan([npm, "test"], FRONTEND) or kode) if npm else kode
        if not npm:
            print("npm tidak ditemukan: pasang Node.js.")
            return 1
        if not (FRONTEND / "node_modules").is_dir() and jalankan([npm, "install"], FRONTEND):
            return 1
        return jalankan([npm, "run", "build"], FRONTEND)
    print(f"Perintah tidak dikenal: {nama}\n\n{BANTUAN}")
    return 2


if __name__ == "__main__":
    sys.exit(utama())
