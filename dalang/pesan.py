"""Satu model pesan netral, dirender ke tiap aplikasi. Isi disusun sekali; adapter hanya mengurus bentuknya.

Tidak mengimpor pustaka bot, jadi bisa diuji dan dipratinjau (`dalang bot --contoh-render`) tanpa jaringan.
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from typing import Protocol

IKON_NADA = {"info": "ℹ️", "kerja": "⏳", "tunggu": "🟡", "sukses": "✅", "gagal": "❌"}
WARNA_DISCORD = {"info": 0x5B6770, "kerja": 0x4C9AFF, "tunggu": 0xF2B134, "sukses": 0x3FB950, "gagal": 0xE5534B}


@dataclass(frozen=True)
class Pesan:
    judul: str
    baris: tuple[str, ...] = ()
    nada: str = "info"                  # warna Discord dan ikon: info | kerja | tunggu | sukses | gagal
    kaki: str = ""                      # keterangan kecil di bawah


class Adapter(Protocol):
    """Antarmuka tiap aplikasi. WhatsApp belum dibuat: tombolnya hanya boleh 3, jadi `baris` harus sudah jelas tanpa tombol."""

    maks_tombol: int

    def render(self, p: Pesan) -> object: ...


def ke_teks(p: Pesan) -> str:
    """Bentuk polos: cadangan bila format kaya ditolak, dan yang dicatat di ingatan percakapan."""
    return "\n".join([f"{IKON_NADA[p.nada]} {p.judul}", *p.baris, *([p.kaki] if p.kaki else [])])


def ke_telegram(p: Pesan) -> str:
    """HTML Telegram; semua isi di-escape."""
    isi = [f"{IKON_NADA[p.nada]} <b>{html.escape(p.judul)}</b>", *(html.escape(b) for b in p.baris)]
    if p.kaki:
        isi.append(f"<i>{html.escape(p.kaki)}</i>")
    return "\n".join(isi)


def ke_discord(p: Pesan) -> dict:
    """Muatan embed (`discord.Embed.from_dict`)."""
    d = {"title": f"{IKON_NADA[p.nada]} {p.judul}"[:256], "color": WARNA_DISCORD[p.nada]}
    if p.baris:
        d["description"] = "\n".join(p.baris)[:4000]
    if p.kaki:
        d["footer"] = {"text": p.kaki[:2000]}
    return d
