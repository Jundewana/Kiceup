"""Suara luring Kokoro: cadangan terakhir, dan pilihan lewat DALANG_TTS=kokoro. Model aslinya tidak dijalankan di tes."""
import numpy as np
import pytest

from racik import tts, tts_kokoro


@pytest.fixture
def palsu(monkeypatch):
    dipakai = []

    def ucapkan(teks, suara="ef_dora", kecepatan=1.1):
        dipakai.append(suara)
        n = int(tts.SR * 0.4 * len(teks.split()))
        return np.sin(np.arange(n) * 0.05) * 0.4

    monkeypatch.setattr(tts_kokoro, "ucapkan", ucapkan)
    monkeypatch.setattr(tts_kokoro, "siap", lambda: True)
    monkeypatch.delenv("DALANG_TTS", raising=False)
    return dipakai


def putus(*_, **__):
    raise tts.TTSGagal("Internet putus.")


def test_dialog_luring_memakai_suara_tiap_tokoh(palsu, tmp_path):
    n = tts.sintesis("Ujang: Semua aman terkendali.\nPak Dudung: Uang kosnya mana?", tmp_path / "n.wav", mesin="kokoro", log=lambda *_: None)
    assert palsu == ["em_alex", "im_nicola"] and [u["nama"] for u in n["ucapan"]] == ["Ujang", "Pak Dudung"]
    assert [k["text"] for k in n["kata"]][-1] == "mana?" and all(a["start"] <= b["start"] for a, b in zip(n["kata"], n["kata"][1:]))


def test_dipakai_saat_gemini_dan_edge_gagal(palsu, tmp_path, monkeypatch):
    monkeypatch.setattr(tts, "sintesis_edge", putus)
    n = tts.sintesis("Galon kos tidak pernah habis.", tmp_path / "n.wav", mesin="edge", log=lambda *_: None)
    assert palsu == ["ef_dora"] and n["durasi"] > 1


def test_tanpa_model_galatnya_tetap_disampaikan(palsu, tmp_path, monkeypatch):
    monkeypatch.setattr(tts_kokoro, "siap", lambda: False)
    monkeypatch.setattr(tts, "sintesis_edge", putus)
    with pytest.raises(tts.TTSGagal, match="Internet putus"):
        tts.sintesis("Galon kos tidak pernah habis.", tmp_path / "n.wav", mesin="edge", log=lambda *_: None)
