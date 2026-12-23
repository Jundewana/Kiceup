"""Hapus = arsip: semua berkas ikut pindah, bisa dipulihkan, yang tayang/sedang dikerjakan ditolak, chat selalu dikonfirmasi."""
import json

import pytest

from dalang import arsip, footage_pakai, perintah
from dalang.board import Board, BoardError
from dalang.schemas import Status, Task

INDEKS = "import {Video as T02_01} from './T02-01/Video';\n\nexport const VIDEO = {\n  'T02-01': T02_01,\n};\n"


def tugas(tid, status=Status.disetujui, **kw):
    return Task(**{"id": tid, "minggu": "2027-W02", "pilar": "skit", "format": "reels_broll", "judul_kerja": f"judul {tid}",
                   "tanggal_tayang": "2027-01-11", "jam_tayang": "12:00", "status": status, **kw})


def tulis(root, rel, isi="x"):
    f = root / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(isi, encoding="utf-8")


@pytest.fixture
def root(tmp_path):
    b = Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")
    for tid in ("T02-01", "T02-02"):
        b.add(tugas(tid))
    for rel in ("data/tasks/T02-01/kreatif.json", "racik/output/T02-01/reel.mp4", "hyperframes/proyek/T02-01/index.html",
                "racik/remotion/src/videos/T02-01/Video.tsx", "data/tasks/T02-02/kreatif.json", "data/plans/2027-W02.json",
                "data/briefs/2027-W02.md"):
        tulis(tmp_path, rel)
    tulis(tmp_path, "racik/remotion/src/videos/index.ts", INDEKS)
    footage_pakai.tandai("T02-01", ["k1.mp4"], tmp_path)
    return tmp_path


def ids(root):
    return [t.id for t in Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").list()]


def test_hapus_satu_konten_memindah_semua_berkasnya_dan_tidak_menyentuh_yang_lain(root):
    h = arsip.hapus("t02-01", "uji", root)
    assert ids(root) == ["T02-02"]
    assert not (root / "data/tasks/T02-01").exists() and not (root / "racik/output/T02-01").exists()
    assert (root / "data/arsip" / h["arsip"] / "berkas/data/tasks/T02-01/kreatif.json").exists()
    assert (root / "data/tasks/T02-02/kreatif.json").exists() and (root / "data/plans/2027-W02.json").exists()
    assert "T02-01" not in (root / "racik/remotion/src/videos/index.ts").read_text(encoding="utf-8")
    assert footage_pakai.terpakai(root) == {}


def test_pulihkan_mengembalikan_persis(root):
    h = arsip.hapus("2027-W02", "uji", root)
    assert ids(root) == [] and not (root / "data/plans/2027-W02.json").exists() and not (root / "data/briefs/2027-W02.md").exists()
    arsip.pulihkan(h["arsip"], "uji", root)
    assert ids(root) == ["T02-01", "T02-02"] and (root / "data/briefs/2027-W02.md").exists()
    assert "'T02-01': T02_01" in (root / "racik/remotion/src/videos/index.ts").read_text(encoding="utf-8")
    assert footage_pakai.terpakai(root) == {"k1.mp4": "T02-01"} and arsip.daftar(root) == []


def test_konten_terakhir_membawa_rencana_dan_brief(root):
    arsip.hapus("T02-01", "uji", root)
    r = arsip.periksa("T02-02", root)
    assert "data/plans/2027-W02.json" in r["berkas"] and "data/briefs/2027-W02.md" in r["berkas"]


@pytest.mark.parametrize("ubah", [dict(status=Status.tayang), dict(ig_media_id="123")])
def test_yang_sudah_tayang_tidak_bisa_dihapus_termasuk_lewat_minggunya(root, ubah):
    Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").add(tugas("T02-03", **ubah))
    for sasaran in ("T02-03", "2027-W02"):
        with pytest.raises(arsip.ArsipGagal, match="sudah tayang"):
            arsip.hapus(sasaran, "uji", root)
    assert ids(root) == ["T02-01", "T02-02", "T02-03"] and (root / "data/tasks/T02-01").exists()


def test_yang_sedang_dikerjakan_ditolak(root, monkeypatch):
    monkeypatch.setattr(arsip.revisi, "keadaan", lambda i, r: {"status": "bekerja"} if i == "T02-02" else None)
    with pytest.raises(arsip.ArsipGagal, match="sedang dikerjakan"):
        arsip.hapus("2027-W02", "uji", root)
    assert ids(root) == ["T02-01", "T02-02"]


def test_pulihkan_tidak_menimpa_konten_baru_ber_id_sama(root):
    h = arsip.hapus("T02-01", "uji", root)
    Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").add(tugas("T02-01"))
    with pytest.raises(arsip.ArsipGagal, match="sudah ada yang baru"):
        arsip.pulihkan(h["arsip"], "uji", root)
    assert (root / "data/arsip" / h["arsip"] / "manifest.json").exists()


def papan(root):
    return Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")


def rencana_baru(root, *judul):
    tulis(root, "data/plans/2027-W02.json", json.dumps({"minggu": "2027-W02", "items": [{"judul_kerja": j} for j in judul]}))


def test_week_lama_tidak_bisa_dipulihkan_di_atas_week_baru(root):
    h = arsip.hapus("2027-W02", "uji", root)
    rencana_baru(root, "ide baru 1", "ide baru 2")
    for tid in ("T02-01", "T02-02"):
        papan(root).add(tugas(tid, judul_kerja="ide baru"))
    with pytest.raises(arsip.ArsipGagal, match="sudah ada yang baru"):
        arsip.pulihkan(h["arsip"], "uji", root)
    assert [t.judul_kerja for t in papan(root).list()] == ["ide baru", "ide baru"] and arsip.daftar(root)


def test_konten_lama_tidak_menyusup_ke_week_baru_walau_id_nya_masih_kosong(root):
    rencana_baru(root, "judul T02-01", "judul T02-02")
    h = arsip.hapus("T02-02", "uji", root)
    arsip.hapus("2027-W02", "uji", root)
    rencana_baru(root, "ide baru 1")                                    # week baru hanya 1 konten: T02-02 masih kosong
    papan(root).add(tugas("T02-01", judul_kerja="ide baru 1"))
    with pytest.raises(arsip.ArsipGagal, match="rencana .* sudah berbeda"):
        arsip.pulihkan(h["arsip"], "uji", root)
    assert ids(root) == ["T02-01"]


def test_konten_dipulihkan_bila_rencananya_masih_sama(root):
    rencana_baru(root, "judul T02-01", "judul T02-02")
    h = arsip.hapus("T02-02", "uji", root)
    arsip.pulihkan(h["arsip"], "uji", root)
    assert ids(root) == ["T02-01", "T02-02"]


@pytest.mark.parametrize("status", ["antre", "bekerja"])
def test_pulihkan_ditolak_saat_jadwal_week_itu_sedang_disusun(root, monkeypatch, status):
    h = arsip.hapus("2027-W02", "uji", root)
    monkeypatch.setattr(arsip.antrean, "keadaan", lambda kunci, r: {"status": status} if kunci == "minggu-2027-W02" else None)
    with pytest.raises(arsip.ArsipGagal, match="sedang disusun"):
        arsip.pulihkan(h["arsip"], "uji", root)
    assert ids(root) == []


def test_hapus_selamanya_wajib_mengetik_sasaran_dan_hanya_menyentuh_arsip_itu(root):
    a = arsip.hapus("T02-01", "uji", root)["arsip"]
    for salah in ("", "ya", "T02-02", "2027-W02"):
        with pytest.raises(arsip.ArsipGagal, match="Ketik persis"):
            arsip.musnahkan(a, salah, "uji", root)
    assert (root / "data/arsip" / a).exists()
    arsip.musnahkan(a, " t02-01 ", "uji", root)
    assert not (root / "data/arsip" / a).exists() and arsip.daftar(root) == []
    assert ids(root) == ["T02-02"] and (root / "data/tasks/T02-02/kreatif.json").exists()
    assert "DIHAPUS SELAMANYA" in (root / "data/logs/board.log").read_text(encoding="utf-8")


@pytest.mark.parametrize("buruk", ["", "..", "../tasks", "20261208-100000_../..", "data"])
def test_hapus_selamanya_tidak_bisa_diarahkan_ke_folder_lain(root, buruk):
    with pytest.raises(arsip.ArsipGagal):
        arsip.musnahkan(buruk, "2027-W02", "uji", root)
    assert (root / "data/tasks/T02-01").exists()


def test_chat_tidak_punya_perintah_hapus_selamanya(root):
    a = arsip.hapus("T02-01", "uji", root)["arsip"]
    for teks in (f"/musnahkan {a}", f"hapus {a}", f"/pulihkan {a} --hapus-selamanya"):
        b = perintah.jalankan(root, teks, {}, kini=1000.0)
        assert b is None or not b.tombol
    assert (root / "data/arsip" / a).exists()


def test_gagal_memindah_dikembalikan_semua(root, monkeypatch):
    asli, n = arsip.shutil.move, [0]

    def rusak(a, b):
        n[0] += 1
        if n[0] == 2:
            raise OSError("terkunci")
        return asli(a, b)

    monkeypatch.setattr(arsip.shutil, "move", rusak)
    with pytest.raises(arsip.ArsipGagal):
        arsip.hapus("T02-01", "uji", root)
    assert (root / "data/tasks/T02-01/kreatif.json").exists() and ids(root) == ["T02-01", "T02-02"]


@pytest.mark.parametrize("buruk", ["", "..", "T2", "data/tasks", "2027", "../2027-W02"])
def test_sasaran_aneh_ditolak(root, buruk):
    with pytest.raises(arsip.ArsipGagal):
        arsip.periksa(buruk, root)
    with pytest.raises(arsip.ArsipGagal):
        arsip.pulihkan(buruk, "uji", root)


def test_chat_hapus_selalu_dikonfirmasi_lalu_bisa_dipulihkan(root):
    state = {}
    b = perintah.jalankan(root, "/hapus 2027-W02", state, kini=1000.0, dari="telegram")
    assert ids(root) == ["T02-01", "T02-02"] and b.tombol and "2 konten" in b.teks       # belum ada yang berubah
    assert "dipindah ke arsip" in perintah.konfirmasi(root, b.tombol[0][1], state, kini=1001.0, dari="telegram")
    assert ids(root) == []
    assert "1. 2027-W02" in perintah.jalankan(root, "pulihkan", state, kini=1002.0).teks
    b = perintah.jalankan(root, "pulihkan 1", state, kini=1003.0)
    assert "dipulihkan" in perintah.konfirmasi(root, b.tombol[0][1], state, kini=1004.0)
    assert ids(root) == ["T02-01", "T02-02"]


def test_chat_batal_dan_kalimat_tidak_persis_tidak_menghapus(root):
    state = {}
    b = perintah.jalankan(root, "hapus T02-01", state, kini=1000.0)
    perintah.konfirmasi(root, b.tombol[1][1], state, kini=1001.0)
    for teks in ("hapus aja yang itu", "hapus", "hapus semua"):
        assert not perintah.jalankan(root, teks, state, kini=1002.0).tombol
    assert ids(root) == ["T02-01", "T02-02"]


def test_chat_keadaan_berubah_sejak_ditanya_membatalkan(root):
    state = {}
    b = perintah.jalankan(root, "hapus 2027-W02", state, kini=1000.0)
    Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").add(tugas("T02-03"))
    assert "sudah berubah" in perintah.konfirmasi(root, b.tombol[0][1], state, kini=1001.0)
    assert ids(root) == ["T02-01", "T02-02", "T02-03"]


def test_papan_menolak_memasukkan_id_ganda(root):
    b = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    with pytest.raises(BoardError):
        b.masukkan([tugas("T02-01")], "uji")
    assert json.dumps(ids(root)) == json.dumps(["T02-01", "T02-02"])
