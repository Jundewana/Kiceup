"""Anti-pengulangan tingkat TEMA (keputusan operator 2026-12-08): satu tema paling banyak 1 kali per 2 minggu per pilar.

Tema dikenali dari kamus `config/tema.yaml` (hook, teks layar, narasi) dan dari bidang `tema` konsep Kresna. Daftar tema tiap
naskah disimpan di kreatif.json; naskah lama tanpa daftar itu dikenali dari teksnya.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MINGGU_JEDA = 2          # minggu ini dan satu minggu sebelumnya


def _kamus(root: Path) -> dict[str, list[str]]:
    try:
        return yaml.safe_load((root / "config" / "tema.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}


def dalam_teks(teks: str, root: Path = ROOT) -> set[str]:
    t = " ".join((teks or "").lower().split())
    return {nama for nama, pola in _kamus(root).items() if any(re.search(p, t) for p in pola)}


def dinyatakan(tema: str, root: Path = ROOT) -> set[str]:
    """Tema tulisan Kresna: disamakan ke nama di kamus bila cocok, selain itu dipakai apa adanya (huruf kecil, kata digabung)."""
    slug = "_".join(re.findall(r"[a-z0-9]+", (tema or "").lower()))
    if not slug:
        return set()
    return ({slug} if slug in _kamus(root) else dalam_teks(slug.replace("_", " "), root)) or {slug}


def konsep(c: dict, root: Path = ROOT) -> set[str]:
    """Tema satu kandidat konsep (sebelum naskah ditulis)."""
    return dinyatakan(c.get("tema", ""), root) | dalam_teks(" . ".join(str(c.get(k) or "") for k in ("hook", "ide", "punchline")), root)


def naskah(d: dict, root: Path = ROOT) -> set[str]:
    """Tema naskah jadi: yang tercatat di berkas ditambah yang terbaca di hook, teks layar, dan narasi."""
    bagian = [d.get("hook"), d.get("naskah_bicara")]
    for b in d.get("struktur") or []:
        bagian += [b.get("teks_layar"), b.get("isi"), b.get("coret")]       # isi dan coret halaman carousel ikut tampil
    return set(d.get("tema") or []) | dalam_teks(" . ".join(str(x) for x in bagian if x), root)


def _senin(minggu: str) -> date | None:
    try:
        tahun, nomor = minggu.split("-W")
        return date.fromisocalendar(int(tahun), int(nomor), 1)
    except ValueError:
        return None


def terpakai(root: Path, minggu: str, pilar: str, kecuali: str = "") -> dict[str, str]:
    """{tema: ID konten yang memakainya} untuk pilar ini di minggu `minggu` dan minggu sebelumnya (tanpa yang Dibatalkan)."""
    from dalang.board import Board
    from dalang.schemas import Status

    acuan = _senin(minggu)
    if acuan is None or not (root / "data" / "board.csv").exists():
        return {}
    awal = acuan - timedelta(weeks=MINGGU_JEDA - 1)
    out: dict[str, str] = {}
    for t in Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").list():
        senin = _senin(t.minggu)
        if t.id == kecuali or t.pilar.value != pilar or t.status == Status.dibatalkan or senin is None or not awal <= senin <= acuan:
            continue
        try:
            d = json.loads((root / "data" / "tasks" / t.id / "kreatif.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for x in naskah(d, root):
            out.setdefault(x, t.id)
    return out
