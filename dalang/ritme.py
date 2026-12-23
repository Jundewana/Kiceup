"""Ritme potong video vs resep (keputusan operator 11 Des 2026).

Resep menetapkan `ritme.potong_per_10_dtk`, tetapi dulu tidak ada yang memeriksanya: T03-01 (meme-cepat, minta 8–12 potongan
per 10 dtk) ternyata hanya 4 potongan dalam 17 dtk. Modul ini menghitung potongan di reel.mp4 dengan pendeteksi bidikan
skill capture-style (`.agents/skills/capture-style/scripts/measure_style.py`; diadaptasi dari rea-video, Apache-2.0). Hanya
bagian pendeteksi bidikan yang dipakai, yang berjalan dengan OpenCV proyek; ±1–2 dtk per reel, tanpa dependensi baru.

- Sebelum Nakula menulis kode, prompt memuat target potongan dalam angka (`blok_prompt`).
- Sesudah render, bila ritme JAUH meleset, pekerja video mengembalikannya ke Nakula SATU kali (`revisi.kerjakan`).
- QA tahap render mencatat selisih ritme sebagai catatan, bukan penolakan (`catatan_qa`).
Hasil: data/tasks/<ID>/ritme.json. Pengukur tidak ada atau gagal = tidak diperiksa (tidak pernah menggagalkan pekerjaan).
"""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

from dalang import resep

ROOT = Path(__file__).resolve().parent.parent
PENGUKUR = Path(".agents") / "skills" / "capture-style" / "scripts" / "measure_style.py"
_MODUL: dict[Path, object] = {}


class RitmeGagal(RuntimeError):
    pass


def _modul(root: Path):
    berkas = (root / PENGUKUR).resolve()
    if berkas not in _MODUL:
        if not berkas.exists():
            raise RitmeGagal(f"pengukur tidak ada: {PENGUKUR}")
        spec = importlib.util.spec_from_file_location("capture_style_measure", berkas)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        if mod.cv2 is None or mod.np is None:
            raise RitmeGagal("OpenCV/NumPy tidak terpasang")
        _MODUL[berkas] = mod
    return _MODUL[berkas]


def hitung_potongan(video: Path, root: Path = ROOT) -> tuple[int, float]:
    """(jumlah potongan, durasi dtk) di video, dari pendeteksi bidikan capture-style."""
    mod = _modul(root)
    try:
        info = mod.probe(video.resolve())
        track = mod.build_track(mod.read_frames(video.resolve(), info, mod.THUMB_W, 0.0, info["duration"]))
        bidikan = mod.detect_shots(track, info["fps"])
    except SystemExit as e:                          # skrip skill keluar dengan sys.exit bila gagal membaca video
        raise RitmeGagal(str(e)) from None
    return max(0, len(bidikan) - 1), float(info["duration"])


def rentang(ritme: dict, durasi: float) -> tuple[int, int]:
    """Jumlah potongan yang diminta resep untuk video sepanjang `durasi` detik."""
    lo, hi = (ritme or {}).get("potong_per_10_dtk") or (0, 0)
    return math.floor(lo * durasi / 10), math.ceil(hi * durasi / 10)


def nilai(potongan: int, target: tuple[int, int]) -> tuple[str, bool]:
    """(status, jauh). Selisih satu potongan dianggap pas: pendeteksi bisa meleset satu. Jauh = kurang dari separuh batas
    bawah atau lebih dari 1,5 kali batas atas."""
    a, b = target
    if a - 1 <= potongan <= b + 1:
        return "pas", False
    if potongan < a:
        return "lambat", potongan < 0.5 * a
    return "cepat", potongan > 1.5 * b + 1


def resep_tugas(task_id: str, root: Path = ROOT) -> str | None:
    """Resep konten dari catatan papan, atau dari data/tasks/<ID>/resep.txt. Tidak memilih resep baru."""
    try:
        from dalang.board import Board
        nama = resep.dari_catatan(Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").get(task_id).catatan or "")
    except Exception:
        nama = None
    f = root / "data" / "tasks" / task_id / "resep.txt"
    return nama or (f.read_text(encoding="utf-8").strip() if f.exists() else None) or None


def blok_prompt(nama_resep: str, durasi: float, root: Path = ROOT) -> str:
    """Target potongan dalam angka untuk prompt Nakula."""
    try:
        r = resep.muat(nama_resep, root).get("ritme") or {}
    except resep.ResepGagal:
        return ""
    if not r.get("potong_per_10_dtk") or durasi <= 0:
        return ""
    a, b = rentang(r, durasi)
    lo, hi = r["potong_per_10_dtk"]
    return (f"\n## Target ritme (dihitung program)\nVideo ±{durasi:.0f} dtk, resep {nama_resep} meminta {lo}–{hi} potongan per 10 dtk: "
            f"buat **{a}–{b} potongan** (pergantian klip, bidikan, atau kartu penuh; zoom di dalam satu klip tidak dihitung). "
            "Sesudah render, program menghitung potongan di reel.mp4; bila jauh di luar rentang ini, video dikembalikan.\n")


def periksa(task_id: str, root: Path = ROOT, nama_resep: str | None = None) -> dict | None:
    """Ukur ritme reel.mp4 terhadap resepnya dan simpan ke ritme.json. None bila tanpa resep, tanpa video, resep tanpa ritme,
    atau pengukur tidak tersedia. Hasil lama dipakai ulang bila video dan resepnya sama."""
    nama = nama_resep or resep_tugas(task_id, root)
    reel = root / "racik" / "output" / task_id / "reel.mp4"
    if not nama or not reel.exists():
        return None
    try:
        r = resep.muat(nama, root).get("ritme") or {}
    except resep.ResepGagal:
        return None
    if not r.get("potong_per_10_dtk"):
        return None
    simpan = root / "data" / "tasks" / task_id / "ritme.json"
    waktu = reel.stat().st_mtime
    if simpan.exists():
        try:
            lama = json.loads(simpan.read_text(encoding="utf-8"))
            if lama.get("reel_mtime") == waktu and lama.get("resep") == nama:
                return lama
        except (ValueError, OSError):
            pass
    try:
        n, durasi = hitung_potongan(reel, root)
    except RitmeGagal:
        return None
    target = rentang(r, durasi)
    status, jauh = nilai(n, target)
    hasil = {"resep": nama, "potongan": n, "durasi": round(durasi, 2), "target": list(target),
             "per_10_dtk": round(n * 10 / durasi, 2) if durasi else 0.0, "status": status, "jauh": jauh, "reel_mtime": waktu}
    simpan.parent.mkdir(parents=True, exist_ok=True)
    simpan.write_text(json.dumps(hasil, ensure_ascii=False, indent=1), encoding="utf-8")
    return hasil


def _ringkas(h: dict) -> str:
    a, b = h["target"]
    arah = {"lambat": "terlalu sedikit", "cepat": "terlalu banyak"}.get(h["status"], "pas")
    return f"{h['potongan']} potongan dalam {h['durasi']:.0f} dtk, resep {h['resep']} meminta {a}–{b} ({arah})"


def galat(h: dict) -> str:
    """Pesan untuk Nakula saat ritme jauh meleset."""
    return (f"Ritme potong jauh dari resep: {_ringkas(h)}. Ubah Video.tsx supaya jumlah potongannya masuk rentang itu "
            "(ikuti `ritme` dan `aturan_klip` resep); isi, narasi, dan teks tetap.")


def catatan_qa(task_id: str, root: Path = ROOT) -> list[str]:
    """Catatan QA (bukan penolakan) bila ritme video di luar rentang resep."""
    try:
        h = periksa(task_id, root)
    except Exception:                                # pengukur tidak boleh menggagalkan QA
        return []
    return [f"ritme potong: {_ringkas(h)}"] if h and h["status"] != "pas" else []
