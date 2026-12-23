"""Keputusan dari ponsel (dipakai bot Telegram dan Discord): apa yang menunggu, tombol berversi, dan pemicu agen."""

import json
import shutil

import pytest
from test_plan import siapkan, tujuh

from dalang import antrean, asal, keputusan, persetujuan, revisi
from dalang.board import Board
from dalang.schemas import Status

W = "2026-W49"


def papan(tmp_path):
    return Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")


def minggu(tmp_path):
    b = papan(tmp_path)
    b.add_plan(siapkan(tmp_path, tujuh()))
    return b


def ke_tayang(tmp_path, b, tid="T49-01", isi=b"video satu"):
    for s in (Status.disetujui, Status.siap_diedit, Status.dianalisis, Status.dirender, Status.siap_disetujui):
        b.set_status(tid, s)
    reel = tmp_path / "racik" / "output" / tid / "reel.mp4"
    reel.parent.mkdir(parents=True, exist_ok=True)
    reel.write_bytes(isi)
    d = tmp_path / "data" / "tasks" / tid
    d.mkdir(parents=True, exist_ok=True)
    (d / "caption.json").write_text(json.dumps({"caption": "Liburan ke Bandung?", "hashtags": ["#bandung"]}), encoding="utf-8")
    return reel


class Pekerja:
    def __init__(self):
        self.dipanggil = []

    def kw(self):
        return {"pekerja": lambda r: self.dipanggil.append("video"), "pekerja_cepat": lambda r: self.dipanggil.append("cepat")}


def putuskan(tmp_path, item, aksi, catatan="", p=None):
    return keputusan.putuskan(tmp_path, item.gerbang, item.id, item.versi, aksi, catatan, "Telegram", **(p or Pekerja()).kw())


def cari(tmp_path, tid):
    return next(i for i in keputusan.daftar_menunggu(tmp_path) if i.id == tid)


def test_catatan_yang_sama_ditulis_sekali_lalu_ditunjuk(tmp_path):
    b = minggu(tmp_path)
    berkas = tmp_path / "data" / "plans" / "2026-W49.json"
    isi = json.loads(berkas.read_text(encoding="utf-8"))
    cuaca = "Musim hujan: tampilkan jas hujan dan jangan dorong berkendara menerobos hujan deras " + "x" * 200
    isi["catatan_operator"] = [{"untuk_item": [0, 1, 2], "jenis": "keselamatan", "teks": cuaca}]
    berkas.write_text(json.dumps(isi), encoding="utf-8")
    teks = {i.id: i.teks for i in keputusan.daftar_menunggu(tmp_path)}
    assert "Catatan:\n- Musim hujan" in teks["T49-01"] and "…" in teks["T49-01"] and "Perhatikan" not in teks["T49-01"]
    assert "sama dengan catatan T49-01" in teks["T49-02"] and "sama dengan catatan T49-01" in teks["T49-03"]
    assert len(teks["T49-02"]) < len(teks["T49-01"]) and "jas hujan" in teks["T49-02"]
    assert b.get("T49-02").status.value == "Direncanakan"


def test_daftar_memuat_rencana_dan_video_yang_menunggu(tmp_path):
    b = minggu(tmp_path)
    ke_tayang(tmp_path, b)
    daftar = keputusan.daftar_menunggu(tmp_path)
    assert [(i.gerbang, i.id) for i in daftar][:2] == [("tayang", "T49-01"), ("rencana", "T49-02")]
    video, rencana = daftar[0], daftar[1]
    assert video.reel.name == "reel.mp4" and "Liburan ke Bandung?" in video.teks and "#bandung" in video.teks
    assert "Konten nomor 1" in rencana.teks and "Slot default" in rencana.teks and rencana.reel is None


def test_pesan_video_memuat_catatan_qa(tmp_path):
    b = minggu(tmp_path)
    ke_tayang(tmp_path, b)
    (tmp_path / "data" / "tasks" / "T49-01" / "qa.json").write_text(
        json.dumps({"tahap": "render", "lolos": True, "skor_qa": 4, "catatan": ["logo merek lain terlihat di klip", "latar bukan Bandung"]}),
        encoding="utf-8")
    teks = cari(tmp_path, "T49-01").teks
    assert "Catatan QA" in teks and "- logo merek lain terlihat di klip" in teks and "- latar bukan Bandung" in teks


def test_kode_tombol_pendek_dan_bisa_diurai(tmp_path):
    minggu(tmp_path)
    item = cari(tmp_path, "T49-02")
    kode = keputusan.kode(item, "batal")
    assert len(kode.encode()) <= 64 and keputusan.urai(kode) == ("rencana", "T49-02", item.versi, "batal")
    for salah in ("plan:2026-W49:ok", "k:r:T49-02:x:z", "k:q:T49-02:x:s", "", "k:r:../x:abc:s"):
        assert keputusan.urai(salah) is None


def test_setuju_rencana_memanggil_cepot(tmp_path):
    b = minggu(tmp_path)
    p = Pekerja()
    pesan = putuskan(tmp_path, cari(tmp_path, "T49-02"), "setuju", p=p)
    assert b.get("T49-02").status == Status.disetujui and "T49-02" in pesan
    assert [j["kunci"] for j in antrean.semua(tmp_path)] == ["naskah-T49-02"] and p.dipanggil == ["cepat"]
    assert b.get("T49-03").status == Status.direncanakan


def test_revisi_rencana_memanggil_kresna(tmp_path):
    b = minggu(tmp_path)
    putuskan(tmp_path, cari(tmp_path, "T49-02"), "revisi", "ganti topik")
    assert b.get("T49-02").status == Status.revisi_rencana and "ganti topik" in b.get("T49-02").catatan
    assert [j["kunci"] for j in antrean.semua(tmp_path)] == [f"rencana-{W}"]


def test_batal_rencana(tmp_path):
    b = minggu(tmp_path)
    putuskan(tmp_path, cari(tmp_path, "T49-02"), "batal")
    assert b.get("T49-02").status == Status.dibatalkan and antrean.semua(tmp_path) == []


def test_setuju_dan_revisi_video(tmp_path):
    b = minggu(tmp_path)
    ke_tayang(tmp_path, b, "T49-01")
    ke_tayang(tmp_path, b, "T49-02")
    putuskan(tmp_path, cari(tmp_path, "T49-01"), "setuju")
    p = Pekerja()
    putuskan(tmp_path, cari(tmp_path, "T49-02"), "revisi", "warna lebih terang", p=p)
    assert b.get("T49-01").status == Status.terjadwal and b.get("T49-02").status == Status.revisi_edit
    assert revisi.baca("T49-02", tmp_path)["catatan"] == "warna lebih terang" and p.dipanggil == ["video"]


def test_tombol_lama_tidak_menyetujui_versi_baru(tmp_path):
    """Video dirender ulang sesudah pesan dikirim: menekan tombol lama tidak boleh menyetujui yang belum ditonton."""
    b = minggu(tmp_path)
    reel = ke_tayang(tmp_path, b)
    lama = cari(tmp_path, "T49-01")
    reel.write_bytes(b"video dirender ulang")
    with pytest.raises(persetujuan.PutusanGagal, match="berubah"):
        putuskan(tmp_path, lama, "setuju")
    assert b.get("T49-01").status == Status.siap_disetujui


def test_tombol_lama_rencana_yang_ditulis_ulang_ditolak(tmp_path):
    b = minggu(tmp_path)
    lama = cari(tmp_path, "T49-02")
    b.set_status("T49-02", Status.revisi_rencana)
    b.set_status("T49-02", Status.direncanakan, judul_kerja="Judul baru hasil revisi")
    with pytest.raises(persetujuan.PutusanGagal, match="berubah"):
        putuskan(tmp_path, lama, "setuju")
    assert b.get("T49-02").status == Status.direncanakan


@pytest.mark.parametrize("aksi, catatan", [("revisi", "  "), ("hapus", ""), ("batal", "")])
def test_keputusan_tidak_sah_pada_video(tmp_path, aksi, catatan):
    b = minggu(tmp_path)
    ke_tayang(tmp_path, b)
    with pytest.raises(persetujuan.PutusanGagal):
        putuskan(tmp_path, cari(tmp_path, "T49-01"), aksi, catatan)
    assert b.get("T49-01").status == Status.siap_disetujui


def test_sudah_diputuskan(tmp_path):
    minggu(tmp_path)
    item = cari(tmp_path, "T49-02")
    putuskan(tmp_path, item, "setuju")
    with pytest.raises(persetujuan.PutusanGagal, match="tidak lagi menunggu"):
        putuskan(tmp_path, item, "batal")


def test_belum_terkirim_sekali_per_versi(tmp_path):
    b = minggu(tmp_path)
    terkirim = {}
    pertama = keputusan.belum_terkirim(tmp_path, terkirim)
    assert len(pertama) == 7
    for i in pertama:
        keputusan.tandai(terkirim, i)
    assert keputusan.belum_terkirim(tmp_path, terkirim) == []
    b.set_status("T49-02", Status.revisi_rencana)
    b.set_status("T49-02", Status.direncanakan, judul_kerja="Ditulis ulang")
    assert [i.id for i in keputusan.belum_terkirim(tmp_path, terkirim)] == ["T49-02"]


def test_hasil_hanya_ke_platform_peminta(tmp_path):
    b = minggu(tmp_path)
    ke_tayang(tmp_path, b)
    asal.catat(tmp_path, "T49-01", "discord")

    def untuk(platform, aktif=("telegram", "discord")):
        return [i.id for i in keputusan.belum_terkirim(tmp_path, {}, "tayang", platform=platform, aktif=list(aktif))]

    assert untuk("discord") == ["T49-01"] and untuk("telegram") == []
    assert untuk("telegram", aktif=("telegram",)) == ["T49-01"]            # peminta tidak aktif: jangan sampai hilang
    asal.hapus(tmp_path, "T49-01")
    assert untuk("discord") == untuk("telegram") == ["T49-01"]             # tanpa peminta: keduanya


def test_tombol_revisi_mencatat_peminta(tmp_path):
    b = minggu(tmp_path)
    ke_tayang(tmp_path, b)
    putuskan(tmp_path, cari(tmp_path, "T49-01"), "revisi", "ganti warna")
    assert asal.baca(tmp_path) == {"T49-01": "telegram"}


def test_kegagalan_dilaporkan(tmp_path):
    b = minggu(tmp_path)
    b.set_status("T49-02", Status.disetujui)
    antrean.antrekan("naskah", "T49-02", tmp_path)
    p = tmp_path / "data" / "jobs" / "naskah-T49-02.json"
    p.write_text(json.dumps({**json.loads(p.read_text(encoding="utf-8")), "status": "gagal", "pesan": "kuota habis", "selesai": 5}), encoding="utf-8")
    daftar = keputusan.kegagalan(tmp_path)
    ((kunci, teks),) = daftar
    assert "T49-02" in teks and "kuota habis" in teks and "5" in kunci
    asal.catat(tmp_path, "T49-02", "discord")                   # kegagalan juga hanya ke platform peminta
    aktif = ["telegram", "discord"]
    assert keputusan.kegagalan_untuk(tmp_path, daftar, "telegram", aktif) == []
    assert keputusan.kegagalan_untuk(tmp_path, daftar, "discord", aktif) == daftar


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="butuh FFmpeg")
def test_pratinjau_kecil_untuk_dikirim(tmp_path):
    import subprocess

    reel = tmp_path / "racik" / "output" / "T49-01" / "reel.mp4"
    reel.parent.mkdir(parents=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=1080x1920:rate=30:duration=1", str(reel)], check=True)
    p = keputusan.pratinjau(reel, tmp_path, "T49-01")
    assert p and p != reel and 0 < p.stat().st_size < 5_000_000
    lebar = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width", "-of", "csv=p=0", str(p)],
                           capture_output=True, text=True).stdout.strip()
    assert lebar == "540"
    assert keputusan.pratinjau(reel, tmp_path, "T49-01") == p                       # disimpan, tidak dibuat ulang
