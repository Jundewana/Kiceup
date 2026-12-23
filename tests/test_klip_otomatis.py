"""`dalang klip`: izin Nakula, penjaga kode, pemetaan waktu setelah jeda dibuang, dan bagian deterministik racik/klip.py."""
from __future__ import annotations

from pathlib import Path

import pytest

from dalang import klip as alur
from racik import klip

ROOT = Path(__file__).resolve().parents[1]


def kata(*waktu):
    return [{"start": a, "end": b, "text": f"k{i}"} for i, (a, b) in enumerate(waktu)]


def test_izin_hanya_rencana_dan_video_tanpa_terminal():
    cmd = alur.perintah_klip("claude", "KLIP-01", None, "claude-opus-5-5")
    assert cmd[cmd.index("--model") + 1] == "claude-opus-5-5"
    assert cmd[cmd.index("--tools") + 1] == "Read,Glob,Grep,Edit,Write"
    assert [c for c in cmd if c.startswith("Edit(")] == [
        "Edit(./racik/work/KLIP-01/rencana.json)", "Edit(./racik/remotion/src/klip/KLIP-01/Video.tsx)"]
    assert "Read(./.env)" in cmd and not any("Bash" in c for c in cmd)


def test_nama_tugas_tidak_bisa_keluar_folder(tmp_path):
    with pytest.raises(alur.KlipGagal, match="nama tugas"):
        alur.jalankan(tmp_path / "v.mp4", "../X", root=tmp_path)


@pytest.mark.parametrize("kode,pesan", [
    ("import fs from 'node:fs';\nexport const Video = 1", "impor tidak diizinkan"),
    ("export const Video = () => fetch('x')", "fetch"),
    ("export const Video = 'https://contoh.test/a.png'", "https://"),
    ("const x = 1", "export const Video"),
])
def test_periksa_kode_menolak(kode, pesan):
    assert any(pesan in g for g in alur.periksa_kode(kode))


def test_periksa_kode_menerima_impor_wajar():
    kode = ("import React from 'react';\nimport {\n  interpolate,\n} from 'remotion';\nimport {VideoDasar} from '../komponen';\n"
            "import {DATA} from './data';\nimport {WARNA} from '../../kit';\nexport const Video = () => null;")
    assert alur.periksa_kode(kode) == []


def test_pecah_jeda_membuang_diam_panjang():
    hasil = klip.pecah_jeda([{"a": 0, "b": 10, "jenis": "one", "cx": 1}], kata((0.2, 1.0), (5.0, 6.0)))
    assert [(p["a"], p["b"]) for p in hasil] == [(0, 1.15), (4.85, 10)]
    assert all(p["cx"] == 1 for p in hasil)


def test_pecah_jeda_bisa_dimatikan_dan_membiarkan_jeda_pendek():
    b = [{"a": 0, "b": 3, "jenis": "one"}]
    assert klip.pecah_jeda(b, kata((0, 1), (1.4, 2))) == b
    assert klip.pecah_jeda(b, kata((0, 0.5), (2.5, 3)), maks=0) == b


def test_data_klip_memetakan_waktu_ke_hasil():
    potongan = [{"a": 10, "b": 12, "mulai": 0.0}, {"a": 15, "b": 18, "mulai": 2.0}]
    d = alur.data_klip("KLIP-01", potongan, kata((10.5, 11), (13, 14), (16, 16.5)))
    assert [(k["teks"], k["t0"]) for k in d["kata"]] == [("k0", 0.5), ("k2", 3.0)]       # kata di jeda hilang
    assert d["durasi"] == 5.0 and d["potongan"] == [2.0]


def test_reframe_menerima_resolusi_apa_pun():
    f = klip._filter({"jenis": "one", "cx": 960})
    assert f.startswith("[0:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,crop=608:1080")
    assert klip._filter({"jenis": "one", "cx": 960}, tegak=True).startswith("[0:v]scale=1080:1920")


def test_momen_mendeteksi_bahasa_dan_memotong_video_panjang(tmp_path, monkeypatch):
    from racik import voice

    bahasa = []

    def transkrip(wav, log, bahasa_=None, **kw):
        bahasa.append(kw.get("bahasa"))
        return [{"start": 1.0, "end": 2.0, "text": "hello."}]

    monkeypatch.setattr(voice, "_transkrip", transkrip)
    monkeypatch.setattr(klip, "_durasi", lambda v: 500.0)
    monkeypatch.setattr(klip, "_jalan", lambda *a, **k: None)
    h = klip.momen(tmp_path / "v.mp4", tmp_path / "kerja", log=lambda *_: None)
    assert bahasa == ["", ""]                                                   # dua potongan 6 menit, deteksi otomatis
    assert [k["start"] for k in h["kata"]] == [1.0, 361.0]
    assert "361.0-362.0  hello." in (tmp_path / "kerja" / "kata_penuh.txt").read_text(encoding="utf-8")


def test_prompt_klip_lengkap():
    teks = (ROOT / "prompts" / "buat_klip.md").read_text(encoding="utf-8")
    assert "===PERIKSA===" in teks
    for kunci in ('"jenis"', "`bidikan`", "Subtitel", "Motion penjelas"):
        assert kunci in teks
