"""Pelari bot persetujuan (`dalang bot`): Telegram dan/atau Discord, sesuai kunci yang terisi di .env.

Satu pelari pada satu waktu (data/logs/bot.lock): Telegram hanya mengizinkan satu pendengar per bot. Keadaan di data/bot/.
`python main.py` menyalakannya bersama Panggung. Laptop harus menyala selama bot dipakai.
"""

from __future__ import annotations

import asyncio
import json
import os
import threading
import time
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

from dalang import chat, discord_bot, keputusan, perintah, pesan, progres, revisi, telegram_bot

ROOT = Path(__file__).resolve().parent.parent
KUNCI = {"telegram": ("TELEGRAM_BOT_TOKEN", "TELEGRAM_ADMIN_CHAT_ID"), "discord": ("DISCORD_BOT_TOKEN", "DISCORD_ADMIN_USER_ID")}


class BotGagal(Exception):
    pass


def terpasang(env) -> list[str]:
    """Bot yang kuncinya lengkap (token dan identitas admin; tanpa admin siapa pun bisa memutuskan)."""
    return [nama for nama, kunci_nya in KUNCI.items() if all((env.get(k) or "").strip() for k in kunci_nya)]


def kunci(root: Path) -> revisi.Kunci:
    return revisi.Kunci(root, root / "data" / "logs" / "bot.lock")


def pratinjau_kiriman(root: Path, log: Callable[[str], None] = print) -> None:
    """--dry-run: cetak yang akan dikirim. Tanpa jaringan dan tanpa menyimpan apa pun."""
    daftar = keputusan.daftar_menunggu(root)
    log(f"[dry-run] {len(daftar)} konten menunggu keputusan" + ("" if daftar else " (tidak ada yang akan dikirim)"))
    for item in daftar:
        tombol = ", ".join(keputusan.LABEL[a] for a in keputusan.PUTUSAN[item.gerbang])
        lampiran = " + video" if item.reel else f" + {len(item.gambar)} gambar" if item.gambar else ""
        log(f"[dry-run] {item.teks.splitlines()[0]}{lampiran}  [{tombol}]")
    for _, teks in keputusan.kegagalan(root):
        log(f"[dry-run] {teks[:200]}")


def pratinjau_render(root: Path, log: Callable[[str], None] = print) -> None:
    """--dry-run --render: bentuk tiap aplikasi untuk status minggu terbaru, pekerjaan terkait, dan contoh progres/selesai/gagal.
    Tanpa jaringan, tanpa model, dan tanpa menyimpan apa pun."""
    contoh = {"jenis": "minggu", "sasaran": "2099-W01", "mulai": time.time() - 5 * 60, "tahap": "Menyusun rencana 7 hari"}
    daftar = [("status minggu", perintah.jalankan(root, "status", {}).kartu),
              ("contoh: sedang dikerjakan", progres.sebagai_pesan({**contoh, "status": "bekerja"})),
              ("contoh: selesai", progres.sebagai_pesan({**contoh, "status": "selesai"})),
              ("contoh: gagal", progres.sebagai_pesan({**contoh, "status": "gagal", "pesan": "Brief belum lolos pemeriksaan."}))]
    daftar += [(f"pekerjaan nyata: {progres.nama(j)}", progres.sebagai_pesan(j)) for j in progres.terkait(root, None)]
    for judul, isi in daftar:
        if isi is None:
            continue
        log(f"\n===== {judul} =====")
        log("--- teks polos (cadangan) ---\n" + pesan.ke_teks(isi))
        log("--- Telegram (HTML) ---\n" + pesan.ke_telegram(isi))
        log("--- Discord (embed) ---\n" + json.dumps(pesan.ke_discord(isi), ensure_ascii=False, indent=1))
    log("\nWhatsApp: antarmuka saja (dalang/pesan.py Adapter), belum dibuat.")


def putar_telegram(root: Path, tg: telegram_bot.Telegram, henti: threading.Event, log: Callable[[str], None] = print,
                   jeda_galat: float = 10, aktif: list[str] | None = None, pahami=None) -> None:
    berkas = root / "data" / "bot" / "telegram.json"
    menu_terpasang = False
    while not henti.is_set():
        try:
            state = telegram_bot.load_state(berkas)
            telegram_bot.kirim_menunggu(tg, root, state, simpan=lambda: telegram_bot.save_state(berkas, state), aktif=aktif)
            for hasil in telegram_bot.poll_once(tg, root, berkas, timeout=5, pahami=pahami):
                log(f"Telegram: {hasil}")
            if not menu_terpasang:                    # sesudah polling: gagal memasang menu tidak menahan pesan masuk
                tg.pasang_menu()
                menu_terpasang = True
        except Exception as e:                        # gangguan jaringan atau berkas tidak boleh mematikan bot
            pesan = str(e) if isinstance(e, telegram_bot.TelegramError) else type(e).__name__
            log(f"Telegram: {pesan}; dicoba lagi.")
            henti.wait(jeda_galat)


def jalankan(root: Path = ROOT, env=None, log: Callable[[str], None] = print, tunggu_kunci: float = 90) -> None:
    if env is None:
        load_dotenv(root / ".env")
        env = os.environ
    aktif = terpasang(env)
    if not aktif:
        raise BotGagal("Belum ada bot yang kuncinya lengkap di .env: TELEGRAM_BOT_TOKEN + TELEGRAM_ADMIN_CHAT_ID, "
                       "atau DISCORD_BOT_TOKEN + DISCORD_ADMIN_USER_ID.")
    gembok = kunci(root)
    batas = time.monotonic() + tunggu_kunci
    while not gembok.ambil():                         # sisa bot yang baru dimatikan dianggap hidup selama ±1 menit
        if time.monotonic() >= batas:
            raise BotGagal("Bot lain sudah jalan (data/logs/bot.lock). Matikan dulu.")
        time.sleep(3)
    henti = threading.Event()
    benang = None
    pahami = chat.pahami_asli(root) if (env.get("DALANG_CHAT_BEBAS") or "1").strip() != "0" else None      # DALANG_CHAT_BEBAS=0 mematikannya
    try:
        log(f"Bot persetujuan aktif: {', '.join(aktif)}   (Ctrl+C untuk berhenti)" + ("; bahasa bebas aktif" if pahami else ""))
        if "telegram" in aktif:
            tg = telegram_bot.Telegram(env["TELEGRAM_BOT_TOKEN"], env["TELEGRAM_ADMIN_CHAT_ID"],
                                       log_path=root / "data" / "logs" / "telegram.log")
            benang = threading.Thread(target=putar_telegram, args=(root, tg, henti, log), kwargs={"aktif": aktif, "pahami": pahami}, daemon=True)
            benang.start()
        if "discord" in aktif:
            asyncio.run(discord_bot.jalankan(root, env["DISCORD_BOT_TOKEN"], env["DISCORD_ADMIN_USER_ID"],
                                             env.get("DISCORD_CHANNEL_ID") or "", log, aktif=aktif, pahami=pahami))
            aktif.remove("discord")                   # Discord berhenti: permintaannya jangan tertahan, kirim lewat Telegram
        while benang and benang.is_alive():           # Discord berhenti atau tidak dipakai: Telegram tetap jalan
            benang.join(timeout=1)
    except KeyboardInterrupt:
        log("Bot berhenti.")
    finally:
        henti.set()
        gembok.lepas()
