"""Musik latar video: pustaka lagu di config/musik.yaml, dipasang sebelum video dirender supaya video tidak sepi.

Lagunya boleh dipakai bebas asal dikreditkan (CC BY 4.0) atau dibuat program sendiri. Urutan pilihan: admin (Panggung), Nakula (`lagu` di
musik.json, kecuali lagunya baru dipakai video lain), lalu otomatis menurut mood dengan menghindari lagu yang baru dipakai. Lagu yang terpasang dicatat di
data/tasks/<ID>/musik_latar.json; dari situ kreditnya masuk caption saat diunggah (`kredit`, dipakai gatotkaca.teks_caption).

Lagu berhak cipta yang sedang tren tidak ditanam di sini: pakai sound di aplikasinya (audio_tren) atau tautan admin (lagu_luar).
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import urllib.request
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

import yaml

from dalang import resep

ROOT = Path(__file__).resolve().parent.parent
ALAMAT = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/"
LISENSI = "https://creativecommons.org/licenses/by/4.0/"
MAKS_BYTE = 25_000_000
OTOMATIS, TANPA = "otomatis", "tanpa"
MOOD_BAWAAN = "jenaka"
VOLUME = {"pelan": -11.0, "sedang": -7.0, "keras": -4.0}      # dB; terukur 15, 11, dan 8 dB di bawah ucapan. Bingkai menaikkannya 5 dB saat jeda
JANGAN_ULANG = 4                                               # lagu dari sekian video terakhir dihindari


class MusikLatarGagal(RuntimeError):
    pass


def _json(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


@lru_cache(maxsize=16)
def _config(berkas: Path, versi: tuple[int, int]) -> dict:
    d = yaml.safe_load(berkas.read_text(encoding="utf-8")) or {}
    return {**d, "lagu": {x["id"]: x for x in d.get("lagu") or []}}


def config(root: Path = ROOT) -> dict:
    f = root / "config" / "musik.yaml"
    try:
        s = f.stat()
        return _config(f, (s.st_mtime_ns, s.st_size))
    except (OSError, yaml.YAMLError, KeyError, TypeError):
        return {"aktif": False, "lagu": {}}


def daftar(root: Path = ROOT) -> dict[str, dict]:
    return config(root)["lagu"]


# ---------------------------------------------------------------- berkas lagu
def berkas(id_lagu: str, root: Path = ROOT) -> Path:
    buatan = daftar(root)[id_lagu].get("sumber") == "buatan"
    return root / "racik" / "assets" / "music" / "pustaka" / f"{id_lagu}{'.wav' if buatan else '.mp3'}"


def _unduh(url: str, tujuan: Path) -> None:
    minta = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(minta, timeout=60) as r, tujuan.open("wb") as f:
        n = 0
        while potong := r.read(1 << 16):
            n += len(potong)
            if n > MAKS_BYTE:
                raise MusikLatarGagal("berkasnya terlalu besar")
            f.write(potong)


def _durasi(p: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def ambil(id_lagu: str, root: Path = ROOT, unduh=_unduh) -> Path:
    """Berkas lagu di komputer ini; diunduh (atau disintesis) bila belum ada."""
    if id_lagu not in daftar(root):
        raise MusikLatarGagal(f"Lagu \"{id_lagu}\" tidak ada di config/musik.yaml.")
    lagu, tujuan = daftar(root)[id_lagu], berkas(id_lagu, root)
    if tujuan.is_file():
        return tujuan
    tujuan.parent.mkdir(parents=True, exist_ok=True)
    fd, nama = tempfile.mkstemp(suffix=tujuan.suffix, dir=tujuan.parent)
    os.close(fd)
    sementara = Path(nama)
    try:
        if lagu.get("sumber") == "buatan":
            from autoreels import fonk_sintesis

            fonk_sintesis.tulis(id_lagu, sementara)
        else:
            unduh(ALAMAT + quote(lagu["berkas"]), sementara)
        if _durasi(sementara) < 20:
            raise MusikLatarGagal("isinya bukan lagu utuh")
        sementara.replace(tujuan)
    except (OSError, KeyError, MusikLatarGagal) as e:
        raise MusikLatarGagal(f"Lagu \"{lagu.get('judul', id_lagu)}\" belum bisa disiapkan: {e}.") from e
    finally:
        sementara.unlink(missing_ok=True)
    return tujuan


# ---------------------------------------------------------------- pilihan
def _folder(task_id: str, root: Path) -> Path:
    return root / "data" / "tasks" / task_id


def pilihan(task_id: str, root: Path = ROOT) -> dict:
    """Pilihan admin: {lagu: otomatis | tanpa | <id>, volume}."""
    d, c = _json(_folder(task_id, root) / "musik_pilihan.json"), config(root)
    lagu = d.get("lagu")
    volume = d.get("volume") or c.get("volume")
    return {"lagu": lagu if lagu == TANPA or lagu in c["lagu"] else OTOMATIS, "volume": volume if volume in VOLUME else "sedang"}


def terpasang(task_id: str, root: Path = ROOT) -> dict:
    return _json(_folder(task_id, root) / "musik_latar.json")


def catat(task_id: str, id_lagu: str | None, root: Path = ROOT) -> None:
    f = _folder(task_id, root) / "musik_latar.json"
    if id_lagu is None:
        f.unlink(missing_ok=True)
        return
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"id": id_lagu, "judul": daftar(root)[id_lagu]["judul"]}, ensure_ascii=False), encoding="utf-8")


def mood(task_id: str, root: Path = ROOT) -> str | None:
    """Mood resep konten ini; None = resepnya memang tanpa musik (podcast)."""
    f = _folder(task_id, root) / "resep.txt"
    nama = f.read_text(encoding="utf-8").strip() if f.is_file() else ""
    m = ((resep.semua(root).get(nama) or {}).get("musik") or {}).get("mood", MOOD_BAWAAN)
    return None if m == "none" else m


def _baru_dipakai(task_id: str, root: Path) -> list[str]:
    ada = [f for f in (root / "data" / "tasks").glob("*/musik_latar.json") if f.parent.name != task_id]
    ada.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    return [_json(f).get("id", "") for f in ada[:JANGAN_ULANG]]


def pilih(task_id: str, usul: str | None = None, root: Path = ROOT) -> str | None:
    """ID lagu untuk video ini, atau None (tanpa musik). `usul` = `lagu` dari musik.json Nakula."""
    c, admin = config(root), pilihan(task_id, root)["lagu"]
    if admin != OTOMATIS:
        return None if admin == TANPA else admin
    if not c.get("aktif", True) or usul == TANPA:
        return None
    lama, hindari = terpasang(task_id, root).get("id"), _baru_dipakai(task_id, root)
    if usul in c["lagu"] and (usul == lama or usul not in hindari):
        return usul
    moods = c["lagu"][usul]["mood"] if usul in c["lagu"] else [mood(task_id, root)]   # usulnya baru dipakai: cari yang senada
    cocok = [i for i, x in c["lagu"].items() if set(moods) & set(x["mood"])]
    if lama in cocok:                                           # revisi tidak mengganti lagunya
        return lama
    cocok = [i for i in cocok if i not in hindari] or cocok
    return cocok[int(hashlib.sha256(task_id.encode()).hexdigest(), 16) % len(cocok)] if cocok else None


def cadangan(id_lagu: str, root: Path = ROOT) -> str | None:
    """Lagu lain bila `id_lagu` belum bisa diunduh: yang semood dan sudah ada di komputer ini, lalu yang disintesis program."""
    semua = daftar(root)
    lain = [i for i in semua if i != id_lagu and berkas(i, root).is_file() and set(semua[i]["mood"]) & set(semua[id_lagu]["mood"])]
    return next(iter(lain + [i for i, x in semua.items() if x.get("sumber") == "buatan" and i != id_lagu]), None)


# ---------------------------------------------------------------- kredit
def kredit(task_id: str, root: Path = ROOT) -> str:
    """Baris kredit untuk caption; "" bila lagunya buatan sendiri, tidak ada, atau sudah diganti lagu lain."""
    from dalang import audio_tren, lagu_luar

    lagu = daftar(root).get(terpasang(task_id, root).get("id", ""))
    if not lagu or lagu.get("sumber") == "buatan" or audio_tren.dipakai(task_id, root) or (lagu_luar.info(task_id, root) or {}).get("dipasang"):
        return ""
    return f"🎵 {lagu['judul']}, Kevin MacLeod (incompetech.com), CC BY 4.0: {LISENSI.removeprefix('https://').rstrip('/')}"


# ---------------------------------------------------------------- ganti sesudah video jadi
def siapkan_wav(id_lagu: str, durasi: float, keluar: Path, root: Path = ROOT, mulai: float = 0.0, unduh=_unduh) -> Path:
    """Lagu sepanjang video, 48 kHz stereo, -16 LUFS; lagu yang lebih pendek diulang."""
    lagu = ambil(id_lagu, root, unduh)
    mulai = max(0.0, mulai) % max(1.0, _durasi(lagu))
    keluar.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", str(lagu), "-ss", f"{mulai:.3f}", "-t", f"{durasi:.3f}",
                        "-af", "loudnorm=I=-16:TP=-2:LRA=11", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(keluar)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise MusikLatarGagal(f"Lagu tidak bisa dibaca: {r.stderr[-200:]}")
    return keluar


def _campur_ulang(task_id: str, id_lagu: str | None, volume: str, root: Path) -> None:
    """Ganti audio reel.mp4 saja (narasi, efek suara, jeda musik, dan potongan lagu per adegan tetap), tanpa render ulang."""
    from dalang import audio_tren, lagu_luar
    from racik import musik

    reel = root / "racik" / "output" / task_id / "reel.mp4"
    try:
        trek, durasi = audio_tren.suara_dasar(task_id, root, "musiknya")
    except audio_tren.AudioGagal as e:
        raise MusikLatarGagal(str(e)) from e
    with tempfile.TemporaryDirectory() as tmp:
        wav, kerja = Path(tmp, "musik.wav"), root / "racik" / "work" / task_id
        if id_lagu:
            siapkan_wav(id_lagu, durasi, wav, root)
        try:
            bermusik = musik.olah(wav, _json(kerja / "musik.json"), kerja, durasi, bool(id_lagu))
        except musik.MusikGagal as e:
            raise MusikLatarGagal(str(e)) from e
        if bermusik:
            trek = [*trek, (wav, VOLUME[volume] + 5)]
        if not trek:
            raise MusikLatarGagal("Video ini tidak punya suara lain, jadi musiknya tidak bisa dilepas.")
        saring, label = [], []
        for i, (p, db) in enumerate(trek, 1):
            stereo = "pan=stereo|c0=c0|c1=c0" if p.name == "narasi.wav" else "aformat=channel_layouts=stereo"
            pudar = f",afade=t=in:d=0.4,afade=t=out:st={max(0.0, durasi - 1.2)}:d=1.2" if p.name == "musik.wav" else ""
            saring.append(f"[{i}:a]{stereo},volume={db}dB{pudar}[a{i}]")
            label.append(f"[a{i}]")
        if bermusik and trek[0][0].name == "narasi.wav":          # merendah saat ada yang bicara, seperti di Bingkai
            n = len(trek)
            saring.append(f"[a1]apad=whole_dur={durasi},asplit=2[n1][n2];[a{n}][n2]sidechaincompress=threshold=0.02:ratio=2:attack=60:release=350[m]")
            label = ["[n1]", *label[1:-1], "[m]"]
        saring.append("".join(label) + f"amix=inputs={len(label)}:normalize=0:duration=longest,apad,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
        sementara = reel.with_name("reel.musik.tmp.mp4")
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(reel), *[x for p, _ in trek for x in ("-i", str(p))],
                            "-filter_complex", ";".join(saring), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                            "-ar", "48000", "-t", f"{durasi}", str(sementara)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            sementara.unlink(missing_ok=True)
            raise MusikLatarGagal(f"ffmpeg gagal mengganti musik: {r.stderr[-300:]}")
    try:
        lagu_luar._ganti(sementara, reel)
    except lagu_luar.LaguGagal as e:
        raise MusikLatarGagal(str(e)) from e


def atur(task_id: str, lagu: str, volume: str, root: Path = ROOT) -> dict:
    """Pilihan admin dari Panggung. Video belum ada: dipakai saat dirender. Sudah ada: audionya langsung diganti."""
    from dalang import lagu_luar

    if lagu not in (OTOMATIS, TANPA) and lagu not in daftar(root):
        raise MusikLatarGagal("Lagu itu tidak ada di daftar.")
    if volume not in VOLUME:
        raise MusikLatarGagal("Volume: pelan, sedang, atau keras.")
    try:
        lagu_luar._jangan_saat_dikerjakan(task_id, root)
    except lagu_luar.LaguGagal as e:
        raise MusikLatarGagal(str(e)) from e
    ada_video = (root / "racik" / "output" / task_id / "reel.mp4").is_file()
    if ada_video and (lagu_luar.info(task_id, root) or {}).get("dipasang"):
        raise MusikLatarGagal("Video ini memakai lagu dari YouTube. Lepas lagu itu dulu.")
    f = _folder(task_id, root) / "musik_pilihan.json"
    lama = f.read_text(encoding="utf-8") if f.is_file() else None
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"lagu": lagu, "volume": volume}), encoding="utf-8")
    if ada_video:
        try:
            terpilih = pilih(task_id, None, root)
            _campur_ulang(task_id, terpilih, volume, root)
            catat(task_id, terpilih, root)
        except Exception:                                       # video tidak berubah, jadi pilihannya juga tidak
            f.unlink() if lama is None else f.write_text(lama, encoding="utf-8")
            raise
    return info(task_id, root)


def info(task_id: str, root: Path = ROOT) -> dict | None:
    """Untuk kartu di Panggung."""
    semua = daftar(root)
    if not semua:
        return None
    ada = (root / "racik" / "output" / task_id / "reel.mp4").is_file()
    return {**pilihan(task_id, root), "terpasang": terpasang(task_id, root).get("judul", "") if ada else "", "kredit": kredit(task_id, root) if ada else "",
            "daftar": [{"id": i, "judul": x["judul"], "mood": x["mood"][0], "cocok": x.get("cocok", ""), "buatan": x.get("sumber") == "buatan"}
                       for i, x in semua.items()]}
