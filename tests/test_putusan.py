import pytest
from fastapi.testclient import TestClient

from dalang import events
from dalang.board import Board, BoardError
from dalang.panggung import server
from dalang.schemas import Format, Pilar, Plan, PlanItem, Status

JUDUL = {"X-Panggung": "1"}


def siapkan(tmp_path, **kw):
    (tmp_path / "data" / "logs").mkdir(parents=True)
    b = Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")
    items = [PlanItem(pilar=Pilar.skit, format=Format.reels_broll, judul_kerja=f"Video nomor {i}", tanggal_tayang=f"2026-12-0{i}",
                      jam_tayang="19:00", alasan="Slot default, uji putusan") for i in (1, 2)]
    b.add_plan(Plan(minggu="2026-W49", items=items))
    c = TestClient(server.create_app(root=tmp_path, events_file=tmp_path / "data" / "logs" / "events.jsonl",
                                     host_boleh=("testserver", "localhost"), **kw))
    return b, c


def ke_siap_disetujui(b, i="T49-01"):
    for s in (Status.disetujui, Status.siap_diedit, Status.dianalisis, Status.dirender, Status.siap_disetujui):
        b.set_status(i, s)


def test_setujui_rencana_seminggu(tmp_path):
    b, c = siapkan(tmp_path)
    isi = {"jenis": "rencana", "minggu": "2026-W49",
           "keputusan": [{"id": i, "putusan": "setuju"} for i in ("T49-01", "T49-02")]}
    r = c.post("/api/putusan", json=isi, headers=JUDUL)
    assert r.status_code == 200 and {t.status for t in b.list()} == {Status.disetujui}
    assert c.post("/api/putusan", json=isi, headers=JUDUL).status_code == 409


def test_setuju_dan_revisi_tayang(tmp_path):
    b, c = siapkan(tmp_path)
    ke_siap_disetujui(b, "T49-01")
    ke_siap_disetujui(b, "T49-02")
    tanpa = c.post("/api/putusan", json={"jenis": "tayang", "id": "T49-02", "putusan": "revisi"}, headers=JUDUL)
    assert tanpa.status_code == 409 and "catatan" in tanpa.json()["detail"] and b.get("T49-02").status == Status.siap_disetujui
    assert c.post("/api/putusan", json={"jenis": "tayang", "id": "T49-01", "putusan": "setuju"}, headers=JUDUL).status_code == 200
    assert c.post("/api/putusan", json={"jenis": "tayang", "id": "T49-02", "putusan": "revisi", "catatan": "hook kurang kuat"},
                  headers=JUDUL).status_code == 200
    assert b.get("T49-01").status == Status.terjadwal and b.get("T49-02").status == Status.revisi_edit
    assert "hook kurang kuat" in b.get("T49-02").catatan
    ev = [(e["dari"], e["ke"]) for e in events.read_events(tmp_path / "data" / "logs" / "events.jsonl")]
    assert ev[-2:] == [("Admin", "Unggah"), ("Admin", "Racik")]
    ulang = c.post("/api/putusan", json={"jenis": "tayang", "id": "T49-01", "putusan": "setuju"}, headers=JUDUL)
    assert ulang.status_code == 409


def test_keputusan_lewat_web_menghapus_peminta_dari_chat(tmp_path):
    """Sesudah admin bertindak di web, hasil berikutnya dikirim ke semua bot, bukan hanya peminta lama."""
    from dalang import asal

    b, c = siapkan(tmp_path)
    ke_siap_disetujui(b)
    asal.catat(tmp_path, "T49-01", "discord")
    asal.catat(tmp_path, "T49-02", "telegram")
    c.post("/api/putusan", json={"jenis": "tayang", "id": "T49-01", "putusan": "setuju"}, headers=JUDUL)
    assert asal.baca(tmp_path) == {"T49-02": "telegram"}


def test_tarik_dari_jadwal_selama_belum_tayang(tmp_path):
    b, _ = siapkan(tmp_path)
    ke_siap_disetujui(b)
    b.set_status("T49-01", Status.terjadwal)
    b.set_status("T49-01", Status.revisi_edit, note="revisi operator: profil kurang tepat", actor="operator")
    assert b.get("T49-01").status == Status.revisi_edit
    e = events.read_events(tmp_path / "data" / "logs" / "events.jsonl")[-1]
    assert (e["dari"], e["ke"]) == ("Admin", "Racik")                      # keputusan manusia, bukan penolakan QA
    b.set_status("T49-01", Status.dianalisis)                              # jalur produksi ulang terbuka


def test_tarik_dari_jadwal_ditolak_bila_sudah_diunggah(tmp_path):
    b, _ = siapkan(tmp_path)
    ke_siap_disetujui(b)
    b.set_status("T49-01", Status.terjadwal, ig_media_id="17900000000000000")
    with pytest.raises(BoardError, match="sudah diunggah"):
        b.set_status("T49-01", Status.revisi_edit)
    b.set_status("T49-01", Status.tayang)
    with pytest.raises(BoardError):
        b.set_status("T49-01", Status.revisi_edit)


def test_putusan_ditolak_dari_luar(tmp_path):
    b, c = siapkan(tmp_path)
    ke_siap_disetujui(b)
    isi = {"jenis": "tayang", "id": "T49-01", "putusan": "setuju"}
    assert c.post("/api/putusan", json=isi).status_code == 403                                             # tanpa header
    assert c.post("/api/putusan", json=isi, headers={**JUDUL, "Origin": "https://jahat.example"}).status_code == 403
    assert c.post("/api/putusan", json=isi, headers={**JUDUL, "Host": "jahat.example"}).status_code == 403  # DNS rebinding
    assert c.post("/api/putusan", content="x", headers={**JUDUL, "Content-Type": "text/plain"}).status_code == 415
    assert c.post("/api/putusan", json={"jenis": "tayang"}, headers=JUDUL).status_code == 422
    assert b.get("T49-01").status == Status.siap_disetujui


def test_putusan_nonaktif_saat_replay(tmp_path):
    b, c = siapkan(tmp_path, replay=[])
    ke_siap_disetujui(b)
    assert c.post("/api/putusan", json={"jenis": "tayang", "id": "T49-01", "putusan": "setuju"}, headers=JUDUL).status_code == 409
    assert b.get("T49-01").status == Status.siap_disetujui


def test_kejadian_per_minggu_dan_thumb_tanpa_reel(tmp_path):
    _, c = siapkan(tmp_path)
    r = c.get("/api/kejadian", params={"minggu": "2026-W49"}).json()
    assert r and all(e["minggu"] == "2026-W49" or e["id_tugas"].startswith("T49") for e in r)
    assert c.get("/api/kejadian", params={"minggu": "../x"}).status_code == 422
    assert c.get("/media/T49-01/thumb.jpg").status_code == 404
