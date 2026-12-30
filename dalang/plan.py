"""Rencana mingguan (keluaran agen Perencana): data/plans/<minggu>.json + pemeriksaan aturan keras di luar skema."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import yaml

from dalang import brief as brief_mod
from dalang import fakta, keutuhan, riwayat, rubrik, tema, tren
from dalang import footage as footage_mod
from dalang.board import Board
from dalang.schemas import FORMAT_VIDEO_ANIMASI, Format, Pilar, Plan, PlanItem, Status, Task

ROOT = Path(__file__).resolve().parent.parent
MIN_KLIP_PER_ITEM = 3           # klip bertag pilar yang dianggap cukup untuk satu konten video
MAKS_RESEP_SEMINGGU = 2         # uji W53: 3 dari 6 video memakai tutorial-bersih dan tampak sama
FORMAT_VIDEO = {Format.reels_broll, Format.reels_bicara, Format.before_after}
FORMAT_FOOTAGE_ASLI = {Format.reels_broll}      # yang bisa dibuat dari klip mentah oleh Racik (montase b-roll)


class PlanError(Exception):
    pass


def plan_path(minggu: str, root: Path = ROOT) -> Path:
    return root / "data" / "plans" / f"{minggu}.json"


def load(path: Path) -> Plan:
    try:
        return Plan(**json.loads(Path(path).read_text(encoding="utf-8")))
    except json.JSONDecodeError as e:
        raise PlanError(f"JSON tidak valid: {e}") from e
    except ValueError as e:
        raise PlanError(str(e)) from e


def week_dates(minggu: str) -> list[date]:
    y, w = minggu.split("-W")
    return [date.fromisocalendar(int(y), int(w), d) for d in range(1, 8)]


def mode_video(root: Path = ROOT) -> str:
    """Cara video diproduksi (config/produksi.yaml): "animasi" atau "footage". Tanpa berkas atau isinya tidak dikenal →
    "footage", yaitu aturan yang lebih ketat."""
    try:
        isi = yaml.safe_load((root / "config" / "produksi.yaml").read_text(encoding="utf-8"))
        return "animasi" if isi["mode_video"] == "animasi" else "footage"
    except (OSError, yaml.YAMLError, KeyError, TypeError):
        return "footage"


def konten_seminggu(root: Path = ROOT) -> int:
    """Target konten seminggu (`konten_seminggu` di config/produksi.yaml), 1 sampai 14; tidak diisi atau rusak = 10."""
    try:
        n = int((yaml.safe_load((root / "config" / "produksi.yaml").read_text(encoding="utf-8")) or {})["konten_seminggu"])
        return n if 1 <= n <= 14 else 10
    except (OSError, yaml.YAMLError, KeyError, TypeError, ValueError):
        return 10


def cek_pendek(plan: Plan) -> list[str]:
    """`pendek` hanya untuk reels_broll (story hilang dalam 24 jam), dan dua video sehari berarti minimal satu pendek."""
    errors = [f"item {i}: `pendek` hanya untuk format reels_broll, bukan {it.format.value}"
              for i, it in enumerate(plan.items) if it.pendek and it.format != Format.reels_broll]
    for tgl in sorted({it.tanggal_tayang for it in plan.items}):
        video = [i for i, it in enumerate(plan.items) if it.tanggal_tayang == tgl and it.format in FORMAT_VIDEO]
        if len(video) > 1 and not any(plan.items[i].pendek for i in video):
            errors.append(f"{tgl}: dua video (item {video}) tanpa yang pendek; beri `\"pendek\": true` pada salah satunya")
    return errors


def porsi_minimal(root: Path = ROOT) -> dict[str, float]:
    """`porsi_minimal` tiap pilar di config/pillars.yaml. Operator menggesernya sesudah ada data performa."""
    try:
        d = yaml.safe_load((root / "config" / "pillars.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}
    return {k: float(v["porsi_minimal"]) for k, v in d.items() if isinstance(v, dict) and v.get("porsi_minimal")}


MIN_KANDIDAT_POLA = 2          # per slot: kandidat yang meminjam pola tren (bila rencana memakai pola sama sekali)


def pola_tersedia(minggu: str, root: Path = ROOT) -> list[str]:
    """Rujukan pola tren yang ada di brief minggu itu ("hook_naik.0", "tren_format.1"); kosong bila brief tidak ada atau tidak sah."""
    try:
        b, _ = brief_mod.parse(brief_mod.archive_path(minggu, root), root)
    except (brief_mod.BriefError, OSError):
        return []
    return [f"{bagian}.{n}" for bagian in ("tren_format", "hook_naik") for n in range(len(getattr(b, bagian)))] + [
        f"kartu_tren.{n}" for n, k in enumerate(tren.versi_kini(b.kartu_tren, root)) if not tren.alasan_tolak(k, b.tanggal_riset)]


TANPA_TREN = "tren tidak dipakai:"          # awal catatan_operator bila Kresna sengaja memakai lebih sedikit tren


def cek_tren(plan: Plan, b: brief_mod.Brief, root: Path = ROOT, wajib: bool = False) -> list[str]:
    """Paling banyak 6 dari 10 konten memakai tren (`tren.maksimal`), dan trennya (menurut pembaruan harian) belum basi pada tanggal tayang.
    `wajib` (rencana baru): selama kartunya ada, setengah konten memakainya (`tren.minimal`) dan jembatannya ditulis."""
    kini = tren.versi_kini(b.kartu_tren, root)
    urut = {k.nama.lower(): n for n, k in enumerate(b.kartu_tren)}

    def kartu(rujukan: list[str]) -> set[int]:
        hasil = set()
        for r in rujukan:
            bagian, _, n = r.partition(".")
            if bagian == "kartu_tren":
                hasil.add(int(n))
            elif bagian in ("tren_format", "hook_naik") and int(n) < len(getattr(b, bagian)) and (nama := getattr(b, bagian)[int(n)].kartu.lower()) in urut:
                hasil.add(urut[nama])
        return hasil

    errors, pakai, terpakai = [], [], set()
    for i, it in enumerate(plan.items):
        rujukan = [r for n in it.dari_rekomendasi if 0 <= n < len(b.rekomendasi) for r in b.rekomendasi[n].rujukan]
        ada = {n for n in kartu(rujukan + (it.konsep.kandidat[it.konsep.terpilih].pola if it.konsep else [])) if n < len(b.kartu_tren)}
        if ada:
            pakai.append(i)
            terpakai |= ada
            if wajib and it.konsep and not any(r.startswith("kartu_tren.") for r in it.konsep.kandidat[it.konsep.terpilih].pola):
                errors.append(f"item {i}: memakai tren tetapi konsep terpilih tidak menjembataninya; isi `pola` kartu_tren.N dan `pola_cara` (kesamaan nyatanya)")
        for k in (kini[n] for n in sorted(ada)):
            if tolak := tren.alasan_tolak(k, date.fromisoformat(it.tanggal_tayang)):
                errors.append(f"item {i}: tren '{k.nama}' {tolak} pada {it.tanggal_tayang}; majukan atau ganti")
    if len(pakai) > tren.maksimal(len(plan.items)):
        errors.append(f"{len(pakai)} dari {len(plan.items)} konten memakai tren (item {pakai}); paling banyak {tren.maksimal(len(plan.items))}")
    if wajib and plan.items and not any(c.teks.lower().startswith(TANPA_TREN) for c in plan.catatan_operator):
        awal = date.fromisoformat(min(it.tanggal_tayang for it in plan.items))
        siap = [n for n, k in enumerate(kini) if not tren.alasan_tolak(k, awal)]
        perlu = min(tren.minimal(len(plan.items)), len(siap))
        if len(pakai) < perlu:
            sisa = "; ".join(f"kartu_tren.{n} {kini[n].nama} (basi {kini[n].perkiraan_basi})" for n in siap if n not in terpakai)
            errors.append(f"baru {len(pakai)} konten memakai tren, harus {perlu}: ganti item tanpa tren yang paling lemah dengan ide kartu yang belum "
                          f"dipakai ({sisa}), atau bila memang tidak ada yang pantas tulis catatan_operator berawalan 'Tren tidak dipakai:' dengan alasannya")
    return errors


def cek_pola(plan: Plan, root: Path = ROOT) -> list[str]:
    """Tahap 3: rujukan `pola` kandidat harus ada di brief dan disertai `pola_cara`. Bila rencana memakai pola sama sekali,
    tiap slot wajib punya minimal 2 kandidat yang meminjamnya (rencana lama tanpa pola tidak ditolak; eval yang mengukur
    pemakaiannya: `pola_tren_dipakai`)."""
    errors: list[str] = []
    ada = set(pola_tersedia(plan.minggu, root))
    memakai = any(k.pola for it in plan.items if it.konsep for k in it.konsep.kandidat)
    for i, it in enumerate(plan.items):
        if it.konsep is None:
            continue
        sah = 0
        for n, k in enumerate(it.konsep.kandidat):
            if not k.pola:
                continue
            salah = [r for r in k.pola if r not in ada]
            if salah:
                errors.append(f"item {i} kandidat {n}: pola {salah} tidak ada di brief (ada: {sorted(ada) or 'tidak ada'})")
            elif len(k.pola_cara.strip()) < 20:
                errors.append(f"item {i} kandidat {n}: isi `pola_cara` (mekanisme yang dipinjam dari {k.pola}, min. 20 huruf)")
            else:
                sah += 1
        if memakai and ada and sah < MIN_KANDIDAT_POLA:
            errors.append(f"item {i}: minimal {MIN_KANDIDAT_POLA} dari 4 kandidat meminjam pola tren brief (`pola` + `pola_cara`); ada {sah}")
    return errors


def cek_konsep(plan: Plan, root: Path = ROOT) -> list[str]:
    """Ideasi: tiap slot (video dan gambar) punya 4 kandidat dengan hook baru yang bukan pembuka iklan, minimal 3 format
    cerita, tanpa klaim, bertema; tema terpilih/cadangan belum dipakai pilar itu dalam 2 minggu. Slot gambar: ≥ 1 kandidat lucu."""
    errors: list[str] = []
    lama = riwayat.hook_lama(root)
    dipakai: set[str] = set()
    tema_rencana: dict[tuple[str, str], int] = {}
    errors += cek_pola(plan, root)
    for i, it in enumerate(plan.items):
        if it.konsep is None:
            errors.append(f"item {i}: setiap slot wajib punya `konsep` (4 kandidat, prompts/ideasi.md)")
            continue
        peka = any(c.jenis == "sensitivitas" and (not c.untuk_item or i in c.untuk_item) for c in plan.catatan_operator)
        if it.format not in FORMAT_VIDEO_ANIMASI and not peka and not any(k.lucu for k in it.konsep.kandidat):
            errors.append(f"item {i}: slot {it.format.value} butuh minimal 1 kandidat dengan belokan lucu (`lucu: true`)")
        for n, k in enumerate(it.konsep.kandidat):
            if it.format.value != "poster" and len(k.adegan) < 2:
                errors.append(f"item {i} kandidat {n}: `adegan` minimal 2 (poster saja yang boleh satu)")
            if keutuhan.pembuka_iklan(k.hook):
                errors.append(f"item {i} kandidat {n}: hook '{k.hook}' bergaya iklan; buka dengan kejadian atau ucapan")
            if not k.tema.strip():
                errors.append(f"item {i} kandidat {n}: isi `tema` (1–3 kata)")
            kunci = riwayat.kunci_hook(k.hook)
            if kunci in lama:
                errors.append(f"item {i} kandidat {n}: hook '{k.hook}' sudah pernah dipakai atau ada di bank pola; buat yang baru")
            elif kunci in dipakai:
                errors.append(f"item {i} kandidat {n}: hook '{k.hook}' kembar dengan kandidat lain")
            dipakai.add(kunci)
        if len({k.format_cerita.strip().lower() for k in it.konsep.kandidat}) < 3:
            errors.append(f"item {i}: 4 kandidat harus memakai minimal 3 format cerita berbeda")
        for n in (it.konsep.terpilih, it.konsep.cadangan):
            k = it.konsep.kandidat[n]
            for teks in (k.hook, k.ide, k.punchline):
                errors += fakta.cek_teks(teks, root, konteks=f"item {i} konsep {n}", pilar=it.pilar.value)
        sudah = tema.terpakai(root, plan.minggu, it.pilar.value)
        for n in (it.konsep.terpilih, it.konsep.cadangan):
            for t in sorted(tema.konsep(it.konsep.kandidat[n].model_dump(), root)):
                if t in sudah:
                    errors.append(f"item {i} kandidat {n}: tema '{t}' sudah dipakai {sudah[t]} (pilar {it.pilar.value}, "
                                  "maks 1 kali per 2 minggu); pilih tema lain")
        for t in sorted(tema.konsep(it.konsep.kandidat[it.konsep.terpilih].model_dump(), root)):
            lain = tema_rencana.setdefault((it.pilar.value, t), i)
            if lain != i:
                errors.append(f"item {i}: tema '{t}' sama dengan item {lain} di pilar {it.pilar.value}; satu tema sekali per 2 minggu")
    return errors


def cek_rubrik(plan: Plan, root: Path = ROOT, *, wajib: bool = False) -> list[str]:
    """Selingan: rubriknya dikenal, sedang aktif, dan tidak dipakai dua kali seminggu. Pilar lain tidak memakai rubrik."""
    errors: list[str] = []
    boleh, dipakai = rubrik.aktif(root), {}
    for i, it in enumerate(plan.items):
        if it.pilar.value != rubrik.PILAR:
            if it.rubrik:
                errors.append(f"item {i}: `rubrik` hanya untuk pilar {rubrik.PILAR}")
            continue
        if not it.rubrik:
            if wajib:
                errors.append(f"item {i}: pilar selingan wajib punya `rubrik` ({', '.join(boleh)})")
            continue
        if it.rubrik not in boleh:
            errors.append(f"item {i}: rubrik '{it.rubrik}' tidak aktif; pilih {', '.join(boleh)} (config/pillars.yaml)")
        if it.rubrik in dipakai:
            errors.append(f"item {i}: rubrik '{it.rubrik}' sudah dipakai item {dipakai[it.rubrik]}; satu rubrik sekali seminggu")
        dipakai[it.rubrik] = i
    return errors


FOOTAGE_CUKUP = 2 * MIN_KLIP_PER_ITEM      # klip belum terpakai per pilar agar Kresna wajib memakai footage untuk ≥ 1 video
TAG_TERLARANG = {"dikecualikan", "tidak_aman"}


def footage_tersedia(root: Path = ROOT) -> dict[str, int]:
    """Klip di footage/INDEX.csv yang belum dipakai konten lain dan tidak dikecualikan, per pilar."""
    from dalang import footage_pakai

    klips = [k for k in footage_pakai.tersedia(footage_mod.load_index(root), "", root) if not (k.tag & TAG_TERLARANG)]
    return {p.value: footage_mod.count_for(klips, p.value) for p in Pilar}


def cek_resep(plan: Plan, root: Path = ROOT, sebelum: str | None = None) -> list[str]:
    """Rencana baru: tiap video punya `resep` yang ada, cocok dengan format dan cara produksinya, dan tidak sama dengan video
    sebelumnya (urut jadwal; `sebelum` = resep video terakhir minggu lalu)."""
    from dalang import resep as resep_mod

    mode = mode_video(root)
    errors: list[str] = []
    urut = sorted((i for i, it in enumerate(plan.items) if it.format in FORMAT_VIDEO | {Format.story}), key=lambda i: (plan.items[i].tanggal_tayang, plan.items[i].jam_tayang))
    kemarin = sebelum
    for i in urut:
        it = plan.items[i]
        if not it.resep:
            errors.append(f"item {i}: video wajib punya `resep` (racik/resep/*.yaml: {', '.join(resep_mod.semua(root))})")
            continue
        k = it.konsep.kandidat[it.konsep.terpilih] if it.konsep else None
        lucu = k.lucu if k else None
        klip = None
        if (it.cara_produksi or mode) == "footage":                 # klip folder yang belum terpakai + klip yang diminta untuk item ini
            klip = footage_tersedia(root).get(it.pilar.value, 0) + sum(
                d.jumlah_klip for d in plan.daftar_footage_dicari if i in d.untuk_item)
        masalah = resep_mod.cocok(it.resep, it.format.value, it.cara_produksi or mode, root, lucu=lucu, klip=klip)
        if masalah:
            errors.append(f"item {i}: {masalah}")
        diminta = resep_mod.diminta_teks(it.judul_kerja)
        if diminta and diminta != it.resep and not resep_mod.cocok(diminta, it.format.value, it.cara_produksi or mode, root,
                                                                    lucu=lucu, klip=klip):
            errors.append(f"item {i}: judul meminta gaya {diminta}; pakai `resep: {diminta}`")
        if kemarin and it.resep == kemarin:
            errors.append(f"item {i}: resep {it.resep} sama dengan video sebelumnya; dilarang dua video berturut-turut")
        kemarin = it.resep
    pakai = [plan.items[i].resep for i in urut if plan.items[i].resep]
    for nama in sorted({n for n in pakai if pakai.count(n) > MAKS_RESEP_SEMINGGU}):
        errors.append(f"resep {nama} dipakai {pakai.count(nama)} kali minggu ini; maks {MAKS_RESEP_SEMINGGU} (video jadi seragam)")
    # Footage cukup → minimal satu reels_broll pilar itu memakai footage asli (kecuali admin memaksa animasi lewat cara_produksi).
    if any(it.cara_produksi == "footage" for it in plan.items) or any(it.cara_produksi == "animasi" for it in plan.items):
        return errors
    ada = footage_tersedia(root)
    for pilar in sorted({it.pilar.value for it in plan.items if it.format in FORMAT_FOOTAGE_ASLI}):
        if ada.get(pilar, 0) >= FOOTAGE_CUKUP:
            errors.append(f"footage pilar {pilar} cukup ({ada[pilar]} klip belum terpakai di footage/INDEX.csv): minimal satu reels_broll "
                          f"{pilar} wajib `cara_produksi: footage` dengan resep berbasis footage/podcast")
            break
    return errors


def check(plan: Plan, root: Path = ROOT, *, wajib_konsep: bool = False, wajib_resep: bool = False,
          resep_sebelum: str | None = None, wajib_tren: bool = False) -> tuple[list[str], list[str]]:
    """Kembalikan (kesalahan, peringatan). Kesalahan = rencana tidak boleh masuk papan tugas.
    `wajib_konsep` (rencana baru): semua slot harus sudah diideasikan. `wajib_resep`: tiap video punya resep edit."""
    errors: list[str] = cek_konsep(plan, root) + cek_pendek(plan) if wajib_konsep else []
    if wajib_resep:
        errors += cek_resep(plan, root, resep_sebelum)
    warns: list[str] = []
    days = {d.isoformat() for d in week_dates(plan.minggu)}
    n = len(plan.items)

    seen: dict[tuple[str, str], int] = {}
    per_day: dict[str, int] = {}
    for i, it in enumerate(plan.items):
        if it.tanggal_tayang not in days:
            errors.append(f"item {i}: tanggal {it.tanggal_tayang} di luar minggu {plan.minggu}")
        key = (it.tanggal_tayang, it.jam_tayang)
        if key in seen:
            errors.append(f"item {i}: bentrok jadwal dengan item {seen[key]} ({key[0]} {key[1]})")
        seen[key] = i
        per_day[it.tanggal_tayang] = per_day.get(it.tanggal_tayang, 0) + 1
        for masalah in fakta.cek_teks(it.judul_kerja, root, konteks=f"item {i}", angka=False):    # judul kerja = teks internal
            errors.append(masalah)
        if it.format_cadangan is not None:
            warns.append(f"item {i}: format_cadangan diisi; mode prototipe tidak memakainya (kosongkan)")

    errors += cek_rubrik(plan, root, wajib=wajib_konsep)
    for pilar, minimal in porsi_minimal(root).items():
        ada = sum(1 for it in plan.items if it.pilar.value == pilar)
        if ada / n < minimal:
            errors.append(f"pilar {pilar} hanya {ada}/{n}; minimal {int(minimal * 100)}% (config/pillars.yaml)")
    target = konten_seminggu(root)
    if not target - 2 <= n <= target:
        warns.append(f"jumlah konten {n}; target {target} per minggu")
    if any(c > 2 for c in per_day.values()):
        errors.append("lebih dari 2 konten dalam satu hari")
    kosong = sorted(days - set(per_day))
    if kosong:
        warns.append(f"hari tanpa konten: {', '.join(kosong)}")

    # rujukan ke rekomendasi brief Riset
    bp = brief_mod.archive_path(plan.minggu, root)
    if not bp.exists():
        errors.append(f"brief {bp.name} belum ada; jalankan /riset {plan.minggu} dulu")
    else:
        try:
            b, _ = brief_mod.parse(bp, root)
            for i, it in enumerate(plan.items):
                for r in it.dari_rekomendasi:
                    if not 0 <= r < len(b.rekomendasi):
                        errors.append(f"item {i}: dari_rekomendasi {r} tidak ada (brief punya {len(b.rekomendasi)})")
            errors += cek_tren(plan, b, root, wajib_tren)
            pakai = {r for it in plan.items for r in it.dari_rekomendasi}
            for r in sorted(set(range(len(b.rekomendasi))) - pakai):
                warns.append(f"rekomendasi brief #{r} tidak dipakai di rencana")
            footage_asli = {i for i, r in enumerate(b.rekomendasi) if r.butuh_footage_asli}
            for i, it in enumerate(plan.items):
                if footage_asli & set(it.dari_rekomendasi):
                    warns.append(f"item {i}: rekomendasi butuh footage asli; mode prototipe memakai footage stok")
        except brief_mod.BriefError as e:
            errors.append(f"brief tidak valid: {e}")
    for c in plan.catatan_operator:
        for i in c.untuk_item:
            if not 0 <= i < n:
                errors.append(f"catatan_operator ({c.jenis}) menunjuk item {i} yang tidak ada")
    # mode footage: video hanya direncanakan bila footage-nya ada di footage/INDEX.csv; kekurangan → daftar_footage_dicari.
    # Mode animasi tidak memakai footage, jadi tidak ada yang dituntut.
    klips = footage_mod.load_index(root)
    diminta = {i for d in plan.daftar_footage_dicari for i in d.untuk_item}
    for d in plan.daftar_footage_dicari:
        for i in d.untuk_item:
            if not 0 <= i < n:
                errors.append(f"daftar_footage_dicari menunjuk item {i} yang tidak ada")
    mode = mode_video(root)
    for i, it in enumerate(plan.items):
        if it.cara_produksi == "footage" and it.format not in FORMAT_FOOTAGE_ASLI:
            errors.append(f"item {i}: footage asli hanya untuk format reels_broll (montase klip), bukan {it.format.value}")
            continue
        if it.cara_produksi and it.format not in FORMAT_VIDEO:
            errors.append(f"item {i}: cara_produksi hanya untuk format video, bukan {it.format.value}")
            continue
        if (it.cara_produksi or mode) != "footage" or it.format not in FORMAT_VIDEO:
            continue
        tag = "bicara" if it.format == Format.reels_bicara else it.pilar.value
        ada = footage_mod.count_for(klips, tag)
        if ada < MIN_KLIP_PER_ITEM and i not in diminta:
            errors.append(f"item {i}: format {it.format.value} butuh footage bertag '{tag}' (ada {ada}, perlu ≥ {MIN_KLIP_PER_ITEM}) "
                          "tetapi tidak ada di footage/INDEX.csv dan tidak masuk daftar_footage_dicari")
    return errors, warns


def _manual(t: Task) -> bool:
    """Dibuat admin lewat Panggung, bukan dari rencana: tidak punya item."""
    return t.catatan.startswith("dibuat manual")


def pasangan(plan: Plan, tugas: list[Task]) -> list[tuple[PlanItem, Task]] | None:
    """Item rencana ↔ tugas papan. Tugas dibuat berurutan dari item, jadi item ke-i = tugas ke-i pada rombongan terakhir
    (rombongan lama yang dibatalkan ada di depannya). Konten buatan admin dilewati, supaya tidak menggeser pasangan yang lain. None bila tugasnya lebih sedikit daripada item."""
    urut = sorted((t for t in tugas if not _manual(t)), key=lambda t: int(t.id.split("-")[1]))
    if len(urut) < len(plan.items):
        return None
    return list(zip(plan.items, urut[-len(plan.items):]))


def _isi(x: PlanItem | Task) -> tuple:
    return x.pilar, x.format, x.judul_kerja, x.tanggal_tayang, x.jam_tayang


def terapkan_revisi(minggu: str, root: Path | None = None, board: Board | None = None, dry_run: bool = False) -> list[Task]:
    """Salin item rencana yang sudah ditulis ulang ke tugas berstatus Revisi rencana → Direncanakan (minta persetujuan lagi).
    Ditolak seluruhnya bila ada konten lain yang berubah, jumlah item berubah, atau rencana tidak lolos plan-cek."""
    root = root or ROOT
    board = board or Board()
    p = load(plan_path(minggu, root))
    if p.minggu != minggu:
        raise PlanError(f"isi minggu={p.minggu} tidak cocok dengan nama file {minggu}")
    tugas = board.list(minggu=minggu)
    if not any(t.status == Status.revisi_rencana for t in tugas):
        raise PlanError(f"tidak ada konten berstatus Revisi rencana di minggu {minggu}")
    pas = pasangan(p, tugas)
    errors, _ = check(p, root)
    if errors:
        raise PlanError("belum lolos plan-cek:\n  - " + "\n  - ".join(errors))
    di_rencana = {t.id for _, t in pas or []}
    if pas is None or any(t.status != Status.dibatalkan and not _manual(t) and t.id not in di_rencana for t in tugas):
        raise PlanError("jumlah item rencana berubah; revisi tidak boleh menambah atau menghapus konten")
    tersentuh = [f"item {i} ({t.id}, {t.status.value})" for i, (it, t) in enumerate(pas)
                 if t.status != Status.revisi_rencana and _isi(it) != _isi(t)]
    if tersentuh:
        raise PlanError("hanya konten bertanda Revisi rencana yang boleh diubah; ikut berubah: " + ", ".join(tersentuh))
    ditandai = [(it, t) for it, t in pas if t.status == Status.revisi_rencana]
    if dry_run:
        return [t.model_copy(update={"pilar": it.pilar, "format": it.format, "judul_kerja": it.judul_kerja,
                                     "tanggal_tayang": it.tanggal_tayang, "jam_tayang": it.jam_tayang}) for it, t in ditandai]
    # Penanda cara produksi dan resep ikut ditulis ulang: tanpa ini konten yang berubah format (mis. carousel → video) kehilangan
    # resep rencananya dan program memilihkan yang lain (T05-01: diminta stickman, jadi huruf kinetik).
    penanda = lambda it: (f" [produksi: {it.cara_produksi}]" if it.cara_produksi else "") + (f" [resep: {it.resep}]" if it.resep else "") + rubrik.penanda(it.rubrik)
    return [board.set_status(t.id, Status.direncanakan, note=f"rencana direvisi: {it.alasan}{penanda(it)}", actor="Perencana",
                             pilar=it.pilar.value, format=it.format.value, judul_kerja=it.judul_kerja,
                             tanggal_tayang=it.tanggal_tayang, jam_tayang=it.jam_tayang) for it, t in ditandai]


def footage_kurang(plan: Plan, root: Path = ROOT) -> list[dict]:
    """Item video yang masuk daftar_footage_dicari dan footage-nya di INDEX.csv masih kurang (untuk operator)."""
    klips = footage_mod.load_index(root)
    diminta = {i for d in plan.daftar_footage_dicari for i in d.untuk_item}
    out = []
    for i in sorted(diminta):
        if not 0 <= i < len(plan.items) or plan.items[i].format not in FORMAT_VIDEO:
            continue
        it = plan.items[i]
        tag = "bicara" if it.format == Format.reels_bicara else it.pilar.value
        ada = footage_mod.count_for(klips, tag)
        if ada < MIN_KLIP_PER_ITEM:
            out.append({"item": i, "tag": tag, "ada": ada, "perlu": MIN_KLIP_PER_ITEM, "judul": it.judul_kerja})
    return out
