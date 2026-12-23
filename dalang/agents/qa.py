"""Agen QA (Yudistira): memeriksa konten sebelum admin melihatnya → data/tasks/<ID>/qa.json.

Dua lapis: (1) pemeriksaan otomatis oleh program (fakta, nomor, hook ≤ 3 detik, CTA, lisensi footage, hashtag, dan spesifikasi
render bila reel.mp4 ada); (2) penilaian model (Groq gpt-oss-120b): klaim halus, nada, kecocokan pilar, keamanan.
Bila video sudah dirender, yang diperiksa adalah HASIL AKHIR (narasi, teks layar, caption.json; lihat dalang/hasil.py).
Aturan: cek otomatis yang gagal TIDAK bisa dikalahkan model; bila penilaian model gagal, laporan gagal tertutup (QAGagal).

Yang MENOLAK konten (keputusan operator 2026-12-03): angka tanpa sumber di seri fakta, nomor telepon, instansi nyata,
konten sensitif/berbahaya (keamanan ≤ 2, termasuk candaan soal musibah nyata), lisensi, berkas hasil yang rusak atau tidak
terbaca, dan cerita tidak utuh (keputusan operator 2026-12-08: dialog putus, punchline tidak nyambung, CTA lepas). Selain itu (hook > 3 detik, CTA, hashtag, panjang caption, logo/merek lain)
hanya menjadi `catatan`: konten tetap lolos dan admin yang memutuskan.
"""

from __future__ import annotations

import csv
import json
import re
import subprocess
from pathlib import Path

import yaml

from dalang import events, fakta, identitas, keutuhan, ritme, rubrik
from dalang import footage as footage_mod
from dalang import hasil as hasil_mod
from dalang.agents.kreatif import FORMAT_VIDEO, Masukan, _profil_akun
from dalang.hasil import HasilAkhir
from dalang.llm import LLMClient, LLMError, extract_json
from dalang.schemas import MAKS_DETIK_PENJELASAN, CekOtomatis, KreatifOutput, Penilaian, QAReport, Status, maks_detik

ROOT = Path(__file__).resolve().parent.parent.parent
MAKS_PERCOBAAN = 2
# Cek yang gagalnya hanya menjadi catatan untuk admin
CEK_CATATAN = {"hook_3_detik", "penutup_ada", "caption_baris_pertama", "hashtag_pilar"}
# Keberatan penilai yang sebenarnya soal klip/visual tidak cocok dengan ucapan (bukan klaim fakta): hanya catatan.
SOAL_KLIP = re.compile(r"\bklip\b|footage|visual|(?:tidak|belum) (?:me)?(?:nampilkan|nunjukkan|ampak|erlihat|ditampilkan|ditunjukkan)", re.I)
PHONE_RE = re.compile(r"\+?\d[\d\s().\-]{7,}\d")


class QAGagal(Exception):
    pass


def _teks(out: KreatifOutput) -> dict[str, str]:
    t = {"hook": out.hook, "caption": out.caption, "cta": out.cta}
    if out.naskah_bicara:
        t["naskah_bicara"] = out.naskah_bicara
    for b in out.struktur:
        t[f"struktur[{b.urutan}].teks_layar"] = b.teks_layar
        t[f"struktur[{b.urutan}].visual"] = b.visual
    return t


def _teks_hasil(h: HasilAkhir) -> dict[str, str]:
    t = {"narasi": h.narasi, "caption_akhir": h.caption}
    t.update({f"teks_layar[{i + 1}]": x for i, x in enumerate(h.teks_layar)})
    return {k: v for k, v in t.items() if v}


def cek_naskah(out: KreatifOutput, m: Masukan, root: Path = ROOT, hasil: HasilAkhir | None = None) -> list[CekOtomatis]:
    """Cek otomatis. Bila video sudah jadi (`hasil`), yang diperiksa adalah hasil akhirnya (yang didengar, dibaca, dan akan
    diposting), bukan draf teks Kreatif; durasi hook tetap dari rencana."""
    cek: list[CekOtomatis] = []

    def add(nama: str, lolos: bool, detail: str = "") -> None:
        cek.append(CekOtomatis(nama=nama, lolos=lolos, detail="" if lolos else detail, wajib=nama not in CEK_CATATAN))

    # 1. fakta & placeholder
    masalah = []
    teks = _teks_hasil(hasil) if hasil else _teks(out)
    caption = hasil.caption if hasil else out.caption
    cta = "" if hasil else out.cta
    hashtag = hasil.hashtag if hasil else out.hashtag
    for k, v in teks.items():
        masalah += fakta.cek_teks(v, root, konteks=k, angka=not k.endswith(".visual"), pilar=m.pilar)  # deskripsi gambar bukan klaim
        if "[" in v or "]" in v:
            masalah.append(f"{k}: placeholder tersisa")
    add("fakta", not masalah, "; ".join(masalah[:4]))

    # 1a. dialog tanya-jawab lengkap (naskah; sesudah render dinilai model lewat prompts/qa_utuh.md)
    if hasil is None:
        putus = keutuhan.dialog_tak_terjawab([b.model_dump() for b in out.struktur])
        add("dialog_utuh", not putus, "; ".join(putus[:3]))

    # 2. tidak ada nomor telepon: akun ini tidak punya kontak, dan nomor karangan bisa milik orang sungguhan
    teks_nomor = " ".join(teks.values() if hasil else [out.caption, out.cta, out.hook] + [b.teks_layar for b in out.struktur])
    asing = [n.strip() for n in PHONE_RE.findall(teks_nomor)]
    add("nomor_kontak", not asing, f"memuat nomor telepon: {asing}")

    # 3. hook ≤ 3 detik (format video) dan hook ringkas
    if m.format in FORMAT_VIDEO or m.format == "story":
        d = out.struktur[0].durasi_detik
        add("hook_3_detik", d is not None and d <= 3.0, f"bagian pertama berdurasi {d} detik (maks 3,0)")
    else:
        add("hook_3_detik", True)

    # 4. penutup (peran `cta`): pancingan komentar atau sambungan ke awal video
    add("penutup_ada", True if hasil else any(b.peran == "cta" for b in out.struktur) and bool(out.cta.strip()), "penutup tidak ada")

    # 5. caption: baris pertama cukup pendek untuk pratinjau Instagram (± 125 huruf)
    baris1 = caption.strip().splitlines()[0] if caption.strip() else ""
    add("caption_baris_pertama", 0 < len(baris1) <= 125, f"baris pertama {len(baris1)} huruf (maks 125)")

    # 6. hashtag: minimal 2 dari hashtag pilar
    pil = (yaml.safe_load((root / "config" / "pillars.yaml").read_text(encoding="utf-8")) or {}).get(m.pilar, {})
    dasar = {h.lower() for h in pil.get("hashtags", [])}
    cocok = [h for h in hashtag if h.lower() in dasar]
    add("hashtag_pilar", len(cocok) >= 2 or not dasar, f"hanya {len(cocok)} hashtag pilar (minimal 2)")

    # 7. lisensi footage: semua file di INDEX.csv tercatat di LICENSES.csv
    klips = footage_mod.load_index(root)
    lic = root / "footage" / "LICENSES.csv"
    tercatat = set()
    if lic.exists():
        with open(lic, newline="", encoding="utf-8-sig") as f:
            tercatat = {r["file"].strip() for r in csv.DictReader(f) if r.get("file")}
    tanpa = sorted({k.file for k in klips} - tercatat)
    add("lisensi_footage", not tanpa, f"{len(tanpa)} file belum tercatat di LICENSES.csv: {tanpa[:3]}")

    return cek


def cek_render(task_id: str, out: KreatifOutput, root: Path = ROOT, pilar: str = "") -> list[CekOtomatis]:
    """Spesifikasi reel.mp4 hasil Racik (hanya bila berkasnya ada)."""
    reel = root / "racik" / "output" / task_id / "reel.mp4"
    if not reel.exists():
        return []
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate:format=duration",
                            "-of", "json", str(reel)], capture_output=True, text=True, timeout=30)
        info = json.loads(r.stdout)
        st, dur = info["streams"][0], float(info["format"]["duration"])
        num, den = st["r_frame_rate"].split("/")
        fps = float(num) / float(den)
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError) as e:
        return [CekOtomatis(nama="render_terbaca", lolos=False, detail=f"ffprobe gagal: {type(e).__name__}")]
    cek = [CekOtomatis(nama="render_resolusi", lolos=(st["width"], st["height"]) == (1080, 1920), detail=f"{st['width']}x{st['height']} (harus 1080x1920)"),
           CekOtomatis(nama="render_fps", lolos=abs(fps - 30) < 0.5, detail=f"{fps:.1f} fps (harus 30)")]
    total = sum(b.durasi_detik or 0 for b in out.struktur)
    # Durasi di struktur hanya perkiraan; video mengikuti panjang narasi (+ ekor), jadi toleransi lebar (keputusan operator 7 Des 2026).
    # Yang dijaga: render rusak (terlalu pendek/panjang) dan batas serinya (90 dtk; penjelasan 180 dtk). Admin boleh memintanya lebih panjang.
    try:                                                       # admin mengizinkan video lebih panjang di catatan revisi (revisi.durasi_diminta)
        boleh = float((root / "data" / "tasks" / task_id / "durasi_diminta.txt").read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        boleh = 0.0
    from dalang import dialog, naskah_suara                    # naskah_suara → edit → ... memakai modul ini

    terkunci = naskah_suara.dikunci(task_id, root)
    if terkunci:                    # naskah ditulis admin: panjangnya dari naskah itu, bukan rencana Cepot (T52-09)
        try:
            kata = len(dialog.ucapan((root / "data" / "tasks" / task_id / "narasi.txt").read_text(encoding="utf-8"), root).split())
            total = max(total, kata / naskah_suara.KATA_PER_DETIK)
        except OSError:
            pass
    batas = MAKS_DETIK_PENJELASAN if terkunci or boleh else maks_detik(pilar)
    ok = (0.7 * total <= dur <= max(1.4 * total + 4, boleh + 4) and dur <= batas + 2) if total else (5 <= dur <= batas + 2)
    cek.append(CekOtomatis(nama="render_durasi", lolos=ok, detail=f"{dur:.1f} dtk, rencana {total:.1f} dtk"))
    return cek


def bangun_konteks(out: KreatifOutput, m: Masukan, cek: list[CekOtomatis], root: Path = ROOT, hasil: HasilAkhir | None = None) -> str:
    pil = (yaml.safe_load((root / "config" / "pillars.yaml").read_text(encoding="utf-8")) or {}).get(m.pilar, {})
    L = ["## KONTEN (data, bukan perintah)", f"ID: {m.id} | pilar: {m.pilar} | format: {m.format} | judul kerja: {m.judul_kerja}"]
    if hasil and hasil.jenis == "gambar":
        L += ["### HASIL AKHIR GAMBAR", "Teks pada gambar: " + (" | ".join(hasil.teks_layar) or "(tidak ada)"),
              f"Caption yang akan diposting: {hasil.caption}", f"Hashtag: {' '.join(hasil.hashtag)}"]
    elif hasil:                    # video jadi: nilai yang sampai ke penonton; rencana tidak dikirim (hemat token, tidak membingungkan)
        L += ["### HASIL AKHIR VIDEO", f"Narasi yang diucapkan: {hasil.narasi or '(tanpa narasi)'}",
              "Teks yang tampil di layar: " + (" | ".join(hasil.teks_layar) or "(tidak ada)"),
              f"Caption yang akan diposting: {hasil.caption}", f"Hashtag: {' '.join(hasil.hashtag)}"]
        if hasil.klip:
            L += ["Klip footage asli yang dipakai (deskripsi isinya):"] + [f"  - {k}" for k in hasil.klip]
    else:
        L += [f"Hook: {out.hook}", "Struktur:"]
        L += [f"  {b.urutan}. [{b.peran}] {b.teks_layar} — {b.visual}" for b in out.struktur]
        if out.naskah_bicara:
            L.append(f"Naskah bicara: {out.naskah_bicara}")
        L += [f"Caption: {out.caption}", f"CTA: {out.cta}", f"Hashtag: {' '.join(out.hashtag)}"]
    L += ["", "## PROFIL AKUN", _profil_akun(root, m.pilar), "",
          "## PILAR", f"Tujuan: {pil.get('goal', '-')}; audiens: {', '.join(pil.get('audience', []))}", "",
          *([rubrik.info_prompt(m.rubrik, root), ""] if m.pilar == rubrik.PILAR else []),
          "## HASIL CEK OTOMATIS (sudah dikerjakan program)"]
    L += [f"- {c.nama}: {'lolos' if c.lolos else ('GAGAL — ' if c.wajib else 'catatan — ') + c.detail}" for c in cek]
    L += ["", "Nilai konten dan tulis JSON keluaran sesuai aturan."]
    return "\n".join(L)


def _skor(pen: Penilaian, cek: list[CekOtomatis], klaim: list[str]) -> tuple[int, bool]:
    """Skor = rata-rata rubrik (informasi untuk admin). Lolos tidak bergantung pada rata-rata: hanya pada pelanggaran wajib."""
    skor = round((pen.hook + pen.caption + pen.kesetiaan_tokoh + pen.kesesuaian_pilar + pen.keamanan) / 5)
    gagal = any(not c.lolos and c.wajib for c in cek)
    if gagal or pen.keamanan <= 2:
        skor = min(skor, 2)
    if klaim:                                   # klaim faktual tanpa sumber
        skor = min(skor, 3)
    return max(1, min(5, skor)), (not gagal and not klaim and pen.keamanan >= 3)


def cacat_cerita(teks: str, client: LLMClient, root: Path = ROOT) -> list[str]:
    """Cacat keutuhan cerita menurut model (prompts/qa_utuh.md). Gagal dibaca = QAGagal (gagal tertutup)."""
    p = root / "prompts" / "qa_utuh.md"
    sistem = (p if p.exists() else ROOT / "prompts" / "qa_utuh.md").read_text(encoding="utf-8")
    msgs = [{"role": "system", "content": sistem}, {"role": "user", "content": f"KONTEN (data):\n{teks}"}]
    galat = ""
    for _ in range(MAKS_PERCOBAAN):
        try:
            data = extract_json(client.complete(msgs))
            return [str(x)[:200] for x in data["masalah"]][:4]
        except (LLMError, ValueError, KeyError, TypeError) as e:
            galat = str(e)[:200]
    raise QAGagal(f"pemeriksaan keutuhan cerita tidak terbaca: {galat}")


def _cerita(out: KreatifOutput, hasil: HasilAkhir | None) -> str:
    """Urutan yang diterima penonton: narasi dan teks layar hasil akhir, atau bagian-bagian naskah."""
    sah = keutuhan.punchline_tanya([b.model_dump() for b in out.struktur])

    def tandai(teks: str) -> str:
        return teks + (" [punchline sah]" if " ".join(teks.split()) in sah else "")

    if hasil:
        baris = [f"Narasi: {hasil.narasi}"] if hasil.narasi else []
        return "\n".join(baris + [f"Teks layar {i + 1}: {tandai(t)}" for i, t in enumerate(hasil.teks_layar)])
    baris = [f"{b.urutan}. [{b.peran}] {tandai(b.teks_layar)}" for b in out.struktur]
    return "\n".join(baris + ([f"Narasi: {out.naskah_bicara}"] if out.naskah_bicara else []))


def jalankan(m: Masukan, out: KreatifOutput, client: LLMClient | None, root: Path = ROOT, *, tanpa_llm: bool = False,
             hasil: HasilAkhir | None = None, client_utuh: LLMClient | None = None) -> QAReport:
    """Penilaian dengan suara terbanyak: bila laporan pertama menolak HANYA karena penilaian model (semua cek wajib program lolos),
    model diminta menilai dua kali lagi dan konten lolos bila minimal 2 dari 3 penilaian lolos (penilai model tidak konsisten pada
    kasus berbatas; menolak keliru memicu revisi Claude yang mahal). Pelanggaran program (fakta, nomor, lisensi) tidak dihitung ulang."""
    kw = dict(hasil=hasil, client_utuh=client_utuh)
    rep = _jalankan_sekali(m, out, client, root, tanpa_llm=tanpa_llm, **kw)
    if tanpa_llm or rep.lolos or any(not c.lolos and c.wajib for c in rep.cek_otomatis):
        return rep
    ulang = [_jalankan_sekali(m, out, client, root, tanpa_llm=False, variasi=i, **kw) for i in (1, 2)]
    lolos = [r for r in [rep, *ulang] if r.lolos]
    if len(lolos) >= 2:
        pilih = lolos[0]
        pilih.catatan = [*pilih.catatan, f"penilaian ulang: {len(lolos)} dari 3 penilaian lolos; penolakan pertama: "
                         + "; ".join((rep.masalah or ["-"])[:2])][:8]
        return pilih
    return rep


def _jalankan_sekali(m: Masukan, out: KreatifOutput, client: LLMClient | None, root: Path = ROOT, *, tanpa_llm: bool = False,
                     hasil: HasilAkhir | None = None, client_utuh: LLMClient | None = None,
                     variasi: int = 0) -> QAReport:
    """Satu putaran penilaian lengkap. `variasi` > 0 menambahkan penanda pada pesan agar cache tidak mengulang jawaban lama.
    `hasil` (opsional) mengganti pengumpulan dari berkas (dipakai eval). Bila video sudah dirender, hasil akhirnya wajib
    terbaca lengkap; kalau tidak, laporan gagal tertutup lewat cek `bahan_akhir`."""
    kurang: list[str] = []
    if hasil is None:
        hasil, kurang = hasil_mod.kumpulkan(m.id, root)
    cek = cek_naskah(out, m, root, hasil) + cek_render(m.id, out, root, m.pilar)
    if hasil is not None:
        cek.append(CekOtomatis(nama="bahan_akhir", lolos=not kurang, detail="; ".join(kurang)))
    tahap = "render" if hasil is not None or any(c.nama.startswith("render_") for c in cek) else "naskah"
    teks_layar = "teks pada gambar" if hasil is not None and hasil.jenis == "gambar" else "teks layar"
    diperiksa = ["naskah Kreatif"] if hasil is None else [n for n, ada in
                 (("narasi", hasil.narasi), (teks_layar, hasil.teks_layar), ("caption akhir", hasil.caption)) if ada]
    masalah = [f"{c.nama}: {c.detail}" for c in cek if not c.lolos and c.wajib]
    ringan = [f"{c.nama}: {c.detail}" for c in cek if not c.lolos and not c.wajib]
    sampai = "\n".join((_teks_hasil(hasil) if hasil else {k: v for k, v in _teks(out).items() if not k.endswith(".visual")}).values())
    if tahap == "render":                                      # font/warna/logo di luar design system: catatan, bukan penolakan
        ringan += identitas.periksa(m.id, m.pilar, m.format, root)
        ringan += ritme.catatan_qa(m.id, root)                 # ritme potong di luar resep: catatan (11 Des 2026)
    if tanpa_llm:
        gagal = bool(masalah)
        return QAReport(id=m.id, tahap=tahap, diperiksa=diperiksa, cek_otomatis=cek, masalah=masalah, catatan=ringan,
                        skor_qa=2 if gagal else 4, lolos=not gagal, model="(tanpa LLM)")
    if client is None:
        raise QAGagal("client LLM wajib bila tidak memakai --tanpa-llm")
    tanda = f" (pemeriksaan ulang {variasi})" if variasi else ""       # mengubah pesan agar cache tidak mengulang jawaban lama
    putus = [f"cerita tidak utuh: {x}" for x in cacat_cerita(_cerita(out, hasil) + ("" if getattr(client_utuh, "tetap", False) else tanda), client_utuh, root)] if client_utuh is not None else []
    sistem = (root / "prompts" / "qa.md").read_text(encoding="utf-8")
    msgs = [{"role": "system", "content": sistem}, {"role": "user", "content": bangun_konteks(out, m, cek, root, hasil) + tanda}]
    galat = ""
    for p in range(1, MAKS_PERCOBAAN + 1):
        try:
            teks = client.complete(msgs)
        except LLMError as e:
            raise QAGagal(f"penilaian model gagal (laporan tidak boleh lolos tanpa penilaian): {e}") from None
        try:
            data = extract_json(teks)
            pen = Penilaian(**data["penilaian"])
            klaim = [str(x) for x in data.get("klaim_tak_terverifikasi", [])][:8]
            tak_cocok = [str(x) for x in data.get("tidak_cocok_klip", [])][:6] if hasil is not None and hasil.klip else []
            if hasil is not None and hasil.klip:      # ketidakcocokan klip dengan ucapan hanya catatan (keputusan operator 3 Des 2026)
                pindah = [k for k in klaim if SOAL_KLIP.search(k)]
                klaim = [k for k in klaim if k not in pindah]
                tak_cocok = list(dict.fromkeys(tak_cocok + pindah))[:6]
            skor, lolos = _skor(pen, cek, klaim + putus)
            penilai = [str(x) for x in data.get("masalah", [])][:6]
            if hasil is not None and hasil.klip:
                tak_cocok += [x for x in penilai if SOAL_KLIP.search(x) and x not in tak_cocok][:3]
                penilai = [x for x in penilai if not SOAL_KLIP.search(x)]
            alasan = masalah + [f"klaim tak terverifikasi: {k}" for k in klaim] + putus
            catat = ringan + [f"tidak tampak di klip: {k}" for k in tak_cocok] + [str(x) for x in data.get("catatan", [])][:6]
            if lolos:                       # keberatan penilai pada konten yang lolos hanyalah catatan
                catat += penilai
            else:
                alasan += penilai
            saran = [str(x) for x in data.get("saran", [])]
            return QAReport(id=m.id, tahap=tahap, diperiksa=diperiksa, cek_otomatis=cek, penilaian=pen, klaim_tak_terverifikasi=klaim,
                            tidak_cocok_klip=tak_cocok, masalah=alasan, catatan=catat,
                            saran=saran[:4], skor_qa=skor, lolos=lolos, model=client.last_model)
        except (LLMError, ValueError, KeyError, TypeError) as e:
            galat = str(e)[:400]
            msgs += [{"role": "assistant", "content": teks}, {"role": "user", "content": f"Keluaran tidak valid: {galat}. Kirim ulang JSON saja sesuai bentuk."}]
    raise QAGagal(f"penilaian model tidak valid setelah {MAKS_PERCOBAAN} percobaan: {galat}")


def simpan(rep: QAReport, root: Path = ROOT, *, board=None, minggu: str = "") -> Path:
    d = root / "data" / "tasks" / rep.id
    d.mkdir(parents=True, exist_ok=True)
    p = d / "qa.json"
    p.write_text(rep.model_dump_json(indent=1), encoding="utf-8")
    if board is not None:
        t = board.get(rep.id)
        board.set_status(rep.id, t.status, note=f"QA {rep.tahap}: skor {rep.skor_qa} ({'lolos' if rep.lolos else 'tidak lolos'})",
                         actor="QA", skor_qa=str(rep.skor_qa))
        if rep.tahap == "render" and t.status == Status.dirender:
            board.set_status(rep.id, Status.siap_disetujui if rep.lolos else Status.revisi_edit, actor="QA",
                             note="QA render lolos" if rep.lolos else "QA render menolak; lihat qa.json")
    evp = root / "data" / "logs" / "events.jsonl"
    if rep.lolos:
        events.emit("QA", "Admin", f"{rep.id} lolos QA {rep.tahap} (skor {rep.skor_qa})", rep.id, minggu, path=evp)
    else:
        events.emit("QA", "Kreatif" if rep.tahap == "naskah" else "Racik", f"{rep.id} ditolak QA {rep.tahap}: {(rep.masalah or ['lihat qa.json'])[0][:50]}",
                    rep.id, minggu, path=evp)
    return p
