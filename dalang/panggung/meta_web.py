"""Halaman Sambungan: status Instagram dan Facebook yang memakai jalur langsung ke Meta (hanya membaca). Token tidak pernah dikirim ke halaman."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Mapping

import httpx
from fastapi import FastAPI

from dalang import facebook, gatotkaca, kiriman

SEGAR_DETIK = 60
KUNCI_IG = ("IG_TARGET", "IG_TEST_USER_ID", "IG_USER_ID", "IG_TEST_ACCESS_TOKEN", "IG_ACCESS_TOKEN")
KOSONG = {"tersambung": False, "akun": [], "siap": False, "masalah": ""}


def segarkan_instagram(root: Path, env: Mapping[str, str], http: httpx.Client | None = None, umur: float = kiriman.SEGAR_KANAL,
                       kini: float | None = None) -> dict:
    if not (env.get("IG_TEST_ACCESS_TOKEN") or env.get("IG_ACCESS_TOKEN")):
        return {"kanal": {}, "galat": "", "waktu": 0}
    return kiriman.segarkan(root, "instagram", lambda: gatotkaca.keadaan(env, http or httpx.Client(timeout=30), root), umur=umur, kini=kini,
                            rahasia={n: env.get(n) or "" for n in KUNCI_IG}, daftar={"instagram": gatotkaca.akun_terdaftar(root, "instagram")})


def pasang(app: FastAPI, root: Path, http: Callable[[], httpx.Client]) -> None:
    @app.get("/api/meta")
    def status():
        env = kiriman.env_segar(root)
        satu = lambda p, nama, d, sakelar, kurang: {
            "id": p, "nama": nama, "terdaftar": gatotkaca.akun_terdaftar(root, p), "galat": d.get("galat") or "",
            "otomatis": (env.get(sakelar) or "1").strip() != "0", **KOSONG, **({} if d.get("waktu") else {"masalah": kurang}), **(d.get("kanal") or {})}
        isi = {"instagram": lambda: satu("instagram", "Instagram", segarkan_instagram(root, env, http(), SEGAR_DETIK), "GATOTKACA_OTOMATIS",
                                         "Isi dulu IG_USER_ID dan IG_ACCESS_TOKEN di .env."),
               "facebook": lambda: satu("facebook", "Facebook", facebook.segarkan(root, env=env, http=http(), umur=SEGAR_DETIK),
                                        "FACEBOOK_OTOMATIS", f"Token Facebook belum ada. {facebook.CARA_TOKEN}")}
        return {"platform": [f() for p, f in isi.items() if gatotkaca.jalur(root, p) == "langsung"]}
