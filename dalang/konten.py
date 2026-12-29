"""Buat dan ubah konten oleh admin (keputusan operator 8 Des 2026), dari Panggung, bot, dan terminal.

- Konten baru masuk `Direncanakan`: tetap lewat persetujuan. Nomor ID-nya di atas semua item rencana dan arsip minggu itu, supaya
  tidak memungut konsep item lain (konten dipasangkan ke rencana lewat nomor ID).
- Tanggal/jam: status tetap (tetap di minggu yang sama).
- Judul/pilar/format: hanya sebelum video atau gambar dibuat; kembali ke `Direncanakan`, naskah lama disisihkan, item rencananya
  ikut diperbarui dan konsep lamanya dibuang.
- Caption: diperiksa ulang QA sebelum bisa tayang.
Teks dari admin tetap diperiksa fakta (placeholder, instansi nyata).
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from dalang import antrean, edit, fakta, gambar, revisi
from dalang import plan as plan_mod
from dalang.board import Board, BoardError
from dalang.schemas import WEEK_RE, Format, Pilar, Status, Task

ROOT = Path(__file__).resolve().parent.parent
MAKS_JUDUL, MAKS_CAPTION, MAKS_HASHTAG = 200, 2200, 30     # 2200 dan 30 = batas caption dan hashtag Instagram
KOLOM = {"judul": "judul_kerja", "pilar": "pilar", "format": "format", "tanggal": "tanggal_tayang", "jam": "jam_tayang"}
KONSEP = {"judul", "pilar", "format"}
TULISAN = {"caption", "hashtag"}
HASHTAG_DI = (("caption.json", "hashtags"), ("kreatif.json", "hashtag"))
BELUM_DIPRODUKSI = (Status.direncanakan, Status.revisi_rencana, Status.disetujui)


class KontenGagal(Exception):
    pass


def _papan(root: Path) -> Board:
    return Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")


def _teks(nilai: str, root: Path, nama: str, maks: int, angka: bool) -> str:
    teks = str(nilai or "").strip()
    if not 3 <= len(teks) <= maks:
        raise KontenGagal(f"{nama} harus 3 sampai {maks} karakter.")
    if "[" in teks or "]" in teks:
        raise KontenGagal(f"{nama} masih memuat tempat kosong dalam kurung siku.")
    if masalah := fakta.cek_teks(teks, root, konteks=nama, angka=angka):
        raise KontenGagal("; ".join(masalah[:3]))
    return teks


def rapikan_hashtag(teks: str) -> list[str]:
    """"o2h, #Kos  #kos" → ["#o2h", "#Kos"]: tanda # ditambahkan, yang kembar dibuang."""
    hasil: dict[str, str] = {}
    for h in re.split(r"[\s,#]+", str(teks or "")):
        if h and not re.fullmatch(r"\w+", h):
            raise KontenGagal(f"Hashtag \"{h}\" hanya boleh huruf, angka, dan garis bawah.")
        if h:
            hasil.setdefault(h.lower(), f"#{h}")
    if not hasil:
        raise KontenGagal("Tulis minimal satu hashtag.")
    if len(hasil) > MAKS_HASHTAG:
        raise KontenGagal(f"{len(hasil)} hashtag; paling banyak {MAKS_HASHTAG}.")
    return list(hasil.values())


def _pilihan(nilai: str, jenis, nama: str) -> str:
    v = str(nilai or "").strip().lower()
    if v not in [x.value for x in jenis]:
        raise KontenGagal(f"{nama} harus salah satu: {', '.join(x.value for x in jenis)}.")
    return v


def _jadwal(minggu: str, tanggal: str, jam: str, root: Path, kecuali: str = "") -> tuple[str, str]:
    tanggal, jam = str(tanggal).strip(), str(jam).strip().replace(".", ":")
    hari = [d.isoformat() for d in plan_mod.week_dates(minggu)]
    if tanggal not in hari:
        raise KontenGagal(f"Tanggal harus di minggu {minggu} ({hari[0]} sampai {hari[-1]}).")
    try:
        jam = f"{datetime.strptime(jam, '%H:%M'):%H:%M}"
    except ValueError:
        raise KontenGagal("Jam ditulis JJ:MM, mis. 19:00.") from None
    bentrok = [t.id for t in _papan(root).list(minggu=minggu)
               if t.id != kecuali and t.status != Status.dibatalkan and (t.tanggal_tayang, t.jam_tayang) == (tanggal, jam)]
    if bentrok:
        raise KontenGagal(f"Bentrok jadwal dengan {', '.join(bentrok)} ({tanggal} {jam}).")
    return tanggal, jam


def _pilar(nilai: str, root: Path) -> str:
    return _pilihan(nilai, Pilar, "Pilar")


def _rencana(minggu: str, root: Path) -> dict | None:
    f = plan_mod.plan_path(minggu, root)
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    except (OSError, ValueError):
        raise KontenGagal(f"{f.name} rusak; perbaiki dulu.") from None


def id_baru(minggu: str, root: Path = ROOT) -> str:
    """Di atas nomor terpakai di papan, di rencana, dan di arsip minggu itu."""
    nomor = [int(t.id.split("-")[1]) for t in _papan(root).list(minggu=minggu)]
    nomor.append(len((_rencana(minggu, root) or {}).get("items") or []))
    for p in (root / "data" / "arsip").glob("*/manifest.json"):
        try:
            nomor += [int(b["id"].split("-")[1]) for b in json.loads(p.read_text(encoding="utf-8"))["baris"] if b.get("minggu") == minggu]
        except (OSError, ValueError, KeyError):
            continue
    n = max(nomor, default=0) + 1
    if n > 99:
        raise KontenGagal(f"Nomor konten minggu {minggu} sudah habis.")
    return f"T{minggu.split('-W')[1]}-{n:02d}"


CARA = ("animasi", "footage")
TANDA_FOOTAGE = "[produksi: footage]"                     # dibaca revisi.alasan_tak_bisa_buat: tidak boleh diam-diam animasi


def _cocok_footage(format_: str) -> None:
    if format_ not in edit.FORMAT_DIDUKUNG:
        raise KontenGagal(f"Footage asli baru bisa untuk format {', '.join(sorted(edit.FORMAT_DIDUKUNG))}, bukan {format_}.")


def tambah(minggu: str, pilar: str, format_: str, tanggal: str, jam: str, judul: str, oleh: str, root: Path = ROOT, *,
           periksa_saja: bool = False, cara: str = "animasi") -> Task:
    cara = str(cara or "animasi").strip().lower()
    if cara not in CARA:
        raise KontenGagal(f"Cara video harus salah satu: {', '.join(CARA)}.")
    if cara == "footage":
        _cocok_footage(_pilihan(format_, Format, "Format"))
    minggu = str(minggu or "").strip().upper()
    if not WEEK_RE.match(minggu):
        raise KontenGagal("Minggu ditulis seperti 2027-W02.")
    try:
        tanggal, jam = _jadwal(minggu, tanggal, jam, root)
    except ValueError as e:
        raise KontenGagal(f"Minggu tidak sah: {e}") from None
    t = Task(id=id_baru(minggu, root), minggu=minggu, pilar=_pilar(pilar, root), format=_pilihan(format_, Format, "Format"),
             judul_kerja=_teks(judul, root, "Judul", MAKS_JUDUL, angka=False), tanggal_tayang=tanggal, jam_tayang=jam,
             status=Status.direncanakan, catatan=f"dibuat manual oleh {oleh}" + (f" {TANDA_FOOTAGE}" if cara == "footage" else ""))
    if periksa_saja:
        return t
    try:
        return _papan(root).add(t)
    except BoardError as e:
        raise KontenGagal(str(e)) from None


def _sudah_diproduksi(task_id: str, root: Path) -> bool:
    return bool((root / "racik" / "output" / task_id / "reel.mp4").exists() or gambar.hasil(task_id, root)
                or (root / "racik" / "remotion" / "src" / "videos" / task_id).exists()
                or (root / "data" / "tasks" / task_id / "skit.json").exists())


def periksa_ubah(task_id: str, perubahan: dict, root: Path = ROOT) -> dict:
    """Validasi tanpa menulis. Mengembalikan nilai yang akan ditulis, status sesudahnya, dan akibatnya dalam kalimat."""
    task_id = str(task_id or "").strip().upper()
    try:
        t = _papan(root).get(task_id)
    except BoardError as e:
        raise KontenGagal(str(e)) from None
    if t.ig_media_id or t.status in (Status.tayang, Status.dievaluasi):
        raise KontenGagal(f"{t.id} sudah tayang; tidak bisa diubah.")
    if t.status == Status.dibatalkan:
        raise KontenGagal(f"{t.id} sudah dibatalkan.")
    for j in (antrean.keadaan(f"naskah-{t.id}", root), revisi.keadaan(t.id, root)):
        if j and j["status"] in ("antre", "bekerja"):
            raise KontenGagal(f"{t.id} sedang dikerjakan agen; tunggu selesai.")
    asing = set(perubahan) - set(KOLOM) - {"caption", "hashtag"}
    if asing:
        raise KontenGagal(f"Tidak bisa diubah: {', '.join(sorted(asing))}.")

    lama = {"judul": t.judul_kerja, "pilar": t.pilar.value, "format": t.format.value, "tanggal": t.tanggal_tayang, "jam": t.jam_tayang,
            "caption": caption(t.id, root), "hashtag": " ".join(hashtag(t.id, root))}
    if perubahan.get("hashtag") is not None:
        perubahan = {**perubahan, "hashtag": " ".join(rapikan_hashtag(perubahan["hashtag"]))}
    baru = {k: str(v).strip() for k, v in perubahan.items() if v is not None and str(v).strip() != lama[k]}
    if not baru:
        raise KontenGagal("Tidak ada yang berubah.")
    if "judul" in baru:
        baru["judul"] = _teks(baru["judul"], root, "Judul", MAKS_JUDUL, angka=False)
    if "pilar" in baru:
        baru["pilar"] = _pilar(baru["pilar"], root)
    if "format" in baru:
        baru["format"] = _pilihan(baru["format"], Format, "Format")
        if TANDA_FOOTAGE in (t.catatan or ""):
            _cocok_footage(baru["format"])
    if {"tanggal", "jam"} & set(baru):
        baru["tanggal"], baru["jam"] = _jadwal(t.minggu, baru.get("tanggal", lama["tanggal"]), baru.get("jam", lama["jam"]), root, t.id)
        for k in ("tanggal", "jam"):
            if baru[k] == lama[k]:
                del baru[k]
        if not baru:
            raise KontenGagal("Tidak ada yang berubah.")
    akibat, status = [], t.status
    if KONSEP & set(baru):
        if t.status not in BELUM_DIPRODUKSI or _sudah_diproduksi(t.id, root):
            raise KontenGagal(f"{t.id} sudah dibuat videonya/gambarnya; judul, pilar, dan format tidak bisa diganti. "
                              "Hapus lalu buat konten baru.")
        if TULISAN & set(baru):
            raise KontenGagal("Ubah caption terpisah: mengganti judul/pilar/format membuat naskah dan caption ditulis ulang.")
        status = Status.direncanakan
        akibat.append("Kembali ke Direncanakan dan perlu disetujui lagi; naskah lama disisihkan.")
    if TULISAN & set(baru):
        if not lama["caption"]:
            raise KontenGagal(f"{t.id} belum punya caption; tunggu naskahnya ditulis.")
        if "caption" in baru:
            baru["caption"] = _teks(baru["caption"], root, "Caption", MAKS_CAPTION, angka=True)
        if t.status in (Status.siap_disetujui, Status.terjadwal, Status.revisi_edit, Status.dirender):
            status = Status.dirender
        akibat.append("Yudistira memeriksa ulang; konten baru bisa tayang bila lolos dan Anda setujui lagi.")
    if not akibat:
        akibat.append("Hanya jadwal; status tetap.")
    return {"id": t.id, "minggu": t.minggu, "status_lama": t.status.value, "status_baru": status.value, "perubahan": baru,
            "akibat": akibat}


def hashtag(task_id: str, root: Path = ROOT) -> list[str]:
    for nama, kunci in HASHTAG_DI:
        try:
            isi = json.loads((root / "data" / "tasks" / task_id / nama).read_text(encoding="utf-8")).get(kunci)
        except (OSError, ValueError, AttributeError):
            continue
        if isi:
            return [str(h) for h in isi]
    return []


def caption(task_id: str, root: Path = ROOT) -> str:
    for nama in ("caption.json", "kreatif.json"):
        try:
            teks = json.loads((root / "data" / "tasks" / task_id / nama).read_text(encoding="utf-8")).get("caption")
        except (OSError, ValueError, AttributeError):
            continue
        if teks:
            return str(teks).strip()
    return ""


def _tulis_caption(task_id: str, baru: dict, root: Path) -> None:
    for nama, kunci in HASHTAG_DI:
        f = root / "data" / "tasks" / task_id / nama
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            if "caption" in baru:
                d["caption"] = baru["caption"]
            if "hashtag" in baru:
                d[kunci] = baru["hashtag"].split()
            f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _sisihkan_naskah(task_id: str, root: Path) -> None:
    tujuan = root / "data" / "arsip" / "_ganti" / f"{datetime.now():%Y%m%d-%H%M%S%f}_{task_id}"
    for rel in (f"data/tasks/{task_id}", f"data/jobs/naskah-{task_id}.json"):
        if (root / rel).exists():
            (tujuan / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(root / rel), str(tujuan / rel))


def _perbarui_rencana(t: Task, baru: dict, root: Path) -> None:
    """Item rencana mengikuti papan (kalau tidak, pemulihan dari arsip dan Cepot memakai isi lama)."""
    r = _rencana(t.minggu, root)
    i = int(t.id.split("-")[1]) - 1
    if not r or not 0 <= i < len(r.get("items") or []):
        return
    item = r["items"][i]
    item.update({KOLOM[k]: v for k, v in baru.items() if k in KOLOM})
    if KONSEP & set(baru):
        item["konsep"] = None
        item["dari_rekomendasi"] = []
    plan_mod.plan_path(t.minggu, root).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")


def ubah(task_id: str, perubahan: dict, oleh: str, root: Path = ROOT, *, periksa_qa=None) -> dict:
    r = periksa_ubah(task_id, perubahan, root)
    board = _papan(root)
    t = board.get(r["id"])
    baru = r["perubahan"]
    tujuan = Status(r["status_baru"])
    catatan = f"diubah {', '.join(sorted(baru))} oleh {oleh}"
    if KONSEP & set(baru):
        _sisihkan_naskah(t.id, root)
    if TULISAN & set(baru):
        _tulis_caption(t.id, baru, root)
        if tujuan == Status.dirender and t.status != Status.dirender:              # lewat jalur sah: ... → Revisi edit → Dirender
            if t.status != Status.revisi_edit:
                board.set_status(t.id, Status.revisi_edit, note=catatan, actor=oleh)
            board.set_status(t.id, Status.dirender, note=f"{' dan '.join(sorted(TULISAN & set(baru)))} diubah: diperiksa ulang", actor=oleh)
    kolom = {KOLOM[k]: v for k, v in baru.items() if k in KOLOM}
    if kolom:
        board.ubah_isi(t.id, kolom, tujuan if KONSEP & set(baru) else None, catatan)
        _perbarui_rencana(t, baru, root)
    if TULISAN & set(baru) and tujuan in (Status.dirender, Status.disetujui):
        try:
            (periksa_qa or _qa_latar)(root, t.id)
        except OSError as e:
            r["akibat"].append(f"QA tidak bisa dinyalakan ({e}); jalankan: dalang qa {t.id}")
    return r


def _qa_latar(root: Path, task_id: str) -> None:
    revisi.jalankan_terpisah(root, root / "data" / "logs" / "revisi.log", "qa", task_id)
