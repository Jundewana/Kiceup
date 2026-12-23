"""Pekerja konten gambar (Nakula): poster dan carousel, tombol "Buat gambar" di Panggung.

Memakai antrean, kunci, dan cadangan yang sama dengan pekerja video (revisi.py). Mode "gambar" = desain baru; mode "revisi"
pada konten gambar = mengubah desain yang ada menurut catatan admin:
program menyiapkan bahan → Claude Code tanpa layar menulis desain HTML/CSS/SVG tiap halaman (dipandu skill desain) →
program memeriksa kodenya, memotret dengan Chrome (racik/desain/foto.mjs), memeriksa tata letak dan fakta di gambar →
Claude melihat hasilnya sekali → Dirender → QA → Siap disetujui (ditolak QA: Claude memperbaiki). Tidak ada yang diposting.
"""

from __future__ import annotations

import csv
import json
import re
import shutil
import time
from pathlib import Path

import yaml

from dalang import carousel, events, fakta, identitas, kuota, pelajaran, revisi
from dalang.board import BoardError
from dalang.schemas import Format, Status

ROOT = Path(__file__).resolve().parent.parent
FORMAT_GAMBAR = {Format.poster.value, Format.carousel.value}
STATUS_GAMBAR = {Status.disetujui, Status.siap_diedit, Status.dianalisis, Status.dirender}   # desain baru boleh dimulai
STATUS_REVISI = {Status.revisi_edit}
LEBAR, TINGGI = 1080, 1350                 # 4:5, ukuran unggahan feed Instagram
MAKS_HALAMAN = 10                          # batas carousel Instagram
GAYA_BAWAAN = {"utama": ["bauhaus-modular", "constructivist-impact"], "lain": ["swiss-editorial", "monochrome-typographic"]}

# Desain hanya boleh HTML/CSS/SVG diam plus dasar.js; sisanya ditolak sebelum dibuka Chrome.
_TERLARANG = [
    (re.compile(r"<script(?![^>]*\bsrc=[\"']\.\./\.\./dasar\.js[\"'])[^>]*>", re.I), "script selain ../../dasar.js"),
    (re.compile(r"<[a-z][^>]*\s on[a-z]+\s*=".replace(" ", ""), re.I), "atribut kejadian (on…=)"),
    (re.compile(r"javascript:", re.I), "tautan javascript:"),
    (re.compile(r"https?://(?!www\.w3\.org)", re.I), "alamat internet"),
    (re.compile(r"(?:src|href)\s*=\s*[\"']//|url\(\s*[\"']?//", re.I), "alamat internet tanpa skema"),
    (re.compile(r"<(?:iframe|frame|object|embed|base|form|portal)\b", re.I), "elemen iframe/object/embed/base/form"),
    (re.compile(r"http-equiv", re.I), "meta http-equiv"),
    (re.compile(r"\bfile:", re.I), "alamat file:"),
]
_NOMOR = re.compile(r"\+?\(?\d[\d\s().-]{5,}\d")
_AKUN = re.compile(r"@[A-Za-z0-9_][A-Za-z0-9_.]{2,}")


def folder(task_id: str, root: Path) -> Path:
    return root / "racik" / "desain" / "tugas" / task_id


def hasil(task_id: str, root: Path = ROOT) -> list[Path]:
    """Gambar jadi, urut menurut halaman. Kosong bila ID tidak sah."""
    if not revisi.ID_RE.match(task_id):
        return []
    return sorted((root / "racik" / "output" / task_id).glob("gambar_[0-9][0-9].jpg"))


def sasaran(task_id: str) -> list[str]:
    """Berkas yang dikembalikan bila pembuatan atau revisi gagal (relatif terhadap root)."""
    return [f"data/tasks/{task_id}/caption.json", f"data/tasks/{task_id}/bahan_gambar.json", f"data/tasks/{task_id}/qa.json",
            f"racik/desain/tugas/{task_id}", f"racik/output/{task_id}", f"racik/work/{task_id}/laporan_gambar.json",
            f"racik/work/{task_id}/lembar_gambar.jpg", f"racik/work/{task_id}/pita.html"]


# ---------------------------------------------------------------- bahan
def _yaml(p: Path) -> dict:
    try:
        return yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}


def _foto(root: Path) -> list[dict]:
    """Foto di footage/foto/ yang tercatat di footage/LICENSES.csv (foto tanpa catatan lisensi tidak boleh dipakai)."""
    def baris(nama: str) -> list[dict]:
        try:
            with open(root / "footage" / nama, encoding="utf-8-sig", newline="") as f:
                return list(csv.DictReader(f))
        except OSError:
            return []

    ket = {b.get("file", ""): b.get("deskripsi", "") for b in baris("INDEX.csv")}
    return [{"berkas": f"../../../../footage/{b['file']}", "deskripsi": ket.get(b["file"], ""), "sumber": b.get("sumber", "")}
            for b in baris("LICENSES.csv")
            if str(b.get("file", "")).startswith("foto/") and (root / "footage" / b["file"]).is_file()]


def _gaya_ditetapkan(t, root: Path, daftar: list[str]) -> str:
    """Gaya desain tugas ini, dipilih PROGRAM supaya konten gambar tidak seragam: yang paling jarang dipakai konten lain
    di minggu yang sama, lalu di seluruh papan, lalu urutan di `daftar`. Tugas yang sudah punya gaya (revisi) tidak berganti."""
    tugas = root / "data" / "tasks"

    def baca(p: Path) -> str:
        try:
            return (json.loads(p.read_text(encoding="utf-8")).get("gaya") or {}).get("ditetapkan") or ""
        except (OSError, ValueError, AttributeError):
            return ""

    sendiri = baca(tugas / t.id / "bahan_gambar.json")
    if sendiri in daftar:
        return sendiri
    minggu, total = dict.fromkeys(daftar, 0), dict.fromkeys(daftar, 0)
    for p in tugas.glob("*/bahan_gambar.json"):
        if p.parent.name == t.id or (g := baca(p)) not in total:
            continue
        total[g] += 1
        if p.parent.name.split("-")[0] == t.id.split("-")[0]:
            minggu[g] += 1
    return min(daftar, key=lambda g: (minggu[g], total[g], daftar.index(g)))


def bahan(t, root: Path = ROOT) -> dict:
    """Semua yang boleh dipakai Nakula untuk satu tugas: teks per halaman (dari naskah), data brand, foto, dan selera gaya."""
    try:
        k = json.loads((root / "data" / "tasks" / t.id / "kreatif.json").read_text(encoding="utf-8"))
        blok = [{"peran": s.get("peran", "isi"), "teks": s.get("teks_layar", ""), "visual": s.get("visual", ""),
                 **{kunci: s[kunci] for kunci in ("jenis_halaman", "isi", "coret") if s.get(kunci)}} for s in k["struktur"]]
        format_carousel = k.get("format_carousel")
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise revisi.RevisiGagal(f"kreatif.json tidak terbaca: {e}") from None
    if not blok:
        raise revisi.RevisiGagal("Naskah tidak punya bagian apa pun.")
    kelompok = [blok] if t.format.value == Format.poster.value else [[b] for b in blok]
    if len(kelompok) > MAKS_HALAMAN:
        raise revisi.RevisiGagal(f"Carousel maksimal {MAKS_HALAMAN} halaman (naskah: {len(kelompok)}).")
    b = _yaml(root / "config" / "akun.yaml")
    pilar = t.pilar.value
    ig = b.get("instagram", {})
    logo = (b.get("logo", {}).get("per_pillar") or {}).get(pilar) or b.get("logo", {}).get("file", "")
    selera = _yaml(root / "config" / "desain.yaml")
    utama, lain = selera.get("gaya_utama") or GAYA_BAWAAN["utama"], selera.get("gaya_lain") or GAYA_BAWAAN["lain"]
    return {
        "id": t.id, "pilar": pilar, "format": t.format.value, "judul_kerja": t.judul_kerja, "lebar": LEBAR, "tinggi": TINGGI,
        "halaman": [{"berkas": f"halaman_{n:02d}.html", "blok": g} for n, g in enumerate(kelompok, 1)],
        "brand": {
            "nama": b.get("company_name"), "nama_pendek": b.get("short_name"), "warna": b.get("colors", {}),
            "instagram": ig.get("main"),
            "logo": f"../../../{logo}" if logo else None,                      # akun.yaml: path relatif terhadap racik/
            "cta_bawaan": b.get("default_cta", {}).get(pilar),
        },
        "foto": _foto(root),
        **({"format_carousel": {"nama": carousel.FORMAT[format_carousel]["nama"], "tujuan": carousel.FORMAT[format_carousel]["tujuan"]}}
           if format_carousel in carousel.FORMAT else {}),
        "gaya": {"utama": utama, "lain": lain, "ditetapkan": _gaya_ditetapkan(t, root, utama + [g for g in lain if g not in utama])},
    }


def siapkan(t, root: Path, baru: bool = True) -> dict:
    """Tulis bahan_gambar.json, dan (untuk desain baru) caption.json dari naskah yang sudah lolos pemeriksaan."""
    isi = bahan(t, root)
    d = root / "data" / "tasks" / t.id
    pita = root / "racik" / "work" / t.id / "pita.html"
    pita.unlink(missing_ok=True)
    if ident := identitas.muat(t.pilar.value, root):
        # pita logo ditempel program saat memotret; Nakula hanya diberi tahu ruang yang harus dikosongkan
        atas = TINGGI - identitas.tinggi_pita(ident)
        pita.parent.mkdir(parents=True, exist_ok=True)
        pita.write_text(identitas.pita_html(ident, f"/{ident['logo']}" if ident["logo"] else "", atas), encoding="utf-8")
        isi["identitas"] = {"latar_utama": ident["aksen"], "warna": ident["warna"], "font": ["Anton (judul)", "Jakarta 600/700 (isi)"],
                            "ilustrasi": ident["ilustrasi"], "pita_mulai_y": atas}
        isi["brand"]["logo"] = None
    revisi.tulis_atomik(d / "bahan_gambar.json", isi)
    if baru or not (d / "caption.json").exists():
        k = json.loads((d / "kreatif.json").read_text(encoding="utf-8"))
        revisi.tulis_atomik(d / "caption.json", {"caption": k.get("caption", ""), "hashtags": k.get("hashtag") or []})
    return isi


# ---------------------------------------------------------------- pemeriksaan
def cek_desain(d: Path, halaman: list[str]) -> str:
    """Desain dibuka di Chrome: hanya HTML/CSS diam di folder tugas, tanpa skrip sendiri atau alamat luar. Kosong = aman."""
    masalah = [f"{n} belum ditulis." for n in halaman if not (d / n).is_file()]
    for p in sorted(d.rglob("*")):
        if not p.is_file():
            continue
        if p.name not in halaman and p.suffix != ".css":
            masalah.append(f"{p.name}: hanya {', '.join(halaman)} (dan .css) yang boleh ada")
            continue
        teks = p.read_text(encoding="utf-8", errors="replace")
        masalah += [f"{p.name}: {sebab} tidak diizinkan" for pola, sebab in _TERLARANG if pola.search(teks)]
    return "\n".join(masalah)


def _angka(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def periksa_laporan(laporan: dict, root: Path = ROOT, pilar: str = "") -> str:
    """Cacat tata letak dan fakta pada gambar jadi (dari laporan foto.mjs). Kosong = lolos."""
    b = _yaml(root / "config" / "akun.yaml")
    akun_sah = {str(v).lower() for v in (b.get("instagram") or {}).values()}
    sebab = {"luar": "teks keluar bidang", "terpotong": "teks terpotong di dalam kotaknya",
             "bertumpuk": "teks bertumpuk dengan teks lain atau menimpa logo/cap air (geser salah satunya)",
             "rusak": "berkas gambar tidak ditemukan",
             "diblokir": "akses diblokir (hanya aset brand dan footage/foto)", "font_gagal": "font gagal dimuat", "galat": "galat halaman"}
    masalah = []
    for h in laporan.get("halaman", []):
        nama = h.get("berkas", "?")
        masalah += [f"{nama}: {ket}: {', '.join(map(str, h[k]))}" for k, ket in sebab.items() if h.get(k)]
        for teks in h.get("teks", []):
            masalah += fakta.cek_teks(teks, root, konteks=nama, pilar=pilar)
            for m in _NOMOR.finditer(teks):
                if len(_angka(m.group(0))) >= 8:
                    masalah.append(f"{nama}: nomor '{m.group(0).strip()}' adalah nomor telepon; hapus")
            for a in _AKUN.findall(teks):
                if a.rstrip(".").lower() not in akun_sah:
                    masalah.append(f"{nama}: akun '{a}' tidak ada di config/akun.yaml")
    return "\n".join(dict.fromkeys(masalah))


def _laporan(task_id: str, root: Path) -> dict:
    try:
        return json.loads((root / "racik" / "work" / task_id / "laporan_gambar.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------- antrean & pekerja
def alasan_tak_bisa_buat(t, root: Path = ROOT) -> str:
    """Kosong = gambar untuk tugas papan `t` bisa dibuat (atau dibuat ulang sebelum masuk meja persetujuan) sekarang."""
    if t.format.value not in FORMAT_GAMBAR:
        return f"format {t.format.value} bukan konten gambar"
    if t.status not in STATUS_GAMBAR | STATUS_REVISI:
        return f"berstatus {t.status.value}"
    if t.status in STATUS_REVISI and hasil(t.id, root):
        return "gambar sudah ada; pakai Revisi untuk mengubahnya"
    d = root / "data" / "tasks" / t.id
    if not (d / "kreatif.json").exists() or not revisi.naskah_lolos(d):
        return "naskah belum ditulis atau belum lolos pemeriksaan"
    return ""


def antrekan(task_id: str, root: Path = ROOT) -> dict:
    if not revisi.ID_RE.match(task_id):
        raise revisi.RevisiGagal(f"ID tugas tidak valid: {task_id!r}")
    lama = revisi.keadaan(task_id, root)
    if lama and lama["status"] in ("antre", "bekerja"):
        return lama
    try:
        t = revisi._papan(root).get(task_id)
    except BoardError as e:
        raise revisi.RevisiGagal(str(e)) from None
    if alasan := alasan_tak_bisa_buat(t, root):
        raise revisi.RevisiGagal(f"{task_id}: {alasan}.")
    return revisi._job_baru(task_id, root, "gambar", "")


def perintah_claude(exe: str, task_id: str, sesi: str | None, model: str) -> list[str]:
    """Claude Code tanpa layar: tanpa Bash/jaringan, tanpa setelan pengguna, tulis hanya desain dan caption tugas ini."""
    cmd = [exe, "-p", "--output-format", "json", "--restricted", "--safe-mode", "--strict-mcp-config",
           "--permission-mode", "dontAsk", "--permission-prompts", "none", "--model", model,
           "--tools", "Read,Glob,Grep,Edit,Write",
           "--allowedTools", "Read", "Glob", "Grep", f"Edit(./racik/desain/tugas/{task_id}/**)",
           f"Edit(./data/tasks/{task_id}/caption.json)",
           "--disallowedTools", "Read(./.env)", "Read(./.env.*)", "Read(./secrets/**)", "Read(./data/logs/**)"]
    return cmd + (["--resume", sesi] if sesi else [])


def _sidik_kerja(task_id: str, root: Path) -> dict[str, str]:
    """Sidik isi berkas yang boleh diubah Claude."""
    return {**revisi.sidik_folder(folder(task_id, root), root),
            **revisi._sidik_berkas([root / "data" / "tasks" / task_id / "caption.json"], root)}


def _ke_dirender(task_id: str, board, berkas: str) -> None:
    for dari, ke in ((Status.disetujui, Status.siap_diedit), (Status.siap_diedit, Status.dianalisis),
                     (Status.dianalisis, Status.dirender), (Status.revisi_edit, Status.dirender)):
        if board.get(task_id).status == dari:
            board.set_status(task_id, ke, note="gambar dipotret" if ke == Status.dirender else "bahan gambar siap", actor="Racik",
                             **({"file_hasil": berkas} if ke == Status.dirender else {}))


def kerjakan(task_id: str, root: Path, claude: revisi.Claude, perintah: revisi.Perintah) -> dict:
    """Satu desain baru atau satu revisi gambar, sampai Siap disetujui. Pemanggil harus memegang revisi.Kunci."""
    board = revisi._papan(root)
    job = revisi.baca(task_id, root) or {}
    ubah = job.get("mode") == "revisi"
    kata = "revisi gambar" if ubah else "gambar"
    minggu = ""
    catatan_kejadian = root / "data" / "logs" / "events.jsonl"

    def catat(**isi) -> None:
        job.update(isi)
        revisi._tulis(task_id, root, job)

    def tahap(teks: str, simpul: str = "Racik") -> None:
        catat(tahap=teks, simpul=simpul)
        events.emit(simpul, simpul, f"{task_id} {'revisi' if ubah else 'gambar'}: {teks}", task_id, minggu, path=catatan_kejadian)

    def masih_boleh() -> None:
        s = board.get(task_id).status
        if s not in (STATUS_REVISI if ubah else STATUS_GAMBAR | STATUS_REVISI):
            raise revisi.RevisiGagal(f"Status berubah menjadi {s.value} saat dikerjakan; {kata} dihentikan.")

    catat(status="bekerja", mulai=time.time(), pesan="")
    try:
        t = board.get(task_id)
        minggu = t.minggu
        if ubah and t.status == Status.dirender and (revisi._cadangan(task_id, root) / "lengkap").exists():
            board.set_status(task_id, Status.revisi_edit, note="revisi gambar sebelumnya terputus", actor="Racik")
        revisi.pulihkan(task_id, root)                       # sisa pekerjaan yang terputus
        masih_boleh()
        d = folder(task_id, root)
        if ubah and not (d / "halaman_01.html").exists():
            raise revisi.RevisiGagal("Belum ada desain untuk direvisi (foto apa adanya tidak punya desain).")
        revisi.cadangkan(task_id, root, "gambar")
        if not ubah:
            events.emit("Kreatif", "Racik", f"{task_id} gambar: naskah diterima", task_id, minggu, path=catatan_kejadian)
        tahap("Menyiapkan bahan gambar")
        halaman = [h["berkas"] for h in siapkan(t, root, baru=not ubah)["halaman"]]
        if not ubah:
            shutil.rmtree(d, ignore_errors=True)             # buat ulang = desain baru
            d.mkdir(parents=True)

        utama, periksa, perbaiki = revisi._bagian_prompt(root, "revisi_gambar.md" if ubah else "buat_gambar.md")
        ganti = lambda s: s.replace("{id}", task_id).replace("{halaman}", ", ".join(halaman))
        prompt = ganti(utama).replace("{catatan}", job.get("catatan", "")).strip() + pelajaran.blok("racik", root)
        sesi, diperiksa, galat, bersih = None, False, "", False
        for ke in range(1, revisi.MAKS_PANGGILAN + 1):
            pertama = "Nakula mengubah desain" if ubah else "Nakula mendesain"
            tahap(pertama if ke == 1 else "Nakula meninjau hasil" if not galat else "Nakula memperbaiki")
            sebelum = _sidik_kerja(task_id, root)
            jawaban, sesi = claude(prompt, task_id, sesi)
            for baris in jawaban.strip().splitlines():
                if baris.strip().strip("`*").startswith("TIDAK BISA"):
                    raise revisi.RevisiGagal(baris.strip().strip("`*"))
            berubah = _sidik_kerja(task_id, root) != sebelum
            if ke == 1 and not berubah:
                raise revisi.RevisiGagal(f"Nakula tidak mengubah apa pun: {jawaban.strip()[:200]}")

            if berubah or not bersih:                       # ada yang berubah atau belum lolos: periksa dan potret
                galat = cek_desain(d, halaman)
                if not galat:
                    tahap("Memotret desain")
                    ok, keluaran = perintah(["racik.cli", "gambar", task_id])
                    galat = "" if ok else keluaran
                    if ok and len(hasil(task_id, root)) != len(halaman):
                        galat = f"Jumlah gambar hasil tidak sama dengan jumlah halaman ({len(halaman)})."
                    galat = galat or periksa_laporan(_laporan(task_id, root), root, t.pilar.value)
                bersih = not galat
                if not bersih:
                    prompt = ganti(perbaiki).strip().replace("{galat}", galat[-2500:])
                    continue
                if not diperiksa:                           # Claude meninjau hasilnya sekali
                    diperiksa = True
                    prompt = ganti(periksa).strip()
                    continue

            masih_boleh()
            _ke_dirender(task_id, board, hasil(task_id, root)[0].relative_to(root).as_posix())
            tahap("Memeriksa fakta dan aturan brand", "QA")
            ok, keluaran = perintah(["dalang.cli", "qa", task_id])
            status = board.get(task_id).status
            if status == Status.siap_disetujui:
                shutil.rmtree(revisi._cadangan(task_id, root), ignore_errors=True)
                catat(status="selesai", tahap="Selesai", selesai=time.time(), pesan=jawaban.strip()[:300])
                return job
            if status != Status.revisi_edit:
                raise revisi.RevisiGagal(f"QA tidak memberi keputusan: {keluaran.strip()[-300:]}")
            galat = "QA menolak: " + "; ".join(revisi._masalah_qa(task_id, root))
            bersih = False
            prompt = ganti(perbaiki).strip().replace("{galat}", galat[-2500:])
        raise revisi.RevisiGagal(f"Belum berhasil setelah {revisi.MAKS_PANGGILAN} percobaan. Terakhir: "
                                 f"{galat.strip()[-300:] or 'tinjauan gambar'}")
    except kuota.KuotaHabis as e:                   # bukan kegagalan: berkas dikembalikan, antre lagi sampai kuota pulih
        revisi.tunda_kuota(task_id, root, e, catat, f"{task_id} {'revisi' if ubah else 'gambar'}", minggu, board)
        return job
    except Exception as e:                          # apa pun galatnya: berkas dikembalikan dan job tidak menggantung
        pesan = str(e) if isinstance(e, (revisi.RevisiGagal, BoardError)) else f"{type(e).__name__}: {e}"
        try:
            revisi.pulihkan(task_id, root)
            if ubah and board.get(task_id).status == Status.dirender:
                board.set_status(task_id, Status.revisi_edit, note="revisi gambar otomatis gagal", actor="Racik")
        finally:
            catat(status="gagal", tahap="Gagal", selesai=time.time(), pesan=pesan[:400])
            events.emit("Racik", "Racik", f"{task_id} {'revisi' if ubah else 'gambar'}: gagal", task_id, minggu, path=catatan_kejadian)
        return job
