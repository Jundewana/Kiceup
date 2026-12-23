"""Klip footage untuk satu video: dari folder stok (footage/INDEX.csv) atau unggahan operator (footage/masuk/<ID>/).

- **Klip yang sudah dipakai tidak dipakai lagi** untuk konten lain: tiap klip dicatat di data/footage_terpakai.json
  (file → ID tugas) begitu dipilih. Memilih ulang untuk tugas yang sama menggantikan pilihan lamanya; `lepas` membebaskannya.
- Unggahan operator tidak masuk INDEX.csv (tidak dipakai konten lain); hanya dicatat di LICENSES.csv sebagai unggahan operator.
- Tidak ada pemilihan kreatif di sini: hanya memilih berkas dan mencatatnya. Claude yang memotong dan menyusun (skill racik-footage).
"""

from __future__ import annotations

import csv
import json
import math
import re
from datetime import date
from pathlib import Path

from dalang import footage, referensi
from dalang import revisi as revisi_mod
from dalang.footage import Klip

ROOT = Path(__file__).resolve().parent.parent
VIDEO = {".mp4", ".mov", ".webm", ".mkv"}
ID_RE = re.compile(r"^T\d{2}-\d{2}$")
MAKS_KLIP = 6                                       # batas adegan yang terbaca Claude (lihat edit.MAKS_KLIP)
MIN_KLIP = 3                                        # klip berbeda paling sedikit untuk video ≥ 12 detik
DETIK_PER_KLIP = 4                                  # sasaran: kira-kira satu klip berbeda tiap 4 detik


class FootageGagal(Exception):
    """Klip tidak cukup atau tidak bisa dipakai; pesannya untuk operator (dan bahan `daftar_footage_dicari`)."""


# ---------------------------------------------------------------- catatan klip terpakai
def _berkas(root: Path) -> Path:
    return root / "data" / "footage_terpakai.json"


def terpakai(root: Path = ROOT) -> dict[str, str]:
    try:
        isi = json.loads(_berkas(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {str(k): str(v) for k, v in isi.items()} if isinstance(isi, dict) else {}


def tandai(task_id: str, files: list[str], root: Path = ROOT) -> None:
    """Catat klip untuk `task_id`; pilihan lama tugas itu dilepas dulu. Klip milik tugas lain tidak bisa diambil."""
    ada = terpakai(root)
    bentrok = [f for f in files if ada.get(f) not in (None, task_id)]
    if bentrok:
        raise FootageGagal(f"klip sudah dipakai konten lain: {', '.join(f'{f} ({ada[f]})' for f in bentrok)}")
    baru = {f: t for f, t in ada.items() if t != task_id}
    baru.update({f: task_id for f in files})
    revisi_mod.tulis_atomik(_berkas(root), baru)


def lepas(task_id: str, root: Path = ROOT) -> list[str]:
    """Bebaskan klip milik tugas ini (mis. konten dibatalkan atau dipilih ulang). Mengembalikan klip yang dilepas."""
    ada = terpakai(root)
    lepas_ = sorted(f for f, t in ada.items() if t == task_id)
    if lepas_:
        revisi_mod.tulis_atomik(_berkas(root), {f: t for f, t in ada.items() if t != task_id})
    return lepas_


def tersedia(klips: list[Klip], task_id: str, root: Path = ROOT) -> list[Klip]:
    """Klip yang belum dipakai konten lain (yang dipegang tugas ini sendiri tetap tersedia)."""
    ada = terpakai(root)
    return [k for k in klips if ada.get(k.file) in (None, task_id)]


# ---------------------------------------------------------------- pemilihan
_KATA_UMUM = {"motor", "dengan", "yang", "dan", "untuk", "saat", "dari", "ada", "lewat", "via", "kiceup",
              "skit", "lalu", "bisa", "sekarang", "atau", "ini", "itu", "kamu", "kami"}


def _kata(teks: str) -> set[str]:
    """Kata bermakna, dipotong 5 huruf (pendekatan akar kata sederhana)."""
    return {w[:5] for w in re.findall(r"[a-z]{3,}", (teks or "").lower()) if w not in _KATA_UMUM}


def _pilih(cocok: list[Klip], durasi: float, label: str, teks: str = "") -> list[Klip]:
    """Beberapa klip BERBEDA (± satu tiap DETIK_PER_KLIP detik video) yang paling cocok dengan naskah. Satu atau dua klip panjang
    tidak cukup walau durasinya memadai: video terpaksa memotong-motong rekaman yang sama dan tampak loncat-loncat."""
    dicari = _kata(teks)
    urut = sorted(cocok, key=lambda k: (-len(_kata(f"{k.deskripsi} {' '.join(k.tag)}") & dicari), k.orientasi != "9:16", -k.durasi_detik))
    wajib = min(MIN_KLIP, math.ceil(durasi / DETIK_PER_KLIP))
    sasaran = min(MAKS_KLIP, max(wajib, math.ceil(durasi / DETIK_PER_KLIP)))
    dipilih, total, per_jenis = [], 0.0, {}
    cukup = lambda: len(dipilih) >= MAKS_KLIP or (len(dipilih) >= sasaran and total >= durasi * 1.2)
    for beragam in (True, False):                   # putaran 1: maksimal dua klip serupa; putaran 2: ambil sisanya bila masih kurang
        for k in urut:
            jenis = ";".join(sorted(k.tag - {"skit", "fakta", "lore", "selingan"})) or k.file
            if cukup() or k in dipilih or (beragam and per_jenis.get(jenis, 0) >= 2):
                continue
            per_jenis[jenis] = per_jenis.get(jenis, 0) + 1
            dipilih.append(k)
            total += k.durasi_detik
    if total < durasi * 0.8:
        raise FootageGagal(f"{label}: klip yang tersedia hanya {total:.0f} dtk untuk target {durasi:.0f} dtk "
                           f"(kurang ±{max(0, durasi - total):.0f} dtk); tambah klip atau unggah sendiri.")
    if len(dipilih) < wajib:
        raise FootageGagal(f"{label}: hanya {len(dipilih)} klip berbeda, padahal video {durasi:.0f} dtk butuh minimal {wajib} supaya tidak "
                           "mengulang rekaman yang sama; tambah klip atau unggah sendiri.")
    return dipilih


def dari_folder(task_id: str, pilar: str, durasi: float, root: Path = ROOT, teks: str = "") -> list[Klip]:
    """Klip stok bertag pilar yang belum dipakai konten lain, didahulukan yang cocok dengan `teks` (naskah). FootageGagal bila kurang."""
    semua = [k for k in footage.load_index(root) if pilar in k.tag]
    if not semua:
        raise FootageGagal(f"tidak ada klip bertag '{pilar}' di footage/INDEX.csv; tambah klip atau unggah sendiri.")
    sisa = tersedia(semua, task_id, root)
    if not sisa:
        raise FootageGagal(f"semua {len(semua)} klip '{pilar}' sudah dipakai konten lain; tambah klip atau unggah sendiri.")
    return _pilih(sisa, durasi, f"klip '{pilar}' yang belum terpakai", teks)


def folder_unggah(task_id: str, root: Path = ROOT) -> Path:
    return root / "footage" / "masuk" / task_id


def dari_unggahan(task_id: str, pilar: str, durasi: float, root: Path = ROOT) -> list[Klip]:
    """Semua video di footage/masuk/<ID>/ (ffprobe untuk durasi dan orientasi). FootageGagal bila kosong atau kurang."""
    if not ID_RE.match(task_id):
        raise FootageGagal(f"ID tugas tidak valid: {task_id!r}")
    folder = folder_unggah(task_id, root)
    berkas = sorted(p for p in folder.glob("*") if p.suffix.lower() in VIDEO) if folder.is_dir() else []
    if not berkas:
        raise FootageGagal(f"belum ada video di footage/masuk/{task_id}/; taruh klip Anda di sana lalu ulangi.")
    klips = []
    for p in berkas:
        if referensi.salinan_referensi(p, root):
            raise FootageGagal(f"{p.name} adalah video referensi (referensi/); video orang lain tidak boleh dipakai sebagai footage.")
        try:
            dur, ori = footage.probe(p)
        except Exception as e:                       # ffprobe tidak ada atau berkas rusak
            raise FootageGagal(f"{p.name} tidak terbaca ({type(e).__name__}); pastikan berkas video utuh.") from None
        klips.append(Klip(file=p.relative_to(root / "footage").as_posix(), deskripsi="unggahan operator",
                          tag=frozenset({pilar, "unggahan"}), durasi_detik=round(dur, 1), orientasi=ori))
    total = sum(k.durasi_detik for k in klips)
    if total < durasi * 0.8:
        raise FootageGagal(f"unggahan hanya {total:.0f} dtk untuk target {durasi:.0f} dtk; tambah klip.")
    return klips[:MAKS_KLIP] if total >= durasi * 1.5 else klips


AUDIO = {".m4a", ".mp3", ".wav", ".aac", ".ogg", ".opus", ".flac"}


def rekaman_suara(task_id: str, root: Path = ROOT) -> Path | None:
    """Voice over manusia untuk tugas ini: berkas audio pertama (urut nama) di footage/masuk/<ID>/; None bila tidak ada."""
    folder = folder_unggah(task_id, root)
    if not ID_RE.match(task_id) or not folder.is_dir():
        return None
    return next((p for p in sorted(folder.iterdir()) if p.is_file() and p.suffix.lower() in AUDIO), None)


def catat_lisensi_unggahan(klips: list[Klip], root: Path = ROOT) -> int:
    """Unggahan operator dicatat di LICENSES.csv (sekali per berkas): milik operator, tanggung jawab lisensi di operator."""
    p = root / "footage" / "LICENSES.csv"
    ada = set()
    if p.exists():
        with open(p, newline="", encoding="utf-8-sig") as f:
            ada = {r.get("file", "") for r in csv.DictReader(f)}
    baru = [k for k in klips if k.file not in ada]
    if baru:
        baru_file = not p.exists() or p.stat().st_size == 0
        with open(p, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=footage.LICENSE_COLS)
            if baru_file:
                w.writeheader()
            w.writerows({"file": k.file, "sumber": "unggahan operator", "url": "", "lisensi": "milik operator (dikonfirmasi operator)",
                         "tanggal_unduh": date.today().isoformat()} for k in baru)
    return len(baru)


def pilih(task_id: str, pilar: str, durasi: float, sumber: str = "folder", root: Path = ROOT, teks: str = "") -> list[Klip]:
    """Klip untuk satu video, dicatat sebagai terpakai oleh `task_id`. sumber: "folder" | "unggah"."""
    if sumber == "folder":
        klips = dari_folder(task_id, pilar, durasi, root, teks)
    elif sumber == "unggah":
        klips = dari_unggahan(task_id, pilar, durasi, root)
        catat_lisensi_unggahan(klips, root)
    else:
        raise FootageGagal(f"sumber klip tidak dikenal: {sumber!r} (folder atau unggah)")
    tandai(task_id, [k.file for k in klips], root)
    return klips
