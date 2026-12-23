"""Metrik "keragaman edit": seberapa mirip komponen dan susunan kode antar-video terakhir, dan apakah resep diulang.

Hanya mengukur (tidak menolak apa pun). Dipakai `dalang keragaman [--n 10]`; hasil ke evals/keragaman/hasil/<tanggal>.json.
Skor 0–100: makin tinggi makin beragam. Komponen kit infrastruktur (waktu, tema) tidak dihitung karena semua video memakainya.
"""
from __future__ import annotations

import difflib
import itertools
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from dalang import resep as resep_mod

ROOT = Path(__file__).resolve().parent.parent
INFRA = {"useData", "useDetik", "waktuKata", "waktuTiapKata", "WARNA", "TINTA", "GARIS", "GAYA", "AMAN", "FONT_ISI", "FONT_JUDUL", "warna",
         "masuk", "keluar", "pop", "lerp", "goyang", "getar", "tepi", "bayang", "sudut", "campur", "gayaHuruf", "type V3"}
IMPOR_KIT_RE = re.compile(r"import\s*\{([^}]*)\}\s*from\s*['\"]([^'\"]*kit[^'\"]*)['\"]")
TAG_RE = re.compile(r"<([A-Z]\w+)")


def _kode(task_id: str, root: Path) -> str:
    f = root / "racik" / "remotion" / "src" / "videos" / task_id
    return "".join(p.read_text(encoding="utf-8", errors="replace") for p in sorted(f.rglob("*.ts*"))) if f.is_dir() else ""


def profil(task_id: str, root: Path = ROOT) -> dict | None:
    kode = _kode(task_id, root)
    if not kode:
        return None
    kit = {x.strip().split(" as ")[0] for m in IMPOR_KIT_RE.finditer(kode) for x in m.group(1).split(",") if x.strip()} - INFRA
    urut = [t for t, _ in itertools.groupby(TAG_RE.findall(kode))]
    return {"id": task_id, "komponen": sorted(kit), "urutan": urut}


def _jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 1.0


def ukur(daftar_id: list[str], root: Path = ROOT, resep_urut: list[str] | None = None) -> dict:
    """Ukur satu daftar video (urut jadwal). `resep_urut` = nama resep tiap video bila tercatat."""
    profil_ = [p for p in (profil(i, root) for i in daftar_id) if p]
    pasang = list(itertools.combinations(profil_, 2))
    jac = [_jaccard(set(a["komponen"]), set(b["komponen"])) for a, b in pasang]
    urut = [difflib.SequenceMatcher(None, a["urutan"], b["urutan"]).ratio() for a, b in pasang]
    pakai = Counter(k for p in profil_ for k in p["komponen"])
    ulang = Counter(k for k, n in pakai.items() if n >= max(3, 0.6 * len(profil_)))      # komponen yang ada di ≥ 60% video
    r = [x for x in (resep_urut or []) if x]
    berturut = sum(1 for a, b in zip(r, r[1:]) if a == b)
    tulang = (sum(len(set(p["komponen"]) & set(ulang)) / len(ulang) for p in profil_) / len(profil_)) if ulang and profil_ else 0.0
    mirip_k = sum(jac) / len(jac) if jac else 0.0
    mirip_u = sum(urut) / len(urut) if urut else 0.0
    # tulang punggung: komponen yang dipakai hampir semua video membuat hasil terasa sama walau kodenya ditulis ulang
    skor = round(100 * (1 - (0.35 * mirip_k + 0.2 * mirip_u + 0.45 * tulang)) - 15 * berturut - (10 if r and len(set(r)) < min(3, len(r)) else 0), 1)
    return {
        "video": [p["id"] for p in profil_], "n": len(profil_), "skor_keragaman": max(0.0, skor),
        "kemiripan_komponen": round(mirip_k, 2), "kemiripan_urutan_tag": round(mirip_u, 2), "porsi_tulang_punggung": round(tulang, 2),
        "komponen_di_mayoritas_video": sorted(ulang), "resep": r, "resep_berurutan_sama": berturut, "resep_berbeda": len(set(r)),
    }


def video_terakhir(root: Path, n: int = 10, board=None) -> tuple[list[str], list[str]]:
    """(id video, resep) n video terakhir yang kodenya ada, urut jadwal."""
    from dalang.board import Board

    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    tugas = [t for t in board.list() if (root / "racik" / "remotion" / "src" / "videos" / t.id).is_dir()]
    tugas = sorted(tugas, key=lambda t: (t.tanggal_tayang or "", t.jam_tayang or ""))[-n:]
    return [t.id for t in tugas], [resep_mod.dari_catatan(t.catatan or "") or "" for t in tugas]


def simpan(hasil: dict, label: str, root: Path = ROOT) -> Path:
    d = root / "evals" / "keragaman" / "hasil"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{datetime.now():%Y-%m-%d}-{label}.json"
    f.write_text(json.dumps({"label": label, **hasil}, ensure_ascii=False, indent=1), encoding="utf-8")
    return f
