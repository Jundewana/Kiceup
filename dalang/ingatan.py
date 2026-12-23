"""Ingatan percakapan bot, disimpan di keadaan tiap bot (data/bot/, tidak di-commit). Satu admin per aplikasi.

Yang diingat: pekerjaan yang dimulai dari chat ini (juga untuk pesan progresnya), konten yang terakhir dibahas, dan beberapa
pesan terakhir. Ingatan hanya dipakai untuk MENUNJUK sasaran; tindakan tetap lewat konfirmasi yang sama.
"""

from __future__ import annotations

import re

MAKS_PESAN = 10                      # pesan (admin dan Dalang) yang diingat
UMUR_PESAN = 2 * 3600
UMUR_KONTEN = 6 * 3600
MAKS_PEKERJAAN = 8
ID_RE = re.compile(r"\bT\d{2}-\d{2}\b", re.I)


def _isi(state: dict) -> dict:
    d = state.get("ingatan")
    if not isinstance(d, dict):
        d = state["ingatan"] = {}
    for kunci, bawaan in (("pesan", []), ("pekerjaan", []), ("konten", {})):
        d.setdefault(kunci, bawaan.copy())
    return d


def catat_pesan(state: dict, siapa: str, teks: str, kini: float) -> None:
    d = _isi(state)
    d["pesan"] = [*d["pesan"], [siapa, " ".join((teks or "").split())[:500], kini]][-MAKS_PESAN:]
    if ids := ID_RE.findall(teks or "") if siapa == "admin" else []:
        d["konten"] = {"id": ids[-1].upper(), "waktu": kini}


def catat_konten(state: dict, task_id: str, kini: float) -> None:
    _isi(state)["konten"] = {"id": task_id, "waktu": kini}


def catat_pekerjaan(state: dict, kunci: str, kini: float) -> None:
    """Pekerjaan yang baru dimulai dari chat ini: jadi rujukan "yang tadi" dan diberi satu pesan progres."""
    d = _isi(state)
    d["pekerjaan"] = [*(p for p in d["pekerjaan"] if p["kunci"] != kunci), {"kunci": kunci, "waktu": kini}][-MAKS_PEKERJAAN:]


def pekerjaan_terakhir(state: dict) -> str | None:
    daftar = _isi(state)["pekerjaan"]
    return daftar[-1]["kunci"] if daftar else None


def pekerjaan(state: dict) -> list[dict]:
    return _isi(state)["pekerjaan"]


def konten_terakhir(state: dict, kini: float) -> str | None:
    k = _isi(state)["konten"]
    return k.get("id") if k and kini - k.get("waktu", 0) < UMUR_KONTEN else None


def riwayat(state: dict, kini: float) -> list[list[str]]:
    """[[siapa, teks]] yang masih segar, urut lama ke baru."""
    return [[s, t] for s, t, w in _isi(state)["pesan"] if kini - w < UMUR_PESAN]
