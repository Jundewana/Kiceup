"""Bot Telegram: keputusan per konten dengan tombol, video pratinjau, dan keamanan token."""

import json

import pytest
from test_keputusan import Pekerja, cari, ke_tayang, minggu

from dalang import keputusan, telegram_bot as tb
from dalang.schemas import Status

TOKEN = "123456:SECRET-TOKEN-XYZ"
ADMIN = "777"


class Fake:
    """Transport palsu: mencatat panggilan, mengembalikan update yang diantrekan."""

    def __init__(self):
        self.calls, self.queue, self.berkas = [], [], []

    def __call__(self, method, payload, files=None):
        self.calls.append((method, payload))
        if files:
            self.berkas.append((method, files["video"].name))
        if method == "getUpdates":
            q, self.queue = self.queue, []
            return {"ok": True, "result": q}
        return {"ok": True, "result": {"message_id": 1}}

    def sent(self, method):
        return [p for m, p in self.calls if m == method]


@pytest.fixture
def env(tmp_path, monkeypatch):
    fake = Fake()
    tg = tb.Telegram(TOKEN, ADMIN, transport=fake, log_path=tmp_path / "tg.log")
    board = minggu(tmp_path)
    monkeypatch.setattr(keputusan, "pratinjau", lambda reel, root, tid: reel)
    p = Pekerja()
    state = tb.load_state(tmp_path / "state.json")

    def proses(update):
        return tb.handle_update(update, tmp_path, tg, state, **p.kw())

    return fake, tg, board, state, proses, tmp_path


def cb(data, chat=ADMIN, cid="c1"):
    return {"update_id": 1, "callback_query": {"id": cid, "data": data, "message": {"message_id": 9, "text": "RENCANA T49-02", "chat": {"id": int(chat)}}}}


def msg(text, chat=ADMIN, uid=2):
    return {"update_id": uid, "message": {"text": text, "chat": {"id": int(chat)}}}


def tombol(tmp_path, tid, aksi):
    return keputusan.kode(cari(tmp_path, tid), aksi)


def siapkan_footage(root, board, tid="T49-01"):
    """Konten skit Disetujui bertanda footage, naskah lolos, dan 2 klip skit di indeks."""
    import csv

    from dalang import footage

    board.set_status(tid, Status.disetujui, note="[produksi: footage]")
    d = root / "data" / "tasks" / tid
    d.mkdir(parents=True, exist_ok=True)
    (d / "kreatif.json").write_text(json.dumps({"hook": "x", "struktur": [{"durasi_detik": 3}]}), encoding="utf-8")
    (d / "qa.json").write_text(json.dumps({"lolos": True, "tahap": "naskah", "skor_qa": 5}), encoding="utf-8")
    (root / "footage").mkdir(exist_ok=True)
    with open(root / "footage" / "INDEX.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(footage.COLS)
        w.writerows([(f"stock/Motor/k{i}.mp4", "klip", "skit", 10, "9:16") for i in range(2)])


def test_tombol_sumber_klip_video_footage_sampai_ke_konfirmasi(env):
    fake, tg, board, state, proses, root = env
    siapkan_footage(root, board)
    assert proses(cb("v:folder:T49-01")) == "pilihan folder:T49-01"
    kirim = fake.sent("sendMessage")[-1]
    assert "Dari footage asli" in kirim["text"] and "Edge TTS" in kirim["text"]
    datas = [b["callback_data"] for baris in kirim["reply_markup"]["inline_keyboard"] for b in baris]
    assert [d[:2] for d in datas] == ["p:", "p:"]
    assert proses(cb("v:folder:T49-99")) == "pilihan folder:T49-99"                       # ID yang tidak ada: dijawab, tidak mogok
    assert "T49-99" in fake.sent("sendMessage")[-1]["text"] or "tidak" in fake.sent("sendMessage")[-1]["text"].lower()


def test_tiap_konten_dikirim_dengan_tombolnya_sekali(env):
    fake, tg, board, state, _, root = env
    assert tb.kirim_menunggu(tg, root, state) == 7
    pesan = fake.sent("sendMessage")
    assert len(pesan) == 7 and all(p["chat_id"] == ADMIN for p in pesan)
    datas = [b["callback_data"] for baris in pesan[0]["reply_markup"]["inline_keyboard"] for b in baris]
    assert [keputusan.urai(d)[3] for d in datas] == ["setuju", "revisi", "batal"]
    assert tb.kirim_menunggu(tg, root, state) == 0


def test_video_dikirim_beserta_caption_dan_tombol_tanpa_batalkan(env):
    fake, tg, board, state, _, root = env
    ke_tayang(root, board)
    tb.kirim_menunggu(tg, root, state, gerbang="tayang")
    assert fake.berkas == [("sendVideo", fake.berkas[0][1])] and fake.berkas[0][1].endswith("reel.mp4")
    (p,) = fake.sent("sendMessage")
    assert "Liburan ke Bandung?" in p["text"]
    datas = [b["callback_data"] for baris in p["reply_markup"]["inline_keyboard"] for b in baris]
    assert [keputusan.urai(d)[3] for d in datas] == ["setuju", "revisi"]


def test_setuju_mengubah_satu_konten_dan_idempoten(env):
    fake, tg, board, state, proses, root = env
    data = tombol(root, "T49-02", "setuju")
    assert proses(cb(data)).startswith("T49-02")
    assert board.get("T49-02").status == Status.disetujui and board.get("T49-03").status == Status.direncanakan
    assert "T49-02" in fake.sent("editMessageText")[0]["text"] and "reply_markup" not in fake.sent("editMessageText")[0]
    assert "tidak lagi menunggu" in proses(cb(data))
    assert "tidak lagi menunggu" in fake.sent("answerCallbackQuery")[-1]["text"]
    usang = fake.sent("editMessageText")[-1]                       # tombol usang dilepas dari pesannya
    assert "tidak lagi menunggu" in usang["text"] and "reply_markup" not in usang


def test_revisi_dua_langkah(env):
    fake, tg, board, state, proses, root = env
    assert proses(cb(tombol(root, "T49-02", "revisi"))) == "menunggu catatan revisi"
    assert fake.sent("sendMessage")[-1]["reply_markup"]["force_reply"] is True
    assert board.get("T49-02").status == Status.direncanakan                    # belum berubah sebelum catatan ditulis
    proses(msg("Ganti hook konten ini"))
    assert board.get("T49-02").status == Status.revisi_rencana and "Ganti hook" in board.get("T49-02").catatan
    assert board.get("T49-03").status == Status.direncanakan
    assert proses(msg("pesan acak")) == "tidak dipahami"


def test_revisi_bisa_dibatalkan(env):
    fake, tg, board, state, proses, root = env
    proses(cb(tombol(root, "T49-02", "revisi")))
    assert proses(msg("/batal")) == "revisi dibatalkan"
    assert proses(msg("pesan acak")) == "tidak dipahami" and board.get("T49-02").status == Status.direncanakan


@pytest.mark.parametrize("teks", ["halo", "bikinin video dong", "setuju T49-02"])
def test_kalimat_bebas_dijawab_dengan_petunjuk_bukan_didiamkan(env, teks):
    fake, tg, board, state, proses, root = env
    assert proses(msg(teks)) == "tidak dipahami"
    (p,) = fake.sent("sendMessage")
    assert "bantuan" in p["text"] and board.get("T49-02").status == Status.direncanakan


def test_pesan_tanpa_teks_diabaikan(env):
    fake, tg, board, state, proses, root = env
    stiker = {"update_id": 3, "message": {"chat": {"id": int(ADMIN)}, "sticker": {}}}
    assert proses(stiker) == "diabaikan" and fake.sent("sendMessage") == []


def test_chat_lain_ditolak_dan_papan_tak_berubah(env):
    fake, tg, board, state, proses, root = env
    assert proses(cb(tombol(root, "T49-02", "setuju"), chat="999")) == "ditolak: bukan chat admin"
    assert proses(msg("/status", chat="999")).startswith("ditolak")
    assert {t.status for t in board.list()} == {Status.direncanakan}
    assert fake.sent("answerCallbackQuery")[0]["text"] == "Tidak diizinkan."


@pytest.mark.parametrize("data", ["hapus:semua:ok", "plan:2026-W49:ok"])
def test_tombol_tidak_dikenal_atau_lama(env, data):
    fake, tg, board, state, proses, root = env
    assert proses(cb(data)) == "callback tidak dikenal"
    assert {t.status for t in board.list()} == {Status.direncanakan}


def test_status(env):
    fake, tg, board, state, proses, root = env
    assert proses(msg("/status")) == "status" and "Direncanakan: 7" in fake.sent("sendMessage")[-1]["text"]


def test_perintah_memakai_tombol_konfirmasi(env):
    from test_perintah import naskah_lolos

    fake, tg, board, state, proses, root = env
    board.set_status("T49-02", Status.disetujui)
    naskah_lolos(root, "T49-02")
    assert proses(msg("/video T49-02")) == "video"
    tombol = fake.sent("sendMessage")[-1]["reply_markup"]["inline_keyboard"][0]
    assert [t["text"] for t in tombol] == ["▶️ Jalankan", "Batal"]
    assert "T49-02" in proses(cb(tombol[0]["callback_data"]))
    assert (root / "data" / "tasks" / "T49-02" / "revisi.json").exists()
    assert "reply_markup" not in fake.sent("editMessageText")[-1]


def test_menu_perintah_dipasang_untuk_chat_admin(env):
    fake, tg, board, state, _, root = env
    tg.pasang_menu()
    (p,) = fake.sent("setMyCommands")
    assert p["scope"] == {"type": "chat", "chat_id": ADMIN}
    assert [c["command"] for c in p["commands"]][:4] == ["status", "senin", "tanya", "naskah"]


def test_pilih_konten_lalu_tulis_perubahan_lalu_konfirmasi(env):
    fake, tg, board, state, proses, root = env
    ke_tayang(root, board, "T49-02")
    proses(msg("/edit"))
    baris = fake.sent("sendMessage")[-1]["reply_markup"]["inline_keyboard"]
    assert [len(b) for b in baris] == [1]                                   # satu konten per baris
    proses(cb(baris[0][0]["callback_data"]))
    assert fake.sent("sendMessage")[-1]["reply_markup"]["force_reply"] is True
    proses(msg("latar lebih terang"))
    konfirmasi = fake.sent("sendMessage")[-1]
    assert "latar lebih terang" in konfirmasi["text"]
    assert [t["text"] for t in konfirmasi["reply_markup"]["inline_keyboard"][0]] == ["▶️ Jalankan", "Batal"]
    assert board.get("T49-02").status == Status.siap_disetujui              # belum dijalankan


def test_video_hasil_permintaan_discord_tidak_dikirim_ke_telegram(env):
    from dalang import asal

    fake, tg, board, state, _, root = env
    ke_tayang(root, board, "T49-02")
    asal.catat(root, "T49-02", "discord")
    tb.kirim_menunggu(tg, root, state, gerbang="tayang", aktif=["telegram", "discord"])
    assert fake.sent("sendVideo") == [] and fake.sent("sendMessage") == []
    asal.catat(root, "T49-02", "telegram")
    tb.kirim_menunggu(tg, root, state, gerbang="tayang", aktif=["telegram", "discord"])
    assert len(fake.sent("sendVideo")) == 1


def test_perintah_dari_chat_lain_ditolak(env):
    fake, tg, board, state, proses, root = env
    assert proses(msg("/kirim", chat="999")).startswith("ditolak") and fake.sent("sendMessage") == []


def test_catatan_revisi_didahulukan_dari_perintah(env):
    fake, tg, board, state, proses, root = env
    proses(cb(tombol(root, "T49-02", "revisi")))
    proses(msg("video pembuka diganti"))                       # diawali kata perintah, tetapi ini catatan revisi
    assert board.get("T49-02").status == Status.revisi_rencana and "video pembuka diganti" in board.get("T49-02").catatan


def test_kegagalan_dikirim_sekali(env, monkeypatch):
    fake, tg, board, state, _, root = env
    monkeypatch.setattr(keputusan, "daftar_menunggu", lambda r: [])
    monkeypatch.setattr(keputusan, "kegagalan", lambda r: [("gagal:x:1", "GAGAL T49-01: kuota habis")])
    tb.kirim_menunggu(tg, root, state)
    tb.kirim_menunggu(tg, root, state)
    assert [p["text"] for p in fake.sent("sendMessage")] == ["GAGAL T49-01: kuota habis"]


def test_poll_menyimpan_offset(env):
    fake, tg, board, state, _, root = env
    sp = root / "poll.json"
    p = Pekerja()
    fake.queue = [dict(cb(tombol(root, "T49-02", "setuju")), update_id=41)]
    assert len(tb.poll_once(tg, root, sp, **p.kw())) == 1
    assert json.loads(sp.read_text(encoding="utf-8"))["offset"] == 42
    assert tb.poll_once(tg, root, sp, **p.kw()) == []
    assert fake.sent("getUpdates")[-1]["offset"] == 42


def test_status_lama_tanpa_kunci_baru_tetap_terbaca(tmp_path):
    (tmp_path / "s.json").write_text('{"offset": 7, "pending_revisi": {}}', encoding="utf-8")
    s = tb.load_state(tmp_path / "s.json")
    assert (s["offset"], s["terkirim"], s["tunggu"]) == (7, {}, {})


def test_dry_run_tanpa_jaringan(tmp_path, capsys):
    called = []
    tg = tb.Telegram(TOKEN, ADMIN, dry_run=True, transport=lambda *a: called.append(a), log_path=tmp_path / "t.log")
    minggu(tmp_path)
    tb.kirim_menunggu(tg, tmp_path, tb.load_state(tmp_path / "s.json"))
    assert called == [] and "[dry-run] sendMessage" in capsys.readouterr().out
    assert tg.updates(0) == []


@pytest.mark.parametrize("pakai_berkas", [False, True])
def test_token_tidak_bocor(tmp_path, monkeypatch, pakai_berkas):
    import httpx

    def boom(url, **kw):
        raise httpx.ConnectError(f"gagal {url}")           # pesan asli memuat token

    monkeypatch.setattr(httpx, "post", boom)
    tg = tb.Telegram(TOKEN, ADMIN, log_path=tmp_path / "t.log")
    (tmp_path / "v.mp4").write_bytes(b"x")
    with pytest.raises(tb.TelegramError) as e:
        tg.send_video(tmp_path / "v.mp4", "T49-01") if pakai_berkas else tg.send("halo")
    assert "SECRET-TOKEN" not in str(e.value)
    assert "SECRET-TOKEN" not in (tmp_path / "t.log").read_text(encoding="utf-8")


def test_from_env_wajib_isi_kecuali_dry_run(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_ADMIN_CHAT_ID", raising=False)
    monkeypatch.setattr(tb, "load_dotenv", lambda *a, **k: None)
    with pytest.raises(tb.TelegramError, match=".env"):
        tb.Telegram.from_env()
    assert tb.Telegram.from_env(dry_run=True).dry_run
