"""Eval suara buta (keputusan operator 7 Des 2026): narasi nyata yang sama dibacakan Edge TTS dan Gemini TTS.

Tiap butir punya dua berkas, `NN_A.wav` dan `NN_B.wav`; mesin mana yang jadi A/B diacak per butir dan disimpan di kunci.json.
Kedua suara diseragamkan loudness-nya (−16 LUFS) supaya yang lebih keras tidak otomatis terasa lebih baik. Operator mendengarkan
lalu mengisi nilai_operator.yaml; `buka` baru menampilkan mesin mana yang mana. Tanpa Gemini yang diam-diam jatuh ke Edge:
butir yang Gemini-nya gagal ditandai dan dilewati, supaya perbandingannya jujur.
"""

from __future__ import annotations

import json
import random
import subprocess
from pathlib import Path

import yaml

from dalang import dialog
from dalang.evals import EvalError

ROOT = Path(__file__).resolve().parent.parent
KRITERIA = ("hidup", "jeda", "jelas", "cocok")      # ekspresif/mood · jeda napas alami · lafal jelas · cocok untuk Gang Sakedap
MESIN = ("edge", "gemini")


def folder(label: str, root: Path = ROOT) -> Path:
    if not label.replace("-", "").replace("_", "").isalnum():
        raise EvalError(f"label tidak sah: {label!r} (huruf, angka, - dan _)")
    return root / "evals" / "suara" / label


def pilih_naskah(n: int, root: Path = ROOT) -> list[tuple[str, str]]:
    """[(ID, narasi)] dari narasi.txt tugas nyata: panjang 20–50 kata, satu per pilar bila bisa, lalu terbaru dulu."""
    kandidat = []
    for p in sorted((root / "data" / "tasks").glob("T*/narasi.txt"), reverse=True):
        teks = p.read_text(encoding="utf-8").strip()
        if dialog.ada_dialog(teks, root):                       # yang dibandingkan suara narator; suara tokoh sudah dipilih operator
            continue
        if 20 <= len(teks.split()) <= 50:
            kandidat.append((p.parent.name, teks))
    pilar = {}
    try:
        import csv
        with (root / "data" / "board.csv").open(encoding="utf-8", newline="") as f:
            pilar = {r["id"]: r["pilar"] for r in csv.DictReader(f)}
    except (OSError, KeyError):
        pass
    terpilih, dipakai = [], set()
    for tid, teks in kandidat:                              # lintas pilar dulu
        if pilar.get(tid) not in dipakai:
            terpilih.append((tid, teks))
            dipakai.add(pilar.get(tid))
    terpilih += [k for k in kandidat if k not in terpilih]
    return sorted(terpilih[:n])


def _seragamkan(sumber: Path, keluar: Path) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(sumber), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                    "-ar", "48000", "-ac", "1", str(keluar)], check=True)


def _sintesis_asli():
    from racik import tts, tts_gemini

    return {"edge": lambda teks, wav: tts.sintesis_edge(teks, wav), "gemini": lambda teks, wav: tts_gemini.sintesis_gemini(teks, wav)}


def buat(label: str, n: int = 5, root: Path = ROOT, *, naskah: list[tuple[str, str]] | None = None, sintesis: dict | None = None,
         acak: random.Random | None = None, seragamkan=_seragamkan) -> Path:
    """Siapkan NN_A.wav / NN_B.wav untuk n naskah nyata, kunci acak, dan lembar nilai operator."""
    d = folder(label, root)
    if (d / "kunci.json").exists():
        raise EvalError(f"{d.name} sudah ada; pakai label lain.")
    naskah = naskah if naskah is not None else pilih_naskah(n, root)
    if not naskah:
        raise EvalError("Tidak ada narasi.txt nyata di data/tasks (20–50 kata) untuk dibandingkan.")
    sintesis = sintesis or _sintesis_asli()
    acak = acak or random.SystemRandom()
    d.mkdir(parents=True, exist_ok=True)
    kunci, teks, dilewati = {}, {}, {}
    for i, (tid, isi) in enumerate(naskah, 1):
        butir = f"{i:02d}"
        mentah = {}
        try:
            for m in MESIN:
                w = d / f"_{butir}_{m}.wav"
                sintesis[m](isi, w)
                mentah[m] = w
        except Exception as e:                              # satu mesin gagal: butir dilewati, bukan diam-diam diganti mesin lain
            dilewati[butir] = f"{tid}: {type(e).__name__}: {str(e)[:160]}"
            for w in mentah.values():
                w.unlink(missing_ok=True)
            for m in MESIN:
                (d / f"_{butir}_{m}.wav").unlink(missing_ok=True)
            continue
        urutan = list(MESIN)
        acak.shuffle(urutan)
        for huruf, m in zip("AB", urutan):
            seragamkan(mentah[m], d / f"{butir}_{huruf}.wav")
            mentah[m].unlink()
        kunci[butir] = {"A": urutan[0], "B": urutan[1], "id": tid}
        teks[butir] = isi
    if not kunci:
        raise EvalError("Semua butir gagal disintesis: " + "; ".join(dilewati.values()))
    (d / "kunci.json").write_text(json.dumps(kunci, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "naskah.json").write_text(json.dumps(teks, ensure_ascii=False, indent=1), encoding="utf-8")
    if dilewati:
        (d / "dilewati.json").write_text(json.dumps(dilewati, ensure_ascii=False, indent=1), encoding="utf-8")
    kosong = {k: None for k in KRITERIA}
    lembar = {b: {"A": dict(kosong), "B": dict(kosong), "pilih": None} for b in kunci}
    (d / "nilai_operator.yaml").write_text(
        "# Dengarkan NN_A.wav dan NN_B.wav tiap butir (teks sama). Isi 1-5 tiap kriteria:\n"
        "#   hidup = ekspresif dan punya mood · jeda = napas dan jeda alami · jelas = lafal jelas · cocok = cocok untuk Gang Sakedap\n"
        "# pilih: A, B, atau seri. Selesai: dalang eval suara --label " + label + " --buka\n"
        + yaml.safe_dump(lembar, sort_keys=False), encoding="utf-8")
    return d


def buka(label: str, root: Path = ROOT) -> dict:
    d = folder(label, root)
    try:
        kunci = json.loads((d / "kunci.json").read_text(encoding="utf-8"))
        op = yaml.safe_load((d / "nilai_operator.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, ValueError, yaml.YAMLError) as e:
        raise EvalError(f"{label}: berkas eval tidak lengkap ({type(e).__name__}).") from None
    jumlah = {m: {k: [] for k in KRITERIA} for m in MESIN}
    menang = {"edge": 0, "gemini": 0, "seri": 0}
    for butir, k in kunci.items():
        o = op.get(butir) or {}
        if any(not isinstance((o.get(h) or {}).get(c), (int, float)) for h in "AB" for c in KRITERIA) or o.get("pilih") not in ("A", "B", "seri"):
            raise EvalError(f"nilai_operator.yaml butir {butir} belum lengkap (angka 1–5 dan pilih: A, B, atau seri).")
        for h in "AB":
            for c in KRITERIA:
                jumlah[k[h]][c].append(float(o[h][c]))
        menang[k[o["pilih"]] if o["pilih"] in ("A", "B") else "seri"] += 1
    rata = {m: {c: round(sum(v) / len(v), 2) for c, v in per.items()} for m, per in jumlah.items()}
    for m in rata:
        rata[m]["semua"] = round(sum(rata[m].values()) / len(KRITERIA), 2)
    hasil = {"label": label, "butir": len(kunci), "kunci": kunci, "rata": rata, "menang": menang}
    (d / "hasil.json").write_text(json.dumps(hasil, ensure_ascii=False, indent=1), encoding="utf-8")
    return hasil
