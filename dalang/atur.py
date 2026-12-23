"""Halaman Atur: admin meminta perubahan pengaturan dengan kalimat biasa, Claude mengusulkan, program memeriksa, admin menyetujui.

- Claude tanpa alat: hanya membaca isi berkas yang dikirim di sini dan membalas potongan teks pengganti (cari → ganti);
- hanya berkas di BERKAS yang bisa berubah. Akun unggah, jalur unggah, font, logo, fakta, prompt, dan .env tidak bisa disentuh;
- usulan diperiksa dulu (bentuk, tokoh, suara, porsi seri), lalu disimpan di data/atur/usulan.json. Berkas asli baru berubah sesudah admin
  menekan Terapkan, dan perubahan terakhir bisa diurungkan.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import secrets
import threading
from datetime import datetime
from pathlib import Path
from typing import Callable

import yaml

from dalang import claude_teks, dialog, revisi
from dalang.llm import LLMError, extract_json
from dalang.pendaftaran import tulis_teks, ulang
from dalang.schemas import Pilar

ROOT = Path(__file__).resolve().parent.parent
BERKAS = {"akun.yaml": "akun, gaya bahasa, warna, dan kalimat penutup", "tokoh.yaml": "tokoh cerita", "pillars.yaml": "seri, porsi, dan rubrik",
          "suara.yaml": "suara tokoh dan narator", "tema.yaml": "tema cerita yang tidak boleh terlalu sering", "hooks.yaml": "contoh kalimat pembuka"}
KUNCI_TETAP = ("akun_unggah", "jalur_unggah", "logo", "fonts")       # di akun.yaml; Claude tidak boleh mengubahnya
STATUS_TOKOH = ("aktif", "nanti", "pensiun")
MAKS_PESAN, MAKS_OBROLAN, MAKS_UBAH = 1500, 6, 40
SUARA_EDGE = ("id-ID-ArdiNeural", "id-ID-GadisNeural")
_kunci = threading.Lock()


class AturGagal(Exception):
    """Pesannya untuk admin."""


# ---------------------------------------------------------------- berkas
def _teks(p: Path) -> str:
    return p.read_bytes().decode("utf-8").replace("\r\n", "\n")


def _tulis(p: Path, teks: str) -> None:
    crlf = p.exists() and b"\r\n" in p.read_bytes()
    tulis_teks(p, teks.replace("\n", "\r\n") if crlf else teks)


def isi_sekarang(root: Path) -> dict[str, str]:
    return {n: _teks(root / "config" / n) for n in BERKAS if (root / "config" / n).is_file()}


def _sidik(teks: str) -> str:
    return hashlib.sha256(teks.encode()).hexdigest()


def _json(p: Path, bawaan):
    try:
        d = json.loads(ulang(lambda: p.read_text(encoding="utf-8")))
        return d if isinstance(d, type(bawaan)) else bawaan
    except (OSError, ValueError):
        return bawaan


def _folder(root: Path) -> Path:
    d = root / "data" / "atur"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------- pemeriksaan
def komponen_ada(root: Path) -> set[str]:
    """Nama komponen gambar tokoh yang benar-benar diekspor kit."""
    kit = root / "racik" / "remotion" / "src" / "kit" / "sakedap"
    try:
        nama = re.findall(r"export \* from '\./(\w+)'", (kit / "index.ts").read_text(encoding="utf-8"))
    except OSError:
        return set()
    return {n for n in nama if (kit / f"{n}.tsx").is_file()}


def _bentuk(lama, baru, jalur: str) -> list[str]:
    """Kunci yang sama harus tetap berjenis sama, supaya pembacanya tidak rusak."""
    angka = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    if lama is None or baru is None:
        return []
    if not (angka(lama) and angka(baru)) and type(lama) is not type(baru):
        return [f"{jalur}: jenis isinya berubah"]
    if isinstance(lama, dict):
        return [x for k in lama if k in baru for x in _bentuk(lama[k], baru[k], f"{jalur} › {k}")]
    return []


def _periksa_tokoh(d: dict, suara: dict, gambar: set[str]) -> list[str]:
    daftar, galat = d.get("tokoh"), []
    if not isinstance(daftar, list) or not all(isinstance(t, dict) for t in daftar):
        return ["tokoh.yaml: `tokoh` harus berupa daftar"]
    ids = [str(t.get("id") or "") for t in daftar]
    if len(set(ids)) != len(ids):
        galat.append("tokoh.yaml: ada id tokoh yang sama")
    sebutan = [dialog.panggilan(str(t.get("nama") or "")).lower() for t in daftar]
    if kembar := {s for s in sebutan if s and sebutan.count(s) > 1}:
        galat.append(f"tokoh.yaml: panggilan tokoh sama ({', '.join(sorted(kembar))}); dialog tidak tahu siapa yang bicara")
    for i, t in zip(ids, daftar):
        if not re.fullmatch(r"[a-z][a-z0-9]{1,19}", i):
            galat.append(f"tokoh.yaml: id '{i}' harus huruf kecil dan angka tanpa spasi")
        kosong = [k for k in ("nama", "sifat", "visual") if not str(t.get(k) or "").strip()]
        if kosong:
            galat.append(f"tokoh.yaml: {i} belum punya {', '.join(kosong)}")
        if t.get("status") not in STATUS_TOKOH:
            galat.append(f"tokoh.yaml: status {i} harus {', '.join(STATUS_TOKOH)}")
        if t.get("komponen") and t["komponen"] not in gambar:
            galat.append(f"tokoh.yaml: gambar `{t['komponen']}` untuk {i} belum ada")
        if t.get("status") == "aktif":
            if not t.get("komponen"):
                galat.append(f"{t.get('nama')} belum punya gambar, jadi statusnya harus `nanti` dulu; buat gambarnya di bagian Tokoh")
            if i not in suara:
                galat.append(f"{t.get('nama')} belum punya suara di suara.yaml")
    if not any(t.get("status") == "aktif" for t in daftar):
        galat.append("tokoh.yaml: harus ada paling sedikit satu tokoh aktif")
    return galat


def periksa_suara(i: str, r, root: Path) -> list[str]:
    if not isinstance(r, dict):
        return [f"suara.yaml: resep {i} tidak sah"]
    galat = []
    for nama, x in [("", r), *((f" ({g})", v) for g, v in (r.get("gaya") or {}).items() if isinstance(v, dict))]:
        try:
            if abs(float(x.get("semitone", 0))) > 2 or not 0.6 <= float(x.get("tempo", 1)) <= 1.6:
                galat.append(f"suara.yaml: {i}{nama}: semitone paling banyak 2 dan tempo 0,6 sampai 1,6")
        except (TypeError, ValueError):
            galat.append(f"suara.yaml: {i}{nama}: semitone dan tempo harus angka")
        edge = x.get("edge")
        if edge is not None and (not isinstance(edge, dict) or edge.get("suara") not in SUARA_EDGE
                                 or not re.fullmatch(r"[+-]\d{1,2}%", str(edge.get("rate", "+0%")))
                                 or not re.fullmatch(r"[+-]\d{1,2}Hz", str(edge.get("pitch", "+0Hz")))):
            galat.append(f"suara.yaml: {i}{nama}: suara cadangan `edge` tidak sah")
    if not r.get("suara") or not isinstance(r.get("edge"), dict):
        galat.append(f"suara.yaml: {i} butuh `suara` dan `edge`")
    if r.get("bahasa") not in ("id", "en"):
        galat.append(f"suara.yaml: bahasa arahan {i} harus id atau en")
    dasar = (root / "racik" / "assets" / "suara_tokoh").resolve()
    for k in r.get("khas") or []:
        rek = k.get("rekaman") if isinstance(k, dict) else None
        if rek and ((root / str(rek)).resolve().parent != dasar or not (root / str(rek)).is_file()):
            galat.append(f"suara.yaml: rekaman {rek} tidak ada")
    return galat


def _periksa_seri(d: dict) -> list[str]:
    if set(d) != {p.value for p in Pilar}:
        return ["pillars.yaml: keempat seri (skit, fakta, lore, selingan) harus tetap ada, tanpa tambahan"]
    galat = []
    try:
        porsi = {k: float(v["porsi_target"]) for k, v in d.items()}
        minimal = {k: float(v.get("porsi_minimal") or 0) for k, v in d.items()}
    except (KeyError, TypeError, ValueError, AttributeError):
        return ["pillars.yaml: porsi_target tiap seri harus angka"]
    if abs(sum(porsi.values()) - 1) > 0.011 or min(porsi.values()) < 0:
        galat.append(f"pillars.yaml: jumlah porsi_target harus 1 (sekarang {sum(porsi.values()):.2f})")
    if any(minimal[k] > porsi[k] + 1e-9 for k in d):
        galat.append("pillars.yaml: porsi_minimal tidak boleh lebih besar dari porsi_target")
    rubrik = d["selingan"].get("rubrik")
    if not isinstance(rubrik, dict) or not all(isinstance(v, dict) and v.get("nama") and v.get("isi") and v.get("cara") for v in rubrik.values()):
        galat.append("pillars.yaml: tiap rubrik butuh nama, isi, dan cara")
    elif not all(re.fullmatch(r"[\w\-]+", str(k)) for k in rubrik):
        galat.append("pillars.yaml: kunci rubrik hanya huruf, angka, dan tanda hubung")
    elif porsi["selingan"] > 0 and not any(v.get("aktif") for v in rubrik.values()):
        galat.append("pillars.yaml: paling sedikit satu rubrik selingan harus aktif")
    return galat


def periksa(lama: dict[str, str], baru: dict[str, str], root: Path) -> list[str]:
    """Alasan menolak usulan (kosong = aman dipakai). `baru` memuat semua berkas, termasuk yang tidak berubah."""
    d, dl, galat = {}, {}, []
    for n, teks in baru.items():
        try:
            d[n], dl[n] = yaml.safe_load(teks), yaml.safe_load(lama[n])
        except yaml.YAMLError as e:
            galat.append(f"{n}: penulisannya rusak ({str(getattr(e, 'problem', '') or 'YAML tidak sah')})")
            continue
        if not isinstance(d[n], dict):
            galat.append(f"{n}: isinya harus pasangan kunci dan nilai")
    if galat:
        return galat
    for n in d:
        galat += _bentuk(dl[n], d[n], n)
        if n not in ("tema.yaml", "pillars.yaml") and (hilang := set(dl[n]) - set(d[n])):
            galat.append(f"{n}: bagian {', '.join(sorted(map(str, hilang)))} hilang")
    if "akun.yaml" in d and any(d["akun.yaml"].get(k) != dl["akun.yaml"].get(k) for k in KUNCI_TETAP):
        galat.append("akun.yaml: akun unggah, jalur unggah, logo, dan font tidak diubah dari sini")
    if "akun.yaml" in d and not all(re.fullmatch(r"#[0-9A-Fa-f]{6}", str(w)) for w in (d["akun.yaml"].get("colors") or {}).values()):
        galat.append("akun.yaml: warna harus berbentuk #RRGGBB")
    if galat:
        return galat
    suara = (d.get("suara.yaml") or {}).get("tokoh") or {}
    if "tokoh.yaml" in d:
        galat += _periksa_tokoh(d["tokoh.yaml"], suara, komponen_ada(root))
    galat += [x for i, r in suara.items() for x in periksa_suara(str(i), r, root)]
    if "pillars.yaml" in d:
        galat += _periksa_seri(d["pillars.yaml"])
    for k, pola in (d.get("tema.yaml") or {}).items():
        try:
            [re.compile(x) for x in pola]
        except (re.error, TypeError):
            galat.append(f"tema.yaml: pola tema {k} tidak sah")
    for k, isi in (d.get("hooks.yaml") or {}).items():
        teks = [h.get("text") if isinstance(h, dict) else None for h in isi or []]
        if any(not isinstance(x, str) or len(x) > 28 or len(x.split()) > 5 for x in teks):
            galat.append(f"hooks.yaml: pembuka {k} paling panjang 5 kata dan 28 huruf")
    return galat


def terapkan_ubah(isi: dict[str, str], ubah) -> dict[str, str]:
    """Ganti potongan teks. Tiap `cari` harus ada tepat sekali; berkas di luar daftar ditolak."""
    if not isinstance(ubah, list) or len(ubah) > MAKS_UBAH:
        raise AturGagal("usulannya tidak berbentuk daftar perubahan yang wajar")
    baru = dict(isi)
    for u in ubah:
        berkas = str(u.get("berkas") or "").replace("config/", "") if isinstance(u, dict) else ""
        if berkas not in baru:
            raise AturGagal(f"berkas '{berkas or '?'}' tidak boleh diubah dari sini")
        cari, ganti = u.get("cari"), u.get("ganti")
        if not isinstance(cari, str) or not isinstance(ganti, str) or not cari.strip():
            raise AturGagal(f"perubahan untuk {berkas} tidak lengkap")
        cari, ganti = cari.replace("\r\n", "\n"), ganti.replace("\r\n", "\n")
        if (n := baru[berkas].count(cari)) != 1:
            raise AturGagal(f"potongan `{cari.strip()[:60]}` ada {n} kali di {berkas}, harus tepat sekali")
        baru[berkas] = baru[berkas].replace(cari, ganti)
    return baru


def beda(lama: str, baru: str) -> list[dict]:
    """[{jenis: tambah|hapus|tetap|sela, teks}] untuk ditampilkan."""
    jenis = {"+": "tambah", "-": "hapus", " ": "tetap", "@": "sela"}
    return [{"jenis": jenis.get(b[:1], "tetap"), "teks": "" if b.startswith("@") else b[1:]}
            for b in list(difflib.unified_diff(lama.splitlines(), baru.splitlines(), lineterm="", n=1))[2:]]


# ---------------------------------------------------------------- alur
def _prompt(root: Path, pesan: str, isi: dict[str, str], obrolan: list[dict], galat: list[str]) -> str:
    p = root / "prompts" / "atur.md"
    aturan = re.sub(r"\A---\n.*?\n---\n", "", _teks(p if p.exists() else ROOT / "prompts" / "atur.md"), flags=re.S).strip()
    bagian = [aturan, "# BERKAS\n" + "\n\n".join(f"## {n}: {BERKAS[n]}\n```yaml\n{t.rstrip()}\n```" for n, t in isi.items()),
              f"Gambar tokoh yang sudah ada: {', '.join(sorted(komponen_ada(root))) or 'belum ada'}"]
    if obrolan:
        bagian.append("# PERCAKAPAN SEBELUMNYA\n" + "\n".join(f"Admin: {o['pesan']}\nKamu: {o['balasan']}" for o in obrolan))
    bagian.append(f"# PERMINTAAN ADMIN\n{pesan}")
    if galat:
        bagian.append("# USULANMU TADI DITOLAK PROGRAM\nPerbaiki, lalu kirim ulang seluruh JSON.\n- " + "\n- ".join(galat))
    return "\n\n".join(bagian)


def _usulan_sah(root: Path) -> dict:
    """Usulan yang menunggu, selama berkas aslinya belum berubah sejak usulan dibuat."""
    u = _json(_folder(root) / "usulan.json", {})
    kini = isi_sekarang(root)
    return u if u.get("baru") and all(_sidik(kini.get(n, "")) == s for n, s in (u.get("sidik") or {}).items()) else {}


def minta(pesan: str, root: Path = ROOT, tanya: Callable[[str], str] | None = None) -> dict:
    """Satu permintaan admin → usulan (atau jawaban saja). Permintaan lanjutan menumpuk di atas usulan yang belum diputuskan."""
    pesan = " ".join((pesan or "").split())
    if not pesan:
        raise AturGagal("Tulis dulu apa yang ingin diubah.")
    if len(pesan) > MAKS_PESAN:
        raise AturGagal(f"Permintaannya terlalu panjang (paling banyak {MAKS_PESAN} huruf).")
    if not _kunci.acquire(blocking=False):
        raise AturGagal("Claude masih mengerjakan permintaan sebelumnya.")
    try:
        tanya = tanya or (lambda p: claude_teks.tanya(p, root, os.getenv("ATUR_MODEL") or "sonnet"))
        lama = isi_sekarang(root)
        dasar = {**lama, **(_usulan_sah(root).get("baru") or {})}
        f_obrolan = _folder(root) / "obrolan.json"
        obrolan = _json(f_obrolan, [])[-MAKS_OBROLAN:]
        galat: list[str] = []
        for _ in range(2):                                             # satu kesempatan memperbaiki usulan yang ditolak
            try:
                d = extract_json(tanya(_prompt(root, pesan, dasar, obrolan, galat)))
                baru = terapkan_ubah(dasar, d.get("ubah") or [])
                galat = periksa(lama, baru, root)
            except LLMError:
                galat = ["jawabannya bukan JSON"]
            except AturGagal as e:
                galat = [str(e)]
            except claude_teks.ClaudeGagal as e:
                raise AturGagal(str(e)) from None
            if not galat:
                break
        if galat:
            raise AturGagal("Usulan Claude tidak lolos pemeriksaan, jadi tidak ada yang berubah: " + "; ".join(galat[:4]) + ".")
        balasan = str(d.get("balasan") or "Usulannya siap.").replace("**", "").strip()[:2000]
        berubah = {n: t for n, t in baru.items() if t != lama.get(n)}
        f = _folder(root) / "usulan.json"
        if berubah:
            revisi.tulis_atomik(f, {"id": secrets.token_hex(6), "waktu": datetime.now().isoformat(timespec="seconds"), "pesan": pesan,
                                    "sidik": {n: _sidik(lama[n]) for n in berubah}, "baru": berubah})
        else:
            f.unlink(missing_ok=True)
        revisi.tulis_atomik(f_obrolan, [*obrolan, {"pesan": pesan, "balasan": balasan}][-MAKS_OBROLAN:])
        return keadaan(root)
    finally:
        _kunci.release()


def keadaan(root: Path = ROOT) -> dict:
    """Untuk halaman Atur: percakapan, usulan yang menunggu beserta bedanya, tokoh, dan apakah ada yang bisa diurungkan."""
    lama, u = isi_sekarang(root), _usulan_sah(root)
    try:
        tokoh = (yaml.safe_load(lama.get("tokoh.yaml", "")) or {}).get("tokoh") or []
    except (yaml.YAMLError, AttributeError):
        tokoh = []
    gambar = komponen_ada(root)
    terakhir = _json(_folder(root) / "terakhir.json", {})
    return {"obrolan": _json(_folder(root) / "obrolan.json", []), "bekerja": _kunci.locked(),
            "usulan": {"id": u["id"], "berkas": [{"nama": n, "isi": BERKAS[n], "beda": beda(lama[n], t)} for n, t in u["baru"].items()]} if u else None,
            "tokoh": [{"id": t.get("id"), "nama": t.get("nama"), "status": t.get("status"), "sifat": t.get("sifat"), "visual": t.get("visual"),
                       "bergambar": t.get("komponen") in gambar} for t in tokoh if isinstance(t, dict)],
            "bisa_diurungkan": {"pesan": terakhir.get("pesan", ""), "waktu": terakhir.get("waktu", "")} if terakhir.get("lama") else None}


def pasang(root: Path, baru: dict[str, str], pesan: str) -> None:
    """Tulis berkas config dan simpan isi sebelumnya untuk diurungkan."""
    lama = isi_sekarang(root)
    revisi.tulis_atomik(_folder(root) / "terakhir.json", {
        "waktu": datetime.now().isoformat(timespec="seconds"), "pesan": pesan, "lama": {n: lama[n] for n in baru},
        "sidik": {n: _sidik(t) for n, t in baru.items()}})
    for n, t in baru.items():
        _tulis(root / "config" / n, t)


def putuskan(id_: str, terapkan: bool, root: Path = ROOT) -> dict:
    """Keputusan admin atas usulan yang sedang ditampilkan."""
    with _kunci:
        u, f = _usulan_sah(root), _folder(root) / "usulan.json"
        if not u or u.get("id") != id_:
            raise AturGagal("Usulan ini sudah tidak berlaku (pengaturannya sudah berubah). Minta lagi.")
        if terapkan:
            lama = isi_sekarang(root)
            if galat := periksa(lama, {**lama, **u["baru"]}, root):
                raise AturGagal("Tidak diterapkan: " + "; ".join(galat[:4]) + ".")
            pasang(root, u["baru"], u.get("pesan", ""))
        f.unlink(missing_ok=True)
    return keadaan(root)


def urungkan(root: Path = ROOT) -> dict:
    """Kembalikan perubahan terakhir, asal berkasnya belum diubah lagi sesudahnya."""
    with _kunci:
        f = _folder(root) / "terakhir.json"
        t, kini = _json(f, {}), isi_sekarang(root)
        if not t.get("lama"):
            raise AturGagal("Tidak ada perubahan yang bisa diurungkan.")
        if any(_sidik(kini.get(n, "")) != s for n, s in t["sidik"].items()):
            raise AturGagal("Berkasnya sudah diubah lagi sesudah itu, jadi tidak diurungkan otomatis.")
        for n, teks in t["lama"].items():
            if n in BERKAS:
                _tulis(root / "config" / n, teks)
        f.unlink(missing_ok=True)
    return keadaan(root)
