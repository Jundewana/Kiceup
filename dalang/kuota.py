"""Batas pemakaian Claude (jendela 5 jam atau mingguan) bukan kegagalan pekerjaan.

Claude Code tanpa layar menjawab "You've hit your 5-hour limit · resets 5:10pm (Asia/Jakarta)" saat kuota Pro habis. Pekerja video,
gambar, dan rencana lalu mengembalikan pekerjaan ke antrean (berkas dipulihkan), mencatat jeda di data/logs/kuota.json, dan berhenti;
Panggung menyebut jam pulihnya dan menjalankan antrean lagi sendiri (`lanjutkan`). Eval berhenti rapi tanpa mencatat skor.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

MENIT_BAWAAN = 30           # waktu pulih tak terbaca dari pesan: tunggu sekian menit
POLA = re.compile(r"hit your (?:[\w-]+ )*limit|limit reached|reached your (?:[\w-]+ )*limit|out of (?:extra )?usage", re.I)
EPOCH = re.compile(r"limit reached\|(\d{9,11})", re.I)
RESET = re.compile(r"resets?\s+(?:(?P<bln>[A-Za-z]{3,9})\.?\s+(?P<tgl>\d{1,2}),?\s+)?(?P<jam>\d{1,2})(?::(?P<mnt>\d{2}))?\s*(?P<ap>am|pm)"
                   r"(?:\s*\((?P<zona>[^)]+)\))?", re.I)
BULAN_EN = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
BULAN_ID = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


class KuotaHabis(Exception):
    """Kuota Claude habis. `pulih` = perkiraan waktu pulih (detik epoch) bila terbaca dari pesannya."""

    def __init__(self, pesan: str, pulih: float | None = None) -> None:
        super().__init__(pesan)
        self.pulih = pulih


# ---------------------------------------------------------------- mengenali pesan
def _zona(nama: str | None):
    if not nama:
        return None
    if nama.strip() == "Asia/Jakarta":                     # Windows tanpa paket tzdata tidak mengenalnya
        return timezone(timedelta(hours=7))
    try:
        return ZoneInfo(nama.strip())
    except Exception:  # noqa: BLE001
        return None                                        # zona tak dikenal: pakai jam komputer ini


def waktu_pulih(teks: str, kini: float | None = None) -> float | None:
    kini = kini or time.time()
    if m := EPOCH.search(teks):
        return float(m.group(1))
    m = RESET.search(teks)
    if not m:
        return None
    zona = _zona(m.group("zona"))
    sekarang = datetime.fromtimestamp(kini, zona) if zona else datetime.fromtimestamp(kini)
    jam = int(m.group("jam")) % 12 + (12 if m.group("ap").lower() == "pm" else 0)
    mnt = int(m.group("mnt") or 0)
    bulan = BULAN_EN.index(m.group("bln")[:3].lower()) + 1 if m.group("bln") and m.group("bln")[:3].lower() in BULAN_EN else None
    if bulan:
        target = sekarang.replace(month=bulan, day=int(m.group("tgl")), hour=jam, minute=mnt, second=0, microsecond=0)
        if target <= sekarang:
            target = target.replace(year=target.year + 1)
    else:
        target = sekarang.replace(hour=jam, minute=mnt, second=0, microsecond=0)
        if target <= sekarang:
            target += timedelta(days=1)
    return target.timestamp()


def deteksi(teks: str, kini: float | None = None) -> KuotaHabis | None:
    """KuotaHabis bila `teks` (jawaban Claude Code) menyatakan batas pemakaian tercapai; galat lain → None."""
    if not teks or not POLA.search(teks):
        return None
    return KuotaHabis(teks.strip()[:300], waktu_pulih(teks, kini))


def pesan_tunggu(pulih: float | None, kini: float | None = None) -> str:
    if pulih is None:
        return "Kuota kerja habis; coba lagi nanti."
    t, sekarang = datetime.fromtimestamp(pulih), datetime.fromtimestamp(kini or time.time())
    hari = "" if t.date() == sekarang.date() else f"{t.day} {BULAN_ID[t.month - 1]} "
    return f"Kuota kerja habis. Dilanjutkan otomatis sekitar {hari}{t:%H.%M}."


# ---------------------------------------------------------------- jeda bersama semua pekerja
def _berkas(root: Path) -> Path:
    return root / "data" / "logs" / "kuota.json"


def _baca(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def catat(root: Path, pulih: float | None, kini: float | None = None) -> float:
    """Catat jeda sampai `pulih` (tak terbaca atau sudah lewat → MENIT_BAWAAN dari sekarang). Mengembalikan waktu pulih yang dipakai."""
    kini = kini or time.time()
    if pulih is None or pulih <= kini:
        pulih = kini + MENIT_BAWAAN * 60
    p = _berkas(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"pulih": pulih, "dilanjutkan": False}), encoding="utf-8")
    return pulih


def jeda_berkas(p: Path, kini: float | None = None) -> float | None:
    pulih = float(_baca(p).get("pulih") or 0)
    return pulih if pulih > (kini or time.time()) else None


def jeda(root: Path, kini: float | None = None) -> float | None:
    """Waktu pulih bila kuota sedang habis, selain itu None."""
    return jeda_berkas(_berkas(root), kini)


def pulih_terakhir(root: Path) -> float:
    return pulih_berkas(_berkas(root))


def pulih_berkas(p: Path) -> float:
    return float(_baca(p).get("pulih") or 0)


def lanjutkan(root: Path, mulai_video: Callable[[Path], object], mulai_cepat: Callable[[Path], object], kini: float | None = None) -> bool:
    """Sesudah kuota pulih, nyalakan pekerja sekali saja. True bila dinyalakan."""
    kini = kini or time.time()
    p = _berkas(root)
    isi = _baca(p)
    if not isi or isi.get("dilanjutkan") or float(isi.get("pulih") or 0) > kini:
        return False
    p.write_text(json.dumps({**isi, "dilanjutkan": True}), encoding="utf-8")
    mulai_video(root)
    mulai_cepat(root)
    return True
