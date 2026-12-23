"""Hasil akhir sebuah konten: yang benar-benar didengar, dibaca di layar, dan akan diposting. Bahan agen QA.

Video: narasi = frasa di racik/remotion/public/<ID>/data.json (teks yang disintesis jadi suara); teks layar = kode video
(racik/remotion/src/videos/<ID>/, lewat scripts/teks-layar.mjs). Gambar (poster, carousel): teks tiap halaman = laporan
pemotret (racik/work/<ID>/laporan_gambar.json). Caption & hashtag = data/tasks/<ID>/caption.json.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
SKRIP_TEKS = ROOT / "racik" / "remotion" / "scripts" / "teks-layar.mjs"


TAK_DIDESKRIPSIKAN = "isi tidak dideskripsikan"


def klip_dipakai(task_id: str, root: Path = ROOT) -> list[str]:
    """Deskripsi klip footage asli yang dicatat terpakai oleh tugas ini (dari footage/INDEX.csv; unggahan operator tanpa deskripsi).
    Dipakai QA untuk menilai apakah narasi dan teks layar hanya menyebut yang tampak di klip."""
    from dalang import footage, footage_pakai

    deskripsi = {k.file: k.deskripsi for k in footage.load_index(root)}
    return [f"{Path(f).name}: {deskripsi[f]}" if f in deskripsi else f"{Path(f).name}: klip unggahan operator ({TAK_DIDESKRIPSIKAN})"
            for f, t in sorted(footage_pakai.terpakai(root).items()) if t == task_id]


class HasilAkhir(BaseModel):
    jenis: str = "video"                     # "video" | "gambar"
    klip: list[str] = []                     # video footage asli: deskripsi klip yang dipakai (kosong = animasi)
    narasi: str = ""
    teks_layar: list[str] = []
    caption: str = ""
    hashtag: list[str] = []


def teks_layar(folder: Path) -> list[str]:
    """Teks yang tampil di layar menurut kode video. Gagal keras (RuntimeError) bila tidak bisa dibaca."""
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js tidak ditemukan.")
    r = subprocess.run([node, str(SKRIP_TEKS), str(folder)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or "gagal membaca kode video").strip().splitlines()[-1][:200])
    return json.loads(r.stdout)


def _json(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except (ValueError, OSError):
        return {}


def _caption(task_id: str, root: Path, kurang: list[str]) -> tuple[str, list[str]]:
    cap = _json(root / "data" / "tasks" / task_id / "caption.json")
    if not str(cap.get("caption", "")).strip():
        kurang.append("caption.json tidak ada atau kosong")
    return str(cap.get("caption", "")), [str(h) for h in cap.get("hashtags") or []]


def _gambar(task_id: str, root: Path) -> tuple[HasilAkhir | None, list[str]]:
    gambar = sorted((root / "racik" / "output" / task_id).glob("gambar_[0-9][0-9].jpg"))
    if not gambar:
        return None, []
    kurang: list[str] = []
    laporan = _json(root / "racik" / "work" / task_id / "laporan_gambar.json")
    halaman = laporan.get("halaman") or []
    teks = [f"halaman {n}: " + " / ".join(map(str, h.get("teks") or [])) for n, h in enumerate(halaman, 1) if h.get("teks")]
    if not teks and not laporan.get("asli"):                  # asli = foto operator apa adanya, memang tanpa teks
        kurang.append("teks gambar tidak terbaca (laporan pemotretan tidak ada)")
    elif len(halaman) != len(gambar):
        kurang.append(f"jumlah gambar ({len(gambar)}) tidak sama dengan jumlah halaman di laporan ({len(halaman)})")
    desain = (root / "racik" / "desain" / "tugas" / task_id).glob("*")
    if any(p.is_file() and p.stat().st_mtime > min(g.stat().st_mtime for g in gambar) + 2 for p in desain):
        kurang.append("desain berubah sesudah dipotret; buat ulang gambarnya")
    caption, hashtag = _caption(task_id, root, kurang)
    return HasilAkhir(jenis="gambar", teks_layar=teks, caption=caption, hashtag=hashtag), kurang


def kumpulkan(task_id: str, root: Path = ROOT) -> tuple[HasilAkhir | None, list[str]]:
    """(hasil, bahan yang kurang). None bila video/gambar belum dibuat. Bahan yang kurang membuat QA menolak (gagal tertutup)."""
    reel = root / "racik" / "output" / task_id / "reel.mp4"
    if not reel.is_file():
        return _gambar(task_id, root)
    kurang: list[str] = []
    skit_f = root / "data" / "tasks" / task_id / "skit.json"
    # video skit lama (HyperFrames, sudah dihapus 14 Des 2026) tidak punya data.json; yang dibuat ulang lewat Remotion punya
    if skit_f.is_file() and not (root / "racik" / "remotion" / "public" / task_id / "data.json").is_file():
        layar_skit = [str(x) for x in _json(skit_f).get("teks_layar") or []]
        if not layar_skit:
            kurang.append("teks layar skit tidak terbaca")
        if skit_f.stat().st_mtime > reel.stat().st_mtime + 2:
            kurang.append("naskah skit berubah setelah render; render ulang")
        caption, hashtag = _caption(task_id, root, kurang)
        return HasilAkhir(narasi=str(_json(skit_f).get("narasi") or ""), teks_layar=layar_skit, caption=caption, hashtag=hashtag), kurang
    data_f = root / "racik" / "remotion" / "public" / task_id / "data.json"
    data = _json(data_f)
    narasi = " ".join(str(f.get("text", "")) for f in data.get("frasa") or []).strip()
    if any(u.get("tokoh") for u in data.get("ucapan") or []):          # dialog: QA perlu tahu siapa yang mengucapkan
        narasi = "\n".join((f"{u['nama']}: " if u.get("tokoh") else "") + str(u.get("text", "")) for u in data["ucapan"])
    if not data:
        kurang.append("data.json video tidak ada")
    elif data.get("alur") == "animasi" and not narasi:
        kurang.append("narasi tidak ada di data.json")

    kode = root / "racik" / "remotion" / "src" / "videos" / task_id
    layar: list[str] = []
    if any(kode.glob("*.tsx")):
        try:
            layar = teks_layar(kode)
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:
            kurang.append(f"teks layar tidak terbaca ({e})")
    else:
        kurang.append("kode video tidak ada")

    caption, hashtag = _caption(task_id, root, kurang)

    # video harus lebih baru daripada bahannya; kalau tidak, yang diperiksa bukan yang ada di video
    bahan = [data_f, *(kode.glob("*.tsx") if kode.is_dir() else [])]
    if any(p.is_file() and p.stat().st_mtime > reel.stat().st_mtime + 2 for p in bahan):
        kurang.append("narasi/kode video berubah setelah render; render ulang")
    klip = klip_dipakai(task_id, root) if data.get("mode") == "footage" else []
    return HasilAkhir(narasi=narasi, teks_layar=layar, caption=caption, hashtag=hashtag, klip=klip), kurang
