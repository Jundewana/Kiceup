"""Ingatan percakapan, progres pekerjaan, intent baru, dan render pesan. Tanpa model dan tanpa jaringan."""

from datetime import datetime

import pytest
from test_keputusan import Pekerja, ke_tayang, minggu
from test_perintah import tulis_json

from dalang import antrean, chat, ingatan, perintah, progres, telegram_bot
from dalang.pesan import Pesan, ke_discord, ke_teks, ke_telegram
from dalang.schemas import Status

KINI = datetime(2026, 12, 8, 15, 36).timestamp()


class Obrolan:
    def __init__(self, root):
        self.root, self.state, self.p, self.kini = root, {}, Pekerja(), KINI
        self.niat = chat.Niat(aksi="lainnya")
        self.ditanya = []

    def kirim(self, teks):
        self.kini += 30

        def pahami(t):
            self.ditanya.append(t)
            return self.niat

        return perintah.jalankan(self.root, teks, self.state, kini=self.kini, pahami=pahami, **self.p.kw())

    def tekan(self, balasan, data=None):
        data = data or dict((a, d) for _, d, a in balasan.tombol)["y"]
        return perintah.konfirmasi(self.root, data, self.state, kini=self.kini, **self.p.kw())


@pytest.fixture
def obrolan(tmp_path):
    b = minggu(tmp_path)
    o = Obrolan(tmp_path)
    o.board = b
    return o


def jalan(root, kunci, tahap, **isi):
    p = root / "data" / "jobs" / f"{kunci}.json"
    job = antrean.keadaan(kunci, root) or {}
    tulis_json(p, {**job, "status": "bekerja", "tahap": tahap, "mulai": KINI, **isi})
    (root / "data" / "logs").mkdir(parents=True, exist_ok=True)
    (root / "data" / "logs" / "antrean.lock").write_text("1", encoding="utf-8")


def test_udah_sampai_mana_menjawab_pekerjaan_tadi_bukan_status_minggu_lain(obrolan):
    obrolan.niat = chat.Niat(aksi="susun_minggu", minggu="minggu depan")
    obrolan.tekan(obrolan.kirim("buatkan jadwal minggu depan"))
    jalan(obrolan.root, "minggu-2026-W51", "Menyusun rencana 7 hari")
    obrolan.ditanya.clear()
    b = obrolan.kirim("udah sampai mana?")
    assert "Jadwal 2026-W51" in b.teks and "⏳ Susun rencana" in b.teks and "✓ Riset tren" in b.teks
    assert "W49" not in b.teks and obrolan.ditanya == []                     # tidak perlu model
    obrolan.niat = chat.Niat(aksi="status")
    assert "belum punya konten" in obrolan.kirim("minggunya gimana").teks      # minggu yang dibahas: W51, bukan yang terbaru


@pytest.mark.parametrize("teks", ["udah sampai mana?", "yang tadi gimana?", "itu udah jadi?", "udah beres belum", "progresnya?",
                                  "geus nepi mana?", "tos rengse acan?", "sampe mana nih"])
def test_pertanyaan_progres_dikenali_tanpa_model(obrolan, teks):
    obrolan.kirim(teks)
    assert obrolan.ditanya == []


@pytest.mark.parametrize("teks", ["yang udah jadi tolong revisi dong","buatkan jadwal, yang lama sudah selesai",
                                  "menurutmu videonya sudah bagus?", "halo bang"])
def test_bukan_pertanyaan_progres_tetap_ke_model(obrolan, teks):
    obrolan.kirim(teks)
    assert obrolan.ditanya == [teks]


def test_lebih_dari_satu_pekerjaan_ditawarkan_sebagai_tombol(obrolan):
    for tid in ("T49-01", "T49-02"):
        obrolan.board.set_status(tid, Status.disetujui)
        antrean.antrekan("naskah", tid, obrolan.root)
    b = obrolan.kirim("udah sampai mana?")
    assert [d for _, d, _ in b.tombol] == ["j:naskah-T49-01", "j:naskah-T49-02"]
    assert "Naskah T49-02 menunggu giliran" in perintah.pilih(obrolan.root, "j:naskah-T49-02", obrolan.state).teks


def test_tanpa_id_memakai_konten_yang_terakhir_dibahas(obrolan):
    ke_tayang(obrolan.root, obrolan.board, "T49-02")
    obrolan.kirim("T49-02 menurutmu gimana")
    obrolan.niat = chat.Niat(aksi="edit", catatan="teksnya dibesarkan")
    b = obrolan.kirim("revisi yang tadi, teksnya dibesarkan")
    assert "T49-02" in b.teks and {a for _, _, a in b.tombol} == {"y", "n"}


def test_buat_konten_ditawari_pilihan_dan_setujui_hanya_menampilkan_tombol(obrolan):
    obrolan.board.set_status("T49-02", Status.disetujui)
    obrolan.niat = chat.Niat(aksi="buat_konten")
    b = obrolan.kirim("bisa gak mulai kerjain yang udah disetujui skrg?")
    assert any(d == "q:naskah:T49-02" for _, d, _ in b.tombol) and any(d.startswith("s:") for _, d, _ in b.tombol)
    sebelum = (obrolan.root / "data" / "board.csv").read_bytes()
    obrolan.niat = chat.Niat(aksi="setujui")
    assert "lewat tombol" in obrolan.kirim("acc semua dong").teks
    assert (obrolan.root / "data" / "board.csv").read_bytes() == sebelum


@pytest.mark.parametrize("teks, sasaran", [("hapus si t49 bang", "minggu 2026-W49"), ("hapus semua minggu 49 dong", "minggu 2026-W49"),
                                           ("hapus w49 aja", "minggu 2026-W49"), ("hapus T49-02 ya", "konten T49-02")])
def test_hapus_santai_dengan_satu_sasaran_langsung_dikonfirmasi(obrolan, teks, sasaran):
    sebelum = (obrolan.root / "data" / "board.csv").read_bytes()
    b = obrolan.kirim(teks)
    assert f"Hapus {sasaran}" in b.teks and {a for _, _, a in b.tombol} == {"y", "n"}
    assert (obrolan.root / "data" / "board.csv").read_bytes() == sebelum and obrolan.ditanya == []   # menunggu tombol


@pytest.mark.parametrize("teks", ["hapus", "hapus semua", "hapus video T49-02", "hapus w49 kecuali T49-02", "hapus T49-01 T49-02"])
def test_hapus_yang_tidak_jelas_tetap_ditanya(obrolan, teks):
    b = obrolan.kirim(teks)
    assert b.teks.startswith("Yang mana?") and b.tombol == []


def test_semua_saja_bukan_persetujuan_walau_ditebak_model(obrolan):
    obrolan.niat = chat.Niat(aksi="setujui")
    b = obrolan.kirim("semua")
    assert "lewat tombol" not in b.teks and b.tombol == []


@pytest.mark.parametrize("teks", ["kabarin ya kalau udh beres", "kabarinn kalau udh beres semua", "kasih tau ya kalo videonya udah jadi"])
def test_kabarin_mengikuti_yang_sedang_jalan(obrolan, teks):
    for tid in ("T49-01", "T49-02"):
        obrolan.board.set_status(tid, Status.disetujui)
        antrean.antrekan("naskah", tid, obrolan.root)
    b = obrolan.kirim(teks)
    assert "saya kabari di sini" in b.teks and "Naskah T49-01" in b.teks and "Naskah T49-02" in b.teks and obrolan.ditanya == []
    assert {p["kunci"] for p in ingatan.pekerjaan(obrolan.state)} >= {"naskah-T49-01", "naskah-T49-02"}
    assert set(obrolan.state["ditunggu"]) == {"naskah-T49-01", "naskah-T49-02"}


def test_kabarin_sesudah_berakhir_menyebut_yang_baru_gagal_bukan_sukses_lama(obrolan):
    obrolan.board.set_status("T49-02", Status.disetujui)
    antrean.antrekan("naskah", "T49-02", obrolan.root)
    jalan(obrolan.root, "naskah-T49-02", "Gagal", status="gagal", pesan="kuota habis", selesai=KINI)
    tulis_json(obrolan.root / "data" / "jobs" / "minggu-2026-W51.json",
               {"kunci": "minggu-2026-W51", "jenis": "minggu", "sasaran": "2026-W51", "status": "selesai", "tahap": "Selesai",
                "diminta": KINI - 4000, "selesai": KINI - 3600, "pesan": ""})
    ingatan.catat_pekerjaan(obrolan.state, "minggu-2026-W51", KINI - 4000)          # yang dimulai dari chat: jadwal lama
    b = obrolan.kirim("kabarin kalau udah beres")
    assert "Naskah T49-02 gagal" in b.teks and "W51" not in b.teks


def video_jadi(obrolan, tid="T49-02"):
    """Naskah selesai, lalu video selesai dan disetujui: keadaan percakapan W51 tanggal 9 Des 2026."""
    ke_tayang(obrolan.root, obrolan.board, tid)
    obrolan.board.set_status(tid, Status.terjadwal)
    tulis_json(obrolan.root / "data" / "jobs" / f"naskah-{tid}.json",
               {"kunci": f"naskah-{tid}", "jenis": "naskah", "sasaran": tid, "status": "selesai", "diminta": KINI - 5000,
                "selesai": KINI - 4900})
    tulis_json(obrolan.root / "data" / "tasks" / tid / "revisi.json",
               {"id": tid, "mode": "buat", "status": "selesai", "diminta": KINI - 900, "mulai": KINI - 900, "selesai": KINI - 300})


def test_video_yang_sudah_selesai_tetap_terlihat_sebagai_pekerjaan(obrolan):
    video_jadi(obrolan)
    assert progres.cari(obrolan.root, "video-T49-02")["status"] == "selesai"          # dulu hilang: pesan progresnya macet


@pytest.mark.parametrize("teks", ["progress T49-02 gimana", "udah sampai mana?"])
def test_progres_konten_yang_sudah_jadi_menyebut_keadaannya_bukan_naskah_lama(obrolan, teks):
    video_jadi(obrolan)
    b = obrolan.kirim(teks)
    assert "T49-02" in b.teks and "Terjadwal" in b.teks and "liat video T49-02" in b.teks
    assert "Lanjut bikin videonya" not in b.teks and obrolan.ditanya == []


@pytest.mark.parametrize("teks", ["semua progress w49 gimana", "mau liat dong semua progress", "progress w49"])
def test_progres_semua_atau_seminggu_menampilkan_tiap_konten(obrolan, teks):
    video_jadi(obrolan)
    tulis_json(obrolan.root / "data" / "jobs" / "minggu-2026-W49.json",
               {"kunci": "minggu-2026-W49", "jenis": "minggu", "sasaran": "2026-W49", "status": "selesai", "diminta": KINI - 9000,
                "selesai": KINI - 8000})
    b = obrolan.kirim(teks)
    assert "Minggu 2026-W49" in b.teks and "T49-01" in b.teks and "T49-02" in b.teks
    assert "menunggu persetujuan Anda" not in b.teks and obrolan.ditanya == []


def test_semua_progress_mengikuti_minggu_yang_barusan_disebut(obrolan):
    from dalang.schemas import Task

    obrolan.board.add(Task(**{**obrolan.board.get("T49-01").model_dump(), "id": "T50-01", "minggu": "2026-W50"}))
    assert "Minggu 2026-W50" in obrolan.kirim("mau liat semua progress").teks           # tanpa petunjuk: minggu terbaru
    obrolan.kirim("semua progress w49 gimana")
    assert "Minggu 2026-W49" in obrolan.kirim("mau liat dong semua progress").teks


@pytest.mark.parametrize("teks", ["liat vidnya", "liat videonya dong","kirimin video T49-02", "mana videonya"])
def test_liat_videonya_mengirim_berkas_konten_yang_dibahas(obrolan, monkeypatch, teks):
    monkeypatch.setattr(perintah.keputusan, "pratinjau", lambda reel, root, tid: reel)
    video_jadi(obrolan)
    obrolan.kirim("progress T49-02 gimana")
    b = obrolan.kirim(teks)
    assert b.video and b.video.name == "reel.mp4" and "T49-02" in b.teks and obrolan.ditanya == []


def test_liat_video_tanpa_rujukan_menawarkan_pilihan(obrolan, monkeypatch):
    monkeypatch.setattr(perintah.keputusan, "pratinjau", lambda reel, root, tid: reel)
    video_jadi(obrolan)
    b = obrolan.kirim("liat videonya dong")
    assert b.video is None and [d for _, d, _ in b.tombol] == ["l:T49-02"]
    assert perintah.pilih(obrolan.root, "l:T49-02", obrolan.state, kini=obrolan.kini).video.name == "reel.mp4"
    assert "belum punya" in obrolan.kirim("liat video T49-01").teks


def test_telegram_mengirim_video_yang_diminta(tmp_path):
    reel = tmp_path / "reel.mp4"
    reel.write_bytes(b"x")
    terkirim = []

    class Tg:
        admin = "1"

        def send(self, teks, keyboard=None, **kw):
            terkirim.append(("teks", teks))

        def send_video(self, path, caption):
            terkirim.append(("video", path.name))

    telegram_bot._balas(Tg(), {"tunggu": {}}, perintah.Balasan("T49-02", video=reel))
    assert terkirim == [("video", "reel.mp4"), ("teks", "T49-02")]


def test_satu_pesan_progres_di_edit_bukan_dikirim_ulang(obrolan):
    obrolan.board.set_status("T49-02", Status.disetujui)
    obrolan.kirim("/naskah T49-02")
    kiriman = []

    class Tg:
        admin = "1"

        def send(self, teks, **kw):
            kiriman.append(("kirim", teks))
            return {"result": {"message_id": 7}}

        def edit(self, chat_id, mid, teks, **kw):
            kiriman.append(("edit", teks))

    for tahap in (None, "Menulis naskah dan caption", "Memeriksa naskah", "Memeriksa naskah"):
        if tahap:
            jalan(obrolan.root, "naskah-T49-02", tahap, mulai=None)
        telegram_bot.kirim_progres(Tg(), obrolan.root, obrolan.state)
    assert [j for j, _ in kiriman] == ["kirim", "edit", "edit"]               # tahap sama tidak diedit lagi
    jalan(obrolan.root, "naskah-T49-02", "Selesai", status="selesai")
    telegram_bot.kirim_progres(Tg(), obrolan.root, obrolan.state)
    telegram_bot.kirim_progres(Tg(), obrolan.root, obrolan.state)
    assert [j for j, _ in kiriman] == ["kirim", "edit", "edit", "edit"] and "selesai" in kiriman[-1][1]


def test_perkiraan_tidak_pernah_penuh_sebelum_selesai():
    job = {"jenis": "minggu", "sasaran": "2026-W51", "status": "bekerja", "tahap": "Menyusun rencana 7 hari", "mulai": KINI}
    for menit in (0, 3, 30, 600):
        persen, sisa = progres.perkiraan(job, KINI + menit * 60)
        assert 40 <= persen <= 95 and sisa >= 1


def test_render_tiap_aplikasi():
    p = Pesan("Minggu <W51>", ("a & b",), "tunggu", "kaki")
    assert "<b>Minggu &lt;W51&gt;</b>" in ke_telegram(p) and "a &amp; b" in ke_telegram(p)
    d = ke_discord(p)
    assert d["color"] == 0xF2B134 and d["description"] == "a & b" and d["footer"] == {"text": "kaki"}
    assert ke_teks(p).splitlines() == ["🟡 Minggu <W51>", "a & b", "kaki"]


def test_minggu_dalam_bahasa_sunda():
    hari = datetime(2026, 12, 8).date()
    assert chat.minggu_iso("minggu payun", hari) == "2026-W51" and chat.minggu_iso("minggu ieu", hari) == "2026-W50"


def test_ingatan_tetap_terbatas():
    state = {}
    for i in range(30):
        ingatan.catat_pesan(state, "admin", f"pesan {i} T49-0{i % 5}", KINI)
        ingatan.catat_pekerjaan(state, f"naskah-T49-{i:02d}", KINI)
    assert len(state["ingatan"]["pesan"]) == ingatan.MAKS_PESAN and len(ingatan.pekerjaan(state)) == ingatan.MAKS_PEKERJAAN
    assert ingatan.konten_terakhir(state, KINI + ingatan.UMUR_KONTEN + 1) is None
