"""Bot Telegram Dalang: kirim tiap konten yang menunggu (video beserta caption) dengan tombol, terapkan jawabannya, dan
terima perintah tetap (perintah.py).

- Hanya chat `TELEGRAM_ADMIN_CHAT_ID` yang dilayani; update dari chat lain diabaikan dan dicatat.
- `--dry-run` / `dry_run=True`: tidak ada panggilan jaringan; muatan dicetak dan dicatat ke data/logs/telegram.log.
- Token tidak pernah masuk log, pesan galat, atau output (URL API memuat token, jadi galat jaringan disaring).
- Keputusan hanya mengubah papan tugas dan menyalakan agen (dalang/keputusan.py). Tidak ada yang diposting.
"""

from __future__ import annotations

import json
import mimetypes
import os
from datetime import datetime
from pathlib import Path
from typing import Callable

import httpx
from dotenv import load_dotenv

from dalang import bot_permintaan, events, keputusan, perintah, persetujuan
from dalang.pesan import ke_telegram

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.telegram.org"
MAX_LEN = 3800                      # batas Telegram 4096; sisakan ruang
MAKS_UNDUH = 20 * 1024 * 1024       # batas unduh berkas untuk bot Telegram
IKON = {"setuju": "✅", "revisi": "✏️", "batal": "🚫"}
Transport = Callable[..., dict]


class TelegramError(Exception):
    pass


def potong(teks: str, maks: int = MAX_LEN) -> str:
    return teks if len(teks) <= maks else teks[: maks - 20].rstrip() + "\n… (dipotong)"


def jenis_berkas(nama: str) -> str:
    return mimetypes.guess_type(nama)[0] or "application/octet-stream"


def papan_tombol(item: keputusan.Menunggu) -> dict:
    tombol = [{"text": f"{IKON[a]} {keputusan.LABEL[a]}", "callback_data": keputusan.kode(item, a)}
              for a in keputusan.PUTUSAN[item.gerbang]]
    return {"inline_keyboard": [tombol]}


# ------------------------------------------------------------------ klien
class Telegram:
    def __init__(self, token: str, admin_chat_id: str, *, dry_run: bool = False, transport: Transport | None = None,
                 log_path: Path | None = None) -> None:
        self._token = token
        self.admin = str(admin_chat_id)
        self.dry_run = dry_run
        self._transport = transport or self._http
        self.log_path = Path(log_path or ROOT / "data" / "logs" / "telegram.log")

    @classmethod
    def from_env(cls, dry_run: bool = False, **kw) -> "Telegram":
        load_dotenv(ROOT / ".env")
        token, chat = os.getenv("TELEGRAM_BOT_TOKEN", ""), os.getenv("TELEGRAM_ADMIN_CHAT_ID", "")
        if not dry_run and (not token or not chat):
            raise TelegramError("TELEGRAM_BOT_TOKEN dan TELEGRAM_ADMIN_CHAT_ID belum diisi di .env (atau pakai --dry-run).")
        return cls(token or "DRY-RUN", chat or "0", dry_run=dry_run, **kw)

    # --- internal
    def _scrub(self, text: str) -> str:
        return text.replace(self._token, "***") if self._token else text

    def _log(self, msg: str) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {self._scrub(msg)}\n")

    def _http(self, method: str, payload: dict, files: dict | None = None) -> dict:
        url = f"{API}/bot{self._token}/{method}"
        try:
            if files:
                r = httpx.post(url, data=payload, files={k: (p.name, p.read_bytes(), jenis_berkas(p.name)) for k, p in files.items()},
                               timeout=180)
            else:
                r = httpx.post(url, json=payload, timeout=payload.get("timeout", 0) + 15)
            data = r.json()
        except (httpx.HTTPError, ValueError, OSError) as e:   # pesan galat httpx memuat URL (berisi token): jangan diteruskan apa adanya
            raise TelegramError(f"Gagal menghubungi Telegram ({method}): {type(e).__name__}") from None
        if not data.get("ok"):
            raise TelegramError(f"Telegram menolak {method}: {self._scrub(str(data.get('description', r.status_code)))}")
        return data

    def call(self, method: str, payload: dict, files: dict | None = None) -> dict:
        if self.dry_run:
            self._log(f"[dry-run] {method} {json.dumps(payload, ensure_ascii=False)[:500]}")
            print(f"[dry-run] {method}: {payload.get('text') or payload.get('caption') or payload.get('callback_query_id', '')}"[:400])
            return {"ok": True, "result": [] if method == "getUpdates" else {"message_id": 0}}
        if method != "getUpdates":
            self._log(f"{method} chat={payload.get('chat_id', '-')}")
        return self._transport(method, payload, files) if files else self._transport(method, payload)

    # --- API
    def send(self, text: str, keyboard: dict | None = None, force_reply: bool = False, html: bool = False) -> dict:
        payload: dict = {"chat_id": self.admin, "text": potong(text)}
        if html:
            payload["parse_mode"] = "HTML"
        if keyboard:
            payload["reply_markup"] = keyboard
        elif force_reply:
            payload["reply_markup"] = {"force_reply": True, "input_field_placeholder": "Catatan revisi"}
        return self.call("sendMessage", payload)

    def send_video(self, path: Path, caption: str) -> dict:
        return self.call("sendVideo", {"chat_id": self.admin, "caption": caption[:1000], "supports_streaming": "true"}, {"video": path})

    def send_photos(self, paths: tuple[Path, ...], caption: str) -> dict:
        """Satu gambar sebagai foto; beberapa (carousel, maksimal 10) sebagai album."""
        if len(paths) == 1:
            return self.call("sendPhoto", {"chat_id": self.admin, "caption": caption[:1000]}, {"photo": paths[0]})
        berkas = {f"g{n}": p for n, p in enumerate(paths[:10], 1)}
        media = [{"type": "photo", "media": f"attach://{k}"} for k in berkas]
        media[0]["caption"] = caption[:1000]
        return self.call("sendMediaGroup", {"chat_id": self.admin, "media": json.dumps(media, ensure_ascii=False)}, berkas)

    def answer(self, callback_id: str, text: str) -> None:
        self.call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text[:180]})

    def edit(self, chat_id, message_id, text: str, html: bool = False) -> None:
        """Ganti teks pesan; tombolnya ikut hilang."""
        self.call("editMessageText", {"chat_id": chat_id, "message_id": message_id, "text": potong(text),
                                      **({"parse_mode": "HTML"} if html else {})})

    def unduh(self, file_id: str, tujuan: Path) -> None:
        path = self.call("getFile", {"file_id": file_id})["result"]["file_path"]
        try:
            r = httpx.get(f"{API}/file/bot{self._token}/{path}", timeout=180)
            r.raise_for_status()
        except httpx.HTTPError as e:                    # pesan galatnya memuat URL berisi token: jangan diteruskan
            raise TelegramError(f"gagal mengunduh dari Telegram: {type(e).__name__}") from None
        tujuan.parent.mkdir(parents=True, exist_ok=True)
        tujuan.write_bytes(r.content)

    def pasang_menu(self) -> None:
        """Daftar yang muncul saat admin mengetik / (hanya di chat admin)."""
        self.call("setMyCommands", {"commands": [{"command": n, "description": d} for n, d in perintah.MENU],
                                    "scope": {"type": "chat", "chat_id": self.admin}})

    def updates(self, offset: int, timeout: int = 25) -> list[dict]:
        return self.call("getUpdates", {"offset": offset, "timeout": timeout, "allowed_updates": ["message", "callback_query"]})["result"]


# ------------------------------------------------------------------ mengirim yang menunggu
def kirim_menunggu(tg: Telegram, root: Path, state: dict, gerbang: str | None = None, minggu: str | None = None,
                   simpan: Callable[[], None] = lambda: None, aktif: list[str] | None = None) -> int:
    """Kirim konten yang menunggu keputusan dan belum pernah dikirim (per versi), lalu kegagalan agen yang baru.

    `aktif` = bot yang sedang jalan: yang diminta dari platform lain tidak dikirim ke sini. Tanpa itu, semuanya dikirim."""
    terkirim = state.setdefault("terkirim", {})
    platform = "telegram" if aktif is not None else None
    n, minggu_rencana = 0, set()
    for item in keputusan.belum_terkirim(root, terkirim, gerbang, minggu, platform=platform, aktif=aktif):
        teks = item.teks
        if item.reel:
            kecil = keputusan.pratinjau(item.reel, root, item.id)
            if kecil:
                tg.send_video(kecil, f"{item.id} (pratinjau)")
            else:
                teks += "\n\n(Video tidak bisa dikirim; tonton di Panggung sebelum memutuskan.)"
        if item.gambar:
            tg.send_photos(item.gambar, f"{item.id} ({len(item.gambar)} gambar)")
        tg.send(teks, keyboard=papan_tombol(item))
        if item.gerbang == "rencana":
            minggu_rencana.add(item.minggu)
        keputusan.tandai(terkirim, item)
        simpan()                                     # putus di tengah jalan tidak mengirim ulang yang sudah sampai
        n += 1
    if gerbang is None:
        for kunci, balasan in bot_permintaan.pembuka_menunggu(root, terkirim, platform, aktif):
            _balas(tg, state, balasan)
            terkirim[kunci] = "1"
            simpan()
        for kunci, teks in keputusan.kegagalan_untuk(root, keputusan.kegagalan(root), platform, aktif):
            if kunci not in terkirim:
                tg.send(teks)
                terkirim[kunci] = "1"
                simpan()
        kirim_progres(tg, root, state, simpan)
        for teks in perintah.kabar_selesai(root, state):
            tg.send(teks)
            simpan()
    if not tg.dry_run:
        for m in sorted(minggu_rencana):
            events.emit("Perencana", "Admin", f"rencana {m} dikirim ke Telegram", minggu=m, path=events.events_path(root))
    return n


def kirim_progres(tg: Telegram, root: Path, state: dict, simpan: Callable[[], None] = lambda: None) -> None:
    """Satu pesan progres per pekerjaan, di-edit selama jalan. Gagal mengirim atau mengedit tidak menahan pesan lain."""
    for entri, isi, berakhir in perintah.progres_berubah(root, state):
        pesan_id = None
        try:
            if "id" in entri:
                tg.edit(tg.admin, entri["id"], ke_telegram(isi), html=True)
            else:
                pesan_id = (tg.send(ke_telegram(isi), html=True).get("result") or {}).get("message_id")
        except TelegramError as e:
            tg._log(f"progres {entri['kunci']}: {e}")
        perintah.progres_tercatat(entri, isi, berakhir, pesan_id)
        simpan()


# ------------------------------------------------------------------ state & handler
def load_state(path: Path) -> dict:
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    bawaan = {"offset": 0, "terkirim": {}, "tunggu": {}, "konfirmasi": {}, "ditunggu": [], "ingatan": {}}
    return {**bawaan, **state}            # kunci lain (draf, naskah yang ditunggu, kabar) juga harus selamat tiap dibaca ulang


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def _chat_of(update: dict) -> str:
    msg = update.get("message") or (update.get("callback_query") or {}).get("message") or {}
    return str((msg.get("chat") or {}).get("id", ""))


def _balas(tg: Telegram, state: dict, balasan: perintah.Balasan) -> None:
    if balasan.minta_catatan:                            # pesan berikutnya dianggap isi permintaannya
        state["tunggu"][tg.admin] = {"perintah": "revisi", "id": balasan.minta_catatan}
        tg.send(balasan.teks, force_reply=True)
        return
    tombol = [{"text": label, "callback_data": data} for label, data, _ in balasan.tombol]
    per_baris = bool(balasan.tombol) and all(aksi == "pilih" for _, _, aksi in balasan.tombol)
    baris = [[t] for t in tombol] if per_baris else [tombol]
    keyboard = {"inline_keyboard": baris} if tombol else None
    if balasan.video:
        tg.send_video(balasan.video, balasan.teks.splitlines()[0])
    if balasan.gambar:
        tg.send_photos(balasan.gambar, balasan.teks.splitlines()[0])
    if balasan.kartu:
        tg.send(ke_telegram(balasan.kartu), keyboard=keyboard, html=True)
    else:
        tg.send(balasan.teks, keyboard=keyboard)


def _lampiran(pesan: dict) -> tuple[str, str, int] | None:
    """(file_id, nama, ukuran) foto, video, atau berkas di satu pesan."""
    if foto := pesan.get("photo"):
        besar = foto[-1]                              # ukuran terbesar ada di akhir
        return besar["file_id"], "foto.jpg", besar.get("file_size", 0)
    if berkas := pesan.get("video") or pesan.get("document"):
        return berkas["file_id"], berkas.get("file_name") or "video.mp4", berkas.get("file_size", 0)
    return None


def _ambil_lampiran(root: Path, tg: Telegram, state: dict, lampiran: tuple[str, str, int], keterangan: str) -> None:
    file_id, nama, ukuran = lampiran
    sementara, galat = root / "data" / "bot" / f"unduhan{Path(nama).suffix.lower()}", ""
    try:
        if ukuran > MAKS_UNDUH:
            raise TelegramError("lebih dari 20 MB (batas Telegram untuk bot); unggah lewat Panggung")
        tg.unduh(file_id, sementara)
    except (TelegramError, OSError) as e:
        sementara, galat = None, str(e)
    bot_permintaan.terima(root, state, sementara, nama, keterangan, galat=galat)
    state["draf_perlu_balas"] = True                 # dibalas sekali sesudah semua foto satu album masuk


def handle_update(update: dict, root: Path, tg: Telegram, state: dict, pahami=None, **pekerja) -> str:
    """Proses satu update; kembalikan deskripsi singkat (untuk log/uji)."""
    if _chat_of(update) != tg.admin:
        tg._log(f"update ditolak dari chat={_chat_of(update) or '?'}")
        cq = update.get("callback_query")
        if cq:
            tg.answer(cq["id"], "Tidak diizinkan.")
        return "ditolak: bukan chat admin"

    cq = update.get("callback_query")
    if cq and str(cq.get("data") or "").startswith("p:"):                 # konfirmasi perintah
        hasil = perintah.konfirmasi(root, cq["data"], state, dari="telegram", **pekerja)
        msg = cq["message"]
        tg.answer(cq["id"], hasil)
        tg.edit(msg["chat"]["id"], msg["message_id"], potong(msg.get("text") or "", MAX_LEN - 200) + f"\n\n{hasil}")
        return hasil
    # pilihan konten (q:), sumber klip video (v:), progres pekerjaan (j:), susun minggu (s:), lihat hasil (l:), permintaan (b:)
    if cq and str(cq.get("data") or "").startswith(("q:", "v:", "j:", "s:", "l:", "b:")):
        balasan = perintah.pilih(root, cq["data"], state, dari="telegram", **pekerja)
        tg.answer(cq["id"], "")
        _balas(tg, state, balasan)
        return f"pilihan {cq['data'][2:]}"
    if cq:
        tombol = keputusan.urai(cq.get("data") or "")
        if not tombol:
            tg.answer(cq["id"], "Tombol lama atau tidak dikenal; gunakan pesan terbaru.")
            return "callback tidak dikenal"
        gerbang, task_id, versi, aksi = tombol
        msg = cq["message"]
        try:
            if aksi == "revisi":
                keputusan.periksa(root, gerbang, task_id, versi)
                state["tunggu"][tg.admin] = {"gerbang": gerbang, "id": task_id, "versi": versi}
                tg.answer(cq["id"], "Tulis catatan revisi.")
                tg.send(f"Balas dengan catatan revisi untuk {task_id}: apa yang perlu diubah? (/batal untuk urung)", force_reply=True)
                return "menunggu catatan revisi"
            hasil = keputusan.putuskan(root, gerbang, task_id, versi, aksi, "", "Telegram", **pekerja)
        except persetujuan.PutusanGagal as e:
            tg.answer(cq["id"], str(e))
            msg = cq["message"]                      # tombol usang dilepas agar tidak ditekan lagi
            tg.edit(msg["chat"]["id"], msg["message_id"], potong(msg.get("text") or task_id, MAX_LEN - 200) + f"\n\n{e}")
            return str(e)
        tg.answer(cq["id"], hasil)
        tg.edit(msg["chat"]["id"], msg["message_id"], potong(msg.get("text") or task_id, MAX_LEN - 200) + f"\n\n{IKON[aksi]} {hasil}")
        state["tunggu"].pop(tg.admin, None)
        return hasil

    pesan = update.get("message") or {}
    if lampiran := _lampiran(pesan):              # foto atau video: dikumpulkan jadi draf permintaan baru
        _ambil_lampiran(root, tg, state, lampiran, pesan.get("caption") or "")
        return "berkas diterima"
    text = (pesan.get("text") or "").strip()
    pending = state["tunggu"].get(tg.admin)
    if pending and text == "/batal":
        state["tunggu"].pop(tg.admin, None)
        tg.send(f"Revisi {pending['id']} diurungkan; kontennya tidak diubah.")
        return "revisi dibatalkan"
    if pending and text and not text.startswith(("/", "!")):             # catatan revisi didahulukan dari perintah
        state["tunggu"].pop(tg.admin, None)
        if pending.get("perintah"):                                      # dari /edit: dikonfirmasi dulu seperti perintah
            _balas(tg, state, perintah.jalankan(root, f"revisi {pending['id']} {text}", state, dari="telegram", **pekerja))
            return "revisi"
        try:
            hasil = keputusan.putuskan(root, pending["gerbang"], pending["id"], pending["versi"], "revisi", text, "Telegram", **pekerja)
        except persetujuan.PutusanGagal as e:
            hasil = str(e)
        tg.send(hasil)
        return hasil
    if not text:                                  # stiker dan sejenisnya
        return "diabaikan"
    if draf_balasan := bot_permintaan.teks(root, text, state):
        _balas(tg, state, draf_balasan)
        return "permintaan"
    balasan =perintah.jalankan(root, text, state, dari="telegram", pahami=pahami, **pekerja)
    if balasan is None:
        tg.send(perintah.TIDAK_PAHAM)
        return "tidak dipahami"
    _balas(tg, state, balasan)
    return (perintah.urai(text) or ("bebas",))[0]


def poll_once(tg: Telegram, root: Path, state_path: Path, timeout: int = 25, pahami=None, **pekerja) -> list[str]:
    state = load_state(state_path)
    out = []
    for up in tg.updates(state["offset"], timeout):
        state["offset"] = up["update_id"] + 1
        save_state(state_path, state)              # dicatat dulu: update yang gagal tidak diproses berulang
        out.append(handle_update(up, root, tg, state, pahami=pahami, **pekerja))
        save_state(state_path, state)
    if state.pop("draf_perlu_balas", False):
        _balas(tg, state, bot_permintaan.ringkas(root, state))
        save_state(state_path, state)
    return out
