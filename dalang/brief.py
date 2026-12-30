"""Brief tren mingguan (keluaran agen Riset): file Markdown dengan frontmatter YAML yang divalidasi skema.

`data/briefs/<minggu>.md` = arsip; `trends/brief.md` = brief terbaru yang dibaca agen lain (Perencana, Kreatif, Racik).
Nama field di sini HARUS sama dengan contoh di prompts/riset.md.
"""

from __future__ import annotations

import re
import shutil
import threading
from datetime import date, datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

from dalang.schemas import WEEK_RE, Format, Pilar
from dalang.tren import KartuTren, alasan_tolak
from dalang.tren import periksa as periksa_kartu

ROOT = Path(__file__).resolve().parent.parent
MAX_ITEM = 5                                   # batas butir per daftar (hemat kuota & fokus)
SUMBER_LOKAL = {"pengamatan manual", "insights"}
# Forum/blog luar negeri yang bukan tempat audiens Gang Sakedap mengobrol (keputusan operator, 30 Nov 2026).
DOMAIN_DITOLAK = ("reddit.com", "news.ycombinator.com", "dev.to", "medium.com", "substack.com", "stackoverflow.com", "github.com")
DOMAIN_PLATFORM = {"instagram": ("instagram.com",), "tiktok": ("tiktok.com",), "youtube": ("youtube.com", "youtu.be"),
                   "x": ("x.com", "twitter.com"), "threads": ("threads.com", "threads.net")}
MAKS_UMUR_OBROLAN = 180                        # hari; lebih tua dari ini bukan lagi "obrolan sekarang"
# Kebaruan tren (11 Des 2026): tren & hook wajib bertanggal dan ≤ 45 hari; tips umum ditolak sebagai tren (→ `kaidah`); sumber
# yang sudah dipakai brief minggu lalu tidak boleh berstatus `baru`; momen yang sudah lewat wajib `preseden: true`.
# Brief yang diriset sebelum tanggal ini tidak diperiksa ulang (dibaca Kreatif/Perencana/senin; jangan membuatnya gagal).
KEBARUAN_SEJAK = date(2026, 12, 12)
MAKS_UMUR_TREN = 45
MAKS_UMUR_PESAING = 90
# Sejak 28 Des 2026 tren yang hanya diketahui dari artikel (kata, kejadian, meme) wajib punya kartu tren (dalang/tren.py). Pola dari
# postingan nyata (data pantau, tautan platform) tidak perlu: polanya terlihat langsung di postingannya.
KARTU_SEJAK = date(2026, 12, 28)
# Kata khas artikel tips/panduan: bila SEMUA sumber butir tren hanya artikel web, butir itu kaidah umum, bukan tren minggu ini.
EVERGREEN_RE = re.compile(r"detik pertama|\b[23]\s*(?:–|-)?\s*(?:3\s*)?detik|algoritma|konsisten|\btips?\b|panduan|strategi|praktisi|"
                          r"ulasan|best practice|engagement|jam posting|waktu terbaik|penting(?:nya)?\b|kunci sukses|rumus", re.I)
DOMAIN_DATA = ("instagram.com", "tiktok.com", "youtube.com", "youtu.be", "trends.google.com")
TIKTOK_ID_RE = re.compile(r"tiktok\.com/@[^/]+/(?:video|photo)/(\d{15,20})")
X_ID_RE = re.compile(r"(?:x|twitter)\.com/[^/]+/status/(\d{15,20})")
KONTAK_RE = re.compile(r"@\w|(?:\d[\s\-.()]?){10,}")      # akun orang atau deretan angka sepanjang nomor telepon
FM_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n(.*)\Z", re.S)
RUJUKAN_RE = re.compile(r"^(kartu_tren|tren_format|hook_naik|momen_musiman|pesaing|obrolan|pelajaran_insights)\.(\d+)$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class Status(str, Enum):
    baru = "baru"
    masih_berlaku = "masih_berlaku"      # temuan dari brief lalu yang masih relevan


class Bukti(str, Enum):
    kuat = "kuat"        # ≥ 2 sumber berbeda
    sedang = "sedang"
    lemah = "lemah"


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def _milik(url: str, domain: tuple[str, ...]) -> bool:
    host = _host(url)
    return any(host == d or host.endswith("." + d) for d in domain)


def tanggal_dari_url(url: str) -> date | None:
    """Tanggal unggah yang tertanam di nomor pos TikTok dan X (UTC). Platform lain: None (tidak bisa dipastikan)."""
    if m := TIKTOK_ID_RE.search(url):
        detik = int(m.group(1)) >> 32
    elif m := X_ID_RE.search(url):
        detik = ((int(m.group(1)) >> 22) + 1288834974657) / 1000
    else:
        return None
    if not 1_420_000_000 <= detik <= 4_100_000_000:        # di luar 2015–2099: nomornya bukan penanda waktu
        return None
    return datetime.fromtimestamp(detik, timezone.utc).date()


def _sumber_list(v):
    if isinstance(v, str):
        v = [v]
    out = []
    for s in v or []:
        s = str(s).strip()
        if re.match(r"^https?://\S+\.\S+", s) and _milik(s, DOMAIN_DITOLAK):
            raise ValueError(f"sumber '{s}' tidak dipakai: forum/blog luar negeri bukan tempat audiens Gang Sakedap")
        if s.lower() in SUMBER_LOKAL or re.match(r"^https?://\S+\.\S+", s):
            out.append(s)
        else:
            raise ValueError(f"sumber '{s}' harus URL http(s) atau salah satu dari {sorted(SUMBER_LOKAL)}")
    if not out:
        raise ValueError("sumber wajib ada (URL, 'pengamatan manual', atau 'insights')")
    return out


class _Bersumber(BaseModel):
    sumber: list[str]
    tanggal_sumber: str = ""                  # YYYY-MM-DD (kosong = tidak diketahui)
    status: Status = Status.baru
    bukti: Bukti = Bukti.lemah

    @field_validator("sumber", mode="before")
    @classmethod
    def _s(cls, v):
        return _sumber_list(v)

    @field_validator("tanggal_sumber")
    @classmethod
    def _t(cls, v: str) -> str:
        if v and not DATE_RE.match(v):
            raise ValueError("tanggal_sumber harus YYYY-MM-DD")
        return v

    @model_validator(mode="after")
    def _kuat(self):
        if self.bukti == Bukti.kuat and len(set(self.sumber)) < 2:
            raise ValueError("bukti 'kuat' butuh ≥ 2 sumber berbeda")
        return self


class Temuan(_Bersumber):
    teks: str = Field(min_length=5)
    pilar: Pilar | None = None
    butuh_footage_asli: bool = False          # True bila tak bisa dibuat dari footage stok/template yang ada
    kartu: str = ""                           # nama kartu_tren yang menjelaskannya (wajib bila sumbernya hanya artikel)


class Momen(_Bersumber):
    teks: str = Field(min_length=3)
    tanggal: str = ""                         # YYYY-MM-DD atau rentang bebas
    preseden: bool = False                    # momen yang SUDAH LEWAT, dipakai hanya sebagai acuan musim lalu


class Pesaing(_Bersumber):
    akun: str
    pengamatan: str = Field(min_length=5)


class Platform(str, Enum):
    instagram = "instagram"
    tiktok = "tiktok"
    youtube = "youtube"
    x = "x"
    threads = "threads"


class Obrolan(_Bersumber):
    """Yang sedang dibicarakan orang di media sosial: diringkas dengan kata sendiri, tanpa identitas orang."""

    platform: Platform
    jenis: Literal["pertanyaan", "keluhan", "pujian", "format", "tren"]
    teks: str = Field(min_length=10, max_length=300)
    pilar: Pilar | None = None

    @field_validator("teks")
    @classmethod
    def _tanpa_identitas(cls, v: str) -> str:
        if KONTAK_RE.search(re.sub(r"\d{4}-\d{2}-\d{2}", "", v)):
            raise ValueError("teks obrolan memuat data pribadi (akun atau nomor); ringkas tanpa identitas orang")
        return v

    @model_validator(mode="after")
    def _tautan_platform(self):
        domain = DOMAIN_PLATFORM[self.platform.value]
        for s in self.sumber:
            if not _milik(s, domain):
                raise ValueError(f"'{s}' bukan tautan {self.platform.value}; obrolan hanya dari tautan platformnya sendiri")
        return self


class Kandidat(BaseModel):
    """Tren yang terlihat saat mencari, termasuk yang tidak dipilih: bukti risetnya lebar dan bahan admin menilai pilihannya."""

    nama: str = Field(min_length=2, max_length=80)
    sumber: str = Field(pattern=r"^https?://\S+\.\S+")
    keputusan: str = Field(min_length=3, max_length=200)

    @field_validator("keputusan", mode="before")
    @classmethod
    def _ringkas(cls, v):                                   # alasan kepanjangan bukan sebab menolak seluruh riset
        return v if not isinstance(v, str) or len(v) <= 200 else v[:199].rsplit(" ", 1)[0] + "…"


class UsulanHook(_Bersumber):
    """Usulan pola hook baru; TIDAK otomatis masuk config/hooks.yaml (manusia yang menyetujui)."""

    teks: str = Field(min_length=3)
    tipe: Literal["visual_wow", "pertanyaan", "harga", "before_after", "angka", "kontras"]
    pilar: Pilar

    @field_validator("teks")
    @classmethod
    def _pendek(cls, v: str) -> str:
        if len(v.split()) > 5 or len(v) > 28:
            raise ValueError("hook maks 5 kata & 28 huruf (aturan config/hooks.yaml)")
        return v


class Rekomendasi(BaseModel):
    ide: str = Field(min_length=5)
    pilar: Pilar
    format: Format
    hook_contoh: str = Field(min_length=3)
    alasan: str = Field(min_length=5)
    rujukan: list[str] = Field(min_length=1)  # mis. tren_format.0, momen_musiman.1
    butuh_footage_asli: bool = False

    @field_validator("rujukan")
    @classmethod
    def _fmt(cls, v: list[str]) -> list[str]:
        for r in v:
            if not RUJUKAN_RE.match(r):
                raise ValueError(f"rujukan '{r}' harus berbentuk <bagian>.<nomor>, mis. tren_format.0")
        return v


MAKS_UMUR_AUDIO = 30      # hari; audio berganti jauh lebih cepat daripada format
MAKS_AUDIO_GLOBAL = 2     # keputusan operator 15 Des 2026: Indonesia dulu, global hanya pelengkap (brief sejak tanggal di bawah)
AUDIO_INDONESIA_DULU = date(2026, 12, 15)


MOOD_AUDIO = ("santai", "upbeat", "jenaka", "tenang", "tegas")      # sama dengan mood musik di racik/resep/*.yaml


class Audio(BaseModel):
    """Audio yang sedang naik secara global/Indonesia . Judul saja: berkasnya tidak pernah diunduh
    atau dipasang ke video; admin menambahkannya sendiri di aplikasi saat mengunggah."""

    judul: str = Field(min_length=3, max_length=120)      # "Judul — Artis" atau nama sound
    platform: Literal["instagram", "tiktok"]
    sumber: str
    tanggal_sumber: date
    mood: Literal["santai", "upbeat", "jenaka", "tenang", "tegas"]      # dicocokkan dengan mood musik resep konten
    suasana: str = Field(min_length=3, max_length=160)    # cocok untuk konten seperti apa
    asal: Literal["indonesia", "global"] = "global"       # indonesia = sumbernya menyebut dipakai di Indonesia (didahulukan)

    @field_validator("judul")
    @classmethod
    def _judul_saja(cls, v: str) -> str:
        if re.search(r"https?://|\.(mp3|m4a|wav)\b", v, re.I):
            raise ValueError("audio_global hanya judul, bukan tautan/berkas")
        return v

    @field_validator("sumber")
    @classmethod
    def _tautan(cls, v: str) -> str:
        if not v.startswith("https://"):
            raise ValueError(f"sumber audio '{v}' harus tautan halaman publik")
        return v


def _cek_umur_obrolan(i: int, o: Obrolan, hari_riset: date) -> None:
    """Tanggal dari tautan mengalahkan tulisan agen; yang basi ditolak; tanggal tak diketahui = bukti lemah."""
    dari_url = [d for u in o.sumber if (d := tanggal_dari_url(u))]
    ditulis = date.fromisoformat(o.tanggal_sumber) if o.tanggal_sumber else None
    if ditulis and dari_url and all(abs((ditulis - d).days) > 1 for d in dari_url):
        raise ValueError(f"obrolan.{i}: tanggal_sumber {ditulis} tidak cocok dengan tautan ({max(dari_url)}); kosongkan atau samakan")
    tanggal = max(dari_url) if dari_url else ditulis
    if tanggal is None:
        if o.bukti != Bukti.lemah:
            raise ValueError(f"obrolan.{i}: tanggalnya tidak diketahui, jadi bukti harus 'lemah'")
    elif (hari_riset - tanggal).days > MAKS_UMUR_OBROLAN:
        raise ValueError(f"obrolan.{i}: basi (unggahan {tanggal}, lebih dari {MAKS_UMUR_OBROLAN} hari); buang atau catat di tidak_ditemukan")


def _maks(v: list, nama: str) -> list:
    if len(v) > MAX_ITEM:
        raise ValueError(f"{nama} maks {MAX_ITEM} butir (dapat {len(v)})")
    return v


class Brief(BaseModel):
    minggu: str
    tanggal_riset: date
    kandidat_tren: list[Kandidat] = Field(default=[], max_length=20)      # semua yang dilihat, juga yang tidak dipilih
    kartu_tren: list[KartuTren] = []        # tren yang sudah dipahami + 3 ide jembatannya (dalang/tren.py)
    tren_format: list[Temuan] = []
    hook_naik: list[Temuan] = []
    audio_trending: list[str] = []          # JUDUL SAJA; hanya dari catatan operator (data/catatan/<minggu>.md)
    audio_global: list[Audio] = []          # dari halaman web publik bertanggal; saran untuk admin, bukan isi video
    momen_musiman: list[Momen] = []
    pesaing: list[Pesaing] = []
    obrolan: list[Obrolan] = []             # pembicaraan di Instagram, TikTok, YouTube, X
    pelajaran_insights: list[str] = []      # dari data/insights/ minggu lalu (kosong bila belum ada)
    usulan_hook_baru: list[UsulanHook] = []
    rekomendasi: list[Rekomendasi] = []     # terstruktur, urut prioritas; dibaca agen Perencana
    tidak_ditemukan: list[str] = []         # hal yang dicari tetapi tak ada bukti; JANGAN diisi tebakan
    kaidah: list[str] = []                  # tips umum yang selalu benar (hook 3 detik, dsb.): bukan tren, tidak bisa dirujuk

    @field_validator("minggu")
    @classmethod
    def _minggu(cls, v: str) -> str:
        if not WEEK_RE.match(v):
            raise ValueError("minggu harus berformat 2026-W49")
        return v

    @field_validator("audio_trending")
    @classmethod
    def _judul(cls, v: list[str]) -> list[str]:
        for t in v:
            if re.search(r"https?://", t):
                raise ValueError("audio_trending hanya judul, bukan tautan/berkas")
        return v

    @model_validator(mode="after")
    def _batas_dan_rujukan(self):
        for nama in ("tren_format", "hook_naik", "momen_musiman", "pesaing", "obrolan", "pelajaran_insights", "usulan_hook_baru",
                     "rekomendasi", "audio_trending", "audio_global", "kaidah"):
            _maks(getattr(self, nama), nama)
        for i, a in enumerate(self.audio_global):
            if (self.tanggal_riset - a.tanggal_sumber).days > MAKS_UMUR_AUDIO:
                raise ValueError(f"audio_global.{i}: basi (sumber {a.tanggal_sumber}, lebih dari {MAKS_UMUR_AUDIO} hari); buang")
        if self.tanggal_riset >= AUDIO_INDONESIA_DULU and sum(a.asal == "global" for a in self.audio_global) > MAKS_AUDIO_GLOBAL:
            raise ValueError(f"audio_global: paling banyak {MAKS_AUDIO_GLOBAL} audio asal global; dahulukan yang dipakai di Indonesia")
        for i, o in enumerate(self.obrolan):
            _cek_umur_obrolan(i, o, self.tanggal_riset)
        for i, rek in enumerate(self.rekomendasi):
            for r in rek.rujukan:
                bagian, idx = RUJUKAN_RE.match(r).groups()
                if int(idx) >= len(getattr(self, bagian)):
                    raise ValueError(f"rekomendasi.{i}: rujukan '{r}' menunjuk butir yang tidak ada")
        for i, k in enumerate(self.kartu_tren):
            if (tolak := alasan_tolak(k, self.tanggal_riset)) and any(f"kartu_tren.{i}" in r.rujukan for r in self.rekomendasi):
                raise ValueError(f"kartu tren '{k.nama}' tidak boleh direkomendasikan: {tolak}")
        temuan = self.kartu_tren + self.tren_format + self.hook_naik + self.momen_musiman + self.pesaing + self.obrolan
        if temuan and not self.rekomendasi:
            raise ValueError("ada temuan tetapi rekomendasi kosong: tulis 1–5 rekomendasi terstruktur untuk Perencana")
        return self


MIN_KANDIDAT = 8                # nama tren yang wajib dilihat sebelum memilih; riset 28 Des 2026 berhenti di satu tren


def cek_kandidat(b: Brief) -> str:
    """Galat bila risetnya kurang lebar (kosong = cukup). Dipakai `brief-cek --terapkan`, tidak berlaku untuk brief lama."""
    if len(b.kandidat_tren) >= MIN_KANDIDAT or any(t.lower().startswith("kandidat tren") for t in b.tidak_ditemukan):
        return ""
    return (f"kandidat_tren baru {len(b.kandidat_tren)}; cari lebih lebar sampai minimal {MIN_KANDIDAT} nama yang benar-benar ada di hasil pencarian, "
            "jangan mengarang. Bila memang tidak ada, tulis di tidak_ditemukan butir berawalan 'Kandidat tren:' beserta apa saja yang sudah dicari")


class BriefError(Exception):
    pass


def _cek_sumber_lokal(brief: Brief, root: Path) -> None:
    """`pengamatan manual` & audio hanya sah bila ada data/catatan/<minggu>.md; `insights` bila data/insights/ berisi."""
    sumber: list[str] = []
    for grup in (brief.tren_format, brief.hook_naik, brief.momen_musiman, brief.pesaing, brief.obrolan, brief.usulan_hook_baru):
        for x in grup:
            sumber += x.sumber
    catatan = root / "data" / "catatan" / f"{brief.minggu}.md"
    if any(s.lower() == "pengamatan manual" for s in sumber) and not catatan.is_file():
        raise BriefError(f"sumber 'pengamatan manual' dipakai tetapi {catatan} tidak ada. Hapus butirnya atau minta operator menulis catatan.")
    if brief.audio_trending and not catatan.is_file():
        raise BriefError(f"audio_trending terisi tetapi {catatan} tidak ada (audio trending hanya sah dari catatan operator).")
    ins = root / "data" / "insights"
    if (any(s.lower() == "insights" for s in sumber) or brief.pelajaran_insights) and not (ins.is_dir() and any(ins.iterdir())):
        raise BriefError("sumber 'insights' dipakai tetapi data/insights/ kosong.")


def _akhir_tanggal(teks: str) -> date | None:
    """Tanggal terakhir yang tertulis di `tanggal` momen ("2026-12-28/2027-01-08" → 2027-01-08)."""
    semua = re.findall(r"\d{4}-\d{2}-\d{2}", teks or "")
    try:
        return max(date.fromisoformat(t) for t in semua) if semua else None
    except ValueError:
        return None


def semua(root: Path) -> list[Brief]:
    """Semua brief yang sah, tanggal riset terbaru dulu (nomor minggu bisa menipu: brief W01 bisa ditulis sebelum W53)."""
    hasil = []
    for berkas in (root / "data" / "briefs").glob("*-W*.md"):
        try:
            hasil.append(parse(berkas, root)[0])
        except (BriefError, OSError, ValueError):
            continue
    return sorted(hasil, key=lambda b: (b.tanggal_riset, b.minggu), reverse=True)


def terbaru(root: Path, hari: date | None = None) -> Brief | None:
    """Brief terbaru yang belum basi, atau None."""
    b = next(iter(semua(root)), None)
    return b if b and ((hari or date.today()) - b.tanggal_riset).days <= MAKS_UMUR_TREN else None


def _url_sebelumnya(minggu: str, root: Path) -> dict[str, str]:
    """URL sumber tren/hook di brief minggu-minggu SEBELUMNYA → minggu pertama dipakai."""
    from dalang.pantau import normal_url

    hasil: dict[str, str] = {}
    folder = root / "data" / "briefs"
    for f in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        if f.stem >= minggu:
            continue
        m = FM_RE.match(f.read_text(encoding="utf-8"))
        try:
            d = yaml.safe_load(m.group(1)) if m else {}
        except yaml.YAMLError:
            continue
        for bagian in ("tren_format", "hook_naik"):
            for x in (d or {}).get(bagian) or []:
                for s in (x.get("sumber") if isinstance(x, dict) else None) or []:
                    if isinstance(s, str) and s.startswith("http"):
                        hasil.setdefault(normal_url(s), f.stem)
    return hasil


def cek_kebaruan(brief: Brief, root: Path) -> list[str]:
    """Galat kebaruan (kosong = lolos). Tanggal dari tautan TikTok/X dan dari data pantau mengalahkan tulisan agen."""
    from dalang.pantau import indeks_tanggal, normal_url

    galat = periksa_kartu(brief.kartu_tren, brief.tanggal_riset, root)
    kartu = {k.nama.lower() for k in brief.kartu_tren}
    indeks = indeks_tanggal(root)
    lama = _url_sebelumnya(brief.minggu, root)
    hari = brief.tanggal_riset

    def tanggal_dari_data(sumber: list[str]) -> list[date]:
        return [d for s in sumber if s.startswith("http") and (d := tanggal_dari_url(s) or indeks.get(normal_url(s)))]

    for bagian in ("tren_format", "hook_naik"):
        for i, t in enumerate(getattr(brief, bagian)):
            nama = f"{bagian}.{i}"
            data = tanggal_dari_data(t.sumber)
            ditulis = date.fromisoformat(t.tanggal_sumber) if t.tanggal_sumber else None
            if ditulis and data and all(abs((ditulis - d).days) > 1 for d in data):
                galat.append(f"{nama}: tanggal_sumber {ditulis} tidak cocok dengan data ({max(data)}); samakan atau kosongkan")
            tanggal = max(data) if data else ditulis
            hanya_artikel = all(s.lower() not in SUMBER_LOKAL and not any(_milik(s, (d,)) for d in DOMAIN_DATA) for s in t.sumber)
            if hanya_artikel and EVERGREEN_RE.search(t.teks):
                galat.append(f"{nama}: tips umum dari artikel, bukan tren minggu ini; pindahkan kalimatnya ke `kaidah` (tanpa sumber) "
                             "atau ganti dengan bukti nyata (data pantau, tautan postingan)")
            elif tanggal is None:
                galat.append(f"{nama}: tren tanpa tanggal; isi tanggal_sumber dari sumbernya, pakai tautan dari data pantau, "
                             "atau buang (catat di tidak_ditemukan)")
            elif (hari - tanggal).days > MAKS_UMUR_TREN:
                galat.append(f"{nama}: basi (sumber {tanggal}, lebih dari {MAKS_UMUR_TREN} hari sebelum riset); buang atau catat di "
                             "tidak_ditemukan")
            if t.kartu and t.kartu.lower() not in kartu:
                galat.append(f"{nama}: kartu '{t.kartu}' tidak ada di kartu_tren")
            elif hanya_artikel and not t.kartu and hari >= KARTU_SEJAK:
                galat.append(f"{nama}: tren dari artikel belum punya kartu; tulis kartu_tren-nya (arti, cara pakai, risiko) lalu isi `kartu`, "
                             "atau buang")
            if t.status == Status.baru:
                dipakai = sorted({lama[normal_url(s)] for s in t.sumber if normal_url(s) in lama})
                if dipakai:
                    galat.append(f"{nama}: sumbernya sudah dipakai di brief {', '.join(dipakai)}; bukan temuan baru (status "
                                 "masih_berlaku, atau buang)")
    for i, m in enumerate(brief.momen_musiman):
        akhir = _akhir_tanggal(m.tanggal)
        if akhir and akhir < hari and not m.preseden:
            galat.append(f"momen_musiman.{i}: sudah lewat ({akhir}); tandai `preseden: true` bila hanya acuan musim lalu, atau buang")
    for i, p in enumerate(brief.pesaing):
        data = tanggal_dari_data(p.sumber)
        if data and (hari - max(data)).days > MAKS_UMUR_PESAING:
            galat.append(f"pesaing.{i}: pengamatan dari postingan {max(data)} (lebih dari {MAKS_UMUR_PESAING} hari); pakai yang baru")
        elif not data and not p.tanggal_sumber and p.bukti != Bukti.lemah and not any(s.lower() in SUMBER_LOKAL for s in p.sumber):
            galat.append(f"pesaing.{i}: tanpa tanggal, jadi bukti harus 'lemah'")
    return galat


def peringatan(brief: Brief, root: Path) -> list[str]:
    """Bukan penolakan: hal yang membuat brief kurang bermutu (dicetak brief-cek)."""
    from dalang.pantau import berkas, indeks_tanggal, normal_url

    out = []
    if not berkas(brief.minggu, root).is_file():
        out.append(f"data pantau {brief.minggu} belum ada: jalankan `dalang pantau {brief.minggu}` sebelum Riset")
    else:
        indeks = indeks_tanggal(root)
        semua = [s for g in (brief.tren_format, brief.hook_naik, brief.pesaing) for x in g for s in x.sumber]
        if not any(normal_url(s) in indeks for s in semua if s.startswith("http")):
            out.append("tidak satu pun tren, hook, atau pesaing memakai data pantau (postingan nyata); brief bergantung pada artikel")
    if not brief.audio_trending and not brief.audio_global:
        out.append("belum ada audio: cari audio_global di web, atau isi data/catatan/<minggu>.md (contoh di data/pantau/CONTOH_catatan.md)")
    return out


_BACAAN: dict[tuple, tuple] = {}
_KUNCI_BACA = threading.RLock()


def _versi(root: Path) -> tuple:
    """Waktu ubah dan ukuran semua berkas yang menentukan sah tidaknya sebuah brief."""
    hasil = []
    for folder, pola in (("data/briefs", "*.md"), ("data/pantau", "*-W*.json"), ("data/pantau/gtrends", "*.json"), ("data/catatan", "*.md"),
                         ("data/insights", "*"), ("config", "*.yaml")):
        for f in sorted((root / folder).glob(pola)):
            try:
                s = f.stat()
            except OSError:
                continue
            hasil.append((folder, f.name, s.st_mtime_ns, s.st_size))
    return tuple(hasil)


def parse(path: Path, root: Path | None = None, *, paksa_kebaruan: bool = False) -> tuple[Brief, str]:
    """`_parse` yang hasilnya (juga penolakannya) diingat selama berkas terkait tidak berubah: satu pemeriksaan ±0,3 detik, dan Panggung
    memintanya untuk tiap konten."""
    path = Path(path)
    root = root or (path.parents[2] if path.parent.name == "briefs" else ROOT)
    s = path.stat()
    kunci = (str(path.resolve()), str(root), paksa_kebaruan)
    versi = (s.st_mtime_ns, s.st_size, _versi(root))
    with _KUNCI_BACA:                                      # permintaan yang datang bersamaan menunggu satu pemeriksaan, bukan mengulangnya
        if (ada := _BACAAN.get(kunci)) is None or ada[0] != versi:
            try:
                ada = (versi, _parse(path, root, paksa_kebaruan=paksa_kebaruan))
            except BriefError as e:
                ada = (versi, str(e))
            _BACAAN[kunci] = ada
    if isinstance(ada[1], str):
        raise BriefError(ada[1])
    return ada[1][0].model_copy(deep=True), ada[1][1]


def _parse(path: Path, root: Path, *, paksa_kebaruan: bool = False) -> tuple[Brief, str]:
    """Baca file brief → (Brief tervalidasi, isi Markdown di bawah frontmatter).

    `paksa_kebaruan`: periksa kebaruan juga untuk brief lama (hanya untuk membandingkan sistem lama dan baru)."""
    m = FM_RE.match(path.read_text(encoding="utf-8"))
    if not m:
        raise BriefError("Frontmatter YAML (--- … ---) tidak ditemukan di awal file.")
    try:
        brief = Brief(**(yaml.safe_load(m.group(1)) or {}))
    except yaml.YAMLError as e:
        raise BriefError(f"YAML tidak valid: {e}") from e
    except ValueError as e:  # ValidationError turunan ValueError
        raise BriefError(str(e)) from e
    if not any([brief.kartu_tren, brief.tren_format, brief.hook_naik, brief.momen_musiman, brief.pesaing, brief.obrolan, brief.tidak_ditemukan]):
        raise BriefError("Brief kosong: isi minimal satu bagian, atau tulis apa yang tidak ditemukan di `tidak_ditemukan`.")
    _cek_sumber_lokal(brief, root)
    if paksa_kebaruan or brief.tanggal_riset >= KEBARUAN_SEJAK:
        galat = cek_kebaruan(brief, root)
        if galat:
            raise BriefError("Kebaruan tren:\n" + "\n".join(f"- {g}" for g in galat))
    return brief, m.group(2).strip()


def archive_path(minggu: str, root: Path = ROOT) -> Path:
    return root / "data" / "briefs" / f"{minggu}.md"


def apply(minggu: str, root: Path = ROOT) -> Path:
    """Validasi arsip minggu itu lalu salin ke trends/brief.md (dibaca agen lain)."""
    src = archive_path(minggu, root)
    if not src.exists():
        raise BriefError(f"{src} belum ada.")
    brief, _ = parse(src, root)
    if brief.minggu != minggu:
        raise BriefError(f"frontmatter minggu={brief.minggu} tidak cocok dengan nama file {minggu}.")
    dst = root / "trends" / "brief.md"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    from dalang import events

    events.emit("Riset", "Perencana", f"brief {minggu} selesai", minggu=minggu, path=root / "data" / "logs" / "events.jsonl")
    return dst
