"""Daftar langkah berikutnya untuk operator, dihitung dari keadaan nyata (brief, rencana, papan tugas, footage).

Tiap langkah: {no, judul, pelaku: "agen"|"anda"|"belum_dibuat", status: "selesai"|"sekarang"|"menunggu", perintah, detail,
arahan}. `arahan` = bahasa admin (teks utama); `perintah` hanya tampil di "Detail teknis".
Tepat satu langkah berstatus "sekarang" (yang pertama belum selesai dan sudah bisa dikerjakan).
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from dalang import brief as brief_mod
from dalang import plan as plan_mod
from dalang.board import Board
from dalang.schemas import Status

ROOT = Path(__file__).resolve().parent.parent.parent
BELUM = "belum_dibuat"


FORMAT_VIDEO = {"reels_broll", "story", "reels_bicara", "before_after"}


def _alur(root: Path, task_id: str) -> str:
    f = root / "racik" / "remotion" / "public" / task_id / "data.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")).get("alur", "") if f.exists() else ""
    except (ValueError, OSError):
        return ""


def minggu_default(board: Board) -> str:
    """Minggu terbaru di papan; kosong → minggu ISO depan."""
    ws = sorted({t.minggu for t in board.list()})
    if ws:
        return ws[-1]
    y, w, _ = (date.today() + timedelta(days=7)).isocalendar()
    return f"{y}-W{w:02d}"


def hitung(root: Path = ROOT, minggu: str | None = None, board: Board | None = None) -> dict:
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    minggu = minggu or minggu_default(board)
    tasks = board.list(minggu=minggu)
    aktif = [t for t in tasks if t.status != Status.dibatalkan]

    brief_ok = False
    bp = brief_mod.archive_path(minggu, root)
    if bp.exists():
        try:
            brief_mod.parse(bp, root)
            brief_ok = True
        except brief_mod.BriefError:
            brief_ok = False
    plan_obj, plan_ok = None, False
    pf = plan_mod.plan_path(minggu, root)
    if pf.exists():
        try:
            plan_obj = plan_mod.load(pf)
            errors, _ = plan_mod.check(plan_obj, root)
            plan_ok = not errors
        except plan_mod.PlanError:
            plan_ok = False

    menunggu_setuju = [t for t in aktif if t.status == Status.direncanakan]
    disetujui = [t for t in aktif if t.status.value not in (Status.direncanakan.value, Status.revisi_rencana.value)]
    kurang = plan_mod.footage_kurang(plan_obj, root) if plan_obj else []
    sudah_kreatif = sum((root / "data" / "tasks" / t.id / "kreatif.json").exists() for t in disetujui)
    qa_lolos = []
    for t in disetujui:
        qf = root / "data" / "tasks" / t.id / "qa.json"
        if qf.exists():
            try:
                qa_lolos.append(bool(json.loads(qf.read_text(encoding="utf-8")).get("lolos")))
            except (ValueError, OSError):
                qa_lolos.append(False)
    sudah_qa, tak_lolos = sum(qa_lolos), sum(not x for x in qa_lolos)
    video = [t for t in aktif if t.format.value in FORMAT_VIDEO]
    dirender = [t for t in video if (root / "racik" / "output" / t.id / "reel.mp4").is_file()]
    # keputusan operator (config/produksi.yaml) berlaku walau minggu ini belum punya video animasi; jejak per video melengkapinya
    mode_animasi = plan_mod.mode_video(root) == "animasi" or any(_alur(root, t.id) == "animasi" for t in aktif)
    siap_tinjau = [t for t in aktif if t.status == Status.siap_disetujui]
    sudah_putus = [t for t in aktif if t.status in (Status.terjadwal, Status.tayang, Status.dievaluasi)]

    # Papan tugas adalah sumber kebenaran: bila sudah ada tugas aktif, langkah 1–2 pasti sudah terjadi.
    steps = [
        dict(judul=f"Riset tren minggu {minggu} (Anoman)", pelaku="agen", selesai=brief_ok or bool(aktif), perintah=f"/riset {minggu}",
             detail="Anoman menulis ringkasan tren minggu ini", arahan="Tekan Susun jadwal di Panggung, atau minta lewat bot."),
        dict(judul="Susun rencana 7 hari (Kresna)", pelaku="agen", selesai=plan_ok or bool(aktif), perintah=f"/perencana {minggu}",
             detail="Kresna menyusun jadwal dari hasil riset", arahan="Kresna menyusunnya sesudah riset selesai."),
        dict(judul="Masukkan rencana ke papan tugas", pelaku="agen", selesai=bool(aktif), perintah=f"dalang plan-ke-papan {minggu}",
             detail=f"{len(aktif)} konten di papan" if aktif else "Papan belum berisi minggu ini",
             arahan="Dalang memasukkan rencana ke papan tugas."),
        dict(judul="Setujui rencana minggu ini", pelaku="anda", selesai=bool(aktif) and not menunggu_setuju,
             perintah="python main.py  (tombol di Panggung, Telegram, atau Discord)",
             detail=f"{len(menunggu_setuju)} konten menunggu Setuju/Revisi" if menunggu_setuju else "Semua konten sudah diputuskan",
             arahan="Setujui, minta revisi, atau batalkan tiap konten di Panggung atau lewat bot."),
        dict(judul="Footage stok (opsional)", pelaku="anda", selesai=mode_animasi or (bool(disetujui) and not kurang),
             perintah="isi footage/stock/ lalu dalang footage-tambah",
             detail=("Video dibuat sebagai animasi: footage tidak diperlukan" if mode_animasi else
                     ("; ".join(f"item {k['item']} ({k['judul'][:40]}): tag '{k['tag']}' {k['ada']}/{k['perlu']} klip" for k in kurang)
                      or "Footage cukup untuk semua video") + (". Daftar yang dicari ada di rencana" if kurang else "")),
             arahan="Siapkan klip di folder footage bila ingin video dari rekaman asli."),
        dict(judul="Naskah, caption & hashtag (Cepot)", pelaku="agen", selesai=bool(disetujui) and sudah_kreatif == len(disetujui),
             perintah=f"dalang kreatif --semua {minggu}", detail=f"{sudah_kreatif}/{len(disetujui)} konten sudah punya naskah",
             arahan="Cepot menulisnya sesudah rencana disetujui."),
        dict(judul="Video dan gambar (Nakula)", pelaku="agen", selesai=bool(video) and len(dirender) == len(video),
             perintah="/edit <ID>", detail=f"{len(dirender)}/{len(video)} video sudah jadi"
             + (f"; {len(aktif) - len(video)} konten gambar" if len(aktif) > len(video) else ""),
             arahan="Buka kontennya lalu tekan Buat video atau Buat gambar."),
        dict(judul="Pemeriksaan (Yudistira)", pelaku="agen", selesai=bool(disetujui) and sudah_qa == len(disetujui),
             perintah=f"dalang qa --semua {minggu}", detail=f"{sudah_qa}/{len(disetujui)} konten lolos pemeriksaan" + (f"; {tak_lolos} ditolak" if tak_lolos else ""),
             arahan="Yudistira memeriksa sesudah hasilnya jadi."),
        dict(judul="Tonton dan putuskan hasilnya", pelaku="anda", selesai=bool(sudah_putus) and not siap_tinjau,
             perintah="dalang ubah <ID> Terjadwal   (atau: dalang ubah <ID> \"Revisi edit\" --catatan \"...\")",
             detail=(f"{len(siap_tinjau)} konten menunggu keputusan Anda: " + ", ".join(t.id for t in siap_tinjau)) if siap_tinjau
             else ("Belum ada hasil yang siap ditinjau" if not sudah_putus else f"{len(sudah_putus)} sudah diputuskan"),
             arahan="Buka kontennya, tonton, lalu pilih Setujui atau Revisi."),
        dict(judul="Unggah ke akun tes (Gatotkaca)", pelaku=BELUM, selesai=False, perintah="dalang publish <ID>",
             detail="Publikasi belum dibuat"),
        dict(judul="Insights H+1/H+7 (Sadewa)", pelaku=BELUM, selesai=False, perintah="dalang insights", detail="Menyusul"),
    ]
    sekarang_set = False
    out = []
    for i, s in enumerate(steps, 1):
        if s["selesai"]:
            status = "selesai"
        elif s["pelaku"] == BELUM:
            status = "menunggu"
        elif not sekarang_set:
            status, sekarang_set = "sekarang", True
        else:
            status = "menunggu"
        out.append({"no": i, "judul": s["judul"], "pelaku": s["pelaku"], "status": status, "perintah": s["perintah"], "detail": s["detail"],
                    "arahan": s.get("arahan", "")})
    return {"minggu": minggu, "langkah": out}
