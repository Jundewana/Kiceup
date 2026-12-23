"""Permintaan baru dari chat (Telegram/Discord): kirim foto atau video dengan keterangan, atau `/buat <maunya apa>`.

Alurnya fungsi yang sama dengan Panggung (dalang/permintaan.py). Berkas dikumpulkan dulu sebagai draf; TIDAK ADA yang dibuat
sebelum admin menekan tombol Buat. Pilihan pembuka dikirim sebagai tombol. Hasilnya kembali ke aplikasi peminta (asal.py).
"""

from __future__ import annotations

import re
import secrets
import shutil
import time
from pathlib import Path

from dalang import antrean, asal, footage_pakai, permintaan, referensi
from dalang.board import Board, BoardError
from dalang.schemas import Status

FOTO_MASUK = {".jpg", ".jpeg", ".png", ".webp"}       # semuanya disimpan ulang sebagai JPEG tegak tanpa EXIF
BERLAKU = 3600                                         # detik; draf lebih tua dibuang
TOMBOL_RE = re.compile(r"^b:([0-9a-f]{8}):(y|h|n|skit|fakta|lore|selingan)$")
HOOK_RE = re.compile(r"^b:(T\d{2}-\d{2}):k(\d)$")
BUAT_RE = re.compile(r"^[/!]buat(?:@\w+)?(?:\s+|$)", re.I)

# sama dengan panggung/frontend/src/tebak.ts: hanya tebakan, pilar yang tidak jelas ditanyakan lewat tombol
_PILAR = {
    "skit": r"\b(skit|lucu|receh|kos|kosan|ujang|euis|dudung|mie|kasbon|nongkrong)\b",
    "fakta": r"\b(fakta|aneh|ternyata|hewan|rekor)\b",
    "lore": r"\b(lore|misteri|asep|hantu|kunti|teori|kamar pojok)\b",
    "selingan": r"\b(selingan|kenapa|mitos|sejarah|asal-usul|asal kata|sains|teknologi|ai|otp|aplikasi|kalau tiba-tiba|dompet|hemat|badan|tidur|tebakan|teka-teki)\b",
}
_BENTUK = [
    ("foto", r"\b(foto|gambar)\w*\b[^.!?\n]{0,40}\bapa adanya|(tanpa|jangan|gak|ga|nggak|tidak|ngga)( usah)?( di)?[ -]?edit"),
    ("carousel", r"\b(carousel|carrousel|karosel)"),
    ("poster", r"\bposter"),
]
NAMA_BENTUK = {"video": "video", "carousel": "carousel (didesain)", "poster": "poster (didesain)", "foto": "foto apa adanya"}


def tebak_pilar(teks: str) -> str:
    skor = sorted(((len({m.group(1) for m in re.finditer(p, teks.lower())}), k) for k, p in _PILAR.items()), reverse=True)
    return skor[0][1] if skor[0][0] > skor[1][0] else ""


def tebak_bentuk(teks: str) -> str:
    return next((b for b, p in _BENTUK if re.search(p, teks.lower())), "video")


_KATA_BENTUK = set("reels reel video vid poster carousel carrousel karosel story foto gambar konten buat buatkan buatin bikin bikinin "
                   "tolong dong donk ya yah aja saja deh nih baru satu sebuah untuk yang dan saya mau pengen kayak seperti gini ini "
                   "itu contoh apa adanya".split())


def _kabur(d: dict) -> bool:
    """Tanpa berkas, kalimat yang hanya menyebut bentuk ("reels", "buatkan video dong") tidak memberi topik apa pun."""
    kata = re.findall(r"[a-z]{2,}", re.sub(r"https?://\S+", "", d["teks"].lower()))
    return not d["berkas"] and not set(kata) - _KATA_BENTUK


def _balasan(teks: str, tombol: list | None = None):
    from dalang.perintah import Balasan            # diimpor di sini: perintah meneruskan tombol b: ke modul ini

    return Balasan(teks, tombol or [])


# ---------------------------------------------------------------- draf
def _folder(root: Path, token: str) -> Path:
    return root / "footage" / "masuk" / "_chat" / token          # footage/masuk/ di-.gitignore


def draf(state: dict, kini: float | None = None) -> dict | None:
    d = state.get("draf_bahan")
    return d if d and d["sampai"] >= (kini or time.time()) else None


def _buang(root: Path, state: dict) -> None:
    if d := state.pop("draf_bahan", None):
        shutil.rmtree(_folder(root, d["token"]), ignore_errors=True)


def _draf_atau_baru(root: Path, state: dict, kini: float) -> dict:
    if not (d := draf(state, kini)):
        _buang(root, state)
        d = state["draf_bahan"] = {"token": secrets.token_hex(4), "berkas": [], "teks": "", "pilar": "", "ditolak": []}
    d["sampai"] = kini + BERLAKU
    return d


def _jadikan_jpeg(sumber: Path, tujuan: Path) -> None:
    permintaan._ffmpeg(sumber, tujuan, "scale='min(1920,iw)':'min(1920,ih)':force_original_aspect_ratio=decrease",
                       "-frames:v", "1", "-q:v", "3", "-map_metadata", "-1")


def terima(root: Path, state: dict, berkas: Path | None, nama: str, teks: str = "", kini: float | None = None,
           galat: str = "") -> None:
    """Tambahkan satu berkas (sudah terunduh di `berkas`, dipindahkan ke draf) dan/atau keterangannya. `galat` = alasan
    berkas ini tidak bisa diambil. Balasannya dibuat `ringkas`, sekali untuk semua berkas yang datang berbarengan."""
    d = _draf_atau_baru(root, state, kini or time.time())
    if teks.strip():
        d["teks"] = BUAT_RE.sub("", teks.strip()).strip()
    if galat:
        d["ditolak"].append(f"{nama}: {galat}")
    if berkas is None:
        return
    akhiran = Path(nama).suffix.lower()
    if akhiran not in FOTO_MASUK | footage_pakai.VIDEO:
        d["ditolak"].append(f"{nama}: hanya foto atau video")
    elif len(d["berkas"]) >= permintaan.MAKS_BERKAS:
        d["ditolak"].append(f"{nama}: paling banyak {permintaan.MAKS_BERKAS} berkas")
    elif berkas.stat().st_size > permintaan.MAKS_BYTE:
        d["ditolak"].append(f"{nama}: lebih dari {permintaan.MAKS_BYTE // (1024 * 1024)} MB")
    else:
        folder = _folder(root, d["token"])
        folder.mkdir(parents=True, exist_ok=True)
        nomor = len(d["berkas"]) + 1                                 # nama dari program, bukan dari pengirim
        try:
            if akhiran in FOTO_MASUK:
                tujuan = folder / f"foto_{nomor}.jpg"
                _jadikan_jpeg(berkas, tujuan)
            else:
                tujuan = folder / f"video_{nomor}{akhiran}"
                shutil.move(str(berkas), tujuan)
        except (permintaan.PermintaanGagal, OSError) as e:
            d["ditolak"].append(f"{nama}: tidak terbaca ({str(e)[:80]})")
        else:
            d["berkas"].append(tujuan.name)
    berkas.unlink(missing_ok=True)


def ringkas(root: Path, state: dict, kini: float | None = None):
    """Ringkasan draf beserta tombolnya. Membuat tombol selalu memuat token draf, jadi tombol draf lama tidak berlaku."""
    d = draf(state, kini)
    if not d:
        return _balasan("Kirim foto atau video dengan keterangannya, atau ketik: /buat maunya apa")
    foto = sum(1 for n in d["berkas"] if n.startswith("foto_"))
    video = len(d["berkas"]) - foto
    ada = ", ".join(s for s in (f"{foto} foto" if foto else "", f"{video} video" if video else "") if s) or "tanpa berkas"
    baris = [f"Permintaan baru: {ada}."] + [f"Tidak dipakai: {x}" for x in d["ditolak"][-3:]]
    batal = ("Batal", f"b:{d['token']}:n", "pilih")
    if not d["teks"] and not d["berkas"] and not d["ditolak"]:          # /buat tanpa isi
        return _balasan("Mau buat apa? Tulis di pesan berikutnya, mis. Ujang sembunyi dari Pak Dudung.\n"
                        "Bisa juga kirim foto atau video dengan keterangannya.", [batal])
    if not d["teks"]:
        return _balasan("\n".join(baris + ["Sekarang tulis maunya apa."]), [batal])
    if _kabur(d):
        return _balasan(f"Tentang apa {tebak_bentuk(d['teks'])}nya? Tulis di pesan berikutnya, mis. Ujang sembunyi dari Pak Dudung.",
                        [batal])
    bentuk = tebak_bentuk(d["teks"])
    pilar = d["pilar"] or tebak_pilar(d["teks"])
    baris += [f"Isi: {d['teks'][:300]}", f"Bentuk: {NAMA_BENTUK[bentuk]}"]
    if bentuk == "video" and referensi.tautan_dalam(d["teks"]):
        baris.append("Tautan di dalamnya dipakai sebagai video contoh.")
    if kurang := _kurang(bentuk, foto, video):
        return _balasan("\n".join(baris + [kurang]), [batal])
    if not pilar:
        return _balasan("\n".join(baris + ["Ini untuk seri yang mana?"]),
                        [(k.title(), f"b:{d['token']}:{k}", "pilih") for k in _PILAR] + [batal])
    tombol = [("✅ Buat", f"b:{d['token']}:y", "pilih")]
    if bentuk == "video":
        tombol.append(("✅ Buat, saya pilih pembukanya", f"b:{d['token']}:h", "pilih"))
    baris.append(f"Tentang: {pilar}. Dibuat memakai kuota Claude dan tetap menunggu persetujuan Anda sebelum tayang.")
    return _balasan("\n".join(baris), tombol + [batal])


def _kurang(bentuk: str, foto: int, video: int) -> str:
    """Kenapa draf ini belum bisa dibuat (kosong = bisa)."""
    if bentuk in ("carousel", "poster") and (foto or video):
        return "Carousel dan poster didesain tanpa berkas. Untuk memakai foto Anda, minta video atau tulis \"apa adanya\"."
    if bentuk == "foto" and (video or not foto):
        return "Untuk foto apa adanya, kirim foto saja (tanpa video)."
    butuh = -(-permintaan.MIN_DETIK // permintaan.DETIK_FOTO)
    if bentuk == "video" and foto and not video and foto < butuh:
        return f"Video dari foto butuh minimal {butuh} foto. Kirim lagi, atau tulis \"apa adanya\" untuk menayangkan fotonya."
    return ""


# ---------------------------------------------------------------- buat
def buat(root: Path, state: dict, pilih_hook: bool, dari: str, pekerja_cepat=None) -> str:
    d = draf(state)
    pilar = d["pilar"] or tebak_pilar(d["teks"])
    bentuk = tebak_bentuk(d["teks"])
    berkas = [_folder(root, d["token"]) / n for n in d["berkas"]]
    if not pilar or not d["teks"] or _kabur(d) or _kurang(bentuk, sum(p.name.startswith("foto_") for p in berkas),
                                             sum(p.name.startswith("video_") for p in berkas)):
        return "Permintaannya belum lengkap."
    contoh = referensi.tautan_dalam(d["teks"]) if bentuk == "video" else None
    try:
        if contoh:                        # diambil sebelum konten dicatat: tautan gagal tidak meninggalkan baris setengah jadi
            referensi.siapkan(contoh, root)
        t = permintaan.buat(d["teks"], pilar, bentuk, bool(berkas), root, jumlah=len(berkas), pilih_hook=pilih_hook,
                            oleh=f"admin({dari})")
    except referensi.ReferensiGagal as e:
        return f"Video contoh tidak bisa diambil (Instagram sering minta login). Belum ada yang dibuat. Rincian: {str(e)[-120:]}"
    except (permintaan.PermintaanGagal, BoardError, OSError) as e:
        return f"Gagal: {e}"
    try:
        for p in berkas:
            shutil.copy(p, permintaan.tujuan_bahan(t.id, p.name, root))
        permintaan.mulai(t.id, root, oleh=f"admin({dari})")
    except (permintaan.PermintaanGagal, BoardError, OSError) as e:
        return f"{t.id} tercatat tetapi belum dikerjakan: {e}"
    finally:
        asal.catat(root, t.id, dari)
    _buang(root, state)
    (pekerja_cepat or antrean.mulai_pekerja)(root)
    lanjut = " Sesudah naskahnya jadi, saya kirim pilihan pembukanya." if pilih_hook else ""
    return f"{t.id} sedang dikerjakan (tayang {t.tanggal_tayang} {t.jam_tayang}).{lanjut} Hasilnya saya kirim ke sini."


def pilih(root: Path, data: str, state: dict, dari: str | None = None, pekerja_cepat=None):
    """Semua tombol berawalan b:."""
    if m := HOOK_RE.match(data):
        try:
            hook = permintaan.pilih_hook(m.group(1), int(m.group(2)), root)
        except (permintaan.PermintaanGagal, BoardError, OSError, ValueError) as e:
            return _balasan(str(e))
        asal.catat(root, m.group(1), dari or "telegram")
        return _balasan(f"Pembuka {m.group(1)}: \"{hook}\". Videonya diantrekan.")
    m, d = TOMBOL_RE.match(data), draf(state)
    if not m or not d or m.group(1) != d["token"]:
        return _balasan("Tombol ini sudah tidak berlaku; kirim permintaannya lagi.")
    aksi = m.group(2)
    if aksi == "n":
        _buang(root, state)
        return _balasan("Oke, tidak dibuat.")
    if aksi in _PILAR:
        d["pilar"] = aksi
        return ringkas(root, state)
    return _balasan(buat(root, state, aksi == "h", dari or "telegram", pekerja_cepat))


def teks(root: Path, pesan: str, state: dict, kini: float | None = None):
    """Balasan untuk pesan teks yang urusannya modul ini: `/buat …`, atau keterangan untuk berkas yang baru dikirim.
    None = bukan urusan modul ini."""
    s = (pesan or "").strip()
    d = draf(state, kini)
    if BUAT_RE.match(s):
        terima(root, state, None, "", s, kini)
        return ringkas(root, state, kini)
    # sesudah berkas tanpa keterangan, atau sesudah "/buat" kosong: pesan berikutnya = maunya apa (perintah tetap perintah)
    # "video promosi bangunan" = isinya; satu kata ("status") atau yang menyebut ID/minggu ("video T52-08") = perintah
    from dalang.perintah import urai

    perintahnya = urai(s) is not None and (len(s.split()) == 1 or re.search(r"\b(T\d{2}-\d{2}|W\d{1,2})\b", s, re.I))
    if d and (not d["teks"] or _kabur(d)) and s and s[0] not in "/!" and not perintahnya:
        terima(root, state, None, "", f"{d['teks']} {s}".strip(), kini)    # "reels" + jawabannya; tautan contoh ikut tersimpan
        return ringkas(root, state, kini)
    return None


def pembuka_menunggu(root: Path, terkirim: dict, platform: str | None = None, aktif: list[str] | None = None) -> list:
    """[(kunci, Balasan)] pilihan pembuka yang belum dikirim ke bot ini (juga untuk permintaan yang dibuat di Panggung)."""
    board = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    siapa, out = asal.baca(root), []
    for t in board.list(status=Status.disetujui):
        kunci = f"hook:{t.id}"
        if kunci in terkirim or not permintaan.menunggu_pembuka(t.id, root) or not asal.boleh(siapa, t.id, platform, aktif):
            continue
        opsi = permintaan.baca(t.id, root)["hook_opsi"]
        baris = [f"Pilih pembuka untuk {t.id}: {t.judul_kerja}"] + [f"{i}. {h}" for i, h in enumerate(opsi, 1)]
        out.append((kunci, _balasan("\n".join(baris), [(f"{i}. {h}"[:75], f"b:{t.id}:k{i - 1}", "pilih")
                                                        for i, h in enumerate(opsi, 1)])))
    return out
