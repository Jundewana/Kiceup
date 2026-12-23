"""Bandingkan model Claude yang dipakai Nakula (video, gambar, skit, revisi) dari data/tasks/<ID>/claude_pakai.jsonl.

Hanya mengukur: jumlah panggilan per konten, giliran, waktu, token, biaya setara API, dan skor QA dari papan.
Konten yang dibuat sebelum pencatatan (11 Des 2026) tidak punya catatan dan tidak dihitung.
"""
from __future__ import annotations

import json
from pathlib import Path
from statistics import mean

from dalang.board import Board

ROOT = Path(__file__).resolve().parents[1]


def baca(task_id: str, root: Path = ROOT) -> list[dict]:
    f = root / "data" / "tasks" / task_id / "claude_pakai.jsonl"
    if not f.exists():
        return []
    hasil = []
    for baris in f.read_text(encoding="utf-8").splitlines():
        try:
            hasil.append(json.loads(baris))
        except ValueError:
            continue
    return hasil


def per_konten(root: Path = ROOT, awalan: str = "", board: Board | None = None) -> list[dict]:
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    daftar = []
    for t in board.list():
        if awalan and not (t.id.startswith(awalan) or (t.minggu or "").startswith(awalan)):
            continue
        catatan = baca(t.id, root)
        if not catatan:
            continue
        model = sorted({f"{c.get('model')} / {c.get('effort')}" for c in catatan})
        daftar.append({
            "id": t.id, "format": t.format, "status": str(getattr(t.status, "value", t.status)),
            "model": " + ".join(model), "panggilan": len(catatan),
            "giliran": sum(c.get("giliran") or 0 for c in catatan),
            "menit": round(sum(c.get("detik") or 0 for c in catatan) / 60, 1),
            "token_keluar": sum(c.get("token_keluar") or 0 for c in catatan),
            "biaya_setara_usd": round(sum(c.get("biaya_setara_usd") or 0 for c in catatan), 3),
            "galat": sum(1 for c in catatan if c.get("galat")),
            "skor_qa": _angka(t.skor_qa),
        })
    return daftar


def ringkas(konten: list[dict]) -> dict[str, dict]:
    """Rata-rata per model (konten yang memakai dua model dikelompokkan tersendiri)."""
    kelompok: dict[str, list[dict]] = {}
    for k in konten:
        kelompok.setdefault(k["model"], []).append(k)
    hasil = {}
    for model, isi in kelompok.items():
        skor = [k["skor_qa"] for k in isi if k["skor_qa"] is not None]
        hasil[model] = {
            "konten": len(isi),
            "panggilan_per_konten": round(mean(k["panggilan"] for k in isi), 1),
            "menit_per_konten": round(mean(k["menit"] for k in isi), 1),
            "biaya_setara_per_konten_usd": round(mean(k["biaya_setara_usd"] for k in isi), 3),
            "skor_qa_rata": round(mean(skor), 2) if skor else None,
        }
    return hasil


def _angka(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None
