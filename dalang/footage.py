"""Indeks footage stok yang disediakan operator: footage/INDEX.csv (file, deskripsi, tag, durasi_detik, orientasi).

`tag` dipisah titik koma dan memuat nama pilar (skit/fakta/lore/selingan) dan/atau `bicara`. Perencana memilih
format berdasarkan indeks ini; kekurangan dilaporkan sebagai `daftar_footage_dicari` untuk operator (bukan jadwal rekaman).
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COLS = ["file", "deskripsi", "tag", "durasi_detik", "orientasi"]


@dataclass(frozen=True)
class Klip:
    file: str
    deskripsi: str
    tag: frozenset[str]
    durasi_detik: float
    orientasi: str


def index_path(root: Path = ROOT) -> Path:
    return root / "footage" / "INDEX.csv"


def load_index(root: Path = ROOT) -> list[Klip]:
    p = index_path(root)
    if not p.exists():
        return []
    with open(p, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        missing = set(COLS) - set(rd.fieldnames or [])
        if missing:
            raise ValueError(f"{p.name}: kolom hilang {sorted(missing)}")
        return [Klip(r["file"], r["deskripsi"], frozenset(t.strip().lower() for t in r["tag"].split(";") if t.strip()),
                     float(r["durasi_detik"] or 0), r["orientasi"]) for r in rd if r["file"].strip() and _di_dalam_footage(r["file"], root)]


def _di_dalam_footage(file: str, root: Path) -> bool:
    """Hanya berkas di dalam footage/ yang boleh jadi klip (mis. bukan ../referensi/…, video orang lain)."""
    return (root / "footage" / file).resolve().is_relative_to((root / "footage").resolve())


FOLDER_TAG = {"skit": "skit", "fakta": "fakta", "lore": "lore", "selingan": "selingan", "podcast": "bicara;fakta", "bicara": "bicara;fakta"}
LICENSE_COLS = ["file", "sumber", "url", "lisensi", "tanggal_unduh"]
MAKS_DURASI_STOK = 300  # klip stok > 5 menit hampir pasti rekaman utuh (podcast/film), bukan stok bebas lisensi


def probe(path: Path) -> tuple[float, str]:
    """(durasi detik, orientasi) lewat ffprobe. Orientasi: 9:16 / 16:9 / 1:1."""
    import subprocess
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.split()
    w, h = (int(x) for x in out[0].split(","))
    return float(out[1]), "9:16" if h > w else "16:9" if w > h else "1:1"


def skip_reason(path: Path, durasi: float) -> str | None:
    if "istockphoto" in path.name.lower():
        return "pratinjau iStock berwatermark, bukan stok bebas lisensi"
    if durasi > MAKS_DURASI_STOK:
        return f"durasi {durasi / 60:.0f} menit: rekaman utuh (podcast/film), bukan klip stok bebas lisensi"
    return None


def scan_new(root: Path = ROOT) -> tuple[list[dict], list[tuple[str, str]]]:
    """Cari video di footage/stock/<folder>/ yang belum ada di INDEX.csv. Kembalikan (baris baru, [(file, alasan dilewati)])."""
    known = {k.file for k in load_index(root)}
    stock = root / "footage" / "stock"
    baru, lewat = [], []
    for p in sorted(stock.rglob("*")):
        if p.suffix.lower() not in {".mp4", ".mov", ".webm", ".mkv"}:
            continue
        if any(part.startswith("_") for part in p.relative_to(stock).parts[:-1]):
            continue  # folder berawalan "_" (mis. _dikecualikan) tidak diindeks
        rel = p.relative_to(root / "footage").as_posix()
        if rel in known:
            continue
        dur, ori = probe(p)
        why = skip_reason(p, dur)
        if why:
            lewat.append((rel, why))
            continue
        folder = p.parent.name
        baru.append({"file": rel, "deskripsi": f"{folder} (deskripsi belum diisi operator)",
                     "tag": FOLDER_TAG.get(folder.lower(), folder.lower()), "durasi_detik": round(dur, 1), "orientasi": ori})
    return baru, lewat


def append_rows(baru: list[dict], root: Path = ROOT) -> None:
    import csv as _csv
    from datetime import date
    for name, cols, rows in (
        ("INDEX.csv", COLS, baru),
        ("LICENSES.csv", LICENSE_COLS, [{"file": r["file"], "sumber": "belum diverifikasi", "url": "",
                                         "lisensi": "belum diverifikasi", "tanggal_unduh": date.today().isoformat()} for r in baru]),
    ):
        p = root / "footage" / name
        new_file = not p.exists() or p.stat().st_size == 0
        with open(p, "a", newline="", encoding="utf-8") as f:
            w = _csv.DictWriter(f, fieldnames=cols)
            if new_file:
                w.writeheader()
            w.writerows(rows)


def count_for(klips: list[Klip], *tags: str) -> int:
    """Jumlah klip yang memuat SEMUA tag."""
    want = {t.lower() for t in tags}
    return sum(1 for k in klips if want <= k.tag)
