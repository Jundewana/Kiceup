"""Catatan pemakaian skill dan contoh oleh Nakula: data/tasks/<ID>/skill_terpakai.json (ditampilkan di rincian Panggung).

Sesi Claude Code tanpa layar menulis transkripnya (~/.claude/projects/<folder-proyek>/<sesi>.jsonl). Sesudah tiap panggilan,
program membaca berkas itu dan mencatat semua pembukaan (Read) berkas skill, resep, dan prompt resep. Berkas contoh yang
diwajibkan resep tapi belum dibuka ditandai `contoh_belum` (peringatan, bukan penolakan).
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_RE = re.compile(r"(?:^|/)\.(?:agents|claude)/(?:skills|skills-cadangan)/([\w\-]+)/(.+)$")
RESEP_RE = re.compile(r"(?:^|/)racik/resep/([\w\-]+)\.yaml$")


def folder_transkrip(root: Path = ROOT, rumah: Path | None = None) -> Path | None:
    """Folder transkrip Claude Code untuk proyek ini (nama = path proyek dengan semua selain huruf/angka jadi '-')."""
    dasar = (rumah or Path.home()) / ".claude" / "projects"
    nama = re.sub(r"[^A-Za-z0-9]", "-", str(root.resolve()))
    for n in (nama, nama[:1].lower() + nama[1:], nama[:1].upper() + nama[1:]):
        if (dasar / n).is_dir():
            return dasar / n
    return None


def _norm(p: str, root: Path) -> str:
    p = p.replace("\\", "/")
    r = str(root.resolve()).replace("\\", "/").rstrip("/") + "/"
    return p[len(r):] if p.lower().startswith(r.lower()) else p.lstrip("./")


def baca_transkrip(berkas: Path, root: Path = ROOT) -> list[str]:
    """Path (relatif proyek) yang dibuka lewat Read dalam satu sesi, berurutan, tanpa duplikat."""
    ada: list[str] = []
    try:
        baris = berkas.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ada
    for b in baris:
        if '"Read"' not in b:
            continue
        try:
            d = json.loads(b)
        except ValueError:
            continue
        isi = (d.get("message") or {}).get("content")
        if not isinstance(isi, list):
            continue
        for blok in isi:
            if blok.get("type") == "tool_use" and blok.get("name") == "Read":
                p = (blok.get("input") or {}).get("file_path") or ""
                if p and _norm(p, root) not in ada:
                    ada.append(_norm(p, root))
    return ada


def ringkas(dibuka: list[str]) -> dict:
    """{skill: [berkas dalam skill]} + resep yang dibaca + prompt resep."""
    skill: dict[str, list[str]] = {}
    resep: list[str] = []
    for p in dibuka:
        if (m := SKILL_RE.search(p)):
            skill.setdefault(m.group(1), [])
            if m.group(2) not in skill[m.group(1)]:
                skill[m.group(1)].append(m.group(2))
        elif (m := RESEP_RE.search(p)):
            resep.append(m.group(1))
    return {"skill": skill, "resep_dibaca": resep, "resep_nakula": any(p.endswith("prompts/resep_nakula.md") for p in dibuka)}


def catat(task_id: str, root: Path, sesi: str | None, nama_resep: str = "", contoh: list[str] | None = None,
          rumah: Path | None = None) -> dict:
    """Gabungkan pembukaan berkas dari sesi `sesi` ke skill_terpakai.json tugas dan kembalikan isinya.

    Tidak pernah melempar galat: transkrip yang tidak ada atau tak terbaca dicatat `"terlacak": false` ("tidak terlacak") dan
    `contoh_belum` = None (tidak diketahui), sehingga pekerjaan tetap jalan. Program hanya menolak bila terlacak dan ada contoh
    yang belum dibuka."""
    f_out = root / "data" / "tasks" / task_id / "skill_terpakai.json"
    lama = {}
    if f_out.exists():
        try:
            lama = json.loads(f_out.read_text(encoding="utf-8"))
        except ValueError:
            lama = {}
    dibuka = list(lama.get("dibuka") or [])
    terlacak = False
    try:
        f = folder_transkrip(root, rumah) if sesi else None
        jl = f / f"{sesi}.jsonl" if f else None
        if jl is not None and jl.is_file():
            terlacak = True
            for p in baca_transkrip(jl, root):
                if p not in dibuka:
                    dibuka.append(p)
    except OSError:
        terlacak = False
    wajib = [c.replace("\\", "/") for c in (contoh if contoh is not None else lama.get("contoh_wajib") or [])]
    hasil = {
        "resep": nama_resep or lama.get("resep", ""),
        "sesi": sorted(set(lama.get("sesi") or []) | ({sesi} if sesi else set())),
        "terlacak": terlacak,
        "status": "terlacak" if terlacak else "tidak terlacak",
        **ringkas(dibuka),
        "dibuka": dibuka,
        "contoh_wajib": wajib,
        "contoh_belum": [c for c in wajib if c not in dibuka] if terlacak else None,
        "diperbarui": datetime.now().isoformat(timespec="seconds"),
    }
    f_out.parent.mkdir(parents=True, exist_ok=True)
    f_out.write_text(json.dumps(hasil, ensure_ascii=False, indent=1), encoding="utf-8")
    return hasil


def baca(task_id: str, root: Path = ROOT) -> dict | None:
    """Untuk Panggung: ringkasan pendek tanpa daftar mentah."""
    f = root / "data" / "tasks" / task_id / "skill_terpakai.json"
    if not f.exists():
        return None
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except ValueError:
        return None
    return {"resep": d.get("resep", ""), "skill": d.get("skill", {}), "contoh_belum": d.get("contoh_belum") or [],
            "status": d.get("status", "terlacak"),
            "contoh_wajib": d.get("contoh_wajib", []), "diperbarui": d.get("diperbarui", "")}
