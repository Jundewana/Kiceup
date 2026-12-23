"""Format carousel (keputusan operator 11 Des 2026, dari skill instagram-carousel-skill): supaya carousel tidak itu-itu saja.

Dulu semua carousel 5 halaman berisi satu frasa besar per halaman, halaman 2 tidak bisa berdiri sendiri, tanpa rekap, dan
selalu ditutup ajakan yang sama. Kini tiap carousel punya FORMAT (susunan halaman yang terbukti: langkah, daftar, mitos vs fakta,
kerangka, utas), dipilih PROGRAM: dari format cerita konsep bila cocok, selain itu yang paling jarang dipakai (minggu ini, lalu
seluruh papan), seperti gaya desain. Cepot menulis tiap halaman dengan `jenis_halaman`, judul pendek, dan isi singkat; program
memeriksa susunannya; Nakula menata tiap jenis halaman.

Yang TIDAK diambil dari skill itu: posting lewat WoopSocial (unggah hanya Gatotkaca ke akun tes), renderer Pillow (jalur HTML →
Chrome dengan pita logo dan pemeriksaan tetap dipakai), studi kasus dan before/after (butuh hasil nyata yang belum ada).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

JENIS = ("sampul", "pembuka", "langkah", "butir", "mitos", "bagian", "kartu", "adegan", "punchline", "rekap", "ajakan")
MAKS_KATA_JUDUL = 10            # skill: judul ≤ 8 kata (10 paling banyak), terbaca sekilas di ponsel
# Skill: isi ≤ 30 kata. Uji W53 (11 Des 2026): halaman 25–35 kata terasa padat di ponsel, jadi diperketat.
MAKS_KATA_ISI = 25
MAKS_KATA_ISI_SINGKAT = 12      # sampul, punchline, ajakan: dibaca sekilas, bukan paragraf
SINGKAT = {"sampul", "punchline", "ajakan"}

FORMAT: dict[str, dict] = {
    "cerita": {
        "nama": "Cerita bergambar", "tujuan": "dikirim", "halaman": (5, 8),
        "susunan": ["sampul: hook konsep, kejadian yang langsung dikenali (tanpa `isi` atau maks satu kalimat pendek)",
                    "adegan (3–5 halaman): satu kejadian per halaman, urut sebab-akibat, keadaan makin parah; judul = "
                    "ucapan atau kejadian, `isi` boleh kosong",
                    "punchline: pembalik dari konsep, utuh, dengan tokoh dan benda konsep; halaman paling besar hurufnya",
                    "ajakan: satu ajakan pendek"],
        "wajib": {"adegan": 3, "punchline": 1},
    },
    "langkah": {
        "nama": "Langkah demi langkah", "tujuan": "disimpan", "halaman": (6, 9),
        "susunan": ["sampul: hasil yang didapat atau masalah yang dihindari",
                    "pembuka: alasan atau akibat bila dilewatkan, harus bisa dibaca sebagai sampul kedua",
                    "langkah (3–6 halaman): satu langkah per halaman, judul diawali kata kerja, isi satu tips atau satu kesalahan",
                    "rekap: semua langkah sebagai daftar singkat (isi baris per baris)",
                    "ajakan: 'Simpan untuk ...' dengan situasi yang spesifik"],
        "wajib": {"langkah": 3, "rekap": 1},
    },
    "daftar": {
        "nama": "Daftar", "tujuan": "disimpan atau dikirim", "halaman": (7, 10),
        "susunan": ["sampul: jumlah butir + orang yang dituju, atau ketegangan yang dikenali",
                    "butir terkuat di halaman 2 (jenis `butir`), supaya halaman 2 bisa berdiri sendiri",
                    "butir (4–7 halaman): satu butir per halaman, isi satu kalimat 'kenapa'",
                    "rekap (boleh): semua butir singkat",
                    "ajakan: 'Kirim ke teman yang ...' dengan situasi yang spesifik"],
        "wajib": {"butir": 4},
    },
    "mitos_fakta": {
        "nama": "Mitos vs fakta", "tujuan": "dikirim", "halaman": (6, 9),
        "susunan": ["sampul: mitos yang sering dipercaya (taruh mitosnya di `coret`, judul = pembaliknya atau pertanyaan)",
                    "pembuka: satu kalimat kebenaran yang dipegang sepanjang carousel",
                    "mitos (2–5 halaman): `coret` = mitosnya, `teks_layar` = kejadian nyata atau fakta (tanpa angka karangan)",
                    "rekap: satu aturan yang diingat",
                    "ajakan: pertanyaan yang gampang dijawab di komentar, atau 'kirim ke ...'"],
        "wajib": {"mitos": 2, "rekap": 1},
    },
    "kerangka": {
        "nama": "Kerangka", "tujuan": "disimpan", "halaman": (6, 8),
        "susunan": ["sampul: nama kerangka (buatan sendiri, mudah diingat) dan apa gunanya",
                    "rekap di halaman 2: seluruh kerangka dalam satu halaman (daftar singkat), supaya bisa berdiri sendiri",
                    "bagian (3–4 halaman): satu bagian per halaman dengan contoh sehari-hari",
                    "rekap: kerangka utuh sekali lagi sebagai ringkasan",
                    "ajakan: 'Simpan untuk ...'"],
        "wajib": {"bagian": 3, "rekap": 2},
    },
    "utas": {
        "nama": "Utas kartu", "tujuan": "dikirim", "halaman": (6, 9),
        "susunan": ["sampul: kalimat pembuka utas, terdengar seperti orang bicara",
                    "kartu (4–7 halaman): satu poin per kartu (maks ±280 huruf), suara akun sendiri, bukan kutipan orang lain",
                    "ajakan: satu ajakan"],
        "wajib": {"kartu": 4},
    },
}

AJAKAN = {"disimpan": "'Simpan untuk ...' dengan situasi spesifik",
          "dikirim": "'Kirim ke teman yang ...' atau pertanyaan yang gampang dijawab",
          "disimpan atau dikirim": "'Simpan untuk ...' atau 'Kirim ke teman yang ...'"}

# Format cerita konsep Kresna yang sudah berbentuk salah satu format carousel.
DARI_KONSEP = (("mitos", "mitos_fakta"), ("tipe-tipe", "daftar"), ("hitung mundur", "langkah"), ("surat", "utas"),
               ("voice note", "utas"))
# Konsep lucu: hanya bentuk yang memang daftar/mitos yang dipetakan; sisanya (ekspektasi vs kenyataan, pengakuan, dialog,
# POV, hitung mundur) menjadi `cerita`. Uji W53: konsep lucu yang dipaksa ke `langkah` berubah jadi brosur dan punchline hilang.
DARI_KONSEP_LUCU = (("mitos", "mitos_fakta"), ("tipe-tipe", "daftar"))
INFORMATIF = ("langkah", "daftar", "mitos_fakta", "kerangka", "utas")     # giliran untuk konten tanpa konsep lucu


def lucu(konsep: dict | None) -> bool:
    return bool(konsep) and bool(konsep.get("lucu"))


def _dipakai(root: Path, task_id: str) -> tuple[dict[str, int], dict[str, int]]:
    minggu, total = dict.fromkeys(FORMAT, 0), dict.fromkeys(FORMAT, 0)
    for p in (root / "data" / "tasks").glob("*/kreatif.json"):
        if p.parent.name == task_id:
            continue
        try:
            f = json.loads(p.read_text(encoding="utf-8")).get("format_carousel")
        except (OSError, ValueError, AttributeError):
            continue
        if f in total:
            total[f] += 1
            if p.parent.name.split("-")[0] == task_id.split("-")[0]:
                minggu[f] += 1
    return minggu, total


def pilih(task_id: str, konsep: dict | None, root: Path = ROOT) -> str:
    """Format carousel tugas ini: yang sudah tercatat (revisi tidak berganti format), dari format cerita konsep, atau yang
    paling jarang dipakai minggu ini lalu di seluruh papan."""
    try:
        lama = json.loads((root / "data" / "tasks" / task_id / "kreatif.json").read_text(encoding="utf-8")).get("format_carousel")
    except (OSError, ValueError, AttributeError):
        lama = None
    if lama in FORMAT:
        return lama
    cerita = str((konsep or {}).get("format_cerita", "")).lower()
    if lucu(konsep):
        return next((nama for kunci, nama in DARI_KONSEP_LUCU if kunci in cerita), "cerita")
    for kunci, nama in DARI_KONSEP:
        if kunci in cerita:
            return nama
    minggu, total = _dipakai(root, task_id)
    urut = list(INFORMATIF)
    return min(urut, key=lambda f: (minggu[f], total[f], urut.index(f)))


def info_prompt(nama: str, punchline: bool = False) -> str:
    """Blok konteks untuk Cepot. `punchline` = konsep lucu: halaman sebelum ajakan wajib `punchline`."""
    f = FORMAT[nama]
    lo, hi = f["halaman"]
    return "\n".join([
        f"## FORMAT CAROUSEL (ditetapkan program): {f['nama']} (`{nama}`), tujuan: {f['tujuan']}, {lo}–{hi} halaman",
        "Susunan (satu objek `struktur` per halaman, urut):",
        *[f"- {s}" for s in f["susunan"]],
        "Tiap halaman WAJIB punya `jenis_halaman` (" + ", ".join(JENIS) + "), `teks_layar` = judul halaman (maks 8 kata, "
        f"paling banyak {MAKS_KATA_JUDUL}), dan boleh `isi` = SATU kalimat penjelas (maks {MAKS_KATA_ISI} kata; sampul, "
        f"punchline, dan ajakan maks {MAKS_KATA_ISI_SINGKAT}). Carousel dibaca di ponsel: lebih sedikit kata lebih baik; "
        "isi yang hanya mengulang judul dengan kata lain dikosongkan saja.",
        "Halaman `mitos` dan sampul mitos memakai `coret` = kalimat mitos yang akan dicoret.",
        *(["KONSEP LUCU: halaman tepat sebelum ajakan WAJIB `punchline` = punchline konsep utuh (tokoh dan benda yang sama), "
           "bukan nasihat atau ringkasan. Itu alasan orang mengirim carousel ini."] if punchline else []),
        "Halaman 2 harus bisa dibaca sebagai sampul kedua (Instagram bisa menampilkan carousel mulai halaman 2): taruh poin "
        "terkuat di sana, bukan 'yuk simak'. Tiap halaman satu gagasan dan memberi alasan untuk menggeser.",
        f"Halaman terakhir (`ajakan`): judulnya SATU ajakan = {AJAKAN[f['tujuan']]}; bukan 'Butuh …?' atau 'Yuk …'. "
        "Kontak brand boleh satu baris kecil di `isi`.",
        "",
    ])


def periksa(struktur: list[dict], nama: str, punchline: bool = False) -> list[str]:
    """Galat susunan carousel (kosong = lolos). `punchline` = konsep lucu: halaman sebelum ajakan wajib `punchline`."""
    f = FORMAT.get(nama)
    if f is None:
        return [f"format carousel '{nama}' tidak dikenal"]
    err: list[str] = []
    lo, hi = f["halaman"]
    if not lo <= len(struktur) <= hi:
        err.append(f"carousel {f['nama']}: {len(struktur)} halaman; harus {lo}–{hi}")
    jenis = [str(b.get("jenis_halaman") or "") for b in struktur]
    if any(j not in JENIS for j in jenis):
        err.append(f"tiap halaman wajib `jenis_halaman` salah satu dari {', '.join(JENIS)} (sekarang: {', '.join(j or '-' for j in jenis)})")
        return err
    if jenis[0] != "sampul":
        err.append("halaman 1 harus `sampul`")
    if jenis[-1] != "ajakan" or jenis.count("ajakan") != 1:
        err.append("hanya halaman terakhir yang `ajakan` (satu ajakan saja)")
    if len(jenis) > 1 and jenis[1] in ("ajakan", "sampul"):
        err.append("halaman 2 harus bisa berdiri sendiri sebagai sampul kedua (poin terkuat), bukan ajakan atau sampul lagi")
    for j, n in f["wajib"].items():
        if jenis.count(j) < n:
            err.append(f"format {f['nama']} butuh minimal {n} halaman `{j}` (ada {jenis.count(j)})")
    if jenis.count("punchline") > 1:
        err.append("hanya satu halaman `punchline`")
    if (punchline or "punchline" in jenis) and (len(jenis) < 2 or jenis[-2] != "punchline"):
        err.append("halaman tepat sebelum ajakan harus `punchline` (punchline konsep utuh, huruf paling besar)")
    for i, b in enumerate(struktur, 1):
        judul, isi = str(b.get("teks_layar") or ""), str(b.get("isi") or "")
        if len(judul.split()) > MAKS_KATA_JUDUL:
            err.append(f"halaman {i}: judul {len(judul.split())} kata; maks {MAKS_KATA_JUDUL} (pindahkan sisanya ke `isi`)")
        batas = MAKS_KATA_ISI_SINGKAT if jenis[i - 1] in SINGKAT else MAKS_KATA_ISI
        if len(isi.split()) > batas:
            err.append(f"halaman {i} (`{jenis[i - 1]}`): isi {len(isi.split())} kata; maks {batas} (buang kalimat yang tidak "
                       "perlu atau pecah jadi dua halaman)")
        if jenis[i - 1] == "mitos":
            coret = str(b.get("coret") or "").strip()
            if not coret:
                err.append(f"halaman {i} (`mitos`): `coret` wajib berisi kalimat mitosnya")
            kc, kj = _kata(coret), _kata(judul)
            if judul.lower().startswith("mitos") or (kc and kj and len(kc & kj) / min(len(kc), len(kj)) >= 0.6):
                err.append(f"halaman {i} (`mitos`): judul mengulang mitosnya; mitos hanya di `coret`, judul = kejadian nyata atau "
                           "faktanya")
    from dalang import keutuhan

    for i in {0, len(struktur) - 1}:                    # sampul dan ajakan: bukan "Butuh …?", "Yuk …", "Jasa …"
        if keutuhan.pembuka_iklan(str(struktur[i].get("teks_layar") or "")):
            err.append(f"halaman {i + 1}: judul bergaya iklan ('{struktur[i].get('teks_layar')}'); sampul = ketegangan atau hasil, "
                       f"ajakan = {AJAKAN[f['tujuan']]}")
    judul = [str(b.get("teks_layar") or "").strip().lower() for b in struktur]
    if len(set(judul)) != len(judul):
        err.append("dua halaman memakai judul yang sama; tiap halaman satu gagasan berbeda")
    return err


def _kata(teks: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{3,}", teks.lower()) if w not in {"yang", "dan", "itu", "ini", "kok", "aja", "saja"}}


def peran_dari_jenis(jenis: str | None) -> str:
    """`peran` lama (dipakai pemeriksa lain) diturunkan dari jenis halaman."""
    return {"sampul": "hook", "ajakan": "cta"}.get(jenis or "", "isi")
