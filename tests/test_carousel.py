"""Format carousel (dalang/carousel.py): pemilihan bergilir dan pemeriksaan susunan halaman."""

import json

from dalang import carousel


def hal(jenis, judul, isi="", coret=""):
    return {"jenis_halaman": jenis, "teks_layar": judul, "isi": isi, "coret": coret}


MITOS_OK = [
    hal("sampul", "Hujannya cuma lewat, katanya", coret="Hujan cuma lewat sebentar"),
    hal("pembuka", "Di pegunungan, hujan suka balik lagi", "Cuaca berubah cepat saat musim hujan."),
    hal("mitos", "Dahan rapuh bisa patah saat angin", coret="Berteduh di bawah pohon paling aman"),
    hal("mitos", "Jalan licin tetap licin", coret="Sudah pakai jas, boleh ngebut"),
    hal("rekap", "Satu aturan: menepi saat deras"),
    hal("ajakan", "Kirim ke teman yang suka nekat", "Kamu tim Ujang apa tim Euis?"),
]


def test_susunan_mitos_yang_benar_lolos():
    assert carousel.periksa(MITOS_OK, "mitos_fakta") == []


def test_susunan_salah_ditolak_dengan_alasan_jelas():
    salah = [dict(h) for h in MITOS_OK]
    salah[1]["jenis_halaman"] = "ajakan"                                   # halaman 2 bukan sampul kedua, dan dua ajakan
    salah[2]["teks_layar"] = "Mitos: berteduh di bawah pohon aman"         # judul mengulang mitos
    salah[3]["coret"] = ""                                                 # mitos tanpa coret
    err = " | ".join(carousel.periksa(salah, "mitos_fakta"))
    assert "halaman 2" in err and "satu ajakan" in err and "mengulang mitosnya" in err and "`coret` wajib" in err
    assert "halaman 5" not in err


def test_ajakan_dan_sampul_bergaya_iklan_ditolak():
    iklan = [dict(h) for h in MITOS_OK]
    iklan[-1]["teks_layar"] = "Butuh motor buat keliling?"
    assert any("bergaya iklan" in e for e in carousel.periksa(iklan, "mitos_fakta"))


def test_judul_dan_isi_terlalu_panjang_ditolak():
    panjang = [dict(h) for h in MITOS_OK]
    panjang[1]["teks_layar"] = " ".join(["kata"] * 12)
    panjang[1]["isi"] = " ".join(["isi"] * 50)
    err = " | ".join(carousel.periksa(panjang, "mitos_fakta"))
    assert "judul 12 kata" in err and "isi 50 kata" in err


def test_pilih_dari_konsep_lalu_bergilir(tmp_path):
    assert carousel.pilih("T52-03", {"format_cerita": "mitos vs kejadian nyata sehari-hari"}, tmp_path) == "mitos_fakta"
    assert carousel.pilih("T52-03", {"format_cerita": "tipe-tipe orang saat ..."}, tmp_path) == "daftar"
    for tid, f in (("T52-01", "langkah"), ("T52-02", "daftar")):           # minggu ini sudah ada langkah dan daftar
        (tmp_path / "data" / "tasks" / tid).mkdir(parents=True)
        (tmp_path / "data" / "tasks" / tid / "kreatif.json").write_text(json.dumps({"format_carousel": f}), encoding="utf-8")
    assert carousel.pilih("T52-05", {"format_cerita": "POV kamu"}, tmp_path) == "mitos_fakta"
    (tmp_path / "data" / "tasks" / "T52-05").mkdir(parents=True)        # revisi: format tidak berganti
    (tmp_path / "data" / "tasks" / "T52-05" / "kreatif.json").write_text(json.dumps({"format_carousel": "utas"}), encoding="utf-8")
    assert carousel.pilih("T52-05", {"format_cerita": "mitos"}, tmp_path) == "utas"


def test_info_prompt_memuat_susunan_dan_ajakan():
    t = carousel.info_prompt("langkah")
    assert "Langkah demi langkah" in t and "jenis_halaman" in t and "Simpan untuk" in t and "6–9 halaman" in t


CERITA_OK = [
    hal("sampul", "Nenek ikut, si kecil ikut"),
    hal("adegan", "Rencana: tujuh tempat sehari"),
    hal("adegan", "Tempat kedua: si kecil minta pulang"),
    hal("adegan", "Nenek berhenti di tiap bangku"),
    hal("punchline", "Favorit nenek: bangku dekat parkiran"),
    hal("ajakan", "Kirim ke yang lagi nyusun jadwal libur", "WhatsApp"),
]


def test_konsep_lucu_menjadi_format_cerita_kecuali_mitos_dan_tipe(tmp_path):
    lucu = {"format_cerita": "ekspektasi vs kenyataan", "lucu": True}
    assert carousel.pilih("T53-02", lucu, tmp_path) == "cerita"                       # kasus T53-02
    assert carousel.pilih("T53-03", {"format_cerita": "mitos vs kejadian nyata", "lucu": True}, tmp_path) == "mitos_fakta"
    assert carousel.pilih("T53-09", {"format_cerita": "POV kamu"}, tmp_path) != "cerita"    # tidak lucu: giliran informatif


def test_cerita_dan_punchline_sebelum_ajakan():
    assert carousel.periksa(CERITA_OK, "cerita", punchline=True) == []
    tanpa = [h for h in CERITA_OK if h["jenis_halaman"] != "punchline"]
    assert any("punchline" in e for e in carousel.periksa(tanpa, "cerita", punchline=True))
    mitos_lucu = MITOS_OK[:-1] + [hal("punchline", "Hujannya lewat, bolak-balik sampai magrib"), MITOS_OK[-1]]
    assert carousel.periksa(mitos_lucu, "mitos_fakta", punchline=True) == []
    assert any("punchline" in e for e in carousel.periksa(MITOS_OK, "mitos_fakta", punchline=True))


def test_isi_halaman_singkat():
    padat = [dict(h) for h in CERITA_OK]
    padat[0]["isi"] = "Liburan keluarga ke Bandung jadi tantangan baru? Simak cara mengatur tempo agar semua tetap senang."
    padat[2]["isi"] = " ".join(["kata"] * 30)
    err = " | ".join(carousel.periksa(padat, "cerita", punchline=True))
    assert "halaman 1 (`sampul`): isi 15 kata; maks 12" in err and "halaman 3 (`adegan`): isi 30 kata; maks 25" in err


def test_skema_menerima_semua_jenis_halaman():
    """Jenis di carousel.JENIS harus sama dengan Literal skema (eval v10 gagal karena 'adegan'/'punchline' belum di skema)."""
    import typing

    from dalang.schemas import Bagian

    arg = typing.get_args(Bagian.model_fields["jenis_halaman"].annotation)
    assert set(typing.get_args(arg[0])) == set(carousel.JENIS)
