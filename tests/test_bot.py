"""Bot Discord (tanpa jaringan) dan pelari kedua bot."""

import asyncio
import time
import threading

import pytest
from test_keputusan import Pekerja, cari, ke_tayang, minggu

from dalang import bot, discord_bot as dc, keputusan
from dalang.schemas import Status

ADMIN = "4242"


def tanggapi(tmp_path, data, user=ADMIN, catatan=None, p=None):
    return dc.tanggapi(tmp_path, user, ADMIN, data, catatan, **(p or Pekerja()).kw())


def tombol(tmp_path, tid, aksi):
    return keputusan.kode(cari(tmp_path, tid), aksi)


def test_hanya_admin_yang_boleh_menekan(tmp_path):
    b = minggu(tmp_path)
    jenis, teks = tanggapi(tmp_path, tombol(tmp_path, "T49-02", "setuju"), user="999")
    assert (jenis, teks) == ("tolak", "Tidak diizinkan.") and b.get("T49-02").status == Status.direncanakan


def test_setuju_langsung(tmp_path):
    b = minggu(tmp_path)
    p = Pekerja()
    jenis, teks = tanggapi(tmp_path, tombol(tmp_path, "T49-02", "setuju"), p=p)
    assert jenis == "selesai" and "T49-02" in teks and b.get("T49-02").status == Status.disetujui and p.dipanggil == ["cepat"]


def test_revisi_meminta_catatan_dulu(tmp_path):
    b = minggu(tmp_path)
    data = tombol(tmp_path, "T49-02", "revisi")
    assert tanggapi(tmp_path, data)[0] == "catatan" and b.get("T49-02").status == Status.direncanakan
    assert tanggapi(tmp_path, data, catatan="ganti topik")[0] == "selesai"
    assert b.get("T49-02").status == Status.revisi_rencana


def test_tombol_usang_ditolak_sebelum_diminta_catatan(tmp_path):
    b = minggu(tmp_path)
    data = tombol(tmp_path, "T49-02", "revisi")
    b.set_status("T49-02", Status.disetujui)
    assert tanggapi(tmp_path, data)[0] == "tolak"
    assert tanggapi(tmp_path, "sembarang")[0] == "tolak"


def test_pesan_discord_dipotong_dan_bertombol(tmp_path):
    b = minggu(tmp_path)
    ke_tayang(tmp_path, b)
    item = cari(tmp_path, "T49-01")
    assert len(dc.potong("x" * 5000)) <= 2000
    assert [(label, keputusan.urai(k)[3]) for label, k in dc.tombol_untuk(item)] == [("Setuju", "setuju"), ("Revisi", "revisi")]


# ------------------------------------------------------------ pelari
ENV = {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_ADMIN_CHAT_ID": "1", "DISCORD_BOT_TOKEN": "d", "DISCORD_ADMIN_USER_ID": "2"}


@pytest.mark.parametrize("env, harap", [
    (ENV, ["telegram", "discord"]),
    ({"TELEGRAM_BOT_TOKEN": "t"}, []),                                   # tanpa chat admin tidak boleh jalan
    ({"DISCORD_BOT_TOKEN": "d"}, []),                                    # tanpa ID admin siapa pun bisa menekan
    ({"DISCORD_BOT_TOKEN": "d", "DISCORD_ADMIN_USER_ID": "2"}, ["discord"]),
])
def test_bot_hanya_jalan_bila_lengkap(env, harap):
    assert bot.terpasang(env) == harap


def test_dry_run_tidak_mengirim_dan_tidak_menyimpan(tmp_path):
    minggu(tmp_path)
    baris = []
    bot.pratinjau_kiriman(tmp_path, baris.append)
    assert len([x for x in baris if "T49-0" in x]) == 7 and not (tmp_path / "data" / "bot").exists()


def test_tanpa_token_berhenti_dengan_petunjuk(tmp_path):
    with pytest.raises(bot.BotGagal, match="TELEGRAM_BOT_TOKEN"):
        bot.jalankan(tmp_path, env={})


def test_hanya_satu_bot_pada_satu_waktu(tmp_path):
    gembok = bot.kunci(tmp_path)
    assert gembok.ambil()
    try:
        with pytest.raises(bot.BotGagal, match="sudah jalan"):
            bot.jalankan(tmp_path, env=ENV, tunggu_kunci=0)
    finally:
        gembok.lepas()


def test_gangguan_jaringan_tidak_mematikan_bot_telegram(tmp_path):
    from dalang import telegram_bot as tb

    henti = threading.Event()
    panggilan = []

    def transport(method, payload, files=None):
        panggilan.append(method)
        if len(panggilan) == 1:
            raise tb.TelegramError("Gagal menghubungi Telegram")
        henti.set()
        return {"ok": True, "result": []}

    catatan = []
    tg = tb.Telegram("t", "1", transport=transport, log_path=tmp_path / "t.log")
    bot.putar_telegram(tmp_path, tg, henti, log=catatan.append, jeda_galat=0)
    assert len(panggilan) >= 2 and any("Telegram" in c for c in catatan)


class Balasan:
    def __init__(self):
        self.pesan, self.modal = [], None

    async def send_message(self, teks, ephemeral=False, view=None):
        self.pesan.append((teks, ephemeral))
        self.view = view

    async def defer(self):
        self.ditunda = True

    async def send_modal(self, modal):
        self.modal = modal


class Pesan:
    def __init__(self):
        self.dilepas = False

    async def edit(self, view=None):
        self.dilepas = view is None


def interaksi(data, user=ADMIN):
    import types

    import discord

    return types.SimpleNamespace(type=discord.InteractionType.component, data={"custom_id": data},
                                 user=types.SimpleNamespace(id=int(user)), response=Balasan(), message=Pesan())


def test_klien_discord_mengirim_tombol_asli_dan_menjalankan_revisi(tmp_path, monkeypatch):
    """Memakai objek discord.py sungguhan (View, Button, Modal, File) tanpa jaringan."""
    from dalang import antrean, revisi

    b = minggu(tmp_path)
    ke_tayang(tmp_path, b)
    monkeypatch.setattr(keputusan, "pratinjau", lambda reel, root, tid: reel)
    monkeypatch.setattr(antrean, "mulai_pekerja", lambda r: None)
    monkeypatch.setattr(revisi, "mulai_pekerja", lambda r: None)
    kiriman = []

    class Tujuan:
        async def send(self, teks, view=None, file=None):
            kiriman.append((teks, [(c.label, c.custom_id) for c in view.children] if view else [], file and file.filename))

    async def jalan():
        klien = dc._klien(tmp_path, ADMIN, "", lambda s: None)

        async def tujuan():
            return Tujuan()

        klien._tujuan = tujuan
        await klien._kirim()
        await klien._kirim()                                      # tidak mengirim ulang
        tombol_revisi = dict(kiriman[0][1])["Revisi"]
        asing = interaksi(tombol_revisi, user="999")
        await klien.on_interaction(asing)
        minta = interaksi(tombol_revisi)
        await klien.on_interaction(minta)
        modal = minta.response.modal
        modal.isi._value = "warna lebih terang"
        kirim = interaksi(tombol_revisi)
        await modal.on_submit(kirim)
        setuju = interaksi(dict(kiriman[1][1])["Setuju"])
        await klien.on_interaction(setuju)
        await klien.close()
        return asing, minta, kirim, setuju

    asing, minta, kirim, setuju = asyncio.run(jalan())
    assert len(kiriman) == 7 and kiriman[0][2] == "T49-01.mp4" and kiriman[1][2] is None
    assert asing.response.pesan == [("Tidak diizinkan.", True)] and asing.response.modal is None
    assert "T49-01" in minta.response.modal.title
    assert b.get("T49-01").status == Status.revisi_edit and "warna lebih terang" in b.get("T49-01").catatan
    assert kirim.response.pesan[0][1] is False and minta.message.dilepas
    assert b.get("T49-02").status == Status.disetujui and setuju.message.dilepas


def pesan_masuk(teks, user=ADMIN, kanal=None, bot_id=1):
    """Pesan Discord tiruan: tanpa `kanal` berarti pesan langsung (DM)."""
    import types

    balasan = []

    async def send(isi=None, view=None, embed=None):
        if embed is not None:                                   # kartu dikirim sebagai embed
            isi = f"{embed.title}\n{embed.description}"
        balasan.append((isi, [c.custom_id for c in view.children] if view else []))

    channel = types.SimpleNamespace(id=kanal or 555, send=send)
    return types.SimpleNamespace(content=teks, author=types.SimpleNamespace(id=int(user), bot=False), channel=channel,
                                 guild=None if kanal is None else object()), balasan


def test_discord_menerima_perintah_dari_admin_saja(tmp_path, monkeypatch):
    from test_perintah import naskah_lolos

    from dalang import revisi

    b = minggu(tmp_path)
    b.set_status("T49-02", Status.disetujui)
    naskah_lolos(tmp_path, "T49-02")
    monkeypatch.setattr(revisi, "mulai_pekerja", lambda r: None)

    async def jalan():
        klien = dc._klien(tmp_path, ADMIN, "", lambda s: None)
        asing, balas_asing = pesan_masuk("!video T49-02", user="999")
        await klien.on_message(asing)
        di_server, balas_server = pesan_masuk("!video T49-02", kanal=777)          # kanal lain: diabaikan
        await klien.on_message(di_server)
        dm, balas = pesan_masuk("!video T49-02")
        await klien.on_message(dm)
        tekan = interaksi(balas[0][1][0])
        await klien.on_interaction(tekan)
        await klien.close()
        return balas_asing, balas_server, balas, tekan

    balas_asing, balas_server, balas, tekan = asyncio.run(jalan())
    assert balas_asing == []
    assert "DISCORD_CHANNEL_ID" in balas_server[0][0] and balas_server[0][1] == []       # diberi tahu, tidak dikerjakan
    assert len(balas[0][1]) == 2 and "T49-02" in balas[0][0]
    assert tekan.response.pesan and tekan.message.dilepas
    assert revisi.baca("T49-02", tmp_path)["mode"] == "buat"


def test_discord_kanal_yang_dipilih_dan_sebutan_bot(tmp_path):
    minggu(tmp_path)

    async def jalan():
        klien = dc._klien(tmp_path, ADMIN, "777", lambda s: None)
        pesan, balas = pesan_masuk("<@12345> !status", kanal=777)
        await klien.on_message(pesan)
        await klien.close()
        return balas

    balas = asyncio.run(jalan())
    assert balas and "T49-01" in balas[0][0]


def balasan_discord(tmp_path, channel_id, *pesan, siapkan=None):
    minggu(tmp_path)

    async def jalan():
        klien = dc._klien(tmp_path, ADMIN, channel_id, lambda s: None)
        if siapkan:
            siapkan(klien)
        out = []
        for teks, kw in pesan:
            m, balas = pesan_masuk(teks, **kw)
            m.mentions = kw.get("mentions", [])
            await klien.on_message(m)
            out.append(balas)
        await klien.close()
        return out

    return asyncio.run(jalan())


def test_discord_menjawab_kalimat_bebas_dan_isi_yang_tak_terbaca(tmp_path):
    bebas, kosong, obrolan = balasan_discord(tmp_path, "777", ("halo dalang", {}), ("", {"kanal": 777}),
                                             ("halo semua", {"kanal": 888}))
    assert "bantuan" in bebas[0][0]
    assert "Message Content Intent" in kosong[0][0]
    assert obrolan == []                                           # obrolan di kanal lain tidak diganggu


def test_discord_disebut_di_kanal_mana_pun_dijawab(tmp_path):
    import types

    def jadi_bot(klien):
        klien._connection.user = types.SimpleNamespace(id=1)

    minggu(tmp_path / "x")

    async def jalan():
        klien = dc._klien(tmp_path / "x", ADMIN, "", lambda s: None)
        jadi_bot(klien)
        m, balas = pesan_masuk("<@1> status", kanal=888)
        m.mentions = [types.SimpleNamespace(id=1)]
        await klien.on_message(m)
        await klien.close()
        return balas

    assert "T49-01" in asyncio.run(jalan())[0][0]


@pytest.mark.parametrize("aktif, harap", [(True, [True]), (False, [True, False])])
def test_isi_pesan_diminta_dan_mundur_bila_belum_diaktifkan(tmp_path, monkeypatch, aktif, harap):
    import discord

    dicoba, catatan = [], []

    async def mulai(self, token, **kw):
        dicoba.append(self.intents.message_content)
        if self.intents.message_content and not aktif:
            raise discord.PrivilegedIntentsRequired(None)

    monkeypatch.setattr(discord.Client, "start", mulai)
    asyncio.run(dc.jalankan(tmp_path, "t", ADMIN, "", log=catatan.append))
    assert dicoba == harap
    assert any("Message Content Intent" in c for c in catatan) is (not aktif)


def slash(user=ADMIN):
    import types

    s = interaksi("", user)
    s.dikirim = []

    async def send(teks, view=None):
        s.dikirim.append((teks, [c.custom_id for c in view.children] if view else []))

    s.followup = types.SimpleNamespace(send=send)
    return s


def test_slash_command_terdaftar_dengan_pilihan_konten(tmp_path, monkeypatch):
    from test_perintah import naskah_lolos

    from dalang import revisi

    b = minggu(tmp_path)
    b.set_status("T49-02", Status.disetujui)
    naskah_lolos(tmp_path, "T49-02")
    monkeypatch.setattr(revisi, "mulai_pekerja", lambda r: None)

    async def jalan():
        klien = dc._klien(tmp_path, ADMIN, "", lambda s: None)
        perintah_slash = {c.name: c for c in klien.tree.get_commands()}
        video = perintah_slash["video"]
        pilihan = await video._params["konten"].autocomplete(slash(), "")
        asing_pilihan = await video._params["konten"].autocomplete(slash("999"), "")
        asing = slash("999")
        await video.callback(asing, konten="T49-02")
        milik = slash()
        await video.callback(milik, konten="T49-02")
        await klien.close()
        return sorted(perintah_slash), pilihan, asing_pilihan, asing, milik

    nama, pilihan, asing_pilihan, asing, milik = asyncio.run(jalan())
    assert nama == ["bantuan", "batalkan", "buat", "edit","hapus", "kirim", "lagu", "loloskan", "naskah", "pelajaran", "pulihkan", "senin", "status", "tambah", "tanya", "ubah",
                    "ulang", "video"]
    assert [c.value for c in pilihan] == ["T49-02"] and asing_pilihan == []
    assert asing.response.pesan == [("Tidak diizinkan.", True)] and asing.dikirim == []
    assert len(milik.dikirim[0][1]) == 2 and revisi.baca("T49-02", tmp_path) is None      # menunggu konfirmasi


def test_discord_tombol_sumber_klip_video_footage_menampilkan_konfirmasi(tmp_path):
    from test_telegram import siapkan_footage

    b = minggu(tmp_path)
    siapkan_footage(tmp_path, b)

    async def jalan():
        klien = dc._klien(tmp_path, ADMIN, "", lambda s: None)
        tekan = interaksi("v:folder:T49-01")
        asing = interaksi("v:folder:T49-01", user="999")
        await klien.on_interaction(tekan)
        await klien.on_interaction(asing)
        await klien.close()
        return tekan, asing

    tekan, asing = asyncio.run(jalan())
    assert "Dari footage asli" in tekan.response.pesan[0][0] and len(tekan.response.view.children) == 2     # Jalankan + Batal
    assert asing.response.pesan == [("Tidak diizinkan.", True)]                                              # hanya admin


def test_discord_thread_progres_diisi_tiap_tahap_berganti(tmp_path):
    from dalang.pesan import Pesan as Kartu

    catatan, nama = [], []

    class Thread:
        id = 55

        async def send(self, teks):
            catatan.append(teks)

    class Terkirim:
        id = 55

        async def create_thread(self, name, **kw):
            nama.append(name)
            return Thread()

        async def edit(self, **kw):
            pass

    class Kanal:
        async def send(self, *a, **kw):
            return Terkirim()

        def get_partial_message(self, mid):
            return Terkirim()

    def kartu(judul, jenis, *baris):
        return Kartu(judul, baris, jenis)

    async def jalan():
        klien = dc._klien(tmp_path, ADMIN, "", lambda s: None)
        klien.get_channel = lambda tid: Thread()
        entri = {"kunci": "minggu-2026-W51"}
        for isi, berakhir in ((kartu("Jadwal 2026-W51 sedang dikerjakan", "kerja", "⏳ Riset tren", "±10%"), False),
                              (kartu("Jadwal 2026-W51 sedang dikerjakan", "kerja", "⏳ Riset tren", "±30%"), False),
                              (kartu("Jadwal 2026-W51 sedang dikerjakan", "kerja", "✓ Riset tren", "⏳ Susun rencana"), False),
                              (kartu("Jadwal 2026-W51 selesai", "sukses", "Rencananya menunggu persetujuan Anda."), True)):
            await klien._progres(Kanal(), entri, isi, berakhir)

    asyncio.run(jalan())
    assert nama == ["Jadwal 2026-W51"]
    assert catatan == ["⏳ Riset tren", "⏳ Susun rencana", "✅ Jadwal 2026-W51 selesai. Rencananya menunggu persetujuan Anda."]


def test_discord_kabar_mengikuti_tempat_diminta(tmp_path):
    state, pm = {}, 900
    sebelum = dc._jejak(state)
    dc.ingatan.catat_pekerjaan(state, "video-T49-01", 1.0)
    dc._ikuti(state, sebelum, pm)
    assert dc._tempat_untuk(state, "video-T49-01") == pm == dc._tempat_untuk(state, "GAGAL video T49-01: habis")
    assert dc._tempat_untuk(state, "T49-02 2026-W49") is None                       # tidak diminta: ke tujuan bawaan
    state["terkirim"] = {"tayang:T49-02": "v1"}
    sebelum = dc._jejak(state)
    state["terkirim"] = {}                                                          # "kirim": kartu diminta ulang dari sini
    dc._ikuti(state, sebelum, pm)
    assert dc._tempat_untuk(state, "T49-02 2026-W49") == pm
    state["tempat"]["T49-02"][1] -= dc.BERLAKU_TEMPAT + 1
    assert dc._tempat_untuk(state, "T49-02") is None


def test_discord_kegagalan_dikirim_ke_pm_yang_meminta(tmp_path, monkeypatch):
    terkirim = {"kanal": [], "pm": []}

    class Tujuan:
        def __init__(self, nama):
            self.nama = nama

        async def send(self, teks=None, **kw):
            terkirim[self.nama].append(teks)

    monkeypatch.setattr(keputusan, "belum_terkirim", lambda *a, **kw: [])
    monkeypatch.setattr(keputusan, "kegagalan", lambda root: [("gagal:video:T49-01:1", "GAGAL video T49-01: habis"),
                                                             ("gagal:video:T49-02:1", "GAGAL video T49-02: habis")])

    async def jalan():
        klien = dc._klien(tmp_path, ADMIN, "777", lambda s: None)
        klien.state = {"tempat": {"T49-01": [900, time.time()]}}
        klien.get_channel = lambda cid: Tujuan("pm" if cid == 900 else "kanal")
        await klien._kirim()

    asyncio.run(jalan())
    assert terkirim == {"kanal": ["GAGAL video T49-02: habis"], "pm": ["GAGAL video T49-01: habis"]}


def test_discord_pilih_konten_edit_membuka_jendela_isian(tmp_path):
    b = minggu(tmp_path)
    ke_tayang(tmp_path, b, "T49-02")

    async def jalan():
        klien = dc._klien(tmp_path, ADMIN, "", lambda s: None)
        tekan = interaksi("q:revisi:T49-02")
        await klien.on_interaction(tekan)
        modal = tekan.response.modal
        modal.isi._value = "latar lebih terang"
        kirim = interaksi("")
        await modal.on_submit(kirim)
        await klien.close()
        return modal, kirim

    modal, kirim = asyncio.run(jalan())
    assert "T49-02" in modal.title and "latar lebih terang" in kirim.response.pesan[0][0]
    assert len(kirim.response.view.children) == 2


@pytest.mark.parametrize("gagal", [False, True])
def test_daftar_slash_dipasang_per_server_dan_memberi_tautan_bila_ditolak(tmp_path, monkeypatch, gagal):
    import types

    import discord

    catatan, disinkron = [], []

    async def sync(self, guild=None):
        if gagal:
            raise discord.Forbidden(types.SimpleNamespace(status=403, reason="x"), "Missing Access")
        disinkron.append(guild.id)

    monkeypatch.setattr(discord.app_commands.CommandTree, "sync", sync)

    async def jalan():
        klien = dc._klien(tmp_path, ADMIN, "", catatan.append)
        monkeypatch.setattr(type(klien), "guilds", property(lambda s: [discord.Object(id=5)]))
        klien._connection.application_id = 42
        await klien.pasang_perintah()
        await klien.close()

    asyncio.run(jalan())
    if gagal:
        assert any("applications.commands" in c and "client_id=42" in c for c in catatan)
    else:
        assert disinkron == [5]


def test_token_discord_ditolak_dilaporkan_tanpa_token(tmp_path, monkeypatch):
    import discord

    async def ditolak(self, token, **kw):
        raise discord.LoginFailure("Improper token has been passed.")

    monkeypatch.setattr(discord.Client, "start", ditolak)
    catatan = []
    asyncio.run(dc.jalankan(tmp_path, "TOKEN-RAHASIA", ADMIN, "", log=catatan.append))
    assert any("token" in c.lower() for c in catatan) and not any("TOKEN-RAHASIA" in c for c in catatan)


def test_setuju_di_discord_di_defer_dulu_lalu_dijawab_lewat_followup(tmp_path, monkeypatch):
    """Keputusan bisa lebih dari 3 detik: tombol harus di-defer, dikerjakan di luar event loop, dan dijawab lewat followup."""
    import types

    from dalang import antrean, revisi

    b = minggu(tmp_path)
    monkeypatch.setattr(antrean, "mulai_pekerja", lambda r: None)
    monkeypatch.setattr(revisi, "mulai_pekerja", lambda r: None)
    utama, urutan = [], []
    asli = keputusan.putuskan

    def putuskan(*a, **kw):
        utama.append(threading.current_thread() is threading.main_thread())
        return asli(*a, **kw)

    monkeypatch.setattr(keputusan, "putuskan", putuskan)

    class Respons:
        selesai = False

        def is_done(self):
            return self.selesai

        async def defer(self, **kw):
            urutan.append("defer")
            self.selesai = True

        async def send_message(self, *a, **kw):
            raise AssertionError("send_message dipanggil sesudah defer: Discord menolaknya")

    async def followup(teks, **kw):
        urutan.append("followup")

    inter = interaksi(keputusan.kode(cari(tmp_path, "T49-02"), "setuju"))
    inter.response, inter.followup = Respons(), types.SimpleNamespace(send=followup)

    async def tekan():
        klien = dc._klien(tmp_path, ADMIN, "", lambda s: None)
        await klien.on_interaction(inter)
        await klien.close()

    asyncio.run(tekan())
    assert urutan == ["defer", "followup"] and utama == [False] and inter.message.dilepas
    assert b.get("T49-02").status == Status.disetujui


@pytest.mark.parametrize("isian, teks", [
    ({"konten": "T49-01", "tautan": "https://youtu.be/abc123", "mulai": "4:00", "volume": -2, "utama": False},
     "lagu T49-01 https://youtu.be/abc123 mulai 4:00 volume -2 bukan utama"),
    ({"konten": "T49-01", "lepas": True}, "lagu T49-01 lepas"),
])
def test_slash_lagu_menyusun_perintah(tmp_path, monkeypatch, isian, teks):
    from dalang import perintah

    minggu(tmp_path)
    terima = []
    monkeypatch.setattr(perintah, "jalankan", lambda root, t, state, **kw: terima.append(t) or perintah.Balasan("ok"))

    async def jalan():
        klien = dc._klien(tmp_path, ADMIN, "", lambda s: None)
        lagu = {c.name: c for c in klien.tree.get_commands()}["lagu"]
        await lagu.callback(slash(), **isian)
        await klien.close()

    asyncio.run(jalan())
    assert terima == [teks]
