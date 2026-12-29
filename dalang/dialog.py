"""Naskah dialog: siapa mengucapkan apa di `narasi.txt`.

Satu baris satu ucapan: `Ujang: Tenang, saya yakin.` atau dengan gaya, `Euis (panik): Pak Dudung di depan!`. Baris tanpa nama
diucapkan narator. Baris kosong = jeda lebih panjang; baris `(jeda 9)` = hening 9 detik, mis. untuk potongan lagu. Naskah tanpa nama tokoh sama sekali tetap narasi biasa (satu suara).
Nama dikenali dari config/tokoh.yaml. Suaranya dibuat racik/racik/dialog.py.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SAPAAN = {"mang", "pak", "bi", "kang", "juragan", "si", "bu"}
KUTIP = re.compile(r"[\"“”]")
DIAM = re.compile(r"^\(\s*jeda\s+(\d+(?:[.,]\d+)?)\s*(?:detik|dtk)?\s*\)$", re.I)
MAKS_DIAM = 12.0
LABEL = re.compile(r"^\s*([A-Z][\w-]*(?: [A-Z][\w-]*){0,2})\s*(?:\([^)\n]*\))?\s*:\s")


@dataclass
class Baris:
    teks: str
    tokoh: str = ""             # id di tokoh.yaml; kosong = narator
    nama: str = ""              # nama panggilan untuk label dan pesan
    gaya: str = ""
    aktif: bool = True
    jeda: bool = False          # didahului baris kosong
    diam: float = 0.0           # didahului `(jeda N)`: hening N detik


def _tokoh(root: Path) -> list[dict]:
    try:
        d = yaml.safe_load((root / "config" / "tokoh.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return []
    return [t for t in d.get("tokoh") or [] if isinstance(t, dict) and t.get("nama")]


def panggilan(nama: str) -> str:
    """"Ujang Yakin" → "Ujang"; "Mang Galon" tetap; "Ujang 2045" tetap (supaya tidak tertukar dengan Ujang)."""
    kata = nama.split()
    return nama if len(kata) < 2 or kata[0].lower() in SAPAAN or kata[1].isdigit() else kata[0]


def daftar_nama(root: Path = ROOT) -> dict[str, dict]:
    """Semua sebutan (huruf kecil) → tokoh."""
    hasil: dict[str, dict] = {"narator": {}}
    for t in _tokoh(root):
        kata = t["nama"].split()
        sebutan = [t["nama"], panggilan(t["nama"]), str(t.get("id", ""))]
        if len(kata) == 2 and kata[0].lower() in SAPAAN:
            sebutan.append(kata[1])
        for s in sebutan:
            if s:
                hasil.setdefault(s.lower(), t)
    return hasil


def _pola(nama: dict[str, dict]) -> re.Pattern:
    alt = "|".join(re.escape(n).replace(r"\ ", r"\s+") for n in sorted(nama, key=len, reverse=True))
    return re.compile(rf"(?:^|(?<=\s)|(?<=[\"”]))({alt})\s*(?:\(([^)\n]*)\))?\s*:\s*", re.I)


def _potong(baris: str, pola: re.Pattern) -> list[tuple[str, str, str]]:
    """Satu baris → [(sebutan, gaya, teks)]. Beberapa ucapan dalam satu baris (naskah dari chat) dipisah."""
    tanda, awal_tokoh = [], bool(pola.match(baris))
    for m in pola.finditer(baris):
        sebelum = baris[:m.start()].rstrip()
        if awal_tokoh or not sebelum or sebelum[-1] in ".!?…\"”'’":
            tanda.append(m)
    if not tanda:
        return [("", "", baris)]
    hasil = [("", "", baris[:tanda[0].start()])] if baris[:tanda[0].start()].strip() else []
    for i, m in enumerate(tanda):
        akhir = tanda[i + 1].start() if i + 1 < len(tanda) else len(baris)
        hasil.append((" ".join(m[1].lower().split()), " ".join((m[2] or "").lower().split()), baris[m.end():akhir]))
    return hasil


def pecah(teks: str, root: Path = ROOT) -> list[Baris]:
    nama = daftar_nama(root)
    pola, hasil, kosong, diam = _pola(nama), [], False, 0.0
    for mentah in (teks or "").replace("\r", "").split("\n"):
        mentah = " ".join(mentah.split())
        if not mentah:
            kosong = bool(hasil)
            continue
        if m := DIAM.match(mentah):
            diam = min(MAKS_DIAM, float(m[1].replace(",", "."))) if hasil else 0.0
            continue
        for sebutan, gaya, isi in _potong(mentah, pola):
            t = nama.get(sebutan) or {}
            isi = " ".join((KUTIP.sub("", isi) if t else isi).split())
            if not isi:
                continue
            hasil.append(Baris(isi, str(t.get("id", "")), panggilan(t["nama"]) if t else "", gaya if t else "",
                               t.get("status", "aktif") == "aktif", kosong, diam))
            kosong, diam = False, 0.0
    return hasil


def ada_dialog(teks: str, root: Path = ROOT) -> bool:
    return any(b.tokoh for b in pecah(teks, root))


def ucapan(teks: str, root: Path = ROOT) -> str:
    """Hanya yang terdengar: tanpa nama tokoh dan gaya. Untuk hitungan kata, durasi, dan pemeriksaan fakta."""
    return " ".join(b.teks for b in pecah(teks, root))


def rapikan(teks: str, root: Path = ROOT) -> str:
    """Spasi dirapikan. Dialog tetap satu baris per ucapan; narasi biasa menjadi satu paragraf seperti sebelumnya."""
    baris = pecah(teks, root)
    if not any(b.tokoh for b in baris):
        return " ".join((teks or "").split())
    return "\n".join(("\n" if b.jeda else "") + (f"(jeda {b.diam:g})\n" if b.diam else "") + (f"{b.nama}{f' ({b.gaya})' if b.gaya else ''}: " if b.tokoh else "") + b.teks for b in baris)


def masalah(teks: str, root: Path = ROOT) -> list[str]:
    """Yang membuat dialog tidak bisa disuarakan: tokoh belum aktif, atau nama salah ketik (akan terbaca narator)."""
    import difflib

    baris = pecah(teks, root)
    if not any(b.tokoh for b in baris):
        return []
    dikenal, hasil = list(daftar_nama(root)), []
    for b in baris:
        if b.tokoh and not b.aktif:
            hasil.append(f"{b.nama} belum aktif di config/tokoh.yaml")
        elif not b.tokoh and (m := LABEL.match(b.teks)) and (mirip := difflib.get_close_matches(m[1].lower(), dikenal, 1, 0.7)):
            hasil.append(f"nama \"{m[1]}\" tidak dikenal, mungkin maksudnya \"{mirip[0].title()}\"")
    return list(dict.fromkeys(hasil))
