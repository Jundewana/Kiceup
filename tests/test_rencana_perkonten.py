"""Gerbang rencana per konten (Panggung) dan penerapan revisi rencana (`dalang plan-revisi`)."""

import json

import pytest
from fastapi.testclient import TestClient
from test_plan import siapkan, tujuh
from typer.testing import CliRunner

from dalang import persetujuan, plan as plan_mod, senin
from dalang.board import Board
from dalang.cli import app
from dalang.panggung import server, tugas as tugas_mod
from dalang.schemas import Status

W = "2026-W49"
JUDUL = {"X-Panggung": "1"}


def papan(tmp_path):
    return Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")


def minggu_terisi(tmp_path):
    b = papan(tmp_path)
    b.add_plan(siapkan(tmp_path, tujuh()))
    return b


def ubah_rencana(tmp_path, fungsi):
    p = tmp_path / "data" / "plans" / f"{W}.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    fungsi(d)
    p.write_text(json.dumps(d), encoding="utf-8")


def status(b):
    return {t.id: t.status for t in b.list()}


def k(i, putusan, catatan=""):
    return {"id": f"T49-0{i}", "putusan": putusan, "catatan": catatan}


# ------------------------------------------------------------ keputusan per konten
def test_tiap_konten_diputuskan_sendiri(tmp_path):
    b = minggu_terisi(tmp_path)
    persetujuan.putuskan_rencana(b, W, [k(1, "setuju"), k(2, "revisi", "ganti topik"), k(3, "batal")], "Panggung")
    s = status(b)
    assert (s["T49-01"], s["T49-02"], s["T49-03"]) == (Status.disetujui, Status.revisi_rencana, Status.dibatalkan)
    assert s["T49-04"] == Status.direncanakan                    # yang tidak disebut tidak ikut disetujui
    assert "revisi admin: ganti topik" in b.get("T49-02").catatan
    assert "ganti topik" not in b.get("T49-01").catatan


@pytest.mark.parametrize("salah", [
    [k(2, "revisi")],                                    # revisi tanpa catatan
    [k(2, "hapus")],                                     # putusan tak dikenal
    [k(9, "setuju")],                                    # tidak ada
    [k(1, "setuju")],                                    # disebut dua kali
])
def test_satu_keputusan_salah_tidak_menulis_apa_pun(tmp_path, salah):
    b = minggu_terisi(tmp_path)
    with pytest.raises(persetujuan.PutusanGagal):
        persetujuan.putuskan_rencana(b, W, [k(1, "setuju"), *salah], "Panggung")
    assert set(status(b).values()) == {Status.direncanakan}


def test_konten_yang_sudah_diputuskan_ditolak(tmp_path):
    b = minggu_terisi(tmp_path)
    persetujuan.putuskan_rencana(b, W, [k(1, "setuju")], "Panggung")
    with pytest.raises(persetujuan.PutusanGagal, match="T49-01"):
        persetujuan.putuskan_rencana(b, W, [k(1, "batal"), k(2, "setuju")], "Panggung")
    assert status(b)["T49-01"] == Status.disetujui and status(b)["T49-02"] == Status.direncanakan


def test_tanpa_keputusan_ditolak(tmp_path):
    with pytest.raises(persetujuan.PutusanGagal):
        persetujuan.putuskan_rencana(minggu_terisi(tmp_path), W, [], "Panggung")


def klien(tmp_path):
    return TestClient(server.create_app(root=tmp_path, events_file=tmp_path / "data" / "logs" / "events.jsonl",
                                        host_boleh=("testserver", "localhost")))


def test_api_keputusan_per_konten(tmp_path):
    b = minggu_terisi(tmp_path)
    isi = {"jenis": "rencana", "minggu": W, "keputusan": [k(1, "setuju"), k(2, "revisi", "judul terlalu panjang")]}
    r = klien(tmp_path).post("/api/putusan", json=isi, headers=JUDUL)
    assert r.status_code == 200, r.text
    assert r.json()["diubah"] == [{"id": "T49-01", "status": "Disetujui"}, {"id": "T49-02", "status": "Revisi rencana"}]
    assert status(b)["T49-03"] == Status.direncanakan


@pytest.mark.parametrize("keputusan", [None, "setuju", [], ["T49-01"]])
def test_api_menolak_bentuk_salah(tmp_path, keputusan):
    b = minggu_terisi(tmp_path)
    r = klien(tmp_path).post("/api/putusan", json={"jenis": "rencana", "minggu": W, "keputusan": keputusan}, headers=JUDUL)
    assert r.status_code in (409, 422)
    assert set(status(b).values()) == {Status.direncanakan}


# ------------------------------------------------------------ bahan untuk dinilai di Panggung
def test_panggung_menerima_alasan_dan_peringatan_per_konten(tmp_path):
    minggu_terisi(tmp_path)
    ubah_rencana(tmp_path, lambda d: d.update(catatan_operator=[
        {"untuk_item": [3], "jenis": "konfirmasi", "teks": "Pastikan ada lowongan aktif"},
        {"untuk_item": [], "jenis": "lainnya", "teks": "Semua video"}]))
    h = tugas_mod.hitung(tmp_path, W)
    per_id = {t["id"]: t for t in h["tugas"]}
    assert per_id["T49-04"]["peringatan"] == ["Pastikan ada lowongan aktif"]
    assert per_id["T49-01"]["peringatan"] == []
    assert per_id["T49-01"]["alasan"] == "Slot default, pilar prioritas"
    assert h["catatan_rencana"] == ["Semua video"]


def test_peringatan_tetap_tepat_setelah_rencana_baru(tmp_path):
    """Rencana lama dibatalkan seluruhnya lalu dibuat ulang: peringatan mengikuti tugas yang baru."""
    b = minggu_terisi(tmp_path)
    for t in b.list():
        b.cancel(t.id, "diulang")
    b.add_plan(plan_mod.load(plan_mod.plan_path(W, tmp_path)))
    ubah_rencana(tmp_path, lambda d: d.update(catatan_operator=[{"untuk_item": [0], "jenis": "lainnya", "teks": "Cek hujan"}]))
    per_id = {t["id"]: t for t in tugas_mod.hitung(tmp_path, W)["tugas"]}
    assert per_id["T49-08"]["peringatan"] == ["Cek hujan"]


def test_panggung_tetap_jalan_tanpa_berkas_rencana(tmp_path):
    minggu_terisi(tmp_path)
    (tmp_path / "data" / "plans" / f"{W}.json").unlink()
    h = tugas_mod.hitung(tmp_path, W)
    assert h["tugas"][0]["peringatan"] == [] and h["catatan_rencana"] == []


# ------------------------------------------------------------ penerapan revisi
def siap_revisi(tmp_path):
    b = minggu_terisi(tmp_path)
    persetujuan.putuskan_rencana(b, W, [k(1, "setuju"), k(2, "revisi", "ganti topik"), k(3, "batal")], "Panggung")
    return b


def ganti_judul(i, judul):
    return lambda d: d["items"][i].update(judul_kerja=judul)


def test_senin_menyebut_nomor_item_dan_catatan(tmp_path):
    b = siap_revisi(tmp_path)
    h = senin.periksa(W, tmp_path, b)
    assert h.nama == "revisi_rencana"
    assert "item 1 = T49-02: ganti topik" in h.keterangan


def test_revisi_diterapkan_hanya_pada_konten_yang_ditandai(tmp_path):
    b = siap_revisi(tmp_path)
    ubah_rencana(tmp_path, ganti_judul(1, "Topik baru fakta"))
    hasil = plan_mod.terapkan_revisi(W, tmp_path, b)
    assert [t.id for t in hasil] == ["T49-02"]
    t = b.get("T49-02")
    assert (t.judul_kerja, t.status) == ("Topik baru fakta", Status.direncanakan)
    assert "ganti topik" in t.catatan and "rencana direvisi" in t.catatan
    s = status(b)
    assert (s["T49-01"], s["T49-03"]) == (Status.disetujui, Status.dibatalkan)


def test_revisi_ikut_menulis_penanda_resep(tmp_path):
    """T05-01: carousel direvisi menjadi video; tanpa penanda ini program memilih resep lain dari yang direncanakan."""
    b = siap_revisi(tmp_path)
    ubah_rencana(tmp_path, lambda d: d["items"][1].update(format="story", resep="skit-kartun"))
    plan_mod.terapkan_revisi(W, tmp_path, b)
    assert "[resep: skit-kartun]" in b.get("T49-02").catatan


def test_revisi_boleh_memindah_jadwal_dan_format(tmp_path):
    b = siap_revisi(tmp_path)
    ubah_rencana(tmp_path, lambda d: d["items"][1].update(tanggal_tayang="2026-12-03", jam_tayang="12:00", format="story"))
    plan_mod.terapkan_revisi(W, tmp_path, b)
    t = b.get("T49-02")
    assert (t.tanggal_tayang, t.jam_tayang, t.format.value) == ("2026-12-03", "12:00", "story")


def test_revisi_boleh_beralih_ke_konten_gambar(tmp_path):
    b = siap_revisi(tmp_path)
    ubah_rencana(tmp_path, lambda d: d["items"][1].update(format="carousel"))
    plan_mod.terapkan_revisi(W, tmp_path, b)
    assert b.get("T49-02").format.value == "carousel"


@pytest.mark.parametrize("langgar", [
    ganti_judul(0, "Diam-diam mengubah yang sudah disetujui"),
    ganti_judul(2, "Menghidupkan yang dibatalkan"),
    ganti_judul(3, "Mengubah yang masih menunggu"),
    lambda d: d["items"].pop(),                                      # jumlah konten berubah
    lambda d: d["items"].append(dict(d["items"][0], tanggal_tayang="2026-12-03", jam_tayang="09:00")),
])
def test_revisi_ditolak_bila_menyentuh_yang_lain(tmp_path, langgar):
    b = siap_revisi(tmp_path)
    ubah_rencana(tmp_path, ganti_judul(1, "Topik baru fakta"))
    ubah_rencana(tmp_path, langgar)
    sebelum = b.path.read_bytes()
    with pytest.raises(plan_mod.PlanError):
        plan_mod.terapkan_revisi(W, tmp_path, b)
    assert b.path.read_bytes() == sebelum


def test_revisi_harus_lolos_aturan_rencana(tmp_path):
    b = siap_revisi(tmp_path)
    ubah_rencana(tmp_path, lambda d: d["items"][1].update(tanggal_tayang="2026-12-30"))
    with pytest.raises(plan_mod.PlanError, match="di luar minggu"):
        plan_mod.terapkan_revisi(W, tmp_path, b)


def test_revisi_tanpa_yang_ditandai_ditolak(tmp_path):
    with pytest.raises(plan_mod.PlanError, match="Revisi rencana"):
        plan_mod.terapkan_revisi(W, tmp_path, minggu_terisi(tmp_path))


def test_dry_run_tidak_menulis(tmp_path):
    b = siap_revisi(tmp_path)
    ubah_rencana(tmp_path, ganti_judul(1, "Topik baru fakta"))
    sebelum = b.path.read_bytes()
    assert [t.id for t in plan_mod.terapkan_revisi(W, tmp_path, b, dry_run=True)] == ["T49-02"]
    assert b.path.read_bytes() == sebelum


def test_cli_plan_revisi(tmp_path, monkeypatch):
    siap_revisi(tmp_path)
    ubah_rencana(tmp_path, ganti_judul(1, "Topik baru fakta"))
    monkeypatch.setattr(plan_mod, "ROOT", tmp_path)
    monkeypatch.setenv("DALANG_BOARD", str(tmp_path / "data" / "board.csv"))
    from dalang import board as board_mod

    monkeypatch.setattr(board_mod, "ROOT", tmp_path)               # log & kejadian ikut ke folder uji
    r = CliRunner().invoke(app, ["plan-revisi", W])
    assert r.exit_code == 0, r.output
    assert "T49-02" in r.output and "Topik baru fakta" in r.output
    r2 = CliRunner().invoke(app, ["plan-revisi", W])
    assert r2.exit_code == 1
