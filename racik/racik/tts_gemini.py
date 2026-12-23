"""Narasi lewat Gemini TTS → narasi.wav + waktu per kata & per kalimat (format sama dengan `racik.tts.sintesis_edge`).

Gemini TTS tidak memberi waktu kata, jadi hasil audio ditranskripsi Groq Whisper lalu diselaraskan ke kata NASKAH
(teks subtitle tetap naskah asli, bukan hasil dengar). Kunci: GEMINI_API_KEY lalu GEMINI_API_KEY_2, _3 … (akun gratis cadangan);
kuota habis (429) → kunci berikutnya → model berikutnya. Galat apa pun berakhir sebagai TTSGagal agar `tts.sintesis` beralih ke Edge.
"""

from __future__ import annotations

import base64
import difflib
import re
import subprocess
import tempfile
import time
from pathlib import Path

import yaml

from racik import tts

SR = 48000
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
BATAS_KATA = 1.35      # transkrip > 1,35× jumlah kata naskah = model ikut membacakan arahan → tolak


def muat_config(root: Path | None = None) -> dict:
    p = (root or Path(__file__).resolve().parents[2]) / "config" / "suara.yaml"
    try:
        return yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}


def _ke_wav(data: bytes, keluar: Path) -> None:
    """Balasan Gemini: PCM mentah 24 kHz (audio/L16) atau berkas WAV utuh → WAV 48 kHz mono."""
    with tempfile.TemporaryDirectory() as tmp:
        if data[:4] == b"RIFF":
            sumber = Path(tmp, "x.wav")
            sumber.write_bytes(data)
            perintah = ["ffmpeg", "-v", "error", "-y", "-i", str(sumber)]
        else:
            sumber = Path(tmp, "x.pcm")
            sumber.write_bytes(data)
            perintah = ["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(sumber)]
        subprocess.run([*perintah, "-ar", str(SR), "-ac", "1", "-sample_fmt", "s16", str(keluar)], check=True)


def _bersih(pesan: str) -> str:
    return re.sub(r"(key|token)=\S+", r"\1=***", pesan)[:160]


# Kombinasi (model, kunci) yang baru kena 429 dilewati sebentar: kuota gratis TTS kecil, dan tanpa ingatan ini tiap potongan narasi
# membuang 3-4 permintaan percuma sebelum menemukan kombinasi yang masih hidup.
HABIS: dict[tuple[str, str], float] = {}
JEDA_HABIS = 90.0        # detik kombinasi yang kena 429 tidak dicoba lagi


def _habis(model: str, kunci: str) -> bool:
    return time.time() - HABIS.get((model, kunci), -1e9) < JEDA_HABIS


def _panggil(teks: str, cfg: dict, kunci: list[str]) -> bytes:
    """Satu audio dari kombinasi (model, kunci) pertama yang berhasil. Kombinasi yang baru 429 dilewati selama JEDA_HABIS."""
    import httpx

    galat = []
    for model in cfg.get("model") or ["gemini-3.1-flash-tts-preview"]:
        for i, k in enumerate(kunci):
            if _habis(model, k):
                galat.append(f"{model} kunci#{i + 1}: kuota habis (dilewati)")
                continue
            body = {"contents": [{"parts": [{"text": f"{cfg.get('arahan', '')}\n{teks}".strip()}]}],
                    "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {
                        "prebuiltVoiceConfig": {"voiceName": cfg.get("suara", "Kore")}}}}}
            for percobaan in range(2):
                try:
                    r = httpx.post(URL.format(model=model), headers={"x-goog-api-key": k}, json=body, timeout=120)
                except httpx.HTTPError as e:
                    galat.append(f"{model}: {type(e).__name__}")
                    break
                if r.status_code == 200:
                    try:
                        return base64.b64decode(r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
                    except (KeyError, IndexError, ValueError):
                        galat.append(f"{model}: balasan tanpa audio")
                        break
                galat.append(f"{model} kunci#{i + 1}: HTTP {r.status_code}")
                if r.status_code == 429:
                    HABIS[(model, k)] = time.time()
                if r.status_code >= 500 and percobaan == 0:
                    time.sleep(2)
                    continue
                break                                   # 429 (kuota) / 4xx: kunci atau model berikutnya
    raise tts.TTSGagal("Gemini TTS gagal: " + _bersih("; ".join(galat[-5:]) or "tidak ada kunci GEMINI_API_KEY"))


def _norm(w: str) -> str:
    return re.sub(r"[^\w]", "", w.lower())


def selaraskan(kata_naskah: list[str], didengar: list[dict]) -> list[dict]:
    """Waktu tiap kata NASKAH dari kata hasil transkripsi (cocok per kata; yang tak cocok diinterpolasi). Teks tetap naskah."""
    a, b = [_norm(w) for w in kata_naskah], [_norm(h["text"]) for h in didengar]
    waktu: list[tuple[float, float] | None] = [None] * len(a)
    for blok in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for j in range(blok.size):
            h = didengar[blok.b + j]
            waktu[blok.a + j] = (h["start"], h["end"])
    akhir_total = didengar[-1]["end"] if didengar else 0.0
    i = 0
    while i < len(waktu):
        if waktu[i] is not None:
            i += 1
            continue
        j = i
        while j < len(waktu) and waktu[j] is None:
            j += 1
        t0 = waktu[i - 1][1] if i > 0 else 0.0
        t1 = waktu[j][0] if j < len(waktu) else max(akhir_total, t0)
        bobot = [max(1, len(a[x])) for x in range(i, j)]
        total, lebar = sum(bobot), max(0.0, t1 - t0)
        t = t0
        for x, w in zip(range(i, j), bobot):
            waktu[x] = (t, t + lebar * w / total)
            t += lebar * w / total
        i = j
    hasil, sebelum = [], 0.0
    for w, (s, e) in zip(kata_naskah, waktu):
        s = max(s, sebelum)
        e = max(e, s + 0.05)
        hasil.append({"start": round(s, 3), "end": round(e, 3), "text": w})
        sebelum = e
    return hasil



def sintesis_gemini(teks: str, keluar_wav: Path, cfg: dict | None = None, *, kunci: list[str] | None = None,
                    transkripsi=None) -> dict:
    """Teks → keluar_wav (48 kHz mono) + {durasi, kata, frasa, suara}. TTSGagal bila Gemini atau transkripsi bermasalah."""
    from dalang.llm import kunci_gemini
    from racik import voice

    cfg = cfg if cfg is not None else muat_config().get("gemini", {})
    teks = tts.bersihkan(teks)
    if len(teks.split()) < 3:
        raise tts.TTSGagal("Naskah narasi terlalu pendek.")
    kunci = kunci if kunci is not None else kunci_gemini()
    if not kunci:
        raise tts.TTSGagal("GEMINI_API_KEY belum diisi di .env.")
    audio = _panggil(teks, cfg, kunci)
    keluar_wav.parent.mkdir(parents=True, exist_ok=True)
    try:
        _ke_wav(audio, keluar_wav)
    except (subprocess.CalledProcessError, OSError) as e:
        raise tts.TTSGagal(f"Audio Gemini tidak bisa dibaca ({type(e).__name__}).") from e
    try:
        didengar = (transkripsi or voice._groq)(keluar_wav)
    except Exception as e:
        raise tts.TTSGagal(f"Waktu kata gagal (transkripsi: {_bersih(str(e))}).") from e
    kalimat = [b["teks"] for b in tts.pecah_bagian(teks)]
    kata_naskah = [w for k in kalimat for w in k.split()]
    if len(didengar) > BATAS_KATA * len(kata_naskah) + 2:
        raise tts.TTSGagal("Gemini TTS mengucapkan lebih banyak kata daripada naskah (kemungkinan membaca arahan).")
    kata = selaraskan(kata_naskah, didengar)
    frasa, i = [], 0
    for k in kalimat:
        n = len(k.split())
        grup = kata[i:i + n]
        frasa.append({"start": grup[0]["start"], "end": grup[-1]["end"], "text": k})
        i += n
    return {"durasi": round(tts._durasi(keluar_wav), 3), "kata": kata, "frasa": frasa, "suara": f"gemini:{cfg.get('suara', 'Kore')}"}
