"""Narasi dari teks lewat Edge TTS (gratis, tanpa API key/GPU) → narasi.wav + waktu per kata & per kalimat.

Waktu kata dari event WordBoundary Edge TTS (detik absolut sejak awal narasi), format sama dengan `data.kata`/`data.frasa`
yang dipakai kit Remotion (`waktuKata`, `Subtitle`).
"""

from __future__ import annotations

import asyncio
import re
import subprocess
from pathlib import Path

SUARA_DEFAULT = "id-ID-GadisNeural"   # perempuan (pilihan operator); laki-laki: id-ID-ArdiNeural
LEAD = 0.15                            # jeda awal sebelum kata pertama (dtk)
SPLIT_KALIMAT = re.compile(r"(?<=[.!?])\s+|\n+")


class TTSGagal(Exception):
    pass


def bersihkan(teks: str) -> str:
    """Rapikan spasi; Edge TTS membaca baris kosong sebagai jeda."""
    return re.sub(r"[ \t]+", " ", teks.replace("\r", "")).strip()


async def _sekali(teks: str, suara: str, rate: str, pitch: str) -> tuple[bytes, list[dict]]:
    import edge_tts

    audio, kata = bytearray(), []
    async for ch in edge_tts.Communicate(teks, suara, rate=rate, pitch=pitch, boundary="WordBoundary").stream():
        if ch["type"] == "audio":
            audio += ch["data"]
        elif ch["type"] == "WordBoundary":
            kata.append({"start": ch["offset"] / 1e7, "end": (ch["offset"] + ch["duration"]) / 1e7, "text": ch["text"]})
    return bytes(audio), kata


JEDA_ULANG = (2, 5)                                             # detik; layanan Edge kadang memutus satu kalimat lalu normal lagi


async def _stream(*a, **k):
    """`_sekali`, diulang bila sambungannya putus atau tidak ada audio. Galat terakhir diteruskan ke pemanggil."""
    for jeda in (*JEDA_ULANG, None):
        try:
            hasil = await _sekali(*a, **k)
            if hasil[0] or jeda is None:
                return hasil
        except Exception:
            if jeda is None:
                raise
        await asyncio.sleep(jeda)


def _durasi(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def susun_frasa(teks: str, kata: list[dict]) -> list[dict]:
    """Kelompokkan kata per kalimat (pisah di . ! ? atau baris baru) berdasarkan jumlah kata tiap kalimat."""
    frasa, i = [], 0
    for kal in (k.strip() for k in SPLIT_KALIMAT.split(teks)):
        if not kal:
            continue
        n = len(kal.split())
        grup = kata[i:i + n]
        if not grup:
            break
        frasa.append({"start": grup[0]["start"], "end": grup[-1]["end"], "text": kal})
        i += n
    if i < len(kata) and frasa:  # selisih hitung (angka/singkatan dipecah TTS): sisa masuk kalimat terakhir
        frasa[-1]["end"] = kata[-1]["end"]
    return frasa


# Jeda (detik) yang disisipkan di antara kalimat. Edge TTS membaca satu permintaan sebagai aliran datar, jadi
# jeda dan perubahan nada dibuat di sini: tiap kalimat disintesis sendiri lalu disambung.
JEDA_KALIMAT = 0.28
JEDA_TANYA = 0.40
JEDA_SERU = 0.32
JEDA_HOOK = 0.42
JEDA_PARAGRAF = 0.60
SR = 48000
PANGKAS_AWAL = 0.04    # hening yang dipertahankan sebelum kata pertama (dtk)
PANGKAS_AKHIR = 0.10   # dan sesudah kata terakhir


def pecah_bagian(teks: str) -> list[dict]:
    """Pecah naskah jadi kalimat; `paragraf` = kalimat ini penutup satu baris dan masih ada baris sesudahnya."""
    baris = [b.strip() for b in teks.split("\n") if b.strip()]
    bagian = []
    for bi, b in enumerate(baris):
        kal = [k.strip() for k in re.split(r"(?<=[.!?])\s+", b) if k.strip()]
        for ki, k in enumerate(kal):
            bagian.append({"teks": k, "paragraf": ki == len(kal) - 1 and bi < len(baris) - 1})
    return bagian


def _angka(s: str) -> int:
    return int(re.sub(r"[^\d+-]", "", s) or 0)


def atur_prosodi(bagian: list[dict], rate: str = "+0%", pitch: str = "+0Hz") -> None:
    """Isi `rate`, `pitch`, `jeda` tiap kalimat: hook lebih cepat dan tinggi, tanya naik, seru bersemangat, CTA tegas dan pelan."""
    n = len(bagian)
    for i, b in enumerate(bagian):
        t, r, p = b["teks"], _angka(rate), _angka(pitch)
        jeda = JEDA_KALIMAT
        if n > 1 and i == 0:
            r, p, jeda = r + 8, p + 4, JEDA_HOOK
        if n > 1 and i == n - 1:
            r, p = r - 6, p - 2
        if t.endswith("?"):
            p, jeda = p + 6, JEDA_TANYA
        elif t.endswith("!"):
            r, p, jeda = r + 5, p + 3, max(jeda, JEDA_SERU)
        if b["paragraf"]:
            jeda = max(jeda, JEDA_PARAGRAF)
        b["rate"], b["pitch"], b["jeda"] = f"{r:+d}%", f"{p:+d}Hz", jeda


async def _semua(bagian: list[dict], suara: str) -> list[tuple[bytes, list[dict]]]:
    return [await _stream(b["teks"], suara, b["rate"], b["pitch"]) for b in bagian]


def _baca_wav(path: Path) -> bytes:
    import wave
    with wave.open(str(path), "rb") as w:
        return w.readframes(w.getnframes())


def sintesis(teks: str, keluar_wav: Path, suara: str = SUARA_DEFAULT, rate: str = "+0%", pitch: str = "+0Hz",
             mesin: str | None = None, log=print) -> dict:
    """Teks → keluar_wav (48 kHz mono) + {durasi, kata, frasa, suara}. Mesin dari `mesin`, env DALANG_TTS, atau config/suara.yaml.

    Gemini TTS lebih dulu; bila gagal (kuota semua kunci habis, galat, suara membaca arahan) beralih ke Edge TTS (`suara`, `rate`).
    Edge juga gagal (mis. internet putus) dan model Kokoro sudah ada di komputer ini: seluruh narasi dibuat luring."""
    import os

    from dalang import dialog as naskah
    from racik import tts_gemini, tts_kokoro

    mesin = mesin or os.getenv("DALANG_TTS") or tts_gemini.muat_config().get("mesin", "edge")
    if mesin != "kokoro" and tts_kokoro.siap() and not naskah.masalah(teks):
        try:
            return _sintesis_daring(teks, keluar_wav, suara, rate, pitch, mesin, log)
        except TTSGagal as e:
            log(f"{e} Memakai suara luring Kokoro untuk seluruh narasi.")
            mesin = "kokoro"
    if mesin == "kokoro":                                      # narator pun lewat jalur dialog: satu baris satu rekaman
        from racik import dialog

        n = dialog.sintesis(teks, keluar_wav, suara=suara, rate=rate, mesin=mesin, log=log)
        log(f"Suara {n['suara']} …")
        return n
    return _sintesis_daring(teks, keluar_wav, suara, rate, pitch, mesin, log)


def _sintesis_daring(teks: str, keluar_wav: Path, suara: str, rate: str, pitch: str, mesin: str, log) -> dict:
    from dalang import dialog as naskah
    from racik import tts_gemini

    if naskah.ada_dialog(teks):                                # `Ujang: …`: tiap tokoh dengan suaranya sendiri
        from racik import dialog

        n = dialog.sintesis(teks, keluar_wav, suara=suara, rate=rate, mesin=mesin, log=log)
        log(f"Suara {n['suara']} …")
        return n
    if mesin == "gemini":
        try:
            n = tts_gemini.sintesis_gemini(teks, keluar_wav)
            log(f"Narasi Gemini TTS ({n['suara']}) …")
            return n
        except TTSGagal as e:
            log(f"{e} Memakai Edge TTS sebagai cadangan.")
    return sintesis_edge(teks, keluar_wav, suara=suara, rate=rate, pitch=pitch)


def sintesis_edge(teks: str, keluar_wav: Path, suara: str = SUARA_DEFAULT, rate: str = "+0%", pitch: str = "+0Hz") -> dict:
    """Edge TTS. Mengembalikan {durasi, kata, frasa} dengan waktu sudah digeser LEAD detik.

    Tiap kalimat disintesis terpisah dengan nada/kecepatan sendiri (`atur_prosodi`), lalu disambung dengan jeda."""
    import tempfile
    import wave

    teks = bersihkan(teks)
    if len(teks.split()) < 3:
        raise TTSGagal("Naskah narasi terlalu pendek.")
    bagian = pecah_bagian(teks)
    atur_prosodi(bagian, rate, pitch)
    try:
        hasil = asyncio.run(_semua(bagian, suara))
    except Exception as e:  # jaringan/layanan Edge
        raise TTSGagal(f"Edge TTS gagal ({type(e).__name__}: {e}). Cek koneksi internet lalu ulangi.") from e
    if any(not a or not k for a, k in hasil):
        raise TTSGagal("Edge TTS tidak mengembalikan audio/waktu kata.")
    keluar_wav.parent.mkdir(parents=True, exist_ok=True)
    kata, frasa, pcm = [], [], bytearray(b"\x00\x00" * int(LEAD * SR))
    with tempfile.TemporaryDirectory() as tmp:
        for i, (b, (audio, kt)) in enumerate(zip(bagian, hasil)):
            mp3, wav = Path(tmp, f"{i}.mp3"), Path(tmp, f"{i}.wav")
            mp3.write_bytes(audio)
            # Edge menyisakan hening ±0,3–0,5 dtk di awal/akhir tiap klip; dipangkas supaya jeda antarkalimat
            # ditentukan oleh JEDA_*, bukan kebetulan.
            potong_awal = max(0.0, kt[0]["start"] - PANGKAS_AWAL)
            potong_akhir = kt[-1]["end"] + PANGKAS_AKHIR
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-ss", f"{potong_awal:.3f}", "-t",
                            f"{potong_akhir - potong_awal:.3f}", "-ar", str(SR), "-ac", "1", "-sample_fmt", "s16",
                            str(wav)], check=True)
            mulai = len(pcm) / 2 / SR - potong_awal
            for k in kt:
                k["start"], k["end"] = round(k["start"] + mulai, 3), round(k["end"] + mulai, 3)
            kata += kt
            frasa.append({"start": kt[0]["start"], "end": kt[-1]["end"], "text": b["teks"]})
            pcm += _baca_wav(wav)
            if i < len(bagian) - 1:
                pcm += b"\x00\x00" * int(b["jeda"] * SR)
    with wave.open(str(keluar_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(bytes(pcm))
    return {"durasi": round(_durasi(keluar_wav), 3), "kata": kata, "frasa": frasa, "suara": suara}
