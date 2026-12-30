"""Angka tiap konten dari semua platform, dalam satu bentuk. Hanya membaca.

- Instagram: data/tasks/<ID>/insights.json (dalang/sadewa.py)
- YouTube:   data/tasks/<ID>/youtube.json (dalang/youtube.py)
- Facebook dan TikTok, serta apa pun yang dikirim lewat Buffer: dibaca di sini, disimpan di data/tasks/<ID>/angka.json

`gabungan` menyatukan bacaan terakhir keempatnya; dipakai ringkasan Sadewa dan Panggung. Angka yang tidak diberikan platform
ditulis None, bukan 0. Buffer menghitung permintaan per bulan, jadi semua posting diminta sekaligus: tiap 3 jam selama posting berumur di bawah 3 hari, sesudah itu sekali sehari.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping

import httpx

from dalang import buffer, events, facebook, gatotkaca, kiriman, revisi
from dalang.board import Board, BoardError

ROOT = Path(__file__).resolve().parent.parent
MAKS_CUPLIKAN = 50
MAKS_UMUR = 30 * 86400            # posting lebih tua dari ini tidak dibaca lagi; angkanya sudah nyaris diam
SEGAR_BUFFER = 23 * 3600
SEGAR_BARU = 3 * 3600 - 300      # posting baru angkanya berubah cepat; paling banyak 8 permintaan sehari dari jatah 1.000 per 30 hari
UMUR_BARU = 3 * 86400
URUT = ("Instagram", "TikTok", "YouTube", "Facebook")
KUNCI = ("tayangan", "jangkauan", "suka", "komentar", "dibagikan", "disimpan", "pengikut", "detik_ditonton", "persen_ditonton")
DARI_BUFFER = {"views": "tayangan", "reach": "jangkauan", "reactions": "suka", "likes": "suka", "comments": "komentar", "shares": "dibagikan",
               "saves": "disimpan", "follows": "pengikut", "averageTimeWatched": "detik_ditonton"}
ID_VIDEO_FB = re.compile(r"facebook\.com/(?:reel/|watch/?\?v=|[^/]+/videos/(?:[^/]+/)?)(\d+)")


def _json(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _detik(waktu: object) -> float:
    try:
        return datetime.fromisoformat(str(waktu)).timestamp()
    except ValueError:
        return 0.0


def _bulat(v):
    return int(v) if isinstance(v, float) and v.is_integer() else v


def _persen(detik, durasi) -> int | None:
    return round(100 * detik / durasi) if detik is not None and durasi else None


# ---------------------------------------------------------------- yang perlu dibaca
def kiriman_terbit(root: Path = ROOT, hanya: str | None = None, kini: float | None = None) -> list[dict]:
    """Posting Facebook dan Buffer yang sudah terbit dan belum terlalu tua: [{id, platform, post_id, url, lewat_buffer}]."""
    kini, hasil = kini or time.time(), []
    for p in sorted((root / "data" / "tasks").glob("*")):
        if not p.is_dir() or hanya not in (None, p.name):
            continue
        for kunci, nama in buffer.PLATFORM.items():
            d = kiriman.baca(root, p.name, buffer.CATATAN[kunci])
            lewat = bool(d.get("lewat_buffer"))
            if d.get("status") != "sent" or not d.get("post_id") or not (lewat or kunci == "facebook"):
                continue
            if kini - _detik(d.get("dikirim")) > MAKS_UMUR:
                continue
            hasil.append({"id": p.name, "platform": nama, "post_id": str(d["post_id"]), "url": str(d.get("url") or ""), "lewat_buffer": lewat,
                          "baru": kini - _detik(d.get("dikirim")) < UMUR_BARU})
    return hasil


# ---------------------------------------------------------------- membaca
def _facebook(k: dict, minta: Callable[..., dict]) -> dict:
    if not (m := ID_VIDEO_FB.search(k["url"])):
        raise facebook.FacebookGagal("angka gambar dan carousel Facebook butuh izin pages_read_user_content; hanya video yang dibaca.")
    v = minta("GET", m.group(1), params={"fields": "views,length,likes.summary(true).limit(0),comments.summary(true).limit(0)"})
    jumlah = lambda n: ((v.get(n) or {}).get("summary") or {}).get("total_count")
    rinci = {}
    try:
        for x in minta("GET", f"{m.group(1)}/video_insights").get("data") or []:
            rinci[x.get("name")] = ((x.get("values") or [{}])[0]).get("value")
    except facebook.TidakTerhubung:
        raise
    except facebook.FacebookGagal:
        pass                                    # tayangan, suka, dan komentar tetap tercatat
    aksi = rinci.get("post_video_social_actions")
    bagi = next((n for a, n in aksi.items() if a.lower().startswith("share")), 0) if isinstance(aksi, dict) else None
    ms = rinci.get("post_video_avg_time_watched")
    detik = round(ms / 1000, 1) if ms is not None else None
    return {"tayangan": v.get("views"), "suka": jumlah("likes"), "komentar": jumlah("comments"), "dibagikan": bagi,
            "pengikut": rinci.get("post_video_followers"), "detik_ditonton": detik, "persen_ditonton": _persen(detik, v.get("length"))}


def _simpan(root: Path, k: dict, isi: dict, kini: float) -> dict:
    c = {"diambil": datetime.fromtimestamp(kini).isoformat(timespec="seconds"), **{n: v for n, v in isi.items() if v is not None}}
    p = root / "data" / "tasks" / k["id"] / "angka.json"
    d = _json(p)
    revisi.tulis_atomik(p, {**d, k["platform"]: (d.get(k["platform"]) or [])[-(MAKS_CUPLIKAN - 1):] + [c]})
    try:
        minggu = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").get(k["id"]).minggu
    except BoardError:
        minggu = ""
    events.emit("Analis", "Analis", f"{k['id']} insights {k['platform']} dibaca", k["id"], minggu, path=events.events_path(root))
    return {**k, **c}


def baca(root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None, hanya: str | None = None,
         kini: float | None = None, durasi: Callable[[Path, str], float | None] | None = None) -> list[dict]:
    """Baca angka Facebook dan posting Buffer yang terbit. Galat satu platform atau posting tidak menghentikan yang lain."""
    from dalang import sadewa

    kini, http, durasi = kini or time.time(), http or httpx.Client(timeout=30), durasi or sadewa._durasi_video
    semua, hasil = kiriman_terbit(root, hanya, kini), []
    if fb := [k for k in semua if not k["lewat_buffer"]]:
        try:
            token = facebook.pilih(facebook.halaman(env, http), root)["access_token"]
            minta = lambda metode, alamat, **x: facebook._minta(http, env, metode, alamat, token, **x)
        except gatotkaca.UnggahGagal as e:
            hasil += [{**k, "galat": str(e)} for k in fb]
        else:
            for k in fb:
                try:
                    hasil.append(_simpan(root, k, _facebook(k, minta), kini))
                except gatotkaca.UnggahGagal as e:
                    hasil.append({**k, "galat": str(e)})
    terakhir = lambda k: _detik(((_json(root / "data" / "tasks" / k["id"] / "angka.json").get(k["platform"]) or [{}])[-1]).get("diambil"))
    bf = [k for k in semua if k["lewat_buffer"] and (hanya or kini - terakhir(k) >= (SEGAR_BARU if k["baru"] else SEGAR_BUFFER))]
    if bf:
        try:
            metrik = buffer.metrik([k["post_id"] for k in bf], env=env, http=http)
        except gatotkaca.UnggahGagal as e:
            return hasil + [{**k, "galat": str(e)} for k in bf]
        for k in bf:
            if (m := metrik.get(k["post_id"])) is None:
                hasil.append({**k, "galat": "postingnya tidak ditemukan di Buffer."})
                continue
            isi = {DARI_BUFFER[n]: _bulat(v) for n, v in m["angka"].items() if n in DARI_BUFFER}
            if isi.get("detik_ditonton") is not None:
                isi["persen_ditonton"] = _persen(isi["detik_ditonton"], durasi(root, k["id"]))
            hasil.append(_simpan(root, k, {**isi, "diperbarui": m["diperbarui"]}, kini))
    return hasil


# ---------------------------------------------------------------- menyatukan
def gabungan(root: Path, task_id: str) -> dict[str, dict]:
    """Bacaan terakhir tiap platform: {"TikTok": {"tayangan": 12, ..., "diambil": "..."}}. Platform yang belum dibaca tidak ada."""
    folder, hasil = root / "data" / "tasks" / task_id, {}
    if ig := (_json(folder / "insights.json").get("cuplikan") or [])[-1:]:
        c, m = ig[0], ig[0].get("metrik") or {}
        tonton = m.get("ig_reels_avg_watch_time")
        hasil["Instagram"] = {"tayangan": m.get("views"), "jangkauan": m.get("reach"), "suka": m.get("likes", c.get("like_count")),
                              "komentar": m.get("comments", c.get("comments_count")), "dibagikan": m.get("shares"), "disimpan": m.get("saved"),
                              "pengikut": m.get("follows"), "detik_ditonton": round(tonton / 1000, 1) if tonton is not None else None,
                              "persen_ditonton": c.get("persen_ditonton"), "diambil": c.get("diambil")}
    if yt := (_json(folder / "youtube.json").get("cuplikan") or [])[-1:]:
        c = yt[0]
        hasil["YouTube"] = {"tayangan": c.get("views"), "suka": c.get("likes"), "komentar": c.get("comments"),
                            "detik_ditonton": c.get("averageViewDuration"), "persen_ditonton": c.get("averageViewPercentage"), "diambil": c.get("diambil")}
    for nama, daftar in _json(folder / "angka.json").items():
        if daftar:
            hasil[nama] = daftar[-1]
    return {n: {k: hasil[n].get(k) for k in (*KUNCI, "diambil")} for n in URUT if n in hasil}
