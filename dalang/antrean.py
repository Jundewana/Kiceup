"""Pekerja otomatis jalur cepat, dipicu keputusan admin di Panggung:

- `rencana`: konten berstatus Revisi rencana ditulis ulang (Kresna, Claude Code tanpa layar, hanya berkas rencana minggu itu),
  diperiksa program, lalu kembali ke Direncanakan.
- `tren`: pembaruan tren harian (Anoman, dalang/tren_harian.py), sekali sehari.
- `naskah`: konten Disetujui ditulis (Cepot, `dalang kreatif`) dan diperiksa (Yudistira, `dalang qa`); sekali perbaikan.

Video dikerjakan pekerja terpisah (dalang/revisi.py) supaya naskah tidak menunggu render. Satu pekerja per jalur
(data/logs/antrean.lock). Keadaan tiap pekerjaan di data/jobs/<jenis>-<sasaran>.json: antre → bekerja → selesai | gagal.
"""

from __future__ import annotations

import json
import os
import re
import time
from datetime import date
from pathlib import Path

from dalang import events, kuota, revisi, senin, tren_harian
from dalang import plan as plan_mod
from dalang.board import Board, BoardError
from dalang.schemas import WEEK_RE, Status

ROOT = Path(__file__).resolve().parent.parent
SIMPUL = {"naskah": "Kreatif", "rencana": "Perencana", "minggu": "Riset", "tren": "Riset"}
KUNCI_TREN = "tren-harian"
MAKS_PANGGILAN = 3
MODEL_TREN = "sonnet"
JENIS_CLAUDE = ("rencana", "minggu", "tren")               # jenis pekerjaan yang memakai kuota Claude


class AntreanGagal(Exception):
    def __init__(self, pesan: str, simpul: str | None = None) -> None:
        super().__init__(pesan)
        self.simpul = simpul


# ---------------------------------------------------------------- keadaan
def _berkas(kunci: str, root: Path) -> Path:
    return root / "data" / "jobs" / f"{kunci}.json"


def _gembok(root: Path) -> Path:
    return root / "data" / "logs" / "antrean.lock"


def _papan(root: Path) -> Board:
    return Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")


def _baca_json(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def keadaan(kunci: str, root: Path = ROOT, kini: float | None = None) -> dict | None:
    """Isi berkas pekerjaan; yang ditinggal mati dilaporkan gagal supaya Panggung tidak berputar selamanya."""
    return revisi.nilai_keadaan(_baca_json(_berkas(kunci, root)), _gembok(root), kini, pakai_claude=lambda j: j.get("jenis") in JENIS_CLAUDE)


def semua(root: Path = ROOT, kini: float | None = None) -> list[dict]:
    return [j for p in sorted((root / "data" / "jobs").glob("*.json")) if (j := keadaan(p.stem, root, kini))]


class Dibatalkan(Exception):
    """Admin membatalkan pekerjaan yang sedang jalan."""


def _tanda_batal(kunci: str, root: Path) -> Path:
    # berkas terpisah: pekerja menimpa berkas pekerjaan dari ingatannya sendiri, jadi penanda di dalamnya akan hilang
    return root / "data" / "jobs" / f"{kunci}.batal"


def diminta_batal(kunci: str, root: Path = ROOT) -> bool:
    return _tanda_batal(kunci, root).exists()


def batalkan(kunci: str, root: Path = ROOT) -> bool:
    """Hentikan pekerjaan yang antre atau jalan. Yang sedang jalan berhenti sebelum langkah berikutnya (panggilan model yang
    sedang berlangsung diselesaikan dulu, hasilnya tidak diteruskan). False bila tidak ada yang bisa dihentikan."""
    job = keadaan(kunci, root)
    if not job or job["status"] not in ("antre", "bekerja"):
        return False
    _tanda_batal(kunci, root).parent.mkdir(parents=True, exist_ok=True)
    _tanda_batal(kunci, root).write_text("admin\n", encoding="utf-8")
    if job["status"] == "antre":
        _tulis(root, {**job, "status": "dibatalkan", "tahap": "Dibatalkan", "selesai": time.time()})
    return True


def antrekan(jenis: str, sasaran: str, root: Path = ROOT, isi: dict | None = None) -> dict:
    """`isi` (hanya jenis `minggu`): riset (bool, riset tren baru) dan footage_asli (jumlah video footage asli, atau None)."""
    board = _papan(root)
    if jenis == "naskah":
        if not revisi.ID_RE.match(sasaran):
            raise AntreanGagal(f"ID tugas tidak valid: {sasaran!r}")
        try:
            t = board.get(sasaran)
        except BoardError as e:
            raise AntreanGagal(str(e)) from None
        if t.status != Status.disetujui:
            raise AntreanGagal(f"{sasaran} berstatus {t.status.value}; naskah ditulis untuk konten Disetujui.")
        minggu = t.minggu
    elif jenis == "rencana":
        if not WEEK_RE.match(sasaran) or not board.list(minggu=sasaran, status=Status.revisi_rencana):
            raise AntreanGagal(f"Tidak ada konten berstatus Revisi rencana di minggu {sasaran}.")
        minggu = sasaran
    elif jenis == "minggu":
        if not WEEK_RE.match(sasaran):
            raise AntreanGagal(f"minggu tidak valid: {sasaran!r} (contoh: 2026-W51)")
        if any(t.status != Status.dibatalkan for t in board.list(minggu=sasaran)):
            raise AntreanGagal(f"Minggu {sasaran} sudah punya konten aktif di papan; rencana baru tidak menimpanya.")
        minggu = sasaran
    elif jenis == "tren" and sasaran == "harian":
        minggu = tren_harian.minggu_ini(date.today())
    else:
        raise AntreanGagal(f"jenis pekerjaan tidak dikenal: {jenis!r}")
    kunci = f"{jenis}-{sasaran}"
    lama = keadaan(kunci, root)
    if lama and lama["status"] in ("antre", "bekerja"):
        if diminta_batal(kunci, root):
            raise AntreanGagal(f"{sasaran} sedang dihentikan; coba lagi beberapa menit lagi.")
        return lama
    _tanda_batal(kunci, root).unlink(missing_ok=True)
    tambahan = {"riset": bool((isi or {}).get("riset", True)), "footage_asli": (isi or {}).get("footage_asli")} if jenis == "minggu" else {}
    return _tulis(root, {"kunci": kunci, "jenis": jenis, "sasaran": sasaran, "minggu": minggu, "status": "antre",
                         "simpul": SIMPUL[jenis], "tahap": "Menunggu giliran", "pesan": "", "diminta": time.time(),
                         "mulai": None, "selesai": None, **tambahan})


def _tulis(root: Path, job: dict) -> dict:
    return revisi.tulis_atomik(_berkas(job["kunci"], root), job)


def _tertua(root: Path) -> dict | None:
    jeda = kuota.jeda(root)                         # hanya rencana dan minggu yang memakai Claude; naskah (Gemini/Groq) jalan terus
    antre = [j for p in (root / "data" / "jobs").glob("*.json")
             if (j := _baca_json(p)) and j.get("status") == "antre" and not (jeda and j.get("jenis") in JENIS_CLAUDE)]
    return min(antre, key=lambda j: j.get("diminta", 0)) if antre else None


def kerjakan_antrean(root: Path = ROOT, claude: revisi.Claude | None = None, perintah: revisi.Perintah | None = None) -> list[str] | None:
    """Kerjakan semua antrean satu per satu. None = pekerja lain sedang jalan (biar dia yang mengerjakan)."""
    selesai: list[str] = []
    while True:
        gembok = revisi.Kunci(root, _gembok(root))
        if not gembok.ambil():
            return selesai or None
        try:
            while job := _tertua(root):
                kerjakan(job, root, claude or revisi.claude_asli(root, perintah_agen), perintah or revisi.perintah_asli(root))
                selesai.append(job["kunci"])
        finally:
            gembok.lepas()
        if not _tertua(root):                       # permintaan yang masuk tepat saat kunci dilepas
            return selesai


def kerjakan(job: dict, root: Path, claude: revisi.Claude, perintah: revisi.Perintah) -> dict:
    """Satu pekerjaan. Pemanggil harus memegang Kunci jalur ini."""
    id_tugas = job["sasaran"] if job["jenis"] == "naskah" else ""
    label = id_tugas or "tren hari ini" * (job["jenis"] == "tren") or f"{'minggu' if job['jenis'] == 'minggu' else 'rencana'} {job['minggu']}"

    def catat(**isi) -> None:
        job.update(isi)
        _tulis(root, job)

    def kejadian(teks: str, simpul: str) -> None:
        events.emit(simpul, simpul, f"{label}: {teks}", id_tugas, job["minggu"], path=events.events_path(root))

    def periksa_batal() -> None:
        if diminta_batal(job["kunci"], root):
            raise Dibatalkan()

    def tahap(teks: str, simpul: str) -> None:
        periksa_batal()                             # tidak ada langkah baru sesudah admin membatalkan
        catat(tahap=teks, simpul=simpul)
        kejadian(teks, simpul)

    catat(status="bekerja", mulai=time.time(), pesan="")
    try:
        if job["jenis"] == "naskah":
            _naskah(job["sasaran"], root, perintah, tahap)
            periksa_batal()
            _sambung(job["sasaran"], root, perintah, kejadian)
        elif job["jenis"] == "minggu":
            _minggu(job, root, claude, perintah, tahap)
        elif job["jenis"] == "tren":
            tren_harian.jalankan(root, claude, perintah, tahap)
        else:
            _rencana(job["minggu"], root, claude, tahap)
        periksa_batal()
        catat(status="selesai", tahap="Selesai", selesai=time.time())
    except Dibatalkan:
        if job["jenis"] == "minggu":                # dibatalkan tepat saat rencana masuk papan: konten itu ikut dibatalkan
            board = _papan(root)
            for t in board.list(minggu=job["minggu"], status=Status.direncanakan):
                board.set_status(t.id, Status.dibatalkan, note="dibatalkan admin(chat)", actor="admin(chat)")
        catat(status="dibatalkan", tahap="Dibatalkan", selesai=time.time(), pesan="")
        kejadian("pekerjaan dibatalkan admin", job["simpul"])
    except kuota.KuotaHabis as e:                  # bukan kegagalan: rencana sudah dipulihkan, antre lagi sampai kuota pulih
        kuota.catat(root, e.pulih)
        catat(status="antre", tahap="Menunggu kuota pulih", mulai=None, pesan="")
        kejadian("menunggu kuota pulih", job["simpul"])
    except Exception as e:                          # apa pun galatnya: dicatat, antrean berikutnya tetap jalan
        pesan = str(e) if isinstance(e, (AntreanGagal, revisi.RevisiGagal, BoardError)) else f"{type(e).__name__}: {e}"
        simpul = getattr(e, "simpul", None) or job["simpul"]
        catat(status="gagal", tahap="Gagal", simpul=simpul, selesai=time.time(), pesan=pesan[:400])
        kejadian("pekerjaan gagal", simpul)
    return job


# ---------------------------------------------------------------- naskah (Cepot → Yudistira)
def _baris_galat(keluaran: str) -> str:
    baris = [b.strip() for b in keluaran.splitlines() if b.strip()]
    return next((b for b in reversed(baris) if "GAGAL" in b), baris[-1] if baris else "tanpa keluaran")[-300:]


def _sambung(task_id: str, root: Path, perintah: revisi.Perintah, kejadian) -> None:
    """Konten dari Permintaan baru (Panggung): sesudah naskah lolos, video atau gambarnya langsung diantrekan."""
    from dalang import permintaan

    try:
        if hasil := permintaan.lanjutkan(task_id, root, perintah):
            kejadian({"foto": "foto dipasang dan diperiksa", "hook": "naskah selesai, menunggu Anda memilih pembuka"}
                     .get(hasil, f"naskah selesai, {hasil} diantrekan"), "Racik")
    except (revisi.RevisiGagal, permintaan.PermintaanGagal, BoardError, OSError) as e:
        raise AntreanGagal(f"Naskah sudah jadi, tetapi belum bisa dilanjutkan: {e}", "Racik") from None


def _naskah(task_id: str, root: Path, perintah: revisi.Perintah, tahap) -> None:
    board = _papan(root)
    folder = root / "data" / "tasks" / task_id

    def jalankan(simpul: str, *args: str) -> None:
        if board.get(task_id).status != Status.disetujui:
            raise AntreanGagal(f"Status berubah menjadi {board.get(task_id).status.value}; dihentikan.", simpul)
        ok, keluaran = perintah(["dalang.cli", *args])
        if not ok:
            raise AntreanGagal(_baris_galat(keluaran), simpul)

    if not (folder / "kreatif.json").exists():
        tahap("Menulis naskah dan caption", "Kreatif")
        jalankan("Kreatif", "kreatif", task_id)
    for putaran in (1, 2):
        tahap("Memeriksa naskah", "QA")
        jalankan("QA", "qa", task_id)
        laporan = _baca_json(folder / "qa.json") or {}
        if laporan.get("lolos"):
            return
        if putaran == 1:
            tahap("Memperbaiki naskah", "Kreatif")
            jalankan("Kreatif", "kreatif", task_id, "--revisi")
    raise AntreanGagal("Naskah ditolak: " + "; ".join(laporan.get("masalah") or ["lihat qa.json"])[:300], "QA")


# ---------------------------------------------------------------- revisi rencana (Kresna)
def perintah_kresna(exe: str, minggu: str, sesi: str | None, model: str) -> list[str]:
    """Claude Code tanpa layar: tanpa Bash/jaringan, tanpa setelan/plugin pengguna, ubah hanya berkas rencana minggu itu."""
    cmd = [exe, "-p", "--output-format", "json", "--restricted", "--safe-mode", "--strict-mcp-config",
           "--permission-mode", "dontAsk", "--permission-prompts", "none", "--model", model,
           "--tools", "Read,Glob,Grep,Edit",
           "--allowedTools", "Read", "Glob", "Grep", f"Edit(./data/plans/{minggu}.json)",
           "--disallowedTools", "Read(./.env)", "Read(./.env.*)", "Read(./secrets/**)", "Read(./data/logs/**)"]
    return cmd + (["--resume", sesi] if sesi else [])


_TAK_DIBACA = ["Read(./.env)", "Read(./.env.*)", "Read(./secrets/**)", "Read(./data/logs/**)"]


def perintah_riset(exe: str, minggu: str, sesi: str | None, model: str) -> list[str]:
    """Riset (Anoman): satu-satunya jalur Claude tanpa layar yang boleh ke internet (WebSearch/WebFetch), tanpa Bash,
    dan hanya boleh menulis brief minggu itu."""
    cmd = [exe, "-p", "--output-format", "json", "--restricted", "--safe-mode", "--strict-mcp-config",
           "--permission-mode", "dontAsk", "--permission-prompts", "none", "--model", model,
           "--tools", "Read,Glob,Grep,Edit,Write,WebSearch,WebFetch",
           "--allowedTools", "Read", "Glob", "Grep", "WebSearch", "WebFetch", f"Edit(./data/briefs/{minggu}.md)",
           "--disallowedTools", *_TAK_DIBACA]
    return cmd + (["--resume", sesi] if sesi else [])


def perintah_tren(exe: str, minggu: str, sesi: str | None, model: str) -> list[str]:
    """Tren harian (Anoman): seperti Riset tetapi tanpa izin menulis berkas apa pun; jawabannya JSON yang disimpan program. Modelnya
    Sonnet (hemat kuota: jalan tiap hari), kecuali TREN_MODEL diisi."""
    cmd = [exe, "-p", "--output-format", "json", "--restricted", "--safe-mode", "--strict-mcp-config",
           "--permission-mode", "dontAsk", "--permission-prompts", "none", "--model", os.getenv("TREN_MODEL") or MODEL_TREN,
           "--tools", "Read,Glob,Grep,WebSearch,WebFetch",
           "--allowedTools", "Read", "Glob", "Grep", "WebSearch", "WebFetch",
           "--disallowedTools", *_TAK_DIBACA]
    return cmd + (["--resume", sesi] if sesi else [])


def perintah_rencana(exe: str, minggu: str, sesi: str | None, model: str) -> list[str]:
    """Perencana (Kresna) menyusun rencana baru: tanpa Bash dan jaringan, hanya boleh menulis rencana minggu itu."""
    return perintah_kresna(exe, minggu, sesi, model)


def perintah_agen(exe: str, label: str, sesi: str | None, model: str) -> list[str]:
    """Izin Claude menurut label pemanggilan: "riset:<minggu>" → Riset; "tren:<minggu>" → tren harian; "rencana:<minggu>" atau "<minggu>" → Perencana."""
    jalur, _, minggu = label.rpartition(":")
    if not WEEK_RE.match(minggu):
        raise AntreanGagal(f"label pemanggilan Claude tidak sah: {label!r}")
    return {"riset": perintah_riset, "tren": perintah_tren}.get(jalur, perintah_rencana)(exe, minggu, sesi, model)


def _utama_dan_perbaiki(nama: str, root: Path) -> tuple[str, str]:
    berkas = root / "prompts" / nama
    teks = (berkas if berkas.exists() else ROOT / "prompts" / nama).read_text(encoding="utf-8")
    utama, perbaiki = re.split(r"<!-- PERBAIKI -->", teks)
    return utama, perbaiki


def _tulis_agen(berkas: Path, utama: str, perbaiki: str, label: str, claude: revisi.Claude, cek, tahap, teks_tahap: tuple[str, str],
                simpul: str, **isi) -> None:
    """Claude menulis `berkas`; `cek()` (galat atau "") memeriksanya; gagal → diperbaiki (maks MAKS_PANGGILAN). Berkas dipulihkan
    bila gagal atau kuota habis."""
    sebelum = berkas.read_bytes() if berkas.exists() else None
    prompt = _isi(utama, isi)
    sesi, galat = None, ""
    try:
        for ke in range(1, MAKS_PANGGILAN + 1):
            tahap(teks_tahap[0] if ke == 1 else teks_tahap[1], simpul)
            jawaban, sesi = claude(prompt, label, sesi)
            for baris in jawaban.strip().splitlines():
                if baris.strip().strip("`*").startswith("TIDAK BISA"):
                    raise AntreanGagal(baris.strip().strip("`*"), simpul)
            if not berkas.exists() or (ke == 1 and sebelum is not None and berkas.read_bytes() == sebelum):
                raise AntreanGagal(f"{simpul} tidak menulis {berkas.name}: {jawaban.strip()[:200]}", simpul)
            galat = cek()
            if not galat:
                return
            prompt = _isi(perbaiki, {**isi, "galat": galat[-2000:]}).strip()
        raise AntreanGagal(f"{berkas.name} belum lolos setelah {MAKS_PANGGILAN} percobaan: {galat[-300:]}", simpul)
    except Exception:
        if sebelum is None:
            berkas.unlink(missing_ok=True)
        else:
            berkas.write_bytes(sebelum)
        raise


def _isi(teks: str, nilai: dict) -> str:
    for k, v in nilai.items():
        teks = teks.replace("{" + k + "}", str(v))
    return teks


def _permintaan(minggu: str, root: Path) -> str:
    p = root / "data" / "permintaan" / f"{minggu}.md"
    try:
        return p.read_text(encoding="utf-8").strip() or "(kosong)"
    except OSError:
        return "(tidak ada)"


def _galat_rencana(minggu: str, root: Path, footage_asli: int | None) -> str:
    try:
        p = plan_mod.load(plan_mod.plan_path(minggu, root))
        galat = [f"isi minggu={p.minggu}, bukan {minggu}"] if p.minggu != minggu else plan_mod.check(p, root, wajib_tren=True)[0]
    except plan_mod.PlanError as e:
        return str(e)
    if footage_asli is not None:
        n = sum(1 for it in p.items if it.cara_produksi == "footage")
        if n != footage_asli:
            galat.append(f"admin meminta tepat {footage_asli} video footage asli (cara_produksi=\"footage\"), rencana memuat {n}")
    return "\n".join(f"- {g}" for g in galat)


def _minggu(job: dict, root: Path, claude: revisi.Claude, perintah: revisi.Perintah, tahap) -> None:
    """Satu permintaan "susun minggu" dari chat: Riset → Perencana → papan, berhenti di persetujuan rencana (gerbang manusia).
    Langkah dipilih `senin.periksa` seperti alur mingguan; permintaan baru selalu menghasilkan rencana baru."""
    minggu, board = job["minggu"], _papan(root)
    riset_selesai = rencana_selesai = False
    for _ in range(6):
        langkah = senin.periksa(minggu, root, board).nama
        if langkah in ("perencana", "papan") and job.get("riset") and not riset_selesai:
            langkah = "riset"
        elif langkah == "papan" and not rencana_selesai:
            langkah = "perencana"
        if langkah in ("riset", "perencana"):
            # serah terima dari Dalang (seperti `dalang senin --catat`): tanpa ini Dalang dan Anoman tidak pernah tampak bekerja di Panggung
            events.emit("Dalang", senin.AGEN_LANGKAH[langkah], f"Mulai langkah {langkah} minggu {minggu}", minggu=minggu,
                        path=events.events_path(root))
        if langkah == "riset":
            # data tren nyata dulu (API/feed resmi); gagal tidak menghentikan Riset, Anoman mencatatnya di tidak_ditemukan
            tahap("Mengambil data tren (Instagram, Google Trends)", "Riset")
            perintah(["dalang.cli", "pantau", minggu])
            utama, perbaiki = _utama_dan_perbaiki("susun_riset.md", root)

            def cek_brief() -> str:
                ok, keluaran = perintah(["dalang.cli", "brief-cek", minggu, "--terapkan"])
                return "" if ok else _baris_galat(keluaran)

            _tulis_agen(root / "data" / "briefs" / f"{minggu}.md", utama, perbaiki, f"riset:{minggu}", claude, cek_brief, tahap,
                        ("Mencari tren dan menulis brief", "Memperbaiki brief"), "Riset", minggu=minggu, permintaan=_permintaan(minggu, root))
            riset_selesai = True
        elif langkah == "perencana":
            utama, perbaiki = _utama_dan_perbaiki("susun_rencana.md", root)
            _tulis_agen(plan_mod.plan_path(minggu, root), utama, perbaiki, f"rencana:{minggu}", claude,
                        lambda: _galat_rencana(minggu, root, job.get("footage_asli")), tahap,
                        ("Menyusun rencana 7 hari", "Memperbaiki rencana"), "Perencana", minggu=minggu, permintaan=_permintaan(minggu, root),
                        footage_asli="tidak diminta" if job.get("footage_asli") is None else job["footage_asli"])
            rencana_selesai = True
        elif langkah == "papan":
            tahap("Memasukkan rencana ke papan tugas", "Perencana")
            ok, keluaran = perintah(["dalang.cli", "plan-ke-papan", minggu])
            if not ok:
                raise AntreanGagal(_baris_galat(keluaran), "Perencana")
            return
        elif langkah in ("persetujuan", "selesai", "revisi_rencana"):
            return
        else:
            raise AntreanGagal(f"Langkah mingguan tidak dikenal: {langkah}", "Dalang")
    raise AntreanGagal("Alur minggu tidak selesai setelah 6 langkah; periksa data/briefs dan data/plans.", "Dalang")


def _rencana(minggu: str, root: Path, claude: revisi.Claude, tahap) -> None:
    board = _papan(root)
    permintaan = senin.periksa(minggu, root, board)
    if permintaan.nama != "revisi_rencana":
        raise AntreanGagal("Tidak ada lagi konten yang menunggu revisi rencana.")
    berkas = plan_mod.plan_path(minggu, root)
    sebelum = berkas.read_bytes()
    templat = root / "prompts" / "revisi_rencana.md"
    teks = (templat if templat.exists() else ROOT / "prompts" / "revisi_rencana.md").read_text(encoding="utf-8")
    utama, perbaiki = re.split(r"<!-- PERBAIKI -->", teks)
    prompt = utama.replace("{minggu}", minggu).replace("{permintaan}", permintaan.keterangan)
    sesi, galat = None, ""
    try:
        for ke in range(1, MAKS_PANGGILAN + 1):
            tahap("Menulis ulang rencana" if ke == 1 else "Memperbaiki rencana", "Perencana")
            jawaban, sesi = claude(prompt, minggu, sesi)
            for baris in jawaban.strip().splitlines():
                if baris.strip().strip("`*").startswith("TIDAK BISA"):
                    raise AntreanGagal(baris.strip().strip("`*"))
            if ke == 1 and berkas.read_bytes() == sebelum:
                raise AntreanGagal(f"Kresna tidak mengubah apa pun: {jawaban.strip()[:200]}")
            try:
                plan_mod.terapkan_revisi(minggu, root, board, dry_run=True)
            except plan_mod.PlanError as e:
                galat = str(e)
                prompt = perbaiki.replace("{minggu}", minggu).replace("{galat}", galat[-2000:]).strip()
                continue
            plan_mod.terapkan_revisi(minggu, root, board)
            return
        raise AntreanGagal(f"Rencana belum lolos setelah {MAKS_PANGGILAN} percobaan: {galat[-300:]}")
    except Exception:
        berkas.write_bytes(sebelum)
        raise


def mulai_pekerja(root: Path = ROOT) -> None:
    """Jalankan `dalang kerja` terpisah dari server (tetap jalan bila server dimatikan). Log: data/logs/antrean.log."""
    revisi.jalankan_terpisah(root, root / "data" / "logs" / "antrean.log", "kerja")
