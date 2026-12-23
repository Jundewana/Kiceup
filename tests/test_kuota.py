"""Batas pemakaian Claude (5 jam, mingguan): bukan kegagalan. Pekerjaan menunggu dan dilanjutkan; eval berhenti rapi."""

import json
import shutil
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from test_revisi import Tiruan, siapkan, tulis, ubah_video

from dalang import antrean, evals, kuota, revisi
from dalang.schemas import Status

WIB = timezone(timedelta(hours=7))
LIMIT = "You've hit your 5-hour limit · resets 5:10pm (Asia/Jakarta)"


def wib(*a) -> float:
    return datetime(*a, tzinfo=WIB).timestamp()


# ------------------------------------------------------------ mengenali dan membaca jam pulih
@pytest.mark.parametrize("teks", [
    LIMIT, "You've hit your weekly limit · resets Dec 7, 9am (Asia/Jakarta)", "Claude AI usage limit reached|1764655200",
    "5-hour limit reached ∙ resets 5pm", "You've hit your session limit"])
def test_batas_pemakaian_dikenali(teks):
    e = kuota.deteksi(teks, wib(2026, 12, 2, 10, 0))
    assert isinstance(e, kuota.KuotaHabis) and teks[:20] in str(e)


@pytest.mark.parametrize("teks", ["", "Claude berhenti dengan galat: error_during_execution", "Permission denied", "rate limit exceeded, retry",
                                  "Hasil: batas waktu 15 menit terlampaui"])
def test_galat_lain_bukan_batas_pemakaian(teks):
    assert kuota.deteksi(teks) is None


def test_jam_pulih_dibaca_dari_pesan():
    kini = wib(2026, 12, 2, 10, 0)
    assert kuota.deteksi(LIMIT, kini).pulih == wib(2026, 12, 2, 17, 10)
    assert kuota.deteksi(LIMIT.replace("5:10pm", "12am"), kini).pulih == wib(2026, 12, 3, 0, 0)         # tengah malam = hari berikutnya
    assert kuota.deteksi(LIMIT.replace("5:10pm", "12pm"), kini).pulih == wib(2026, 12, 2, 12, 0)
    assert kuota.deteksi("You've hit your weekly limit · resets Dec 7, 9am (Asia/Jakarta)", kini).pulih == wib(2026, 12, 7, 9, 0)
    assert kuota.deteksi("usage limit reached|1764655200", kini).pulih == 1764655200
    assert kuota.deteksi("You've hit your session limit", kini).pulih is None


def test_jam_yang_sudah_lewat_berarti_besok():
    assert kuota.deteksi(LIMIT, wib(2026, 12, 2, 18, 0)).pulih == wib(2026, 12, 3, 17, 10)


def test_zona_waktu_tak_dikenal_memakai_jam_komputer_ini():
    e = kuota.deteksi(LIMIT.replace("Asia/Jakarta", "Mars/Olympus"), datetime(2026, 12, 2, 10, 0).timestamp())
    assert e.pulih == datetime(2026, 12, 2, 17, 10).timestamp()


def test_pesan_untuk_manusia():
    p = datetime(2026, 12, 2, 17, 10).timestamp()
    kini = datetime(2026, 12, 2, 10, 0).timestamp()
    assert kuota.pesan_tunggu(p, kini) == "Kuota kerja habis. Dilanjutkan otomatis sekitar 17.10."
    assert "3 Des 09.00" in kuota.pesan_tunggu(datetime(2026, 12, 3, 9, 0).timestamp(), kini)
    assert "coba lagi" in kuota.pesan_tunggu(None, kini).lower()


# ------------------------------------------------------------ jeda
def test_jeda_dicatat_dan_berakhir(tmp_path):
    kini = 1000.0
    assert kuota.jeda(tmp_path, kini) is None
    assert kuota.catat(tmp_path, 5000.0, kini) == 5000.0
    assert kuota.jeda(tmp_path, kini) == 5000.0 and kuota.jeda(tmp_path, 5000.0) is None
    assert kuota.pulih_terakhir(tmp_path) == 5000.0
    assert kuota.catat(tmp_path, None, kini) == kini + 30 * 60          # waktu pulih tak diketahui: tunggu 30 menit
    assert kuota.catat(tmp_path, kini - 5, kini) > kini                  # waktu yang sudah lewat tidak boleh membuat pekerja berputar


# ------------------------------------------------------------ pekerja video: berhenti, pulihkan, lanjut
def batas(f):
    raise kuota.KuotaHabis(LIMIT, time.time() + 3600)


def test_kuota_habis_di_tengah_revisi_mengembalikan_ke_antrean(tmp_path):
    b = siapkan(tmp_path, n=2)
    f = Tiruan(tmp_path, b, [ubah_video("// setengah jadi"), batas])
    revisi.antrekan("T49-01", tmp_path, "satu")
    revisi.antrekan("T49-02", tmp_path, "dua")
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)

    satu, dua = revisi.keadaan("T49-01", tmp_path), revisi.keadaan("T49-02", tmp_path)
    assert (satu["status"], dua["status"]) == ("antre", "antre")                    # bukan gagal
    assert satu["menunggu_kuota"] and "Dilanjutkan otomatis sekitar" in satu["pesan"] and dua["menunggu_kuota"]
    assert "// lama" in f.video("Video.tsx").read_text("utf-8")                     # setengah jadi dibuang
    assert b.get("T49-01").status == Status.revisi_edit
    assert len(f.prompt) == 2                                                       # T49-02 tidak dicoba: kuota yang sama pasti habis
    assert revisi._antre_tertua(tmp_path) is None and kuota.jeda(tmp_path)


def test_sesudah_kuota_pulih_antrean_dikerjakan_lagi(tmp_path):
    b = siapkan(tmp_path, n=2)
    revisi.antrekan("T49-01", tmp_path, "satu")
    revisi.antrekan("T49-02", tmp_path, "dua")
    revisi.kerjakan_antrean(tmp_path, Tiruan(tmp_path, b, [batas]).claude, Tiruan(tmp_path, b, []).perintah)
    kuota.catat(tmp_path, time.time() - 10, time.time() - 20)                      # kuota pulih
    assert revisi._antre_tertua(tmp_path) == "T49-01"

    f = Tiruan(tmp_path, b, [ubah_video("// satu"), ubah_video("// satu b"), ubah_video("// dua"), ubah_video("// dua b")])
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    assert [revisi.baca(i, tmp_path)["status"] for i in ("T49-01", "T49-02")] == ["selesai", "selesai"]


def test_menunggu_kuota_tidak_dilaporkan_pekerja_mati(tmp_path):
    """Selama jeda tidak ada pekerja hidup, tetapi pekerjaan yang menunggu bukan 'gagal'."""
    siapkan(tmp_path)
    revisi.antrekan("T49-01", tmp_path, "satu")
    job = revisi.baca("T49-01", tmp_path)
    job["diminta"] -= 1000                                                          # sudah lama antre
    revisi._tulis("T49-01", tmp_path, job)
    assert revisi.keadaan("T49-01", tmp_path)["status"] == "gagal"                  # tanpa jeda: pekerja tidak berjalan
    kuota.catat(tmp_path, time.time() + 3600)
    k = revisi.keadaan("T49-01", tmp_path)
    assert k["status"] == "antre" and k["menunggu_kuota"] and "Dilanjutkan otomatis sekitar" in k["pesan"]
    kuota.catat(tmp_path, time.time() - 100, time.time() - 200)
    assert revisi.keadaan("T49-01", tmp_path)["status"] == "gagal"                  # sudah pulih lama tetapi tak ada yang melanjutkan


# ------------------------------------------------------------ jalur cepat: hanya revisi rencana yang memakai Claude
def test_jalur_cepat_menunda_rencana_tetapi_naskah_jalan_terus(tmp_path):
    for nama, jenis in (("rencana-2026-W49", "rencana"), ("naskah-T49-01", "naskah")):
        tulis(tmp_path / "data" / "jobs" / f"{nama}.json",
              json.dumps({"kunci": nama, "jenis": jenis, "sasaran": "x", "status": "antre", "diminta": 1.0 if jenis == "rencana" else 2.0}))
    assert antrean._tertua(tmp_path)["jenis"] == "rencana"
    kuota.catat(tmp_path, time.time() + 3600)
    assert antrean._tertua(tmp_path)["jenis"] == "naskah"


# ------------------------------------------------------------ server melanjutkan sendiri
def test_lanjutkan_hanya_sesudah_pulih_dan_sekali(tmp_path):
    jalan = []
    kuota.catat(tmp_path, 5000.0, 1000.0)
    mulai = lambda r: jalan.append(("video", r))
    cepat = lambda r: jalan.append(("cepat", r))
    assert not kuota.lanjutkan(tmp_path, mulai, cepat, 3000.0) and jalan == []        # belum pulih
    assert kuota.lanjutkan(tmp_path, mulai, cepat, 5001.0) and jalan == [("video", tmp_path), ("cepat", tmp_path)]
    assert not kuota.lanjutkan(tmp_path, mulai, cepat, 9000.0) and len(jalan) == 2    # sudah dilanjutkan: tidak berulang
    assert not kuota.lanjutkan(tmp_path / "kosong", mulai, cepat, 9000.0)             # tidak pernah ada jeda


def test_server_melanjutkan_antrean_sendiri_sesudah_kuota_pulih(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from dalang.panggung import server

    b = siapkan(tmp_path)
    revisi.antrekan("T49-01", tmp_path, "satu")
    kuota.catat(tmp_path, time.time() - 5, time.time() - 20)                       # sudah pulih, belum ada yang melanjutkan
    monkeypatch.setattr(server, "JEDA_PENJAGA", 0.05)
    dinyalakan = []
    app = server.create_app(root=tmp_path, otomatis=True, pekerja=lambda r: dinyalakan.append("video"), pekerja_cepat=lambda r: dinyalakan.append("cepat"))
    with TestClient(app):
        for _ in range(60):
            if dinyalakan:
                break
            time.sleep(0.05)
    assert dinyalakan == ["video"]                                                 # hanya jalur yang punya antrean; sekali saja
    assert b.get("T49-01").status == Status.revisi_edit


def test_panggung_menyebut_menunggu_kuota(tmp_path):
    from dalang.panggung import tugas as tugas_mod

    siapkan(tmp_path)
    revisi.antrekan("T49-01", tmp_path, "satu")
    kuota.catat(tmp_path, time.time() + 3600)
    t = tugas_mod.hitung(tmp_path, "2026-W49")["tugas"][0]
    assert t["revisi"]["status"] == "antre" and t["revisi"]["menunggu_kuota"] and "Dilanjutkan otomatis" in t["revisi"]["pesan"]


def test_gambar_dikembalikan_bila_kuota_habis_saat_mendesain(tmp_path):
    from test_gambar import TID, folder
    from test_gambar import Tiruan as TiruanGambar
    from test_gambar import siapkan as siapkan_gambar
    from test_gambar import tulis_desain

    from dalang import gambar

    b = siapkan_gambar(tmp_path)
    gambar.antrekan(TID, tmp_path)
    f = TiruanGambar(tmp_path, [tulis_desain("setengah jadi"), batas])
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    k = revisi.keadaan(TID, tmp_path)
    assert k["status"] == "antre" and k["menunggu_kuota"] and not folder(tmp_path).exists()
    assert b.get(TID).status == Status.disetujui


# ------------------------------------------------------------ pemanggil Claude sungguhan
def claude_menjawab(monkeypatch, tmp_path, result, kode=1):
    monkeypatch.setattr(shutil, "which", lambda n: "claude")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, kode, stdout=json.dumps({"is_error": True, "result": result}), stderr=""))
    return revisi.claude_asli(tmp_path)


def test_pekerja_sungguhan_mengenali_batas_pemakaian(monkeypatch, tmp_path):
    with pytest.raises(kuota.KuotaHabis) as e:
        claude_menjawab(monkeypatch, tmp_path, LIMIT)("prompt", "T49-01", None)
    assert e.value.pulih
    with pytest.raises(revisi.RevisiGagal, match="galat lain"):
        claude_menjawab(monkeypatch, tmp_path, "galat lain")("prompt", "T49-01", None)


def test_eval_sungguhan_mengenali_batas_pemakaian(monkeypatch, tmp_path):
    monkeypatch.setattr(shutil, "which", lambda n: "claude")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, stdout=json.dumps({"is_error": True, "result": LIMIT}), stderr=""))
    with pytest.raises(kuota.KuotaHabis):
        evals.agen_asli("sonnet")("prompt", tmp_path)


# ------------------------------------------------------------ eval: berhenti rapi, lanjut tanpa mengulang
def salinan(tmp_path):
    for sub in ("config", "prompts"):
        shutil.copytree(evals.ROOT / sub, tmp_path / sub)
    shutil.copytree(evals.ROOT / "evals" / "perencana" / "kasus", tmp_path / "evals" / "perencana" / "kasus")


def rencana_baik(prompt, sandbox):
    minggu = next(p.stem for p in (sandbox / "data" / "briefs").glob("*.md"))
    d = [{"pilar": "skit" if i != 3 else "lore", "format": "story", "judul_kerja": f"Konten nomor {i}", "tanggal_tayang": f"2026-12-0{i + 1}",
          "jam_tayang": "19:00", "alasan": "Alasan cukup panjang untuk uji", "dari_rekomendasi": []} for i in range(5)]
    tulis(sandbox / "data" / "plans" / f"{minggu}.json", json.dumps({"minggu": minggu, "items": d}))


def test_eval_berhenti_saat_kuota_habis_tanpa_mencatat_skor_dan_bisa_dilanjutkan(tmp_path):
    salinan(tmp_path)
    panggilan = []

    def agen(prompt, sandbox):
        panggilan.append(sandbox.name)
        if len(panggilan) == 3:
            raise kuota.KuotaHabis(LIMIT, time.time() + 3600)
        rencana_baik(prompt, sandbox)

    with pytest.raises(evals.EvalTerhenti) as e:
        evals.run("perencana", "coba", tmp_path, jalankan=agen, hanya=["01", "02", "03", "04"])
    assert "--lanjutkan" in str(e.value) and "2 dari 4" in str(e.value) and "Dilanjutkan otomatis" not in str(e.value)
    assert not (tmp_path / "evals" / "perencana" / "skor.csv").exists()               # tidak ada skor menyesatkan
    assert not list((tmp_path / "evals" / "perencana" / "hasil").glob("*")) if (tmp_path / "evals" / "perencana" / "hasil").exists() else True
    selesai = sorted(p.name for p in (tmp_path / "evals" / "perencana" / "keluaran" / "coba").glob("*.json"))
    assert selesai == ["01_normal.json", "02_brief_kosong.json"]                       # yang sudah jadi tidak hilang

    panggilan.clear()
    out = evals.run("perencana", "coba", tmp_path, jalankan=lambda p, s: (panggilan.append(s.name), rencana_baik(p, s)), hanya=["01", "02", "03", "04"],
                    lanjutkan=True)
    assert panggilan == ["03_footage_tidak_cocok", "04_angka_tanpa_sumber"]                  # hanya sisanya
    assert len(out["hasil"]) == 4 and (tmp_path / "evals" / "perencana" / "skor.csv").exists()
