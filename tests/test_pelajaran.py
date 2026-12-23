"""Putaran belajar: bahan dari log, usulan wajib berbukti, hanya yang disetujui operator yang masuk prompt."""
import json

import pytest

from dalang import pelajaran

BOARD_LOG = """2026-12-07 09:41:46  T01-02 Siap disetujui → Revisi edit oleh=admin(panggung) catatan='revisi admin: pakai gemini tts'
2026-12-07 09:48:34  T01-02 Siap disetujui → Revisi edit oleh=admin(panggung) catatan='revisi admin: pakai Gemini TTS'
2026-12-07 11:14:12  T52-05 Siap disetujui → Revisi edit oleh=admin(panggung) catatan='revisi admin: hook terlalu panjang'
2026-12-07 12:13:53  T01-06 Terjadwal → Dibatalkan oleh=operator catatan='pilar lowongan dihentikan'
2026-12-07 13:54:42  T02-06 Dirender → Revisi edit oleh=QA catatan='QA render menolak; lihat qa.json'
"""
ANTREAN_LOG = "naskah-T02-01: gagal Naskah ditolak: janji layanan di luar akun.yaml: Motor dipakai antar adik sekolah.\n"


@pytest.fixture
def root(tmp_path):
    (tmp_path / "data" / "logs").mkdir(parents=True)
    (tmp_path / "data" / "logs" / "board.log").write_text(BOARD_LOG, encoding="utf-8")
    (tmp_path / "data" / "logs" / "antrean.log").write_text(ANTREAN_LOG, encoding="utf-8")
    return tmp_path


class Model:
    def __init__(self, calon):
        self.calon, self.pesan = calon, []

    def complete(self, messages):
        self.pesan = messages
        return json.dumps({"pelajaran": self.calon})


def test_bahan_hanya_keputusan_operator_dan_penolakan_naskah_tanpa_duplikat(root):
    b = pelajaran.kumpulkan(root)
    assert [(x["id"], x["jenis"]) for x in b] == [("T01-02", "revisi_admin"), ("T52-05", "revisi_admin"),
                                                  ("T01-06", "dibatalkan"), ("T02-01", "pemeriksa_menolak")]
    assert [x["no"] for x in b] == ["B1", "B2", "B3", "B4"]


def test_usulan_tanpa_bukti_agen_asing_atau_terlalu_panjang_dibuang(root):
    m = Model([{"agen": "kreatif", "teks": "Hook maksimal tujuh kata.", "bukti": ["B2"]},
               {"agen": "kreatif", "teks": "Tanpa bukti.", "bukti": []},
               {"agen": "kreatif", "teks": "Bukti karangan.", "bukti": ["B99"]},
               {"agen": "hacker", "teks": "Agen asing.", "bukti": ["B1"]},
               {"agen": "kreatif", "teks": "x" * 200, "bukti": ["B1"]}])
    baru = pelajaran.usulkan(m, root)
    assert [p["teks"] for p in baru] == ["Hook maksimal tujuh kata."]
    assert baru[0]["status"] == "usulan" and "T52-05" in baru[0]["bukti"][0]
    assert pelajaran.aktif("kreatif", root) == []                 # usulan belum dipakai sebelum disetujui


def test_hanya_yang_disetujui_aktif_dan_yang_ditolak_tidak_diusulkan_lagi(root):
    calon = [{"agen": "kreatif", "teks": "Hook maksimal tujuh kata.", "bukti": ["B2"]},
             {"agen": "racik", "teks": "Teks layar jangan tertutup.", "bukti": ["B1"]}]
    a, b = pelajaran.usulkan(Model(calon), root)
    pelajaran.putuskan(a["id"], "aktif", root)
    pelajaran.putuskan(b["id"], "ditolak", root)
    assert pelajaran.aktif("kreatif", root) == ["Hook maksimal tujuh kata."] and pelajaran.aktif("racik", root) == []
    assert pelajaran.usulkan(Model(calon), root) == []
    with pytest.raises(pelajaran.PelajaranGagal):
        pelajaran.putuskan("Ptidakada", "aktif", root)


def test_jawaban_model_rusak_gagal_tanpa_menulis(root):
    class Rusak:
        def complete(self, messages):
            return "bukan json"

    with pytest.raises(pelajaran.PelajaranGagal):
        pelajaran.usulkan(Rusak(), root)
    assert pelajaran.baca(root) == []


def test_tambah_oleh_operator_langsung_aktif_dan_divalidasi(root):
    p = pelajaran.tambah("kreatif", "  Hook   pakai pertanyaan sehari-hari. ", root)
    assert p["status"] == "aktif" and pelajaran.aktif("kreatif", root) == ["Hook pakai pertanyaan sehari-hari."]
    pelajaran.tambah("kreatif", "Hook pakai pertanyaan sehari-hari.", root)          # kalimat sama tidak menjadi ganda
    assert len(pelajaran.baca(root)) == 1
    for agen, teks in (("asing", "x"), ("kreatif", ""), ("kreatif", "x" * 200)):
        with pytest.raises(pelajaran.PelajaranGagal):
            pelajaran.tambah(agen, teks, root)


def test_ubah_mempertahankan_id_dan_hapus_tidak_diusulkan_lagi(root):
    calon = [{"agen": "kreatif", "teks": "Hook maksimal tujuh kata.", "bukti": ["B2"]}]
    (a,) = pelajaran.usulkan(Model(calon), root)
    b = pelajaran.ubah(a["id"].lower(), root, teks="Hook maksimal enam kata.", agen="racik")
    assert (b["id"], b["agen"], b["teks"], b["status"]) == (a["id"], "racik", "Hook maksimal enam kata.", "usulan")
    pelajaran.putuskan(a["id"], "dihapus", root)
    assert pelajaran.usulkan(Model(calon), root) == [] and pelajaran.aktif("racik", root) == []
    with pytest.raises(pelajaran.PelajaranGagal):
        pelajaran.cari(a["id"], root)
    with pytest.raises(pelajaran.PelajaranGagal):
        pelajaran.putuskan(a["id"], "aktif", root)


def test_chat_pelajaran_daftar_tambah_ubah_hapus_dengan_konfirmasi(root):
    from dalang import perintah

    state = {}
    kirim = lambda teks: perintah.jalankan(root, teks, state, kini=1000.0)
    ya = lambda b: perintah.konfirmasi(root, b.tombol[0][1], state, kini=1001.0)
    assert "Belum ada pelajaran" in kirim("/pelajaran").teks
    b = kirim("/pelajaran tambah racik Teks layar jangan tertutup.")
    assert pelajaran.baca(root) == [] and b.tombol
    assert "aktif" in ya(b)
    pid = pelajaran.baca(root)[0]["id"]
    assert pid in kirim("pelajaran").teks
    ya(kirim(f"/pelajaran ubah {pid} Teks layar harus utuh."))
    assert pelajaran.aktif("racik", root) == ["Teks layar harus utuh."]
    ya(kirim(f"/pelajaran matikan {pid}"))
    assert pelajaran.aktif("racik", root) == []
    b = kirim(f"/pelajaran hapus {pid}")
    perintah.konfirmasi(root, b.tombol[1][1], state, kini=1001.0)                  # Batal
    assert pelajaran.cari(pid, root)
    ya(kirim(f"pelajaran hapus {pid}"))
    assert "Belum ada pelajaran" in kirim("/pelajaran").teks
    assert not kirim("/pelajaran tambah hacker x").tombol
    assert perintah.urai("pelajaran dari video kemarin apa ya?") is None


def test_api_panggung_pelajaran(root):
    from fastapi.testclient import TestClient

    from dalang.panggung import server

    c = TestClient(server.create_app(root=root), base_url="http://localhost:8766")
    kepala = {"X-Panggung": "1", "Host": "localhost:8766"}
    kirim = lambda **isi: c.post("/api/pelajaran", json=isi, headers=kepala)
    assert c.post("/api/pelajaran", json={"aksi": "tambah", "agen": "racik", "teks": "x"}).status_code == 403
    p = kirim(aksi="tambah", agen="racik", teks="Teks jangan tertutup.").json()
    assert kirim(aksi="ubah", id=p["id"], agen="kreatif", teks="Hook singkat.").status_code == 200
    assert [x["teks"] for x in c.get("/api/pelajaran").json()["pelajaran"]] == ["Hook singkat."]
    assert kirim(aksi="status", id=p["id"], status="dihapus").status_code == 200 and c.get("/api/pelajaran").json()["pelajaran"] == []
    assert kirim(aksi="tambah", agen="asing", teks="x").status_code == 409 and kirim(aksi="musnahkan").status_code == 422


def test_blok_prompt_kosong_tanpa_pelajaran_aktif(root):
    assert pelajaran.blok("racik", root) == ""
    pelajaran.tambah("racik", "Teks layar jangan tertutup.", root)
    assert "PELAJARAN DARI OPERATOR" in pelajaran.blok("racik", root) and "Teks layar jangan tertutup." in pelajaran.blok("racik", root)
    assert pelajaran.blok("kreatif", root) == ""                                      # tiap agen hanya membaca miliknya


def test_prompt_cepot_memuat_pelajaran_aktif_saja(root):
    from dalang import evals_kreatif
    from dalang.agents import kreatif

    case = {"masukan": {"id": "T09-01", "minggu": "2026-W49", "pilar": "skit", "format": "reels_broll", "judul_kerja": "uji"}}
    (a,) = pelajaran.usulkan(Model([{"agen": "kreatif", "teks": "Hook maksimal tujuh kata.", "bukti": ["B2"]}]), root)
    sb = evals_kreatif.build_sandbox(case, root / "sb", kreatif.ROOT)
    m = kreatif.Masukan(**case["masukan"])
    (sb / "data" / "pelajaran.yaml").write_text((root / "data" / "pelajaran.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    assert "PELAJARAN DARI OPERATOR" not in kreatif.bangun_konteks(m, sb)
    pelajaran.putuskan(a["id"], "aktif", sb)
    isi = kreatif.bangun_konteks(m, sb)
    assert "PELAJARAN DARI OPERATOR" in isi and "Hook maksimal tujuh kata." in isi
