"""Gambar jadi sampai ke admin: diperiksa QA, dikirim ke Telegram/Discord, disetujui atau direvisi."""

import asyncio
import json
import os

import pytest
import yaml
from test_gambar import BRAND, TID, folder, siapkan
from test_revisi import tulis

from dalang import gambar, keputusan, perintah, persetujuan, revisi
from dalang import discord_bot as dc
from dalang import hasil as hasil_mod
from dalang import telegram_bot as tb
from dalang.agents import kreatif as k
from dalang.agents import qa
from dalang.schemas import Format, KreatifOutput, Status

CAPTION = "Aturan kosan Ujang. Kamu berani tinggal di sini?"


def jadi(tmp_path, n=1, format=Format.poster, teks=("ATURAN KOSAN UJANG",), caption=CAPTION, status=Status.dirender):
    """Keadaan sesudah pemotretan: gambar, desain, laporan, caption, dan status papan."""
    b = siapkan(tmp_path, format=format)
    halaman = []
    for i in range(1, n + 1):
        tulis(folder(tmp_path, f"halaman_{i:02d}.html"), "<h1>x</h1>")
        os.utime(folder(tmp_path, f"halaman_{i:02d}.html"), (1_000_000, 1_000_000))
        tulis(tmp_path / "racik" / "output" / TID / f"gambar_{i:02d}.jpg", f"gambar {i}")
        os.utime(tmp_path / "racik" / "output" / TID / f"gambar_{i:02d}.jpg", (1_000_100, 1_000_100))
        halaman.append({"berkas": f"halaman_{i:02d}.html", "teks": list(teks)})
    tulis(tmp_path / "racik" / "work" / TID / "laporan_gambar.json", json.dumps({"halaman": halaman}))
    tulis(tmp_path / "data" / "tasks" / TID / "caption.json",
          json.dumps({"caption": caption, "hashtags": ["#anakkos", "#bandung"]}))
    for s in (Status.siap_diedit, Status.dianalisis, status):
        if b.get(TID).status != s:
            b.set_status(TID, s)
    if status == Status.siap_disetujui:
        b.set_status(TID, Status.siap_disetujui)
    return b


def siap(tmp_path, **kw):
    b = jadi(tmp_path, **kw)
    b.set_status(TID, Status.siap_disetujui)
    return b


# ------------------------------------------------------------ bahan dan pemeriksaan QA
def test_hasil_akhir_gambar_berisi_teks_tiap_halaman(tmp_path):
    jadi(tmp_path, n=2, format=Format.carousel)
    h, kurang = hasil_mod.kumpulkan(TID, tmp_path)
    assert kurang == [] and h.jenis == "gambar" and h.narasi == "" and h.caption == CAPTION
    assert h.teks_layar == ["halaman 1: ATURAN KOSAN UJANG", "halaman 2: ATURAN KOSAN UJANG"]


@pytest.mark.parametrize("rusak, pesan", [
    (lambda r: (r / "racik" / "work" / TID / "laporan_gambar.json").unlink(), "teks gambar"),
    (lambda r: os.utime(folder(r, "halaman_01.html"), (2_000_000, 2_000_000)), "berubah"),
    (lambda r: (r / "racik" / "output" / TID / "gambar_02.jpg").unlink(), "halaman"),
    (lambda r: (r / "data" / "tasks" / TID / "caption.json").unlink(), "caption"),
])
def test_bahan_gambar_yang_tak_lengkap_dilaporkan(tmp_path, rusak, pesan):
    jadi(tmp_path, n=2, format=Format.carousel)
    rusak(tmp_path)
    _, kurang = hasil_mod.kumpulkan(TID, tmp_path)
    assert any(pesan in x for x in kurang), kurang


def periksa(tmp_path):
    tulis(tmp_path / "config" / "pillars.yaml",
          yaml.safe_dump({"lore": {"hashtags": ["#anakkos", "#bandung"], "goal": "x", "audience": []}}))
    out = KreatifOutput.model_construct(id=TID, format="poster", hook="Aturan kosan Ujang", struktur=[], caption="", cta="",
                                        hashtag=[], naskah_bicara=None)
    m = k.Masukan(id=TID, minggu="2026-W50", pilar="lore", format="poster", judul_kerja="Aturan kosan")
    return out, m


def test_qa_gambar_bertahap_render_dan_meneruskan_status(tmp_path):
    b = jadi(tmp_path)
    out, m = periksa(tmp_path)
    rep = qa.jalankan(m, out, None, tmp_path, tanpa_llm=True)
    assert rep.tahap == "render" and rep.lolos, rep.masalah
    assert rep.diperiksa == ["teks pada gambar", "caption akhir"]
    qa.simpan(rep, tmp_path, board=b)
    assert b.get(TID).status == Status.siap_disetujui


def test_qa_gambar_menolak_fakta_palsu_pada_gambar(tmp_path):
    b = jadi(tmp_path, teks=("KATA BUPATI SAH",))
    out, m = periksa(tmp_path)
    rep = qa.jalankan(m, out, None, tmp_path, tanpa_llm=True)
    assert not rep.lolos and any(x.startswith("fakta") for x in rep.masalah)
    qa.simpan(rep, tmp_path, board=b)
    assert b.get(TID).status == Status.revisi_edit


def test_konteks_qa_menyebut_gambar_bukan_video(tmp_path):
    jadi(tmp_path)
    out, m = periksa(tmp_path)
    h, _ = hasil_mod.kumpulkan(TID, tmp_path)
    teks = qa.bangun_konteks(out, m, [], tmp_path, h)
    assert "HASIL AKHIR GAMBAR" in teks and "ATURAN KOSAN" in teks and "Narasi" not in teks and "VIDEO" not in teks


# ------------------------------------------------------------ meja persetujuan
def item(tmp_path):
    return keputusan.cari(tmp_path, "tayang", TID)


def test_menunggu_keputusan_membawa_gambar_dan_versi(tmp_path):
    siap(tmp_path, n=3, format=Format.carousel)
    a = item(tmp_path)
    assert a.teks.startswith(f"GAMBAR {TID}") and CAPTION in a.teks and a.reel is None and len(a.gambar) == 3
    tulis(a.gambar[1], "gambar baru yang lebih panjang")
    assert item(tmp_path).versi != a.versi                                    # tombol lama ditolak sesudah gambar berubah


def test_revisi_dari_bot_memanggil_nakula(tmp_path):
    b = siap(tmp_path)
    a = item(tmp_path)
    dipanggil = []
    keputusan.putuskan(tmp_path, "tayang", TID, a.versi, "revisi", "warna lebih terang", "Telegram",
                       pekerja=lambda r: dipanggil.append("video"), pekerja_cepat=lambda r: None)
    assert b.get(TID).status == Status.revisi_edit and dipanggil == ["video"]
    job = revisi.baca(TID, tmp_path)
    assert (job["mode"], job["catatan"]) == ("revisi", "warna lebih terang")


def test_perintah_edit_dari_chat_berlaku_untuk_gambar(tmp_path):
    siap(tmp_path)
    state = {}
    pilihan = perintah.jalankan(tmp_path, "edit", state)
    assert [d for _, d, _ in pilihan.tombol] == [f"q:revisi:{TID}"]
    tanya = perintah.jalankan(tmp_path, f"edit {TID} judul lebih besar", state, dari="discord")
    assert "gambar" in tanya.teks.lower()
    hasil = perintah.konfirmasi(tmp_path, tanya.tombol[0][1], state, pekerja=lambda r: None, dari="discord")
    assert "mulai merevisi" in hasil and revisi.baca(TID, tmp_path)["catatan"] == "judul lebih besar"


def test_konfirmasi_lama_batal_bila_gambar_berubah(tmp_path):
    siap(tmp_path)
    state = {}
    tanya = perintah.jalankan(tmp_path, f"edit {TID} judul lebih besar", state)
    tulis(gambar.hasil(TID, tmp_path)[0], "gambar yang sudah lain sekali")
    assert "berubah" in perintah.konfirmasi(tmp_path, tanya.tombol[0][1], state, pekerja=lambda r: None)


def test_kegagalan_revisi_gambar_disebut_gambar(tmp_path):
    b = siap(tmp_path)
    persetujuan.putuskan_tayang(b, TID, False, "uji", "ganti")
    tulis(tmp_path / "data" / "tasks" / TID / "revisi.json",
          json.dumps({"id": TID, "mode": "revisi", "status": "gagal", "pesan": "kuota habis", "diminta": 1}))
    ((_, teks),) = keputusan.kegagalan(tmp_path)
    assert teks.startswith(f"GAGAL revisi gambar {TID}")


class Transport:
    def __init__(self):
        self.panggilan = []

    def __call__(self, method, payload, files=None):
        self.panggilan.append((method, payload, {n: p.name for n, p in (files or {}).items()}))
        return {"ok": True, "result": {"message_id": 1}}


@pytest.mark.parametrize("n", [1, 3])
def test_telegram_mengirim_gambar_lalu_tombol(tmp_path, n):
    siap(tmp_path, n=n, format=Format.carousel if n > 1 else Format.poster)
    t = Transport()
    tg = tb.Telegram("t", "1", transport=t, log_path=tmp_path / "tg.log")
    assert tb.kirim_menunggu(tg, tmp_path, {}, gerbang="tayang") == 1
    (metode, muatan, berkas), (pesan, isi, _) = t.panggilan
    assert pesan == "sendMessage" and [b["text"] for b in isi["reply_markup"]["inline_keyboard"][0]] == ["✅ Setuju", "✏️ Revisi"]
    if n == 1:
        assert metode == "sendPhoto" and berkas == {"photo": "gambar_01.jpg"} and TID in muatan["caption"]
    else:
        media = json.loads(muatan["media"])
        assert metode == "sendMediaGroup" and list(berkas.values()) == ["gambar_01.jpg", "gambar_02.jpg", "gambar_03.jpg"]
        assert [m["media"] for m in media] == [f"attach://{k}" for k in berkas] and {m["type"] for m in media} == {"photo"}


def test_jenis_berkas_unggahan_telegram_sesuai_isinya():
    assert tb.jenis_berkas("a.jpg") == "image/jpeg" and tb.jenis_berkas("reel.mp4") == "video/mp4"


def test_discord_mengirim_semua_gambar_dalam_satu_pesan(tmp_path):
    siap(tmp_path, n=3, format=Format.carousel)
    kiriman = []

    class Tujuan:
        async def send(self, teks, view=None, file=None, files=None):
            kiriman.append((teks, [f.filename for f in files or []], len(view.children)))

    async def jalan():
        klien = dc._klien(tmp_path, "1", "", lambda s: None)

        async def tujuan():
            return Tujuan()

        klien._tujuan = tujuan
        await klien._kirim()
        await klien.close()

    asyncio.run(jalan())
    ((teks, nama, tombol),) = kiriman
    assert teks.startswith(f"GAMBAR {TID}") and tombol == 2
    assert nama == [f"{TID}_1.jpg", f"{TID}_2.jpg", f"{TID}_3.jpg"]


def test_pratinjau_dry_run_menyebut_jumlah_gambar(tmp_path):
    from dalang import bot

    siap(tmp_path, n=2, format=Format.carousel)
    baris = []
    bot.pratinjau_kiriman(tmp_path, baris.append)
    assert any("2 gambar" in x for x in baris)
