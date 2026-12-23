"""Lagu dari tautan YouTube yang dipasang admin ke video (keputusan operator 15 Des 2026).

Admin menempelkan satu tautan YouTube per konten; yt-dlp mengunduh audionya ke racik/work/<ID>/ (tidak di-commit) dan program
menggantikan musik buatan video dengan lagu itu (narasi dan efek suara tetap, lagu merendah saat narasi bicara). Hasilnya
menjadi `reel.mp4`, jadi unggah otomatis, YouTube, dan Panggung otomatis memakainya; video asli disimpan di `reel_asli.mp4`.

Hak cipta lagu ditanggung operator (keputusan yang sama): program tidak memeriksa lisensinya. Hanya satu video per tautan,
tanpa daftar putar, tanpa login/cookies. Render baru (revisi) membuat lagu perlu dipasang ulang; berkas lagu tetap tersimpan.
"""
from __future__ import annotations

import functools
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from dalang import audio_tren

ROOT = Path(__file__).resolve().parent.parent
HOST_YOUTUBE = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"}
MAKS_DETIK = 3 * 3600          # lagu/instrumen panjang (T52-08: 55 menit) tetap boleh; admin memilih detik mulainya
MAKS_UKURAN = "250M"            # audio saja: 3 jam ±170 MB
MAKS_MULAI = 24 * 3600          # detik mulai boleh sampai 24 jam: yang diunduh hanya potongan sepanjang video, bukan lagu utuhnya
POTONG_LEBIH = 5.0              # detik cadangan sesudah akhir video (fade keluar, pembulatan potongan)
LAGU_DB = -3.0              # berdampingan dengan narasi: lagu (sudah disamakan ke -16 LUFS) kecil tetapi terdengar; merendah saat narasi bicara
FADE_MASUK = 1.5               # lagu muncul perlahan
FADE_KELUAR = 2.5              # dan menghilang perlahan di akhir video
VOLUME_MAKS = 12.0             # geseran volume dari admin (dB, ke bawah atau ke atas)
LAGU_UTAMA_DB = -6.0            # lagu jadi suara utama: tanpa narasi, jadi lebih keras
STEREO = {"narasi": "pan=stereo|c0=c0|c1=c0"}


class LaguGagal(RuntimeError):
    pass


def tautan_sah(url: str) -> str:
    u = urlsplit((url or "").strip())
    pesan = "Tempel satu tautan video YouTube (https://youtu.be/... atau https://www.youtube.com/watch?v=...), bukan daftar putar, kanal, atau halaman pencarian."
    if u.scheme != "https" or u.hostname not in HOST_YOUTUBE:
        raise LaguGagal(pesan)
    if u.hostname == "youtu.be":
        ok = len(u.path.strip("/")) > 0
    elif u.path == "/watch":
        ok = "v=" in u.query and bool(parse_qs(u.query).get("v", [""])[0])
    else:                                                      # /shorts/ID, /live/ID, /embed/ID
        ok = bool(re.fullmatch(r"/(shorts|live|embed)/[\w-]{6,}/?", u.path))
    if not ok:
        raise LaguGagal(pesan)
    return url.strip()


_AKTIF: dict[str, subprocess.Popen] = {}           # unduhan yang sedang berjalan per konten (untuk tombol Batal)
_DIBATALKAN: set[str] = set()


def _perintah_ytdlp(args: list[str]) -> list[str]:
    return [sys.executable, "-m", "yt_dlp", *args]


def _jalankan_ytdlp(args: list[str], kunci: str | None = None) -> tuple[bool, str, str]:
    p = subprocess.Popen(_perintah_ytdlp(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if kunci:
        _AKTIF[kunci] = p
    try:
        keluar, galat = p.communicate(timeout=240)
    except subprocess.TimeoutExpired:
        _matikan(p)
        keluar, galat = p.communicate()
        return False, keluar, "Unduhan terlalu lama (lebih dari 4 menit)."
    finally:
        if kunci:
            _AKTIF.pop(kunci, None)
    if kunci and kunci in _DIBATALKAN:
        _DIBATALKAN.discard(kunci)
        return False, keluar, "Dibatalkan."
    return p.returncode == 0, keluar, galat[-500:]


def _matikan(p: subprocess.Popen) -> None:
    """Hentikan proses beserta anak-anaknya (peluncur venv di Windows menjalankan yt-dlp sebagai anak)."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    else:
        p.kill()


def batal(task_id: str) -> bool:
    """Hentikan unduhan lagu yang sedang berjalan untuk konten ini. True bila ada yang dihentikan."""
    p = _AKTIF.get(task_id)
    if p is None or p.poll() is not None:
        return False
    _DIBATALKAN.add(task_id)
    _matikan(p)
    return True


def _tanda(task_id: str, root: Path) -> Path:
    return root / "data" / "tasks" / task_id / "lagu_luar.json"


def _baca(task_id: str, root: Path) -> dict:
    try:
        return json.loads(_tanda(task_id, root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _berkas_lagu(task_id: str, root: Path) -> Path | None:
    return next((f for f in sorted((root / "racik" / "work" / task_id).glob("lagu_luar.*")) if f.suffix != ".potongan"), None)


def _berkas_potongan(task_id: str, root: Path) -> Path:
    return root / "racik" / "work" / task_id / "lagu_luar.potongan"


def _potongan(task_id: str, root: Path) -> tuple[float, float] | None:
    """(dari, sampai) detik lagu asli yang terunduh; None = lagu diunduh utuh. Berkas lagu mulai dari detik `dari`."""
    try:
        d = json.loads(_berkas_potongan(task_id, root).read_text(encoding="utf-8"))
        return float(d["dari"]), float(d["sampai"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _perlu_unduh(task_id: str, root: Path, mulai: float, durasi: float) -> bool:
    """Berkas belum ada, atau potongan yang terunduh tidak menutupi [mulai, mulai + durasi] (mulai digeser atau video jadi lebih panjang)."""
    if _berkas_lagu(task_id, root) is None:
        return True
    p = _potongan(task_id, root)
    return p is not None and not (p[0] <= mulai and mulai + durasi <= p[1] + 0.5)


def _geser(task_id: str, root: Path, mulai: float) -> float:
    """Detik di dalam berkas lagu untuk detik `mulai` pada lagu asli."""
    p = _potongan(task_id, root)
    return max(0.0, mulai - p[0]) if p else mulai


def _unduh(task_id: str, url: str, root: Path, jalankan, mulai: float = 0.0, durasi: float | None = None) -> str:
    """Unduh lagu. `durasi` diberikan = hanya potongan [mulai, mulai + durasi + sedikit] (lagu 12 jam tidak diunduh utuh);
    kosong = lagu utuh (batas 3 jam / 250 MB)."""
    kerja = root / "racik" / "work" / task_id
    kerja.mkdir(parents=True, exist_ok=True)
    for lama in kerja.glob("lagu_luar.*"):
        lama.unlink(missing_ok=True)
    if jalankan is _jalankan_ytdlp:                            # unduhan sungguhan: bisa dibatalkan dari Panggung
        jalankan = functools.partial(_jalankan_ytdlp, kunci=task_id)
    dasar = ["--ignore-config", "--js-runtimes", "node", "--no-playlist", "--no-part", "--no-continue", "--force-overwrites", "--file-access-retries", "15",
             "--retry-sleep", "file_access:2"]
    if durasi is None:
        batas = ["--max-filesize", MAKS_UKURAN, "--match-filter", f"duration<=?{MAKS_DETIK}"]
        dari = sampai = None
    else:                                                        # hanya potongan yang dipakai video, siaran langsung tak punya ujung
        dari, sampai = max(0.0, float(mulai)), max(0.0, float(mulai)) + float(durasi) + POTONG_LEBIH
        batas = ["--download-sections", f"*{dari:g}-{sampai:g}", "--match-filter", "!is_live"]
    ok, keluar, galat = jalankan([*dasar, *batas, "-f", "ba/b", "-x", "--audio-format", "m4a", "--print", "title", "--no-simulate",
                                  "-o", str(kerja / "lagu_luar.%(ext)s"), "--", url])
    if galat.strip() == "Dibatalkan.":
        for sisa in kerja.glob("lagu_luar.*"):
            sisa.unlink(missing_ok=True)
        raise LaguGagal("Pemasangan lagu dibatalkan.")
    if not ok or _berkas_lagu(task_id, root) is None:
        raise LaguGagal(f"Unduhan lagu gagal: {galat.strip()[-300:] or 'YouTube tidak memberi berkas. Video lebih dari 3 jam atau lebih dari 250 MB dilewati; pilih video lain.'}")
    if dari is not None:
        _berkas_potongan(task_id, root).write_text(json.dumps({"dari": dari, "sampai": sampai}), encoding="utf-8")
    return next((b.strip() for b in keluar.splitlines() if b.strip()), "") or "Lagu tanpa judul"


def _sudah_dipasang(task_id: str, root: Path, tanda: dict | None = None) -> bool:
    """Lagu terpasang di reel.mp4 yang sekarang (bukan render yang lebih baru)."""
    tanda = _baca(task_id, root) if tanda is None else tanda
    reel = root / "racik" / "output" / task_id / "reel.mp4"
    return bool(tanda.get("reel_mtime_ns")) and reel.is_file() and reel.stat().st_mtime_ns == tanda["reel_mtime_ns"] \
        and (root / "racik" / "output" / task_id / "reel_asli.mp4").is_file()


def info(task_id: str, root: Path = ROOT) -> dict | None:
    t = _baca(task_id, root)
    if not t.get("url"):
        return None
    return {"url": t["url"], "judul": t.get("judul", ""), "mulai": t.get("mulai", 0.0), "utama": bool(t.get("utama")),
            "volume": t.get("volume", 0.0), "dipasang": _sudah_dipasang(task_id, root, t),
            "menunggu_video": not (root / "racik" / "output" / task_id / "reel.mp4").is_file(), "galat": t.get("galat", "")}


def _simpan(task_id: str, root: Path, catatan: dict) -> None:
    _tanda(task_id, root).parent.mkdir(parents=True, exist_ok=True)
    _tanda(task_id, root).write_text(json.dumps(catatan, ensure_ascii=False, indent=1), encoding="utf-8")


def atur_utama(task_id: str, nilai: bool, root: Path = ROOT) -> None:
    """Nyalakan/matikan mode 'lagu jadi suara utama'. Tidak memasang apa pun: video perlu dipasang ulang."""
    tanda = _baca(task_id, root)
    if not tanda.get("url"):
        raise LaguGagal("Pasang tautan lagunya dulu.")
    if bool(tanda.get("utama")) == bool(nilai):
        return
    baru = {**tanda, "utama": bool(nilai)}
    if _sudah_dipasang(task_id, root, tanda):                    # campuran lama tidak berlaku lagi: kembali ke video asli dulu
        folder = root / "racik" / "output" / task_id
        sementara = folder / "reel.asli.tmp.mp4"
        shutil.copy2(folder / "reel_asli.mp4", sementara)
        _ganti(sementara, folder / "reel.mp4")
        baru.pop("reel_mtime_ns", None)
    _simpan(task_id, root, baru)


def ketukan(task_id: str, root: Path, mulai: float, durasi: float) -> dict:
    """Tempo dan detik ketukan lagu (dihitung dari `mulai`, sepanjang `durasi`), disimpan di racik/work/<ID>/ketukan.json."""
    lagu = _berkas_lagu(task_id, root)
    if lagu is None:
        raise LaguGagal("Berkas lagu belum diunduh.")
    import librosa
    import numpy as np

    wav = root / "racik" / "work" / task_id / "ketukan_sementara.wav"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{_geser(task_id, root, mulai)}", "-t", f"{durasi}", "-i", str(lagu), "-ac", "1", "-ar", "22050", str(wav)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise LaguGagal(f"ffmpeg gagal membaca lagu: {r.stderr[-300:]}")
    try:
        y, sr = librosa.load(str(wav), sr=22050, mono=True)
    finally:
        wav.unlink(missing_ok=True)
    tempo, bingkai = librosa.beat.beat_track(y=y, sr=sr)
    waktu = [round(float(t), 2) for t in librosa.frames_to_time(bingkai, sr=sr) if 0 <= t <= durasi]
    hasil = {"tempo": round(float(np.atleast_1d(tempo)[0]), 1), "mulai": mulai, "durasi": durasi, "ketukan": waktu}
    (root / "racik" / "work" / task_id / "ketukan.json").write_text(json.dumps(hasil, indent=1), encoding="utf-8")
    return hasil


def blok_utama(task_id: str, root: Path, durasi: float, *, jalankan=_jalankan_ytdlp) -> str:
    """Bagian prompt Nakula untuk mode lagu utama ("" bila tidak berlaku): tempo dan detik ketukan, narasi tidak terdengar."""
    t = _baca(task_id, root)
    if not t.get("url") or not t.get("utama"):
        return ""
    try:
        mulai = float(t.get("mulai", 0.0))
        if _perlu_unduh(task_id, root, mulai, durasi):          # lagu ditetapkan sejak rencana: hanya potongan sepanjang video diunduh sekarang
            _unduh(task_id, t["url"], root, jalankan, mulai, durasi)
        k = ketukan(task_id, root, mulai, durasi)
    except Exception as e:                                   # lagu belum ada/tidak terbaca: jangan menggagalkan video
        return ("\n\n## Lagu jadi suara utama\nAdmin memilih lagu sebagai suara utama, tetapi ketukannya belum bisa dibaca "
                f"({str(e)[:120]}). Narasi tidak akan terdengar; rancang gambar dengan ritme sendiri.\n")
    ketuk = ", ".join(str(x) for x in k["ketukan"][:48])
    return "\n".join([
        "", "## Lagu jadi suara utama",
        f"Admin memasang lagu \"{t.get('judul') or 'lagu pilihan'}\" sebagai SUARA UTAMA video. Di video akhir, narasi TTS TIDAK terdengar: "
        "yang terdengar hanya lagu dan efek suara. Jadi gambar dan teks layar yang harus bercerita.",
        f"- Tempo lagu ±{k['tempo']} BPM. Detik ketukan (dari awal video): {ketuk}.",
        "- Buat potongan adegan, gerakan besar, dan munculnya teks tepat di ketukan itu (benturan di ketukan kuat, teks masuk di ketukan). "
        "Ayunan atau gerak berulang mengikuti tempo.",
        "- Seruan pendek yang berulang di lagu (hook bunyinya) boleh dijadikan teks layar besar yang jatuh tepat di ketukan, menggantikan "
        "bunyi bawaan (mis. VROOM) bila admin memintanya; itu meniru gayanya, bukan menyalin kalimat liriknya.",
        "- Teks layar lain boleh mengikuti isi narasi.txt (jaga fakta brand), dibuat singkat seperti lirik bergerak, "
        "tetapi JANGAN menyalin kalimat lirik lagunya. Narasi tetap dibuat program untuk keperluan QA, tidak perlu diselaraskan dengan suara.", ""])


def pasang_bila_ada(task_id: str, root: Path = ROOT, *, jalankan=_jalankan_ytdlp) -> bool:
    """Dipanggil pekerja video sesudah render: lagu yang sudah ditetapkan admin (sejak rencana atau sebelumnya) dipasang ke video
    yang baru, supaya lagunya ikut menyesuaikan video. True bila terpasang; False bila tidak ada lagu atau sudah terpasang."""
    t = _baca(task_id, root)
    if not t.get("url") or _sudah_dipasang(task_id, root, t):
        return False
    try:
        pasang(task_id, root=root, jalankan=jalankan, dari_pekerja=True)
    except LaguGagal as e:                                     # tampil di kartu lagu, bukan hanya di log kejadian
        _simpan(task_id, root, {**_baca(task_id, root), "galat": str(e)[:400]})
        raise
    return True


def _dipakai(trek: list[tuple[Path, float]], utama: bool) -> list[tuple[Path, float]]:
    """Mode lagu utama: narasi tidak terdengar di audio akhir (efek suara tetap)."""
    return [(p, db) for p, db in trek if not (utama and p.stem == "narasi")]


def _saring(trek: list[tuple[Path, float]], durasi: float, utama: bool = False, volume: float = 0.0) -> str:
    trek = _dipakai(trek, utama)
    n = len(trek)
    bagian, label = [], []
    for i, (p, db) in enumerate(trek, 1):
        bagian.append(f"[{i}:a]{STEREO.get(p.stem, 'aformat=channel_layouts=stereo')},volume={db}dB[a{i}]")
        label.append(f"[a{i}]")
    bagian.append(f"[{n + 1}:a]aformat=channel_layouts=stereo,atrim=0:{durasi},loudnorm=I=-16:TP=-3:LRA=7,volume={(LAGU_UTAMA_DB if utama else LAGU_DB) + volume}dB,afade=t=in:d={FADE_MASUK},apad,atrim=0:{durasi},"
                  f"afade=t=out:st={max(0.0, durasi - FADE_KELUAR)}:d={FADE_KELUAR}[l]")
    if trek and trek[0][0].stem == "narasi":                    # lagu merendah saat narasi bicara
        bagian.append("[a1]asplit=2[n1][n2]")
        bagian.append("[l][n2]sidechaincompress=threshold=0.03:ratio=4:attack=20:release=400[ld]")
        label = ["[n1]", *label[1:], "[ld]"]
    else:
        label.append("[l]")
    bagian.append("".join(label) + f"amix=inputs={len(label)}:normalize=0:duration=longest,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")
    return ";".join(bagian)


def _campur(sumber: Path, lagu: Path, trek: list[tuple[Path, float]], durasi: float, mulai: float, keluar: Path, utama: bool = False, volume: float = 0.0) -> None:
    masukan = [x for p, _ in _dipakai(trek, utama) for x in ("-i", str(p))]
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(sumber), *masukan, "-ss", f"{mulai}", "-i", str(lagu),
                        "-filter_complex", _saring(trek, durasi, utama, volume), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-ar", "48000", "-t", f"{durasi}", str(keluar)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        keluar.unlink(missing_ok=True)
        raise LaguGagal(f"ffmpeg gagal memasang lagu: {r.stderr[-400:]}")


TUNGGU_KUNCI = 1.0


def _ganti(sementara: Path, tujuan: Path) -> None:
    """Pindahkan berkas sementara ke tujuan. Windows menolak bila video sedang diputar (pemutar browser): coba lagi, lalu beri pesan jelas."""
    for ke in range(4):
        try:
            sementara.replace(tujuan)
            return
        except PermissionError:
            if ke < 3:
                time.sleep(TUNGGU_KUNCI)
    sementara.unlink(missing_ok=True)
    raise LaguGagal("Video sedang dipakai program lain (biasanya pemutar di browser). Jeda videonya atau tutup pratinjau, lalu coba lagi.")


def _durasi_video(p: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError as e:
        raise LaguGagal("Durasi video tidak terbaca.") from e


def _jangan_saat_dikerjakan(task_id: str, root: Path) -> None:
    from dalang import revisi          # revisi.py memakai modul lain yang memakai modul ini

    if (revisi.keadaan(task_id, root) or {}).get("status") in ("antre", "bekerja"):
        raise LaguGagal(f"{task_id} sedang dikerjakan Nakula; tunggu selesai dulu.")


def pasang(task_id: str, url: str | None = None, *, mulai: float | None = None, utama: bool | None = None, volume: float | None = None, root: Path = ROOT,
           jalankan=_jalankan_ytdlp, dari_pekerja: bool = False) -> dict:
    """Pasang lagu ke video. `url` kosong = pakai lagu yang sudah diunduh (mis. sesudah video dirender ulang).
    `utama` True = lagu jadi suara utama (narasi dibuang dari audio akhir); None = pertahankan pilihan sebelumnya.
    `volume` = geseran dB dari tingkat bawaan (-12..12). Video belum ada: hanya mencatat rencana, dipasang otomatis sesudah render."""
    if not dari_pekerja:                                                    # pekerja video sendiri yang memasang sesudah render
        _jangan_saat_dikerjakan(task_id, root)
    folder = root / "racik" / "output" / task_id
    reel, asli = folder / "reel.mp4", folder / "reel_asli.mp4"
    if mulai is not None and not 0 <= mulai <= MAKS_MULAI:
        raise LaguGagal(f"Detik mulai lagu harus antara 0 dan {MAKS_MULAI}.")
    if volume is not None and not -VOLUME_MAKS <= volume <= VOLUME_MAKS:
        raise LaguGagal(f"Geseran volume harus antara -{VOLUME_MAKS:.0f} dan {VOLUME_MAKS:.0f} dB.")
    tanda = _baca(task_id, root)
    url_pakai = tautan_sah(url) if url else tanda.get("url")
    if not url_pakai:
        raise LaguGagal("Tempel tautan YouTube lagunya dulu.")
    if not reel.is_file():                                                  # rencana: lagu dicatat, diunduh dan dipasang sesudah video dirender
        baru = {"url": url_pakai, "judul": tanda.get("judul", "") if url_pakai == tanda.get("url") else "",
                "mulai": float(tanda.get("mulai", 0.0) if mulai is None else mulai),
                "utama": bool(tanda.get("utama")) if utama is None else bool(utama),
                "volume": float(tanda.get("volume", 0.0) if volume is None else volume)}
        if url_pakai != tanda.get("url"):                                   # tautan ganti: lagu lama yang terunduh tidak boleh terpakai
            for lama in (root / "racik" / "work" / task_id).glob("lagu_luar.*"):
                lama.unlink(missing_ok=True)
        _simpan(task_id, root, baru)
        return info(task_id, root) or {}
    judul = tanda.get("judul", "")
    mulai = float(tanda.get("mulai", 0.0) if mulai is None else mulai)
    if url_pakai != tanda.get("url") or _perlu_unduh(task_id, root, mulai, _durasi_video(reel)):
        judul = _unduh(task_id, url_pakai, root, jalankan, mulai, _durasi_video(reel))        # hanya potongan sepanjang video
    lagu = _berkas_lagu(task_id, root)
    try:
        trek, durasi = audio_tren.suara_dasar(task_id, root, "lagu luar")
    except audio_tren.AudioGagal as e:
        if not utama:
            raise LaguGagal(f"{e} Atau centang \"Lagu jadi suara utama\": lagu menggantikan seluruh audio video.") from e
        trek, durasi = [], _durasi_video(reel)                  # lagu utama menggantikan seluruh audio, jadi suara bawaan video tak perlu dipisah
    sumber = asli if _sudah_dipasang(task_id, root, tanda) else reel      # video yang sudah berlagu: mulai lagi dari yang asli
    sementara = folder / "reel.lagu.tmp.mp4"
    utama = bool(tanda.get("utama")) if utama is None else bool(utama)
    volume = float(tanda.get("volume", 0.0) if volume is None else volume)
    _campur(sumber, lagu, trek, durasi, _geser(task_id, root, mulai), sementara, utama, volume)
    if sumber is reel:
        shutil.copy2(reel, asli)
    _ganti(sementara, reel)
    audio_tren.pakai(task_id, False, root)                                 # lagunya sudah di video: unggah otomatis boleh jalan
    _simpan(task_id, root, {"url": url_pakai, "judul": judul, "mulai": mulai, "utama": utama, "volume": volume, "reel_mtime_ns": reel.stat().st_mtime_ns})
    return info(task_id, root) or {}


def lepas(task_id: str, root: Path = ROOT) -> None:
    """Kembalikan video asli tanpa lagu luar; berkas lagu yang diunduh ikut dibuang."""
    _jangan_saat_dikerjakan(task_id, root)
    folder = root / "racik" / "output" / task_id
    tanda = _baca(task_id, root)
    if _sudah_dipasang(task_id, root, tanda):
        sementara = folder / "reel.asli.tmp.mp4"
        shutil.copy2(folder / "reel_asli.mp4", sementara)
        _ganti(sementara, folder / "reel.mp4")
    (folder / "reel_asli.mp4").unlink(missing_ok=True)
    _tanda(task_id, root).unlink(missing_ok=True)
    for f in (root / "racik" / "work" / task_id).glob("lagu_luar.*"):
        f.unlink(missing_ok=True)
