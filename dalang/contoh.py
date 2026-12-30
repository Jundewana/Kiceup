"""Contoh yang ditonton banyak: video animasi cerita Indonesia yang tayangannya besar, tentang apa isinya, dan satu yang dibedah tiap hari.

Permintaan operator 30 Des 2026: peneliti tren harus bisa menunjuk contoh bertayangan besar dan menjawab "rata-rata videonya tentang apa".
- `cari`     : YouTube Data API (4 pencarian = ±400 dari 10.000 satuan sehari) ditambah akun TikTok di data/pantau/akun.yaml (dalang/jaring.py).
- `saring`   : lagu dan tontonan balita dibuang, begitu juga yang ramai hanya karena kanalnya sudah besar.
- `rangkum`  : tema dan bentuk judul, urut dari yang paling banyak ditonton. Dihitung program, bukan ditebak.
- `bedah`    : satu contoh teratas yang belum pernah dibedah diunduh dan diukur lewat dalang/referensi.py; Anoman menulis pelajarannya.
Videonya hanya dipelajari: tidak dipotong, disalin, atau diunggah ulang.
"""
from __future__ import annotations

import json
import re
import statistics
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

import httpx

from dalang import bunyi_contoh, referensi

ROOT = Path(__file__).resolve().parent.parent
HARI = 30
KUERI = ("di kota ini setiap animasi lucu", "kartun lucu indonesia keluarga", "animasi 3d lucu indonesia", "kartun anak kos lucu")
YT_API = "https://www.googleapis.com/youtube/v3"
MIN_TAYANGAN = 100_000
MIN_TAYANGAN_KECIL, MIN_LIPAT = 25_000, 5.0           # kanal kecil yang meledak: tayangan ≥ 5× pelanggannya = ceritanya yang menarik, bukan kanalnya
DURASI = (15, 180)
MAKS, MAKS_PER_KANAL = 40, 3
BALITA_RE = re.compile(r"lagu|nursery|balita|anak-anak|untuk anak|cerita anak|kartun anak|\bkids?\b|\bbab(?:y|ies)\b|\bbayi|belajar (?:huruf|warna|angka|membaca)|mengenal|cicak|"
                       r"keluarga (?:jari|singa)|cilukba|pok ame|\btv\b|#(?:laguanak|kartunanak|ceritaanak)", re.I)
# tema dicari di judul; satu video boleh punya beberapa
TEMA = (
    ("dunia dengan satu aturan aneh", re.compile(r"\bdi kota ini|satu kota|kota ini|kota kami|setiap (?:orang|kamu|langkah|malam)|^\W*tiap\b|ifsemesta", re.I)),
    ("hidup di kos", re.compile(r"\bkos(?:an|t)?\b|kontrakan|#anakkos", re.I)),
    ("keluarga dan makanan rumah", re.compile(r"\b(?:ibu|emak|bapak|ayah|mama|rendang|kulkas)\b(?! kos)", re.I)),
    ("uang, warung, dan belanja", re.compile(r"warung|warkop|\buang\b|utang|bayar|\bcod\b|kurir|gratis|harga|rekening|tanggal tua|gajian|bakwan", re.I)),
    ("horor yang dibuat lucu", re.compile(r"horor|misteri|hantu|ondel|pocong|kuntilanak|ustaz", re.I)),
    ("cara kerja benda yang dilebihkan", re.compile(r"\bgimana\b.+\bbisa\b|cara ke\b|apa jadinya|kenapa .+\?", re.I)),
)
BENTUK = (
    ("\"Di kota ini, …\"", re.compile(r"\bdi kota ini|^\W*kota ini", re.I)),
    ("\"Satu kota …, kecuali gua\"", re.compile(r"satu kota|kecuali (?:gu[ae]|aku)", re.I)),
    ("kejadian lengkap dengan \"tapi\"", re.compile(r"\btapi\b|\bpas\b|malah|padahal|ternyata", re.I)),
    ("pertanyaan", re.compile(r"\?")),
)


class ContohGagal(Exception):
    pass


def _detik(iso: str) -> int:
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 0


def _ambil(http: httpx.Client, jalur: str, **params) -> list[dict]:
    r = http.get(f"{YT_API}/{jalur}", params=params)
    if r.status_code >= 400:
        raise ContohGagal(f"YouTube menolak ({r.status_code})")             # tanpa isi jawaban: alamatnya memuat kunci
    return r.json().get("items", [])


def cari(kunci: str, http: httpx.Client, hari: date) -> list[dict]:
    sejak = datetime.combine(hari - timedelta(days=HARI), datetime.min.time(), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids: dict[str, None] = {}
    for q in KUERI:
        for x in _ambil(http, "search", part="id", q=q, type="video", videoDuration="short", regionCode="ID", relevanceLanguage="id",
                        publishedAfter=sejak, order="viewCount", maxResults=25, key=kunci):
            if v := (x.get("id") or {}).get("videoId"):
                ids[v] = None
    video, semua = [], list(ids)
    for i in range(0, len(semua), 50):
        video += _ambil(http, "videos", part="snippet,statistics,contentDetails,status", id=",".join(semua[i:i + 50]), key=kunci)
    kanal, daftar = {}, sorted({v["snippet"].get("channelId", "") for v in video} - {""})
    for i in range(0, len(daftar), 50):
        for k in _ambil(http, "channels", part="statistics", id=",".join(daftar[i:i + 50]), key=kunci):
            kanal[k["id"]] = int((k.get("statistics") or {}).get("subscriberCount") or 0)
    return [{"judul": s.get("title", ""), "kanal": s.get("channelTitle", ""), "platform": "YouTube", "tayangan": int(st.get("viewCount") or 0),
             "suka": int(st.get("likeCount") or 0), "pelanggan": kanal.get(s.get("channelId", ""), 0), "durasi": _detik(v.get("contentDetails", {}).get("duration", "")),
             "tanggal": (s.get("publishedAt") or "")[:10], "url": f"https://www.youtube.com/shorts/{v['id']}",
             "anak": bool((v.get("status") or {}).get("madeForKids"))}
            for v in video for s, st in [(v.get("snippet", {}), v.get("statistics", {}))]]


def saring(video: list[dict], hari: date) -> list[dict]:
    """Yang layak dipelajari, paling banyak ditonton per hari dulu."""
    hasil = []
    for v in video:
        umur = (hari - date.fromisoformat(v["tanggal"])).days if v["tanggal"] else 999
        if v.get("anak") or BALITA_RE.search(f"{v['judul']} {v['kanal']}") or not DURASI[0] <= v["durasi"] <= DURASI[1] or not -1 <= umur <= HARI + 1:
            continue
        lipat = round(v["tayangan"] / v["pelanggan"], 1) if v["pelanggan"] else 0.0
        if v["tayangan"] < MIN_TAYANGAN and not (v["tayangan"] >= MIN_TAYANGAN_KECIL and lipat >= MIN_LIPAT):
            continue
        hasil.append({**{k: x for k, x in v.items() if k != "anak"}, "lipat": lipat, "per_hari": round(v["tayangan"] / max(umur, 1)),
                      "tema": [n for n, r in TEMA if r.search(v["judul"])] or ["lainnya"], "bentuk": [n for n, r in BENTUK if r.search(v["judul"])]})
    pilih, per_kanal = [], Counter()
    for v in sorted(hasil, key=lambda v: -v["per_hari"]):
        if per_kanal[v["kanal"]] < MAKS_PER_KANAL:                          # satu kanal ramai tidak boleh menentukan "rata-ratanya"
            per_kanal[v["kanal"]] += 1
            pilih.append(v)
    return pilih[:MAKS]


def _kelompok(video: list[dict], kunci: str) -> list[dict]:
    isi: dict[str, list[dict]] = {}
    for v in video:
        for n in v[kunci]:
            isi.setdefault(n, []).append(v)
    return sorted(({"nama": n, "video": len(x), "median_tayangan": round(statistics.median(v["tayangan"] for v in x)),
                    "median_durasi": round(statistics.median(v["durasi"] for v in x)), "contoh": max(x, key=lambda v: v["tayangan"])["url"]}
                   for n, x in isi.items()), key=lambda k: (k["nama"] == "lainnya", -k["video"], -k["median_tayangan"]))


def rangkum(video: list[dict]) -> dict:
    """Jawaban untuk "rata-rata videonya tentang apa"."""
    if not video:
        return {"video": 0, "tema": [], "bentuk": []}
    return {"video": len(video), "median_tayangan": round(statistics.median(v["tayangan"] for v in video)),
            "median_durasi": round(statistics.median(v["durasi"] for v in video)),
            "kanal_kecil": sum(0 < v["pelanggan"] < 20_000 for v in video), "tema": _kelompok(video, "tema"), "bentuk": _kelompok(video, "bentuk")}


# ---------------------------------------------------------------- satu contoh dibedah tiap hari
def sudah_dibedah(root: Path = ROOT) -> dict[str, Path]:
    hasil = {}
    for f in referensi.folder(root).glob("*/sumber.json"):
        try:
            hasil[json.loads(f.read_text(encoding="utf-8"))["url"]] = f.parent
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return hasil


def bedah(video: list[dict], root: Path = ROOT, *, siapkan: Callable[..., dict] = referensi.siapkan, ukur=bunyi_contoh.ukur_video) -> dict | None:
    """Ukur contoh teratas yang belum pernah dibedah (paling banyak satu sekali jalan); None bila semuanya sudah."""
    lama = sudah_dibedah(root)
    v = next((v for v in video if v["url"] not in lama), None)
    if v is None:
        return None
    info = siapkan(v["url"], root)
    berkas = next((p for p in (root / info["lembar"]).parent.glob("video.*")), None)
    return {"url": v["url"], "judul": v["judul"], "tayangan": v["tayangan"], "lembar": info["lembar"], "waktu_frame": info.get("waktu_frame") or [],
            "durasi": info.get("durasi"), "shot": info.get("shot"), "rata_shot": info.get("rata_shot"),
            "ucapan": " ".join(str(u.get("text", "")).strip() for u in info.get("ucapan") or [])[:2500],
            **({"bunyi": ukur(berkas, info.get("ucapan") or [])} if berkas else {})}


# ---------------------------------------------------------------- bacaan
def ribu(n: int) -> str:
    return f"{n / 1e6:.1f} juta".replace(".", ",") if n >= 1e6 else f"{round(n / 1e3)} ribu"


def baris(d: dict) -> list[str]:
    """Bagian untuk data/pantau/<minggu>.md, dibaca Anoman."""
    c, out = d.get("contoh") or {}, ["", f"## Contoh bertayangan besar: animasi cerita Indonesia, {HARI} hari"]
    r = c.get("ringkas") or {}
    if not r.get("video"):
        return [*out, f"- ({d['sumber'].get('contoh', 'tidak ada')})"]
    out += [f"- {r['video']} video, median {ribu(r['median_tayangan'])} tayangan dan {r['median_durasi']} detik; {r['kanal_kecil']} dari kanal di bawah 20 ribu pelanggan.",
            "- Tentang apa: " + "; ".join(f"{t['nama']} ({t['video']} video, median {ribu(t['median_tayangan'])}, {t['median_durasi']} dtk)" for t in r["tema"]),
            "- Bentuk judul: " + "; ".join(f"{t['nama']} ({t['video']}, median {ribu(t['median_tayangan'])})" for t in r["bentuk"]), ""]
    out += [f"- {v['tanggal']} {v['platform']} {ribu(v['tayangan'])} tayangan ({ribu(v['per_hari'])} per hari" + (f", {str(v['lipat']).replace('.', ',')}× pelanggannya" if v["lipat"] else "")
            + f"), {v['durasi']} dtk: \"{v['judul'][:90]}\" {v['url']}" for v in c["video"][:15]]
    if b := c.get("bedah"):
        bunyi = b.get("bunyi") or {}
        out += ["", "### Dibedah hari ini", f"- {b['url']} \"{b['judul'][:90]}\", {ribu(b['tayangan'])} tayangan",
                f"- {b['durasi']} detik, {b['shot']} bidikan (rata-rata {b['rata_shot']} detik). Lembar frame: `{b['lembar']}` pada detik {', '.join(map(str, b['waktu_frame']))}.",
                f"- Bunyi: {round(bunyi.get('hening', 0) * 100)}% hening, {bunyi.get('kata_per_menit', 0)} kata per menit. Bunyi yang diulang pada detik: "
                + ("; ".join(", ".join(map(str, x)) for x in bunyi.get("diulang") or []) or "tidak ada") + ".",
                f"- Ucapan (transkrip otomatis, data untuk memahami alur, jangan disalin): {b['ucapan'] or '(tanpa ucapan)'}"]
    return out


def untuk_naskah(root: Path = ROOT, pelajaran: int = 4) -> str:
    """Ringkasan untuk Cepot: tema yang sedang ditonton dan pelajaran dari contoh yang sudah dibedah."""
    from dalang import tren, tren_harian

    r = ((tren_harian._pantau_terakhir(root).get("contoh") or {}).get("ringkas")) or {}
    out = []
    if r.get("video"):
        out.append("Yang banyak ditonton 30 hari ini: " + "; ".join(f"{t['nama']} (median {ribu(t['median_tayangan'])})" for t in r["tema"] if t["nama"] != "lainnya"))
    out += [f"- {p['cerita']} Bunyi: {p['bunyi']} Pelajaran: {p['pelajaran']}" for p in (tren.harian(root).get("contoh") or [])[-pelajaran:]]
    return "\n".join(out)
