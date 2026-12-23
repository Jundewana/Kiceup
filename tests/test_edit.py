import pytest

from dalang import edit
from dalang.footage import Klip


def k(file, tag, dur, ori="9:16"):
    return Klip(file, "x", frozenset(tag.split(";")), dur, ori)


def test_pilih_klip_utamakan_vertikal_dan_batasi():
    klips = [k("a", "skit", 10, "16:9"), k("b", "skit", 8), k("c", "skit", 12), k("d", "fakta", 30)]
    dipilih = edit.pilih_klip("skit", "reels_broll", 15, klips)
    assert [x.file for x in dipilih] == ["c", "b", "a"][: len(dipilih)] and dipilih[0].orientasi == "9:16"
    assert all("skit" in x.tag for x in dipilih)


def test_pilih_klip_tolak_format_dan_kekurangan():
    with pytest.raises(edit.EditGagal, match="belum didukung"):
        edit.pilih_klip("skit", "carousel", 10, [k("a", "skit", 10)])
    with pytest.raises(edit.EditGagal, match="tidak ada klip"):
        edit.pilih_klip("lore", "reels_broll", 10, [k("a", "skit", 10)])
    with pytest.raises(edit.EditGagal, match="hanya"):
        edit.pilih_klip("skit", "reels_broll", 30, [k("a", "skit", 5)])


# ------------------------------------------------------------ gaya video animasi bergilir
def _kit_gaya(tmp_path, nama=("kiceup-flat", "garis-tipis", "kertas")):
    import json

    d = tmp_path / "racik" / "remotion" / "src" / "kit"
    d.mkdir(parents=True, exist_ok=True)
    (d / "gaya.json").write_text(json.dumps({n: {"nama": n.title(), "deskripsi": f"gaya {n}"} for n in nama}), encoding="utf-8")


def _video_jadi(tmp_path, tid, gaya):
    import json

    p = tmp_path / "racik" / "remotion" / "public" / tid
    p.mkdir(parents=True, exist_ok=True)
    (p / "data.json").write_text(json.dumps({"alur": "animasi", "gaya": gaya}), encoding="utf-8")


def test_gaya_animasi_bergilir_tidak_mengulang_dan_tetap_untuk_revisi(tmp_path):
    _kit_gaya(tmp_path)
    _video_jadi(tmp_path, "T53-01", "kiceup-flat")                       # video lama memakai gaya bawaan
    (tmp_path / "data" / "tasks" / "T53-01").mkdir(parents=True)
    dipilih = [edit.gaya_animasi(f"T53-0{n}", tmp_path) for n in (2, 3, 4)]
    assert dipilih == ["garis-tipis", "kertas", "kiceup-flat"]            # yang belum dipakai dulu, baru mengulang
    assert edit.gaya_animasi("T53-02", tmp_path) == "garis-tipis"          # tugas yang sama tidak berganti gaya
    assert edit.gaya_animasi("T53-01", tmp_path) == "kiceup-flat"          # video yang sudah jadi mempertahankan gayanya


def test_gaya_pilihan_operator_menimpa_dan_harus_dikenal(tmp_path):
    import pytest

    _kit_gaya(tmp_path)
    assert edit.gaya_animasi("T53-05", tmp_path, "kertas") == "kertas" and edit.gaya_animasi("T53-05", tmp_path) == "kertas"
    with pytest.raises(edit.EditGagal, match="tidak ada"):
        edit.gaya_animasi("T53-06", tmp_path, "neon-lampu")


def test_info_gaya_dan_argumen_suara_membawa_gaya(tmp_path):
    from types import SimpleNamespace

    _kit_gaya(tmp_path)
    teks = edit.info_gaya("T53-07", tmp_path)
    assert "Gaya visual video ini" in teks and "token tema" in teks and "gaya " in teks
    t = SimpleNamespace(id="T53-07", pilar=SimpleNamespace(value="skit"), judul_kerja="x")
    assert edit.argumen_suara(t, "Halo?", gaya="kertas")[-2:] == ["--gaya", "kertas"] and "--gaya" not in edit.argumen_suara(t, "Halo?")
