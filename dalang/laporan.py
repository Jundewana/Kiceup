"""Laporan kinerja untuk eval akhir (22 Des 2026): angka dari riwayat papan (data/logs/board.log) dan catatan pemakaian model.
Hanya membaca; tidak memanggil model. Konten yang sudah diarsipkan tetap dihitung (pekerjaannya sungguh terjadi); tiap baris
DIBUAT memulai riwayat baru karena ID dipakai ulang. T99 = uji jalur, tidak dihitung.
"""
from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
_BARIS = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)  (T\d\d-\d\d) (.*)$")
_PINDAH = re.compile(r"^(.+?) → (.+?) oleh=(\S+)(?: catatan=(['\"])(.*?)\4)?(?: kolom=.*)?$")


def riwayat(root: Path = ROOT) -> list[dict]:
    """Satu butir per konten: {id, format, peristiwa: [(waktu, ke, oleh, catatan)]}."""
    try:
        baris = (root / "data" / "logs" / "board.log").read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    semua, kini = [], {}
    for b in baris:
        if not (m := _BARIS.match(b)) or m[2].startswith("T99"):
            continue
        waktu, tid, sisa = datetime.fromisoformat(m[1]), m[2], m[3]
        if sisa.startswith("DIBUAT") or tid not in kini:
            fmt = re.search(r"format=(\S+)", sisa)
            kini[tid] = {"id": tid, "format": fmt[1] if fmt else "", "dibuat": waktu, "peristiwa": []}
            semua.append(kini[tid])
        if p := _PINDAH.match(sisa):
            kini[tid]["peristiwa"].append((waktu, p[2], p[3], p[5] or ""))
    return semua


def _angka(s: str) -> float:
    try:
        return float(s or 0)
    except ValueError:
        return 0.0


def pemakaian(root: Path = ROOT) -> tuple[list[dict], dict]:
    """(panggilan model lewat cost.csv per model, pekerjaan Claude video/gambar dari claude_pakai.jsonl)."""
    model: dict[str, dict] = {}
    try:
        with open(root / "data" / "logs" / "cost.csv", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("cache") == "1":
                    continue
                d = model.setdefault(r.get("model", "?"), {"model": r.get("model", "?"), "panggilan": 0, "token": 0, "usd": 0.0})
                d["panggilan"] += 1
                d["token"] += int(_angka(r.get("token_masuk")) + _angka(r.get("token_keluar")))
                d["usd"] += _angka(r.get("biaya_usd"))
    except OSError:
        pass
    claude = {"panggilan": 0, "menit": 0.0, "konten": 0}
    for p in (root / "data" / "tasks").glob("*/claude_pakai.jsonl"):
        claude["konten"] += 1
        for b in p.read_text(encoding="utf-8").splitlines():
            try:
                claude["detik"] = claude.get("detik", 0) + float(json.loads(b).get("detik") or 0)
                claude["panggilan"] += 1
            except (ValueError, TypeError, AttributeError):
                continue
    claude["menit"] = round(claude.pop("detik", 0) / 60)
    return sorted(model.values(), key=lambda d: -d["panggilan"]), claude


def susun(root: Path = ROOT) -> dict:
    semua = riwayat(root)
    jadi, lolos_langsung, disetujui, menit, format_ = 0, 0, 0, [], {}
    ditolak = {"qa": 0, "admin": 0}
    catatan: list[dict] = []
    for k in semua:
        mulai = None
        pernah_revisi = pernah_jadi = pernah_setuju = False
        for waktu, ke, oleh, isi in k["peristiwa"]:
            if ke == "Disetujui" and mulai is None:
                mulai = waktu
            elif ke == "Revisi edit":
                pernah_revisi = True
                siapa = "qa" if oleh == "QA" else "admin" if oleh.startswith("admin") else ""
                if siapa:
                    ditolak[siapa] += 1
                if siapa == "admin" and isi:
                    catatan.append({"id": k["id"], "waktu": waktu.date().isoformat(),
                                    "isi": re.sub(r"^revisi( admin)?:\s*", "", isi)[:200]})
            elif ke == "Siap disetujui" and not pernah_jadi:
                pernah_jadi = True
                jadi += 1
                lolos_langsung += not pernah_revisi
                format_[k["format"] or "?"] = format_.get(k["format"] or "?", 0) + 1
                if mulai:
                    menit.append((waktu - mulai).total_seconds() / 60)
            elif ke in ("Terjadwal", "Tayang") and not pernah_setuju:
                pernah_setuju = True
                disetujui += 1
    model, claude = pemakaian(root)
    return {"sejak": min((k["dibuat"] for k in semua), default=None) and min(k["dibuat"] for k in semua).date().isoformat(),
            "dibuat": len(semua), "jadi": jadi, "lolos_langsung": lolos_langsung, "disetujui": disetujui,
            # median: satu konten yang ditinggal semalam tidak merusak angkanya
            "menit_median": round(median(menit)) if menit else None, "format": format_, "ditolak": ditolak,
            "catatan_admin": catatan[-8:][::-1], "model": model, "claude": claude,
            "biaya_usd": round(sum(d["usd"] for d in model), 4)}
