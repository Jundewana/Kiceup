"""Pembaca halaman publik TikTok untuk riset (keputusan operator 30 Des 2026: scraping untuk riset boleh; caranya dipinjam dari proyek Dalang).

yt-dlp membaca daftar video sebuah akun (tayangan, suka, durasi) tanpa mengunduhnya. Akunnya dari `tiktok` di data/pantau/akun.yaml.
Batasnya: tanpa login atau cookie, tidak menembus captcha atau akun privat, berhenti begitu dibatasi, berjeda, paling banyak BATAS_HARIAN halaman
per hari. Komentar dan orang yang berkomentar tidak diambil. Hasilnya bahan telaah, bukan bahan konten.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable

import yaml

ROOT = Path(__file__).resolve().parent.parent
VIDEO_PER_AKUN = 30
BATAS_HARIAN = 40
JEDA = 2.0
MIN_TAYANGAN_IKLAN, SUKA_IKLAN = 10_000, 0.01        # tayangan besar dengan suka di bawah 1% hampir pasti diiklankan (ukuran Dalang)
AKUN_RE = re.compile(r"[a-z0-9._]{2,24}")
Baca = Callable[[str, int], dict]


class JaringGagal(Exception):
    pass


class Dibatasi(JaringGagal):
    """Situsnya minta berhenti, atau jatah hari ini habis: jangan dicoba lagi sekarang."""


def daftar_tiktok(root: Path = ROOT) -> list[str]:
    try:
        d = yaml.safe_load((root / "data" / "pantau" / "akun.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return []
    nama = [str(x.get("akun", "") if isinstance(x, dict) else x).strip().lstrip("@").lower() for x in d.get("tiktok") or []]
    return list(dict.fromkeys(n for n in nama if AKUN_RE.fullmatch(n)))


def _pakai_jatah(root: Path) -> None:
    p, hari = root / "data" / "cache" / "jaring.json", date.today().isoformat()
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        terpakai = int(d["tiktok"]) if d.get("hari") == hari else 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        terpakai = 0
    if terpakai >= BATAS_HARIAN:
        raise Dibatasi(f"jatah membaca TikTok hari ini habis ({BATAS_HARIAN} halaman)")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"hari": hari, "tiktok": terpakai + 1}), encoding="utf-8")


def _ytdlp_json(url: str, banyak: int) -> dict:
    try:
        r = subprocess.run([sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-warnings", "--flat-playlist", "--playlist-end", str(banyak), "-J", "--", url],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        d = json.loads(r.stdout or "null")
    except subprocess.TimeoutExpired:
        raise JaringGagal("TikTok terlalu lama menjawab") from None
    except ValueError:
        d = None
    if not isinstance(d, dict) or not d.get("entries"):
        if re.search(r"429|too many requests|captcha", r.stderr, re.I):
            raise Dibatasi("TikTok sedang membatasi pembacaan")
        raise JaringGagal("akun tidak ada, privat, atau belum punya video")
    return d


def video_akun(akun: str, root: Path = ROOT, baca: Baca | None = None) -> list[dict]:
    """Video terbaru satu akun, tanpa yang kemungkinan besar diiklankan."""
    _pakai_jatah(root)
    hasil = []
    for v in (baca or _ytdlp_json)(f"https://www.tiktok.com/@{akun}", VIDEO_PER_AKUN).get("entries") or []:
        if not v or not v.get("id") or not v.get("timestamp"):
            continue
        tayangan, suka = int(v.get("view_count") or 0), v.get("like_count")
        if tayangan >= MIN_TAYANGAN_IKLAN and suka is not None and suka < SUKA_IKLAN * tayangan:
            continue
        hasil.append({"judul": v.get("description") or v.get("title") or "", "kanal": f"@{akun}", "platform": "TikTok", "tayangan": tayangan, "suka": int(suka or 0),
                      "pelanggan": 0, "durasi": int(v.get("duration") or 0), "tanggal": datetime.fromtimestamp(int(v["timestamp"]), timezone.utc).date().isoformat(),
                      "url": f"https://www.tiktok.com/@{akun}/video/{v['id']}"})
    return hasil


def baca_semua(root: Path = ROOT, baca: Baca | None = None) -> tuple[list[dict], str]:
    """(video, status). Satu akun gagal tidak menghentikan yang lain; dibatasi menghentikan semuanya."""
    akun, hasil, galat = daftar_tiktok(root), [], []
    for i, a in enumerate(akun):
        if i and baca is None:
            time.sleep(JEDA)
        try:
            hasil += video_akun(a, root, baca)
        except Dibatasi as e:
            galat.append(str(e))
            break
        except JaringGagal as e:
            galat.append(f"@{a}: {e}")
    if not akun:
        return [], "dilewati: belum ada akun `tiktok` di data/pantau/akun.yaml"
    return hasil, f"{'ok' if hasil else 'gagal'}: {len(hasil)} video dari {len(akun)} akun" + (f" ({'; '.join(galat)})" if galat else "")
