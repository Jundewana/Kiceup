"""Kartu tren (28 Des 2026): sebuah tren baru boleh dipakai sesudah dipahami, bukan sekadar terdaftar.

Satu kartu = arti dan asal-usul (minimal 2 situs bertanggal), cara pakai (3 contoh nyata + 1 yang salah), letak lucunya, pro dan
kontra, status, perkiraan basi, risiko, lalu 3 ide yang menjembataninya ke cerita tokoh kita (`ide`). Tidak nyambung = `ide` kosong
dengan `alasan_lewati`; jangan dipaksakan.

Kartu tersimpan di brief minggu itu (`kartu_tren` di data/briefs/<minggu>.md) dan disegarkan tiap hari lewat data/tren/harian.json
(dalang/tren_harian.py), jadi izin tulis Anoman tidak bertambah. Yang boleh
dibaca Kresna dan Cepot hanya kartu yang lolos `alasan_tolak` pada hari itu.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

from dalang.schemas import Format, Pilar

ROOT = Path(__file__).resolve().parent.parent
MAKS_KARTU = 12
MAKS_UMUR_SUMBER = 45           # hari; sama dengan batas tren di brief
HARI_CEPAT = 3                  # sisa umur sesingkat ini: jalur cepat (draf hari itu juga, tetap menunggu persetujuan admin)
PORSI_MAKS = 0.6                # bagian konten seminggu yang boleh memakai tren
# Tentang apa trennya: menyentuh ini = selalu `hindari`. Diperiksa di nama, arti, dan asal-usul; "tidak ada korban" ditulis di
# `alasan_risiko`, bukan di sana.
PEKA_RE = re.compile(
    r"\b(?:meninggal|tewas|wafat|duka|jenazah|korban jiwa|pembunuhan|bunuh diri|gempa|tsunami|banjir bandang|tanah longsor|longsor|kebakaran|"
    r"kecelakaan maut|erupsi|pilpres|pilkada|pemilu|capres|caleg|partai politik|unjuk rasa|demonstrasi|korupsi|penistaan|sara|rasis|"
    r"pelecehan|narkoba)\b", re.I)
SAPAAN = {"mang", "pak", "bu", "bi", "kang", "si", "juragan"}
KATA_UMUM = {"dan", "yang", "dari", "tren", "trend", "the", "ala", "versi", "kata", "gaya", "video", "viral", "challenge"}


class SumberTren(BaseModel):
    url: str = Field(pattern=r"^https?://\S+\.\S+")
    tanggal: date


class ContohPakai(BaseModel):
    """Kalimat yang benar-benar ditulis atau diucapkan orang, dengan halaman tempat ia dikutip."""
    teks: str = Field(min_length=5, max_length=300)
    sumber: str = Field(pattern=r"^https?://\S+\.\S+")


class ContohSalah(BaseModel):
    teks: str = Field(default="", max_length=300)
    kenapa: str = Field(default="", max_length=300)


class Ide(BaseModel):
    """Jembatan tren ke cerita: situasi tren → kesamaan yang nyata → kejadian di gang, dengan tokoh kita sebagai pelakunya."""
    cara: Literal["kata", "kemiripan", "situasi", "format"]    # diucapkan | "si anu mirip ..." | kejadiannya dipindah | bentuknya dipinjam
    tokoh: str = Field(min_length=2, max_length=40)            # tokoh aktif di config/tokoh.yaml
    situasi: str = Field(min_length=10, max_length=300)
    kesamaan: str = Field(min_length=10, max_length=300)
    kalimat: str = Field(min_length=5, max_length=200)         # yang didengar atau dibaca penonton di pembuka
    belokan: str = Field(min_length=10, max_length=250)        # penutup yang membalik dugaan
    pilar: Pilar
    format: Format
    alasan_format: str = Field(min_length=10, max_length=300)
    tanpa_tren: str = Field(min_length=10, max_length=250)     # uji 1: ceritanya bila trennya dihapus; harus tetap lucu
    kenapa_kita: str = Field(min_length=10, max_length=250)    # uji 2: kenapa hanya cocok untuk tokoh itu


class KartuTren(BaseModel):
    nama: str = Field(min_length=2, max_length=60)
    ejaan_dicoba: list[str] = []
    yakin: bool                                                # False = artinya belum pasti; tidak dipakai
    arti: str = Field(min_length=20, max_length=600)
    # Enam isian ini wajib lengkap hanya untuk kartu yang bisa dipakai (`_lengkap`). Tren yang dihindari atau belum pasti artinya
    # cukup arti, 1 sumber, dan alasannya: memaksa contoh pakai di sana hanya mengundang karangan.
    asal_usul: str = Field(default="", max_length=600)
    sumber: list[SumberTren] = Field(min_length=1)
    contoh: list[ContohPakai] = Field(default=[], max_length=5)
    contoh_salah: ContohSalah = ContohSalah()
    letak_lucu: str = Field(default="", max_length=400)
    pro: str = Field(default="", max_length=300)
    kontra: str = Field(default="", max_length=300)
    status: Literal["naik", "puncak", "turun", "basi"]
    perkiraan_basi: date
    risiko: Literal["aman", "hati-hati", "hindari"]
    alasan_risiko: str = Field(min_length=10, max_length=400)
    ide: list[Ide] = []
    alasan_lewati: str = ""                                    # wajib bila tidak ada ide
    # Diisi program dari penilaian harian (dalang/tren_harian.py), bukan oleh agen: tanda untuk admin, kartunya tetap bisa dipakai.
    dugaan_basi: date | None = None
    dugaan_alasan: str = ""

    @field_validator("ide")
    @classmethod
    def _tiga(cls, v: list[Ide]) -> list[Ide]:
        if len(v) not in (0, 3):
            raise ValueError(f"tulis tepat 3 ide, atau kosongkan bila trennya tidak nyambung (dapat {len(v)})")
        return v

    def _lengkap(self) -> None:
        for nama, isi, minimal in (("asal_usul", self.asal_usul, 20), ("letak_lucu", self.letak_lucu, 15), ("pro", self.pro, 10),
                                   ("kontra", self.kontra, 10), ("contoh_salah.teks", self.contoh_salah.teks, 5),
                                   ("contoh_salah.kenapa", self.contoh_salah.kenapa, 10)):
            if len(isi.strip()) < minimal:
                raise ValueError(f"{nama} belum diisi: tren yang mau dipakai harus dipahami dulu")
        if len(self.contoh) < 3:
            raise ValueError(f"contoh: butuh 3 kalimat nyata dari sumbernya (dapat {len(self.contoh)})")
        situs = {(urlsplit(s.url).hostname or "").lower().removeprefix("www.") for s in self.sumber}
        if len(situs) < 2:
            raise ValueError("arti dan asal-usul butuh minimal 2 situs berbeda")

    @model_validator(mode="after")
    def _utuh(self):
        if self.yakin and self.risiko != "hindari":
            self._lengkap()
        if not self.yakin and len(self.ejaan_dicoba) < 2 and len(self.alasan_lewati.strip()) < 10:
            raise ValueError("artinya belum pasti: coba minimal 2 ejaan lain dan catat di ejaan_dicoba, atau jelaskan di alasan_lewati")
        if self.risiko != "hindari" and (m := PEKA_RE.search(f"{self.nama} {self.arti} {self.asal_usul}")):
            raise ValueError(f"menyangkut '{m.group(0)}': duka, bencana, SARA, dan politik selalu berisiko `hindari`")
        if self.ide and (self.risiko == "hindari" or not self.yakin):
            raise ValueError("tren yang dihindari atau belum pasti artinya tidak diberi ide")
        if not self.ide and self.risiko != "hindari" and self.yakin and len(self.alasan_lewati.strip()) < 10:
            raise ValueError("tanpa ide: isi alasan_lewati (kenapa tidak nyambung dengan tokoh dan gang kita)")
        return self


def tokoh_aktif(root: Path = ROOT) -> list[dict]:
    try:
        d = yaml.safe_load((root / "config" / "tokoh.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return []
    return [t for t in d.get("tokoh") or [] if isinstance(t, dict) and t.get("status") == "aktif" and t.get("nama")]


def _sebut(teks: str, t: dict) -> bool:
    """Nama lengkap, id, atau kata nama yang bukan sapaan ("Mang Galon" → "galon")."""
    kata = {str(t.get("id") or "").lower(), str(t["nama"]).lower(), *(w for w in str(t["nama"]).lower().split() if w not in SAPAAN)}
    return any(k and re.search(rf"\b{re.escape(k)}\b", teks.lower()) for k in kata)


def periksa(kartu: list[KartuTren], hari: date, root: Path = ROOT) -> list[str]:
    """Galat yang tidak terlihat skema: umur sumber, trennya terdengar di pembuka, dan dua uji jembatan (tanpa tren tetap jadi cerita;
    hanya cocok untuk tokoh kita)."""
    from dalang import fakta

    galat, aktif = [], tokoh_aktif(root)
    nama_aktif = ", ".join(str(t["nama"]) for t in aktif)
    if len(kartu) > MAKS_KARTU:
        galat.append(f"kartu_tren maks {MAKS_KARTU} (dapat {len(kartu)})")
    if len({k.nama.lower() for k in kartu}) < len(kartu):
        galat.append("kartu_tren: ada nama yang kembar")
    for k in kartu:
        baru = max(s.tanggal for s in k.sumber)
        if baru > hari:
            galat.append(f"kartu '{k.nama}': sumber bertanggal {baru}, sesudah tanggal riset")
        elif (hari - baru).days > MAKS_UMUR_SUMBER:
            galat.append(f"kartu '{k.nama}': sumber terbarunya {baru}, sudah lebih dari {MAKS_UMUR_SUMBER} hari")
        kata = [w for w in re.findall(r"[a-z0-9]{3,}", k.nama.lower()) if w not in KATA_UMUM]
        ada = lambda teks: any(re.search(rf"\b{re.escape(w)}", teks.lower()) for w in kata)
        for n, i in enumerate(k.ide, 1):
            di = f"kartu '{k.nama}' ide {n}"
            pelaku = [t for t in aktif if _sebut(i.tokoh, t)]
            if not pelaku:
                galat.append(f"{di}: tokoh '{i.tokoh}' bukan tokoh aktif; pilih {nama_aktif}")
            elif not any(_sebut(i.kenapa_kita, t) for t in pelaku):
                galat.append(f"{di}: `kenapa_kita` terlalu umum; sebut {pelaku[0]['nama']} dan sifatnya yang membuat ide ini hanya cocok untuknya")
            if i.cara in ("kata", "kemiripan") and kata and not ada(i.kalimat):
                galat.append(f"{di}: `kalimat` tidak menyebut trennya, jadi penonton tidak menangkap jembatannya")
            if ada(i.tanpa_tren):
                galat.append(f"{di}: `tanpa_tren` masih menyebut trennya; tulis ceritanya saja")
            galat += fakta.cek_teks(f"{i.kalimat} {i.belokan} {i.tanpa_tren}", root, konteks=di, pilar=i.pilar.value)
    return galat


def alasan_tolak(k: KartuTren, hari: date) -> str:
    """Kosong = boleh dipakai hari ini."""
    if not k.yakin:
        return "artinya belum pasti"
    if k.risiko == "hindari":
        return "berisiko, dihindari"
    if k.status == "basi" or k.perkiraan_basi < hari:
        return "sudah basi"
    if not k.ide:
        return "tidak nyambung dengan cerita kita"
    return ""


def diduga_basi(k: KartuTren, hari: date) -> bool:
    """Belum lewat perkiraan semula, tetapi Anoman menilai sudah lewat pada `hari`."""
    return bool(k.dugaan_basi and k.dugaan_basi < hari)


def cepat(k: KartuTren, hari: date) -> bool:
    return not alasan_tolak(k, hari) and (k.perkiraan_basi - hari).days <= HARI_CEPAT


def maksimal(jumlah_konten: int) -> int:
    """Paling banyak 6 dari 10 konten memakai tren; selalu boleh satu. Sisanya cerita sendiri, supaya akun ini tidak hanya menumpang."""
    return max(1, round(jumlah_konten * PORSI_MAKS))


def minimal(jumlah_konten: int) -> int:
    """Selama kartunya ada, setengah minggu harus berjembatan tren."""
    return max(1, jumlah_konten // 2)


def ringkas(k: KartuTren) -> str:
    """Satu baris untuk agen penulis: cukup untuk memakai trennya dengan benar."""
    ide = " | ".join(f"{i.kalimat} ({i.tokoh}; cara: {i.cara}; kesamaannya: {i.kesamaan}; belokannya: {i.belokan})" for i in k.ide)
    return (f"{k.nama}: {k.arti} Lucunya: {k.letak_lucu} Salah pakai: \"{k.contoh_salah.teks}\" ({k.contoh_salah.kenapa}) "
            f"Risiko {k.risiko}: {k.alasan_risiko} "
            + (f"Diduga lewat {k.dugaan_basi}, dahulukan tren lain. " if k.dugaan_basi else "") + f"Ide: {ide}")


def berkas_harian(root: Path = ROOT) -> Path:
    return root / "data" / "tren" / "harian.json"


def harian(root: Path = ROOT) -> dict:
    """Pembaruan harian (dalang/tren_harian.py); selalu punya `diperbarui`, `ubah`, `kartu`, `audio`."""
    kosong = {"diperbarui": "", "ubah": [], "kartu": [], "audio": []}
    try:
        d = json.loads(berkas_harian(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return kosong
    return {**kosong, **d} if isinstance(d, dict) else kosong


def terbaru(root: Path = ROOT, hari: date | None = None) -> list[KartuTren]:
    """Kartu di brief terbaru ditambah pembaruan harian, apa pun keadaannya. Yang ditulis belakangan yang berlaku.

    Anoman yang menilai sebuah tren basi lebih cepat dari perkiraan semula hanya MENANDAInya (`dugaan_basi`); kartunya baru keluar
    pada tanggal semula (keputusan operator 28 Des 2026, supaya ide bagus tidak hilang karena penilaian keliru). Risiko yang naik
    menjadi `hindari` tetap langsung berlaku."""
    from dalang import brief

    b, h = brief.terbaru(root, hari), harian(root)
    sejak = b.tanggal_riset.isoformat() if b else ""
    kartu = {k.nama.lower(): k for k in b.kartu_tren} if b else {}
    ditulis = dict.fromkeys(kartu, sejak)                       # penilaian harian hanya berlaku untuk kartu yang ditulis sebelum atau pada hari itu
    for x in h["kartu"]:
        k = KartuTren.model_validate(x["kartu"])
        if k.nama.lower() not in kartu or x["tanggal"] >= sejak:
            kartu[k.nama.lower()], ditulis[k.nama.lower()] = k, x["tanggal"]
    for u in h["ubah"]:
        if (k := kartu.get(u["nama"].lower())) and u["tanggal"] >= ditulis[k.nama.lower()]:
            sampai = date.fromisoformat(u["perkiraan_basi"])
            if u["status"] == "basi":
                sampai = min(sampai, date.fromisoformat(u["tanggal"]) - timedelta(days=1))
            kartu[k.nama.lower()] = k.model_copy(update={
                "status": "turun" if u["status"] == "basi" else u["status"], "perkiraan_basi": max(sampai, k.perkiraan_basi), "risiko": u["risiko"],
                "dugaan_basi": sampai if sampai < k.perkiraan_basi else None, "dugaan_alasan": u["alasan"] if sampai < k.perkiraan_basi else "",
                "alasan_risiko": u["alasan"] if u["risiko"] != k.risiko else k.alasan_risiko, "ide": [] if u["risiko"] == "hindari" else k.ide})
    return list(kartu.values())


def versi_kini(kartu: list[KartuTren], root: Path = ROOT) -> list[KartuTren]:
    """Kartu yang sama (urutan tetap) dengan keadaan terbarunya: brief bisa menyebut puncak padahal pagi ini sudah basi."""
    kini = {k.nama.lower(): k for k in terbaru(root)}
    return [kini.get(k.nama.lower(), k) for k in kartu]


def siap(root: Path = ROOT, hari: date | None = None) -> list[KartuTren]:
    """Kartu yang boleh dipakai hari ini, yang paling cepat basi dulu; yang diduga sudah basi paling belakang."""
    hari = hari or date.today()
    return sorted((k for k in terbaru(root, hari) if not alasan_tolak(k, hari)), key=lambda k: (diduga_basi(k, hari), k.perkiraan_basi))


def tampil(k: KartuTren, hari: date) -> str:
    """Kartu lengkap untuk dibaca manusia (terminal)."""
    tolak, sisa = alasan_tolak(k, hari), (k.perkiraan_basi - hari).days
    label = f"TIDAK DIPAKAI: {tolak}" if tolak else f"JALUR CEPAT, sisa {sisa} hari" if cepat(k, hari) else f"siap, sisa {sisa} hari"
    out = [f"## {k.nama} [{label}]", f"Arti: {k.arti}", f"Asal: {k.asal_usul}",
           *[f"  - {s.tanggal} {s.url}" for s in k.sumber], "Contoh:", *[f"  - {c.teks}" for c in k.contoh],
           f"Salah pakai: {k.contoh_salah.teks} ({k.contoh_salah.kenapa})", f"Lucunya: {k.letak_lucu}", f"Pro: {k.pro}", f"Kontra: {k.kontra}",
           f"Status: {k.status}, basi sekitar {k.perkiraan_basi}. Risiko: {k.risiko} ({k.alasan_risiko})"]
    for n, i in enumerate(k.ide, 1):
        out += [f"Ide {n} [{i.pilar.value}, {i.format.value}]: {i.kalimat}", f"  {i.situasi} -> {i.kesamaan} -> {i.tokoh}: {i.belokan}",
                f"  Tanpa tren: {i.tanpa_tren}", f"  Kenapa kita: {i.kenapa_kita}", f"  Format: {i.alasan_format}"]
    if not k.ide:
        out.append(f"Tanpa ide: {k.alasan_lewati or tolak}")
    return "\n".join(out)
