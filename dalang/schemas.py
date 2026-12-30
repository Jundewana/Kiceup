"""Skema pydantic Dalang: baris papan tugas dan rencana mingguan. Satu-satunya sumber kebenaran bentuk data."""

from __future__ import annotations

import re
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class Pilar(str, Enum):
    skit = "skit"
    fakta = "fakta"
    lore = "lore"
    selingan = "selingan"          # sembilan rubrik; daftarnya di config/pillars.yaml (dalang/rubrik.py)


# Seri yang menyampaikan pengetahuan: angka wajib bersumber, dan videonya boleh panjang bila ilmunya banyak.
PILAR_FAKTA = (Pilar.fakta.value, Pilar.selingan.value)
MAKS_DETIK_BIASA = 90.0
MAKS_DETIK_PENJELASAN = 180.0      # keputusan operator 23 Des 2026: penjelasan panjang boleh sampai 3 menit


MAKS_DETIK_PENDEK = 20.0          # panjang naskah video `pendek`; hasil render bisa sampai sekitar 25 detik


def maks_detik(pilar: str) -> float:
    return MAKS_DETIK_PENJELASAN if pilar in PILAR_FAKTA else MAKS_DETIK_BIASA


class Format(str, Enum):
    reels_broll = "reels_broll"
    reels_bicara = "reels_bicara"
    before_after = "before_after"
    carousel = "carousel"
    poster = "poster"
    story = "story"


# Dibuat Racik sebagai video animasi. Sisanya (carousel, poster) gambar diam: dibuat dalang/gambar.py.
FORMAT_VIDEO_ANIMASI = (Format.reels_broll, Format.reels_bicara, Format.before_after, Format.story)


class Status(str, Enum):
    direncanakan = "Direncanakan"
    revisi_rencana = "Revisi rencana"
    disetujui = "Disetujui"
    menunggu_rekaman = "Menunggu rekaman"
    diganti_format = "Diganti format"
    siap_diedit = "Siap diedit"
    dianalisis = "Dianalisis"
    dirender = "Dirender"
    siap_disetujui = "Siap disetujui"
    revisi_edit = "Revisi edit"
    terjadwal = "Terjadwal"
    tayang = "Tayang"
    dievaluasi = "Dievaluasi"
    dibatalkan = "Dibatalkan"


class Pic(str, Enum):
    admin = "Admin"
    tim_lapangan = "Tim lapangan"
    operator = "Operator"


WEEK_RE = re.compile(r"^\d{4}-W\d{2}$")
ID_RE = re.compile(r"^T\d{2}-\d{2}$")


class Task(BaseModel):
    """Satu baris papan tugas. Urutan field = urutan kolom sheet (nama persis, lihat CLAUDE.md bagian 5)."""

    id: str
    minggu: str
    pilar: Pilar
    format: Format
    judul_kerja: str
    tanggal_tayang: str = ""      # YYYY-MM-DD
    jam_tayang: str = ""          # HH:MM
    status: Status = Status.direncanakan
    pic: Pic = Pic.operator
    tenggat_rekaman: str = ""
    format_cadangan: str = ""
    file_mentah: str = ""
    file_hasil: str = ""
    skor_qa: str = ""             # 1–5
    catatan: str = ""
    ig_media_id: str = ""
    insights_h1: str = ""         # JSON ringkas
    insights_h7: str = ""

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_RE.match(v):
            raise ValueError(f"ID '{v}' tidak valid (contoh: T49-03)")
        return v

    @field_validator("minggu")
    @classmethod
    def _minggu(cls, v: str) -> str:
        if not WEEK_RE.match(v):
            raise ValueError(f"minggu '{v}' tidak valid (contoh: 2026-W49)")
        return v

    @field_validator("format_cadangan")
    @classmethod
    def _cadangan(cls, v: str) -> str:
        if v and v not in {f.value for f in Format}:
            raise ValueError(f"format_cadangan '{v}' bukan format yang dikenal")
        return v

    @field_validator("skor_qa")
    @classmethod
    def _skor(cls, v: str) -> str:
        if v and v not in {"1", "2", "3", "4", "5"}:
            raise ValueError("skor_qa harus 1–5")
        return v


COLUMNS = list(Task.model_fields)


class Konsep(BaseModel):
    """Satu kandidat konsep cerita untuk satu slot, video maupun gambar (prompts/ideasi.md)."""

    format_cerita: str = Field(min_length=3)
    persona: str = Field(min_length=3)
    emosi: str = Field(min_length=3)
    ide: str = Field(min_length=20)                 # premis 1–2 kalimat
    hook: str = Field(min_length=2)
    punchline: str = Field(min_length=5)            # belokan lucu atau penutupnya
    adegan: list[str] = Field(min_length=1, max_length=8)   # yang ditampilkan; poster boleh satu, video ≥ 2 (plan.cek_konsep)
    skor_kebaruan: int = Field(ge=1, le=5)
    skor_footage: int = Field(ge=1, le=5)
    jenis: Literal["biasa"] = "biasa"                # "skit" dihapus 14 Des 2026; rencana lama dibaca sebagai "biasa"
    tema: str = ""                                   # tema cerita 1–3 kata (anti-pengulangan tema, dalang/tema.py); wajib di rencana baru
    lucu: bool = False                               # punya belokan lucu; slot gambar wajib punya minimal satu kandidat begini
    # Tahap 3 (18 Des 2026): pola tren dari brief Anoman yang MEKANISMENYA dipinjam ("hook_naik.0", "tren_format.1"); bukan kata-katanya.
    pola: list[str] = []
    pola_cara: str = ""                              # satu-dua kalimat: mekanisme apa yang dipinjam dan bagaimana dibelokkan ke ide ini

    @field_validator("jenis", mode="before")
    @classmethod
    def _j(cls, v):
        return "biasa" if v == "skit" else v

    @field_validator("hook")
    @classmethod
    def _h(cls, v: str) -> str:
        return _hook_ok(v)


class IdeSlot(BaseModel):
    """Ideasi satu slot: 4 kandidat, 1 terpilih, 1 cadangan."""

    kandidat: list[Konsep] = Field(min_length=4, max_length=4)
    terpilih: int = Field(ge=0, le=3)
    cadangan: int = Field(ge=0, le=3)

    @model_validator(mode="after")
    def _beda(self):
        if self.terpilih == self.cadangan:
            raise ValueError("cadangan harus kandidat lain dari yang terpilih")
        return self


class PlanItem(BaseModel):
    """Satu konten dalam rencana mingguan (keluaran agen Perencana)."""

    pilar: Pilar
    format: Format
    judul_kerja: str = Field(min_length=3)
    tanggal_tayang: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    jam_tayang: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    format_cadangan: Format | None = None    # mode prototipe: dibiarkan kosong (tidak ada rekaman yang bisa gagal)
    # Hanya diisi bila admin meminta cara tertentu untuk item ini; kosong = ikut mode_video di config/produksi.yaml.
    cara_produksi: Literal["animasi", "footage"] | None = None
    alasan: str = Field(min_length=10)       # mengapa konten ini, mengapa hari/jam ini
    dari_rekomendasi: list[int] = []         # indeks rekomendasi di brief Riset (kosong = murni keseimbangan pilar)
    konsep: IdeSlot | None = None            # ideasi slot; Cepot menulis dari konsep terpilih
    resep: str | None = None                 # resep edit video (racik/resep/<nama>.yaml); Nakula mengikutinya
    pendek: bool = False                     # video pendek satu lelucon (naskah ≤ MAKS_DETIK_PENDEK), pengisi slot kedua dalam sehari
    rubrik: str | None = None                # hanya pilar selingan: kunci di config/pillars.yaml `selingan.rubrik`

    @field_validator("format_cadangan")
    @classmethod
    def _beda(cls, v: Format | None, info) -> Format | None:
        if v is not None and v == info.data.get("format"):
            raise ValueError("format_cadangan harus berbeda dari format utama")
        return v


class FootageDicari(BaseModel):
    """Permintaan footage untuk OPERATOR (dicari di Pexels/Pixabay/Mixkit), bukan jadwal rekaman."""

    untuk_item: list[int] = Field(min_length=1)          # indeks item rencana yang membutuhkannya
    kata_kunci_en: list[str] = Field(min_length=1)
    kata_kunci_id: list[str] = []
    durasi_detik: int = Field(ge=3, le=60)
    orientasi: Literal["9:16", "16:9"]
    jumlah_klip: int = Field(ge=1, le=20)


class CatatanOperator(BaseModel):
    """Hal yang HARUS diketahui/diputuskan operator sebelum konten diproduksi (bukan perintah ke agen lain)."""

    untuk_item: list[int] = []                  # kosong = berlaku untuk seluruh rencana
    jenis: Literal["konfirmasi", "blur", "keselamatan", "netral_lokasi", "sensitivitas", "lainnya"]
    teks: str = Field(min_length=5)


class Plan(BaseModel):
    """Kalender 7 hari: data/plans/<minggu>.json."""

    minggu: str
    items: list[PlanItem] = Field(min_length=1, max_length=14)
    daftar_footage_dicari: list[FootageDicari] = []
    catatan_operator: list[CatatanOperator] = []

    @field_validator("minggu")
    @classmethod
    def _minggu(cls, v: str) -> str:
        if not WEEK_RE.match(v):
            raise ValueError(f"minggu '{v}' tidak valid (contoh: 2026-W49)")
        return v


# ----------------------------------------------------------------- agen Kreatif
class Bagian(BaseModel):
    """Satu bagian konten: adegan (reels), slide (carousel), atau blok (poster/story)."""

    urutan: int = Field(ge=1)
    peran: Literal["hook", "isi", "bukti", "suasana", "cta"]
    teks_layar: str = Field(min_length=2, max_length=90)
    visual: str = Field(min_length=5)                       # apa yang ditampilkan (dari footage/gambar yang dicari), BUKAN instruksi merekam
    durasi_detik: float | None = Field(default=None, ge=0.5, le=20)
    # carousel (dalang/carousel.py): jenis halaman, isi penjelas singkat, dan kalimat mitos yang dicoret
    jenis_halaman: Literal["sampul", "pembuka", "langkah", "butir", "mitos", "bagian", "kartu", "adegan", "punchline", "rekap", "ajakan"] | None = None
    isi: str | None = Field(default=None, max_length=400)
    coret: str | None = Field(default=None, max_length=120)


class FootageButuh(BaseModel):
    """Permintaan footage/gambar untuk operator dari satu konten (Perencana punya versi tingkat rencana)."""

    kata_kunci_en: list[str] = Field(min_length=1)
    kata_kunci_id: list[str] = []
    durasi_detik: int = Field(ge=3, le=60)
    orientasi: Literal["9:16", "16:9"]
    jumlah_klip: int = Field(ge=1, le=20)


class CatatanKreatif(BaseModel):
    """Catatan Kreatif untuk operator (tanpa penunjuk item: berlaku untuk konten ini)."""

    jenis: Literal["konfirmasi", "blur", "keselamatan", "netral_lokasi", "sensitivitas", "lainnya"]
    teks: str = Field(min_length=5)


def _hook_ok(v: str) -> str:
    if len(v.split()) > 5 or len(v) > 28:
        raise ValueError("hook maks 5 kata & 28 huruf")
    return v


class KreatifOutput(BaseModel):
    id: str
    format: Format
    judul: str = ""                                        # judul kerja dari isi naskah; dipasang ke papan untuk Permintaan baru
    hook: str
    struktur: list[Bagian] = Field(min_length=1, max_length=40)     # penjelasan 3 menit butuh banyak adegan; carousel tetap ≤ 10
    naskah_bicara: str | None = None                        # hanya untuk reels_bicara
    caption: str = Field(min_length=40, max_length=2200)
    hashtag: list[str] = Field(min_length=5, max_length=15)
    cta: str = Field(min_length=5, max_length=160)
    daftar_footage_dicari: list[FootageButuh] = []
    catatan_operator: list[CatatanKreatif] = []
    tema: list[str] = []                                   # diisi PROGRAM (dalang/tema.py): riwayat anti-pengulangan tema
    format_carousel: str | None = None                     # diisi PROGRAM (dalang/carousel.py): susunan halaman carousel

    _h = field_validator("hook")(_hook_ok)

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_RE.match(v):
            raise ValueError(f"ID '{v}' tidak valid")
        return v

    @field_validator("hashtag")
    @classmethod
    def _tag(cls, v: list[str]) -> list[str]:
        low = [t.lower() for t in v]
        for t in v:
            if not re.fullmatch(r"#[A-Za-z0-9_]{2,40}", t):
                raise ValueError(f"hashtag '{t}' tidak valid (harus #kata tanpa spasi)")
        if len(set(low)) != len(low):
            raise ValueError("hashtag ganda")
        return v

    @model_validator(mode="after")
    def _struktur(self):
        urut = [b.urutan for b in self.struktur]
        if urut != list(range(1, len(urut) + 1)):
            raise ValueError("urutan bagian harus 1,2,3,... berurutan")
        if self.struktur[0].peran != "hook":
            raise ValueError("bagian pertama harus berperan 'hook'")
        if "cta" not in [b.peran for b in self.struktur]:
            raise ValueError("harus ada bagian berperan 'cta'")
        if self.format == Format.reels_bicara and not (self.naskah_bicara and len(self.naskah_bicara.split()) >= 30):
            raise ValueError("reels_bicara wajib naskah_bicara (≥ 30 kata)")
        if self.format != Format.reels_bicara and self.naskah_bicara:
            raise ValueError("naskah_bicara hanya untuk reels_bicara")
        return self


# ----------------------------------------------------------------- agen QA (Yudistira)
class CekOtomatis(BaseModel):
    nama: str
    lolos: bool
    detail: str = ""
    wajib: bool = True                             # False = gagalnya hanya menjadi catatan untuk admin, tidak menolak konten


class Penilaian(BaseModel):
    """Rubrik 1–5 dari model penilai (Groq)."""

    hook: int = Field(ge=1, le=5)
    caption: int = Field(ge=1, le=5)
    kesetiaan_tokoh: int = Field(ge=1, le=5)
    kesesuaian_pilar: int = Field(ge=1, le=5)
    keamanan: int = Field(ge=1, le=5)


class QAReport(BaseModel):
    id: str
    tahap: Literal["naskah", "render"]
    diperiksa: list[str] = []                     # bahan yang benar-benar dibaca: naskah, narasi, teks layar, caption akhir
    cek_otomatis: list[CekOtomatis]
    penilaian: Penilaian | None = None            # None bila dijalankan --tanpa-llm
    klaim_tak_terverifikasi: list[str] = []       # klaim faktual di luar akun.yaml yang ditemukan model penilai
    tidak_cocok_klip: list[str] = []              # video footage: frasa narasi/teks/caption yang menyebut hal yang tak tampak di klip
    masalah: list[str] = []                       # alasan penolakan (hanya terisi bila tidak lolos)
    catatan: list[str] = []                       # hal yang perlu dilihat admin tetapi tidak menolak konten
    saran: list[str] = []
    skor_qa: int = Field(ge=1, le=5)
    lolos: bool
    model: str = ""
