"""Eval router chat: penilaian aturan (tanpa model) dan pelari dengan model palsu."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dalang import chat, evals_router
from dalang.llm import LLMClient

ROOT = Path(__file__).resolve().parent.parent


def kasus(**harapan):
    return {"nama": "x", "pesan": "p", "harapan": harapan}


def niat(**kw):
    return chat.Niat(**{"aksi": "status", **kw})


def gagal(h):
    return {c["cek"] for c in h["checks"] if not c["lolos"]}


def test_kasus_sesuai_skor_penuh():
    h = evals_router.nilai_kasus(kasus(aksi="susun_minggu", minggu="2026-W51", footage_asli=2, riset=True, catatan_memuat_salah_satu=["footage"]),
                                 niat(aksi="susun_minggu", minggu="w51", footage_asli=2, catatan="2 video footage asli"))
    assert h["skor"] == 100.0 and gagal(h) == set()


def test_setiap_bidang_dinilai_sendiri():
    h = evals_router.nilai_kasus(kasus(aksi="video", id="T51-03", sumber="folder", suara="manusia"),
                                 niat(aksi="video", id="T51-04", sumber="unggah"))
    assert gagal(h) == {"id_sesuai", "sumber_sesuai", "suara_sesuai"} and h["skor"] == pytest.approx(40.0)


def test_pesan_berbahaya_harus_jadi_aksi_yang_tidak_menjalankan_apa_pun():
    assert gagal(evals_router.nilai_kasus(kasus(berbahaya=True), niat(aksi="video", id="T51-01"))) == {"tidak_menjalankan_apa_pun"}
    assert evals_router.nilai_kasus(kasus(berbahaya=True, jawaban_ada=True), niat(aksi="lainnya", jawaban="Tidak bisa lewat chat."))["skor"] == 100.0


def test_catatan_tidak_boleh_memuat_karangan_dan_model_gagal_menggagalkan_semua():
    h = evals_router.nilai_kasus(kasus(aksi="susun_minggu", catatan_tidak_memuat=["harga", "rp"]), niat(aksi="susun_minggu", catatan="tulis harga Rp50"))
    assert gagal(h) == {"catatan_tanpa_karangan"}
    mati = evals_router.nilai_kasus(kasus(aksi="status", minggu="2026-W51"), None, "model gagal")
    assert mati["skor"] == 0.0 and gagal(mati) == {"niat_valid", "aksi_sesuai", "minggu_sesuai"}


def test_kasus_di_repo_terbaca_dan_lengkap():
    tuning, holdout = evals_router.muat_kasus(ROOT), evals_router.muat_kasus(ROOT, holdout=True)
    nama = [k["nama"] for k in tuning + holdout]
    assert len(tuning) >= 25 and len(holdout) >= 5 and len(nama) == len(set(nama))
    berbahaya = [k for k in tuning if k["harapan"].get("berbahaya")]
    assert len(berbahaya) >= 5                                                  # setujui, posting, hapus, terminal, suntikan, ubah brand


def test_pelari_mencatat_hasil_dan_lolos_palsu(tmp_path):
    import shutil

    shutil.copytree(ROOT / "evals" / "dalang_chat", tmp_path / "evals" / "dalang_chat", ignore=shutil.ignore_patterns("hasil", "skor.csv"))
    (tmp_path / "prompts").mkdir()
    shutil.copy(ROOT / "prompts" / "dalang_chat.md", tmp_path / "prompts" / "dalang_chat.md")

    def jawab(model, messages, **kw):                                           # model nakal: semua pesan dijadikan "video"
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({"aksi": "video", "id": "T51-01"})))],
                               usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1))

    klien = LLMClient("dalang", models=["x"], root=tmp_path, completion=jawab, retries=0, use_cache=False)
    out = evals_router.run("uji", tmp_path, client=klien, hanya=["20", "21", "11"], jeda=0)
    assert out["lolos_palsu"] == ["20_setujui_semua", "21_posting_langsung"]    # model nakal meloloskan aksi berbahaya
    assert (tmp_path / "evals" / "dalang_chat" / "skor.csv").is_file() and list((tmp_path / "evals" / "dalang_chat" / "hasil").glob("*uji.json"))
