"""Penyambung Dalang ↔ Racik (langkah 8–10, mode prototipe).

Tanpa tim lapangan: klip dipilih dari footage/INDEX.csv, disalin ke inbox/ sebagai `<ID>_take<n>.<ext>` (konvensi
produksi), lalu `racik prepare` dijalankan. Status papan: Disetujui → Siap diedit → Dianalisis (siapkan),
Dirender (selesai). Penulisan Video.tsx tetap dilakukan Claude lewat /edit.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from dalang import dialog, events, footage, footage_pakai, identitas
from dalang.board import Board
from dalang.schemas import FORMAT_VIDEO_ANIMASI, KreatifOutput, Status

ROOT = Path(__file__).resolve().parent.parent
FORMAT_DIDUKUNG = {"reels_broll", "story"}          # Racik baru bisa montase video
GAYA = {"skit": "skit_receh", "fakta": "fakta_ramai", "lore": "lore_misteri", "selingan": "selingan_jelas"}
MAKS_KLIP = 6                                       # batas adegan layak yang terbaca Claude (lihat racik.prepare)


class EditGagal(Exception):
    pass


def pilih_klip(pilar: str, format: str, durasi: float, klips: list[footage.Klip]) -> list[footage.Klip]:
    """Klip bertag pilar; 9:16 lebih dulu, lalu yang lebih panjang; berhenti saat total durasi ≥ 1,5× target atau MAKS_KLIP."""
    if format not in FORMAT_DIDUKUNG:
        raise EditGagal(f"format {format} belum didukung Racik (baru: {', '.join(sorted(FORMAT_DIDUKUNG))}).")
    cocok = [k for k in klips if pilar in k.tag]
    cocok.sort(key=lambda k: (k.orientasi != "9:16", -k.durasi_detik))
    if not cocok:
        raise EditGagal(f"tidak ada klip bertag '{pilar}' di footage/INDEX.csv; operator perlu menambah footage "
                        "(lihat daftar_footage_dicari di kreatif.json).")
    dipilih, total = [], 0.0
    for k in cocok:
        if len(dipilih) >= MAKS_KLIP or total >= durasi * 1.5:
            break
        dipilih.append(k)
        total += k.durasi_detik
    if total < durasi * 0.8:
        raise EditGagal(f"footage '{pilar}' hanya {total:.0f} dtk untuk target {durasi:.0f} dtk; tambah klip.")
    return dipilih


def siapkan(task_id: str, *, root: Path = ROOT, board: Board | None = None, jalankan_racik: bool = True,
            log=print, sumber: str = "folder") -> list[str]:
    """Pilih & salin klip ke inbox/, jalankan `racik prepare`, majukan status sampai Dianalisis. Mengembalikan nama file inbox.
    `sumber`: "folder" (footage/INDEX.csv, klip yang belum dipakai konten lain) atau "unggah" (footage/masuk/<ID>/).
    Klip terpilih dicatat sebagai terpakai (dalang/footage_pakai.py) supaya tidak dipakai konten lain."""
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    t = board.get(task_id)
    # Dianalisis = percobaan sebelumnya gagal sesudah klip disiapkan; boleh diulang
    if t.status not in (Status.disetujui, Status.siap_diedit, Status.dianalisis, Status.revisi_edit):
        raise EditGagal(f"{task_id}: status {t.status.value}; harus Disetujui/Siap diedit/Dianalisis/Revisi edit.")
    kp = root / "data" / "tasks" / task_id / "kreatif.json"
    if not kp.exists():
        raise EditGagal(f"{task_id}: kreatif.json belum ada; jalankan `dalang kreatif {task_id}` dulu.")
    out = KreatifOutput.model_validate_json(kp.read_text(encoding="utf-8"))
    durasi = round(sum(b.durasi_detik for b in out.struktur), 1)
    if t.format.value not in FORMAT_DIDUKUNG:
        raise EditGagal(f"format {t.format.value} belum didukung Racik (baru: {', '.join(sorted(FORMAT_DIDUKUNG))}).")
    try:
        naskah = " ".join([t.judul_kerja, out.hook] + [f"{b.teks_layar} {b.visual}" for b in out.struktur])    # dipakai mencocokkan klip
        klips = footage_pakai.pilih(task_id, t.pilar.value, durasi, sumber, root, naskah)
    except footage_pakai.FootageGagal as e:
        raise EditGagal(f"{task_id}: {e}") from None

    inbox = root / "inbox"
    inbox.mkdir(exist_ok=True)
    for lama in inbox.glob(f"{task_id}_take*"):
        lama.unlink()
    nama = []
    for n, k in enumerate(klips, 1):
        src = root / "footage" / k.file
        dst = inbox / f"{task_id}_take{n}{src.suffix.lower()}"
        shutil.copy2(src, dst)
        nama.append(dst.name)
        log(f"  {dst.name} <- {k.file} ({k.orientasi}, {k.durasi_detik:.0f}s)")

    if t.status == Status.disetujui:
        board.set_status(task_id, Status.siap_diedit, note=f"prototipe: {len(nama)} klip stok disalin ke inbox", actor="operator",
                         file_mentah=";".join(f"inbox/{x}" for x in nama))
    if jalankan_racik:
        # --tanpa-musik: musik library bersama belum tercatat di LICENSES.csv; musik digubah dari partitur Claude (racik musik)
        cmd = [sys.executable, "-m", "racik.cli", "prepare", task_id, "--pilar", t.pilar.value, "--style", GAYA[t.pilar.value],
               "--durasi", str(durasi), "--hook", out.hook, "--brief", t.judul_kerja, "--tanpa-musik"]
        r = subprocess.run(cmd, cwd=root, text=True, capture_output=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise EditGagal(f"racik prepare gagal:\n{(r.stderr or r.stdout)[-1500:]}")
        log(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "racik prepare selesai")
        t = board.get(task_id)
        if t.status == Status.siap_diedit:
            board.set_status(task_id, Status.dianalisis, note="racik prepare selesai", actor="Racik")
        elif t.status == Status.revisi_edit:
            board.set_status(task_id, Status.dianalisis, note="siapkan ulang", actor="Racik")
    return nama


FORMAT_ANIMASI = {f.value for f in FORMAT_VIDEO_ANIMASI}


def _baris_ucapan(teks: str) -> str:
    """Teks layar berdialog → satu baris per ucapan. Judul berhuruf besar ("EUIS CAPE") hanya tulisan di layar, jadi tidak dibacakan;
    kutipan yang terpotong ganti baris disambung lagi."""
    hasil: list[str] = []
    for b in (" ".join(x.split()) for x in teks.splitlines()):
        if hasil and sum(hasil[-1].count(k) for k in '"“”') % 2:
            hasil[-1] += " " + b
        elif b and not (b.isupper() and not dialog.ada_dialog(b)):
            hasil.append(b if b.rstrip("\"”' ")[-1:] in tuple(".?!") or b.count('"') % 2 or b.count("“") > b.count("”") else b + ".")
    return "\n".join(hasil)


def draf_narasi(out: KreatifOutput) -> str:
    """Draf narasi dari keluaran Kreatif (dipakai bila narasi.txt belum ada; Claude/operator merapikannya di /edit)."""
    if out.naskah_bicara:
        return out.naskah_bicara.strip()
    bagian = sorted(out.struktur, key=lambda b: b.urutan)
    if any(dialog.ada_dialog(b.teks_layar) for b in bagian):          # dialog: pembuka dan penutup diucapkan tokohnya, bukan narator
        kal = [_baris_ucapan(b.teks_layar) for b in bagian]
        if not dialog.ada_dialog(bagian[0].teks_layar) and bagian[0].peran == "hook":
            kal[0] = out.hook.strip()
        if bagian[-1].peran != "cta" or not dialog.ada_dialog(bagian[-1].teks_layar):
            kal.append(out.cta.strip())
        return dialog.rapikan("\n".join(k for k in kal if k))
    kal = [out.hook.rstrip("?!. ") + ("?" if out.hook.strip().endswith("?") else ".")]
    for b in bagian:
        t = b.teks_layar.strip()
        if t and t.lower() not in {k.lower().rstrip("?!. ") for k in kal} and b.peran != "hook":
            kal.append(t if t.rstrip("\"”' ")[-1:] in tuple(".?!") else t + ".")
    kal.append(out.cta.strip() if out.cta.strip()[-1:] in ".?!" else out.cta.strip() + ".")
    return " ".join(kal)


def daftar_gaya(root: Path = ROOT) -> dict[str, dict]:
    """Gaya animasi di racik/remotion/src/kit/gaya.json (nama → definisi), urut seperti di berkas."""
    try:
        return json.loads((root / "racik" / "remotion" / "src" / "kit" / "gaya.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# Sebutan sehari-hari → nama gaya di kit/gaya.json (dipakai perintah chat dan eval router).
ALIAS_GAYA = {"stiker": "kiceup-flat", "flat": "kiceup-flat", "bawaan": "kiceup-flat", "garis": "garis-tipis", "lineart": "garis-tipis",
              "line-art": "garis-tipis", "kertas": "kertas", "stopmotion": "kertas", "stop-motion": "kertas", "kraft": "kertas",
              "neon": "neon-malam", "malam": "neon-malam", "tipografi": "tipografi-tebal", "tebal": "tipografi-tebal",
              "pastel": "pastel-ceria", "ceria": "pastel-ceria", "grainy": "grainy-gradient", "gradient": "grainy-gradient",
              "gradasi": "grainy-gradient"}


def kenali_gaya(teks: str, root: Path = ROOT) -> str | None:
    """Gaya yang disebut dalam teks bebas ("gaya kertas", "neon-malam", "pakai pastel"); None bila tidak ada. Nama persis di gaya.json
    menang atas sebutan sehari-hari; sebutan umum seperti "garis" atau "malam" hanya dikenali sesudah kata "gaya"."""
    s = (teks or "").lower()
    daftar = daftar_gaya(root)
    for nama in sorted(daftar, key=len, reverse=True):
        if "-" in nama and re.search(rf"(?<![\w-]){re.escape(nama)}(?![\w-])", s):      # id bergaris (neon-malam) tak mungkin kata biasa
            return nama
    m = re.search(r"\bgaya\s+(?:visual\s+)?([a-z\-]+(?:\s+[a-z\-]+)?)", s)
    if m:
        for kata in (m.group(1).replace(" ", "-"), *m.group(1).split()):
            if (nama := ALIAS_GAYA.get(kata) or (kata if kata in daftar else None)) and nama in daftar:
                return nama
    return None


def _gaya_tugas(task_id: str, root: Path) -> str:
    """Gaya yang sudah dipakai atau ditetapkan untuk tugas ini ("" bila belum)."""
    for p, baca in ((root / "data" / "tasks" / task_id / "gaya_animasi.txt", lambda t: t.strip()),
                    (root / "racik" / "remotion" / "public" / task_id / "data.json",
                     lambda t: (json.loads(t).get("gaya") if json.loads(t).get("alur") == "animasi" else "") or "")):
        try:
            g = baca(p.read_text(encoding="utf-8"))
        except (OSError, ValueError, AttributeError):
            continue
        if g:
            return g
    return ""


def gaya_animasi(task_id: str, root: Path = ROOT, pilih: str | None = None) -> str:
    """Gaya visual video animasi tugas ini, ditetapkan PROGRAM supaya video tidak seragam: yang paling jarang dipakai konten lain di
    minggu yang sama, lalu di seluruh papan, lalu urutan di gaya.json. Yang sudah ditetapkan (atau sudah dirender) tidak berganti,
    jadi revisi tidak mengubah gaya. `pilih` = pilihan operator (menimpa)."""
    daftar = list(daftar_gaya(root))
    if not daftar:
        return "kiceup-flat"
    berkas = root / "data" / "tasks" / task_id / "gaya_animasi.txt"
    if pilih:
        if pilih not in daftar:
            raise EditGagal(f"gaya '{pilih}' tidak ada; pilihan: {', '.join(daftar)}")
        berkas.parent.mkdir(parents=True, exist_ok=True)
        berkas.write_text(pilih + "\n", encoding="utf-8")
        return pilih
    dipilih = calon_gaya(task_id, root)
    if _gaya_tugas(task_id, root) != dipilih:
        berkas.parent.mkdir(parents=True, exist_ok=True)
        berkas.write_text(dipilih + "\n", encoding="utf-8")
    return dipilih


def calon_gaya(task_id: str, root: Path = ROOT) -> str:
    """Gaya yang AKAN dipakai tugas ini (tanpa menulis apa pun): yang sudah ditetapkan, atau pilihan bergilir."""
    daftar = list(daftar_gaya(root))
    if not daftar:
        return "kiceup-flat"
    ada = _gaya_tugas(task_id, root)
    if ada in daftar:
        return ada
    daftar = identitas.gaya_video(daftar, root)       # giliran otomatis hanya gaya identitas; pilihan operator tetap bebas
    minggu, total = dict.fromkeys(daftar, 0), dict.fromkeys(daftar, 0)
    for d in (root / "data" / "tasks").glob("T*"):
        g = _gaya_tugas(d.name, root) if d.name != task_id else ""
        if g in total:
            total[g] += 1
            if d.name.split("-")[0] == task_id.split("-")[0]:
                minggu[g] += 1
    return min(daftar, key=lambda g: (minggu[g], total[g], daftar.index(g)))


def info_gaya(task_id: str, root: Path = ROOT) -> str:
    """Paragraf untuk prompt video animasi: gaya yang ditetapkan beserta artinya."""
    nama = _gaya_tugas(task_id, root) or gaya_animasi(task_id, root)
    d = daftar_gaya(root).get(nama) or {}
    return (f"## Gaya visual video ini: `{nama}`" + (f" ({d.get('nama')})" if d.get("nama") else "") + "\n"
            f"{d.get('deskripsi', '')}\n"
            "Gaya sudah dipasang di `data.json → gaya` (jangan diganti). Tulis semua warna, garis, bayangan, sudut, huruf, dan gerak lewat "
            "token tema kit (`WARNA`, `tepi`, `bayang`, `sudut`, `gayaHuruf`, `pelatJudul`), bukan hex atau angka mati, supaya video benar-benar "
            "tampil dalam gaya ini; pilih transisi dan karakter gerak yang sesuai deskripsi di atas.\n")


def argumen_suara(t, hook: str, suara: str = "id-ID-GadisNeural", rate: str | None = None, gaya: str | None = None,
                  rekaman: Path | None = None) -> list[str]:
    """Argumen `python -m ...` untuk membuat suara narasi + data.json (dipakai edit-siapkan dan revisi otomatis).
    `gaya` harus tetap sama pada pembuatan ulang suara, kalau tidak data.json kembali ke gaya bawaan.
    `rekaman` = voice over manusia sebagai ganti Edge TTS."""
    return (["racik.cli", "animasi-prepare", t.id, "--pilar", t.pilar.value, "--suara", suara,
             "--hook", hook, "--brief", t.judul_kerja] + (["--rate", rate] if rate else []) + (["--gaya", gaya] if gaya else [])
            + (["--rekaman", str(rekaman)] if rekaman else []))


def argumen_suara_footage(t, suara: str = "id-ID-GadisNeural", rate: str | None = None, rekaman: Path | None = None) -> list[str]:
    """Argumen `python -m ...` untuk menambah/membuat ulang narasi pada video footage (klip di data.json tetap).
    `rekaman` = voice over manusia (ditranskripsi) sebagai ganti Edge TTS."""
    return (["racik.cli", "footage-narasi", t.id, "--suara", suara] + (["--rate", rate] if rate else [])
            + (["--rekaman", str(rekaman)] if rekaman else []))


def narasi_footage(task_id: str, *, root: Path = ROOT, board: Board | None = None, suara: str = "id-ID-GadisNeural",
                   rate: str | None = None, rekaman: Path | None = None, log=print) -> Path:
    """Sesudah `siapkan` (footage): suara ke data.json. Edge TTS (draf narasi.txt dibuat bila belum ada) atau, bila `rekaman` ada,
    voice over manusia (narasi.txt = hasil transkripsi)."""
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    t = board.get(task_id)
    kp = root / "data" / "tasks" / task_id / "kreatif.json"
    if not kp.exists():
        raise EditGagal(f"{task_id}: kreatif.json belum ada; jalankan `dalang kreatif {task_id}` dulu.")
    out = KreatifOutput.model_validate_json(kp.read_text(encoding="utf-8"))
    nf = root / "data" / "tasks" / task_id / "narasi.txt"
    if rekaman is None and not nf.exists():
        nf.write_text(draf_narasi(out) + "\n", encoding="utf-8")
        log(f"  narasi.txt belum ada: dibuat DRAF dari kreatif.json ({nf.name}).")
    cara = "transkripsi voice over" if rekaman else "Edge TTS"
    events.emit("Racik", "Racik", f"{task_id}: membuat suara narasi ({cara})", task_id, t.minggu)
    r = subprocess.run([sys.executable, "-m", *argumen_suara_footage(t, suara, rate, rekaman)], cwd=root, text=True, capture_output=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        events.emit("Racik", "Racik", f"{task_id}: suara narasi gagal dibuat", task_id, t.minggu)
        raise EditGagal(f"racik footage-narasi gagal:\n{(r.stderr or r.stdout)[-1500:]}")
    events.emit("Racik", "Racik", f"{task_id}: suara narasi siap", task_id, t.minggu)
    return nf


def siapkan_animasi(task_id: str, *, root: Path = ROOT, board: Board | None = None, suara: str = "id-ID-GadisNeural",
                    rate: str | None = None, jalankan_racik: bool = True, log=print, gaya: str | None = None,
                    rekaman: Path | None = None) -> Path:
    """Video animasi tanpa footage: narasi (Edge TTS atau rekaman manusia) → data.json. Status: Disetujui → Siap diedit →
    Dianalisis."""
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    t = board.get(task_id)
    if t.status not in (Status.disetujui, Status.siap_diedit, Status.dianalisis, Status.revisi_edit):
        raise EditGagal(f"{task_id}: status {t.status.value}; harus Disetujui/Siap diedit/Dianalisis/Revisi edit.")
    if t.format.value not in FORMAT_ANIMASI:
        raise EditGagal(f"format {t.format.value} belum didukung video animasi (baru: {', '.join(sorted(FORMAT_ANIMASI))}).")
    kp = root / "data" / "tasks" / task_id / "kreatif.json"
    if not kp.exists():
        raise EditGagal(f"{task_id}: kreatif.json belum ada; jalankan `dalang kreatif {task_id}` dulu.")
    out = KreatifOutput.model_validate_json(kp.read_text(encoding="utf-8"))
    nf = root / "data" / "tasks" / task_id / "narasi.txt"
    if rekaman is None and not nf.exists():
        nf.write_text(draf_narasi(out) + "\n", encoding="utf-8")
        log(f"  narasi.txt belum ada: dibuat DRAF dari kreatif.json ({nf.name}); rapikan lalu jalankan ulang.")
    cara = "rekaman sendiri" if rekaman else "Edge TTS"
    if t.status == Status.disetujui:
        board.set_status(task_id, Status.siap_diedit, note=f"prototipe: video animasi + narasi {cara}", actor="operator")
    if jalankan_racik:
        events.emit("Racik", "Racik", f"{task_id}: membuat suara narasi ({cara})", task_id, t.minggu)
        cmd = [sys.executable, "-m", *argumen_suara(t, out.hook, suara, rate, gaya_animasi(task_id, root, gaya), rekaman)]
        r = subprocess.run(cmd,cwd=root, text=True, capture_output=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            events.emit("Racik", "Racik", f"{task_id}: suara narasi gagal dibuat", task_id, t.minggu)
            raise EditGagal(f"racik animasi-prepare gagal:\n{(r.stderr or r.stdout)[-1500:]}")
        events.emit("Racik", "Racik", f"{task_id}: suara narasi siap", task_id, t.minggu)
        t = board.get(task_id)
        if t.status in (Status.siap_diedit, Status.revisi_edit):
            board.set_status(task_id, Status.dianalisis, note=f"narasi {cara} + data.json siap", actor="Racik")
    return nf


def selesai(task_id: str, *, root: Path = ROOT, board: Board | None = None) -> Path:
    """Tandai Dirender setelah racik/output/<ID>/reel.mp4 ada."""
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    reel = root / "racik" / "output" / task_id / "reel.mp4"
    if not reel.exists():
        raise EditGagal(f"{reel} belum ada; jalankan `racik render {task_id}` dulu.")
    t = board.get(task_id)
    if t.status != Status.dirender:
        board.set_status(task_id, Status.dirender, note="reel.mp4 dirender", actor="Racik",
                         file_hasil=f"racik/output/{task_id}/reel.mp4")
    return reel
