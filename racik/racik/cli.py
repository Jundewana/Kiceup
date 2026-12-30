"""CLI Racik: prepare → (Claude menulis Video.tsx lewat /edit) → typecheck → stills → render."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import typer

from racik import paths
from racik.prepare import check_id

app = typer.Typer(help="Racik: footage → Reels (Remotion + Claude Code).", no_args_is_help=True)


def _node(args: list[str]) -> None:
    exe = shutil.which("npx.cmd") or shutil.which("npx")
    if not exe:
        raise typer.BadParameter("Node.js/npx tidak ditemukan.")
    if not (paths.REMOTION / "node_modules" / "remotion").exists():
        raise typer.BadParameter("node_modules belum ada: jalankan `npm install` di racik/remotion.")
    proc = subprocess.run([exe, *args], cwd=paths.REMOTION, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    if proc.returncode != 0:
        typer.echo(f"Perintah gagal: npx {' '.join(args)}\n{(proc.stderr or proc.stdout)[-4000:]}", err=True)
        raise typer.Exit(1)


TIGA_D_RE = re.compile(r"""from\s+['"](\.\./\.\./kit3d|@remotion/three|@react-three/fiber|three)['"]""")


def gl_3d(task_id: str) -> str | None:
    """Mesin gambar Chrome untuk video 3D (WebGL); None = video 2D, pakai setelan bawaan (angle).

    Di laptop operator (30 Nov 2026) `angle` gagal membuat konteks WebGL; `vulkan` ±6× lebih cepat daripada `swangle`
    (perangkat lunak). Ganti lewat RACIK_GL_3D bila komputer lain butuh yang berbeda."""
    folder = paths.REMOTION / "src" / "videos" / task_id
    if not any(TIGA_D_RE.search(p.read_text(encoding="utf-8", errors="replace")) for p in folder.rglob("*.ts*")):
        return None
    return os.getenv("RACIK_GL_3D") or "vulkan"


def _kejadian(aksi: str, task_id: str) -> None:
    """Catat kejadian untuk Panggung (Nakula bekerja). Gagal mencatat tidak boleh menggagalkan render."""
    try:
        from dalang import events

        events.emit("Racik", "Racik", aksi, task_id)
    except Exception:  # noqa: BLE001
        pass


def _data(task_id: str) -> dict:
    f = paths.PUBLIC / task_id / "data.json"
    if not f.exists():
        raise typer.BadParameter(f"{f} belum ada — jalankan `racik prepare {task_id}` dulu.")
    return json.loads(f.read_text(encoding="utf-8"))


@app.command()
def prepare(
    task_id: str = typer.Argument(..., help="ID tugas, mis. T48-03"),
    pilar: str = typer.Option("skit", help="skit | fakta | lore | selingan"),
    brief: str = typer.Option("", help="ringkasan konten (default: kreatif.json / judul kerja bila ada)"),
    style: str = typer.Option("skit_receh", help="nama file di config/styles/"),
    durasi: float = typer.Option(20.0, help="durasi target (detik)"),
    input_dir: Path = typer.Option(paths.INBOX, "--input", help="folder footage (default: inbox/)"),
    klip: list[str] = typer.Option(None, "--klip", help="nama file tertentu (default: <ID>_take*.*)"),
    hook: str = typer.Option(None, help="teks hook wajib"),
    cta: str = typer.Option(None, help="teks CTA wajib"),
    tanpa_musik: bool = typer.Option(False, "--tanpa-musik"),
) -> None:
    """Analisis footage → klip kerja + data.json + lembar kontak untuk /edit."""
    from racik.prepare import prepare as run

    check_id(task_id)
    kreatif = paths.TASKS / task_id / "kreatif.json"
    if not brief:
        brief = f"Konten {pilar} {task_id}" + (f" (lihat {kreatif})" if kreatif.exists() else "")
    out = run(task_id=task_id, input_dir=input_dir, clips=klip or None, pillar=pilar, brief=brief, style_name=style,
              duration=durasi, hook_text=hook, cta_text=cta, no_music=tanpa_musik, log=typer.echo)
    typer.echo(f"\nSiap. Lanjut di Claude Code: /edit {task_id}   (data: {out})")


@app.command("animasi-prepare")
def animasi_prepare(
    task_id: str = typer.Argument(..., help="ID tugas, mis. T49-01"),
    pilar: str = typer.Option("skit", help="skit | fakta | lore | selingan"),
    narasi_file: Path = typer.Option(None, "--narasi", help="default: data/tasks/<ID>/narasi.txt"),
    suara: str = typer.Option("id-ID-GadisNeural", help="suara Edge TTS (perempuan default; laki-laki: id-ID-ArdiNeural)"),
    rate: str = typer.Option("+10%", help="kecepatan bicara (default +10%: tempo Reels)"),
    gaya: str = typer.Option("kiceup-flat", help="id gaya di kit/gaya.json"),
    brief: str = typer.Option("", help="ringkasan konten"),
    hook: str = typer.Option(None, help="teks hook"),
    rekaman: Path = typer.Option(None, "--rekaman", help="voice over manusia (m4a/mp3/wav): ditranskripsi, bukan Edge TTS"),
) -> None:
    """Video animasi tanpa footage: narasi.txt → Edge TTS (atau rekaman manusia) → data.json (kata/frasa/waktu) untuk /edit."""
    from racik.animasi import prepare_animasi
    from racik.tts import TTSGagal
    from racik.voice import VoiceGagal

    check_id(task_id)
    f = narasi_file or paths.TASKS / task_id / "narasi.txt"
    if rekaman is None and not f.exists():
        raise typer.BadParameter(f"{f} belum ada. Tulis naskah narasi (2,5–3 kata/dtk) lebih dulu.")
    try:
        out = prepare_animasi(task_id=task_id, narasi=f.read_text(encoding="utf-8") if f.exists() else "", pilar=pilar,
                              brief=brief or f"Konten {pilar} {task_id}", suara=suara, gaya=gaya, rate=rate,
                              hook_text=hook, log=typer.echo, rekaman=rekaman)
    except (TTSGagal, VoiceGagal, ValueError) as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"\nSiap. Lanjut di Claude Code: /edit {task_id}   (data: {out})")


@app.command("footage-narasi")
def footage_narasi(
    task_id: str = typer.Argument(..., help="ID tugas yang sudah lewat `prepare` (footage)"),
    narasi_file: Path = typer.Option(None, "--narasi", help="default: data/tasks/<ID>/narasi.txt"),
    suara: str = typer.Option("id-ID-GadisNeural", help="suara Edge TTS"),
    rate: str = typer.Option("+10%", help="kecepatan bicara"),
    rekaman: Path = typer.Option(None, "--rekaman", help="voice over manusia (m4a/mp3/wav): ditranskripsi, bukan Edge TTS"),
) -> None:
    """Video footage + narasi: narasi.txt → Edge TTS (atau rekaman manusia → Whisper) → data.json (kata/frasa/waktu), klip tetap."""
    from racik.animasi import tambah_narasi_footage
    from racik.tts import TTSGagal
    from racik.voice import VoiceGagal

    check_id(task_id)
    f = narasi_file or paths.TASKS / task_id / "narasi.txt"
    if rekaman is None and not f.exists():
        raise typer.BadParameter(f"{f} belum ada. Tulis naskah narasi (2,5–3 kata/dtk) lebih dulu.")
    try:
        out = tambah_narasi_footage(task_id=task_id, narasi=f.read_text(encoding="utf-8") if f.exists() else "", suara=suara,
                                    rate=rate, log=typer.echo, rekaman=rekaman)
    except (TTSGagal, VoiceGagal, ValueError) as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"\nSiap. data: {out}")


def _klip_jalan(fn, *a, **k):
    from racik.klip import KlipGagal

    try:
        return fn(*a, **k)
    except KlipGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)


@app.command("momen")
def momen_cmd(
    video: Path = typer.Argument(..., help="video panjang (podcast, siniar)"),
    kerja: Path = typer.Option(None, "--kerja", help="folder kerja; bawaan racik/work/klip/<nama video>"),
    dari: float = typer.Option(0, help="detik awal analisis"),
    sampai: float = typer.Option(None, help="detik akhir analisis"),
) -> None:
    """Transkrip penuh (bahasa apa pun) untuk dipilih model. Hanya membaca video."""
    from racik import klip

    k = kerja or paths.WORK / "klip" / video.stem
    _klip_jalan(klip.momen, video, k, dari, sampai, typer.echo)
    typer.echo(f"\nSiap di {k}: transcript.json, kata_penuh.txt. Edit otomatis penuh: `python main.py dalang klip <video>`.")


@app.command("reframe")
def reframe_cmd(
    rencana: Path = typer.Argument(..., help="rencana.json"),
    lembar: bool = typer.Option(False, "--lembar", help="hanya buat lembar frame tiap 2 dtk antara mulai–selesai (untuk memilih bidikan)"),
) -> None:
    """Reframe 9:16 per bidikan (FFmpeg) → <folder rencana>/dasar.mp4."""
    from racik import klip

    if lembar:
        r = _klip_jalan(klip._baca_awal, rencana)
        out = klip.lembar(r["_sumber"], rencana.parent / "lembar_bidikan.png", r["mulai"], r["selesai"])
        typer.echo(f"Lembar frame: {out}\nTranskrip berwaktu: {klip.bahan(rencana)}")
        return
    _klip_jalan(klip.reframe, rencana, rencana.parent, typer.echo)


@app.command("gambar")
def gambar_cmd(task_id: str) -> None:
    """Potret desain HTML (racik/desain/tugas/<ID>/) → output/<ID>/gambar_NN.jpg + work/<ID>/lembar_gambar.jpg dan laporannya."""
    node = shutil.which("node")
    if not node:
        raise typer.BadParameter("Node.js tidak ditemukan.")
    check_id(task_id)
    _kejadian(f"{task_id}: memotret desain gambar", task_id)
    r = subprocess.run([node, str(paths.RACIK / "desain" / "foto.mjs"), task_id], cwd=paths.ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300)
    if r.returncode != 0:
        typer.echo(f"Pemotretan gagal:\n{(r.stderr or r.stdout)[-3000:]}", err=True)
        raise typer.Exit(1)
    typer.echo(r.stdout.strip())


@app.command("musik")
def musik_cmd(task_id: str) -> None:
    """Siapkan musik latar dan efek suara satu video → public/<ID>/musik.wav (+ sfx.wav)."""
    from racik import musik

    try:
        if not musik.gubah(check_id(task_id), log=typer.echo):
            typer.echo(f"{task_id} dirender tanpa musik (pilihan admin, resep, atau lagunya belum bisa diunduh).")
    except musik.MusikGagal as e:
        typer.echo(f"Gagal: {e}", err=True)
        raise typer.Exit(1)


@app.command("musik-siapkan")
def musik_siapkan() -> None:
    """Unduh semua lagu di config/musik.yaml sekarang (±80 MB), supaya render tidak menunggu unduhan."""
    from dalang import musik_latar

    paths.apply_autoreels_paths()
    gagal = 0
    for i, lagu in musik_latar.daftar(paths.ROOT).items():
        try:
            musik_latar.ambil(i, paths.ROOT)
            typer.echo(f"siap: {lagu['judul']}")
        except musik_latar.MusikLatarGagal as e:
            gagal += 1
            typer.echo(str(e), err=True)
    if gagal:
        raise typer.Exit(1)


@app.command("kokoro-siapkan")
def kokoro_siapkan() -> None:
    """Unduh model suara luring Kokoro (±120 MB), cadangan bila Gemini dan Edge gagal."""
    from racik import tts, tts_kokoro

    try:
        tts_kokoro.siapkan(log=typer.echo)
    except tts.TTSGagal as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1)
    typer.echo("Suara luring siap.")


@app.command("sfx-siapkan")
def sfx_siapkan(paket: Path = typer.Option(None, "--paket", help="folder paket Sonniss (default: racik/assets/sfx/paket/)")) -> None:
    """Potong efek suara tercatat (assets/sfx/LICENSES.csv) dari paket rekaman ke assets/sfx/rekaman/."""
    from racik import sfx

    dibuat, hilang = sfx.siapkan(paket or sfx.PAKET)
    typer.echo(f"{len(dibuat)} bunyi siap di {sfx.DIR / 'rekaman'}")
    for asal in hilang:
        typer.echo(f"Tidak ditemukan di paket: {asal}", err=True)
    if hilang:
        raise typer.Exit(1)


@app.command()
def typecheck() -> None:
    """Cek tipe TypeScript proyek Remotion."""
    _node(["tsc", "--noEmit"])
    typer.echo("cek tipe: OK")


def titik_uji(data: dict, maks: int = 18) -> list[float]:
    """Detik frame uji: hook, seperempat-seperempat, penutup, dan AKHIR tiap ucapan. Kamera biasanya paling dekat tepat sebelum
    potongan, jadi teks dan wajah yang terpotong baru kelihatan di sana."""
    dur = data["durasi"]
    pokok = [0.5, dur * 0.25, dur * 0.5, dur * 0.75, max(dur - 1.5, 0.5)]
    akhir = [u["end"] - 0.1 for u in data.get("ucapan") or [] if 0.5 < u["end"] - 0.1 < dur]
    sisa = maks - len(pokok)
    if len(akhir) > sisa:
        akhir = [akhir[int(i * len(akhir) / sisa)] for i in range(sisa)]
    return sorted({round(t, 2) for t in pokok + akhir})


@app.command()
def stills(task_id: str, detik: list[float] = typer.Option(None, "--detik", help="titik waktu (default: hook, akhir tiap ucapan, 25/50/75%, CTA)")) -> None:
    """Frame diam ≤ 480 px di beberapa titik → work/<ID>/lembar_stills.jpg (untuk dicek Claude)."""
    import cv2
    import numpy as np

    data = _data(check_id(task_id))
    dur, fps = data["durasi"], data["fps"]
    titik = detik or titik_uji(data)
    out = paths.WORK / task_id / "stills"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    daftar = [[min(int(t * fps), int(dur * fps) - 1), f"s{i:02d}.jpg"] for i, t in enumerate(titik)]
    gl = gl_3d(task_id)
    _node(["node", "scripts/stills.mjs", task_id, str(out), json.dumps(daftar), "0.25", *([gl] if gl else [])])
    imgs = [cv2.imread(str(out / n)) for _, n in daftar]
    imgs = [i for i in imgs if i is not None]
    if not imgs:
        raise typer.Exit(1)
    for img, t in zip(imgs, titik):
        cv2.putText(img, f"{t:.1f}s", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
    sheet = out.parent / "lembar_stills.jpg"
    imgs += [np.zeros_like(imgs[0])] * (-len(imgs) % 6 if len(imgs) > 6 else 0)
    baris = [np.hstack(imgs[i:i + 6]) for i in range(0, len(imgs), 6)]
    cv2.imwrite(str(sheet), np.vstack(baris), [cv2.IMWRITE_JPEG_QUALITY, 85])
    typer.echo(f"Lembar frame: {sheet}")


@app.command()
def render(task_id: str, loudness: bool = typer.Option(True, help="normalisasi ≈ −14 LUFS")) -> None:
    """Render Remotion → racik/output/<ID>/reel.mp4 (+ loudnorm). Musik latar dan efek suara disiapkan dulu."""
    from racik import musik

    check_id(task_id)
    try:
        musik.gubah(task_id, log=typer.echo)
    except musik.MusikGagal as e:
        typer.echo(f"Musik gagal: {e}", err=True)
        raise typer.Exit(1)
    data = _data(task_id)
    paths.apply_autoreels_paths()
    from autoreels.media import run_ffmpeg

    out_dir = paths.OUTPUT / task_id
    out_dir.mkdir(parents=True, exist_ok=True)
    raw, final = out_dir / "raw.mp4", out_dir / "reel.mp4"
    typer.echo(f"Render {task_id} ({data['durasi']:.1f} dtk) …")
    _kejadian(f"{task_id}: merender video {data['durasi']:.0f} dtk (Remotion)", task_id)
    gl = gl_3d(task_id)
    _node(["remotion", "render", "src/index.ts", task_id, str(raw), "--codec=h264", "--crf=18", "--log=error",
           *([f"--gl={gl}"] if gl else [])])
    if loudness:
        run_ffmpeg(["-i", str(raw), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:v", "copy", "-c:a", "aac", "-ar", "48000",  # loudnorm keluar 96 kHz; Meta maks 48
                   
                    "-b:a", "192k", str(final)])
        raw.unlink()
    else:
        raw.replace(final)
    _kejadian(f"{task_id}: render selesai", task_id)
    typer.echo(f"Selesai: {final}\nBerikutnya: dalang qa {task_id}")


if __name__ == "__main__":
    app()
