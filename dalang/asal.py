"""Platform chat yang terakhir meminta pekerjaan tiap konten, supaya hasilnya dikirim ke sana (data/bot/asal.json).

Tanpa catatan, hasil dikirim ke semua bot yang aktif. Keputusan atau permintaan dari Panggung menghapus catatannya.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

from dalang import revisi

_GEMBOK = threading.Lock()                    # bot Telegram dan Discord jalan dalam satu proses


def _berkas(root: Path) -> Path:
    return root / "data" / "bot" / "asal.json"


def baca(root: Path) -> dict[str, str]:
    try:
        isi = json.loads(_berkas(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return isi if isinstance(isi, dict) else {}


def catat(root: Path, task_id: str, platform: str) -> None:
    with _GEMBOK:
        revisi.tulis_atomik(_berkas(root), {**baca(root), task_id: platform})


def hapus(root: Path, *ids: str) -> None:
    with _GEMBOK:
        isi = baca(root)
        if any(i in isi for i in ids):
            revisi.tulis_atomik(_berkas(root), {k: v for k, v in isi.items() if k not in ids})


def boleh(isi: dict[str, str], task_id: str, platform: str | None, aktif: list[str] | None = None) -> bool:
    """Apakah bot `platform` perlu mengirim urusan `task_id`. Peminta yang botnya tidak aktif diabaikan."""
    peminta = isi.get(task_id)
    return platform is None or not peminta or peminta == platform or (aktif is not None and peminta not in aktif)
