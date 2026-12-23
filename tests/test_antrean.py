"""Pekerja otomatis jalur cepat: tulis ulang rencana (Kresna) dan naskah (Cepot → Yudistira), dengan agen tiruan."""

import json
import time

import pytest
from fastapi.testclient import TestClient
from test_plan import siapkan, tujuh

from dalang import antrean, events, persetujuan
from dalang.board import Board
from dalang.panggung import server, tugas as tugas_mod
from dalang.schemas import Status

W = "2026-W49"
JUDUL = {"X-Panggung": "1"}


def papan(tmp_path):
    return Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")


def tulis_json(p, d):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d), encoding="utf-8")


def minggu(tmp_path):
    b = papan(tmp_path)
    b.add_plan(siapkan(tmp_path, tujuh()))
    return b


def baca_json(p):
    return json.loads(p.read_text(encoding="utf-8"))


def rencana_file(tmp_path):
    return tmp_path / "data" / "plans" / f"{W}.json"


# ------------------------------------------------------------ naskah
class Agen:
    """`dalang kreatif` / `dalang qa` tiruan. qa = daftar lolos per panggilan; gagal = perintah → keluaran galat."""

    def __init__(self, root, qa=(), gagal=None):
        self.root, self.qa, self.gagal, self.jalan = root, list(qa), gagal or {}, []

    def __call__(self, args):
        nama, tid = args[1], args[2]
        self.jalan.append(" ".join([nama, *args[2:]]))
        if nama in self.gagal:
            return False, self.gagal[nama]
        d = self.root / "data" / "tasks" / tid
        if nama == "kreatif":
            tulis_json(d / "kreatif.json", {"hook": "Halo?", "struktur": [{"durasi_detik": 3}]})
        if nama == "qa":
            lolos = self.qa.pop(0) if self.qa else True
            tulis_json(d / "qa.json", {"lolos": lolos, "tahap": "naskah", "skor_qa": 5 if lolos else 2,
                                       "masalah": [] if lolos else ["klaim tak terverifikasi: unit prima"]})
        return True, "ok"


def disetujui(tmp_path, *nomor):
    b = minggu(tmp_path)
    persetujuan.putuskan_rencana(b, W, [{"id": f"T49-0{i}", "putusan": "setuju"} for i in nomor], "Panggung")
    return b


def kerjakan(tmp_path, agen=None, claude=None):
    antrean.kerjakan_antrean(tmp_path, claude=claude or (lambda *a: pytest.fail("Claude tidak boleh dipanggil")),
                             perintah=agen or (lambda a: pytest.fail("perintah tidak boleh dijalankan")))


def test_naskah_ditulis_lalu_diperiksa(tmp_path):
    disetujui(tmp_path, 1)
    antrean.antrekan("naskah", "T49-01", tmp_path)
    agen = Agen(tmp_path)
    kerjakan(tmp_path, agen)
    assert agen.jalan == ["kreatif T49-01", "qa T49-01"]
    j = antrean.keadaan("naskah-T49-01", tmp_path)
    assert (j["status"], j["minggu"]) == ("selesai", W)
    assert not (tmp_path / "data" / "logs" / "antrean.lock").exists()


def test_naskah_ditolak_qa_direvisi_sekali(tmp_path):
    disetujui(tmp_path, 1)
    antrean.antrekan("naskah", "T49-01", tmp_path)
    agen = Agen(tmp_path, qa=[False, True])
    kerjakan(tmp_path, agen)
    assert agen.jalan == ["kreatif T49-01", "qa T49-01", "kreatif T49-01 --revisi", "qa T49-01"]
    assert antrean.keadaan("naskah-T49-01", tmp_path)["status"] == "selesai"


def test_naskah_tetap_ditolak_menjadi_gagal_di_yudistira(tmp_path):
    disetujui(tmp_path, 1)
    antrean.antrekan("naskah", "T49-01", tmp_path)
    kerjakan(tmp_path, Agen(tmp_path, qa=[False, False]))
    j = antrean.keadaan("naskah-T49-01", tmp_path)
    assert (j["status"], j["simpul"]) == ("gagal", "QA")
    assert "unit prima" in j["pesan"]


def test_naskah_yang_sudah_ada_tidak_ditulis_ulang(tmp_path):
    disetujui(tmp_path, 1)
    tulis_json(tmp_path / "data" / "tasks" / "T49-01" / "kreatif.json", {"hook": "Lama?"})
    antrean.antrekan("naskah", "T49-01", tmp_path)
    agen = Agen(tmp_path)
    kerjakan(tmp_path, agen)
    assert agen.jalan == ["qa T49-01"]


def test_api_habis_menjadi_gagal_di_cepot_dan_antrean_lanjut(tmp_path):
    disetujui(tmp_path, 1, 2)
    antrean.antrekan("naskah", "T49-01", tmp_path)
    antrean.antrekan("naskah", "T49-02", tmp_path)

    class SatuGagal(Agen):
        def __call__(self, args):
            if args[1] == "kreatif" and args[2] == "T49-01":
                return False, "Traceback ...\nT49-01: GAGAL — kuota model habis"
            return super().__call__(args)

    kerjakan(tmp_path, SatuGagal(tmp_path))
    a, b = antrean.keadaan("naskah-T49-01", tmp_path), antrean.keadaan("naskah-T49-02", tmp_path)
    assert (a["status"], a["simpul"]) == ("gagal", "Kreatif") and "kuota model habis" in a["pesan"]
    assert b["status"] == "selesai"


@pytest.mark.parametrize("sasaran", ["T49-02", "T49-99", "../x"])
def test_naskah_hanya_untuk_konten_yang_disetujui(tmp_path, sasaran):
    disetujui(tmp_path, 1)
    with pytest.raises(antrean.AntreanGagal):
        antrean.antrekan("naskah", sasaran, tmp_path)


def test_permintaan_ganda_tidak_menggandakan(tmp_path):
    disetujui(tmp_path, 1)
    a = antrean.antrekan("naskah", "T49-01", tmp_path)
    assert antrean.antrekan("naskah", "T49-01", tmp_path)["diminta"] == a["diminta"]


def test_pekerja_mati_dilaporkan_gagal(tmp_path):
    disetujui(tmp_path, 1)
    antrean.antrekan("naskah", "T49-01", tmp_path)
    assert antrean.keadaan("naskah-T49-01", tmp_path)["status"] == "antre"
    assert antrean.keadaan("naskah-T49-01", tmp_path, kini=time.time() + 120)["status"] == "gagal"


# ------------------------------------------------------------ revisi rencana
def minta_revisi(tmp_path):
    b = minggu(tmp_path)
    persetujuan.putuskan_rencana(b, W, [{"id": "T49-01", "putusan": "setuju"},
                                        {"id": "T49-02", "putusan": "revisi", "catatan": "jadikan cerita sehari-hari"}], "Panggung")
    return b


class Kresna:
    def __init__(self, root, *aksi):
        self.root, self.aksi, self.prompt = root, list(aksi), []

    def __call__(self, prompt, sasaran, sesi):
        self.prompt.append(prompt)
        a = self.aksi.pop(0)
        return (a(self.root) if callable(a) else a), "sesi-1"


def ubah_item(i, **isi):
    def a(root):
        d = baca_json(rencana_file(root))
        d["items"][i].update(isi)
        tulis_json(rencana_file(root), d)
        return "Sudah ditulis ulang."

    return a


def test_rencana_ditulis_ulang_lalu_kembali_menunggu(tmp_path):
    b = minta_revisi(tmp_path)
    antrean.antrekan("rencana", W, tmp_path)
    k = Kresna(tmp_path, ubah_item(1, judul_kerja="Cerita pekerja proyek"))
    kerjakan(tmp_path, claude=k)
    t = b.get("T49-02")
    assert (t.status, t.judul_kerja) == (Status.direncanakan, "Cerita pekerja proyek")
    assert b.get("T49-01").status == Status.disetujui
    assert "item 1 = T49-02: jadikan cerita sehari-hari" in k.prompt[0] and f"data/plans/{W}.json" in k.prompt[0]
    assert antrean.keadaan(f"rencana-{W}", tmp_path)["status"] == "selesai"


def test_kesalahan_rencana_dikirim_balik_ke_kresna(tmp_path):
    b = minta_revisi(tmp_path)
    antrean.antrekan("rencana", W, tmp_path)
    k = Kresna(tmp_path, ubah_item(0, judul_kerja="Menyentuh yang lain"),
               lambda r: (ubah_item(0, judul_kerja="Konten nomor 0")(r), ubah_item(1, judul_kerja="Cerita baru")(r))[1])
    kerjakan(tmp_path, claude=k)
    assert "item 0" in k.prompt[1] and b.get("T49-02").judul_kerja == "Cerita baru"


@pytest.mark.parametrize("aksi, pesan", [
    (["TIDAK BISA: catatan meminta harga"], "meminta harga"),
    (["Sudah.", ], "tidak mengubah"),
    ([ubah_item(0, judul_kerja="Salah terus")] * 3, "item 0"),
])
def test_rencana_gagal_mengembalikan_berkas(tmp_path, aksi, pesan):
    b = minta_revisi(tmp_path)
    sebelum = rencana_file(tmp_path).read_bytes()
    antrean.antrekan("rencana", W, tmp_path)
    kerjakan(tmp_path, claude=Kresna(tmp_path, *aksi))
    j = antrean.keadaan(f"rencana-{W}", tmp_path)
    assert j["status"] == "gagal" and pesan in j["pesan"] and j["simpul"] == "Perencana"
    assert rencana_file(tmp_path).read_bytes() == sebelum
    assert b.get("T49-02").status == Status.revisi_rencana


def test_rencana_tanpa_revisi_ditolak(tmp_path):
    minggu(tmp_path)
    with pytest.raises(antrean.AntreanGagal):
        antrean.antrekan("rencana", W, tmp_path)


def test_izin_kresna_hanya_berkas_rencana(tmp_path):
    cmd = antrean.perintah_kresna("claude", W, None, "sonnet")
    teks = " ".join(cmd)
    assert "--restricted" in cmd and "--safe-mode" in cmd
    assert cmd[cmd.index("--tools") + 1] == "Read,Glob,Grep,Edit"
    assert [x for x in cmd if x.startswith(("Edit(", "Write("))] == [f"Edit(./data/plans/{W}.json)"]
    assert "Read(./.env)" in teks and "Bash" not in teks


# ------------------------------------------------------------ Panggung
def klien(tmp_path, dipanggil, otomatis=True):
    return TestClient(server.create_app(root=tmp_path, events_file=events.events_path(tmp_path), otomatis=otomatis,
                                        host_boleh=("testserver", "localhost"), pekerja=lambda r: dipanggil.append("video"),
                                        pekerja_cepat=lambda r: dipanggil.append("cepat")))


def putuskan(c, *keputusan):
    return c.post("/api/putusan", json={"jenis": "rencana", "minggu": W, "keputusan": list(keputusan)}, headers=JUDUL)


def test_keputusan_di_panggung_langsung_membagi_pekerjaan(tmp_path):
    minggu(tmp_path)
    dipanggil = []
    r = putuskan(klien(tmp_path, dipanggil), {"id": "T49-01", "putusan": "setuju"},
                 {"id": "T49-02", "putusan": "revisi", "catatan": "ganti"}, {"id": "T49-03", "putusan": "batal"})
    assert r.status_code == 200, r.text
    assert sorted(j["kunci"] for j in antrean.semua(tmp_path)) == [f"naskah-T49-01", f"rencana-{W}"]
    assert dipanggil == ["cepat"]


def test_tanpa_otomatis_hanya_mencatat(tmp_path):
    minggu(tmp_path)
    dipanggil = []
    assert putuskan(klien(tmp_path, dipanggil, otomatis=False), {"id": "T49-01", "putusan": "setuju"}).status_code == 200
    assert antrean.semua(tmp_path) == [] and dipanggil == []


def test_tombol_kerja(tmp_path):
    disetujui(tmp_path, 1)
    dipanggil = []
    c = klien(tmp_path, dipanggil)
    assert c.post("/api/kerja", json={"jenis": "naskah", "id": "T49-01"}, headers=JUDUL).status_code == 200
    assert dipanggil == ["cepat"]
    assert c.post("/api/kerja", json={"jenis": "naskah", "id": "T49-02"}, headers=JUDUL).status_code == 409
    assert c.post("/api/kerja", json={"jenis": "hapus", "id": "T49-01"}, headers=JUDUL).status_code == 422
    assert c.post("/api/kerja", json={"jenis": "naskah", "id": "T49-01"}).status_code == 403
    assert klien(tmp_path, [], otomatis=False).post("/api/kerja", json={"jenis": "naskah", "id": "T49-01"},
                                                     headers=JUDUL).status_code == 409


def test_panggung_tahu_apa_yang_belum_dan_sedang_dikerjakan(tmp_path):
    disetujui(tmp_path, 1, 2)
    d = tmp_path / "data" / "tasks" / "T49-02"
    tulis_json(d / "kreatif.json", {"hook": "x"})
    tulis_json(d / "qa.json", {"lolos": True, "tahap": "naskah", "skor_qa": 5})
    antrean.antrekan("naskah", "T49-01", tmp_path)
    per_id = {t["id"]: t for t in tugas_mod.hitung(tmp_path, W)["tugas"]}
    a, b, c = per_id["T49-01"], per_id["T49-02"], per_id["T49-03"]
    assert (a["perlu_naskah"], a["siap_video"], a["pekerjaan"]["status"]) == (True, False, "antre")
    assert (b["perlu_naskah"], b["siap_video"], b["pekerjaan"]) == (False, True, None)
    assert (c["perlu_naskah"], c["siap_video"]) == (False, False)                      # belum disetujui
    assert tugas_mod.hitung(tmp_path, W)["pekerjaan_rencana"] is None


# ------------------------------------------------------------ susun minggu dari chat (Riset → Perencana → papan)
import yaml
from test_plan import BRIEF, mode

from dalang import plan as plan_mod


class Susun:
    """Claude dan perintah tiruan untuk pekerjaan `minggu`: Claude menulis brief atau rencana sesuai label."""

    def __init__(self, root, footage=2, salah_dulu=0):
        self.root, self.footage, self.salah_dulu = root, footage, salah_dulu
        self.panggilan, self.perintah_jalan = [], []

    def claude(self, prompt, label, sesi):
        self.panggilan.append((label, prompt))
        if label.startswith("riset:"):
            p = self.root / "data" / "briefs" / f"{W}.md"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("---\n" + yaml.safe_dump(BRIEF, allow_unicode=True) + "---\nisi\n", encoding="utf-8")
            return "Brief ditulis.", "s1"
        n = self.footage + (1 if self.salah_dulu and sum(1 for l, _ in self.panggilan if l.startswith("rencana:")) <= self.salah_dulu else 0)
        items = tujuh()
        for i in [0, 2, 4, 6][:n]:                                    # hanya reels_broll yang boleh footage asli
            items[i]["cara_produksi"] = "footage"
        tulis_json(self.root / "data" / "plans" / f"{W}.json", {"minggu": W, "items": items, "daftar_footage_dicari": []})
        return "Rencana ditulis.", "s2"

    def perintah(self, args):
        self.perintah_jalan.append(" ".join(args[1:]))
        if args[1] == "pantau":
            return True, "data pantau ditulis"
        if args[1] == "brief-cek":
            return (self.root / "data" / "briefs" / f"{W}.md").exists(), "Brief TIDAK lolos: kosong"
        if args[1] == "plan-ke-papan":
            papan(self.root).add_plan(plan_mod.load(plan_mod.plan_path(W, self.root)))
            return True, "7 tugas masuk papan"
        pytest.fail(f"perintah tak terduga: {args}")


def siap_susun(tmp_path):
    siapkan(tmp_path, tujuh(), brief=None)
    (tmp_path / "data" / "plans" / f"{W}.json").unlink()
    mode(tmp_path, "mode_video: animasi\n")
    (tmp_path / "data" / "permintaan").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "permintaan" / f"{W}.md").write_text("Dua video pakai footage asli.", encoding="utf-8")


def jalan_susun(tmp_path, s, **isi):
    antrean.antrekan("minggu", W, tmp_path, isi or {"riset": True, "footage_asli": 2})
    antrean.kerjakan_antrean(tmp_path, claude=s.claude, perintah=s.perintah)
    return antrean.keadaan(f"minggu-{W}", tmp_path)


def test_susun_minggu_riset_rencana_papan(tmp_path):
    siap_susun(tmp_path)
    s = Susun(tmp_path)
    j = jalan_susun(tmp_path, s)
    assert j["status"] == "selesai", j
    assert [l for l, _ in s.panggilan] == [f"riset:{W}", f"rencana:{W}"]
    assert s.perintah_jalan == [f"pantau {W}", f"brief-cek {W} --terapkan", f"plan-ke-papan {W}"]   # data nyata sebelum Riset
    tugas = papan(tmp_path).list(minggu=W)
    assert len(tugas) == 7 and {t.status for t in tugas} == {Status.direncanakan}
    assert sum("[produksi: footage]" in t.catatan for t in tugas) == 2
    serah = [(e["dari"], e["ke"]) for e in events.read_events(tmp_path / "data" / "logs" / "events.jsonl") if e["minggu"] == W]
    assert ("Dalang", "Riset") in serah and ("Dalang", "Perencana") in serah          # Dalang dan Anoman tampak bekerja di Panggung
    assert "Dua video pakai footage asli." in s.panggilan[1][1]                       # permintaan admin sampai ke Perencana
    assert "tepat" in s.panggilan[1][1] and "**2**" in s.panggilan[1][1]
    assert not (tmp_path / "data" / "logs" / "antrean.lock").exists()


def test_jumlah_footage_salah_diperbaiki_lalu_lolos(tmp_path):
    siap_susun(tmp_path)
    s = Susun(tmp_path, footage=2, salah_dulu=1)                  # panggilan pertama menulis 3 item footage
    j = jalan_susun(tmp_path, s)
    assert j["status"] == "selesai"
    rencana = [p for l, p in s.panggilan if l.startswith("rencana:")]
    assert len(rencana) == 2 and "tepat 2 video footage asli" in rencana[1] and "memuat 3" in rencana[1]


def test_tanpa_riset_bila_brief_sudah_ada(tmp_path):
    siap_susun(tmp_path)
    (tmp_path / "data" / "briefs").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "briefs" / f"{W}.md").write_text("---\n" + yaml.safe_dump(BRIEF, allow_unicode=True) + "---\nisi\n", encoding="utf-8")
    s = Susun(tmp_path)
    assert jalan_susun(tmp_path, s, riset=False, footage_asli=2)["status"] == "selesai"
    assert [l for l, _ in s.panggilan] == [f"rencana:{W}"]


def test_rencana_tak_lolos_gagal_dan_berkas_dipulihkan(tmp_path):
    siap_susun(tmp_path)
    s = Susun(tmp_path, footage=1)                                # selalu 1, padahal diminta 2
    j = jalan_susun(tmp_path, s)
    assert j["status"] == "gagal" and "belum lolos" in j["pesan"] and j["simpul"] == "Perencana"
    assert not (tmp_path / "data" / "plans" / f"{W}.json").exists()
    assert papan(tmp_path).list(minggu=W) == []


def test_minggu_yang_sudah_ada_di_papan_ditolak(tmp_path):
    minggu(tmp_path)
    with pytest.raises(antrean.AntreanGagal, match="sudah punya konten aktif"):
        antrean.antrekan("minggu", W, tmp_path, {"riset": True})
    with pytest.raises(antrean.AntreanGagal, match="tidak valid"):
        antrean.antrekan("minggu", "w51", tmp_path)


def test_izin_claude_riset_ke_web_tetapi_rencana_tidak():
    riset = antrean.perintah_agen("claude", f"riset:{W}", None, "sonnet")
    rencana = antrean.perintah_agen("claude", f"rencana:{W}", "abc", "sonnet")
    kresna = antrean.perintah_agen("claude", W, None, "sonnet")
    assert "WebSearch" in riset and "WebFetch" in riset and f"Edit(./data/briefs/{W}.md)" in riset
    assert "Bash" not in " ".join(riset)
    for cmd in (rencana, kresna):
        assert "WebSearch" not in cmd and "WebFetch" not in cmd and "Bash" not in " ".join(cmd)
        assert f"Edit(./data/plans/{W}.json)" in cmd
    assert rencana[-2:] == ["--resume", "abc"] and "Read(./.env)" in riset
    with pytest.raises(antrean.AntreanGagal):
        antrean.perintah_agen("claude", "riset:../../etc", None, "sonnet")
