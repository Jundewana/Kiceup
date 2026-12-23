"""Hapus = pindah ke arsip (keputusan operator 8 Des 2026): satu konten atau satu minggu, bisa dipulihkan.

Baris papan dikeluarkan dan semua berkasnya dipindah ke data/arsip/<waktu>_<sasaran>/ (manifest.json mencatat asalnya). Berkas
WAJIB ikut dipindah karena ID dipakai ulang: tanpa itu konten baru memungut naskah atau video konten lama. Yang sudah tayang
dan yang sedang dikerjakan agen tidak bisa dihapus. Log (board.log, events.jsonl) tidak diubah: itu jejak, bukan data kerja.
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from dalang import antrean, asal, footage_pakai, revisi
from dalang.board import Board, BoardError
from dalang.schemas import WEEK_RE, Status, Task

ROOT = Path(__file__).resolve().parent.parent
ID_RE = re.compile(r"^T\d{2}-\d{2}$")
NAMA_RE = re.compile(r"^\d{8}-\d{6}_[\w-]+$")
PER_KONTEN = ("data/tasks/{i}", "data/jobs/naskah-{i}.json", "racik/output/{i}", "racik/work/{i}", "racik/desain/tugas/{i}",
              "racik/remotion/src/videos/{i}", "racik/remotion/public/{i}", "footage/masuk/{i}")
PER_MINGGU = ("data/plans/{m}.json", "data/briefs/{m}.md", "data/permintaan/{m}.md", "data/catatan/{m}.md",
              "data/jobs/minggu-{m}.json", "data/jobs/rencana-{m}.json")


class ArsipGagal(Exception):
    pass


def _papan(root: Path) -> Board:
    return Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")


def periksa(sasaran: str, root: Path = ROOT) -> dict:
    """Apa yang akan terjadi bila `sasaran` (ID konten atau minggu) dihapus, tanpa mengubah apa pun. `tolak` kosong = boleh."""
    sasaran = (sasaran or "").strip().upper()
    board = _papan(root)
    if ID_RE.match(sasaran):
        tugas = [t for t in board.list() if t.id == sasaran]
        if not tugas:
            raise ArsipGagal(f"{sasaran} tidak ada di papan.")
        minggu = tugas[0].minggu
        habis = len(board.list(minggu=minggu)) == 1            # konten terakhir: rencana dan brief minggunya ikut diarsipkan
        jenis = "konten"
    elif WEEK_RE.match(sasaran):
        minggu, jenis, habis = sasaran, "minggu", True
        tugas = board.list(minggu=minggu)
    else:
        raise ArsipGagal(f"Sasaran tidak dikenal: {sasaran!r}. Pakai ID konten (T02-03) atau minggu (2027-W02).")
    berkas = [p.format(i=t.id) for t in tugas for p in PER_KONTEN]
    if habis:
        berkas += [p.format(m=minggu) for p in PER_MINGGU]
    berkas = [b for b in berkas if (root / b).exists()]
    if not tugas and not berkas:
        raise ArsipGagal(f"Tidak ada apa pun untuk minggu {minggu}.")

    tolak = [f"{t.id} sudah tayang di Instagram; tidak bisa dihapus." for t in tugas
             if t.ig_media_id or t.status in (Status.tayang, Status.dievaluasi)]
    for t in tugas:
        jalan = [antrean.keadaan(f"naskah-{t.id}", root), revisi.keadaan(t.id, root)]
        if any(j and j["status"] == "bekerja" for j in jalan):
            tolak.append(f"{t.id} sedang dikerjakan agen; tunggu selesai.")
    if habis:
        for kunci in (f"minggu-{minggu}", f"rencana-{minggu}"):
            j = antrean.keadaan(kunci, root)
            if j and j["status"] == "bekerja":
                tolak.append(f"Jadwal {minggu} sedang disusun; tunggu selesai.")
    keluaran = [root / "racik" / "output" / t.id for t in tugas]
    hasil = {"video": sum((d / "reel.mp4").is_file() for d in keluaran),
             "gambar": sum(len(list(d.glob("gambar_[0-9][0-9].jpg"))) for d in keluaran),
             "naskah": sum((root / "data" / "tasks" / t.id / "kreatif.json").is_file() for t in tugas)}
    return {"sasaran": sasaran, "jenis": jenis, "minggu": minggu, "tolak": tolak, "berkas": berkas, "hasil": hasil,
            "konten": [{"id": t.id, "status": t.status.value, "judul": t.judul_kerja} for t in tugas]}


def ringkas(r: dict) -> str:
    """Kalimat untuk layar konfirmasi (CLI, chat)."""
    baris = [f"Hapus {'minggu' if r['jenis'] == 'minggu' else 'konten'} {r['sasaran']}: {len(r['konten'])} konten dipindah ke arsip."]
    baris += [f"- {k['id']} ({k['status']}) {k['judul'][:60]}" for k in r["konten"][:10]]
    h = r["hasil"]
    baris.append(f"Ikut dipindah: {h['video']} video, {h['gambar']} gambar, {h['naskah']} naskah.")
    if any(b.startswith(("data/plans/", "data/briefs/")) for b in r["berkas"]):
        baris.append(f"Rencana dan brief {r['minggu']} ikut diarsipkan.")
    baris.append("Bisa dipulihkan.")
    return "\n".join(baris)


def _indeks_video(root: Path) -> Path:
    return root / "racik" / "remotion" / "src" / "videos" / "index.ts"


def _cabut_video(task_id: str, root: Path) -> bool:
    """Lepas pendaftaran komposisi dari index.ts; True bila memang terdaftar."""
    f = _indeks_video(root)
    if not f.exists():
        return False
    teks = f.read_text(encoding="utf-8")
    baru = "".join(b for b in teks.splitlines(keepends=True)
                   if f"from './{task_id}/Video'" not in b and not b.strip().startswith(f"'{task_id}':"))
    if baru == teks:
        return False
    f.write_text(baru, encoding="utf-8")
    return True


def _daftar_video(task_id: str, root: Path) -> None:
    f = _indeks_video(root)
    teks = f.read_text(encoding="utf-8")
    if f"'{task_id}':" in teks:
        return
    nama = task_id.replace("-", "_")
    teks = teks.replace("\nexport const VIDEO", f"import {{Video as {nama}}} from './{task_id}/Video';\n\nexport const VIDEO", 1)
    f.write_text(teks.replace("\n};", f"\n  '{task_id}': {nama},\n}};", 1), encoding="utf-8")


def _pindah(pasangan: list[tuple[Path, Path]]) -> None:
    """Pindahkan semuanya atau tidak sama sekali (Windows menolak memindah berkas yang sedang dibuka)."""
    sudah = []
    try:
        for asal_, tujuan in pasangan:
            tujuan.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(asal_), str(tujuan))
            sudah.append((asal_, tujuan))
    except OSError as e:
        for asal_, tujuan in reversed(sudah):
            shutil.move(str(tujuan), str(asal_))
        raise ArsipGagal(f"Tidak bisa memindah berkas (sedang dibuka?): {e}") from None


def hapus(sasaran: str, oleh: str, root: Path = ROOT) -> dict:
    r = periksa(sasaran, root)
    if r["tolak"]:
        raise ArsipGagal(" ".join(r["tolak"]))
    ids = [k["id"] for k in r["konten"]]
    board = _papan(root)
    baris = [t.model_dump(mode="json") for t in board.list() if t.id in ids]
    terpakai = {f: i for f, i in footage_pakai.terpakai(root).items() if i in ids}
    nama = f"{datetime.now():%Y%m%d-%H%M%S}_{r['sasaran']}"
    d = root / "data" / "arsip" / nama
    if d.exists():
        raise ArsipGagal("Arsip dengan nama sama baru saja dibuat; coba lagi sebentar.")
    _pindah([(root / b, d / "berkas" / b) for b in r["berkas"]])
    manifest = {"sasaran": r["sasaran"], "jenis": r["jenis"], "minggu": r["minggu"], "oleh": oleh,
                "waktu": f"{datetime.now():%Y-%m-%d %H:%M:%S}", "baris": baris, "berkas": r["berkas"], "terpakai": terpakai,
                "video": [i for i in ids if _cabut_video(i, root)]}
    d.mkdir(parents=True, exist_ok=True)
    (d / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    board.keluarkan(ids, f"{r['sasaran']} oleh {oleh} → data/arsip/{nama}")
    for i in ids:
        footage_pakai.lepas(i, root)
    if ids:
        asal.hapus(root, *ids)
    return {**r, "arsip": nama}


def daftar(root: Path = ROOT) -> list[dict]:
    """Arsip yang masih bisa dipulihkan, terbaru dulu."""
    out = []
    for p in sorted((root / "data" / "arsip").glob("*/manifest.json"), reverse=True):
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out.append({"nama": p.parent.name, "sasaran": m.get("sasaran"), "waktu": m.get("waktu"), "oleh": m.get("oleh"),
                    "konten": [b.get("id") for b in m.get("baris") or []]})
    return out


def musnahkan(nama: str, ketik: str, oleh: str, root: Path = ROOT) -> dict:
    """Hapus SELAMANYA satu arsip (tidak bisa dipulihkan). Hanya Panggung dan terminal, tidak lewat bot. `ketik` harus sama
    persis dengan sasarannya (mis. 2026-W50) supaya salah tekan tidak cukup."""
    if not NAMA_RE.match(nama or ""):
        raise ArsipGagal(f"Nama arsip tidak sah: {nama!r}.")
    d = root / "data" / "arsip" / nama
    try:
        m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ArsipGagal(f"Arsip {nama} tidak ada atau rusak.") from None
    if (ketik or "").strip().upper() != str(m.get("sasaran", "")).upper():
        raise ArsipGagal(f"Ketik persis {m.get('sasaran')} untuk menghapus selamanya.")
    try:
        shutil.rmtree(d)
    except OSError as e:
        raise ArsipGagal(f"Tidak bisa menghapus (berkas sedang dibuka?): {e}") from None
    log = root / "data" / "logs" / "board.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  ARSIP {nama} DIHAPUS SELAMANYA oleh {oleh}\n")
    return {"nama": nama, "sasaran": m["sasaran"], "konten": [b.get("id") for b in m.get("baris") or []]}


def _cocok_dengan_minggu(m: dict, tugas: list[Task], root: Path) -> None:
    """Pemulihan tidak boleh mencampur isi lama dengan minggu yang sudah disusun ulang, atau berebut dengan agen yang sedang
    menyusunnya. Konten dipasangkan ke item rencana lewat nomor ID, jadi rencana yang berbeda = konsep yang salah."""
    minggu = m["minggu"]
    for kunci in (f"minggu-{minggu}", f"rencana-{minggu}"):
        j = antrean.keadaan(kunci, root)
        if j and j["status"] in ("antre", "bekerja"):
            raise ArsipGagal(f"Jadwal {minggu} sedang disusun; tunggu selesai atau batalkan dulu.")
    rencana = f"data/plans/{minggu}.json"
    if rencana in m["berkas"]:                           # arsip membawa rencananya sendiri: minggu itu harus kosong
        if _papan(root).list(minggu=minggu):
            raise ArsipGagal(f"Tidak bisa dipulihkan karena sudah ada yang baru di {minggu}. Hapus yang baru dulu.")
        return
    if not (root / rencana).exists() or not tugas:
        return
    try:
        item = json.loads((root / rencana).read_text(encoding="utf-8"))["items"]
        beda = [t.id for t in tugas
                if not 0 < int(t.id.split("-")[1]) <= len(item) or item[int(t.id.split("-")[1]) - 1]["judul_kerja"] != t.judul_kerja]
    except (OSError, ValueError, KeyError, TypeError):
        beda = [t.id for t in tugas]
    if beda:
        raise ArsipGagal(f"{', '.join(beda)} tidak bisa dipulihkan: rencana {minggu} sudah berbeda dari saat dihapus "
                         "(minggunya disusun ulang). Hapus minggu yang baru dulu.")


def pulihkan(nama: str, oleh: str, root: Path = ROOT) -> dict:
    """Kembalikan satu arsip. Ditolak bila ID atau berkasnya sudah dipakai lagi (tidak pernah menimpa)."""
    if not NAMA_RE.match(nama or ""):
        raise ArsipGagal(f"Nama arsip tidak sah: {nama!r}.")
    d = root / "data" / "arsip" / nama
    try:
        m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ArsipGagal(f"Arsip {nama} tidak ada atau rusak.") from None
    tugas = [Task(**b) for b in m["baris"]]
    board = _papan(root)
    ada = {t.id for t in board.list()}
    bentrok = sorted(t.id for t in tugas if t.id in ada)
    tertimpa = [b for b in m["berkas"] if (root / b).exists()]
    if bentrok or tertimpa:
        raise ArsipGagal("Tidak bisa dipulihkan karena sudah ada yang baru: " + ", ".join((bentrok or tertimpa)[:5])
                         + ". Hapus yang baru dulu.")
    _cocok_dengan_minggu(m, tugas, root)
    _pindah([(d / "berkas" / b, root / b) for b in m["berkas"] if (d / "berkas" / b).exists()])
    try:
        board.masukkan(tugas, f"dari data/arsip/{nama} oleh {oleh}")
    except BoardError as e:
        _pindah([(root / b, d / "berkas" / b) for b in m["berkas"] if (root / b).exists()])
        raise ArsipGagal(str(e)) from None
    for i in m.get("video") or []:
        _daftar_video(i, root)
    for i in {v for v in (m.get("terpakai") or {}).values()}:
        footage_pakai.tandai(i, [f for f, v in m["terpakai"].items() if v == i], root)
    shutil.rmtree(d, ignore_errors=True)
    return {"nama": nama, "sasaran": m["sasaran"], "konten": [t.id for t in tugas]}
