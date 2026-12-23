"""Jenis animasi video: 2D atau 3D (keputusan operator 18 Des 2026).

Video animasi dibagi dua jenis supaya tampilannya beragam: `2d` (gambar datar/kolase/tipografi) dan `3d` (adegan three.js dari
`racik/remotion/src/kit3d`, render --gl=vulkan). Jenisnya dipilih PROGRAM per konten, bukan Perencana:
1. permintaan admin di judul/catatan ("3D", "2D"), 2. pilihan yang sudah tersimpan di `data/tasks/<ID>/dimensi.txt`,
3. selang-seling: jenis yang lebih jarang dipakai di video animasi terakhir (seri: lawan dari yang terakhir).
Yang diatur hanya JENIS-nya; bentuk tokoh, perabot kos, dan benda lain dirancang bebas oleh Nakula.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JENIS = ("2d", "3d")
TIGA_D_RE = re.compile(r"\b3\s*[-]?\s*d\b|tiga\s+dimensi|three\.?js", re.I)
DUA_D_RE = re.compile(r"\b2\s*[-]?\s*d\b|dua\s+dimensi|\bflat\b|datar", re.I)
IMPOR_3D_RE = re.compile(r"""from\s+['"](\.\./\.\./kit3d|@remotion/three|@react-three/fiber|three)['"]""")


def diminta(teks: str | None) -> str | None:
    """Jenis yang diminta lewat teks (judul atau catatan admin); bila menyebut keduanya, tidak ada yang dianggap diminta."""
    tiga, dua = bool(TIGA_D_RE.search(teks or "")), bool(DUA_D_RE.search(teks or ""))
    return "3d" if tiga and not dua else "2d" if dua and not tiga else None


def jenis_video(task_id: str, root: Path = ROOT) -> str | None:
    """Jenis video yang SUDAH ada kodenya ('3d' bila mengimpor kit3d); None bila belum ada kode."""
    folder = root / "racik" / "remotion" / "src" / "videos" / task_id
    kode = [f for f in folder.glob("*.ts*")] if folder.is_dir() else []
    if not kode:
        return None
    return "3d" if any(IMPOR_3D_RE.search(f.read_text(encoding="utf-8", errors="replace")) for f in kode) else "2d"


def riwayat(tugas: list, id_ini: str | None = None, root: Path = ROOT) -> list[str]:
    """Jenis video animasi yang sudah dibuat, urut jadwal (konten tanpa kode video atau dibatalkan dilewati)."""
    urut = sorted((t for t in tugas if t.id != id_ini and t.status.value != "Dibatalkan"),
                  key=lambda t: (t.tanggal_tayang or "", t.jam_tayang or ""))
    return [j for t in urut if (j := jenis_video(t.id, root))]


def pilih(terakhir: list[str]) -> str:
    """Jenis yang lebih jarang di 6 video animasi terakhir; seri → lawan dari yang terakhir; belum ada riwayat → 2d."""
    baru = terakhir[-6:]
    d2, d3 = baru.count("2d"), baru.count("3d")
    if d2 != d3:
        return "2d" if d2 < d3 else "3d"
    return "3d" if baru and baru[-1] == "2d" else "2d"


def untuk(task_id: str, root: Path, terakhir: list[str], *, teks: str = "") -> str:
    """Jenis konten ini: permintaan admin > pilihan tersimpan > kode yang sudah ada > dipilihkan program (lalu disimpan)."""
    f = root / "data" / "tasks" / task_id / "dimensi.txt"
    tersimpan = f.read_text(encoding="utf-8").strip() if f.exists() else ""
    jenis = diminta(teks) or (tersimpan if tersimpan in JENIS else None) or jenis_video(task_id, root) or pilih(terakhir)
    if tersimpan != jenis:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(jenis + "\n", encoding="utf-8")
    return jenis


BLOK = {
    "2d": (
        "## Jenis animasi untuk konten ini: 2D\n"
        "Gambar datar: bentuk vektor, kolase, garis, tipografi bergerak, peta, diagram (kit 2D `../../kit` boleh dipakai, tidak wajib). "
        "Tanpa `kit3d`/`three`.\n"
    ),
    "3d": (
        "## Jenis animasi untuk konten ini: 3D\n"
        "Rancang adegan 3D dengan `../../kit3d` (three.js / `@react-three/fiber`): ruang berkedalaman, kamera bergerak (dolly, orbit, "
        "dorong masuk), benda bergerak di ruang, pencahayaan toon. Resep tetap menentukan NADA (ritme, caption, hook, CTA); bila resep "
        "menyebut komponen 2D (Stickman, kertas), terjemahkan gagasannya ke 3D, jangan memaksa tampilan datar. Aturan 3D: satu "
        "`Panggung3D` per `Adegan`, teks 2D di luar kanvas, `useFrame` dilarang, `@react-three/postprocessing` tidak jalan; cek `stills` dulu.\n"
    ),
}
BEBAS = (
    "**Bentuk benda bebas.** Galon, kompor, motor, rumah, orang, dan benda lain TIDAK harus memakai bentuk bawaan kit (`Motor`, "
    "`Motor3D`, `Helm3D`, dst.): rancang ulang dengan proporsi, sudut, gaya, dan peran sendiri (dibesar-besarkan, disederhanakan, "
    "low-poly, siluet, sebagian saja, atau diwakili benda lain). Yang dijaga hanya: terbaca jelas sebagai bendanya, tidak melayang "
    "atau menembus, dan sejalan dengan yang diucapkan.\n"
)


def blok_prompt(jenis: str) -> str:
    return "\n" + BLOK[jenis] + BEBAS
