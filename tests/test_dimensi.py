from types import SimpleNamespace

from dalang import dimensi


def _tugas(id_, tgl, status="Terjadwal"):
    return SimpleNamespace(id=id_, tanggal_tayang=tgl, jam_tayang="12:00", status=SimpleNamespace(value=status))


def _video(root, id_, isi):
    f = root / "racik" / "remotion" / "src" / "videos" / id_ / "Video.tsx"
    f.parent.mkdir(parents=True)
    f.write_text(isi, encoding="utf-8")


def test_diminta():
    assert dimensi.diminta("animasi 3D motor") == "3d"
    assert dimensi.diminta("buat 2d saja") == "2d"
    assert dimensi.diminta("tiga dimensi") == "3d"
    assert dimensi.diminta("3D lalu 2D") is None
    assert dimensi.diminta("Skit pagi 03d") is None
    assert dimensi.diminta("") is None
    assert dimensi.diminta("gaya datar") == "2d"
    assert dimensi.diminta("suaranya datar, ekspresinya flat") is None            # keluhan rasa, bukan permintaan 2D


def test_pilih_selang_seling():
    assert dimensi.pilih([]) == "2d"
    assert dimensi.pilih(["2d"]) == "3d"
    assert dimensi.pilih(["3d"]) == "2d"
    assert dimensi.pilih(["2d", "2d", "3d"]) == "3d"
    assert dimensi.pilih(["3d", "3d", "2d"]) == "2d"
    assert dimensi.pilih(["2d", "3d"]) == "2d" or dimensi.pilih(["2d", "3d"]) == "3d"


def test_jenis_video_dari_impor(tmp_path):
    _video(tmp_path, "T01-01", "import {Panggung3D} from '../../kit3d';")
    _video(tmp_path, "T01-02", "import {Judul} from '../../kit';")
    assert dimensi.jenis_video("T01-01", tmp_path) == "3d"
    assert dimensi.jenis_video("T01-02", tmp_path) == "2d"
    assert dimensi.jenis_video("T01-03", tmp_path) is None


def test_kerangka_kosong_bukan_video_2d(tmp_path):
    from dalang import revisi

    _video(tmp_path, "T01-01", revisi.KERANGKA)
    assert dimensi.jenis_video("T01-01", tmp_path) is None
    assert dimensi.untuk("T01-01", tmp_path, []) == "3d"
    assert dimensi.riwayat([_tugas("T01-01", "2027-01-04")], None, tmp_path) == []


def test_cek_jenis(tmp_path):
    _video(tmp_path, "T01-01", "import {Judul} from '../../kit';")
    _video(tmp_path, "T01-02", "import {Gang3D} from '../../kit3d';")
    assert "harus 3D" in dimensi.cek_jenis("T01-01", tmp_path, "3d")
    assert dimensi.cek_jenis("T01-02", tmp_path, "3d") == ""
    assert dimensi.cek_jenis("T01-01", tmp_path, "2d") == dimensi.cek_jenis("T01-01", tmp_path, None) == ""


def test_untuk_menyimpan_dan_menghormati_permintaan(tmp_path):
    (tmp_path / "data" / "tasks" / "T01-01").mkdir(parents=True)
    assert dimensi.untuk("T01-01", tmp_path, ["3d"] * 6) == "3d"                   # bawaan: semua video baru 3D
    assert (tmp_path / "data" / "tasks" / "T01-01" / "dimensi.txt").read_text().strip() == "3d"
    assert dimensi.untuk("T01-01", tmp_path, ["3d"]) == "3d"                       # tersimpan: tidak berubah
    assert dimensi.untuk("T01-01", tmp_path, [], teks="ubah ke 2D") == "2d"        # admin meminta
    assert dimensi.untuk("T01-01", tmp_path, [], teks="") == "2d"                  # permintaan tersimpan


def test_bawaan_3d_dan_bisa_diatur(tmp_path):
    assert dimensi.bawaan(tmp_path, ["3d"]) == "3d"                                # tanpa pengaturan
    f = tmp_path / "config" / "produksi.yaml"
    f.parent.mkdir()
    for isi, hasil in (("jenis_animasi: selang", "2d"), ("jenis_animasi: 2d", "2d"), ("jenis_animasi: ngawur", "3d"), ("mode_video: animasi", "3d"), ("- rusak", "3d")):
        f.write_text(isi, encoding="utf-8")
        assert dimensi.bawaan(tmp_path, ["3d"]) == hasil, isi
    assert dimensi.bawaan(dimensi.ROOT, ["3d"]) == "3d"


def test_riwayat_urut_jadwal_dan_lewati_batal(tmp_path):
    _video(tmp_path, "T01-01", "import x from '../../kit3d';")
    _video(tmp_path, "T01-02", "import x from '../../kit';")
    _video(tmp_path, "T01-03", "import x from '../../kit3d';")
    tugas = [_tugas("T01-02", "2027-01-05"), _tugas("T01-01", "2027-01-04"), _tugas("T01-03", "2027-01-06", "Dibatalkan")]
    assert dimensi.riwayat(tugas, None, tmp_path) == ["3d", "2d"]
    assert dimensi.riwayat(tugas, "T01-02", tmp_path) == ["3d"]


def test_blok_prompt():
    assert "3D" in dimensi.blok_prompt("3d") and "kit3d" in dimensi.blok_prompt("3d")
    assert "2D" in dimensi.blok_prompt("2d")
    assert "Bentuk benda bebas" in dimensi.blok_prompt("2d")
