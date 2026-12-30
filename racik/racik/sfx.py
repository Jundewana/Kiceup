"""Efek suara rekaman untuk partitur musik (pilihan dari paket Sonniss GameAudioGDC 2026 dan paket CC0 Kenney).

`racik/assets/sfx/LICENSES.csv` adalah daftar sekaligus resepnya: jenis bunyi dan berkas asalnya di paket. Potongan
di `rekaman/` tidak di-commit (lisensi melarang membagikan bunyi mentahnya) dan dibuat ulang dengan
`python main.py racik sfx-siapkan`. Yang di `cc0/` domain publik, jadi ikut git dan diubah ke wav saat pertama dipakai. Tanpa potongan itu, partitur memakai bunyi sintesis.
"""

from __future__ import annotations

import csv
import subprocess
from pathlib import Path

from racik import paths

DIR = paths.ASSETS / "sfx"
PAKET = DIR / "paket" / "SFXGame_Sonniss.com-GDC2026-GameAudioBundle5of5"
# buang hening di depan (bunyi jatuh tepat di detiknya), batasi 1,2 dtk, redam ekornya supaya tidak terputus
SARINGAN = ("silenceremove=start_periods=1:start_threshold=-35dB,atrim=0:1.2,"
            "areverse,afade=t=in:d=0.08,areverse")


def _baris(folder: Path) -> list[dict]:
    daftar = folder / "LICENSES.csv"
    if not daftar.exists():
        return []
    with daftar.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def bank(folder: Path = DIR) -> dict[str, list[Path]]:
    """Jenis bunyi → berkas yang tercatat dan sudah ada."""
    out: dict[str, list[Path]] = {}
    for b in _baris(folder):
        p = folder / b["berkas"]
        if p.exists() and p.suffix != ".wav":
            p = _ke_wav(p, folder)
        if p.exists():
            out.setdefault(b["jenis"], []).append(p)
    return out


def _ke_wav(asal: Path, folder: Path) -> Path:
    hasil = folder / "rekaman" / f"cc0_{asal.stem}.wav"
    if not hasil.exists():
        hasil.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(asal), "-af", SARINGAN, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(hasil)], check=False)
    return hasil


def siapkan(paket: Path = PAKET, folder: Path = DIR) -> tuple[list[str], list[str]]:
    """Potong bunyi tercatat dari paket → (berkas yang dibuat, asal yang tidak ditemukan)."""
    dibuat, hilang = [], []
    for b in _baris(folder):
        if b["berkas"].startswith("cc0/"):
            continue
        asal = paket / b["asal"]
        if not asal.exists():
            hilang.append(b["asal"])
            continue
        hasil = folder / b["berkas"]
        hasil.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(asal), "-af", SARINGAN,
                        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(hasil)], check=True)
        dibuat.append(b["berkas"])
    return dibuat, hilang
