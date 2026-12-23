"""Klip dari video panjang (racik/klip.py): validasi rencana, pengelompokan caption, filter reframe, perintah CLI terdaftar."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from racik import klip

ROOT = Path(__file__).resolve().parents[1]


def _rencana(tmp: Path, bidikan: list[dict], selesai: float = 10.0) -> Path:
    (tmp / "v.mp4").write_bytes(b"x")
    (tmp / "t.json").write_text(json.dumps([{"text": "halo", "start": 1.0, "end": 1.3}]), encoding="utf-8")
    f = tmp / "rencana.json"
    f.write_text(json.dumps({"sumber": "v.mp4", "transkrip": "t.json", "mulai": 0.0, "selesai": selesai, "bidikan": bidikan}), encoding="utf-8")
    return f


def test_baca_menerima_bidikan_menyambung(tmp_path):
    r = klip._baca(_rencana(tmp_path, [{"a": 0, "b": 4, "jenis": "one", "cx": 900}, {"a": 4, "b": 10, "jenis": "wide"}]))
    assert len(r["bidikan"]) == 2


@pytest.mark.parametrize("bidikan,pesan", [
    ([{"a": 0, "b": 4, "jenis": "one"}, {"a": 5, "b": 10, "jenis": "one"}], "menyambung"),     # celah
    ([{"a": 0, "b": 4, "jenis": "one"}], "selesai"),                                          # tidak sampai akhir
    ([{"a": 0, "b": 10, "jenis": "tiga"}], "jenis"),                                           # jenis tak dikenal
])
def test_baca_menolak_rencana_salah(tmp_path, bidikan, pesan):
    with pytest.raises(klip.KlipGagal, match=pesan):
        klip._baca(_rencana(tmp_path, bidikan))


def test_baca_menolak_kunci_bernama_lain(tmp_path):
    """Model pernah menulis `tipe` alih-alih `jenis`: harus galat yang jelas, bukan KeyError."""
    with pytest.raises(klip.KlipGagal, match="jenis"):
        klip._baca(_rencana(tmp_path, [{"a": 0, "b": 10, "tipe": "one", "cx": 900}]))


def test_filter_wide_dibatasi_lebarnya():
    sempit = klip._filter({"jenis": "wide", "lebar": 300})
    assert "crop=640:1080" in sempit                      # 600 pernah membuat FFmpeg gagal (latar kurang dari 1080 px)
    assert "force_original_aspect_ratio=increase" in sempit


def test_filter_two_dan_one_memotong_dalam_batas_sumber():
    assert "crop=608:1080:0:0" in klip._filter({"jenis": "one", "cx": 10})
    assert "crop=608:1080:1312:0" in klip._filter({"jenis": "one", "cx": 1900})
    assert klip._filter({"jenis": "two", "cx": [100, 1800]}).count("crop=810:720") == 2


def test_bahan_menulis_kata_berwaktu(tmp_path):
    f = klip.bahan(_rencana(tmp_path, [{"a": 0, "b": 10, "jenis": "one"}]))
    assert "halo" in f.read_text(encoding="utf-8")


def test_perintah_cli_terdaftar():
    from racik.cli import app

    nama = {c.name or c.callback.__name__ for c in app.registered_commands}
    assert {"momen", "reframe"} <= nama
