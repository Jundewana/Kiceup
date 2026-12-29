"""Tombol "Unggah sekarang" di Panggung: satu konten tidak menunggu jam tayangnya.

Tidak ada jalur unggah baru. Jadwalnya dipindah ke menit ini, lalu penjaga Panggung mengirimnya lewat jalur biasa (dalang/kiriman.py)
dengan semua pengamannya: akun terdaftar, satu kali per platform, dan percobaan ulang. Konten Siap disetujui sekaligus disetujui: menekan
konfirmasi yang menyebut akun tujuannya adalah persetujuan admin. Konten yang belum sampai di sana ditolak."""

from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path
from typing import Mapping

from dalang import audio_tren, buffer, facebook, gambar, gatotkaca, konten, persetujuan, revisi, youtube
from dalang.board import Board, BoardError
from dalang.schemas import Status

BOLEH = (Status.siap_disetujui, Status.terjadwal)
KontenGagal = konten.KontenGagal


def _siap_kirim(platform: str, root: Path, env: Mapping[str, str]) -> bool:
    """Kunci platformnya ada dan unggah otomatisnya tidak dimatikan. Akunnya sendiri diperiksa lagi saat mengunggah."""
    nyala = lambda sakelar: (env.get(sakelar) or "1").strip() != "0"
    if gatotkaca.jalur(root, platform) == "buffer":
        return nyala("BUFFER_OTOMATIS") and buffer.ada_kunci(env)
    if platform == "instagram":
        try:
            gatotkaca.konfigurasi(env)
        except gatotkaca.UnggahGagal:
            return False
        return nyala("GATOTKACA_OTOMATIS")
    if platform == "facebook":
        return nyala("FACEBOOK_OTOMATIS") and facebook.ada_token(env)
    if platform == "youtube":
        return nyala("YOUTUBE_OTOMATIS") and all((env.get(n) or "").strip() for n in ("YOUTUBE_REFRESH_TOKEN", "YOUTUBE_CHANNEL_ID"))
    return False


def tujuan(t, root: Path, env: Mapping[str, str]) -> tuple[list[dict], list[str]]:
    """(platform yang akan dikirimi, alasan platform terdaftar lain dilewati)."""
    kirim, lewat = [], []
    sound = audio_tren.dipakai(t.id, root)
    for p, nama in buffer.PLATFORM.items():
        akun = gatotkaca.akun_terdaftar(root, p)
        if not akun:
            continue
        if p == "youtube" and t.format.value not in youtube.FORMAT_VIDEO:
            lewat.append(f"{nama} dilewati: hanya menerima video.")
        elif sound and not (p == "youtube" and gatotkaca.jalur(root, p) == "langsung"):
            lewat.append(f"{nama} dilewati: konten ini ditandai untuk Anda unggah sendiri dengan sound tren.")
        elif not _siap_kirim(p, root, env):
            lewat.append(f"{nama} dilewati: belum tersambung atau unggah otomatisnya dimatikan. Periksa halaman Sambungan.")
        else:
            kirim.append({"platform": nama, "akun": akun})
    return kirim, lewat


def periksa(task_id: str, root: Path, *, env: Mapping[str, str], kini: float | None = None) -> dict:
    """Validasi tanpa menulis: ke mana konten ini akan dikirim."""
    kini = kini or time.time()
    try:
        t = konten._papan(root).get(str(task_id or "").strip().upper())
    except BoardError as e:
        raise KontenGagal(str(e)) from None
    if t.ig_media_id or t.status in (Status.tayang, Status.dievaluasi):
        raise KontenGagal(f"{t.id} sudah tayang.")
    if t.status not in BOLEH:
        raise KontenGagal(f"{t.id} berstatus {t.status.value}; yang bisa diunggah hanya konten yang sudah jadi dan lolos QA.")
    if (j := revisi.keadaan(t.id, root)) and j["status"] in ("antre", "bekerja"):
        raise KontenGagal(f"{t.id} sedang dikerjakan agen; tunggu selesai.")
    if not (root / "racik" / "output" / t.id / "reel.mp4").is_file() and not gambar.hasil(t.id, root):
        raise KontenGagal(f"Berkas video atau gambar {t.id} tidak ditemukan.")
    if t.status == Status.terjadwal:
        try:
            lewat = kini - datetime.fromisoformat(f"{t.tanggal_tayang}T{t.jam_tayang}").timestamp()
        except ValueError:
            lewat = -1
        if 0 <= lewat < gatotkaca.SELANG_COBA:                 # penjaga sudah atau segera mengirimnya: jangan sampai terkirim dua kali
            raise KontenGagal(f"{t.id} sudah masuk giliran unggah pukul {t.jam_tayang}. Hasilnya tampil di kartu ini; "
                              "bila belum juga, coba lagi 30 menit sesudah jam itu.")
    kirim, dilewati = tujuan(t, root, env)
    if not kirim:
        raise KontenGagal(" ".join(dilewati) or "Belum ada akun yang didaftarkan. Sambungkan dulu di halaman Mulai.")
    return {"id": t.id, "judul": t.judul_kerja, "jadwal_lama": f"{t.tanggal_tayang} {t.jam_tayang}".strip(),
            "sekaligus_setuju": t.status == Status.siap_disetujui, "tujuan": kirim, "dilewati": dilewati}


def jalankan(task_id: str, via: str, root: Path, *, env: Mapping[str, str], kini: float | None = None) -> dict:
    kini = kini or time.time()
    r = periksa(task_id, root, env=env, kini=kini)
    board: Board = konten._papan(root)
    t = board.get(r["id"])
    saat = datetime.fromtimestamp(kini)
    # tanggalnya boleh di luar minggu konten ini: yang dicatat adalah kapan ia benar-benar diunggah
    board.ubah_isi(t.id, {"tanggal_tayang": f"{saat:%Y-%m-%d}", "jam_tayang": f"{saat:%H:%M}"}, None,
                   f"unggah sekarang oleh admin via {via} (jadwal semula {r['jadwal_lama']})")
    if r["sekaligus_setuju"]:
        try:
            persetujuan.putuskan_tayang(board, t.id, True, via)
        except persetujuan.PutusanGagal as e:
            raise KontenGagal(str(e)) from None
    return r
