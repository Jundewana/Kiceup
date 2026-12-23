import pytest
from dalang import edit
from dalang.schemas import KreatifOutput
from racik import tts


def test_susun_frasa_per_kalimat():
    teks = "Liburan ke Bandung? Sewa motor mudah."
    kata = [{"start": i * 0.4, "end": i * 0.4 + 0.3, "text": w} for i, w in enumerate(["Liburan", "ke", "Bandung", "Sewa", "motor", "mudah"])]
    f = tts.susun_frasa(teks, kata)
    assert [x["text"] for x in f] == ["Liburan ke Bandung?", "Sewa motor mudah."]
    assert f[1]["start"] == kata[3]["start"] and f[1]["end"] == kata[-1]["end"]


def test_prosodi_hook_tanya_dan_cta():
    b = tts.pecah_bagian("Liburan ke Bandung?\nSewa motor mudah. Murah!\nHubungi kami sekarang.")
    tts.atur_prosodi(b)
    assert [x["teks"] for x in b] == ["Liburan ke Bandung?", "Sewa motor mudah.", "Murah!", "Hubungi kami sekarang."]
    assert b[0]["rate"] == "+8%" and b[0]["pitch"] == "+10Hz"          # hook + tanya
    assert b[0]["jeda"] == tts.JEDA_PARAGRAF                            # ganti baris
    assert b[2]["pitch"] == "+3Hz" and b[2]["jeda"] == tts.JEDA_PARAGRAF
    assert b[1]["jeda"] == tts.JEDA_KALIMAT and b[1]["rate"] == "+0%"
    assert b[3]["rate"] == "-6%" and b[3]["pitch"] == "-2Hz"           # CTA pelan dan tegas


def test_sintesis_menyambung_kalimat_dengan_jeda(tmp_path, monkeypatch):
    async def palsu(teks, suara, rate, pitch):
        import subprocess
        mp3 = tmp_path / "x.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=d=1", str(mp3)], check=True)
        n = len(teks.split())
        return mp3.read_bytes(), [{"start": 0.0, "end": 1.0, "text": w} for w in teks.split()[:n]]

    monkeypatch.setattr(tts, "_stream", palsu)
    n = tts.sintesis_edge("Liburan ke Bandung? Sewa motor mudah.", tmp_path / "n.wav")
    assert [f["text"] for f in n["frasa"]] == ["Liburan ke Bandung?", "Sewa motor mudah."]
    # kalimat kedua mulai sesudah kalimat pertama (~1 dtk) + jeda tanya, bukan menempel
    assert n["frasa"][1]["start"] >= n["frasa"][0]["end"] + tts.JEDA_TANYA - 0.05
    assert n["durasi"] > 2 + tts.JEDA_TANYA


def test_draf_narasi_dari_kreatif():
    from test_kreatif import baik

    out = KreatifOutput(**baik())
    d = edit.draf_narasi(out)
    assert d.startswith("Mang Galon bocor.") and "Ujang" in d


def _didengar(kata, jeda=0.5):
    return [{"start": i * jeda, "end": i * jeda + 0.4, "text": w} for i, w in enumerate(kata)]


def test_selaraskan_memakai_teks_naskah_dan_menginterpolasi():
    from racik import tts_gemini as g
    naskah = "Sewa motor Bandung murah Rp50.000 sekarang".split()
    didengar = _didengar(["sewa", "motor", "bandung,", "murah", "lima", "puluh", "ribu", "sekarang."])
    k = g.selaraskan(naskah, didengar)
    assert [x["text"] for x in k] == naskah                       # teks subtitle tetap naskah, bukan hasil dengar
    assert k[0]["start"] == 0.0 and k[-1]["end"] == didengar[-1]["end"]
    assert all(b["start"] >= a["end"] for a, b in zip(k, k[1:]))   # urut, tidak tumpang tindih


def test_gemini_menolak_bila_membacakan_arahan(tmp_path, monkeypatch):
    import pytest
    from racik import tts_gemini as g
    monkeypatch.setattr(g, "_panggil", lambda *a, **k: b"\x00\x00" * 24000)
    didengar = _didengar(("Ucapkan teks berikut dengan ramah dan bersemangat seperti anak muda Bandung " * 2).split() + ["Liburan", "ke", "Bandung"])
    with pytest.raises(tts.TTSGagal, match="arahan"):
        g.sintesis_gemini("Liburan ke Bandung", tmp_path / "n.wav", {}, kunci=["k"], transkripsi=lambda w: didengar)


def test_gemini_ganti_kunci_dan_model_saat_kuota_habis(monkeypatch):
    import httpx
    from racik import tts_gemini as g
    panggilan = []

    class R:
        def __init__(s, kode): s.status_code = kode
        def json(s): return {"candidates": [{"content": {"parts": [{"inlineData": {"data": "AAA="}}]}}]}

    def post(url, headers, json, timeout):
        panggilan.append((url.split("/models/")[1].split(":")[0], headers["x-goog-api-key"]))
        return R(200 if len(panggilan) == 3 else 429)

    monkeypatch.setattr(httpx, "post", post)
    out = g._panggil("Halo dunia ini", {"model": ["m1", "m2"]}, ["k1", "k2"])
    assert panggilan == [("m1", "k1"), ("m1", "k2"), ("m2", "k1")] and out == b"\x00\x00"


def test_tts_beralih_ke_edge_bila_gemini_gagal(tmp_path, monkeypatch):
    from racik import tts_gemini as g
    def gagal(*a, **k): raise tts.TTSGagal("Gemini TTS gagal: HTTP 429.")
    monkeypatch.setattr(g, "sintesis_gemini", gagal)
    monkeypatch.setattr(tts, "sintesis_edge", lambda teks, wav, **k: {"durasi": 1, "kata": [], "frasa": [], "suara": "edge"})
    pesan = []
    n = tts.sintesis("Liburan ke Bandung", tmp_path / "n.wav", mesin="gemini", log=pesan.append)
    assert n["suara"] == "edge" and "cadangan" in pesan[0]


def test_edge_diulang_bila_sambungan_putus(monkeypatch):
    import asyncio

    n = []

    async def sekali(*a, **k):
        n.append(1)
        if len(n) < 3:
            raise ConnectionError("putus")
        return b"mp3", []

    monkeypatch.setattr(tts, "_sekali", sekali)
    monkeypatch.setattr(tts, "JEDA_ULANG", (0, 0))
    assert asyncio.run(tts._stream("halo", "x", "+0%")) == (b"mp3", []) and len(n) == 3
    n.clear()
    monkeypatch.setattr(tts, "JEDA_ULANG", (0,))
    try:
        asyncio.run(tts._stream("halo", "x", "+0%"))
        raise AssertionError("harus gagal")
    except ConnectionError:
        assert len(n) == 2
