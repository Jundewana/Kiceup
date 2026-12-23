"""Menulis config/akun_saya.yaml: akun mana yang boleh diunggahi dari komputer ini, dan lewat jalur mana.

Hanya halaman Mulai (keputusan pengguna sendiri) yang memanggilnya; agen tidak pernah. Pembacanya gatotkaca.akun_terdaftar dan .jalur.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path

import yaml

from dalang import buffer, gatotkaca

NAMA_SAH = re.compile(r"[\w.\-&' ]{1,100}")
KEPALA = "# Akun tempat komputer ini mengunggah. Tidak ikut git. Diatur lewat halaman Mulai.\n"


class PendaftaranGagal(Exception):
    pass


def ulang(kerja):
    """Windows menolak sesaat bila berkas dibaca tepat saat sedang diganti: coba lagi sebentar, bukan dianggap kosong atau gagal."""
    for _ in range(20):
        try:
            return kerja()
        except PermissionError:
            time.sleep(0.02)
    return kerja()


def tulis_teks(p: Path, teks: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    sementara = p.with_name(p.name + ".baru")
    sementara.write_bytes(teks.encode("utf-8"))
    ulang(lambda: os.replace(sementara, p))


def simpan(root: Path, platform: str, akun: str, jalur: str) -> None:
    """Daftarkan satu akun (kosong = lepaskan). Platform lain tidak berubah."""
    akun = akun.strip().lstrip("@")
    if platform not in buffer.PLATFORM:
        raise PendaftaranGagal("Platformnya tidak dikenal.")
    if jalur not in gatotkaca.JALUR or (platform == "tiktok" and jalur != "buffer"):
        raise PendaftaranGagal("TikTok hanya bisa lewat Buffer." if platform == "tiktok" else "Jalurnya harus buffer atau langsung.")
    if akun and not NAMA_SAH.fullmatch(akun):
        raise PendaftaranGagal("Nama akunnya tidak sah.")
    if akun and platform == "facebook" and jalur == "langsung" and not akun.isdigit():
        raise PendaftaranGagal("Untuk jalur langsung, isi ID Halaman Facebook (angka).")
    p = root / "config" / gatotkaca.AKUN_SAYA
    try:
        d = yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else {}
        d = {} if d is None else d
        if not isinstance(d, dict) or not all(isinstance(d.get(b) or {}, dict) for b in ("akun_unggah", "jalur_unggah")):
            raise ValueError
    except (OSError, ValueError, yaml.YAMLError):
        raise PendaftaranGagal(f"config/{gatotkaca.AKUN_SAYA} rusak; perbaiki atau hapus dulu berkasnya.") from None
    d["akun_unggah"] = {**(d.get("akun_unggah") or {}), platform: akun}
    d["jalur_unggah"] = {**(d.get("jalur_unggah") or {}), platform: jalur}
    tulis_teks(p, KEPALA + yaml.safe_dump(d, allow_unicode=True, sort_keys=False))
