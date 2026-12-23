"""Voice over sebelum video dibuat: naskah (saran Cepot, diubah, atau ditulis admin) dan suaranya (AI atau rekaman sendiri).

Keadaan per tugas di data/tasks/<ID>/suara.json: `naskah` (true = ditulis/diubah admin, agen tidak boleh mengubahnya), `saran`
(naskah sebelum diubah), `suara` ("tts" | "manusia"). Rekaman dari Panggung = footage/masuk/<ID>/00-suara.wav.
"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from dalang import dialog, edit, fakta, footage_pakai
from dalang.board import Board, BoardError
from dalang.schemas import MAKS_DETIK_PENJELASAN, KreatifOutput

ROOT = Path(__file__).resolve().parent.parent
MIN_KATA, MAKS_KATA = 3, 360             # 360 kata ± 3 menit
KATA_PER_DETIK = 2.0                      # perkiraan untuk admin; durasi sebenarnya dari suara yang dibuat
MAKS_REKAMAN = 35 * 1024 * 1024
DURASI_REKAMAN = (2.0, MAKS_DETIK_PENJELASAN)
NAMA_REKAMAN = "00-suara.wav"             # "00-" supaya mendahului audio lain di folder itu


class NaskahGagal(Exception):
    pass


def _folder(task_id: str, root: Path) -> Path:
    return root / "data" / "tasks" / task_id


def _penanda(task_id: str, root: Path) -> dict:
    try:
        d = json.loads((_folder(task_id, root) / "suara.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _tandai(task_id: str, root: Path, **isi) -> None:
    f = _folder(task_id, root) / "suara.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({**_penanda(task_id, root), **isi}, ensure_ascii=False, indent=1), encoding="utf-8")


def dikunci(task_id: str, root: Path = ROOT) -> bool:
    """Naskah ditulis atau diubah admin: pekerja video tidak boleh mengubahnya."""
    return _penanda(task_id, root).get("naskah") is True


def pilihan(task_id: str, root: Path = ROOT) -> str | None:
    """Suara yang dipilih admin ("tts" | "manusia"); None bila belum memilih."""
    s = _penanda(task_id, root).get("suara")
    return s if s in ("tts", "manusia") else None


def alasan(task_id: str, root: Path = ROOT) -> str:
    """Kosong = naskah dan suara masih bisa diubah (video animasi/footage belum dibuat)."""
    from dalang import revisi          # revisi.py memakai modul ini

    if not revisi.ID_RE.match(task_id):
        return "ID tugas tidak valid"
    try:
        t = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").get(task_id)
    except (BoardError, OSError) as e:
        return str(e)
    if t.format.value not in edit.FORMAT_ANIMASI:
        return "konten ini tidak bersuara"
    if t.status not in revisi.STATUS_BUAT:
        return f"berstatus {t.status.value}"
    if not (_folder(task_id, root) / "kreatif.json").exists():
        return "naskah belum ditulis Cepot"
    if ((root / "racik" / "remotion" / "src" / "videos" / task_id / "Video.tsx").exists()
            or (root / "racik" / "output" / task_id / "reel.mp4").exists()):
        return "video sudah dibuat; ubah lewat Revisi"
    if (revisi.keadaan(task_id, root) or {}).get("status") in ("antre", "bekerja"):
        return "video sedang dikerjakan"
    return ""


def boleh(task_id: str, root: Path = ROOT) -> bool:
    return not alasan(task_id, root)


def _wajib_boleh(task_id: str, root: Path) -> None:
    if a := alasan(task_id, root):
        raise NaskahGagal(f"{task_id}: {a}.")


def _narasi(task_id: str, root: Path) -> str:
    try:
        return (_folder(task_id, root) / "narasi.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _saran(task_id: str, root: Path) -> str:
    """Naskah asli sebelum admin mengubahnya; bila belum ada narasi sama sekali, draf dari naskah Cepot."""
    if teks := _penanda(task_id, root).get("saran") or _narasi(task_id, root):
        return teks
    try:
        return edit.draf_narasi(KreatifOutput.model_validate_json((_folder(task_id, root) / "kreatif.json").read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return ""


def _pilar(task_id: str, root: Path) -> str:
    try:
        return Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").get(task_id).pilar.value
    except (BoardError, OSError):
        return ""


def periksa(teks: str, root: Path = ROOT, task_id: str = "") -> dict:
    """Peringatan fakta (angka hanya untuk seri fakta) dan perkiraan durasi, tanpa menyimpan apa pun."""
    lisan = dialog.ucapan(teks, root)                           # nama tokoh tidak diucapkan
    peringatan = fakta.cek_teks(lisan, root, pilar=_pilar(task_id, root) if task_id else "") if lisan else []
    return {"peringatan": dialog.masalah(teks, root) + peringatan, "detik": round(len(lisan.split()) / KATA_PER_DETIK)}


def info(task_id: str, root: Path = ROOT) -> dict:
    _wajib_boleh(task_id, root)
    saran = _saran(task_id, root)
    teks = _narasi(task_id, root) or saran
    return {"id": task_id, "teks": teks, "saran": saran, "diubah": dikunci(task_id, root), "suara": pilihan(task_id, root) or "tts",
            "rekaman": footage_pakai.rekaman_suara(task_id, root) is not None, **periksa(teks, root, task_id)}


def _tulis_narasi(task_id: str, teks: str, saran: str, root: Path) -> None:
    f = _folder(task_id, root) / "narasi.txt"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(teks + "\n", encoding="utf-8")
    _tandai(task_id, root, naskah=teks != saran, saran=saran)


def simpan(task_id: str, teks: str, root: Path = ROOT) -> dict:
    _wajib_boleh(task_id, root)
    teks = dialog.rapikan(teks, root)
    if not MIN_KATA <= (n := len(dialog.ucapan(teks, root).split())) <= MAKS_KATA:
        raise NaskahGagal(f"Naskah harus {MIN_KATA} sampai {MAKS_KATA} kata (sekarang {n}).")
    _tulis_narasi(task_id, teks, _saran(task_id, root), root)
    return info(task_id, root)


def pakai_saran(task_id: str, root: Path = ROOT) -> dict:
    _wajib_boleh(task_id, root)
    saran = _saran(task_id, root)
    _tulis_narasi(task_id, saran, saran, root)
    return info(task_id, root)


def pilih_suara(task_id: str, suara: str, root: Path = ROOT) -> dict:
    _wajib_boleh(task_id, root)
    if suara not in ("tts", "manusia"):
        raise NaskahGagal("Suara harus AI (tts) atau rekaman sendiri (manusia).")
    if suara == "manusia" and footage_pakai.rekaman_suara(task_id, root) is None:
        raise NaskahGagal("Belum ada rekaman. Rekam atau unggah dulu.")
    _tandai(task_id, root, suara=suara)
    return info(task_id, root)


def _durasi(audio: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(audio)],
                       capture_output=True, text=True, timeout=60)
    return float(r.stdout.strip() or 0)


def simpan_rekaman(task_id: str, data: bytes, root: Path = ROOT) -> dict:
    """Rekaman dari Panggung (webm, m4a, mp3, wav) → wav. Rekaman lama dipindah ke data/arsip/_ganti/, tidak dihapus."""
    _wajib_boleh(task_id, root)
    if not data or len(data) > MAKS_REKAMAN:
        raise NaskahGagal(f"Berkas audio harus berisi dan paling besar {MAKS_REKAMAN // (1024 * 1024)} MB.")
    folder = footage_pakai.folder_unggah(task_id, root)
    folder.mkdir(parents=True, exist_ok=True)
    mentah, hasil = folder / "_unggah.tmp", folder / "_unggah.wav.tmp"
    try:
        mentah.write_bytes(data)
        try:
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mentah), "-vn", "-ac", "1", "-ar", "48000", "-f", "wav", str(hasil)],
                               capture_output=True, timeout=120)
            detik = _durasi(hasil) if r.returncode == 0 else 0.0
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            raise NaskahGagal(f"Audio tidak bisa diproses ({type(e).__name__}).") from None
        if not detik:
            raise NaskahGagal("Berkas itu tidak bisa dibaca sebagai audio.")
        if not DURASI_REKAMAN[0] <= detik <= DURASI_REKAMAN[1]:
            raise NaskahGagal(f"Rekaman {detik:.0f} detik; harus {DURASI_REKAMAN[0]:.0f} sampai {DURASI_REKAMAN[1]:.0f} detik.")
        tujuan = folder / NAMA_REKAMAN
        if tujuan.exists():
            lama = root / "data" / "arsip" / "_ganti" / f"{time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 1000}-{task_id}-suara.wav"
            lama.parent.mkdir(parents=True, exist_ok=True)
            tujuan.replace(lama)
        hasil.replace(tujuan)
    finally:
        mentah.unlink(missing_ok=True)
        hasil.unlink(missing_ok=True)
    _tandai(task_id, root, suara="manusia")
    return info(task_id, root)
