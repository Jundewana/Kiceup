import json
import random

import pytest
import yaml

from dalang import evals_suara as sv
from dalang.evals import EvalError


def _naskah(tmp_path):
    for tid, pilar in (("T01-01", "skit"), ("T01-02", "fakta"), ("T01-03", "skit")):
        d = tmp_path / "data" / "tasks" / tid
        d.mkdir(parents=True)
        (d / "narasi.txt").write_text(" ".join(["kata"] * 25), encoding="utf-8")
    (tmp_path / "data" / "board.csv").write_text("id,pilar\nT01-01,skit\nT01-02,fakta\nT01-03,skit\n", encoding="utf-8")


def _palsu(gagal_gemini=()):
    def buat(m):
        def f(teks, wav):
            if m == "gemini" and wav.name.split("_")[1] in gagal_gemini:
                raise RuntimeError("kuota")
            wav.write_bytes(m.encode())
        return f
    return {m: buat(m) for m in sv.MESIN}


def _salin(sumber, keluar):
    keluar.write_bytes(sumber.read_bytes())


def test_pilih_naskah_lintas_pilar_dulu(tmp_path):
    _naskah(tmp_path)
    assert [t for t, _ in sv.pilih_naskah(2, tmp_path)] == ["T01-02", "T01-03"]    # terbaru dulu, satu per pilar


def test_buat_mengacak_menyembunyikan_dan_buka_menghitung(tmp_path):
    _naskah(tmp_path)
    d = sv.buat("uji", 3, tmp_path, sintesis=_palsu(), acak=random.Random(1), seragamkan=_salin)
    kunci = json.loads((d / "kunci.json").read_text(encoding="utf-8"))
    assert set(kunci) == {"01", "02", "03"}
    for b, k in kunci.items():
        assert {k["A"], k["B"]} == set(sv.MESIN)
        assert (d / f"{b}_A.wav").read_bytes() == k["A"].encode()      # berkas A benar-benar mesin yang tercatat
    with pytest.raises(EvalError, match="belum lengkap"):
        sv.buka("uji", tmp_path)
    lembar = yaml.safe_load((d / "nilai_operator.yaml").read_text(encoding="utf-8"))
    for b, k in kunci.items():                                         # gemini selalu 5, edge selalu 3
        lembar[b] = {h: {c: (5 if k[h] == "gemini" else 3) for c in sv.KRITERIA} for h in "AB"}
        lembar[b]["pilih"] = "A" if k["A"] == "gemini" else "B"
    (d / "nilai_operator.yaml").write_text(yaml.safe_dump(lembar), encoding="utf-8")
    h = sv.buka("uji", tmp_path)
    assert h["rata"]["gemini"]["semua"] == 5.0 and h["rata"]["edge"]["semua"] == 3.0
    assert h["menang"] == {"edge": 0, "gemini": 3, "seri": 0}


def test_butir_dilewati_bila_gemini_gagal_tanpa_diganti_edge(tmp_path):
    _naskah(tmp_path)
    d = sv.buat("uji2", 3, tmp_path, sintesis=_palsu(gagal_gemini=("02",)), acak=random.Random(1), seragamkan=_salin)
    assert set(json.loads((d / "kunci.json").read_text(encoding="utf-8"))) == {"01", "03"}
    assert "02" in json.loads((d / "dilewati.json").read_text(encoding="utf-8"))
    assert not list(d.glob("02_*")) and not list(d.glob("_02_*"))


def test_label_ganda_ditolak(tmp_path):
    _naskah(tmp_path)
    sv.buat("uji3", 1, tmp_path, sintesis=_palsu(), seragamkan=_salin)
    with pytest.raises(EvalError, match="sudah ada"):
        sv.buat("uji3", 1, tmp_path, sintesis=_palsu(), seragamkan=_salin)


def test_sandbox_kreatif_memuat_kanon_dan_fakta(tmp_path):
    from dalang.evals_kreatif import build_sandbox

    d = build_sandbox({"masukan": {"pilar": "skit"}}, tmp_path / "a")
    assert all((d / "config" / n).is_file() for n in ("akun.yaml", "tokoh.yaml", "fakta.yaml", "pillars.yaml"))
