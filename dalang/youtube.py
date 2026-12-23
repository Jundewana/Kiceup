"""YouTube: unggah video yang sudah disetujui ke kanal TES, dan baca statistiknya.

Aman secara rancangan:
- login sekali di peramban (OAuth aplikasi desktop + PKCE); token hanya ditulis ke .env;
- hanya kanal YOUTUBE_CHANNEL_ID; kanal di luar akun_unggah.youtube di config/akun.yaml ditolak;
- privasi mengikuti YOUTUBE_PRIVASI (bawaan `private`; operator 22 Des 2026: `public` untuk kanal tes). Proyek API yang belum
  diaudit Google bisa tetap dikunci privat, jadi yang dilaporkan adalah privasi menurut jawaban Google;
- terbit saat jam tayangnya (terlewat paling lama sehari); unggahan yang hasilnya tidak diketahui tidak diulang otomatis;
- token tidak pernah masuk pesan galat, papan, atau berkas hasil; `dry_run` tidak menyentuh jaringan.

Status papan dan kolom Instagram tidak diubah. Catatan per konten: data/tasks/<ID>/youtube.json.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
import time
import webbrowser
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Callable, Mapping
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx

from dalang import events, gatotkaca, kiriman, revisi
from dalang import sampul as sampul_mod
from dalang.board import Board, BoardError
from dalang.schemas import Format

ROOT = Path(__file__).resolve().parent.parent
IZIN = ("https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly",
        "https://www.googleapis.com/auth/yt-analytics.readonly")
ALAMAT_IZIN = "https://accounts.google.com/o/oauth2/v2/auth"
ALAMAT_TOKEN = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
API_UNGGAH = "https://www.googleapis.com/upload/youtube/v3/videos"
API_ANALITIK = "https://youtubeanalytics.googleapis.com/v2/reports"
API_SAMPUL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
CEK_PROSES, JEDA_PROSES = 20, 6                    # menunggu pemrosesan paling lama ±2 menit
FORMAT_VIDEO = gatotkaca.FORMAT_REELS | {Format.story.value}
METRIK_ANALITIK = "averageViewDuration,averageViewPercentage"
MAKS_CUPLIKAN = 50
PRIVASI = {"private": "privat", "unlisted": "tidak terdaftar", "public": "publik"}     # YOUTUBE_PRIVASI; bawaan private


class YouTubeGagal(Exception):
    pass


class HasilTakPasti(YouTubeGagal):
    """Video sudah dikirim, tetapi jawaban Google hilang: jangan diulang otomatis supaya tidak terunggah dua kali."""


# ---------------------------------------------------------------- permintaan
def _nilai(env: Mapping[str, str], *nama: str) -> list[str]:
    kurang = [n for n in nama if not (env.get(n) or "").strip()]
    if kurang:
        petunjuk = " Jalankan `python main.py dalang youtube-masuk`." if any(n.startswith("YOUTUBE_") for n in kurang) else ""
        raise YouTubeGagal(f"Isi dulu di .env: {', '.join(kurang)}.{petunjuk}")
    return [env[n].strip() for n in nama]


def _hasil(r: httpx.Response) -> dict:
    try:
        j = r.json()
    except ValueError:
        j = {}
    if r.status_code >= 400:
        e = j.get("error")
        pesan = e.get("message") if isinstance(e, dict) else (j.get("error_description") or e)
        if e == "invalid_grant":
            pesan = "login sudah tidak berlaku; jalankan `python main.py dalang youtube-masuk` lagi"
        raise YouTubeGagal(f"Google menolak ({r.status_code}): {str(pesan or 'tanpa keterangan')[:300]}")
    return j


def _token(http: httpx.Client, env: Mapping[str, str], **isi: str) -> dict:
    cid, rahasia = _nilai(env, "client_id_yt", "client_secret_yt")
    return _hasil(http.post(ALAMAT_TOKEN, data={"client_id": cid, "client_secret": rahasia, **isi}))


def _sesi(http: httpx.Client, env: Mapping[str, str], root: Path) -> dict[str, str]:
    """Kepala permintaan berizin, sesudah memastikan token memegang kanal yang ditetapkan."""
    segar, kanal = _nilai(env, "YOUTUBE_REFRESH_TOKEN", "YOUTUBE_CHANNEL_ID")
    akses = _token(http, env, grant_type="refresh_token", refresh_token=segar)["access_token"]
    kepala = {"Authorization": f"Bearer {akses}"}
    pemilik = _kanal(http, kepala)
    if pemilik["id"] != kanal:
        raise YouTubeGagal("Token memegang kanal yang berbeda dari YOUTUBE_CHANNEL_ID; dibatalkan.")
    if alasan := gatotkaca.tolak_akun_lain(pemilik["snippet"].get("customUrl", ""), root, "youtube"):
        raise YouTubeGagal(alasan)
    return kepala


def _kanal(http: httpx.Client, kepala: dict) -> dict:
    isi = _hasil(http.get(f"{API}/channels", params={"part": "snippet", "mine": "true"}, headers=kepala)).get("items") or []
    if not isi:
        raise YouTubeGagal("Akun Google ini belum punya kanal YouTube.")
    return isi[0]


# ---------------------------------------------------------------- login sekali
def _ambil_kode(alamat_izin: str, server: HTTPServer) -> str:
    """Buka peramban dan tunggu Google mengalihkan kembali ke server lokal."""
    print(f"Buka alamat ini bila peramban tidak terbuka sendiri:\n{alamat_izin}")
    webbrowser.open(alamat_izin)
    server.timeout = 300
    server.kode = server.galat = None
    server.handle_request()
    if not server.kode:
        raise YouTubeGagal(f"Login tidak selesai ({server.galat or 'waktu habis'}).")
    return server.kode


def masuk(root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None,
          ambil_kode: Callable[[str, HTTPServer], str] = _ambil_kode, konfirmasi: Callable[[str], bool]) -> str:
    """Login sekali; simpan token dan ID kanal ke .env sesudah operator membenarkan kanalnya."""
    cid, _ = _nilai(env, "client_id_yt", "client_secret_yt")
    http = http or httpx.Client(timeout=60)
    keadaan, pembukti = secrets.token_urlsafe(16), secrets.token_urlsafe(48)

    class Penerima(BaseHTTPRequestHandler):
        def do_GET(self):
            q = parse_qs(urlsplit(self.path).query)
            sah = q.get("state") == [keadaan]
            self.server.kode = q.get("code", [None])[0] if sah else None
            self.server.galat = q.get("error", [None])[0] or (None if sah else "state tidak cocok")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Selesai. Tab ini boleh ditutup; lanjutkan di terminal.".encode("utf-8"))

        def log_message(self, *a):  # alamat berisi kode login: jangan dicetak
            pass

    with HTTPServer(("127.0.0.1", 0), Penerima) as server:
        balik = f"http://localhost:{server.server_port}"
        kode = ambil_kode(alamat_izin(cid, balik, keadaan, pembukti), server)

    hasil = tukar(root, env=env, http=http, kode=kode, balik=balik, pembukti=pembukti)
    if not konfirmasi(f"Kanal: {hasil['nama']} ({hasil['handle'] or hasil['kanal']}). Ini kanal yang benar?"):
        raise YouTubeGagal("Dibatalkan; tidak ada yang disimpan.")
    simpan_login(root, hasil)
    return hasil["nama"]


def alamat_izin(cid: str, balik: str, keadaan: str, pembukti: str) -> str:
    """Alamat halaman izin Google (OAuth aplikasi desktop + PKCE); dipakai terminal dan halaman Sambungan."""
    tantangan = base64.urlsafe_b64encode(hashlib.sha256(pembukti.encode()).digest()).decode().rstrip("=")
    return ALAMAT_IZIN + "?" + urlencode({
        "client_id": cid, "redirect_uri": balik, "response_type": "code", "scope": " ".join(IZIN), "state": keadaan,
        "access_type": "offline", "prompt": "consent", "code_challenge": tantangan, "code_challenge_method": "S256"})


def tukar(root: Path, *, env: Mapping[str, str], http: httpx.Client, kode: str, balik: str, pembukti: str) -> dict:
    """Kode login → token + identitas kanal. Belum disimpan: operator membenarkan kanalnya dulu. Kanal di luar config/akun.yaml ditolak."""
    token = _token(http, env, grant_type="authorization_code", code=kode, redirect_uri=balik, code_verifier=pembukti)
    if not token.get("refresh_token"):
        raise YouTubeGagal("Google tidak memberi refresh token; ulangi login.")
    kanal = _kanal(http, {"Authorization": f"Bearer {token['access_token']}"})
    nama, handle = kanal["snippet"].get("title", ""), kanal["snippet"].get("customUrl", "")
    if alasan := gatotkaca.tolak_akun_lain(handle, root, "youtube"):
        raise YouTubeGagal(alasan)
    return {"nama": nama, "handle": handle, "kanal": kanal["id"], "token": token["refresh_token"]}


def simpan_login(root: Path, hasil: dict) -> dict[str, str]:
    isi = {"YOUTUBE_REFRESH_TOKEN": hasil["token"], "YOUTUBE_CHANNEL_ID": hasil["kanal"]}
    _simpan_env(root / ".env", isi)
    return isi


def keadaan(env: Mapping[str, str], http: httpx.Client, root: Path = ROOT) -> dict:
    """Kanal yang sedang tersambung, ditanyakan ke Google (login kedaluwarsa = YouTubeGagal)."""
    kanal = _kanal(http, _sesi(http, env, root))
    return {"nama": kanal["snippet"].get("title", ""), "handle": kanal["snippet"].get("customUrl", ""), "kanal": kanal["id"]}


def _simpan_env(path: Path, isi: dict[str, str]) -> None:
    data = path.read_bytes() if path.exists() else b""
    akhir = b"\r\n" if b"\r\n" in data else b"\n"
    for nama, nilai in isi.items():
        baris = f"{nama}={nilai}".encode()
        data, n = re.subn(rb"(?m)^" + nama.encode() + rb"=[^\r\n]*", lambda _: baris, data)
        if not n:
            data += (akhir if data and not data.endswith(b"\n") else b"") + baris + akhir
    path.write_bytes(data)


# ---------------------------------------------------------------- catatan per konten
def _berkas(root: Path, task_id: str) -> Path:
    return root / "data" / "tasks" / task_id / "youtube.json"


def _baca(root: Path, task_id: str) -> dict:
    try:
        return json.loads(_berkas(root, task_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------- unggah
def _judul_dan_uraian(t, root: Path) -> tuple[str, str]:
    teks = gatotkaca.teks_caption(t, root).replace("<", "").replace(">", "")
    judul = teks.strip().splitlines()[0][:100].strip() or t.judul_kerja[:100]
    return judul, f"{teks}\n\n#Shorts"[:5000]


def unggah(t, root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None, dry_run: bool = False,
           konfirmasi: Callable[[str], bool] | None = None, tunggu: Callable[[float], None] = time.sleep) -> dict:
    """Unggah video satu konten yang sudah disetujui. Video yang sama tidak diunggah dua kali."""
    if t.status not in kiriman.DISETUJUI:
        raise YouTubeGagal(f"{t.id} berstatus {t.status.value}; hanya konten yang sudah disetujui yang diunggah.")
    if t.format.value not in FORMAT_VIDEO:
        raise YouTubeGagal(f"{t.id} berformat {t.format.value}; YouTube hanya untuk video.")
    if alasan := gatotkaca.tolak_jalur(root, "youtube"):
        raise YouTubeGagal(alasan)
    if kiriman.baca(root, t.id, "youtube_buffer").get("status") not in (None, "error"):
        raise YouTubeGagal(f"{t.id} sudah dikirim ke YouTube lewat Buffer.")
    video = root / "racik" / "output" / t.id / "reel.mp4"
    if not video.is_file():
        raise YouTubeGagal(f"Video {t.id} belum ada: {video}")
    try:
        judul, uraian = _judul_dan_uraian(t, root)
    except gatotkaca.UnggahGagal as e:
        raise YouTubeGagal(str(e)) from None
    if dry_run:
        return {"id": t.id, "judul": judul, "uraian": uraian, "berkas": video.name}

    try:
        with gatotkaca._satu_saja(root, f"{t.id}-youtube"):
            return _unggah(t, root, video, judul, uraian, env=env, http=http or httpx.Client(timeout=600), konfirmasi=konfirmasi, tunggu=tunggu)
    except gatotkaca.UnggahGagal as e:
        raise YouTubeGagal(str(e)) from None
    except httpx.HTTPError as e:
        raise YouTubeGagal(f"Google tidak bisa dihubungi ({type(e).__name__}).") from None


def _unggah(t, root: Path, video: Path, judul: str, uraian: str, *, env, http: httpx.Client, konfirmasi, tunggu) -> dict:
    isi = video.read_bytes()
    sidik = hashlib.sha256(isi).hexdigest()
    catatan = _baca(root, t.id)
    if catatan.get("sidik") == sidik:
        raise YouTubeGagal(f"{t.id} sudah diunggah: https://youtu.be/{catatan.get('video_id')}")
    kirim = kiriman.berkas(root, t.id, "youtube_kirim")
    if (lama := kiriman.baca(root, t.id, "youtube_kirim")).get("sidik") == sidik and lama.get("status") == "mengirim":
        raise HasilTakPasti(f"{t.id} mungkin sudah terunggah; periksa YouTube Studio. Bila ada: `dalang youtube-tautkan {t.id} <ID video>`. "
                            f"Bila tidak ada: hapus data/tasks/{t.id}/youtube_kirim.json, lalu unggah lagi.")
    kepala = _sesi(http, env, root)
    privasi = (env.get("YOUTUBE_PRIVASI") or "private").strip().lower()
    if privasi not in PRIVASI:
        raise YouTubeGagal(f"YOUTUBE_PRIVASI harus salah satu: {', '.join(PRIVASI)}.")
    if konfirmasi and not konfirmasi(f"Unggah {t.id} ke YouTube ({PRIVASI[privasi]})?"):
        raise YouTubeGagal("Dibatalkan sebelum mengirim apa pun.")
    r = http.post(API_UNGGAH, params={"uploadType": "resumable", "part": "snippet,status"},
                  json={"snippet": {"title": judul, "description": uraian, "categoryId": "22"},
                        "status": {"privacyStatus": privasi, "selfDeclaredMadeForKids": False}},
                  headers={**kepala, "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(isi))})
    _hasil(r)
    sesi = r.headers.get("Location")
    if not sesi:
        raise YouTubeGagal("Google tidak memberi alamat unggah.")
    revisi.tulis_atomik(kirim, {"sidik": sidik, "status": "mengirim"})
    try:
        jawab = _kirim_video(http, sesi, isi, kepala, t.id)
    except HasilTakPasti:
        raise
    except YouTubeGagal:
        revisi.tulis_atomik(kirim, {"sidik": sidik, "status": "error"})
        raise
    video_id = str(jawab["id"])
    # privasi menurut Google, bukan yang diminta: proyek API yang belum diaudit bisa tetap dikunci privat
    jadi = (jawab.get("status") or {}).get("privacyStatus") or privasi
    revisi.tulis_atomik(_berkas(root, t.id), {"video_id": video_id, "sidik": sidik, "privasi": jadi,
                                              "diunggah": datetime.now().isoformat(timespec="seconds"),
                                              "cuplikan": []})
    kirim.unlink(missing_ok=True)
    return {"id": t.id, "video_id": video_id, "judul": judul, "alamat": f"https://youtu.be/{video_id}", "privasi": jadi,
            "diminta": privasi, "sampul": pasang_sampul(t.id, root, http=http, kepala=kepala, tunggu=tunggu)}


def _kirim_video(http: httpx.Client, sesi: str, isi: bytes, kepala: dict, task_id: str) -> dict:
    """Kirim isi video. Bila jawabannya hilang, tanyakan ke sesi unggahnya: sudah utuh, belum lengkap, atau tidak diketahui."""
    terputus = False
    try:
        r = http.put(sesi, content=isi, headers={**kepala, "Content-Type": "video/mp4"})
        if r.status_code < 500:
            return _hasil(r)
    except httpx.HTTPError as e:
        terputus = isinstance(e, (httpx.ConnectError, httpx.ConnectTimeout, httpx.WriteError, httpx.WriteTimeout))   # isinya belum utuh
    try:
        r = http.put(sesi, headers={**kepala, "Content-Range": f"bytes */{len(isi)}"})
        if r.status_code in (200, 201):
            return _hasil(r)
        terputus = terputus or r.status_code == 308             # Google belum menerima semuanya, jadi videonya belum ada
    except httpx.HTTPError:
        pass
    if terputus:
        raise YouTubeGagal(f"Sambungan terputus sebelum video {task_id} utuh terkirim; aman dicoba lagi.")
    raise HasilTakPasti(f"Jawaban Google untuk {task_id} tidak diterima. Periksa YouTube Studio dulu; tidak diulang otomatis.")


def pasang_sampul(task_id: str, root: Path = ROOT, *, env: Mapping[str, str] | None = None, http: httpx.Client | None = None,
                  kepala: dict | None = None, tunggu: Callable[[float], None] = time.sleep) -> str:
    """Pasang sampul.jpg (frame hook) sebagai thumbnail video yang sudah terunggah. Upaya terbaik: kosong = terpasang,
    selain itu alasannya; unggahannya sendiri tidak ikut gagal."""
    video_id = _baca(root, task_id).get("video_id")
    sampul = sampul_mod.berkas(task_id, root)
    if not video_id or not sampul.is_file():
        return "video belum terunggah" if not video_id else "sampul.jpg tidak ada"
    try:
        http = http or httpx.Client(timeout=60)
        kepala = kepala or _sesi(http, env or {}, root)
        for _ in range(CEK_PROSES):             # sampul yang dipasang sebelum Shorts selesai diproses bisa diabaikan
            isi = _hasil(http.get(f"{API}/videos", params={"part": "processingDetails", "id": video_id}, headers=kepala)).get("items")
            if ((isi or [{}])[0].get("processingDetails") or {}).get("processingStatus") != "processing":
                break
            tunggu(JEDA_PROSES)
        _hasil(http.post(API_SAMPUL, params={"videoId": video_id, "uploadType": "media"}, content=sampul.read_bytes(),
                         headers={**kepala, "Content-Type": "image/jpeg"}))
    except (YouTubeGagal, httpx.HTTPError, OSError) as e:
        return str(e)[:300]
    return ""


def otomatis(root: Path = ROOT, *, env: Mapping[str, str], kini: float | None = None, board: Board | None = None,
             jalankan: Callable[..., None] | None = None) -> tuple[str, str] | None:
    """Unggah SATU video yang jam tayangnya tiba atau terlewat paling lama sehari, di proses terpisah. Dipanggil penjaga Panggung.

    None bila belum login, kanalnya belum terdaftar, atau dimatikan (`YOUTUBE_OTOMATIS=0`). Konten bersound tren tetap diunggah."""
    if ((env.get("YOUTUBE_OTOMATIS") or "1").strip() == "0" or not gatotkaca.akun_terdaftar(root, "youtube")
            or gatotkaca.jalur(root, "youtube") != "langsung"
            or not all((env.get(n) or "").strip() for n in ("YOUTUBE_REFRESH_TOKEN", "YOUTUBE_CHANNEL_ID"))):
        return None

    def perlu(t) -> list:
        if t.format.value not in FORMAT_VIDEO or _baca(root, t.id).get("video_id"):
            return []
        if (kiriman.baca(root, t.id, "youtube_kirim").get("status") == "mengirim"
                or kiriman.baca(root, t.id, "youtube_buffer").get("status") not in (None, "error")):
            return []
        return [("youtube", ("youtube-unggah", t.id, "--ya"))]

    return kiriman.jadwalkan(root, "youtube", perlu, kini=kini, board=board, jalankan=jalankan, sound_tren=True)


# ---------------------------------------------------------------- insights
def _video(http: httpx.Client, kepala: dict, video_id: str, env: Mapping[str, str]) -> dict:
    isi = _hasil(http.get(f"{API}/videos", params={"part": "snippet,status,statistics", "id": video_id}, headers=kepala)).get("items") or []
    if not isi or isi[0]["snippet"].get("channelId") != env.get("YOUTUBE_CHANNEL_ID", "").strip():
        raise YouTubeGagal(f"Video {video_id} tidak ada di kanal Anda.")
    return isi[0]


def tautkan(task_id: str, video_id: str, root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None) -> None:
    """Tautkan video yang diunggah manual lewat YouTube Studio ke ID konten."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", video_id):
        raise YouTubeGagal("ID video tidak sah (bagian sesudah youtu.be/ atau /shorts/).")
    http = http or httpx.Client(timeout=30)
    _video(http, _sesi(http, env, root), video_id, env)
    revisi.tulis_atomik(_berkas(root, task_id), {"video_id": video_id, "manual": True, "cuplikan": []})


def tertaut(root: Path = ROOT) -> list[str]:
    return sorted(p.parent.name for p in (root / "data" / "tasks").glob("*/youtube.json"))


def insights(task_id: str, root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None,
             hari_ini: date | None = None) -> dict:
    """Statistik satu video (hanya membaca), ditambahkan ke data/tasks/<ID>/youtube.json."""
    catatan = _baca(root, task_id)
    video_id = catatan.get("video_id")
    if not video_id:
        raise YouTubeGagal(f"{task_id} belum punya video YouTube.")
    http = http or httpx.Client(timeout=30)
    kepala = _sesi(http, env, root)
    v = _video(http, kepala, video_id, env)
    s = v.get("statistics") or {}
    angka = lambda n: int(s[n]) if n in s else None
    c = {"diambil": datetime.now().isoformat(timespec="seconds"), "privasi": (v.get("status") or {}).get("privacyStatus"),
         "views": angka("viewCount"), "likes": angka("likeCount"), "comments": angka("commentCount")}
    a = _hasil(http.get(API_ANALITIK, headers=kepala, params={
        "ids": "channel==MINE", "startDate": "2020-01-01", "endDate": (hari_ini or date.today()).isoformat(),
        "metrics": METRIK_ANALITIK, "filters": f"video=={video_id}"}))
    if a.get("rows"):
        c.update(zip((k["name"] for k in a.get("columnHeaders", [])), a["rows"][0]))
    revisi.tulis_atomik(_berkas(root, task_id), {**catatan, "cuplikan": (catatan.get("cuplikan", []) + [c])[-MAKS_CUPLIKAN:]})
    try:
        minggu = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").get(task_id).minggu
    except BoardError:
        minggu = ""
    # bacaan Sadewa sendiri (belum ada "tokoh" YouTube di log kejadian), supaya tampil di aktivitasnya
    events.emit("Analis", "Analis", f"{task_id} insights YouTube dibaca", task_id, minggu, path=events.events_path(root))
    return c


def tulis_ringkasan(root: Path = ROOT) -> Path:
    sel = lambda v: "-" if v is None else str(v)
    baris = ["| ID | Video | Privasi | Tayangan | Suka | Komentar | % ditonton |", "|---|---|---|---|---|---|---|"]
    for tid in tertaut(root):
        d = _baca(root, tid)
        if not d.get("cuplikan"):
            continue
        c = d["cuplikan"][-1]
        baris.append(f"| {tid} | {d['video_id']} | {sel(c.get('privasi'))} | {sel(c.get('views'))} | {sel(c.get('likes'))} | "
                     f"{sel(c.get('comments'))} | {sel(c.get('averageViewPercentage'))} |")
    p = root / "data" / "insights" / "ringkasan_youtube.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join([f"# Insights YouTube ({datetime.now():%Y-%m-%d %H:%M})", "",
                            "Sumber: kanal tes, BUKAN kanal produksi. Video privat tidak punya penonton, jadi angkanya bukan ukuran "
                            "mutu konten. Jangan menyimpulkan tren dari sini. '-' berarti data belum tersedia.", "",
                            *baris, ""]), encoding="utf-8")
    return p
