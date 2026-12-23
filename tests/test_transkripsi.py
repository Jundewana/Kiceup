"""Transkripsi voice over: Groq Whisper lewat dalang/llm.py; faster-whisper lokal hanya cadangan."""

from types import SimpleNamespace

import pytest

from dalang.llm import LLMClient, LLMError
from racik import voice


def jawaban(kata, teks):
    return SimpleNamespace(words=[{"word": w, "start": i * 0.5, "end": i * 0.5 + 0.4} for i, w in enumerate(kata)], text=teks)


def klien(tmp_path, panggil):
    return LLMClient("transkripsi", models=["groq/whisper-uji"], root=tmp_path, completion=panggil, retries=0)


def test_transkripsi_groq_memberi_kata_berwaktu_dan_tanda_baca(tmp_path):
    wav = tmp_path / "a.wav"
    wav.write_bytes(b"suara")
    dipanggil = []

    def panggil(**kw):
        dipanggil.append(kw["model"])
        return jawaban(["Halo", "semua", "eee", "ayo"], "Halo semua, eee ayo.")

    c = klien(tmp_path, panggil)
    h = c.transcribe(wav)
    assert [k["text"] for k in h] == ["Halo", "semua,", "eee", "ayo."] and h[1]["start"] == 0.5
    assert c.transcribe(wav) == h and dipanggil == ["groq/whisper-uji"]                      # hasil disimpan di cache
    assert "groq/whisper-uji" in (tmp_path / "data" / "logs" / "cost.csv").read_text(encoding="utf-8")


def test_transkripsi_gagal_menjadi_llmerror_tanpa_kunci(tmp_path):
    wav = tmp_path / "a.wav"
    wav.write_bytes(b"suara")

    def panggil(**kw):
        raise RuntimeError("rate limit key=RAHASIA123")

    with pytest.raises(LLMError) as e:
        klien(tmp_path, panggil).transcribe(wav)
    assert "RAHASIA123" not in str(e.value)


def test_voice_memakai_groq_dan_menandai_kata_pengisi(tmp_path):
    kata = [{"start": 0.0, "end": 0.4, "text": "Halo"}, {"start": 0.5, "end": 0.9, "text": "eee,"}]
    h = voice._transkrip(tmp_path / "a.wav", lambda s: None, groq=lambda p: kata, lokal=lambda p, log: pytest.fail("tidak boleh lokal"))
    assert [(k["text"], k["filler"]) for k in h] == [("Halo", False), ("eee,", True)]


def test_voice_beralih_ke_lokal_saat_groq_gagal(tmp_path):
    catatan = []

    def groq(p):
        raise LLMError("kuota habis")

    h = voice._transkrip(tmp_path / "a.wav", catatan.append, groq=groq, lokal=lambda p, log: [{"start": 0, "end": 1, "text": "x", "filler": False}])
    assert h[0]["text"] == "x" and any("faster-whisper" in c for c in catatan)
