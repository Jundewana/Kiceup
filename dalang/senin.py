"""`/senin` (alur mingguan): tentukan minggu target dan langkah berikutnya dari papan tugas, brief, dan rencana.

Hanya membaca. Agennya (Riset, Perencana) dijalankan oleh sesi Claude Code lewat `.claude/commands/senin.md`; modul ini
memastikan alur yang diulang melanjutkan dari titik terakhir, tanpa menimpa brief/rencana atau menggandakan tugas di papan.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from dalang import brief as brief_mod
from dalang import plan as plan_mod
from dalang.board import Board
from dalang.schemas import WEEK_RE, Status

ROOT = Path(__file__).resolve().parent.parent

# langkah yang dikerjakan agen → penerima serah terima di Panggung
AGEN_LANGKAH = {"riset": "Riset", "perencana": "Perencana"}


@dataclass(frozen=True)
class Langkah:
    nama: str          # riset | perencana | papan | persetujuan | revisi_rencana | selesai | tanya
    keterangan: str


def minggu_target(hari: date) -> str:
    """Senin merencanakan minggu yang baru mulai; hari lain menyiapkan minggu depan (tanggalnya belum lewat)."""
    y, w, _ = (hari if hari.weekday() == 0 else hari + timedelta(days=7)).isocalendar()
    return f"{y}-W{w:02d}"


def periksa(minggu: str, root: Path | None = None, board: Board | None = None) -> Langkah:
    if not WEEK_RE.match(minggu):
        raise ValueError(f"minggu '{minggu}' tidak valid (contoh: 2026-W49)")
    root = root or ROOT
    board = board or Board()

    tugas = board.list(minggu=minggu)
    if tugas:
        return _dari_papan(tugas, _nomor_item(minggu, root, tugas))

    bp = brief_mod.archive_path(minggu, root)
    if not bp.exists():
        return Langkah("riset", "brief belum ada")
    try:
        b, _ = brief_mod.parse(bp, root)
    except brief_mod.BriefError as e:
        return Langkah("riset", f"brief tidak lolos: {e}")
    if b.minggu != minggu:
        return Langkah("riset", f"brief berisi minggu {b.minggu}, bukan {minggu}")

    pp = plan_mod.plan_path(minggu, root)
    if not pp.exists():
        return Langkah("perencana", "brief sah, rencana belum ada")
    try:
        p = plan_mod.load(pp)
        errors = [f"isi minggu={p.minggu}, bukan {minggu}"] if p.minggu != minggu else plan_mod.check(p, root)[0]
    except plan_mod.PlanError as e:
        errors = [str(e)]
    if errors:
        return Langkah("perencana", "rencana tidak lolos: " + "; ".join(errors[:3]))
    return Langkah("papan", f"rencana lolos ({len(p.items)} konten), belum masuk papan tugas")


def _nomor_item(minggu: str, root: Path, tugas: list) -> dict[str, int]:
    """ID tugas → indeks item di data/plans/<minggu>.json (kosong bila rencananya tak terbaca)."""
    try:
        pas = plan_mod.pasangan(plan_mod.load(plan_mod.plan_path(minggu, root)), tugas)
    except (plan_mod.PlanError, OSError):
        return {}
    return {t.id: i for i, (_, t) in enumerate(pas or [])}


def _catatan_admin(catatan: str) -> str:
    """Permintaan revisi TERAKHIR; riwayat lain di kolom catatan tidak diperlukan agen."""
    _, ada, akhir = catatan.rpartition("revisi admin: ")
    return akhir.split(" | ")[0] if ada else catatan


def _dari_papan(tugas: list, nomor: dict[str, int]) -> Langkah:
    """Minggu yang sudah punya tugas tidak diriset atau direncanakan ulang."""
    revisi = [t for t in tugas if t.status == Status.revisi_rencana]
    if revisi:
        daftar = [(f"item {nomor[t.id]} = " if t.id in nomor else "") + f"{t.id}: {_catatan_admin(t.catatan)}" for t in revisi]
        return Langkah("revisi_rencana", "admin minta rencana diubah: " + "; ".join(daftar))
    menunggu = [t.id for t in tugas if t.status == Status.direncanakan]
    if menunggu:
        return Langkah("persetujuan", f"{len(menunggu)} konten menunggu keputusan admin: {', '.join(menunggu)}")
    aktif = [t for t in tugas if t.status != Status.dibatalkan]
    if aktif:
        return Langkah("selesai", f"{len(aktif)} konten sudah melewati persetujuan rencana")
    return Langkah("tanya", "semua tugas minggu ini Dibatalkan; operator memutuskan apakah dibuat rencana baru")
