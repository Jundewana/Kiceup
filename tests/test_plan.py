import json

import pytest
import yaml

from dalang import plan as plan_mod
from dalang.board import Board
from dalang.schemas import Format, Plan

BRIEF = {
    "minggu": "2026-W49", "tanggal_riset": "2026-11-27",
    "tren_format": [{"teks": "Format edukatif pesan jelas", "sumber": "https://a.id/x"}],
    "rekomendasi": [{"ide": "Ujang benerin galon", "pilar": "skit", "format": "reels_broll",
                     "hook_contoh": "Galonnya nangis", "alasan": "Kejadian kosan sering dibagikan", "rujukan": ["tren_format.0"]}],
}
AKUN = {"nama_akun": "Gang Sakedap"}
PILLARS = {"skit": {"porsi_minimal": 0.4}, "fakta": {}, "lore": {}}


def it(i, pilar="skit", tgl="2026-12-01", jam="19:00", **kw):
    d = dict(pilar=pilar, format="reels_broll", judul_kerja=f"Konten nomor {i}", tanggal_tayang=tgl, jam_tayang=jam,
             alasan="Slot default, pilar prioritas", dari_rekomendasi=[0])
    d.update(kw)
    return d


def siapkan(tmp_path, items, brief=BRIEF, footage=("skit", "fakta", "bicara"), daftar=None):
    if brief is not None:
        p = tmp_path / "data" / "briefs" / "2026-W49.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("---\n" + yaml.safe_dump(brief, allow_unicode=True) + "---\nisi\n", encoding="utf-8")
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "akun.yaml").write_text(yaml.safe_dump(AKUN), encoding="utf-8")
    (tmp_path / "config" / "pillars.yaml").write_text(yaml.safe_dump(PILLARS), encoding="utf-8")
    (tmp_path / "footage").mkdir(exist_ok=True)
    rows = ["file,deskripsi,tag,durasi_detik,orientasi"]
    rows += [f"{t}{k}.mp4,klip,{t},10,9:16" for t in footage for k in range(3)]
    (tmp_path / "footage" / "INDEX.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    pf = tmp_path / "data" / "plans" / "2026-W49.json"
    pf.parent.mkdir(parents=True, exist_ok=True)
    pf.write_text(json.dumps({"minggu": "2026-W49", "items": items, "daftar_footage_dicari": daftar or []}), encoding="utf-8")
    return plan_mod.load(pf)


def tujuh():
    return [it(0, tgl="2026-12-01"), it(1, "fakta", "2026-12-02", dari_rekomendasi=[], format="before_after"),
            it(2, tgl="2026-12-03"), it(3, "lore", "2026-12-04", dari_rekomendasi=[], format="story"),
            it(4, tgl="2026-12-05"), it(5, "lore", "2026-12-06", dari_rekomendasi=[], format="reels_bicara"),
            it(6, tgl="2026-12-06", jam="12:00")]


def test_rencana_valid(tmp_path):
    errors, warns = plan_mod.check(siapkan(tmp_path, tujuh()), tmp_path)
    assert errors == []
    assert any("hari tanpa konten" in w for w in warns)       # Senin 30 Nov kosong


def test_tanggal_di_luar_minggu(tmp_path):
    items = tujuh()
    items[0]["tanggal_tayang"] = "2026-12-08"
    errors, _ = plan_mod.check(siapkan(tmp_path, items), tmp_path)
    assert any("di luar minggu" in e for e in errors)


def test_bentrok_dan_batas_harian(tmp_path):
    items = tujuh()
    items[2]["tanggal_tayang"], items[2]["jam_tayang"] = "2026-12-01", "19:00"
    errors, _ = plan_mod.check(siapkan(tmp_path, items), tmp_path)
    assert any("bentrok" in e for e in errors)


def test_porsi_minimal_dibaca_dari_config(tmp_path):
    items = [it(i, "lore", f"2026-12-0{i + 1}", dari_rekomendasi=[], format="poster") for i in range(5)]
    rencana = siapkan(tmp_path, items)
    assert any("skit hanya" in e for e in plan_mod.check(rencana, tmp_path)[0])
    (tmp_path / "config" / "pillars.yaml").write_text(yaml.safe_dump({"skit": {}, "lore": {"porsi_minimal": 0.6}}), encoding="utf-8")
    assert not any("hanya" in e and "porsi" in e or "skit hanya" in e for e in plan_mod.check(rencana, tmp_path)[0])


def test_instansi_nyata_dilarang_di_judul(tmp_path):
    items = tujuh()
    items[0]["judul_kerja"] = "Skit bupati mencuri galon"
    assert any("bupati" in e for e in plan_mod.check(siapkan(tmp_path, items), tmp_path)[0])


def test_brief_wajib_ada(tmp_path):
    errors, _ = plan_mod.check(siapkan(tmp_path, tujuh(), brief=None), tmp_path)
    assert any("belum ada" in e for e in errors)


def test_rujukan_rekomendasi_tidak_ada(tmp_path):
    items = tujuh()
    items[0]["dari_rekomendasi"] = [5]
    errors, _ = plan_mod.check(siapkan(tmp_path, items), tmp_path)
    assert any("tidak ada" in e for e in errors)


def test_video_tanpa_footage_wajib_masuk_daftar_dicari(tmp_path):
    items = tujuh()                                        # video: item 0,2,4,6 (skit), 1 (fakta), 5 (bicara)
    errors, _ = plan_mod.check(siapkan(tmp_path, items, footage=()), tmp_path)
    assert any("tidak masuk daftar_footage_dicari" in e for e in errors)
    daftar = [{"untuk_item": [0, 1, 2, 4, 5, 6], "kata_kunci_en": ["messy boarding room"],
               "kata_kunci_id": ["kamar kos berantakan"], "durasi_detik": 10, "orientasi": "9:16", "jumlah_klip": 4}]
    errors, _ = plan_mod.check(siapkan(tmp_path, items, footage=(), daftar=daftar), tmp_path)
    assert errors == []


@pytest.mark.parametrize("fmt", ["poster", "carousel"])
def test_konten_gambar_boleh_direncanakan_tanpa_footage(tmp_path, fmt):
    items = tujuh()
    for it in items:
        it["format"] = fmt
    errors, warns = plan_mod.check(siapkan(tmp_path, items, footage=()), tmp_path)     # mode footage: gambar tidak butuh klip
    assert errors == [] and not any(fmt in w for w in warns)


def test_tiap_format_punya_tepat_satu_pembuat():
    """Format yang direncanakan harus bisa dikerjakan: oleh pembuat video atau pembuat gambar, tidak keduanya."""
    from dalang import edit, gambar

    assert edit.FORMAT_ANIMASI | gambar.FORMAT_GAMBAR == {f.value for f in Format}
    assert not edit.FORMAT_ANIMASI & gambar.FORMAT_GAMBAR


def mode(tmp_path, isi):
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "produksi.yaml").write_text(isi, encoding="utf-8")


def test_mode_animasi_tidak_menuntut_footage(tmp_path):
    rencana = siapkan(tmp_path, tujuh(), footage=())
    mode(tmp_path, "mode_video: animasi\n")
    assert plan_mod.check(rencana, tmp_path)[0] == []


@pytest.mark.parametrize("isi", ["mode_video: footage\n", "mode_video: salah-ketik\n", "{rusak", ""])
def test_selain_animasi_footage_tetap_dituntut(tmp_path, isi):
    rencana = siapkan(tmp_path, tujuh(), footage=())
    mode(tmp_path, isi)
    assert any("daftar_footage_dicari" in e for e in plan_mod.check(rencana, tmp_path)[0])


def test_item_footage_di_mode_animasi_wajib_punya_klip_atau_masuk_daftar_dicari(tmp_path):
    items = tujuh()
    items[0]["cara_produksi"] = "footage"
    rencana = siapkan(tmp_path, items, footage=())
    mode(tmp_path, "mode_video: animasi\n")
    galat = plan_mod.check(rencana, tmp_path)[0]
    assert len(galat) == 1 and galat[0].startswith("item 0") and "daftar_footage_dicari" in galat[0]      # item lain tetap animasi


def test_item_footage_lolos_bila_klip_cukup_atau_diminta(tmp_path):
    items = tujuh()
    items[0]["cara_produksi"] = "footage"
    mode(tmp_path, "mode_video: animasi\n")
    assert plan_mod.check(siapkan(tmp_path, items, footage=("skit",)), tmp_path)[0] == []
    diminta = [{"untuk_item": [0], "kata_kunci_en": ["messy boarding room"], "durasi_detik": 8, "orientasi": "9:16", "jumlah_klip": 3}]
    assert plan_mod.check(siapkan(tmp_path, items, footage=(), daftar=diminta), tmp_path)[0] == []


@pytest.mark.parametrize("fmt", ["before_after", "reels_bicara"])
def test_footage_asli_hanya_untuk_montase_b_roll(tmp_path, fmt):
    items = tujuh()
    items[0].update(format=fmt, cara_produksi="footage")
    mode(tmp_path, "mode_video: animasi\n")
    galat = plan_mod.check(siapkan(tmp_path, items), tmp_path)[0]
    assert any("hanya untuk format reels_broll" in e for e in galat)


def test_cara_produksi_hanya_untuk_format_video(tmp_path):
    items = tujuh()
    items[0].update(format="poster", cara_produksi="footage")
    mode(tmp_path, "mode_video: animasi\n")
    assert any("hanya untuk format" in e for e in plan_mod.check(siapkan(tmp_path, items, footage=()), tmp_path)[0])
    items[0].update(format="poster", cara_produksi="animasi")
    assert any("hanya untuk format video" in e for e in plan_mod.check(siapkan(tmp_path, items, footage=()), tmp_path)[0])


def test_papan_mencatat_cara_produksi_item(tmp_path):
    items = [it(0, cara_produksi="footage"), it(1, tgl="2026-12-02")]
    rencana = siapkan(tmp_path, items)
    papan = Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")
    tugas = papan.add_plan(rencana)
    assert "[produksi: footage]" in tugas[0].catatan and "[produksi" not in tugas[1].catatan


def test_skema_dan_cadangan_opsional():
    p = Plan(minggu="2026-W49", items=[it(0)])
    assert p.items[0].format_cadangan is None
    with pytest.raises(ValueError):
        Plan(minggu="2026-W49", items=[it(0, format_cadangan="reels_broll")])
    with pytest.raises(ValueError):
        Plan(minggu="2026-W49", items=[it(0, alasan="")])


def test_papan_tanpa_logika_rekaman(tmp_path):
    board = Board(tmp_path / "b.csv", tmp_path / "b.log")
    t = board.add_plan(siapkan(tmp_path, tujuh()))[0]
    assert t.id == "T49-01" and t.pic.value == "Operator"
    assert t.tenggat_rekaman == "" and t.format_cadangan == ""


def test_target_seminggu_dari_config(tmp_path):
    rencana = siapkan(tmp_path, tujuh())
    assert any("target 10" in w for w in plan_mod.check(rencana, tmp_path)[1])
    mode(tmp_path, "mode_video: animasi\nkonten_seminggu: 7\n")
    assert not any("jumlah konten" in w for w in plan_mod.check(rencana, tmp_path)[1])
    mode(tmp_path, "konten_seminggu: banyak\n")
    assert plan_mod.konten_seminggu(tmp_path) == 10


def test_dua_video_sehari_harus_ada_yang_pendek(tmp_path):
    items = [it(0, tgl="2026-12-01"), it(1, tgl="2026-12-01", jam="12:00")]
    for x in items:
        x["format"] = "reels_broll"
    assert any("tanpa yang pendek" in e for e in plan_mod.cek_pendek(siapkan(tmp_path, items)))
    items[1]["pendek"] = True
    assert plan_mod.cek_pendek(siapkan(tmp_path, items)) == []
    items[1]["format"] = "story"
    assert any("hanya untuk format reels_broll" in e for e in plan_mod.cek_pendek(siapkan(tmp_path, items)))
