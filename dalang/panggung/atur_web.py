"""Halaman Atur: minta perubahan pengaturan ke Claude, lihat bedanya, lalu terapkan atau buang (dalang/atur.py, dalang/gambar_tokoh.py)."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from dalang import atur, gambar_tokoh


def pasang(app: FastAPI, root: Path, jaga_tulis: Callable) -> None:
    lengkap = lambda d: {**d, "gambar": gambar_tokoh.keadaan(root)}

    async def kerja(request: Request, aksi: Callable[[dict], dict]) -> dict:
        jaga_tulis(request)
        try:
            d = await request.json()
        except ValueError:
            d = None
        if not isinstance(d, dict):
            raise HTTPException(422, "Isinya harus objek JSON.")
        try:
            return lengkap(await run_in_threadpool(aksi, d))
        except (atur.AturGagal, gambar_tokoh.GambarGagal) as e:
            raise HTTPException(409, str(e)) from None

    @app.get("/api/atur")
    def keadaan():
        return lengkap(atur.keadaan(root))

    @app.get("/api/atur/gambar.png")
    def gambar():
        p = gambar_tokoh.berkas_gambar(root)
        if not p.is_file():
            raise HTTPException(404)
        return FileResponse(p, media_type="image/png", headers={"Cache-Control": "no-store"})

    @app.post("/api/atur/minta")
    async def minta(request: Request):
        return await kerja(request, lambda d: atur.minta(str(d.get("pesan") or ""), root))

    @app.post("/api/atur/putuskan")
    async def putuskan(request: Request):
        return await kerja(request, lambda d: atur.putuskan(str(d.get("id") or ""), d.get("terapkan") is True, root))

    @app.post("/api/atur/urungkan")
    async def urungkan(request: Request):
        return await kerja(request, lambda d: atur.urungkan(root))

    @app.post("/api/atur/gambar")
    async def mulai_gambar(request: Request):
        return await kerja(request, lambda d: (gambar_tokoh.mulai(str(d.get("id") or ""), str(d.get("catatan") or ""), root), atur.keadaan(root))[1])

    @app.post("/api/atur/gambar/putuskan")
    async def putuskan_gambar(request: Request):
        return await kerja(request, lambda d: gambar_tokoh.putuskan(d.get("pakai") is True, root))
