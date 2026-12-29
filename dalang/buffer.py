"""Buffer: unggah konten yang sudah disetujui lewat API resmi Buffer (kunci BUFFER_API_KEY di .env). Jalur bawaan semua platform.

Aman secara rancangan:
- hanya kanal yang jenisnya cocok DAN namanya terdaftar di akun_unggah; kanal lain di akun Buffer yang sama (mis. X pribadi) tidak
  pernah dipilih;
- platform yang jalurnya `langsung` (gatotkaca.jalur) tidak pernah lewat sini, jadi satu konten tidak terbit dua kali;
- hanya konten Terjadwal, Tayang, atau Dievaluasi; berkas yang sama tidak dikirim dua kali;
- berkas dikirim langsung ke Buffer; tidak ada tunnel dan tidak ada tautan publik dari komputer ini;
- kunci tidak pernah masuk pesan galat atau berkas hasil; `dry_run` tidak menyentuh jaringan.

Catatan per konten: data/tasks/<ID>/<CATATAN[platform]>.json. Papan menjadi Tayang sesudah Buffer menyatakan terbit, kecuali Instagram
memakai jalur langsung (gatotkaca.py yang mengubahnya).

Buffer gratis: 1.000 permintaan per kanal per 30 hari. Karena itu status kanal jarang disegarkan dan pemeriksaan sesudah kirim dibatasi.
"""

from __future__ import annotations

import base64
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping

import httpx

from dalang import gambar, gatotkaca, kiriman, revisi, youtube
from dalang.board import Board, BoardError
from dalang.schemas import FORMAT_VIDEO_ANIMASI, Format, Status

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.buffer.com"
API_BERKAS = "https://uploads.buffer.com/uploads"
KUNCI, KUNCI_LAMA = "BUFFER_API_KEY", "TIKTOK_BUFFER"
PLATFORM = {"instagram": "Instagram", "tiktok": "TikTok", "facebook": "Facebook", "youtube": "YouTube"}
CATATAN = {"instagram": "instagram_buffer", "tiktok": "tiktok", "facebook": "facebook", "youtube": "youtube_buffer"}
BATAS_TEKS = {"instagram": 2200, "tiktok": 2200, "facebook": 5000, "youtube": 5000}
KATEGORI_YOUTUBE = "24"                  # Entertainment
MAKS_REEL_FB = 90
SEPOTONG = 64 * 1024 * 1024              # Buffer menerima paling besar 100 MB per permintaan
SAMPUL_MS = 1600                         # hook sudah terbaca (sama dengan WAKTU tengah di dalang/sampul.py)
JEDA_KIRIM = (8, 15, 30, 60, 120)        # menunggu platform menerima: paling banyak 6 pertanyaan
SEGAR, ULANG_GALAT = 6 * 3600, 3600      # status kanal; hemat permintaan (lihat atas)
JEDA_SUSUL, MAKS_SUSUL = 30 * 60, 24 * 3600

Q_AKUN = "query{account{organizations{id name}}}"
Q_KANAL = ("query($i:ChannelsInput!){channels(input:$i){id name displayName service type isDisconnected isLocked isQueuePaused externalLink}}")
Q_KIRIM = ("mutation($i:CreatePostInput!){createPost(input:$i){__typename ... on PostActionSuccess{post{id status}} "
           "... on MutationError{message}}}")
Q_POS = "query($i:PostInput!){post(input:$i){id status externalLink error{message}}}"


class BufferGagal(gatotkaca.UnggahGagal):
    pass


class HasilTakPasti(BufferGagal):
    """Permintaan terbit sudah dikirim, tetapi jawabannya tidak diterima: jangan diulang otomatis."""


def _kunci(env: Mapping[str, str]) -> str:
    return (env.get(KUNCI) or env.get(KUNCI_LAMA) or "").strip()


def ada_kunci(env: Mapping[str, str]) -> bool:
    return bool(_kunci(env))


def lewat_buffer(root: Path) -> dict[str, str]:
    """Platform yang jalurnya Buffer → namanya."""
    return {p: n for p, n in PLATFORM.items() if gatotkaca.jalur(root, p) == "buffer"}


def _kepala(env: Mapping[str, str]) -> dict[str, str]:
    if not ada_kunci(env):
        raise BufferGagal(f"Isi dulu {KUNCI} di .env (kunci API dari publish.buffer.com, menu Settings > API).")
    return {"Authorization": f"Bearer {_kunci(env)}"}


def _aman(teks: object, env: Mapping[str, str]) -> str:
    return str(teks).replace(_kunci(env) or "\0", "***")[:300]


def _tanya(http: httpx.Client, env: Mapping[str, str], q: str, isi: dict | None = None) -> dict:
    try:
        r = http.post(API, json={"query": q, "variables": isi or {}}, headers=_kepala(env))
    except httpx.HTTPError as e:
        raise BufferGagal(f"Buffer tidak bisa dihubungi ({type(e).__name__}).") from None
    try:
        j = r.json()
    except ValueError:
        j = {}
    galat = j.get("errors") or []
    if r.status_code >= 400 or galat:
        pesan = galat[0].get("message") if galat and isinstance(galat[0], dict) else "tanpa keterangan"
        raise BufferGagal(f"Buffer menolak ({r.status_code}): {_aman(pesan, env)}")
    return j.get("data") or {}


def kanal(env: Mapping[str, str], http: httpx.Client) -> list[dict]:
    """Semua kanal Instagram, TikTok, Facebook, dan YouTube di akun Buffer ini (hanya membaca)."""
    hasil = []
    for o in ((_tanya(http, env, Q_AKUN).get("account") or {}).get("organizations")) or []:
        for k in _tanya(http, env, Q_KANAL, {"i": {"organizationId": o["id"]}}).get("channels") or []:
            if k.get("service") in PLATFORM:
                hasil.append({**k, "organisasi": o["id"]})
    return hasil


def _nama(k: dict) -> set[str]:
    return {str(k.get(n) or "").strip().lstrip("@").lower() for n in ("name", "displayName")} - {""}


def pilih(platform: str, daftar: list[dict], root: Path) -> dict:
    """Satu-satunya kanal yang terdaftar. Gagal tertutup: tanpa pendaftaran, tidak ada kanal yang dipakai."""
    nama = PLATFORM[platform]
    boleh = gatotkaca.akun_terdaftar(root, platform)
    if not boleh:
        raise BufferGagal(gatotkaca.tolak_akun_lain("", root, platform))
    cocok = [k for k in daftar if k.get("service") == platform and boleh in _nama(k)]
    if not cocok:
        raise BufferGagal(f"Kanal {nama} @{boleh} tidak ada di Buffer; sambungkan dulu di publish.buffer.com.")
    if len(cocok) > 1:
        raise BufferGagal(f"Ada {len(cocok)} kanal {nama} bernama @{boleh} di Buffer; dibatalkan supaya tidak salah akun.")
    k = cocok[0]
    if k.get("isDisconnected") or k.get("isLocked"):
        raise BufferGagal(f"Kanal {nama} @{boleh} terputus atau terkunci di Buffer; sambungkan ulang di sana.")
    if (platform, k.get("type")) in (("instagram", "profile"), ("facebook", "group")):
        raise BufferGagal("Akun Instagram pribadi tidak bisa diunggah otomatis; ubah dulu ke akun Kreator atau Bisnis di aplikasi Instagram, "
                          "lalu sambungkan ulang di Buffer." if platform == "instagram" else "Grup Facebook tidak bisa diunggah otomatis; pakai Halaman.")
    return k


def terdaftar_sebagai(k: dict, root: Path) -> bool:
    return bool(boleh := gatotkaca.akun_terdaftar(root, k["service"])) and boleh in _nama(k)


def keadaan(env: Mapping[str, str], http: httpx.Client, root: Path = ROOT) -> dict[str, dict]:
    """Status tiap platform untuk Panggung dan `buffer-cek`. `siap` = tersambung dan terdaftar, jadi unggahan akan jalan."""
    daftar = kanal(env, http)
    out = {}
    for p in lewat_buffer(root):
        punya = [k for k in daftar if k["service"] == p and not k.get("isDisconnected")]
        d = {"tersambung": bool(punya), "akun": [{"nama": k.get("displayName") or k.get("name") or "?", "url": k.get("externalLink") or "",
                                                        "handle": str(k.get("name") or k.get("displayName") or ""), "dipakai": terdaftar_sebagai(k, root)} for k in punya],
             "siap": False, "masalah": "" if punya else f"Belum ada akun {PLATFORM[p]} di Buffer."}
        if punya:
            try:
                pilih(p, daftar, root)
                d["siap"] = True
            except BufferGagal as e:
                d["masalah"] = str(e)
        out[p] = d
    return out


def kanal_terakhir(root: Path = ROOT) -> dict:
    """{platform: {tersambung, akun, siap, masalah}} dari pemeriksaan terakhir; kosong bila belum pernah berhasil."""
    return kiriman.kanal_terakhir(root, "buffer")


def segarkan(root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None, umur: float = SEGAR,
             kini: float | None = None) -> dict:
    if not ada_kunci(env):
        return {"kanal": {}, "galat": "", "waktu": 0}
    return kiriman.segarkan(root, "buffer", lambda: keadaan(env, http or httpx.Client(timeout=30), root), umur=umur, kini=kini,
                            ulang=ULANG_GALAT, rahasia={KUNCI: _kunci(env)},
                            daftar={p: gatotkaca.akun_terdaftar(root, p) for p in lewat_buffer(root)})


# ---------------------------------------------------------------- berkas
def _simpan_berkas(http: httpx.Client, env: Mapping[str, str], p: Path, organisasi: str) -> str:
    """Kirim satu berkas ke Buffer (protokol tus); mengembalikan ID aset."""
    ukuran = p.stat().st_size
    b64 = lambda s: base64.b64encode(s.encode()).decode()
    kepala = {**_kepala(env), "Tus-Resumable": "1.0.0"}
    meta = f"filename {b64(p.name)},organizationId {b64(organisasi)}"
    try:
        with p.open("rb") as f:
            potong = f.read(SEPOTONG)
            if ukuran <= SEPOTONG:
                r = http.post(API_BERKAS, content=potong, headers={**kepala, "Upload-Length": str(ukuran), "Upload-Metadata": meta,
                                                                   "Content-Type": "application/offset+octet-stream"})
            else:
                r = http.post(API_BERKAS, headers={**kepala, "Upload-Length": str(ukuran), "Upload-Metadata": meta})
                alamat = httpx.URL(API_BERKAS).join(r.headers.get("Location") or "")
                # kunci API hanya boleh pergi ke server unggah Buffer sendiri
                if r.status_code < 400 and (not r.headers.get("Location") or alamat.scheme != "https" or alamat.host != "uploads.buffer.com"):
                    raise BufferGagal("Buffer tidak memberi alamat unggah yang sah.")
                kirim = 0
                while r.status_code < 400 and potong:
                    r = http.patch(alamat, content=potong, headers={**kepala, "Upload-Offset": str(kirim),
                                                                    "Content-Type": "application/offset+octet-stream"})
                    kirim += len(potong)
                    potong = f.read(SEPOTONG)
    except httpx.HTTPError as e:
        raise BufferGagal(f"Berkas {p.name} gagal dikirim ke Buffer ({type(e).__name__}).") from None
    if r.status_code == 403:
        raise BufferGagal("Kunci Buffer tidak punya izin mengunggah berkas (assets:write); buat kunci baru dengan izin itu.")
    try:
        aset = r.json()
    except ValueError:
        aset = {}
    if r.status_code >= 400 or not aset.get("id"):
        raise BufferGagal(f"Buffer menolak berkas {p.name} ({r.status_code}): {_aman(r.text.strip() or 'tanpa keterangan', env)}")
    return str(aset["id"])


def _media(t, root: Path) -> tuple[bool, list[Path]]:
    if t.format in FORMAT_VIDEO_ANIMASI:
        daftar = [root / "racik" / "output" / t.id / "reel.mp4"]
        if not daftar[0].is_file():
            raise BufferGagal(f"Video {t.id} belum ada.")
        return True, daftar
    daftar = gambar.hasil(t.id, root)
    if not daftar:
        raise BufferGagal(f"Gambar {t.id} belum ada.")
    return False, daftar


def _isi(t, platform: str, root: Path, env: Mapping[str, str], detik: Callable[[], float] = lambda: 0) -> tuple[str, dict]:
    """(teks, metadata) menurut platformnya. Konten dibuat AI, jadi penandanya dinyalakan di platform yang menyediakannya."""
    story = t.format == Format.story
    if platform == "youtube":
        judul, uraian = youtube._judul_dan_uraian(t, root)
        privasi = (env.get("YOUTUBE_PRIVASI") or "public").strip().lower()
        if privasi not in youtube.PRIVASI:
            raise BufferGagal(f"YOUTUBE_PRIVASI harus salah satu: {', '.join(youtube.PRIVASI)}.")
        return uraian, {"title": judul, "categoryId": KATEGORI_YOUTUBE, "type": "short", "privacy": privasi, "madeForKids": False,
                        "isAiGenerated": True}
    teks = "" if story and platform != "tiktok" else gatotkaca.teks_caption(t, root)
    if platform == "tiktok":
        return teks, {"isAiGenerated": True}
    jenis = "story" if story else "reel" if t.format in FORMAT_VIDEO_ANIMASI else "post"
    if platform == "facebook" and jenis == "reel" and detik() > MAKS_REEL_FB:
        jenis = "post"                                                   # Reels Facebook paling lama 90 detik
    return teks, {"type": jenis, **({"shouldShareToFeed": not story, "isAiGenerated": True} if platform == "instagram" else {})}


def _pernah_lewat_jalur_lain(t, platform: str, root: Path) -> bool:
    """Konten yang sudah (atau mungkin sudah) terbit langsung sebelum jalurnya diganti ke Buffer."""
    if platform == "instagram":
        d = kiriman.baca(root, t.id, "unggah")
        return bool(t.ig_media_id or d.get("media_id") or d.get("menerbitkan"))
    return platform == "youtube" and bool(kiriman.baca(root, t.id, "youtube").get("video_id")
                                          or kiriman.baca(root, t.id, "youtube_kirim").get("status") == "mengirim")


def _boleh(t, platform: str) -> bool:
    """Instagram hanya untuk Terjadwal (Tayang = sudah terbit di sana atau diunggah sendiri); YouTube hanya video."""
    return (t.status == Status.terjadwal if platform == "instagram" else t.status in kiriman.DISETUJUI) and (
        platform != "youtube" or t.format in FORMAT_VIDEO_ANIMASI)


# ---------------------------------------------------------------- unggah
def unggah(t, platform: str, root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None, dry_run: bool = False,
           konfirmasi: Callable[[str], bool] | None = None, tunggu: Callable[[float], None] = time.sleep, board: Board | None = None,
           probe: Callable[[Path], dict] | None = None) -> dict:
    """Terbitkan satu konten yang sudah disetujui. Isi yang sama tidak dikirim dua kali."""
    if platform not in PLATFORM:
        raise BufferGagal(f"Platform harus salah satu: {', '.join(PLATFORM)}.")
    if t.status not in kiriman.DISETUJUI:
        raise BufferGagal(f"{t.id} berstatus {t.status.value}; hanya konten yang sudah disetujui yang diunggah.")
    if gatotkaca.jalur(root, platform) != "buffer":
        raise BufferGagal(f"{PLATFORM[platform]} memakai jalur langsung, bukan Buffer.")
    if not gatotkaca.akun_terdaftar(root, platform):
        raise BufferGagal(gatotkaca.tolak_akun_lain("", root, platform))
    if _pernah_lewat_jalur_lain(t, platform, root):
        raise BufferGagal(f"{t.id} sudah pernah diunggah langsung ke {PLATFORM[platform]}.")
    if not _boleh(t, platform):
        raise BufferGagal(f"{t.id} tidak dikirim ke {PLATFORM[platform]}: " + (
            "YouTube hanya untuk video." if platform == "youtube" else f"statusnya {t.status.value}, bukan Terjadwal."))
    video, berkas = _media(t, root)
    try:
        teks, meta = _isi(t, platform, root, env, lambda: float((probe or gatotkaca._ffprobe)(berkas[0])["detik"]))
    except BufferGagal:
        raise
    except gatotkaca.UnggahGagal as e:
        raise BufferGagal(str(e)) from None
    if len(teks.encode("utf-16-le")) // 2 > BATAS_TEKS[platform]:
        raise BufferGagal(f"Caption {t.id} melebihi {BATAS_TEKS[platform]} huruf ({PLATFORM[platform]}).")
    if dry_run:
        return {"id": t.id, "platform": PLATFORM[platform], "teks": teks, "berkas": [p.name for p in berkas]}

    with gatotkaca._satu_saja(root, f"{t.id}-{platform}"):
        sidik = kiriman.sidik(berkas)
        lama = kiriman.baca(root, t.id, CATATAN[platform])
        if lama.get("sidik") == sidik and lama.get("status") != "error":
            raise BufferGagal(f"{t.id} sudah dikirim ke {PLATFORM[platform]}" + (f": {lama['url']}" if lama.get("url") else
                              "; periksa di Buffer sebelum mengulang."))
        http = http or httpx.Client(timeout=600)
        k = pilih(platform, kanal(env, http), root)
        akun = k.get("displayName") or k.get("name")
        if konfirmasi and not konfirmasi(f"Terbitkan {t.id} ke {PLATFORM[platform]} {akun} (langsung tampil untuk umum)?"):
            raise BufferGagal("Dibatalkan sebelum mengirim apa pun.")
        aset = [_simpan_berkas(http, env, p, k["organisasi"]) for p in berkas]
        isi = {"channelId": k["id"], "text": teks, "schedulingType": "automatic", "mode": "shareNow", "aiAssisted": True,
               "assets": [{"video": {"id": a, "metadata": {"thumbnailOffset": SAMPUL_MS}}} if video and platform in ("tiktok", "instagram")
                          else {"video" if video else "image": {"id": a}} for a in aset],
               "metadata": {platform: meta}}
        catat = lambda **x: revisi.tulis_atomik(kiriman.berkas(root, t.id, CATATAN[platform]), {
            "sidik": sidik, "akun": akun, "lewat_buffer": True, "dikirim": datetime.now().isoformat(timespec="seconds"), **x})
        catat(status="menerbitkan")                   # sebelum perintah terbit: jawaban yang hilang tidak membuat posting ganda
        try:
            r = http.post(API, json={"query": Q_KIRIM, "variables": {"i": isi}}, headers=_kepala(env))
            j = r.json()
        except (httpx.HTTPError, ValueError):
            raise HasilTakPasti(f"Jawaban Buffer untuk {t.id} tidak diterima. Periksa di Buffer dulu; tidak diulang otomatis.") from None
        hasil = (j.get("data") or {}).get("createPost") or {}
        pos = hasil.get("post") or {}
        if not pos.get("id"):
            if r.status_code >= 500:
                raise HasilTakPasti(f"Buffer galat ({r.status_code}) saat menerbitkan {t.id}. Periksa di Buffer dulu; tidak diulang otomatis.")
            pesan = _aman(hasil.get("message") or ((j.get("errors") or [{}])[0]).get("message") or "tanpa keterangan", env)
            catat(status="error", pesan=pesan)
            raise BufferGagal(f"Buffer menolak {t.id}: {pesan}")
        catat(status="sending", post_id=pos["id"])
        hasil = _ikuti(http, env, pos["id"], catat, tunggu)
        if hasil["status"] == "sent":
            _tayangkan(root, t.id, platform, str(akun), hasil["url"], board)
        return {"id": t.id, "platform": PLATFORM[platform], "akun": akun, **hasil}


def _ikuti(http, env, post_id: str, catat: Callable[..., None], tunggu: Callable[[float], None], sekali: bool = False) -> dict:
    """Tunggu platform menerima. Status yang belum selesai bukan kegagalan: Buffer melanjutkannya sendiri."""
    status, url = "sending", ""
    for jeda in (0, *(() if sekali else JEDA_KIRIM)):
        if jeda:
            tunggu(jeda)
        try:
            p = _tanya(http, env, Q_POS, {"i": {"id": post_id}}).get("post") or {}
        except BufferGagal:
            continue
        status, url = p.get("status") or status, p.get("externalLink") or ""
        if status == "error":
            pesan = _aman((p.get("error") or {}).get("message") or "tanpa keterangan", env)
            catat(status="error", post_id=post_id, pesan=pesan)
            raise BufferGagal(f"Platform menolak: {pesan}")
        if status == "sent":
            break
    catat(status=status, post_id=post_id, url=url)
    return {"status": status, "url": url}


def metrik(ids: list[str], *, env: Mapping[str, str], http: httpx.Client) -> dict[str, dict | None]:
    """Angka banyak posting dalam SATU permintaan (kuota Buffer dihitung per permintaan). None = postingnya sudah tidak ada."""
    hasil: dict[str, dict | None] = {}
    sisa = [i for i in dict.fromkeys(ids) if re.fullmatch(r"[A-Za-z0-9_-]{6,64}", i)]
    for _ in range(3):                      # satu posting yang hilang membuat Buffer menolak semuanya: ulangi tanpa posting itu
        if not sisa:
            break
        q = "query{" + " ".join(f'p{n}:post(input:{{id:"{i}"}}){{metricsUpdatedAt metrics{{type value}}}}' for n, i in enumerate(sisa)) + "}"
        try:
            r = http.post(API, json={"query": q}, headers=_kepala(env))
            j = r.json()
        except (httpx.HTTPError, ValueError) as e:
            raise BufferGagal(f"Buffer tidak bisa dibaca ({type(e).__name__}).") from None
        galat = [g for g in j.get("errors") or [] if isinstance(g, dict)]
        hilang = {sisa[int(g["path"][0][1:])] for g in galat if (g.get("extensions") or {}).get("code") == "NOT_FOUND" and g.get("path")}
        if r.status_code < 400 and not galat:
            for n, i in enumerate(sisa):
                p = (j.get("data") or {}).get(f"p{n}") or {}
                hasil[i] = {"diperbarui": p.get("metricsUpdatedAt"), "angka": {m["type"]: m.get("value") for m in p.get("metrics") or []}}
            break
        if not hilang:
            raise BufferGagal(f"Buffer menolak ({r.status_code}): {_aman(galat[0].get('message') if galat else 'tanpa keterangan', env)}")
        hasil.update(dict.fromkeys(hilang))
        sisa = [i for i in sisa if i not in hilang]
    return hasil


def _tayangkan(root: Path, task_id: str, platform: str, akun: str, url: str, board: Board | None = None) -> None:
    """Papan: Terjadwal → Tayang, lewat board.py. Ditunda selama Instagram masih akan mengirim konten ini."""
    papan = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    try:
        t = papan.get(task_id)
        ig_menyusul = platform != "instagram" and gatotkaca.akun_terdaftar(root, "instagram")
        if t.status == Status.terjadwal and not ig_menyusul:
            papan.set_status(task_id, Status.tayang, note=f"diunggah ke {PLATFORM[platform]} {akun} lewat Buffer" + (f": {url}" if url else ""),
                             actor="Gatotkaca")
    except BoardError:
        pass


def susul(root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None, kini: float | None = None,
          board: Board | None = None) -> str | None:
    """Tanyakan lagi SATU kiriman yang tadi masih diproses Buffer (berjarak setengah jam, paling lama sehari)."""
    if not ada_kunci(env):
        return None
    kini = kini or time.time()
    for p, nama in CATATAN.items():
        for f in sorted((root / "data" / "tasks").glob(f"*/{nama}.json")):
            d = kiriman.baca(root, f.parent.name, nama)
            if d.get("status") != "sending" or not d.get("post_id") or not d.get("lewat_buffer"):
                continue
            try:
                umur = kini - datetime.fromisoformat(str(d.get("dikirim"))).timestamp()
            except ValueError:
                continue
            if not JEDA_SUSUL <= umur <= MAKS_SUSUL or kini - float(d.get("dicek") or 0) < JEDA_SUSUL:
                continue
            catat = lambda **x: revisi.tulis_atomik(f, {**d, "dicek": kini, **x})
            try:
                hasil = _ikuti(http or httpx.Client(timeout=30), env, d["post_id"], catat, lambda s: None, sekali=True)
            except BufferGagal:
                return f.parent.name
            if hasil["status"] == "sent":
                _tayangkan(root, f.parent.name, p, str(d.get("akun") or ""), hasil["url"], board)
            return f.parent.name
    return None


# ---------------------------------------------------------------- otomatis (penjaga Panggung)
def otomatis(root: Path = ROOT, *, env: Mapping[str, str], kini: float | None = None, board: Board | None = None,
             jalankan: Callable[..., None] | None = None) -> tuple[str, str] | None:
    """Kirim SATU konten yang jam tayangnya tiba (terlewat paling lama sehari) di proses terpisah. `BUFFER_OTOMATIS=0` mematikannya.

    Dikirim saat jamnya, bukan dititipkan sebagai jadwal di Buffer: konten yang dibatalkan sesudah disetujui tidak ikut terbit."""
    if (env.get("BUFFER_OTOMATIS") or "1").strip() == "0" or not ada_kunci(env):
        return None
    tujuan = [p for p in lewat_buffer(root) if gatotkaca.akun_terdaftar(root, p)]
    perlu = lambda t: [(p, ("buffer-unggah", t.id, p, "--ya")) for p in tujuan
                       if _boleh(t, p) and not _pernah_lewat_jalur_lain(t, p, root)
                       and kiriman.baca(root, t.id, CATATAN[p]).get("status") in (None, "error")]
    return kiriman.jadwalkan(root, "buffer", perlu, kini=kini, board=board, jalankan=jalankan) if tujuan else None
