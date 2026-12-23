"""Bagian bersama para pengunggah: jadwal tayang (terlewat paling lama sehari), catatan kirim, status kanal, dan isi .env terbaru."""

from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable, Mapping

from dotenv import dotenv_values

from dalang import audio_tren, gatotkaca, revisi
from dalang.board import Board
from dalang.schemas import Status

DISETUJUI = (Status.terjadwal, Status.tayang, Status.dievaluasi)
SEGAR_KANAL, ULANG_GALAT = 30 * 60, 5 * 60


def env_segar(root: Path) -> dict[str, str]:
    """Isi .env sekarang di atas lingkungan proses: token yang diganti selagi Panggung menyala langsung dipakai."""
    return {**os.environ, **{k: v for k, v in dotenv_values(root / ".env").items() if v}}


def _json(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------- catatan per konten: data/tasks/<ID>/<nama>.json
def berkas(root: Path, task_id: str, nama: str) -> Path:
    return root / "data" / "tasks" / task_id / f"{nama}.json"


def baca(root: Path, task_id: str, nama: str) -> dict:
    return _json(berkas(root, task_id, nama))


def sidik(daftar: Iterable[Path]) -> str:
    return hashlib.sha256(b"".join(hashlib.sha256(p.read_bytes()).digest() for p in daftar)).hexdigest()


# ---------------------------------------------------------------- jadwal
def jadwalkan(root: Path, nama: str, pilihan: Callable[[object], Iterable[tuple[str, tuple[str, ...]]]], *, kini: float | None = None,
              board: Board | None = None, jalankan: Callable[..., None] | None = None, sound_tren: bool = False) -> tuple[str, str] | None:
    """Kirim SATU konten yang jam tayangnya tiba, di proses terpisah; yang terlewat paling lama sehari ikut menyusul.

    `pilihan(t)` memberi (tujuan, perintah CLI) yang masih perlu dikirim. Paling banyak tiga percobaan per jadwal, berjarak setengah
    jam. Konten bersound tren dilewati karena admin mengunggahnya sendiri, kecuali `sound_tren`."""
    kini = kini or time.time()
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    f = root / "data" / "logs" / f"{nama}_otomatis.json"
    percobaan = _json(f)
    for t in board.list():
        if t.status not in DISETUJUI or (not sound_tren and audio_tren.dipakai(t.id, root)):
            continue
        try:
            jadwal = datetime.fromisoformat(f"{t.tanggal_tayang}T{t.jam_tayang}").timestamp()
        except ValueError:
            continue
        if not 0 <= kini - jadwal <= gatotkaca.JENDELA_JAM * 3600:
            continue
        for tujuan, perintah in pilihan(t):
            kunci = f"{t.id}:{tujuan}:{t.tanggal_tayang}T{t.jam_tayang}"
            c = percobaan.get(kunci) or {}
            if c.get("kali", 0) >= gatotkaca.MAKS_COBA or kini - c.get("terakhir", 0) < gatotkaca.SELANG_COBA:
                continue
            percobaan[kunci] = {"kali": c.get("kali", 0) + 1, "terakhir": kini}
            f.parent.mkdir(parents=True, exist_ok=True)
            revisi.tulis_atomik(f, percobaan)
            (jalankan or revisi.jalankan_terpisah)(root, root / "data" / "logs" / f"{nama}.log", *perintah)
            return t.id, tujuan
    return None


# ---------------------------------------------------------------- status kanal
# Panggung menggambar kanal tanpa menunggu jaringan: status terakhir disimpan dan disegarkan penjaga Panggung.
def _berkas_kanal(root: Path, nama: str) -> Path:
    return root / "data" / "logs" / f"{nama}_kanal.json"


def kanal_terakhir(root: Path, nama: str) -> dict:
    """Hasil pemeriksaan terakhir; kosong bila belum pernah berhasil."""
    d = _json(_berkas_kanal(root, nama)).get("kanal")
    return d if isinstance(d, dict) else {}


def segarkan(root: Path, nama: str, periksa: Callable[[], dict], *, rahasia: Mapping[str, str], daftar: Mapping[str, str],
             umur: float = SEGAR_KANAL, kini: float | None = None, ulang: float = ULANG_GALAT) -> dict:
    """Periksa kanal bila data terakhir lebih tua dari `umur` detik, atau kunci/akun terdaftarnya berganti. → {kanal, galat, waktu}.

    Kunci hanya dibandingkan lewat potongan sha256; nilainya tidak ditulis."""
    kini = kini or time.time()
    lama = _json(_berkas_kanal(root, nama))
    tanda = {**daftar, "sidik": hashlib.sha256(json.dumps(dict(rahasia), sort_keys=True).encode()).hexdigest()[:16]}
    segar = min(umur, ulang) if lama.get("galat") else umur
    sama = lama.get("daftar") == tanda
    if sama and kini - lama.get("waktu", 0) < segar:
        return lama
    try:
        baru = {"kanal": periksa(), "galat": ""}
    except gatotkaca.UnggahGagal as e:
        baru = {"kanal": (lama.get("kanal") or {}) if sama else {}, "galat": str(e)}
    p = _berkas_kanal(root, nama)
    p.parent.mkdir(parents=True, exist_ok=True)
    return revisi.tulis_atomik(p, {**baru, "waktu": kini, "daftar": tanda})
