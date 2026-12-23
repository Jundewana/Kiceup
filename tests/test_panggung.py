import json
from datetime import datetime

import pytest

from dalang import events
from dalang.board import Board
from dalang.panggung import langkah, server
from dalang.schemas import Format, Pilar, Plan, PlanItem, Status


def plan(n=2, minggu="2026-W49", daftar=None):
    return Plan(minggu=minggu, items=[PlanItem(pilar=Pilar.skit, format=Format.reels_broll if i == 0 else Format.poster,
                judul_kerja=f"Konten nomor {i}", tanggal_tayang=f"2026-12-0{i + 1}", jam_tayang="19:00",
                alasan="Slot default, uji eval") for i in range(n)], daftar_footage_dicari=daftar or [])


def test_emit_baca_dan_filter(tmp_path):
    p = tmp_path / "e.jsonl"
    events.emit("Riset", "Perencana", "brief selesai", minggu="2026-W49", path=p)
    events.emit("Admin", "Kreatif", "T50-01 → Disetujui", "T50-01", path=p)
    assert len(events.read_events(p)) == 2
    assert [e["aksi"] for e in events.read_events(p, "2026-W49")] == ["brief selesai"]
    assert [e["id_tugas"] for e in events.read_events(p, "2026-W50")] == ["T50-01"]    # cocok lewat awalan ID
    with pytest.raises(ValueError):
        events.emit("Siapa", "Riset", "x", path=p)


def test_baris_rusak_dilewati(tmp_path):
    p = tmp_path / "e.jsonl"
    events.emit("Riset", "Perencana", "ok", path=p)
    with open(p, "a", encoding="utf-8") as f:
        f.write("{bukan json\n\n")
    assert len(events.read_events(p)) == 1


def test_gagal_menulis_tidak_menjatuhkan(tmp_path, capsys):
    blok = tmp_path / "file"
    blok.write_text("x")                                   # path induk berupa file → mkdir gagal
    assert events.emit("Riset", "Perencana", "x", path=blok / "e.jsonl") is None
    assert "peringatan" in capsys.readouterr().err


def test_board_menulis_kejadian(tmp_path):
    b = Board(tmp_path / "b.csv", tmp_path / "logs" / "board.log")
    b.add_plan(plan())
    b.set_status("T49-01", Status.disetujui, actor="admin")
    ev = events.read_events(tmp_path / "logs" / "events.jsonl")
    assert [(e["dari"], e["ke"]) for e in ev] == [("Perencana", "Admin"), ("Perencana", "Admin"), ("Admin", "Kreatif")]
    assert ev[-1]["id_tugas"] == "T49-01" and ev[-1]["minggu"] == "2026-W49"
    b.set_status("T49-01", Status.disetujui)               # status sama → tidak ada kejadian baru
    assert len(events.read_events(tmp_path / "logs" / "events.jsonl")) == 3


def test_revisi_dari_persetujuan_tayang_dicatat_dari_admin(tmp_path):
    b = Board(tmp_path / "b.csv", tmp_path / "logs" / "board.log")
    b.add_plan(plan())
    alur = (Status.disetujui, Status.siap_diedit, Status.dianalisis, Status.dirender)
    for s in alur:
        b.set_status("T49-01", s)
    b.set_status("T49-01", Status.revisi_edit)             # ditolak QA
    b.set_status("T49-01", Status.dirender)
    b.set_status("T49-01", Status.siap_disetujui)
    b.set_status("T49-01", Status.revisi_edit)             # diminta admin saat persetujuan tayang
    ev = events.read_events(tmp_path / "logs" / "events.jsonl")
    revisi = [(e["dari"], e["ke"]) for e in ev if e["aksi"].endswith("Revisi edit")]
    assert revisi == [("QA", "Racik"), ("Admin", "Racik")]


def test_export_timeline(tmp_path):
    p = tmp_path / "e.jsonl"
    events.emit("Riset", "Perencana", "a", "T49-01", "2026-W49", path=p, ts=datetime(2026, 12, 7, 8, 0, 0))
    events.emit("Perencana", "Admin", "b", "T49-01", "2026-W49", path=p, ts=datetime(2026, 12, 7, 8, 20, 0))
    tl = events.export_timeline("2026-W49", p)
    assert tl["durasi_detik"] == 1200 and tl["kejadian"][1] == {"detik": 1200.0, "jam": "08:20", "agen_dari": "Perencana",
                                                                  "agen_ke": "Admin", "label": "b", "id_tugas": "T49-01"}
    assert events.export_timeline("2026-W10", p)["kejadian"] == []


def test_impor_board_log_idempoten(tmp_path):
    log = tmp_path / "board.log"
    log.write_text("2026-11-27 16:01:16  T49-01 DIBUAT status=Direncanakan pilar=skit format=reels_broll\n"
                   "2026-11-30 09:00:00  T49-01 Direncanakan → Disetujui oleh=admin(telegram) catatan='x'\n"
                   "baris tidak relevan\n", encoding="utf-8")
    out = tmp_path / "e.jsonl"
    assert events.impor_board_log(log, {"T49-01": "2026-W49"}, out=out) == 2
    assert events.impor_board_log(log, {"T49-01": "2026-W49"}, out=out) == 0
    ev = events.read_events(out, "2026-W49")
    assert ev[1]["dari"] == "Admin" and ev[1]["ke"] == "Kreatif"


def test_jadwal_replay_dan_kecepatan():
    ev = [{"ts": "2026-12-07T08:00:00"}, {"ts": "2026-12-07T08:01:00"}, {"ts": "2026-12-07T20:00:00"}]
    j = server.jadwal_replay(ev, 60)
    assert [round(d, 2) for d, _ in j] == [0.0, 1.0, server.MAKS_TUNGGU]          # 12 jam / 60 = 720 dtk → dibatasi
    assert server.parse_kecepatan("60x") == 60 and server.parse_kecepatan("2.5") == 2.5
    for bad in ("", "0x", "abc"):
        with pytest.raises(ValueError):
            server.parse_kecepatan(bad)


def _root(tmp_path):
    (tmp_path / "data" / "briefs").mkdir(parents=True)
    (tmp_path / "config").mkdir()
    (tmp_path / "footage").mkdir()
    (tmp_path / "footage" / "INDEX.csv").write_text("file,deskripsi,tag,durasi_detik,orientasi\n", encoding="utf-8")
    (tmp_path / "config" / "akun.yaml").write_text("rental_services: []\n", encoding="utf-8")
    return Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")


def status_map(res):
    return {s["no"]: s["status"] for s in res["langkah"]}


def test_langkah_awal_riset_dulu(tmp_path):
    b = _root(tmp_path)
    r = langkah.hitung(tmp_path, "2026-W49", b)
    assert status_map(r)[1] == "sekarang" and r["langkah"][0]["perintah"] == "/riset 2026-W49"
    assert sum(s["status"] == "sekarang" for s in r["langkah"]) == 1


def test_langkah_menunggu_persetujuan_anda(tmp_path):
    b = _root(tmp_path)
    b.add_plan(plan())
    r = langkah.hitung(tmp_path, "2026-W49", b)
    sk = status_map(r)
    assert sk[1] == sk[2] == sk[3] == "selesai" and sk[4] == "sekarang"   # papan berisi → riset & rencana pasti sudah ada
    assert [s for s in r["langkah"] if s["no"] == 4][0]["pelaku"] == "anda"


def test_langkah_footage_kurang_setelah_disetujui(tmp_path):
    b = _root(tmp_path)
    daftar = [{"untuk_item": [0], "kata_kunci_en": ["motorcycle riding"], "durasi_detik": 10, "orientasi": "9:16", "jumlah_klip": 4}]
    b.add_plan(plan(daftar=daftar))
    for t in b.list():
        b.set_status(t.id, Status.disetujui)
    (tmp_path / "data" / "plans").mkdir()
    (tmp_path / "data" / "plans" / "2026-W49.json").write_text(plan(daftar=daftar).model_dump_json(), encoding="utf-8")
    r = langkah.hitung(tmp_path, "2026-W49", b)
    sk = status_map(r)
    assert sk[4] == "selesai"
    five = [s for s in r["langkah"] if s["no"] == 5][0]
    assert "0/3" in five["detail"] and five["pelaku"] == "anda"
    assert [s["pelaku"] for s in r["langkah"] if s["no"] in (10, 11)] == ["belum_dibuat"] * 2
    assert [s["pelaku"] for s in r["langkah"] if s["no"] == 9] == ["anda"]                     # tonton & putuskan hasil render
    assert [s["pelaku"] for s in r["langkah"] if s["no"] in (6, 8)] == ["agen", "agen"]       # Kreatif dan QA sudah nyata


def test_langkah_footage_tidak_diminta_bila_mode_produksi_animasi_walau_belum_ada_video(tmp_path):
    """Minggu baru belum punya video animasi, tetapi keputusan operator (config/produksi.yaml) sudah animasi: footage bukan tugas Anda."""
    b = _root(tmp_path)
    (tmp_path / "config" / "produksi.yaml").write_text("mode_video: animasi\n", encoding="utf-8")
    daftar = [{"untuk_item": [0], "kata_kunci_en": ["motorcycle riding"], "durasi_detik": 10, "orientasi": "9:16", "jumlah_klip": 4}]
    b.add_plan(plan(daftar=daftar))
    for t in b.list():
        b.set_status(t.id, Status.disetujui)
    (tmp_path / "data" / "plans").mkdir()
    (tmp_path / "data" / "plans" / "2026-W49.json").write_text(plan(daftar=daftar).model_dump_json(), encoding="utf-8")
    r = langkah.hitung(tmp_path, "2026-W49", b)
    lima = [s for s in r["langkah"] if s["no"] == 5][0]
    assert lima["status"] == "selesai" and "tidak diperlukan" in lima["detail"]
    assert [s for s in r["langkah"] if s["status"] == "sekarang"][0]["no"] != 5            # bukan "Giliran Anda"


def test_jalur_lama_dari_konten_yang_diarsipkan_tidak_digambar(tmp_path):
    log = tmp_path / "board.log"
    ev = [{"ts": "2026-12-02T11:00:00", "id_tugas": "", "aksi": "lama-minggu"},
          {"ts": "2026-12-02T11:01:00", "id_tugas": "T51-01", "aksi": "lama-konten"},
          {"ts": "2026-12-08T15:39:00", "id_tugas": "T51-01", "aksi": "baru"}]
    nama = lambda: [e["aksi"] for e in events.tanpa_yang_diarsipkan(ev, log, "2026-W51")]  # noqa: E731
    assert len(nama()) == 3                                                          # tanpa log: apa adanya
    arsip = "2026-12-08 10:08:20  T51-01 DIARSIPKAN dari status Terjadwal: 2026-W51 oleh admin(panggung) → x\n"
    log.write_text(arsip, encoding="utf-8")
    assert nama() == ["baru"]
    log.write_text(arsip.replace(": 2026-W51 oleh", ": T51-01 oleh"), encoding="utf-8")     # hanya satu konten
    assert nama() == ["lama-minggu", "baru"]
    log.write_text(arsip + "2026-12-08 11:00:00  T51-01 DIPULIHKAN status=Terjadwal: 2026-W51 oleh admin(panggung)\n", encoding="utf-8")
    assert len(nama()) == 3


def test_tentang_hanya_mengambil_uji_penuh_terakhir(tmp_path):
    from dalang.panggung import tentang

    d = tmp_path / "evals" / "qa"
    (d / "kasus").mkdir(parents=True)
    for i in range(10):
        (d / "kasus" / f"{i:02d}.yaml").write_text("x: 1", encoding="utf-8")
    (d / "skor.csv").write_text("tanggal,label,skor_rata,n_kasus\n2026-12-01 10:00,penuh,97.4,10\n2026-12-02 10:00,sebagian,100.0,3\n"
                                "2026-12-03 10:00,holdout-x,99.0,10\n2026-12-04 10:00,x-terpotong,45.0,10\n", encoding="utf-8")
    r = tentang.ringkas(tmp_path)
    qa = next(e for e in r["eval"] if e["agen"] == "qa")
    assert (qa["skor"], qa["tanggal"], qa["diukur"]) == (97.4, "2026-12-01", 10)
    assert next(e for e in r["eval"] if e["agen"] == "riset")["skor"] is None and r["konten"] == 0
    assert r["pelajaran"] == {"aktif": 0, "usulan": 0}
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "pelajaran.yaml").write_text(
        "pelajaran:\n- {id: P1, agen: racik, teks: a, status: aktif}\n- {id: P2, agen: riset, teks: b, status: aktif}\n"
        "- {id: P3, agen: kreatif, teks: c, status: usulan}\n", encoding="utf-8")
    assert tentang.ringkas(tmp_path)["pelajaran"] == {"aktif": 1, "usulan": 1}     # Riset belum membaca pelajaran


def test_api_endpoints(tmp_path):
    from fastapi.testclient import TestClient

    _root(tmp_path)
    ep = tmp_path / "data" / "logs" / "events.jsonl"
    events.emit("Riset", "Perencana", "brief selesai", minggu="2026-W49", path=ep)
    c = TestClient(server.create_app(root=tmp_path, dist=tmp_path / "tanpa_dist"))
    assert c.get("/api/info").json()["mode"] == "live"
    assert c.get("/api/info").json()["tokoh"]["Riset"]["nama"] == "Anoman"
    assert c.get("/api/terakhir?n=5").json()[0]["aksi"] == "brief selesai"
    assert c.get("/api/timeline?minggu=2026-W49").json()["kejadian"][0]["agen_ke"] == "Perencana"
    assert "belum dibangun" in c.get("/").text                 # tanpa dist: petunjuk build, bukan galat
    assert c.get("/api/langkah?minggu=2026-W49").json()["langkah"][0]["judul"].startswith("Riset")
    assert c.get("/fonts/lain.ttf").status_code == 404


def test_replay_menyajikan_semua_kejadian(tmp_path):
    from fastapi.testclient import TestClient

    ev = [{"ts": "2026-12-07T08:00:00", "dari": "Riset", "ke": "Perencana", "aksi": "a", "id_tugas": "", "minggu": "W"},
          {"ts": "2026-12-07T08:00:30", "dari": "Perencana", "ke": "Admin", "aksi": "b", "id_tugas": "", "minggu": "W"}]
    c = TestClient(server.create_app(root=tmp_path, replay=ev, kecepatan=100000, mode_label="replay"))
    body = c.get("/events").text
    assert body.count('"dari"') == 2 and "event: selesai" in body


def test_kejadian_konten_gambar_ditandai(tmp_path):
    from fastapi.testclient import TestClient

    b = _root(tmp_path)
    b.add_plan(plan())                                      # T49-01 reels_broll, T49-02 poster
    ep = tmp_path / "data" / "logs" / "events.jsonl"
    for i in ("T49-01", "T49-02"):
        events.emit("QA", "Admin", f"{i} lolos QA render (skor 5)", i, path=ep)
    c = TestClient(server.create_app(root=tmp_path, dist=tmp_path / "tanpa_dist"))
    for url in ("/api/terakhir?n=50", "/api/kejadian?minggu=2026-W49"):
        assert {(e["id_tugas"], e.get("gambar", False)) for e in c.get(url).json()} == {("T49-01", False), ("T49-02", True)}
    ulang = TestClient(server.create_app(root=tmp_path, replay=events.read_events(ep), kecepatan=100000, mode_label="replay"))
    baris = [json.loads(x[6:]) for x in ulang.get("/events").text.splitlines() if x.startswith("data: {\"")]
    assert baris and all(e.get("gambar", False) == (e["id_tugas"] == "T49-02") for e in baris)
    assert '"gambar"' not in ep.read_text(encoding="utf-8")                              # log di disk tidak diubah


def test_menyajikan_dist_bila_ada_dan_cadangan_bila_tidak(tmp_path):
    from fastapi.testclient import TestClient

    _root(tmp_path)
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>REACT-FLOW-BUILD</html>", encoding="utf-8")
    (dist / "assets" / "a.js").write_text("console.log(1)", encoding="utf-8")
    c = TestClient(server.create_app(root=tmp_path, dist=dist))
    assert "REACT-FLOW-BUILD" in c.get("/").text and c.get("/assets/a.js").status_code == 200
    c2 = TestClient(server.create_app(root=tmp_path, dist=tmp_path / "tidak_ada"))
    assert "belum dibangun" in c2.get("/").text           # dist tidak ada → petunjuk build
