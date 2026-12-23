"""Pemeriksaan program atas keutuhan naskah (keputusan operator 2026-12-08; contoh gagal: T01-04).

Yang bisa dipastikan program: pertanyaan dialog yang tidak pernah dijawab, dan pembuka bergaya iklan. Apakah punchline
nyambung dengan setup dan CTA terhubung ke cerita dinilai model (prompts/qa_utuh.md, lewat Yudistira).
"""

from __future__ import annotations

import re

# Label pembicara: "Pewawancara:", "Jas hujan:", "Anak:", juga di tengah baris sesudah kutipan ('… Ibu: "…"').
PEMBICARA = re.compile(r"(?:^|[\"'”’.!?]\s+)([A-Z][A-Za-z ]{1,24}):\s")
PENANYA = {"pewawancara", "wartawan", "reporter", "host", "penanya"}      # pertanyaannya selalu menunggu jawaban
PEMBUKA_IKLAN = re.compile(
    r"^\W*(?:(?:butuh|cari|mencari|lagi cari|sedang cari|mau|ingin|liburan ke|baru sampai|turun di)\b[^?,.]*\?"   # koma/titik = ucapan
    r"|(?:yuk|ayo|promo|solusi|jasa)\b)", re.I)


def teks_konsep(konsep: dict | None) -> str:
    if not konsep:
        return ""
    adegan = konsep.get("adegan") or []
    return " ".join(str(x) for x in [konsep.get("format_cerita"), konsep.get("ide"), konsep.get("hook"),
                                     konsep.get("punchline"), *adegan] if x)


def setia_konsep(d: dict, konsep: dict | None, judul_kerja: str = "") -> list[str]:
    """Naskah dari konsep tidak boleh menambah bentuk yang tidak ada di konsep (contoh gagal T53-05, 11 Des 2026: konsep chat
    dua sahabat menjadi wawancara). Tanpa konsep: tidak diperiksa."""
    if not konsep:
        return []
    err = []
    asal = f"{teks_konsep(konsep)} {judul_kerja}"
    if "wawancara" not in asal.lower():
        for b in d.get("struktur") or []:
            label = {x.strip().lower() for x in PEMBICARA.findall(" ".join(str(b.get("teks_layar") or "").split()))}
            if label & PENANYA:
                err.append(f"bagian {b.get('urutan')}: konsep bukan wawancara; jangan memakai pewawancara, tulis adegan konsep")
                break
    return err


def pembuka_iklan(hook: str) -> bool:
    return bool(PEMBUKA_IKLAN.match(" ".join((hook or "").split())))


def _pertanyaan_menggantung(struktur: list[dict]) -> list[tuple[int, str, bool]]:
    """(indeks, teks, sah_sebagai_punchline) tiap pertanyaan dialog yang tidak disusul jawaban."""
    hasil, menggantung = [], -2
    for i, b in enumerate(struktur):
        teks = " ".join(str(b.get("teks_layar") or "").split())
        label = PEMBICARA.findall(teks)
        if not label or not re.sub(r"[^\w?.!]+$", "", teks).endswith("?"):
            continue
        berikut = struktur[i + 1] if i + 1 < len(struktur) else None
        jawab = PEMBICARA.findall(" ".join(str((berikut or {}).get("teks_layar") or "").split()))
        if berikut is None or berikut.get("peran") == "cta" or (jawab and jawab[0].strip().lower() == label[-1].strip().lower()):
            sah = (all(x.get("peran") == "cta" for x in struktur[i + 1:]) and menggantung != i - 1
                   and label[-1].strip().lower() not in PENANYA)
            menggantung = i
            hasil.append((i, teks, sah))
    return hasil


def punchline_tanya(struktur: list[dict]) -> list[str]:
    """Teks baris yang pertanyaannya sah sebagai punchline (diberitahukan ke penilai model)."""
    return [teks for _, teks, sah in _pertanyaan_menggantung(struktur) if sah]


def dialog_tak_terjawab(struktur: list[dict]) -> list[str]:
    """Baris berlabel pembicara yang berakhir tanda tanya tetapi tidak disusul jawaban: tidak ada baris lagi, disusul CTA,
    atau disusul pembicara yang sama. Baris tanpa label sesudahnya dianggap jawaban (aksi atau narasi).
    Pertanyaan sebagai punchline sah (keputusan operator 2026-12-08): baris cerita terakhir sebelum CTA, bukan pertanyaan
    pewawancara, dan tidak menumpuk di atas pertanyaan lain yang juga menggantung."""
    return [f"bagian {i + 1}: pertanyaan dialog tidak dijawab ('{teks[:60]}'); tulis jawabannya di bagian sesudahnya"
            for i, teks, sah in _pertanyaan_menggantung(struktur) if not sah]
