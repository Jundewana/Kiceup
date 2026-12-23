"""Log kejadian Dalang: satu baris JSON per serah terima/selesai kerja di data/logs/events.jsonl.

Bentuk baris: {"ts": "2026-11-27T16:01:16", "dari": "Perencana", "ke": "Admin", "aksi": "rencana dibuat",
               "id_tugas": "T49-01", "minggu": "2026-W49"}   (id_tugas & minggu boleh kosong)
Dipakai oleh Panggung Dalang (dasbor + replay) dan ekspor timeline.json untuk video demo.
Kegagalan menulis log TIDAK boleh menggagalkan kerja agen: emit() hanya mencetak peringatan.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

from dalang.schemas import Status

ROOT = Path(__file__).resolve().parent.parent
# Kunci internal (stabil, dipakai di log & kode) → tokoh wayang untuk tampilan. Racik tetap nama modul editor video.
TOKOH: dict[str, dict[str, str]] = {
    "Dalang":    {"nama": "Dalang",     "peran": "Orkestrator",          "inisial": "D"},
    "Riset":     {"nama": "Anoman",     "peran": "Peneliti tren",        "inisial": "A"},
    "Perencana": {"nama": "Kresna",     "peran": "Penyusun strategi",    "inisial": "K"},
    "Kreatif":   {"nama": "Cepot",      "peran": "Penulis naskah",       "inisial": "C"},
    "Racik":     {"nama": "Nakula",     "peran": "Penyunting video",     "inisial": "N"},
    "QA":        {"nama": "Yudistira",  "peran": "Penjaga kejujuran",    "inisial": "Y"},
    "Admin":     {"nama": "Persetujuan", "peran": "Admin (Anda)",        "inisial": "✓"},
    "Unggah":    {"nama": "Gatotkaca",  "peran": "Pengunggah",           "inisial": "G"},
    "Instagram": {"nama": "Instagram",  "peran": "Akun tes",             "inisial": "IG"},
    "Analis":    {"nama": "Sadewa",     "peran": "Pembaca Insights",     "inisial": "S"},
}
AGEN = list(TOKOH)

# Peralihan status papan tugas → (dari, ke): siapa menyerahkan ke siapa.
STATUS_ALUR: dict[Status, tuple[str, str]] = {
    Status.direncanakan: ("Perencana", "Admin"),
    Status.revisi_rencana: ("Admin", "Perencana"),
    Status.disetujui: ("Admin", "Kreatif"),
    Status.menunggu_rekaman: ("Kreatif", "Racik"),
    Status.diganti_format: ("Perencana", "Racik"),
    Status.siap_diedit: ("Kreatif", "Racik"),
    Status.dianalisis: ("Racik", "Racik"),
    Status.dirender: ("Racik", "QA"),
    Status.siap_disetujui: ("QA", "Admin"),
    Status.revisi_edit: ("QA", "Racik"),
    Status.terjadwal: ("Admin", "Unggah"),
    Status.tayang: ("Unggah", "Instagram"),
    Status.dievaluasi: ("Analis", "Riset"),
    Status.dibatalkan: ("Admin", "Admin"),
}


def events_path(root: Path = ROOT) -> Path:
    return root / "data" / "logs" / "events.jsonl"


def _minggu_dari_id(id_tugas: str, minggu: str) -> str:
    return minggu


def emit(dari: str, ke: str, aksi: str, id_tugas: str = "", minggu: str = "", *, path: Path | None = None,
         ts: datetime | None = None) -> dict | None:
    """Tambahkan satu kejadian. Mengembalikan barisnya (atau None bila gagal menulis)."""
    if dari not in AGEN or ke not in AGEN:
        raise ValueError(f"agen tidak dikenal: {dari!r} → {ke!r}; pilihan {AGEN}")
    row = {"ts": (ts or datetime.now()).strftime("%Y-%m-%dT%H:%M:%S"), "dari": dari, "ke": ke, "aksi": aksi,
           "id_tugas": id_tugas, "minggu": minggu}
    p = Path(path or events_path())
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as e:
        print(f"[peringatan] gagal menulis events.jsonl: {e}", file=sys.stderr)
        return None
    return row


def read_events(path: Path | None = None, minggu: str | None = None) -> list[dict]:
    p = Path(path or events_path())
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue                      # baris rusak dilewati, jangan menjatuhkan dasbor
        if minggu and not _cocok_minggu(e, minggu):
            continue
        out.append(e)
    return out


def _cocok_minggu(e: dict, minggu: str) -> bool:
    if e.get("minggu"):
        return e["minggu"] == minggu
    nomor = minggu.split("-W")[-1]
    return str(e.get("id_tugas", "")).startswith(f"T{nomor}-")


def export_timeline(minggu: str, path: Path | None = None) -> dict:
    """timeline.json untuk komposisi Remotion: detik sejak kejadian pertama + label yang sudah dirangkai."""
    ev = sorted(read_events(path, minggu), key=lambda e: e["ts"])
    if not ev:
        return {"minggu": minggu, "mulai": None, "durasi_detik": 0, "kejadian": []}
    t0 = datetime.fromisoformat(ev[0]["ts"])
    rows = []
    for e in ev:
        t = (datetime.fromisoformat(e["ts"]) - t0).total_seconds()
        rows.append({"detik": t, "jam": e["ts"][11:16], "agen_dari": e["dari"], "agen_ke": e["ke"], "label": e["aksi"],
                     "id_tugas": e.get("id_tugas", "")})
    return {"minggu": minggu, "mulai": ev[0]["ts"], "durasi_detik": rows[-1]["detik"], "kejadian": rows}


# ------------------------------------------------------------------ yang sudah diarsipkan tidak ikut digambar
_ARSIP = re.compile(r"^(\S+) (\S+)\s+(T\d{2}-\d{2}) (DIARSIPKAN|DIPULIHKAN)\b(?:[^:]*: (\S+) oleh)?")


def tanpa_yang_diarsipkan(evs: list[dict], board_log: Path, minggu: str) -> list[dict]:
    """ID dan nomor minggu dipakai ulang sesudah diarsipkan: tanpa ini jalur lama tampak sudah dilewati konten baru. Log kejadian
    tidak diubah; yang dipulihkan muncul lagi."""
    try:
        baris = board_log.read_text(encoding="utf-8").splitlines()
    except OSError:
        return evs
    batas_id: dict[str, str] = {}
    batas_minggu: dict[str, str] = {}                      # ID → waktu seluruh minggu ini diarsipkan lewat ID itu
    for b in baris:
        if not (m := _ARSIP.match(b)):
            continue
        waktu, task_id = f"{m[1]}T{m[2]}", m[3]
        if m[4] == "DIPULIHKAN":
            batas_id.pop(task_id, None)
            batas_minggu.pop(task_id, None)
            continue
        batas_id[task_id] = waktu
        if m[5] == minggu:
            batas_minggu[task_id] = waktu
    potong = max(batas_minggu.values(), default="")
    return [e for e in evs if e["ts"] > potong and e["ts"] > batas_id.get(e.get("id_tugas") or "", "")]


# ------------------------------------------------------------------ impor dari board.log lama
_DIBUAT = re.compile(r"^(\S+ \S+)\s+(T\d{2}-\d{2}) DIBUAT status=(.+?) pilar=(\w+) format=(\w+)")
_UBAH = re.compile(r"^(\S+ \S+)\s+(T\d{2}-\d{2}) (.+?) → (.+?) oleh=(\S+)")


def impor_board_log(log_path: Path, minggu_map: dict[str, str] | None = None, *, out: Path | None = None) -> int:
    """Isi events.jsonl dari data/logs/board.log yang sudah ada (kejadian sebelum log kejadian dibuat). Idempoten."""
    out = Path(out or events_path())
    ada = {(e["ts"], e["id_tugas"], e["aksi"]) for e in read_events(out)}
    n = 0
    status_by_label = {s.value: s for s in Status}
    for line in Path(log_path).read_text(encoding="utf-8").splitlines():
        m, ts, idt, aksi, dari, ke = None, None, None, None, None, None
        if (m := _DIBUAT.match(line)):
            ts, idt, st = m.group(1), m.group(2), m.group(3)
            dari, ke = STATUS_ALUR.get(status_by_label.get(st, Status.direncanakan), ("Perencana", "Admin"))
            aksi = f"{idt} masuk papan ({m.group(4)}/{m.group(5)})"
        elif (m := _UBAH.match(line)):
            ts, idt, _, baru, oleh = m.groups()
            if baru not in status_by_label:
                continue
            dari, ke = STATUS_ALUR[status_by_label[baru]]
            aksi = f"{idt} → {baru}"
        else:
            continue
        iso = ts.replace(" ", "T")
        if (iso, idt, aksi) in ada:
            continue
        wk = (minggu_map or {}).get(idt, "")
        if emit(dari, ke, aksi, idt, wk, path=out, ts=datetime.fromisoformat(iso)):
            n += 1
    return n
