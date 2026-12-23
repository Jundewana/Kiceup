"""Halaman Sambungan: status TikTok dan Facebook lewat Buffer (hanya membaca). Kunci Buffer tidak pernah dikirim ke halaman."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

import httpx
from dotenv import dotenv_values
from fastapi import FastAPI

from dalang import buffer, gatotkaca

SEGAR_DETIK = 60


def pasang(app: FastAPI, root: Path, http: Callable[[], httpx.Client]) -> None:
    @app.get("/api/buffer")
    def status():
        env = {**os.environ, **{k: v for k, v in dotenv_values(root / ".env").items() if v}}
        d = buffer.segarkan(root, env=env, http=http(), umur=SEGAR_DETIK)
        kosong = {"tersambung": False, "akun": [], "siap": False, "masalah": ""}
        return {"kunci": buffer.ada_kunci(env), "galat": d.get("galat") or "",
                "otomatis": (env.get("BUFFER_OTOMATIS") or "1").strip() != "0",
                "platform": [{"id": p, "nama": nama, "terdaftar": gatotkaca.akun_terdaftar(root, p), **kosong,
                              **((d.get("kanal") or {}).get(p) or {})} for p, nama in buffer.PLATFORM.items()]}
