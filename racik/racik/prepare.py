"""`racik prepare <ID>`: footage → klip kerja Remotion + data.json + lembar kontak (alur montase).

Port ringkas dari autoreels/footage_remotion.py. Python hanya menyiapkan bahan; Claude Code (skill racik-footage,
perintah /edit) melihat lembar kontak lalu menulis racik/remotion/src/videos/<ID>/Video.tsx.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from racik import paths

ID_RE = re.compile(r"^T\d{2}-\d{2}$")
MAX_ADEGAN = 100      # batas adegan layak yang dibaca Claude (≈ 9 lembar kontak)
CLIP_MAX_H = 1920


def check_id(task_id: str) -> str:
    if not ID_RE.match(task_id):
        raise ValueError(f"ID tugas '{task_id}' tidak valid (contoh: T48-03).")
    return task_id


def find_takes(task_id: str, input_dir: Path) -> list[str]:
    """Nama file `<ID>_take<n>.<ext>` di input_dir."""
    VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".m4v", ".webm"}
    names = sorted(f.name for f in input_dir.iterdir()
                   if f.suffix.lower() in VIDEO_EXTS and re.match(rf"^{re.escape(task_id)}_take\d+\.", f.name, re.I))
    if not names:
        raise FileNotFoundError(f"Tidak ada {task_id}_take<n>.mp4 di {input_dir}. Footage harus bernama "
                                "<ID>_take<n>.<ext> (prototipe: `dalang simulasi-rekam`, atau pakai --input/--klip).")
    return names


def _normalize(src: Path, dst: Path, log=print) -> None:
    """Klip kerja yang pasti terbaca Chrome/Remotion: H.264, 30 fps, tanpa audio, keyframe rapat."""
    from autoreels.media import run_ffmpeg

    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".tmp.mp4")
    log(f"  klip kerja: {src.name}")
    run_ffmpeg(["-i", str(src), "-an", "-vf", f"fps=30,scale=-2:'min(ih,{CLIP_MAX_H})'", "-c:v", "libx264",
                "-preset", "veryfast", "-crf", "20", "-g", "15", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                str(tmp)])
    tmp.replace(dst)


def _best_moment(scene) -> float | None:
    curve = scene.moment_curve
    return round(max(curve, key=lambda p: p[1])[0], 2) if curve else None


FONT_TAK_IKUT = ("ClashDisplay", "Satoshi")
FONT_CADANGAN = "Plus_Jakarta_Sans/static/PlusJakartaSans-Bold.ttf"


def _copy_fonts() -> None:
    """Font semua gaya kit → public/_brand/fonts/<path>. ClashDisplay dan Satoshi tidak boleh dibagikan, jadi di komputer baru belum ada:
    tempatnya diisi Plus Jakarta Sans dan dikatakan. Font lain yang hilang = gagal jelas."""
    gaya = json.loads(paths.KIT_GAYA.read_text(encoding="utf-8"))
    for g in gaya.values():
        for rel in g["font"].values():
            src, dst = paths.asset("fonts", rel), paths.PUBLIC / "_brand" / "fonts" / rel
            if not src.is_file() and Path(rel).parts[0] in FONT_TAK_IKUT:
                print(f"Font {rel} belum dipasang; memakai {FONT_CADANGAN} (lihat README).", flush=True)
                src = paths.asset("fonts", FONT_CADANGAN)
            if not src.is_file():
                raise FileNotFoundError(f"Font gaya tidak ada: {src}")
            if not dst.exists() or dst.stat().st_size != src.stat().st_size:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(src, dst)


def _brand(pillar: str) -> dict:
    paths.apply_autoreels_paths()          # tanpa ini yang terbaca akun.yaml proyek lama (proyek lama)
    from autoreels.config import load_brand

    b = load_brand()
    bdir = paths.PUBLIC / "_brand"
    bdir.mkdir(parents=True, exist_ok=True)
    out_fonts = {}
    for key in ("heading", "body"):
        rel = b.get("fonts", {}).get(key, "")
        src = paths.asset("fonts", rel) if rel else None
        if src and src.is_file():
            shutil.copy(src, bdir / src.name)
            out_fonts[key] = f"_brand/{src.name}"
    logo_cfg = b.get("logo", {})
    rel = (logo_cfg.get("per_pillar") or {}).get(pillar) or logo_cfg.get("file", "")
    logo_src = paths.asset(*Path(rel).parts[1:]) if rel.startswith("assets/") else paths.RACIK / rel
    logo = None
    if rel and logo_src.is_file():
        shutil.copy(logo_src, bdir / logo_src.name)
        logo = f"_brand/{logo_src.name}"
    ig = b.get("instagram", {})
    return {
        "nama": b.get("company_name"), "nama_pendek": b.get("short_name"), "warna": b.get("colors", {}),
        "instagram": ig.get("main"),
        "font": out_fonts, "logo": logo,
        "cta_default": b.get("default_cta", {}).get(pillar),
    }


def prepare(*, task_id: str, input_dir: Path, clips: list[str] | None, pillar: str, brief: str, style_name: str,
            duration: float, hook_text: str | None = None, cta_text: str | None = None, no_music: bool = False,
            log=print) -> Path:
    """Siapkan semua bahan; mengembalikan path data.json. Analisis di-cache per hash file."""
    check_id(task_id)
    paths.apply_autoreels_paths()
    from autoreels import manual
    from autoreels.analyze import analyze_clips
    from autoreels.analyze.audio import prepare_music
    from autoreels.config import load_style
    from autoreels.ingest import ingest
    from autoreels.media import run_ffmpeg

    style = load_style(style_name)
    wdir = paths.WORK / task_id
    wdir.mkdir(parents=True, exist_ok=True)
    clips = clips or find_takes(task_id, input_dir)

    log(f"[1/4] Ingest {len(clips)} klip …")
    sources = ingest(input_dir, log=log, only=clips)
    log("[2/4] Analisis adegan, kualitas, crop …")
    analysis = analyze_clips(sources, log=log)
    n_layak = len(analysis.usable_scenes())
    if not n_layak:
        raise RuntimeError("Semua adegan tidak layak pakai (blur/gelap/goyang). Periksa footage.")
    if n_layak > MAX_ADEGAN:
        raise RuntimeError(f"{n_layak} adegan layak terlalu banyak untuk Claude (maks {MAX_ADEGAN}). Pilih lebih sedikit klip.")

    log("[3/4] Musik …")
    if not no_music:
        analysis.music = prepare_music(style.get("music_mood_default", "upbeat"), task_id, duration, log=log)
    (wdir / "analysis.json").write_text(analysis.model_dump_json(indent=1), encoding="utf-8")

    log("[4/4] Klip kerja + data.json + lembar kontak …")
    vdir = paths.PUBLIC / task_id
    (vdir / "klip").mkdir(parents=True, exist_ok=True)
    klip = []
    for c in analysis.clips:
        stem = Path(c.name).stem.lower().replace(" ", "_")
        _normalize(Path(c.path), vdir / "klip" / f"{stem}.mp4", log=log)
        klip.append({"nama": c.name, "file": f"{task_id}/klip/{stem}.mp4", "durasi": round(c.duration, 3),
                     "lebar": c.width, "tinggi": c.height, "fps": round(c.fps, 2)})
    file_of = {k["nama"]: k["file"] for k in klip}
    adegan = [{
        "id": s.scene_id, "file": file_of[s.source_file], "sumber": s.source_file,
        "mulai": round(s.start, 2), "selesai": round(s.end, 2), "durasi": round(s.duration, 2),
        "layak": s.usable, "alasan": s.reasons, "tajam": round(s.sharpness, 1), "terang": round(s.brightness, 1),
        "goyang": round(s.shake, 2), "gerak": round(s.motion, 2),
        "crop": [[round(t, 2), round(x, 3)] for t, x in s.crop_path]
                or [[round(s.start, 2), round(s.crop_cx_start, 3)], [round(s.end, 2), round(s.crop_cx_end, 3)]],
        "momen_terbaik": _best_moment(s),
    } for s in analysis.scenes]

    audio = {"narasi": None, "musik": None, "musik_db": -14.0, "sfx": None, "sfx_db": -10.0}
    beats, tempo = [], 0.0
    if analysis.music and not no_music:
        m = analysis.music
        run_ffmpeg(["-ss", f"{m.start_offset:.3f}", "-t", f"{duration + 2:.2f}", "-i", m.path, "-ar", "48000",
                    "-ac", "2", str(vdir / "musik.wav")])
        audio["musik"] = f"{task_id}/musik.wav"
        beats, tempo = [round(b, 3) for b in m.beats if b <= duration + 1], round(m.tempo, 1)

    _copy_fonts()
    data = {
        "nama": task_id, "pilar": pillar, "brief": brief, "fps": paths.FPS, "lebar": 1080, "tinggi": 1920,
        "durasi": round(float(duration), 3), "durasi_narasi": 0, "audio": audio, "kata": [], "frasa": [],
        "alur": "montase", "brand": _brand(pillar), "gaya": "kiceup-flat", "dimensi": "2d", "mode": "footage",
        "style_preset": style_name, "preset": style, "hook_text": hook_text, "cta_text": cta_text,
        "tanpa_musik": no_music, "klip": klip, "adegan": adegan, "beats": beats, "tempo": tempo,
    }
    out = vdir / "data.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    for old in wdir.glob("lembar_kontak_*.jpg"):
        old.unlink()
    (wdir / manual.MANUAL_DIRNAME).mkdir(parents=True, exist_ok=True)  # cv2.imwrite gagal diam-diam bila folder tak ada
    manual.contact_sheets(task_id, analysis)  # → work/<ID>/sutradara/lembar_NN.jpg
    sheets = sorted((wdir / manual.MANUAL_DIRNAME).glob("lembar_*.jpg"))
    if not sheets:
        raise RuntimeError("Lembar kontak gagal dibuat (tidak ada frame yang terbaca).")
    for sheet in sheets:
        shutil.copy(sheet, wdir / f"lembar_kontak_{sheet.stem.split('_')[-1]}.jpg")
    rows = [f"{a['id']:<14} {a['sumber']:<22} {a['mulai']:7.2f}-{a['selesai']:7.2f} ({a['durasi']:4.1f}s) "
            f"{'layak' if a['layak'] else 'TIDAK LAYAK: ' + ', '.join(a['alasan'])} momen={a['momen_terbaik']}"
            for a in adegan]
    (wdir / "adegan.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    log(f"  data: {out} · {len(klip)} klip · {n_layak}/{len(adegan)} adegan layak · target {duration:.0f} dtk")
    return out
