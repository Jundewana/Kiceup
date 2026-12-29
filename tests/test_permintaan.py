"""Permintaan baru (Panggung): konten dibuat dari satu kalimat, bahan diunggah, Buat menyetujui lalu naskah → video."""
import json
import shutil
import subprocess
from datetime import date

import pytest
from fastapi.testclient import TestClient

from dalang import antrean, footage, footage_pakai, gambar, gatotkaca, konten, permintaan, revisi
from dalang import hasil as kumpulan
from dalang.board import Board
from dalang.panggung import server
from dalang.schemas import Status

HARI = date(2027, 1, 11)
TEKS = "Saya mau video promosi skit motor buat yang liburan"


@pytest.fixture
def root(tmp_path):
    f = tmp_path / "config" / "akun.yaml"
    f.parent.mkdir(parents=True)
    f.write_text((konten.ROOT / "config" / "akun.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    return tmp_path


def status(root, task_id):
    return Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").get(task_id).status


def unggah(root, task_id, nama="klip.mp4"):
    tujuan = permintaan.tujuan_bahan(task_id, nama, root)
    tujuan.write_bytes(b"video")
    return tujuan


def test_buat_memakai_slot_kosong_dan_menyimpan_kalimat_utuh(root):
    a = permintaan.buat(TEKS, "skit", "video", True, root, HARI)
    b = permintaan.buat(TEKS, "skit", "video", False, root, HARI)
    assert a.status == Status.direncanakan and a.format.value == "reels_broll" and konten.TANDA_FOOTAGE in a.catatan
    assert a.tanggal_tayang >= "2027-01-12" and (a.tanggal_tayang, a.jam_tayang) != (b.tanggal_tayang, b.jam_tayang)
    assert konten.TANDA_FOOTAGE not in b.catatan and permintaan.baca_teks(a.id, root) == TEKS


def test_judul_netral_bila_kalimatnya_memuat_klaim(root):
    t = permintaan.buat("Bupati nyuri galon!", "skit", "video", False, root, HARI)
    assert t.judul_kerja == "Permintaan konten skit" and "Bupati" in permintaan.baca_teks(t.id, root)


@pytest.mark.parametrize("teks, pilar, bentuk", [("", "skit", "video"), (TEKS, "lowongan", "video"), (TEKS, "skit", "film")])
def test_isian_salah_ditolak_tanpa_menulis(root, teks, pilar, bentuk):
    with pytest.raises(permintaan.PermintaanGagal):
        permintaan.buat(teks, pilar, bentuk, False, root, HARI)
    assert not (root / "data" / "board.csv").exists()


def test_nama_berkas_diamankan_dan_jenis_lain_ditolak(root):
    t = permintaan.buat(TEKS, "skit", "video", True, root, HARI)
    a, b = unggah(root, t.id, "..\\..\\klip saya (1).MP4"), unggah(root, t.id, "klip saya (1).mp4")
    assert a.parent == footage_pakai.folder_unggah(t.id, root) == b.parent and a.name == "klip_saya_1.mp4" and b.name != a.name
    for nama in ("foto.heic", "jalankan.exe", ""):
        with pytest.raises(permintaan.PermintaanGagal):
            permintaan.tujuan_bahan(t.id, nama, root)
    with pytest.raises(permintaan.PermintaanGagal):
        permintaan.tujuan_bahan("../T01-01", "klip.mp4", root)


def test_mulai_menolak_klip_terlalu_pendek_atau_belum_ada(root, monkeypatch):
    t = permintaan.buat(TEKS, "skit", "video", True, root, HARI)
    with pytest.raises(permintaan.PermintaanGagal, match="belum terunggah"):
        permintaan.mulai(t.id, root)
    unggah(root, t.id)
    monkeypatch.setattr(footage, "probe", lambda p: (4.0, "9:16"))
    with pytest.raises(permintaan.PermintaanGagal, match="minimal"):
        permintaan.mulai(t.id, root)
    assert status(root, t.id) == Status.direncanakan


def test_mulai_menyetujui_dan_mengantre_naskah_sekali(root, monkeypatch):
    t = permintaan.buat(TEKS, "skit", "video", True, root, HARI)
    unggah(root, t.id)
    monkeypatch.setattr(footage, "probe", lambda p: (30.0, "9:16"))
    assert permintaan.mulai(t.id, root)["jenis"] == "naskah"
    assert status(root, t.id) == Status.disetujui
    with pytest.raises(permintaan.PermintaanGagal, match="sudah dimulai"):
        permintaan.mulai(t.id, root)
    with pytest.raises(permintaan.PermintaanGagal):
        permintaan.tujuan_bahan(t.id, "lagi.mp4", root)


def test_sesudah_naskah_video_atau_gambar_diantrekan(root, monkeypatch):
    panggilan = []
    monkeypatch.setattr(revisi, "antrekan_buat", lambda i, r, sumber, suara: panggilan.append((i, sumber, suara)))
    monkeypatch.setattr(gambar, "antrekan", lambda i, r: panggilan.append((i, "gambar")))
    monkeypatch.setattr(revisi, "mulai_pekerja", lambda r: None)
    monkeypatch.setattr(footage, "probe", lambda p: (30.0, "9:16"))
    monkeypatch.setattr(antrean, "antrekan", lambda *a, **k: {"status": "antre"})
    v = permintaan.buat(TEKS, "skit", "video", True, root, HARI)
    unggah(root, v.id)
    unggah(root, v.id, "suara.m4a")
    g = permintaan.buat(TEKS, "skit", "poster", False, root, HARI)
    assert permintaan.lanjutkan(v.id, root) == ""                                   # belum ditekan Buat
    permintaan.mulai(v.id, root)
    permintaan.mulai(g.id, root)
    assert permintaan.lanjutkan(v.id, root) == "video" and permintaan.lanjutkan(g.id, root) == "gambar"
    assert panggilan == [(v.id, "unggah", "manusia"), (g.id, "gambar")]
    assert permintaan.lanjutkan("T01-99", root) == ""


@pytest.mark.parametrize("judul, hasil", [
    ("Kucing menghadang saat mau berangkat", "Kucing menghadang saat mau berangkat"),
    ("", "Kucing"),                                        # model tidak menulis judul: judul lama tetap
    ("Bupati nyuri galon", "Kucing"),            # pejabat nyata tidak masuk papan
])
def test_judul_mentah_diganti_judul_dari_naskah(root, monkeypatch, judul, hasil):
    monkeypatch.setattr(revisi, "antrekan_buat", lambda *a: None)
    monkeypatch.setattr(revisi, "mulai_pekerja", lambda r: None)
    monkeypatch.setattr(antrean, "antrekan", lambda *a, **k: {"status": "antre"})
    t = permintaan.buat("Kucing", "skit", "video", False, root, HARI)
    permintaan.mulai(t.id, root)
    naskah = root / "data" / "tasks" / t.id / "kreatif.json"
    naskah.write_text(json.dumps({"judul": judul}), encoding="utf-8")
    permintaan.lanjutkan(t.id, root)
    assert Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").get(t.id).judul_kerja == hasil


def test_rute_server_dari_kalimat_sampai_mulai(root, monkeypatch):
    jalan = []
    monkeypatch.setattr(footage, "probe", lambda p: (30.0, "9:16"))
    c = TestClient(server.create_app(root=root, dist=root / "tanpa_dist", otomatis=True, pekerja=lambda r: None,
                                     pekerja_cepat=lambda r: jalan.append("cepat"), host_boleh=("testserver",)))
    kepala = {"X-Panggung": "1"}
    r = c.post("/api/permintaan", json={"teks": TEKS, "pilar": "skit", "bentuk": "video", "ada_video": True}, headers=kepala)
    assert r.status_code == 200, r.text
    tid = r.json()["id"]
    biner = {**kepala, "Content-Type": "application/octet-stream"}
    assert c.put(f"/api/permintaan/{tid}/bahan?nama=a.mp4", content=b"isi", headers={"Content-Type": "application/octet-stream"}).status_code == 403
    assert c.put(f"/api/permintaan/{tid}/bahan?nama=a.exe", content=b"isi", headers=biner).status_code == 409
    assert c.put(f"/api/permintaan/{tid}/bahan?nama=a.mp4", content=b"", headers=biner).status_code == 422
    assert c.put(f"/api/permintaan/{tid}/bahan?nama=a.mp4", content=b"isi video", headers=biner).json()["byte"] == 9
    assert [p.name for p in footage_pakai.folder_unggah(tid, root).iterdir()] == ["a.mp4"]        # tanpa sisa .part
    monkeypatch.setattr(permintaan, "MAKS_BYTE", 3)
    assert c.put(f"/api/permintaan/{tid}/bahan?nama=b.mp4", content=b"kebesaran", headers=biner).status_code == 413
    assert [p.name for p in footage_pakai.folder_unggah(tid, root).iterdir()] == ["a.mp4"]
    r = c.post(f"/api/permintaan/{tid}/mulai", json={}, headers=kepala)
    assert r.status_code == 200, r.text
    assert jalan == ["cepat"] and status(root, tid) == Status.disetujui


def buat_jpeg(jalur, ukuran):
    jalur.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=red:s={ukuran}", "-frames:v", "1", str(jalur)], check=True)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="butuh ffmpeg")
def test_foto_apa_adanya_jadi_gambar_tanpa_desain(root, monkeypatch):
    with pytest.raises(permintaan.PermintaanGagal, match="foto"):
        permintaan.buat(TEKS, "skit", "foto", False, root, HARI)
    t = permintaan.buat(TEKS, "skit", "foto", False, root, HARI, jumlah=2)
    assert t.format.value == "carousel"
    with pytest.raises(permintaan.PermintaanGagal):
        permintaan.tujuan_bahan(t.id, "klip.mp4", root)
    for nama, ukuran in (("a.jpg", "1600x900"), ("b.jpg", "900x1600")):
        buat_jpeg(permintaan.tujuan_bahan(t.id, nama, root), ukuran)
    monkeypatch.setattr(antrean, "antrekan", lambda *a, **k: {"status": "antre"})
    permintaan.mulai(t.id, root)
    d = root / "data" / "tasks" / t.id
    (d / "kreatif.json").write_text('{"caption": "Halo Bandung", "hashtag": ["#skit"]}', encoding="utf-8")
    perintah = []
    assert permintaan.lanjutkan(t.id, root, lambda a: (perintah.append(a) or True, "")) == "foto"
    hasil = gambar.hasil(t.id, root)
    assert [gatotkaca.ukuran_jpeg(p.read_bytes()) for p in hasil] == [(1080, 1350), (1080, 1350)]
    assert status(root, t.id) == Status.dirender and perintah == [["dalang.cli", "qa", t.id]]
    akhir, kurang = kumpulan.kumpulkan(t.id, root)
    assert akhir.caption == "Halo Bandung" and akhir.teks_layar == [] and kurang == []


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="butuh ffmpeg")
@pytest.mark.parametrize("ukuran, jadi", [("1200x1500", (1080, 1350)), ("640x640", (640, 640)), ("3000x1000", (1080, 566))])
def test_satu_foto_memakai_rasio_sah(root, ukuran, jadi):
    t = permintaan.buat(TEKS, "skit", "foto", False, root, HARI, jumlah=1)
    buat_jpeg(permintaan.tujuan_bahan(t.id, "a.jpg", root), ukuran)
    d = root / "data" / "tasks" / t.id
    (d / "kreatif.json").write_text('{"caption": "Halo"}', encoding="utf-8")
    permintaan.pasang_foto(t.id, root)
    assert gatotkaca.ukuran_jpeg(gambar.hasil(t.id, root)[0].read_bytes()) == jadi


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="butuh ffmpeg")
def test_foto_untuk_video_jadi_klip(root, monkeypatch):
    t = permintaan.buat(TEKS, "skit", "video", True, root, HARI)
    for n in range(3):
        buat_jpeg(permintaan.tujuan_bahan(t.id, f"f{n}.jpg", root), "901x1601")
    monkeypatch.setattr(antrean, "antrekan", lambda *a, **k: {"status": "antre"})
    permintaan.mulai(t.id, root)                                     # 3 foto x 4 detik = 12 detik, cukup
    klips = footage_pakai.dari_unggahan(t.id, "skit", 12, root)
    assert len(klips) == 3 and {k.orientasi for k in klips} == {"9:16"}


def test_ide_dari_brief_terbaru_yang_masih_segar(root, monkeypatch):
    from types import SimpleNamespace

    from dalang import brief as brief_mod

    (root / "data" / "briefs").mkdir(parents=True)
    (root / "data" / "briefs" / "2027-W01.md").write_text("-", encoding="utf-8")
    rek = [SimpleNamespace(ide=f"Ide {p}.", hook_contoh="Halo", alasan="sedang ramai", butuh_footage_asli=False,
                           pilar=SimpleNamespace(value=p), format=SimpleNamespace(value="before_after")) for p in ("lowongan", "skit")]
    monkeypatch.setattr(brief_mod, "parse", lambda p, r: (SimpleNamespace(minggu="2027-W01", tanggal_riset=date(2027, 1, 1), rekomendasi=rek, kartu_tren=[]), ""))
    d = permintaan.ide(root, HARI)
    assert d["tanggal"] == "2027-01-01" and [i["pilar"] for i in d["ide"]] == ["skit"]
    assert d["ide"][0]["teks"] == "Ide skit. Pembuka: Halo" and d["ide"][0]["bentuk"] == "video"
    assert permintaan.ide(root, date(2027, 4, 1)) == {"tanggal": "", "ide": []}


def test_jadwal_pilihan_admin_dipakai_dan_yang_lewat_ditolak(root):
    t = permintaan.buat(TEKS, "skit", "video", False, root, HARI, tanggal="2027-01-20", jam="08:30")
    assert (t.tanggal_tayang, t.jam_tayang, t.minggu) == ("2027-01-20", "08:30", "2027-W03")
    assert permintaan.buat(TEKS, "skit", "video", False, root, HARI, jam="07:00").jam_tayang == "07:00"
    for tanggal in ("2027-01-01", "besok"):
        with pytest.raises(permintaan.PermintaanGagal):
            permintaan.buat(TEKS, "skit", "video", False, root, HARI, tanggal=tanggal)
    with pytest.raises(permintaan.PermintaanGagal, match="Bentrok"):
        permintaan.buat(TEKS, "skit", "video", False, root, HARI, tanggal="2027-01-20", jam="08:30")


def test_pilih_pembuka_menunda_video_sampai_dipilih(root, monkeypatch):
    from dalang.agents import kreatif

    antre = []
    monkeypatch.setattr(revisi, "antrekan_buat", lambda i, r, sumber, suara: antre.append(i))
    monkeypatch.setattr(revisi, "mulai_pekerja", lambda r: None)
    monkeypatch.setattr(antrean, "antrekan", lambda *a, **k: {"status": "antre"})
    monkeypatch.setattr(kreatif, "masukan_dari_papan", lambda i, r: None)
    monkeypatch.setattr(kreatif, "validasi_bisnis", lambda out, m, r: ["klaim karangan"] if "Gratis" in out["hook"] else [])
    monkeypatch.setattr("dalang.schemas.KreatifOutput", lambda **n: n)
    t = permintaan.buat(TEKS, "skit", "video", False, root, HARI, pilih_hook=True)
    permintaan.mulai(t.id, root)
    f = root / "data" / "tasks" / t.id / "kreatif.json"
    f.write_text('{"hook": "Awal", "struktur": [{"teks_layar": "Awal"}, {"teks_layar": "Isi"}]}', encoding="utf-8")

    class Model:
        def __init__(self, *a, **k): pass

        def complete(self, pesan):
            return '{"hook": ["Gratis bensin", "Awal", "Mau ke mana?", "Motor siap?", "Keempat"]}'

    monkeypatch.setattr("dalang.llm.LLMClient", Model)
    assert permintaan.lanjutkan(t.id, root) == "hook" and not antre
    assert permintaan.baca(t.id, root)["hook_opsi"] == ["Awal", "Mau ke mana?", "Motor siap?"]
    with pytest.raises(permintaan.PermintaanGagal):
        permintaan.pilih_hook(t.id, 9, root)
    assert permintaan.pilih_hook(t.id, 1, root) == "Mau ke mana?" and antre == [t.id]
    assert '"teks_layar": "Mau ke mana?"' in f.read_text(encoding="utf-8")
    with pytest.raises(permintaan.PermintaanGagal):
        permintaan.pilih_hook(t.id, 0, root)


def test_video_contoh_divalidasi_diunduh_sebelum_disetujui_dan_sampai_ke_nakula(root, monkeypatch):
    from dalang import referensi

    url = "https://youtube.com/shorts/abc123"
    for salah in ("bukan tautan", "https://contoh.com/v", f"{url} lagi"):
        with pytest.raises(permintaan.PermintaanGagal, match="Video contoh"):
            permintaan.buat(TEKS, "skit", "video", False, root, HARI, contoh=salah)
    t = permintaan.buat(TEKS, "skit", "video", False, root, HARI, contoh=url)
    assert permintaan.catatan_video(t.id, root) == f"{TEKS}\nVideo contoh: {url}" and permintaan.baca_teks(t.id, root) == TEKS
    b = permintaan.buat(f"Mirip {url} ya", "skit", "video", False, root, HARI)     # tautan di kalimat juga dikenali
    assert permintaan.baca(b.id, root)["contoh"] == url and "http" not in b.judul_kerja
    monkeypatch.setattr(antrean, "antrekan", lambda *a, **k: {"status": "antre"})

    def gagal(u, r):
        raise referensi.ReferensiGagal("perlu login")

    monkeypatch.setattr(referensi, "siapkan", gagal)
    with pytest.raises(permintaan.PermintaanGagal, match="belum ada yang dikerjakan"):
        permintaan.mulai(t.id, root)
    assert status(root, t.id) == Status.direncanakan
    monkeypatch.setattr(referensi, "siapkan", lambda u, r: {})
    permintaan.mulai(t.id, root)
    assert status(root, t.id) == Status.disetujui


def test_selama_pembuka_belum_dipilih_video_tidak_bisa_dibuat_lewat_jalur_lain(root):
    t = permintaan.buat(TEKS, "skit", "video", False, root, HARI, pilih_hook=True)
    board = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    board.set_status(t.id, Status.disetujui)
    d = root / "data" / "tasks" / t.id
    (d / "kreatif.json").write_text("{}", encoding="utf-8")
    (d / "qa.json").write_text('{"lolos": true}', encoding="utf-8")
    assert revisi.alasan_tak_bisa_buat(board.get(t.id), root) == ""
    permintaan._simpan(t.id, {**permintaan.baca(t.id, root), "hook_opsi": ["a", "b"]}, root)
    assert "memilih pembuka" in revisi.alasan_tak_bisa_buat(board.get(t.id), root)
