"""Riwayat naskah untuk mencegah pengulangan (keputusan operator 2026-12-03).

Hook dan susunan video yang sudah muncul lebih dari 2 kali dalam 3 minggu dikunci. Tokoh, latar, dan kalimat khas boleh
berulang (itu yang membuat akun dikenali); yang harus baru adalah leluconnya.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import yaml

from dalang import tema

ROOT = Path(__file__).resolve().parent.parent
MINGGU_MUNDUR = 3
BATAS = 2                                           # hook/susunan: muncul lebih dari ini = dikunci
STRUKTUR_FORMAT = {"reels_broll", "before_after"}    # format lain terlalu pendek untuk punya banyak variasi susunan

def teks_konten(d: dict) -> str:
    """Yang sampai ke penonton: hook, teks layar, narasi, caption, CTA. Hashtag dan deskripsi visual tidak dihitung."""
    bagian = [d.get("hook"), d.get("naskah_bicara"), d.get("caption"), d.get("cta")]
    for b in d.get("struktur") or []:
        bagian += [b.get("teks_layar"), b.get("isi"), b.get("coret")]       # isi dan coret halaman carousel ikut tampil
    return ".\n".join(str(x) for x in bagian if x)


def kunci_hook(hook: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (hook or "").lower()))


def kunci_struktur(d: dict) -> str:
    return "-".join(str(b.get("peran", "")) for b in d.get("struktur") or [])


def _senin(minggu: str) -> date | None:
    try:
        tahun, nomor = minggu.split("-W")
        return date.fromisocalendar(int(tahun), int(nomor), 1)
    except ValueError:
        return None


def baca(root: Path, minggu: str, kecuali: str = "") -> list[dict]:
    """Naskah di minggu `minggu` dan 3 minggu sebelumnya (tanpa tugas `kecuali` dan konten Dibatalkan)."""
    from dalang.board import Board
    from dalang.schemas import Status

    acuan = _senin(minggu)
    if acuan is None or not (root / "data" / "board.csv").exists():
        return []
    awal = acuan - timedelta(weeks=MINGGU_MUNDUR)
    out = []
    for t in Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").list():
        senin = _senin(t.minggu)
        if t.id == kecuali or t.status == Status.dibatalkan or senin is None or not awal <= senin <= acuan:
            continue
        try:
            d = json.loads((root / "data" / "tasks" / t.id / "kreatif.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out.append({"id": t.id, "pilar": t.pilar.value, "format": t.format.value, "hook": kunci_hook(d.get("hook", "")),
                    "struktur": kunci_struktur(d), "tema": sorted(tema.naskah(d, root))})
    return out


def terkunci(riwayat: list[dict]) -> dict[str, set[str]]:
    """Hook dan struktur (format video) yang sudah muncul lebih dari BATAS kali."""
    lebih = lambda c: {x for x, n in c.items() if x and n > BATAS}
    return {"hook": lebih(Counter(r["hook"] for r in riwayat)),
            "struktur": lebih(Counter(r["struktur"] for r in riwayat if r["format"] in STRUKTUR_FORMAT))}


def hook_lama(root: Path, kecuali: str = "") -> set[str]:
    """Semua hook yang sudah pernah ada: naskah lama dan bank pola config/hooks.yaml. Konsep baru tidak boleh memakainya."""
    out = set()
    for p in (root / "data" / "tasks").glob("T??-??/kreatif.json"):
        if p.parent.name != kecuali:
            try:
                out.add(kunci_hook(json.loads(p.read_text(encoding="utf-8")).get("hook", "")))
            except (OSError, ValueError, AttributeError):
                continue
    try:
        bank = yaml.safe_load((root / "config" / "hooks.yaml").read_text(encoding="utf-8")) or {}
        out |= {kunci_hook(h.get("text", "")) for daftar in bank.values() for h in daftar}
    except (OSError, yaml.YAMLError, AttributeError, TypeError):
        pass
    return out - {""}


SUNDA_RE = re.compile(r"\b(?:euy|atuh|mah|pisan|teh|tong|hariwang|kumaha|ulah|hayu|mangga|punten|nuhun|geura|wae|oge)\b", re.I)
MAKS_SUNDA = 4
_KATA_SAMBUNG = {"yang", "dan", "di", "ke", "itu", "ini", "aku", "kamu", "baru", "pas", "eh", "padahal", "malah", "buat", "sama"}


def cek_gaya(d: dict) -> list[str]:
    """Logat Sunda sebatas bumbu (MAKS_SUNDA) supaya penonton luar Jawa Barat tetap paham, dan tidak ada baris layar yang hanya mengulang baris lain."""
    err = []
    layar = [str(b.get("teks_layar") or "") for b in d.get("struktur") or []]
    # hook, teks layar yang bukan salinan hook, narasi, caption tanpa baris pertama (= hook)
    caption = "\n".join(str(d.get("caption") or "").splitlines()[1:])
    teks = " ".join([str(d.get("hook") or ""), *layar[1:], str(d.get("naskah_bicara") or ""), caption])
    sunda = SUNDA_RE.findall(teks)
    if len(sunda) > MAKS_SUNDA:
        err.append(f"logat Sunda maks {MAKS_SUNDA} sentuhan per naskah; sekarang {len(sunda)} ({', '.join(sunda)})")
    kata = [{w for w in re.findall(r"[a-z]{3,}", t.lower()) if w not in _KATA_SAMBUNG} for t in layar]
    for i in range(1, len(kata)):
        for j in range(i):
            kecil = min(len(kata[i]), len(kata[j]))
            if kecil >= 3 and len(kata[i] & kata[j]) / kecil >= 0.7:
                err.append(f"teks layar bagian {i + 1} mengulang bagian {j + 1}; punchline harus membawa hal baru")
    return err


def periksa(d: dict, format_: str, root: Path, minggu: str, kecuali: str = "") -> list[str]:
    """Pelanggaran aturan anti-pengulangan untuk satu naskah (kosong = aman)."""
    err = []
    kunci = terkunci(baca(root, minggu, kecuali))
    if kunci_hook(d.get("hook", "")) in kunci["hook"]:
        err.append(f"hook '{d.get('hook')}' terkunci (sudah dipakai lebih dari {BATAS} kali); buat hook yang benar-benar lain")
    if format_ in STRUKTUR_FORMAT and kunci_struktur(d) in kunci["struktur"]:
        err.append(f"struktur '{kunci_struktur(d)}' terkunci (terlalu sering); ubah urutan atau jumlah peran")
    return err
