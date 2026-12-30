"""Pembaruan tren harian (28 Des 2026): tren yang basi keluar, yang baru masuk, sound ikut disegarkan. Dipicu penjaga Panggung.

Brief mingguan tidak disentuh, karena rencana merujuk isinya lewat nomor urut (`kartu_tren.0`). Hasil harian disimpan di
data/tren/harian.json dan digabung saat dibaca (`tren.terbaru`, `audio_tren.terbaru`):
- `ubah`: keadaan terbaru kartu yang sudah ada (status, perkiraan basi, risiko). Risiko hanya boleh naik.
- `kartu`: tren baru, dengan syarat yang sama ketatnya dengan kartu di brief.
- `audio`: sound yang sedang naik.

Anoman di sini hanya membaca dan mencari (tanpa izin menulis berkas apa pun); ia menjawab JSON, program yang memeriksa dan menyimpan.
"""
from __future__ import annotations

import json
import re
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Literal, Mapping

from pydantic import BaseModel, Field, ValidationError, field_validator

from dalang import brief, revisi, tren

ROOT = Path(__file__).resolve().parent.parent
MAKS_BARU = 8
SIMPAN_CONTOH = 12              # pelajaran dari video contoh yang disimpan
TARGET_HIDUP = 10               # kartu yang bisa dipakai sekaligus; di bawah ini Anoman diminta mencari yang baru (operator 30 Des 2026: 3 kartu terlalu sedikit)
MIN_BARU = 4                    # yang ditagih sehari paling banyak sekian, supaya kuota dan mutunya terjaga
MAKS_PERPANJANG = 14            # hari dari hari ini; tren yang masih ramai dinilai lagi besok
SIMPAN_LEWAT = 14               # kartu dan catatan yang sudah lewat selama ini dibuang dari berkas
JEDA_ULANG = 4 * 3600           # sesudah gagal, dicoba lagi paling cepat sekian detik kemudian
UJI_SELANG = 7                  # sesudah sekian pembaruan, halaman Tren menyarankan dijarangkan bila kebanyakan kosong
URUT_RISIKO = ("aman", "hati-hati", "hindari")


class Ubah(BaseModel):
    nama: str
    status: Literal["naik", "puncak", "turun", "basi"]
    perkiraan_basi: date
    risiko: Literal["aman", "hati-hati", "hindari"]
    alasan: str = Field(min_length=10, max_length=300)
    sumber: str = ""                                        # wajib bila masa pakainya diperpanjang

    @field_validator("alasan", mode="before")
    @classmethod
    def _ringkas(cls, v):                                   # kepanjangan bukan alasan mengulang seluruh penilaian
        return v if not isinstance(v, str) or len(v) <= 300 else v[:299].rsplit(" ", 1)[0] + "…"


class Pelajaran(BaseModel):
    """Yang bisa ditiru caranya dari satu contoh bertayangan besar yang dibedah program (dalang/contoh.py)."""
    url: str
    cerita: str = Field(min_length=20, max_length=500)      # alurnya, dengan kalimat sendiri
    bunyi: str = Field(min_length=5, max_length=300)
    pelajaran: str = Field(min_length=20, max_length=300)   # yang bisa dipakai di cerita kita


class Jawaban(BaseModel):
    contoh: list[Pelajaran] = Field(default=[], max_length=3)
    ubah: list[Ubah] = []
    kartu_baru: list[tren.KartuTren] = Field(default=[], max_length=MAKS_BARU)
    audio: list[brief.Audio] = Field(default=[], max_length=brief.MAX_ITEM)
    kandidat: list[brief.Kandidat] = Field(default=[], max_length=40)      # semua nama yang dilihat hari ini, juga yang tidak dipilih


def minggu_ini(hari: date) -> str:
    y, w, _ = hari.isocalendar()
    return f"{y}-W{w:02d}"


def ambil_json(teks: str) -> dict:
    """Objek JSON di jawaban Claude, dengan atau tanpa pagar ```json."""
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", teks, re.S) or re.search(r"(\{.*\})", teks, re.S)
    if not m:
        raise ValueError("jawaban tidak memuat JSON")
    return json.loads(m.group(1))


def periksa(teks: str, hari: date, root: Path = ROOT) -> tuple[Jawaban | None, list[str]]:
    """(jawaban, galat). Galat kosong = boleh disimpan."""
    try:
        j = Jawaban.model_validate(ambil_json(teks))
    except (ValueError, ValidationError) as e:
        return None, [str(e)[:1500]]
    ada = {k.nama.lower(): k for k in tren.terbaru(root, hari)}
    galat = tren.periksa(j.kartu_baru, hari, root)
    for u in j.ubah:
        k = ada.get(u.nama.lower())
        if k is None:
            galat.append(f"ubah '{u.nama}': tidak ada kartu bernama itu; tren baru ditulis di kartu_baru")
            continue
        if u.perkiraan_basi > k.perkiraan_basi and not u.sumber.startswith("https://"):
            galat.append(f"ubah '{u.nama}': masa pakai diperpanjang tanpa `sumber` yang menunjukkan masih ramai")
        if (u.perkiraan_basi - hari).days > MAKS_PERPANJANG:
            galat.append(f"ubah '{u.nama}': perkiraan_basi paling jauh {hari + timedelta(days=MAKS_PERPANJANG)}")
        if URUT_RISIKO.index(u.risiko) < URUT_RISIKO.index(k.risiko):
            galat.append(f"ubah '{u.nama}': risiko tidak boleh diturunkan dari '{k.risiko}'")
    # kartu yang masih dipakai wajib dinilai: diam berarti tren basi bisa terus tampil
    dinilai = {u.nama.lower() for u in j.ubah}
    if lupa := [k.nama for k in tren.siap(root, hari) if k.nama.lower() not in dinilai]:
        galat.append(f"kartu yang masih dipakai belum dinilai di `ubah`: {', '.join(lupa)}")
    galat += [f"kartu_baru '{k.nama}': sudah ada; tulis di `ubah`" for k in j.kartu_baru if k.nama.lower() in ada]
    for a in j.audio:
        if not 0 <= (hari - a.tanggal_sumber).days <= brief.MAKS_UMUR_AUDIO:
            galat.append(f"audio '{a.judul}': tanggal sumber {a.tanggal_sumber} di luar {brief.MAKS_UMUR_AUDIO} hari terakhir")
    if sum(a.asal == "global" for a in j.audio) > brief.MAKS_AUDIO_GLOBAL:
        galat.append(f"audio: paling banyak {brief.MAKS_AUDIO_GLOBAL} yang asal global; dahulukan yang dipakai di Indonesia")
    return j, galat


def kurang(j: Jawaban, hari: date, root: Path = ROOT) -> int:
    """Berapa tren baru lagi yang ditagih hari ini. 0 = daftar kartu yang bisa dipakai sudah cukup."""
    basi = {u.nama.lower() for u in j.ubah if u.status == "basi" or u.risiko == "hindari"}
    hidup = sum(k.nama.lower() not in basi for k in tren.siap(root, hari))
    return max(0, min(TARGET_HIDUP - hidup, MIN_BARU) - sum(not tren.alasan_tolak(k, hari) for k in j.kartu_baru))


def gabung(dasar: Jawaban, teks: str) -> str:
    """Jawaban tagihan hanya berisi tambahan `kartu_baru` dan `kandidat`; sisanya dari jawaban pertama yang sudah lolos."""
    try:
        d = ambil_json(teks)
    except ValueError:
        return teks
    asal = dasar.model_dump(mode="json")
    for kunci, maks in (("kartu_baru", MAKS_BARU), ("kandidat", 40)):
        ada = {x["nama"].lower() for x in asal[kunci]}
        asal[kunci] = [*asal[kunci], *(x for x in d.get(kunci) or [] if isinstance(x, dict) and str(x.get("nama", "")).lower() not in ada)][:maks]
    return json.dumps(asal, ensure_ascii=False)


def sisihkan(teks: str, hari: date, root: Path = ROOT) -> str:
    """Buang kartu baru yang tidak lolos sendiri-sendiri: satu kartu cacat tidak boleh menggagalkan tujuh yang lain."""
    try:
        d = ambil_json(teks)
    except ValueError:
        return teks
    bagus, ada = [], {k.nama.lower() for k in tren.terbaru(root, hari)}
    for x in d.get("kartu_baru") or []:
        try:
            k = tren.KartuTren.model_validate(x)
        except ValidationError:
            continue
        if k.nama.lower() not in ada and not tren.periksa([k], hari, root):
            bagus.append(x)
            ada.add(k.nama.lower())
    lihat = []
    for x in d.get("kandidat") or []:
        try:
            lihat.append(brief.Kandidat.model_validate(x).model_dump())
        except ValidationError:
            continue
    contoh = []
    for x in d.get("contoh") or []:
        try:
            contoh.append(Pelajaran.model_validate(x).model_dump())
        except ValidationError:
            continue
    return json.dumps({**d, "contoh": contoh[:3], "kartu_baru": bagus[:MAKS_BARU], "kandidat": lihat[:40]}, ensure_ascii=False)


def _riwayat(h: dict) -> list[dict]:
    """[{tanggal, baru}] tiap pembaruan; berkas dari sebelum riwayat ada dihitung sebagai satu kali jalan."""
    if "riwayat" in h or not h["diperbarui"]:
        return h.get("riwayat") or []
    return [{"tanggal": h["diperbarui"], "baru": sum(k["tanggal"] == h["diperbarui"] and bool(k["kartu"]["ide"]) for k in h["kartu"])}]


def selang(env: Mapping[str, str]) -> int:
    """Jarak hari antar penilaian Anoman (`TREN_SELANG_HARI`, bawaan 1). Pengecekan tanggal basi tidak ikut: itu dihitung tiap kali dibaca."""
    try:
        return min(max(int(env.get("TREN_SELANG_HARI") or 1), 1), 7)
    except ValueError:
        return 1


def simpan(j: Jawaban, hari: date, root: Path = ROOT) -> dict:
    lama, batas = tren.harian(root), hari - timedelta(days=SIMPAN_LEWAT)
    dilihat = {v["url"]: v["judul"] for v in (_pantau_terakhir(root).get("contoh") or {}).get("video") or []}
    contoh = {c.url: {**c.model_dump(), "judul": dilihat[c.url], "tanggal": hari.isoformat()} for c in j.contoh if c.url in dilihat}     # tautan karangan tidak masuk
    baru = {u.nama.lower() for u in j.ubah}
    d = {
        "diperbarui": hari.isoformat(), "pukul": time.strftime("%H.%M"),
        "ubah": [u for u in lama["ubah"] if u["nama"].lower() not in baru and u["tanggal"] >= batas.isoformat()]
        + [{**u.model_dump(mode="json"), "tanggal": hari.isoformat()} for u in j.ubah],
        "kartu": [k for k in lama["kartu"] if k["kartu"]["perkiraan_basi"] >= batas.isoformat()]
        + [{"tanggal": hari.isoformat(), "kartu": k.model_dump(mode="json")} for k in j.kartu_baru],
        # tidak menemukan sound baru hari ini bukan alasan mengosongkan daftar kemarin
        "audio": [a.model_dump(mode="json") for a in j.audio] or lama["audio"],
        "kandidat": [k.model_dump(mode="json") for k in j.kandidat] or lama.get("kandidat") or [],
        "contoh": [*(c for c in lama.get("contoh") or [] if c["url"] not in contoh), *contoh.values()][-SIMPAN_CONTOH:],
        "audio_diperbarui": hari.isoformat() if j.audio else lama.get("audio_diperbarui", ""),
        # bahan memutuskan selang penilaian: berapa kali tren baru yang layak (punya ide) benar-benar ditemukan
        "riwayat": [r for r in _riwayat(lama) if r["tanggal"] != hari.isoformat()][-29:]
        + [{"tanggal": hari.isoformat(), "baru": sum(bool(k.ide) for k in j.kartu_baru)}],
    }
    p = tren.berkas_harian(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    return revisi.tulis_atomik(p, d)


def catat_kartu(kartu: list[tren.KartuTren], hari: date, root: Path = ROOT) -> None:
    """Salin kartu brief ke berkas harian. Brief minggu yang sama ditimpa saat diriset ulang; tanpa salinan, tren yang masih hidup
    ikut hilang (28 Des 2026: BTS, Doom, dan IPK lenyap sesudah W53 disusun ulang)."""
    lama, nama = tren.harian(root), {k.nama.lower() for k in kartu}
    if not kartu:
        return
    p = tren.berkas_harian(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    revisi.tulis_atomik(p, {**lama, "riwayat": _riwayat(lama),
                            "kartu": [x for x in lama["kartu"] if x["kartu"]["nama"].lower() not in nama]
                            + [{"tanggal": hari.isoformat(), "kartu": k.model_dump(mode="json", exclude={"dugaan_basi", "dugaan_alasan"})} for k in kartu]})


def bawa_kartu(minggu: str, root: Path = ROOT) -> list[str]:
    """Kartu yang masih hidup tetapi tidak ada di brief baru ditambahkan di UJUNG `kartu_tren` (nomor yang sudah dirujuk tidak bergeser),
    supaya Kresna ikut membacanya. Mengembalikan nama yang ditambahkan; brief yang jadi tidak sah dikembalikan seperti semula."""
    berkas = brief.archive_path(minggu, root)
    b, _ = brief.parse(berkas, root)
    ada = {k.nama.lower() for k in b.kartu_tren}
    tambah = [k for k in tren.siap(root, b.tanggal_riset) if k.nama.lower() not in ada][:max(tren.MAKS_KARTU - len(ada), 0)]
    if tambah:
        asli = berkas.read_bytes()
        baris = asli.decode("utf-8").replace("\r\n", "\n").split("\n")
        baru = ["  - " + json.dumps(k.model_dump(mode="json", exclude={"dugaan_basi", "dugaan_alasan"}), ensure_ascii=False) for k in tambah]
        awal = next((n for n, x in enumerate(baris) if x.startswith("kartu_tren:")), None)
        if awal is None:
            awal = next(n for n, x in enumerate(baris) if x.startswith("tanggal_riset:"))
            baris[awal + 1:awal + 1] = ["kartu_tren:", *baru]
        else:
            if not b.kartu_tren:
                baris[awal] = "kartu_tren:"
            ujung = next(n for n in range(awal + 1, len(baris)) if re.match(r"[a-z_]+:|---", baris[n]))
            jorok = re.match(r" *", baris[awal + 1]).group(0) if b.kartu_tren else "  "          # indentasi daftar ikut yang sudah ada
            baris[ujung:ujung] = [jorok + x.strip() for x in baru]
        berkas.write_text("\n".join(baris), encoding="utf-8", newline="\n")
        try:
            b, _ = brief.parse(berkas, root)
        except brief.BriefError:
            berkas.write_bytes(asli)
            tambah = []
    catat_kartu(b.kartu_tren, b.tanggal_riset, root)
    return [k.nama for k in tambah]


def bahan(hari: date, root: Path = ROOT) -> str:
    """Kartu yang sekarang ada dan sound kemarin, untuk dinilai ulang (data, bukan perintah)."""
    out = ["### Kartu sekarang"]
    for k in tren.terbaru(root, hari):
        tolak = tren.alasan_tolak(k, hari)
        out.append(f"- \"{k.nama}\": status {k.status}, basi {k.perkiraan_basi}, risiko {k.risiko}. {k.arti}"
                   + (f" [sudah tidak dipakai: {tolak}; tidak perlu dinilai]" if tolak else " [WAJIB dinilai]"))
    from dalang import audio_tren

    out += ["", "### Sound yang sudah tercatat", *[f"- {a['judul']} ({a['platform']})" for a in audio_tren.terbaru(root, hari)[:10]]]
    return "\n".join(out)


def susun_prompt(hari: date, root: Path = ROOT, asal: Path | None = None) -> str:
    """`root` = tempat kartunya, `asal` = tempat promptnya (berbeda hanya saat eval)."""
    berkas = (asal or root) / "prompts" / "tren_harian.md"
    utama = (berkas if berkas.exists() else ROOT / "prompts" / "tren_harian.md").read_text(encoding="utf-8").split("<!-- PERBAIKI -->")[0]
    kurangnya = max(0, min(TARGET_HIDUP - len(tren.siap(root, hari)), MIN_BARU))
    return utama.replace("{hari}", hari.isoformat()).replace("{minimal}", str(kurangnya)).replace("{maksimal}", str(MAKS_BARU)).replace("{minggu}", minggu_ini(hari)).replace("{bahan}", bahan(hari, root))


def jalankan(root: Path, claude: revisi.Claude, perintah: revisi.Perintah, tahap: Callable[[str, str], None], hari: date | None = None) -> dict:
    """Ambil data pantau hari ini, minta Anoman menilai, periksa, simpan. Dipanggil dalang/antrean.py."""
    hari = hari or date.today()
    minggu = minggu_ini(hari)
    tahap("Mengambil data tren dan contoh yang ramai", "Riset")
    perintah(["dalang.cli", "pantau", minggu])             # gagal tidak menghentikan: Anoman tetap punya pencarian web
    berkas = root / "prompts" / "tren_harian.md"
    perbaiki = (berkas if berkas.exists() else ROOT / "prompts" / "tren_harian.md").read_text(encoding="utf-8").split("<!-- PERBAIKI -->")[1]
    perbaiki, _, tagih = perbaiki.partition("<!-- TAGIH -->")
    prompt = susun_prompt(hari, root)
    sesi, galat, dasar = None, [], None                      # dasar = jawaban yang sudah lolos, tinggal ditambah
    for ke in range(4):
        tahap("Mencari tren tambahan" if dasar else "Menilai tren hari ini" if not ke else "Memperbaiki hasil tren", "Riset")
        try:
            jawaban, sesi = claude(prompt, f"tren:{minggu}", sesi)
        except Exception:                                    # kuota habis saat menagih tambahan: hasil yang sudah lolos tetap disimpan
            if dasar:
                return simpan(dasar, hari, root)
            raise
        teks = gabung(dasar, jawaban) if dasar else jawaban
        j, galat = periksa(teks, hari, root)
        if galat and (dasar or ke):                          # sudah pernah diminta memperbaiki: yang cacat ditinggal, sisanya dipakai
            j, galat = periksa(sisihkan(teks, hari, root), hari, root)
        if j and not galat:
            if dasar or not (n := kurang(j, hari, root)) or not tagih:
                return simpan(j, hari, root)
            dasar, prompt = j, tagih.replace("{kurang}", str(n)).strip()
            continue
        if dasar:
            return simpan(dasar, hari, root)
        prompt = perbaiki.replace("{galat}", "\n".join(f"- {g}" for g in galat)[-2500:]).strip()
    raise revisi.RevisiGagal("Tren hari ini belum lolos pemeriksaan; daftar kemarin tetap dipakai. " + galat[0][:200])


# ---------------------------------------------------------------- otomatis sekali sehari
def otomatis(root: Path = ROOT, *, env: Mapping[str, str], hari: date | None = None, kini: float | None = None) -> bool:
    """Antrekan pembaruan bila sudah waktunya (`selang`); True bila diantrekan. `TREN_OTOMATIS=0` mematikannya. Menunggu brief pertama."""
    from dalang import antrean

    hari, kini = hari or date.today(), kini or time.time()
    if (env.get("TREN_OTOMATIS") or "1").strip() == "0":
        return False
    if (akhir := tren.harian(root)["diperbarui"]) and (hari - date.fromisoformat(akhir)).days < selang(env):
        return False
    if not any((root / "data" / "briefs").glob("*-W*.md")):
        return False
    lama = antrean.keadaan(antrean.KUNCI_TREN, root, kini)
    if lama and (lama["status"] in ("antre", "bekerja") or kini - (lama.get("selesai") or lama.get("diminta") or 0) < JEDA_ULANG
                 and lama["status"] in ("gagal", "dibatalkan")):
        return False
    antrean.antrekan("tren", "harian", root)
    return True


# ---------------------------------------------------------------- konten yang trennya keburu basi
def nyangkut(root: Path = ROOT, hari: date | None = None) -> dict[str, str]:
    """{ID konten: kalimat} untuk konten yang belum tayang dan trennya tidak layak lagi pada tanggal tayangnya."""
    from dalang.agents import kreatif
    from dalang.board import Board
    from dalang.schemas import Status

    hari, hasil = hari or date.today(), {}
    kartu = tren.terbaru(root, hari)
    if not kartu:
        return {}
    board = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    for t in board.list():
        if t.status in (Status.tayang, Status.dievaluasi, Status.dibatalkan):
            continue
        try:
            dasar = kreatif.kartu_dasar(kreatif.masukan_dari_papan(t.id, root, board), root)
            tayang = max(hari, date.fromisoformat(t.tanggal_tayang))
        except Exception:  # noqa: BLE001  satu rencana lama yang rusak tidak boleh mengosongkan halaman Tren
            continue
        for k in dasar:
            if tolak := tren.alasan_tolak(k, tayang):
                hasil[t.id] = f"Tren \"{k.nama}\" {tolak} pada tanggal tayangnya ({tayang.day}/{tayang.month})."
                break
            if tren.diduga_basi(k, tayang):
                hasil[t.id] = f"Tren \"{k.nama}\" diduga sudah lewat pada tanggal tayangnya ({tayang.day}/{tayang.month}). {k.dugaan_alasan}"
                break
    return hasil


# ---------------------------------------------------------------- halaman Tren di Panggung
def _pantau_terakhir(root: Path) -> dict:
    semua = []
    for f in (root / "data" / "pantau").glob("*-W*.json"):
        try:
            semua.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return max(semua, key=lambda d: d.get("diambil", ""), default={})


def untuk_web(root: Path = ROOT, hari: date | None = None, env: Mapping[str, str] | None = None) -> dict:
    from dalang import antrean, audio_tren, permintaan

    hari, h = hari or date.today(), tren.harian(root)
    kartu = []
    for k in tren.terbaru(root, hari):
        tolak = tren.alasan_tolak(k, hari)
        kartu.append({**k.model_dump(mode="json", exclude={"ide"}), "tolak": tolak, "diduga_lewat": tren.diduga_basi(k, hari), "sisa": (k.perkiraan_basi - hari).days,
                      "cepat": tren.cepat(k, hari),
                      "ide": [{**permintaan.ide_tren(k, i, hari), "kalimat": i.kalimat, "format": i.format.value, "kenapa": i.kesamaan} for i in k.ide]})
    kartu.sort(key=lambda k: (bool(k["tolak"]), k["diduga_lewat"], k["sisa"] if not k["tolak"] else -k["sisa"]))
    p, job = _pantau_terakhir(root), antrean.keadaan(antrean.KUNCI_TREN, root)
    kita, lintas = p.get("instagram") or {}, p.get("lintas") or {}
    b = brief.terbaru(root, hari)
    return {
        "diperbarui": h["diperbarui"] or (b.tanggal_riset.isoformat() if b else ""), "pukul": h.get("pukul", ""), "hari_ini": hari.isoformat(),
        "selang": selang(env or {}), "riwayat": _riwayat(h)[-UJI_SELANG:], "uji_selang": UJI_SELANG,
        "kartu": kartu, "audio": audio_tren.terbaru(root, hari)[:8], "audio_diperbarui": h.get("audio_diperbarui", ""),
        "kandidat": [k for k in h.get("kandidat") or [] if k["nama"].lower() not in {x["nama"].lower() for x in kartu}],
        "nyangkut": [{"id": i, "pesan": s} for i, s in nyangkut(root, hari).items()],
        "pekerjaan": {k: job.get(k) for k in ("status", "tahap", "pesan")} if job else None,
        "contoh": {**((p.get("contoh") or {}).get("ringkas") or {"video": 0, "tema": [], "bentuk": []}),
                   "teratas": [{k: v[k] for k in ("judul", "kanal", "platform", "tayangan", "lipat", "durasi", "url")} for v in ((p.get("contoh") or {}).get("video") or [])[:8]],
                   "pelajaran": (h.get("contoh") or [])[::-1][:6]},
        "pantau": {"diambil": p.get("diambil", ""), "banding": {"kita": kita.get("banding") or [], "lintas": lintas.get("banding") or []},
                   "pola": [{k: x[k] for k in ("pola", "median_rasio", "n", "akun")} for x in (kita.get("pola_hook") or []) if x["median_rasio"] > 1][:4],
                   "menonjol": [{k: x.get(k) for k in ("akun", "jenis", "rasio", "hook", "permalink", "tanggal")} for x in (lintas.get("menonjol") or [])[:6]]},
    }
