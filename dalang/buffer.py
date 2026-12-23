"""Buffer: unggah konten yang sudah disetujui ke TikTok lewat API resmi Buffer (kunci TIKTOK_BUFFER di .env).

Aman secara rancangan:
- hanya kanal yang jenisnya cocok DAN namanya terdaftar di akun_unggah (config/akun.yaml); kanal lain di akun Buffer yang sama
  (mis. X pribadi) tidak pernah dipilih;
- hanya konten Terjadwal, Tayang, atau Dievaluasi; berkas yang sama tidak dikirim dua kali;
- berkas dikirim langsung ke Buffer; tidak ada tunnel dan tidak ada tautan publik dari komputer ini;
- kunci tidak pernah masuk pesan galat atau berkas hasil; `dry_run` tidak menyentuh jaringan.

Catatan per konten: data/tasks/<ID>/tiktok.json. Status papan tidak diubah. Facebook tidak lewat sini (dalang/facebook.py).
"""

from __future__ import annotations

import base64
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping

import httpx

from dalang import gambar, gatotkaca, kiriman, revisi
from dalang.board import Board
from dalang.schemas import FORMAT_VIDEO_ANIMASI

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.buffer.com"
API_BERKAS = "https://uploads.buffer.com/uploads"
KUNCI = "TIKTOK_BUFFER"
PLATFORM = {"tiktok": "TikTok"}
BATAS_TEKS = {"tiktok": 2200}
SEPOTONG = 64 * 1024 * 1024              # Buffer menerima paling besar 100 MB per permintaan
SAMPUL_MS = 1600                         # hook sudah terbaca (sama dengan WAKTU tengah di dalang/sampul.py)
CEK_KIRIM, JEDA_KIRIM = 20, 6            # menunggu TikTok menerima paling lama ±2 menit

Q_AKUN = "query{account{organizations{id name}}}"
Q_KANAL = ("query($i:ChannelsInput!){channels(input:$i){id name displayName service isDisconnected isLocked isQueuePaused externalLink}}")
Q_KIRIM = ("mutation($i:CreatePostInput!){createPost(input:$i){__typename ... on PostActionSuccess{post{id status}} "
           "... on MutationError{message}}}")
Q_POS = "query($i:PostInput!){post(input:$i){id status externalLink error{message}}}"


class BufferGagal(gatotkaca.UnggahGagal):
    pass


class HasilTakPasti(BufferGagal):
    """Permintaan terbit sudah dikirim, tetapi jawabannya tidak diterima: jangan diulang otomatis."""


def ada_kunci(env: Mapping[str, str]) -> bool:
    return bool((env.get(KUNCI) or "").strip())


def _kepala(env: Mapping[str, str]) -> dict[str, str]:
    if not ada_kunci(env):
        raise BufferGagal(f"Isi dulu {KUNCI} di .env (kunci API dari publish.buffer.com, menu Settings > API).")
    return {"Authorization": f"Bearer {env[KUNCI].strip()}"}


def _aman(teks: object, env: Mapping[str, str]) -> str:
    return str(teks).replace((env.get(KUNCI) or "").strip() or "\0", "***")[:300]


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
    """Semua kanal TikTok di akun Buffer ini (hanya membaca)."""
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
    return k


def keadaan(env: Mapping[str, str], http: httpx.Client, root: Path = ROOT) -> dict[str, dict]:
    """Status tiap platform untuk Panggung dan `buffer-cek`. `siap` = tersambung dan terdaftar, jadi unggahan akan jalan."""
    daftar = kanal(env, http)
    out = {}
    for p in PLATFORM:
        punya = [k for k in daftar if k["service"] == p and not k.get("isDisconnected")]
        d = {"tersambung": bool(punya), "akun": [{"nama": k.get("displayName") or k.get("name") or "?", "url": k.get("externalLink") or ""} for k in punya],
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


def segarkan(root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None, umur: float = kiriman.SEGAR_KANAL,
             kini: float | None = None) -> dict:
    if not ada_kunci(env):
        return {"kanal": {}, "galat": "", "waktu": 0}
    return kiriman.segarkan(root, "buffer", lambda: keadaan(env, http or httpx.Client(timeout=30), root), umur=umur, kini=kini,
                            rahasia={KUNCI: env[KUNCI]}, daftar={p: gatotkaca.akun_terdaftar(root, p) for p in PLATFORM})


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


# ---------------------------------------------------------------- unggah
def unggah(t, platform: str, root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None, dry_run: bool = False,
           konfirmasi: Callable[[str], bool] | None = None, tunggu: Callable[[float], None] = time.sleep) -> dict:
    """Terbitkan satu konten yang sudah disetujui. Isi yang sama tidak dikirim dua kali."""
    if platform not in PLATFORM:
        raise BufferGagal(f"Platform harus salah satu: {', '.join(PLATFORM)}.")
    if t.status not in kiriman.DISETUJUI:
        raise BufferGagal(f"{t.id} berstatus {t.status.value}; hanya konten yang sudah disetujui yang diunggah.")
    video, berkas = _media(t, root)
    try:
        teks = gatotkaca.teks_caption(t, root)
    except gatotkaca.UnggahGagal as e:
        raise BufferGagal(str(e)) from None
    if len(teks.encode("utf-16-le")) // 2 > BATAS_TEKS[platform]:
        raise BufferGagal(f"Caption {t.id} melebihi {BATAS_TEKS[platform]} huruf ({PLATFORM[platform]}).")
    if dry_run:
        return {"id": t.id, "platform": PLATFORM[platform], "teks": teks, "berkas": [p.name for p in berkas]}

    with gatotkaca._satu_saja(root, f"{t.id}-{platform}"):
        sidik = kiriman.sidik(berkas)
        lama = kiriman.baca(root, t.id, platform)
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
               "assets": [{"video": {"id": a, "metadata": {"thumbnailOffset": SAMPUL_MS}}} if video and platform == "tiktok"
                          else {"video" if video else "image": {"id": a}} for a in aset],
               "metadata": {"tiktok": {"isAiGenerated": True}}}
        catat = lambda **x: revisi.tulis_atomik(kiriman.berkas(root, t.id, platform), {
            "sidik": sidik, "akun": akun, "dikirim": datetime.now().isoformat(timespec="seconds"), **x})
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
        return {"id": t.id, "platform": PLATFORM[platform], "akun": akun, **_ikuti(http, env, pos["id"], catat, tunggu)}


def _ikuti(http, env, post_id: str, catat: Callable[..., None], tunggu: Callable[[float], None]) -> dict:
    """Tunggu platform menerima. Status yang belum selesai bukan kegagalan: Buffer melanjutkannya sendiri."""
    status, url = "sending", ""
    for i in range(CEK_KIRIM):
        if i:
            tunggu(JEDA_KIRIM)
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


# ---------------------------------------------------------------- otomatis (penjaga Panggung)
def otomatis(root: Path = ROOT, *, env: Mapping[str, str], kini: float | None = None, board: Board | None = None,
             jalankan: Callable[..., None] | None = None) -> tuple[str, str] | None:
    """Kirim SATU konten yang jam tayangnya tiba (terlewat paling lama sehari) di proses terpisah. `BUFFER_OTOMATIS=0` mematikannya.

    Dikirim saat jamnya, bukan dititipkan sebagai jadwal di Buffer: konten yang dibatalkan sesudah disetujui tidak ikut terbit."""
    if (env.get("BUFFER_OTOMATIS") or "1").strip() == "0" or not ada_kunci(env):
        return None
    tujuan = [p for p in PLATFORM if gatotkaca.akun_terdaftar(root, p)]
    perlu = lambda t: [(p, ("buffer-unggah", t.id, p, "--ya")) for p in tujuan
                       if kiriman.baca(root, t.id, p).get("status") in (None, "error")]
    return kiriman.jadwalkan(root, "buffer", perlu, kini=kini, board=board, jalankan=jalankan) if tujuan else None
