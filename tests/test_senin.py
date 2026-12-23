"""/senin: menentukan langkah berikutnya alur mingguan dari berkas yang ada (idempoten, tidak menimpa)."""

from datetime import date

import pytest
from test_plan import siapkan, tujuh
from typer.testing import CliRunner

from dalang import events, senin
from dalang.board import Board
from dalang.cli import app
from dalang.schemas import Status

W = "2026-W49"


def papan(tmp_path):
    return Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")


def periksa(tmp_path):
    return senin.periksa(W, tmp_path, papan(tmp_path))


def brief_dan_rencana(tmp_path):
    return siapkan(tmp_path, tujuh())


def test_senin_memakai_minggu_berjalan():
    assert senin.minggu_target(date(2026, 11, 30)) == "2026-W49"


def test_selain_senin_memakai_minggu_depan():
    assert senin.minggu_target(date(2026, 12, 1)) == "2026-W50"
    assert senin.minggu_target(date(2026, 12, 6)) == "2026-W50"


def test_minggu_depan_lintas_tahun():
    assert senin.minggu_target(date(2026, 12, 29)) == "2027-W01"


def test_minggu_kosong_mulai_dari_riset(tmp_path):
    assert periksa(tmp_path).nama == "riset"


def test_brief_rusak_kembali_ke_riset_dengan_alasan(tmp_path):
    p = tmp_path / "data" / "briefs" / f"{W}.md"
    p.parent.mkdir(parents=True)
    p.write_text("tanpa frontmatter", encoding="utf-8")
    hasil = periksa(tmp_path)
    assert hasil.nama == "riset"
    assert "Frontmatter" in hasil.keterangan


def test_brief_minggu_lain_kembali_ke_riset(tmp_path):
    brief_dan_rencana(tmp_path)
    p = tmp_path / "data" / "briefs" / f"{W}.md"
    p.write_text(p.read_text(encoding="utf-8").replace("2026-W49", "2026-W48"), encoding="utf-8")
    assert periksa(tmp_path).nama == "riset"


def test_brief_sah_tanpa_rencana_lanjut_perencana(tmp_path):
    brief_dan_rencana(tmp_path)
    (tmp_path / "data" / "plans" / f"{W}.json").unlink()
    assert periksa(tmp_path).nama == "perencana"


def test_rencana_tidak_lolos_diulang_perencana(tmp_path):
    items = tujuh()
    items[0]["tanggal_tayang"] = "2026-12-08"
    siapkan(tmp_path, items)
    hasil = periksa(tmp_path)
    assert hasil.nama == "perencana"
    assert "di luar minggu" in hasil.keterangan


def test_rencana_lolos_belum_di_papan(tmp_path):
    brief_dan_rencana(tmp_path)
    assert periksa(tmp_path).nama == "papan"


def test_sudah_di_papan_menunggu_persetujuan(tmp_path):
    papan(tmp_path).add_plan(brief_dan_rencana(tmp_path))
    hasil = periksa(tmp_path)
    assert hasil.nama == "persetujuan"
    assert "7" in hasil.keterangan


def test_papan_didahulukan_walau_berkas_hilang(tmp_path):
    """Tugas sudah di papan: jangan riset/rencanakan ulang meski brief terhapus."""
    papan(tmp_path).add_plan(brief_dan_rencana(tmp_path))
    (tmp_path / "data" / "briefs" / f"{W}.md").unlink()
    assert periksa(tmp_path).nama == "persetujuan"


def test_diminta_revisi_rencana(tmp_path):
    b = papan(tmp_path)
    b.add_plan(brief_dan_rencana(tmp_path))
    b.set_status("T49-02", Status.revisi_rencana, note="ganti judulnya", actor="Admin")
    hasil = periksa(tmp_path)
    assert hasil.nama == "revisi_rencana"
    assert "T49-02" in hasil.keterangan and "ganti judulnya" in hasil.keterangan


def test_semua_disetujui_berarti_selesai(tmp_path):
    b = papan(tmp_path)
    for t in b.add_plan(brief_dan_rencana(tmp_path)):
        b.set_status(t.id, Status.disetujui, actor="Admin")
    assert periksa(tmp_path).nama == "selesai"


def test_semua_dibatalkan_tanya_operator(tmp_path):
    """Rencana yang dibatalkan tidak boleh diam-diam dimasukkan lagi ke papan."""
    b = papan(tmp_path)
    for t in b.add_plan(brief_dan_rencana(tmp_path)):
        b.cancel(t.id, "ditolak")
    assert periksa(tmp_path).nama == "tanya"


def test_minggu_tidak_valid(tmp_path):
    with pytest.raises(ValueError):
        senin.periksa("W49", tmp_path, papan(tmp_path))


def jalankan_cli(tmp_path, monkeypatch, *argumen):
    monkeypatch.setattr(senin, "ROOT", tmp_path)
    monkeypatch.setenv("DALANG_BOARD", str(tmp_path / "data" / "board.csv"))
    return CliRunner().invoke(app, ["senin", *argumen])


def test_cli_mencetak_minggu_dan_langkah_tanpa_menulis(tmp_path, monkeypatch):
    r = jalankan_cli(tmp_path, monkeypatch, W)
    assert r.exit_code == 0, r.output
    assert "minggu: 2026-W49" in r.output and "langkah: riset" in r.output
    assert list(tmp_path.iterdir()) == []


def test_cli_catat_memberi_tahu_panggung(tmp_path, monkeypatch):
    r = jalankan_cli(tmp_path, monkeypatch, W, "--catat")
    assert r.exit_code == 0, r.output
    ev = events.read_events(events.events_path(tmp_path))
    assert [(e["dari"], e["ke"], e["minggu"]) for e in ev] == [("Dalang", "Riset", W)]


def test_cli_catat_tidak_mencatat_bila_tak_ada_agen_yang_bekerja(tmp_path, monkeypatch):
    brief_dan_rencana(tmp_path)
    jalankan_cli(tmp_path, monkeypatch, W, "--catat")
    assert events.read_events(events.events_path(tmp_path)) == []


def test_cli_minggu_tidak_valid_gagal(tmp_path, monkeypatch):
    assert jalankan_cli(tmp_path, monkeypatch, "minggu-depan").exit_code == 1
