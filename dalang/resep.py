"""Resep edit (racik/resep/*.yaml): gaya penyuntingan yang dipilih Kresna per konten dan diikuti Nakula.

Resep menetapkan font dan caption, ritme potong, gerak kamera, peralihan, pop-up, efek suara, musik, hook, CTA, saran komponen
kit (tidak wajib; keputusan operator 15 Des 2026: gambar dirancang bebas per ide), dan CONTOH teknik dari skill. Skill proyek (racik-animasi,
racik-footage) hanya memuat aturan teknis.

Pilihan tercatat di catatan papan sebagai `[resep: <nama>]` (seperti `[produksi: footage]`); konten lama tanpa catatan dipilihkan
program saat video dibuat dan disimpan di data/tasks/<ID>/resep.txt.
"""
from __future__ import annotations

import re
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

import yaml

from dalang.schemas import Format

ROOT = Path(__file__).resolve().parent.parent
BASIS = ("animasi", "footage", "podcast")
WAJIB = ("nama", "versi", "basis", "format_cocok", "deskripsi", "huruf", "caption", "ritme", "kamera", "transisi", "popup", "sfx", "musik",
         "hook", "cta", "aturan_klip", "contoh", "referensi", "bedah")
FORMAT_VIDEO = {Format.reels_broll.value, Format.reels_bicara.value, Format.before_after.value, Format.story.value}
CATATAN_RE = re.compile(r"\[resep:\s*([\w\-]+)\s*\]")


class ResepGagal(RuntimeError):
    pass


def folder(root: Path = ROOT) -> Path:
    return root / "racik" / "resep"


@lru_cache(maxsize=256)
def _urai(berkas: Path, versi: tuple[int, int]) -> dict:
    """Isi satu resep; `versi` (waktu ubah, ukuran) membuat berkas yang berubah dibaca ulang. Panggung memanggil ini berkali-kali."""
    return yaml.safe_load(berkas.read_text(encoding="utf-8")) or {}


def semua(root: Path = ROOT) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for f in sorted(folder(root).glob("*.yaml")):
        s = f.stat()
        d = deepcopy(_urai(f, (s.st_mtime_ns, s.st_size)))
        d["_berkas"] = f
        out[str(d.get("nama") or f.stem)] = d
    return out


def muat(nama: str, root: Path = ROOT) -> dict:
    r = semua(root).get(nama)
    if r is None:
        raise ResepGagal(f"resep '{nama}' tidak ada (ada: {', '.join(semua(root))}).")
    return r


def _ekspor_kit(root: Path) -> set[str]:
    kit = root / "racik" / "remotion" / "src" / "kit"
    return {m.group(2) for f in kit.rglob("*.ts*") for m in re.finditer(r"export\s+(const|function|let|type)\s+(\w+)", f.read_text(encoding="utf-8", errors="replace"))}


def periksa(root: Path = ROOT) -> list[str]:
    """Galat struktur resep (kosong = baik): kunci wajib, basis, contoh ada, komponen ada di kit, komponen unik tidak dipakai bersama."""
    galat: list[str] = []
    rs = semua(root)
    if len(rs) < 5:
        galat.append(f"minimal 5 resep (ada {len(rs)}).")
    kit = _ekspor_kit(root)
    for n, r in rs.items():
        for k in WAJIB:
            if k not in r:
                galat.append(f"{n}: kunci '{k}' kosong.")
        if r.get("basis") not in BASIS:
            galat.append(f"{n}: basis harus salah satu dari {BASIS}.")
        for f in r.get("format_cocok") or []:
            if f not in FORMAT_VIDEO:
                galat.append(f"{n}: format_cocok '{f}' bukan format video.")
        if not r.get("contoh"):
            galat.append(f"{n}: wajib punya contoh konkret dari skill.")
        for c in r.get("contoh") or []:
            if not (root / str(c.get("berkas", ""))).is_file():
                galat.append(f"{n}: berkas contoh tidak ada: {c.get('berkas')}")
        for k in (r.get("komponen_saran") or []):             # saran opsional; hanya nama yang salah ditolak
            if k not in kit:
                galat.append(f"{n}: komponen '{k}' tidak ada di kit.")
    dasar = [r.get("basis") for r in rs.values()]
    if dasar.count("footage") < 2:
        galat.append("minimal 2 resep berbasis footage.")
    if dasar.count("podcast") < 1:
        galat.append("minimal 1 resep berbasis podcast.")
    return galat


def basis_untuk(cara: str | None) -> set[str]:
    """Basis resep yang cocok untuk cara produksi video: animasi hanya basis animasi; footage boleh footage dan podcast."""
    return {"animasi"} if (cara or "animasi") == "animasi" else {"footage", "podcast"}


def syarat_isi(nama: str, *, lucu: bool | None = None, klip: int | None = None, root: Path = ROOT) -> str:
    """'' bila isi konten memenuhi syarat resep (`butuh_lucu`, `klip_minimal`); None = belum diketahui, tidak diperiksa.
    Resep meme hanya untuk cerita yang lucu, dan potongan cepat dari sedikit klip berarti klip yang sama berulang."""
    r = semua(root).get(nama) or {}
    if r.get("butuh_lucu") and lucu is False:
        return f"resep {nama} hanya untuk konsep lucu (punya belokan lucu); konten ini penawaran biasa"
    if r.get("hanya_serius") and lucu is True:
        return f"resep {nama} hanya untuk cara atau syarat; konsep lucu butuh resep bercerita (tokoh, kolase, atau kinetik)"
    km = r.get("klip_minimal")
    if km and klip is not None and klip < km:
        return (f"resep {nama} butuh minimal {km} klip berbeda (tersedia {klip}); pilih resep yang lebih tenang "
                f"atau masukkan klip tambahan ke daftar_footage_dicari")
    return ""


def cocok(nama: str, fmt: str, cara: str | None, root: Path = ROOT, *, lucu: bool | None = None, klip: int | None = None) -> str:
    """'' bila resep cocok untuk format, cara produksi, dan isi konten itu; selain itu alasannya."""
    r = semua(root).get(nama)
    if r is None:
        return f"resep '{nama}' tidak ada"
    if fmt not in (r.get("format_cocok") or []):
        return f"resep {nama} tidak untuk format {fmt}"
    if r["basis"] not in basis_untuk(cara):
        return f"resep {nama} berbasis {r['basis']}, tidak cocok untuk cara produksi {cara or 'animasi'}"
    return syarat_isi(nama, lucu=lucu, klip=klip, root=root)


def dari_catatan(catatan: str) -> str | None:
    """Penanda TERAKHIR yang berlaku: rencana yang direvisi menambah penanda baru di belakang yang lama."""
    semua_penanda = CATATAN_RE.findall(catatan or "")
    return semua_penanda[-1] if semua_penanda else None


# Gaya yang disebut admin dengan nama → resep yang benar-benar bisa menggambarnya (jangan diganti gaya lain).
GAYA_DIMINTA = {"stickman": re.compile(r"stick[\s\-]*(?:man|men|figure)|orang[\s\-]*lidi", re.I)}


def diminta_teks(teks: str | None) -> str | None:
    """Resep yang diminta lewat nama gaya di judul konten atau catatan revisi ("animasi stickman" → stickman)."""
    return next((nama for nama, pola in GAYA_DIMINTA.items() if pola.search(teks or "")), None)


def tandai(catatan: str, nama: str) -> str:
    """Catatan papan dengan penanda `[resep: nama]` (diganti bila sudah ada)."""
    bersih = CATATAN_RE.sub("", catatan or "").strip()
    return f"{bersih} [resep: {nama}]".strip()


def pilih(fmt: str, cara: str | None, terakhir: list[str], root: Path = ROOT, *, lucu: bool | None = None,
          klip: int | None = None) -> str:
    """Resep yang cocok, bukan yang terakhir dipakai, dan paling jarang dipakai belakangan ini (urutan nama sebagai penentu)."""
    pantas = [n for n in semua(root) if not cocok(n, fmt, cara, root, lucu=lucu, klip=klip)]
    if not pantas:
        raise ResepGagal(f"tidak ada resep untuk format {fmt} dengan cara produksi {cara or 'animasi'}.")
    sebelum = terakhir[-1] if terakhir else None
    kandidat = [n for n in pantas if n != sebelum] or pantas
    return min(kandidat, key=lambda n: (terakhir[-8:].count(n), n))


def untuk(task_id: str, root: Path, catatan: str, fmt: str, cara: str | None, terakhir: list[str], *,
          lucu: bool | None = None, klip: int | None = None, teks: str = "") -> str:
    """Resep konten ini: gaya yang diminta dengan nama (`teks` = judul/catatan revisi), dari catatan papan, dari berkas yang
    pernah dipilih, atau dipilihkan program (lalu disimpan). Resep yang syarat isinya tidak terpenuhi (mis. meme untuk
    penawaran biasa) diganti program."""
    f = root / "data" / "tasks" / task_id / "resep.txt"
    for nama in (diminta_teks(teks), dari_catatan(catatan), f.read_text(encoding="utf-8").strip() if f.exists() else ""):
        if nama and not cocok(nama, fmt, cara, root, lucu=lucu, klip=klip):
            return nama
    nama = pilih(fmt, cara, terakhir, root, lucu=lucu, klip=klip)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(nama + "\n", encoding="utf-8")
    return nama


def _baris(judul: str, v) -> str:
    if isinstance(v, dict):
        v = "; ".join(f"{k}: {x}" for k, x in v.items())
    elif isinstance(v, list):
        v = ", ".join(str(x) for x in v)
    return f"- {judul}: {v}"


def contoh_wajib(nama: str, root: Path = ROOT) -> list[str]:
    return [c["berkas"] for c in muat(nama, root).get("contoh") or []]


def riwayat_papan(tugas: list, sebelum: str | None = None, id_ini: str | None = None) -> list[str]:
    """Resep video yang sudah dipilih di papan, urut jadwal (hanya minggu sebelum `sebelum` bila diberikan); konten tanpa catatan dilewati."""
    ada = [t for t in tugas if t.id != id_ini and (sebelum is None or t.minggu < sebelum) and dari_catatan(t.catatan or "")
           and t.status.value != "Dibatalkan"]
    return [dari_catatan(t.catatan) for t in sorted(ada, key=lambda t: (t.tanggal_tayang or "", t.jam_tayang or ""))]


def info_prompt(nama: str, root: Path = ROOT) -> str:
    """Blok resep untuk prompt Nakula."""
    r = muat(nama, root)
    contoh = "\n".join(f"  - `{c['berkas']}` : tiru {c['tiru']}" for c in r["contoh"])
    return "\n".join([
        f"## Resep edit untuk konten ini: {nama} (basis {r['basis']})",
        r["deskripsi"],
        "Ikuti nada, ritme, dan caption resep ini; jangan menebak gaya dari skill lain.",
        _baris("Huruf", r["huruf"]), _baris("Caption", r["caption"]), _baris("Ritme potong", r["ritme"]), _baris("Kamera", r["kamera"]),
        _baris("Transisi", r["transisi"]), _baris("Pop-up", r["popup"]), _baris("Efek suara", r["sfx"]), _baris("Musik", r["musik"]),
        _baris("Hook", r["hook"]), _baris("CTA", r["cta"]), _baris("Aturan klip", r["aturan_klip"]),
        *([_baris("Syarat teknis", r["syarat_teknis"])] if r.get("syarat_teknis") else []),
        *([f"- Komponen kit yang cocok dengan gaya ini (SARAN, tidak wajib; `racik/remotion/src/kit/resep/`): {', '.join(r['komponen_saran'])}"]
          if r.get("komponen_saran") else []),
        "- Kebebasan: resep hanya mengatur nada dan ritme. Tampilan dan gambarnya KAMU rancang khusus untuk ide konten ini "
        "(bentuk, objek, gerak, tipografi); tidak harus memakai komponen kit atau manusia, dan jangan mengulang gambar yang sama antar-video.",
        "",
        "**CONTOH dari skill (disarankan dibuka dulu untuk teknik gerak dan susunan; bukan untuk ditiru bentuk gambarnya):**",
        contoh,
        "Aturan teknis proyek (zona aman, ukuran huruf, fakta, izin tulis) selalu mengalahkan contoh.",
        "",
    ])
