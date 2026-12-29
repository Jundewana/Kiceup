"""Sound tren untuk video: saran audio yang moodnya cocok, dan versi video tanpa musik untuk dipasangi sound di aplikasi.

Audio tren Instagram sendiri tidak diunduh atau ditanam ke video; admin memilihnya di Instagram saat mengunggah. (Lagu dari
tautan YouTube yang ditempel admin ditangani dalang/lagu_luar.py.) Versi
tanpa musik dibuat dengan mengganti trek audio saja (narasi + efek suara), tanpa render ulang: klip di video selalu senyap
(`Klip` volume 0). Konten yang ditandai pakai sound tren dilewati unggah otomatis (dalang/gatotkaca.py).
"""
from __future__ import annotations

import json
import re
import subprocess
from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

from dalang import brief, resep, tren

ROOT = Path(__file__).resolve().parent.parent
MAKS_SARAN = 3


class AudioGagal(RuntimeError):
    pass


def mood_konten(task_id: str, catatan: str, root: Path = ROOT) -> str | None:
    """Mood musik resep konten ini; None bila resepnya belum ada atau tanpa mood."""
    f = root / "data" / "tasks" / task_id / "resep.txt"
    nama = resep.dari_catatan(catatan) or (f.read_text(encoding="utf-8").strip() if f.is_file() else "")
    mood = ((resep.semua(root).get(nama) or {}).get("musik") or {}).get("mood")
    return mood if mood in brief.MOOD_AUDIO else None


@lru_cache(maxsize=256)
def _audio_brief(berkas: Path, versi: tuple[int, int]) -> tuple:
    """`audio_global` satu brief; `versi` (waktu ubah, ukuran) membuat brief yang berubah dibaca ulang. Panggung memanggil ini berkali-kali."""
    m = brief.FM_RE.match(berkas.read_text(encoding="utf-8"))
    try:
        isi = (yaml.safe_load(m.group(1)) if m else None) or {}
        return tuple(brief.Audio.model_validate(a) for a in isi.get("audio_global") or [])
    except (yaml.YAMLError, ValueError, AttributeError, TypeError):
        return ()                                           # brief rusak tidak boleh mematikan kartu persetujuan


def terbaru(root: Path = ROOT, hari: date | None = None) -> list[dict]:
    """`audio_global` dari semua brief dan pembaruan harian (dalang/tren_harian.py) yang sumbernya belum lewat MAKS_UMUR_AUDIO, yang terbaru dulu, judul tidak ganda."""
    hari = hari or date.today()
    folder = root / "data" / "briefs"
    ada: list[tuple[date, dict]] = []
    for f in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        s = f.stat()
        for audio in _audio_brief(f, (s.st_mtime_ns, s.st_size)):
            if 0 <= (hari - audio.tanggal_sumber).days <= brief.MAKS_UMUR_AUDIO:
                ada.append((audio.tanggal_sumber, audio.model_dump(include={"judul", "platform", "sumber", "mood", "suasana", "asal"})))
    for a in tren.harian(root)["audio"]:
        if 0 <= (hari - (tgl := date.fromisoformat(a["tanggal_sumber"]))).days <= brief.MAKS_UMUR_AUDIO:
            ada.append((tgl, {k: a[k] for k in ("judul", "platform", "sumber", "mood", "suasana", "asal")}))
    hasil: dict[str, dict] = {}
    for _, a in sorted(ada, key=lambda x: (x[1]["asal"] == "indonesia", x[0]), reverse=True):       # Indonesia dulu, lalu yang terbaru
        hasil.setdefault(a["judul"].lower(), a)
    return list(hasil.values())


def _folder(task_id: str, root: Path) -> Path:
    return root / "data" / "tasks" / task_id


def dipakai(task_id: str, root: Path = ROOT) -> bool:
    return (_folder(task_id, root) / "sound_tren.json").is_file()


def berkas(task_id: str, root: Path = ROOT) -> Path:
    return root / "racik" / "output" / task_id / "reel_tanpa_musik.mp4"


def info(task_id: str, catatan: str, root: Path = ROOT, hari: date | None = None) -> dict | None:
    """Untuk kartu persetujuan dan pesan bot; None bila tidak ada yang perlu ditampilkan (tidak ada audio dan tidak ditandai)."""
    semua = terbaru(root, hari)
    aktif = dipakai(task_id, root)
    if not semua and not aktif:
        return None
    mood = mood_konten(task_id, catatan, root)
    cocok = [a for a in semua if mood is None or a["mood"] == mood][:MAKS_SARAN]
    return {"mood": mood, "cocok": cocok, "dipakai": aktif}


def baris_pesan(s: dict | None) -> list[str]:
    if not s or not (s["cocok"] or s["dipakai"]):
        return []
    judul = "Sound tren" + (f" bermood {s['mood']}" if s["mood"] else "")
    out = [judul + " (cek dulu di aplikasi):"] + [f"- {a['judul']} ({a['platform']}, {a['mood']})" for a in s["cocok"]]
    out.append("Konten ini ditandai pakai sound tren: unggah manual." if s["dipakai"]
               else "Mau memakainya? Tekan 'Pakai sound tren' di Panggung.")
    return out


def suara_dasar(task_id: str, root: Path = ROOT, alasan: str = "versi tanpa musiknya") -> tuple[list[tuple[Path, float]], float]:
    """Trek narasi + efek suara video (tanpa musik) dan durasinya, dari data.json. Dipakai juga untuk memasang lagu luar."""
    kode = root / "racik" / "remotion" / "src" / "videos" / task_id
    if any(re.search(r"volume=(?!\{?\s*[\"']?0(?![.\d]))|<Audio\b", f.read_text(encoding="utf-8", errors="replace")) for f in kode.rglob("*.tsx")):
        raise AudioGagal(f"{task_id} memakai suara tambahan di video, jadi {alasan} harus dirender ulang.")
    publik = root / "racik" / "remotion" / "public"
    try:
        data = json.loads((publik / task_id / "data.json").read_text(encoding="utf-8"))
        audio, durasi = data["audio"], float(data["durasi"])
        trek = [(publik / audio[k], float(audio.get("sfx_db", -10.0)) if k == "sfx" else 0.0) for k in ("narasi", "sfx") if audio.get(k)]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise AudioGagal(f"data video {task_id} tidak terbaca: {e}") from e
    if hilang := [str(p) for p, _ in trek if not p.is_file()]:
        raise AudioGagal(f"berkas suara tidak ada: {', '.join(hilang)}")
    return trek, durasi


def buat_tanpa_musik(task_id: str, root: Path = ROOT) -> Path:
    """reel.mp4 dengan audio diganti narasi + efek suara. Dibuat ulang hanya bila reel.mp4 lebih baru."""
    reel = root / "racik" / "output" / task_id / "reel.mp4"
    keluar = berkas(task_id, root)
    if not reel.is_file():
        raise AudioGagal(f"{task_id} belum punya video.")
    if keluar.is_file() and keluar.stat().st_mtime >= reel.stat().st_mtime:
        return keluar
    trek, durasi = suara_dasar(task_id, root)
    masukan = [x for p, _ in trek for x in ("-i", str(p))]
    if not trek:
        masukan, trek = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"], [(None, 0.0)]
    # semua trek dijadikan stereo dulu (narasi mono digandakan penuh), kalau tidak amix mengikuti trek pertama dan hasilnya mono
    stereo = {"narasi.wav": "pan=stereo|c0=c0|c1=c0"}
    saring = "".join(f"[{i}:a]{stereo.get(p.name if p else '', 'aformat=channel_layouts=stereo')},volume={db}dB[a{i}];"
                     for i, (p, db) in enumerate(trek, 1))
    saring += "".join(f"[a{i}]" for i in range(1, len(trek) + 1)) + f"amix=inputs={len(trek)}:normalize=0:duration=longest,apad[a]"
    sementara = keluar.with_suffix(".tmp.mp4")
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(reel), *masukan, "-filter_complex", saring, "-map", "0:v", "-map", "[a]",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{durasi}", str(sementara)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sementara.unlink(missing_ok=True)
        raise AudioGagal(f"ffmpeg gagal: {r.stderr[-400:]}")
    sementara.replace(keluar)
    return keluar


def pakai(task_id: str, aktif: bool, root: Path = ROOT) -> None:
    """Tandai (atau batalkan) pemakaian sound tren. Versi tanpa musik dibuat dulu: gagal = tidak ditandai."""
    tanda = _folder(task_id, root) / "sound_tren.json"
    if not aktif:
        tanda.unlink(missing_ok=True)
        return
    buat_tanpa_musik(task_id, root)
    tanda.parent.mkdir(parents=True, exist_ok=True)
    tanda.write_text(json.dumps({"dipakai": True}), encoding="utf-8")
