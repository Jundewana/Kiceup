"""Halaman Sambungan: status platform yang lewat Buffer (hanya membaca). Kunci Buffer tidak pernah dikirim ke halaman."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import httpx
from fastapi import FastAPI

from dalang import buffer, gatotkaca, kiriman

SEGAR_DETIK = 15 * 60          # Buffer gratis membatasi permintaan per bulan


def pasang(app: FastAPI, root: Path, http: Callable[[], httpx.Client]) -> None:
    @app.get("/api/buffer")
    def status():
        env = kiriman.env_segar(root)
        d = buffer.segarkan(root, env=env, http=http(), umur=SEGAR_DETIK)
        kosong = {"tersambung": False, "akun": [], "siap": False,
                  "masalah": "" if buffer.ada_kunci(env) else "Kunci Buffer belum diisi. Sambungkan di halaman Mulai."}
        return {"platform": [{"id": p, "nama": nama, "galat": d.get("galat") or "", "otomatis": (env.get("BUFFER_OTOMATIS") or "1").strip() != "0",
                              "terdaftar": gatotkaca.akun_terdaftar(root, p), **kosong,
                              **((d.get("kanal") or {}).get(p) or {})} for p, nama in buffer.lewat_buffer(root).items()]}
