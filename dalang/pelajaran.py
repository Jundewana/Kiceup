"""Putaran belajar: keputusan operator → pelajaran pendek per agen → disetujui operator → disisipkan ke prompt agen.

Bahan hanya dibaca dari log (catatan revisi admin, konten dibatalkan, naskah yang ditolak). Model merangkum jadi usulan; tidak ada
usulan yang dipakai sebelum operator menyetujuinya (`dalang pelajaran setujui`). Satu berkas: data/pelajaran.yaml.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
AGEN = ("kreatif", "perencana", "racik", "riset")
DIPAKAI = {"kreatif", "racik"}     #agen yang promptnya sudah membaca pelajaran aktif; sisanya tersimpan menunggu disambungkan
MAKS_AKTIF = 12                    # per agen: prompt tetap ringkas, yang terbaru diutamakan
MAKS_TEKS = 160
MAKS_BAHAN = 60

_BOARD_RE = re.compile(r"^\S+ \S+\s+(T\d\d-\d\d) .*?oleh=(\S+) catatan='(.*)'")
_ANTREAN_RE = re.compile(r"^naskah-(T\d\d-\d\d): gagal Naskah ditolak: (.+)$")


class PelajaranGagal(Exception):
    pass


def _berkas(root: Path) -> Path:
    return root / "data" / "pelajaran.yaml"


def baca(root: Path = ROOT) -> list[dict]:
    try:
        d = yaml.safe_load(_berkas(root).read_text(encoding="utf-8")) or {}
    except OSError:
        return []
    return list(d.get("pelajaran") or [])


def _tulis(daftar: list[dict], root: Path) -> None:
    f = _berkas(root)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("# Pelajaran dari keputusan operator. status: usulan | aktif | ditolak. Ubah lewat `dalang pelajaran`.\n"
                 + yaml.safe_dump({"pelajaran": daftar}, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")


def aktif(agen: str, root: Path = ROOT) -> list[str]:
    return [p["teks"] for p in baca(root) if p.get("agen") == agen and p.get("status") == "aktif"][-MAKS_AKTIF:]


def blok(agen: str, root: Path = ROOT) -> str:
    """Bagian prompt berisi pelajaran aktif agen ini ("" bila belum ada, jadi prompt tidak berubah)."""
    daftar = aktif(agen, root)
    if not daftar:
        return ""
    return ("\n\n## PELAJARAN DARI OPERATOR (sudah disetujui; ikuti selama tidak bertentangan dengan aturan teknis, fakta, dan larangan)\n"
            + "\n".join(f"- {x}" for x in daftar))


def _sah(agen: str, teks: str) -> tuple[str, str]:
    agen, teks = str(agen or "").strip().lower(), " ".join(str(teks or "").split())
    if agen not in AGEN:
        raise PelajaranGagal(f"agen tidak dikenal: {agen!r} (pilihan: {', '.join(AGEN)})")
    if not teks or len(teks) > MAKS_TEKS:
        raise PelajaranGagal(f"tulis satu kalimat, maksimal {MAKS_TEKS} karakter (sekarang {len(teks)}).")
    return agen, teks


def cari(pid: str, root: Path = ROOT) -> dict:
    """Satu pelajaran yang belum dihapus; huruf besar/kecil ID tidak dibedakan (ketikan dari ponsel)."""
    p = next((p for p in baca(root) if str(p.get("id", "")).lower() == str(pid or "").strip().lower() and p.get("status") != "dihapus"), None)
    if p is None:
        raise PelajaranGagal(f"pelajaran {pid!r} tidak ada; lihat daftar pelajaran.")
    return p


def ubah(pid: str, root: Path = ROOT, *, teks: str | None = None, agen: str | None = None) -> dict:
    """Ubah kalimat atau agen sasaran; ID dan status tetap (jadi usulan asalnya tidak muncul lagi)."""
    lama = cari(pid, root)
    agen, teks = _sah(agen if agen is not None else lama["agen"], teks if teks is not None else lama["teks"])
    daftar = baca(root)
    for p in daftar:
        if p.get("id") == lama["id"]:
            p.update(agen=agen, teks=teks, diubah=date.today().isoformat())
            _tulis(daftar, root)
            return p
    raise PelajaranGagal(f"pelajaran {pid!r} tidak ada.")


def tambah(agen: str, teks: str, root: Path = ROOT) -> dict:
    """Pelajaran yang ditulis operator sendiri: langsung aktif (tidak perlu disetujui dua kali)."""
    agen, teks = _sah(agen, teks)
    daftar = [p for p in baca(root) if p.get("id") != _id(agen, teks) and _id(p.get("agen", ""), p.get("teks", "")) != _id(agen, teks)]
    baru ={"id": _id(agen, teks), "agen": agen, "teks": teks, "status": "aktif", "tanggal": date.today().isoformat(),
            "bukti": ["ditulis operator"]}
    _tulis(daftar + [baru], root)
    return baru


def _baris(p: Path) -> list[str]:
    try:
        return p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []


def kumpulkan(root: Path = ROOT) -> list[dict]:
    """[{no, id, jenis, teks}] dari log, tanpa duplikat, terbaru paling akhir."""
    bahan: list[tuple[str, str, str]] = []
    for b in _baris(root / "data" / "logs" / "board.log"):
        m = _BOARD_RE.match(b)
        if not m:
            continue
        tid, oleh, catatan = m.groups()
        if catatan.startswith(("revisi admin:", "revisi operator:")):
            bahan.append((tid, "revisi_admin", catatan.split(":", 1)[1].strip()))
        elif "→ Dibatalkan" in b and oleh.startswith(("admin", "operator")):
            bahan.append((tid, "dibatalkan", catatan))
    for b in _baris(root / "data" / "logs" / "antrean.log"):
        if m := _ANTREAN_RE.match(b):
            bahan.append((m.group(1), "pemeriksa_menolak", m.group(2)))
    unik, lihat = [], set()
    for tid, jenis, teks in bahan:
        kunci = (jenis, " ".join(teks.lower().split()))
        if teks and kunci not in lihat:
            lihat.add(kunci)
            unik.append((tid, jenis, " ".join(teks.split())[:300]))
    return [{"no": f"B{i}", "id": t, "jenis": j, "teks": x} for i, (t, j, x) in enumerate(unik[-MAKS_BAHAN:], 1)]


def _id(agen: str, teks: str) -> str:
    return "P" + hashlib.sha256(f"{agen}|{' '.join(teks.lower().split())}".encode()).hexdigest()[:6]


def usulkan(client=None, root: Path = ROOT) -> list[dict]:
    """Rangkum bahan jadi usulan baru (status `usulan`). Yang sudah ada (apa pun statusnya) tidak ditambahkan lagi."""
    from dalang.llm import LLMClient, LLMError, extract_json, models_for

    bahan = kumpulkan(root)
    if not bahan:
        return []
    p = root / "prompts" / "pelajaran.md"
    sistem = (p if p.exists() else ROOT / "prompts" / "pelajaran.md").read_text(encoding="utf-8")
    lama = baca(root)
    isi = "## BAHAN (data)\n" + "\n".join(f"{b['no']} [{b['jenis']}] {b['teks']}" for b in bahan)
    isi += "\n\n## PELAJARAN YANG SUDAH ADA\n" + ("\n".join(f"- ({x['agen']}) {x['teks']}" for x in lama) or "- (belum ada)")
    # yang sudah ada (termasuk dihapus/ditolak) tetap diperlihatkan ke perangkum supaya tidak diusulkan ulang
    # Merangkum butuh penalaran lebih daripada model ringan bawaan: Groq gpt-oss dulu, cadangan model bawaan agen.
    client = client or LLMClient("pelajaran", root=root, temperature=0.2, use_cache=False,
                                 models=["groq/openai/gpt-oss-120b", *models_for("pelajaran")])
    try:
        data = extract_json(client.complete([{"role": "system", "content": sistem}, {"role": "user", "content": isi}]))
        calon = data["pelajaran"]
        if not isinstance(calon, list):
            raise TypeError("pelajaran bukan daftar")
    except (LLMError, ValueError, KeyError, TypeError) as e:
        raise PelajaranGagal(f"usulan pelajaran tidak terbaca: {str(e)[:200]}") from None
    per_no = {b["no"]: b for b in bahan}
    sudah = {x["id"] for x in lama}
    baru = []
    for c in calon:
        if not isinstance(c, dict):
            continue
        agen, teks = str(c.get("agen", "")), " ".join(str(c.get("teks", "")).split())
        bukti = [per_no[n] for n in c.get("bukti") or [] if n in per_no]
        if agen not in AGEN or not teks or len(teks) > MAKS_TEKS or not bukti or _id(agen, teks) in sudah:
            continue
        sudah.add(_id(agen, teks))
        baru.append({"id": _id(agen, teks), "agen": agen, "teks": teks, "status": "usulan", "tanggal": date.today().isoformat(),
                     "bukti": [f"{b['id']} [{b['jenis']}] {b['teks'][:140]}" for b in bukti[:4]]})
    if baru:
        _tulis(lama + baru, root)
    return baru


def putuskan(pid: str, status: str, root: Path = ROOT) -> dict:
    """Operator memutuskan: `aktif` (dipakai), `ditolak` (tidak diusulkan lagi), kembali `usulan`, atau `dihapus` (hilang dari
    daftar dan tidak diusulkan lagi; barisnya tetap disimpan justru supaya tidak muncul kembali)."""
    pid = cari(pid, root)["id"]
    if status not in ("aktif", "ditolak", "usulan", "dihapus"):
        raise PelajaranGagal(f"status tidak dikenal: {status!r}")
    daftar = baca(root)
    for p in daftar:
        if p.get("id") == pid:
            p["status"] = status
            _tulis(daftar, root)
            return p
    raise PelajaranGagal(f"pelajaran {pid!r} tidak ada; lihat `dalang pelajaran daftar`.")
