"""Rubrik seri Selingan: daftarnya di config/pillars.yaml (`selingan.rubrik`), bukan di kode.

Rubrik `aktif: true` boleh dijadwalkan Kresna. Yang `false` menunggu giliran, tetapi admin tetap bisa memintanya sendiri.
Pilihan rencana tercatat di catatan papan sebagai `[rubrik: <id>]`, sama seperti `[resep: ...]`.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PILAR = "selingan"
CATATAN_RE = re.compile(r"\[rubrik:\s*([\w\-]+)\s*\]")


def semua(root: Path = ROOT) -> dict[str, dict]:
    try:
        d = yaml.safe_load((root / "config" / "pillars.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}
    r = (d.get(PILAR) or {}).get("rubrik") or {}
    return {str(k): v for k, v in r.items() if isinstance(v, dict)}


def aktif(root: Path = ROOT) -> list[str]:
    return [k for k, v in semua(root).items() if v.get("aktif")]


def dari_catatan(catatan: str | None) -> str | None:
    """Penanda terakhir yang berlaku (rencana yang direvisi menambah penanda baru di belakang)."""
    p = CATATAN_RE.findall(catatan or "")
    return p[-1] if p else None


def penanda(id_: str | None) -> str:
    return f" [rubrik: {id_}]" if id_ else ""


def _baris(id_: str, r: dict) -> str:
    sumber = "tanpa fakta: jawabannya lelucon" if r.get("fakta") is False else "wajib fakta bersumber"
    return f"{r.get('nama', id_)} (`{id_}`): {r.get('isi', '-')}. Cara: {r.get('cara', '-')} [{sumber}]"


def info_prompt(id_: str | None, root: Path = ROOT) -> str:
    """Blok konteks Cepot dan Yudistira. Tanpa rubrik terpilih (permintaan admin), semua rubrik diperlihatkan."""
    daftar = semua(root)
    if id_ in daftar:
        return "## RUBRIK SELINGAN\n" + _baris(id_, daftar[id_])
    if not daftar:
        return ""
    return "## RUBRIK SELINGAN (belum ditentukan: pilih satu yang paling cocok)\n" + "\n".join(f"- {_baris(k, v)}" for k, v in daftar.items())
