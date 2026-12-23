import json

from fastapi.testclient import TestClient

from dalang.board import Board
from dalang.panggung import langkah, server, tugas
from dalang.schemas import Format, Pilar, Plan, PlanItem, Status


def papan(tmp_path):
    (tmp_path / "data" / "logs").mkdir(parents=True)
    b = Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")
    items = [PlanItem(pilar=Pilar.skit, format=Format.reels_broll, judul_kerja="Video satu", tanggal_tayang="2026-12-01",
                      jam_tayang="19:00", alasan="Slot default, uji Panggung"),
             PlanItem(pilar=Pilar.lore, format=Format.poster, judul_kerja="Poster dua", tanggal_tayang="2026-12-02",
                      jam_tayang="12:00", alasan="Slot default, uji Panggung")]
    b.add_plan(Plan(minggu="2026-W49", items=items))
    for i in ("T49-01", "T49-02"):
        b.set_status(i, Status.disetujui)
    return b


def tulis(p, isi):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(isi), encoding="utf-8")


def test_tahap_maju_sesuai_berkas(tmp_path):
    b = papan(tmp_path)
    h = tugas.hitung(tmp_path, board=b)
    t1 = next(x for x in h["tugas"] if x["id"] == "T49-01")
    assert [s["state"] for s in t1["tahap"]] == ["done", "now", "todo", "todo", "todo", "todo"]

    tulis(tmp_path / "data/tasks/T49-01/kreatif.json", {"hook": "Halo", "caption": "cap"})
    tulis(tmp_path / "racik/remotion/public/T49-01/data.json", {"audio": {"narasi": "x"}, "durasi": 20, "durasi_narasi": 19})
    reel = tmp_path / "racik/output/T49-01/reel.mp4"
    reel.parent.mkdir(parents=True)
    reel.write_bytes(b"x")
    tulis(tmp_path / "data/tasks/T49-01/qa.json", {"tahap": "render", "lolos": True, "skor_qa": 5})
    b.set_status("T49-01", Status.siap_diedit)
    b.set_status("T49-01", Status.dianalisis)
    b.set_status("T49-01", Status.dirender)
    b.set_status("T49-01", Status.siap_disetujui)
    h = tugas.hitung(tmp_path, board=b)
    t1 = next(x for x in h["tugas"] if x["id"] == "T49-01")
    assert [s["state"] for s in t1["tahap"]] == ["done", "done", "done", "done", "done", "now"]
    assert t1["skor"] == 5 and t1["reel"]["url"].startswith("/media/T49-01/reel.mp4") and h["perlu_anda"] == ["T49-01"]


def test_qa_gagal_dan_format_tanpa_video(tmp_path):
    b = papan(tmp_path)
    tulis(tmp_path / "data/tasks/T49-01/qa.json", {"tahap": "render", "lolos": False, "skor_qa": 2, "masalah": ["durasi"]})
    h = tugas.hitung(tmp_path, board=b)
    t1 = next(x for x in h["tugas"] if x["id"] == "T49-01")
    assert next(s for s in t1["tahap"] if s["kunci"] == "qa")["state"] == "fail" and not any(s["state"] == "now" for s in t1["tahap"])
    t2 = next(x for x in h["tugas"] if x["id"] == "T49-02")
    assert [s["state"] for s in t2["tahap"] if s["kunci"] in ("suara", "render")] == ["na", "todo"]     # gambar: tanpa suara
    tulis(tmp_path / "data/tasks/T49-02/kreatif.json", {"caption": "cap"})       # sesudah naskah, tahap suara terlewati
    t2 = next(x for x in tugas.hitung(tmp_path, board=b)["tugas"] if x["id"] == "T49-02")
    assert [(s["kunci"], s["state"]) for s in t2["tahap"][1:4]] == [("naskah", "done"), ("suara", "done"), ("render", "now")]
    assert t2["tahap"][2]["info"] == "tidak perlu, konten gambar"


def test_endpoint_tugas_dan_media(tmp_path):
    b = papan(tmp_path)
    reel = tmp_path / "racik/output/T49-01/reel.mp4"
    reel.parent.mkdir(parents=True)
    reel.write_bytes(b"data")
    c = TestClient(server.create_app(root=tmp_path, events_file=tmp_path / "e.jsonl"))
    assert [x["id"] for x in c.get("/api/tugas").json()["tugas"]] == ["T49-01", "T49-02"]
    assert c.get("/media/T49-01/reel.mp4").content == b"data"
    assert c.get("/media/T49-02/reel.mp4").status_code == 404
    assert c.get("/media/..%2Fx/reel.mp4").status_code in (404, 422)
    assert c.get("/fonts/Lain.ttf").status_code == 404


def test_semua_konten_lintas_minggu_termasuk_yang_dibatalkan(tmp_path):
    b = papan(tmp_path)
    b.add_plan(Plan(minggu="2026-W50", items=[PlanItem(pilar=Pilar.skit, format=Format.reels_broll, judul_kerja="Video tiga",
        tanggal_tayang="2026-12-07", jam_tayang="19:00", alasan="Slot minggu depan")]))
    b.set_status("T49-02", Status.dibatalkan)
    (tmp_path / "data" / "plans").mkdir()
    (tmp_path / "data" / "plans" / "2026-W50.json").write_text(Plan(minggu="2026-W50", items=[PlanItem(pilar=Pilar.skit,
        format=Format.reels_broll, judul_kerja="Video tiga", tanggal_tayang="2026-12-07", jam_tayang="19:00",
        alasan="Slot minggu depan")]).model_dump_json(), encoding="utf-8")
    c = TestClient(server.create_app(root=tmp_path, events_file=tmp_path / "e.jsonl"))

    r = c.get("/api/konten").json()

    assert [(x["id"], x["minggu"], x["status"]) for x in r["tugas"]] == [
        ("T49-01", "2026-W49", "Disetujui"), ("T49-02", "2026-W49", "Dibatalkan"), ("T50-01", "2026-W50", "Direncanakan")]
    baru = r["tugas"][-1]
    assert baru["alasan"] == "Slot minggu depan" and baru["tahap"] and "perlu_naskah" in baru   # sama lengkapnya dengan /api/tugas
    assert r["catatan_rencana"] == {"2026-W49": [], "2026-W50": []}
    assert [x["id"] for x in c.get("/api/tugas").json()["tugas"]] == ["T50-01"]                  # Panggung tetap per minggu


def test_insights_terakhir_tampil_di_panggung(tmp_path):
    b = papan(tmp_path)
    tulis(tmp_path / "data/tasks/T49-01/insights.json", {"cuplikan": [
        {"diambil": "2026-12-02T12:00:00", "umur_jam": 5.0, "jenis": "reels", "metrik": {"reach": 10}, "like_count": 2, "comments_count": 0, "permalink": "p"},
        {"diambil": "2026-12-02T16:00:00", "umur_jam": 9.0, "jenis": "reels", "metrik": {"reach": 50, "views": 80}, "like_count": 4, "comments_count": 1,
         "permalink": "https://www.instagram.com/reel/abc/", "tidak_tersedia": {"saved": "x"}}]})
    h = tugas.hitung(tmp_path, board=b)
    satu = next(x for x in h["tugas"] if x["id"] == "T49-01")["insights"]
    assert satu["metrik"] == {"reach": 50, "views": 80} and satu["umur_jam"] == 9.0 and satu["like_count"] == 4
    assert satu["permalink"].endswith("/abc/") and "tidak_tersedia" not in satu               # hanya yang perlu ditampilkan
    assert next(x for x in h["tugas"] if x["id"] == "T49-02")["insights"] is None


def test_semua_konten_pada_papan_kosong(tmp_path):
    c = TestClient(server.create_app(root=tmp_path, events_file=tmp_path / "e.jsonl"))
    assert c.get("/api/konten").json() == {"tugas": [], "catatan_rencana": {}, "tersambung": [], "belum_didaftarkan": [], "instagram": None, "disusun": [], "bawaan": ""}


def test_minggu_yang_sedang_disusun_langsung_tampil_walau_papannya_kosong(tmp_path):
    from dalang import antrean

    antrean.antrekan("minggu", "2026-W50", tmp_path, {"riset": True})
    c = TestClient(server.create_app(root=tmp_path, events_file=tmp_path / "e.jsonl"))
    h = c.get("/api/tugas").json()
    assert (h["minggu"], h["tugas"]) == ("2026-W50", [])
    assert (h["pekerjaan_minggu"]["jenis"], h["pekerjaan_minggu"]["status"]) == ("minggu", "antre")
    semua = c.get("/api/konten").json()
    assert (semua["disusun"], semua["bawaan"]) == (["2026-W50"], "2026-W50")


def test_langkah_mode_animasi_tidak_butuh_footage(tmp_path):
    b = papan(tmp_path)
    tulis(tmp_path / "racik/remotion/public/T49-01/data.json", {"alur": "animasi"})
    s = {x["judul"]: x for x in langkah.hitung(tmp_path, board=b)["langkah"]}
    assert s["Footage stok (opsional)"]["status"] == "selesai"
