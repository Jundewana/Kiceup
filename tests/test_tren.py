"""Kartu tren: dipahami dulu, dijembatani ke cerita, lalu dibatasi; dan format dipilih dari data."""
from copy import deepcopy
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
import yaml
from pydantic import ValidationError
from typer.testing import CliRunner

from dalang import brief, pantau, permintaan, plan, tren
from dalang.schemas import Plan

HARI = date(2026, 12, 28)
IDE = {"cara": "kemiripan", "tokoh": "Ujang", "situasi": "Rombongan menyewa satu gerbong.", "kesamaan": "Sama-sama niat berlebihan untuk hal kecil.",
       "kalimat": "Ujang mirip gerbong ungu, penuh sendiri", "belokan": "Yang ikut cuma Mang Galon.", "pilar": "skit", "format": "reels_broll",
       "alasan_format": "Lucunya di gerak rombongannya.", "tanpa_tren": "Ujang memesan tempat untuk rombongan yang tidak ada",
       "kenapa_kita": "Ujang selalu yakin temannya banyak."}
KARTU = {"nama": "Gerbong Ungu", "yakin": True, "arti": "Penggemar menyewa satu gerbong kereta demi konser.", "asal_usul": "Videonya ramai di media sosial.",
         "sumber": [{"url": "https://a.id/x", "tanggal": "2026-12-25"}, {"url": "https://b.id/y", "tanggal": "2026-12-26"}],
         "contoh": [{"teks": f"Kalimat nyata {n}", "sumber": "https://a.id/x"} for n in range(3)],
         "contoh_salah": {"teks": "Lebay amat", "kenapa": "Mengejek penggemarnya."}, "letak_lucu": "Niatnya kelewat serius untuk satu malam.",
         "pro": "Orang kagum kompaknya.", "kontra": "Ada yang memprotes harganya.", "status": "puncak", "perkiraan_basi": "2026-12-31",
         "risiko": "aman", "alasan_risiko": "Tidak menyangkut musibah.", "ide": [IDE, IDE, IDE]}


def kartu(**ubah) -> tren.KartuTren:
    return tren.KartuTren.model_validate({**deepcopy(KARTU), **ubah})


@pytest.mark.parametrize("ubah, pesan", [
    ({"sumber": [{"url": "https://a.id/x", "tanggal": "2026-12-25"}, {"url": "https://www.a.id/z", "tanggal": "2026-12-25"}]}, "2 situs berbeda"),
    ({"contoh": KARTU["contoh"][:2]}, "contoh"), ({"ide": [IDE]}, "tepat 3 ide"), ({"ide": []}, "alasan_lewati"),
    ({"yakin": False, "ide": []}, "ejaan lain"), ({"yakin": False, "ejaan_dicoba": ["a", "b"]}, "tidak diberi ide"),
    ({"asal_usul": "Berawal dari gempa yang melanda kota itu."}, "selalu berisiko"), ({"risiko": "hindari"}, "tidak diberi ide")])
def test_kartu_yang_belum_paham_ditolak(ubah, pesan):
    with pytest.raises(ValidationError, match=pesan):
        kartu(**ubah)


@pytest.mark.parametrize("ubah, tolak", [
    ({}, ""), ({"status": "basi"}, "basi"), ({"perkiraan_basi": "2026-12-27"}, "basi"), ({"risiko": "hindari", "ide": []}, "berisiko"),
    ({"yakin": False, "ejaan_dicoba": ["a", "b"], "ide": []}, "belum pasti"), ({"ide": [], "alasan_lewati": "tidak ada kesamaannya"}, "tidak nyambung")])
def test_hanya_kartu_yang_layak_dipakai(ubah, tolak):
    hasil = tren.alasan_tolak(kartu(**ubah), HARI)
    assert (tolak in hasil) if tolak else hasil == ""


def test_kartu_yang_tidak_dipakai_boleh_ringkas_tanpa_mengarang():
    inti = {k: KARTU[k] for k in ("nama", "yakin", "arti", "status", "perkiraan_basi", "risiko", "alasan_risiko")} | {"sumber": KARTU["sumber"][:1]}
    for ubah in ({"risiko": "hindari"}, {"yakin": False, "alasan_lewati": "artinya berbeda di tiap sumber"}):
        assert tren.alasan_tolak(k := tren.KartuTren.model_validate({**inti, **ubah}), HARI) and tren.tampil(k, HARI)
    with pytest.raises(ValidationError, match="belum diisi"):       # yang mau dipakai tetap harus lengkap
        tren.KartuTren.model_validate({**inti, "alasan_lewati": "tidak ada kesamaannya"})


def test_jalur_cepat_dan_jatah():
    assert tren.cepat(kartu(), HARI) and not tren.cepat(kartu(perkiraan_basi="2027-01-10"), HARI) and not tren.cepat(kartu(status="basi"), HARI)
    assert [tren.maksimal(n) for n in (1, 3, 5, 6, 7)] == [1, 2, 3, 4, 4] and [tren.minimal(n) for n in (1, 3, 5, 6, 7)] == [1, 1, 2, 3, 3]
    assert all(tren.minimal(n) <= tren.maksimal(n) for n in range(1, 30))


@pytest.mark.parametrize("ide, pesan", [
    ({"tanpa_tren": "Ujang naik gerbong sendirian ke kota"}, "masih menyebut trennya"), ({"kenapa_kita": "Semua orang pernah begini."}, "terlalu umum"),
    ({"tokoh": "Kang Cilok"}, "bukan tokoh aktif"), ({"kalimat": "Ujang penuh sendiri"}, "tidak menyebut trennya"),
    ({"belokan": "Ujang dijemput bupati naik mobil."}, "instansi"), ({"pilar": "fakta", "kalimat": "Gerbong ungu muat 4821 orang"}, "angka tanpa sumber")])
def test_dua_uji_jembatan_dan_fakta(ide, pesan):
    assert tren.periksa([kartu()], HARI, tren.ROOT) == []
    assert any(pesan in g for g in tren.periksa([kartu(ide=[{**IDE, **ide}, IDE, IDE])], HARI, tren.ROOT))


def test_tokoh_film_boleh_jadi_pembanding():
    doom = {**IDE, "tokoh": "Pak Dudung", "kalimat": "Pak Dudung mirip Doctor Doom, datangnya bikin dunia berhenti", "belokan": "Bedanya, yang ini nagih listrik.",
            "tanpa_tren": "Pak Dudung datang dan semua membeku", "kenapa_kita": "Pak Dudung cuma bayangan, jadi terasa seperti penjahat besar."}
    assert tren.periksa([kartu(nama="Doctor Doom", ide=[doom] * 3)], HARI, tren.ROOT) == []


def test_bentuk_yang_dipinjam_tidak_wajib_menyebut_nama_trennya():
    assert tren.periksa([kartu(ide=[{**IDE, "cara": "format", "kalimat": "Di gang ini, dilarang yakin"}, IDE, IDE])], HARI, tren.ROOT) == []


def test_sumber_lama_ditolak():
    lama = [{"url": f"https://{x}.id/x", "tanggal": "2026-10-01"} for x in "ab"]
    assert any("lebih dari 45 hari" in g for g in tren.periksa([kartu(sumber=lama)], HARI, tren.ROOT))


# ---------------------------------------------------------------- di dalam brief
def tulis(root, **ubah):
    d = {"minggu": "2026-W53", "tanggal_riset": HARI.isoformat(), "kartu_tren": [deepcopy(KARTU)], "rekomendasi": [
        {"ide": "Ujang memesan gerbong", "pilar": "skit", "format": "reels_broll", "hook_contoh": "Gerbongnya penuh sendiri", "alasan": "sedang ramai", "rujukan": ["kartu_tren.0"]}], **ubah}
    p = root / "data" / "briefs" / "2026-W53.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("---\n" + yaml.safe_dump(d, allow_unicode=True) + "---\n\nisi\n", encoding="utf-8")
    return p


@pytest.fixture
def root(tmp_path):
    (tmp_path / "config").mkdir()
    for n in ("akun.yaml", "pillars.yaml", "tokoh.yaml", "fakta.yaml"):
        (tmp_path / "config" / n).write_text((tren.ROOT / "config" / n).read_text(encoding="utf-8"), encoding="utf-8")
    return tmp_path


def test_tren_dari_artikel_wajib_berkartu(root):
    butir = {"teks": "Orang ramai menyewa gerbong", "sumber": ["https://c.id/z"], "tanggal_sumber": "2026-12-26"}
    with pytest.raises(brief.BriefError, match="belum punya kartu"):
        brief.parse(tulis(root, hook_naik=[butir]), root)
    with pytest.raises(brief.BriefError, match="tidak ada di kartu_tren"):
        brief.parse(tulis(root, hook_naik=[{**butir, "kartu": "Lain"}]), root)
    b, _ = brief.parse(tulis(root, hook_naik=[{**butir, "kartu": "gerbong ungu"}]), root)
    assert b.kartu_tren[0].nama == "Gerbong Ungu"


def test_kartu_yang_dihindari_tidak_bisa_direkomendasikan(root):
    with pytest.raises(brief.BriefError, match="tidak boleh direkomendasikan: berisiko"):
        brief.parse(tulis(root, kartu_tren=[{**KARTU, "risiko": "hindari", "ide": []}]), root)


# ---------------------------------------------------------------- pemakainya
def rencana(n_tren, n=6, tanggal=None):
    return SimpleNamespace(items=[SimpleNamespace(dari_rekomendasi=[0] if i < n_tren else [], konsep=None, tanggal_tayang=tanggal or "2026-12-29") for i in range(n)])


def test_rencana_paling_banyak_enam_dari_sepuluh_tren_dan_belum_basi(root):
    b, _ = brief.parse(tulis(root), root)
    assert plan.cek_tren(rencana(4), b) == []
    assert "5 dari 6 konten memakai tren" in plan.cek_tren(rencana(5), b)[0]
    assert "sudah basi pada 2027-01-02" in plan.cek_tren(rencana(1, tanggal="2027-01-02"), b)[0]
    dari_pola = SimpleNamespace(terpilih=0, kandidat=[SimpleNamespace(pola=["kartu_tren.0"])])
    r = rencana(0)
    for it in r.items[:5]:
        it.konsep = dari_pola
    assert "5 dari 6" in plan.cek_tren(r, b)[0] and Plan


def test_jatah_tren_harus_terisi_dan_dijembatani_di_rencana_baru(root):
    """W53: tujuh kartu siap, hanya satu dipakai, dan pemeriksa meloloskannya."""
    b, _ = brief.parse(tulis(root, kartu_tren=[deepcopy(KARTU), {**deepcopy(KARTU), "nama": "Kata Lain", "ide": [{**IDE, "kalimat": "Ujang bilang kata lain"}] * 3}]), root)
    r = rencana(1)
    r.catatan_operator = []
    assert plan.cek_tren(r, b) == []                                                 # rencana lama tidak ikut ditolak
    (galat,) = plan.cek_tren(r, b, wajib=True)
    assert "baru 1 konten memakai tren, harus 2" in galat and "Kata Lain" in galat and "Gerbong Ungu" not in galat
    r.items[1].konsep = SimpleNamespace(terpilih=0, kandidat=[SimpleNamespace(pola=["kartu_tren.1"])])
    assert plan.cek_tren(r, b, wajib=True) == []
    r.items[0].konsep = SimpleNamespace(terpilih=0, kandidat=[SimpleNamespace(pola=[])])
    assert "tidak menjembataninya" in plan.cek_tren(r, b, wajib=True)[0]
    r = rencana(0)
    r.catatan_operator = [SimpleNamespace(teks="Tren tidak dipakai: minggu berkabung")]
    assert plan.cek_tren(r, b, wajib=True) == []
    r = rencana(0, tanggal="2027-01-02")                                             # semua kartu sudah basi: tidak ada yang diwajibkan
    r.catatan_operator = []
    assert plan.cek_tren(r, b, wajib=True) == []


def test_cepot_menerima_jembatannya_bukan_sekadar_nama(root):
    t = tren.ringkas(kartu())
    assert "Ujang" in t and "belokannya: Yang ikut cuma Mang Galon." in t and "Salah pakai" in t


def test_ide_tren_muncul_paling_atas_di_permintaan_baru(root):
    tulis(root)
    d = permintaan.ide(root, HARI)["ide"]
    assert d[0]["judul"].startswith("Gerbong Ungu") and d[0]["alasan"].startswith("Jalur cepat, basi 3 hari lagi") and d[0]["bentuk"] == "video"
    assert "Jalur cepat" not in "".join(i["alasan"] for i in permintaan.ide(root, HARI + timedelta(days=5))["ide"])


def test_perintah_jalur_cepat_hanya_membuat_draf(monkeypatch):
    from dalang.cli import app

    catat = []
    monkeypatch.setattr(tren, "terbaru", lambda: [kartu(perkiraan_basi=date.today()), kartu(nama="Lama", status="basi")])
    monkeypatch.setattr(permintaan, "buat", lambda *a, **k: catat.append((a, k)) or SimpleNamespace(id="T53-99", tanggal_tayang="x", jam_tayang="y"))
    jalan = lambda *a: CliRunner().invoke(app, ["tren", *a])
    assert "menunggu persetujuan" in jalan("cepat", "gerbong").output and catat[0][1]["tanggal"] == str(date.today())
    assert jalan("cepat", "lama").exit_code == 1 and jalan("cepat", "gerbong", "--ide", "4").exit_code == 1 and len(catat) == 1
    assert "TIDAK DIPAKAI: sudah basi" in jalan().output


# ---------------------------------------------------------------- video atau carousel, pola pembuka
def post(akun, jenis, isi, rasio, hook="Halo", hari_lalu=3):
    return {"akun": akun, "jenis": jenis, "isi": isi, "rasio": rasio, "hook": hook, "tanggal": str(HARI - timedelta(days=hari_lalu)), "permalink": "https://x.id"}


def test_format_disarankan_dari_data_dan_hanya_bila_cukup():
    data = [post(a, j, "info", r) for a in ("satu", "dua") for j, r in (("reels", .8), ("carousel", 1.4)) for _ in range(3)]
    data += [post("satu", "reels", "jualan", 2), post("satu", "carousel", "jualan", 1)]
    saran = {b["isi"]: b["saran"] for b in pantau.video_atau_carousel(data, HARI)}
    assert saran == {"hiburan": "", "info": "carousel", "jualan": ""}
    satu_akun = [post("satu", j, "info", r) for j, r in (("reels", 1), ("carousel", 3)) for _ in range(9)]
    assert pantau.video_atau_carousel(satu_akun, HARI)[1]["saran"] == ""


def test_pola_pembuka_butuh_dua_akun_dan_bukan_hadiah():
    data = [post(a, "reels", "hiburan", 2, "Kirain gampang") for a in ("satu", "dua") for _ in range(3)]
    data += [post("satu", "reels", "hiburan", 9, "Mau ke mana?")] * 6 + [post(a, "reels", "hadiah", 50, "POV dapat hadiah") for a in "abcdef"]
    assert [p["pola"] for p in pantau.pola_hook(data, HARI)] == ["membalik dugaan"]


@pytest.mark.parametrize("caption, isi", [("BAGI-BAGI UANG JAJAN!", "hadiah"), ("5 tips aman boncengan", "info"), ("Promo akhir tahun", "jualan"),
                                          ("Hmmm syulit", "hiburan"), (None, "hiburan")])
def test_isi_diperkirakan_dari_caption(caption, isi):
    assert pantau.isi_dari_caption(caption) == isi
