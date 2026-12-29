"""Kokoro TTS: suara luring (tanpa internet, tanpa kuota), dijalankan di prosesor komputer ini. Model Apache-2.0, ±120 MB.

Kokoro tidak punya suara Indonesia. Di sini suara Spanyol dan Italia-nya membaca fonem Indonesia (espeak `id`): katanya jelas, logatnya masih
asing. Karena itu ia bukan pilihan utama, melainkan cadangan terakhir bila Gemini dan Edge gagal, atau dipaksa lewat DALANG_TTS=kokoro.
Gagasan memakai Kokoro dari skill roblox-reels (https://github.com/playlikemen/roblox-reels-skill, MIT).
"""

from __future__ import annotations

import hashlib
import urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np

from racik import paths, tts

FOLDER = paths.ASSETS / "models" / "kokoro"
ALAMAT = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
BERKAS = {"kokoro-v1.0.int8.onnx": "6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb", "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"}
SUARA_NARATOR = "ef_dora"


def siap() -> bool:
    """Modelnya sudah ada dan paketnya terpasang, jadi bisa dipakai sebagai cadangan tanpa mengunduh apa pun."""
    import importlib.util

    return importlib.util.find_spec("kokoro_onnx") is not None and all((FOLDER / n).is_file() for n in BERKAS)


def siapkan(log=print) -> None:
    """Unduh model bila belum ada; isinya dicocokkan dengan sidik yang dicatat di sini."""
    FOLDER.mkdir(parents=True, exist_ok=True)
    for nama, sidik in BERKAS.items():
        tujuan = FOLDER / nama
        if tujuan.is_file():
            continue
        log(f"Mengunduh {nama} …")
        sementara = tujuan.with_suffix(".unduh")
        h = hashlib.sha256()
        try:
            with urllib.request.urlopen(ALAMAT + nama, timeout=60) as r, sementara.open("wb") as f:
                while potong := r.read(1 << 18):
                    h.update(potong)
                    f.write(potong)
            if h.hexdigest() != sidik:
                raise OSError("isinya tidak sesuai")
            sementara.replace(tujuan)
        except OSError as e:
            raise tts.TTSGagal(f"Model suara Kokoro belum bisa diunduh: {e}.") from e
        finally:
            sementara.unlink(missing_ok=True)


@lru_cache(maxsize=1)
def _mesin():
    try:
        from kokoro_onnx import Kokoro
    except ImportError as e:
        raise tts.TTSGagal("Paket kokoro-onnx belum terpasang: jalankan Pasang.bat sekali lagi.") from e
    siapkan()
    return Kokoro(str(FOLDER / "kokoro-v1.0.int8.onnx"), str(FOLDER / "voices-v1.0.bin"))


def ucapkan(teks: str, suara: str = SUARA_NARATOR, kecepatan: float = 1.1) -> np.ndarray:
    """Teks → gelombang mono 48 kHz."""
    try:
        y, sr = _mesin().create(teks, voice=suara, speed=max(0.5, min(2.0, float(kecepatan))), lang="id")
    except tts.TTSGagal:
        raise
    except Exception as e:                                      # onnxruntime dan espeak melempar galat jenisnya sendiri
        raise tts.TTSGagal(f"Kokoro gagal ({type(e).__name__}: {str(e)[:120]}).") from e
    lama = np.arange(len(y)) / sr
    return np.interp(np.arange(int(len(y) / sr * tts.SR)) / tts.SR, lama, np.asarray(y, dtype=np.float64))
