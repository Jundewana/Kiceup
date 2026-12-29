"""Keputusan admin dari ponsel, dipakai bersama bot Telegram dan Discord (dan pemicu agen yang juga dipakai Panggung).

Tiap pesan berisi satu konten dengan tombol yang membawa VERSI isinya: bila rencana ditulis ulang atau video dirender ulang
sesudah pesan dikirim, tombol lama ditolak, jadi admin tidak pernah menyetujui sesuatu yang belum ia lihat. Penulisan status
tetap lewat persetujuan.py → board.py. Tidak ada yang diposting.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from dalang import antrean, asal, audio_tren, bahasa, persetujuan, revisi
from dalang import gambar as gambar_mod
from dalang.board import Board, BoardError
from dalang.panggung import tugas as tugas_mod
from dalang.schemas import Status, Task

GERBANG = {"rencana": Status.direncanakan, "tayang": Status.siap_disetujui}
PUTUSAN = {"rencana": ("setuju", "revisi", "batal"), "tayang": ("setuju", "revisi")}
LABEL = {"setuju": "Setuju", "revisi": "Revisi", "batal": "Batalkan"}
_G = {"rencana": "r", "tayang": "t"}
_A = {"setuju": "s", "revisi": "r", "batal": "b"}
_KODE_RE = re.compile(r"^k:([rt]):(T\d{2}-\d{2}):([0-9a-f]{8}):([srb])$")
HARI = ("Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min")
BULAN = ("Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des")
MAKS_PRATINJAU = 9_500_000          # Discord tanpa boost menolak berkas > 10 MB


@dataclass(frozen=True)
class Menunggu:
    gerbang: str
    id: str
    minggu: str
    versi: str
    teks: str
    reel: Path | None = None
    gambar: tuple[Path, ...] = ()                # poster atau carousel, urut menurut halaman


def _papan(root: Path) -> Board:
    return Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")


def _jadwal(t: Task) -> str:
    try:
        d = date.fromisoformat(t.tanggal_tayang)
    except ValueError:
        return f"{t.tanggal_tayang} {t.jam_tayang}".strip()
    return f"{HARI[d.weekday()]} {d.day} {BULAN[d.month - 1]} {t.jam_tayang}".strip()


def _sidik(*bagian: object) -> str:
    return hashlib.sha1("|".join(str(b) for b in bagian).encode("utf-8")).hexdigest()[:8]


# ---------------------------------------------------------------- apa yang menunggu
def _ringkas(teks: str, maks: int) -> str:
    teks = " ".join(teks.split())
    if len(teks) <= maks:
        return teks
    potong = teks.rfind(" ", 0, maks)
    return teks[:potong if potong > maks // 2 else maks].rstrip(" ,;:") + "…"


def _item_rencana(t: Task, root: Path, bahan: dict, sudah: dict[tuple[str, str], str] | None = None) -> Menunggu:
    """Pesan satu butir rencana. Catatan yang sama dengan butir sebelumnya di minggu itu (Perencana sering menyalinnya ke banyak
    butir) ditulis sekali penuh, selanjutnya hanya ditunjuk; supaya pesan di ponsel tetap pendek dan terbaca."""
    isi = bahan.get(t.id, {})
    baris = [f"RENCANA {t.id} · {_jadwal(t)} · {t.pilar.value}", t.judul_kerja]
    catatan = []
    for p in isi.get("peringatan") or []:
        pertama = (sudah if sudah is not None else {}).setdefault((t.minggu, " ".join(p.split()).lower()), t.id)
        catatan.append(f"- {_ringkas(p, 170)}" if pertama == t.id else f"- sama dengan catatan {pertama}: {_ringkas(p, 45)}")
    if catatan:
        baris += ["", "Catatan:"] + catatan
    if isi.get("alasan"):
        baris += ["", f"Alasan: {_ringkas(isi['alasan'], 170)}"]
    versi = _sidik("r", t.judul_kerja, t.tanggal_tayang, t.jam_tayang, t.format.value, t.pilar.value)
    return Menunggu("rencana", t.id, t.minggu, versi, "\n".join(baris))


def _item_tayang(t: Task, root: Path) -> Menunggu:
    reel = tugas_mod.reel_path(t.id, root)
    _, ringkas = tugas_mod.tahap_tugas(t, root)
    gambar = () if ringkas["video"] else tuple(gambar_mod.hasil(t.id, root))
    jenis = "VIDEO" if ringkas["video"] else "GAMBAR"
    baris = [f"{jenis} {t.id} · {_jadwal(t)} · {t.pilar.value}", t.judul_kerja]
    if ringkas.get("skor") is not None:
        baris.append(f"QA skor {ringkas['skor']} dari 5")
    if ringkas.get("catatan_qa"):
        baris += ["", "Catatan QA (tidak menolak, Anda yang memutuskan):"] + [f"- {_ringkas(bahasa.rapikan(c), 170)}" for c in ringkas["catatan_qa"]]
    if sound := audio_tren.baris_pesan(ringkas.get("sound")):
        baris += [""] + sound
    if ringkas.get("caption"):
        baris += ["", "Caption:", ringkas["caption"], " ".join(ringkas.get("hashtag") or [])]
    stat = reel.stat() if reel else None
    berkas = [(p.stat().st_mtime_ns, p.stat().st_size) for p in gambar]
    versi = _sidik("t", stat and stat.st_mtime_ns, stat and stat.st_size, ringkas.get("caption"), *berkas)
    return Menunggu("tayang", t.id, t.minggu, versi, "\n".join(baris).strip(), reel, gambar)


def daftar_menunggu(root: Path) -> list[Menunggu]:
    semua = _papan(root).list()
    bahan: dict[str, dict] = {}
    for minggu in {t.minggu for t in semua if t.status == Status.direncanakan}:
        bahan.update(tugas_mod.bahan_rencana(root, minggu, [t for t in semua if t.minggu == minggu])[0])
    out, sudah = [], {}
    for t in semua:
        if t.status == Status.siap_disetujui:
            out.append(_item_tayang(t, root))
        elif t.status == Status.direncanakan:
            out.append(_item_rencana(t, root, bahan, sudah))
    return out


def cari(root: Path, gerbang: str, task_id: str) -> Menunggu | None:
    return next((i for i in daftar_menunggu(root) if i.gerbang == gerbang and i.id == task_id), None)


# ---------------------------------------------------------------- tombol
def kode(item: Menunggu, aksi: str) -> str:
    """Isi tombol (Telegram membatasi 64 byte)."""
    return f"k:{_G[item.gerbang]}:{item.id}:{item.versi}:{_A[aksi]}"


def urai(data: str) -> tuple[str, str, str, str] | None:
    """(gerbang, id, versi, aksi) atau None."""
    m = _KODE_RE.match(data or "")
    if not m:
        return None
    g = next(k for k, v in _G.items() if v == m.group(1))
    return g, m.group(2), m.group(3), next(k for k, v in _A.items() if v == m.group(4))


def periksa(root: Path, gerbang: str, task_id: str, versi: str) -> Menunggu:
    """Konten yang masih menunggu dengan isi yang sama seperti saat pesan dikirim; selain itu PutusanGagal."""
    item = cari(root, gerbang, task_id)
    if item is None:
        raise persetujuan.PutusanGagal(f"{task_id} tidak lagi menunggu keputusan (mungkin sudah diputuskan).")
    if item.versi != versi:
        raise persetujuan.PutusanGagal(f"Isi {task_id} sudah berubah sejak pesan ini dikirim; lihat pesan terbaru.")
    return item


# ---------------------------------------------------------------- menerapkan keputusan
def bagi_kerja(root: Path, minggu: str, hasil: list, pekerja_cepat=None) -> dict:
    """Sesudah keputusan rencana: yang direvisi ke Kresna, yang disetujui ke Cepot. Keputusan tetap tercatat bila gagal."""
    minta = [("rencana", minggu)] if any(t.status == Status.revisi_rencana for t in hasil) else []
    minta += [("naskah", t.id) for t in hasil if t.status == Status.disetujui]
    if not minta:
        return {}
    try:
        antre = [antrean.antrekan(jenis, sasaran, root)["kunci"] for jenis, sasaran in minta]
        (pekerja_cepat or antrean.mulai_pekerja)(root)
    except (antrean.AntreanGagal, OSError) as e:
        return {"pekerjaan_galat": str(e)}
    return {"pekerjaan": antre}


def putuskan(root: Path, gerbang: str, task_id: str, versi: str, putusan: str, catatan: str, via: str, *,
             otomatis: bool = True, pekerja=None, pekerja_cepat=None) -> str:
    """Terapkan satu keputusan dari ponsel dan nyalakan agennya. Mengembalikan kalimat untuk admin."""
    if gerbang not in GERBANG or putusan not in PUTUSAN[gerbang]:
        raise persetujuan.PutusanGagal("Keputusan tidak dikenal.")
    item = periksa(root, gerbang, task_id, versi)
    board = _papan(root)
    if putusan == "revisi" or (gerbang, putusan) == ("rencana", "setuju"):
        asal.catat(root, task_id, via.lower())                 # agen akan bekerja: hasilnya kembali ke platform ini
    else:
        asal.hapus(root, task_id)
    try:
        if gerbang == "rencana":
            hasil = persetujuan.putuskan_rencana(board, item.minggu, [{"id": task_id, "putusan": putusan, "catatan": catatan}], via)
            galat = bagi_kerja(root, item.minggu, hasil, pekerja_cepat).get("pekerjaan_galat") if otomatis else None
            pesan = {"setuju": "disetujui. Cepot menulis naskahnya.", "revisi": "dikirim ke Kresna untuk ditulis ulang.",
                     "batal": "dibatalkan."}[putusan]
        else:
            persetujuan.putuskan_tayang(board, task_id, putusan == "setuju", via, catatan)
            galat = None
            if putusan == "revisi" and otomatis:
                try:
                    revisi.antrekan(task_id, root, catatan)
                    (pekerja or revisi.mulai_pekerja)(root)
                except (revisi.RevisiGagal, OSError) as e:
                    galat = str(e)
            pesan = "disetujui, dijadwalkan tayang." if putusan == "setuju" else "dikirim ke Nakula untuk direvisi."
    except BoardError as e:
        raise persetujuan.PutusanGagal(str(e)) from None
    if not otomatis and putusan != "batal":
        pesan = "tercatat di papan tugas."
    return f"{task_id} {pesan}" + (f" Agen gagal dinyalakan: {galat}" if galat else "")


# ---------------------------------------------------------------- yang perlu dikirim
def belum_terkirim(root: Path, terkirim: dict, gerbang: str | None = None, minggu: str | None = None, *,
                   platform: str | None = None, aktif: list[str] | None = None) -> list[Menunggu]:
    """`platform` diisi bot: konten yang diminta dari platform lain (dan bot itu aktif) tidak dikirim di sini."""
    peminta = asal.baca(root)
    return [i for i in daftar_menunggu(root) if terkirim.get(f"{i.gerbang}:{i.id}") != i.versi
            and gerbang in (None, i.gerbang) and minggu in (None, i.minggu) and asal.boleh(peminta, i.id, platform, aktif)]


def tandai(terkirim: dict, item: Menunggu) -> None:
    terkirim[f"{item.gerbang}:{item.id}"] = item.versi


def kegagalan_untuk(root: Path, daftar: list, platform: str | None, aktif: list[str] | None) -> list[tuple[str, str]]:
    """Dari hasil kegagalan(): yang perlu dikirim bot `platform` (kegagalan tanpa ID konten dikirim ke semua)."""
    peminta = asal.baca(root)
    return [(k, teks) for k, teks in daftar
            if not (m := re.search(r"T\d{2}-\d{2}", k)) or asal.boleh(peminta, m.group(0), platform, aktif)]


def kegagalan(root: Path) -> list[tuple[str, str]]:
    """(kunci unik, kalimat) untuk pekerjaan agen yang gagal dan masih perlu perhatian."""
    out = []
    for j in antrean.semua(root):
        if j["status"] == "gagal" and j.get("jenis") != "tren":        # dicoba lagi sendiri; keadaannya di halaman Tren
            out.append((f"gagal:{j['kunci']}:{j.get('selesai')}", f"GAGAL {j['sasaran']}: {j.get('pesan', '')}"))
    for t in _papan(root).list():
        j = tugas_mod._revisi(t, root)
        if j and j["status"] == "gagal":
            revisinya = "revisi gambar" if t.format.value in gambar_mod.FORMAT_GAMBAR else "revisi video"
            kata = {"buat": "video", "gambar": "gambar"}.get(j["mode"], revisinya)
            out.append((f"gagal:{kata}-{t.id}:{j.get('mulai')}", f"GAGAL {kata} {t.id}: {j.get('pesan', '')}"))
    return out


def pratinjau(reel: Path, root: Path, task_id: str) -> Path | None:
    """Salinan kecil (540 px) untuk dikirim ke ponsel; disimpan per versi video. None bila tidak bisa dibuat."""
    out = root / "racik" / "work" / task_id / f"pratinjau_{reel.stat().st_mtime_ns}.mp4"
    if not out.is_file():
        out.parent.mkdir(parents=True, exist_ok=True)
        sementara = out.with_name(out.stem + ".tmp.mp4")
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(reel), "-vf", "scale=540:-2", "-c:v", "libx264", "-crf", "30",
                            "-preset", "veryfast", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(sementara)],
                           check=True, timeout=180)
            sementara.replace(out)
        except (OSError, subprocess.SubprocessError):
            sementara.unlink(missing_ok=True)
            return None
    return out if out.stat().st_size <= MAKS_PRATINJAU else None
