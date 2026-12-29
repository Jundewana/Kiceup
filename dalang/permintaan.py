"""Permintaan baru dari Panggung (22 Des 2026): tulis maunya apa, taruh bahan, tekan Buat.

Alurnya menumpang jalur yang sudah ada: konten manual di papan → bahan ke footage/masuk/<ID>/ → Buat (= persetujuan rencana oleh
admin) → naskah (Cepot + QA) → video (Nakula) atau gambar. Persetujuan sebelum tayang tetap gerbang terpisah. Kalimat permintaan
disimpan di data/tasks/<ID>/permintaan.json dan dibaca Cepot (kreatif.py) serta Nakula (catatan pekerjaan video di revisi.py).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import date, timedelta
from pathlib import Path

from dalang import fakta, footage, footage_pakai, konten, referensi, tambah_chat
from dalang.board import Board, BoardError
from dalang.schemas import Pilar, Status, Task

ROOT = Path(__file__).resolve().parent.parent
OLEH = "admin(panggung)"
PILAR = tuple(p.value for p in Pilar)
BENTUK = ("video", "carousel", "poster", "foto")          # foto = foto operator ditayangkan apa adanya, tanpa desain
FOTO = {".jpg", ".jpeg"}               # Panggung mengubah semua foto jadi JPEG tegak tanpa EXIF sebelum mengunggah
DETIK_FOTO = 4                         # lama satu foto di dalam video
MAKS_TEKS = 1000
MAKS_JUDUL = 80
MAKS_BYTE = 500 * 1024 * 1024          # satu berkas
MAKS_BERKAS = 12
MIN_DETIK = 12                         # total klip; di bawah ini video pendek pun tidak bisa disusun


class PermintaanGagal(RuntimeError):
    pass


def _papan(root: Path) -> Board:
    return Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")


def _berkas(task_id: str, root: Path) -> Path:
    return root / "data" / "tasks" / task_id / "permintaan.json"


def baca(task_id: str, root: Path = ROOT) -> dict | None:
    try:
        d = json.loads(_berkas(task_id, root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def baca_teks(task_id: str, root: Path = ROOT) -> str:
    return str((baca(task_id, root) or {}).get("teks") or "")


def catatan_video(task_id: str, root: Path = ROOT) -> str:
    """Catatan untuk Nakula: kalimat admin + tautan video contoh (Nakula mengenali tautannya dan meniru polanya)."""
    d = baca(task_id, root) or {}
    contoh = d.get("contoh")
    teks = str(d.get("teks") or "")
    return f"{teks}\nVideo contoh: {contoh}" if contoh and contoh not in teks else teks


def _simpan(task_id: str, isi: dict, root: Path) -> None:
    f = _berkas(task_id, root)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(isi, ensure_ascii=False, indent=1), encoding="utf-8")


def judul_dari(teks: str, pilar: str, root: Path = ROOT) -> str:
    """Judul kerja = baris pertama permintaan; bila memuat klaim di luar akun.yaml, judul netral (permintaannya tetap utuh)."""
    baris = " ".join(re.sub(r"https?://\S+", "", (teks.strip().splitlines() or [""])[0]).split())
    if len(baris) > MAKS_JUDUL:
        baris = baris[:MAKS_JUDUL].rsplit(" ", 1)[0].rstrip(" ,;:")
    if len(baris) < 3 or "[" in baris or "]" in baris or fakta.cek_teks(baris, root, angka=False):
        return f"Permintaan konten {pilar}"
    return baris


def _judul_dari_naskah(task_id: str, root: Path) -> None:
    """Ganti judul mentah (kalimat permintaan, mis. "Kucing") dengan judul tulisan Cepot. Judul kosong atau memuat klaim di luar
    akun.yaml: judul lama dipertahankan."""
    try:
        judul = json.loads((root / "data" / "tasks" / task_id / "kreatif.json").read_text(encoding="utf-8")).get("judul")
    except (OSError, ValueError, AttributeError):
        return
    judul = " ".join(str(judul or "").split())
    if len(judul) > MAKS_JUDUL:
        judul = judul[:MAKS_JUDUL].rsplit(" ", 1)[0].rstrip(" ,;:")
    if len(judul) < 3 or "[" in judul or "]" in judul or fakta.cek_teks(judul, root, angka=False):
        return
    papan = _papan(root)
    if papan.get(task_id).judul_kerja != judul:
        papan.ubah_isi(task_id, {"judul_kerja": judul}, None, "judul dari naskah")


def buat(teks: str, pilar: str, bentuk: str,ada_video: bool, root: Path = ROOT, hari: date | None = None,
         tanggal: str = "", jam: str = "", jumlah: int = 0, pilih_hook: bool = False, contoh: str = "", oleh: str = OLEH) -> Task:
    """Konten baru berstatus Direncanakan. `tanggal` (YYYY-MM-DD) dan `jam` (HH:MM) boleh kosong: diisi slot kosong terdekat."""
    teks = str(teks or "").strip()
    if not 3 <= len(teks) <= MAKS_TEKS:
        raise PermintaanGagal(f"Tulis maunya apa (3 sampai {MAKS_TEKS} huruf).")
    if pilar not in PILAR:
        raise PermintaanGagal(f"Pilar harus salah satu: {', '.join(PILAR)}.")
    if bentuk not in BENTUK:
        raise PermintaanGagal(f"Bentuk harus salah satu: {', '.join(BENTUK)}.")
    contoh = str(contoh or "").strip() if bentuk == "video" else ""
    if contoh and referensi.tautan_dalam(contoh) != contoh:
        raise PermintaanGagal("Video contoh harus satu tautan YouTube, TikTok, Instagram, atau Facebook.")
    contoh = contoh or (referensi.tautan_dalam(teks) or "" if bentuk == "video" else "")
    hari = hari or date.today()
    besok = hari + timedelta(days=1)
    tanggal, jam = str(tanggal or "").strip(), str(jam or "").strip()
    try:
        pilihan = date.fromisoformat(tanggal) if tanggal else besok
    except ValueError:
        raise PermintaanGagal("Tanggal tayang tidak dikenali.") from None
    if pilihan < hari:
        raise PermintaanGagal("Tanggal tayang sudah lewat.")
    iso = pilihan.isocalendar()
    minggu = f"{iso[0]}-W{iso[1]:02d}"
    terpakai = {(t.tanggal_tayang, t.jam_tayang) for t in _papan(root).list(minggu=minggu) if t.status != Status.dibatalkan}
    tanggal, jam = tambah_chat.slot_bawaan(minggu, terpakai, besok, tanggal or None, jam or None)
    if bentuk == "foto":
        from dalang import gambar

        if not 1 <= jumlah <= gambar.MAKS_HALAMAN:
            raise PermintaanGagal(f"Pilih 1 sampai {gambar.MAKS_HALAMAN} foto.")
        format_ = "carousel" if jumlah > 1 else "poster"
    else:
        format_ = "reels_broll" if bentuk == "video" else bentuk
    cara = "footage" if bentuk == "video" and ada_video else "animasi"
    try:
        t = konten.tambah(minggu, pilar, format_, tanggal, jam, judul_dari(teks, pilar, root), oleh, root, cara=cara)
    except konten.KontenGagal as e:
        raise PermintaanGagal(str(e)) from None
    _simpan(t.id, {"teks": teks, "bentuk": bentuk, "dibuat": hari.isoformat(), "dimulai": False,
                   **({"pilih_hook": True} if pilih_hook and bentuk == "video" else {}),
                   **({"contoh": contoh} if contoh else {})}, root)
    return t


UMUR_BRIEF = 45                        # hari; tren yang lebih tua tidak ditawarkan


def _bentuk(format_: str) -> str:
    return format_ if format_ in ("carousel", "poster") else "video"


def ide_tren(k, i, hari: date) -> dict:
    """Satu ide dari kartu tren sebagai isian Permintaan baru. Nama trennya disebut supaya penulis membaca kartunya."""
    from dalang import tren

    sisa = (k.perkiraan_basi - hari).days
    kapan = "Anoman menduga tren ini sudah lewat. " if tren.diduga_basi(k, hari) else (f"Jalur cepat, basi {'hari ini' if not sisa else f'{sisa} hari lagi'}. " if tren.cepat(k, hari) else "")
    # slot otomatis bisa jatuh sesudah trennya basi, jadi tanggalnya disarankan: besok, atau hari ini bila itu hari terakhirnya
    return {"tanggal": str(hari + timedelta(days=1) if sisa >= 1 else hari),
            "teks": f"{i.kalimat} (tren: {k.nama}. Tokoh: {i.tokoh}. {i.situasi} Kesamaannya: {i.kesamaan} Belokannya: {i.belokan})"[:MAKS_TEKS],
            "judul": f"{k.nama}: {i.kalimat}", "alasan": f"{kapan}{i.kesamaan}", "pilar": i.pilar.value, "bentuk": _bentuk(i.format.value),
            "butuh_bahan": False}


def ide(root: Path = ROOT, hari: date | None = None) -> dict:
    """Usulan untuk "Belum ada ide?" dari brief riset terbaru Anoman (tanpa memanggil model): ide terbaik tiap kartu tren yang siap, yang
    paling cepat basi dulu, lalu rekomendasi. Kosong bila tidak ada yang segar."""
    from dalang import brief as brief_mod, tren

    hari = hari or date.today()
    ramai = [ide_tren(k, i, hari) for k in tren.siap(root, hari) for i in k.ide[:1] if i.pilar.value in PILAR][:3]
    for b in brief_mod.semua(root):
        if (hari - b.tanggal_riset).days > UMUR_BRIEF:
            break
        daftar = [{"teks": f"{r.ide.rstrip('. ')}. Pembuka: {r.hook_contoh}"[:MAKS_TEKS], "judul": r.ide, "alasan": r.alasan,
                   "pilar": r.pilar.value, "bentuk": _bentuk(r.format.value), "butuh_bahan": r.butuh_footage_asli}
                  for r in b.rekomendasi if r.pilar.value in PILAR]
        if daftar or ramai:
            return {"tanggal": max(b.tanggal_riset.isoformat(), tren.harian(root)["diperbarui"]), "ide": (ramai + daftar)[:5 + len(ramai)]}
    return {"tanggal": tren.harian(root)["diperbarui"], "ide": ramai}          # brief sudah tua, tren harian masih segar


def _terbuka(task_id: str, root: Path) -> tuple[dict, Task]:
    if not footage_pakai.ID_RE.match(task_id or "") or (d := baca(task_id, root)) is None:
        raise PermintaanGagal("Permintaan tidak ditemukan.")
    try:
        t = _papan(root).get(task_id)
    except BoardError as e:
        raise PermintaanGagal(str(e)) from None
    if d.get("dimulai") or t.status != Status.direncanakan:
        raise PermintaanGagal(f"{task_id} sudah dimulai; bahan tidak bisa ditambah dari halaman ini.")
    return d, t


def tujuan_bahan(task_id: str, nama: str, root: Path = ROOT) -> Path:
    """Jalur aman untuk satu berkas unggahan di footage/masuk/<ID>/."""
    d, _ = _terbuka(task_id, root)
    boleh = {"video": footage_pakai.VIDEO | footage_pakai.AUDIO | FOTO, "foto": FOTO}.get(d["bentuk"])
    if not boleh:
        raise PermintaanGagal("Carousel dan poster didesain tanpa berkas; untuk memakai foto Anda, pilih Video atau Foto apa adanya.")
    nama = Path(str(nama or "").replace("\\", "/")).name
    akhiran = Path(nama).suffix.lower()
    if akhiran not in boleh:
        jenis = "foto" if d["bentuk"] == "foto" else "foto, video (mp4, mov, webm, mkv), dan suara (m4a, mp3, wav)"
        raise PermintaanGagal(f"{nama or 'berkas'}: hanya {jenis}.")
    batang = re.sub(r"[^A-Za-z0-9_\-]+", "_", Path(nama).stem).strip("_")[:60] or "klip"
    folder = footage_pakai.folder_unggah(task_id, root)
    folder.mkdir(parents=True, exist_ok=True)
    if sum(1 for p in folder.iterdir() if p.is_file() and p.suffix != ".part") >= MAKS_BERKAS:
        raise PermintaanGagal(f"Paling banyak {MAKS_BERKAS} berkas.")
    jalur, n = folder / f"{batang}{akhiran}", 2
    while jalur.exists():
        jalur, n = folder / f"{batang}_{n}{akhiran}", n + 1
    return jalur


def _klip(task_id: str, root: Path) -> list[Path]:
    folder = footage_pakai.folder_unggah(task_id, root)
    return sorted(p for p in folder.glob("*") if p.suffix.lower() in footage_pakai.VIDEO) if folder.is_dir() else []


def _foto(task_id: str, root: Path) -> list[Path]:
    """Foto unggahan, urut menurut waktu unggah (= urutan yang dipilih operator)."""
    folder = footage_pakai.folder_unggah(task_id, root)
    daftar = [p for p in folder.glob("*") if p.suffix.lower() in FOTO] if folder.is_dir() else []
    return sorted(daftar, key=lambda p: (p.stat().st_mtime_ns, p.name))


def _ffmpeg(sumber: Path, tujuan: Path, saring: str, *opsi: str, sebelum: tuple[str, ...] = ()) -> None:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise PermintaanGagal("ffmpeg tidak ditemukan.")
    tujuan.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([exe, "-v", "error", "-y", *sebelum, "-i", str(sumber), "-vf", saring, *opsi, str(tujuan)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if r.returncode or not tujuan.is_file():
        tujuan.unlink(missing_ok=True)
        raise PermintaanGagal(f"{sumber.name} tidak terbaca sebagai foto.")


def _foto_ke_klip(task_id: str, root: Path) -> None:
    """Foto untuk video dijadikan klip diam, supaya jalur footage memperlakukannya seperti rekaman (gerak ditambah Nakula)."""
    for p in _foto(task_id, root):
        klip = p.with_name(f"foto_{p.stem}.mp4")
        if not klip.exists():
            _ffmpeg(p, klip, "scale=w='min(1920,iw)':h='min(1920,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,format=yuv420p",
                    "-t", str(DETIK_FOTO), "-r", "30", "-c:v", "libx264", sebelum=("-loop", "1"))


def pasang_foto(task_id: str, root: Path = ROOT) -> str:
    """Foto apa adanya → racik/output/<ID>/gambar_NN.jpg + caption dari naskah. Hanya ukuran yang disesuaikan dengan syarat
    Instagram: carousel 1080×1350 (tepi putih, tanpa memotong); satu foto memakai rasionya sendiri bila sudah sah.
    Mengembalikan path gambar pertama."""
    from dalang import gambar, gatotkaca, revisi

    foto = _foto(task_id, root)[:gambar.MAKS_HALAMAN]
    if not foto:
        raise PermintaanGagal("Fotonya belum terunggah.")
    keluaran = root / "racik" / "output" / task_id
    for lama in gambar.hasil(task_id, root):
        lama.unlink()
    for n, p in enumerate(foto, 1):
        ukuran = gatotkaca.ukuran_jpeg(p.read_bytes())
        if not ukuran:
            raise PermintaanGagal(f"{p.name} tidak terbaca sebagai foto.")
        rasio = ukuran[0] / ukuran[1]
        if len(foto) == 1 and 0.81 <= rasio <= 1.9:
            saring = f"scale={min(1080, max(320, ukuran[0]))}:-2"
        else:
            tinggi = 566 if len(foto) == 1 and rasio > 1.9 else 1350
            saring = (f"scale=1080:{tinggi}:force_original_aspect_ratio=decrease,"
                      f"pad=1080:{tinggi}:(ow-iw)/2:(oh-ih)/2:color=white")
        _ffmpeg(p, keluaran / f"gambar_{n:02d}.jpg", saring, "-frames:v", "1", "-q:v", "3")
    naskah = json.loads((root / "data" / "tasks" / task_id / "kreatif.json").read_text(encoding="utf-8"))
    revisi.tulis_atomik(root / "data" / "tasks" / task_id / "caption.json",
                        {"caption": naskah.get("caption", ""), "hashtags": naskah.get("hashtag") or []})
    revisi.tulis_atomik(root / "racik" / "work" / task_id / "laporan_gambar.json",
                        {"asli": True, "halaman": [{"teks": []} for _ in foto]})          # asli: tidak ada teks yang ditempel
    return (keluaran / "gambar_01.jpg").relative_to(root).as_posix()


def mulai(task_id: str, root: Path = ROOT, oleh: str = OLEH) -> dict:
    """Tombol Buat: periksa bahan, setujui rencananya (atas nama admin), antrekan naskah."""
    from dalang import antrean

    d, t = _terbuka(task_id, root)
    if d["bentuk"] == "foto":
        jumlah, carousel = len(_foto(task_id, root)), t.format.value == "carousel"
        if not jumlah or carousel != (jumlah > 1):
            raise PermintaanGagal("Fotonya belum lengkap; unggah lagi." if carousel or not jumlah else "Poster hanya satu foto.")
    elif d["bentuk"] == "video":
        _foto_ke_klip(task_id, root)
    if klip := _klip(task_id, root):
        total = 0.0
        for p in klip:
            try:
                total += footage.probe(p)[0]
            except Exception:
                raise PermintaanGagal(f"{p.name} tidak terbaca; pastikan berkas videonya utuh.") from None
        if total < MIN_DETIK:
            raise PermintaanGagal(f"Total video baru {total:.0f} detik; tambah klip sampai minimal {MIN_DETIK} detik.")
    elif d.get("klip_stok") and not aset.boleh(task_id, root):
        try:                                                    # tanpa unggahan dan tanpa internet: klip folder harus cukup sekarang
            footage_pakai.dari_folder(task_id, t.pilar.value, MIN_DETIK, root)
        except footage_pakai.FootageGagal as e:
            raise PermintaanGagal(f"Belum ada klip untuk video ini: {e}") from None
    elif "[produksi: footage]" in (t.catatan or "") and not d.get("klip_stok"):
        raise PermintaanGagal("Videonya belum terunggah.")
    if d.get("contoh"):                  # diunduh sekarang: tautan yang gagal diketahui sebelum kuota terpakai
        try:
            referensi.siapkan(d["contoh"], root)
        except referensi.ReferensiGagal as e:
            raise PermintaanGagal(f"Video contoh tidak bisa diambil, jadi belum ada yang dikerjakan. Coba tautan lain (Instagram sering "
                                  f"minta login). Rincian: {str(e)[-160:]}") from None
    board = _papan(root)
    board.set_status(task_id, Status.disetujui, note="disetujui lewat Permintaan baru", actor=oleh)
    _simpan(task_id, {**d, "dimulai": True}, root)
    try:
        return antrean.antrekan("naskah", task_id, root)
    except antrean.AntreanGagal as e:
        raise PermintaanGagal(str(e)) from None


def lanjutkan(task_id: str, root: Path = ROOT, perintah=None) -> str:
    """Sesudah naskah lolos: antrekan video atau gambarnya; foto apa adanya langsung dipasang dan diperiksa.
    Kosong = konten ini bukan dari Permintaan baru."""
    from dalang import gambar, revisi

    d = baca(task_id, root)
    if not d or not d.get("dimulai"):
        return ""
    _judul_dari_naskah(task_id, root)
    if d.get("bentuk") == "foto":
        gambar._ke_dirender(task_id, _papan(root), pasang_foto(task_id, root))
        ok, keluaran = (perintah or revisi.perintah_asli(root))(["dalang.cli", "qa", task_id])
        if not ok:
            raise revisi.RevisiGagal(f"Foto sudah dipasang, tetapi pemeriksaan gagal: {keluaran.strip()[-200:]}")
        return "foto"
    if d.get("bentuk") != "video":
        gambar.antrekan(task_id, root)
        revisi.mulai_pekerja(root)
        return "gambar"
    if d.get("pilih_hook") and not d.get("hook_opsi") and (opsi := opsi_hook(task_id, root)):
        _simpan(task_id, {**d, "hook_opsi": opsi}, root)
        return "hook"                                   # menunggu admin memilih; video diantrekan oleh `pilih_hook`
    _buat_video(task_id, root)
    return "video"


def _buat_video(task_id: str, root: Path) -> None:
    from dalang import revisi

    suara = "manusia" if footage_pakai.rekaman_suara(task_id, root) else None
    revisi.antrekan_buat(task_id, root, "unggah" if _klip(task_id, root) else "folder" if (baca(task_id, root) or {}).get("klip_stok") else None, suara)
    revisi.mulai_pekerja(root)


def _ganti_hook(naskah: dict, hook: str) -> dict:
    awal, *lain = naskah["struktur"]
    return {**naskah, "hook": hook, "struktur": [{**awal, "teks_layar": hook}, *lain]}


def opsi_hook(task_id: str, root: Path = ROOT, client=None) -> list[str]:
    """Pembuka naskah sekarang + paling banyak 2 pengganti yang lolos aturan yang sama dengan naskahnya. Kosong = tidak ada
    pengganti (model gagal atau semuanya ditolak); videonya langsung dibuat dengan pembuka semula."""
    from dalang.agents import kreatif
    from dalang.llm import LLMClient, LLMError, extract_json
    from dalang.schemas import KreatifOutput

    try:
        naskah = json.loads((root / "data" / "tasks" / task_id / "kreatif.json").read_text(encoding="utf-8"))
        berkas = root / "prompts" / "hook_alternatif.md"
        sistem = (berkas if berkas.exists() else ROOT / "prompts" / "hook_alternatif.md").read_text(encoding="utf-8")
        isi = {"permintaan": baca_teks(task_id, root), "hook_sekarang": naskah["hook"],
               "teks_layar": [b.get("teks_layar") for b in naskah["struktur"]]}
        client = client or LLMClient("kreatif", root=root)
        usul = extract_json(client.complete([{"role": "system", "content": sistem},
                                             {"role": "user", "content": json.dumps(isi, ensure_ascii=False)}]))["hook"]
        m = kreatif.masukan_dari_papan(task_id, root)
        galat = lambda n: set(kreatif.validasi_bisnis(KreatifOutput(**n), m, root))
        bawaan = galat(naskah)
    except (OSError, ValueError, KeyError, TypeError, BoardError, LLMError) as e:
        print(f"{task_id}: pilihan pembuka tidak dibuat ({type(e).__name__}); memakai pembuka semula.", flush=True)
        return []
    lolos: list[str] = []
    for h in usul if isinstance(usul, list) else []:
        h = " ".join(str(h).split())
        try:
            if h and h.lower() != naskah["hook"].lower() and h not in lolos and not galat(_ganti_hook(naskah, h)) - bawaan:
                lolos.append(h)
        except ValueError:
            continue
    return [naskah["hook"], *lolos[:2]] if lolos else []


def pilih_hook(task_id: str, nomor: int, root: Path = ROOT) -> str:
    """Admin memilih pembuka: naskah diperbarui lalu video diantrekan. Sekali saja; QA tetap memeriksa sesudah render."""
    from dalang import revisi

    d = baca(task_id, root) if footage_pakai.ID_RE.match(task_id or "") else None
    opsi = (d or {}).get("hook_opsi") or []
    if not opsi or d.get("hook_dipilih"):
        raise PermintaanGagal("Tidak ada pembuka yang sedang menunggu dipilih.")
    if not 0 <= nomor < len(opsi):
        raise PermintaanGagal("Pilihan tidak dikenal.")
    if _papan(root).get(task_id).status != Status.disetujui:
        raise PermintaanGagal(f"{task_id} sudah diproses; pembuka tidak bisa diganti dari sini.")
    f = root / "data" / "tasks" / task_id / "kreatif.json"
    revisi.tulis_atomik(f, _ganti_hook(json.loads(f.read_text(encoding="utf-8")), opsi[nomor]))
    _simpan(task_id, {**d, "hook_dipilih": opsi[nomor]}, root)      # dulu: selama belum tercatat, video tidak boleh diantrekan
    try:
        _buat_video(task_id, root)
    except revisi.RevisiGagal as e:
        _simpan(task_id, d, root)
        raise PermintaanGagal(str(e)) from None
    return opsi[nomor]


def menunggu_pembuka(task_id: str, root: Path = ROOT) -> bool:
    d = baca(task_id, root) or {}
    return bool(d.get("hook_opsi")) and not d.get("hook_dipilih")
