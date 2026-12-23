"""Seri Selingan: rubrik, sumber fakta, dan durasi penjelasan panjang."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from dalang import fakta, plan, revisi, rubrik
from dalang.agents import kreatif
from dalang.schemas import Pilar, maks_detik

ROOT = Path(__file__).resolve().parent.parent


def test_sembilan_rubrik_tiga_aktif():
    semua = rubrik.semua(ROOT)
    assert len(semua) == 9 and all(r.get("nama") and r.get("isi") and r.get("cara") for r in semua.values())
    assert rubrik.aktif(ROOT) == ["kenapa-sih", "ujang-gaptek", "tebakan-mang-galon"]
    assert [k for k, r in semua.items() if r.get("fakta") is False] == ["tebakan-mang-galon"]


def test_porsi_target_utuh():
    import yaml
    d = yaml.safe_load((ROOT / "config" / "pillars.yaml").read_text(encoding="utf-8"))
    assert set(d) == {p.value for p in Pilar} and sum(p["porsi_target"] for p in d.values()) == pytest.approx(1)


def _cek(*isi, wajib=True):
    return plan.cek_rubrik(SimpleNamespace(items=[SimpleNamespace(pilar=Pilar(p), rubrik=r) for p, r in isi]), ROOT, wajib=wajib)


def test_rencana_memakai_rubrik_aktif_sekali_seminggu():
    assert _cek(("selingan", "kenapa-sih"), ("selingan", "ujang-gaptek"), ("skit", None)) == []
    assert "wajib punya" in _cek(("selingan", None))[0] and _cek(("selingan", None), wajib=False) == []
    assert "tidak aktif" in _cek(("selingan", "badan-kita"))[0]
    assert "sekali seminggu" in _cek(("selingan", "kenapa-sih"), ("selingan", "kenapa-sih"))[0]
    assert "hanya untuk pilar" in _cek(("skit", "kenapa-sih"))[0]


def test_penanda_catatan_dan_konteks():
    c = "alasan" + rubrik.penanda("kenapa-sih") + " | revisi" + rubrik.penanda("ujang-gaptek")
    assert rubrik.dari_catatan(c) == "ujang-gaptek" and rubrik.dari_catatan("") is None
    m = kreatif.Masukan(id="T01-01", minggu="2027-W01", pilar="selingan", format="reels_broll", judul_kerja="x", rubrik="kenapa-sih")
    k = kreatif.bangun_konteks(m, ROOT)
    assert "Kenapa Sih?" in k and "Mitos Kosan" not in k and "Fakta TERVERIFIKASI" in k
    m.rubrik = None
    assert "Mitos Kosan" in kreatif.bangun_konteks(m, ROOT)


def test_angka_selingan_wajib_bersumber(tmp_path):
    assert fakta.cek_teks("Tidur 90 menit", tmp_path, pilar="selingan") and not fakta.cek_teks("Tidur 90 menit", tmp_path, pilar="skit")


def test_batas_durasi():
    assert [maks_detik(p) for p in ("skit", "lore", "fakta", "selingan")] == [90, 90, 180, 180]
    assert revisi.durasi_diminta("bikin 5 menit") == 180
