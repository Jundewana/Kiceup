"""Eval kebaruan: naskah dinilai juri (model lain) terhadap naskah sebelumnya; juri dipercaya hanya bila cocok dengan operator."""

import csv
import json
import random

import pytest
import yaml

from dalang import evals_kebaruan as ev
from dalang.evals import EvalError
from dalang.llm import LLMError


def proyek(tmp_path, n=7, batal=()):
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / "juri_kebaruan.md").write_text("---\nversi: 1\n---\nnilai", encoding="utf-8")
    (tmp_path / "data").mkdir()
    baris = [["id", "minggu", "pilar", "format", "status"]]
    for i in range(1, n + 1):
        tid = f"T50-{i:02d}"
        baris.append([tid, "2026-W50", "skit", "reels_broll", "Dibatalkan" if i in batal else "Terjadwal"])
        d = tmp_path / "data" / "tasks" / tid
        d.mkdir(parents=True)
        (d / "kreatif.json").write_text(json.dumps({"hook": f"Hook {i}", "struktur": [
            {"teks_layar": f"Hook {i}"}, {"teks_layar": f"Isi nomor {i}"}], "naskah_bicara": None}), encoding="utf-8")
    with open(tmp_path / "data" / "board.csv", "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows(baris)
    return tmp_path


def juri_tetap(nilai):
    return lambda pesan: dict(zip(ev.KRITERIA, nilai), alasan="uji")


def test_batal_dilewati_dan_naskah_tanpa_riwayat_cukup_tidak_dinilai(tmp_path):
    semua = ev.naskah_dinilai(proyek(tmp_path, n=7, batal=(2, 5)))
    assert [x["id"] for x in semua] == ["T50-06", "T50-07"]            # 01, 03, 04 hanya menjadi riwayat
    assert [r.split(" | ")[-1] for r in semua[0]["riwayat"]] == ["Hook 1 / Isi nomor 1", "Hook 3 / Isi nomor 3", "Hook 4 / Isi nomor 4"]


def test_juri_dipanggil_tiga_kali_diambil_nilai_tengah_dan_melanjutkan_sesudah_gagal(tmp_path):
    root = proyek(tmp_path, n=5)
    jawaban = iter([(1, 3, 5), (4, 3, 5), (5, 3, 2)])
    panggil = []

    def juri(pesan):
        panggil.append(pesan)
        if len(panggil) > 3:
            raise LLMError("semua model gagal: 429 rate limit")
        return dict(zip(ev.KRITERIA, next(jawaban)))

    with pytest.raises(EvalError, match="jalankan perintah yang sama"):
        ev.buat("awal", root, juri=juri, tidur=lambda s: None, acak=random.Random(1))
    assert "Hook 4" in panggil[0] and "Hook 1" in panggil[0]           # naskah yang dinilai + riwayatnya
    d = root / "evals" / "kebaruan" / "awal"
    assert not (d / "ringkasan.json").exists()
    sebelum = (d / "nilai_operator.yaml").read_text(encoding="utf-8")
    ringkas = ev.buat("awal", root, juri=juri_tetap((2, 2, 2)), tidur=lambda s: None)
    assert ringkas["per_naskah"]["T50-04"] == {"baru": 4, "bagikan": 3, "relatable": 5}   # tidak dinilai ulang
    assert ringkas["per_naskah"]["T50-05"] == {"baru": 2, "bagikan": 2, "relatable": 2}
    assert ringkas["rata"] == {"baru": 3.0, "bagikan": 2.5, "relatable": 3.5}
    assert (d / "nilai_operator.yaml").read_text(encoding="utf-8") == sebelum             # isian operator tidak ditimpa
    assert (root / "evals" / "kebaruan" / "skor.csv").read_text(encoding="utf-8").count("awal") == 1


def test_jawaban_juri_di_luar_skala_ditolak(tmp_path):
    with pytest.raises(EvalError, match="T50-04"):
        ev.buat("rusak", proyek(tmp_path, n=4), juri=juri_tetap((9, 3, 3)), tidur=lambda s: None)


def test_lembar_operator_memuat_naskah_tanpa_nilai_juri(tmp_path):
    root = proyek(tmp_path, n=14)
    for p in (root / "data" / "tasks").glob("*/kreatif.json"):          # teks layar dua baris: lembar harus tetap YAML sah
        p.write_text(p.read_text(encoding="utf-8").replace("Isi nomor", "Baris\\natas. Isi nomor"), encoding="utf-8")
    ev.buat("awal", root, juri=juri_tetap((3, 3, 3)), tidur=lambda s: None, acak=random.Random(1))
    teks = (root / "evals" / "kebaruan" / "awal" / "nilai_operator.yaml").read_text(encoding="utf-8")
    isi = yaml.safe_load(teks)
    assert len(isi) == ev.JUMLAH_OPERATOR and all(v == {k: None for k in ev.KRITERIA} for v in isi.values())
    tid = next(iter(isi))
    assert f"# Baris atas. Isi nomor {int(tid[-2:])}" in teks and "alasan" not in teks


@pytest.mark.parametrize("operator, percaya", [([1, 2, 3, 4, 5], True), ([5, 4, 3, 2, 1], False), ([3, 3, 3, 3, 3], False)])
def test_juri_dipercaya_hanya_bila_dekat_dan_searah(tmp_path, operator, percaya):
    root = proyek(tmp_path, n=8)

    def juri(pesan):
        n = int(pesan.rsplit("Isi nomor ", 1)[1].split()[0]) - 3       # T50-04 → 1 … T50-08 → 5
        return {k: n for k in ev.KRITERIA}

    ev.buat("awal", root, juri=juri, tidur=lambda s: None, acak=random.Random(1))
    with pytest.raises(EvalError, match="belum diisi"):
        ev.buka("awal", root)
    p = root / "evals" / "kebaruan" / "awal" / "nilai_operator.yaml"
    p.write_text(yaml.safe_dump({f"T50-{i + 4:02d}": {k: v for k in ev.KRITERIA} for i, v in enumerate(operator)}), encoding="utf-8")
    h = ev.buka("awal", root)
    assert [h["kriteria"][k]["dipercaya"] for k in ev.KRITERIA] == [percaya] * 3
