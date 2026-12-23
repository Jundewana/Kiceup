"""Sistem identitas visual (config/desain.yaml `identitas`): dua font, warna brand + aksen per pilar, pita logo yang tetap.

Satu sumber untuk pita pada gambar (racik/desain/foto.mjs), sampul Reels (dalang/sampul.py), giliran gaya video, dan catatan
Yudistira. Pemeriksaan di sini HANYA menghasilkan catatan untuk admin, tidak pernah menolak konten. Tanpa bagian `identitas`
di config, semuanya mati (tidak ada nilai karangan).
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FORMAT_GAMBAR = ("poster", "carousel")
# keluarga font yang boleh disebut dalam desain (nama @font-face di racik/desain/dasar.css, dan kit Remotion)
FONT_BOLEH = {"anton", "jakarta", "brand", "isi", "kiceupjudul", "kiceupisi", "inherit", "sans-serif"}
JARAK_WARNA = 60          # selisih RGB yang masih dianggap warna yang sama (bayangan, muda/tua tipis)


def _yaml(p: Path) -> dict:
    try:
        return yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}


def aturan(root: Path = ROOT) -> dict:
    return _yaml(root / "config" / "desain.yaml").get("identitas") or {}


def muat(pilar: str, root: Path = ROOT) -> dict | None:
    """Identitas untuk satu pilar, siap dipakai perender. None bila sistem identitas tidak dikonfigurasi."""
    a = aturan(root)
    if not a:
        return None
    b = _yaml(root / "config" / "akun.yaml")
    brand = b.get("colors") or {}
    warna = {"hijau": brand.get("green"), "ungu": brand.get("purple"), "merah": brand.get("red"), "biru": brand.get("blue"), **(a.get("warna") or {})}
    aksen = brand.get((a.get("aksen_pilar") or {}).get(pilar) or "purple")
    logo = ((b.get("logo") or {}).get("per_pillar") or {}).get(pilar) or (b.get("logo") or {}).get("file", "")
    ig = b.get("instagram") or {}
    return {
        "pilar": pilar, "aksen": aksen, "warna": {k: v for k, v in warna.items() if v},
        "font": a.get("font") or {}, "pita": a.get("pita") or {}, "ilustrasi": a.get("ilustrasi", ""),
        "logo": f"racik/{logo}" if logo else "",
        "nama": (a.get("nama_pilar") or {}).get(pilar) or b.get("company_name", ""),
        "akun": ig.get("main", ""),
    }


def tinggi_pita(ident: dict) -> int:
    p = ident["pita"]
    return int(p.get("tinggi", 140)) + int(p.get("garis", 14))


def pita_html(ident: dict, logo_src: str, atas: int, keluarga_isi: str = "Jakarta") -> str:
    """Pita kaki: garis warna pilar, logo, nama unit, akun. `atas` = posisi y; ukuran selalu sama."""
    p, w = ident["pita"], ident["warna"]
    tinggi, logo, margin, garis = (int(p.get(k, d)) for k, d in (("tinggi", 140), ("logo", 100), ("margin", 72), ("garis", 14)))
    e = html.escape
    return (
        f'<div data-pita style="position:absolute;left:0;top:{atas}px;width:1080px;height:{tinggi}px;box-sizing:content-box;'
        f'border-top:{garis}px solid {ident["aksen"]};background:{w["putih"]};display:flex;align-items:center;gap:28px;'
        f'padding:0;z-index:9;font-family:{keluarga_isi};color:{w["tinta"]};line-height:1.2;letter-spacing:0;transform:none">'
        # cover: logo berkanvas putih tinggi; dipotong ke persegi supaya lingkarannya mengisi kotak (logo persegi tidak berubah)
        + (f'<img src="{e(logo_src)}" alt="" style="width:{logo}px;height:{logo}px;object-fit:cover;margin-left:{margin}px;flex:none">'
           if ident["logo"] else "") +                             # akun belum punya logo: pita berisi nama dan handle saja
        f'<div style="display:flex;flex-direction:column;gap:4px;margin-left:{0 if ident["logo"] else margin}px">'
        f'<span style="font-size:34px;font-weight:700;white-space:nowrap">{e(ident["nama"])}</span>'
        f'<span style="font-size:27px;font-weight:700;opacity:.72;white-space:nowrap">{e(ident["akun"])}</span></div></div>'
    )


def gaya_video(semua: list[str], root: Path = ROOT) -> list[str]:
    """Gaya kit yang ikut giliran otomatis; tanpa daftar (atau tidak ada yang cocok) semua gaya ikut."""
    boleh = [g for g in semua if g in (aturan(root).get("gaya_video") or [])]
    return boleh or semua


# ---------------------------------------------------------------- catatan untuk admin
def _rgb(heks: str) -> tuple[int, int, int]:
    h = heks.lstrip("#")
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h[:3])
    return int(h[:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _asing(warna: str, palet: list[tuple[int, int, int]]) -> bool:
    c = _rgb(warna)
    if max(c) - min(c) < 24:                                      # putih, hitam, abu-abu: netral
        return False
    return all(sum((x - y) ** 2 for x, y in zip(c, p)) ** .5 > JARAK_WARNA for p in palet)


def periksa_kode(teks: str, ident: dict) -> list[str]:
    """Font dan warna di luar identitas pada HTML/CSS/TSX."""
    keluarga = re.findall(r"""font-?[Ff]amily\s*:\s*['"`]?\s*([A-Za-z][\w -]*)""", teks)
    font = sorted({k.strip() for k in keluarga if k.strip().lower() not in FONT_BOLEH})
    palet = [_rgb(v) for v in ident["warna"].values()]
    heks = re.findall(r"(?<![\w&])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", teks)
    warna = sorted({h.upper() for h in heks if _asing(h, palet)})
    hasil = []
    if font:
        hasil.append(f"identitas: font di luar Anton/Plus Jakarta Sans ({', '.join(font[:4])})")
    if warna:
        hasil.append(f"identitas: warna di luar palet brand ({', '.join(warna[:5])}{' …' if len(warna) > 5 else ''})")
    return hasil


def _baca(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def periksa(task_id: str, pilar: str, format_: str, root: Path = ROOT) -> list[str]:
    """Catatan identitas untuk hasil satu tugas. Kosong = sesuai atau tidak ada yang bisa diperiksa."""
    ident = muat(pilar, root)
    if ident is None:
        return []
    tugas = root / "data" / "tasks" / task_id
    if format_ in FORMAT_GAMBAR:
        desain = root / "racik" / "desain" / "tugas" / task_id
        kode = "\n".join(_baca(p) for p in sorted(desain.glob("*")) if p.suffix in (".html", ".css"))
        if not kode:
            return []
        catatan = periksa_kode(kode, ident)
        if not (root / "racik" / "work" / task_id / "pita.html").is_file():
            catatan.insert(0, "identitas: pita logo brand belum ada (gambar dibuat sebelum sistem identitas)")
        if re.search(r"<img[^>]+assets/logo/", kode):
            catatan.append("identitas: logo digambar sendiri di luar pita; posisinya tidak tetap")
        return catatan
    video = _baca(root / "racik" / "remotion" / "src" / "videos" / task_id / "Video.tsx")
    catatan = []
    gaya = _baca(tugas / "gaya_animasi.txt").strip()
    try:
        gaya = gaya or json.loads(_baca(root / "racik" / "remotion" / "public" / task_id / "data.json")).get("gaya", "")
    except (ValueError, AttributeError):
        pass
    daftar = aturan(root).get("gaya_video") or []
    if gaya and daftar and gaya not in daftar:
        catatan.append(f"identitas: gaya video '{gaya}' di luar gaya identitas ({', '.join(daftar)})")
    # warna ilustrasi di kode video memang banyak (kulit, langit): yang diperiksa hanya font yang ditulis sendiri
    return catatan + [c for c in periksa_kode(video, ident) if "font" in c]
