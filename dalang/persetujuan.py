"""Keputusan manusia di dua gerbang, dipakai bersama oleh Panggung dan bot (Telegram, Discord). Semua tulisan lewat board.py.

Gerbang rencana: Direncanakan → Disetujui / Revisi rencana / Dibatalkan, per konten.
Gerbang tayang:  Siap disetujui → Terjadwal / Revisi edit (per konten). Revisi wajib disertai catatan.
"""

from __future__ import annotations

import os
import json
from pathlib import Path

from dotenv import dotenv_values

from dalang.board import Board
from dalang.schemas import Status, Task

MAKS_CATATAN = 1500          # naskah panjang (±120 kata) muat di catatan revisi (17 Des 2026)


class PutusanGagal(Exception):
    pass


def _catatan(teks: str) -> str:
    teks = " ".join((teks or "").split())
    if not teks:
        raise PutusanGagal("Revisi butuh catatan: apa yang perlu diubah?")
    return teks[:MAKS_CATATAN]


def menunggu_rencana(board: Board, minggu: str) -> list[Task]:
    return [t for t in board.list(minggu=minggu) if t.status == Status.direncanakan]


def _di_luar_rencana(board: Board, task_id: str, minggu: str) -> bool:
    """True bila konten dibuat manual: tandanya di catatan papan (Kresna tidak punya item untuk ditulis ulang)."""
    return board.get(task_id).catatan.startswith("dibuat manual")


def putuskan_rencana(board: Board, minggu: str, keputusan: list[dict], via: str) -> list[Task]:
    """Keputusan per konten: [{"id", "putusan": setuju|revisi|batal, "catatan"}]. Revisi wajib bercatatan. Semua diperiksa
    dulu: satu saja salah → tidak ada yang ditulis. Konten yang tidak disebut tetap menunggu."""
    menunggu = {t.id for t in menunggu_rencana(board, minggu)}
    siap: dict[str, tuple[Status, str]] = {}
    for k in keputusan:
        task_id, putusan = str(k.get("id") or ""), k.get("putusan")
        if task_id in siap:
            raise PutusanGagal(f"{task_id} diputuskan dua kali.")
        if task_id not in menunggu:
            raise PutusanGagal(f"{task_id or '(tanpa ID)'} tidak sedang menunggu keputusan rencana {minggu}; muat ulang Panggung.")
        if putusan == "setuju":
            siap[task_id] = (Status.disetujui, f"disetujui admin via {via}")
        elif putusan == "revisi":
            if not str(k.get("catatan") or "").strip():
                raise PutusanGagal(f"{task_id}: revisi butuh catatan, apa yang perlu diubah?")
            if _di_luar_rencana(board, task_id, minggu):
                raise PutusanGagal(f"{task_id} konten buatan manual (tidak ada di rencana Kresna): ubah langsung isinya, "
                                   "lalu setujui atau batalkan.")
            siap[task_id] = (Status.revisi_rencana, f"revisi admin: {_catatan(str(k['catatan']))}")
        elif putusan == "batal":
            siap[task_id] = (Status.dibatalkan, f"dibatalkan admin via {via}")
        else:
            raise PutusanGagal(f"{task_id}: putusan harus setuju, revisi, atau batal.")
    if not siap:
        raise PutusanGagal("Tidak ada keputusan yang dikirim.")
    return [board.set_status(i, status, note=note, actor=f"admin({via.lower()})") for i, (status, note) in siap.items()]


def putuskan_tayang(board: Board, task_id: str, setuju: bool, via: str, catatan: str = "") -> Task:
    t = board.get(task_id)
    if t.status != Status.siap_disetujui:
        raise PutusanGagal(f"{task_id} berstatus {t.status.value}, bukan Siap disetujui; mungkin sudah diputuskan.")
    if setuju:
        hasil = board.set_status(task_id, Status.terjadwal, note=f"disetujui tayang oleh admin via {via}", actor=f"admin({via.lower()})")
        _unggah_youtube(board, hasil)
        return hasil
    return board.set_status(task_id, Status.revisi_edit, note=f"revisi admin: {_catatan(catatan)}", actor=f"admin({via.lower()})")


def _unggah_youtube(board: Board, t: Task) -> None:
    """Unggah otomatis (privat, kanal tes). Hanya papan proyek asli; kegagalan tidak membatalkan persetujuan."""
    from dalang import youtube

    if Path(board.path) != youtube.ROOT / "data" / "board.csv":
        return
    try:
        youtube.otomatis(t, youtube.ROOT, env={**dotenv_values(youtube.ROOT / ".env"), **os.environ})
    except Exception as e:  # noqa: BLE001
        print(f"Unggah YouTube {t.id} tidak dimulai: {type(e).__name__}")


# Pengecualian admin (keputusan operator 17 Des 2026): penolakan QA yang bersifat penilaian (fakta, cerita) boleh diloloskan
# admin untuk satu konten. Kegagalan teknis atau hukum tidak: berkas rusak, lisensi, nomor kontak.
TAK_BISA_DILOLOSKAN = {"bahan_akhir", "render_resolusi", "render_fps", "lisensi_footage", "nomor_kontak"}


def bisa_diloloskan(t: Task, root: Path) -> str:
    """Kosong = boleh diloloskan; selain itu alasannya."""
    task_id = t.id
    if t.status != Status.revisi_edit:
        return f"{task_id} berstatus {t.status.value}, bukan Revisi edit."
    try:
        qa = json.loads((root / "data" / "tasks" / task_id / "qa.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "Belum ada hasil pemeriksaan QA."
    if qa.get("lolos") or qa.get("tahap") != "render":
        return "Yang bisa diloloskan hanya konten yang sudah dirender lalu ditolak QA."
    if not (root / "racik" / "output" / task_id).is_dir() or not any((root / "racik" / "output" / task_id).glob("reel.mp4")) \
            and not any((root / "racik" / "output" / task_id).glob("gambar_*.jpg")):
        return "Hasil video atau gambarnya belum ada."
    berat = [c["nama"] for c in qa.get("cek_otomatis", []) if not c.get("lolos") and c.get("nama") in TAK_BISA_DILOLOSKAN]
    if berat:
        return f"Penolakan ini bukan soal penilaian ({', '.join(berat)}); perbaiki dulu lewat Revisi."
    return ""


def loloskan_qa(board: Board, task_id: str, via: str, root: Path) -> Task:
    """Admin meloloskan konten yang ditolak QA. Tetap harus disetujui tayang sesudahnya; alasan penolakan tetap tampil dan tercatat."""
    if alasan := bisa_diloloskan(board.get(task_id), root):
        raise PutusanGagal(alasan)
    d = root / "data" / "tasks" / task_id / "qa.json"
    qa = json.loads(d.read_text(encoding="utf-8"))
    masalah = "; ".join((qa.get("masalah") or [])[:3])[:300]
    qa["diloloskan_admin"] = True
    qa["catatan"] = list(qa.get("catatan") or []) + [f"Diloloskan admin walau QA menolak: {masalah}"]
    d.write_text(json.dumps(qa, ensure_ascii=False, indent=1), encoding="utf-8")
    aktor = f"admin({via.lower()})"
    board.set_status(task_id, Status.dirender, note="diloloskan admin walau QA menolak", actor=aktor)
    return board.set_status(task_id, Status.siap_disetujui, note=f"QA ditolak, diloloskan admin via {via}: {masalah}", actor=aktor)
