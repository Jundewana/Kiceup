"""Klip dari video orang bicara (podcast, ceramah): bagian deterministik jadi perintah, model hanya memilih dan mengatur.

  momen   video   -> transkrip penuh berbahasa apa pun (Whisper) untuk dipilih model
  reframe rencana -> video dasar 9:16, bidikan per bidikan, jeda panjang dibuang (FFmpeg)
  (subtitle dan motion dikerjakan Nakula di Remotion lewat `dalang klip`, lihat dalang/klip.py)

Rencana (`rencana.json`) ditulis model (atau operator) setelah melihat lembar frame; waktu dalam detik video sumber:
{"sumber": "potongan.mp4", "transkrip": "transcript.json", "mulai": 113.4, "selesai": 158.4,
 "bidikan": [{"a": 113.4, "b": 116.1, "jenis": "two", "cx": [540, 1168]},   # dua orang ditumpuk (cx piksel sumber)
             {"a": 116.1, "b": 123.4, "jenis": "wide", "lebar": 1250},      # bidikan lebar di atas latar buram gelap
             {"a": 123.4, "b": 129.0, "jenis": "one", "cx": 920}],          # satu orang
 "besar": [{"teks": "NEW YORK", "a": 119.5, "b": 120.7}],
 "hook": {"baris1": "SEMPROT PARFUM,", "baris2": "LANGSUNG KE NEW YORK", "a": 0, "b": 3, "y": 800}}
Tidak ada Bash/jaringan yang dibutuhkan model: keduanya dijalankan program.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from racik import paths

MAKS_JEDA = 0.7          # jeda antar kata lebih panjang dari ini dibuang
SISA_JEDA = 0.15         # napas yang dibiarkan di kedua sisi potongan
POTONGAN_AUDIO = 360     # detik per unggahan transkripsi (Groq menolak berkas besar dengan 413)
NORMAL = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"   # ruang koordinat bidikan: 1920×1080


class KlipGagal(RuntimeError):
    pass


def _jalan(*a, cwd: Path | None = None, env: dict | None = None, timeout: int = 1800) -> subprocess.CompletedProcess:
    p = subprocess.run([str(x) for x in a], cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout)
    if p.returncode != 0:
        raise KlipGagal(f"{Path(str(a[0])).name} gagal ({p.returncode}): {(p.stderr or p.stdout)[-1200:]}")
    return p


def _durasi(video: Path) -> float:
    return float(_jalan("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video).stdout.strip())


def _fmt(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:04.1f}"


def ukuran(video: Path) -> tuple[int, int]:
    w, h = _jalan("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                  video).stdout.strip().split(",")[:2]
    return int(w), int(h)


def _tegak(video: Path) -> bool:
    w, h = ukuran(video)
    return h > w


def pergantian_kamera(video: Path, a: float, b: float) -> list[float]:
    """Detik tempat kamera sumber berganti (beda frame besar), supaya bidikan reframe ikut berganti di situ."""
    import cv2
    import numpy as np

    cap = cv2.VideoCapture(str(video))
    cap.set(cv2.CAP_PROP_POS_MSEC, a * 1000)
    hasil, lalu = [], None
    while True:
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
        ok, f = cap.read()
        if not ok or t > b:
            break
        g = cv2.cvtColor(cv2.resize(f, (160, 90)), cv2.COLOR_BGR2GRAY).astype(np.int16)
        if lalu is not None and np.abs(g - lalu).mean() > 14 and (not hasil or t - hasil[-1] > 0.5):
            hasil.append(round(t, 2))
        lalu = g
    cap.release()
    return hasil


def lembar(video: Path, keluar: Path, a: float, b: float, tiap: float = 2.0, lebar: int = 320) -> Path:
    """Lembar frame (kisi 6 kolom) dengan label waktu, supaya model bisa memilih bidikan dengan Read."""
    tmp = keluar.parent / f"_{keluar.stem}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    n = 0
    t = a
    normal = "" if _tegak(video) else NORMAL
    while t < b:
        _jalan("ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1", "-vf",
               f"{normal}scale={lebar}:-2,drawtext=text='{t:.1f}s':x=6:y=6:fontsize=20:fontcolor=yellow:box=1:boxcolor=black@0.6", tmp / f"f{n:03d}.png")
        n += 1
        t += tiap
    kolom = 6
    _jalan("ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", tmp / "f%03d.png", "-vf", f"tile={kolom}x{max(1, -(-n // kolom))}:padding=3:color=black",
           "-frames:v", "1", keluar)
    shutil.rmtree(tmp, ignore_errors=True)
    return keluar


def _baris(kata: list[dict], maks_kata: int = 10) -> str:
    """Kata berwaktu → baris "mulai-selesai  teks" untuk dibaca model."""
    baris, cur = [], []
    for k in kata:
        if not k["text"].strip():
            continue
        if cur and (k["start"] - cur[-1]["end"] > 0.5 or len(cur) >= maks_kata):
            baris.append(cur)
            cur = []
        cur.append(k)
        if k["text"].rstrip().endswith((".", "?", "!")):
            baris.append(cur)
            cur = []
    if cur:
        baris.append(cur)
    return "\n".join(f"{b[0]['start']:.1f}-{b[-1]['end']:.1f}  " + " ".join(k["text"].strip() for k in b) for b in baris)


def momen(video: Path, kerja: Path, dari: float = 0, sampai: float | None = None, log=print) -> dict:
    """Transkrip penuh (bahasa dideteksi sendiri; Groq Whisper, cadangan lokal) → transcript.json + kata.txt. Hanya membaca video."""
    from racik.voice import _transkrip

    kerja.mkdir(parents=True, exist_ok=True)
    akhir = min(sampai or _durasi(video), _durasi(video))
    kata, awal = [], dari
    while awal < akhir - 0.5:
        bagian = kerja / "bagian.mp3"
        _jalan("ffmpeg", "-v", "error", "-y", "-ss", awal, "-t", min(POTONGAN_AUDIO, akhir - awal), "-i", video, "-vn", "-ac", "1",
               "-ar", "16000", "-b:a", "48k", bagian)
        log(f"Mentranskripsi {_fmt(awal)} …")
        kata += [{**k, "start": k["start"] + awal, "end": k["end"] + awal} for k in _transkrip(bagian, log, bahasa="")]
        bagian.unlink(missing_ok=True)
        awal += POTONGAN_AUDIO
    if not kata:
        raise KlipGagal("tidak ada ucapan yang terdengar di video ini.")
    tr = kerja / "transcript.json"
    tr.write_text(json.dumps(kata, ensure_ascii=False), encoding="utf-8")
    (kerja / "kata_penuh.txt").write_text(_baris(kata, 24), encoding="utf-8")
    log(f"{len(kata)} kata → {tr.name}, kata_penuh.txt")
    return {"transkrip": str(tr), "kata": kata}


def pecah_jeda(bidikan: list[dict], kata: list[dict], maks: float = MAKS_JEDA, sisa: float = SISA_JEDA) -> list[dict]:
    """Buang jeda panjang antar kata dari tiap bidikan (jump cut). Potongan di bawah 0,2 dtk dibuang."""
    if not maks:
        return bidikan
    urut = sorted((k for k in kata if k["text"].strip()), key=lambda k: k["start"])
    buang = [(x["end"] + sisa, y["start"] - sisa) for x, y in zip(urut, urut[1:]) if y["start"] - x["end"] > maks]
    hasil = []
    for bid in bidikan:
        a = bid["a"]
        for p, q in buang:
            if q <= a or p >= bid["b"]:
                continue
            if p - a >= 0.2:
                hasil.append({**bid, "a": a, "b": round(p, 3)})
            a = round(q, 3)
        if bid["b"] - a >= 0.2:
            hasil.append({**bid, "a": a, "b": bid["b"]})
    return hasil


def _baca(rencana: Path) -> dict:
    r = json.loads(rencana.read_text(encoding="utf-8"))
    for k in ("sumber", "transkrip", "mulai", "selesai", "bidikan"):
        if k not in r:
            raise KlipGagal(f"rencana.json kurang kunci '{k}'.")
    base = rencana.parent
    r["_sumber"], r["_transkrip"] = (base / r["sumber"]).resolve(), (base / r["transkrip"]).resolve()
    if not r["_sumber"].exists() or not r["_transkrip"].exists():
        raise KlipGagal("sumber atau transkrip pada rencana tidak ditemukan.")
    prev = r["mulai"]
    for i, b in enumerate(r["bidikan"]):
        if not {"a", "b", "jenis"} <= b.keys():
            raise KlipGagal(f"bidikan {i}: kunci wajib a, b, jenis (ada: {', '.join(sorted(b))}).")
        if abs(b["a"] - prev) > 0.05 or b["b"] <= b["a"]:
            raise KlipGagal(f"bidikan {i}: waktu harus menyambung ({prev} → {b['a']}–{b['b']}).")
        if b["jenis"] not in ("two", "one", "wide"):
            raise KlipGagal(f"bidikan {i}: jenis harus two/one/wide.")
        prev = b["b"]
    if abs(prev - r["selesai"]) > 0.05:
        raise KlipGagal(f"bidikan berakhir di {prev}, rencana selesai {r['selesai']}.")
    return r


def bahan(rencana: Path) -> Path:
    """kata.txt: transkrip jendela klip per kalimat berwaktu (detik sumber), supaya model memilih bidikan dan menulis subtitle."""
    r = _baca_awal(rencana)
    kata = [k for k in json.loads((rencana.parent / r["transkrip"]).resolve().read_text(encoding="utf-8"))
            if r["mulai"] <= k["start"] < r["selesai"]]
    f = rencana.parent / "kata.txt"
    f.write_text(_baris(kata), encoding="utf-8")
    return f


def _baca_awal(rencana: Path) -> dict:
    """Hanya sumber, mulai, selesai (untuk lembar bidikan sebelum bidikan ditulis)."""
    r = json.loads(rencana.read_text(encoding="utf-8"))
    r["_sumber"] = (rencana.parent / r["sumber"]).resolve()
    return r


def _filter(b: dict, tegak: bool = False) -> str:
    """Filter FFmpeg satu bidikan. Sumber lanskap ukuran apa pun dinormalkan ke 1920×1080 lebih dulu, jadi cx/lebar selalu di
    ruang itu. Sumber yang sudah tegak cukup diisi penuh ke 9:16."""
    if tegak:
        return "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[v]"
    return _bidik(b).replace("[0:v]", "[0:v]" + NORMAL, 1)


def _bidik(b: dict) -> str:
    jenis = b["jenis"]
    if jenis == "two":
        kiri, kanan = b["cx"]
        return (f"[0:v]split=2[a][b];[a]crop=810:720:{max(0, kiri - 405)}:190,scale=1080:960[t];"
                f"[b]crop=810:720:{max(0, kanan - 405)}:190,scale=1080:960[u];[t][u]vstack,setsar=1[v]")
    if jenis == "one":
        return f"[0:v]crop=608:1080:{max(0, min(1920 - 608, b['cx'] - 304))}:0,scale=1080:1920,setsar=1[v]"
    w = max(640, min(1920, int(b.get("lebar", 1250))))      # lebar: potong tinggi penuh, makin sempit makin besar orangnya
    x = max(0, min(1920 - w, int(b.get("cx", 960)) - w // 2))
    # latar buram dari area yang sama dengan bidikan depan (warna menyatu), digelapkan sedikit
    return (f"[0:v]crop={w}:1080:{x}:0,split=2[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=30,"
            f"eq=brightness=-0.22:saturation=0.8[bg];[b]scale=1080:-2[fg];[bg][fg]overlay=0:(H-h)/2,setsar=1[v]")


def reframe(rencana: Path, kerja: Path, log=print) -> Path:
    """Potong dan reframe tiap bidikan ke 9:16, buang jeda panjang, sambung, normalisasi suara → kerja/dasar.mp4 + potongan.json."""
    r = _baca(rencana)
    kata = [k for k in json.loads(r["_transkrip"].read_text(encoding="utf-8")) if r["mulai"] <= k["start"] < r["selesai"]]
    tegak = _tegak(r["_sumber"])
    seg = kerja / "seg"
    shutil.rmtree(seg, ignore_errors=True)
    seg.mkdir(parents=True)
    daftar, potongan, posisi = [], [], 0.0
    for i, b in enumerate(pecah_jeda(r["bidikan"], kata, r.get("jeda", MAKS_JEDA))):
        out = seg / f"s{i:02d}.mp4"
        _jalan("ffmpeg", "-v", "error", "-y", "-ss", b["a"], "-to", b["b"], "-i", r["_sumber"], "-filter_complex", _filter(b, tegak),
               "-map", "[v]", "-map", "0:a", "-r", 30, "-g", 30, "-c:v", "libx264", "-preset", "fast", "-crf", 16, "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-ar", 48000, "-b:a", "192k", out)
        daftar.append(out)
        potongan.append({"a": b["a"], "b": b["b"], "mulai": round(posisi, 3)})      # detik sumber → detik hasil
        posisi += _durasi(out)
    (kerja / "potongan.json").write_text(json.dumps(potongan), encoding="utf-8")
    (seg / "daftar.txt").write_text("".join(f"file '{p.name}'\n" for p in daftar), encoding="utf-8")
    kasar = kerja / "dasar_kasar.mp4"
    _jalan("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", 0, "-i", seg / "daftar.txt", "-c", "copy", kasar)
    dasar = kerja / "dasar.mp4"
    _jalan("ffmpeg", "-v", "error", "-y", "-i", kasar, "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5:LRA=9", "-c:a", "aac", "-ar", 48000,
           "-b:a", "192k", dasar)
    log(f"{len(daftar)} bidikan → {dasar.name} ({_durasi(dasar):.1f} dtk)")
    return dasar

