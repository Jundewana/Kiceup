"""Video footage + narasi: suara Edge TTS ditambahkan ke data.json hasil `racik prepare` tanpa merusak klip dan adegannya."""

import json

import pytest

from racik import animasi, paths, tts


def siapkan(tmp_path, monkeypatch, mode="footage"):
    monkeypatch.setattr(paths, "PUBLIC", tmp_path / "public")
    monkeypatch.setattr(paths, "WORK", tmp_path / "work")
    d = tmp_path / "public" / "T51-01"
    d.mkdir(parents=True)
    data = {"nama": "T51-01", "durasi": 20.0, "durasi_narasi": 0, "mode": mode, "alur": "montase", "klip": [{"nama": "a", "file": "T51-01/klip/a.mp4"}],
            "adegan": [{"id": "a_s01", "mulai": 0, "selesai": 5}], "kata": [], "frasa": [],
            "audio": {"narasi": None, "musik": None, "musik_db": -14.0, "sfx": None, "sfx_db": -10.0}}
    (d / "data.json").write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(tts, "sintesis", lambda teks, wav, suara, rate, log=print: {
        "kata": [{"start": 0.0, "end": 0.5, "text": "Halo"}], "frasa": [{"start": 0.0, "end": 2.0, "text": "Halo Bandung."}], "durasi": 12.0})
    return d


def test_narasi_ditambahkan_klip_dan_adegan_tetap(tmp_path, monkeypatch):
    d = siapkan(tmp_path, monkeypatch)
    animasi.tambah_narasi_footage(task_id="T51-01", narasi="Halo Bandung.", suara="id-ID-ArdiNeural", log=lambda *_: None)
    data = json.loads((d / "data.json").read_text(encoding="utf-8"))
    assert data["klip"] and data["adegan"] and data["mode"] == "footage"          # bahan footage tidak hilang
    assert data["alur"] == "narasi" and data["suara"] == "id-ID-ArdiNeural" and data["audio"]["narasi"] == "T51-01/narasi.wav"
    assert data["durasi_narasi"] == 12.0 and data["durasi"] == pytest.approx(12.0 + animasi.TAIL)
    assert data["audio"]["musik_db"] == -14.0 and data["frasa"][0]["text"] == "Halo Bandung."
    assert "Halo Bandung." in (tmp_path / "work" / "T51-01" / "naskah.txt").read_text(encoding="utf-8")


def test_bukan_video_footage_ditolak(tmp_path, monkeypatch):
    siapkan(tmp_path, monkeypatch, mode="animasi")
    with pytest.raises(ValueError, match="bukan video footage"):
        animasi.tambah_narasi_footage(task_id="T51-01", narasi="x", log=lambda *_: None)


def test_tanpa_data_prepare_ditolak(tmp_path, monkeypatch):
    siapkan(tmp_path, monkeypatch)
    (tmp_path / "public" / "T51-01" / "data.json").unlink()
    with pytest.raises(ValueError, match="belum ada"):
        animasi.tambah_narasi_footage(task_id="T51-01", narasi="x", log=lambda *_: None)
