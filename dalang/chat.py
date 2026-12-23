"""Bahasa bebas dari chat (tahap 2): satu pesan admin → satu niat terstruktur (Niat).

Model (Gemini gratis lewat dalang/llm.py) hanya MEMAHAMI pesan; ia tidak menjalankan apa pun. Aksi yang mungkin adalah daftar putih
`AKSI`, selebihnya `lainnya`. Program (perintah.py) yang menjalankan niat itu, dan yang memakai kuota Claude selalu ditanya dulu
lewat tombol. Tidak ada aksi untuk menyetujui, memposting, menghapus, atau menjalankan terminal.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from dalang import senin
from dalang.llm import LLMClient, LLMError

ROOT = Path(__file__).resolve().parent.parent
MAKS_CATATAN = 1500
MAKS_PESAN = 2000

AKSI = ("susun_minggu", "status", "status_pekerjaan", "buat_konten", "setujui", "naskah", "video", "edit", "ulang", "kirim",
        "bantuan", "lainnya")
ID_RE = re.compile(r"T\d{2}-\d{2}")
TAHUN_RE = re.compile(r"(?<!\d)20\d{2}(?!\d)")
MINGGU_RE = re.compile(r"(?<!\d)[wW]?\s*(\d{1,2})\b")


class PesanTakPaham(Exception):
    """Model tidak tersedia atau jawabannya tidak bisa dipakai."""


class Niat(BaseModel):
    aksi: Literal["susun_minggu", "status", "status_pekerjaan", "buat_konten", "setujui", "naskah", "video", "edit", "ulang",
                  "kirim", "bantuan", "lainnya"]
    minggu: str | None = None
    id: str | None = None
    riset: bool = True
    footage_asli: int | None = Field(default=None, ge=0, le=14)
    catatan: str = ""
    jawaban: str = ""
    sumber: Literal["folder", "unggah", "animasi"] | None = None       # aksi video: klip dari mana (animasi = tanpa footage)
    suara: Literal["tts", "manusia"] | None = None                     # aksi video: Edge TTS atau rekaman suara manusia
    gaya: str | None = None                                            # aksi video/edit: gaya visual animasi yang disebut admin

    @field_validator("gaya", mode="before")
    @classmethod
    def _gaya(cls, v) -> str | None:
        """Nama gaya apa adanya dari model (dicocokkan ke kit/gaya.json oleh perintah); yang bukan kata biasa dianggap tidak disebut."""
        s = str(v or "").strip().lower()
        return s if re.fullmatch(r"[a-z][a-z\- ]{0,29}", s) and s not in ("null", "none") else None

    @field_validator("sumber", "suara", mode="before")
    @classmethod
    def _pilihan(cls, v, info) -> str | None:
        """Nilai di luar pilihan (atau 'null' sebagai teks) dianggap tidak disebut, bukan galat: pesannya tetap dipahami."""
        boleh = {"sumber": ("folder", "unggah", "animasi"), "suara": ("tts", "manusia")}[info.field_name]
        v = str(v or "").strip().lower()
        return v if v in boleh else None

    @field_validator("id")
    @classmethod
    def _id(cls, v: str | None) -> str | None:
        m = ID_RE.search((v or "").upper())
        return m.group(0) if m else None

    @field_validator("catatan", "jawaban", mode="before")
    @classmethod
    def _teks(cls, v) -> str:
        return " ".join(str(v or "").split())[:MAKS_CATATAN]

    @field_validator("riset", mode="before")
    @classmethod
    def _riset(cls, v) -> bool:
        return True if v is None else bool(v)


def minggu_iso(sebut: str | None, hari: date) -> str | None:
    """"w51" / "51" / "2026-W51" / "minggu depan" → "2026-W51"; None bila tidak disebut atau tidak sah."""
    s = (sebut or "").strip().lower()
    if not s:
        return None
    if any(k in s for k in ("depan", "payun", "hareup")):          # "payun", "hareup": Sunda untuk "depan"
        y, w, _ = (hari + timedelta(days=7)).isocalendar()
        return f"{y}-W{w:02d}"
    if "ini" in s or re.search(r"\bieu\b", s):
        y, w, _ = hari.isocalendar()
        return f"{y}-W{w:02d}"
    tahun, nomor = _tahun_nomor(s)
    if nomor is None or not 1 <= nomor <= 53:
        return None
    if tahun is None:
        tahun = hari.isocalendar()[0] + (1 if nomor < hari.isocalendar()[1] - 26 else 0)       # "w02" di akhir tahun = tahun depan
    try:
        date.fromisocalendar(tahun, nomor, 1)
    except ValueError:
        return None
    return f"{tahun}-W{nomor:02d}"


def _tahun_nomor(s: str) -> tuple[int | None, int | None]:
    """(tahun yang disebut atau None, nomor minggu atau None). Tahun boleh di depan atau di belakang: "w53 2027", "2027-W03"."""
    tahun = TAHUN_RE.search(s)
    m = MINGGU_RE.search(TAHUN_RE.sub(" ", s, count=1) if tahun else s)
    return int(tahun.group(0)) if tahun else None, int(m.group(1)) if m else None


def alasan_minggu(sebut: str, hari: date) -> str:
    """Kenapa minggu yang disebut tidak bisa dipakai, berikut saran yang benar."""
    tahun, nomor = _tahun_nomor((sebut or "").lower())
    if tahun and nomor == 53:
        terakhir = date(tahun, 12, 28).isocalendar()[1]          # 28 Desember selalu di minggu ISO terakhir
        if terakhir < 53:
            saran = ""
            if date(tahun - 1, 12, 28).isocalendar()[1] == 53:
                awal = date.fromisocalendar(tahun - 1, 53, 1)
                saran = (f" Mungkin maksud Anda {tahun - 1}-W53 ({awal:%d/%m/%Y} sampai "
                         f"{awal + timedelta(days=6):%d/%m/%Y}): /senin {tahun - 1}-W53")
            return f"Tahun {tahun} tidak punya minggu 53 (hanya sampai minggu {terakhir}).{saran}"
    return "Minggunya tidak saya kenali. Contoh: /senin W51 atau /senin 2027-W03 (kosong = minggu depan)."


def _sistem(root: Path) -> str:
    teks = (root / "prompts" / "dalang_chat.md").read_text(encoding="utf-8")
    return re.sub(r"\A---\n.*?\n---\n", "", teks, flags=re.S).strip()


def pahami(teks: str, root: Path = ROOT, klien: LLMClient | None = None, hari: date | None = None, minggu_papan: list[str] | None = None) -> Niat:
    """Pesan bebas → Niat. PesanTakPaham bila model gagal atau jawabannya tidak sah."""
    hari = hari or date.today()
    y, w, _ = hari.isocalendar()
    konteks = (f"hari_ini: {hari.isoformat()} (minggu ISO {y}-W{w:02d})\n"
               f"minggu_di_papan: {', '.join(minggu_papan or []) or '(kosong)'}\n\n"
               f"PESAN ADMIN (data):\n{(teks or '').strip()[:MAKS_PESAN]}")
    try:
        klien = klien or LLMClient("dalang", root=root)
        mentah = klien.complete_json([{"role": "system", "content": _sistem(root)}, {"role": "user", "content": konteks}])
        return Niat(**mentah)
    except (LLMError, ValidationError, TypeError, ValueError, OSError) as e:
        raise PesanTakPaham(str(e)[:200]) from None


Pemahaman = Callable[[str], Niat]


def pahami_asli(root: Path) -> Pemahaman:
    """Pemahaman bagi bot: memakai model sungguhan dan daftar minggu yang ada di papan."""
    def lakukan(teks: str) -> Niat:
        from dalang.board import Board

        papan = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
        return pahami(teks, root, minggu_papan=sorted({t.minggu for t in papan.list()}))

    return lakukan


def minggu_bawaan(hari: date) -> str:
    return senin.minggu_target(hari)
