"""Video referensi untuk dibedah polanya (keputusan operator 2026-12-03): `dalang referensi <url>`.

- Diunduh dengan yt-dlp ke referensi/<id>/ (di-.gitignore), **terpisah dari footage/**. Tidak pernah dipakai Racik sebagai
  footage, tidak diunggah, tidak dibuat ulang. Satu video per perintah, tanpa login/cookies, tanpa playlist.
- Program hanya mengukur (durasi, potongan, lembar frame, transkrip). Anoman yang membedah pola hook, struktur, dan ritme,
  lalu menuliskannya dengan kata sendiri ke data/referensi.md.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
MAKS_DETIK = 600
MAKS_UKURAN = "200M"
AMBANG_POTONGAN = 0.3


class ReferensiGagal(Exception):
    pass


def folder(root: Path = ROOT) -> Path:
    return root / "referensi"


def _jalankan_ytdlp(args: list[str]) -> tuple[bool, str]:
    r = subprocess.run([sys.executable, "-m", "yt_dlp", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    return r.returncode == 0, (r.stderr or r.stdout)[-600:]


def _tujuan(url: str, root: Path) -> Path:
    u = urlparse(url or "")
    if u.scheme not in ("http", "https") or not u.netloc:
        raise ReferensiGagal(f"bukan tautan http(s): {url!r}")
    nama = f"{re.sub(r'[^a-z0-9]+', '-', u.netloc.lower().removeprefix('www.')).strip('-')}-{hashlib.sha256(url.encode()).hexdigest()[:8]}"
    return folder(root) / nama


def unduh(url: str, root: Path = ROOT, *, jalankan=_jalankan_ytdlp) -> Path:
    """Unduh satu video ke referensi/<id>/video.<ext>."""
    tujuan = _tujuan(url, root)
    tujuan.mkdir(parents=True, exist_ok=True)
    ok, pesan = jalankan(["--ignore-config", "--js-runtimes", "node", "--no-playlist", "--max-filesize", MAKS_UKURAN,
                          "--match-filter", f"duration<=?{MAKS_DETIK}", "-f", "bv*[height<=?1280]+ba/b", "--merge-output-format", "mp4",
                          "-o", str(tujuan / "video.%(ext)s"), "--", url])
    video = next((p for p in sorted(tujuan.glob("video.*")) if p.suffix.lower() in (".mp4", ".webm", ".mkv", ".mov")), None)
    if not ok or video is None:
        raise ReferensiGagal(f"unduhan gagal: {pesan.strip()[-300:] or 'tidak ada berkas (terlalu panjang atau besar?)'}")
    (tujuan / "sumber.json").write_text(json.dumps({"url": url}, ensure_ascii=False), encoding="utf-8")
    return video


def _sidik(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for potong in iter(lambda: f.read(1 << 20), b""):
            h.update(potong)
    return h.hexdigest()


def salinan_referensi(p: Path, root: Path = ROOT) -> bool:
    """Berkas ini salinan persis salah satu video referensi (dipakai untuk menolaknya sebagai footage)."""
    sama = [v for v in folder(root).glob("*/video.*") if v.stat().st_size == p.stat().st_size]
    return bool(sama) and _sidik(p) in {_sidik(v) for v in sama}


def analisis(video: Path, *, transkrip="groq") -> dict:
    """Ukur video: durasi, orientasi, waktu potongan, lembar frame (≤ 270 px), dan transkrip bila ada suara."""
    from dalang import footage

    d = video.parent
    durasi, orientasi = footage.probe(video)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vf", f"select='gt(scene,{AMBANG_POTONGAN})',showinfo", "-an",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    potongan = [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]
    batas = [0.0, *potongan, durasi]
    panjang = [round(b - a, 2) for a, b in zip(batas, batas[1:])]
    # frame: rapat di 3 detik pertama (hook), lalu sesudah tiap potongan
    waktu = sorted({t for t in [0.0, 0.5, 1.0, 2.0, 3.0] + [p + 0.2 for p in potongan] if t < durasi})[:16]
    for lama in d.glob("frame_*.jpg"):
        lama.unlink()
    for i, t in enumerate(waktu):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=270:-2",
                        str(d / f"frame_{i:02d}.jpg")], check=True, capture_output=True)
    kolom = min(8, len(waktu))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(d / "frame_%02d.jpg"), "-vf",
                    f"tile={kolom}x{-(-len(waktu) // kolom)}", "-frames:v", "1", str(d / "lembar.jpg")], check=True, capture_output=True)
    for lama in d.glob("frame_*.jpg"):
        lama.unlink()
    hasil = {"durasi": round(durasi, 2), "orientasi": orientasi, "potongan": potongan, "shot": len(panjang),
             "rata_shot": round(durasi / len(panjang), 2), "potongan_per_10_detik": round(10 * len(potongan) / durasi, 1) if durasi else 0,
             "waktu_frame": [round(t, 2) for t in waktu], "ucapan": []}
    if transkrip == "groq":
        transkrip = _transkrip
    if transkrip:
        try:
            hasil["ucapan"] = transkrip(video)
        except Exception as e:                                   # tanpa suara atau kuota habis: analisis visual tetap jalan
            hasil["catatan_ucapan"] = f"transkripsi tidak tersedia: {str(e)[:160]}"
    (d / "analisis.json").write_text(json.dumps(hasil, ensure_ascii=False, indent=1), encoding="utf-8")
    return hasil


def _transkrip(video: Path) -> list[dict]:
    from dalang.llm import LLMClient

    audio = video.parent / "suara.flac"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", str(audio)], check=True, capture_output=True)
    try:
        return LLMClient("referensi", models=["groq/whisper-large-v3"]).transcribe(audio)
    finally:
        audio.unlink(missing_ok=True)


# ---------------------------------------------------------------- referensi otomatis dari catatan revisi / permintaan video
# Keputusan operator 15 Des 2026: tautan video contoh di catatan revisi diunduh dan diukur PROGRAM (satu video, tanpa login),
# lalu Nakula membaca lembar frame dan transkripnya untuk meniru POLA dengan gambar dan kata sendiri. Videonya tidak masuk hasil.
PLATFORM_REFERENSI = ("youtube.com", "youtu.be", "tiktok.com", "instagram.com", "facebook.com", "fb.watch")
_URL_RE = re.compile(r"https?://[^\s<>\"']+")


def tautan_dalam(teks: str) -> str | None:
    """Tautan video pertama dari platform video di `teks` (satu saja: tidak ada unduhan massal); None bila tidak ada."""
    for m in _URL_RE.finditer(teks or ""):
        url = m.group(0).rstrip(".,;:!?)]}")
        host = (urlparse(url).hostname or "").lower()
        if any(host == p or host.endswith("." + p) for p in PLATFORM_REFERENSI):
            return url
    return None


def siapkan(url: str, root: Path = ROOT, *, jalankan=_jalankan_ytdlp, transkrip="groq") -> dict:
    """Unduh dan ukur (sekali; unduhan yang sama dipakai ulang). Hasil: analisis + `lembar` (path relatif ke root, untuk dibaca Nakula)."""
    tujuan = _tujuan(url, root)
    hasil_f = tujuan / "analisis.json"
    video = next((p for p in sorted(tujuan.glob("video.*")) if p.suffix.lower() in (".mp4", ".webm", ".mkv", ".mov")), None)
    if video is None:
        video = unduh(url, root, jalankan=jalankan)
    if hasil_f.is_file() and (tujuan / "lembar.jpg").is_file():
        hasil = json.loads(hasil_f.read_text(encoding="utf-8"))
    else:
        try:
            hasil = analisis(video, transkrip=transkrip)
        except (subprocess.SubprocessError, OSError, ValueError) as e:
            raise ReferensiGagal(f"video referensi tidak bisa diukur: {str(e)[:200]}") from e
    return {**hasil, "lembar": (tujuan / "lembar.jpg").relative_to(root).as_posix()}


def blok_prompt(info: dict) -> str:
    ucapan = " ".join(str(u.get("text", "")).strip() for u in info.get("ucapan") or []).strip()
    return "\n".join([
        "", "## Referensi dari tautan admin (pola saja)",
        "Admin menaruh tautan video contoh di catatan. Program sudah mengunduh dan mengukurnya; kamu tidak perlu dan tidak bisa membuka "
        "tautannya. Yang boleh kamu tiru hanya POLANYA.",
        f"- Lembar frame: BUKA dengan Read `{info['lembar']}` (frame kecil, kiri ke kanan lalu atas ke bawah, pada detik "
        f"{', '.join(str(t) for t in info.get('waktu_frame') or [])}).",
        f"- Durasi {info.get('durasi')} dtk, {info.get('shot')} bidikan (rata-rata {str(info.get('rata_shot')).replace('.', ',')} dtk), "
        f"{str(info.get('potongan_per_10_detik')).replace('.', ',')} potongan per 10 dtk.",
        *([f"- Ucapan di video (transkrip, hanya untuk memahami alurnya): {ucapan[:600]}"] if ucapan else []),
        "Tiru CARA-nya: pola hook di 3 detik pertama, ritme potong, jenis gerak dan peralihan, hubungan antara gambar dan suara, "
        "kejutan atau lelucon di akhir. JANGAN meniru teks atau dialognya, tokoh dan karakternya, logo, lagu, atau gambar persisnya. "
        "Terapkan polanya pada konten ini (dunia Gang Sakedap) dengan gambar dan kata-katamu sendiri, tetap dalam aturan proyek "
        "(fakta dari akun.yaml, narasi yang terkunci, zona aman). Jangan membuat ulang video itu.",
        "Kalimat admin seperti \"tetap audio inggris\" atau \"pakai audio itu\" berarti suara/lagu video contoh (musik dan ritmenya), "
        "BUKAN narasi berbahasa Inggris buatan kita; jangan mengganti bahasa narasi kecuali admin jelas memintanya "
        "(\"narasi bahasa Inggris\", \"voice over Inggris\"). Bila lagu contoh dipasang admin di Panggung, gambar dan teks layar mengikuti "
        "lagunya (lihat blok lagu bila ada).", ""])


def blok_gagal(sebab: str) -> str:
    return ("\n\n## Referensi dari tautan admin\nTautan contoh di catatan tidak bisa diunduh "
            f"({sebab.strip()[:200]}). Kerjakan dari deskripsi admin saja; jangan menjawab TIDAK BISA hanya karena tautan itu.\n")
