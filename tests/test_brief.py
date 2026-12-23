import copy

import pytest
import yaml

from dalang import brief

BASE = {
    "minggu": "2026-W49",
    "tanggal_riset": "2026-11-30",
    "tren_format": [{"teks": "POV perjalanan wisata dengan teks besar", "sumber": ["https://contoh.id/a"],
                     "bukti": "sedang", "pilar": "skit", "tanggal_sumber": "2026-11-20"}],
    "hook_naik": [],
    "momen_musiman": [{"teks": "Long weekend Natal", "tanggal": "2026-12-24/2026-12-27",
                       "sumber": "https://contoh.id/b"}],
    "rekomendasi": [{"ide": "Montase POV jalan ke Lembang", "pilar": "skit", "format": "reels_broll",
                     "hook_contoh": "Liburan ke Bandung?", "alasan": "Libur Natal mendekat",
                     "rujukan": ["tren_format.0", "momen_musiman.0"]}],
    "tidak_ditemukan": ["Audio trending: tidak ada catatan operator"],
}


def tulis(tmp_path, data, minggu="2026-W49", body="## Ringkasan untuk Perencana\n- Coba POV.\n"):
    p = tmp_path / "data" / "briefs" / f"{minggu}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("---\n" + yaml.safe_dump(data, allow_unicode=True) + "---\n\n" + body, encoding="utf-8")
    return p


def varian(**kw):
    d = copy.deepcopy(BASE)
    d.update(kw)
    return d


def test_valid_dan_terapkan(tmp_path):
    p = tulis(tmp_path, BASE)
    b, body = brief.parse(p)
    assert b.tren_format[0].sumber == ["https://contoh.id/a"] and b.momen_musiman[0].sumber == ["https://contoh.id/b"]
    assert b.tren_format[0].status.value == "baru" and "Coba POV" in body
    dst = brief.apply("2026-W49", root=tmp_path)
    assert dst == tmp_path / "trends" / "brief.md" and dst.exists()


def test_sumber_bukan_url_ditolak(tmp_path):
    d = varian(tren_format=[{"teks": "Tren apa saja ini", "sumber": "katanya viral"}])
    with pytest.raises(brief.BriefError, match="sumber"):
        brief.parse(tulis(tmp_path, d))


def test_bukti_kuat_butuh_dua_sumber(tmp_path):
    d = varian(tren_format=[{"teks": "Tren apa saja ini", "sumber": ["https://a.id/x"], "bukti": "kuat"}])
    with pytest.raises(brief.BriefError, match="≥ 2 sumber"):
        brief.parse(tulis(tmp_path, d))
    d["tren_format"][0]["sumber"] = ["https://a.id/x", "https://b.id/y"]
    d["rekomendasi"][0]["rujukan"] = ["tren_format.0"]
    brief.parse(tulis(tmp_path, d))


def test_pengamatan_manual_wajib_ada_catatan(tmp_path):
    d = varian(pesaing=[{"akun": "@contoh", "pengamatan": "Pakai hook pertanyaan", "sumber": "pengamatan manual"}])
    with pytest.raises(brief.BriefError, match="catatan"):
        brief.parse(tulis(tmp_path, d))
    cat = tmp_path / "data" / "catatan"
    cat.mkdir(parents=True)
    (cat / "2026-W49.md").write_text("pengamatan operator", encoding="utf-8")
    brief.parse(tulis(tmp_path, d))


def test_audio_global_dari_web_judul_saja_bertanggal_dan_masih_baru(tmp_path):
    audio = {"judul": "Judul Lagu - Artis", "platform": "instagram", "sumber": "https://contoh.id/audio",
             "tanggal_sumber": "2026-11-25", "mood": "upbeat", "suasana": "ceria, cocok montase jalan"}
    b, _ = brief.parse(tulis(tmp_path, varian(audio_global=[audio])))           # tanpa catatan operator pun sah
    assert b.audio_global[0].judul == "Judul Lagu - Artis"
    for salah, pesan in (({"judul": "https://x.com/a.mp3"}, "judul"), ({"sumber": "katanya viral"}, "sumber"),
                         ({"tanggal_sumber": "2026-10-01"}, "basi"), ({"tanggal_sumber": None}, "tanggal_sumber"),
                         ({"mood": "galau"}, "mood")):
        with pytest.raises(brief.BriefError, match=pesan):
            brief.parse(tulis(tmp_path, varian(audio_global=[{**audio, **salah}])))


def test_audio_indonesia_dulu_global_paling_banyak_dua(tmp_path):
    def a(n, asal):
        return {"judul": f"Lagu {n} - Artis", "platform": "tiktok", "sumber": "https://contoh.id/audio", "tanggal_sumber": "2026-12-10",
                "mood": "upbeat", "suasana": "ceria, cocok montase jalan", "asal": asal}
    baru = {"tanggal_riset": "2026-12-15"}
    ok, _ = brief.parse(tulis(tmp_path, varian(**baru, audio_global=[a(1, "indonesia"), a(2, "indonesia"), a(3, "global"), a(4, "global")])))
    assert [x.asal for x in ok.audio_global] == ["indonesia", "indonesia", "global", "global"]
    with pytest.raises(brief.BriefError, match="asal global"):
        brief.parse(tulis(tmp_path, varian(**baru, audio_global=[a(1, "global"), a(2, "global"), a(3, "global")])))
    lama, _ = brief.parse(tulis(tmp_path, varian(audio_global=[{**a(n, "global"), "tanggal_sumber": "2026-11-25"} for n in (1, 2, 3)])))
    assert len(lama.audio_global) == 3                       # brief sebelum 15 Des 2026 tidak dihukum surut


def test_audio_judul_saja_dan_butuh_catatan(tmp_path):
    with pytest.raises(brief.BriefError, match="judul"):
        brief.parse(tulis(tmp_path, varian(audio_trending=["https://x.com/a.mp3"])))
    with pytest.raises(brief.BriefError, match="catatan"):
        brief.parse(tulis(tmp_path, varian(audio_trending=["Judul - Artis"])))


def test_rekomendasi_wajib_dan_rujukan_valid(tmp_path):
    with pytest.raises(brief.BriefError, match="rekomendasi kosong"):
        brief.parse(tulis(tmp_path, varian(rekomendasi=[])))
    d = varian()
    d["rekomendasi"][0]["rujukan"] = ["tren_format.7"]
    with pytest.raises(brief.BriefError, match="tidak ada"):
        brief.parse(tulis(tmp_path, d))
    d["rekomendasi"][0]["rujukan"] = ["ngarang.0"]
    with pytest.raises(brief.BriefError, match="rujukan"):
        brief.parse(tulis(tmp_path, d))


def test_batas_lima_butir(tmp_path):
    d = varian(tren_format=[{"teks": f"Tren nomor {i} yang valid", "sumber": "https://a.id/x"} for i in range(6)])
    with pytest.raises(brief.BriefError, match="maks 5"):
        brief.parse(tulis(tmp_path, d))


def test_usulan_hook_pendek(tmp_path):
    ok = {"teks": "Liburan ke Bandung?", "tipe": "pertanyaan", "pilar": "skit", "sumber": "https://a.id/x"}
    brief.parse(tulis(tmp_path, varian(usulan_hook_baru=[ok])))
    panjang = dict(ok, teks="Ini hook yang terlalu panjang sekali untuk layar")
    with pytest.raises(brief.BriefError, match="hook maks"):
        brief.parse(tulis(tmp_path, varian(usulan_hook_baru=[panjang])))


def test_insights_tanpa_data_ditolak(tmp_path):
    with pytest.raises(brief.BriefError, match="insights"):
        brief.parse(tulis(tmp_path, varian(pelajaran_insights=["Reels 7 detik retensinya bagus"])))


def test_tanpa_frontmatter_dan_kosong(tmp_path):
    p = tmp_path / "data" / "briefs" / "2026-W49.md"
    p.parent.mkdir(parents=True)
    p.write_text("# tanpa frontmatter", encoding="utf-8")
    with pytest.raises(brief.BriefError, match="Frontmatter"):
        brief.parse(p)
    with pytest.raises(brief.BriefError, match="kosong"):
        brief.parse(tulis(tmp_path, {"minggu": "2026-W49", "tanggal_riset": "2026-11-30"}))


def test_nama_file_harus_cocok_minggu(tmp_path):
    tulis(tmp_path, BASE, "2026-W50")
    with pytest.raises(brief.BriefError, match="tidak cocok"):
        brief.apply("2026-W50", root=tmp_path)
