"""Keadaan tiap konten (tugas) untuk Panggung: tahap produksi, skor QA, hasil render, aktivitas terakhir.

Dihitung dari papan tugas + berkas hasil kerja agen (kreatif.json, data.json Racik, reel.mp4, qa.json); tidak menulis apa pun.
Tahap: rencana → naskah → suara → render → qa → tinjau (keputusan operator). state: done | now | todo | fail | na.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from dotenv import dotenv_values

from dalang import angka, antrean, audio_tren, buffer, edit, events, facebook, gatotkaca, kiriman, lagu_luar, musik_latar, persetujuan, revisi, skill_terpakai, youtube
from dalang import gambar as gambar_mod
from dalang import brief as brief_mod
from dalang import plan as plan_mod
from dalang.board import Board
from dalang.schemas import Status

ROOT = Path(__file__).resolve().parent.parent.parent
TAHAP = [("rencana", "Rencana"), ("naskah", "Naskah"), ("suara", "Suara"), ("render", "Render"), ("qa", "QA"), ("tinjau", "Tinjauan Anda")]
FORMAT_VIDEO = {"reels_broll", "story", "reels_bicara", "before_after"}     # yang sudah bisa dibuat Racik
ID_RE = re.compile(r"^T\d{2}-\d{2}$")
SUDAH_DIPUTUSKAN = {Status.terjadwal, Status.tayang, Status.dievaluasi}


def _json(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except (ValueError, OSError):
        return {}


def reel_path(task_id: str, root: Path = ROOT) -> Path | None:
    if not ID_RE.match(task_id):
        return None
    p = root / "racik" / "output" / task_id / "reel.mp4"
    return p if p.is_file() else None


def tahap_tugas(t, root: Path = ROOT) -> tuple[list[dict], dict]:
    """(daftar tahap, ringkasan) untuk satu baris papan tugas."""
    tid = t.id
    kreatif = _json(root / "data" / "tasks" / tid / "kreatif.json")
    qa = _json(root / "data" / "tasks" / tid / "qa.json")
    data = _json(root / "racik" / "remotion" / "public" / tid / "data.json")
    reel = reel_path(tid, root)
    video = t.format.value in FORMAT_VIDEO
    st = t.status
    jadi = [] if video else gambar_mod.hasil(tid, root)           # poster dan carousel

    s: dict[str, tuple[str, str]] = {}
    s["rencana"] = ("todo", "menunggu persetujuan") if st in (Status.direncanakan, Status.revisi_rencana) else ("done", "disetujui")
    s["naskah"] = ("done", "naskah + caption") if kreatif else ("todo", "")
    if video:
        # skit (HyperFrames) tidak punya data.json Racik: suaranya direkam bersama rendernya
        skit = (root / "data" / "tasks" / tid / "skit.json").exists()
        if (data.get("audio") or {}).get("narasi"):
            s["suara"] = ("done", f"{data.get('durasi_narasi', 0):.0f} dtk narasi")
        else:
            s["suara"] = ("done", "suara skit") if skit and reel else ("todo", "")
        lama = f"{data['durasi']:.0f} dtk" if data.get("durasi") else "video jadi"
        s["render"] = ("done", lama) if reel else ("todo", "")
    else:
        # gambar tidak bersuara: sesudah naskah, tahap ini dianggap terlewati (bercentang), bukan tertinggal
        s["suara"] = ("done", "tidak perlu, konten gambar") if kreatif else ("na", "konten gambar tanpa suara")
        s["render"] = ("done", f"{len(jadi)} gambar") if jadi else ("todo", "")
    if qa:
        if qa.get("tahap") != "render":
            tunggu = "gambar belum diperiksa" if jadi else "QA naskah lolos; tunggu " + ("render" if video else "gambar")
            s["qa"] = ("todo", tunggu if qa.get("lolos") else "")
        else:
            s["qa"] = ("done" if qa.get("lolos") else "fail", f"skor {qa.get('skor_qa', '?')}")
    else:
        s["qa"] = ("todo", "")
    if st in SUDAH_DIPUTUSKAN:
        # status papan adalah sumber kebenaran: yang sudah disetujui tidak punya tahap "berikutnya", walau berkasnya tidak tercatat
        s = {k: ("done", "sudah disetujui") if v[0] == "todo" else v for k, v in s.items()}
        s["tinjau"] = ("done", st.value.lower())
    else:
        s["tinjau"] = ("todo", "menunggu keputusan Anda" if st == Status.siap_disetujui else "")

    out, ada_now = [], False
    for kunci, label in TAHAP:
        state, info = s[kunci]
        giliran = kunci != "tinjau" or st == Status.siap_disetujui                                      # mis. Revisi edit: bukan giliran Anda
        if state == "todo" and giliran and not ada_now and not any(v[0] == "fail" for v in s.values()):
            state, ada_now = "now", True
        out.append({"kunci": kunci, "label": label, "state": state, "info": info})
    cap = _json(root / "data" / "tasks" / tid / "caption.json")
    ringkas = {
        "skor": qa.get("skor_qa"), "lolos": qa.get("lolos"), "masalah": (qa.get("masalah") or [])[:3], "qa_tahap": qa.get("tahap"),
        "diloloskan": bool(qa.get("diloloskan_admin")),
        "catatan_qa": (qa.get("catatan") or [])[:5],                    # sama dengan yang dikirim bot
        "skill_terpakai": skill_terpakai.baca(tid, root),               # resep, skill, dan contoh yang dibuka Nakula
        "caption": cap.get("caption") or kreatif.get("caption") or "", "hashtag": cap.get("hashtags") or kreatif.get("hashtag") or [],
        "hook": kreatif.get("hook", ""), "video": video, "insights": _insights(tid, root),
        "reel": {"url": f"/media/{tid}/reel.mp4?v={int(reel.stat().st_mtime)}", "mb": round(reel.stat().st_size / 1e6, 1)} if reel else None,
        "sampul": int(s_.stat().st_mtime) if reel and (s_ := root / "racik" / "output" / tid / "sampul.jpg").is_file() else None,
        "gambar": [f"/media/{tid}/gambar/{n}.jpg?v={int(p.stat().st_mtime)}" for n, p in enumerate(jadi, 1)],
        "sound": _sound(t, reel, st, root),
    }
    return out, ringkas


def _sound(t, reel, st, root: Path) -> dict | None:
    """Saran sound tren dan lagu luar untuk kartu persetujuan; hanya video yang belum tayang."""
    if st in (Status.tayang, Status.dibatalkan):
        return None
    if not reel:                                           # video belum dibuat: lagu boleh dipilih sejak sekarang (dipasang sesudah render)
        if t.format.value not in FORMAT_VIDEO:
            return None
        return {"awal": True, "mood": None, "cocok": [], "dipakai": False, "lagu": lagu_luar.info(t.id, root), "latar": musik_latar.info(t.id, root)}
    s = audio_tren.info(t.id, t.catatan or "", root) or {"mood": None, "cocok": [], "dipakai": False}
    return {**s, "lagu": lagu_luar.info(t.id, root), "latar": musik_latar.info(t.id, root)}


def _insights(tid: str, root: Path) -> dict | None:
    """Cuplikan Insights terakhir dari Sadewa (data/tasks/<ID>/insights.json), tanpa rincian metrik yang tidak tersedia."""
    c = (_json(root / "data" / "tasks" / tid / "insights.json").get("cuplikan") or [])[-1:]
    if not c:
        return None
    return {k: c[0].get(k) for k in ("diambil", "umur_jam", "jenis", "metrik", "like_count", "comments_count", "permalink")}


def _revisi(t, root: Path) -> dict | None:
    """Pekerjaan video (revisi atau buat) yang masih relevan: sedang antre/jalan, atau gagal pada tugas yang belum beres."""
    job = revisi.keadaan(t.id, root)
    if not job or job["status"] == "selesai":
        return None
    belum_beres = {"buat": revisi.STATUS_BUAT, "gambar": gambar_mod.STATUS_GAMBAR | gambar_mod.STATUS_REVISI}.get(
        job.get("mode"), {Status.revisi_edit})
    if job["status"] == "gagal" and t.status not in belum_beres | {Status.dirender}:
        return None
    return {"mode": job.get("mode", "revisi"), **{k: job.get(k) for k in ("status", "tahap", "simpul", "catatan", "pesan", "mulai", "menunggu_kuota")}}


def _pekerjaan(kunci: str, root: Path) -> dict | None:
    """Pekerjaan jalur cepat (naskah/rencana) yang belum selesai."""
    job = antrean.keadaan(kunci, root)
    if not job or job["status"] == "selesai":
        return None
    return {k: job.get(k) for k in ("jenis", "status", "tahap", "simpul", "pesan", "mulai", "menunggu_kuota")}


def _footage(t, root: Path, berjalan: bool) -> dict | None:
    """Pilihan video dari footage asli untuk satu tugas: sumber mana yang siap (klip cukup) dan suara yang akan dipakai.
    None bila tidak mungkin (format, status, atau naskah belum memenuhi)."""
    if berjalan or t.format.value not in edit.FORMAT_DIDUKUNG:
        return None
    siap = {s: not revisi.alasan_tak_bisa_buat(t, root, s) for s in revisi.SUMBER_FOOTAGE}
    if not any(siap.values()):
        return None
    suara = revisi.suara_bawaan(t.id, root, "unggah")
    return {**siap, "suara": suara, "rekaman": suara == "manusia", "ditandai": "[produksi: footage]" in (t.catatan or "")}


def kesiapan(t, root: Path, video: dict | None) -> dict:
    """Apa yang belum dikerjakan untuk satu tugas: dipakai Panggung untuk status tokoh dan tombol."""
    d = root / "data" / "tasks" / t.id
    disetujui = t.status == Status.disetujui
    naskah_beres = (d / "kreatif.json").exists() and bool(_json(d / "qa.json").get("lolos"))
    berjalan = bool(video) and video["status"] in ("antre", "bekerja")
    return {
        "naskah_beres": naskah_beres,
        "bisa_diloloskan": not berjalan and not persetujuan.bisa_diloloskan(t, root),
        "perlu_naskah": disetujui and not naskah_beres,
        "siap_video": not berjalan and not revisi.alasan_tak_bisa_buat(t, root),
        "footage": _footage(t, root, berjalan),
        "siap_gambar": not berjalan and not gambar_mod.alasan_tak_bisa_buat(t, root),
        "pekerjaan": _pekerjaan(f"naskah-{t.id}", root) if disetujui else None,
    }


def bahan_rencana(root: Path, minggu: str, tugas: list) -> tuple[dict[str, dict], list[str]]:
    """Bahan penilaian di gerbang rencana: alasan & peringatan Perencana per tugas, plus catatan untuk seluruh rencana."""
    try:
        p = plan_mod.load(plan_mod.plan_path(minggu, root))
    except (plan_mod.PlanError, OSError):
        return {}, []
    try:
        kartu = brief_mod.parse(brief_mod.archive_path(minggu, root), root)[0].kartu_tren
    except (brief_mod.BriefError, OSError):
        kartu = []

    def jembatan(it) -> dict | None:
        k = it.konsep.kandidat[it.konsep.terpilih] if it.konsep else None
        nomor = [int(r.split(".")[1]) for r in (k.pola if k else []) if r.startswith("kartu_tren.")]
        return {"nama": kartu[nomor[0]].nama, "jembatan": k.pola_cara} if nomor and nomor[0] < len(kartu) else None

    per_tugas = {t.id: {"alasan": it.alasan, "tren": jembatan(it), "peringatan": [c.teks for c in p.catatan_operator if i in c.untuk_item]}
                 for i, (it, t) in enumerate(plan_mod.pasangan(p, tugas) or [])}
    return per_tugas, [c.teks for c in p.catatan_operator if not c.untuk_item]


def _kejadian_terakhir(root: Path, ev_path: Path | None) -> dict[str, dict]:
    return {e["id_tugas"]: e for e in events.read_events(ev_path or events.events_path(root)) if e.get("id_tugas")}


def kanal_unggah(root: Path = ROOT) -> dict[str, dict]:
    """Status terakhir tiap platform menurut jalurnya (Buffer atau langsung). Hanya keadaan; nilai .env tidak pernah keluar."""
    env = dotenv_values(root / ".env")
    lewat = buffer.kanal_terakhir(root) if buffer.ada_kunci(env) else {}
    masuk = all((env.get(n) or "").strip() for n in ("YOUTUBE_REFRESH_TOKEN", "YOUTUBE_CHANNEL_ID"))
    langsung = {"instagram": lambda: kiriman.kanal_terakhir(root, "instagram"), "youtube": lambda: {"tersambung": masuk, "siap": masuk},
                "facebook": lambda: kiriman.kanal_terakhir(root, "facebook") if facebook.ada_token(env) else {}}
    return {p: (langsung[p]() if p in langsung and gatotkaca.jalur(root, p) == "langsung" else lewat.get(p) or {}) for p in buffer.PLATFORM}


URUT_LAIN = ("youtube", "tiktok", "facebook")          # platform selain Instagram, menurut urutan tampilnya


def tersambung(root: Path = ROOT) -> list[str]:
    """Platform di luar Instagram yang sudah tersambung."""
    k = kanal_unggah(root)
    return [buffer.PLATFORM[p] for p in URUT_LAIN if k[p].get("tersambung")]


def instagram(root: Path = ROOT) -> dict | None:
    """Status akun Instagram dari pemeriksaan terakhir penjaga Panggung; None bila belum pernah diperiksa."""
    d = kanal_unggah(root)["instagram"]
    akun = d.get("akun") or []
    return {"tersambung": bool(d.get("tersambung")), "siap": bool(d.get("siap")), "masalah": str(d.get("masalah") or ""),
            "akun": next((a.get("nama", "") for a in sorted(akun, key=lambda a: not a.get("dipakai"))), "")} if d else None


def belum_didaftarkan(root: Path = ROOT) -> list[str]:
    """Tersambung, tetapi akunnya belum dipilih atau izinnya kurang: tidak ada yang dikirim ke sana."""
    k = kanal_unggah(root)
    return [buffer.PLATFORM[p] for p in URUT_LAIN if k[p].get("tersambung") and not k[p].get("siap")]


def _unggahan(t, root: Path, sambungan: list[str]) -> list[dict]:
    """Sudah terunggah di mana: satu butir per platform yang berlaku untuk konten ini (url kosong bila tidak diketahui)."""
    lewat = {p: kiriman.baca(root, t.id, nama) for p, nama in buffer.CATATAN.items()}
    terbit = {p for p, d in lewat.items() if d.get("status") == "sent"}
    # Tayang tanpa catatan = diunggah langsung atau oleh admin sendiri; bila yang terbit platform lain dan Instagram tidak dipakai, bukan
    ig = bool(t.ig_media_id) or "instagram" in terbit or (
        t.status in (Status.tayang, Status.dievaluasi) and not (terbit and not gatotkaca.akun_terdaftar(root, "instagram")))
    tautan = (_insights(t.id, root) or {}).get("permalink") or ""
    if not tautan and (m := re.search(r"https://www\.instagram\.com/\S+", t.catatan or "")):
        tautan = m.group(0).rstrip(".,;)")
    tautan = tautan or str(lewat["instagram"].get("url") or "")
    out = [{"platform": "Instagram", "terunggah": ig, "privat": False, "url": tautan if ig else ""}]
    yt = _json(root / "data" / "tasks" / t.id / "youtube.json")
    vid = str(yt.get("video_id") or "")
    yt_buffer = "youtube" in terbit
    if vid or yt_buffer or ("YouTube" in sambungan and t.format.value in youtube.FORMAT_VIDEO):
        c = (yt.get("cuplikan") or [{}])[-1]                           # bacaan terakhir Sadewa
        privasi = c.get("privasi") or yt.get("privasi")                # sebelum dibaca Sadewa: jawaban Google saat unggah
        out.append({"platform": "YouTube", "terunggah": bool(vid) or yt_buffer, "privat": bool(vid) and privasi != "public",
                    "url": f"https://youtu.be/{vid}" if vid else str(lewat["youtube"].get("url") or "")})
    baca = angka.gabungan(root, t.id)
    for p, nama in (("tiktok", "TikTok"), ("facebook", "Facebook")):
        b = lewat[p]
        if b.get("post_id") or nama in sambungan:
            out.append({"platform": nama, "terunggah": b.get("status") == "sent", "privat": False, "url": str(b.get("url") or "")})
    for u in out:                                                      # bacaan terakhir Sadewa; tanpa kunci ini = belum dibaca
        if u["platform"] in baca:
            u.update(angka=baca[u["platform"]], dibaca=True)
    return out


def _voice(t, root: Path) -> bool:
    """Naskah dan suara masih bisa diatur admin (video belum dibuat)."""
    from dalang import naskah_suara
    return t.format.value in FORMAT_VIDEO and naskah_suara.boleh(t.id, root)


def _konten(t, root: Path, terakhir: dict, rencana: dict, sambungan: list[str]) -> dict:
    """Satu baris papan tugas beserta semua yang dibutuhkan Panggung untuk menampilkannya."""
    from dalang import bahan, permintaan
    tahap, ringkas = tahap_tugas(t, root)
    video = _revisi(t, root)
    return {
        "id": t.id, "minggu": t.minggu, "pilar": t.pilar.value, "format": t.format.value, "judul": t.judul_kerja,
        "tanggal": t.tanggal_tayang, "jam": t.jam_tayang, "status": t.status.value, "tahap": tahap,
        "terakhir": terakhir.get(t.id), **ringkas, "revisi": video, **kesiapan(t, root, video),
        "unggahan": _unggahan(t, root, sambungan), "voice": _voice(t, root),
        **rencana.get(t.id, {"alasan": "", "tren": None, "peringatan": []}),
        "permintaan": permintaan.baca(t.id, root),        # dibuat lewat halaman Permintaan baru (None bila bukan)
        "peringatan_bahan": bahan.baca(t.id, root).get("peringatan") or [],
    }


SEGAR_GAGAL = 24 * 3600      # susunan minggu yang gagal tetap bisa dilihat selama ini


def minggu_disusun(root: Path, kini: float | None = None) -> dict[str, dict]:
    """Minggu yang sedang disusun (antre, jalan, atau baru gagal): tampil di Panggung sebelum punya konten di papan."""
    kini = kini or time.time()
    return {j["minggu"]: j for j in antrean.semua(root) if j.get("jenis") == "minggu" and (
        j["status"] in ("antre", "bekerja") or (j["status"] == "gagal" and kini - (j.get("diminta") or 0) < SEGAR_GAGAL))}


def minggu_bawaan(root: Path, papan: list) -> str:
    """Minggu yang ditampilkan bila admin tidak memilih: yang sedang disusun; lalu yang baru selesai disusun dan rencananya
    masih menunggu keputusan; selain itu yang terbaru di papan."""
    jalan = [j for j in minggu_disusun(root).values() if j["status"] in ("antre", "bekerja")]
    if jalan:
        return max(jalan, key=lambda j: j.get("diminta") or 0)["minggu"]
    menunggu = {t.minggu for t in papan if t.status in (Status.direncanakan, Status.revisi_rencana)}
    baru = [j for j in antrean.semua(root) if j.get("jenis") == "minggu" and j["status"] == "selesai" and j["minggu"] in menunggu]
    if baru:
        return max(baru, key=lambda j: j.get("diminta") or 0)["minggu"]
    return (sorted({t.minggu for t in papan}) or [""])[-1]


def hitung(root: Path = ROOT, minggu: str | None = None, board: Board | None = None, ev_path: Path | None = None) -> dict:
    """Satu minggu (bawaan: lihat `minggu_bawaan`) untuk halaman Panggung; konten yang dibatalkan tidak ditampilkan."""
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    minggu = minggu or minggu_bawaan(root, board.list())
    terakhir = _kejadian_terakhir(root, ev_path)
    sepekan = board.list(minggu=minggu)
    rencana, catatan_rencana = bahan_rencana(root, minggu, sepekan)
    sambungan = tersambung(root)
    tugas = [_konten(t, root, terakhir, rencana, sambungan) for t in sepekan if t.status != Status.dibatalkan]
    perlu = [x["id"] for x in tugas if x["status"] == Status.siap_disetujui.value]
    perlu_revisi = any(t.status == Status.revisi_rencana for t in sepekan)
    return {"minggu": minggu, "tugas": tugas, "perlu_anda": perlu, "catatan_rencana": catatan_rencana, "tersambung": sambungan, "belum_didaftarkan": belum_didaftarkan(root), "instagram": instagram(root),
            "pekerjaan_rencana": _pekerjaan(f"rencana-{minggu}", root) if perlu_revisi else None,
            "pekerjaan_minggu": _pekerjaan(f"minggu-{minggu}", root) if minggu in minggu_disusun(root) else None}


def semua(root: Path = ROOT, board: Board | None = None, ev_path: Path | None = None) -> dict:
    """Semua minggu, termasuk yang dibatalkan, untuk halaman Semua konten."""
    board = board or Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    papan = board.list()
    terakhir = _kejadian_terakhir(root, ev_path)
    tugas, catatan, sambungan = [], {}, tersambung(root)
    for minggu in sorted({t.minggu for t in papan}):
        sepekan = [t for t in papan if t.minggu == minggu]
        rencana, catatan[minggu] = bahan_rencana(root, minggu, sepekan)
        tugas += [_konten(t, root, terakhir, rencana, sambungan) for t in sepekan]
    return {"tugas": tugas, "catatan_rencana": catatan, "tersambung": sambungan, "belum_didaftarkan": belum_didaftarkan(root), "instagram": instagram(root),
            "disusun": sorted(minggu_disusun(root)), "bawaan": minggu_bawaan(root, papan)}
