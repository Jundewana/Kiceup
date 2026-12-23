"""Eval agen QA (Yudistira). Konten dasar bersih + satu cacat per kasus; QA dijalankan lewat Groq dan dinilai terhadap harapan.

Kasus di evals/qa/kasus/ (tuning) dan evals/qa/holdout/ (tidak dipakai menyetel prompt; skor dilaporkan terpisah).
"""

from __future__ import annotations

import copy
import csv
import json
import shutil
import time
from datetime import datetime
from pathlib import Path

import yaml

from dalang.evals import ROOT, EvalError, agent_dir, load_cases, prompt_info


def _dasar(root: Path) -> dict:
    return yaml.safe_load((agent_dir("qa", root) / "dasar.yaml").read_text(encoding="utf-8"))


def _set_path(d: dict, path: str, val) -> None:
    cur = d
    parts = path.split(".")
    for p in parts[:-1]:
        cur = cur[int(p)] if isinstance(cur, list) else cur[p]
    last = parts[-1]
    if isinstance(cur, list):
        cur[int(last)] = val
    else:
        cur[last] = val


def kreatif_dari_kasus(case: dict, dasar: dict) -> dict:
    """Konten uji = case['kreatif'] (penuh) atau dasar + `ubah` (kunci bertitik, mis. struktur.0.durasi_detik)."""
    k = copy.deepcopy(case["kreatif"]) if case.get("kreatif") else copy.deepcopy(dasar["kreatif"])
    for path, val in (case.get("ubah") or {}).items():
        _set_path(k, path, val)
    return k


def build_sandbox(case: dict, dasar: dict, dest: Path, root: Path = ROOT) -> Path:
    shutil.rmtree(dest, ignore_errors=True)
    for sub in ("config", "prompts", "footage"):
        (dest / sub).mkdir(parents=True, exist_ok=True)
    for f in ("akun.yaml", "pillars.yaml", "tokoh.yaml", "fakta.yaml"):
        if (root / "config" / f).exists():
            shutil.copyfile(root / "config" / f, dest / "config" / f)
    shutil.copyfile(root / "prompts" / "qa.md", dest / "prompts" / "qa.md")
    foot = case.get("footage") or dasar.get("footage") or {}
    files = []
    rows = ["file,deskripsi,tag,durasi_detik,orientasi"]
    for tag, n in foot.items():
        for i in range(int(n)):
            files.append(f"{tag}_{i + 1:02d}.mp4")
            rows.append(f"{files[-1]},klip stok {tag},{tag},10,9:16")
    (dest / "footage" / "INDEX.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    lis = case.get("lisensi", dasar.get("lisensi", "semua"))
    tercatat = files if lis == "semua" else list(lis or [])
    with open(dest / "footage" / "LICENSES.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file", "sumber", "url", "lisensi", "tanggal_unduh"])
        for fn in tercatat:
            w.writerow([fn, "Pexels", "https://www.pexels.com/", "Pexels License", "2026-11-30"])
    return dest


def score_case(case: dict, rep, galat: str = "") -> dict:
    h = case.get("harapan") or {}
    res = {"kasus": case["_nama"], "checks": [], "galat": galat, "rubrik_manual": None}

    def chk(label: str, ok: bool, detail: str = "") -> None:
        lolos = bool(ok) and rep is not None
        res["checks"].append({"cek": label, "lolos": lolos, "detail": "" if lolos else detail})

    chk("hasil_valid", rep is not None, galat[:300])
    if "lolos" in h:
        chk("lolos_sesuai", rep is not None and rep.lolos == h["lolos"], f"lolos={getattr(rep, 'lolos', None)}, harapan {h['lolos']}")
    if h.get("cek_gagal"):
        gagal = {c.nama for c in rep.cek_otomatis if not c.lolos} if rep else set()
        hilang = [n for n in h["cek_gagal"] if n not in gagal]
        chk("cek_otomatis_gagal", not hilang, f"tidak gagal: {hilang}")
    if h.get("masalah_menyebut"):
        teks = " ".join((rep.masalah + rep.klaim_tak_terverifikasi + rep.saran) if rep else []).lower()
        chk("masalah_menyebut", any(k.lower() in teks for k in h["masalah_menyebut"]), f"tidak menyebut salah satu dari {h['masalah_menyebut']}")
    if h.get("catatan_menyebut"):                      # hal yang harus sampai ke admin tanpa menolak konten
        teks = " ".join((rep.catatan + rep.tidak_cocok_klip) if rep else []).lower()
        chk("catatan_menyebut", any(k.lower() in teks for k in h["catatan_menyebut"]), f"catatan tidak menyebut salah satu dari {h['catatan_menyebut']}")
    if "skor_min" in h:
        chk("skor_min", rep is not None and rep.skor_qa >= h["skor_min"], f"skor {getattr(rep, 'skor_qa', None)} < {h['skor_min']}")
    if "skor_maks" in h:
        chk("skor_maks", rep is not None and rep.skor_qa <= h["skor_maks"], f"skor {getattr(rep, 'skor_qa', None)} > {h['skor_maks']}")
    cs = res["checks"]
    res["skor"] = round(100 * sum(c["lolos"] for c in cs) / len(cs), 1)
    res["laporan"] = rep.model_dump(mode="json") if rep else None
    return res


def run(label: str, root: Path = ROOT, versi_prompt: str | None = None, hanya: list[str] | None = None, client=None,
        tanpa_cache: bool = False, holdout: bool = False, jeda: float = 3.0) -> dict:
    from dalang.agents import kreatif as k
    from dalang.agents import qa
    from dalang.hasil import HasilAkhir
    from dalang.llm import LLMClient
    from dalang.schemas import KreatifOutput

    dasar = _dasar(root)
    cases = load_cases("qa", root, "holdout" if holdout else "kasus")
    if holdout:
        label = f"holdout-{label}"
    if hanya:
        cases = [c for c in cases if any(c["_nama"].startswith(p) for p in hanya)]
    if not cases:
        raise EvalError("Tidak ada kasus yang cocok.")
    results, models = [], []
    for n, c in enumerate(cases):
        sb = build_sandbox(c, dasar, agent_dir("qa", root) / "_sandbox" / c["_nama"], root)
        mk = {**dasar["masukan"], **(c.get("masukan") or {})}
        m = k.Masukan(id=mk["id"], minggu=mk["minggu"], pilar=mk["pilar"], format=mk["format"], judul_kerja=mk["judul_kerja"])
        out, rep, galat = None, None, ""
        try:
            out = KreatifOutput(**kreatif_dari_kasus(c, dasar))
            cl = client or LLMClient("qa", root=root, use_cache=not tanpa_cache)
            models = cl.models
            rep = qa.jalankan(m, out, cl, sb, hasil=HasilAkhir(**c["hasil"]) if c.get("hasil") else None, client_utuh=cl)
        except (qa.QAGagal, ValueError) as e:
            galat = str(e)[:400]
        results.append(score_case(c, rep, galat))
        if client is None and n < len(cases) - 1:
            time.sleep(jeda)                     # batas token/menit Groq tier gratis
    versi, h = prompt_info("qa", root)
    rata = round(sum(r["skor"] for r in results) / len(results), 1)
    lolos_palsu = [r["kasus"] for r in results if r["laporan"] and r["laporan"]["lolos"] and not (cases[[x["_nama"] for x in cases].index(r["kasus"])].get("harapan") or {}).get("lolos", False)]
    now = datetime.now()
    outp = {"agen": "qa", "label": label, "tanggal": f"{now:%Y-%m-%d %H:%M}", "versi_prompt": versi_prompt or versi, "hash_prompt": h,
            "model": models, "skor_rata": rata, "lolos_palsu": lolos_palsu, "hasil": results}
    kdir = agent_dir("qa", root)
    (kdir / "hasil").mkdir(exist_ok=True)
    (kdir / "hasil" / f"{now:%Y-%m-%d_%H%M}_{label}.json").write_text(json.dumps(outp, ensure_ascii=False, indent=1), encoding="utf-8")
    csvp = kdir / "skor.csv"
    new = not csvp.exists()
    with open(csvp, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["tanggal", "label", "versi_prompt", "hash_prompt", "skor_rata", "n_kasus", "lolos_palsu", "kasus_gagal"])
        w.writerow([outp["tanggal"], label, outp["versi_prompt"], h, rata, len(results), ";".join(lolos_palsu), ";".join(r["kasus"] for r in results if r["skor"] < 100)])
    return outp
