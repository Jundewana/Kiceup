"""Pekerja video otomatis (Nakula): Claude Code tanpa layar → render → QA → Siap disetujui. Dua mode: `revisi` (tombol
Revisi di Panggung) dan `buat` (tombol Buat video: video baru dari naskah yang sudah lolos pemeriksaan).

Pembagian kerja: Claude hanya MENGUBAH berkas video tugas itu (tanpa Bash, izin dibatasi); program inilah yang membuat suara,
memeriksa tipe, membuat frame, merender, dan menjalankan QA, lalu mengirim galat balik ke Claude (maks MAKS_PANGGILAN).
Gagal di tahap mana pun → semua berkas dikembalikan dan tugas tetap Revisi edit.

Satu pekerja pada satu waktu (data/logs/revisi.lock, detaknya = waktu ubah berkas). Keadaan tiap tugas di
data/tasks/<ID>/revisi.json: antre → bekerja → selesai | gagal.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

import yaml

from dalang import dimensi, edit, events, kuota, pelajaran, referensi, resep, ritme, sampul, skill_terpakai
from dalang.board import Board, BoardError
from dalang.schemas import MAKS_DETIK_PENJELASAN, Status

ROOT = Path(__file__).resolve().parent.parent
MAKS_PANGGILAN = 5          # panggilan Claude per revisi (ubah, periksa frame, perbaikan)
BASI_DETIK = 60             # pekerja dianggap mati bila detak kuncinya lebih tua dari ini
DETAK_DETIK = 5
TENGGANG_ANTRE = 30         # antre tanpa pekerja lebih lama dari ini = pekerja gagal menyala
BATAS_CLAUDE = 1800          # detik; video penjelasan 3 menit punya banyak adegan
MODEL_BAWAAN = "claude-opus-5-5"     # edit video (keputusan operator 14 Des 2026); REVISI_MODEL di .env menggantinya
BATAS_PERINTAH = 2400        # render 3 menit = 5400 frame
ID_RE = re.compile(r"^T\d{2}-\d{2}$")
IMPOR_RE = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*)['"]([^'"]+)['"]""")
# Paket Remotion murni visual yang terpasang (skill `.agents/skills/remotion-*`): transisi antaradegan, bentuk, jalur SVG, motion blur,
# efek. Tidak termasuk paket yang memakai jaringan (captions, fonts, openai-whisper, elevenlabs) atau berkas.
IMPOR_SAH = re.compile(r"^(react|remotion|three|@react-three/fiber|@remotion/three|@remotion/(transitions|shapes|paths|motion-blur|effects)(/[A-Za-z0-9_\-]+)?"
                       r"|\.\./\.\./kit(3d)?|\./[A-Za-z0-9_\-]+)$")
# useFrame (R3F) bukan soal keamanan: ia membuat video 3D berkedip saat render, jadi ditolak sebelum dirender.
TERLARANG_RE = re.compile(r"\brequire\s*\(|\bfetch\s*\(|XMLHttpRequest|WebSocket|\beval\s*\(|\bprocess\.|https?://(?!www\.w3\.org)"
                          r"|\buseFrame\s*\(")

Claude = Callable[[str, str, "str | None"], "tuple[str, str | None]"]       # (prompt, id, sesi) → (jawaban, sesi)
Perintah = Callable[[list], "tuple[bool, str]"]                             # argumen `python -m ...` → (sukses, keluaran)
STATUS_BUAT = {Status.disetujui, Status.siap_diedit, Status.dianalisis, Status.revisi_edit}
KERANGKA = ("import React from 'react';\n\n// Kerangka sementara dari program; ditulis ulang oleh Claude.\n"
            "export const Video: React.FC = () => null;\n")


class RevisiGagal(Exception):
    pass


# ---------------------------------------------------------------- keadaan & kunci
def _berkas_job(task_id: str, root: Path) -> Path:
    return root / "data" / "tasks" / task_id / "revisi.json"


def _berkas_kunci(root: Path) -> Path:
    return root / "data" / "logs" / "revisi.lock"


def _papan(root: Path) -> Board:
    return Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")


def baca(task_id: str, root: Path = ROOT) -> dict | None:
    try:
        return json.loads(_berkas_job(task_id, root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _tulis(task_id: str, root: Path, job: dict) -> dict:
    return tulis_atomik(_berkas_job(task_id, root), job)


def tulis_atomik(p: Path, job: dict) -> dict:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
    for sisa in range(20, -1, -1):          # Windows: gagal sesaat bila server sedang membaca
        try:
            tmp.replace(p)
            return job
        except PermissionError:
            if not sisa:
                raise
            time.sleep(0.05)
    return job


def pekerja_hidup(root: Path = ROOT, kini: float | None = None) -> bool:
    return kunci_hidup(_berkas_kunci(root), kini)


def kunci_hidup(kunci: Path, kini: float | None = None) -> bool:
    try:
        return (kini or time.time()) - kunci.stat().st_mtime < BASI_DETIK
    except OSError:
        return False


def keadaan(task_id: str, root: Path = ROOT, kini: float | None = None) -> dict | None:
    """Isi revisi.json, tetapi pekerjaan yang ditinggal mati dilaporkan gagal (supaya Panggung tidak berputar selamanya)."""
    return nilai_keadaan(baca(task_id, root), _berkas_kunci(root), kini)


def nilai_keadaan(job: dict | None, kunci: Path, kini: float | None = None, pakai_claude: Callable[[dict], bool] = lambda j: True) -> dict | None:
    """`pakai_claude`: pekerjaan mana yang ikut menunggu bila kuota Claude habis (jalur naskah tidak memakai Claude)."""
    if not job:
        return None
    kini = kini or time.time()
    berkas_kuota = kunci.parent / "kuota.json"
    if job.get("status") == "antre" and pakai_claude(job) and (pulih := kuota.jeda_berkas(berkas_kuota, kini)):
        return {**job, "menunggu_kuota": True, "pesan": kuota.pesan_tunggu(pulih, kini)}      # menunggu, bukan pekerja mati
    if job.get("status") in ("antre", "bekerja") and not kunci_hidup(kunci, kini):
        if job["status"] == "bekerja":
            return {**job, "status": "gagal", "pesan": "Pekerja berhenti di tengah jalan. Tekan Coba lagi."}
        acuan = max(job.get("diminta", 0), kuota.pulih_berkas(berkas_kuota) if pakai_claude(job) else 0)
        if kini - acuan > TENGGANG_ANTRE:
            return {**job, "status": "gagal", "pesan": "Pekerja tidak berjalan. Tekan Coba lagi."}
    return job


class Kunci:
    """Hanya satu pekerja. Berkas kunci dibuat eksklusif; selama dipegang, waktu ubahnya diperbarui berkala."""

    def __init__(self, root: Path, path: Path | None = None) -> None:
        self.path = path or _berkas_kunci(root)
        self._henti = threading.Event()
        self._benang: threading.Thread | None = None

    def ambil(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(2):
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except (FileExistsError, PermissionError):
                if kunci_hidup(self.path):
                    return False
                self.path.unlink(missing_ok=True)
                continue
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            self._henti.clear()
            self._benang = threading.Thread(target=self._detak, daemon=True)
            self._benang.start()
            return True
        return False

    def _detak(self) -> None:
        while not self._henti.wait(DETAK_DETIK):
            try:
                os.utime(self.path)
            except OSError:
                return

    def lepas(self) -> None:
        self._henti.set()
        if self._benang:
            self._benang.join(timeout=2)
        self.path.unlink(missing_ok=True)


# ---------------------------------------------------------------- antrean
CATATAN_ULANG_QA = ("Coba lagi sesudah pemeriksaan gagal: render ulang video ini dan perbaiki hanya yang ditolak pemeriksaan; isi, gaya, "
                    "dan naskah tetap.")


def tandai_catatan(catatan: str) -> str:
    """Catatan revisi dari terminal (`dalang ubah <ID> "Revisi edit" --catatan ...`) diberi awalan yang dicari
    `catatan_dari_papan`; tanpa awalan itu revisi gagal "tidak ada catatan revisi"."""
    catatan = (catatan or "").strip()
    if not catatan or catatan.startswith(("revisi admin:", "revisi operator:")):
        return catatan
    return f"revisi operator: {catatan}"


def catatan_dari_papan(task_id: str, root: Path = ROOT) -> str:
    """Catatan revisi terakhir dari admin; bila tidak ada (ditolak QA), masalah dari qa.json."""
    t = _papan(root).get(task_id)
    for bagian in reversed(t.catatan.split(" | ")):
        if bagian.startswith(("revisi admin:", "revisi operator:")):
            return bagian.split(":", 1)[1].strip()
    try:
        qa = json.loads((root / "data" / "tasks" / task_id / "qa.json").read_text(encoding="utf-8"))
        return "; ".join(qa.get("masalah", []))
    except (OSError, ValueError):
        return ""


def antrekan(task_id: str, root: Path = ROOT, catatan: str = "", gaya: str | None = None) -> dict:
    """Antre revisi video. `gaya` (nama di kit/gaya.json) = ganti gaya visual video animasi: data.json dibuat ulang dengan gaya itu
    (narasi sama) lalu Claude menulis ulang tampilannya dengan token tema gaya baru."""
    if not ID_RE.match(task_id):
        raise RevisiGagal(f"ID tugas tidak valid: {task_id!r}")
    if gaya is not None:
        if gaya not in edit.daftar_gaya(root):
            raise RevisiGagal(f"gaya '{gaya}' tidak ada; pilihan: {', '.join(edit.daftar_gaya(root))}")
        if video_footage(task_id, root):
            raise RevisiGagal(f"{task_id} video footage asli; gaya visual hanya untuk video animasi.")
    lama = keadaan(task_id, root)
    if lama and lama["status"] in ("antre", "bekerja"):
        return lama
    try:
        t = _papan(root).get(task_id)
    except BoardError as e:
        raise RevisiGagal(str(e)) from None
    terputus = t.status == Status.dirender and (_cadangan(task_id, root) / "lengkap").exists()
    if t.status != Status.revisi_edit and not terputus:
        raise RevisiGagal(f"{task_id} berstatus {t.status.value}, bukan Revisi edit.")
    if not (_folder_video(task_id, root) / "Video.tsx").exists() and not (root / "data" / "tasks" / task_id / "skit.json").exists() \
            and not video_footage(task_id, root) and "[produksi: footage]" not in (t.catatan or "") \
            and not alasan_tak_bisa_buat(t, root):
        # T52-09: pembuatan yang gagal memulihkan berkas ke keadaan tanpa video, jadi tidak ada yang bisa direvisi: dibuat ulang
        return antrekan_buat(task_id, root)
    if gaya and not catatan:
        catatan = f"Tampilkan ulang video ini dalam gaya {edit.daftar_gaya(root)[gaya].get('nama', gaya)} ({gaya}); isi dan narasi tetap."
    catatan = " ".join((catatan or catatan_dari_papan(task_id, root)).split())
    if not catatan and "QA render menolak" in t.catatan:          # Coba lagi sesudah ditolak QA: qa.json bisa sudah dipulihkan (T52-09)
        catatan = CATATAN_ULANG_QA
    if not catatan:
        raise RevisiGagal(f"{task_id}: tidak ada catatan revisi.")
    # video skit lama (HyperFrames) tidak punya kode Remotion untuk diubah: dibuat baru dengan catatan itu
    mode = "buat" if (root / "data" / "tasks" / task_id / "skit.json").exists() and \
        not (_folder_video(task_id, root) / "Video.tsx").exists() else "revisi"
    return _job_baru(task_id, root, mode, catatan,**({"gaya": gaya} if gaya else {}))


def _job_baru(task_id: str, root: Path, mode: str, catatan: str, **tambahan) -> dict:
    return _tulis(task_id, root, {"id": task_id, "mode": mode, "status": "antre", "catatan": catatan, "diminta": time.time(),
                                  "tahap": "Menunggu giliran", "simpul": "Racik", "pesan": "", "mulai": None, "selesai": None,
                                  **tambahan})


SUMBER_FOOTAGE = ("folder", "unggah")


CATATAN_SUARA_MANUSIA = """
## Suara = rekaman manusia (tetap)
Narasi video ini direkam operator; `data/tasks/{id}/narasi.txt` adalah hasil transkripsinya dan **tidak boleh diubah** (suaranya
tidak bisa dibuat ulang). Jangan menulis ulang narasi; sesuaikan klip, teks layar, dan caption dengan yang diucapkan. Waktu ucapan
ada di `data.json` (`kata[]`, `frasa[]`). Transkripsi bisa keliru mengeja (nama tempat, istilah): bacalah maksudnya, tetapi teks
layar dan caption memakai ejaan yang benar dan fakta dari `config/akun.yaml`. Bila ucapan memuat klaim yang tidak ada di akun.yaml
(mis. "nomor satu", "termurah", "harga bersahabat"), jangan mengulanginya di teks layar atau caption.
"""


CATATAN_NASKAH_ADMIN = """
## Naskah = naskah ditulis admin (tetap)
`data/tasks/{id}/narasi.txt` ditulis atau diubah admin dan **tidak boleh diubah**. Susun gerak dan teks layar mengikuti kalimat itu.
Bila ada klaim yang tidak ada di `config/akun.yaml`, jangan mengulanginya di teks layar atau caption.
Cerita video mengikuti naskah admin, bukan naskah atau konsep Cepot di kreatif.json; `caption.json` juga menceritakan hal yang sama
dengan naskah admin (hook caption diambil dari naskah itu).
"""


def suara_manusia(task_id: str, root: Path = ROOT, job: dict | None = None) -> bool:
    """Suara video ini rekaman manusia (job meminta, atau data.json bertanda `suara: manusia`)."""
    if (job or {}).get("suara") == "manusia":
        return True
    try:
        return json.loads((root / "racik" / "remotion" / "public" / task_id / "data.json").read_text(encoding="utf-8")).get("suara") == "manusia"
    except (OSError, ValueError, AttributeError):
        return False


def video_footage(task_id: str, root: Path = ROOT, job: dict | None = None) -> bool:
    """Video ini dibuat dari footage asli (bukan animasi): pekerjaannya meminta sumber klip, atau data.json-nya bermode footage."""
    if (job or {}).get("sumber"):
        return True
    try:
        return json.loads((root / "racik" / "remotion" / "public" / task_id / "data.json").read_text(encoding="utf-8")).get("mode") == "footage"
    except (OSError, ValueError, AttributeError):
        return False


def _folder_video(task_id: str, root: Path) -> Path:
    return root / "racik" / "remotion" / "src" / "videos" / task_id


def _mode_cadangan(task_id: str, root: Path) -> str | None:
    """Mode pekerjaan yang meninggalkan cadangan utuh (terputus di tengah); None bila tidak ada."""
    try:
        return (_cadangan(task_id, root) / "lengkap").read_text(encoding="utf-8") or "revisi"
    except OSError:
        return None


SUARA = ("tts", "manusia")                         # Edge TTS dari naskah, atau voice over manusia (footage/masuk/<ID>/)


def alasan_tak_bisa_buat(t, root: Path = ROOT, sumber: str | None = None, suara: str = "tts") -> str:
    """Kosong = video baru bisa dibuat sekarang untuk tugas papan `t`. `sumber` ("folder" | "unggah") = dari footage asli;
    `suara` "manusia" = voice over rekaman Anda (footage/masuk/<ID>/)."""
    animasi = sumber == "animasi"                    # diminta animasi secara eksplisit: boleh walau rencananya footage
    if animasi:
        sumber = None
    if t.format.value not in edit.FORMAT_ANIMASI:
        return f"format {t.format.value} belum bisa dibuat (baru video)"
    if suara not in SUARA:
        return f"suara {suara!r} tidak dikenal (tts atau manusia)"
    if suara == "manusia":
        from dalang import footage_pakai
        if footage_pakai.rekaman_suara(t.id, root) is None:
            return f"belum ada audio voice over di footage/masuk/{t.id}/ (m4a, mp3, atau wav)"
    if sumber is not None and sumber not in SUMBER_FOOTAGE:
        return f"sumber klip {sumber!r} tidak dikenal (folder atau unggah)"
    if sumber is not None and t.format.value not in edit.FORMAT_DIDUKUNG:
        return f"footage asli baru bisa untuk format {', '.join(sorted(edit.FORMAT_DIDUKUNG))}, bukan {t.format.value}"
    if sumber is None and not animasi and "[produksi: footage]" in (t.catatan or ""):   # diminta footage asli: jangan diam-diam animasi
        return f"direncanakan memakai footage asli; pilih sumber klipnya (folder atau unggah) agar tidak dibuat sebagai animasi"
    terputus = _mode_cadangan(t.id, root) == "buat"
    if t.status not in STATUS_BUAT and not (terputus and t.status == Status.dirender):
        return f"berstatus {t.status.value}"
    if (_folder_video(t.id, root) / "Video.tsx").exists() and not terputus:
        return "video sudah ada; pakai Revisi untuk mengubahnya"
    if (root / "data" / "tasks" / t.id / "skit.json").exists() and t.status != Status.revisi_edit:
        return "video sudah ada; minta Revisi untuk membuatnya ulang"
    d = root / "data" / "tasks" / t.id
    if not naskah_lolos(d) or not (d / "kreatif.json").exists():
        return "naskah belum ditulis atau belum lolos pemeriksaan"
    from dalang import permintaan                    # diimpor di sini: permintaan memakai modul ini
    if permintaan.menunggu_pembuka(t.id, root):      # T52-17: dibuat lewat tombol Panggung, pilihan pembukanya terlewat
        return "menunggu Anda memilih pembuka di halaman Permintaan baru"
    if sumber:                                       # klipnya harus cukup SEKARANG, bukan baru ketahuan setelah antre
        from dalang import footage_pakai
        try:
            (footage_pakai.dari_folder if sumber == "folder" else footage_pakai.dari_unggahan)(t.id, t.pilar.value, _rencana(t.id, root)[1], root)
        except (footage_pakai.FootageGagal, RevisiGagal) as e:
            return str(e)
    return ""


def naskah_lolos(folder_tugas: Path) -> bool:
    try:
        return bool(json.loads((folder_tugas / "qa.json").read_text(encoding="utf-8")).get("lolos"))
    except (OSError, ValueError):
        return False


def suara_bawaan(task_id: str, root: Path = ROOT, sumber: str | None = None) -> str:
    """Pilihan admin di Panggung menang; tanpa pilihan: footage asli + ada audio di footage/masuk/<ID>/ → voice over manusia."""
    from dalang import footage_pakai, naskah_suara
    pilih, ada = naskah_suara.pilihan(task_id, root), footage_pakai.rekaman_suara(task_id, root)
    if pilih:
        return "manusia" if pilih == "manusia" and ada else "tts"
    return "manusia" if sumber and ada else "tts"


def antrekan_buat(task_id: str, root: Path = ROOT, sumber: str | None = None, suara: str | None = None) -> dict:
    """Antre pembuatan video baru. `sumber` None = animasi; "folder" atau "unggah" = dari footage asli (klip dicatat terpakai).
    `suara`: "manusia" = voice over rekaman Anda di footage/masuk/<ID>/ (ditranskripsi), "tts" = Edge TTS; kosong = manusia bila
    ada audio di folder itu, selain itu Edge TTS."""
    suara = suara or suara_bawaan(task_id, root, None if sumber == "animasi" else sumber)
    if not ID_RE.match(task_id):
        raise RevisiGagal(f"ID tugas tidak valid: {task_id!r}")
    lama = keadaan(task_id, root)
    if lama and lama["status"] in ("antre", "bekerja"):
        return lama
    try:
        t = _papan(root).get(task_id)
    except BoardError as e:
        raise RevisiGagal(str(e)) from None
    if alasan := alasan_tak_bisa_buat(t, root, sumber, suara):
        raise RevisiGagal(f"{task_id}: {alasan}.")
    tambahan = {"sumber": sumber, "suara": suara} if sumber and sumber != "animasi" else {"suara": suara} if suara == "manusia" else {}
    from dalang import permintaan                                  # diimpor di sini: permintaan memakai modul ini
    return _job_baru(task_id, root, "buat", permintaan.catatan_video(task_id, root), **tambahan)


def daftarkan_video(task_id: str, root: Path) -> None:
    """Kerangka Video.tsx + pendaftaran di src/videos/index.ts. Dikerjakan program: Claude tidak boleh mengubah berkas bersama."""
    folder = _folder_video(task_id, root)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "Video.tsx").write_text(KERANGKA, encoding="utf-8")
    indeks = folder.parent / "index.ts"
    teks = indeks.read_text(encoding="utf-8")
    if f"'{task_id}':" in teks:
        return
    if "\nexport const VIDEO" not in teks or "\n};" not in teks:
        raise RevisiGagal("src/videos/index.ts tidak berbentuk seperti yang diharapkan.")
    nama = task_id.replace("-", "_")
    teks = teks.replace("\nexport const VIDEO", f"import {{Video as {nama}}} from './{task_id}/Video';\n\nexport const VIDEO", 1)
    indeks.write_text(teks.replace("\n};", f"\n  '{task_id}': {nama},\n}};", 1), encoding="utf-8")


def konten_gambar(task_id: str, root: Path = ROOT) -> bool:
    """Pekerjaan tugas ini dikerjakan pembuat gambar (desain baru maupun revisi poster/carousel), bukan pembuat video."""
    if (baca(task_id, root) or {}).get("mode") == "gambar":
        return True
    try:
        return _papan(root).get(task_id).format.value not in edit.FORMAT_ANIMASI
    except BoardError:
        return False


def _antre_tertua(root: Path) -> str | None:
    if kuota.jeda(root):                            # semua pekerjaan jalur ini memakai Claude: tunggu kuotanya pulih
        return None
    jobs =[j for p in (root / "data" / "tasks").glob("*/revisi.json") if (j := baca(p.parent.name, root)) and j.get("status") == "antre"]
    return min(jobs, key=lambda j: j.get("diminta", 0))["id"] if jobs else None


def kerjakan_antrean(root: Path = ROOT, claude: Claude | None = None, perintah: Perintah | None = None) -> list[str] | None:
    """Kerjakan semua antrean satu per satu. None = pekerja lain sedang jalan (biar dia yang mengerjakan)."""
    selesai: list[str] = []
    while True:
        kunci = Kunci(root)
        if not kunci.ambil():
            return selesai or None
        try:
            while tid := _antre_tertua(root):
                susun = None                        # bawaan: izin pekerja video
                if konten_gambar(tid, root):
                    from dalang import gambar       # diimpor di sini: gambar.py memakai modul ini
                    susun = gambar.perintah_claude
                kerjakan(tid, root, claude or claude_asli(root, susun), perintah or perintah_asli(root))
                selesai.append(tid)
        finally:
            kunci.lepas()
        if not _antre_tertua(root):                 # permintaan yang masuk tepat saat kunci dilepas
            return selesai


# ---------------------------------------------------------------- cadangan
def _sasaran(task_id: str, mode: str = "revisi") -> list[str]:
    """Berkas yang dikembalikan bila pekerjaan gagal (relatif terhadap root)."""
    if mode == "gambar":
        from dalang import gambar
        return gambar.sasaran(task_id)
    return[f"data/tasks/{task_id}/narasi.txt", f"data/tasks/{task_id}/caption.json", f"data/tasks/{task_id}/qa.json",
            f"data/tasks/{task_id}/gaya_animasi.txt",
            f"racik/work/{task_id}/musik.json", f"racik/remotion/src/videos/{task_id}", f"racik/remotion/public/{task_id}",
            f"racik/output/{task_id}/reel.mp4"] + (["racik/remotion/src/videos/index.ts"] if mode == "buat" else [])


def _cadangan(task_id: str, root: Path) -> Path:
    return root / "racik" / "work" / task_id / "revisi_sebelum"


def _salin(asal: Path, tujuan: Path) -> None:
    tujuan.parent.mkdir(parents=True, exist_ok=True)
    if asal.is_dir():
        shutil.copytree(asal, tujuan)           # copy2: waktu ubah dipertahankan (dipakai cek "berubah sesudah render")
    else:
        shutil.copy2(asal, tujuan)


def cadangkan(task_id: str, root: Path = ROOT, mode: str = "revisi") -> None:
    d = _cadangan(task_id, root)
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    for rel in _sasaran(task_id, mode):
        if (root / rel).exists():
            _salin(root / rel, d / rel)
    (d / "lengkap").write_text(mode, encoding="utf-8")


def pulihkan(task_id: str, root: Path = ROOT) -> None:
    d = _cadangan(task_id, root)
    mode = _mode_cadangan(task_id, root)
    if mode is None:
        return
    for rel in _sasaran(task_id, mode):
        kini, lama = root / rel, d / rel
        if kini.is_dir():
            shutil.rmtree(kini)
        else:
            kini.unlink(missing_ok=True)
        if lama.exists():
            _salin(lama, kini)
    (d / "lengkap").unlink()


# ---------------------------------------------------------------- pipeline
def _sidik(task_id: str, root: Path) -> dict[str, str]:
    """Sidik isi berkas yang boleh diubah Claude."""
    berkas = [root / "data" / "tasks" / task_id / "narasi.txt", root / "data" / "tasks" / task_id / "caption.json",
              root / "racik" / "work" / task_id / "musik.json"]
    berkas += sorted((root / "racik" / "remotion" / "src" / "videos" / task_id).rglob("*"))
    return _sidik_berkas(berkas, root)


def _sidik_berkas(berkas: list[Path], root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in berkas if p.is_file()}


def sidik_folder(folder: Path, root: Path) -> dict[str, str]:
    return _sidik_berkas(sorted(folder.rglob("*")), root)


def galat_contoh(jejak: dict | None) -> str:
    """Resep: contoh yang wajib dibuka tapi belum dibuka = galat (dikirim balik ke Nakula; tidak dirender). Transkrip tidak
    terlacak = tidak bisa dibuktikan, tidak ditolak (dicatat "tidak terlacak" di skill_terpakai.json)."""
    belum = (jejak or {}).get("contoh_belum") if (jejak or {}).get("terlacak") else None
    if not belum:
        return ""
    return ("Contoh resep belum dibuka (wajib sebelum menulis kode): " + ", ".join(f"`{c}`" for c in belum)
            + ". Buka (Read) tiap berkas itu, lalu sesuaikan Video.tsx dengan struktur dan polanya sesuai blok resep.")


def cek_kode(task_id: str, root: Path, folder: Path | None = None, sah: re.Pattern = IMPOR_SAH) -> str:
    """Kode video/gambar dijalankan saat render: tolak impor/akses di luar kit. Kosong = aman."""
    folder = folder or _folder_video(task_id, root)
    masalah = []
    for p in sorted(folder.rglob("*")):
        if not p.is_file():
            continue
        if p.suffix not in (".ts", ".tsx"):
            masalah.append(f"{p.name}: hanya file .ts/.tsx yang boleh ada")
            continue
        teks = p.read_text(encoding="utf-8", errors="replace")
        masalah += [f"{p.name}: impor '{m}' tidak diizinkan" for m in IMPOR_RE.findall(teks) if not sah.match(m)]
        masalah += [f"{p.name}: '{m.group(0)}' tidak diizinkan" for m in TERLARANG_RE.finditer(teks)]
    return "\n".join(masalah)


def punya_3d(komponen: str, root: Path = ROOT) -> bool:
    """Tokoh ini punya versi 3D di kit3d (tokoh buatan admin lewat gambar_tokoh.py hanya punya versi 2D)."""
    jalur = Path("racik/remotion/src/kit3d/sakedap") / f"{komponen}3D.tsx"
    return (root / jalur).is_file() or (ROOT / jalur).is_file()


def cek_tokoh(task_id: str, root: Path) -> str:
    """Tokoh tetap digambar lewat komponennya (`komponen` di config/tokoh.yaml), supaya wajahnya sama di semua video. Kosong = sesuai.
    Video 3D memakai versi 3D-nya. Pak Dudung boleh hanya terdengar, jadi ketidakhadirannya tidak ditolak."""
    from dalang import dimensi

    try:
        daftar = yaml.safe_load((root / "config" / "tokoh.yaml").read_text(encoding="utf-8")).get("tokoh") or []
        struktur = json.loads((root / "data" / "tasks" / task_id / "kreatif.json").read_text(encoding="utf-8")).get("struktur") or []
    except (OSError, ValueError, AttributeError, yaml.YAMLError):
        return ""
    adegan = " ".join(str(b.get("visual") or "") for b in struktur)
    kode = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sorted(_folder_video(task_id, root).rglob("*.tsx")))
    tiga = dimensi.jenis_video(task_id, root) == "3d"
    masalah = []
    for t in daftar:
        k = t.get("komponen")
        if not k or t.get("status") != "aktif":
            continue
        pakai, kit = (f"{k}3D", "../../kit3d") if tiga and punya_3d(k, root) else (k, "../../kit")
        for nama in (k, f"{k}3D"):
            if re.search(rf"\b(?:const|function|class|let|var)\s+{nama}\b", kode):
                masalah.append(f"`{nama}` tidak boleh digambar ulang; impor dari '{'../../kit3d' if nama.endswith('3D') else '../../kit'}'")
        sebutan = " ".join(re.findall(r"[A-Z][a-z]+|\d+", k))            # MangGalon → "Mang Galon", Ujang2045 → "Ujang 2045"
        if k != "PakDudung" and re.search(rf"\b{sebutan}\b", adegan, re.I) and not re.search(rf"<{pakai}\b", kode):
            masalah.append(f"{t.get('nama')} ada di naskah tetapi `<{pakai} …/>` dari '{kit}' tidak dipakai")
    return "\n".join(masalah)


KOMPONEN_SKILL = {"Ujang", "Euis", "MangGalon", "PakDudung"}         # cara pakainya sudah ada di skill racik-animasi


def info_tokoh_tambahan(root: Path) -> str:
    """Tokoh buatan admin (dalang/gambar_tokoh.py) yang belum disebut skill, supaya Nakula tahu komponennya ada."""
    try:
        daftar = yaml.safe_load((root / "config" / "tokoh.yaml").read_text(encoding="utf-8")).get("tokoh") or []
    except (OSError, AttributeError, yaml.YAMLError):
        return ""
    baru = [t for t in daftar if t.get("status") == "aktif" and t.get("komponen") and t["komponen"] not in KOMPONEN_SKILL]
    return "" if not baru else ("\n\n## Tokoh tetap tambahan\nSama wajibnya dengan tokoh tetap lain: impor dari '../../kit', jangan digambar ulang. Prop-nya "
                                "sama dengan `Ujang` (`x`, `y`, `ukuran`, `ekspresi`, `aksi`, `arah`, `lirik`). "
                                "Tokoh ini baru punya versi 2D: di video 3D, letakkan sebagai lapisan di atas kanvas.\n"
                                + "\n".join(f"- `{t['komponen']}`: {t.get('nama')}, {t.get('sifat')}" for t in baru) + "\n")


def _bagian_prompt(root: Path, nama: str) -> list[str]:
    teks = (root / "prompts" / nama) if (root / "prompts" / nama).exists() else ROOT / "prompts" / nama
    return re.split(r"<!-- (?:PERIKSA|PERBAIKI) -->", teks.read_text(encoding="utf-8"))


def kerjakan(task_id: str, root: Path, claude: Claude, perintah: Perintah) -> dict:
    """Satu revisi atau satu video baru, sampai Siap disetujui. Pemanggil harus memegang Kunci.
    Konten gambar (desain baru atau revisinya) diteruskan ke gambar.py."""
    board = _papan(root)
    job = baca(task_id, root) or {}
    if konten_gambar(task_id, root):
        from dalang import gambar
        return gambar.kerjakan(task_id, root, claude, perintah)
    minggu = ""
    buat = job.get("mode") == "buat"
    footage = video_footage(task_id, root, job)         # dari klip mentah (Remotion + Klip), bukan animasi
    kata = "video" if buat else "revisi"
    boleh = STATUS_BUAT if buat else {Status.revisi_edit}

    def catat(**isi) -> None:
        job.update(isi)
        _tulis(task_id, root, job)

    def tahap(teks: str, simpul: str = "Racik") -> None:
        catat(tahap=teks, simpul=simpul)
        events.emit(simpul, simpul, f"{task_id} {kata}: {teks}", task_id, minggu, path=root / "data" / "logs" / "events.jsonl")

    def masih_boleh() -> None:
        s = board.get(task_id).status
        if s not in boleh:
            raise RevisiGagal(f"Status berubah menjadi {s.value} saat dikerjakan; {kata} dihentikan.")

    def jalankan(*args: str) -> tuple[bool, str]:
        return perintah(list(args))

    catat(status="bekerja", mulai=time.time(), pesan="")
    try:
        t = board.get(task_id)
        minggu = t.minggu
        if t.status == Status.dirender and (_cadangan(task_id, root) / "lengkap").exists():
            board.set_status(task_id, Status.revisi_edit, note="revisi otomatis sebelumnya terputus", actor="Racik")
        pulihkan(task_id, root)                     # sisa pekerjaan yang terputus
        masih_boleh()
        ada_video = (_folder_video(task_id, root) / "Video.tsx").exists()
        if not buat and not ada_video:
            raise RevisiGagal("Belum ada Video.tsx: revisi otomatis hanya untuk video animasi yang sudah jadi.")
        if buat and ada_video:
            raise RevisiGagal("Video sudah ada; pakai Revisi untuk mengubahnya.")
        hook, rencana = _rencana(task_id, root)
        cadangkan(task_id, root, job.get("mode", "revisi"))
        if buat:
            events.emit("Kreatif", "Racik", f"{task_id} video: naskah diterima", task_id, minggu, path=root / "data" / "logs" / "events.jsonl")
            if footage:
                tahap("Memilih klip, menganalisis footage, dan menyiapkan suara")
                ok, keluaran = jalankan("dalang.cli", "edit-siapkan", task_id, "--footage", "--sumber", job["sumber"],
                                        *(["--suara-manusia"] if job.get("suara") == "manusia" else []))
                if not ok:
                    raise RevisiGagal(f"Footage gagal disiapkan: {keluaran.strip()[-300:]}")
            else:
                tahap("Menyiapkan suara narasi")
                ok, keluaran = jalankan("dalang.cli", "edit-siapkan", task_id,
                                        *(["--suara-manusia"] if job.get("suara") == "manusia" else []))
                if not ok:
                    raise RevisiGagal(f"Suara narasi gagal disiapkan: {keluaran.strip()[-300:]}")
            daftarkan_video(task_id, root)
        elif job.get("gaya") and not footage:
            tahap(f"Mengganti gaya visual ke {job['gaya']}")
            edit.gaya_animasi(task_id, root, job["gaya"])
            from dalang import footage_pakai                                               # suara rekaman Anda tidak diganti TTS
            rekaman = footage_pakai.rekaman_suara(task_id, root) if suara_manusia(task_id, root, job) else None
            ok, keluaran = jalankan(*edit.argumen_suara(t, hook, gaya=job["gaya"], rekaman=rekaman))   # data.json dibuat ulang
            if not ok:
                raise RevisiGagal(f"Gaya baru gagal dipasang: {keluaran.strip()[-300:]}")

        narasi = root / "data" / "tasks" / task_id / "narasi.txt"
        caption = root / "data" / "tasks" / task_id / "caption.json"
        isi = lambda p: p.read_text(encoding="utf-8") if p.exists() else ""
        narasi_bersuara = isi(narasi)
        utama, periksa, perbaiki = _bagian_prompt(root, ("buat_video_footage.md" if footage else "buat_video.md") if buat
                                                  else ("revisi_footage.md" if footage else "revisi.md"))
        ganti = lambda s: s.replace("{id}", task_id)
        from dalang import lagu_luar, naskah_suara
        manusia = suara_manusia(task_id, root, job)                     # suara rekaman Anda: narasi.txt tidak boleh diubah
        # naskah ketikan admin dikunci saat video dibuat; saat revisi, permintaan admin boleh mengubahnya
        dikunci = manusia or (buat and naskah_suara.dikunci(task_id, root))
        catatan_suara = CATATAN_SUARA_MANUSIA if manusia else CATATAN_NASKAH_ADMIN if dikunci else ""
        if catatan_suara and "{catatan_suara}" not in utama:            # prompt animasi belum punya tempatnya
            utama += "{catatan_suara}"
        if not footage:
            utama += info_tokoh_tambahan(root)
        info_gaya = "" if footage else edit.info_gaya(task_id, root)             # animasi: gaya yang ditetapkan program
        nama_resep, info_resep, contoh_resep = "", "", []                         # resep edit: dari catatan papan, atau dipilihkan program
        url_contoh = referensi.tautan_dalam(job.get("catatan", ""))
        izin_durasi = durasi_diminta(job.get("catatan", ""))
        try:
            if url_contoh:                                  # video contoh menentukan gayanya; resep bawaan konten tidak dipakai
                info_resep = ("\n## Tanpa resep\nAdmin memberi video contoh: gaya, ritme, dan gerak mengikuti pola video contoh itu "
                              "(lihat bagian referensi di bawah), bukan resep bawaan konten. Rancang gambar bebas dan kreatif; "
                              "aturan teknis dan aturan proyek (fakta, zona aman, font, warna) tetap berlaku.\n")
                raise resep.ResepGagal("tanpa resep: ada video contoh")
            lucu, klip = _isi_untuk_resep(task_id, root, footage)
            nama_resep = resep.untuk(task_id, root, t.catatan or "", t.format.value, "footage" if footage else "animasi",
                                     resep.riwayat_papan(board.list(), id_ini=task_id), lucu=lucu, klip=klip,
                                     teks=f"{t.judul_kerja}\n{job.get('catatan', '')}")
            diminta = resep.dari_catatan(t.catatan or "")
            if diminta and diminta != nama_resep:
                events.emit("Racik", "Racik", f"{task_id}: resep {diminta} diganti {nama_resep} "
                            f"({resep.syarat_isi(diminta, lucu=lucu, klip=klip, root=root) or 'tidak cocok'})",
                            task_id, minggu, path=root / "data" / "logs" / "events.jsonl")
            info_resep, contoh_resep = resep.info_prompt(nama_resep, root), resep.contoh_wajib(nama_resep, root)
            info_resep += ritme.blok_prompt(nama_resep, _durasi_video(task_id, root, rencana), root)  # target potongan dalam angka
        except resep.ResepGagal as e:
            if not url_contoh:
                events.emit("Racik", "Racik", f"{task_id}: resep tidak dipakai ({e})", task_id, minggu, path=root / "data" / "logs" / "events.jsonl")
        jenis_wajib = None                                  # diperiksa pada kode jadinya; revisi biasa atas video lama tidak dipaksa
        if not footage:                                     # animasi: jenis 2D/3D dipilihkan program; bentuk benda dirancang bebas
            try:
                if url_contoh:
                    info_resep += "\n" + dimensi.BEBAS
                else:
                    jenis = dimensi.untuk(task_id, root, dimensi.riwayat(board.list(), task_id, root),
                                          teks=f"{t.judul_kerja}\n{job.get('catatan', '')}")
                    info_resep += dimensi.blok_prompt(jenis)
                    if buat or dimensi.diminta(job.get("catatan", "")) == jenis:
                        jenis_wajib = jenis
            except Exception as e:                         # pemilih jenis tidak boleh menggagalkan pekerjaan
                events.emit("Racik", "Racik", f"{task_id}: jenis 2D/3D tidak dipasang ({e})", task_id, minggu,
                            path=root / "data" / "logs" / "events.jsonl")
        prompt = (ganti(utama.replace("{catatan_suara}", catatan_suara).replace("{gaya_info}", info_gaya).replace("{resep_info}", info_resep)
                        ).replace("{catatan}", job.get("catatan", ""))
                  .replace("{durasi_min}", f"{0.9 * rencana:.0f}").replace("{durasi_maks}", f"{max(1.1 * rencana + 3, (izin_durasi or 0) + 3):.0f}"))
        if not izin_durasi:
            (root / "data" / "tasks" / task_id / "durasi_diminta.txt").unlink(missing_ok=True)
        else:                                               # admin mengizinkan video lebih panjang dari rencana: narasi boleh ditulis ulang
            (root / "data" / "tasks" / task_id / "durasi_diminta.txt").write_text(f"{izin_durasi:.0f}", encoding="utf-8")
            if not dikunci:
                prompt += (f"\n\n## Durasi yang diizinkan admin\nAdmin mengizinkan video sampai ±{izin_durasi:.0f} detik (rencana awal ±{rencana:.0f} dtk). "
                           "Bila ceritanya butuh, tulis ulang `narasi.txt` lebih panjang (program membuat ulang suaranya), isi waktunya dengan "
                           "adegan baru, bukan mengulur adegan yang sama. Tidak wajib memanjang bila ceritanya sudah utuh. Fakta tetap dari akun.yaml.\n")
        if buat and job.get("catatan"):                     # video baru dengan catatan admin (mis. pengganti video skit lama)
            prompt += f"\n\n## Catatan admin\n{job['catatan']}\n"
        if url_contoh:                                       # video contoh: program yang mengunduh, Nakula membaca polanya
            tahap("Mengunduh dan membedah video referensi")
            try:
                prompt += referensi.blok_prompt(referensi.siapkan(url_contoh, root))
            except Exception as e:                           # tautan mati/privat tidak boleh menggagalkan pekerjaan
                prompt += referensi.blok_gagal(str(e))
        try:                                                 # lagu jadi suara utama: ketukan masuk prompt (video contoh + lagu = mode ini)
            prompt += lagu_luar.blok_utama(task_id, root, rencana)      # hanya bila admin mencentang "lagu jadi suara utama"
        except Exception:                                    # pembaca ketukan tidak boleh menggagalkan pekerjaan
            pass
        prompt += pelajaran.blok("racik", root)
        sesi, diperiksa, galat = None, False, ""
        bersih = False                      # True bila isi saat ini sudah lolos cek tipe + frame
        sudah_diperiksa_qa = False          # True sesudah satu putaran render + QA di pekerjaan ini (T52-09, T52-10)
        ritme_kembali = False               # ritme jauh dari resep: dikembalikan ke Nakula paling banyak sekali

        for ke in range(1, MAKS_PANGGILAN + 1):
            pertama = "Nakula menyusun video" if buat else "Nakula mengubah video"
            tahap(pertama if ke == 1 else "Nakula meninjau hasil" if not galat else "Nakula memperbaiki")
            sebelum = _sidik(task_id, root)
            jawaban, sesi = claude(prompt, task_id, sesi)
            try:                                                       # skill dan contoh yang dibuka (Panggung + penolakan di bawah)
                jejak = skill_terpakai.catat(task_id, root, sesi, nama_resep, contoh_resep)
            except Exception:                                         # pencatat tidak boleh menggagalkan pekerjaan
                jejak = {"terlacak": False, "contoh_belum": None}
            for baris in jawaban.strip().splitlines():
                if baris.strip().strip("`*").startswith("TIDAK BISA"):
                    e = RevisiGagal(baris.strip().strip("`*"))
                    e.simpan_hasil = sudah_diperiksa_qa          # Nakula menolak mengubah: hasil terakhir yang sudah dirender dan di-QA jangan dibuang
                    raise e
            if ke == 1 and _sidik(task_id, root) == sebelum:
                raise RevisiGagal(f"Nakula tidak mengubah apa pun: {jawaban.strip()[:200]}")

            bersih = bersih and _sidik(task_id, root) == sebelum      # tidak diubah sejak lolos cek: tak perlu diulang
            galat = cek_kode(task_id, root) or ("" if footage else dimensi.cek_jenis(task_id, root, jenis_wajib)
                                                  or cek_tokoh(task_id, root))
            if not galat and buat:
                galat = galat_contoh(jejak)                           # resep: contoh yang wajib dibuka = TOLAK bila belum
            if not galat and dikunci and isi(narasi) != narasi_bersuara:
                sebab = "suaranya rekaman manusia yang tetap" if manusia else "naskahnya ditulis admin"
                galat = (f"narasi.txt tidak boleh diubah: {sebab}. Kembalikan isinya persis seperti semula "
                         "dan sesuaikan klip serta teks layar dengan ucapan itu.")
                narasi.write_text(narasi_bersuara, encoding="utf-8")
            if not galat and isi(narasi) != narasi_bersuara:
                tahap("Membuat suara narasi")
                ok, keluaran = jalankan(*(edit.argumen_suara_footage(t) if footage
                                          else edit.argumen_suara(t, hook, gaya=edit.gaya_animasi(task_id, root))))
                if ok:
                    narasi_bersuara = isi(narasi)
                    diperiksa = False
                else:
                    galat = keluaran
            if not galat and not caption.exists():
                galat = f"data/tasks/{task_id}/caption.json belum ditulis (wajib untuk QA)."
            for nama, label in (("typecheck", "Memeriksa tipe"), ("stills", "Membuat frame uji")):
                if galat or bersih:
                    break
                tahap(label)
                ok, keluaran = jalankan("racik.cli", nama, *([] if nama == "typecheck" else [task_id]))
                galat = "" if ok else keluaran
            bersih = not galat
            if not galat and not diperiksa and ke < MAKS_PANGGILAN:    # percobaan terakhir: jangan buang hasil yang sudah
                diperiksa = True                                        # lolos cek hanya demi tinjauan yang tak bisa diminta
                prompt = ganti(periksa).strip()
                continue
            if not galat:
                masih_boleh()
                tahap("Merender video")
                ok, keluaran = jalankan("racik.cli", "render", task_id)
                galat = "" if ok else keluaran
                if ok:
                    try:                                         # lagu yang ditetapkan admin dipasang ke video yang baru dirender
                        if lagu_luar.pasang_bila_ada(task_id, root):
                            events.emit("Racik", "Racik", f"{task_id}: lagu dipasang ke video", task_id, minggu,
                                        path=root / "data" / "logs" / "events.jsonl")
                    except Exception as e:                       # video tetap sah (narasi biasa); admin bisa memasang lagu dari Panggung
                        events.emit("Racik", "Racik", f"{task_id}: lagu belum terpasang ({str(e)[:120]})", task_id, minggu,
                                    path=root / "data" / "logs" / "events.jsonl")
            if not galat and nama_resep and not ritme_kembali and ke < MAKS_PANGGILAN:   # percobaan terakhir: hanya catatan QA
                tahap("Menghitung ritme potong")
                try:
                    hitung = ritme.periksa(task_id, root, nama_resep)
                except Exception:                                # pengukur tidak boleh menggagalkan pekerjaan
                    hitung = None
                if hitung and hitung["jauh"]:
                    ritme_kembali = True
                    galat = ritme.galat(hitung)
            if not galat:
                masih_boleh()
                edit.selesai(task_id, root=root, board=board)
                sampul.coba(board.get(task_id), root)
                tahap("Memeriksa fakta dan aturan brand", "QA")
                ok, keluaran = jalankan("dalang.cli", "qa", task_id)
                status = board.get(task_id).status
                if status == Status.siap_disetujui:
                    shutil.rmtree(_cadangan(task_id, root), ignore_errors=True)
                    catat(status="selesai", tahap="Selesai", selesai=time.time(), pesan=jawaban.strip()[:300])
                    return job
                if status != Status.revisi_edit:
                    raise RevisiGagal(f"QA tidak memberi keputusan: {keluaran.strip()[-300:]}")
                sudah_diperiksa_qa = True
                galat = "QA menolak: " + "; ".join(_masalah_qa(task_id, root))
            bersih = False
            prompt = ganti(perbaiki).strip().replace("{galat}", galat[-2500:])
        raise RevisiGagal(f"Belum berhasil setelah {MAKS_PANGGILAN} percobaan. Terakhir: {galat.strip()[-300:] or 'pemeriksaan frame'}")
    except kuota.KuotaHabis as e:                   # bukan kegagalan: berkas dikembalikan, antre lagi sampai kuota pulih
        tunda_kuota(task_id, root, e, catat, f"{task_id} {kata}", minggu, board)
        return job
    except Exception as e:                          # apa pun galatnya: berkas dikembalikan dan job tidak menggantung
        pesan = str(e) if isinstance(e, (RevisiGagal, BoardError, edit.EditGagal)) else f"{type(e).__name__}: {e}"
        try:
            if getattr(e, "simpan_hasil", False):       # video sudah jadi dan ditolak QA; Nakula tak mengubah apa pun: pertahankan, jangan kembali ke kosong
                shutil.rmtree(_cadangan(task_id, root), ignore_errors=True)
            else:
                pulihkan(task_id, root)
            if buat and job.get("sumber") and not getattr(e, "simpan_hasil", False):
                from dalang import footage_pakai
                footage_pakai.lepas(task_id, root)          # video gagal dibuat: klipnya boleh dipakai konten lain
            if board.get(task_id).status == Status.dirender:
                board.set_status(task_id, Status.revisi_edit, note=f"{kata} otomatis gagal", actor="Racik")
        finally:
            catat(status="gagal", tahap="Gagal", selesai=time.time(), pesan=pesan[:400])
            events.emit("Racik", "Racik", f"{task_id} {kata}: gagal", task_id, minggu, path=root / "data" / "logs" / "events.jsonl")
        return job


def tunda_kuota(task_id: str, root: Path, e: "kuota.KuotaHabis", catat: Callable[..., None], label: str, minggu: str, board: Board) -> None:
    """Kuota Claude habis di tengah pekerjaan video atau gambar: pulihkan berkas, antre lagi, catat jeda untuk semua pekerja."""
    try:
        pulihkan(task_id, root)
        if board.get(task_id).status == Status.dirender:
            board.set_status(task_id, Status.revisi_edit, note="menunggu kuota Claude", actor="Racik")
    finally:
        kuota.catat(root, e.pulih)
        catat(status="antre", tahap="Menunggu kuota pulih", mulai=None, pesan="")
        events.emit("Racik", "Racik", f"{label}: menunggu kuota pulih", task_id, minggu, path=root / "data" / "logs" / "events.jsonl")


def durasi_diminta(teks: str) -> float | None:
    """Durasi (detik) yang diizinkan admin di catatan ("boleh semenit", "45 detik"); None bila tidak menyebut. Maks 180."""
    t = (teks or "").lower()
    kandidat = [60.0] if re.search(r"\bsemenit\b", t) else []
    kandidat += [float(m.group(1).replace(",", ".")) * 60 for m in re.finditer(r"(\d+(?:[.,]\d+)?)\s*menit", t)]
    kandidat += [float(m.group(1).replace(",", ".")) for m in re.finditer(r"(\d+(?:[.,]\d+)?)\s*(?:detik|dtk)\b", t)]
    kandidat = [min(d, MAKS_DETIK_PENJELASAN) for d in kandidat if d >= 20]          # "tambah 3 detik" bukan durasi total
    return max(kandidat) if kandidat else None


def _durasi_video(task_id: str, root: Path, rencana: float) -> float:
    """Durasi video dari data.json (narasi sudah bersuara), atau durasi rencana bila belum ada."""
    try:
        return float(json.loads((root / "racik" / "remotion" / "public" / task_id / "data.json").read_text(encoding="utf-8"))["durasi"])
    except (OSError, ValueError, KeyError, TypeError):
        return rencana


def _isi_untuk_resep(task_id: str, root: Path, footage: bool) -> tuple[bool | None, int | None]:
    """(lucu, jumlah klip) untuk syarat resep. Lucu = konsep terpilih punya belokan lucu; konten tanpa konsep (Permintaan baru):
    skit selalu lucu, seri lain tidak diketahui (None), jadi resep yang dipilih admin tidak ditolak. Klip = klip berbeda di data.json video footage (None untuk animasi)."""
    from dalang.agents import kreatif as kreatif_mod
    try:
        m = kreatif_mod.masukan_dari_papan(task_id, root)
        k, pilar = m.konsep or {}, str(getattr(m.pilar, "value", m.pilar))
    except Exception:
        k, pilar = {}, ""
    lucu = bool(k.get("lucu")) if k else True if pilar == "skit" else None
    klip = None
    if footage:
        try:
            klip = len({c.get("nama") or c.get("file") for c in json.loads(
                (root / "racik" / "remotion" / "public" / task_id / "data.json").read_text(encoding="utf-8")).get("klip") or []})
        except (OSError, ValueError, AttributeError):
            klip = None
    return lucu, klip


def _rencana(task_id: str, root: Path) -> tuple[str, float]:
    """(hook, total durasi rencana) dari kreatif.json; durasi dipakai QA untuk menilai panjang video."""
    try:
        d = json.loads((root / "data" / "tasks" / task_id / "kreatif.json").read_text(encoding="utf-8"))
        return str(d.get("hook", "")), float(sum(b.get("durasi_detik") or 0 for b in d["struktur"]))
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise RevisiGagal(f"kreatif.json tidak terbaca: {e}") from None


def _masalah_qa(task_id: str, root: Path) -> list[str]:
    try:
        return json.loads((root / "data" / "tasks" / task_id / "qa.json").read_text(encoding="utf-8")).get("masalah", [])[:6]
    except (OSError, ValueError):
        return ["lihat qa.json"]


# ---------------------------------------------------------------- Claude Code & perintah sungguhan
def perintah_claude(exe: str, task_id: str, sesi: str | None, model: str) -> list[str]:
    """Claude Code tanpa layar: tanpa Bash/jaringan, tanpa setelan/plugin pengguna, tulis hanya berkas video tugas ini."""
    cmd = [exe, "-p", "--output-format", "json", "--restricted", "--safe-mode", "--strict-mcp-config",
           "--permission-mode", "dontAsk", "--permission-prompts", "none", "--model", model,
           "--tools", "Read,Glob,Grep,Edit,Write",
           "--allowedTools", "Read", "Glob", "Grep",
           f"Edit(./racik/remotion/src/videos/{task_id}/**)", f"Edit(./data/tasks/{task_id}/narasi.txt)",
           f"Edit(./data/tasks/{task_id}/caption.json)", f"Edit(./racik/work/{task_id}/musik.json)",
           "--disallowedTools", "Read(./.env)", "Read(./.env.*)", "Read(./secrets/**)", "Read(./data/logs/**)"]
    return cmd + (["--resume", sesi] if sesi else [])


def lingkungan_claude(env: dict[str, str]) -> dict[str, str]:
    """Buang kunci/token (termasuk ANTHROPIC_API_KEY: Claude Code harus memakai kuota Pro) dan penanda sesi Claude induk."""
    def buang(k: str) -> bool:
        k = k.upper()
        if k == "CLAUDE_CONFIG_DIR":
            return False
        return k.startswith(("CLAUDE", "ANTHROPIC")) or any(x in k for x in ("API_KEY", "TOKEN", "SECRET", "PASSWORD", "SERVICE_ACCOUNT"))

    return {k: v for k, v in env.items() if not buang(k)}


def claude_asli(root: Path = ROOT, susun: "Callable[[str, str, str | None, str], list[str]] | None" = None) -> Claude:
    """`susun` menentukan izin pemanggilan (bawaan: pekerja video); jalur rencana memberi susunannya sendiri."""
    def panggil(prompt: str, task_id: str, sesi: str | None) -> tuple[str, str | None]:
        exe = shutil.which("claude")
        if not exe:
            raise RevisiGagal("Perintah `claude` tidak ditemukan; pasang Claude Code CLI.")
        from dotenv import load_dotenv

        load_dotenv(ROOT / ".env")  # tidak menimpa variabel yang sudah ada (tes, shell)
        model, effort = os.getenv("REVISI_MODEL") or MODEL_BAWAAN, os.getenv("REVISI_EFFORT") or ""
        cmd = (susun or perintah_claude)(exe, task_id, sesi, model) + (["--effort", effort] if effort else [])
        try:
            r = subprocess.run(cmd, cwd=root, input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env=lingkungan_claude(dict(os.environ)), timeout=BATAS_CLAUDE, creationflags=_TANPA_JENDELA)
        except subprocess.TimeoutExpired:
            raise RevisiGagal(f"Pekerjaan melewati batas waktu {BATAS_CLAUDE // 60} menit.") from None
        try:
            d = json.loads(r.stdout)
        except ValueError:
            if habis := kuota.deteksi(f"{r.stdout}\n{r.stderr}"):
                raise habis from None
            raise RevisiGagal(f"Claude gagal dijalankan: {(r.stderr or r.stdout).strip()[-300:]}") from None
        print(f"{datetime.now():%H:%M:%S} {task_id} claude: {d.get('num_turns')} giliran, ditolak izin: "
              f"{len(d.get('permission_denials') or [])}\n{str(d.get('result', ''))[:600]}", flush=True)
        catat_pemakaian(root, task_id, model, effort, d)
        if d.get("is_error") or r.returncode != 0:
            isi = str(d.get("result") or d.get("subtype"))
            if habis := kuota.deteksi(isi):
                raise habis
            raise RevisiGagal(f"Claude berhenti dengan galat: {isi[:300]}")
        return str(d.get("result", "")), d.get("session_id") or sesi

    return panggil


_TANPA_JENDELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def catat_pemakaian(root: Path, task_id: str, model: str, effort: str, d: dict) -> None:
    """Satu baris per panggilan Claude ke data/tasks/<ID>/claude_pakai.jsonl (model, effort, giliran, waktu, token,
    perkiraan biaya setara API) untuk membandingkan model; hanya untuk tugas yang foldernya sudah ada."""
    folder = root / "data" / "tasks" / task_id
    if not folder.is_dir():
        return
    u = d.get("usage") or {}
    baris = {"waktu": datetime.now().isoformat(timespec="seconds"), "model": model, "effort": effort or "bawaan",
             "giliran": d.get("num_turns"), "detik": round((d.get("duration_ms") or 0) / 1000, 1),
             "token_masuk": (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)
             + (u.get("cache_creation_input_tokens") or 0),
             "token_keluar": u.get("output_tokens") or 0, "biaya_setara_usd": d.get("total_cost_usd"),
             "galat": bool(d.get("is_error"))}
    try:
        with (folder / "claude_pakai.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(baris, ensure_ascii=False) + "\n")
    except OSError:
        pass


def perintah_asli(root: Path = ROOT) -> Perintah:
    def jalankan(args: list) -> tuple[bool, str]:
        try:
            r = subprocess.run([sys.executable, "-m", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env={**os.environ, "PYTHONUTF8": "1"}, timeout=BATAS_PERINTAH, creationflags=_TANPA_JENDELA)
        except subprocess.TimeoutExpired:
            return False, f"{' '.join(args[:2])} melewati batas waktu"
        keluaran = f"{r.stdout}\n{r.stderr}".strip()
        print(f"{datetime.now():%H:%M:%S} {' '.join(args[:3])} → {r.returncode}\n{keluaran[-600:]}", flush=True)
        return r.returncode == 0, keluaran[-4000:]

    return jalankan


def mulai_pekerja(root: Path = ROOT) -> None:
    """Jalankan `dalang revisi --antrean` terpisah dari server (tetap jalan bila server dimatikan). Log: data/logs/revisi.log."""
    jalankan_terpisah(root, root / "data" / "logs" / "revisi.log", "revisi", "--antrean")


def jalankan_terpisah(root: Path, log: Path, *perintah: str) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    grup = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    with open(log, "a", encoding="utf-8") as f:
        subprocess.Popen([sys.executable, "-m", "dalang.cli", *perintah], cwd=root, stdout=f, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, env={**os.environ, "PYTHONUTF8": "1"}, creationflags=_TANPA_JENDELA | grup)
