"""Pekerjaan agen sebagai satu daftar seragam, tahapnya, dan perkiraan sisa waktu, untuk dijawab dan ditampilkan di bot.

Sumbernya berkas pekerjaan (data/jobs/, data/tasks/<ID>/revisi.json), jadi yang dimulai dari Panggung pun terlihat.
Persen dan sisa menit hanya PERKIRAAN kasar dari tahap yang sedang jalan dan lama biasanya.
"""

from __future__ import annotations

import time
from pathlib import Path

from dalang import antrean, bahasa, revisi
from dalang.board import Board
from dalang.panggung import tugas as tugas_mod
from dalang.pesan import Pesan

LAMA = {"minggu": 9, "rencana": 3, "naskah": 2, "video": 10, "gambar": 6, "revisi": 8}              # menit, kira-kira
NAMA = {"minggu": "Jadwal", "rencana": "Revisi rencana", "naskah": "Naskah", "video": "Video", "gambar": "Gambar", "revisi": "Revisi"}
# (kata kunci pada teks tahap pekerja, label untuk admin, menit)
TAHAP = {"minggu": [(("brief", "tren"), "Riset tren", 4), (("rencana 7", "memperbaiki rencana"), "Susun rencana", 4),
                    (("papan",), "Masuk papan tugas", 1)],
         "naskah": [(("menulis", "memperbaiki"), "Tulis naskah", 1), (("memeriksa",), "Periksa naskah", 1)]}
BARU_SELESAI = 24 * 3600
AKTIF = ("antre", "bekerja")


def semua(root: Path) -> list[dict]:
    """[{kunci, jenis, sasaran, status, tahap, mulai, selesai, waktu, pesan, riset}]."""
    out = [{**j, "waktu": j.get("diminta") or j.get("mulai") or 0} for j in antrean.semua(root)
           if j.get("jenis") != "tren"]                   # pembaruan harian bukan permintaan admin; tampil di halaman Tren
    for t in Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").list():
        # yang sudah selesai ikut: `_revisi` (untuk Panggung) menyembunyikannya, sehingga bot dulu menjawab dengan naskah lama.
        # Kegagalan yang sudah tidak relevan tetap tidak ditampilkan.
        j = revisi.keadaan(t.id, root)
        if not j or (j["status"] == "gagal" and not tugas_mod._revisi(t, root)):
            continue
        jenis = {"buat": "video", "gambar": "gambar"}.get(j.get("mode"), "revisi")
        out.append({**j, "kunci": f"video-{t.id}", "jenis": jenis, "sasaran": t.id, "waktu": j.get("mulai") or j.get("selesai") or 0})
    return out


def cari(root: Path, kunci: str) -> dict | None:
    return next((j for j in semua(root) if j["kunci"] == kunci), None)


def terkait(root: Path, kunci_terakhir: str | None, sasaran: str | None = None, kini: float | None = None) -> list[dict]:
    """Pekerjaan yang dimaksud "udah sampai mana?". Satu = jawab itu; lebih dari satu = benar-benar ambigu, tawarkan pilihan.

    Urutan: sasaran yang disebut; yang dimulai dari chat ini dan masih jalan; yang sedang jalan; yang PALING TERAKHIR berakhir
    dalam 24 jam (juga yang gagal: sukses lama tidak boleh menutupi kegagalan baru); yang dimulai dari chat ini."""
    kini = kini or time.time()
    daftar = semua(root)
    if sasaran:
        return sorted((j for j in daftar if j["sasaran"] == sasaran), key=lambda j: j["waktu"])[-1:]
    milik = next((j for j in daftar if j["kunci"] == kunci_terakhir), None)
    jalan = [j for j in daftar if j["status"] in AKTIF]
    if milik and milik["status"] in AKTIF:
        return [milik]
    if jalan:
        return sorted(jalan, key=lambda j: j["waktu"])[-8:]
    baru = [j for j in daftar if kini - (j.get("selesai") or j["waktu"] or 0) < BARU_SELESAI]
    if baru:
        return sorted(baru, key=lambda j: j.get("selesai") or j["waktu"])[-1:]
    return [milik] if milik else []


def nama(j: dict) -> str:
    return f"{NAMA.get(j['jenis'], j['jenis'])} {j['sasaran']}"


def _tahap(j: dict) -> tuple[list[tuple], int]:
    """(daftar tahap pekerjaan ini, indeks yang sedang jalan)."""
    daftar = TAHAP.get(j["jenis"], [])
    if j["jenis"] == "minggu" and j.get("riset") is False:
        daftar = daftar[1:]
    teks = (j.get("tahap") or "").lower()
    return daftar, next((i for i, (kata, _, _) in enumerate(daftar) if any(k in teks for k in kata)), 0)


def perkiraan(j: dict, kini: float | None = None) -> tuple[int, int]:
    """(persen, sisa menit) untuk pekerjaan yang sedang jalan."""
    berlalu = max(0.0, ((kini or time.time()) - (j.get("mulai") or kini or time.time())) / 60)
    daftar, ke = _tahap(j)
    total = sum(m for *_, m in daftar) or LAMA.get(j["jenis"], 8)
    awal = sum(m for *_, m in daftar[:ke])
    akhir = awal + daftar[ke][2] if daftar else total
    # tidak pernah melewati tahap yang sedang jalan, dan tidak pernah 100% sebelum benar-benar selesai
    nilai = min(max(awal, min(berlalu, akhir * 0.95)), total * 0.95)
    persen = int(round(nilai / total * 100 / 5) * 5)
    return min(persen, 95), max(1, round(total - nilai))


def untuk_thread(isi: Pesan) -> tuple[str, str]:
    """(nama thread, baris catatannya) dari kartu progres. Baris hanya berganti saat tahapnya berganti, bukan saat perkiraan
    persen atau menit bergerak."""
    judul = isi.judul
    for akhiran in (" sedang dikerjakan", " menunggu giliran", " selesai", " gagal"):
        judul = judul.removesuffix(akhiran)
    if isi.nada == "kerja":
        return judul, next((b for b in isi.baris if b.startswith("⏳")), "⏳ Sedang dikerjakan")
    tanda = {"sukses": "✅", "gagal": "❌"}.get(isi.nada, "🕒")
    return judul, f"{tanda} {isi.judul}. {isi.baris[0] if isi.baris else ''}".strip()


def sebagai_pesan(j: dict, kini: float | None = None) -> Pesan:
    judul = nama(j)
    if j["status"] == "selesai":
        lanjut = {"minggu": "Rencananya menunggu persetujuan Anda.", "naskah": f"Lanjut bikin videonya: video {j['sasaran']}"}
        return Pesan(f"{judul} selesai", (lanjut.get(j["jenis"], "Hasilnya sudah dikirim untuk dicek."),), "sukses")
    if j["status"] == "dibatalkan":
        return Pesan(f"{judul} dibatalkan", ("Dihentikan atas permintaan Anda.",), "info")
    if j["status"] == "gagal":
        return Pesan(f"{judul} gagal", ((bahasa.rapikan(j.get("pesan")) or "Sebabnya tidak tercatat.")[:300],), "gagal",
                     f"Coba lagi: ulang {j['sasaran']}" if j["sasaran"].startswith("T") else "")
    if j["status"] == "antre":
        return Pesan(f"{judul} menunggu giliran", (j.get("tahap") or "Menunggu giliran",), "tunggu")
    daftar, ke = _tahap(j)
    baris = [f"{'✓' if i < ke else '⏳' if i == ke else '○'} {label}" for i, (_, label, _) in enumerate(daftar)]
    persen, sisa = perkiraan(j, kini)
    baris = baris or [f"⏳ {j.get('tahap') or 'Sedang dikerjakan'}"]
    return Pesan(f"{judul} sedang dikerjakan", (*baris, f"±{persen}% · kira-kira {sisa} menit lagi"), "kerja")
