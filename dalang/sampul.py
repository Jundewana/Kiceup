"""Sampul Reels (thumbnail grid profil): satu frame asli dari bagian hook videonya, tanpa desain tambahan.

Keputusan operator 14 Des 2026: templat bentuk geometris tampak seperti "AI slop"; sampul harus natural, dari video itu sendiri.
Hasil: racik/output/<ID>/sampul.jpg; dipakai Panggung sebagai gambar ubin dan Gatotkaca sebagai cover_url.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WAKTU = (1.2, 1.6, 2.0, 2.4, 2.8)          # hook tayang di 3 detik pertama; detik 0 sering masih animasi masuk


class SampulGagal(Exception):
    pass


def berkas(task_id: str, root: Path = ROOT) -> Path:
    return root / "racik" / "output" / task_id / "sampul.jpg"


def dari_video(video: Path, keluar: Path) -> Path:
    """Di antara beberapa frame hook, ambil yang paling berdetail (bukan yang sedang berpindah atau masih kosong)."""
    import cv2

    if not video.is_file():
        raise SampulGagal(f"video belum ada: {video.name}")
    cap = cv2.VideoCapture(str(video))
    terbaik, nilai = None, -1.0
    try:
        for t in (*WAKTU, 0.0):
            if t == 0.0 and terbaik is not None:            # detik 0 hanya untuk video yang lebih pendek dari hook
                break
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, frame = cap.read()
            if ok and (n := cv2.Laplacian(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()) > nilai:
                terbaik, nilai = frame, n
    finally:
        cap.release()
    if terbaik is None:
        raise SampulGagal(f"tidak ada frame yang bisa dibaca dari {video.name}")
    ok, jpg = cv2.imencode(".jpg", terbaik, [cv2.IMWRITE_JPEG_QUALITY, 92])
    if not ok:
        raise SampulGagal("frame tidak bisa disimpan sebagai JPEG")
    keluar.parent.mkdir(parents=True, exist_ok=True)
    keluar.write_bytes(jpg.tobytes())
    return keluar


def buat(t, root: Path = ROOT) -> Path:
    """Sampul untuk satu baris papan, di tempat resminya."""
    return dari_video(root / "racik" / "output" / t.id / "reel.mp4", berkas(t.id, root))


def coba(t, root: Path = ROOT) -> bool:
    """Sesudah video dirender: buat sampul bila bisa. Kegagalan sampul tidak menggagalkan videonya."""
    try:
        buat(t, root)
    except Exception as e:  # noqa: BLE001  (termasuk cv2.error)
        print(f"Sampul {t.id} tidak dibuat: {e}", flush=True)
        return False
    return True
