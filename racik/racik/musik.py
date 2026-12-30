"""Musik latar dan efek suara video, disiapkan sesaat sebelum dirender: public/<ID>/musik.wav (+ sfx.wav) dan `data.json → audio`.

`racik/work/<ID>/musik.json` (Nakula) boleh berisi:
  lagu    "auto" (bawaan: dipilih dari config/musik.yaml menurut mood resep), id lagu di sana, "tanpa", atau "sintesis" (partitur di bawah)
  hening  [[dari, sampai], ...] detik musik berhenti, mis. sekejap sebelum belokan
  mulai   detik mulai di dalam lagunya
  pudar   [masuk, keluar] detik musik membesar pelan dan mengecil pelan: di awal, di akhir, dan di kiri-kanan `sisipan` (paling lama 5)
  geser_db  -12..0: musik latar dikecilkan sebanyak ini; `sisipan` tidak ikut
  sisipan [{"berkas": "potongan.wav", "t": 9.9, "mulai": 0, "lama": 9}]: potongan audio dari racik/work/<ID>/ untuk satu adegan;
          musik latar berhenti selama itu. Hanya berkas yang diberikan atau diminta admin.
  sfx     [{"t": 2.1, "jenis": "whoosh"}, {"t": 10.8, "jenis": "nyerosot", "lama": 1.4}, ...]; `lama` hanya untuk nyerosot dan jatuh
  bpm, kunci, progresi, bagian ...: partitur, format di docstring `autoreels/musik_sintesis.py`; hanya untuk "sintesis".
Pilihan admin di Panggung menang atas `lagu`. Musik gagal disiapkan tidak menggagalkan video.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from racik import paths, sfx as efek


class MusikGagal(Exception):
    pass


def score_path(task_id: str) -> Path:
    return paths.WORK / task_id / "musik.json"


def _cek(score: dict, partitur: bool) -> list[str]:
    from autoreels.musik_sintesis import SFX_KINDS, SFX_LAMA, validate_score

    galat = validate_score(score) if partitur else [
        f"sfx tidak dikenal: {e.get('jenis')} (pilihan: {', '.join(SFX_KINDS)})" for e in score.get("sfx") or [] if e.get("jenis") not in SFX_KINDS]
    try:
        if any(not 0 <= float(a) < float(b) for a, b in score.get("hening") or []):
            galat.append("hening berisi pasangan [dari, sampai] dalam detik")
        float(score.get("mulai", 0))
        masuk, keluar = score.get("pudar") or (0, 0)
        if not (0 <= float(masuk) <= 5 and 0 <= float(keluar) <= 5 and -12 <= float(score.get("geser_db", 0)) <= 0):
            galat.append("pudar berisi [masuk, keluar] 0 sampai 5 detik, dan geser_db -12 sampai 0")
        if any("lama" in e and not SFX_LAMA[0] <= float(e["lama"]) <= SFX_LAMA[1] for e in score.get("sfx") or []):
            galat.append(f"lama efek suara {SFX_LAMA[0]} sampai {SFX_LAMA[1]} detik")
        for s in score.get("sisipan") or []:
            if Path(s["berkas"]).name != s["berkas"] or float(s["t"]) < 0 or float(s.get("mulai", 0)) < 0 or not 0 < float(s["lama"]) <= 20:
                galat.append("sisipan berisi nama berkas di racik/work/<ID>/, t, dan lama paling banyak 20 detik")
    except (KeyError, TypeError, ValueError):
        galat.append("hening berisi pasangan [dari, sampai]; mulai, pudar, geser_db, dan sisipan berisi angka")
    return galat


def _heningkan(wav: Path, hening: list, pudar: float = 0.06) -> None:
    from autoreels.render.sfx import SR, _read, _write

    y = _read(wav).copy()
    t = np.arange(len(y)) / SR
    for a, b in hening:
        y *= np.interp(t, [float(a) - pudar, float(a), float(b), float(b) + pudar], [1, 0, 0, 1])[:, None]
    _write(wav, y, normalize=False)


def _sisipkan(wav: Path, sisipan: list, folder: Path, durasi: float, ada: bool, pudar: float = 0.25, tepi: tuple[float, float] = (0.3, 0.15)) -> None:
    """Potongan audio mengganti musik latar selama satu adegan; tanpa musik latar, sisanya hening.
    `tepi` = lama musik latar kembali sesudahnya dan mengecil sebelumnya."""
    from autoreels.render.sfx import SR, _read, _write

    y = _read(wav).copy() if ada else np.zeros((int(durasi * SR), 2), dtype=np.float32)
    for s in sisipan:
        f, t, lama = folder / s["berkas"], float(s["t"]), float(s["lama"])
        if not f.is_file():
            raise MusikGagal(f"Potongan audio {f.name} tidak ada di {folder}.")
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(float(s.get("mulai", 0))), "-t", str(lama), "-i", str(f), "-af",
                                f"loudnorm=I=-16:TP=-2:LRA=11,afade=t=in:d=0.05,afade=t=out:st={max(0.0, lama - pudar)}:d={pudar}",
                                "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(Path(tmp, "s.wav"))], capture_output=True, text=True, errors="replace")
            if r.returncode != 0:
                raise MusikGagal(f"Potongan audio {f.name} tidak terbaca: {r.stderr[-200:]}")
            x = _read(Path(tmp, "s.wav"))
        i = int(t * SR)
        n = min(len(x), len(y) - i)
        if n <= 0:
            raise MusikGagal(f"Potongan audio {f.name} mulai sesudah video selesai.")
        w = np.arange(len(y)) / SR
        y *= np.interp(w, [t - max(tepi[1], 0.15), t, t + n / SR, t + n / SR + max(tepi[0], 0.3)], [1, 0, 0, 1])[:, None]
        y[i:i + n] += x[:n]
    _write(wav, y, normalize=False)


def _pudarkan(wav: Path, masuk: float, keluar: float, geser_db: float) -> None:
    from autoreels.render.sfx import SR, _read, _write

    y = _read(wav) * 10 ** (geser_db / 20)
    t, akhir = np.arange(len(y)) / SR, len(y) / SR
    if masuk:
        y *= np.clip(t / masuk, 0, 1)[:, None]
    if keluar:
        y *= np.clip((akhir - t) / keluar, 0, 1)[:, None]
    _write(wav, y.astype(np.float32), normalize=False)


def olah(wav: Path, score: dict, folder: Path, durasi: float, ada: bool) -> bool:
    """Terapkan `pudar`, `geser_db`, `hening`, dan `sisipan` ke musik latar. Hasilnya: apakah `wav` berisi musik."""
    ubah = score.get("pudar") or score.get("geser_db")
    if not score.get("sisipan") and not (ada and (score.get("hening") or ubah)):
        return ada
    paths.apply_autoreels_paths()
    masuk, keluar = (float(x) for x in score.get("pudar") or (0, 0))
    if ada and ubah:
        _pudarkan(wav, masuk, keluar, float(score.get("geser_db", 0)))
    if ada and score.get("hening"):
        _heningkan(wav, score["hening"])
    if score.get("sisipan"):
        _sisipkan(wav, score["sisipan"], folder, durasi, ada, tepi=(masuk, keluar))
    return True


def gubah(task_id: str, log=print) -> bool:
    """Siapkan musik dan efek suara. False bila video ini tanpa musik."""
    paths.apply_autoreels_paths()
    from autoreels.musik_sintesis import render_score, sfx_track
    from autoreels.render.sfx import _write
    from dalang import musik_latar as latar

    sp, score = score_path(task_id), {}
    if sp.exists():
        try:
            score = json.loads(sp.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise MusikGagal(f"{sp.name} bukan JSON valid: {e}") from e
        if not isinstance(score, dict):
            raise MusikGagal(f"{sp.name} harus berisi satu objek JSON.")
    sintesis = score.get("lagu") == "sintesis" and latar.pilihan(task_id, paths.ROOT)["lagu"] == latar.OTOMATIS
    if galat := _cek(score, sintesis):
        raise MusikGagal(f"musik.json {task_id} tidak valid: " + "; ".join(galat))
    df = paths.PUBLIC / task_id / "data.json"
    if not df.exists():
        raise MusikGagal(f"{df} belum ada; siapkan data video dulu.")
    data = json.loads(df.read_text(encoding="utf-8"))
    vdir, durasi = df.parent, float(data["durasi"])
    musik, volume = vdir / "musik.wav", latar.VOLUME[latar.pilihan(task_id, paths.ROOT)["volume"]]
    terpilih = None if sintesis else latar.pilih(task_id, score.get("lagu"), paths.ROOT)
    if terpilih:
        try:
            latar.siapkan_wav(terpilih, durasi, musik, paths.ROOT, float(score.get("mulai", 0)))
        except latar.MusikLatarGagal as e:
            log(f"  {e} Memakai lagu lain.")
            terpilih = latar.cadangan(terpilih, paths.ROOT)
            try:
                if terpilih:
                    latar.siapkan_wav(terpilih, durasi, musik, paths.ROOT)
            except latar.MusikLatarGagal as e2:
                log(f"  {e2} Video ini dirender tanpa musik.")
                terpilih = None
    if sintesis:
        render_score(score, durasi, musik)
        volume = float(score.get("musik_db", -20.0))
    ada = olah(musik, score, sp.parent, durasi, bool(terpilih or sintesis))
    if score.get("sfx"):
        _write(vdir / "sfx.wav", sfx_track(score["sfx"], durasi, efek.bank()))
    data["audio"].update(musik=f"{task_id}/musik.wav" if ada else None, musik_db=volume, sfx=f"{task_id}/sfx.wav" if score.get("sfx") else None)
    if "sfx_db" in score:
        data["audio"]["sfx_db"] = float(score["sfx_db"])
    df.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    latar.catat(task_id, terpilih, paths.ROOT)
    judul = latar.daftar(paths.ROOT)[terpilih]["judul"] if terpilih else "sintesis" if sintesis else "tidak ada"
    log(f"  musik latar: {judul}, {len(score.get('sfx') or [])} efek suara")
    return ada
