"""Angka untuk halaman "Tentang": dibaca langsung dari papan dan berkas eval supaya tidak ada klaim yang diketik tangan."""

from __future__ import annotations

import csv
from pathlib import Path

from dalang import pelajaran
from dalang.board import Board
from dalang.schemas import Status

AGEN_EVAL = [("riset", "Anoman"), ("perencana", "Kresna"), ("kreatif", "Cepot"), ("qa", "Yudistira")]
PENUH = 0.9          # run dianggap penuh bila mencakup ≥ 90% kasus yang ada sekarang (kasus bisa bertambah sesudahnya)


def _skor(root: Path, agen: str) -> dict:
    """Run penuh terakhir (bukan holdout, bukan terpotong); None bila belum pernah."""
    kasus = len(list((root / "evals" / agen / "kasus").glob("*.yaml")))
    berkas = root / "evals" / agen / "skor.csv"
    hasil = {"kasus": kasus, "skor": None, "tanggal": "", "diukur": 0}
    if not kasus or not berkas.exists():
        return hasil
    with open(berkas, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            try:
                n, skor = int(r["n_kasus"]), float(r["skor_rata"])
            except (KeyError, TypeError, ValueError):
                continue
            label = r.get("label") or ""
            if n >= PENUH * kasus and "holdout" not in label and "terpotong" not in label:
                hasil.update(skor=skor, tanggal=(r.get("tanggal") or "")[:10], diukur=n)
    return hasil


def _pelajaran(root: Path) -> dict:
    """Hanya jumlah; `aktif` = yang benar-benar dibaca agen (agennya sudah tersambung)."""
    daftar = pelajaran.baca(root)
    return {
        "aktif": sum(p.get("status") == "aktif" and p.get("agen") in pelajaran.DIPAKAI for p in daftar),
        "usulan": sum(p.get("status") == "usulan" for p in daftar),
    }


def ringkas(root: Path) -> dict:
    tugas = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").list() if (root / "data" / "board.csv").exists() else []
    aktif = [t for t in tugas if t.status != Status.dibatalkan]
    return {
        "konten": len(aktif),
        "minggu": len({t.minggu for t in aktif}),
        "terjadwal": sum(t.status == Status.terjadwal for t in aktif),
        "tayang": sum(bool(t.ig_media_id) for t in aktif),
        "pelajaran": _pelajaran(root),
        "eval": [{"agen": a, "tokoh": nama, **_skor(root, a)} for a, nama in AGEN_EVAL],
    }
