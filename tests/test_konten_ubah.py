"""Buat dan ubah konten oleh admin: nomor ID aman, jadwal/konsep/caption punya akibat berbeda, fakta tetap diperiksa."""
import json

import pytest

from dalang import arsip, konten, perintah, persetujuan
from dalang.board import Board
from dalang.schemas import Status

M = "2027-W02"


def papan(root):
    return Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")


def tulis(root, rel, isi):
    f = root / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(isi if isinstance(isi, str) else json.dumps(isi, ensure_ascii=False), encoding="utf-8")


def baca(root, rel):
    return json.loads((root / rel).read_text(encoding="utf-8"))


@pytest.fixture
def root(tmp_path):
    tulis(tmp_path, "config/akun.yaml", (konten.ROOT / "config" / "akun.yaml").read_text(encoding="utf-8"))
    return tmp_path


def baru(root, judul="Ujang nyuci pakai sampo", jam="10:00", **kw):
    isi = {"minggu": M, "pilar": "skit", "format_": "reels_broll", "tanggal": "2027-01-12", "jam": jam, "judul": judul, **kw}
    return konten.tambah(*isi.values(), "uji", root)


def test_konten_baru_direncanakan_dan_nomornya_di_atas_rencana_serta_arsip(root):
    tulis(root, f"data/plans/{M}.json", {"minggu": M, "items": [{"judul_kerja": f"item {i}"} for i in range(6)]})
    a = baru(root)
    assert a.id == "T02-07" and a.status == Status.direncanakan                 # bukan 01: item rencana 1-6 punya konsep sendiri
    arsip.hapus(a.id, "uji", root)
    assert baru(root, jam="11:00").id == "T02-08"                                # nomor di arsip tidak dipakai ulang


@pytest.mark.parametrize("ubah, pesan", [
    (dict(tanggal="2027-01-25"), "di minggu"),
    (dict(jam="25:00"), "JJ:MM"),
    (dict(pilar="lowongan"), "[Pp]ilar"),
    (dict(format_="film"), "Format harus"),
    (dict(judul="Bupati nyuri galon"), "instansi"),
    (dict(judul="Halo [NAMA]"), "kurung siku"),
])
def test_isian_salah_atau_klaim_karangan_ditolak_tanpa_menulis(root, ubah, pesan):
    with pytest.raises(konten.KontenGagal, match=pesan):
        baru(root, **ubah)
    assert papan(root).list() == []


def test_cara_footage_ditandai_dan_tidak_bisa_diam_diam_jadi_animasi(root):
    from dalang import revisi

    t = konten.tambah(M, "skit", "reels_broll", "2027-01-12", "10:00", "Deretan unit siap jalan-jalan", "uji", root, cara="footage")
    assert konten.TANDA_FOOTAGE in t.catatan and t.catatan.startswith("dibuat manual")
    persetujuan.putuskan_rencana(papan(root), M, [{"id": t.id, "putusan": "setuju"}], "uji")
    assert "footage asli" in revisi.alasan_tak_bisa_buat(papan(root).get(t.id), root)          # tombol animasi tidak ditawarkan
    with pytest.raises(konten.KontenGagal, match="Footage asli baru bisa"):
        konten.ubah(t.id, {"format": "reels_bicara"}, "uji", root)


@pytest.mark.parametrize("format_", ["reels_bicara", "poster"])
def test_footage_ditolak_untuk_format_yang_tidak_didukung(root, format_):
    with pytest.raises(konten.KontenGagal, match="Footage asli baru bisa"):
        konten.tambah(M, "skit", format_, "2027-01-12", "10:00", "Deretan unit", "uji", root, cara="footage")
    assert papan(root).list() == []


def test_chat_tanda_footage_hanya_di_ujung(root):
    state = {}
    b = perintah.jalankan(root, "/tambah 2027-W02 skit reels_broll 2027-01-12 10:00 Kumpulan footage skit #footage", state, kini=1000.0)
    assert "footage asli" in b.teks
    perintah.konfirmasi(root, b.tombol[0][1], state, kini=1001.0)
    t = papan(root).list()[0]
    assert t.judul_kerja == "Kumpulan footage skit" and konten.TANDA_FOOTAGE in t.catatan
    b = perintah.jalankan(root, "/tambah 2027-W02 skit reels_broll 2027-01-13 10:00 Kumpulan footage skit", state, kini=1002.0)
    perintah.konfirmasi(root, b.tombol[0][1], state, kini=1003.0)
    assert konten.TANDA_FOOTAGE not in papan(root).list()[1].catatan                              # kata di judul bukan perintah


def test_jadwal_bentrok_ditolak(root):
    baru(root)
    with pytest.raises(konten.KontenGagal, match="Bentrok"):
        baru(root, judul="Konten lain di jam sama")


def siapkan(root, status=Status.disetujui):
    tulis(root, f"data/plans/{M}.json", {"minggu": M, "items": [
        {"judul_kerja": "Judul lama", "pilar": "skit", "format": "reels_broll", "tanggal_tayang": "2027-01-12", "jam_tayang": "10:00",
         "konsep": {"x": 1}, "dari_rekomendasi": [0]}]})
    papan(root).add(konten.Task(id="T02-01", minggu=M, pilar="skit", format="reels_broll", judul_kerja="Judul lama",
                                tanggal_tayang="2027-01-12", jam_tayang="10:00", status=status))
    tulis(root, "data/tasks/T02-01/kreatif.json", {"caption": "Caption lama di sini"})


def test_ubah_jadwal_tidak_mengubah_status_dan_rencana_ikut(root):
    siapkan(root, Status.terjadwal)
    r = konten.ubah("T02-01", {"tanggal": "2027-01-14", "jam": "19.00"}, "uji", root)
    t = papan(root).get("T02-01")
    assert (t.tanggal_tayang, t.jam_tayang, t.status) == ("2027-01-14", "19:00", Status.terjadwal) and r["akibat"] == ["Hanya jadwal; status tetap."]
    assert baca(root, f"data/plans/{M}.json")["items"][0]["konsep"] == {"x": 1}


def test_ganti_judul_kembali_direncanakan_naskah_disisihkan_konsep_lama_dibuang(root):
    siapkan(root)
    konten.ubah("T02-01", {"judul": "Judul baru yang lebih pas"}, "uji", root)
    t = papan(root).get("T02-01")
    assert t.status == Status.direncanakan and t.judul_kerja == "Judul baru yang lebih pas"
    assert not (root / "data/tasks/T02-01").exists() and list((root / "data/arsip/_ganti").rglob("kreatif.json"))
    item = baca(root, f"data/plans/{M}.json")["items"][0]
    assert item["judul_kerja"] == t.judul_kerja and item["konsep"] is None and item["dari_rekomendasi"] == []
    assert arsip.daftar(root) == []                                                # sisihan tidak muncul sebagai arsip
    h = arsip.hapus("T02-01", "uji", root)
    arsip.pulihkan(h["arsip"], "uji", root)                                        # rencana ikut diperbarui, jadi bisa dipulihkan


def test_judul_tidak_bisa_diganti_setelah_video_dibuat(root):
    siapkan(root, Status.siap_disetujui)
    with pytest.raises(konten.KontenGagal, match="sudah dibuat"):
        konten.ubah("T02-01", {"judul": "Judul baru yang lebih pas"}, "uji", root)


@pytest.mark.parametrize("status", [Status.siap_disetujui, Status.terjadwal, Status.revisi_edit])
def test_ubah_caption_kembali_diperiksa_qa(root, status):
    siapkan(root, status)
    tulis(root, "data/tasks/T02-01/caption.json", {"caption": "Caption lama di sini", "hashtags": []})
    qa = []
    konten.ubah("T02-01", {"caption": "Caption baru tanpa klaim apa pun"}, "uji", root, periksa_qa=lambda r, i: qa.append(i))
    assert papan(root).get("T02-01").status == Status.dirender and qa == ["T02-01"]
    assert baca(root, "data/tasks/T02-01/caption.json")["caption"] == baca(root, "data/tasks/T02-01/kreatif.json")["caption"] == "Caption baru tanpa klaim apa pun"


@pytest.mark.parametrize("status, ubah", [(Status.tayang, {"jam": "11:00"}), (Status.dibatalkan, {"jam": "11:00"})])
def test_yang_tayang_atau_batal_tidak_bisa_diubah(root, status, ubah):
    siapkan(root, status)
    with pytest.raises(konten.KontenGagal):
        konten.ubah("T02-01", ubah, "uji", root)


def test_konten_manual_tidak_bisa_diminta_revisi_rencana(root):
    t = baru(root)
    with pytest.raises(persetujuan.PutusanGagal, match="buatan manual"):
        persetujuan.putuskan_rencana(papan(root), M, [{"id": t.id, "putusan": "revisi", "catatan": "ganti"}], "uji")
    persetujuan.putuskan_rencana(papan(root), M, [{"id": t.id, "putusan": "setuju"}], "uji")
    assert papan(root).get(t.id).status == Status.disetujui


def test_chat_tambah_dan_ubah_dikonfirmasi_dulu(root):
    state = {}
    b = perintah.jalankan(root, "/tambah 2027-W02 skit poster 2027-01-12 10:00 Cek jas hujan dulu", state, kini=1000.0)
    assert papan(root).list() == [] and b.tombol
    assert "ditambahkan" in perintah.konfirmasi(root, b.tombol[0][1], state, kini=1001.0)
    b = perintah.jalankan(root, "ubah T02-01 jadwal 2027-01-14 19:00", state, kini=1002.0)
    assert papan(root).get("T02-01").jam_tayang == "10:00" and b.tombol
    assert "diubah" in perintah.konfirmasi(root, b.tombol[0][1], state, kini=1003.0)
    assert papan(root).get("T02-01").jam_tayang == "19:00"


def test_kalimat_bebas_berawalan_ubah_atau_tambah_tidak_dibajak():
    assert perintah.urai("ubah latar videonya jadi lebih terang") is None
    assert perintah.urai("tambah satu video lagi dong") is None
    assert perintah.urai("ubah T02-01 judul Baru")[0] == "ubah" and perintah.urai("/ubah")[0] == "ubah"


def test_ubah_hashtag_dirapikan_ditulis_dan_diperiksa_qa(root):
    t = baru(root)
    tulis(root, f"data/tasks/{t.id}/kreatif.json", {"caption": "Caption lama di sini", "hashtag": ["#gangsakedap"]})
    tulis(root, f"data/tasks/{t.id}/caption.json", {"caption": "Caption lama di sini", "hashtags": ["#gangsakedap"]})
    papan(root).set_status(t.id, Status.disetujui, note="uji", actor="uji")
    qa = []
    konten.ubah(t.id, {"hashtag": "#gangsakedap o2h, #O2H  #nazmie"}, "uji", root, periksa_qa=lambda r, i: qa.append(i))
    assert baca(root, f"data/tasks/{t.id}/caption.json") == {"caption": "Caption lama di sini", "hashtags": ["#gangsakedap", "#o2h", "#nazmie"]}
    assert baca(root, f"data/tasks/{t.id}/kreatif.json")["hashtag"] == ["#gangsakedap", "#o2h", "#nazmie"]
    assert qa == [t.id]
    with pytest.raises(konten.KontenGagal, match="Tidak ada yang berubah"):
        konten.periksa_ubah(t.id, {"hashtag": "#gangsakedap #o2h #nazmie"}, root)


@pytest.mark.parametrize("nilai, pesan", [("", "minimal satu"), ("#a-b", "huruf"), (" ".join(f"#t{i}" for i in range(31)), "paling banyak 30")])
def test_hashtag_salah_ditolak(nilai, pesan):
    with pytest.raises(konten.KontenGagal, match=pesan):
        konten.rapikan_hashtag(nilai)
