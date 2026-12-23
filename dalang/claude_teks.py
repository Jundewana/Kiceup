"""Claude Code di komputer ini: sudah masuk atau belum, membuka jendela masuk resminya, dan satu pertanyaan teks tanpa alat.

Aplikasi ini tidak pernah menerima, menyimpan, atau meneruskan login Claude. Yang dijalankan adalah `claude auth login` milik Claude
Code sendiri, tidak diubah, di jendelanya sendiri; di sini hanya statusnya yang dibaca.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from dalang import kuota, revisi
from dalang.penilai_claude import perintah

TANPA_JENDELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
JENDELA_BARU = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)


class ClaudeGagal(Exception):
    """Pesannya untuk admin."""


def status(jalankan=subprocess.run, cari=shutil.which) -> dict:
    """{ada, masuk, paket}. Alamat email dan data akun lain dari jawaban Claude Code tidak diteruskan."""
    exe = cari("claude")
    if not exe:
        return {"ada": False, "masuk": False, "paket": ""}
    try:
        r = jalankan([exe, "auth", "status"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
                     env=revisi.lingkungan_claude(dict(os.environ)), creationflags=TANPA_JENDELA)
        d = json.loads(r.stdout)
        return {"ada": True, "masuk": d.get("loggedIn") is True, "paket": str(d.get("subscriptionType") or "")}
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return {"ada": True, "masuk": False, "paket": ""}


def buka_masuk(mulai=subprocess.Popen, cari=shutil.which):
    """Buka `claude auth login` di jendela terminal baru; pengguna menyelesaikannya di sana dan di peramban."""
    exe = cari("claude")
    if not exe:
        raise ClaudeGagal("Claude Code belum terpasang. Jalankan Pasang.bat, lalu buka lagi Panggung.")
    if not JENDELA_BARU:
        raise ClaudeGagal("Buka Terminal, ketik `claude auth login`, lalu ikuti petunjuknya.")
    try:
        return mulai([exe, "auth", "login"], env=revisi.lingkungan_claude(dict(os.environ)), creationflags=JENDELA_BARU)
    except OSError as e:
        raise ClaudeGagal(f"Jendela masuk Claude gagal dibuka ({type(e).__name__}).") from None


def _habis(pulih: float | None) -> ClaudeGagal:
    return ClaudeGagal("Kuota Claude sedang habis; coba lagi" + (f" sekitar {datetime.fromtimestamp(pulih):%H.%M}." if pulih else " nanti."))


def tanya(prompt: str, root: Path, model: str, batas: int = 240, jalankan=subprocess.run) -> str:
    """Satu jawaban teks. Claude tidak punya alat apa pun: tidak membaca berkas, tidak menulis, tidak memakai jaringan."""
    if pulih := kuota.jeda(root):
        raise _habis(pulih)
    exe = shutil.which("claude")
    if not exe:
        raise ClaudeGagal("Claude Code belum terpasang. Buka halaman Mulai.")
    try:
        r = jalankan(perintah(exe, model), cwd=root, input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace",
                     env=revisi.lingkungan_claude(dict(os.environ)), timeout=batas, creationflags=TANPA_JENDELA)
    except subprocess.TimeoutExpired:
        raise ClaudeGagal("Claude terlalu lama menjawab. Coba lagi dengan permintaan yang lebih kecil.") from None
    except OSError as e:
        raise ClaudeGagal(f"Claude gagal dijalankan ({type(e).__name__}).") from None
    try:
        d = json.loads(r.stdout)
        isi, galat = str(d.get("result") or "").strip(), bool(d.get("is_error")) or r.returncode != 0
    except (ValueError, AttributeError):
        isi, galat = f"{r.stdout}\n{r.stderr}".strip(), True
    if galat or not isi:
        if habis := kuota.deteksi(isi):
            raise _habis(habis.pulih)
        if not status(jalankan)["masuk"]:
            raise ClaudeGagal("Claude belum masuk. Buka halaman Mulai, lalu tekan Masuk ke Claude.")
        raise ClaudeGagal("Claude gagal menjawab. Coba lagi sebentar.")
    return isi
