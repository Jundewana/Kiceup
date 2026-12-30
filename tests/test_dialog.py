import subprocess
from pathlib import Path

import numpy as np
import pytest
import yaml

from dalang import dialog as naskah
from dalang import edit, hasil, naskah_suara
from dalang.schemas import KreatifOutput
from racik import dialog, paths, tts, tts_gemini, voice

ROOT = Path(__file__).resolve().parent.parent
SKIT = "Euis (panik): Pak Dudung di depan!\nUjang: Tenang, saya yakin.\n\nMang Galon: Hidup mah isi ulang."
CFG = yaml.safe_load((ROOT / "config" / "suara.yaml").read_text(encoding="utf-8"))


def nada(path: Path, detik: float = 1.0) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=220:d={detik}", "-ar", "48000", "-ac", "1", str(path)], check=True)


@pytest.fixture
def mesin(tmp_path, monkeypatch):
    """Gemini, Groq, dan Edge palsu. Catatan panggilan: [("gemini", suara, arahan, teks) | ("edge", suara, teks)]."""
    catatan, gagal = [], set()
    nada(tmp_path / "nada.wav")
    pcm = (tmp_path / "nada.wav").read_bytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp_path / "nada.wav"), str(tmp_path / "nada.mp3")], check=True)

    def panggil(teks, cfg, kunci):
        catatan.append(("gemini", cfg["suara"], cfg["arahan"], teks))
        if cfg["suara"] in gagal:
            raise tts.TTSGagal("kuota habis")
        return pcm

    async def edge(teks, suara, rate, pitch):
        catatan.append(("edge", suara, teks))
        n = len(teks.split())
        return (tmp_path / "nada.mp3").read_bytes(), [{"start": i / n, "end": (i + 0.9) / n, "text": w} for i, w in enumerate(teks.split())]

    monkeypatch.setattr(tts_gemini, "_panggil", panggil)
    monkeypatch.setattr(tts, "_stream", edge)
    monkeypatch.setattr(voice, "_groq", lambda f: [{"start": 0.0, "end": 0.5, "text": "apa"}, {"start": 0.5, "end": 1.0, "text": "saja"}])
    monkeypatch.setattr(dialog, "CACHE", tmp_path / "cache")
    monkeypatch.setattr("dalang.llm.kunci_gemini", lambda: ["k"])
    monkeypatch.delenv("DALANG_TTS", raising=False)
    return catatan, gagal


# ------------------------------------------------------------ naskah
def test_pecah_nama_gaya_dan_jeda():
    b = naskah.pecah(SKIT)
    assert [(x.tokoh, x.gaya, x.jeda) for x in b] == [("euis", "panik", False), ("ujang", "", False), ("galon", "", True)]
    assert naskah.ucapan(SKIT) == "Pak Dudung di depan! Tenang, saya yakin. Hidup mah isi ulang."
    assert naskah.rapikan(SKIT) == SKIT


def test_beberapa_ucapan_dalam_satu_baris_dipisah():
    satu = 'Ujang: "Tenang, saya yakin." Pak Dudung: "Tanggal berapa ini?" euis cape: Cape, ih.'
    assert naskah.rapikan(satu) == "Ujang: Tenang, saya yakin.\nPak Dudung: Tanggal berapa ini?\nEuis: Cape, ih."


@pytest.mark.parametrize("teks", ["Jam 07:30 galon bocor. Ingat: jangan panik.", "Yang bilang begitu Ujang: dia salah.", "Halo semua.\nApa kabar?", ""])
def test_narasi_biasa_tidak_dianggap_dialog(teks):
    assert not naskah.ada_dialog(teks) and naskah.rapikan(teks) == " ".join(teks.split())


def test_masalah_tokoh_belum_aktif_dan_salah_ketik():
    assert naskah.masalah(SKIT) == []
    assert "Hansip Merem" in naskah.masalah("Ujang: Halo.\nHansip Merem: Saya mantau.")[0] or "Hansip" in naskah.masalah("Ujang: Halo.\nHansip Merem: Saya mantau.")[0]
    assert "Ujang" in naskah.masalah("Euis: Halo.\nUjamg: Tenang.")[0]


def test_draf_dari_cepot_menjadi_baris_dialog():
    from test_kreatif import baik

    d = baik()
    d["struktur"][1]["teks_layar"] = 'Ujang: "Tenang, saya yakin."'
    baris = edit.draf_narasi(KreatifOutput(**d)).split("\n")
    assert "Ujang: Tenang, saya yakin." in baris


def test_draf_dialog_tanpa_judul_layar_dan_pembukanya_utuh():
    from test_kreatif import baik

    d = baik()
    d["struktur"][0]["teks_layar"] = 'Ujang: "Di gang ini, semua bilang sakedap.\nNggak ada yang sebentar."'
    d["struktur"][1]["teks_layar"] = 'EUIS CAPE\nUjang: "Orangnya paling santai."'
    d["struktur"][-1]["teks_layar"] = 'Ujang: "Follow dulu."'
    assert d["struktur"][-1]["peran"] == "cta"
    teks = edit.draf_narasi(KreatifOutput(**d))
    baris = teks.split("\n")
    assert baris[0] == "Ujang: Di gang ini, semua bilang sakedap. Nggak ada yang sebentar."
    assert baris[1] == "Ujang: Orangnya paling santai." and "EUIS CAPE" not in teks
    assert baris[-1] == "Ujang: Follow dulu."                       # penutup tokoh menggantikan CTA narator
    assert naskah.masalah(teks) == []


def test_periksa_tidak_menghitung_nama_dan_memperingatkan_salah_ketik():
    assert naskah_suara.periksa("Ujang: satu dua tiga empat")["detik"] == 2
    assert any("Ujamg" in p for p in naskah_suara.periksa("Euis: Halo.\nUjamg: Tenang.")["peringatan"])


# ------------------------------------------------------------ resep
def test_semua_tokoh_aktif_punya_suara_dan_batas_nada():
    aktif = [t["id"] for t in yaml.safe_load((ROOT / "config" / "tokoh.yaml").read_text(encoding="utf-8"))["tokoh"] if t["status"] == "aktif"]
    assert set(aktif) == set(CFG["tokoh"])
    assert {k: v["suara"] for k, v in CFG["tokoh"].items()} == {"ujang": "Puck", "euis": "Leda", "galon": "Algenib", "dudung": "Iapetus"}
    for t in CFG["tokoh"].values():
        for r in [t, *(t.get("gaya") or {}).values()]:
            assert abs(r.get("semitone", 0)) <= dialog.MAKS_SEMITONE
        for k in t.get("khas", []):
            f = ROOT / k["rekaman"]
            assert f.is_file() and f.with_suffix(".json").is_file()
            assert k.get("gaya", "") in ("", *(t.get("gaya") or {}))


def test_resep_gaya_khas_dan_gaya_bebas():
    r = lambda t: dialog.resep(naskah.pecah(t)[0], CFG, "x")
    assert r("Euis: Cape, ih!")["rekaman"].endswith("euis-cape.flac") and r("Euis: Cape, ih!")["lisan"].startswith("Haaah")
    assert r("Euis (panik): Air galonnya habis!")["semitone"] == -2 and r("Euis: Kamu sih.")["semitone"] == 0
    assert "berbisik" in r("Ujang (berbisik): Diam.")["arahan"] and r("Ujang (berbisik): Tenang, saya yakin.")["rekaman"] is None


# ------------------------------------------------------------ suara
def test_dialog_lewat_tts_sintesis(tmp_path, mesin):
    catatan, _ = mesin
    n = tts.sintesis("Ujang: Halo.\nEuis (panik): Lari dong!\n\nMang Galon: Santai saja.\nTamat.", tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    assert {(c[1], c[3]) for c in catatan} == {("Puck", "Halo."), ("Leda", "Lari dong!"), ("Algenib", "Santai saja."), ("Kore", "Tamat.")}
    assert [u["tokoh"] for u in n["ucapan"]] == ["ujang", "euis", "galon", ""]
    assert " ".join(k["text"] for k in n["kata"]) == "Halo. Lari dong! Santai saja. Tamat."
    for a, b in zip(n["ucapan"], n["ucapan"][1:]):
        assert a["end"] < b["start"]
    assert n["ucapan"][2]["start"] - n["ucapan"][1]["end"] >= dialog.JEDA_BARIS_KOSONG - 0.05 and n["ucapan"][2]["blup"] > n["ucapan"][2]["end"]
    assert all(u["start"] <= k["start"] <= k["end"] <= u["end"] + 0.01 for u in n["ucapan"] for k in n["kata"] if u["start"] <= k["start"] < u["end"])
    assert abs(tts._durasi(tmp_path / "n.wav") - n["durasi"]) < 0.02


def test_baris_yang_sama_tidak_direkam_ulang(tmp_path, mesin):
    catatan, _ = mesin
    for t in ("Ujang: Halo.\nEuis: Apa.", "Ujang: Halo.\nEuis: Apa lagi."):
        tts.sintesis(t, tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    assert sorted(c[3] for c in catatan) == ["Apa lagi.", "Apa.", "Halo."]


def test_kalimat_khas_memakai_rekaman_pilihan(tmp_path, mesin):
    catatan, _ = mesin
    n = tts.sintesis(SKIT + "\nPak Dudung: Tanggal berapa ini?\nEuis: Cape, ih.", tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    assert catatan == [] and n["frasa"][-1]["text"] == "Cape, ih." and n["frasa"][-2]["text"] == "Tanggal berapa ini?"
    assert n["kata"][-2]["start"] - n["ucapan"][-1]["start"] > 0.8       # "Cape," muncul sesudah helaan napas


def test_gemini_gagal_semua_baris_tokoh_itu_pindah_ke_edge(tmp_path, mesin):
    catatan, gagal = mesin
    gagal.add("Puck")
    n = tts.sintesis("Ujang: Tenang, saya yakin.\nEuis: Apa.\nUjang: Halo.", tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    assert [c[2] for c in catatan if c[0] == "edge"] == ["Tenang, saya yakin.", "Halo."]
    assert "Ujang=id-ID-ArdiNeural" in n["suara"] and "Euis=Leda" in n["suara"]


def test_transkripsi_mati_tetap_bersuara_tetapi_tidak_disimpan(tmp_path, mesin, monkeypatch):
    def mati(_):
        raise RuntimeError("groq mati")

    monkeypatch.setattr(voice, "_groq", mati)
    n = tts.sintesis("Ujang: Halo semua orang.", tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    assert len(n["kata"]) == 3 and "Puck" in n["suara"] and not (tmp_path / "cache").exists()


def _telinga(monkeypatch, *terdengar):
    """Groq palsu: tiap rekaman terdengar sebagai teks berikutnya; yang terakhir diulang."""
    sisa = list(terdengar)

    def dengar(_):
        teks = sisa.pop(0) if len(sisa) > 1 else sisa[0]
        return [{"start": i * 0.3, "end": i * 0.3 + 0.25, "text": w} for i, w in enumerate(teks.split())]

    monkeypatch.setattr(voice, "_groq", dengar)


def test_jang_yang_terdengar_jan_direkam_ulang(tmp_path, mesin, monkeypatch):
    catatan, _ = mesin
    _telinga(monkeypatch, "Itu rambut, Jan", "Itu rambut, Jang")
    for _ in range(2):
        tts.sintesis("Euis: Itu rambut, Jang.", tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    assert len(catatan) == 2                                    # satu ulangan, lalu hasil yang benar dipakai dari simpanan


def test_ulangan_lafal_dibatasi_dan_tidak_mengganti_suara(tmp_path, mesin, monkeypatch):
    catatan, _ = mesin
    _telinga(monkeypatch, "Itu rambut, Jan")
    for _ in range(2):
        n = tts.sintesis("Euis: Itu rambut, Jang.", tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    assert len(catatan) == 1 + dialog.ULANG_LAFAL and "Euis=Leda" in n["suara"]


def test_kuota_habis_saat_mengulang_lafal_memakai_rekaman_yang_ada(tmp_path, mesin, monkeypatch):
    _, gagal = mesin
    _telinga(monkeypatch, "Itu rambut, Jan")
    asli = voice._groq
    monkeypatch.setattr(voice, "_groq", lambda f: (gagal.add("Leda"), asli(f))[1])
    n = tts.sintesis("Euis: Itu rambut, Jang.", tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    assert "Euis=Leda" in n["suara"]


def _rekaman_bernada(monkeypatch, tmp_path, catatan, *hz):
    """Gemini palsu yang nadanya berurutan; yang terakhir diulang."""
    sisa = list(hz)

    def panggil(teks, cfg, kunci):
        f = sisa.pop(0) if len(sisa) > 1 else sisa[0]
        catatan.append((f, cfg["arahan"]))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f={f}:d=1", "-ar", "48000", "-ac", "1", str(tmp_path / "x.wav")], check=True)
        return (tmp_path / "x.wav").read_bytes()

    monkeypatch.setattr(tts_gemini, "_panggil", panggil)


def test_nada_yang_melenceng_direkam_ulang(tmp_path, mesin, monkeypatch):
    catatan = []
    _rekaman_bernada(monkeypatch, tmp_path, catatan, 110, 190)
    for _ in range(2):
        tts.sintesis("Ujang: Halo semua.", tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    assert [f for f, _ in catatan] == [110, 190]                # yang kedua cocok, lalu dipakai dari simpanan
    assert catatan[0][1] == catatan[1][1]                       # arahannya tetap: arahan nada mengubah perannya


def test_nada_tetap_melenceng_dipilih_yang_terdekat(tmp_path, mesin, monkeypatch):
    catatan = []
    _rekaman_bernada(monkeypatch, tmp_path, catatan, 100, 125, 90)
    for _ in range(2):
        tts.sintesis("Ujang: Halo semua.", tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    assert len(catatan) == 1 + dialog.ULANG_LAFAL
    assert dialog._nada(dialog._baca(next((tmp_path / "cache").glob("*.wav")))) == pytest.approx(125, rel=0.02)


def _satu_tarikan(tmp_path, monkeypatch, catatan, jeda):
    """Gemini palsu: dua baris bernada 200 dan 210 Hz yang dipisah `jeda` detik hening."""
    t = np.arange(48000) / 48000
    y = np.concatenate([np.sin(2 * np.pi * 200 * t) * 0.5, np.zeros(int(48000 * jeda)), np.sin(2 * np.pi * 210 * t) * 0.5])
    dialog._tulis(tmp_path / "dua.wav", y)
    monkeypatch.setattr(tts_gemini, "_panggil", lambda teks, cfg, kunci: (catatan.append((teks, cfg["arahan"])), (tmp_path / "dua.wav").read_bytes())[1])
    monkeypatch.setattr(voice, "_groq", lambda f: [{"start": 0.0, "end": 0.5, "text": "Halo"}, {"start": 0.5, "end": 1.0, "text": "semua"},
                                                   {"start": 1 + jeda, "end": 2 + jeda, "text": "Pulang."}])


def test_semua_baris_satu_tokoh_direkam_sekali(tmp_path, mesin, monkeypatch):
    catatan = []
    _satu_tarikan(tmp_path, monkeypatch, catatan, 1.2)
    for _ in range(2):
        n = tts.sintesis("Ujang: Halo semua.\nEuis: Cape, ih.\nUjang: Pulang.", tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    assert [c[0] for c in catatan] == ["Halo semua.\n\nPulang."] and "SAME character" in catatan[0][1] and "ONE line" not in catatan[0][1]
    a, _, b = n["ucapan"]
    assert a["end"] - a["start"] == pytest.approx(0.8, abs=0.12) and b["end"] - b["start"] == pytest.approx(0.8, abs=0.12)
    y = dialog._baca(tmp_path / "n.wav")
    potong = lambda u: dialog._nada(y[int(u["start"] * dialog.SR):int(u["end"] * dialog.SR)])
    assert potong(b) / potong(a) == pytest.approx(1.05, abs=0.02)


def test_tarikan_tanpa_jeda_tidak_dipaksa_dibelah():
    y = np.sin(2 * np.pi * 200 * np.arange(48000 * 2) / 48000) * 0.5
    kata = [{"start": 0.0, "end": 1.0, "text": "halo"}, {"start": 1.0, "end": 2.0, "text": "pulang"}]
    assert dialog._belah(y, kata, ["Halo.", "Pulang."]) is None and dialog._belah(y, kata[:1], ["Halo.", "Pulang."]) is None


def test_gaya_tidak_ditahan_nadanya(tmp_path, mesin, monkeypatch):
    catatan = []
    _rekaman_bernada(monkeypatch, tmp_path, catatan, 400)
    tts.sintesis("Euis (panik): Air galonnya habis!", tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    assert len(catatan) == 1


@pytest.mark.parametrize("naskah, terdengar, hilang", [("Itu rambut, Jang.", "itu rambut jan", ["jang"]), ("Jangan, Jang!", "Jangan Jang", []),
                                                       ("Uang makan Bang Jan", "uang makan bang jan", []), ("Yang mana?", "yang mana", [])])
def test_sengau_hilang(naskah, terdengar, hilang):
    assert dialog._sengau_hilang(naskah, [{"text": w} for w in terdengar.split()]) == hilang


def test_tokoh_belum_aktif_ditolak(tmp_path, mesin):
    with pytest.raises(tts.TTSGagal, match="belum aktif"):
        tts.sintesis("Ujang: Halo.\nBi Kasbon: Cuma info.", tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)


def test_nada_dan_tempo_diterapkan():
    t = np.arange(48000 * 2) / 48000
    y, kata, lama = dialog._olah(np.sin(2 * np.pi * 220 * t) * 0.5, [{"start": 1.0, "end": 1.5, "text": "a"}], {"semitone": 2, "tempo": 1.25}, False)
    assert lama == pytest.approx(1.6, abs=0.05) and kata[0]["start"] == pytest.approx(0.8, abs=0.05)
    tengah = y[24000:48000]
    assert np.argmax(np.abs(np.fft.rfft(tengah))) * 2 == pytest.approx(220 * 2 ** (2 / 12), abs=4)


def test_hening_panjang_di_tengah_ucapan_dipotong():
    t = np.arange(48000) / 48000
    nada_ = np.sin(2 * np.pi * 220 * t) * 0.5
    y = np.concatenate([nada_, np.zeros(48000 * 2), nada_])
    kata = [{"start": 0.0, "end": 1.0, "text": "a"}, {"start": 3.0, "end": 4.0, "text": "b"}]
    _, k, lama = dialog._olah(y, kata, {"tempo": 1.0}, False)
    assert lama == pytest.approx(2.4, abs=0.1) and k[1]["start"] == pytest.approx(1.4, abs=0.05)
    _, k, lama = dialog._olah(y, kata, {"tempo": 1.0, "rekaman": "x"}, False)     # rekaman pilihan operator tidak disentuh
    assert lama == pytest.approx(4.0, abs=0.1) and k[1]["start"] == pytest.approx(3.0, abs=0.05)


# ------------------------------------------------------------ data.json, QA, rekaman manusia
def test_rekaman_manusia_tetap_tahu_siapa_bicara(tmp_path, monkeypatch):
    from racik import animasi

    monkeypatch.setattr(paths, "TASKS", tmp_path)
    kata = [{"start": i * 0.5, "end": i * 0.5 + 0.4, "text": w} for i, w in enumerate("halo euis apa sih ujang".split())]
    monkeypatch.setattr(voice, "dari_rekaman", lambda *a, **k: {"durasi": 3.0, "kata": kata, "frasa": [], "suara": "manusia", "teks": "x"})
    n = animasi._dari_rekaman("T99-01", tmp_path / "r.wav", tmp_path / "n.wav", "Ujang: Halo, Euis.\nEuis: Apa sih, Ujang?", print)
    assert [(u["tokoh"], u["start"]) for u in n["ucapan"]] == [("ujang", 0.0), ("euis", 1.0)]
    assert (tmp_path / "T99-01" / "narasi.txt").read_text(encoding="utf-8") == "Ujang: Halo, Euis.\nEuis: Apa sih, Ujang?\n"


def test_qa_melihat_siapa_yang_bicara(tmp_path):
    import json

    (tmp_path / "racik/output/T99-01").mkdir(parents=True)
    (tmp_path / "racik/output/T99-01/reel.mp4").write_bytes(b"x")
    d = tmp_path / "racik/remotion/public/T99-01"
    d.mkdir(parents=True)
    (d / "data.json").write_text(json.dumps({"alur": "animasi", "frasa": [{"text": "Halo."}], "ucapan": [
        {"tokoh": "ujang", "nama": "Ujang", "text": "Halo."}, {"tokoh": "", "nama": "", "text": "Tamat."}]}), encoding="utf-8")
    assert hasil.kumpulkan("T99-01", tmp_path)[0].narasi == "Ujang: Halo.\nTamat."


def test_mulut_tokoh_membaca_ucapan_dengan_id_kanon():
    kit = ROOT / "racik/remotion/src/kit/sakedap"
    for t in yaml.safe_load((ROOT / "config" / "tokoh.yaml").read_text(encoding="utf-8"))["tokoh"]:
        if t["status"] == "aktif":
            assert f"useMulut(t, '{t['id']}', bicara)" in (kit / f"{t['komponen']}.tsx").read_text(encoding="utf-8")


def test_jeda_lagu_dibaca_dan_tidak_diucapkan(tmp_path, mesin):
    teks = "Ujang: Halo.\n(jeda 3)\nEuis: Apa."
    assert [b.diam for b in naskah.pecah(teks)] == [0.0, 3.0]
    assert naskah.rapikan(teks) == teks and naskah.ucapan(teks) == "Halo. Apa."
    n = tts.sintesis(teks, tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    a, b = n["ucapan"]
    assert 2.9 < b["start"] - a["end"] < 3.2


def test_batas_per_menit_gemini_ditunggu_bukan_ganti_suara(tmp_path, mesin, monkeypatch):
    asli, sekali, tunggu = tts_gemini._panggil, [], []

    def panggil(teks, cfg, kunci):
        if teks == "Apa." and not sekali:
            sekali.append(1)
            raise tts.TTSGagal("Gemini TTS gagal: gemini kunci#1: HTTP 429")
        return asli(teks, cfg, kunci)

    monkeypatch.setattr(tts_gemini, "_panggil", panggil)
    monkeypatch.setattr(dialog.time, "sleep", tunggu.append)
    n = tts.sintesis("Euis: Halo.\nEuis: Apa.", tmp_path / "n.wav", mesin="gemini", log=lambda *_: None)
    assert tunggu == [dialog.TUNGGU_KUOTA] and n["suara"] == "dialog: Euis=Leda"
