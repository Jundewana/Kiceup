"""Klip footage per video: dari folder atau unggahan, dan klip yang sudah dipakai tidak dipakai lagi."""

import csv

import pytest

from dalang import footage, footage_pakai
from dalang.footage_pakai import FootageGagal


def indeks(tmp_path, klip):
    (tmp_path / "footage").mkdir(exist_ok=True)
    with open(tmp_path / "footage" / "INDEX.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(footage.COLS)
        w.writerows(klip)


def klip_skit(n, durasi=10, ori="9:16"):
    return [(f"stock/Motor/k{i}.mp4", f"klip {i}", "skit;skuter", durasi, ori) for i in range(n)]


def test_video_memakai_beberapa_klip_berbeda_bukan_dua_klip_panjang(tmp_path):
    indeks(tmp_path, [(f"stock/Motor/panjang{i}.mp4", "klip", "skit;a%d" % i, 22, "9:16") for i in range(2)]
           + [(f"stock/Motor/pendek{i}.mp4", "klip", "skit;b%d" % i, 8, "9:16") for i in range(5)])
    a = footage_pakai.pilih("T52-02", "skit", 20, root=tmp_path)
    assert len(a) == 5                                                       # ± satu klip tiap 4 detik, walau dua klip panjang sudah "cukup"


def test_klip_yang_cocok_dengan_naskah_didahulukan(tmp_path):
    indeks(tmp_path, [(f"stock/Motor/hujan{i}.mp4", "Lalu lintas hujan di kota", f"skit;hujan{i}", 20, "9:16") for i in range(6)]
           + [("stock/Motor/kereta.mp4", "Kereta api tiba di peron stasiun", "skit;stasiun;kereta", 9, "16:9")])
    a = footage_pakai.pilih("T52-02", "skit", 20, root=tmp_path, teks="Baru turun dari kereta, motor diantar ke stasiun")
    assert a[0].file == "stock/Motor/kereta.mp4"                              # cocok menang atas vertikal dan lebih panjang


def test_tidak_lebih_dari_dua_klip_serupa_selagi_ada_yang_lain(tmp_path):
    indeks(tmp_path, [(f"stock/Motor/parkir{i}.mp4", "Parkiran motor", "skit;parkir", 20, "9:16") for i in range(5)]
           + [(f"stock/Motor/lain{i}.mp4", "Jalan", f"skit;jalan{i}", 6, "9:16") for i in range(4)])
    a = footage_pakai.pilih("T52-02", "skit", 20, root=tmp_path)
    assert sum("parkir" in k.file for k in a) == 2 and len(a) >= 5


def test_kurang_dari_tiga_klip_berbeda_ditolak(tmp_path):
    indeks(tmp_path, klip_skit(2, durasi=30))
    with pytest.raises(FootageGagal, match="minimal 3"):
        footage_pakai.pilih("T52-02", "skit", 20, root=tmp_path)
    assert footage_pakai.terpakai(tmp_path) == {}


def test_klip_terpilih_dicatat_dan_tidak_dipakai_konten_lain(tmp_path):
    indeks(tmp_path, klip_skit(10))
    a = footage_pakai.pilih("T51-01", "skit", 20, root=tmp_path)
    assert sum(k.durasi_detik for k in a) >= 20
    assert set(footage_pakai.terpakai(tmp_path).values()) == {"T51-01"}
    b = footage_pakai.pilih("T51-03", "skit", 20, root=tmp_path)
    assert not {k.file for k in a} & {k.file for k in b}                       # tidak ada klip yang sama
    assert set(footage_pakai.terpakai(tmp_path).values()) == {"T51-01", "T51-03"}


def test_klip_habis_dijelaskan(tmp_path):
    indeks(tmp_path, klip_skit(3))
    footage_pakai.pilih("T51-01", "skit", 20, root=tmp_path)                  # 3 klip × 10 dtk: dipakai semua
    with pytest.raises(FootageGagal, match="sudah dipakai konten lain"):
        footage_pakai.pilih("T51-03", "skit", 20, root=tmp_path)
    assert set(footage_pakai.terpakai(tmp_path).values()) == {"T51-01"}         # gagal tidak mencatat apa pun


def test_klip_kurang_menyebut_kekurangannya(tmp_path):
    indeks(tmp_path, klip_skit(1))
    with pytest.raises(FootageGagal, match="kurang"):
        footage_pakai.pilih("T51-01", "skit", 20, root=tmp_path)
    with pytest.raises(FootageGagal, match="bertag 'fakta'"):
        footage_pakai.pilih("T51-01", "fakta", 20, root=tmp_path)


def test_memilih_ulang_untuk_tugas_sama_menggantikan_pilihan_lama(tmp_path):
    indeks(tmp_path, klip_skit(6))
    footage_pakai.pilih("T51-01", "skit", 20, root=tmp_path)
    assert len(footage_pakai.terpakai(tmp_path)) == 5                           # ± satu klip tiap 4 detik
    footage_pakai.pilih("T51-01", "skit", 5, root=tmp_path)
    assert len(footage_pakai.terpakai(tmp_path)) == 2                           # video pendek cukup dua klip; yang lama dilepas


def test_klip_tugas_lain_tidak_bisa_diambil_dan_lepas_membebaskan(tmp_path):
    footage_pakai.tandai("T51-01", ["stock/Motor/k0.mp4"], tmp_path)
    with pytest.raises(FootageGagal, match="T51-01"):
        footage_pakai.tandai("T51-03", ["stock/Motor/k0.mp4"], tmp_path)
    assert footage_pakai.lepas("T51-01", tmp_path) == ["stock/Motor/k0.mp4"]
    footage_pakai.tandai("T51-03", ["stock/Motor/k0.mp4"], tmp_path)
    assert footage_pakai.lepas("T99-99", tmp_path) == []


def test_unggahan_operator_tidak_masuk_indeks_dan_dicatat_lisensinya(tmp_path, monkeypatch):
    indeks(tmp_path, klip_skit(2))
    masuk = tmp_path / "footage" / "masuk" / "T51-01"
    masuk.mkdir(parents=True)
    for nama in ("a.mp4", "b.MOV", "catatan.txt"):
        (masuk / nama).write_bytes(b"x")
    monkeypatch.setattr(footage, "probe", lambda p: (12.0, "9:16"))
    klips = footage_pakai.pilih("T51-01", "skit", 20, "unggah", tmp_path)
    assert [k.file for k in klips] == ["masuk/T51-01/a.mp4", "masuk/T51-01/b.MOV"]
    assert "masuk/T51-01/a.mp4" in footage_pakai.terpakai(tmp_path)
    assert "masuk/" not in (tmp_path / "footage" / "INDEX.csv").read_text(encoding="utf-8")
    lisensi = (tmp_path / "footage" / "LICENSES.csv").read_text(encoding="utf-8")
    assert lisensi.count("unggahan operator") == 2                              # satu baris per berkas
    footage_pakai.pilih("T51-01", "skit", 20, "unggah", tmp_path)              # ulang: tidak menggandakan baris lisensi
    assert (tmp_path / "footage" / "LICENSES.csv").read_text(encoding="utf-8").count("unggahan operator") == 2


def test_unggahan_kosong_atau_kurang_atau_rusak(tmp_path, monkeypatch):
    with pytest.raises(FootageGagal, match=r"footage/masuk/T51-01/"):
        footage_pakai.pilih("T51-01", "skit", 20, "unggah", tmp_path)
    masuk = tmp_path / "footage" / "masuk" / "T51-01"
    masuk.mkdir(parents=True)
    (masuk / "a.mp4").write_bytes(b"x")
    monkeypatch.setattr(footage, "probe", lambda p: (5.0, "9:16"))
    with pytest.raises(FootageGagal, match="hanya 5 dtk"):
        footage_pakai.pilih("T51-01", "skit", 20, "unggah", tmp_path)
    monkeypatch.setattr(footage, "probe", lambda p: (_ for _ in ()).throw(RuntimeError("rusak")))
    with pytest.raises(FootageGagal, match="tidak terbaca"):
        footage_pakai.pilih("T51-01", "skit", 20, "unggah", tmp_path)
    assert footage_pakai.terpakai(tmp_path) == {}


def test_sumber_dan_id_tidak_sah_ditolak(tmp_path):
    with pytest.raises(FootageGagal, match="sumber klip"):
        footage_pakai.pilih("T51-01", "skit", 20, "internet", tmp_path)
    with pytest.raises(FootageGagal, match="ID tugas"):
        footage_pakai.pilih("../../x", "skit", 20, "unggah", tmp_path)


def test_deskripsi_klip_untuk_qa_dari_indeks_dan_unggahan(tmp_path):
    from dalang import hasil

    indeks(tmp_path, [("stock/Motor/k0.mp4", "Barisan skuter klasik krem terparkir", "skit", 10, "9:16")])
    footage_pakai.tandai("T51-01", ["stock/Motor/k0.mp4", "masuk/T51-01/a.mp4"], tmp_path)
    footage_pakai.tandai("T51-03", ["stock/Motor/k1.mp4"], tmp_path)
    d = hasil.klip_dipakai("T51-01", tmp_path)
    assert sorted(d) == [f"a.mp4: klip unggahan operator ({hasil.TAK_DIDESKRIPSIKAN})", "k0.mp4: Barisan skuter klasik krem terparkir"]
    assert hasil.klip_dipakai("T99-99", tmp_path) == []
