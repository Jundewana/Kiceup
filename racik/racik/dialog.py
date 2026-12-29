"""Dialog berjudul nama tokoh → narasi.wav dengan suara tiap tokoh + waktu kata, kalimat, dan ucapan.

Resep suara (pilihan operator) di `tokoh:` config/suara.yaml. Tiap baris direkam sendiri lewat Gemini TTS, diolah ffmpeg (nada, tempo,
gema galon), lalu disambung dengan jeda. Rekaman disimpan di racik/work/_suara/, jadi mengubah satu baris tidak menghabiskan kuota untuk
baris lain. Bila Gemini gagal untuk satu baris, SEMUA baris tokoh itu memakai Edge TTS supaya suaranya tidak berganti di tengah video.
"""

from __future__ import annotations

import asyncio
import difflib
import hashlib
import json
import subprocess
import tempfile
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from racik import paths, tts, tts_gemini

SR = tts.SR
CACHE = paths.WORK / "_suara"
MAKS_SEMITONE = 2                          # lebih dari ini suaranya terdengar palsu (keputusan operator)
JEDA, JEDA_TANYA, JEDA_BARIS_KOSONG = 0.22, 0.32, 0.75
TUNGGU_KUOTA, ULANG_KUOTA = 62.0, 2       # batas per menit Gemini gratis: tunggu lalu ulangi baris yang gagal, paling banyak dua kali
JEDA_DALAM = 0.4                           # hening terpanjang di tengah satu ucapan (dtk, sesudah tempo); ditimpa `jeda_maks` per tokoh
GEMA = "equalizer=f=240:t=q:w=1:g=3,apad=pad_dur=0.25,aecho=0.9:0.8:31|53|97:0.32|0.24|0.15"


def _baca(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768


def _tulis(path: Path, y: np.ndarray) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def _batas_ucapan(y: np.ndarray, db: float = 38.0) -> tuple[float, float]:
    """Detik awal dan akhir suara (di atas -38 dB dari bagian terkeras)."""
    n = SR // 100
    kotak = y[:len(y) // n * n].reshape(-1, n)
    rms = np.sqrt((kotak ** 2).mean(axis=1)) if len(kotak) else np.zeros(0)
    if not len(rms) or rms.max() < 1e-4:
        raise tts.TTSGagal("Rekaman hening.")
    ada = np.flatnonzero(rms > rms.max() * 10 ** (-db / 20))
    return max(0.0, ada[0] / 100 - 0.03), min(len(y) / SR, (ada[-1] + 1) / 100 + 0.08)


def _padatkan(y: np.ndarray, maks: float, db: float = 32.0) -> tuple[np.ndarray, list[tuple[float, float]]]:
    """Potong hening di tengah ucapan yang lebih panjang dari `maks` detik. → (audio, [(detik potong, lama yang dibuang)]).
    TTS kadang diam lebih dari 2 detik di dalam satu baris; di video itu terasa macet."""
    n = SR // 100
    kotak = y[:len(y) // n * n].reshape(-1, n)
    rms = np.sqrt((kotak ** 2).mean(axis=1))
    ada = np.flatnonzero(rms > rms.max() * 10 ** (-db / 20))
    potong, bagian, dari, pudar = [], [], 0, int(0.01 * SR)
    for p, q in zip(ada[:-1], ada[1:]):
        lebih = (q - p - 1) / 100 - maks
        if lebih <= 0.02:
            continue
        a = int((p + 1) * n + maks * 0.6 * SR)                  # sisakan ekor kata sebelumnya lebih panjang daripada awal kata berikutnya
        b = a + int(lebih * SR)
        potongan = y[dari:a].copy()
        potongan[-pudar:] *= np.linspace(1, 0, pudar)
        bagian.append(potongan)
        potong.append((a / SR, (b - a) / SR))
        dari = b
    if not potong:
        return y, []
    akhir = y[dari:].copy()
    akhir[:pudar] *= np.linspace(0, 1, pudar)
    return np.concatenate([*bagian, akhir]), potong


def _geser(t: float, potong: list[tuple[float, float]]) -> float:
    """Detik di rekaman asli → detik sesudah heningnya dipotong."""
    return t - sum(min(lama, max(0.0, t - a)) for a, lama in potong)


def _blup() -> np.ndarray:
    """Tiga gelembung air naik di galon."""
    y = np.zeros(int(0.62 * SR))
    for t0, a, b, d, v in ((0, 190, 520, 0.13, 0.5), (0.17, 260, 760, 0.10, 0.38), (0.36, 170, 420, 0.17, 0.5)):
        x = np.linspace(0, 1, int(d * SR))
        s = np.sin(2 * np.pi * np.cumsum(a + (b - a) * x ** 2) / SR) * np.sin(np.pi * x) ** 0.7 * np.exp(-2 * x) * v
        i = int(t0 * SR)
        y[i:i + len(s)] += s
    return y


def _kunci_kalimat(teks: str) -> str:
    return " ".join(w for w in (tts_gemini._norm(k) for k in teks.split()) if w)


def resep(b, cfg: dict, suara_narator: str, rate_narator: str = "+0%") -> dict:
    """Resep suara untuk satu baris: tokoh, ditimpa gaya, ditimpa kalimat khas yang rekamannya sudah dipilih operator."""
    if not b.tokoh:
        g = cfg.get("gemini") or {}
        return {"suara": g.get("suara", "Kore"), "arahan": g.get("arahan", ""), "lisan": b.teks, "edge": {"suara": suara_narator, "rate": rate_narator}}
    t = (cfg.get("tokoh") or {}).get(b.tokoh)
    if not t:
        raise tts.TTSGagal(f"{b.nama} belum punya suara di config/suara.yaml.")
    khas = next((k for k in t.get("khas") or [] if _kunci_kalimat(k["teks"]) == _kunci_kalimat(b.teks)
                 and b.gaya in ("", k.get("gaya", ""))), {})
    gaya = b.gaya or khas.get("gaya", "")
    g = (t.get("gaya") or {}).get(gaya)
    r = {k: v for k, v in t.items() if k not in ("gaya", "khas")} | (g or {})
    dasar = cfg.get("arahan_dasar") or {}
    arahan = f"{dasar.get(r.get('bahasa', 'id'), '')} {r.get('arahan', '')}".strip()
    if gaya and g is None:                                      # gaya bebas, mis. (berbisik)
        arahan += f" Cara bicara baris ini: {gaya}."
    return r | {"arahan": arahan + ("\nLine:" if r.get("bahasa") == "en" else "\nBaris:"), "lisan": khas.get("lisan", b.teks),
                "rekaman": khas.get("rekaman")}


def _rekam(r: dict, cfg: dict, kunci: list[str], transkripsi) -> tuple[np.ndarray, list[dict]]:
    """Rekaman mentah satu baris + kata yang terdengar ([] bila transkripsi gagal: waktunya nanti diperkirakan)."""
    if r.get("rekaman"):
        f = paths.ROOT / r["rekaman"]
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-ar", str(SR), "-ac", "1", "-sample_fmt", "s16", str(Path(tmp, "r.wav"))],
                           check=True)
            return _baca(Path(tmp, "r.wav")), json.loads(f.with_suffix(".json").read_text(encoding="utf-8"))
    sidik = hashlib.sha256(json.dumps([r["suara"], r["arahan"], r["lisan"]], ensure_ascii=False).encode()).hexdigest()[:20]
    wav, dengar = CACHE / f"{sidik}.wav", CACHE / f"{sidik}.json"
    if wav.is_file() and dengar.is_file():
        return _baca(wav), json.loads(dengar.read_text(encoding="utf-8"))
    if not kunci:
        raise tts.TTSGagal("GEMINI_API_KEY belum diisi di .env.")
    n = len(r["lisan"].split())
    for _ in range(2):                                          # sekali diulang bila model ikut membacakan arahan
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp, "r.wav")
            audio = tts_gemini._panggil(r["lisan"], {"model": (cfg.get("gemini") or {}).get("model"), "suara": r["suara"],
                                                     "arahan": r["arahan"]}, kunci)
            try:
                tts_gemini._ke_wav(audio, f)
            except (subprocess.CalledProcessError, OSError) as e:
                raise tts.TTSGagal(f"Audio Gemini tidak bisa dibaca ({type(e).__name__}).") from e
            y = _baca(f)
            a, z = _batas_ucapan(y)
            try:
                kata = transkripsi(f)
            except Exception:                                   # Groq mati atau kuota habis: rekamannya tetap bagus
                kata = None
            if len(kata or []) > tts_gemini.BATAS_KATA * n + 2 or not 0.1 * n < z - a < 1.5 * n + 4:
                continue
            kata = [{"start": k["start"], "end": k["end"], "text": k["text"]} for k in kata or []]
            if kata:                                            # tanpa waktu kata tidak disimpan, supaya dicoba lagi lain kali
                CACHE.mkdir(parents=True, exist_ok=True)
                wav.write_bytes(f.read_bytes())
                dengar.write_text(json.dumps(kata, ensure_ascii=False), encoding="utf-8")
            return y, kata
    raise tts.TTSGagal("Gemini TTS tidak mengucapkan baris sesuai naskah.")


def _rekam_edge(r: dict) -> tuple[np.ndarray, list[dict]]:
    e = r.get("edge") or {}
    try:
        audio, kata = asyncio.run(tts._stream(r["lisan"], e.get("suara", tts.SUARA_DEFAULT), e.get("rate", "+0%"), e.get("pitch", "+0Hz")))
    except Exception as x:
        raise tts.TTSGagal(f"Edge TTS gagal ({type(x).__name__}: {x}). Cek koneksi internet lalu ulangi.") from x
    if not audio:
        raise tts.TTSGagal("Edge TTS tidak mengembalikan audio.")
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "r.mp3").write_bytes(audio)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(Path(tmp, "r.mp3")), "-ar", str(SR), "-ac", "1", "-sample_fmt", "s16",
                        str(Path(tmp, "r.wav"))], check=True)
        return _baca(Path(tmp, "r.wav")), kata


def _rekam_kokoro(r: dict) -> tuple[np.ndarray, list[dict]]:
    """Suara luring; waktu katanya diperkirakan dari panjang kata (tanpa internet tidak ada transkripsi)."""
    from racik import tts_kokoro

    k = r.get("kokoro") or {}
    return tts_kokoro.ucapkan(r["lisan"], k.get("suara", tts_kokoro.SUARA_NARATOR), k.get("kecepatan", 1.1)), []


def _olah(y: np.ndarray, dengar: list[dict], r: dict, edge: bool) -> tuple[np.ndarray, list[dict], float]:
    """Pangkas hening, ubah nada/tempo, beri gema. → (audio, kata terdengar dengan waktu baru, lama ucapan tanpa ekor gema)."""
    semi = 0 if edge else max(-MAKS_SEMITONE, min(MAKS_SEMITONE, float(r.get("semitone", 0))))
    tempo = 1.0 if edge else float(r.get("tempo", 1))
    if not r.get("rekaman"):                                    # rekaman pilihan operator dipakai apa adanya
        y, potong = _padatkan(y, float(r.get("jeda_maks", JEDA_DALAM)) * tempo)
        dengar = [k | {"start": _geser(k["start"], potong), "end": _geser(k["end"], potong)} for k in dengar]
    a, z = _batas_ucapan(y)
    af = [f"atrim={a:.3f}:{z:.3f}", "asetpts=PTS-STARTPTS"]
    if semi or tempo != 1:
        af.append(f"rubberband=pitch={2 ** (semi / 12):.4f}:tempo={tempo:.4f}:formant=preserved")
    if r.get("gema"):
        af.append(GEMA)
    af.append("loudnorm=I=-16:TP=-1.5:LRA=11")
    with tempfile.TemporaryDirectory() as tmp:
        masuk, keluar = Path(tmp, "a.wav"), Path(tmp, "b.wav")
        _tulis(masuk, y)
        g = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(masuk), "-af", ",".join(af), "-ar", str(SR), "-ac", "1",
                            "-sample_fmt", "s16", str(keluar)], capture_output=True, text=True)
        if g.returncode != 0:
            raise tts.TTSGagal(f"Suara tidak bisa diolah: {(g.stderr or '').strip()[-200:]}")
        hasil = _baca(keluar)
    lama = (z - a) / tempo
    jepit = lambda t: min(lama, max(0.0, (t - a) / tempo))
    return hasil, [{"start": jepit(k["start"]), "end": jepit(k["end"]), "text": k["text"]} for k in dengar], lama


def _waktu_kata(teks: str, lisan: str, dengar: list[dict], lama: float) -> list[dict]:
    """Waktu tiap kata naskah. `lisan` boleh berbeda dari teks layar ("Haaah... capek, ih." untuk "Cape, ih.")."""
    kata = teks.split()
    diucap = tts_gemini.selaraskan(lisan.split(), dengar or [{"start": 0.0, "end": lama, "text": ""}])
    pas, j = [], 0
    for w in kata:                                              # cari padanannya di kata yang diucapkan, berurutan
        while j < len(diucap) and difflib.SequenceMatcher(None, tts_gemini._norm(w), tts_gemini._norm(diucap[j]["text"])).ratio() < 0.7:
            j += 1
        if j == len(diucap):
            pas = []
            break
        pas.append(diucap[j])
        j += 1
    waktu = pas or tts_gemini.selaraskan(kata, dengar or [{"start": 0.0, "end": lama, "text": ""}])
    return [{"start": min(k["start"], lama), "end": min(max(k["end"], k["start"] + 0.05), lama), "text": w} for w, k in zip(kata, waktu)]


def ucapan_dari_kata(baris: list, kata: list[dict]) -> list[dict]:
    """Rentang tiap ucapan bila `kata` = semua kata naskah berurutan (dipakai untuk rekaman manusia)."""
    hasil, i = [], 0
    for b in baris:
        grup = kata[i:i + len(b.teks.split())]
        i += len(grup)
        if grup:
            hasil.append({"tokoh": b.tokoh, "nama": b.nama, "start": grup[0]["start"], "end": grup[-1]["end"], "text": b.teks})
    return hasil


def sintesis(teks: str, keluar_wav: Path, *, suara: str = tts.SUARA_DEFAULT, rate: str = "+0%", mesin: str = "gemini", cfg: dict | None = None,
             kunci: list[str] | None = None, transkripsi=None, log=print) -> dict:
    """Dialog → keluar_wav + {durasi, kata, frasa, ucapan, suara}. `suara` dan `rate` (Edge) hanya untuk
    narator: tempo tokoh bagian dari suara yang dipilih operator."""
    from dalang import dialog as naskah
    from dalang.llm import kunci_gemini
    from racik import voice

    if m := naskah.masalah(teks, paths.ROOT):
        raise tts.TTSGagal("Naskah dialog perlu dibetulkan: " + "; ".join(m) + ".")
    cfg = cfg if cfg is not None else tts_gemini.muat_config()
    baris = naskah.pecah(teks, paths.ROOT)
    rs = [resep(b, cfg, suara, rate) for b in baris]
    kunci = kunci if kunci is not None else kunci_gemini()
    rekaman: dict[int, tuple] = {}
    luring = mesin == "kokoro"
    rekam_cadangan = _rekam_kokoro if luring else _rekam_edge
    edge = {b.tokoh for b in baris} if mesin in ("edge", "kokoro") else set()
    if mesin not in ("edge", "kokoro"):
        def satu(i: int):
            try:
                return _rekam(rs[i], cfg, kunci, transkripsi or voice._groq)
            except tts.TTSGagal as e:
                return e

        with ThreadPoolExecutor(3) as kolam:
            semua = dict(enumerate(kolam.map(satu, range(len(baris)))))
            for _ in range(ULANG_KUOTA):                        # naskah panjang melewati batas per menit; tanpa ini satu baris mengubah suara tokohnya
                gagal = [i for i, h in semua.items() if isinstance(h, tts.TTSGagal) and ("HTTP 429" in str(h) or "dilewati" in str(h))]
                if not gagal:
                    break
                log(f"Kuota per menit Gemini habis; {len(gagal)} baris dicoba lagi dalam {TUNGGU_KUOTA:.0f} detik.")
                time.sleep(TUNGGU_KUOTA)
                tts_gemini.HABIS.clear()
                semua.update(zip(gagal, kolam.map(satu, gagal)))
            for i, h in semua.items():
                if isinstance(h, tts.TTSGagal):
                    log(f"{h} {baris[i].nama or 'Narator'} memakai Edge TTS sebagai cadangan.")
                    edge.add(baris[i].tokoh)
                else:
                    rekaman[i] = h
    galon_akhir = {b.tokoh: i for i, b in enumerate(baris)}     # bunyi gelembung hanya sesudah ucapan terakhirnya
    pcm, t, kata, frasa, ucap = [np.zeros(int(tts.LEAD * SR))], int(tts.LEAD * SR) / SR, [], [], []
    for i, (b, r) in enumerate(zip(baris, rs)):
        pakai_edge = b.tokoh in edge
        y, dengar, lama = _olah(*(rekam_cadangan(r) if pakai_edge else rekaman[i]), r, pakai_edge)
        if i:
            jeda = b.diam or JEDA_BARIS_KOSONG if b.diam or b.jeda else JEDA_TANYA if baris[i - 1].teks.endswith("?") else JEDA
            pcm.append(np.zeros(int(jeda * SR)))
            t += len(pcm[-1]) / SR
        ks = [{"start": round(k["start"] + t, 3), "end": round(k["end"] + t, 3), "text": k["text"]}
              for k in _waktu_kata(b.teks, r["lisan"], dengar, lama)]
        j = 0
        for kal in tts.pecah_bagian(b.teks):
            grup = ks[j:j + len(kal["teks"].split())]
            j += len(grup)
            frasa.append({"start": grup[0]["start"], "end": grup[-1]["end"], "text": kal["teks"]})
        u = {"tokoh": b.tokoh, "nama": b.nama, "start": round(t, 3), "end": round(t + lama, 3), "text": b.teks}
        pcm.append(y)
        t += len(y) / SR
        if r.get("blup") and galon_akhir[b.tokoh] == i:
            u["blup"] = round(t, 3)
            pcm.append(_blup())
            t += len(pcm[-1]) / SR
        kata += ks
        ucap.append(u)
    keluar_wav.parent.mkdir(parents=True, exist_ok=True)
    _tulis(keluar_wav, np.concatenate(pcm))
    jenis = "kokoro" if luring else "edge"
    pemeran = {b.nama or "Narator": (r.get(jenis) or {}).get("suara", jenis.title()) if b.tokoh in edge else r["suara"] for b, r in zip(baris, rs)}
    return {"durasi": round(t, 3), "kata": kata, "frasa": frasa, "ucapan": ucap,
            "suara": "dialog: " + ", ".join(f"{n}={s}" for n, s in pemeran.items())}
