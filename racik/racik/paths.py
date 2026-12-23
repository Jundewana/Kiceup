"""Path proyek + pengalihan `autoreels.config.PATHS` ke folder Dalang.

Prototipe memakai ulang mesin analisis paket `autoreels` (ingest, adegan, kualitas, crop, beat) dari .venv proyek
proyek lama, jadi tidak ada salinan kode analisis atau unduhan ulang. Aset besar yang belum ada di Dalang
(model deteksi, musik, font, logo) dibaca dari folder aset autoreels sebagai cadangan (`SHARED_ASSETS`).
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

RACIK = Path(__file__).resolve().parent.parent          # dalang/racik
ROOT = RACIK.parent                                      # dalang/
REMOTION = RACIK / "remotion"
PUBLIC = REMOTION / "public"
WORK = RACIK / "work"
OUTPUT = RACIK / "output"
ASSETS = RACIK / "assets"
KIT_GAYA = REMOTION / "src" / "kit" / "gaya.json"
INBOX = ROOT / "inbox"
TASKS = ROOT / "data" / "tasks"
FPS = 30

SHARED_ASSETS = Path(os.getenv("RACIK_SHARED_ASSETS", ASSETS))

load_dotenv(ROOT / ".env")


def asset(*parts: str) -> Path:
    """Aset Racik; bila belum ada di racik/assets, pakai aset bersama autoreels."""
    own = ASSETS.joinpath(*parts)
    return own if own.exists() else SHARED_ASSETS.joinpath(*parts)


def music_dir() -> Path:
    own = ASSETS / "music"
    return own if own.is_dir() and any(own.rglob("*.mp3")) else SHARED_ASSETS / "music"


_applied = False


def apply_autoreels_paths() -> None:
    """Panggil SEBELUM mengimpor modul autoreels lain (beberapa membaca PATHS saat impor)."""
    global _applied
    if _applied:
        return
    from autoreels.config import PATHS

    PATHS.update({
        "config": ROOT / "config", "styles": ROOT / "config" / "styles", "prompts": ROOT / "prompts",
        "trends": ROOT / "trends", "assets": ASSETS if (ASSETS / "models").is_dir() else SHARED_ASSETS,
        "music": music_dir(), "fonts": asset("fonts"), "logo": asset("logo"), "work": WORK, "output": OUTPUT,
    })
    _applied = True
