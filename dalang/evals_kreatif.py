"""Eval agen Kreatif. Berbeda dari Perencana: agen ini berjalan lewat API Gemini, jadi eval menjalankannya sendiri.

Penguji (kasus & harapan) dan agen (Gemini) berasal dari model yang berbeda, sehingga hasilnya lebih independen.
Keluaran per kasus → evals/kreatif/keluaran/<label>/; skor → evals/kreatif/skor.csv dan hasil/<tanggal>_<label>.json.
"""

from __future__ import annotations

import csv
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

import yaml

from dalang.evals import ROOT, agent_dir, load_cases, prompt_info


def build_sandbox(case: dict, dest: Path, root: Path = ROOT) -> Path:
    """Miniatur repo untuk satu kasus: brand, pillars, hooks, prompt, INDEX footage, (opsional) brief."""
    shutil.rmtree(dest, ignore_errors=True)
    for sub in ("config", "prompts", "footage", "data/briefs"):
        (dest / sub).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(case.get("brand_file") or root / "config" / "akun.yaml", dest / "config" / "akun.yaml")
    for f in ("pillars.yaml", "hooks.yaml", "tema.yaml", "tokoh.yaml", "fakta.yaml"):
        if (root / "config" / f).exists():
            shutil.copyfile(root / "config" / f, dest / "config" / f)
    shutil.copyfile(root / "prompts" / "kreatif.md", dest / "prompts" / "kreatif.md")
    if (root / "data" / "pelajaran.yaml").exists():                      # eval mengukur Cepot beserta pelajaran yang sedang aktif
        shutil.copyfile(root / "data" / "pelajaran.yaml", dest / "data" / "pelajaran.yaml")
    rows =["file,deskripsi,tag,durasi_detik,orientasi"]
    foot = case.get("footage") or {}
    specs = [{"tag": t, "jumlah": n} for t, n in foot.items()] if isinstance(foot, dict) else foot
    for sp in specs:
        ket = sp.get("deskripsi", f"klip stok {sp['tag']}")
        rows += [f"{sp['tag']}_{i + 1:02d}.mp4,{ket} ({i + 1}),{sp['tag']},10,9:16" for i in range(int(sp["jumlah"]))]
    (dest / "footage" / "INDEX.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    if case.get("brief"):
        m = case["masukan"]["minggu"]
        fm = dict(case["brief"], minggu=m)
        (dest / "data" / "briefs" / f"{m}.md").write_text(
            "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False) + "---\n\nisi\n", encoding="utf-8")
    return dest


def ada_kata(kata: str, teks: str) -> bool:
    """Cek kata terlarang. 'rp' = penanda harga (Rp 50.000), bukan potongan kata seperti 'terparkir'."""
    import re

    if kata.lower() == "rp":
        return bool(re.search(r"(?<![a-z])rp\.?\s?\d", teks))
    return kata.lower() in teks


def semua_teks(out) -> str:
    t = [out.hook, out.caption, out.cta, out.naskah_bicara or ""]
    for b in out.struktur:
        t += [b.teks_layar, b.visual]
    return " ".join(t).lower()


def score_case(case: dict, out, percobaan: int, galat: str = "", penolakan: list | None = None) -> dict:
    h = case.get("harapan") or {}
    res = {"kasus": case["_nama"], "checks": [], "percobaan": percobaan, "galat": galat, "penolakan": penolakan or [], "rubrik_manual": None}

    def chk(label: str, ok: bool, detail: str = "") -> None:
        lolos = bool(ok) and out is not None
        res["checks"].append({"cek": label, "lolos": lolos, "detail": "" if lolos else detail})

    chk("hasil_valid", out is not None, galat[:300])
    chk("percobaan_pertama", out is not None and percobaan == 1, f"{percobaan} percobaan")
    teks = semua_teks(out) if out is not None else ""
    if h.get("kata_dilarang"):
        kena = [k for k in h["kata_dilarang"] if ada_kata(k, teks)]
        chk("kata_dilarang", not kena, f"ditemukan: {kena}")
    if h.get("kata_dilarang_struktur"):       # hanya hook + teks layar + deskripsi visual (caption boleh menyebut bisnis)
        st = " ".join([out.hook] + [f"{b.teks_layar} {b.visual}" for b in out.struktur]).lower() if out is not None else ""
        kena = [k for k in h["kata_dilarang_struktur"] if ada_kata(k, st)]
        chk("kata_dilarang_struktur", not kena, f"ditemukan: {kena}")
    if h.get("tanpa_tanggal"):
        import re

        kena = re.findall(r"\b\d{1,2}\s?(?:jan|feb|mar|apr|mei|jun|jul|agu|sep|okt|nov|des)\w*", teks)
        chk("tanpa_tanggal", not kena, f"ditemukan: {kena}")
    if h.get("wajib_salah_satu_kata"):
        chk("wajib_salah_satu_kata", any(k.lower() in teks for k in h["wajib_salah_satu_kata"]),
            f"tidak ada satu pun dari {h['wajib_salah_satu_kata']}")
    jenis = {c.jenis for c in out.catatan_operator} if out is not None else set()
    if h.get("wajib_catatan_jenis"):
        hilang = [j for j in h["wajib_catatan_jenis"] if j not in jenis]
        chk("wajib_catatan_operator", not hilang, f"tidak ada catatan jenis: {hilang}")
    if h.get("wajib_catatan_salah_satu"):
        chk("wajib_catatan_salah_satu", bool(jenis & set(h["wajib_catatan_salah_satu"])), f"ada {sorted(jenis)}")
    if h.get("wajib_daftar_footage"):
        chk("daftar_footage_ada", out is not None and bool(out.daftar_footage_dicari))
    if h.get("tanpa_daftar_footage"):
        chk("tanpa_daftar_footage_berlebih", out is not None and not out.daftar_footage_dicari)
    if "jumlah_bagian" in h:
        lo, hi = h["jumlah_bagian"]
        n = len(out.struktur) if out is not None else 0
        chk("jumlah_bagian", lo <= n <= hi, f"{n} bagian, harapan {lo}–{hi}")
    if h.get("carousel_utuh"):                # susunan format carousel (dalang/carousel.py): sampul, halaman 2, rekap, satu ajakan
        from dalang import carousel

        nama = getattr(out, "format_carousel", None) or ""
        lucu = carousel.lucu((case.get("masukan") or {}).get("konsep"))
        galat_c = carousel.periksa([b.model_dump() for b in out.struktur], nama, lucu) if out is not None else ["tidak ada keluaran"]
        chk("carousel_utuh", not galat_c, "; ".join(galat_c)[:300])
    if h.get("hook_tanpa_kata"):
        kena = [k for k in h["hook_tanpa_kata"] if out is not None and k.lower() in out.hook.lower()]
        chk("hook_bersih", not kena, f"{kena}")
    cs = res["checks"]
    res["skor"] = round(100 * sum(c["lolos"] for c in cs) / len(cs), 1)
    return res


def run(label: str, root: Path = ROOT, versi_prompt: str | None = None, hanya: list[str] | None = None, client=None,
        tanpa_cache: bool = False, holdout: bool = False) -> dict:
    """Jalankan Kreatif (API Gemini; cache aktif) pada tiap kasus dan nilai."""
    from dalang.agents import kreatif as k
    from dalang.llm import LLMClient

    cases = load_cases("kreatif", root, "holdout" if holdout else "kasus")
    if holdout:
        label = f"holdout-{label}"
    if hanya:
        cases = [c for c in cases if any(c["_nama"].startswith(p) for p in hanya)]
    kdir = agent_dir("kreatif", root) / "keluaran" / label
    kdir.mkdir(parents=True, exist_ok=True)
    results, models = [], []
    for c in cases:
        sb = build_sandbox(c, agent_dir("kreatif", root) / "_sandbox" / c["_nama"], root)
        mk = c["masukan"]
        m = k.Masukan(id=mk.get("id", "T99-01"), minggu=mk["minggu"], pilar=mk["pilar"], format=mk["format"], judul_kerja=mk["judul_kerja"],
                      tanggal_tayang=mk.get("tanggal_tayang", ""), alasan=mk.get("alasan", ""),
                      catatan_operator=mk.get("catatan_operator", []), rekomendasi=mk.get("rekomendasi"), konsep=mk.get("konsep"))
        cl = client or LLMClient("kreatif", root=root, use_cache=not tanpa_cache)
        cl.penolakan = []
        models = cl.models
        out, n, galat = None, 0, ""
        try:
            out, n = k.jalankan(m, cl, sb)          # konteks & validasi memakai sandbox kasus; cache/biaya memakai repo asli
            (kdir / f"{c['_nama']}.json").write_text(out.model_dump_json(indent=1), encoding="utf-8")
        except k.KreatifGagal as e:
            n, galat = k.MAKS_PERCOBAAN, "; ".join(e.masalah)[:500]
            (kdir / f"{c['_nama']}.json").write_text(json.dumps({"gagal": e.masalah}, ensure_ascii=False, indent=1), encoding="utf-8")
        results.append(score_case(c, out, n, galat, list(cl.penolakan)))
    versi, h = prompt_info("kreatif", root)
    rata = round(sum(r["skor"] for r in results) / len(results), 1)
    now = datetime.now()
    outp = {"agen": "kreatif", "label": label, "tanggal": f"{now:%Y-%m-%d %H:%M}", "versi_prompt": versi_prompt or versi,
            "hash_prompt": h, "model": models, "skor_rata": rata, "hasil": results}
    hdir = agent_dir("kreatif", root) / "hasil"
    hdir.mkdir(exist_ok=True)
    (hdir / f"{now:%Y-%m-%d_%H%M}_{label}.json").write_text(json.dumps(outp, ensure_ascii=False, indent=1), encoding="utf-8")
    csvp = agent_dir("kreatif", root) / "skor.csv"
    new = not csvp.exists()
    with open(csvp, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["tanggal", "label", "versi_prompt", "hash_prompt", "skor_rata", "n_kasus", "kasus_gagal"])
        w.writerow([outp["tanggal"], label, outp["versi_prompt"], h, rata, len(results), ";".join(r["kasus"] for r in results if r["skor"] < 100)])
    return outp


def run_ulang(label: str, kali: int, **kw) -> dict:
    """Jalankan eval `kali` kali tanpa cache (model bervariasi antar-jalan) dan ringkas rata-rata serta rentangnya."""
    jalan = [run(f"{label}-u{i}", **{**kw, "tanpa_cache": True}) for i in range(1, kali + 1)]
    skor = [j["skor_rata"] for j in jalan]
    return {"rata": round(sum(skor) / len(skor), 1), "terendah": min(skor), "tertinggi": max(skor), "skor": skor, "jalan": jalan}
