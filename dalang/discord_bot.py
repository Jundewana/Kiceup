"""Bot Discord Dalang: sama dengan bot Telegram (satu pesan per konten, video pratinjau, tombol), lewat discord.py.

- Hanya pengguna `DISCORD_ADMIN_USER_ID` yang tombolnya diterima.
- Tujuan: `DISCORD_CHANNEL_ID` bila diisi, selain itu pesan langsung (DM) ke admin; bot harus satu server dengan admin.
- Catatan revisi diisi lewat jendela isian (modal). Tombol tetap berlaku sesudah bot dinyalakan ulang.
- Perintah tetap (perintah.py) tersedia sebagai slash command (daftar muncul saat mengetik /, dengan pilihan konten),
  dipasang per server. Sebagai pesan biasa diterima lewat DM, di kanal `DISCORD_CHANNEL_ID`, atau bila bot disebut. Isi
  pesan di kanal hanya terbaca bila "Message Content Intent" aktif di Developer Portal (menu Bot) atau bot disebut; tanpa
  izin itu bot tetap jalan.
- Token tidak pernah dicetak atau dicatat.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from dalang import bot_permintaan, ingatan, keputusan, perintah, persetujuan, progres
from dalang.pesan import ke_discord, ke_teks

MAKS = 2000
SELANG = 5
KANAL_LAIN = ("Perintah saya terima lewat pesan langsung (DM), dengan menyebut saya, atau di kanal yang diisikan ke "
              "DISCORD_CHANNEL_ID.")
TAK_TERBACA = ("Pesan diterima tetapi isinya tidak terbaca. Aktifkan Message Content Intent di Discord Developer Portal "
               "(menu Bot) lalu nyalakan ulang, atau sebut saya di depan perintah.")
# Lihat kanal, kirim pesan, lampirkan berkas, tautan/embed, buat thread publik, kirim di thread.
UNDANGAN = ("https://discord.com/oauth2/authorize?client_id={}&permissions=309237697536&integration_type=0"
            "&scope=bot+applications.commands")


def potong(teks: str, maks: int = MAKS) -> str:
    return teks if len(teks) <= maks else teks[: maks - 20].rstrip() + "\n… (dipotong)"


def tombol_untuk(item: keputusan.Menunggu) -> list[tuple[str, str]]:
    return [(keputusan.LABEL[a], keputusan.kode(item, a)) for a in keputusan.PUTUSAN[item.gerbang]]


def tanggapi(root: Path, user_id, admin_id: str, data: str, catatan: str | None = None, **pekerja) -> tuple[str, str]:
    """Satu tekanan tombol → ("tolak"|"catatan"|"selesai", kalimat). "catatan" = minta isi catatan revisi dulu."""
    if str(user_id) != str(admin_id):
        return "tolak", "Tidak diizinkan."
    tombol = keputusan.urai(data)
    if not tombol:
        return "tolak", "Tombol lama atau tidak dikenal; gunakan pesan terbaru."
    gerbang, task_id, versi, aksi = tombol
    try:
        if aksi == "revisi" and catatan is None:
            keputusan.periksa(root, gerbang, task_id, versi)
            return "catatan", task_id
        return "selesai", keputusan.putuskan(root, gerbang, task_id, versi, aksi, catatan or "", "Discord", **pekerja)
    except persetujuan.PutusanGagal as e:
        return "tolak", str(e)


def _muat(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"terkirim": {}}


def _simpan(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


# ---- kabar mengikuti tempat meminta (kanal atau PM): dicatat per konten/minggu, berlaku sehari; selain itu ke tujuan bawaan
BERLAKU_TEMPAT = 24 * 3600
SASARAN_RE = re.compile(r"T\d{2}-\d{2}|\d{4}-W\d{2}")


def _tempat_dari(kanal) -> int | None:
    return getattr(kanal, "parent_id", None) or getattr(kanal, "id", None)        # thread pekerjaan → kanal induknya


def _jejak(state: dict) -> tuple[dict, set]:
    """Keadaan sebelum satu permintaan, untuk tahu pekerjaan mana yang dimulai atau diminta ulang olehnya."""
    return {p["kunci"]: p["waktu"] for p in ingatan.pekerjaan(state)}, set(state.get("terkirim", {}))


def _ikuti(state: dict, sebelum: tuple[dict, set], tempat: int | None, *lain: str) -> None:
    if not tempat:
        return
    kerja, terkirim = sebelum
    diminta = [p["kunci"] for p in ingatan.pekerjaan(state) if kerja.get(p["kunci"]) != p["waktu"]]
    diminta += terkirim - set(state.get("terkirim", {}))                          # kartu yang diminta kirim ulang
    for teks in [*lain, *diminta]:
        for sasaran in SASARAN_RE.findall(teks):
            state.setdefault("tempat", {})[sasaran] = [tempat, time.time()]


def _tempat_untuk(state: dict, teks: str) -> int | None:
    for sasaran in SASARAN_RE.findall(teks):
        catatan = state.get("tempat", {}).get(sasaran)
        if catatan and time.time() - catatan[1] < BERLAKU_TEMPAT:
            return catatan[0]
    return None


def _klien(root: Path, admin_id: str, channel_id: str, log: Callable[[str], None], isi_pesan: bool = False,
           aktif: list[str] | None = None, pahami=None):
    import discord                                    # diimpor di sini: bot lain tetap jalan tanpa pustaka ini
    from discord import app_commands

    berkas = root / "data" / "bot" / "discord.json"

    def tampilan(item: keputusan.Menunggu):
        gaya = {"Setuju": discord.ButtonStyle.success, "Revisi": discord.ButtonStyle.primary, "Batalkan": discord.ButtonStyle.danger}
        view = discord.ui.View(timeout=None)
        for label, kode in tombol_untuk(item):
            view.add_item(discord.ui.Button(label=label, custom_id=kode, style=gaya[label]))
        return view

    async def jawab(interaction, teks: str, **kw) -> None:
        """Jawaban pertama (send_message) atau, bila sudah di-defer, followup: Discord menuntut jawaban dalam 3 detik."""
        if getattr(interaction.response, "is_done", lambda: False)():
            await interaction.followup.send(teks, **kw)
        else:
            await interaction.response.send_message(teks, **kw)

    async def selesaikan(interaction, jenis: str, teks: str, pesan) -> None:
        if jenis == "selesai":
            await jawab(interaction, teks)
            if pesan is not None:
                await pesan.edit(view=None)           # tombol dilepas sesudah diputuskan
        else:
            await jawab(interaction, teks, ephemeral=True)

    class Catatan(discord.ui.Modal):
        def __init__(self, data: str, task_id: str, pesan) -> None:
            super().__init__(title=f"Revisi {task_id}")
            self.data, self.pesan = data, pesan
            self.isi = discord.ui.TextInput(label="Apa yang perlu diubah?", style=discord.TextStyle.paragraph, max_length=persetujuan.MAKS_CATATAN)
            self.add_item(self.isi)

        async def on_submit(self, interaction) -> None:
            if str(interaction.user.id) == str(admin_id):
                await interaction.response.defer()                    # keputusan memicu pekerja: bisa lebih dari 3 detik
            jenis, teks = await asyncio.to_thread(tanggapi, root, interaction.user.id, admin_id, self.data, str(self.isi.value))
            klien = getattr(interaction, "client", None)
            if klien is not None and str(interaction.user.id) == str(admin_id):
                _ikuti(klien.state, _jejak(klien.state), _tempat_dari(getattr(interaction, "channel", None)), self.data)
                _simpan(berkas, klien.state)
            await selesaikan(interaction, jenis, teks, self.pesan)

    def tampilan_balasan(balasan: perintah.Balasan) -> dict:
        """Argumen tombol untuk send(): konfirmasi, pilihan konten, atau tombol pembuka jendela isian."""
        tombol = list(balasan.tombol)
        if balasan.minta_catatan:
            tombol.append(("✏️ Tulis permintaan", f"q:revisi:{balasan.minta_catatan}", "pilih"))
        if not tombol:
            return {}
        view = discord.ui.View(timeout=None)
        for label, data, aksi in tombol:
            gaya = discord.ButtonStyle.success if aksi == "y" else discord.ButtonStyle.secondary
            view.add_item(discord.ui.Button(label=label, custom_id=data, style=gaya))
        return {"view": view}

    def bentuk(balasan: perintah.Balasan) -> tuple[list, dict]:
        """Argumen send(): embed berwarna bila balasannya berupa kartu, selain itu teks."""
        tombol = tampilan_balasan(balasan)
        if balasan.video:
            tombol["file"] = discord.File(balasan.video, filename="pratinjau.mp4")
        if balasan.gambar:
            tombol["files"] = [discord.File(p, filename=p.name) for p in balasan.gambar]
        if balasan.kartu:
            return [], {"embed": discord.Embed.from_dict(ke_discord(balasan.kartu)), **tombol}
        return [potong(balasan.teks)], tombol

    async def ditolak(interaction) -> bool:
        if str(interaction.user.id) == str(admin_id):
            return False
        await interaction.response.send_message("Tidak diizinkan.", ephemeral=True)
        return True

    class CatatanPerintah(discord.ui.Modal):
        """Isian permintaan perubahan sesudah memilih konten untuk diedit."""

        def __init__(self, klien, task_id: str) -> None:
            super().__init__(title=f"Edit {task_id}")
            self.klien, self.task_id = klien, task_id
            self.isi = discord.ui.TextInput(label="Apa yang perlu diubah?", style=discord.TextStyle.paragraph, max_length=persetujuan.MAKS_CATATAN,
                                            placeholder="mis. latar lebih terang, teks di layar diperbesar")
            self.add_item(self.isi)

        async def on_submit(self, interaction) -> None:
            if await ditolak(interaction):
                return
            sebelum = _jejak(self.klien.state)
            balasan = await asyncio.to_thread(perintah.jalankan, root, f"revisi {self.task_id} {self.isi.value}",
                                              self.klien.state, dari="discord")
            _ikuti(self.klien.state, sebelum, _tempat_dari(getattr(interaction, "channel", None)))
            _simpan(berkas, self.klien.state)
            isi, kw = bentuk(balasan)
            await interaction.response.send_message(*isi, **kw)

    def pasang_slash(klien) -> None:
        """Daftarkan perintah.MENU sebagai slash command; isinya diteruskan ke perintah.jalankan."""
        ket = dict(perintah.MENU)
        konten_ket = "ID konten, mis. T50-02 (pilih dari daftar)"

        async def jalankan_slash(interaction, teks: str) -> None:
            if await ditolak(interaction):
                return
            await interaction.response.defer()       # Discord menuntut jawaban dalam 3 detik
            sebelum = _jejak(klien.state)
            balasan = await asyncio.to_thread(perintah.jalankan, root, teks, klien.state, dari="discord")
            _ikuti(klien.state, sebelum, _tempat_dari(getattr(interaction, "channel", None)))
            _simpan(berkas, klien.state)
            isi, kw = bentuk(balasan)
            await interaction.followup.send(*isi, **kw)

        def lengkapi(kata: str):
            async def isi(interaction, current: str):
                if str(interaction.user.id) != str(admin_id):
                    return []
                dicari = current.lower()
                return [app_commands.Choice(name=f"{t.id} · {t.judul_kerja}"[:100], value=t.id)
                        for t in await asyncio.to_thread(perintah.pilihan, root, kata)
                        if dicari in f"{t.id} {t.judul_kerja}".lower()]
            return isi

        @klien.tree.command(name="status", description=ket["status"])
        @app_commands.describe(minggu="mis. 2026-W50 (kosong = minggu terbaru)")
        async def status(interaction, minggu: str = ""):
            await jalankan_slash(interaction, f"status {minggu}")

        @klien.tree.command(name="senin", description=ket["senin"])
        @app_commands.describe(minggu="mis. W51 atau 2027-W03 (kosong = minggu depan)")
        async def senin(interaction, minggu: str = ""):
            await jalankan_slash(interaction, f"/senin {minggu}".strip())

        @klien.tree.command(name="tanya", description=ket["tanya"])
        @app_commands.describe(pertanyaan="mis. kenapa T02-03 ditolak?")
        async def tanya(interaction, pertanyaan: str):
            await jalankan_slash(interaction, f"/tanya {pertanyaan}")

        @klien.tree.command(name="naskah", description=ket["naskah"])
        @app_commands.describe(konten=konten_ket, teks="Naskah Anda sendiri, 3-120 kata (kosong = Cepot yang menulis)")
        @app_commands.autocomplete(konten=lengkapi("naskah"))
        async def naskah(interaction, konten: str, teks: str = ""):
            await jalankan_slash(interaction, f"naskah {konten} ganti: {teks}" if teks.strip() else f"naskah {konten}")

        @klien.tree.command(name="lagu", description=ket["lagu"])
        @app_commands.describe(konten=konten_ket, tautan="Tautan video YouTube lagunya (kosong = atur lagu yang sudah ada)",
                               mulai="Mulai dari detik lagu, mis. 4:00 atau 90", volume="Geser volume -12 sampai 12 dB (0 = bawaan)",
                               utama="Lagu jadi suara utama (narasi tidak terdengar)", lepas="Lepas lagunya dari video")
        @app_commands.autocomplete(konten=lengkapi("lagu"))
        async def lagu(interaction, konten: str, tautan: str = "", mulai: str = "", volume: int | None = None,
                       utama: bool | None = None, lepas: bool = False):
            bagian = [f"lagu {konten}"]
            if lepas:
                bagian.append("lepas")
            else:
                bagian += [tautan.strip(), f"mulai {mulai.strip()}" if mulai.strip() else "", f"volume {volume:+d}" if volume is not None else "",
                           "" if utama is None else "utama" if utama else "bukan utama"]
            await jalankan_slash(interaction, " ".join(b for b in bagian if b))

        @klien.tree.command(name="video", description=ket["video"])
        @app_commands.describe(konten=konten_ket)
        @app_commands.autocomplete(konten=lengkapi("video"))
        async def video(interaction, konten: str):
            await jalankan_slash(interaction, f"video {konten}")

        @klien.tree.command(name="edit", description=ket["edit"])
        @app_commands.describe(konten=konten_ket, catatan="Apa yang perlu diubah, mis. latar lebih terang")
        @app_commands.autocomplete(konten=lengkapi("revisi"))
        async def edit(interaction, konten: str, catatan: str):
            await jalankan_slash(interaction, f"revisi {konten} {catatan}")

        @klien.tree.command(name="ulang", description=ket["ulang"])
        @app_commands.describe(konten=konten_ket)
        @app_commands.autocomplete(konten=lengkapi("ulang"))
        async def ulang(interaction, konten: str):
            await jalankan_slash(interaction, f"ulang {konten}")

        @klien.tree.command(name="loloskan", description=ket["loloskan"])
        @app_commands.describe(konten=konten_ket)
        @app_commands.autocomplete(konten=lengkapi("loloskan"))
        async def loloskan(interaction, konten: str):
            await jalankan_slash(interaction, f"loloskan {konten}")

        @klien.tree.command(name="kirim", description=ket["kirim"])
        async def kirim(interaction):
            await jalankan_slash(interaction, "kirim")

        @klien.tree.command(name="buat", description=ket["buat"][:100])
        @app_commands.describe(maunya="Maunya apa; tautan video di dalamnya jadi contoh")
        async def buat(interaction, maunya: str):
            if await ditolak(interaction):
                return
            balasan = await asyncio.to_thread(bot_permintaan.teks, root, f"/buat {maunya}", klien.state)
            _simpan(berkas, klien.state)
            isi, kw = bentuk(balasan)
            await interaction.response.send_message(*isi, **kw)

        @klien.tree.command(name="tambah", description=ket["tambah"])
        @app_commands.describe(minggu="mis. 2027-W02", pilar="skit | fakta | lore | selingan", format_="reels_broll | story | carousel | poster | ...",
                               tanggal="mis. 2027-01-17", jam="mis. 10:00", judul="judul kerja satu kalimat",
                               cara="video: animasi (bawaan) atau footage asli")
        @app_commands.rename(format_="format")
        @app_commands.choices(cara=[app_commands.Choice(name="animasi", value="animasi"), app_commands.Choice(name="footage asli", value="footage")])
        async def tambah(interaction, minggu: str, pilar: str, format_: str, tanggal: str, jam: str, judul: str, cara: str = "animasi"):
            await jalankan_slash(interaction, f"tambah {minggu} {pilar} {format_} {tanggal} {jam} {judul} #{cara}")

        @klien.tree.command(name="ubah", description=ket["ubah"])
        @app_commands.describe(konten="ID konten, mis. T02-03", bagian="judul | jadwal | pilar | format | caption",
                               nilai="nilai baru; jadwal: 2027-01-14 19:00")
        async def ubah(interaction, konten: str, bagian: str, nilai: str):
            await jalankan_slash(interaction, f"ubah {konten} {bagian} {nilai}")

        @klien.tree.command(name="batalkan", description=ket["batalkan"][:100])
        @app_commands.describe(sasaran="minggu (W05, 2027-W05) atau ID konten (T02-03)")
        async def batalkan(interaction, sasaran: str):
            await jalankan_slash(interaction, f"/batalkan {sasaran}")

        @klien.tree.command(name="hapus", description=ket["hapus"])
        @app_commands.describe(sasaran="ID konten (T02-03) atau minggu (2027-W02)")
        async def hapus(interaction, sasaran: str):
            await jalankan_slash(interaction, f"hapus {sasaran}")

        @klien.tree.command(name="pulihkan", description=ket["pulihkan"])
        @app_commands.describe(nomor="nomor dari daftar arsip (kosong = tampilkan daftarnya)")
        async def pulihkan(interaction, nomor: str = ""):
            await jalankan_slash(interaction, f"pulihkan {nomor}".strip())

        @klien.tree.command(name="pelajaran", description=ket["pelajaran"])
        @app_commands.describe(isi="kosong = daftar; mis. tambah racik kalimat, setujui P1a2b3c, hapus P1a2b3c, usul")
        async def pelajaran(interaction, isi: str = ""):
            await jalankan_slash(interaction, f"pelajaran {isi}".strip())

        @klien.tree.command(name="bantuan", description=ket["bantuan"])
        async def bantuan(interaction):
            await jalankan_slash(interaction, "bantuan")

    class Klien(discord.Client):
        def __init__(self, **kw) -> None:
            super().__init__(**kw)
            self.state = _muat(berkas)               # satu salinan: pengirim dan perintah tidak saling menimpa
            self.tree = app_commands.CommandTree(self)
            self.perintah_terpasang = False
            pasang_slash(self)

        async def pasang_perintah(self) -> None:
            """Pasang daftar slash command di tiap server (langsung muncul; pemasangan global bisa lambat)."""
            try:
                for server in self.guilds:
                    self.tree.copy_global_to(guild=server)
                    await self.tree.sync(guild=server)
            except discord.Forbidden:
                log("Discord: daftar perintah / ditolak server. Undang ulang bot lewat: "
                    + UNDANGAN.format(self.application_id))
            except discord.HTTPException as e:
                log(f"Discord: daftar perintah / gagal dipasang ({type(e).__name__}); perintah ketik tetap jalan.")

        async def setup_hook(self) -> None:
            self.pengirim = asyncio.create_task(self._putar())

        async def on_message(self, message) -> None:
            if message.author.bot or str(message.author.id) != str(admin_id):
                return
            disebut = self.user is not None and any(m.id == self.user.id for m in getattr(message, "mentions", []))
            induk = getattr(message.channel, "parent_id", None)           # thread pekerjaan di kanal Dalang ikut dilayani
            if message.guild is not None and str(channel_id) not in (str(message.channel.id), str(induk)) and not disebut:
                if message.content.startswith(("!", "/")):          # jelas perintah, tetapi salah tempat
                    await message.channel.send(KANAL_LAIN)
                return
            if getattr(message, "attachments", None):                      # foto atau video: draf permintaan baru
                async with getattr(message.channel, "typing", contextlib.nullcontext)():
                    await self._ambil_lampiran(message)
                    balasan = bot_permintaan.ringkas(root, self.state)
                    _simpan(berkas, self.state)
                isi, kw = bentuk(balasan)
                await message.channel.send(*isi, **kw)
                return
            if not message.content:
                await message.channel.send(TAK_TERBACA)
                return
            if draf_balasan := await asyncio.to_thread(bot_permintaan.teks, root, message.content, self.state):
                _simpan(berkas, self.state)
                isi, kw = bentuk(draf_balasan)
                await message.channel.send(*isi, **kw)
                return
            mengetik =getattr(message.channel, "typing", contextlib.nullcontext)      # jawaban Claude bisa puluhan detik
            sebelum = _jejak(self.state)
            async with mengetik():
                balasan = await asyncio.to_thread(perintah.jalankan, root, message.content, self.state, dari="discord", pahami=pahami)
            if balasan is None:
                await message.channel.send(perintah.TIDAK_PAHAM)
                return
            _ikuti(self.state, sebelum, _tempat_dari(message.channel))
            _simpan(berkas, self.state)
            isi, kw = bentuk(balasan)
            await message.channel.send(*isi, **kw)

        async def _ambil_lampiran(self, message) -> None:
            for n, lampiran in enumerate(message.attachments):
                sementara, galat = root / "data" / "bot" / f"unduhan{Path(lampiran.filename).suffix.lower()}", ""
                try:
                    if lampiran.size > bot_permintaan.permintaan.MAKS_BYTE:
                        raise OSError("terlalu besar")
                    sementara.parent.mkdir(parents=True, exist_ok=True)
                    await lampiran.save(sementara)
                except (discord.HTTPException, OSError) as e:
                    sementara, galat = None, f"tidak bisa diunduh ({type(e).__name__})"
                await asyncio.to_thread(bot_permintaan.terima, root, self.state, sementara, lampiran.filename,
                                        message.content if n == 0 else "", galat=galat)

        async def on_ready(self) -> None:
            log("Discord tersambung.")
            if not self.perintah_terpasang:           # on_ready terulang saat menyambung ulang
                self.perintah_terpasang = True
                await self.pasang_perintah()

        async def _tujuan(self):
            if channel_id:
                return self.get_channel(int(channel_id)) or await self.fetch_channel(int(channel_id))
            admin = await self.fetch_user(int(admin_id))
            return admin.dm_channel or await admin.create_dm()

        async def _kanal(self, kanal_id: int | None, bawaan):
            if not kanal_id:
                return bawaan
            try:
                return self.get_channel(kanal_id) or await self.fetch_channel(kanal_id)
            except discord.HTTPException:
                return bawaan                          # kanalnya hilang atau tak boleh diakses: jangan sampai kabar tertahan

        async def _putar(self) -> None:
            await self.wait_until_ready()
            while not self.is_closed():
                try:
                    await self._kirim()
                except Exception as e:                # gangguan sesaat tidak boleh mematikan pengirim
                    log(f"Discord: gagal mengirim ({type(e).__name__}); dicoba lagi.")
                    await asyncio.sleep(SELANG * 5)
                await asyncio.sleep(SELANG)

        async def _kirim(self) -> None:
            state = self.state
            terkirim = state.setdefault("terkirim", {})
            platform = "discord" if aktif is not None else None
            baru = await asyncio.to_thread(keputusan.belum_terkirim, root, terkirim, platform=platform, aktif=aktif)
            gagal = keputusan.kegagalan_untuk(root, await asyncio.to_thread(keputusan.kegagalan, root), platform, aktif)
            gagal = [(k, t) for k, t in gagal if k not in terkirim]
            berubah = await asyncio.to_thread(perintah.progres_berubah, root, state)
            kabar = perintah.kabar_selesai(root, state)
            pembuka = bot_permintaan.pembuka_menunggu(root, terkirim, platform, aktif)
            if not baru and not gagal and not kabar and not berubah and not pembuka:
                return
            tujuan = await self._tujuan()

            async def di(teks: str):                       # tempat urusan ini diminta, atau tujuan bawaan
                return await self._kanal(_tempat_untuk(state, teks), tujuan)

            for entri, isi, berakhir in berubah:           # pesan yang sudah ada diedit di kanal tempat ia dikirim
                kanal = await self._kanal(entri.get("di"), tujuan) if "id" in entri else await di(entri["kunci"])
                await self._progres(kanal, entri, isi, berakhir)
                _simpan(berkas, state)
            for item in baru:
                teks, lampiran = item.teks, {}
                if item.reel:
                    kecil = await asyncio.to_thread(keputusan.pratinjau, item.reel, root, item.id)
                    if kecil:
                        lampiran = {"file": discord.File(kecil, filename=f"{item.id}.mp4")}
                    else:
                        teks += "\n\n(Video tidak bisa dikirim; tonton di Panggung sebelum memutuskan.)"
                if item.gambar:                       # maksimal 10 lampiran per pesan, sama dengan batas carousel
                    lampiran = {"files": [discord.File(p, filename=f"{item.id}_{n}.jpg") for n, p in enumerate(item.gambar[:10], 1)]}
                await (await di(f"{item.id} {item.minggu}")).send(potong(teks), view=tampilan(item), **lampiran)
                keputusan.tandai(terkirim, item)
                _simpan(berkas, state)
            for kunci, balasan in pembuka:
                await (await di(balasan.teks)).send(potong(balasan.teks), **tampilan_balasan(balasan))
                terkirim[kunci] = "1"
                _simpan(berkas, state)
            for kunci, teks in gagal:
                await (await di(f"{kunci} {teks}")).send(potong(teks))
                terkirim[kunci] = "1"
                _simpan(berkas, state)
            for teks in kabar:
                await (await di(teks)).send(potong(teks))
                _simpan(berkas, state)

        async def _progres(self, tujuan, entri: dict, isi, berakhir: bool) -> None:
            """Satu pesan per pekerjaan, di-edit selama jalan, dengan thread berisi catatan tiap tahap (juga tempat membahasnya).
            Tanpa izin embed atau thread, tetap jalan sebagai teks biasa."""
            embed, pesan_id, thread = discord.Embed.from_dict(ke_discord(isi)), None, None
            nama_thread, baris = progres.untuk_thread(isi)
            try:
                if "id" in entri:
                    await tujuan.get_partial_message(entri["id"]).edit(embed=embed)
                else:
                    try:
                        pesan = await tujuan.send(embed=embed)
                    except discord.Forbidden:
                        pesan = await tujuan.send(potong(ke_teks(isi)))
                    pesan_id = getattr(pesan, "id", None)
                    entri["di"] = getattr(tujuan, "id", None)
                    try:
                        thread = await pesan.create_thread(name=nama_thread[:90], auto_archive_duration=1440)
                        entri["thread"] = thread.id
                    except (discord.HTTPException, AttributeError, ValueError):
                        pass                          # DM atau tanpa izin thread
            except (discord.HTTPException, AttributeError) as e:
                log(f"Discord: progres {entri['kunci']} gagal ditampilkan ({type(e).__name__}).")
            if entri.get("thread") and baris != entri.get("thread_isi"):
                try:
                    thread = thread or self.get_channel(entri["thread"]) or await self.fetch_channel(entri["thread"])
                    await thread.send(potong(baris))
                    entri["thread_isi"] = baris
                except (discord.HTTPException, AttributeError) as e:
                    log(f"Discord: catatan thread {entri['kunci']} gagal ({type(e).__name__}).")
            perintah.progres_tercatat(entri, isi, berakhir, pesan_id)

        async def on_interaction(self, interaction) -> None:
            if interaction.type != discord.InteractionType.component:
                return
            data = str((interaction.data or {}).get("custom_id", ""))
            if data.startswith("p:"):                 # konfirmasi perintah
                if await ditolak(interaction):
                    return
                sebelum = _jejak(self.state)
                hasil = await asyncio.to_thread(perintah.konfirmasi, root, data, self.state, dari="discord")
                _ikuti(self.state, sebelum, _tempat_dari(getattr(interaction, "channel", None)))
                _simpan(berkas, self.state)
                await selesaikan(interaction, "selesai", hasil, interaction.message)
                return
            if data.startswith(("q:", "v:", "j:", "s:", "l:", "b:")):  # pilihan konten, klip, progres, minggu, hasil, permintaan
                if await ditolak(interaction):
                    return
                lambat = data.startswith(("l:", "b:"))  # mengecilkan video atau mengambil video contoh bisa lewat 3 detik
                if lambat:
                    await interaction.response.defer()
                sebelum = _jejak(self.state)
                balasan = await asyncio.to_thread(perintah.pilih, root, data, self.state, dari="discord")
                _ikuti(self.state, sebelum, _tempat_dari(getattr(interaction, "channel", None)))
                _simpan(berkas, self.state)
                if balasan.minta_catatan:
                    await interaction.response.send_modal(CatatanPerintah(self, balasan.minta_catatan))
                else:
                    isi, kw = bentuk(balasan)
                    kirim = interaction.followup.send if lambat else interaction.response.send_message
                    await kirim(*isi, **kw)
                return
            tombol = keputusan.urai(data)
            if tombol and tombol[3] != "revisi" and str(interaction.user.id) == str(admin_id):
                await interaction.response.defer()                    # setuju/batal memicu pekerja: lewat 3 detik = "This interaction failed"
            jenis, teks = await asyncio.to_thread(tanggapi, root, interaction.user.id, admin_id, data)
            if jenis == "catatan":
                await interaction.response.send_modal(Catatan(data, teks, interaction.message))
            else:
                if str(interaction.user.id) == str(admin_id):       # keputusan memicu agen: hasilnya kembali ke sini
                    _ikuti(self.state, _jejak(self.state), _tempat_dari(getattr(interaction, "channel", None)), data)
                    _simpan(berkas, self.state)
                await selesaikan(interaction, jenis, teks, interaction.message)

    intents = discord.Intents.default()
    intents.message_content = isi_pesan
    return Klien(intents=intents)


async def jalankan(root: Path, token: str, admin_id: str, channel_id: str = "", log: Callable[[str], None] = print,
                   aktif: list[str] | None = None, pahami=None) -> None:
    import discord

    for isi_pesan in (True, False):                   # minta isi pesan dulu; mundur bila izinnya belum diaktifkan
        klien = _klien(root, admin_id, channel_id, log, isi_pesan, aktif, pahami)
        try:
            await klien.start(token)
        except discord.PrivilegedIntentsRequired:
            log("Discord: Message Content Intent belum aktif (Developer Portal → Bot). Berjalan tanpanya: perintah lewat DM "
                "atau dengan menyebut bot.")
            continue
        except discord.LoginFailure:
            log("Discord: token ditolak. Periksa DISCORD_BOT_TOKEN di .env.")
        except Exception as e:                        # pesan galat pustaka tidak diteruskan apa adanya
            log(f"Discord berhenti: {type(e).__name__} ({datetime.now():%H:%M}).")
        finally:
            if not klien.is_closed():
                await klien.close()
        return
