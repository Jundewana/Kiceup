"""Pemeriksaan isi bersama (Perencana, Kreatif, QA).

Skit dan lore adalah fiksi: harga, angka, dan klaim ngawur tokohnya bebas. Yang dijaga program:
- placeholder yang belum diisi ([HARGA], [ISI], [NAMA ...]);
- instansi atau pejabat nyata, supaya fiksi tidak terbaca sebagai tuduhan;
- seri `fakta` dan `selingan`: angka hanya boleh yang tercatat, beserta sumbernya, di config/fakta.yaml.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from dalang.schemas import PILAR_FAKTA

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDER_RE = re.compile(r"\[(?:HARGA|ISI|NAMA|N\])", re.I)
INSTANSI_RE = re.compile(r"\b(dinas|pemkab|pemkot|pemda|pemerintah kabupaten|pemerintah kota|sd negeri|smp negeri|sma negeri|bupati|wali ?kota"
                         r"|gubernur|menteri|kementerian|presiden|dpr|polri|polsek|polres|tni|rsud)\b", re.I)

NOMOR_SAJA_RE = re.compile(r"\s*\d{1,2}(?:[.)]|\s*/\s*\d{1,2})?\s*")                 # elemen desain "1" atau "2/5": penomoran
PENOMORAN_RE = re.compile(r"(?m)^\s*\d{1,2}[.)]\s")                                  # "1. Cek rem": urutan, bukan klaim
NOMOR_POTONGAN_RE = re.compile(r"((?:^|/)\s*)[1-9](?=\s*(?:/|$))")                  # nomor urut carousel/poster: potongan dipisah " / "
ANGKA_RE = re.compile(r"\d+(?:[.,:]\d+)*\s*%?")
_BILANGAN = r"(?:satu|dua|tiga|empat|lima|enam|tujuh|delapan|sembilan|sepuluh|sebelas|seratus|seribu)"
ANGKA_KATA_RE = re.compile(rf"\b{_BILANGAN}(?:\s+(?:belas|puluh|ratus|ribu))?\s+(?:menit|jam|hari|tahun|km|kilometer|meter|kilogram|persen|ribu|juta|miliar)\b", re.I)


def fakta_terverifikasi(root: Path = ROOT) -> list[dict]:
    """Isi config/fakta.yaml yang punya teks dan sumber. Tanpa sumber = belum terverifikasi, jadi tidak dihitung."""
    try:
        d = yaml.safe_load((root / "config" / "fakta.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return []
    return [f for f in d.get("terverifikasi") or [] if isinstance(f, dict) and f.get("teks") and f.get("sumber")]


def cek_angka(teks: str, sah: str) -> list[str]:
    """Angka di `teks` yang tidak tertulis di `sah` (bersama kata sesudahnya)."""
    if NOMOR_SAJA_RE.fullmatch(teks):
        return []
    sah = sah.lower()
    t = re.sub(r"(?m)^halaman \d+:", " ", teks.lower())                            # label halaman buatan program
    t = re.sub(r"[#@][\w.]+", " ", t)                                              # hashtag dan akun
    t = PENOMORAN_RE.sub(" ", t)
    t = NOMOR_POTONGAN_RE.sub(lambda m: m.group(1), t)
    asing = [m.group(0) for m in ANGKA_KATA_RE.finditer(t) if m.group(0) not in sah]
    for m in ANGKA_RE.finditer(t):
        angka = m.group(0).strip()
        sesudah = re.match(r"\s*([a-z]+)", t[m.end():])
        pasangan = rf"(?<!\d){re.escape(angka)}\s*{re.escape(sesudah.group(1))}" if sesudah else rf"(?<!\d){re.escape(angka)}(?!\d)"
        if not re.search(pasangan, sah):
            asing.append(f"{angka} {sesudah.group(1)}" if sesudah else angka)
    return asing


def cek_teks(teks: str, root: Path = ROOT, *, konteks: str = "", angka: bool = True, pilar: str = "") -> list[str]:
    """Daftar pelanggaran di satu teks (kosong = aman). Angka hanya diperiksa untuk PILAR_FAKTA (fakta, selingan); `angka=False` untuk teks
    internal yang tidak dibaca penonton (judul kerja, deskripsi gambar)."""
    pre = f"{konteks}: " if konteks else ""
    out = []
    if PLACEHOLDER_RE.search(teks):
        out.append(f"{pre}memuat placeholder ({teks[:60]!r})")
    for m in INSTANSI_RE.finditer(teks):
        out.append(f"{pre}menyebut instansi/pejabat nyata '{m.group(1)}'; pakai tokoh rekaan")
    if angka and pilar in PILAR_FAKTA:
        sah = " ".join(str(f["teks"]) for f in fakta_terverifikasi(root))
        if asing := cek_angka(teks, sah):
            out.append(f"{pre}angka tanpa sumber di config/fakta.yaml: {', '.join(asing[:3])}")
    return out
