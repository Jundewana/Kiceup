"""`dalang klip <video>`: video orang bicara (podcast, ceramah) → Reels dengan subtitle dan motion penjelas.

Program mentranskripsi, memotong, reframe, mengecek, dan merender; Nakula (Claude Code tanpa layar, tanpa terminal/jaringan) hanya
menulis `rencana.json` dan `Video.tsx` milik tugas itu. Tidak menyentuh papan konten.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

from dalang import revisi, sampul

ROOT = Path(__file__).resolve().parents[1]
ID_RE = re.compile(r"[A-Z0-9][A-Z0-9-]{2,19}")
MAKS_PERBAIKAN = 4                    # panggilan Claude untuk mengedit: menulis, meninjau, dan memperbaiki galat
TERLARANG_RE = re.compile(r"https?://|\bfetch\s*\(|\brequire\s*\(|\bimport\s*\(|XMLHttpRequest|WebSocket|Math\.random")
IMPOR_RE = re.compile(r"""^\s*(?:import|export)\b[^'"]*?from\s*['"]([^'"]+)['"]|^\s*import\s*['"]([^'"]+)['"]""", re.M)
IMPOR_SAH = re.compile(r"react|remotion|@remotion/[\w-]+|\.\./komponen|\./data|\.\./\.\./kit(3d)?(/[\w/]+)?")


class KlipGagal(RuntimeError):
    pass


def perintah_klip(exe: str, task_id: str, sesi: str | None, model: str) -> list[str]:
    """Izin Nakula untuk klip: baca, lalu tulis HANYA rencana.json dan Video.tsx tugas ini. Tanpa Bash, jaringan, atau setelan."""
    cmd = [exe, "-p", "--output-format", "json", "--restricted", "--safe-mode", "--strict-mcp-config",
           "--permission-mode", "dontAsk", "--permission-prompts", "none", "--model", model,
           "--tools", "Read,Glob,Grep,Edit,Write",
           "--allowedTools", "Read", "Glob", "Grep",
           f"Edit(./racik/work/{task_id}/rencana.json)", f"Edit(./racik/remotion/src/klip/{task_id}/Video.tsx)",
           "--disallowedTools", "Read(./.env)", "Read(./.env.*)", "Read(./secrets/**)", "Read(./data/logs/**)"]
    return cmd + (["--resume", sesi] if sesi else [])


def periksa_kode(teks: str) -> list[str]:
    """Video.tsx dijalankan di Chrome saat render: tolak jaringan, impor di luar daftar, dan gerak acak."""
    galat = [f"tidak boleh: {m}" for m in sorted({m.group(0) for m in TERLARANG_RE.finditer(teks)})]
    galat += [f"impor tidak diizinkan: {a or b}" for a, b in IMPOR_RE.findall(teks) if not IMPOR_SAH.fullmatch(a or b)]
    if not re.search(r"export\s+const\s+Video\b", teks):
        galat.append("Video.tsx harus `export const Video`")
    return galat


def data_klip(task_id: str, potongan: list[dict], kata: list[dict]) -> dict:
    """Waktu kata sumber → waktu hasil menurut potongan [{a, b, mulai}] dari reframe (atau perkiraannya)."""
    hasil = []
    for k in kata:
        p = next((p for p in potongan if p["a"] - 0.05 <= k["start"] < p["b"]), None)
        if p is None or not k["text"].strip():
            continue
        t0 = p["mulai"] + max(0.0, k["start"] - p["a"])
        t1 = p["mulai"] + max(0.0, min(k["end"], p["b"]) - p["a"])
        hasil.append({"t0": round(t0, 2), "t1": round(t1, 2), "teks": k["text"].strip()})
    ujung = potongan[-1]
    loncat = [round(q["mulai"], 2) for p, q in zip(potongan, potongan[1:]) if q["a"] - p["b"] > 0.05]
    return {"id": task_id, "durasi": round(ujung["mulai"] + ujung["b"] - ujung["a"], 2), "sumber": f"{task_id}/dasar.mp4",
            "potongan": loncat, "kata": hasil}


def _perkiraan(mulai: float, selesai: float, kata: list[dict]) -> list[dict]:
    """Potongan sebelum ada bidikan: seluruh rentang dikurangi jeda, supaya data.ts sudah bisa dibaca Nakula."""
    from racik import klip

    hasil, posisi = [], 0.0
    for p in klip.pecah_jeda([{"a": mulai, "b": selesai, "jenis": "one"}], kata):
        hasil.append({"a": p["a"], "b": p["b"], "mulai": round(posisi, 3)})
        posisi += p["b"] - p["a"]
    return hasil


def _tulis_kode(kode: Path, data: dict) -> None:
    kode.mkdir(parents=True, exist_ok=True)
    (kode / "data.ts").write_text("// Ditulis program (dalang/klip.py).\nimport type {DataKlip} from '../komponen';\n\n"
                                  f"export const DATA: DataKlip = {json.dumps(data, ensure_ascii=False)};\n", encoding="utf-8")
    (kode / "entry.tsx").write_text(
        "// Ditulis program (dalang/klip.py).\nimport {Composition, registerRoot} from 'remotion';\n"
        "import {muatFont} from '../komponen';\nimport {DATA} from './data';\nimport {Video} from './Video';\n\nmuatFont();\n"
        "registerRoot(() => (\n  <Composition id={DATA.id} component={Video} durationInFrames={Math.ceil(DATA.durasi * 30)} "
        "fps={30} width={1080} height={1920} />\n));\n", encoding="utf-8")


def _npx(remotion: Path, *args: str) -> str:
    """Jalankan npx di proyek Remotion; "" bila berhasil, keluaran galat bila gagal."""
    exe = shutil.which("npx.cmd") or shutil.which("npx")
    if not exe:
        raise KlipGagal("Node.js/npx tidak ditemukan.")
    r = subprocess.run([exe, *args], cwd=remotion, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    return "" if r.returncode == 0 else (r.stdout + r.stderr)[-4000:] or "gagal tanpa keluaran"


def _lembar_draf(video: Path, keluar: Path, durasi: float) -> None:
    n = 18
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf",
                    # label ditulis SEBELUM fps membuang frame, supaya menunjukkan waktu asli frame itu
                    f"scale=270:-2,drawtext=text='%{{pts\\:hms}}':x=4:y=4:fontsize=16:fontcolor=yellow:box=1:boxcolor=black@0.6,"
                    f"fps={n}/{durasi:.2f},tile=6x{math.ceil(n / 6)}:padding=4:color=white", "-frames:v", "1", str(keluar)],
                   check=True, capture_output=True)


def jalankan(video: Path, task_id: str, *, model: str = "", effort: str = "", mulai: float | None = None,
             selesai: float | None = None, catatan: str = "", root: Path = ROOT, claude=None, log=print) -> Path:
    """Alur penuh → racik/output/<ID>/reel.mp4. `claude(prompt, task_id, sesi) -> (jawaban, sesi)` bisa diganti di tes."""
    from racik import klip
    from racik.prepare import _copy_fonts

    if not ID_RE.fullmatch(task_id):
        raise KlipGagal("nama tugas: huruf besar, angka, dan '-' saja (3–20 karakter).")
    video = video.resolve()
    if not video.is_file():
        raise KlipGagal(f"video tidak ditemukan: {video}")
    remotion = root / "racik" / "remotion"
    kerja, kode = root / "racik" / "work" / task_id, remotion / "src" / "klip" / task_id
    keluar = root / "racik" / "output" / task_id / "reel.mp4"
    if (kode / "Video.tsx").exists():
        raise KlipGagal(f"{task_id} sudah pernah diedit; pakai --nama lain supaya hasil lama tidak tertimpa.")
    kerja.mkdir(parents=True, exist_ok=True)
    kode.mkdir(parents=True, exist_ok=True)
    claude = claude or revisi.claude_asli(root, susun=perintah_klip)
    lama = {k: os.environ.get(k) for k in ("REVISI_MODEL", "REVISI_EFFORT")}
    os.environ.update({k: v for k, v in (("REVISI_MODEL", model), ("REVISI_EFFORT", effort)) if v})   # kosong = ikut .env
    # pencatat pemakaian hanya menulis bila folder tugas ada; dipindah ke folder kerja sesudahnya supaya data/ tidak berubah
    catat = root / "data" / "tasks" / task_id
    baru = not catat.exists()
    catat.mkdir(parents=True, exist_ok=True)
    try:
        tr = kerja / "transcript.json"
        if not tr.exists():
            klip.momen(video, kerja, log=log)
        kata = json.loads(tr.read_text(encoding="utf-8"))
        isian = {"{kerja}": f"racik/work/{task_id}", "{kode}": f"racik/remotion/src/klip/{task_id}",
                 "{catatan}": catatan or "tidak ada"}

        def prompt(nama: str, bagian: int = 0) -> str:
            teks = (root / "prompts" / nama).read_text(encoding="utf-8").split("===PERIKSA===")[bagian]
            for k, v in isian.items():
                teks = teks.replace(k, v)
            return teks.strip()

        rencana = kerja / "rencana.json"
        sesi = None
        if mulai is None or selesai is None:
            log("Nakula memilih potongan …")
            _, sesi = claude(prompt("pilih_klip.md"), task_id, None)
            try:
                p = json.loads(rencana.read_text(encoding="utf-8"))
                mulai, selesai = float(p["mulai"]), float(p["selesai"])
            except (OSError, ValueError, KeyError, TypeError):
                raise KlipGagal("Nakula tidak menulis rencana.json berisi mulai dan selesai.") from None
        if not 5 <= selesai - mulai <= 180:
            raise KlipGagal(f"potongan {mulai}–{selesai} dtk tidak wajar (5–180 dtk).")
        kunci = {"sumber": os.path.relpath(video, kerja).replace("\\", "/"), "transkrip": "transcript.json",
                 "mulai": mulai, "selesai": selesai}
        rencana.write_text(json.dumps({**kunci, "bidikan": []}, ensure_ascii=False, indent=1), encoding="utf-8")
        klip.lembar(video, kerja / "lembar_bidikan.png", mulai, selesai)
        klip.bahan(rencana)
        (kerja / "kamera.txt").write_text(" ".join(f"{t:.2f}" for t in klip.pergantian_kamera(video, mulai, selesai)) or "tidak ada",
                                          encoding="utf-8")
        _copy_fonts()
        _tulis_kode(kode, data_klip(task_id, _perkiraan(mulai, selesai, kata), kata))

        permintaan, ditinjau, galat = prompt("buat_klip.md"), False, ""
        for ke in range(1, MAKS_PERBAIKAN + 1):
            log(f"Nakula ({model or 'model bawaan'}) {'meninjau' if ditinjau and not galat else 'mengedit'} ({ke}/{MAKS_PERBAIKAN}) …")
            _, sesi = claude(permintaan, task_id, sesi)
            video_tsx = kode / "Video.tsx"
            sidik = (video_tsx.read_bytes() if video_tsx.exists() else b"", rencana.read_bytes())
            if ditinjau and not galat and sidik == sidik_draf:
                break                                               # tinjauan tidak mengubah apa pun: draf sudah lolos
            galat = _buat_draf(remotion, kerja, kode, task_id, kunci, kata, log)
            if galat:
                log(f"  belum lolos: {galat.strip()[:300]}")
                permintaan = f"Program menolak hasilmu. Perbaiki lalu selesai.\n\n{galat}"
                continue
            sidik_draf = ((kode / "Video.tsx").read_bytes(), rencana.read_bytes())
            if ditinjau:
                break
            ditinjau, permintaan = True, prompt("buat_klip.md", 1)
        if galat:
            raise KlipGagal(f"setelah {MAKS_PERBAIKAN} percobaan masih gagal: {galat[:600]}")

        log("Merender …")
        keluar.parent.mkdir(parents=True, exist_ok=True)
        mentah = keluar.with_name("mentah.mp4")
        entry = f"src/klip/{task_id}/entry.tsx"
        if e := _npx(remotion, "remotion", "render", entry, task_id, str(mentah), "--codec=h264", "--crf=18", "--log=error"):
            raise KlipGagal(f"render gagal: {e}")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mentah), "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                        "-c:a", "aac", "-ar", "48000", "-b:a", "192k", str(keluar)], check=True, capture_output=True)
        mentah.unlink()
        sampul.dari_video(keluar, keluar.with_name("sampul.jpg"))
        log(f"Selesai: {keluar}")
        return keluar
    finally:
        for k, v in lama.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        if (pakai := catat / "claude_pakai.jsonl").exists() and baru:
            shutil.move(str(pakai), str(kerja / "claude_pakai.jsonl"))
        if baru and catat.exists() and not any(catat.iterdir()):
            catat.rmdir()


def _buat_draf(remotion: Path, kerja: Path, kode: Path, task_id: str, kunci: dict, kata: list[dict], log) -> str:
    """Reframe → data.ts → cek kode → cek tipe → render draf + lembar frame. "" bila lolos, pesan galat bila tidak."""
    from racik import klip

    rencana = kerja / "rencana.json"
    try:
        bidikan = json.loads(rencana.read_text(encoding="utf-8"))["bidikan"]
    except (OSError, ValueError, KeyError, TypeError):
        return "rencana.json tidak terbaca atau tanpa `bidikan`."
    # kunci milik program ditulis ulang: model tidak boleh mengarahkan FFmpeg ke berkas lain
    rencana.write_text(json.dumps({**kunci, "bidikan": bidikan}, ensure_ascii=False, indent=1), encoding="utf-8")
    video_tsx = kode / "Video.tsx"
    if not video_tsx.exists():
        return f"Video.tsx belum ditulis di racik/remotion/src/klip/{task_id}/."
    if g := periksa_kode(video_tsx.read_text(encoding="utf-8")):
        return "\n".join(g)
    try:
        dasar = klip.reframe(rencana, kerja, log)
    except (klip.KlipGagal, KeyError, TypeError, ValueError) as e:
        return f"reframe gagal, periksa `bidikan`: {e}"
    publik = remotion / "public" / task_id
    publik.mkdir(parents=True, exist_ok=True)
    shutil.copy2(dasar, publik / "dasar.mp4")
    data = data_klip(task_id, json.loads((kerja / "potongan.json").read_text(encoding="utf-8")), kata)
    _tulis_kode(kode, data)
    tipe = _npx(remotion, "tsc", "--noEmit")
    if salah := [b for b in tipe.splitlines() if f"klip/{task_id}/" in b.replace("\\", "/")]:
        return "cek tipe gagal:\n" + "\n".join(salah[:20])
    draf = kerja / "draf.mp4"
    if e := _npx(remotion, "remotion", "render", f"src/klip/{task_id}/entry.tsx", task_id, str(draf), "--scale=0.35", "--log=error"):
        return f"render draf gagal:\n{e}"
    _lembar_draf(draf, kerja / "lembar_draf.jpg", data["durasi"])
    return ""
