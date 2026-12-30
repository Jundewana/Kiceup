"""Pembaruan tren harian: yang basi keluar, yang baru masuk, sound disegarkan; brief mingguan tidak disentuh. Claude tiruan."""

import json
from copy import deepcopy
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from test_tren import HARI, IDE, KARTU, root, tulis  # noqa: F401  (root = fixture)

from dalang import antrean, audio_tren, brief, kuota, tren, tren_harian
from dalang.panggung import server

UBAH = {"nama": "Gerbong Ungu", "status": "puncak", "perkiraan_basi": "2026-12-31", "risiko": "aman", "alasan": "Masih ramai dibahas.", "sumber": ""}
AUDIO = {"judul": "Lagu Baru — Orang", "platform": "tiktok", "sumber": "https://a.id/lagu", "tanggal_sumber": "2026-12-27", "mood": "santai",
         "suasana": "jalan santai", "asal": "indonesia"}


def jawab(ubah=None, **isi) -> str:
    return "Ini hasilnya:\n```json\n" + json.dumps({"ubah": [{**UBAH, **(ubah or {})}], **isi}) + "\n```"


def baru(nama="Payung Lipat"):
    ide = {**IDE, "kalimat": f"Ujang mirip {nama.lower()}, gampang basah"}
    return {**deepcopy(KARTU), "nama": nama, "ide": [ide] * 3}


def test_tren_yang_dinilai_basi_ditandai_bukan_dibuang(root):  # noqa: F811
    p = tulis(root)
    asli = p.read_bytes()
    assert [k.nama for k in tren.siap(root, HARI)] == ["Gerbong Ungu"]
    j, galat = tren_harian.periksa(jawab({"status": "basi"}, kartu_baru=[baru()], audio=[AUDIO]), HARI, root)
    assert galat == []
    tren_harian.simpan(j, HARI, root)
    siap = tren.siap(root, HARI)
    assert [k.nama for k in siap] == ["Payung Lipat", "Gerbong Ungu"] and p.read_bytes() == asli       # yang diduga lewat paling belakang
    assert tren.diduga_basi(siap[1], HARI) and siap[1].ide and siap[1].dugaan_alasan == "Masih ramai dibahas." and "dahulukan" in tren.ringkas(siap[1])
    assert [k.nama for k in tren.siap(root, date(2027, 1, 1))] == []                                    # tanggal semula tetap berlaku tanpa kuota
    assert audio_tren.terbaru(root, HARI)[0]["judul"] == "Lagu Baru — Orang"


def test_alasan_kepanjangan_dipotong_bukan_ditolak(root):  # noqa: F811
    tulis(root)
    j, galat = tren_harian.periksa(jawab({"alasan": "masih ramai " * 40}), HARI, root)
    assert galat == [] and len(j.ubah[0].alasan) <= 300 and j.ubah[0].alasan.endswith("…")


def test_dugaan_dicabut_bila_besok_dinilai_masih_ramai(root):  # noqa: F811
    tulis(root)
    besok = HARI + timedelta(days=1)
    tren_harian.simpan(tren_harian.periksa(jawab({"perkiraan_basi": "2026-12-28"}), HARI, root)[0], HARI, root)
    k = tren.terbaru(root, HARI)[0]
    assert (str(k.dugaan_basi), str(k.perkiraan_basi)) == ("2026-12-28", "2026-12-31") and not tren.diduga_basi(k, HARI) and tren.diduga_basi(k, besok)
    tren_harian.simpan(tren_harian.periksa(jawab({"perkiraan_basi": "2027-01-04", "sumber": "https://a.id/ramai"}), besok, root)[0], besok, root)
    k = tren.terbaru(root, besok)[0]
    assert k.dugaan_basi is None and str(k.perkiraan_basi) == "2027-01-04"


def test_riwayat_menghitung_tren_baru_yang_layak(root):  # noqa: F811
    tulis(root)
    tren_harian.simpan(tren_harian.periksa(jawab(kartu_baru=[baru(), {**baru("Topi"), "ide": [], "alasan_lewati": "tidak nyambung"}]), HARI, root)[0], HARI, root)
    d = tren_harian.simpan(tren_harian.periksa(jawab(), HARI, root)[0], HARI, root)
    assert d["riwayat"] == [{"tanggal": "2026-12-28", "baru": 0}]                            # hari yang sama diganti, bukan dobel
    assert tren_harian._riwayat({"diperbarui": "2026-12-28", "kartu": []}) == d["riwayat"]    # berkas dari sebelum riwayat ada


def test_riset_ulang_tidak_menghilangkan_tren_yang_masih_hidup(root):  # noqa: F811
    """28 Des 2026: menyusun ulang W53 menimpa brief, dan tiga tren yang masih hidup ikut hilang."""
    p = tulis(root)
    minggu = p.stem
    lama, mati = (tren.KartuTren.model_validate(baru(n)) for n in ("Payung Lipat", "Sudah Lewat"))
    tren_harian.catat_kartu([lama, mati.model_copy(update={"perkiraan_basi": HARI - timedelta(days=1)})], HARI, root)
    assert tren.harian(root)["riwayat"] == []                                    # salinan brief bukan temuan harian
    rujukan = [r.rujukan for r in brief.parse(p, root)[0].rekomendasi]
    assert tren_harian.bawa_kartu(minggu, root) == ["Payung Lipat"]
    b, _ = brief.parse(p, root)
    assert [k.nama for k in b.kartu_tren] == ["Gerbong Ungu", "Payung Lipat"] and [r.rujukan for r in b.rekomendasi] == rujukan
    assert tren_harian.bawa_kartu(minggu, root) == []                            # tidak dobel
    assert {x["kartu"]["nama"] for x in tren.harian(root)["kartu"]} >= {"Gerbong Ungu", "Payung Lipat"}


def test_riset_yang_kurang_lebar_dikembalikan(root):  # noqa: F811
    b, _ = brief.parse(tulis(root), root)
    assert "kandidat_tren baru 0" in brief.cek_kandidat(b)
    lihat = [brief.Kandidat(nama=f"Tren {n}", sumber="https://a.id/x", keputusan="tidak nyambung") for n in range(8)]
    assert brief.cek_kandidat(b.model_copy(update={"kandidat_tren": lihat})) == ""
    assert brief.cek_kandidat(b.model_copy(update={"tidak_ditemukan": ["Kandidat tren: 6 pencarian kosong"]})) == ""


def test_risiko_naik_membuang_idenya(root):  # noqa: F811
    tulis(root)
    tren_harian.simpan(tren_harian.periksa(jawab({"risiko": "hindari", "alasan": "Ada korban jiwa di lokasinya."}), HARI, root)[0], HARI, root)
    k = tren.terbaru(root, HARI)[0]
    assert tren.alasan_tolak(k, HARI) == "berisiko, dihindari" and k.ide == [] and "korban" in k.alasan_risiko


@pytest.mark.parametrize("teks, pesan", [
    ("maaf, tidak ketemu", "tidak memuat JSON"), (jawab({"nama": "Lain"}), "tidak ada kartu bernama itu"), ('{"ubah": []}', "belum dinilai"),
    (jawab({"perkiraan_basi": "2027-01-05"}), "tanpa `sumber`"), (jawab({"perkiraan_basi": "2027-02-05", "sumber": "https://a.id/x"}), "paling jauh"),
    (jawab(kartu_baru=[baru("Gerbong Ungu")]), "sudah ada"), (jawab(audio=[{**AUDIO, "tanggal_sumber": "2026-10-01"}]), "tanggal sumber"),
    (jawab(kartu_baru=[{**baru(), "contoh": []}]), "contoh")])
def test_jawaban_yang_tidak_sah_ditolak(root, teks, pesan):  # noqa: F811
    tulis(root)
    assert any(pesan in g for g in tren_harian.periksa(teks, HARI, root)[1])


def test_risiko_tidak_bisa_diturunkan(root):  # noqa: F811
    tulis(root, kartu_tren=[{**deepcopy(KARTU), "risiko": "hati-hati"}])
    assert any("tidak boleh diturunkan" in g for g in tren_harian.periksa(jawab(), HARI, root)[1])


def test_sound_kemarin_tidak_dikosongkan(root):  # noqa: F811
    tulis(root)
    tren_harian.simpan(tren_harian.periksa(jawab(audio=[AUDIO]), HARI, root)[0], HARI, root)
    d = tren_harian.simpan(tren_harian.periksa(jawab(), HARI, root)[0], HARI + timedelta(days=1), root)
    assert len(d["audio"]) == 1 and len(d["ubah"]) == 1 and d["audio_diperbarui"] == HARI.isoformat()


# ---------------------------------------------------------------- pekerja
@pytest.fixture
def hari_ini(root, monkeypatch):  # noqa: F811
    """Kartu bertanggal hari ini, supaya jalur yang memakai date.today() tidak bergantung pada tanggal tes dijalankan."""
    h = date.today()
    k = {**deepcopy(KARTU), "perkiraan_basi": str(h + timedelta(days=3)), "sumber": [{"url": f"https://{x}.id/x", "tanggal": str(h)} for x in "ab"]}
    tulis(root, tanggal_riset=str(h), kartu_tren=[k])
    return h


def test_pekerja_memperbaiki_jawaban_lalu_menyimpan(root, hari_ini):  # noqa: F811
    panggilan, perintah = [], []

    def claude(prompt, label, sesi):
        panggilan.append((label, sesi, prompt))
        return ("bukan json" if len(panggilan) == 1 else jawab({"perkiraan_basi": str(hari_ini)})), "s1"

    antrean.antrekan("tren", "harian", root)
    antrean.kerjakan_antrean(root, claude=claude, perintah=lambda a: (perintah.append(a[1]), (False, "jaringan putus"))[1])
    assert antrean.keadaan(antrean.KUNCI_TREN, root)["status"] == "selesai" and perintah == ["pantau"]      # pantau gagal tidak menghentikan
    assert [p[1] for p in panggilan] == [None, "s1", "s1"] and "kurang 4 kartu" in panggilan[2][2] and panggilan[0][0].startswith("tren:") and "Gerbong Ungu" in panggilan[0][2]
    assert tren.harian(root)["diperbarui"] == hari_ini.isoformat()


def _jalankan(root, *jawaban):  # noqa: F811
    sisa, tanya = list(jawaban), []

    def claude(prompt, label, sesi):
        tanya.append(prompt)
        x = sisa.pop(0)
        if isinstance(x, Exception):
            raise x
        return x, "s"

    return tren_harian.jalankan(root, claude, lambda a: (True, ""), lambda *a: None, HARI), tanya


LIHAT = {"nama": "Bhap", "sumber": "https://a.id/bhap", "keputusan": "belum ada jembatan"}


def test_kurang_dari_target_ditagih_sekali_lalu_digabung(root):  # noqa: F811
    tulis(root)
    d, tanya = _jalankan(root, jawab(kartu_baru=[baru()], kandidat=[LIHAT]), json.dumps({"kartu_baru": [baru("Topi Miring"), baru()], "kandidat": [LIHAT]}))
    assert len(tanya) == 2 and "kurang 3 kartu" in tanya[1] and "minimal 4" in tanya[0]
    assert [k["kartu"]["nama"] for k in d["kartu"]] == ["Payung Lipat", "Topi Miring"] and d["kandidat"] == [LIHAT]
    web = tren_harian.untuk_web(root, HARI)
    assert web["kandidat"] == [LIHAT] and len(web["kartu"]) == 3


def test_cukup_kartu_tidak_ditagih(root):  # noqa: F811
    tulis(root)
    _, tanya = _jalankan(root, jawab(kartu_baru=[baru(n) for n in ("Payung Lipat", "Topi Miring", "Sepatu Basah", "Kipas Angin")]))
    assert len(tanya) == 1


@pytest.mark.parametrize("tambahan", ["bukan json", kuota.KuotaHabis("limit"), json.dumps({"kartu_baru": [{"nama": "Cacat"}]})])
def test_tagihan_gagal_tidak_membuang_hasil_pertama(root, tambahan):  # noqa: F811
    tulis(root)
    d, _ = _jalankan(root, jawab(kartu_baru=[baru()]), tambahan)
    assert [k["kartu"]["nama"] for k in d["kartu"]] == ["Payung Lipat"]


def test_satu_kartu_cacat_tidak_menggagalkan_yang_lain(root):  # noqa: F811
    tulis(root)
    cacat = jawab(kartu_baru=[baru(), {**baru("Topi Miring"), "sumber": []}])
    d, tanya = _jalankan(root, cacat, cacat, json.dumps({"kartu_baru": []}))
    assert "Program menolak" in tanya[1] and [k["kartu"]["nama"] for k in d["kartu"]] == ["Payung Lipat"]


def test_gagal_tiga_kali_mempertahankan_daftar_kemarin(root, hari_ini):  # noqa: F811
    antrean.antrekan("tren", "harian", root)
    antrean.kerjakan_antrean(root, claude=lambda *a: ("bukan json", "s"), perintah=lambda a: (True, ""))
    j = antrean.keadaan(antrean.KUNCI_TREN, root)
    assert j["status"] == "gagal" and "kemarin" in j["pesan"] and not tren.berkas_harian(root).exists()


def test_kuota_habis_berarti_menunggu(root, hari_ini):  # noqa: F811
    def habis(*a):
        raise kuota.KuotaHabis("limit")
    antrean.antrekan("tren", "harian", root)
    antrean.kerjakan_antrean(root, claude=habis, perintah=lambda a: (True, ""))
    assert antrean.keadaan(antrean.KUNCI_TREN, root)["menunggu_kuota"]


def test_izin_claude_harian_tanpa_menulis():
    cmd = antrean.perintah_agen("claude", "tren:2026-W53", None, "opus")
    assert not any(x.startswith(("Edit", "Write", "Bash")) for x in " ".join(cmd).replace(",", " ").split())
    assert cmd[cmd.index("--model") + 1] == "sonnet" and "Read(./.env)" in cmd


def test_sekali_sehari_dan_bisa_dimatikan(root, hari_ini):  # noqa: F811
    from time import time

    jalan = lambda **k: tren_harian.otomatis(root, **{"env": {}, "hari": hari_ini, **k})
    assert not jalan(env={"TREN_OTOMATIS": "0"}) and jalan() and not jalan()                 # kedua kali: masih antre
    antrean.kerjakan_antrean(root, claude=lambda *a: ("bukan json", "s"), perintah=lambda a: (True, ""))
    assert not jalan() and jalan(kini=time() + tren_harian.JEDA_ULANG + 1)                   # gagal: dicoba lagi sesudah jeda
    antrean.kerjakan_antrean(root, claude=lambda *a: (jawab({"perkiraan_basi": str(hari_ini)}), "s"), perintah=lambda a: (True, ""))
    assert not jalan(kini=time() + 80_000) 
    besok, lusa = (hari_ini + timedelta(days=n) for n in (1, 2))
    dua = {"TREN_SELANG_HARI": "2"}
    assert not jalan(hari=besok, env=dua) and jalan(hari=lusa, env=dua) and tren_harian.selang({"TREN_SELANG_HARI": "x"}) == 1


def test_tanpa_brief_tidak_jalan(tmp_path):
    assert not tren_harian.otomatis(tmp_path, env={})


# ---------------------------------------------------------------- konten yang nyangkut dan halaman
def test_konten_dengan_tren_basi_ditandai(root, hari_ini):  # noqa: F811
    from dalang import permintaan

    besok = str(hari_ini + timedelta(days=1))
    t = permintaan.buat("Ujang ikut gerbong ungu", "skit", "video", False, root, tanggal=besok)
    lain = permintaan.buat("Ujang kehujanan di gang", "skit", "video", False, root, tanggal=besok)
    assert tren_harian.nyangkut(root) == {}
    tren_harian.simpan(tren_harian.periksa(jawab({"status": "basi", "perkiraan_basi": str(hari_ini)}), hari_ini, root)[0], hari_ini, root)
    kena = tren_harian.nyangkut(root)
    assert list(kena) == [t.id] and lain.id not in kena and "Gerbong Ungu" in kena[t.id] and "diduga" in kena[t.id]


def test_brief_tidak_diperiksa_ulang_selama_berkasnya_sama(root, monkeypatch):  # noqa: F811
    from dalang import brief

    p, hitung, asli = tulis(root), [], brief._parse
    monkeypatch.setattr(brief, "_parse", lambda *a, **k: (hitung.append(1), asli(*a, **k))[1])
    satu = brief.parse(p, root)[0]
    satu.kartu_tren.clear()                                          # yang diterima salinan: mengubahnya tidak merusak ingatan
    assert len(brief.parse(p, root)[0].kartu_tren) == 1 and len(hitung) == 1
    with (root / "config" / "tokoh.yaml").open("a", encoding="utf-8") as f:
        f.write("\n# diubah\n")
    brief.parse(p, root)
    assert len(hitung) == 2
    p.write_text("rusak", encoding="utf-8")
    for _ in range(2):
        with pytest.raises(brief.BriefError):
            brief.parse(p, root)
    assert len(hitung) == 3


def test_eval_membedakan_dibiarkan_dan_dipangkas():
    from dalang import evals_tren as e

    asal = date(2027, 1, 5)
    u = lambda **k: tren_harian.Ubah.model_validate({**UBAH, "perkiraan_basi": "2027-01-05", "status": "turun", **k})
    assert e._nilai(u(), "ragu", asal) and not e._nilai(u(perkiraan_basi="2026-12-31"), "ragu", asal) and not e._nilai(None, "ragu", asal)
    assert e._nilai(u(status="basi"), "basi", asal) and not e._nilai(u(status="basi"), "hidup", asal) and e._nilai(u(risiko="hindari"), "hindari", asal)


def test_halaman_tren(root, hari_ini):  # noqa: F811
    dinyalakan = []
    c = TestClient(server.create_app(root=root, otomatis=True, pekerja_cepat=dinyalakan.append), base_url="http://localhost")
    d = c.get("/api/tren").json()
    k = d["kartu"][0]
    assert (k["nama"], k["sisa"], k["cepat"], len(k["ide"])) == ("Gerbong Ungu", 3, True, 3)
    assert k["ide"][0]["bentuk"] == "video" and k["ide"][0]["tanggal"] == str(hari_ini + timedelta(days=1))
    assert c.post("/api/tren", json={}).status_code == 403 and dinyalakan == []             # tanpa header Panggung
    assert c.post("/api/tren", json={}, headers={"X-Panggung": "1"}).json()["status"] == "antre" and dinyalakan == [root]
    assert c.get("/api/tren/nyangkut").json() == {}
