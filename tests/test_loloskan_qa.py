"""Pengecualian admin: meloloskan konten yang ditolak QA (17 Des 2026)."""
from __future__ import annotations

import json

import pytest
from test_keputusan import minggu

from dalang import persetujuan
from dalang.schemas import Status

TID = "T49-01"


def siap(tmp_path, cek=None):
    b = minggu(tmp_path)
    for s in (Status.disetujui, Status.siap_diedit, Status.dianalisis, Status.dirender):
        b.set_status(TID, s)
    b.set_status(TID, Status.revisi_edit, note="QA render menolak", actor="qa")
    d = tmp_path / "data" / "tasks" / TID
    d.mkdir(parents=True, exist_ok=True)
    (d / "qa.json").write_text(json.dumps({"lolos": False, "tahap": "render", "masalah": ["klaim tak terverifikasi: Josjis"],
                                           "cek_otomatis": cek or []}), encoding="utf-8")
    k = tmp_path / "racik" / "output" / TID
    k.mkdir(parents=True, exist_ok=True)
    (k / "reel.mp4").write_bytes(b"x")
    return b


def test_penolakan_penilaian_bisa_diloloskan_lalu_menunggu_persetujuan(tmp_path):
    b = siap(tmp_path)
    t = persetujuan.loloskan_qa(b, TID, "Panggung", tmp_path)
    assert t.status == Status.siap_disetujui and "diloloskan admin" in t.catatan
    qa = json.loads((tmp_path / "data" / "tasks" / TID / "qa.json").read_text(encoding="utf-8"))
    assert qa["diloloskan_admin"] is True and any("Diloloskan admin" in c for c in qa["catatan"]) and qa["masalah"]


@pytest.mark.parametrize("nama", ["bahan_akhir", "lisensi_footage", "nomor_kontak", "render_fps"])
def test_kegagalan_teknis_atau_hukum_tidak_bisa_diloloskan(tmp_path, nama):
    b = siap(tmp_path, cek=[{"nama": nama, "lolos": False}])
    with pytest.raises(persetujuan.PutusanGagal, match="bukan soal penilaian"):
        persetujuan.loloskan_qa(b, TID, "Panggung", tmp_path)
    assert b.get(TID).status == Status.revisi_edit


def test_status_lain_atau_tanpa_hasil_ditolak(tmp_path):
    b = siap(tmp_path)
    (tmp_path / "racik" / "output" / TID / "reel.mp4").unlink()
    with pytest.raises(persetujuan.PutusanGagal, match="belum ada"):
        persetujuan.loloskan_qa(b, TID, "Panggung", tmp_path)
