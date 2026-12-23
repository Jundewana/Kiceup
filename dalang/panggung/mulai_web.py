"""Halaman Mulai: login Claude, kunci, dan akun tujuan unggah, supaya orang awam tidak perlu menyunting berkas.

Nilai kunci hanya masuk (diperiksa, lalu ditulis ke .env); tidak pernah dikirim balik ke halaman.
"""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from typing import Callable

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from dalang import buffer, claude_teks, gatotkaca, kiriman, pendaftaran, youtube

KUNCI_SAH = re.compile(r"[A-Za-z0-9_\-./+=~]{10,400}")
PROGRAM = {"node": "Node.js", "ffmpeg": "FFmpeg", "ffprobe": "FFprobe"}


def _coba(http: httpx.Client, alamat: str, kepala: dict, nama: str) -> None:
    try:
        r = http.get(alamat, headers=kepala)
    except httpx.HTTPError:
        raise HTTPException(502, f"{nama} tidak bisa dihubungi. Periksa internet.") from None
    if r.status_code >= 400:
        raise HTTPException(422, f"{nama} menolak kunci ini. Salin ulang kuncinya.")


def _cek_buffer(http: httpx.Client, nilai: str) -> None:
    try:
        buffer.kanal({buffer.KUNCI: nilai}, http)
    except buffer.BufferGagal as e:
        raise HTTPException(422, str(e)) from None


KUNCI: dict[str, Callable[[httpx.Client, str], None]] = {
    buffer.KUNCI: _cek_buffer,
    "GEMINI_API_KEY": lambda h, v: _coba(h, "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1", {"x-goog-api-key": v}, "Google"),
    "GROQ_API_KEY": lambda h, v: _coba(h, "https://api.groq.com/openai/v1/models", {"Authorization": f"Bearer {v}"}, "Groq"),
}


def pasang(app: FastAPI, root: Path, jaga_tulis: Callable, http: Callable[[], httpx.Client]) -> None:
    masuk: dict = {}

    @app.get("/api/mulai")
    def keadaan():
        env = kiriman.env_segar(root)
        terisi = {n: bool((env.get(n) or "").strip()) for n in KUNCI} | {buffer.KUNCI: buffer.ada_kunci(env)}
        return {"claude": claude_teks.status(), "kunci": terisi,
                "program": [{"nama": n, "ada": shutil.which(p) is not None} for p, n in PROGRAM.items()]
                + [{"nama": "Mesin video", "ada": (root / "racik" / "remotion" / "node_modules" / "remotion").is_dir()}],
                "platform": [{"id": p, "nama": n, "akun": gatotkaca.akun_terdaftar(root, p), "jalur": gatotkaca.jalur(root, p)}
                             for p, n in buffer.PLATFORM.items()]}

    @app.get("/api/mulai/kanal")
    def kanal():
        """Akun yang sudah disambungkan di Buffer, untuk dipilih."""
        env = kiriman.env_segar(root)
        if not buffer.ada_kunci(env):
            return {"kanal": []}
        try:
            daftar = buffer.kanal(env, http())
        except buffer.BufferGagal as e:
            raise HTTPException(502, str(e)) from None
        return {"kanal": [{"platform": k["service"], "nama": str(k.get("displayName") or k.get("name") or "?"),
                           "handle": str(k.get("name") or k.get("displayName") or ""), "putus": bool(k.get("isDisconnected") or k.get("isLocked"))}
                          for k in daftar]}

    async def isi(request: Request) -> dict:
        jaga_tulis(request)
        try:
            d = await request.json()
        except ValueError:
            d = None
        if not isinstance(d, dict):
            raise HTTPException(422, "Isinya harus objek JSON.")
        return d

    @app.post("/api/mulai/claude")
    async def claude_masuk(request: Request):
        await isi(request)
        lama = masuk.get("proses")
        if lama is None or lama.poll() is not None:
            try:
                masuk["proses"] = await run_in_threadpool(claude_teks.buka_masuk)
            except claude_teks.ClaudeGagal as e:
                raise HTTPException(409, str(e)) from None
        return {"dibuka": True}

    @app.post("/api/mulai/kunci")
    async def simpan_kunci(request: Request):
        d = await isi(request)
        nama, nilai = str(d.get("nama") or ""), str(d.get("nilai") or "").strip()
        if nama not in KUNCI:
            raise HTTPException(422, "Kunci ini tidak diatur dari sini.")
        if not KUNCI_SAH.fullmatch(nilai):
            raise HTTPException(422, "Bentuk kuncinya tidak sah. Salin utuh, tanpa spasi atau tanda kutip.")
        await run_in_threadpool(KUNCI[nama], http(), nilai)
        youtube._simpan_env(root / ".env", {nama: nilai})
        os.environ[nama] = nilai                                   # pekerja mewarisi lingkungan server
        return {"tersimpan": True}

    @app.post("/api/mulai/akun")
    async def simpan_akun(request: Request):
        d = await isi(request)
        platform, akun, jalur = (str(d.get(n) or "") for n in ("platform", "akun", "jalur"))
        try:
            await run_in_threadpool(pendaftaran.simpan, root, platform, akun, jalur)
        except pendaftaran.PendaftaranGagal as e:
            raise HTTPException(422, str(e)) from None
        return {"tersimpan": True}
