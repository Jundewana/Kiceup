"""Perintah tetap dari Telegram dan Discord (tahap 1): admin menyuruh agen yang sudah ada.

- Hanya perintah di daftar ini; tidak ada akses ke terminal atau berkas dari chat.
- Daftarnya muncul saat mengetik / (MENU). Perintah tanpa ID menampilkan tombol pilihan konten.
- Hasil dikirim ke platform yang meminta (asal.py).
- Yang memakai kuota Claude (video, revisi) dikonfirmasi dulu lewat tombol: sekali pakai, berlaku 15 menit, dan batal
  sendiri bila keadaan kontennya sudah berubah.
- Tidak ada perintah untuk menyetujui: persetujuan hanya lewat tombol pada pesan kontennya (keputusan.py).
- `hapus` dan `pulihkan` (keputusan operator 8 Des 2026): hapus = pindah ke arsip (dalang/arsip.py), selalu dikonfirmasi
  lewat tombol, hanya lewat perintah dengan ID atau minggu yang persis; kalimat bebas tidak bisa menghapus.
"""

from __future__ import annotations

import json
import re
import secrets
import threading
import time
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from pathlib import Path

from dalang import antrean, arsip, asal, bahasa, chat, dialog, edit, gambar, ingatan, keputusan, persetujuan, progres, revisi
from dalang import brief as brief_mod
from dalang import pesan as pesan_mod
from dalang import footage as footage_mod
from dalang import footage_pakai
from dalang import konsultasi
from dalang import konten as konten_mod
from dalang import lagu_luar, naskah_suara, tambah_chat
from dalang import pelajaran as pelajaran_mod
from dalang import plan as plan_mod
from dalang.board import Board, BoardError
from dalang.panggung import tugas as tugas_mod
from dalang.schemas import WEEK_RE, Status, Task

BERLAKU = 15 * 60
KATA = ("bantuan", "help", "start", "status", "naskah", "video", "edit", "revisi", "ulang", "kirim", "hapus", "pulihkan", "tambah", "ubah", "pelajaran",
        "senin", "tanya", "batalkan", "lagu", "loloskan", "buat")
# "senin ..." atau "tanya ..." tanpa / atau ! = kalimat bebas; "batalkan ..." tanpa tanda diurai _sehari_hari
HANYA_BERTANDA = {"senin", "tanya", "batalkan", "buat"}          # "buat video ..." tanpa / = kalimat bebas
AKSI_PELAJARAN = ("tambah", "ubah", "setujui", "tolak", "matikan", "hapus", "usul")
# kata biasa yang sering memulai kalimat bebas: tanpa / dianggap perintah hanya bila diikuti ID atau minggu
PERLU_TANDA = {"tambah", "ubah", "lagu", "loloskan"}
# Daftar yang muncul saat mengetik / di Telegram dan Discord (`revisi` tetap diterima, sama dengan `edit`).
MENU = [("status", "Keadaan tiap konten minggu ini"),
        ("senin", "Susun rencana minggu baru: riset lalu rencana (ditanya dulu)"),
        ("tanya", "Tanya Dalang soal konten atau ide; hanya menjawab (kuota Claude)"),
        ("naskah", "Cepot menulis naskah, atau pakai naskah Anda sendiri (gratis)"),
        ("lagu", "Pasang, atur, atau lepas lagu YouTube di video (ditanya dulu)"),
        ("video", "Nakula membuat video (kuota Claude, ditanya dulu)"),
        ("edit", "Nakula mengubah video atau gambar (ditanya dulu)"),
        ("ulang", "Ulangi pekerjaan yang gagal"),
        ("loloskan", "Loloskan konten yang ditolak QA (tetap perlu persetujuan tayang; ditanya dulu)"),
        ("kirim", "Kirim ulang yang menunggu keputusan"),
        ("buat", "Permintaan baru sampai jadi: tulis maunya apa, atau kirim foto/video (ditanya dulu)"),
        ("tambah", "Tambah konten manual (ditanya dulu)"),
        ("ubah", "Ubah judul, jadwal, pilar, format, atau caption (ditanya dulu)"),
        ("batalkan", "Batalkan rencana minggu atau konten, juga yang sedang disusun (ditanya dulu)"),
        ("hapus", "Arsipkan satu konten atau satu minggu (ditanya dulu)"),
        ("pulihkan", "Kembalikan dari arsip (ditanya dulu)"),
        ("pelajaran", "Lihat dan atur pelajaran agen"),
        ("bantuan", "Daftar perintah dan contohnya")]
KONFIRMASI_RE = re.compile(r"^p:([0-9a-f]{8}):([yn])$")
PILIH_RE = re.compile(r"^q:(naskah|video|revisi|ulang):(T\d{2}-\d{2})$")
SUMBER_RE = re.compile(r"^v:(folder|unggah):(T\d{2}-\d{2})$")        # tombol pilihan sumber klip video footage
PEKERJAAN_RE = re.compile(r"^j:([a-z]+-[\w-]+)$")                        # tombol pilihan pekerjaan untuk dilihat progresnya
PANGGUNG = "Lihat di Panggung (di laptop): http://localhost:8766"
IKON_STATUS = {Status.direncanakan: "🟡", Status.siap_disetujui: "🟡", Status.disetujui: "🔵", Status.terjadwal: "🗓️",
               Status.tayang: "✅", Status.dievaluasi: "✅", Status.dibatalkan: "🚫", Status.revisi_edit: "✏️",
               Status.revisi_rencana: "✏️"}
# Pertanyaan progres yang jelas dikenali program (tanpa model), supaya jawabannya konsisten.
PROGRES_RE = re.compile(
    r"\bprogres|\b(sampai|sampe|nyampe|nepi)( ka)? ?(mana|dimana|di mana)\b|\b(yang|yg) tadi (gimana|gmn|kumaha)\b|"
    r"\b(udah|udh|sudah|dah|geus|tos)\b ?(jadi|beres|selesai|kelar|rengse)( (belum|blm|acan|can))? ?\??$|"
    r"\b(jadi|beres|selesai|kelar|rengse) (belum|blm|acan|can)\b", re.I)
BUKAN_PROGRES_RE = re.compile(r"\b(revisi|ubah|ganti|edit|bikin|buat|hapus|tambah|susun)", re.I)
KABARI_RE = re.compile(r"\bkabar(?:i|in+)\b|\bkasih (?:tau|tahu|kabar)\b|\bbejaan\b|\bbejakeun\b", re.I)    # "kabarin kalau beres"
SEMUA_RE = re.compile(r"\b(semua|seluruh|sadaya|kabeh)\b", re.I)
# "liat vidnya", "kirimin videonya", "mana gambarnya": minta berkas hasilnya, bukan kabar pekerjaan
_LIHAT = r"(?:li(?:at|hat)(?:in)?|tampil(?:in|kan)|tunjuk(?:in|kan)|kirim(?:in|kan)?|puter(?:in)?|tonton|tingali)"
_BENDA = r"(?:vid(?:eo|io)?|reels?|gambar|poster|carousel|hasil)(?:\s?nya|na)?"
LIHAT_RE = re.compile(
    rf"\b{_LIHAT}\b.{{0,30}}?\b{_BENDA}\b|\b{_BENDA}\b.{{0,14}}?\bmana\b|\bmana\b.{{0,8}}?\b{_BENDA}\b|"
    r"\b(?:yang|yg) T\d{2}-\d{2} mana\b|"
    rf"^(?:(?:coba|boleh|mau)\s+)?{_LIHAT}(?:\s+(?:juga|dong|donk|nya|atuh|coba|bang|euy|sih|deh))*\s*\??$|"
    r"^(?:(?:kalo|kalau|klo|terus|trus)\s+)?(?:yang|yg) (?:poster|gambar|carousel)(?:nya)?(?:\s+(?:gimana|mana|dong))?\s*\??$", re.I)
LIHAT_TOMBOL_RE = re.compile(r"^l:(T\d{2}-\d{2})$")
BUKAN_HASIL_RE = re.compile(r"\b(qa|pemeriksaan|insights?|naskah|caption|script|status|progres\w*|jadwal)\b", re.I)
# kalimat sehari-hari lain yang dijawab program (hasil simulasi obrolan 9 Des 2026): model sering salah menebaknya
URUNG_RE = re.compile(r"^(?:(?:ga|gak|g|nggak|ngga|engga|enggak|tidak|teu)\s*(?:jadi|usah)|batal(?:kan|in)?|cancel|"
                      r"(?:tolong\s+)?(?:jangan|tong)\b.*)(?:\s+(?:deh|dulu|ah|bang|dong|ya|heula))*\s*[.!]?$", re.I)
# "tolong batalkan rencana w05": harus menyebut rencana/jadwal/minggu/konten atau ID; "batalkan" saja = urung pertanyaan
BATALKAN_RE = re.compile(r"^(?:(?:tolong|coba|bang|min|mas|kang)\s+)*batal(?:in|kan)\s+"
                         r"(?P<apa>(?=.*\b(?:rencana|jadwal|minggu|week|konten|w\d{1,2}|t\d{2}-\d{2})\b).+?)[\s.!]*$", re.I)
JUGA_RE = re.compile(r"^(?:(?:yang|yg|sama|terus|trus)\s+)*(T\d{2}-\d{2})\s+(?:juga|oge)\b", re.I)
BACA_RE = re.compile(rf"\b(?:{_LIHAT}|baca(?:in)?)\b.{{0,20}}?\b(naskah|caption|script)|\b(naskah|caption|script)(?:nya)?\b.{{0,20}}?"
                     r"\b(?:apa|mana|gimana|gmn)\s*\??$", re.I)
TAYANG_RE = re.compile(r"\b(besok|isukan|hari ini|lusa)\b.*\b(tayang|upload|posting|jadwal)\w*|"
                       r"\b(tayang|upload|posting|jadwal)\w*\b.*\b(besok|isukan|hari ini|lusa)\b", re.I)
BELUM_RE = re.compile(r"\b(?:yang|yg|nu|apa aja)\b.*\b(?:belum|blm|can|acan)\b.*\b(?:jadi|beres|selesai|kelar|dibuat|rengse)\b|"
                      r"\bapa\b.*\b(?:belum|blm)\s+(?:jadi|beres|selesai|kelar)\b", re.I)
NGAPAIN_RE = re.compile(r"\b(?:ngapain|ngerjain apa|kerja apa|udah ngerjain)\b", re.I)
UNGGAH_RE = re.compile(r"\b(?:upload|aplod|unggah|posting(?:in|kan)?|tayang(?:in|kan)|publish)(?:in|kan)?\b", re.I)
BUKAN_UNGGAH_RE = re.compile(r"\b(?:vid\w*|klip|footage|folder|suara|sudah|udah|belum|kapan|apa)\b", re.I)
_UBAH = r"(?:ganti|ubah|pindah\w*|geser\w*|mundur\w*|maju\w*|undur\w*)"
JADWAL_UBAH_RE = re.compile(rf"\b{_UBAH}\b.*\b(?:jadwal|jam \d|jam tayang|tanggal \d|tgl \d|ke tanggal)|"
                            rf"\b(?:jadwal|jam tayang|tanggal tayang)(?:nya)?\b.*\b{_UBAH}\b", re.I)
JUDUL_UBAH_RE = re.compile(r"\b(?:ganti|ubah)\b.{0,12}?\bjudul", re.I)
KATA_SUARA = {"manusia": "manusia", "suara-manusia": "manusia", "voiceover": "manusia", "vo": "manusia", "tts": "tts", "edge": "tts"}
MAKS_PILIHAN = 25                                     # batas tombol dan pilihan Discord
BISA_DIREVISI = (Status.siap_disetujui, Status.terjadwal, Status.revisi_edit)
CONTOH_EDIT = """Contoh permintaan:
- latar dibuat lebih terang
- teks di layar diperbesar
- adegan pembuka dipercepat"""
# harus muat di satu pesan Discord (2000 huruf), jadi satu baris pendek per perintah
BANTUAN = """Perintah Dalang (pakai / atau !). ID = nomor konten, mis. T02-03.

🆕 BUAT KONTEN
/buat maunya apa, atau kirim foto/video + keterangan
/senin [minggu]: susun rencana seminggu
tambah MINGGU pilar format TANGGAL JAM judul

🎬 KERJAKAN
naskah ID: Cepot menulis
naskah ID ganti: teks Anda (naskah ID saran = balik ke Cepot)
video ID [folder|unggah|animasi] [suara saya]
edit ID yang diubah (sama: revisi)
lagu ID tautan-youtube [mulai 4:00] [volume +4] [utama]
lagu ID lepas
ulang ID: ulangi yang gagal
loloskan ID: loloskan yang ditolak QA

📋 LIHAT
status [minggu]
kirim: tampilkan lagi yang menunggu keputusan
/tanya pertanyaan
pelajaran

🗂️ ATUR
ubah ID judul|jadwal|pilar|format|caption nilai
/batalkan ID atau minggu
hapus ID atau minggu (masuk arsip)
pulihkan [nomor]

Tanpa ID, saya tampilkan pilihannya. Kalimat biasa juga bisa, mis. "kecilin lagunya". Yang memakai kuota atau mengubah sesuatu ditanya dulu. Persetujuan hanya lewat tombol pada pesan kontennya."""
TIDAK_PAHAM = ("Saya belum paham maksudnya. Ketik bantuan untuk daftar perintah (contoh: status, video T50-02).")
GANGGUAN_PAHAM = ("Kalimat bebas lagi tidak bisa saya baca (layanan modelnya sedang tidak tersedia). Perintah tetap masih jalan: "
                  "ketik bantuan.")
PERINTAH_DARI_AKSI = {"status": "status", "naskah": "naskah", "video": "video", "edit": "revisi", "ulang": "ulang", "kirim": "kirim"}


@dataclass(frozen=True)
class Balasan:
    teks: str
    tombol: list = field(default_factory=list)          # [(label, data, "y"|"n"|"pilih")]
    minta_catatan: str = ""                             # ID konten yang permintaan perubahannya masih ditunggu
    kartu: pesan_mod.Pesan | None = None                # bentuk kaya (embed/HTML); `teks` selalu berisi versi polosnya
    video: Path | None = None                           # lampiran yang diminta admin (pratinjau kecil)
    gambar: tuple = ()


def _kartu(p: pesan_mod.Pesan, tombol: list | None = None) -> Balasan:
    return Balasan(pesan_mod.ke_teks(p), tombol or [], kartu=p)


class _Tidak(Exception):
    """Perintah tidak bisa dijalankan; pesannya untuk admin."""


def urai(teks: str) -> tuple[str, str] | None:
    """(kata perintah, sisanya); ("?", "") untuk perintah bergaris miring yang tak dikenal; None bila bukan perintah."""
    s = re.sub(r"^(<@!?\d+>\s*)+", "", (teks or "").strip())
    if not s:
        return None
    bertanda = s[0] in "/!"
    bagian = (s[1:] if bertanda else s).split(maxsplit=1)
    kata = bagian[0].lower().split("@")[0] if bagian else ""
    if kata in KATA:
        sisa = bagian[1].strip() if len(bagian) > 1 else ""
        if kata in HANYA_BERTANDA and not bertanda:
            return None
        if kata in PERLU_TANDA and not bertanda:
            awal = sisa.split(maxsplit=1)[0].upper() if sisa else ""
            if not (revisi.ID_RE.match(awal) or WEEK_RE.match(awal)):
                return None
        if kata == "pelajaran" and not bertanda and sisa and sisa.split(maxsplit=1)[0].lower() not in AKSI_PELAJARAN:
            return None                                  # "pelajaran dari video kemarin apa?" = kalimat bebas
        return kata, sisa
    return ("?", "") if bertanda else None


def _papan(root: Path) -> Board:
    return Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")


def _tugas(root: Path, argumen: str, contoh: str) -> tuple[Task, str]:
    bagian = argumen.split(maxsplit=1)
    task_id = bagian[0].upper() if bagian else ""
    if not revisi.ID_RE.match(task_id):
        raise _Tidak(f"Beri ID tugas, mis. {contoh} T50-02.")
    try:
        t = _papan(root).get(task_id)
    except BoardError as e:
        raise _Tidak(str(e)) from None
    return t, bagian[1] if len(bagian) > 1 else ""


def _belum_dikerjakan(root: Path, task_id: str) -> None:
    job = revisi.keadaan(task_id, root)
    if job and job["status"] in ("antre", "bekerja"):
        raise _Tidak(f"{task_id} sedang dikerjakan Nakula; tunggu selesai.")


def _sidik(t: Task, root: Path) -> str:
    reel = tugas_mod.reel_path(t.id, root)
    berkas = ([reel] if reel else []) + gambar.hasil(t.id, root)
    return f"{t.status.value}|{t.judul_kerja}|" + "|".join(f"{p.stat().st_mtime_ns}:{p.stat().st_size}" for p in berkas)


# ---------------------------------------------------------------- pilihan konten
def _bisa(root: Path, kata: str, t: Task) -> bool:
    if kata == "naskah":
        return t.status == Status.disetujui
    if kata == "lagu":
        return t.format.value in tugas_mod.FORMAT_VIDEO and not t.ig_media_id and t.status != Status.dibatalkan
    if kata == "loloskan":
        job = revisi.keadaan(t.id, root)
        return not (job and job["status"] in ("antre", "bekerja")) and not persetujuan.bisa_diloloskan(t, root)
    job = revisi.keadaan(t.id, root)
    sibuk = bool(job) and job["status"] in ("antre", "bekerja")
    if kata == "video":
        return not sibuk and any(not revisi.alasan_tak_bisa_buat(t, root, s) for s in (None, *revisi.SUMBER_FOOTAGE))
    if kata == "revisi":
        return not sibuk and t.status in BISA_DIREVISI and not t.ig_media_id
    naskah = antrean.keadaan(f"naskah-{t.id}", root)
    video = tugas_mod._revisi(t, root)
    video_gagal = bool(video) and video["status"] == "gagal" and video["mode"] != "gambar"      # gambar belum ada di chat
    return bool((naskah and naskah["status"] == "gagal" and t.status == Status.disetujui) or video_gagal)


def pilihan(root: Path, kata: str) -> list[Task]:
    """Konten yang saat ini bisa dikenai perintah `kata` (naskah, video, revisi/edit, ulang); yang terbaru bila terlalu banyak."""
    kata = "revisi" if kata == "edit" else kata
    return [t for t in _papan(root).list() if _bisa(root, kata, t)][-MAKS_PILIHAN:]


def _tawarkan(root: Path, kata: str) -> Balasan:
    nama = "edit" if kata == "revisi" else kata
    daftar = pilihan(root, kata)
    if not daftar:
        apa = {"naskah": "ditulis naskahnya", "video": "dibuat videonya", "edit": "diedit", "ulang": "diulang", "loloskan": "diloloskan"}[nama]
        return Balasan(f"Tidak ada konten yang bisa {apa} sekarang. Ketik status untuk melihat keadaannya.")
    tombol = [(f"{t.id} · {t.judul_kerja}"[:60], f"q:{kata}:{t.id}", "pilih") for t in daftar]
    return Balasan(f"Pilih konten untuk {nama}, atau ketik: {nama} {daftar[0].id}", tombol)


# ---------------------------------------------------------------- perintah
def _minggu_dibahas(root: Path, state: dict, kini: float, ada: set[str]) -> str:
    """Minggu yang sedang dibicarakan: yang barusan disebut admin, lalu pekerjaan atau konten terakhir di chat ini, selain itu
    minggu terbaru di papan."""
    for siapa, teks in reversed(ingatan.riwayat(state, kini)):
        if siapa == "admin" and (m := re.search(r"\b(?:\d{4}-)?[wW]\d{1,2}\b", teks)):
            if (disebut := chat.minggu_iso(m.group(0), date.fromtimestamp(kini))) in ada:
                return disebut
    kunci = ingatan.pekerjaan_terakhir(state) or ""
    if kunci.startswith("minggu-"):
        job = antrean.keadaan(kunci, root)
        if kunci[7:] in ada or (job and job["status"] in progres.AKTIF):       # yang sedang disusun belum ada di papan
            return kunci[7:]
    if task_id := ingatan.konten_terakhir(state, kini):
        try:
            return _papan(root).get(task_id).minggu
        except BoardError:
            pass
    return max(ada, default="")


def _status(root: Path, argumen: str, state: dict, kini: float) -> Balasan:
    board = _papan(root)
    ada = {t.minggu for t in board.list()}
    minggu = argumen.upper() if WEEK_RE.match(argumen.upper()) else _minggu_dibahas(root, state, kini, ada)
    if not minggu:
        return Balasan("Papan tugas masih kosong.")
    baris = []
    for t in tugas_mod.hitung(root, minggu, board=board)["tugas"]:
        kerja = [("naskah", t["pekerjaan"])] if t["pekerjaan"] else []
        if t["revisi"]:
            kerja.append(({"buat": "video", "gambar": "gambar"}.get(t["revisi"]["mode"], "revisi"), t["revisi"]))
        rinci = "; ".join(f"{nama}: " + ("menunggu giliran" if j["status"] == "antre" else
                                         "gagal" if j["status"] == "gagal" else j["tahap"]) for nama, j in kerja)
        asli = board.get(t["id"])
        baris.append(f"{IKON_STATUS.get(asli.status, '▫️')} {t['id']} · {keputusan._jadwal(asli)} · {asli.pilar.value} · "
                     f"{asli.format.value} · {asli.status.value}" + (f" ({rinci})" if rinci else ""))
    if not baris:
        return Balasan(f"Minggu {minggu} belum punya konten.")
    ringkas = ", ".join(f"{k}: {v}" for k, v in board.summary(minggu).items())
    menunggu = any(t.status in (Status.direncanakan, Status.siap_disetujui) for t in board.list(minggu=minggu))
    return _kartu(pesan_mod.Pesan(f"Minggu {minggu}", (*baris, f"Ringkas: {ringkas}"), "tunggu" if menunggu else "info", PANGGUNG))


def _naskah(root: Path, task_id: str, state: dict, pekerja_cepat, dari: str | None) -> Balasan:
    try:
        job = antrean.antrekan("naskah", task_id, root)
        if dari:
            asal.catat(root, task_id, dari)
        (pekerja_cepat or antrean.mulai_pekerja)(root)
    except (antrean.AntreanGagal, OSError) as e:
        raise _Tidak(str(e)) from None
    ditunggu = state.setdefault("ditunggu", [])
    if job["kunci"] not in ditunggu:
        ditunggu.append(job["kunci"])
    ingatan.catat_pekerjaan(state, job["kunci"], time.time())
    ingatan.catat_konten(state, task_id, time.time())
    return Balasan(f"Cepot mengerjakan naskah {task_id}, lalu Yudistira memeriksanya. Saya kabari bila selesai.")


def _minta(root: Path, state: dict, jenis: str, t: Task, catatan: str, kini: float, sumber: str | None = None,
           suara: str | None = None, gaya: str | None = None) -> Balasan:
    daftar = state.setdefault("konfirmasi", {})
    for lama in [k for k, v in daftar.items() if v["sampai"] < kini]:
        del daftar[lama]
    token = secrets.token_hex(4)
    daftar[token] = {"jenis": jenis, "id": t.id, "catatan": catatan, "sidik": _sidik(t, root), "sampai": kini + BERLAKU,
                     "sumber": sumber, "suara": suara, "gaya": gaya}
    benda = "gambar " if t.format.value in gambar.FORMAT_GAMBAR else ""
    apa = (f"Nakula membuat video {t.id}: {t.judul_kerja}" if jenis == "video" else
           f"Nakula merevisi {benda}{t.id}: \"{catatan}\"")
    if jenis == "video" and not (sumber and sumber != "animasi"):                 # animasi: sebut gaya visual yang akan dipakai
        nama = gaya or edit.calon_gaya(t.id, root)
        apa += ("\nSebagai animasi (tanpa footage)." if sumber == "animasi" else "") + \
            f"\nGaya visual: {edit.daftar_gaya(root).get(nama, {}).get('nama', nama)}" + (" (pilihan Anda)" if gaya else " (bergilir otomatis)")
    if jenis == "revisi" and gaya:
        apa += f"\nGaya visual diganti ke {edit.daftar_gaya(root).get(gaya, {}).get('nama', gaya)}: tampilan ditulis ulang, narasi tetap."
    if jenis == "video" and sumber and sumber != "animasi":
        suara = suara or revisi.suara_bawaan(t.id, root, sumber)
        rekaman = footage_pakai.rekaman_suara(t.id, root)
        apa += (f"\nDari footage asli: {'klip stok yang belum terpakai (footage/INDEX.csv)' if sumber == 'folder' else f'klip unggahan Anda (footage/masuk/{t.id}/)'}"
                f"\nSuara: {f'rekaman Anda ({rekaman.name})' if suara == 'manusia' and rekaman else 'Edge TTS dari naskah'}"
                "\nKlip yang dipakai tidak bisa dipakai lagi untuk konten lain.")
    if jenis == "revisi" and t.status == Status.terjadwal:
        apa += "\nJadwal tayangnya ditarik dan perlu disetujui lagi."
    return Balasan(f"{apa}\nMemakai kuota Claude Pro, kira-kira 5 sampai 10 menit. Jalankan?",
                   [("▶️ Jalankan", f"p:{token}:y", "y"), ("Batal", f"p:{token}:n", "n")])


def _opsi_video(sisa: str) -> tuple[str | None, str | None, bool]:
    """Kata sesudah ID pada `video ID ...` → (sumber footage, suara, animasi eksplisit)."""
    teks = sisa.lower()
    kata = [k.strip(",.") for k in teks.split()]
    suara = (next((KATA_SUARA[k] for k in kata if k in KATA_SUARA), None)
             or ("manusia" if re.search(r"suara (saya|sendiri|anda|manusia|asli)|voice ?over|rekaman", teks) else None)
             or ("tts" if re.search(r"suara (otomatis|robot|komputer|ai)|text to speech", teks) else None))
    return (next((k for k in kata if k in revisi.SUMBER_FOOTAGE), None), suara, "animasi" in kata)


def _video(root: Path, argumen: str, state: dict, kini: float) -> Balasan:
    t, sisa = _tugas(root, argumen, "video")
    _belum_dikerjakan(root, t.id)
    sumber, suara, animasi = _opsi_video(sisa)
    if sumber is None and not animasi and "[produksi: footage]" in (t.catatan or ""):
        # direncanakan footage asli: jangan diam-diam animasi; tanya klipnya dari mana
        alasan = {s: revisi.alasan_tak_bisa_buat(t, root, s) for s in revisi.SUMBER_FOOTAGE}
        siap = [s for s, a in alasan.items() if not a]
        if not siap:
            raise _Tidak(f"{t.id} direncanakan memakai footage asli, tetapi belum bisa dibuat:\n- folder: {alasan['folder']}\n"
                         f"- unggah: {alasan['unggah']}\nTambah klip, atau buat animasi: video {t.id} animasi")
        nama = {"folder": "Dari folder stok", "unggah": "Saya unggah klip"}
        return Balasan(f"{t.id} direncanakan memakai footage asli. Klip diambil dari mana?\n"
                       + "\n".join(f"- {nama[s].lower()}: " + ("siap" if s in siap else alasan[s]) for s in revisi.SUMBER_FOOTAGE)
                       + (f"\nUnggahan: taruh video (dan audio voice over bila ada) di footage/masuk/{t.id}/." if "unggah" not in siap else "")
                       + f"\nAtau ketik: video {t.id} folder | unggah | animasi",
                       [(nama[s], f"v:{s}:{t.id}", "pilih") for s in siap])
    if animasi:
        sumber, suara = "animasi", None                 # diminta animasi: boleh walau rencananya footage
    gaya = edit.kenali_gaya(sisa, root)
    if gaya and sumber not in (None, "animasi"):
        raise _Tidak(f"{t.id}: gaya visual hanya untuk video animasi, bukan footage asli.")
    if alasan := revisi.alasan_tak_bisa_buat(t, root, sumber, suara or "tts"):
        raise _Tidak(f"{t.id}: {alasan}.")
    return _minta(root, state, "video", t, "", kini, sumber, suara if sumber else None, gaya)


def _revisi(root: Path, argumen: str, state: dict, kini: float) -> Balasan:
    t, catatan = _tugas(root, argumen, "revisi")
    catatan = " ".join(catatan.split())[:persetujuan.MAKS_CATATAN]
    if t.status not in BISA_DIREVISI:
        raise _Tidak(f"{t.id} berstatus {t.status.value}; revisi hanya untuk video yang sudah jadi.")
    if t.ig_media_id:
        raise _Tidak(f"{t.id} sudah diunggah; tidak bisa ditarik untuk direvisi.")
    _belum_dikerjakan(root, t.id)
    gaya = edit.kenali_gaya(catatan, root) if t.format.value in edit.FORMAT_ANIMASI else None     # "gaya kertas", "neon-malam", ...
    if gaya and revisi.video_footage(t.id, root):
        raise _Tidak(f"{t.id} video footage asli; gaya visual hanya untuk video animasi.")
    if not catatan:
        return Balasan(f"Apa yang perlu diubah pada {t.id}? Tulis permintaannya, atau ketik: edit {t.id} permintaan Anda\n\n"
                       f"{CONTOH_EDIT}", minta_catatan=t.id)
    return _minta(root, state, "revisi", t, catatan, kini, gaya=gaya)


def _ulang(root: Path, argumen: str, state: dict, kini: float, pekerja_cepat, dari: str | None) -> Balasan:
    t, _ = _tugas(root, argumen, "ulang")
    naskah = antrean.keadaan(f"naskah-{t.id}", root)
    if naskah and naskah["status"] == "gagal" and t.status == Status.disetujui:
        return _naskah(root, t.id, state, pekerja_cepat, dari)
    video = tugas_mod._revisi(t, root)
    if not video or video["status"] != "gagal":
        return Balasan(f"Untuk {t.id} tidak ada pekerjaan yang gagal.")
    if video["mode"] == "buat":
        return _video(root, t.id, state, kini)
    if video["mode"] == "gambar":
        return Balasan(f"Pembuatan gambar {t.id} diulang lewat Panggung; perintah chat untuk gambar belum ada.")
    if (video.get("pesan") or "").startswith("TIDAK BISA"):
        return Balasan(f"Permintaan {t.id} ditolak Nakula: {video['pesan'][:300]}\nUbah permintaannya: /edit {t.id} permintaan baru")
    return _revisi(root, f"{t.id} {video.get('catatan') or ''}", state, kini)


def _kirim(root: Path, state: dict, dari: str | None) -> Balasan:
    terkirim = state.setdefault("terkirim", {})
    for kunci in [k for k in terkirim if k.startswith(("rencana:", "tayang:"))]:
        del terkirim[kunci]
    daftar = keputusan.daftar_menunggu(root)
    for item in daftar if dari else []:
        asal.catat(root, item.id, dari)
    return Balasan(f"{len(daftar)} konten yang menunggu keputusan dikirim ulang." if daftar else "Tidak ada yang menunggu keputusan.")


# ---------------------------------------------------------------- pelajaran agen
CARA_PELAJARAN = ("pelajaran tambah <kreatif|racik|perencana|riset> kalimat\npelajaran setujui ID · tolak ID · matikan ID · hapus ID\n"
                  "pelajaran ubah ID kalimat baru\npelajaran usul (rangkum dari keputusan Anda)")


def _daftar_pelajaran(root: Path) -> str:
    baris = []
    for status, judul in (("aktif", "AKTIF (dipakai agen)"), ("usulan", "USULAN (belum dipakai)")):
        isi = [p for p in pelajaran_mod.baca(root) if p.get("status") == status]
        if isi:
            baris.append(judul)
            baris += [f"{p['id']} [{p['agen']}] {p['teks']}"
                      + ("" if p["agen"] in pelajaran_mod.DIPAKAI else " (agen belum disambungkan)") for p in isi[-15:]]
    return "\n".join(baris or ["Belum ada pelajaran."]) + "\n\n" + CARA_PELAJARAN


def _pelajaran(root: Path, argumen: str, state: dict, kini: float) -> Balasan:
    b = argumen.split(maxsplit=2)
    if not b:
        return Balasan(_daftar_pelajaran(root))
    aksi = b[0].lower()
    if aksi == "usul":
        try:
            baru = pelajaran_mod.usulkan(None, root)
        except pelajaran_mod.PelajaranGagal as e:
            raise _Tidak(str(e)) from None
        return Balasan((f"{len(baru)} usulan baru.\n\n" if baru else "Tidak ada usulan baru.\n\n") + _daftar_pelajaran(root))
    if aksi not in AKSI_PELAJARAN or len(b) < (2 if aksi in ("setujui", "tolak", "matikan", "hapus") else 3):
        return Balasan(CARA_PELAJARAN)
    try:
        if aksi == "tambah":
            agen, teks = pelajaran_mod._sah(b[1], b[2])
            isi, tanya = {"aksi": aksi, "agen": agen, "teks": teks}, f"Tambah pelajaran untuk {agen} (langsung aktif):\n\"{teks}\""
        else:
            p = pelajaran_mod.cari(b[1], root)
            isi = {"aksi": aksi, "pid": p["id"], "sidik": f"{p['status']}|{p['teks']}"}
            if aksi == "ubah":
                _, isi["teks"] = pelajaran_mod._sah(p["agen"], b[2])
                tanya = f"Ubah {p['id']} [{p['agen']}]\nlama: {p['teks']}\nbaru: {isi['teks']}"
            else:
                akibat = {"setujui": "Aktifkan", "tolak": "Tolak", "matikan": "Matikan (kembali jadi usulan)", "hapus": "Hapus"}[aksi]
                tanya = f"{akibat} {p['id']} [{p['agen']}]\n\"{p['teks']}\""
    except pelajaran_mod.PelajaranGagal as e:
        raise _Tidak(str(e)) from None
    return _tanya(state, kini, {"jenis": "pelajaran", "id": isi.get("pid", "pelajaran"), "isi": isi}, tanya + "\nJalankan?", "✅ Ya")


def _jalankan_pelajaran(root: Path, isi: dict) -> str:
    try:
        if isi["aksi"] == "tambah":
            p = pelajaran_mod.tambah(isi["agen"], isi["teks"], root)
            return f"{p['id']} aktif untuk {p['agen']}."
        p = pelajaran_mod.cari(isi["pid"], root)
        if f"{p['status']}|{p['teks']}" != isi["sidik"]:
            return f"{p['id']} sudah berubah sejak ditanyakan; kirim perintahnya lagi."
        if isi["aksi"] == "ubah":
            pelajaran_mod.ubah(p["id"], root, teks=isi["teks"])
            return f"{p['id']} diubah."
        status = {"setujui": "aktif", "tolak": "ditolak", "matikan": "usulan", "hapus": "dihapus"}[isi["aksi"]]
        pelajaran_mod.putuskan(p["id"], status, root)
        return f"{p['id']}: {status}."
    except (pelajaran_mod.PelajaranGagal, OSError) as e:
        return f"Gagal: {e}"


# ---------------------------------------------------------------- tambah & ubah konten
CARA_TAMBAH = ("Tulis: tambah MINGGU pilar format TANGGAL JAM judul\nContoh: tambah 2027-W02 skit poster 2027-01-17 10:00 Ujang nyuci pakai sampo\n"
               "Video dari footage asli: akhiri dengan #footage (format reels_broll atau story).")
CARA_UBAH = ("Tulis: ubah ID judul|jadwal|pilar|format|caption|hashtag nilai\nContoh: ubah T02-03 jadwal 2027-01-14 19:00\n"
             "ubah T02-03 judul Mang Galon curhat tengah malam")


def _tambah(root: Path, argumen: str, state: dict, kini: float) -> Balasan:
    b = argumen.split(maxsplit=5)
    if len(b) < 6:
        return Balasan(CARA_TAMBAH)
    judul, cara = b[5].strip(), "animasi"
    if m := re.search(r"\s*#(footage|animasi)$", judul, re.I):             # di ujung supaya kata "footage" di judul tidak termakan
        judul, cara = judul[:m.start()].strip(), m.group(1).lower()
    isi = {"minggu": b[0], "pilar": b[1], "format": b[2], "tanggal": b[3], "jam": b[4], "judul": judul, "cara": cara}
    try:
        t = konten_mod.tambah(b[0], b[1], b[2], b[3], b[4], judul, "chat", root, periksa_saja=True, cara=cara)
    except konten_mod.KontenGagal as e:
        raise _Tidak(str(e)) from None
    ingatan.catat_konten(state, t.id, kini)                         # "bikinin naskahnya" sesudah ini = konten baru itu
    return _tanya(state, kini, {"jenis": "tambah", "id": t.id, "isi": isi},
                  f"Tambah {t.id} ({t.minggu}): {t.format.value}, pilar {t.pilar.value}, {t.tanggal_tayang} {t.jam_tayang}\n"
                  f"\"{t.judul_kerja}\"\n"
                  + ("Videonya dari footage asli (bukan animasi).\n" if cara == "footage" else "")
                  + "Masuk sebagai Direncanakan. Jalankan?", "➕ Tambah")


def _ubah_konten(root: Path, argumen: str, state: dict, kini: float) -> Balasan:
    b = argumen.split(maxsplit=2)
    if len(b) < 3:
        return Balasan(CARA_UBAH)
    task_id, apa, nilai = b[0].upper(), b[1].lower(), b[2].strip()
    if apa == "jadwal":
        bagian = nilai.split()
        if len(bagian) != 2:
            return Balasan(f"Jadwal ditulis tanggal dan jam, mis. ubah {task_id} jadwal 2027-01-14 19:00")
        isi = {"tanggal": bagian[0], "jam": bagian[1]}
    elif apa in ("judul", "pilar", "format", "caption", "hashtag", "tanggal", "jam"):
        isi = {apa: nilai}
    else:
        return Balasan(CARA_UBAH)
    try:
        r = konten_mod.periksa_ubah(task_id, isi, root)
    except konten_mod.KontenGagal as e:
        raise _Tidak(str(e)) from None
    baris = [f"Ubah {r['id']} ({r['status_lama']} → {r['status_baru']}):"]
    baris += [f"- {k}: {v[:300]}" for k, v in r["perubahan"].items()]
    return _tanya(state, kini, {"jenis": "ubah", "id": r["id"], "isi": isi, "sidik": _sidik_ubah(r)},
                  "\n".join(baris + r["akibat"]) + "\nJalankan?", "✏️ Ubah")


def _sidik_ubah(r: dict) -> str:
    return f"{r['status_lama']}|{r['status_baru']}|" + "|".join(f"{k}={v}" for k, v in sorted(r["perubahan"].items()))


def _jalankan_konten(root: Path, isi: dict, dari: str | None) -> str:
    oleh = f"admin({dari or 'chat'})"
    d = isi["isi"]
    try:
        if isi["jenis"] == "tambah":
            if konten_mod.id_baru(d["minggu"].upper(), root) != isi["id"]:
                return "Papan sudah berubah sejak ditanyakan; kirim perintahnya lagi."
            t = konten_mod.tambah(d["minggu"], d["pilar"], d["format"], d["tanggal"], d["jam"], d["judul"], oleh, root,
                                  cara=d.get("cara", "animasi"))
            return f"{t.id} ditambahkan. Tombol persetujuannya dikirim terpisah."
        if _sidik_ubah(konten_mod.periksa_ubah(isi["id"], d, root)) != isi["sidik"]:
            return f"Keadaan {isi['id']} sudah berubah sejak ditanyakan; kirim perintahnya lagi."
        r = konten_mod.ubah(isi["id"], d, oleh, root)
        return f"{r['id']} diubah. " + " ".join(r["akibat"])
    except (konten_mod.KontenGagal, BoardError, OSError) as e:
        return f"Gagal: {e}"


# ---------------------------------------------------------------- lagu & naskah admin (17 Des 2026)
URL_YT_RE = re.compile(r"https?://(?:www\.|m\.|music\.)?(?:youtube\.com|youtu\.be)/\S+", re.I)
LAGU_KATA_RE = re.compile(r"\b(?:lagu|musik|backsound|bgm|instrumen\w*)(?:\s?nya|na)?\b", re.I)
LEPAS_LAGU_RE = re.compile(r"\b(?:lepas|copot|cabut|hapus|buang|ilangin|hilangkan)\w*\b", re.I)
KECIL_RE = re.compile(r"\b(?:kecil|pelan|lirih|turun|kurang)\w*\b", re.I)
BESAR_RE = re.compile(r"\b(?:gede|besar|keras|kenceng|kencang|naik)\w*\b", re.I)
BUKAN_UTAMA_RE = re.compile(r"\b(?:bukan|tanpa|jangan|gak|ga|tidak|matikan)\s+(?:jadi\s+)?(?:suara\s+)?utama\b|\bnarasi(?:nya)?\s+(?:tetap|kedengeran|terdengar)\b",
                            re.I)
UTAMA_RE = re.compile(r"\butama\b|\bnarasi(?:nya)?\s+(?:dibuang|dimatiin|dimatikan|diilangin|gak usah)\b", re.I)
LANGKAH_VOLUME = 4.0                                    # "kecilin lagunya" tanpa angka
CARA_LAGU = ("Tulis: lagu ID tautan-youtube [mulai 4:00] [volume +4] [utama]\nContoh: lagu T52-08 https://youtu.be/abc123 mulai 4:00 volume -2\n"
             "Atur yang sudah ada: lagu T52-08 volume +3 · lagu T52-08 utama · lagu T52-08 bukan utama · lagu T52-08 lepas")
GANTI_NASKAH_RE = re.compile(r"\b(?:ganti|ubah|pakai|pake|pakek)\b.{0,25}?\b(?:naskah|narasi|script|skrip|voice ?over|vo)(?:\s?nya)?\b", re.I)


def _mulai_lagu(s: str) -> float | None:
    """"mulai 4:00", "mulai menit 4", "dari detik 90", "mulai 2 menit" → detik; None bila tidak disebut."""
    if m := re.search(r"\b(?:mulai|dari|start)\s+(?:di\s+|menit\s+|detik\s+)?(?:ke\s*)?(\d{1,3}):(\d{2})\b", s, re.I):
        return int(m.group(1)) * 60 + int(m.group(2))
    if m := re.search(r"\b(?:mulai|dari|start)\s+(?:di\s+)?menit\s*(?:ke\s*)?(\d+(?:[.,]\d+)?)", s, re.I):
        return round(float(m.group(1).replace(",", ".")) * 60, 1)
    if m := re.search(r"\b(?:mulai|dari|start)\s+(?:di\s+)?(?:detik\s*(?:ke\s*)?)?(\d+(?:[.,]\d+)?)\s*(menit|mnt|m\b)?", s, re.I):
        n = float(m.group(1).replace(",", "."))
        return round(n * 60, 1) if m.group(2) else n
    return None


def _volume_lagu(s: str, sekarang: float) -> float | None:
    if m := re.search(r"\b(?:volume|vol)(?:nya)?\s*(?:jadi\s*)?([+-]?\s?\d{1,2})\s*(?:db)?\b", s, re.I):
        return float(m.group(1).replace(" ", ""))
    if KECIL_RE.search(s) and not BESAR_RE.search(s):
        return max(-lagu_luar.VOLUME_MAKS, sekarang - LANGKAH_VOLUME)
    if BESAR_RE.search(s) and not KECIL_RE.search(s):
        return min(lagu_luar.VOLUME_MAKS, sekarang + LANGKAH_VOLUME)
    return None


def _utama_lagu(s: str) -> bool | None:
    if BUKAN_UTAMA_RE.search(s):
        return False
    return True if UTAMA_RE.search(s) else None


def _tugas_video(root: Path, task_id: str) -> Task:
    t = _papan(root).get(task_id)
    if t.format.value not in tugas_mod.FORMAT_VIDEO:
        raise _Tidak(f"{t.id} berformat {t.format.value}; lagu hanya untuk video.")
    return t


def _loloskan(root: Path, argumen: str, state: dict, kini: float) -> Balasan:
    """Pengecualian admin: loloskan konten yang ditolak QA. Selalu ditanya dulu; sesudahnya tetap menunggu persetujuan tayang."""
    t, _ = _tugas(root, argumen, "loloskan")
    _belum_dikerjakan(root, t.id)
    if alasan := persetujuan.bisa_diloloskan(t, root):
        return Balasan(f"{t.id} belum bisa diloloskan: {bahasa.rapikan(alasan)}")
    return _tanya(state, kini, {"jenis": "loloskan", "id": t.id},
                  f"Loloskan {t.id} walau Yudistira menolaknya? Konten tetap menunggu persetujuan tayang Anda; alasan penolakannya tetap tercatat.",
                  "Loloskan")


def _lagu(root: Path, argumen: str, state: dict, kini: float) -> Balasan:
    bagian = argumen.split(maxsplit=1)
    if not bagian or not revisi.ID_RE.match(bagian[0].upper()):
        return Balasan(CARA_LAGU)
    t = _tugas_video(root, bagian[0].upper())
    return _rencana_lagu(root, t, bagian[1] if len(bagian) > 1 else "", state, kini)


def _rencana_lagu(root: Path, t: Task, sisa: str, state: dict, kini: float) -> Balasan:
    """Pahami permintaan lagu (perintah atau kalimat biasa), lalu tanya dulu; tidak ada yang berubah sebelum tombol ditekan."""
    s = " ".join(sisa.split())
    url = (m.group(0).rstrip(".,)") if (m := URL_YT_RE.search(s)) else None)
    s = URL_YT_RE.sub(" ", s)
    s = ingatan.ID_RE.sub(" ", s)
    ada = lagu_luar.info(t.id, root)
    ingatan.catat_konten(state, t.id, kini)
    if t.ig_media_id:
        raise _Tidak(f"{t.id} sudah diunggah; lagunya tidak bisa diganti lagi.")
    if LEPAS_LAGU_RE.search(s) and not url:
        if not ada:
            return Balasan(f"{t.id} belum punya lagu.")
        return _tanya(state, kini, {"jenis": "lagu", "id": t.id, "aksi": "lepas"},
                      f"Lepas lagu \"{ada['judul'] or ada['url']}\" dari {t.id}? Video kembali ke suara aslinya. Jalankan?", "🔇 Lepas lagu")
    mulai, utama = _mulai_lagu(s), _utama_lagu(s)
    volume = _volume_lagu(s, float((ada or {}).get("volume", 0.0)))
    if url is None and mulai is None and volume is None and utama is None:
        if not ada:
            return Balasan(f"{t.id} belum punya lagu.\n{CARA_LAGU}")
        return Balasan(f"Lagu {t.id}: {ada['judul'] or ada['url']}\nMulai detik {ada['mulai']:g}, volume {ada['volume']:+g} dB"
                       + (", jadi suara utama" if ada["utama"] else "") + "\n"
                       + ("Sudah terpasang di video." if ada["dipasang"] else "Dipasang otomatis sesudah video dirender." if ada["menunggu_video"]
                          else "Belum terpasang di video yang sekarang.")
                       + (f"\nPemasangan terakhir gagal: {bahasa.rapikan(ada['galat'])}" if ada.get("galat") and not ada["dipasang"] else ""))
    if url is None and not ada:
        return Balasan(f"Tempel tautan YouTube lagunya dulu.\n{CARA_LAGU}")
    try:
        if url:
            lagu_luar.tautan_sah(url)
        if mulai is not None and not 0 <= mulai <= lagu_luar.MAKS_MULAI:
            raise lagu_luar.LaguGagal(f"Detik mulai lagu harus antara 0 dan {lagu_luar.MAKS_MULAI}.")
        if volume is not None and abs(volume) > lagu_luar.VOLUME_MAKS:
            raise lagu_luar.LaguGagal(f"Volume digeser paling jauh {lagu_luar.VOLUME_MAKS:g} dB ke bawah atau ke atas.")
    except lagu_luar.LaguGagal as e:
        raise _Tidak(str(e)) from None
    if (job := revisi.keadaan(t.id, root)) and job["status"] in ("antre", "bekerja"):
        raise _Tidak(f"{t.id} sedang dikerjakan Nakula; atur lagunya sesudah selesai.")
    ada_video = tugas_mod.reel_path(t.id, root) is not None
    baris = [f"Lagu untuk {t.id}:", f"- tautan: {url}" if url else f"- lagu: {ada['judul'] or ada['url']}"]
    if mulai is not None:
        baris.append(f"- mulai dari detik {mulai:g} lagu")
    if volume is not None:
        baris.append(f"- volume {volume:+g} dB dari bawaan" + (" (lebih kecil)" if volume < float((ada or {}).get('volume', 0)) else
                                                               " (lebih besar)" if volume > float((ada or {}).get('volume', 0)) else ""))
    if utama is not None:
        baris.append("- jadi suara utama: narasi tidak terdengar, gambar mengikuti ketukan" if utama else "- narasi tetap terdengar, lagu di belakangnya")
    baris.append("Dipasang ke video sekarang (mengunduh bisa 1-2 menit); saya kabari bila selesai." if ada_video
                 else "Video belum dibuat: lagunya ditetapkan dulu, lalu dipasang otomatis sesudah render.")
    baris.append("Hak cipta lagunya tanggung jawab Anda. Jalankan?")
    return _tanya(state, kini, {"jenis": "lagu", "id": t.id, "aksi": "pasang", "url": url, "mulai": mulai, "volume": volume, "utama": utama},
                  "\n".join(baris), "🎵 Pasang lagu" if ada_video else "🎵 Tetapkan lagu")


def _latar(kerja) -> None:
    """Pemasangan lagu bisa lebih lama dari batas jawaban tombol Discord (3 detik): dikerjakan di belakang (tes menggantinya)."""
    threading.Thread(target=kerja, daemon=True).start()


def _jalankan_lagu(root: Path, isi: dict, state: dict) -> str:
    task_id = isi["id"]
    if isi["aksi"] == "lepas":
        try:
            lagu_luar.lepas(task_id, root)
        except (lagu_luar.LaguGagal, OSError) as e:
            return f"Gagal: {e}"
        return f"Lagu {task_id} dilepas; video kembali ke suara aslinya."
    kw = {k: isi[k] for k in ("mulai", "volume", "utama") if isi.get(k) is not None}
    if tugas_mod.reel_path(task_id, root) is None:                      # rencana: hanya dicatat, cepat
        try:
            lagu_luar.pasang(task_id, isi.get("url"), root=root, **kw)
        except (lagu_luar.LaguGagal, OSError) as e:
            return f"Gagal: {e}"
        return f"Lagu {task_id} ditetapkan. Dipasang otomatis sesudah videonya dirender."

    def kerja() -> None:
        try:
            s = lagu_luar.pasang(task_id, isi.get("url"), root=root, **kw)
            kabar = f"🎵 Lagu \"{s.get('judul') or 'pilihan Anda'}\" terpasang di {task_id}. Ketik: liat video {task_id}"
        except Exception as e:                                          # noqa: BLE001 - apa pun alasannya, admin perlu tahu
            kabar = f"Lagu {task_id} gagal dipasang: {bahasa.rapikan(str(e))}"
        state.setdefault("kabar", []).append(kabar)

    _latar(kerja)
    return f"Memasang lagu ke {task_id}. Saya kabari bila selesai."


def _naskah_admin(root: Path, task_id: str, sisa: str, state: dict, kini: float) -> Balasan | None:
    """`naskah ID ganti: ...`, `naskah ID saran`, `naskah ID lihat`. None = perintah naskah biasa (Cepot menulis)."""
    m = re.match(r"^(ganti|ubah|pakai|pake|tulis|saran|cepot|lihat|liat|baca)\b\s*(?:jadi|dengan|ini)?\s*[:\-]?\s*", sisa, re.I | re.S)
    if not m:
        return None
    kata, teks = m.group(1).lower(), sisa[m.end():].strip()
    if kata in ("lihat", "liat", "baca"):
        return _baca_naskah(root, task_id, "naskah")
    if kata in ("saran", "cepot"):
        if a := naskah_suara.alasan(task_id, root):
            raise _Tidak(f"Naskah {task_id} tidak bisa diubah: {a}.")
        return _tanya(state, kini, {"jenis": "naskah_admin", "id": task_id, "aksi": "saran"},
                      f"Kembalikan naskah {task_id} ke saran Cepot? Naskah Anda tidak dipakai lagi. Jalankan?", "↩️ Pakai saran")
    if not teks:
        state["tunggu_naskah"] = {"id": task_id, "sampai": kini + BERLAKU}
        return Balasan(f"Kirim naskah {task_id} di pesan berikutnya (3 sampai {naskah_suara.MAKS_KATA} kata, kalimat yang diucapkan di video). "
                       "Ketik batal untuk urung.")
    return _ganti_naskah(root, task_id, teks, state, kini)


def _ganti_naskah(root: Path, task_id: str, teks: str, state: dict, kini: float) -> Balasan:
    teks = dialog.rapikan(teks.strip().strip("\"“”'"), root)
    ingatan.catat_konten(state, task_id, kini)
    if tugas_mod.reel_path(task_id, root) is not None:                # video sudah ada: naskahnya hanya bisa diganti lewat revisi
        catatan = f"Ganti narasi persis menjadi naskah ini, jangan diubah: {teks}"
        if len(catatan) <= persetujuan.MAKS_CATATAN:                    # naskah pendek: minta Nakula lewat revisi (ditanya dulu)
            return _revisi(root, f"{task_id} {catatan}", state, kini)
        raise _Tidak(f"Video {task_id} sudah dibuat, jadi naskahnya ikut terkunci di video. Naskah sepanjang ini belum bisa lewat revisi "
                     f"(maks {persetujuan.MAKS_CATATAN} huruf): ringkas, atau minta per bagian, mis. edit {task_id} ganti kalimat penutup jadi ...")
    if a := naskah_suara.alasan(task_id, root):
        raise _Tidak(f"Naskah {task_id} tidak bisa diubah: {a}.")
    n = len(dialog.ucapan(teks, root).split())
    if not naskah_suara.MIN_KATA <= n <= naskah_suara.MAKS_KATA:
        raise _Tidak(f"Naskahnya {n} kata; harus {naskah_suara.MIN_KATA} sampai {naskah_suara.MAKS_KATA} kata.")
    cek = naskah_suara.periksa(teks, root, task_id)
    baris = [f"Naskah {task_id} diganti dengan tulisan Anda (±{cek['detik']} detik):", f"\"{teks[:900]}\""]
    if cek["peringatan"]:
        baris += ["", "Perhatian, kemungkinan ditolak Yudistira:"] + [f"- {p}" for p in cek["peringatan"]]
    baris.append("Dikunci: Nakula tidak mengubahnya, caption ikut naskah ini. Simpan?")
    return _tanya(state, kini, {"jenis": "naskah_admin", "id": task_id, "aksi": "simpan", "teks": teks}, "\n".join(baris), "📝 Simpan naskah")


def _jalankan_naskah_admin(root: Path, isi: dict) -> str:
    try:
        if isi["aksi"] == "saran":
            naskah_suara.pakai_saran(isi["id"], root)
            return f"Naskah {isi['id']} kembali ke saran Cepot."
        naskah_suara.simpan(isi["id"], isi["teks"], root)
    except (naskah_suara.NaskahGagal, OSError) as e:
        return f"Gagal: {e}"
    return f"Naskah {isi['id']} disimpan dan dikunci. Buat videonya: /video {isi['id']}"


def _di_arsip(root: Path, task_id: str) -> bool:
    return any(task_id in (a.get("konten") or []) for a in arsip.daftar(root))


def _galat_papan(root: Path, pesan: str) -> str:
    """"Tugas T52-08 tidak ada di papan tugas." → jelaskan bila konten itu sudah dihapus ke arsip."""
    if (m := re.search(r"\b(T\d{2}-\d{2})\b tidak ada", pesan)) and _di_arsip(root, m.group(1)):
        tid = m.group(1)
        return (f"{tid} sudah dihapus (ada di arsip). Kembalikan dengan /pulihkan, atau buat konten baru, mis. "
                f"\"tambah konten w{tid[1:3]} poster skit soal ...\" (nomornya baru, {tid} tetap dicadangkan untuk arsip).")
    return pesan


def _tambah_bebas(root: Path, teks: str, state: dict, kini: float, awal: bool) -> Balasan | None:
    """Konten baru dari kalimat biasa. `awal` = pesan pertama (harus terdengar seperti minta konten baru); selain itu balasan atas
    pertanyaan draf. None = bukan itu."""
    hari = date.fromtimestamp(kini)
    draf = state.get("tambah_draf") if not awal else None
    if awal:
        if not (tambah_chat.MINTA_RE.search(teks) or tambah_chat.MINTA_UMUM_RE.search(teks)) \
                or re.match(r"\s*(?:gimana|bagaimana|kenapa|mengapa|apa|siapa|kapan)\b", teks, re.I) \
                or (tambah_chat.MINTA_IDE_RE.search(teks) and not tambah_chat.MINTA_RE.search(teks)):          # pertanyaan umum dan "kasih ide buat konten ..." bukan permintaan tambah
            return None
        sebut = [s.upper() for s in ingatan.ID_RE.findall(teks)]
        ada = {t.id for t in _papan(root).list()}
        if any(s in ada for s in sebut):                     # "buat video T52-03" = konten yang sudah ada, bukan tambah
            return None
        baru = tambah_chat.urai(teks, hari)
    else:
        if not draf or draf["sampai"] < kini:
            state.pop("tambah_draf", None)
            return None
        if URUNG_RE.match(teks.strip()):
            state.pop("tambah_draf", None)
            return Balasan("Oke, tidak jadi menambah konten.")
        isi_draf = draf.get("isi") or {}
        baru = tambah_chat.urai(teks, hari, lanjutan=True, minggu=isi_draf.get("minggu"),
                                judul_saja=bool(isi_draf.get("pilar") and isi_draf.get("format") and not isi_draf.get("judul")))
        sebut_ada = any(s.upper() in {t.id for t in _papan(root).list()} for s in ingatan.ID_RE.findall(teks))
        if not baru or set(baru) <= {"minggu"} or sebut_ada:   # pesan lain ("jadwal minggu depan?", "T52-01 ..."): draf ditinggal
            state.pop("tambah_draf", None)
            return None
    d = {**((draf or {}).get("isi") or {}), **baru}
    d.setdefault("minggu", (draf or {}).get("isi", {}).get("minggu") or chat.minggu_bawaan(hari))
    if kurang := tambah_chat.yang_kurang(d):
        state["tambah_draf"] = {"isi": d, "sampai": kini + BERLAKU}
        sudah = ", ".join(f"{k} {v}" for k, v in d.items() if k in ("pilar", "format", "tanggal", "jam") and v)
        catatan = ""
        if awal and (hilang := [s.upper() for s in ingatan.ID_RE.findall(teks) if _di_arsip(root, s.upper())]):
            catatan = f"{hilang[0]} sudah dihapus (ada di arsip), jadi ini konten baru dengan nomor baru.\n"
        return Balasan(catatan + f"Konten baru untuk {d['minggu']}" + (f" ({sudah})" if sudah else "") + ". Masih perlu:\n- "
                       + "\n- ".join(kurang) + "\nBalas singkat, mis.: 23 des jam 4 sore, skit poster, Ujang nyuci pakai sampo\n"
                       "Jam yang tidak disebut = 19:00. Ketik batal untuk urung.")
    state.pop("tambah_draf", None)
    terpakai = {(t.tanggal_tayang, t.jam_tayang) for t in _papan(root).list(minggu=d["minggu"]) if t.status != Status.dibatalkan}
    tanggal, jam = tambah_chat.slot_bawaan(d["minggu"], terpakai, hari, d.get("tanggal"), d.get("jam"))
    asal_ide = ""
    if d.get("judul_bebas"):                                  # "idenya anda pilih": diambil dari brief tren Anoman, bukan dikarang
        judul_ada = [t.judul_kerja for t in _papan(root).list(minggu=d["minggu"])]
        if not (ide := tambah_chat.ide_dari_brief(root, d["minggu"], d["pilar"], d["format"], d.get("cara", "animasi"), judul_ada)):
            d.pop("judul", None)
            d.pop("judul_bebas", None)
            state["tambah_draf"] = {"isi": d, "sampai": kini + BERLAKU}
            return Balasan(f"Belum ada ide di brief tren untuk {d['pilar']} {d['format']} minggu {d['minggu']} yang belum terpakai. "
                           "Tulis idenya, mis.: Ujang nyuci pakai sampo. Ketik batal untuk urung.")
        d["judul"] = ide["judul"]
        asal_ide = f"Ide dari brief tren {ide['minggu_brief']} (hook contoh: \"{ide['hook']}\"): {ide['alasan']}\n"
    try:
        b = _tambah(root, f"{d['minggu']} {d['pilar']} {d['format']} {tanggal} {jam} {d['judul']} #{d.get('cara', 'animasi')}",
                    state, kini)
        return replace(b, teks=asal_ide + b.teks) if asal_ide else b
    except _Tidak as e:
        state["tambah_draf"] = {"isi": {k: v for k, v in d.items() if k not in ("tanggal", "jam")}, "sampai": kini + BERLAKU}
        return Balasan(f"{e}\nPerbaiki bagian itu di balasan berikutnya, atau ketik batal.")


def _lagu_naskah_bebas(root: Path, teks: str, state: dict, kini: float) -> Balasan | None:
    """Kalimat biasa soal lagu atau naskah admin, dikenali program (tanpa model); None = bukan itu."""
    sebut = ingatan.ID_RE.search(teks)
    task_id = sebut.group(0).upper() if sebut else ingatan.konten_terakhir(state, kini)
    url = URL_YT_RE.search(teks)
    lagu = LAGU_KATA_RE.search(URL_YT_RE.sub(" ", teks))
    if lagu and (url or (task_id and lagu_luar.info(task_id, root))):
        sisa = URL_YT_RE.sub(" ", teks)
        mengatur = url or LEPAS_LAGU_RE.search(sisa) or _mulai_lagu(sisa) is not None or KECIL_RE.search(sisa) \
            or BESAR_RE.search(sisa) or re.search(r"\b(?:volume|vol)\b", sisa, re.I) or _utama_lagu(sisa) is not None
        if mengatur:                                     # tanpa tautan hanya untuk lagu yang sudah ada ("musiknya ganti" = revisi biasa)
            if not task_id:
                return Balasan(f"Lagunya untuk konten mana? Tulis: lagu ID {url.group(0) if url else ''}".strip())
            try:
                return _rencana_lagu(root, _tugas_video(root, task_id), teks, state, kini)
            except (_Tidak, BoardError) as e:
                return Balasan(str(e))
    if m := GANTI_NASKAH_RE.search(teks):
        sisa = teks[m.end():]
        sisa = ingatan.ID_RE.sub(" ", sisa, count=1) if sebut and sebut.start() >= m.end() else sisa
        isi = re.match(r"^\s*(?:(?:yang|yg)\s+)?(?:jadi|dengan|pakai|ini)?\s*(?P<pisah>[:\n]|[\"“])?\s*(?P<teks>.*)$", sisa, re.S)
        tulisan = isi.group("teks").strip() if isi else ""
        jelas = bool(isi and isi.group("pisah")) or len(tulisan.split()) >= 12      # "ganti naskahnya jadi lebih lucu" bukan naskah
        if not task_id:
            return None
        try:
            if not tulisan:
                return _naskah_admin(root, task_id, "ganti", state, kini)
            if jelas:
                return _ganti_naskah(root, task_id, tulisan, state, kini)
        except (_Tidak, BoardError) as e:
            return Balasan(str(e))
    return None


# ---------------------------------------------------------------- hapus (arsip) & pulihkan
def _tanya(state: dict, kini: float, isi: dict, teks: str, tombol: str) -> Balasan:
    daftar = state.setdefault("konfirmasi", {})
    for lama in [k for k, v in daftar.items() if v["sampai"] < kini]:
        del daftar[lama]
    token = secrets.token_hex(4)
    daftar[token] = {**isi, "sampai": kini + BERLAKU}
    return Balasan(teks, [(tombol, f"p:{token}:y", "y"), ("Batal", f"p:{token}:n", "n")])


BASA_BASI = frozenset("si bang bro kang mas min dong donk aja saja ya yah deh nih tuh sih atuh euy semua semuanya yang itu ini "
                      "nya minggu week konten jadwal rencana tolong coba please".split())


def _sasaran_hapus(root: Path, argumen: str, hari: date) -> str | None:
    """Satu ID atau minggu dari "si t51 bang". None bila tidak ada, lebih dari satu, atau ada kata lain yang bisa mengubah
    maksudnya ("video", "kecuali", "jangan"). Hasilnya hanya dipakai untuk bertanya; yang menghapus tetap tombolnya."""
    sasaran, sebelum = [], ""
    for kata in re.findall(r"[a-z0-9-]+", argumen.lower()):
        minggu = re.fullmatch(r"(?:(\d{4})-)?[wt](\d{1,2})", kata) or \
            (re.fullmatch(r"()(\d{1,2})", kata) if sebelum in ("minggu", "week", "w") else None)
        if re.fullmatch(r"t\d{2}-\d{2}", kata):
            sasaran.append(kata.upper())
        elif minggu:
            tahun, nomor = minggu.group(1), int(minggu.group(2))
            if tahun:
                sasaran.append(f"{tahun}-W{nomor:02d}")
            else:                                            # tanpa tahun: minggu bernomor itu yang memang ada di papan
                ada = sorted({t.minggu for t in _papan(root).list() if t.minggu.endswith(f"-W{nomor:02d}")})
                if len(ada) > 1:
                    return None
                sasaran.append(ada[0] if ada else chat.minggu_iso(f"w{nomor}", hari) or "")
        elif kata not in BASA_BASI and kata != "w":
            return None
        sebelum = kata
    return sasaran[0] if len(sasaran) == 1 and sasaran[0] else None


def _hapus(root: Path, argumen: str, state: dict, kini: float) -> Balasan:
    sasaran = _sasaran_hapus(root, argumen, date.fromtimestamp(kini))
    if not sasaran:
        return Balasan("Yang mana? Ketik hapus W51 (satu minggu) atau hapus T51-03 (satu konten). Satu sasaran sekali jalan.")
    try:
        r = arsip.periksa(sasaran, root)
    except arsip.ArsipGagal as e:
        raise _Tidak(str(e)) from None
    if r["tolak"]:
        raise _Tidak("Tidak bisa dihapus. " + " ".join(r["tolak"]))
    return _tanya(state, kini, {"jenis": "hapus", "id": sasaran, "sidik": _sidik_hapus(r)}, arsip.ringkas(r) + "\nJalankan?",
                  "🗑️ Hapus")


def _sidik_hapus(r: dict) -> str:
    return "|".join(f"{k['id']}:{k['status']}:{k['judul']}" for k in r["konten"]) + "|" + ",".join(r["berkas"])


# ---------------------------------------------------------------- batalkan (status Dibatalkan; tidak menghapus apa pun)
def _bisa_dibatalkan(root: Path, sasaran: str) -> tuple[list, list[str]]:
    """(konten yang akan dibatalkan, keterangan yang dilewati) untuk satu ID atau minggu."""
    bisa, lewati = [], []
    for t in _papan(root).list():
        if sasaran not in (t.id, t.minggu) or t.status == Status.dibatalkan:
            continue
        if t.status in (Status.tayang, Status.dievaluasi):
            lewati.append(f"{t.id} sudah tayang")
            continue
        try:
            _belum_dikerjakan(root, t.id)
        except _Tidak:
            lewati.append(f"{t.id} sedang dikerjakan")
            continue
        bisa.append(t)
    return bisa, lewati


def _minggu_disusun(root: Path, sasaran: str) -> bool:
    job = antrean.keadaan(f"minggu-{sasaran}", root) if WEEK_RE.match(sasaran) else None
    return bool(job and job["status"] in ("antre", "bekerja") and not antrean.diminta_batal(job["kunci"], root))


def _batalkan(root: Path, argumen: str, state: dict, kini: float) -> Balasan:
    hari = date.fromtimestamp(kini)
    teks = re.sub(r"\b[wt](\d{1,2})\s+(20\d{2})\b", r"\2-w\1", argumen.lower())        # "w05 2027" → "2027-w05"
    teks = re.sub(r"\b(20\d{2})\s+[wt](\d{1,2})\b", r"\1-w\2", teks)
    sasaran = _sasaran_hapus(root, teks, hari)
    dugaan = False
    if not sasaran:                     # "batalkan rencana 205" / "batalkan jadwalnya": bila hanya satu yang disusun, tanyakan itu
        jalan = [j["sasaran"] for j in antrean.semua(root) if j["jenis"] == "minggu" and _minggu_disusun(root, j["sasaran"])]
        if len(jalan) != 1 or re.search(r"\b(jangan|kecuali|video|gambar)\b", teks):
            raise _Tidak("Yang mana? Ketik /batalkan W05 (satu minggu) atau /batalkan T51-03 (satu konten).")
        sasaran, dugaan = jalan[0], True
    bisa, lewati = _bisa_dibatalkan(root, sasaran)
    disusun = _minggu_disusun(root, sasaran)
    if not bisa and not disusun:
        raise _Tidak(f"Tidak ada yang bisa dibatalkan di {sasaran}." + (f" ({'; '.join(lewati)})" if lewati else ""))
    baris = [f"Maksudnya {sasaran}, ya?" if dugaan else f"Batalkan {sasaran}:"]
    if disusun:
        baris.append("• Penyusunan jadwal yang sedang jalan dihentikan; hasilnya tidak masuk papan")
    if bisa:
        baris.append(f"• {len(bisa)} konten menjadi Dibatalkan: {', '.join(t.id for t in bisa)}")
    if lewati:
        baris.append(f"• Dibiarkan: {'; '.join(lewati)}")
    return _tanya(state, kini, {"jenis": "batalkan", "id": sasaran, "sidik": "|".join(f"{t.id}:{t.status.value}" for t in bisa)},
                  "\n".join(baris) + "\nJalankan?", "🚫 Ya, batalkan")


def _jalankan_batalkan(root: Path, isi: dict) -> str:
    sasaran = isi["id"]
    bisa, _ = _bisa_dibatalkan(root, sasaran)
    if "|".join(f"{t.id}:{t.status.value}" for t in bisa) != isi["sidik"]:
        return f"Keadaan {sasaran} sudah berubah sejak ditanyakan; kirim perintahnya lagi."
    dihentikan = _minggu_disusun(root, sasaran) and antrean.batalkan(f"minggu-{sasaran}", root)
    board = _papan(root)
    try:
        for t in bisa:
            board.set_status(t.id, Status.dibatalkan, note="dibatalkan admin(chat)", actor="admin(chat)")
    except (BoardError, OSError) as e:
        return f"Gagal: {e}"
    hasil = []
    if dihentikan:
        hasil.append("penyusunan jadwal dihentikan (langkah yang sedang jalan diselesaikan dulu, hasilnya tidak dipakai)")
    if bisa:
        hasil.append(f"{len(bisa)} konten dibatalkan")
    lanjut = f" Susun ulang dengan /senin {sasaran}." if WEEK_RE.match(sasaran) else ""
    return f"Oke, {sasaran}: {' dan '.join(hasil) or 'tidak ada yang berubah'}.{lanjut}"


def _pulihkan(root: Path, argumen: str, state: dict, kini: float) -> Balasan:
    daftar = arsip.daftar(root)[:10]
    if not daftar:
        return Balasan("Arsip kosong.")
    pilihan_ = argumen.strip()
    if not pilihan_:
        baris = [f"{n}. {a['sasaran']} ({a['waktu'][:16]}): {', '.join(a['konten']) or 'rencana saja'}" for n, a in enumerate(daftar, 1)]
        return Balasan("Arsip terbaru:\n" + "\n".join(baris) + "\nKetik: pulihkan 1")
    if not (pilihan_.isdigit() and 1 <= int(pilihan_) <= len(daftar)):
        return Balasan("Ketik nomor dari daftar, mis. pulihkan 1. Ketik pulihkan untuk melihat daftarnya.")
    a = daftar[int(pilihan_) - 1]
    return _tanya(state, kini, {"jenis": "pulihkan", "id": a["sasaran"], "nama": a["nama"]},
                  f"Pulihkan {a['sasaran']} ({', '.join(a['konten']) or 'rencana saja'}) yang diarsipkan {a['waktu'][:16]}. Jalankan?",
                  "♻️ Pulihkan")


def _jalankan_arsip(root: Path, isi: dict, dari: str | None) -> str:
    oleh = f"admin({dari or 'chat'})"
    try:
        if isi["jenis"] == "hapus":
            if _sidik_hapus(arsip.periksa(isi["id"], root)) != isi["sidik"]:
                return f"Keadaan {isi['id']} sudah berubah sejak ditanyakan; kirim perintahnya lagi."
            h = arsip.hapus(isi["id"], oleh, root)
            return f"{h['sasaran']} dipindah ke arsip ({len(h['konten'])} konten). Salah hapus? Ketik: pulihkan"
        h = arsip.pulihkan(isi["nama"], oleh, root)
        return f"{h['sasaran']} dipulihkan: {', '.join(h['konten']) or 'rencana saja'}."
    except (arsip.ArsipGagal, BoardError, OSError) as e:
        return f"Gagal: {e}"


# ---------------------------------------------------------------- progres, buat konten, setujui
def _hasil(root: Path, task_id: str) -> tuple[Path | None, tuple]:
    reel = tugas_mod.reel_path(task_id, root)
    return reel, () if reel else tuple(gambar.hasil(task_id, root))


def _lanjut(root: Path, t: Task) -> str:
    """Langkah berikutnya satu konten, dalam bahasa admin."""
    if t.status == Status.disetujui:
        if not (root / "data" / "tasks" / t.id / "kreatif.json").exists():
            return f"Naskah belum ada. Ketik: naskah {t.id}"
        return ("Naskah siap. Gambarnya dibuat lewat Panggung." if t.format.value in gambar.FORMAT_GAMBAR
                else f"Naskah siap. Lanjut: video {t.id}")
    return {Status.siap_disetujui: "Menunggu keputusan Anda. Ketik kirim untuk memunculkan tombolnya.",
            Status.terjadwal: "Sudah disetujui, tinggal diunggah.", Status.tayang: "Sudah tayang.",
            Status.dievaluasi: "Sudah tayang dan dievaluasi.", Status.direncanakan: "Rencananya menunggu persetujuan Anda."}.get(t.status, "")


def _konten(root: Path, task_id: str) -> Balasan:
    """Keadaan satu konten SEKARANG menurut papan (pekerjaan yang sudah selesai tidak lagi menjelaskan apa-apa)."""
    try:
        t = _papan(root).get(task_id)
    except BoardError as e:
        return Balasan(str(e))
    reel, gambar_ = _hasil(root, t.id)
    baris = [t.judul_kerja, f"Jadwal {keputusan._jadwal(t)}", _lanjut(root, t)]
    if reel or gambar_:
        baris.append(f"Lihat hasilnya: liat {'gambar' if gambar_ else 'video'} {t.id}")
    nada = "tunggu" if t.status == Status.siap_disetujui else "info"
    return _kartu(pesan_mod.Pesan(f"{t.id} · {t.status.value}", tuple(b for b in baris if b), nada))


def _lihat(root: Path, state: dict, kini: float, task_id: str | None, jenis: str = "") -> Balasan:
    """`jenis` "gambar"/"video" bila disebut: konten terakhir yang jenisnya lain tidak dikirim sebagai gantinya."""
    def cocok(t) -> bool:
        reel, gambar_ = _hasil(root, t.id)
        return bool(gambar_) if jenis == "gambar" else bool(reel) if jenis == "video" else bool(reel or gambar_)

    if not task_id:
        task_id = ingatan.konten_terakhir(state, kini)
        board = _papan(root)
        lain = False
        if task_id and jenis:
            try:
                t = board.get(task_id)
                lain = any(_hasil(root, t.id)) and not cocok(t)
            except BoardError:
                pass
        if not task_id or lain:
            punya = [t for t in board.list() if cocok(t)]
            if lain:                                        # utamakan minggu yang sedang dibahas
                minggu = board.get(task_id).minggu
                punya = [t for t in punya if t.minggu == minggu] or punya
            if not punya:
                return Balasan(f"Belum ada {jenis or 'video atau gambar'} yang jadi.")
            if not (lain and len(punya) == 1):
                return Balasan("Hasil yang mana?",
                               [(f"{t.id} · {t.judul_kerja}"[:60], f"l:{t.id}", "pilih") for t in punya[-MAKS_PILIHAN:]])
            task_id = punya[0].id
    try:
        t = _papan(root).get(task_id)
    except BoardError as e:
        return Balasan(str(e))
    ingatan.catat_konten(state, t.id, kini)
    reel, gambar_ = _hasil(root, t.id)
    if not reel and not gambar_:
        return Balasan(f"{t.id} belum punya video atau gambar (status {t.status.value}).")
    judul = f"{t.id} · {t.status.value}\n{t.judul_kerja}"
    if gambar_:
        return Balasan(judul, gambar=gambar_[:10])
    kecil = keputusan.pratinjau(reel, root, t.id)
    return Balasan(judul if kecil else f"{judul}\nVideonya tidak bisa dikirim ke sini; tonton di Panggung.", video=kecil)


def _progres(root: Path, state: dict, kini: float, sasaran: str | None = None, semua: bool = False) -> Balasan:
    if semua or (sasaran and WEEK_RE.match(sasaran)):
        # seminggu atau "semua" = keadaan tiap konten; kecuali jadwalnya sendiri masih disusun atau gagal (belum ada di papan)
        susun = [j for j in progres.semua(root) if j["jenis"] == "minggu" and sasaran in (None, j["sasaran"])
                 and (j["status"] in progres.AKTIF or (sasaran and j["status"] == "gagal"))]
        if not susun:
            return _status(root, sasaran or "", state, kini)
    daftar = progres.terkait(root, ingatan.pekerjaan_terakhir(state), sasaran, kini)
    if sasaran and revisi.ID_RE.match(sasaran) and (not daftar or daftar[0]["status"] == "selesai"):
        return _konten(root, sasaran)
    if len(daftar) == 1 and daftar[0]["status"] == "selesai":
        j = daftar[0]
        return _status(root, j["sasaran"], state, kini) if j["jenis"] == "minggu" else _konten(root, j["sasaran"])
    if not daftar:
        return Balasan(f"Belum ada pekerjaan untuk {sasaran}." if sasaran else
                       "Tidak ada pekerjaan yang sedang jalan. Ketik status untuk melihat keadaan konten.")
    if len(daftar) > 1:                                  # benar-benar ambigu: pilih lewat tombol
        return Balasan("Ada beberapa yang sedang jalan. Mau lihat yang mana?",
                       [(progres.nama(j)[:60], f"j:{j['kunci']}", "pilih") for j in daftar])
    return _kartu(progres.sebagai_pesan(daftar[0], kini))


def _kabari(root: Path, state: dict, kini: float, sasaran: str | None) -> Balasan:
    """"Kabarin kalau udah beres": ikuti semua yang sedang jalan (atau `sasaran` saja), dari tempat permintaan ini."""
    jalan = [j for j in progres.semua(root) if j["status"] in progres.AKTIF and sasaran in (None, j["sasaran"])]
    if not jalan:                                          # sudah berakhir: katakan hasilnya, jangan janji kabar
        return _progres(root, state, kini, sasaran)
    ditunggu = state.setdefault("ditunggu", [])
    for j in sorted(jalan, key=lambda j: j["waktu"]):
        ingatan.catat_pekerjaan(state, j["kunci"], kini)
        if j["jenis"] in ("naskah", "minggu") and j["kunci"] not in ditunggu:
            ditunggu.append(j["kunci"])
    return Balasan(f"Siap, saya kabari di sini bila selesai atau gagal: {', '.join(progres.nama(j) for j in jalan[:8])}.")


def _buat_konten(root: Path, state: dict, kini: float) -> Balasan:
    """"Buatin konten dong" tanpa ID dan tanpa minggu: tawarkan yang bisa dikerjakan sekarang."""
    tombol = [(f"Naskah {t.id}", f"q:naskah:{t.id}", "pilih") for t in pilihan(root, "naskah") if not (root / "data" / "tasks" / t.id
              / "kreatif.json").exists()][:3]
    tombol += [(f"Video {t.id}", f"q:video:{t.id}", "pilih") for t in pilihan(root, "video")][:3]
    hari = date.fromtimestamp(kini)
    minggu = chat.minggu_bawaan(hari)
    if not any(t.status != Status.dibatalkan for t in _papan(root).list(minggu=minggu)):
        tombol.append((f"Susun jadwal {minggu}", f"s:{minggu}", "pilih"))
    if not tombol:
        return Balasan("Belum ada yang bisa dikerjakan: setujui dulu yang menunggu (ketik kirim), atau susun minggu lain: /senin W..")
    return Balasan("Bisa. Mau yang mana? Untuk konten baru, tulis mis.: tambah konten poster skit soal cek ban sebelum touring", tombol)


def _setujui(root: Path, state: dict, task_id: str | None, dari: str | None) -> Balasan:
    """Tidak ada persetujuan lewat kalimat: hanya mengirim ulang kartu bertombolnya."""
    if not any(task_id in (None, i.id) for i in keputusan.daftar_menunggu(root)):
        return Balasan(f"{task_id} tidak sedang menunggu persetujuan." if task_id else "Tidak ada yang menunggu persetujuan.")
    b = _kirim(root, state, dari)
    return Balasan(f"Persetujuan lewat tombol ya, biar tidak salah. {b.teks}")


# ---------------------------------------------------------------- kalimat sehari-hari yang dijawab program
def _baca_naskah(root: Path, task_id: str, apa: str) -> Balasan:
    """Hanya menampilkan: caption hasil (kalau sudah dibuat) atau naskah Cepot."""
    folder = root / "data" / "tasks" / task_id

    def muat(nama: str) -> dict:
        try:
            return json.loads((folder / nama).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    naskah, hasil = muat("kreatif.json"), muat("caption.json")
    if not naskah and not hasil:
        return Balasan(f"{task_id} belum punya naskah. Ketik: naskah {task_id}")
    if apa.lower() == "caption":
        tagar = hasil.get("hashtags") or naskah.get("hashtag") or []
        return Balasan(f"Caption {task_id}:\n{hasil.get('caption') or naskah.get('caption') or '-'}\n{' '.join(tagar)}".strip())
    baris = [f"Naskah {task_id}:"] + [f"{b.get('urutan', i)}. {' '.join(str(b.get('teks_layar') or '').split())}"
                                      for i, b in enumerate(naskah.get("struktur") or [], 1)]
    if naskah.get("naskah_bicara"):
        baris += ["", f"Diucapkan: {naskah['naskah_bicara']}"]
    return Balasan("\n".join(baris)[:1800])


def _tayang_pada(root: Path, kata: str, kini: float) -> Balasan:
    kata = kata.lower()
    hari = date.fromtimestamp(kini) + timedelta(days={"besok": 1, "isukan": 1, "lusa": 2}.get(kata, 0))
    daftar = [t for t in _papan(root).list() if t.tanggal_tayang == hari.isoformat() and t.status != Status.dibatalkan]
    sebut = f"{kata} ({hari:%d/%m})"
    if not daftar:
        return Balasan(f"Tidak ada yang tayang {sebut}.")
    return Balasan(f"Jadwal {sebut}:\n" + "\n".join(f"{t.id} jam {t.jam_tayang}, {t.status.value}: {t.judul_kerja}" for t in daftar))


def _belum_jadi(root: Path, state: dict, kini: float) -> Balasan:
    board = _papan(root)
    ada = {t.minggu for t in board.list()}
    if not (minggu := _minggu_dibahas(root, state, kini, ada)):
        return Balasan("Papan tugas masih kosong.")
    sudah = (Status.terjadwal, Status.tayang, Status.dievaluasi, Status.dibatalkan)
    belum = [t for t in board.list(minggu=minggu) if t.status not in sudah]
    if not belum:
        return Balasan(f"Semua konten {minggu} sudah jadi dan disetujui.")
    return Balasan(f"Yang belum beres di {minggu}:\n" + "\n".join(f"{t.id}: {_lanjut(root, t) or t.status.value}" for t in belum))


def _hari_ini(root: Path, kini: float) -> Balasan:
    hari = date.fromtimestamp(kini)
    daftar = sorted((j for j in progres.semua(root) if date.fromtimestamp(j.get("selesai") or j["waktu"] or 0) == hari),
                    key=lambda j: j.get("selesai") or j["waktu"])
    if not daftar:
        return Balasan("Hari ini belum ada pekerjaan. Ketik status untuk melihat keadaan konten.")
    tanda = {"selesai": "selesai", "gagal": "gagal", "antre": "menunggu giliran", "bekerja": "sedang jalan",
             "dibatalkan": "dibatalkan"}
    return Balasan("Hari ini:\n" + "\n".join(f"- {progres.nama(j)}: {tanda.get(j['status'], j['status'])}" for j in daftar[-12:]))


def _ubah_jadwal(root: Path, teks: str, task_id: str, state: dict, kini: float) -> Balasan:
    """"Pindah jam 7 malem" / "mundurin ke tanggal 20" → perintah `ubah` yang sama (tetap ditanya dulu)."""
    try:
        t = _papan(root).get(task_id)
    except BoardError as e:
        return Balasan(str(e))
    s = teks.lower()
    tanggal, jam = t.tanggal_tayang, t.jam_tayang
    if m := re.search(r"\b(?:tanggal|tgl)\s*(\d{1,2})\b", s):
        try:
            tanggal = date.fromisoformat(tanggal).replace(day=int(m.group(1))).isoformat()
        except ValueError:
            return Balasan(f"Tanggal {m.group(1)} tidak ada di bulan itu.")
    if m := re.search(r"\bjam\s*(\d{1,2})(?:[.:](\d{2}))?\s*(pagi|siang|sore|malam|malem)?", s):
        j = int(m.group(1))
        if j < 12 and (m.group(3) in ("sore", "malam", "malem") or (m.group(3) == "siang" and j < 7)):
            j += 12
        if j < 24:
            jam = f"{j:02d}:{m.group(2) or '00'}"
    if (tanggal, jam) == (t.tanggal_tayang, t.jam_tayang):
        return Balasan(f"Mau dipindah ke kapan? Ketik: ubah {t.id} jadwal {t.tanggal_tayang} {t.jam_tayang}")
    return jalankan(root, f"ubah {t.id} jadwal {tanggal} {jam}", state, kini=kini)


def _jawab_pertanyaan(root: Path, teks: str, state: dict, kini: float) -> Balasan | None:
    """Kalimat sesudah ditanya "Jalankan?": urung boleh lewat ketikan (aman), menjalankan tetap hanya lewat tombol."""
    daftar = state.get("konfirmasi") or {}
    terakhir = next((t for s, t in reversed(ingatan.riwayat(state, kini)) if s == "dalang"), "")
    if not daftar or "Jalankan?" not in terakhir:
        return None
    if URUNG_RE.match(teks):
        token = max(daftar, key=lambda k: daftar[k]["sampai"])
        return Balasan(f"Oke, tidak jadi. {daftar.pop(token)['id']} tidak diubah.")
    if len(teks.split()) <= 3 and KATA_SETUJU_RE.search(teks):
        return Balasan("Tekan tombol di pesan sebelumnya ya. Lewat ketikan tidak saya jalankan.")
    return None


def _sehari_hari(root: Path, teks: str, state: dict, kini: float) -> Balasan | None:
    """Kalimat yang maksudnya jelas tanpa model. None = bukan salah satunya."""
    teks = " ".join((teks or "").split())
    if len(teks) > 80:
        return None
    if b := _jawab_pertanyaan(root, teks, state, kini):
        return b
    sebut = ingatan.ID_RE.search(teks)
    disebut = sebut.group(0).upper() if sebut else None
    task_id = disebut or ingatan.konten_terakhir(state, kini)
    if b := BATALKAN_RE.match(teks):                              # batalkan rencana/konten (status Dibatalkan, bukan hapus)
        daftar = state.get("konfirmasi") or {}
        for token in [k for k, v in daftar.items() if sebut and v["id"] == disebut and v["jenis"] != "batalkan"]:
            del daftar[token]                                     # "batalkan T49-02" sesudah "Jalankan?" = urung
            return Balasan(f"Oke, tidak jadi. {disebut} tidak diubah.")
        try:
            return _batalkan(root, b.group("apa"), state, kini)
        except (_Tidak, BoardError) as e:
            return Balasan(str(e))
    if j := JUGA_RE.match(teks):                                  # "yang T51-05 juga": ulangi permintaan terakhir untuk ini
        lalu = list((state.get("konfirmasi") or {}).values())
        if lalu and (jenis := max(lalu, key=lambda v: v["sampai"])["jenis"]) == "video":
            return jalankan(root, f"{jenis} {j.group(1).upper()}", state, kini=kini)
    if (m := BACA_RE.search(teks)) and task_id and not re.search(r"\b(tulis|bikin|buat|ganti|ubah|ulang|revisi|edit)", teks, re.I):
        return _baca_naskah(root, task_id, m.group(1) or m.group(2))
    if (m := TAYANG_RE.search(teks)) and not disebut and re.search(r"\b(apa|naon|ada|mana)\b", teks, re.I):
        return _tayang_pada(root, m.group(1) or m.group(4), kini)
    if BELUM_RE.search(teks):
        return _belum_jadi(root, state, kini)
    if NGAPAIN_RE.search(teks):
        return _hari_ini(root, kini)
    if JADWAL_UBAH_RE.search(teks) and task_id:
        return _ubah_jadwal(root, teks, task_id, state, kini)
    if JUDUL_UBAH_RE.search(teks) and task_id and not re.search(r"\b(layar|vid\w*|gambar|teks)\b", teks, re.I):
        return Balasan(f"Tulis judul barunya begini: ubah {task_id} judul <judul baru>")
    if UNGGAH_RE.search(teks) and task_id and not BUKAN_UNGGAH_RE.search(teks) and not KABARI_RE.search(teks):
        return Balasan(f"Unggah belum bisa dari chat. Di laptop: python main.py dalang unggah {task_id} "
                       "(hanya konten Terjadwal, ke akun Instagram tes).")
    if LIHAT_RE.search(teks) and not BUKAN_HASIL_RE.search(teks) and not BUKAN_PROGRES_RE.search(teks):
        jenis = "gambar" if re.search(r"\b(gambar|poster|carousel)", teks, re.I) else \
            "video" if re.search(r"\b(vid|reel)", teks, re.I) else ""
        return _lihat(root, state, kini, disebut, jenis)
    return None


# ---------------------------------------------------------------- kalimat bebas
KATA_SETUJU_RE = re.compile(r"\b(a+c+\w*|setuju\w*|disetujui|setujuin|satuju\w*|appro?ve\w*|ok|oke\w*|okay|gas\w*|lanjut\w*|"
                            r"sip|iya|tayang\w*)\b", re.IGNORECASE)


def _bebas(root: Path, teks: str, state: dict, kini: float, pekerja, pekerja_cepat, dari: str | None, pahami: chat.Pemahaman) -> Balasan:
    """Kalimat bebas → niat (model hanya memahami) → perintah tetap yang sama, atau susun minggu (dikonfirmasi dulu)."""
    kabari = bool(KABARI_RE.search(teks))
    sebut = ingatan.ID_RE.search(teks)
    if not kabari and (b := _tambah_bebas(root, teks, state, kini, awal=True)):
        return b
    if not kabari and (b := _lagu_naskah_bebas(root, teks, state, kini)):
        return b
    if sebut and not kabari and sebut.group(0).upper() not in {t.id for t in _papan(root).list()} \
            and _di_arsip(root, sebut.group(0).upper()):                  # "untuk t52-08" padahal sudah dihapus
        return Balasan(_galat_papan(root, f"{sebut.group(0).upper()} tidak ada"))
    if not kabari and (b := _sehari_hari(root, teks, state, kini)):
        return b
    jelas = len(teks) <= 80 and not BUKAN_PROGRES_RE.search(teks)
    if jelas and (kabari or PROGRES_RE.search(teks.strip())):
        minggu = re.search(r"\b(?:\d{4}-)?[wW]\d{1,2}\b", teks)
        sasaran = sebut.group(0).upper() if sebut else chat.minggu_iso(minggu.group(0), date.fromtimestamp(kini)) if minggu else None
        if kabari:
            return _kabari(root, state, kini, sasaran)
        return _progres(root, state, kini, sasaran, semua=not sebut and bool(SEMUA_RE.search(teks)))
    try:
        niat = pahami(teks)
    except chat.PesanTakPaham:
        return Balasan(GANGGUAN_PAHAM)
    hari = date.fromtimestamp(kini)
    if niat.aksi == "setujui" and not KATA_SETUJU_RE.search(teks):    # model menebak: "semua" saja bukan persetujuan
        niat = niat.model_copy(update={"aksi": "lainnya", "jawaban": ""})
    if niat.aksi == "susun_minggu":
        try:
            return _susun(root, niat, state, kini, hari)
        except _Tidak as e:
            return Balasan(str(e))
    if niat.aksi == "bantuan":
        return Balasan(BANTUAN)
    if niat.aksi == "status_pekerjaan":
        return _progres(root, state, kini, niat.id or chat.minggu_iso(niat.minggu, hari))
    if niat.aksi == "buat_konten":
        return _buat_konten(root, state, kini)
    if niat.aksi == "setujui":
        return _setujui(root, state, niat.id, dari)
    if niat.aksi in ("naskah", "video", "edit", "ulang") and not niat.id:
        # "revisi yang tadi": pakai konten terakhir dibahas bila memang bisa dikenai; selain itu satu-satunya calon, atau tombol
        calon = [t.id for t in pilihan(root, niat.aksi)]
        terakhir = ingatan.konten_terakhir(state, kini)
        task_id = terakhir if terakhir in calon else calon[0] if len(calon) == 1 else None
        niat = niat.model_copy(update={"id": task_id})
    if niat.aksi == "lainnya":                          # obrolan dan pertanyaan: Claude tanpa alat, hanya menjawab
        if konsultasi.aktif():
            return _konsultasi(root, teks, state, kini)
        return Balasan(niat.jawaban or TIDAK_PAHAM)
    kata = PERINTAH_DARI_AKSI[niat.aksi]
    if kata == "naskah" and niat.id and (root / "data" / "tasks" / niat.id / "kreatif.json").exists() \
            and any(t.id == niat.id and t.status == Status.disetujui for t in _papan(root).list()):
        # menulis ulang menimpa naskah yang ada: model pernah mengira "liat naskah" sebagai ini, jadi minta tombol
        return Balasan(f"{niat.id} sudah punya naskah. Mau ditulis ulang?", [("Tulis ulang", f"q:naskah:{niat.id}", "pilih")])
    gaya =f"gaya {niat.gaya}" if niat.gaya else ""                         # "gaya kertas": dikenali edit.kenali_gaya
    argumen = (chat.minggu_iso(niat.minggu, hari) or "") if kata == "status" else \
        f"{niat.id or ''} {niat.catatan if niat.id else ''} {gaya if niat.id and niat.gaya and niat.gaya not in niat.catatan.lower() else ''}".strip() if kata == "revisi" else \
        f"{niat.id} {niat.sumber or ''} {niat.suara or ''} {gaya}".strip() if kata == "video" and niat.id else (niat.id or "")
    return jalankan(root, f"{kata} {argumen}".strip(), state, kini=kini, pekerja=pekerja, pekerja_cepat=pekerja_cepat, dari=dari)


def _susun(root: Path, niat: chat.Niat, state: dict, kini: float, hari: date) -> Balasan:
    minggu = chat.minggu_iso(niat.minggu, hari)
    if minggu is None and re.search(r"\d", niat.minggu or ""):            # minggu disebut tetapi tidak sah: jangan diam-diam diganti
        raise _Tidak(chat.alasan_minggu(niat.minggu, hari))
    dugaan = minggu is None
    minggu = minggu or chat.minggu_bawaan(hari)
    if any(t.status != Status.dibatalkan for t in _papan(root).list(minggu=minggu)):
        raise _Tidak(f"Minggu {minggu} sudah punya konten di papan; saya tidak menimpanya. Ketik status {minggu} untuk melihatnya, "
                     f"atau /batalkan {minggu} bila rencananya mau diganti.")
    job = antrean.keadaan(f"minggu-{minggu}", root)
    if job and job["status"] in ("antre", "bekerja"):
        raise _Tidak(f"Jadwal {minggu} sedang disusun ({job.get('tahap', 'antre')}); tunggu kabarnya.")
    if (akhir := plan_mod.week_dates(minggu)[-1]) < hari:       # ditolak sebelum Riset memakai kuota untuk jadwal yang mustahil
        y, w, _ = hari.isocalendar()
        raise _Tidak(f"{minggu} sudah lewat (berakhir {akhir:%d/%m/%Y}), jadi tidak bisa dijadwalkan. Coba {y}-W{w:02d} (minggu "
                     f"ini, sisa harinya) atau {chat.minggu_bawaan(hari)}.")
    ada_brief = brief_mod.archive_path(minggu, root).exists()
    riset = niat.riset or not ada_brief
    hari_minggu = plan_mod.week_dates(minggu)
    n = niat.footage_asli
    klip = footage_mod.load_index(root)
    if n:
        produksi = (f"{n} video pakai footage asli, sisanya format bebas pilihan Kresna. Klip di footage/INDEX.csv: "
                    f"skit {footage_mod.count_for(klip, 'skit')}, fakta {footage_mod.count_for(klip, 'fakta')}, "
                    f"lore {footage_mod.count_for(klip, 'lore')}, selingan {footage_mod.count_for(klip, 'selingan')}; yang kurang masuk daftar footage dicari untuk Anda")
    elif n == 0:
        produksi = "semua video animasi"
    else:
        produksi = "format dipilih Kresna"
    baris = [f"Susun jadwal {minggu} ({hari_minggu[0]:%d/%m} sampai {hari_minggu[-1]:%d/%m/%Y})"
             + (". Minggu tidak Anda sebut, saya pakai minggu depan" if dugaan else ""),
             "1. Anoman riset tren dan pesaing lewat pencarian web" if riset else "1. Memakai brief riset yang sudah ada",
             f"2. Kresna menyusun rencana 7 hari: {produksi}"]
    if niat.catatan:
        baris.append(f"   Arahan Anda: \"{niat.catatan[:300]}\"")
    baris.append("3. Rencana masuk papan dan menunggu persetujuan Anda (tombol); naskah dan video belum dikerjakan.")
    daftar = state.setdefault("konfirmasi", {})
    for lama in [k for k, v in daftar.items() if v["sampai"] < kini]:
        del daftar[lama]
    token = secrets.token_hex(4)
    daftar[token] = {"jenis": "minggu", "id": minggu, "catatan": niat.catatan, "riset": riset, "footage_asli": n,
                     "sidik": _sidik_minggu(root, minggu), "sampai": kini + BERLAKU}
    return Balasan("\n".join(baris) + "\nMemakai kuota Claude Pro, kira-kira 10 sampai 20 menit. Jalankan?",
                   [("▶️ Jalankan", f"p:{token}:y", "y"), ("Batal", f"p:{token}:n", "n")])


def _senin(root: Path, argumen: str, state: dict, kini: float) -> Balasan:
    """`/senin [minggu]` = permintaan susun minggu yang sama dengan kalimat bebas, tanpa model pemaham."""
    hari = date.fromtimestamp(kini)
    sebut = argumen.strip()
    if sebut and not chat.minggu_iso(sebut, hari):
        raise _Tidak(chat.alasan_minggu(sebut, hari))
    return _susun(root, chat.Niat(aksi="susun_minggu", minggu=sebut or None), state, kini, hari)


def _konsultasi(root: Path, pertanyaan: str, state: dict, kini: float) -> Balasan:
    if not pertanyaan.strip():
        return Balasan("Tulis pertanyaannya, mis. /tanya kenapa T02-03 ditolak?")
    try:
        return Balasan(konsultasi.ngobrol(pertanyaan, root, state, kini))
    except konsultasi.TidakTerjawab as e:
        return Balasan(str(e))


def _sidik_minggu(root: Path, minggu: str) -> str:
    return f"{minggu}|{sum(1 for t in _papan(root).list(minggu=minggu) if t.status != Status.dibatalkan)}"


def tulis_permintaan(root: Path, minggu: str, isi: dict, dari: str | None, kini: float) -> Path:
    """Catat permintaan admin ke data/permintaan/<minggu>.md (dibaca Riset dan Perencana sebagai DATA); menambah, tidak menimpa."""
    p = root / "data" / "permintaan" / f"{minggu}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    n = isi.get("footage_asli")
    baris = [f"## Permintaan admin lewat chat ({dari or 'chat'}, {datetime.fromtimestamp(kini):%Y-%m-%d %H:%M})", ""]
    if n:
        baris.append(f"- Jadikan tepat {n} video memakai footage asli (bukan animasi): isi cara_produksi \"footage\" pada {n} item video. "
                     "Sisanya bebas menurut pilihan Perencana.")
    elif n == 0:
        baris.append("- Semua video dibuat sebagai animasi.")
    else:
        baris.append("- Cara produksi dan format dipilih Perencana (bebas).")
    if isi.get("catatan"):
        baris.append(f"- Arahan admin: {isi['catatan']}")
    sebelum = p.read_text(encoding="utf-8").rstrip() + "\n\n" if p.exists() and p.read_text(encoding="utf-8").strip() else ""
    p.write_text(sebelum + "\n".join(baris) + "\n", encoding="utf-8")
    return p


def jalankan(root: Path, teks: str, state: dict, *, kini: float | None = None, pekerja=None, pekerja_cepat=None,
             dari: str | None = None, pahami: chat.Pemahaman | None = None) -> Balasan | None:
    """Satu pesan admin → balasan. None bila pesan itu bukan perintah (dan `pahami` tidak diberikan). `state` = keadaan bot
    (disimpan pemanggil); `dari` = "telegram" atau "discord"; `pahami` = pemaham kalimat bebas (chat.pahami_asli), opsional.
    Pesan dan balasannya dicatat ke ingatan percakapan."""
    kini = kini or time.time()
    balasan = _jalankan(root, teks, state, kini, pekerja, pekerja_cepat, dari, pahami)
    if balasan is not None and (teks or "").strip():
        ingatan.catat_pesan(state, "admin", teks, kini)
        ingatan.catat_pesan(state, "dalang", balasan.teks, kini)
    return balasan


def _jalankan(root: Path, teks: str, state: dict, kini: float, pekerja, pekerja_cepat, dari: str | None,
              pahami: chat.Pemahaman | None) -> Balasan | None:
    tunggu = state.pop("tunggu_naskah", None)          # "naskah ID ganti" tanpa teks: pesan berikutnya = naskahnya
    if tunggu and tunggu["sampai"] >= kini and (teks or "").strip() and teks.strip()[0] not in "/!":
        if URUNG_RE.match(teks.strip()):
            return Balasan(f"Oke, naskah {tunggu['id']} tidak diganti.")
        try:
            return _ganti_naskah(root, tunggu["id"], teks, state, kini)
        except (_Tidak, BoardError) as e:
            return Balasan(str(e))
    if state.get("tambah_draf") and (teks or "").strip() and teks.strip()[0] not in "/!" and urai(teks) is None:
        if b := _tambah_bebas(root, teks, state, kini, awal=False):          # balasan atas "Tinggal: pilar, format, ..."
            return b
    elif (teks or "").strip() and (teks.strip()[0] in "/!" or urai(teks) is not None):
        state.pop("tambah_draf", None)                                        # perintah lain: draf ditinggal
    terurai = urai(teks)
    if terurai and pahami and teks.strip()[0] not in "/!<" and (
            (terurai[0] == "kirim" and LIHAT_RE.search(teks))                      # "kirim video T51-02" = minta berkasnya
            or (terurai[0] in ("ubah", "hapus") and URUNG_RE.match(teks.strip()))):
        terurai = None
    if (terurai and pahami and terurai[0] in ("naskah", "video", "edit", "revisi", "ulang") and terurai[1]
            and teks.strip()[0] not in "/!<" and not revisi.ID_RE.match(terurai[1].split()[0].upper())):
        terurai = None                                   # "revisi yang tadi dong" = kalimat bebas, bukan perintah tanpa ID
    if not terurai:
        if pahami is None or not (teks or "").strip():
            return None
        return _bebas(root, teks, state, kini, pekerja, pekerja_cepat, dari, pahami)
    kata, argumen = terurai
    kata = "revisi" if kata == "edit" else kata
    try:
        if kata == "status":
            return _status(root, argumen, state, kini)
        if kata in ("naskah", "video", "revisi", "ulang", "loloskan") and not argumen:
            return _tawarkan(root, kata)
        if kata == "naskah":
            t, sisa = _tugas(root, argumen, "naskah")
            if b := _naskah_admin(root, t.id, sisa, state, kini):
                return b
            return _naskah(root, t.id, state, pekerja_cepat, dari)
        if kata == "lagu":
            return _lagu(root, argumen, state, kini)
        if kata == "loloskan":
            return _loloskan(root, argumen, state, kini)
        if kata == "hapus" and LAGU_KATA_RE.search(argumen):          # "hapus lagunya T52-08" = lepas lagu, bukan arsip
            sebut = ingatan.ID_RE.search(argumen)
            task_id = sebut.group(0).upper() if sebut else ingatan.konten_terakhir(state, kini)
            if not task_id:
                return Balasan("Lagu konten mana yang dilepas? Tulis: lagu ID lepas")
            return _lagu(root, f"{task_id} lepas", state, kini)
        if kata == "video":
            return _video(root, argumen, state, kini)
        if kata == "revisi":
            return _revisi(root, argumen, state, kini)
        if kata == "ulang":
            return _ulang(root, argumen, state, kini, pekerja_cepat, dari)
        if kata == "kirim":
            return _kirim(root, state, dari)
        if kata == "buat":
            from dalang import bot_permintaan

            return bot_permintaan.teks(root, f"/buat {argumen}", state, kini)
        if kata == "senin":
            return _senin(root, argumen, state, kini)
        if kata == "batalkan":
            return _batalkan(root, argumen, state, kini)
        if kata == "tanya":
            return _konsultasi(root, argumen, state, kini)
        if kata == "pelajaran":
            return _pelajaran(root, argumen, state, kini)
        if kata == "tambah":
            return _tambah(root, argumen, state, kini)
        if kata == "ubah":
            return _ubah_konten(root, argumen, state, kini)
        if kata == "hapus":
            return _hapus(root, argumen, state, kini)
        if kata == "pulihkan":
            return _pulihkan(root, argumen, state, kini)
    except (_Tidak, BoardError) as e:
        return Balasan(_galat_papan(root, str(e)))
    return Balasan(BANTUAN if kata != "?" else "Perintah tidak dikenal. Ketik bantuan untuk daftarnya.")


# ---------------------------------------------------------------- pilihan, konfirmasi & kabar
def pilih(root: Path, data: str, state: dict, **kw) -> Balasan:
    """Tombol pilihan konten: sama dengan mengetik perintahnya dengan ID itu."""
    if (data or "").startswith("b:"):               # permintaan baru dari chat dan pilihan pembuka
        from dalang import bot_permintaan

        return bot_permintaan.pilih(root, data, state, kw.get("dari"), kw.get("pekerja_cepat"))
    if j := PEKERJAAN_RE.match(data or ""):
        job = progres.cari(root, j.group(1))
        return _kartu(progres.sebagai_pesan(job)) if job else Balasan("Pekerjaan itu sudah tidak ada.")
    if (data or "").startswith("s:") and WEEK_RE.match(data[2:]):      # "Susun jadwal <minggu>": tetap dikonfirmasi
        return jalankan(root, f"/senin {data[2:]}", state, **kw)
    if h := LIHAT_TOMBOL_RE.match(data or ""):
        return _lihat(root, state, kw.get("kini") or time.time(), h.group(1))
    s = SUMBER_RE.match(data or "")
    if s:                                          # sumber klip dipilih lewat tombol: sama dengan mengetik `video ID sumber`
        return jalankan(root, f"video {s.group(2)} {s.group(1)}", state, **kw)
    m = PILIH_RE.match(data or "")
    if not m:
        return Balasan("Pilihan ini tidak dikenal; kirim perintahnya lagi.")
    return jalankan(root, f"{m.group(1)} {m.group(2)}", state, **kw)


def konfirmasi(root: Path, data: str, state: dict, *, kini: float | None = None, pekerja=None, pekerja_cepat=None,
               dari: str | None = None) -> str:
    """Tombol Jalankan/Batal pada pertanyaan konfirmasi."""
    m = KONFIRMASI_RE.match(data or "")
    isi = state.setdefault("konfirmasi", {}).pop(m.group(1), None) if m else None
    if not isi:
        return "Konfirmasi ini sudah dipakai atau tidak dikenal; kirim perintahnya lagi."
    if m.group(2) == "n":
        if isi["jenis"] == "batalkan":
            return f"Oke, {isi['id']} tidak jadi dibatalkan."
        return f"Dibatalkan; {isi['id']} tidak dikerjakan."
    if (kini or time.time()) > isi["sampai"]:
        return "Konfirmasi kedaluwarsa; kirim perintahnya lagi."
    board = _papan(root)
    if isi["jenis"] == "pelajaran":
        return _jalankan_pelajaran(root, isi["isi"])
    if isi["jenis"] == "batalkan":
        return _jalankan_batalkan(root, isi)
    if isi["jenis"] in ("tambah", "ubah"):
        return _jalankan_konten(root, isi, dari)
    if isi["jenis"] in ("hapus", "pulihkan"):
        return _jalankan_arsip(root, isi, dari)
    if isi["jenis"] == "lagu":
        return _jalankan_lagu(root, isi, state)
    if isi["jenis"] == "loloskan":
        try:
            persetujuan.loloskan_qa(board, isi["id"], "chat", root)
        except (persetujuan.PutusanGagal, BoardError) as e:
            return f"{isi['id']} tidak jadi diloloskan: {bahasa.rapikan(str(e))}"
        return f"{isi['id']} diloloskan. Sekarang menunggu persetujuan tayang Anda; ketik kirim untuk melihat kartunya."
    if isi["jenis"] == "naskah_admin":
        return _jalankan_naskah_admin(root, isi)
    if isi["jenis"] == "minggu":
        return _jalankan_minggu(root, isi, state, kini or time.time(), pekerja_cepat, dari)
    try:
        t = board.get(isi["id"])
        if _sidik(t, root) != isi["sidik"]:
            return f"Keadaan {t.id} sudah berubah sejak ditanyakan; kirim perintahnya lagi."
        if isi["jenis"] == "video":
            if isi.get("gaya"):
                edit.gaya_animasi(t.id, root, isi["gaya"])                          # pilihan operator ditetapkan sebelum video dibuat
            revisi.antrekan_buat(t.id, root, isi.get("sumber"), isi.get("suara"))
            hasil = f"Nakula mulai membuat video {t.id}. Hasilnya saya kirim untuk disetujui."
        else:
            _belum_dikerjakan(root, t.id)
            if t.status == Status.siap_disetujui:
                persetujuan.putuskan_tayang(board, t.id, False, "chat", isi["catatan"])
            else:
                board.set_status(t.id, Status.revisi_edit, note=f"revisi admin: {isi['catatan']}", actor="admin(chat)")
            revisi.antrekan(t.id, root, isi["catatan"], gaya=isi.get("gaya"))
            hasil = f"Nakula mulai merevisi {t.id}. Hasilnya saya kirim untuk disetujui."
        if dari:
            asal.catat(root, t.id, dari)
        (pekerja or revisi.mulai_pekerja)(root)
        ingatan.catat_pekerjaan(state, f"video-{t.id}", kini or time.time())
        ingatan.catat_konten(state, t.id, kini or time.time())
    except (_Tidak, BoardError, revisi.RevisiGagal, persetujuan.PutusanGagal, OSError) as e:
        return f"Gagal: {e}"
    return hasil


def _jalankan_minggu(root: Path, isi: dict, state: dict, kini: float, pekerja_cepat, dari: str | None) -> str:
    minggu = isi["id"]
    if _sidik_minggu(root, minggu) != isi["sidik"]:
        return f"Keadaan minggu {minggu} sudah berubah sejak ditanyakan; kirim permintaannya lagi."
    berkas = root / "data" / "permintaan" / f"{minggu}.md"
    sebelum = berkas.read_bytes() if berkas.exists() else None
    try:
        tulis_permintaan(root, minggu, isi, dari, kini)                  # sebelum pekerjaan diantre: pekerja yang sedang jalan langsung membacanya
        antrean.antrekan("minggu", minggu, root, {"riset": isi["riset"], "footage_asli": isi["footage_asli"]})
    except (antrean.AntreanGagal, OSError) as e:
        if sebelum is None:
            berkas.unlink(missing_ok=True)
        else:
            berkas.write_bytes(sebelum)
        return f"Gagal: {e}"
    try:
        (pekerja_cepat or antrean.mulai_pekerja)(root)
    except OSError as e:
        return f"Permintaan diantre, tetapi pekerja gagal dinyalakan ({e}). Jalankan: python main.py dalang kerja"
    ditunggu = state.setdefault("ditunggu", [])
    if f"minggu-{minggu}" not in ditunggu:
        ditunggu.append(f"minggu-{minggu}")
    ingatan.catat_pekerjaan(state, f"minggu-{minggu}", kini)
    return (f"Dimulai: jadwal {minggu} disusun di latar belakang. Saya kabari bila rencananya siap atau bila ada yang gagal. "
            f"Salah minggu? Ketik /batalkan {minggu}.")


def progres_berubah(root: Path, state: dict, kini: float | None = None) -> list[tuple[dict, pesan_mod.Pesan, bool]]:
    """Pekerjaan dari chat ini yang pesan progresnya perlu dikirim atau di-edit: [(entri ingatan, isi, sudah berakhir)].

    Satu pekerjaan = satu pesan: pemanggil menyimpan `id` pesannya di entri itu, lalu memanggil `progres_tercatat`."""
    out = []
    for entri in ingatan.pekerjaan(state):
        if entri.get("berakhir"):
            continue
        job = progres.cari(root, entri["kunci"])
        if not job:
            continue
        berakhir = job["status"] not in progres.AKTIF
        if berakhir and "id" not in entri:               # sudah selesai sebelum sempat ditampilkan: kabar akhirnya cukup
            entri["berakhir"] = True
            continue
        isi = progres.sebagai_pesan(job, kini)
        if pesan_mod.ke_teks(isi) != entri.get("isi"):
            out.append((entri, isi, berakhir))
    return out


def progres_tercatat(entri: dict, isi: pesan_mod.Pesan, berakhir: bool, pesan_id=None) -> None:
    entri["isi"] = pesan_mod.ke_teks(isi)
    entri["berakhir"] = berakhir
    if pesan_id is not None:
        entri["id"] = pesan_id


def kabar_selesai(root: Path, state: dict) -> list[str]:
    """Naskah dan jadwal minggu yang diminta dari chat dan sudah selesai (kegagalan dan video yang jadi sudah dikabarkan lewat
    jalur lain)."""
    out, sisa = [], []
    while state.get("kabar"):                           # hasil pemasangan lagu dari belakang (_jalankan_lagu)
        out.append(state["kabar"].pop(0))
    for kunci in state.get("ditunggu", []):
        job = antrean.keadaan(kunci, root)
        if job and job["status"] in ("antre", "bekerja"):
            sisa.append(kunci)
        elif job and job["status"] == "selesai" and job["jenis"] == "minggu":
            n = sum(1 for t in _papan(root).list(minggu=job["sasaran"]) if t.status != Status.dibatalkan)
            out.append(f"✅ Jadwal {job['sasaran']} siap: {n} konten menunggu persetujuan Anda. Tombolnya dikirim terpisah.")
        elif job and job["status"] == "selesai":
            out.append(f"✅ Naskah {job['sasaran']} selesai dan lolos pemeriksaan. Buat videonya: /video {job['sasaran']}")
    state["ditunggu"] = sisa
    return out
