"""Jenis animasi video: 3D (keputusan operator 29 Des 2026: semua video baru 3D), 2D hanya bila diminta.

Dua jenis yang dikenal: `2d` (gambar datar/kolase/tipografi) dan `3d` (adegan three.js dari
`racik/remotion/src/kit3d`, render --gl=vulkan). Jenisnya dipilih PROGRAM per konten, bukan Perencana:
1. permintaan admin di judul/catatan ("3D", "2D"), 2. pilihan yang sudah tersimpan di `data/tasks/<ID>/dimensi.txt`,
3. `jenis_animasi` di config/produksi.yaml: `3d` (bawaan), `2d`, atau `selang` (yang lebih jarang dipakai di video terakhir).
Yang diatur hanya JENIS-nya; bentuk tokoh, perabot kos, dan benda lain dirancang bebas oleh Nakula.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
JENIS = ("2d", "3d")
TIGA_D_RE = re.compile(r"\b3\s*[-]?\s*d\b|tiga\s+dimensi|three\.?js", re.I)
DUA_D_RE = re.compile(r"\b2\s*[-]?\s*d\b|dua\s+dimensi|\b(?:gambar|animasi|gaya|desain)\s+(?:datar|flat)\b|\bflat\s+design\b", re.I)
IMPOR_3D_RE = re.compile(r"""from\s+['"](\.\./\.\./kit3d|@remotion/three|@react-three/fiber|three)['"]""")
KERANGKA_RE = re.compile(r"export const Video: React\.FC = \(\) => null;")       # kerangka kosong dari revisi.daftarkan_video


def diminta(teks: str | None) -> str | None:
    """Jenis yang diminta lewat teks (judul atau catatan admin); bila menyebut keduanya, tidak ada yang dianggap diminta."""
    tiga, dua = bool(TIGA_D_RE.search(teks or "")), bool(DUA_D_RE.search(teks or ""))
    return "3d" if tiga and not dua else "2d" if dua and not tiga else None


def jenis_video(task_id: str, root: Path = ROOT) -> str | None:
    """Jenis video yang SUDAH ada kodenya ('3d' bila mengimpor kit3d); None bila belum ada kode (kerangka kosong tidak dihitung)."""
    folder = root / "racik" / "remotion" / "src" / "videos" / task_id
    kode = [isi for f in (folder.glob("*.ts*") if folder.is_dir() else [])
            if not KERANGKA_RE.search(isi := f.read_text(encoding="utf-8", errors="replace"))]
    if not kode:
        return None
    return "3d" if any(IMPOR_3D_RE.search(isi) for isi in kode) else "2d"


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


def bawaan(root: Path, terakhir: list[str]) -> str:
    """Jenis menurut config/produksi.yaml; berkas atau isinya tidak dikenal = 3d."""
    try:
        isi = str((yaml.safe_load((root / "config" / "produksi.yaml").read_text(encoding="utf-8")) or {}).get("jenis_animasi") or "3d").lower()
    except (OSError, AttributeError, yaml.YAMLError):
        isi = "3d"
    return pilih(terakhir) if isi == "selang" else isi if isi in JENIS else "3d"


def untuk(task_id: str, root: Path, terakhir: list[str], *, teks: str = "") -> str:
    """Jenis konten ini: permintaan admin > pilihan tersimpan > kode yang sudah ada > pengaturan (lalu disimpan)."""
    f = root / "data" / "tasks" / task_id / "dimensi.txt"
    tersimpan = f.read_text(encoding="utf-8").strip() if f.exists() else ""
    jenis = diminta(teks) or (tersimpan if tersimpan in JENIS else None) or jenis_video(task_id, root) or bawaan(root, terakhir)
    if tersimpan != jenis:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(jenis + "\n", encoding="utf-8")
    return jenis


def cek_jenis(task_id: str, root: Path, wajib: str | None) -> str:
    """Video yang harus 3D tetapi kodenya 2D ditolak sebelum dirender. Kosong = sesuai."""
    if wajib != "3d" or jenis_video(task_id, root) != "2d":
        return ""
    return ("Video ini harus 3D, tetapi kodenya 2D (tidak ada impor dari '../../kit3d'). Susun ulang adegannya dengan `PanggungSakedap` "
            "dan tokoh 3D menurut bagian \"3D\" di skill racik-animasi; gagasan, naskah, dan ritmenya tetap.")


BLOK = {
    "2d": (
        "## Jenis animasi untuk konten ini: 2D\n"
        "Gambar datar: bentuk vektor, kolase, garis, tipografi bergerak, peta, diagram (kit 2D `../../kit` boleh dipakai, tidak wajib). "
        "Tanpa `kit3d`/`three`.\n"
    ),
    "3d": (
        "## Jenis animasi untuk konten ini: 3D\n"
        "Bangun adegan dengan `../../kit3d`: `PanggungSakedap` (satu per `Adegan`), tempat `Kosan3D` atau `Gang3D`, tokoh `Ujang3D`, "
        "`Euis3D`, `MangGalon3D`, `PakDudung3D`, orang lewat `Warga3D`, dan `Kata3D` untuk satu kata besar di dalam ruang (kata tren, "
        "teriakan). Cara pakainya di skill racik-animasi, bagian \"3D\". Wajah dekat dan setinggi mata, minimal satu bidikan yang wajahnya "
        "memenuhi separuh layar; kamera selalu bergerak pelan atau berpindah; ganti sudut, ukuran, atau cahaya di tiap adegan. Resep tetap "
        "menentukan NADA (ritme, caption, hook, CTA); bila resep menyebut komponen 2D (Stickman, kertas), terjemahkan gagasannya ke 3D. "
        "Gambar penjelas (`Belah`, `Alur`, `Banding`, `GarisWaktu`) boleh ditaruh sebagai lapisan 2D di atas kanvas. Teks 2D di luar kanvas, "
        "`useFrame` dilarang, `@react-three/postprocessing` tidak jalan.\n"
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
