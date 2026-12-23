"""Eval kebaruan (tahap 4 anti-pengulangan): apakah naskah Cepot segar, layak dibagikan, dan dekat dengan penontonnya.

Juri (model berbeda dari penulis) menilai tiap naskah terhadap naskah-naskah sebelumnya, 3 kali, diambil nilai tengah.
Operator menilai sebagian secara buta; juri dipercaya per kriteria hanya bila dekat DAN searah dengan operator (ambang
ditetapkan sebelum ada hasil). Eval ini hanya mengukur: tidak menolak atau mengubah konten apa pun.
"""

from __future__ import annotations

import csv
import json
import random
import statistics
import time
from datetime import datetime
from pathlib import Path

import yaml

from dalang.evals import EvalError
from dalang.llm import KUOTA_HABIS, LLMError

ROOT = Path(__file__).resolve().parent.parent
KRITERIA = ("baru", "bagikan", "relatable")
MODEL_JURI = "groq/openai/gpt-oss-120b"
ULANG = 3
RIWAYAT = 10               # naskah sebelumnya yang diperlihatkan ke juri dan operator
RIWAYAT_MIN = 3            # di bawah ini "baru" tidak bermakna: naskah hanya jadi riwayat
JUMLAH_OPERATOR = 8
BATAS_SELISIH = 0.8
BATAS_KORELASI = 0.5


def folder(label: str, root: Path = ROOT) -> Path:
    if not label.replace("-", "").replace("_", "").isalnum():
        raise EvalError(f"label tidak sah: {label!r} (huruf, angka, - dan _)")
    return root / "evals" / "kebaruan" / label


def _baris(naskah: dict) -> list[str]:
    satu = lambda v: " ".join(str(v or "").split())         # teks layar dua baris tidak boleh memecah komentar di lembar operator
    baris = [satu(b.get("teks_layar")) for b in naskah.get("struktur") or []]
    bicara = satu(naskah.get("naskah_bicara"))
    return [b for b in baris if b] + ([f"Narasi: {bicara}"] if bicara else [])


def naskah_dinilai(root: Path = ROOT) -> list[dict]:
    """Naskah di papan urut produksi (minggu, ID) tanpa yang dibatalkan, tiap butir beserta riwayatnya."""
    with open(root / "data" / "board.csv", encoding="utf-8-sig", newline="") as f:
        papan = sorted(csv.DictReader(f), key=lambda r: (r["minggu"], r["id"]))
    hasil, riwayat = [], []
    for r in papan:
        p = root / "data" / "tasks" / r["id"] / "kreatif.json"
        if r["status"] == "Dibatalkan" or not p.exists():
            continue
        baris = _baris(json.loads(p.read_text(encoding="utf-8")))
        if not baris:
            continue
        if len(riwayat) >= RIWAYAT_MIN:
            hasil.append({"id": r["id"], "pilar": r["pilar"], "format": r["format"], "baris": baris, "riwayat": riwayat[-RIWAYAT:]})
        riwayat = riwayat + [f"{r['pilar']} | {' / '.join(baris[:3])[:160]}"]
    return hasil


def _pesan(x: dict) -> str:
    return ("## Naskah sebelumnya (terlama dulu)\n" + "\n".join(f"- {r}" for r in x["riwayat"])
            + f"\n\n## Naskah yang dinilai (pilar {x['pilar']}, {x['format']})\n" + "\n".join(x["baris"]))


def _juri_asli(root: Path):
    from dalang.llm import LLMClient

    sistem = (root / "prompts" / "juri_kebaruan.md").read_text(encoding="utf-8")
    c = LLMClient("juri", models=[MODEL_JURI], root=root, use_cache=False, temperature=0.3)
    return lambda pesan: c.complete_json([{"role": "system", "content": sistem}, {"role": "user", "content": pesan}])


def _nilai_sah(j: dict) -> dict | None:
    nilai = {k: j.get(k) for k in KRITERIA}
    return nilai if all(type(v) is int and 1 <= v <= 5 for v in nilai.values()) else None


def _sekali(juri, x: dict, tidur) -> dict:
    """Satu penilaian yang sah. Batas token per menit ditunggu; jawaban di luar skala diminta ulang."""
    galat = ""
    for _ in range(4):
        try:
            j = juri(_pesan(x))
        except LLMError as e:
            galat = str(e)[-200:]
            tidur(60 if KUOTA_HABIS.search(str(e)) else 5)
            continue
        nilai = _nilai_sah(j)
        if nilai:
            return {**nilai, "alasan": str(j.get("alasan") or "")[:200]}
        galat = f"jawaban di luar skala 1–5: {json.dumps(j, ensure_ascii=False)[:150]}"
    raise EvalError(f"{x['id']}: juri gagal ({galat}). Nilai yang sudah ada tersimpan; jalankan perintah yang sama untuk melanjutkan.")


def _lembar(d: Path, contoh: list[dict]) -> None:
    kosong = ", ".join(f"{k}: null" for k in KRITERIA)
    blok = [f"# Isi angka 1-5 menggantikan null, lalu: python main.py dalang eval kebaruan --label {d.name} --buka",
            "# baru = beda dari naskah sebelumnya; bagikan = mau dikirim ke teman; relatable = terasa dekat bagi anak kos.",
            "# 1 = sama sekali tidak, 3 = biasa, 5 = sangat. Jangan membuka nilai_juri.json sebelum selesai.", ""]
    for x in contoh:
        blok += [f"# ---------- {x['id']} ({x['pilar']}, {x['format']})", *[f"# {b}" for b in "\n".join(x["baris"]).splitlines()],
                 "#", "# sebelumnya:", *[f"#   - {r}" for r in x["riwayat"]], f"{x['id']}: {{{kosong}}}", ""]
    (d / "nilai_operator.yaml").write_text("\n".join(blok), encoding="utf-8")


def buat(label: str, root: Path = ROOT, *, juri=None, tidur=time.sleep, acak: random.Random | None = None, catat=lambda s: None) -> dict:
    """Siapkan lembar operator, lalu nilai semua naskah. Bisa dilanjutkan dengan label yang sama bila terputus."""
    d = folder(label, root)
    if (d / "ringkasan.json").exists():
        raise EvalError(f"{label} sudah selesai; pakai label lain.")
    semua = naskah_dinilai(root)
    if not semua:
        raise EvalError("Belum ada naskah yang bisa dinilai.")
    d.mkdir(parents=True, exist_ok=True)
    if not (d / "nilai_operator.yaml").exists():
        pilih = (acak or random.SystemRandom()).sample(semua, min(JUMLAH_OPERATOR, len(semua)))
        _lembar(d, sorted(pilih, key=lambda x: x["id"]))
    p = d / "nilai_juri.json"
    nilai = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    juri = juri or _juri_asli(root)
    for x in semua:
        ada = nilai.setdefault(x["id"], [])
        while len(ada) < ULANG:
            ada.append(_sekali(juri, x, tidur))
            p.write_text(json.dumps(nilai, ensure_ascii=False, indent=1), encoding="utf-8")
        catat(x["id"])
    per = {x["id"]: {k: statistics.median_low([n[k] for n in nilai[x["id"]]]) for k in KRITERIA} for x in semua}
    versi = (root / "prompts" / "juri_kebaruan.md").read_text(encoding="utf-8").split("versi:", 1)[-1].split()[0]
    ringkas = {"label": label, "model": MODEL_JURI, "versi_prompt": versi, "jumlah": len(per),
               "rata": {k: round(statistics.mean(v[k] for v in per.values()), 2) for k in KRITERIA}, "per_naskah": per}
    (d / "ringkasan.json").write_text(json.dumps(ringkas, ensure_ascii=False, indent=1), encoding="utf-8")
    skor = d.parent / "skor.csv"
    baru = not skor.exists()
    with open(skor, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if baru:
            w.writerow(["waktu", "label", "versi_prompt", "model", "jumlah", *KRITERIA])
        w.writerow([f"{datetime.now():%Y-%m-%d %H:%M}", label, versi, MODEL_JURI, len(per), *[ringkas["rata"][k] for k in KRITERIA]])
    return ringkas


def _peringkat(nilai: list[float]) -> list[float]:
    urut = sorted(nilai)
    return [urut.index(v) + (urut.count(v) - 1) / 2 for v in nilai]           # nilai kembar: peringkat rata-rata


def korelasi_urutan(a: list[float], b: list[float]) -> float | None:
    """Korelasi Spearman; None bila salah satu pihak memberi nilai yang sama semua (urutannya tidak ada)."""
    if len(set(a)) < 2 or len(set(b)) < 2:
        return None
    return round(statistics.correlation(_peringkat(a), _peringkat(b)), 2)


def buka(label: str, root: Path = ROOT) -> dict:
    d = folder(label, root)
    try:
        juri = json.loads((d / "ringkasan.json").read_text(encoding="utf-8"))["per_naskah"]
        op = yaml.safe_load((d / "nilai_operator.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, ValueError, KeyError, yaml.YAMLError) as e:
        raise EvalError(f"{label}: berkas eval tidak lengkap ({type(e).__name__}); selesaikan penilaian juri dulu.") from None
    if not op or any(tid not in juri or _nilai_sah(v or {}) is None for tid, v in op.items()):
        raise EvalError("nilai_operator.yaml belum diisi lengkap (angka bulat 1–5 untuk setiap kriteria).")
    kriteria = {}
    for k in KRITERIA:
        a, b = [op[t][k] for t in op], [juri[t][k] for t in op]
        selisih, kor = round(statistics.mean(abs(x - y) for x, y in zip(a, b)), 2), korelasi_urutan(a, b)
        kriteria[k] = {"operator": round(statistics.mean(a), 2), "juri": round(statistics.mean(b), 2), "selisih": selisih, "korelasi": kor,
                       "dipercaya": selisih <= BATAS_SELISIH and kor is not None and kor >= BATAS_KORELASI}
    hasil = {"label": label, "contoh": len(op), "ambang": {"selisih": BATAS_SELISIH, "korelasi": BATAS_KORELASI}, "kriteria": kriteria}
    (d / "hasil.json").write_text(json.dumps(hasil, ensure_ascii=False, indent=1), encoding="utf-8")
    return hasil
