"""Facebook: terbitkan konten yang sudah disetujui ke Halaman langsung lewat API resmi Meta (tanpa Buffer, tanpa tunnel).

Aman secara rancangan:
- hanya Halaman yang nama, username, atau ID-nya terdaftar di akun_unggah.facebook (config/akun.yaml); Halaman lain milik token yang
  sama tidak pernah dipilih;
- hanya konten Terjadwal, Tayang, atau Dievaluasi; berkas yang sama tidak dikirim dua kali, dan perintah terbit yang jawabannya
  hilang tidak diulang otomatis;
- token hanya dikirim ke server Meta, tidak masuk pesan galat atau berkas hasil; `dry_run` tidak menyentuh jaringan.

Alur Meta: video 3-90 detik = Reels (start → rupload → finish); lebih panjang = video Halaman; story ≤ 60 detik; gambar = foto atau
beberapa foto dalam satu posting. Catatan per konten: data/tasks/<ID>/facebook.json. Status papan tidak diubah.
"""

from __future__ import annotations

import json
import time
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping

import httpx
from dotenv import dotenv_values

from dalang import gatotkaca, kiriman, revisi, youtube
from dalang.board import Board

ROOT = Path(__file__).resolve().parent.parent
HOST, HOST_VIDEO, HOST_BERKAS = "graph.facebook.com", "graph-video.facebook.com", "rupload.facebook.com"
KUNCI = ("AccessToken_FP_FB", "IG_TEST_ACCESS_TOKEN", "IG_ACCESS_TOKEN")     # token Halaman; token IG bila memegang Halaman
IZIN = ("pages_show_list", "pages_read_engagement", "pages_manage_posts")
MAKS_REEL = 90
CEK_TERBIT, JEDA_TERBIT = 40, 15              # menunggu Meta memproses video paling lama ±10 menit
BAHAN_TUKAR = ("FB_APP_ID", "FB_APP_SECRET", "FB_USER_TOKEN")
CARA_TOKEN = (f"Isi {', '.join(BAHAN_TUKAR)} di .env (token pengguna dengan izin {', '.join(IZIN)}), lalu jalankan "
              "`python main.py dalang tukar_token_fb`.")


class FacebookGagal(gatotkaca.UnggahGagal):
    pass


class TokenMati(FacebookGagal):
    pass


class TidakTerhubung(FacebookGagal):
    pass


class HasilTakPasti(FacebookGagal):
    """Permintaan terbit sudah dikirim, tetapi hasilnya tidak diketahui: jangan diulang otomatis."""


def _token(env: Mapping[str, str]) -> list[str]:
    return list(dict.fromkeys(v for n in KUNCI if (v := (env.get(n) or "").strip())))


def ada_token(env: Mapping[str, str]) -> bool:
    return bool(_token(env))


def _minta(http: httpx.Client, env: Mapping[str, str], metode: str, alamat: str, token: str, *, terbit: bool = False, **x) -> dict:
    """Satu permintaan ke Meta. `terbit`: jawaban yang hilang atau galat server berarti hasilnya tidak diketahui."""
    if not alamat.startswith("https://"):
        alamat = f"https://{HOST}/{(env.get('IG_GRAPH_VERSION') or gatotkaca.VERSI_BAWAAN).strip()}/{alamat}"
    try:
        r = http.request(metode, alamat, headers={"Authorization": f"OAuth {token}", **x.pop("kepala", {})}, **x)
    except (httpx.ConnectError, httpx.ConnectTimeout) as e:
        raise TidakTerhubung(f"Meta tidak bisa dihubungi ({type(e).__name__}).") from None
    except httpx.HTTPError as e:
        if terbit:
            raise HasilTakPasti("Jawaban Meta tidak diterima. Periksa Halaman dulu; tidak diulang otomatis.") from None
        raise TidakTerhubung(f"Sambungan ke Meta terputus ({type(e).__name__}).") from None
    try:
        j = r.json()
    except ValueError:
        j = {}
    j = j if isinstance(j, dict) else {}
    if r.status_code < 400 and "error" not in j:
        return j
    if terbit and r.status_code >= 500:
        raise HasilTakPasti(f"Meta galat ({r.status_code}) saat menerbitkan. Periksa Halaman dulu; tidak diulang otomatis.")
    e = j.get("error") if isinstance(j.get("error"), dict) else {}
    if e.get("code") == 190:
        raise TokenMati(f"Token Facebook sudah kedaluwarsa atau dicabut. {CARA_TOKEN}")
    pesan = str(e.get("message") or "tanpa keterangan").replace(token, "***")[:300]
    raise FacebookGagal(f"Meta menolak ({r.status_code}): {pesan} (kode {e.get('code')}/{e.get('error_subcode')})")


# ---------------------------------------------------------------- Halaman
def _halaman_token(http: httpx.Client, env: Mapping[str, str], token: str) -> list[dict]:
    """Halaman yang dipegang satu token: token pengguna lewat /me/accounts, token Halaman lewat /me."""
    try:
        isi = _minta(http, env, "GET", "me/accounts", token, params={"fields": "id,name,username,access_token,tasks", "limit": "100"})
    except (TokenMati, TidakTerhubung):
        raise
    except FacebookGagal:
        h = _minta(http, env, "GET", "me", token, params={"fields": "id,name,username,category"})     # `category` hanya ada di Halaman
        return [{**h, "access_token": token}]
    daftar = isi.get("data") or []
    if daftar:
        izin = {p.get("permission") for p in _minta(http, env, "GET", "me/permissions", token).get("data") or [] if p.get("status") == "granted"}
        kurang = [i for i in IZIN if i not in izin]
        daftar = [{**h, "izin_kurang": kurang} for h in daftar]
    return daftar


def halaman(env: Mapping[str, str], http: httpx.Client) -> list[dict]:
    """Semua Halaman yang bisa dijangkau token di .env (hanya membaca)."""
    if not ada_token(env):
        raise FacebookGagal(f"Token Facebook belum ada. {CARA_TOKEN}")
    hasil, galat = {}, None
    for token in _token(env):
        try:
            for h in _halaman_token(http, env, token):
                lama = hasil.get(str(h.get("id")))
                if not lama or _masalah_halaman(lama) and not _masalah_halaman(h):
                    hasil[str(h.get("id"))] = h
        except TidakTerhubung:
            raise
        except FacebookGagal as e:
            galat = galat or e
    if not hasil:
        raise galat or FacebookGagal(f"Token di .env tidak memegang Halaman Facebook mana pun. {CARA_TOKEN}")
    return list(hasil.values())


def tukar_token(root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None) -> dict:
    """FB_USER_TOKEN (berumur pendek) → token pengguna panjang → token Halaman terdaftar tanpa masa berlaku, disimpan ke .env.

    Token Halaman diperiksa lewat debug_token SEBELUM disimpan: bila ada yang tidak cocok, .env tidak berubah sama sekali."""
    nilai = [(env.get(n) or "").strip() for n in BAHAN_TUKAR]
    if kurang := [n for n, v in zip(BAHAN_TUKAR, nilai) if not v]:
        raise FacebookGagal(f"Isi dulu di .env: {', '.join(kurang)}.")
    app, rahasia, pendek = nilai
    id_halaman = gatotkaca.akun_terdaftar(root, "facebook")
    if not id_halaman.isdigit():
        raise FacebookGagal(f"akun_unggah.facebook di config/{gatotkaca.AKUN_SAYA} harus berisi ID Halaman (angka).")
    http, kunci_app = http or httpx.Client(timeout=30), f"{app}|{rahasia}"
    try:
        # POST, bukan GET: secret dan token tidak ikut tertulis di alamat permintaan
        panjang = str(_minta(http, env, "POST", "oauth/access_token", kunci_app, data={
            "grant_type": "fb_exchange_token", "client_id": app, "client_secret": rahasia, "fb_exchange_token": pendek}).get("access_token") or "")
        if not panjang:
            raise FacebookGagal("Meta tidak memberi token pengguna yang panjang.")
        h = pilih(_halaman_token(http, env, panjang), root)
        if str(h.get("id")) != id_halaman:
            raise FacebookGagal(f"ID Halaman dari Meta bukan {id_halaman}; dibatalkan.")
        token = str(h["access_token"])
        d = _minta(http, env, "GET", "debug_token", kunci_app, params={"input_token": token}).get("data") or {}
    except TokenMati:
        raise FacebookGagal("Meta menolak: FB_USER_TOKEN sudah kedaluwarsa, atau FB_APP_ID/FB_APP_SECRET salah. .env tidak diubah.") from None
    except FacebookGagal as e:
        pesan = str(e)
        for x in (rahasia, pendek):
            pesan = pesan.replace(x, "***")
        raise FacebookGagal(pesan) from None
    kurang = [i for i in IZIN if i not in (d.get("scopes") or [])]
    masalah = ("tokennya tidak sah" if d.get("is_valid") is not True else
               "bukan token Halaman" if d.get("type") != "PAGE" or str(d.get("profile_id")) != id_halaman else
               "bukan milik FB_APP_ID" if str(d.get("app_id")) != app else
               "tokennya masih punya masa berlaku" if d.get("expires_at") != 0 else
               f"izinnya kurang: {', '.join(kurang)}" if kurang else "")
    if masalah:
        raise FacebookGagal(f"Token Halaman tidak disimpan: {masalah}. .env tidak diubah.")
    youtube._simpan_env(root / ".env", {"AccessToken_FP_FB": token, "FB_USER_TOKEN": ""})
    akhir = dotenv_values(root / ".env")
    if akhir.get("AccessToken_FP_FB") != token or akhir.get("FB_USER_TOKEN"):
        raise FacebookGagal("Isi .env tidak sesuai sesudah ditulis; periksa baris AccessToken_FP_FB dan FB_USER_TOKEN.")
    return {"nama": str(h.get("name") or "?"), "id": id_halaman, "akses_data_sampai": int(d.get("data_access_expires_at") or 0)}


def _nama(h: dict) -> set[str]:
    return {str(h.get(n) or "").strip().lstrip("@").lower() for n in ("name", "username", "id")} - {""}


def _masalah_halaman(h: dict) -> str:
    if h.get("izin_kurang"):
        return f"Token Facebook belum punya izin: {', '.join(h['izin_kurang'])}."
    if "tasks" in h and "CREATE_CONTENT" not in (h["tasks"] or []):
        return f"Token tidak boleh membuat konten di Halaman {h.get('name')}; beri akses konten di Meta Business."
    return "" if h.get("access_token") else f"Meta tidak memberi token untuk Halaman {h.get('name')}."


def pilih(daftar: list[dict], root: Path) -> dict:
    """Satu-satunya Halaman yang terdaftar. Gagal tertutup: tanpa pendaftaran, tidak ada Halaman yang dipakai."""
    boleh = gatotkaca.akun_terdaftar(root, "facebook")
    if not boleh:
        raise FacebookGagal(gatotkaca.tolak_akun_lain("", root, "facebook"))
    cocok = [h for h in daftar if boleh in _nama(h)]
    if len(cocok) != 1:
        raise FacebookGagal(f"Halaman Facebook \"{boleh}\" tidak dipegang token di .env." if not cocok else
                            f"Ada {len(cocok)} Halaman bernama \"{boleh}\"; tulis ID Halamannya di akun_unggah.facebook.")
    if alasan := _masalah_halaman(cocok[0]):
        raise FacebookGagal(alasan)
    return cocok[0]


def keadaan(env: Mapping[str, str], http: httpx.Client, root: Path = ROOT) -> dict:
    """Status untuk Panggung dan `facebook-cek`. `siap` = tersambung, terdaftar, dan izinnya cukup."""
    try:
        daftar = halaman(env, http)
    except TidakTerhubung:
        raise
    except FacebookGagal as e:
        return {"tersambung": False, "akun": [], "siap": False, "masalah": str(e)}
    d = {"tersambung": True, "siap": True, "masalah": "",
         "akun": [{"nama": str(h.get("name") or "?"), "url": f"https://www.facebook.com/{h.get('username') or h['id']}"} for h in daftar]}
    try:
        h = pilih(daftar, root)
        d["akun"] = [a for a, x in zip(d["akun"], daftar) if x is h]
    except FacebookGagal as e:
        d.update(siap=False, masalah=str(e))
    return d


def segarkan(root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None, umur: float = kiriman.SEGAR_KANAL,
             kini: float | None = None) -> dict:
    if not ada_token(env):
        return {"kanal": {}, "galat": "", "waktu": 0}
    return kiriman.segarkan(root, "facebook", lambda: keadaan(env, http or httpx.Client(timeout=30), root), umur=umur, kini=kini,
                            rahasia={n: env.get(n) or "" for n in KUNCI}, daftar={"facebook": gatotkaca.akun_terdaftar(root, "facebook")})


# ---------------------------------------------------------------- unggah
def unggah(t, root: Path = ROOT, *, env: Mapping[str, str], http: httpx.Client | None = None, dry_run: bool = False,
           probe: Callable[[Path], dict] | None = None, konfirmasi: Callable[[str], bool] | None = None,
           tunggu: Callable[[float], None] = time.sleep) -> dict:
    """Terbitkan satu konten yang sudah disetujui ke Halaman. Isi yang sama tidak dikirim dua kali."""
    if t.status not in kiriman.DISETUJUI:
        raise FacebookGagal(f"{t.id} berstatus {t.status.value}; hanya konten yang sudah disetujui yang diunggah.")
    if alasan := gatotkaca.tolak_jalur(root, "facebook"):
        raise FacebookGagal(alasan)
    m = gatotkaca.kumpulkan(t, root)
    ciri = (probe or gatotkaca._ffprobe)(m.berkas[0]) if m.jenis in ("reels", "story") else {}
    gatotkaca.periksa_media(m, lambda _: ciri)
    teks = "" if m.jenis == "story" else gatotkaca.teks_caption(t, root)
    jenis = "video" if m.jenis == "reels" and ciri["detik"] > MAKS_REEL else m.jenis
    if dry_run:
        return {"id": t.id, "jenis": jenis, "teks": teks, "berkas": [p.name for p in m.berkas]}

    with gatotkaca._satu_saja(root, f"{t.id}-facebook"):
        sidik = kiriman.sidik(m.berkas)
        lama = kiriman.baca(root, t.id, "facebook")
        if lama.get("sidik") == sidik and lama.get("status") != "error":
            raise FacebookGagal(f"{t.id} sudah dikirim ke Facebook" + (f": {lama['url']}" if lama.get("url") else
                                "; periksa Halaman sebelum mengulang."))
        http = http or httpx.Client(timeout=600)
        h = pilih(halaman(env, http), root)
        if konfirmasi and not konfirmasi(f"Terbitkan {t.id} ke Halaman Facebook {h['name']} (langsung tampil untuk umum)?"):
            raise FacebookGagal("Dibatalkan sebelum mengirim apa pun.")

        def catat(**x) -> None:
            revisi.tulis_atomik(kiriman.berkas(root, t.id, "facebook"), {
                "sidik": sidik, "akun": h["name"], "jenis": jenis, "dikirim": datetime.now().isoformat(timespec="seconds"), **x})

        minta = lambda metode, alamat, **x: _minta(http, env, metode, alamat, h["access_token"], **x)
        try:
            id_pos, id_video = _terbitkan(minta, h["id"], jenis, m.berkas, teks, lambda: catat(status="menerbitkan"), env)
        except HasilTakPasti:
            raise
        except FacebookGagal as e:
            catat(status="error", pesan=str(e))
            raise
        catat(status="sending", post_id=id_pos)
        hasil = _ikuti(minta, id_video, tunggu) if id_video else {"status": "sent", "url": f"https://www.facebook.com/{id_pos}"}
        catat(post_id=id_pos, **hasil)
        if hasil["status"] == "error":
            raise FacebookGagal(f"Meta gagal memproses {t.id}: {hasil['pesan']}")
        return {"id": t.id, "akun": h["name"], "jenis": jenis, **hasil}


def _terbitkan(minta, id_halaman: str, jenis: str, daftar: list[Path], teks: str, tandai: Callable[[], None],
               env: Mapping[str, str]) -> tuple[str, str]:
    """(ID posting, ID video bila video). `tandai` dipanggil tepat sebelum perintah yang membuatnya tampil untuk umum."""
    if jenis in ("reels", "story"):
        jalur = f"{id_halaman}/{'video_reels' if jenis == 'reels' else 'video_stories'}"
        sesi = minta("POST", jalur, data={"upload_phase": "start"})
        alamat, id_video = httpx.URL(str(sesi.get("upload_url") or "")), str(sesi.get("video_id") or "")
        if alamat.scheme != "https" or alamat.host != HOST_BERKAS or not id_video:      # token hanya boleh pergi ke server unggah Meta
            raise FacebookGagal("Meta tidak memberi alamat unggah yang sah.")
        with daftar[0].open("rb") as f:
            minta("POST", str(alamat), content=f, kepala={"offset": "0", "file_size": str(daftar[0].stat().st_size),
                                                          "Content-Type": "application/octet-stream"})
        tandai()
        j = minta("POST", jalur, terbit=True, data={"upload_phase": "finish", "video_id": id_video,
                                                    **({"video_state": "PUBLISHED", "description": teks} if jenis == "reels" else {})})
        if j.get("success") is False:
            raise FacebookGagal("Meta menolak menerbitkan video.")
        return str(j.get("post_id") or id_video), id_video
    with ExitStack() as tutup:
        buka = lambda p: {"source": (p.name, tutup.enter_context(p.open("rb")), "video/mp4" if p.suffix == ".mp4" else "image/jpeg")}
        if jenis == "video":
            versi = (env.get("IG_GRAPH_VERSION") or gatotkaca.VERSI_BAWAAN).strip()
            tandai()
            j = minta("POST", f"https://{HOST_VIDEO}/{versi}/{id_halaman}/videos", terbit=True, data={"description": teks}, files=buka(daftar[0]))
        elif len(daftar) == 1:
            tandai()
            j = minta("POST", f"{id_halaman}/photos", terbit=True, data={"message": teks}, files=buka(daftar[0]))
        else:
            foto = [str(minta("POST", f"{id_halaman}/photos", data={"published": "false"}, files=buka(p))["id"]) for p in daftar]
            tandai()
            j = minta("POST", f"{id_halaman}/feed", terbit=True, data={
                "message": teks, **{f"attached_media[{i}]": json.dumps({"media_fbid": f}) for i, f in enumerate(foto)}})
    if not j.get("id"):
        raise HasilTakPasti("Meta tidak menyebut ID postingnya. Periksa Halaman dulu; tidak diulang otomatis.")
    return str(j.get("post_id") or j["id"]), str(j["id"]) if jenis == "video" else ""


def _ikuti(minta, id_video: str, tunggu: Callable[[float], None]) -> dict:
    """Tunggu Meta selesai memproses. Belum selesai bukan kegagalan: Meta melanjutkannya sendiri."""
    url = ""
    for i in range(CEK_TERBIT):
        if i:
            tunggu(JEDA_TERBIT)
        try:
            j = minta("GET", id_video, params={"fields": "status,permalink_url"})
        except FacebookGagal:
            continue
        url = str(j.get("permalink_url") or url)
        url = f"https://www.facebook.com{url}" if url.startswith("/") else url
        s = j.get("status") or {}
        tahap = [s.get(n) or {} for n in ("uploading_phase", "processing_phase", "publishing_phase")]
        if s.get("video_status") == "error" or any(x.get("status") == "error" for x in tahap):
            pesan = next((str(x["error"].get("message")) for x in tahap if isinstance(x.get("error"), dict)), "tanpa keterangan")
            return {"status": "error", "url": url, "pesan": pesan[:300]}
        if tahap[2].get("status") == "complete" or (s.get("video_status") == "ready" and not tahap[2]):
            return {"status": "sent", "url": url}
    return {"status": "sending", "url": url}


# ---------------------------------------------------------------- otomatis (penjaga Panggung)
def otomatis(root: Path = ROOT, *, env: Mapping[str, str], kini: float | None = None, board: Board | None = None,
             jalankan: Callable[..., None] | None = None) -> tuple[str, str] | None:
    """Kirim SATU konten yang jam tayangnya tiba atau terlewat paling lama sehari. `FACEBOOK_OTOMATIS=0` mematikannya."""
    if (env.get("FACEBOOK_OTOMATIS") or "1").strip() == "0" or not ada_token(env) or not gatotkaca.akun_terdaftar(root, "facebook") \
            or gatotkaca.jalur(root, "facebook") != "langsung":
        return None
    perlu = lambda t: ([("facebook", ("facebook-unggah", t.id, "--ya"))]
                       if kiriman.baca(root, t.id, "facebook").get("status") in (None, "error") else [])
    return kiriman.jadwalkan(root, "facebook", perlu, kini=kini, board=board, jalankan=jalankan)
