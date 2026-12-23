"""Voice over manusia: rekaman suara operator → narasi.wav + waktu per kata & per kalimat.

Transkripsi lewat Groq Whisper (dalang/llm.py); faster-whisper di CPU hanya cadangan bila Groq gagal atau kuotanya habis.

Format keluaran sama dengan `racik.tts.sintesis` (`data.kata`/`data.frasa`), sehingga kit Remotion (`waktuKata`) tidak peduli
apakah suaranya Edge TTS atau manusia. Kata pengisi ("eee", "emm") tetap terdengar di audio tetapi tidak masuk teks narasi.
"""

from __future__ import annotations

import difflib
import re
import subprocess
from pathlib import Path

import yaml

from racik import paths, tts

AUDIO = {".m4a", ".mp3", ".wav", ".aac", ".ogg", ".opus", ".flac", ".mp4", ".mov", ".webm"}
JEDA_KALIMAT = 0.8           # jeda lebih panjang dari ini memisahkan kalimat bila Whisper tidak memberi tanda baca
AKHIR_KALIMAT = re.compile(r"[.!?…]+[\"')\]]*$")
MIN_KATA = 3
KATA_KOMA = 5                # koma memecah kalimat hanya bila kalimat itu sudah sepanjang ini
MODEL_GROQ = "groq/whisper-large-v3"
PENGISI = re.compile(r"(?:e+|e+m+|h+m+|a+n+u|e+h+m*)", re.I)     # "eee", "emm", "hmm", "anu"


class VoiceGagal(Exception):
    pass


def cari_rekaman(folder: Path) -> Path | None:
    """Berkas audio pertama (urut nama) di folder; None bila tidak ada."""
    if not folder.is_dir():
        return None
    return next((p for p in sorted(folder.iterdir()) if p.is_file() and p.suffix.lower() in AUDIO), None)


def _groq(wav: Path, bahasa: str = "id") -> list[dict]:
    from dalang.llm import LLMClient

    kecil = wav.with_name("transkripsi_16k.flac")            # batas unggah Groq 25 MB: 16 kHz mono sudah cukup untuk ucapan
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-ac", "1", "-ar", "16000", str(kecil)], check=True, capture_output=True)
    try:
        # kosakata brand berbahasa Indonesia; pada deteksi otomatis ia menarik Whisper ke Indonesia, jadi tidak dikirim
        return LLMClient("transkripsi", models=[MODEL_GROQ]).transcribe(kecil, bahasa=bahasa, kosakata=_kosakata() if bahasa == "id" else "")
    finally:
        kecil.unlink(missing_ok=True)


def _kosakata() -> str:
    """Nama tempat dan istilah dari config/akun.yaml (transcribe_vocab) supaya ejaannya tidak salah dengar."""
    try:
        b = yaml.safe_load((Path(__file__).resolve().parents[2] / "config" / "akun.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return ""
    return ", ".join(str(x) for x in b.get("transcribe_vocab") or [])[:800]


def _lokal(wav: Path, log, bahasa: str = "id") -> list[dict]:
    """faster-whisper di CPU (model dari .env autoreels, bawaan 'small'); bahasa kosong = deteksi otomatis."""
    paths.apply_autoreels_paths()
    from autoreels.analyze.transcribe import transcribe

    tr = transcribe(wav, language=bahasa or None, log=log)
    return [{"start": float(w.start), "end": float(w.end), "text": w.text, "filler": bool(w.filler)} for w in tr.words]


def _transkrip(wav: Path, log, *, groq=None, lokal=None, bahasa: str = "id") -> list[dict]:
    """[{start, end, text, filler}]: Groq Whisper dulu, faster-whisper lokal bila Groq gagal. bahasa "" = deteksi otomatis."""
    try:
        kata = groq(wav) if groq else _groq(wav, bahasa)
    except Exception as e:
        log(f"Groq Whisper tidak bisa dipakai ({str(e)[:120]}); memakai faster-whisper lokal …")
        return lokal(wav, log) if lokal else _lokal(wav, log, bahasa)
    return [{**k, "filler": bool(PENGISI.fullmatch(k["text"].strip(" .,!?…")))} for k in kata]


def susun_frasa(kata: list[dict]) -> list[dict]:
    """Kata → kalimat: berakhir di tanda baca (. ! ?), jeda panjang, atau koma sesudah ≥ KATA_KOMA kata (Whisper sering hanya
    memberi koma pada ucapan panjang; tanpa pemecahan ini seluruh paragraf jadi satu "kalimat" dan waktunya tidak berguna)."""
    frasa, awal = [], 0
    for i, k in enumerate(kata):
        panjang = i + 1 - awal
        akhir = (AKHIR_KALIMAT.search(k["text"]) or (i + 1 < len(kata) and kata[i + 1]["start"] - k["end"] > JEDA_KALIMAT)
                 or i == len(kata) - 1 or (k["text"].rstrip().endswith(",") and panjang >= KATA_KOMA))
        if akhir:
            grup = kata[awal:i + 1]
            frasa.append({"start": grup[0]["start"], "end": grup[-1]["end"], "text": " ".join(g["text"] for g in grup)})
            awal = i + 1
    return frasa


def pakai_ejaan(naskah: str, hasil: dict) -> dict:
    """Teks layar mengikuti naskah yang diketik (ejaan benar), waktunya dari rekaman. Hanya bila ucapannya sesuai: kalau jauh
    berbeda atau memuat angka atau instansi yang tidak ada di naskah, transkripsi dipakai apa adanya supaya QA memeriksa yang benar-benar diucapkan."""
    from dalang import fakta
    from racik import tts_gemini

    rapat = lambda t: "".join(tts_gemini._norm(w) for w in t.split())
    jenis = lambda t: {re.split(r"[(:]", p)[0].strip() for p in fakta.cek_teks(t, pilar="fakta")}     # angka diperiksa untuk semua seri
    ucapan = " ".join(k["text"] for k in hasil["kata"])
    if (not naskah.strip() or difflib.SequenceMatcher(None, rapat(naskah), rapat(ucapan), autojunk=False).ratio() < 0.85
            or jenis(ucapan) - jenis(naskah)):
        return hasil
    kata = tts_gemini.selaraskan(naskah.split(), hasil["kata"])
    return {**hasil, "kata": kata, "frasa": susun_frasa(kata), "teks": " ".join(naskah.split())}


def dari_rekaman(rekaman: Path, keluar_wav: Path, log=print) -> dict:
    """Rekaman → keluar_wav (48 kHz mono, loudness dirapikan) + {durasi, kata, frasa, suara, teks}. VoiceGagal bila tidak terbaca."""
    if not rekaman.is_file():
        raise VoiceGagal(f"{rekaman} tidak ada.")
    keluar_wav.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(rekaman), "-vn", "-ac", "1", "-ar", "48000",
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", str(keluar_wav)], capture_output=True, text=True)
    if r.returncode != 0:
        raise VoiceGagal(f"{rekaman.name} tidak bisa dibaca sebagai audio: {(r.stderr or '').strip()[-200:]}")
    log(f"Transkripsi suara {rekaman.name} (Groq Whisper) …")
    try:
        mentah = _transkrip(keluar_wav, log)
    except Exception as e:                           # model belum terunduh, memori, dan sejenisnya
        raise VoiceGagal(f"Transkripsi gagal ({type(e).__name__}: {e}).") from e
    kata = [{"start": round(k["start"], 3), "end": round(k["end"], 3), "text": k["text"].strip()}
            for k in mentah if not k["filler"] and k["text"].strip()]
    if len(kata) < MIN_KATA:
        raise VoiceGagal("Suara tidak terdengar jelas atau terlalu pendek (kurang dari 3 kata terbaca).")
    frasa = susun_frasa(kata)
    return {"durasi": round(tts._durasi(keluar_wav), 3), "kata": kata, "frasa": frasa, "suara": "manusia",
            "teks": "\n".join(f["text"] for f in frasa)}
