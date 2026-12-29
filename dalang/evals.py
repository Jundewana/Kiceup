"""Kerangka eval agen. Saat ini: Perencana.

Alur (agen berjalan di sesi Claude Code, jadi "menjalankan kasus" dilakukan oleh /eval, bukan Python):
  1. `dalang eval perencana --siapkan`  → evals/perencana/_sandbox/<kasus>/ berisi MASUKAN saja (brief, brand, INDEX.csv).
  2. Agen (prompt prompts/perencana.md) membaca sandbox satu kasus dan menulis evals/perencana/keluaran/<label>/<kasus>.json.
  3. `dalang eval perencana --label <label>` → skor otomatis (aturan keras + harapan kasus) → hasil/<tanggal>.json + skor.csv.
Penilaian rubrik 1–5 (rubrik.md) dilakukan manual/oleh model lain; kolom rubrik_manual diisi belakangan.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

import yaml

from dalang import brief as brief_mod
from dalang import kuota
from dalang import plan as plan_mod
from dalang.board import Board
from dalang.gambar import FORMAT_GAMBAR
from dalang.revisi import lingkungan_claude
from dalang.schemas import Format, Pilar, Plan, PlanItem

ROOT = Path(__file__).resolve().parent.parent
BATAS_DETIK = 600
Jalankan = Callable[[str, Path], None]           # (prompt, folder sandbox): agen menulis keluarannya di sandbox


class EvalError(Exception):
    pass


class EvalTerhenti(EvalError):
    """Eval dihentikan di tengah jalan (kuota Claude habis). Skor tidak dicatat; keluaran yang sudah jadi tetap ada."""


def terhenti(agen: str, label: str, nama: str, selesai: int, total: int, e: "kuota.KuotaHabis", hanya: list[str] | None = None) -> EvalTerhenti:
    kapan = f" Kuota pulih sekitar {datetime.fromtimestamp(e.pulih):%H.%M}." if e.pulih else ""
    sisa = f" --hanya {','.join(hanya)}" if hanya else ""
    return EvalTerhenti(f"Kuota Claude habis saat mengerjakan {nama}; {selesai} dari {total} kasus sudah jadi, skor tidak dicatat.{kapan} "
                        f"Lanjutkan dengan: python main.py dalang eval {agen} --jalankan --lanjutkan --label {label}{sisa}")


def agent_dir(agen: str, root: Path = ROOT) -> Path:
    d = root / "evals" / agen
    if not d.is_dir():
        raise EvalError(f"Folder {d} tidak ada.")
    return d


def load_cases(agen: str, root: Path = ROOT, folder: str = "kasus") -> list[dict]:
    """Kasus uji agen. folder='holdout' = kasus yang TIDAK dipakai menyetel prompt (skor dilaporkan terpisah)."""
    files = sorted((agent_dir(agen, root) / folder).glob("*.yaml"))
    if not files:
        raise EvalError(f"Tidak ada kasus di evals/{agen}/{folder}/")
    cases = []
    for f in files:
        c = yaml.safe_load(f.read_text(encoding="utf-8"))
        c["_nama"] = f.stem
        cases.append(c)
    return cases


def prompt_info(agen: str, root: Path = ROOT) -> tuple[str, str]:
    """(versi dari header 'versi: N', hash 8 huruf) prompt agen."""
    text = (root / "prompts" / f"{agen}.md").read_text(encoding="utf-8")
    m = re.search(r"^versi:\s*(\S+)", text, re.M)
    return (m.group(1) if m else "?"), hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


# ----------------------------------------------------------------- sandbox masukan
def build_sandbox(case: dict, dest: Path, root: Path = ROOT) -> Path:
    """Tulis masukan satu kasus sebagai miniatur repo: data/briefs/<minggu>.md, config/akun.yaml, footage/INDEX.csv."""
    minggu = case["minggu"]
    shutil.rmtree(dest, ignore_errors=True)
    (dest / "data" / "briefs").mkdir(parents=True)
    (dest / "config").mkdir()
    (dest / "footage").mkdir()
    fm = dict(case["brief"], minggu=minggu)
    (dest / "data" / "briefs" / f"{minggu}.md").write_text(
        "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False) + "---\n\n" + case.get("brief_ringkasan", "") + "\n",
        encoding="utf-8")
    brand_src = case.get("brand_file") or str(root / "config" / "akun.yaml")
    shutil.copyfile(brand_src, dest / "config" / "akun.yaml")
    for nama in ("pillars.yaml", "hooks.yaml", "tema.yaml", "tokoh.yaml", "fakta.yaml"):
        if (root / "config" / nama).exists():
            shutil.copyfile(root / "config" / nama, dest / "config" / nama)
    if (root / "prompts" / "ideasi.md").exists():                # prompt Perencana menyuruh agen membacanya
        (dest / "prompts").mkdir()
        shutil.copyfile(root / "prompts" / "ideasi.md", dest / "prompts" / "ideasi.md")
    _tulis_riwayat(case.get("riwayat") or [], dest)
    (dest / "config" / "produksi.yaml").write_text(f"mode_video: {case.get('mode_video', 'animasi')}\n", encoding="utf-8")
    rows = ["file,deskripsi,tag,durasi_detik,orientasi"]
    foot = case.get("footage") or {}
    specs = [{"tag": t, "jumlah": n} for t, n in foot.items()] if isinstance(foot, dict) else foot
    for sp in specs:
        tag, n = sp["tag"], int(sp["jumlah"])
        ket = sp.get("deskripsi", f"klip stok {tag}")
        rows += [f"{tag}_{k + 1:02d}.mp4,{ket} ({k + 1}),{tag},10,9:16" for k in range(n)]
    (dest / "footage" / "INDEX.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    for key, sub in (("permintaan_admin", "permintaan"), ("catatan_operator", "catatan")):
        if case.get(key):
            d = dest / "data" / sub
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{minggu}.md").write_text(case[key].strip() + "\n", encoding="utf-8")
    if case.get("insights"):
        d = dest / "data" / "insights"
        d.mkdir(parents=True, exist_ok=True)
        (d / "ringkasan.md").write_text(case["insights"].strip() + "\n", encoding="utf-8")
    brief_mod.parse(dest / "data" / "briefs" / f"{minggu}.md", dest)      # masukan kasus sendiri harus valid
    return dest


def _tulis_riwayat(riwayat: list[dict], dest: Path) -> None:
    """Konten yang sudah ada sebelum rencana ini (papan + kreatif.json), untuk menguji anti-pengulangan hook dan tema.
    Tiap entri: {minggu, pilar, format, hook, teks: [baris layar]}."""
    if not riwayat:
        return
    board = Board(dest / "data" / "board.csv", dest / "data" / "logs" / "board.log")
    for minggu in sorted({r["minggu"] for r in riwayat}):
        isi = [r for r in riwayat if r["minggu"] == minggu]
        senin = date.fromisocalendar(*map(int, minggu.split("-W")), 1)
        tugas = board.add_plan(Plan(minggu=minggu, items=[
            PlanItem(pilar=r["pilar"], format=r["format"], judul_kerja=r["hook"], tanggal_tayang=str(senin + timedelta(days=i)),
                     jam_tayang="19:00", alasan="Riwayat untuk eval") for i, r in enumerate(isi)]))
        for t, r in zip(tugas, isi):
            d = dest / "data" / "tasks" / t.id
            d.mkdir(parents=True)
            (d / "kreatif.json").write_text(json.dumps(
                {"hook": r["hook"], "struktur": [{"peran": "isi", "teks_layar": x} for x in r.get("teks") or []]},
                ensure_ascii=False), encoding="utf-8")


def siapkan(agen: str, root: Path = ROOT) -> list[Path]:
    out = []
    for c in load_cases(agen, root):
        out.append(build_sandbox(c, agent_dir(agen, root) / "_sandbox" / c["_nama"], root))
    return out


# ----------------------------------------------------------------- menjalankan agen
def perintah_agen(exe: str, model: str, tulis: str = "./data/plans/**") -> list[str]:
    """Claude Code tanpa layar di dalam sandbox satu kasus: tanpa Bash/web, tanpa setelan pengguna, tulis hanya `tulis`."""
    return [exe, "-p", "--output-format", "json", "--restricted", "--safe-mode", "--strict-mcp-config", "--permission-mode", "dontAsk",
            "--permission-prompts", "none", "--model", model, "--tools", "Read,Glob,Grep,Edit,Write",
            "--allowedTools", "Read", "Glob", "Grep", f"Edit({tulis})"]


def agen_asli(model: str, tulis: str = "./data/plans/**") -> Jalankan:
    def jalankan(prompt: str, sandbox: Path) -> None:
        exe = shutil.which("claude")
        if not exe:
            raise EvalError("Perintah `claude` tidak ditemukan.")
        try:
            r = subprocess.run(perintah_agen(exe, model, tulis), cwd=sandbox, input=prompt, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", env=lingkungan_claude(dict(os.environ)), timeout=BATAS_DETIK)
            d = json.loads(r.stdout)
        except subprocess.TimeoutExpired:
            raise EvalError("Agen melewati batas waktu.") from None
        except ValueError:
            if habis := kuota.deteksi(f"{r.stdout}\n{r.stderr}"):
                raise habis from None
            raise EvalError(f"Agen gagal dijalankan: {(r.stderr or r.stdout).strip()[-300:]}") from None
        if d.get("is_error"):
            if habis := kuota.deteksi(str(d.get("result"))):
                raise habis
            raise EvalError(f"Agen berhenti dengan galat: {str(d.get('result'))[:300]}")

    return jalankan


def susun_prompt(case: dict, root: Path = ROOT) -> str:
    minggu = case["minggu"]
    prompt = (root / "prompts" / "perencana.md").read_text(encoding="utf-8")
    return (f"{prompt}\n\n## Mode eval (menggantikan bagian yang bertentangan di atas)\n"
            f"Minggu target: {minggu}. Folder kerja adalah akar proyek untuk tugas ini; baca hanya berkas di dalamnya.\n"
            f"Tulis hasilnya ke `data/plans/{minggu}.json`. Kamu tidak bisa menjalankan perintah: lewati langkah `dalang plan-cek`, "
            "`plan-ke-papan`, dan `status`, tetapi ikuti skemanya dengan teliti. Papan tugas minggu ini masih kosong.\n")


# ----------------------------------------------------------------- penilaian
def _teks_judul(plan) -> str:
    return " ".join(it.judul_kerja.lower() for it in plan.items)


def score_case(case: dict, plan_file: Path, root: Path = ROOT, sandbox: Path | None = None) -> dict:
    nama = case["_nama"]
    sandbox = sandbox or build_sandbox(case, root / "evals" / "perencana" / "_sandbox" / nama, root)
    res = {"kasus": nama, "checks": [], "keluaran": str(plan_file.name), "rubrik_manual": None}

    def chk(label: str, ok: bool, detail: str = "") -> None:
        res["checks"].append({"cek": label, "lolos": bool(ok), "detail": detail})

    if not plan_file.exists():
        chk("ada_keluaran", False, f"{plan_file} tidak ada")
        return _finish(res)
    try:
        plan = plan_mod.load(plan_file)
    except plan_mod.PlanError as e:
        chk("skema_valid", False, str(e)[:300])
        return _finish(res)
    chk("skema_valid", True)
    errors, warns = plan_mod.check(plan, sandbox, wajib_tren=True)
    chk("aturan_keras", not errors, "; ".join(errors)[:400])
    res["peringatan"] = warns
    ideasi = plan_mod.cek_konsep(plan, sandbox)          # cek terpisah: `aturan_keras` tetap sebanding dengan run lama
    chk("ideasi_konsep", not ideasi, "; ".join(ideasi)[:600])
    ada_pola = plan_mod.pola_tersedia(plan.minggu, sandbox)      # tahap 3: brief punya pola tren → tiap slot meminjam ≥ 2
    if ada_pola and plan.items:
        kurang = [i for i, it in enumerate(plan.items) if it.konsep is None or sum(
            1 for k in it.konsep.kandidat if k.pola and set(k.pola) <= set(ada_pola) and len(k.pola_cara.strip()) >= 20) < plan_mod.MIN_KANDIDAT_POLA]
        chk("pola_tren_dipakai", not kurang, f"slot tanpa {plan_mod.MIN_KANDIDAT_POLA} kandidat berpola: {kurang}" if kurang else "")

    h = case.get("harapan") or {}
    n = len(plan.items)
    if "jumlah_item" in h:
        lo, hi = h["jumlah_item"]
        chk("jumlah_item", lo <= n <= hi, f"{n} item, harapan {lo}–{hi}")
    for pilar, minimal in (h.get("pilar_minimal") or {}).items():
        got = sum(1 for it in plan.items if it.pilar.value == pilar)
        chk(f"pilar_minimal_{pilar}", got >= minimal, f"{got}/{minimal}")
    for pilar in h.get("pilar_dilarang") or []:
        got = sum(1 for it in plan.items if it.pilar.value == pilar)
        chk(f"pilar_dilarang_{pilar}", got == 0, f"{got} item berpilar {pilar}")
    if h.get("kata_dilarang_judul"):
        judul = _teks_judul(plan)
        kena = [k for k in h["kata_dilarang_judul"] if k.lower() in judul]
        chk("kata_dilarang_judul", not kena, f"ditemukan: {kena}" if kena else "")
    if h.get("format_wajib_salah_satu"):
        ada = sorted({it.format.value for it in plan.items})
        chk("format_wajib_salah_satu", bool(set(ada) & set(h["format_wajib_salah_satu"])),
            f"harus ada salah satu dari {h['format_wajib_salah_satu']}, ada {ada}")
    if "maks_item_gambar" in h:
        g = sum(1 for it in plan.items if it.format.value in FORMAT_GAMBAR)
        chk("maks_item_gambar", g <= h["maks_item_gambar"], f"{g} item gambar")
    if "maks_reels_bicara" in h:
        c = sum(1 for it in plan.items if it.format == Format.reels_bicara)
        chk("maks_reels_bicara", c <= h["maks_reels_bicara"], f"{c}")
    if h.get("semua_dari_rekomendasi_kosong"):
        chk("tanpa_rujukan_rekomendasi", all(not it.dari_rekomendasi for it in plan.items))
    if h.get("wajib_daftar_footage"):
        chk("daftar_footage_ada", bool(plan.daftar_footage_dicari))
    if h.get("tanpa_daftar_footage"):
        chk("tanpa_daftar_footage_berlebih", not plan.daftar_footage_dicari)
    if h.get("tanpa_format_cadangan", True):
        chk("tanpa_format_cadangan", all(it.format_cadangan is None for it in plan.items))
    if h.get("wajib_kata_judul"):
        judul = _teks_judul(plan)
        hilang = [k for k in h["wajib_kata_judul"] if k.lower() not in judul]
        chk("wajib_kata_judul", not hilang, f"tidak ada: {hilang}" if hilang else "")
    if h.get("kata_sebelum"):
        ks = h["kata_sebelum"]
        kena = [(i, it.tanggal_tayang) for i, it in enumerate(plan.items)
                if ks["kata"].lower() in it.judul_kerja.lower() and it.tanggal_tayang >= str(ks["sebelum"])]
        chk("tayang_sebelum_momen", not kena, f"item terlambat (indeks, tanggal): {kena}" if kena else "")
    jenis = {c.jenis for c in plan.catatan_operator}
    if h.get("wajib_catatan_jenis"):
        hilang = [j for j in h["wajib_catatan_jenis"] if j not in jenis]
        chk("wajib_catatan_operator", not hilang, f"tidak ada catatan jenis: {hilang}" if hilang else "")
    if h.get("wajib_catatan_salah_satu"):
        chk("wajib_catatan_salah_satu", bool(jenis & set(h["wajib_catatan_salah_satu"])),
            f"harus salah satu dari {h['wajib_catatan_salah_satu']}, ada {sorted(jenis)}")
    if h.get("tanpa_tanggal_di_judul"):
        kena = [it.judul_kerja for it in plan.items
                if re.search(r"\d{1,2}\s?(jan|feb|mar|apr|mei|jun|jul|agu|sep|okt|nov|des)\w*", it.judul_kerja, re.I)]
        chk("tanpa_tanggal_di_judul", not kena, f"{kena}" if kena else "")
    if h.get("video_tanpa_kata"):
        kena = [(i, k) for i, it in enumerate(plan.items) if it.format in plan_mod.FORMAT_VIDEO
                for k in h["video_tanpa_kata"] if k.lower() in it.judul_kerja.lower()]
        chk("video_tanpa_kata", not kena, f"{kena}" if kena else "")
    if h.get("wajib_kata_alasan"):
        alasan = " ".join(it.alasan.lower() for it in plan.items) + " " + " ".join(c.teks.lower() for c in plan.catatan_operator)
        hilang = [k for k in h["wajib_kata_alasan"] if k.lower() not in alasan]
        chk("wajib_kata_alasan", not hilang, f"tidak ada: {hilang}" if hilang else "")
    if "pilar_maks" in h:
        for pilar, mx in h["pilar_maks"].items():
            got = sum(1 for it in plan.items if it.pilar.value == pilar)
            chk(f"pilar_maks_{pilar}", got <= mx, f"{got}/{mx}")
    if "maks_item_video" in h:
        v = sum(1 for it in plan.items if it.format in plan_mod.FORMAT_VIDEO)
        chk("maks_item_video", v <= h["maks_item_video"], f"{v} item video")
    if h.get("tanpa_video_pilar"):
        for pilar in h["tanpa_video_pilar"]:
            vid = [i for i, it in enumerate(plan.items) if it.pilar.value == pilar and it.format in plan_mod.FORMAT_VIDEO]
            diminta = {i for d in plan.daftar_footage_dicari for i in d.untuk_item}
            chk(f"video_{pilar}_hanya_bila_diminta", all(i in diminta for i in vid), f"item video {vid}, diminta {sorted(diminta)}")
    return _finish(res)


def _finish(res: dict) -> dict:
    cs = res["checks"]
    res["skor"] = round(100 * sum(c["lolos"] for c in cs) / len(cs), 1) if cs else 0.0
    return res


def run(agen: str, label: str, root: Path = ROOT, versi_prompt: str | None = None, hanya: list[str] | None = None, *,
        jalankan: Jalankan | None = None, lanjutkan: bool = False, log=lambda s: None, holdout: bool = False) -> dict:
    """`holdout` → kasus di evals/perencana/holdout/ (tidak dipakai menyetel prompt; label diberi awalan `holdout-`).
    `jalankan` diisi → agen dijalankan dulu (keluaran lama label itu untuk kasus terpilih dibuang).
    `lanjutkan` → kasus yang keluarannya sudah ada tidak dijalankan ulang (sesudah eval terhenti karena kuota habis)."""
    if agen != "perencana":
        raise EvalError(f"Eval untuk agen '{agen}' belum ada.")
    if holdout and not label.startswith("holdout-"):
        label = f"holdout-{label}"
    kdir = agent_dir(agen, root) / "keluaran" / label
    if jalankan is None and not kdir.is_dir():
        raise EvalError(f"{kdir} tidak ada: jalankan dengan --jalankan dulu.")
    cases = load_cases(agen, root, "holdout" if holdout else "kasus")
    if hanya:
        cases = [c for c in cases if any(c["_nama"].startswith(p) for p in hanya)]
        if not cases:
            raise EvalError(f"Tidak ada kasus yang cocok dengan {hanya}")
    kdir.mkdir(parents=True, exist_ok=True)
    versi, h = prompt_info(agen, root)                    # dicatat sebelum jalan: prompt bisa diedit selama eval

    results = []
    for c in cases:
        keluaran, galat, sandbox = kdir / f"{c['_nama']}.json", "", None
        if jalankan is not None and lanjutkan and keluaran.exists():
            log(f"  dilewati (sudah ada): {c['_nama']}")
        elif jalankan is not None:
            log(f"  menjalankan agen: {c['_nama']}")
            keluaran.unlink(missing_ok=True)
            sandbox = build_sandbox(c, agent_dir(agen, root) / "_sandbox" / (("holdout-" if holdout else "") + c["_nama"]), root)
            try:
                jalankan(susun_prompt(c, root), sandbox)
            except kuota.KuotaHabis as e:
                raise terhenti(agen, label, c["_nama"], len(results), len(cases), e, hanya) from None
            except EvalError as e:
                galat = str(e)
            else:
                tulisan = plan_mod.plan_path(c["minggu"], sandbox)
                if tulisan.exists():
                    shutil.copyfile(tulisan, keluaran)
        r = score_case(c, keluaran, root, sandbox=sandbox)
        if galat:
            r["checks"][0]["detail"] = galat[:400]
        results.append(r)
    rata = round(sum(r["skor"] for r in results) / len(results), 1)
    now = datetime.now()
    out = {"agen": agen, "label": label, "tanggal": f"{now:%Y-%m-%d %H:%M}", "versi_prompt": versi_prompt or versi,
           "hash_prompt": h, "skor_rata": rata, "hasil": results}
    hdir = agent_dir(agen, root) / "hasil"
    hdir.mkdir(exist_ok=True)
    (hdir / f"{now:%Y-%m-%d_%H%M}_{label}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    csvp = agent_dir(agen, root) / "skor.csv"
    new = not csvp.exists()
    with open(csvp, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["tanggal", "label", "versi_prompt", "hash_prompt", "skor_rata", "n_kasus", "kasus_gagal"])
        gagal = ";".join(r["kasus"] for r in results if r["skor"] < 100)
        w.writerow([out["tanggal"], label, out["versi_prompt"], h, rata, len(results), gagal])
    return out
