"""`/tanya` dan obrolan bebas dari bot (keputusan operator 8 Des 2026): Claude mengobrol soal papan, naskah, hasil QA, dan ide.

Claude Code tanpa layar, kuota Pro, TANPA alat apa pun (perintah yang sama dengan penilai cerita): ia hanya membaca teks yang
disusun program ini dan membalas teks. Tidak mengubah papan atau berkas. Pesan terakhir datang dari ingatan bot
(dalang/ingatan.py) supaya bisa disambung. Jangan memberinya alat. `DALANG_NGOBROL=0` mematikan obrolan bebas.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from dalang import antrean, ingatan, keputusan, kuota, progres, revisi
from dalang.board import Board
from dalang.penilai_claude import perintah as perintah_tanpa_alat
from dalang.pesan import ke_teks

ROOT = Path(__file__).resolve().parent.parent
BATAS_DETIK = 150
MAKS_TANYA = 600
MAKS_JAWAB = 1800
MAKS_BERKAS = 3500
MAKS_ID = 3
MAKS_BARIS = 40
ID_RE = re.compile(r"\bT\d{2}-\d{2}\b", re.I)


class TidakTerjawab(Exception):
    """Pesannya untuk admin."""


def _isi(p: Path, maks: int = MAKS_BERKAS) -> str:
    try:
        return p.read_text(encoding="utf-8").strip()[:maks]
    except (OSError, UnicodeDecodeError):
        return ""


def bahan(pertanyaan: str, root: Path = ROOT) -> str:
    """Data yang boleh dilihat Claude. Hanya berkas yang disebut di sini; tidak ada .env atau berkas pilihan penanya."""
    tugas = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").list()
    bagian = ["## Papan tugas\n" + ("\n".join(
        f"{t.id} | {t.minggu} | {t.pilar.value} | {t.format.value} | {t.status.value} | {t.tanggal_tayang} {t.jam_tayang} | "
        f"{t.judul_kerja}" + (f" | catatan: {t.catatan[:200]}" if t.catatan else "") for t in tugas[-MAKS_BARIS:]) or "(kosong)")]
    ada = {t.id for t in tugas}
    disebut = [i for i in dict.fromkeys(m.upper() for m in ID_RE.findall(pertanyaan)) if i in ada][:MAKS_ID]
    for task_id in disebut:
        folder = root / "data" / "tasks" / task_id
        for nama, judul in (("kreatif.json", "naskah"), ("caption.json", "caption hasil"), ("qa.json", "hasil pemeriksaan Yudistira")):
            if isi := _isi(folder / nama):
                bagian.append(f"## {task_id}: {judul}\n{isi}")
        for kerja, job in (("naskah", antrean.keadaan(f"naskah-{task_id}", root)), ("video/gambar", revisi.keadaan(task_id, root))):
            if job:
                diminta = f"; permintaan admin: {str(job['catatan'])[:300]}" if job.get("catatan") else ""
                bagian.append(f"## {task_id}: pekerjaan {kerja}\nstatus: {job.get('status')}{diminta}; "
                              f"{str(job.get('pesan') or '')[:600]}")
    if jalan := progres.terkait(root, None):
        bagian.append("## Pekerjaan sedang jalan atau baru selesai\n" + "\n".join(ke_teks(progres.sebagai_pesan(j)) for j in jalan))
    if gagal := [teks for _, teks in keputusan.kegagalan(root)][-5:]:
        bagian.append("## Pekerjaan yang gagal\n" + "\n".join(t[:400] for t in gagal))
    if isi := _isi(root / "data" / "insights" / "ringkasan.md", 4000):
        bagian.append(f"## Insights semua platform\n{isi}")
    if isi := _isi(root / "config" / "akun.yaml", 6000):
        bagian.append(f"## Data brand\n{isi}")
    return "\n\n".join(bagian)


def aktif() -> bool:
    return (os.getenv("DALANG_NGOBROL") or "1").strip() != "0"


def _prompt(pertanyaan: str, root: Path, riwayat: list) -> str:
    aturan = re.sub(r"\A---\n.*?\n---\n", "", (root / "prompts" / "tanya.md").read_text(encoding="utf-8"), flags=re.S).strip()
    sebelum = "".join(f"{'Admin' if s == 'admin' else 'Dalang'}: {t}\n" for s, t in riwayat)
    # ID yang dibahas tadi ikut dimuat datanya, supaya "terus hook-nya?" masih bisa dijawab
    data = bahan(" ".join([pertanyaan, *(t for _, t in reversed(riwayat))]), root)
    return (f"{aturan}\n\n# DATA\n{data}\n\n" + (f"# PERCAKAPAN SEBELUMNYA\n{sebelum}\n" if sebelum else "")
            + f"# PESAN ADMIN\n{pertanyaan}")


def ngobrol(pertanyaan: str, root: Path, state: dict, kini: float) -> str:
    """`jawab` yang menyambung percakapan; pesannya sendiri dicatat pemanggil (perintah.jalankan)."""
    return jawab(pertanyaan, root, riwayat=ingatan.riwayat(state, kini))


def _habis(pulih: float | None) -> str:
    jam = f" sekitar {datetime.fromtimestamp(pulih):%H.%M}" if pulih else " nanti"
    return f"Kuota Claude sedang habis; tanyakan lagi{jam}. Perintah lain (status, naskah) tetap jalan."


def jawab(pertanyaan: str, root: Path = ROOT, jalankan=subprocess.run, riwayat: list | None = None) -> str:
    pertanyaan = (pertanyaan or "").strip()[:MAKS_TANYA]
    if pulih := kuota.jeda(root):
        raise TidakTerjawab(_habis(pulih))
    exe = shutil.which("claude")
    if not exe:
        raise TidakTerjawab("Claude Code tidak ditemukan di komputer ini.")
    try:
        r = jalankan(perintah_tanpa_alat(exe, os.getenv("TANYA_MODEL") or "sonnet"), cwd=root, input=_prompt(pertanyaan, root, riwayat or []),
                     capture_output=True, text=True, encoding="utf-8", errors="replace",
                     env=revisi.lingkungan_claude(dict(os.environ)), timeout=BATAS_DETIK,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        raise TidakTerjawab("Claude terlalu lama menjawab; coba lagi dengan pertanyaan yang lebih sempit.") from None
    except OSError as e:
        raise TidakTerjawab(f"Gagal bertanya ke Claude ({type(e).__name__}).") from None
    try:
        d = json.loads(r.stdout)
        isi, galat = str(d.get("result") or "").strip(), bool(d.get("is_error")) or r.returncode != 0
    except (ValueError, AttributeError):
        isi, galat = f"{r.stdout}\n{r.stderr}".strip(), True
    if galat or not isi:
        if habis := kuota.deteksi(isi):
            raise TidakTerjawab(_habis(habis.pulih))
        raise TidakTerjawab("Claude gagal menjawab; coba lagi sebentar.")           # isi galat tidak diteruskan ke chat
    isi = isi.replace("**", "")                                     # Telegram mengirim teks polos
    return isi if len(isi) <= MAKS_JAWAB else isi[:MAKS_JAWAB].rstrip() + " …"
