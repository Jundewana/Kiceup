"""Gatotkaca: mengantar konten yang SUDAH DISETUJUI (status Terjadwal) ke akun Instagram tes lewat API resmi Meta.

Aman secara rancangan:
- hanya IG_TARGET=test (IG_TEST_USER_ID, IG_TEST_ACCESS_TOKEN); production ditolak di prototipe;
- sebelum memposting, nama akun dibaca dari Meta dan ditolak bila bukan akun_unggah di config/akun.yaml;
- video dikirim langsung ke server unggah Meta; gambar dibuka lewat tunnel sementara beralamat acak, lalu ditutup;
- token tidak pernah ditulis ke berkas, papan, atau pesan galat; `--dry-run` tidak menyentuh jaringan.

Alur Meta (dokumentasi Content Publishing): buat container (POST /<IG_ID>/media) → tunggu FINISHED → POST /<IG_ID>/media_publish.
Foto diambil Meta dari alamat internet publik, jadi gambar disajikan lewat Penyaji + Cloudflared. Token IGAA (graph.instagram.com) juga
memakai jalan itu untuk video, karena kiriman langsung hanya ada di graph.facebook.com.
"""

from __future__ import annotations

import json
import os
import queue
import re
import secrets
import shutil
import struct
import subprocess
import tempfile
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Mapping

import httpx
import yaml

from dalang import audio_tren, musik_latar, revisi
from dalang import gambar as gambar_mod
from dalang import sampul as sampul_mod
from dalang.board import Board
from dalang.schemas import Format, Status

ROOT = Path(__file__).resolve().parent.parent
VERSI_BAWAAN = "v27.0"                       # contoh yang dipakai dokumentasi Meta; ganti lewat IG_GRAPH_VERSION
HOST_BERKAS = "rupload.facebook.com"         # tujuan kiriman video langsung; hanya untuk HOST_BAWAAN
HOST_BAWAAN = "graph.facebook.com"           # token Halaman Facebook; token "Instagram Login" memakai graph.instagram.com
BATAS_CAPTION, BATAS_HASHTAG = 2200, 30
SAMPUL_MS = "1600"                           # frame hook untuk sampul Reels (rentang yang sama dengan dalang/sampul.py)
POLA_ALAMAT = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
FORMAT_REELS = {Format.reels_broll.value, Format.reels_bicara.value, Format.before_after.value}
SEMUA_SOF = set(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}


class UnggahGagal(Exception):
    pass


# ---------------------------------------------------------------- konfigurasi
@dataclass(frozen=True)
class Konfigurasi:
    target: str
    user_id: str
    token: str
    host: str = HOST_BAWAAN
    versi: str = VERSI_BAWAAN


def konfigurasi(env: Mapping[str, str]) -> Konfigurasi:
    """Akun tes saja. Pesan galat menyebut NAMA variabel yang kurang, tidak pernah nilainya."""
    target = (env.get("IG_TARGET") or "test").strip().lower()
    if target == "production":
        raise UnggahGagal("IG_TARGET=production belum diizinkan di prototipe: unggah hanya ke akun tes (IG_TARGET=test).")
    if target != "test":
        raise UnggahGagal("IG_TARGET harus test (production belum diizinkan di prototipe).")
    nilai = {n: (env.get(n) or env.get(lain) or "").strip()             # nama tanpa TEST juga diterima; akunnya tetap diperiksa
             for n, lain in (("IG_TEST_USER_ID", "IG_USER_ID"), ("IG_TEST_ACCESS_TOKEN", "IG_ACCESS_TOKEN"))}
    kurang = [n for n, v in nilai.items() if not v]
    if kurang:
        raise UnggahGagal(f"Isi dulu di .env: {', '.join(kurang)}.")
    return Konfigurasi(target, nilai["IG_TEST_USER_ID"], nilai["IG_TEST_ACCESS_TOKEN"],
                       (env.get("IG_GRAPH_HOST") or HOST_BAWAAN).strip(), (env.get("IG_GRAPH_VERSION") or VERSI_BAWAAN).strip())


# ---------------------------------------------------------------- bahan unggahan
@dataclass(frozen=True)
class Media:
    jenis: str                # reels | story | foto | carousel
    berkas: list[Path]
    sampul: Path | None = None        # Reels: sampul dari sistem identitas, dikirim sebagai cover_url


def syarat(t) -> None:
    if t.status != Status.terjadwal:
        raise UnggahGagal(f"{t.id} berstatus {t.status.value}; hanya konten Terjadwal (sudah Anda setujui) yang diunggah.")
    if t.ig_media_id:
        raise UnggahGagal(f"{t.id} sudah diunggah (ig_media_id {t.ig_media_id}).")


def kumpulkan(t, root: Path) -> Media:
    f = t.format.value
    if f in FORMAT_REELS or f == Format.story.value:
        video = root / "racik" / "output" / t.id / "reel.mp4"
        if not video.is_file():
            raise UnggahGagal(f"Video {t.id} belum ada: {video}")
        if f == Format.story.value:
            return Media("story", [video])
        sampul = sampul_mod.berkas(t.id, root)
        return Media("reels", [video], sampul if sampul.is_file() else None)
    foto = gambar_mod.hasil(t.id, root)
    if not foto:
        raise UnggahGagal(f"Gambar {t.id} belum ada di racik/output/{t.id}/.")
    if f == Format.carousel.value:
        if not 2 <= len(foto) <= gambar_mod.MAKS_HALAMAN:
            raise UnggahGagal(f"Carousel butuh 2 sampai {gambar_mod.MAKS_HALAMAN} gambar (ada {len(foto)}).")
        return Media("carousel", foto)
    return Media("foto", foto[:1])


def teks_caption(t, root: Path) -> str:
    try:
        d = json.loads((root / "data" / "tasks" / t.id / "caption.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise UnggahGagal(f"caption.json {t.id} tidak ada atau rusak.") from None
    isi = str(d.get("caption") or "").strip()
    tagar = [str(h) for h in d.get("hashtags") or []]
    if not isi:
        raise UnggahGagal(f"caption {t.id} kosong.")
    if len(tagar) > BATAS_HASHTAG:
        raise UnggahGagal(f"{len(tagar)} hashtag; batas Instagram {BATAS_HASHTAG}.")
    kredit = musik_latar.kredit(t.id, root)                    # lagu CC BY: kreditnya wajib ikut tayang, paling bawah
    teks = "\n\n".join(x for x in (isi, " ".join(tagar), kredit) if x)
    if len(teks) > BATAS_CAPTION:
        raise UnggahGagal(f"caption {len(teks)} huruf; batas Instagram {BATAS_CAPTION}.")
    return teks


# ---------------------------------------------------------------- syarat berkas dari Meta
def ukuran_jpeg(data: bytes) -> tuple[int, int] | None:
    """(lebar, tinggi) dari penanda SOF; None bila bukan JPEG."""
    if data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 <= len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        m = data[i + 1]
        if m == 0xFF:
            i += 1
        elif m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
            i += 2
        elif m in SEMUA_SOF:
            tinggi, lebar = struct.unpack(">HH", data[i + 5:i + 9])
            return lebar, tinggi
        else:
            i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    return None


def _ffprobe(path: Path) -> dict:
    """Ciri video yang diperiksa Meta. {} bila ffprobe tidak ada."""
    exe = shutil.which("ffprobe")
    if not exe:
        raise UnggahGagal("ffprobe tidak ditemukan; pasang ffmpeg.")
    r = subprocess.run([exe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60)
    try:
        d = json.loads(r.stdout)
    except ValueError:
        raise UnggahGagal(f"{path.name} tidak terbaca sebagai video.") from None
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    if v is None:
        raise UnggahGagal(f"{path.name} tidak berisi video yang bisa dibaca.")
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), {})
    pembilang, _, penyebut = str(v.get("r_frame_rate", "0/1")).partition("/")
    fps = float(pembilang) / float(penyebut or 1) if float(penyebut or 1) else 0.0
    return {"codec": v.get("codec_name"), "audio": a.get("codec_name"), "hz": int(a.get("sample_rate") or 0), "lebar": int(v.get("width", 0)), "tinggi": int(v.get("height", 0)),
            "fps": fps, "detik": float(d.get("format", {}).get("duration", 0)), "mb": float(d.get("format", {}).get("size", 0)) / 1e6}


def periksa_media(m: Media, probe: Callable[[Path], dict] | None = None) -> None:
    """Tolak sebelum mengirim apa pun bila berkas tidak memenuhi syarat Meta (Content Publishing)."""
    if m.jenis in ("reels", "story"):
        v = (probe or _ffprobe)(m.berkas[0])
        maks_detik, maks_mb = (900, 300) if m.jenis == "reels" else (60, 100)
        if v["codec"] not in ("h264", "hevc"):
            raise UnggahGagal(f"kodek video {v['codec']} tidak didukung; harus H.264 atau HEVC.")
        if v.get("audio") and v["audio"] != "aac":
            raise UnggahGagal(f"kodek audio {v['audio']} tidak didukung; harus AAC.")
        if not 3 <= v["detik"] <= maks_detik:
            raise UnggahGagal(f"durasi {v['detik']:.0f} dtk di luar 3 sampai {maks_detik} dtk.")
        if not 23 <= v["fps"] <= 60:
            raise UnggahGagal(f"fps {v['fps']:.0f} di luar 23 sampai 60.")
        if v["mb"] > maks_mb:
            raise UnggahGagal(f"ukuran {v['mb']:.0f} MB melebihi {maks_mb} MB.")
        if v["lebar"] > 1920:
            raise UnggahGagal(f"lebar {v['lebar']} px melebihi 1920 px.")
        return
    for p in m.berkas:
        isi = p.read_bytes()
        ukuran = ukuran_jpeg(isi)
        if ukuran is None:
            raise UnggahGagal(f"{p.name} bukan JPEG; Meta hanya menerima JPEG.")
        if len(isi) > 8 * 1024 * 1024:
            raise UnggahGagal(f"{p.name} lebih dari 8 MB.")
        lebar, tinggi = ukuran
        if not 320 <= lebar <= 1440:
            raise UnggahGagal(f"{p.name}: lebar {lebar} px di luar 320 sampai 1440 px.")
        if not 0.8 <= lebar / tinggi <= 1.91:
            raise UnggahGagal(f"{p.name}: rasio {lebar}:{tinggi} di luar 4:5 sampai 1,91:1.")


# ---------------------------------------------------------------- menyajikan berkas ke Meta
class Penyaji:
    """Server HTTP lokal sementara: hanya berkas yang didaftarkan, di alamat /<token acak>/<nama acak>."""

    def __init__(self) -> None:
        self.token = secrets.token_urlsafe(16)
        self._berkas: dict[str, Path] = {}
        self._dir: tempfile.TemporaryDirectory | None = None
        self._server: ThreadingHTTPServer | None = None
        self.port = 0

    def tambah(self, src: Path, remux: Callable[[Path, Path], None] | None = None) -> str:
        nama = secrets.token_hex(8) + src.suffix.lower()
        dst = Path(self._dir.name) / nama
        (remux if remux and src.suffix.lower() == ".mp4" else shutil.copyfile)(src, dst)
        self._berkas[nama] = dst
        return nama

    def __enter__(self) -> "Penyaji":
        self._dir = tempfile.TemporaryDirectory(prefix="gatotkaca_")
        penyaji = self

        class Penangan(BaseHTTPRequestHandler):
            def _kirim(self, badan: bool) -> None:
                bagian = self.path.split("?", 1)[0].split("/")
                ada = penyaji._berkas.get(bagian[2]) if len(bagian) == 3 and bagian[1] == penyaji.token else None
                if ada is None:
                    self.send_error(404)
                    return
                data = ada.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "video/mp4" if ada.suffix == ".mp4" else "image/jpeg")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if badan:
                    self.wfile.write(data)

            def do_GET(self) -> None:
                self._kirim(True)

            def do_HEAD(self) -> None:
                self._kirim(False)

            def log_message(self, *a) -> None:
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Penangan)
        self.port = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *a) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()
        if self._dir:
            self._dir.cleanup()


def cari_url(baris: str) -> str | None:
    m = POLA_ALAMAT.search(baris)
    return m.group(0) if m else None


def tunnel_terdaftar(baris: str) -> bool:
    """cloudflared mencetak ini saat sambungan ke jaringan Cloudflare sudah terdaftar, yaitu alamatnya sudah bisa dijangkau dari luar."""
    return "Registered tunnel connection" in baris


class Cloudflared:
    """Tunnel cepat Cloudflare (gratis, tanpa akun): alamat publik acak ke server lokal, hanya selama konteks ini."""

    def __init__(self, port: int, tunggu: float = 45.0) -> None:
        self.port, self.tunggu, self.proses = port, tunggu, None

    def __enter__(self) -> str:
        exe = shutil.which("cloudflared")
        if not exe:
            raise UnggahGagal("cloudflared belum terpasang. Pasang: winget install --id Cloudflare.cloudflared, lalu buka terminal baru.")
        self.proses = subprocess.Popen([exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{self.port}"], stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        baris: queue.Queue = queue.Queue()
        threading.Thread(target=lambda: [baris.put(x) for x in self.proses.stdout], daemon=True).start()
        batas, url = time.time() + self.tunggu, None
        while time.time() < batas:
            try:
                b = baris.get(timeout=1)
            except queue.Empty:
                if self.proses.poll() is not None:
                    break
                continue
            url = url or cari_url(b)
            if url and tunnel_terdaftar(b):          # DNS komputer ini tidak dipakai sebagai tanda siap: Meta memakai DNS-nya sendiri
                return url
        self.__exit__()
        raise UnggahGagal("Tunnel cloudflared tidak kunjung siap (alamat publik atau sambungannya tidak muncul).")

    def __exit__(self, *a) -> None:
        if self.proses and self.proses.poll() is None:
            self.proses.terminate()
            try:
                self.proses.wait(5)
            except subprocess.TimeoutExpired:
                self.proses.kill()


MAKS_HZ = 48000                     # batas frekuensi suara video di Instagram


def _remux(src: Path, dst: Path) -> None:
    """Salin video dengan moov di depan (syarat Meta). Batas suara Meta 48 kHz; di atas itu hanya suaranya diubah."""
    exe = shutil.which("ffmpeg")
    if not exe:
        raise UnggahGagal("ffmpeg tidak ditemukan.")
    suara = ["-c:a", "aac", "-b:a", "192k", "-ar", str(MAKS_HZ)] if _ffprobe(src)["hz"] > MAKS_HZ else ["-c:a", "copy"]
    r = subprocess.run([exe, "-v", "error", "-y", "-i", str(src), "-c:v", "copy", *suara, "-movflags", "+faststart", str(dst)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if r.returncode:
        raise UnggahGagal(f"ffmpeg gagal menyiapkan video: {r.stderr.strip()[-200:]}")


# ---------------------------------------------------------------- Meta Graph API
class Graph:
    def __init__(self, http: httpx.Client, k: Konfigurasi) -> None:
        self.http, self.k = http, k

    def _url(self, jalur: str) -> str:
        return f"https://{self.k.host}/{self.k.versi}/{jalur}"

    def get(self, jalur: str, **params: str) -> dict:
        return self._hasil(self.http.get(self._url(jalur), params={**params, "access_token": self.k.token}))

    def post(self, jalur: str, **data: str) -> dict:
        return self._hasil(self.http.post(self._url(jalur), data={**data, "access_token": self.k.token}))

    def _hasil(self, r: httpx.Response) -> dict:
        try:
            j = r.json()
        except ValueError:
            j = {}
        if r.status_code >= 400 or "error" in j:
            e = j.get("error") or {}
            raise UnggahGagal(f"Meta menolak ({r.status_code}): {str(e.get('message') or 'tanpa keterangan')[:300]} "
                              f"(kode {e.get('code')}/{e.get('error_subcode')})")
        return j


def _kirim_langsung(g: Graph, k: Konfigurasi, video: Path, **isi: str) -> str:
    """Container video yang berkasnya dikirim langsung ke server unggah Meta, tanpa tunnel. Belum terbit. → ID container."""
    j = g.post(f"{k.user_id}/media", upload_type="resumable", **isi)
    alamat, c = httpx.URL(str(j.get("uri") or "")), str(j.get("id") or "")
    if alamat.scheme != "https" or alamat.host != HOST_BERKAS or not c:      # token hanya boleh pergi ke server unggah Meta
        raise UnggahGagal("Meta tidak memberi alamat unggah yang sah.")
    with video.open("rb") as f:
        r = g.http.post(alamat, content=f, timeout=600, headers={"Authorization": f"OAuth {k.token}", "offset": "0",
                                                                 "file_size": str(video.stat().st_size), "Content-Type": "application/octet-stream"})
    if g._hasil(r).get("success") is False:
        raise UnggahGagal("Meta tidak menerima kiriman videonya.")
    return c


def _tunggu_selesai(g: Graph, container: str, tidur: Callable[[float], None], percobaan: int = 15, jeda: float = 20) -> None:
    for _ in range(percobaan):
        s = g.get(container, fields="status_code,status")
        kode = s.get("status_code")
        if kode == "FINISHED":
            return
        if kode in ("ERROR", "EXPIRED"):
            raise UnggahGagal(f"Meta memberi status {kode} untuk container {container}: {s.get('status', '')}".strip())
        tidur(jeda)
    raise UnggahGagal(f"Meta belum selesai memproses container {container} setelah {percobaan * jeda / 60:.0f} menit; tidak diterbitkan.")


JALUR = ("buffer", "langsung")
AKUN_SAYA = "akun_saya.yaml"          # pendaftaran milik pengguna komputer ini; tidak ikut git, menimpa config/akun.yaml


def _pendaftaran(root: Path, bagian: str, platform: str) -> str:
    """Nilai satu platform di `bagian` (akun_unggah | jalur_unggah). Berkas yang rusak = tidak ada yang terdaftar."""
    nilai = ""
    for nama in ("akun.yaml", AKUN_SAYA):
        p = root / "config" / nama
        try:
            isi = (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get(bagian) or {}
            if not isinstance(isi, dict):
                return ""
            if platform in isi:
                nilai = str(isi[platform] or "").strip()
        except FileNotFoundError:
            continue
        except (OSError, UnicodeDecodeError, yaml.YAMLError, AttributeError, TypeError):
            return ""
    return nilai


def akun_terdaftar(root: Path, platform: str) -> str:
    """Handle yang didaftarkan di `akun_unggah` (config/akun_saya.yaml, lalu config/akun.yaml); kosong = tidak ada yang boleh dipakai."""
    return _pendaftaran(root, "akun_unggah", platform).lstrip("@").lower()


def jalur(root: Path, platform: str) -> str:
    """Lewat mana platform ini diunggahi: `buffer` (bawaan) atau `langsung` (API resmi platformnya). Satu platform satu jalur."""
    nilai = _pendaftaran(root, "jalur_unggah", platform).lower()
    return nilai if nilai in JALUR else "buffer"


def tolak_jalur(root: Path, platform: str) -> str:
    """Alasan jalur langsung tidak boleh dipakai (kosong = boleh); mencegah satu konten terbit dua kali lewat dua jalur."""
    return "" if jalur(root, platform) == "langsung" else (
        f"{platform} diatur lewat Buffer. Untuk mengunggah langsung, pilih jalur Ahli di halaman Mulai.")


def tolak_akun_lain(handle: str, root: Path, platform: str) -> str:
    """Alasan menolak akun yang dipegang token (kosong = boleh). Gagal tertutup: token yang tersalin dari proyek lain tidak
    pernah bisa dipakai mengunggah atau membaca, karena hanya handle yang terdaftar yang diterima."""
    boleh = akun_terdaftar(root, platform)
    if not boleh:
        return f"Akun {platform} belum didaftarkan; pilih akunnya di halaman Mulai (akun_unggah di config/{AKUN_SAYA})."
    if handle.strip().lstrip("@").lower() != boleh:
        return f"@{handle.lstrip('@') or '?'} bukan akun terdaftar (@{boleh}); dibatalkan."
    return ""


def akun_tes(g: Graph, root: Path) -> str:
    """Nama akun yang dipegang token, dibaca dari Meta. Ditolak bila bukan akun yang terdaftar di config/akun.yaml."""
    username = str(g.get(g.k.user_id, fields="username").get("username") or "")
    if not username:
        raise UnggahGagal("Nama akun tidak terbaca dari Meta; dibatalkan.")
    if alasan := tolak_akun_lain(username, root, "instagram"):
        raise UnggahGagal(alasan)
    return username


IZIN_DIBUTUHKAN = {"instagram_basic": "membaca akun dan media", "instagram_content_publish": "mengunggah",
                   "instagram_manage_insights": "membaca Insights"}


def izin_token(env: Mapping[str, str], http: httpx.Client | None = None) -> dict[str, str] | None:
    """{izin: granted|declined|expired} dari Meta, atau None bila tidak bisa diperiksa (mis. token Halaman tidak punya /me/permissions)."""
    g = Graph(http or httpx.Client(timeout=30), konfigurasi(env))
    try:
        return {p["permission"]: p["status"] for p in g.get("me/permissions").get("data", [])}
    except UnggahGagal:
        return None


def izin_kurang(izin: Mapping[str, str]) -> dict[str, str]:
    """Izin yang dibutuhkan Dalang tetapi belum granted, beserta gunanya."""
    return {p: guna for p, guna in IZIN_DIBUTUHKAN.items() if izin.get(p) != "granted"}


def cek_akun(root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None) -> str:
    """Pemeriksaan baca-saja: nama akun tes yang tersambung. Tidak menulis apa pun ke Instagram."""
    k = konfigurasi(env)
    return akun_tes(Graph(http or httpx.Client(timeout=30), k), root)


def keadaan(env: Mapping[str, str], http: httpx.Client, root: Path = ROOT) -> dict:
    """Status Instagram untuk Panggung (hanya membaca). `siap` = tersambung, terdaftar, izinnya cukup, dan tunnel terpasang bila videonya membutuhkannya."""
    d = {"tersambung": False, "akun": [], "siap": False, "masalah": ""}
    try:
        g = Graph(http, konfigurasi(env))
        nama = str(g.get(g.k.user_id, fields="username").get("username") or "")
        izin = izin_token(env, http)
    except httpx.HTTPError as e:
        raise UnggahGagal(f"Meta tidak bisa dihubungi ({type(e).__name__}).") from None
    except UnggahGagal as e:
        return {**d, "masalah": str(e)}
    if not nama:
        return {**d, "masalah": "Nama akun tidak terbaca dari Meta."}
    kurang = izin_kurang(izin) if izin is not None else {}
    masalah = (tolak_akun_lain(nama, root, "instagram")
               or ("Token belum punya izin instagram_content_publish." if "instagram_content_publish" in kurang else "")
               or ("" if g.k.host == HOST_BAWAAN or shutil.which("cloudflared") else "cloudflared belum terpasang; tanpa itu Meta tidak bisa mengambil videonya."))
    return {"tersambung": True, "akun": [{"nama": f"@{nama}", "url": f"https://www.instagram.com/{nama}/"}], "siap": not masalah, "masalah": masalah}


# ---------------------------------------------------------------- jadwal otomatis
JENDELA_JAM = 24                    # jadwal yang terlewat sejauh ini masih diunggah; lebih lama dari itu dibiarkan
MAKS_COBA, SELANG_COBA = 3, 30 * 60
UMUR_KUNCI = 30 * 60                # kunci unggah yang lebih tua dari ini dianggap sisa proses yang mati


def _kunci(root: Path, task_id: str) -> Path:
    return root / "data" / "logs" / f"unggah-{task_id}.lock"


def _sedang_mengunggah(root: Path, kini: float) -> bool:
    return any(kini - p.stat().st_mtime < UMUR_KUNCI for p in (root / "data" / "logs").glob("unggah-*.lock"))


@contextmanager
def _satu_saja(root: Path, task_id: str):
    """Satu unggahan per konten pada satu waktu (tombol, terminal, dan jadwal otomatis bisa bertabrakan)."""
    p = _kunci(root, task_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and time.time() - p.stat().st_mtime >= UMUR_KUNCI:
        p.unlink(missing_ok=True)
    try:
        os.close(os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        raise UnggahGagal(f"{task_id} sedang diunggah proses lain.") from None
    try:
        yield
    finally:
        p.unlink(missing_ok=True)


def _baca_json(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def jatuh_tempo(root: Path, board: Board, kini: float) -> list:
    """Konten Terjadwal yang jamnya sudah lewat paling lama JENDELA_JAM dan aman dicoba lagi, yang paling lama lebih dulu."""
    catatan = _baca_json(root / "data" / "logs" / "unggah_otomatis.json")
    hasil = []
    for t in board.list():
        if t.status != Status.terjadwal or t.ig_media_id:
            continue
        if audio_tren.dipakai(t.id, root):
            continue                                  # admin mengunggah sendiri supaya bisa memasang sound tren
        try:
            jadwal = datetime.fromisoformat(f"{t.tanggal_tayang}T{t.jam_tayang}").timestamp()
        except ValueError:
            continue
        if not 0 <= kini - jadwal <= JENDELA_JAM * 3600:
            continue
        c = catatan.get(t.id) or {}
        if c.get("jadwal") == jadwal and (c.get("percobaan", 0) >= MAKS_COBA or kini - c.get("terakhir", 0) < SELANG_COBA):
            continue
        if _baca_json(root / "data" / "tasks" / t.id / "instagram_buffer.json").get("status") not in (None, "error"):
            continue                                  # sudah dikirim lewat Buffer sebelum jalurnya diganti
        s = _baca_json(root / "data" / "tasks" / t.id / "unggah.json")
        if s.get("menerbitkan") and not s.get("media_id"):
            continue                                  # perintah terbit sudah terkirim, hasilnya tak diketahui: jangan diulang sendiri
        hasil.append((jadwal, t))
    return [t for _, t in sorted(hasil, key=lambda x: (x[0], x[1].id))]


def otomatis(root: Path = ROOT, *, env: Mapping[str, str], kini: float | None = None,
             jalankan: Callable[..., None] | None = None, board: Board | None = None) -> str | None:
    """Unggah SATU konten yang jamnya sudah tiba, di proses terpisah; mengembalikan ID-nya atau None.

    Dipanggil penjaga Panggung. Persetujuan admin (status Terjadwal) adalah izinnya. `GATOTKACA_OTOMATIS=0` mematikannya."""
    if (env.get("GATOTKACA_OTOMATIS") or "1").strip() == "0" or jalur(root, "instagram") != "langsung":
        return None
    try:
        konfigurasi(env)                              # hanya akun tes, dengan kredensial lengkap
    except UnggahGagal:
        return None
    kini = kini or time.time()
    if _sedang_mengunggah(root, kini):
        return None
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    antre = jatuh_tempo(root, board, kini)
    if not antre:
        return None
    t = antre[0]
    berkas = root / "data" / "logs" / "unggah_otomatis.json"
    catatan = _baca_json(berkas)
    jadwal = datetime.fromisoformat(f"{t.tanggal_tayang}T{t.jam_tayang}").timestamp()
    lama = catatan.get(t.id) or {}
    coba = lama.get("percobaan", 0) if lama.get("jadwal") == jadwal else 0    # jadwal diubah = dihitung dari awal
    catatan[t.id] = {"jadwal": jadwal, "percobaan": coba + 1, "terakhir": kini}
    berkas.parent.mkdir(parents=True, exist_ok=True)
    revisi.tulis_atomik(berkas, catatan)
    (jalankan or revisi.jalankan_terpisah)(root, root / "data" / "logs" / "unggah.log", "unggah", t.id, "--ya")
    return t.id


# ---------------------------------------------------------------- unggah
def unggah(t, root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None,
           tunnel: Callable[[int], object] | None = None, remux: Callable[[Path, Path], None] | None = None,
           probe: Callable[[Path], dict] | None = None, tidur: Callable[[float], None] = time.sleep, dry_run: bool = False,
           konfirmasi: Callable[[str], bool] | None = None, board: Board | None = None, log: Callable[[str], None] = lambda s: None) -> dict:
    """Unggah satu konten Terjadwal ke akun tes. Mengembalikan {media_id, username, permalink} (dry-run: rencananya saja)."""
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    syarat(t)
    if alasan := tolak_jalur(root, "instagram"):
        raise UnggahGagal(alasan)
    if _baca_json(root / "data" / "tasks" / t.id / "instagram_buffer.json").get("status") not in (None, "error"):
        raise UnggahGagal(f"{t.id} sudah dikirim ke Instagram lewat Buffer.")
    m = kumpulkan(t, root)
    periksa_media(m, probe)
    teks = "" if m.jenis == "story" else teks_caption(t, root)

    if dry_run:
        try:
            konfigurasi(env)
            kredensial = "lengkap"
        except UnggahGagal as e:
            kredensial = str(e)
        return {"id": t.id, "jenis": m.jenis, "berkas": [p.name for p in m.berkas], "caption": teks, "kredensial": kredensial,
                **({"sampul": m.sampul.name} if m.sampul else {})}

    with _satu_saja(root, t.id):
        return _terbitkan(t, m, teks, root, board, env=env, http=http, tunnel=tunnel, remux=remux, tidur=tidur,
                          konfirmasi=konfirmasi, log=log)


def _terbitkan(t, m, teks: str, root: Path, board: Board, *, env, http, tunnel, remux, tidur, konfirmasi, log) -> dict:
    d = root / "data" / "tasks" / t.id
    state = _baca_json(d / "unggah.json")
    if state.get("media_id"):                                 # sudah terbit, hanya papan yang tertinggal
        log(f"{t.id} sudah terbit sebelumnya ({state['media_id']}); papan diperbarui tanpa memposting lagi.")
        return _catat(board, t, state["media_id"], state.get("user", "?"), state.get("permalink", ""))

    k = konfigurasi(env)
    g = Graph(http or httpx.Client(timeout=60), k)
    username = akun_tes(g, root)
    if konfirmasi and not konfirmasi(f"Unggah {t.id} ({m.jenis}) ke @{username}?"):
        raise UnggahGagal("Dibatalkan sebelum mengirim apa pun.")

    containers: list[str] = []

    def terbitkan(induk: str) -> str:
        containers.append(induk)
        _tunggu_selesai(g, induk, tidur)
        log("Container siap; menerbitkan.")
        d.mkdir(parents=True, exist_ok=True)
        revisi.tulis_atomik(d / "unggah.json", {"user": username, "menerbitkan": induk})
        return str(g.post(f"{k.user_id}/media_publish", creation_id=induk)["id"])

    if m.jenis in ("reels", "story") and k.host == HOST_BAWAAN:
        with tempfile.TemporaryDirectory(prefix="gatotkaca_") as tmp:
            video = Path(tmp) / "video.mp4"
            (remux or _remux)(m.berkas[0], video)
            log(f"Mengirim video langsung ke Meta untuk @{username}.")
            isi = ({"media_type": "STORIES"} if m.jenis == "story" else
                   {"media_type": "REELS", "caption": teks, "share_to_feed": "true", "thumb_offset": SAMPUL_MS})
            media_id = terbitkan(_kirim_langsung(g, k, video, **isi))
    else:
        with Penyaji() as p:
            nama = [p.tambah(f, remux or _remux) for f in m.berkas]
            nama_sampul = p.tambah(m.sampul, remux or _remux) if m.sampul else None
            with (tunnel or Cloudflared)(p.port) as dasar:
                url = [f"{dasar}/{p.token}/{n}" for n in nama]
                cover = {"cover_url": f"{dasar}/{p.token}/{nama_sampul}"} if nama_sampul else {}
                log(f"Berkas dibuka sementara lewat tunnel; membuat container di @{username}.")
                if m.jenis == "carousel":
                    for u in url:
                        c = g.post(f"{k.user_id}/media", image_url=u, is_carousel_item="true")["id"]
                        containers.append(c)
                        _tunggu_selesai(g, c, tidur)
                    induk = g.post(f"{k.user_id}/media", media_type="CAROUSEL", children=",".join(containers), caption=teks)["id"]
                elif m.jenis == "foto":
                    induk = g.post(f"{k.user_id}/media", image_url=url[0], caption=teks)["id"]
                elif m.jenis == "story":
                    induk = g.post(f"{k.user_id}/media", media_type="STORIES", video_url=url[0])["id"]
                else:
                    induk = g.post(f"{k.user_id}/media", media_type="REELS", video_url=url[0], caption=teks, share_to_feed="true", **cover)["id"]
                media_id = terbitkan(induk)

    state = {"user": username, "container": containers, "media_id": media_id}
    revisi.tulis_atomik(d / "unggah.json", state)             # sebelum papan: bila papan gagal, tidak diposting dua kali
    try:
        permalink = str(g.get(media_id, fields="permalink").get("permalink") or "")
    except UnggahGagal:
        permalink = ""
    return _catat(board, t, media_id, username, permalink)


def _catat(board: Board, t, media_id: str, username: str, permalink: str) -> dict:
    catatan = f"diunggah ke akun tes @{username}" + (f": {permalink}" if permalink else "")
    board.set_status(t.id, Status.tayang, note=catatan, actor="Gatotkaca", ig_media_id=media_id)
    return {"id": t.id, "media_id": media_id, "username": username, "permalink": permalink}
