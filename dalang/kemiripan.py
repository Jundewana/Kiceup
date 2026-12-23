"""Kemiripan antar-naskah Kreatif lewat embedding (anti-pengulangan).

Tiap naskah dibandingkan dengan maksimal 20 naskah sebelumnya. Seluruh naskah ditolak di atas AMBANG_NASKAH (keputusan
operator 2026-12-03; ukur ulang sesudah ±10 naskah gaya baru). HOOK (teks 3 detik pertama) ditolak di atas AMBANG_HOOK
terhadap 20 hook terakhir (keputusan operator 2026-12-03).
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
MODEL = "gemini/gemini-embedding-001"
JENDELA = 20
AMBANG_NASKAH = 0.96
AMBANG_HOOK = 0.90
NOMOR_RE = re.compile(r"\+?\d[\d\s().\-]{7,}\d")


def teks_naskah(d: dict) -> str:
    """Isi yang membedakan satu naskah: hook, teks layar, naskah bicara, caption tanpa baris nomor telepon."""
    bagian = [d.get("hook") or ""]
    bagian += [b.get("teks_layar") or "" for b in d.get("struktur") or []]
    bagian.append(d.get("naskah_bicara") or "")
    bagian += [x for x in (d.get("caption") or "").splitlines() if not NOMOR_RE.search(x)]
    return "\n".join(x.strip() for x in bagian if x.strip())


def teks_hook(d: dict) -> str:
    """Yang terbaca/terdengar pada 3 detik pertama: hook dan teks layar bagian pertama."""
    layar = ((d.get("struktur") or [{}])[0] or {}).get("teks_layar") or ""
    hook = d.get("hook") or ""
    sama = re.sub(r"\W+", "", hook.lower()) == re.sub(r"\W+", "", layar.lower())
    return hook if sama else f"{hook}\n{layar}".strip()


def naskah(root: Path = ROOT, ambil: Callable[[dict], str] = teks_naskah, kecuali: str = "") -> list[tuple[str, str]]:
    """(ID, teks) semua naskah, urut waktu: minggu di papan lalu nomor. Urut nama ID saja salah di pergantian tahun
    (minggu 1 ber-ID T01-.. mendahului T52-..)."""
    out = []
    minggu = _minggu_papan(root)
    for p in sorted((root / "data" / "tasks").glob("T??-??/kreatif.json"), key=lambda p: (minggu.get(p.parent.name, ""), p.parent.name)):
        if p.parent.name == kecuali:
            continue
        try:
            out.append((p.parent.name, ambil(json.loads(p.read_text(encoding="utf-8")))))
        except (OSError, ValueError, AttributeError, IndexError):
            continue
    return out


def _minggu_papan(root: Path) -> dict[str, str]:
    from dalang.board import Board

    if not (root / "data" / "board.csv").exists():
        return {}
    return {t.id: t.minggu for t in Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").list()}


def terlalu_mirip(d: dict, root: Path, embed: Callable[[list[str]], list[list[float]]], kecuali: str = "") -> list[str]:
    """Masalah bila naskah (atau hook-nya, bila ambangnya sudah ditetapkan) melewati ambang terhadap 20 sebelumnya."""
    out = []
    for nama, ambil, ambang in (("naskah", teks_naskah, AMBANG_NASKAH), ("hook", teks_hook, AMBANG_HOOK)):
        lama = naskah(root, ambil, kecuali)[-JENDELA:]
        if not lama:
            continue
        vektor = embed([ambil(d)] + [t for _, t in lama])
        skor, tugas = max((kosinus(vektor[0], v), tid) for v, (tid, _) in zip(vektor[1:], lama))
        if skor > ambang:
            out.append(f"{nama} terlalu mirip dengan {tugas} (kemiripan {skor:.3f} > {ambang}); ganti sudut cerita, hook, dan kalimatnya")
    return out


def kosinus(a: list[float], b: list[float]) -> float:
    n = math.hypot(*a) * math.hypot(*b)
    return sum(x * y for x, y in zip(a, b)) / n if n else 0.0


def pembuat_embed(root: Path = ROOT) -> Callable[[list[str]], list[list[float]]]:
    from dalang.llm import LLMClient

    return LLMClient("kemiripan", models=[MODEL], root=root).embed


def ukur(root: Path = ROOT, embed: Callable[[list[str]], list[list[float]]] | None = None,
         ambil: Callable[[dict], str] = teks_naskah) -> list[dict]:
    """Untuk tiap naskah (kecuali yang pertama): naskah sebelumnya yang paling mirip dan skornya. `ambil=teks_hook` untuk hook."""
    daftar = naskah(root, ambil)
    if len(daftar) < 2:
        return []
    vektor = (embed or pembuat_embed(root))([t for _, t in daftar])
    out = []
    for i in range(1, len(daftar)):
        skor, j = max((kosinus(vektor[i], vektor[j]), -j) for j in range(max(0, i - JENDELA), i))
        out.append({"id": daftar[i][0], "paling_mirip": daftar[-j][0], "skor": round(skor, 3)})
    return out
