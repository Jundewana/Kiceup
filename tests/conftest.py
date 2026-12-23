"""Fixture bersama. Ingatan kuota Gemini TTS (model, kunci yang baru 429) hidup selama proses; tes tidak boleh saling mewarisinya."""
import pytest


@pytest.fixture(autouse=True)
def _tanpa_claude_sungguhan(monkeypatch):
    """Tes tidak boleh memakai kuota Claude: penilai keutuhan cerita jatuh ke klien tes, obrolan bebas bot dimatikan."""
    monkeypatch.setenv("QA_UTUH", "groq")
    monkeypatch.setenv("DALANG_NGOBROL", "0")


@pytest.fixture(autouse=True)
def _bersihkan_ingatan_kuota_tts():
    from racik import tts_gemini
    tts_gemini.HABIS.clear()
    yield
    tts_gemini.HABIS.clear()
