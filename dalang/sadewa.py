"""Sadewa (Analis): membaca Insights konten yang sudah tayang di akun Instagram TES lewat API resmi Meta. Hanya permintaan GET.

Alur: tiap konten Tayang yang punya ig_media_id dibaca metriknya satu per satu (satu metrik yang tidak didukung tidak menggagalkan
yang lain; Meta bisa menunda data sampai 48 jam, jadi "kosong" ≠ 0). Hasilnya:
- data/tasks/<ID>/insights.json: cuplikan bertanda waktu (ditambah, tidak ditimpa);
- kolom insights_h1 (umur 24–72 jam) dan insights_h7 (≥ 7 hari, status → Dievaluasi) di papan tugas;
- kejadian Instagram → Sadewa untuk Panggung;
- data/insights/ringkasan.md: bahan Riset dan Perencana, dengan peringatan bahwa ini akun tes dan sampelnya kecil.
Token hanya dibaca dari .env (IG_TEST_*), tidak pernah ditulis ke berkas, papan, atau pesan galat.
"""

from __future__ import annotations

import json
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping

import httpx

from dalang import events, gatotkaca, revisi
from dalang.board import Board
from dalang.schemas import Format, Status

ROOT = Path(__file__).resolve().parent.parent
MAKS_CUPLIKAN = 50
SELANG_JAM = 6                      # jarak antar bacaan otomatis
JAM_H1 = (24.0, 72.0)               # cuplikan pada umur ini boleh menjadi "H+1" di papan
JAM_H7 = 7 * 24.0
MIN_SAMPEL = 5                      # rata-rata per format hanya dihitung dari sekian konten atau lebih
FIELD_MEDIA = "like_count,comments_count,media_type,media_product_type,timestamp,permalink"
UMUM = ["reach", "views", "likes", "comments", "saved", "shares", "total_interactions"]
# `impressions` dan `plays` sudah dihentikan Meta (diganti `views`). Metrik yang tidak berlaku untuk suatu jenis tidak diminta.
METRIK = {
    "reels": UMUM + ["ig_reels_avg_watch_time"],
    "foto": UMUM + ["follows", "profile_visits"],
    "carousel": UMUM + ["follows", "profile_visits"],
    "story": ["reach", "views", "replies", "shares", "total_interactions", "follows", "profile_visits"],
}
TAK_CUKUP_PENONTON = "not enough viewers"       # galat Story di bawah 5 penonton: bukan soal izin


class SadewaGagal(Exception):
    pass


def jenis(t) -> str:
    f = t.format.value
    if f in gatotkaca.FORMAT_REELS:
        return "reels"
    return {Format.story.value: "story", Format.poster.value: "foto", Format.carousel.value: "carousel"}[f]


def _syarat(t) -> None:
    if t.status not in (Status.tayang, Status.dievaluasi):
        raise SadewaGagal(f"{t.id} berstatus {t.status.value}; Insights dibaca untuk konten yang sudah Tayang.")
    if not t.ig_media_id:
        raise SadewaGagal(f"{t.id}: ig_media_id kosong, tidak tahu media Instagram mana yang dibaca.")


def _nilai(item: dict):
    if item.get("values"):
        return item["values"][0].get("value")
    return (item.get("total_value") or {}).get("value")


def _umur_jam(timestamp: str | None, kini: float) -> float | None:
    try:
        return round((kini - datetime.fromisoformat(timestamp).timestamp()) / 3600, 1)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- membaca satu konten
def baca(t, root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None, kini: float | None = None,
         board: Board | None = None, log: Callable[[str], None] = lambda s: None) -> dict:
    """Baca Insights satu konten Tayang, simpan cuplikannya, dan isi kolom papan bila umurnya cukup. Mengembalikan cuplikan itu."""
    _syarat(t)
    kini = kini or time.time()
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    g = gatotkaca.Graph(http or httpx.Client(timeout=30), gatotkaca.konfigurasi(env))
    username = gatotkaca.akun_tes(g, root)                  # hanya akun terdaftar di config/akun.yaml

    try:
        media = g.get(t.ig_media_id, fields=FIELD_MEDIA)
    except gatotkaca.UnggahGagal as e:
        raise SadewaGagal(f"Media {t.id} tidak terbaca: {e}") from None
    metrik, tidak_tersedia, galat = {}, {}, []
    for m in METRIK[jenis(t)]:
        try:
            data = g.get(f"{t.ig_media_id}/insights", metric=m).get("data") or []
        except gatotkaca.UnggahGagal as e:
            tidak_tersedia[m] = str(e)
            if TAK_CUKUP_PENONTON not in str(e).lower():
                galat.append(str(e))
            continue
        nilai = _nilai(data[0]) if data else None
        if nilai is None:
            tidak_tersedia[m] = "belum ada data (Meta bisa menunda sampai 48 jam)"
        else:
            metrik[m] = nilai
    if not metrik and galat and len(galat) == len(tidak_tersedia):
        raise SadewaGagal("Semua metrik ditolak Meta. Kemungkinan token belum punya izin instagram_manage_insights (tambahkan di aplikasi "
                          f"Meta, lalu buat token baru). Pesan Meta: {galat[0]}")

    cuplikan = {"diambil": datetime.fromtimestamp(kini).strftime("%Y-%m-%dT%H:%M:%S"), "umur_jam": _umur_jam(media.get("timestamp"), kini),
                "akun": username, "jenis": jenis(t), "pilar": t.pilar.value, "metrik": metrik, "tidak_tersedia": tidak_tersedia,
                "like_count": media.get("like_count"), "comments_count": media.get("comments_count"), "permalink": media.get("permalink", "")}
    _simpan(t, root, cuplikan)
    events.emit("Instagram", "Analis", f"{t.id} insights dibaca", t.id, t.minggu, path=events.events_path(root))
    _isi_papan(board, t, cuplikan)
    log(f"{t.id} ({cuplikan['jenis']}): " + ", ".join(f"{k} {v}" for k, v in metrik.items()))
    return cuplikan


def _simpan(t, root: Path, cuplikan: dict) -> None:
    p = root / "data" / "tasks" / t.id / "insights.json"
    try:
        lama = json.loads(p.read_text(encoding="utf-8")).get("cuplikan", [])
    except (OSError, ValueError):
        lama = []
    revisi.tulis_atomik(p, {"cuplikan": (lama + [cuplikan])[-MAKS_CUPLIKAN:]})


def _isi_papan(board: Board, t, c: dict) -> None:
    umur = c["umur_jam"]
    if umur is None:
        return
    ringkas = json.dumps({k: c[k] for k in ("diambil", "umur_jam", "metrik", "like_count", "comments_count")}, ensure_ascii=False, separators=(",", ":"))
    if umur >= JAM_H7 and not t.insights_h7:
        board.set_status(t.id, Status.dievaluasi, note=f"Insights H+7 dibaca ({umur:.0f} jam)", actor="Sadewa", insights_h7=ringkas)
    elif JAM_H1[0] <= umur < JAM_H1[1] and not t.insights_h1:
        board.set_status(t.id, t.status, note=f"Insights H+1 dibaca ({umur:.0f} jam)", actor="Sadewa", insights_h1=ringkas)


# ---------------------------------------------------------------- semua konten tayang
def terbaca(root: Path = ROOT, hanya: str | None = None, board: Board | None = None) -> list:
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    return [t for t in board.list() if t.status in (Status.tayang, Status.dievaluasi) and t.ig_media_id and (not hanya or t.id == hanya)]


def otomatis(root: Path = ROOT, *, env: Mapping[str, str], kini: float | None = None,
             jalankan: Callable[..., None] | None = None) -> bool:
    """Jalankan `dalang insights` di proses terpisah bila sudah waktunya dan ada yang bisa dibaca; True bila dijalankan.

    Dipanggil penjaga Panggung. Waktu percobaan dicatat sebelum dijalankan, jadi yang gagal pun baru dicoba lagi sesudah selang
    berikutnya. `SADEWA_OTOMATIS=0` mematikannya."""
    from dalang import youtube

    if (env.get("SADEWA_OTOMATIS") or "1").strip() == "0":
        return False
    instagram = (env.get("IG_TEST_ACCESS_TOKEN") or env.get("IG_ACCESS_TOKEN")) and terbaca(root)
    if not (instagram or (env.get("YOUTUBE_REFRESH_TOKEN") and youtube.tertaut(root))):
        return False
    penanda = root / "data" / "logs" / "sadewa.json"
    kini = kini or time.time()
    try:
        terakhir = float(json.loads(penanda.read_text(encoding="utf-8"))["terakhir"])
    except (OSError, ValueError, KeyError, TypeError):
        terakhir = 0.0
    if kini - terakhir < SELANG_JAM * 3600:
        return False
    penanda.parent.mkdir(parents=True, exist_ok=True)
    revisi.tulis_atomik(penanda, {"terakhir": kini})
    (jalankan or revisi.jalankan_terpisah)(root, root / "data" / "logs" / "sadewa.log", "insights")
    return True


def semua(root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None, kini: float | None = None, hanya: str | None = None,
          dry_run: bool = False, board: Board | None = None, log: Callable[[str], None] = lambda s: None) -> list[dict]:
    """Baca Insights semua konten Tayang (atau satu ID), lalu tulis ringkasan. Galat satu konten tidak menghentikan yang lain."""
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    hasil = []
    for t in terbaca(root, hanya, board):
        if dry_run:
            hasil.append({"id": t.id, "jenis": jenis(t), "metrik": METRIK[jenis(t)]})
            continue
        try:
            hasil.append({"id": t.id, **baca(t, root, env=env, http=http, kini=kini, board=board, log=log)})
        except (SadewaGagal, gatotkaca.UnggahGagal) as e:
            hasil.append({"id": t.id, "galat": str(e)})
    if not dry_run and any("galat" not in h for h in hasil):
        tulis_ringkasan(root, kini)
    return hasil


# ---------------------------------------------------------------- ringkasan untuk Riset dan Perencana
def _terakhir(root: Path) -> list[tuple[str, dict]]:
    out = []
    for p in sorted((root / "data" / "tasks").glob("*/insights.json")):
        try:
            c = json.loads(p.read_text(encoding="utf-8")).get("cuplikan") or []
        except (OSError, ValueError):
            continue
        if c:
            out.append((p.parent.name, c[-1]))
    return out


def _durasi_video(root: Path, task_id: str) -> float | None:
    reel = root / "racik" / "output" / task_id / "reel.mp4"
    if not reel.is_file():
        return None
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(reel)],
                           capture_output=True, text=True, timeout=30)
        return float(r.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def persen_ditonton(root: Path, task_id: str, cuplikan: dict) -> int | None:
    """Rata-rata waktu tonton Reel (milidetik dari Meta) dibagi durasi video. None bila salah satunya tidak ada."""
    tonton = cuplikan["metrik"].get("ig_reels_avg_watch_time")
    durasi = _durasi_video(root, task_id) if tonton is not None else None
    return round(100 * tonton / 1000 / durasi) if durasi else None


def tulis_ringkasan(root: Path = ROOT, kini: float | None = None) -> Path:
    data = _terakhir(root)
    angka = lambda c, m: c["metrik"].get(m, c.get(f"{m[:-1]}_count") if m in ("likes", "comments") else None)
    sel = lambda v: "-" if v is None else str(v)
    baris = ["| ID | Format | Pilar | Umur (jam) | Jangkauan | Tayangan | Suka | Komentar | Disimpan | Dibagikan | % ditonton |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for tid, c in data:
        baris.append(f"| {tid} | {c.get('jenis', '?')} | {c.get('pilar', '?')} | {sel(c.get('umur_jam'))} | {sel(angka(c, 'reach'))} | "
                     f"{sel(angka(c, 'views'))} | {sel(angka(c, 'likes'))} | {sel(angka(c, 'comments'))} | {sel(angka(c, 'saved'))} | "
                     f"{sel(angka(c, 'shares'))} | {sel(persen_ditonton(root, tid, c))} |")
    kelompok: dict[str, list[dict]] = {}
    for _, c in data:
        kelompok.setdefault(c.get("jenis", "?"), []).append(c)
    rata = []
    for j, daftar in sorted(kelompok.items()):
        if len(daftar) < MIN_SAMPEL:
            rata.append(f"- {j}: belum cukup sampel (butuh minimal {MIN_SAMPEL} konten, sekarang {len(daftar)}).")
            continue
        def purata(m):
            v = [x["metrik"][m] for x in daftar if m in x["metrik"]]
            return round(sum(v) / len(v)) if v else "-"
        rata.append(f"- {j} (n={len(daftar)}): rata-rata jangkauan {purata('reach')}, tayangan {purata('views')}, suka {purata('likes')}.")
    akun = next((c["akun"] for _, c in data if c.get("akun")), "akun tes")
    waktu = datetime.fromtimestamp(kini or time.time()).strftime("%Y-%m-%d %H:%M")
    isi = "\n".join([
        f"# Insights Instagram ({waktu})", "",
        f"Sumber: akun tes @{akun}, BUKAN akun produksi, dengan pengikut sangat sedikit dan sampel kecil. Angka ini menunjukkan bahwa "
        "pembacaan Insights berfungsi; JANGAN dipakai menaikkan porsi pilar atau format tertentu, dan jangan menyimpulkan tren dari sini.",
        "Nilai '-' berarti data belum tersedia. Angka 0 pada konten berumur kurang dari 48 jam belum tentu nol sungguhan: Meta menunda "
        "penghitungan sampai 48 jam. Baca angka hanya dari konten yang umurnya sudah lebih dari 2 hari.", "",
        *baris, "", "## Rata-rata per format", *(rata or ["- belum ada konten yang dibaca."]), ""])
    p = root / "data" / "insights" / "ringkasan.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(isi, encoding="utf-8")
    return p
