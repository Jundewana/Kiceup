"""Halaman Sambungan: login YouTube dan status kanalnya dari Panggung (keputusan operator 22 Des 2026).

Sama dengan `dalang youtube-masuk`, hanya Google mengalihkan kembali ke server Panggung. Kanal ditampilkan dulu; token baru
ditulis ke .env sesudah operator membenarkan bahwa itu kanal tes. Token dan kode login tidak pernah dikirim ke halaman.
"""
from __future__ import annotations

import os
import secrets
import time
from pathlib import Path
from typing import Callable

import httpx
from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse

from dalang import gatotkaca, youtube

BERLAKU_DETIK = 600      # login yang dimulai tetapi tidak diselesaikan, dan hasil yang belum dibenarkan
SEGAR_DETIK = 300        # status kanal ditanyakan ulang ke Google paling sering tiap 5 menit
BALIK = "/youtube/balik"


def pasang(app: FastAPI, root: Path, jaga_tulis: Callable, host_boleh: tuple[str, ...], http: Callable[[], httpx.Client]) -> None:
    menunggu: dict[str, tuple[str, str, float]] = {}       # state → (pembukti PKCE, alamat balik, waktu)
    baru: dict = {}                                        # hasil login yang menunggu dibenarkan
    cache: dict = {}
    galat: list[str] = []

    def env() -> dict:
        # .env di atas lingkungan proses: di situlah login menulis
        return {**os.environ, **{k: v for k, v in dotenv_values(root / ".env").items() if v}}

    def kanal(e: dict) -> dict:
        kunci = (e.get("YOUTUBE_REFRESH_TOKEN"), e.get("YOUTUBE_CHANNEL_ID"))
        if cache.get("kunci") != kunci or time.time() - cache.get("waktu", 0) > SEGAR_DETIK:
            try:
                isi = {"tersambung": True, **youtube.keadaan(e, http(), root)}
            except youtube.YouTubeGagal as x:
                isi = {"tersambung": False, "masalah": str(x)}
            except httpx.HTTPError:
                return {"tersambung": False, "masalah": "Google tidak bisa dihubungi. Periksa internet."}
            cache.update(kunci=kunci, waktu=time.time(), isi=isi)
        return cache["isi"]

    @app.get("/api/youtube")
    def status():
        e = env()
        siap = bool(e.get("client_id_yt") and e.get("client_secret_yt"))
        masuk = siap and bool(e.get("YOUTUBE_REFRESH_TOKEN") and e.get("YOUTUBE_CHANNEL_ID"))
        calon = baru if baru and time.time() - baru["waktu"] < BERLAKU_DETIK else {}
        return {"siap": siap, "jalur": gatotkaca.jalur(root, "youtube"), "privasi": (e.get("YOUTUBE_PRIVASI") or "private").strip().lower(),
                "otomatis": (e.get("YOUTUBE_OTOMATIS") or "1").strip() != "0",
                **(kanal(e) if masuk else {"tersambung": False}),
                "calon": {"nama": calon["nama"], "handle": calon["handle"]} if calon else None,
                "galat": galat[-1] if galat else ""}

    @app.post("/api/youtube/masuk")
    async def masuk(request: Request):
        jaga_tulis(request)
        e = env()
        if not (e.get("client_id_yt") and e.get("client_secret_yt")):
            raise HTTPException(409, "client_id_yt dan client_secret_yt belum diisi di .env.")
        keadaan, pembukti = secrets.token_urlsafe(16), secrets.token_urlsafe(48)
        balik = f"http://localhost:{request.url.port or 80}{BALIK}"
        for lama in [k for k, v in menunggu.items() if time.time() - v[2] > BERLAKU_DETIK]:
            del menunggu[lama]
        menunggu[keadaan] = (pembukti, balik, time.time())
        galat.clear()
        return {"alamat": youtube.alamat_izin(e["client_id_yt"], balik, keadaan, pembukti)}

    @app.get(BALIK)
    def kembali(request: Request, state: str = "", code: str = "", error: str = ""):
        if request.url.hostname not in host_boleh:
            raise HTTPException(403, "Hanya dari Panggung lokal.")
        cocok = menunggu.pop(state, None)                  # state sekali pakai: alamat balik palsu tidak berbuat apa pun
        if not cocok or time.time() - cocok[2] > BERLAKU_DETIK:
            raise HTTPException(403, "Login ini tidak dimulai dari Panggung atau sudah kedaluwarsa. Ulangi dari halaman Sambungan.")
        galat.clear()
        baru.clear()
        if error or not code:
            galat.append(f"Login tidak selesai ({error or 'tanpa kode'}).")
        else:
            try:
                baru.update(youtube.tukar(root, env=env(), http=http(), kode=code, balik=cocok[1], pembukti=cocok[0]), waktu=time.time())
            except youtube.YouTubeGagal as x:
                galat.append(str(x))
            except httpx.HTTPError:
                galat.append("Google tidak bisa dihubungi. Periksa internet.")
        return RedirectResponse("/#sambungan", status_code=303)

    @app.post("/api/youtube/simpan")
    async def simpan(request: Request):
        jaga_tulis(request)
        try:
            pakai = (await request.json())["pakai"] is True
        except (ValueError, KeyError, TypeError):
            raise HTTPException(422, "Isi: pakai (true atau false).")
        if not baru or time.time() - baru["waktu"] > BERLAKU_DETIK:
            raise HTTPException(409, "Tidak ada login yang menunggu. Ulangi login.")
        if pakai:
            os.environ.update(youtube.simpan_login(root, baru))     # pekerja unggah mewarisi lingkungan server
            cache.clear()
        baru.clear()
        return {"tersimpan": pakai}
