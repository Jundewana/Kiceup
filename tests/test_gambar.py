"""Pembuat konten gambar (poster dan carousel): desain HTML oleh Nakula, pemeriksaan program, pekerja, dan Panggung."""

import json

import pytest
import yaml
from fastapi.testclient import TestClient
from test_revisi import JUDUL, tulis

from dalang import gambar, revisi
from dalang.board import Board
from dalang.panggung import server, tugas as tugas_mod
from dalang.schemas import Format, Pilar, Plan, PlanItem, Status

TID = "T50-01"
STRUKTUR = [
    {"urutan": 1, "peran": "hook", "teks_layar": "Aturan kosan Ujang", "visual": "pintu kamar kos"},
    {"urutan": 2, "peran": "isi", "teks_layar": "Mie jangan dititip", "visual": "dokumen"},
    {"urutan": 3, "peran": "cta", "teks_layar": "Kamu tim Ujang?", "visual": "jambul"},
]
BRAND = {
    "company_name": "Gang Sakedap", "short_name": "Sakedap",
    "instagram": {"main": "@gangsakedap", "skit": "@gangsakedap"},
    "logo": {"file": "assets/logo/logo.jpg", "per_pillar": {"skit": "assets/logo/logo_skit.jpg"}},
    "colors": {"green": "#12B76A"},
    "default_cta": {"lore": "Menurut kamu, siapa Asep Wi-Fi?"},
}
HALAMAN = "<!doctype html><html><head><link rel='stylesheet' href='../../dasar.css'></head><body><h1>{isi}</h1></body></html>"


def folder(tmp_path, *bagian):
    return tmp_path.joinpath("racik", "desain", "tugas", TID, *bagian)


def siapkan(tmp_path, format=Format.poster, pilar=Pilar.lore, naskah_lolos=True, setuju=True):
    (tmp_path / "data" / "logs").mkdir(parents=True, exist_ok=True)
    b = Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")
    b.add_plan(Plan(minggu="2026-W50", items=[PlanItem(pilar=pilar, format=format, judul_kerja="Aturan kosan",
                                                       tanggal_tayang="2026-12-07", jam_tayang="19:00", alasan="Slot default, uji")]))
    if setuju:
        b.set_status(TID, Status.disetujui)
    d = tmp_path / "data" / "tasks" / TID
    tulis(d / "kreatif.json", json.dumps({"struktur": STRUKTUR, "caption": "Isi caption", "hashtag": ["#bandung"]}))
    tulis(d / "qa.json", json.dumps({"lolos": naskah_lolos, "tahap": "naskah", "skor_qa": 5}))
    tulis(tmp_path / "config" / "akun.yaml", yaml.safe_dump(BRAND, allow_unicode=True))
    return b


# ------------------------------------------------------------ bahan
def bahan(tmp_path, **kw):
    b = siapkan(tmp_path, **kw)
    return gambar.bahan(b.get(TID), tmp_path)


def test_poster_satu_halaman_carousel_satu_per_bagian(tmp_path):
    poster = bahan(tmp_path / "p")
    assert [h["berkas"] for h in poster["halaman"]] == ["halaman_01.html"] and len(poster["halaman"][0]["blok"]) == 3
    carousel = bahan(tmp_path / "c", format=Format.carousel)
    assert [h["berkas"] for h in carousel["halaman"]] == ["halaman_01.html", "halaman_02.html", "halaman_03.html"]
    assert carousel["halaman"][1]["blok"] == [{"peran": "isi", "teks": "Mie jangan dititip", "visual": "dokumen"}]
    assert (carousel["lebar"], carousel["tinggi"]) == (1080, 1350)


@pytest.mark.parametrize("pilar, akun, logo", [(Pilar.lore, "@gangsakedap", "logo.jpg"),
                                               (Pilar.skit, "@gangsakedap", "logo_skit.jpg")])
def test_brand_sesuai_pilar(tmp_path, pilar, akun, logo):
    b = bahan(tmp_path, pilar=pilar)["brand"]
    assert (b["instagram"], b["logo"]) == (akun, f"../../../assets/logo/{logo}") and "whatsapp" not in b


def test_foto_hanya_yang_tercatat_lisensinya(tmp_path):
    siapkan(tmp_path)
    for nama in ("boleh.jpg", "tanpa_catatan.jpg"):
        tulis(tmp_path / "footage" / "foto" / nama, "x")
    tulis(tmp_path / "footage" / "LICENSES.csv", "file,sumber,url,lisensi,tanggal_unduh\nfoto/boleh.jpg,Pemilik,-,Milik sendiri,2026-12-01\n")
    foto = gambar.bahan(gambar.revisi._papan(tmp_path).get(TID), tmp_path)["foto"]
    assert [f["berkas"] for f in foto] == ["../../../../footage/foto/boleh.jpg"]


def test_gaya_utama_dari_config(tmp_path):
    siapkan(tmp_path)
    assert gambar.bahan(gambar.revisi._papan(tmp_path).get(TID), tmp_path)["gaya"]["utama"] == ["bauhaus-modular", "constructivist-impact"]
    tulis(tmp_path / "config" / "desain.yaml", "gaya_utama: [swiss-editorial]\n")
    assert gambar.bahan(gambar.revisi._papan(tmp_path).get(TID), tmp_path)["gaya"]["utama"] == ["swiss-editorial"]


# ------------------------------------------------------------ pemeriksaan kode desain
@pytest.mark.parametrize("isi", [
    "<script>fetch('x')</script>",
    "<script src='../../lain.js'></script>",
    "<img src='x.jpg' onerror='alert(1)'>",
    "<img src='https://contoh.id/foto.jpg'>",
    "<img src='//contoh.id/foto.jpg'>",
    "<a href='javascript:alert(1)'>x</a>",
    "<iframe src='x'></iframe>",
    "<meta http-equiv='refresh' content='0'>",
    "<img src='file:///c:/rahasia'>",
])
def test_desain_berbahaya_ditolak(tmp_path, isi):
    tulis(folder(tmp_path, "halaman_01.html"), HALAMAN.format(isi=isi))
    assert gambar.cek_desain(folder(tmp_path), ["halaman_01.html"])


def test_desain_wajar_lolos(tmp_path):
    isi = ("<svg xmlns='http://www.w3.org/2000/svg'><text>Halo</text></svg><img src='../../../assets/logo/a.jpg'>"
           "<script src='../../dasar.js'></script><p>Konten bertema online</p>")
    tulis(folder(tmp_path, "halaman_01.html"), HALAMAN.format(isi=isi))
    assert gambar.cek_desain(folder(tmp_path), ["halaman_01.html"]) == ""


def test_halaman_kurang_dan_berkas_asing_dilaporkan(tmp_path):
    tulis(folder(tmp_path, "halaman_01.html"), HALAMAN.format(isi="x"))
    tulis(folder(tmp_path, "alat.js"), "x")
    galat = gambar.cek_desain(folder(tmp_path), ["halaman_01.html", "halaman_02.html"])
    assert "halaman_02.html" in galat and "alat.js" in galat


# ------------------------------------------------------------ pemeriksaan hasil foto
def laporan(teks=("Aturan kosan Ujang",), **kw):
    hal = {"berkas": "halaman_01.html", "teks": list(teks), "luar": [], "terpotong": [], "rusak": [], "diblokir": [],
           "font_gagal": [], "galat": [], **kw}
    return {"halaman": [hal]}


def test_teks_bertumpuk_ditolak(tmp_path):
    siapkan(tmp_path)
    teks = ("Mang Galon", "@gangsakedap")
    pesan = gambar.periksa_laporan(laporan(teks, bertumpuk=["Mang Galon × logo/gambar"]), tmp_path)
    assert "bertumpuk" in pesan and "logo" in pesan and "halaman_01.html" in pesan


def test_gaya_konten_gambar_bergilir_dalam_satu_minggu(tmp_path):
    from types import SimpleNamespace as T

    siapkan(tmp_path)
    daftar = ["bauhaus-modular", "constructivist-impact", "swiss-editorial"]
    pilih = []
    for n in (1, 2, 3, 4):
        t = T(id=f"T51-0{n}")
        g = gambar._gaya_ditetapkan(t, tmp_path, daftar)
        d = tmp_path / "data" / "tasks" / t.id
        d.mkdir(parents=True, exist_ok=True)
        (d / "bahan_gambar.json").write_text(json.dumps({"gaya": {"ditetapkan": g}}), encoding="utf-8")
        pilih.append(g)
    assert pilih[:3] == daftar and pilih[3] == daftar[0]                          # tiga gaya habis dulu, baru mengulang
    assert gambar._gaya_ditetapkan(T(id="T51-02"), tmp_path, daftar) == "constructivist-impact"     # revisi tidak berganti gaya
    assert gambar._gaya_ditetapkan(T(id="T52-01"), tmp_path, daftar) == "constructivist-impact"    # minggu lain: yang paling jarang dipakai (bauhaus sudah 2×)


def test_hasil_bersih_lolos(tmp_path):
    siapkan(tmp_path)
    teks = ("Mang Galon", "@gangsakedap", "Kopi 9 gelas, Euis tetap cape")
    assert gambar.periksa_laporan(laporan(teks), tmp_path) == ""


@pytest.mark.parametrize("kw, pesan", [
    (dict(luar=["JUDUL"]), "JUDUL"), (dict(terpotong=["HELM"]), "HELM"), (dict(rusak=["logo.jpg"]), "logo.jpg"),
    (dict(diblokir=["http://x"]), "http://x"), (dict(font_gagal=["Anton"]), "Anton"), (dict(galat=["TypeError"]), "TypeError"),
])
def test_cacat_tata_letak_dilaporkan(tmp_path, kw, pesan):
    siapkan(tmp_path)
    assert pesan in gambar.periksa_laporan(laporan(**kw), tmp_path)


@pytest.mark.parametrize("teks, pesan", [
    ("Hubungi 0812 3456 7890", "nomor"), ("@akunlain", "akun"), ("Bupati nyuri galon", "instansi"),
    ("[NAMA TOKOH]", "placeholder"),
])
def test_fakta_di_gambar_diperiksa(tmp_path, teks, pesan):
    siapkan(tmp_path)
    assert pesan in gambar.periksa_laporan(laporan((teks,)), tmp_path).lower()


# ------------------------------------------------------------ pekerja
class Tiruan:
    """Claude dan perintah tiruan: tiap panggilan Claude menjalankan satu aksi dari daftar."""

    def __init__(self, tmp_path, aksi, gagal=None, temuan=None, qa=None, qa_mati=False):
        self.root, self.aksi, self.gagal, self.temuan = tmp_path, list(aksi), gagal or [], list(temuan or [])
        self.qa, self.qa_mati = list(qa or []), qa_mati
        self.prompt, self.perintah_dijalankan = [], []

    def claude(self, prompt, task_id, sesi):
        self.prompt.append(prompt)
        aksi = self.aksi.pop(0) if self.aksi else (lambda f: "SELESAI")
        return aksi(self), "sesi-1"

    def periksa(self):
        """Tiruan `dalang qa`: menulis qa.json tahap render dan memindahkan status seperti agen QA."""
        if self.qa_mati:
            return False, "Groq tidak menjawab"
        lolos = self.qa.pop(0) if self.qa else True
        tulis(self.root / "data" / "tasks" / TID / "qa.json",
              json.dumps({"tahap": "render", "lolos": lolos, "skor_qa": 5 if lolos else 2, "masalah": [] if lolos else ["klaim aneh"]}))
        revisi._papan(self.root).set_status(TID, Status.siap_disetujui if lolos else Status.revisi_edit, actor="QA")
        return True, "ok"

    def perintah(self, args):
        self.perintah_dijalankan.append(args[1])
        if args[1] == "qa":
            return self.periksa()
        if self.gagal:
            return False, self.gagal.pop(0)
        berkas = sorted(folder(self.root).glob("halaman_*.html"))
        for n, _ in enumerate(berkas, 1):
            tulis(self.root / "racik" / "output" / TID / f"gambar_{n:02d}.jpg", f"render {len(self.perintah_dijalankan)}")
        hasil = {"halaman": [laporan(**(self.temuan.pop(0) if self.temuan else {}))["halaman"][0] for _ in berkas]}
        tulis(self.root / "racik" / "work" / TID / "laporan_gambar.json", json.dumps(hasil))
        return True, "ok"


def tulis_desain(isi="jadi", halaman=1):
    def a(f):
        for n in range(1, halaman + 1):
            tulis(folder(f.root, f"halaman_{n:02d}.html"), HALAMAN.format(isi=isi))
        return "Desain dibuat."

    return a


def buat(tmp_path, f):
    gambar.antrekan(TID, tmp_path)
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    return revisi.baca(TID, tmp_path)


def test_gambar_baru_sampai_siap_disetujui(tmp_path):
    b = siapkan(tmp_path, format=Format.carousel)
    f = Tiruan(tmp_path, [tulis_desain(halaman=3)])
    job = buat(tmp_path, f)
    assert job["status"] == "selesai", job["pesan"]
    t = b.get(TID)
    assert t.status == Status.siap_disetujui and t.file_hasil == "racik/output/T50-01/gambar_01.jpg"
    assert f.perintah_dijalankan == ["gambar", "qa"]
    assert "halaman_03.html" in f.prompt[0] and "bahan_gambar.json" in f.prompt[0] and "lembar_gambar" in f.prompt[1]
    caption = json.loads((tmp_path / "data" / "tasks" / TID / "caption.json").read_text("utf-8"))
    assert caption == {"caption": "Isi caption", "hashtags": ["#bandung"]}
    assert (tmp_path / "data" / "tasks" / TID / "bahan_gambar.json").exists()


def test_perbaikan_sesudah_periksa_dirender_ulang(tmp_path):
    siapkan(tmp_path)
    f = Tiruan(tmp_path, [tulis_desain("satu"), tulis_desain("dua")])
    assert buat(tmp_path, f)["status"] == "selesai"
    assert f.perintah_dijalankan == ["gambar", "gambar", "qa"]


def test_galat_kode_render_dan_fakta_dikirim_balik(tmp_path):
    siapkan(tmp_path)
    f = Tiruan(tmp_path, [tulis_desain("<script>x</script>"), tulis_desain("satu"), tulis_desain("dua"), tulis_desain("tiga")],
               gagal=["Chrome tidak jalan"], temuan=[{"teks": ["Bupati nyuri galon"]}])
    assert buat(tmp_path, f)["status"] == "selesai"
    assert "script" in f.prompt[1] and "Chrome tidak jalan" in f.prompt[2] and "instansi" in f.prompt[3]


@pytest.mark.parametrize("kasus", ["naskah_kosong", "tidak_bisa", "tanpa_perubahan", "render_terus_gagal"])
def test_gagal_membersihkan_sisa_dan_status_tetap(tmp_path, kasus):
    b = siapkan(tmp_path)
    aksi = [tulis_desain(f"percobaan {i}") for i in range(10)]
    gagal = []
    kreatif = tmp_path / "data" / "tasks" / TID / "kreatif.json"
    isi_asli = kreatif.read_text("utf-8")
    if kasus == "naskah_kosong":
        kreatif.write_text(json.dumps({"struktur": []}), "utf-8")
    if kasus == "tidak_bisa":
        aksi = [lambda f: "TIDAK BISA: bahan kurang"]
    if kasus == "tanpa_perubahan":
        aksi = [lambda f: "Sudah."]
    if kasus == "render_terus_gagal":
        gagal = ["galat"] * 10
    job = buat(tmp_path, Tiruan(tmp_path, aksi, gagal))
    assert job["status"] == "gagal" and job["pesan"]
    assert b.get(TID).status == Status.disetujui and not folder(tmp_path).exists()
    assert not (tmp_path / "data" / "tasks" / TID / "caption.json").exists()
    assert tugas_mod.hitung(tmp_path, "2026-W50")["tugas"][0]["revisi"]["mode"] == "gambar"
    kreatif.write_text(isi_asli, "utf-8")
    job = buat(tmp_path, Tiruan(tmp_path, [tulis_desain()]))
    assert job["status"] == "selesai", job["pesan"]


def test_qa_menolak_diperbaiki_lalu_lolos(tmp_path):
    b = siapkan(tmp_path)
    f = Tiruan(tmp_path, [tulis_desain("satu"), lambda f: "SELESAI", tulis_desain("dua")], qa=[False, True])
    job = buat(tmp_path, f)
    assert job["status"] == "selesai", job["pesan"]
    assert b.get(TID).status == Status.siap_disetujui and f.perintah_dijalankan == ["gambar", "qa", "gambar", "qa"]
    assert "klaim aneh" in f.prompt[2]


def test_qa_terus_menolak_bisa_dibuat_lagi(tmp_path):
    b = siapkan(tmp_path)
    f = Tiruan(tmp_path, [tulis_desain(f"percobaan {i}") for i in range(10)], qa=[False] * 10)
    assert buat(tmp_path, f)["status"] == "gagal"
    assert b.get(TID).status == Status.revisi_edit and not gambar.hasil(TID, tmp_path)
    assert tugas_mod.hitung(tmp_path, "2026-W50")["tugas"][0]["siap_gambar"] is True          # qa.json naskah dikembalikan
    job = buat(tmp_path, Tiruan(tmp_path, [tulis_desain()]))
    assert job["status"] == "selesai", job["pesan"]
    assert b.get(TID).status == Status.siap_disetujui


def test_qa_tanpa_keputusan_gagal_dan_bisa_dibuat_lagi(tmp_path):
    b = siapkan(tmp_path)
    job = buat(tmp_path, Tiruan(tmp_path, [tulis_desain()], qa_mati=True))
    assert job["status"] == "gagal" and "Groq" in job["pesan"]
    assert b.get(TID).status == Status.dirender and gambar.alasan_tak_bisa_buat(b.get(TID), tmp_path) == ""


# ------------------------------------------------------------ revisi atas permintaan admin
def sudah_jadi(tmp_path):
    """Gambar sudah lolos QA, lalu admin meminta revisi."""
    from dalang import persetujuan

    b = siapkan(tmp_path)
    assert buat(tmp_path, Tiruan(tmp_path, [tulis_desain("versi lama")]))["status"] == "selesai"
    persetujuan.putuskan_tayang(b, TID, False, "uji", "latar lebih terang")
    tulis(tmp_path / "data" / "tasks" / TID / "caption.json", '{"caption": "disunting", "hashtags": []}')
    return b


def minta_revisi(tmp_path, f):
    revisi.antrekan(TID, tmp_path, "latar lebih terang")
    revisi.kerjakan_antrean(tmp_path, f.claude, f.perintah)
    return revisi.baca(TID, tmp_path)


def test_revisi_mengubah_desain_yang_ada(tmp_path):
    b = sudah_jadi(tmp_path)
    ada = []

    def ubah(f):
        ada.append(folder(tmp_path, "halaman_01.html").read_text("utf-8"))
        return tulis_desain("versi baru")(f)

    f = Tiruan(tmp_path, [ubah])
    job = minta_revisi(tmp_path, f)
    assert job["status"] == "selesai" and job["mode"] == "revisi", job["pesan"]
    assert "versi lama" in ada[0] and "latar lebih terang" in f.prompt[0] and "halaman_01.html" in f.prompt[0]
    assert b.get(TID).status == Status.siap_disetujui and f.perintah_dijalankan == ["gambar", "qa"]
    caption = json.loads((tmp_path / "data" / "tasks" / TID / "caption.json").read_text("utf-8"))
    assert caption["caption"] == "disunting"                                        # revisi tidak menimpa caption


def test_revisi_gagal_mempertahankan_gambar_lama_dan_bisa_diulang(tmp_path):
    b = sudah_jadi(tmp_path)
    hasil = tmp_path / "racik" / "output" / TID / "gambar_01.jpg"
    lama = hasil.read_bytes()
    job = minta_revisi(tmp_path, Tiruan(tmp_path, [lambda f: "TIDAK BISA: di luar fakta brand"]))
    assert job["status"] == "gagal" and job["pesan"].startswith("TIDAK BISA")
    assert hasil.read_bytes() == lama and b.get(TID).status == Status.revisi_edit
    assert gambar.alasan_tak_bisa_buat(b.get(TID), tmp_path)                         # revisi, bukan buat baru
    job = minta_revisi(tmp_path, Tiruan(tmp_path, [tulis_desain("versi baru")]))
    assert job["status"] == "selesai", job["pesan"]


def test_revisi_tanpa_desain_ditolak(tmp_path):
    b = sudah_jadi(tmp_path)
    for f in folder(tmp_path).glob("*"):
        f.unlink()
    job = minta_revisi(tmp_path, Tiruan(tmp_path, [tulis_desain()]))
    assert job["status"] == "gagal" and "desain" in job["pesan"].lower() and b.get(TID).status == Status.revisi_edit


@pytest.mark.parametrize("siap, pesan", [
    (dict(setuju=False), "Direncanakan"),
    (dict(naskah_lolos=False), "naskah"),
    (dict(format=Format.reels_broll), "bukan konten gambar"),
])
def test_antrekan_menolak_yang_belum_siap(tmp_path, siap, pesan):
    siapkan(tmp_path, **siap)
    with pytest.raises(revisi.RevisiGagal, match=pesan):
        gambar.antrekan(TID, tmp_path)


def test_izin_claude_hanya_folder_desain_tugas_itu():
    cmd = gambar.perintah_claude("claude", TID, "s1", "sonnet")
    assert [x for x in cmd if x.startswith("Edit(")] == [f"Edit(./racik/desain/tugas/{TID}/**)", f"Edit(./data/tasks/{TID}/caption.json)"]
    for bendera in ("--restricted", "--safe-mode", "--strict-mcp-config", "dontAsk"):
        assert bendera in cmd
    assert "Bash" not in " ".join(cmd) and "Read(./.env)" in cmd and cmd[-2:] == ["--resume", "s1"]


def test_pekerja_sungguhan_memakai_izin_gambar(tmp_path, monkeypatch):
    siapkan(tmp_path)
    dipakai = []
    f = Tiruan(tmp_path, [tulis_desain()])

    def asli(root, susun=None):
        dipakai.append(susun)
        return f.claude

    monkeypatch.setattr(revisi, "claude_asli", asli)
    gambar.antrekan(TID, tmp_path)
    revisi.kerjakan_antrean(tmp_path, perintah=f.perintah)
    assert dipakai == [gambar.perintah_claude]


# ------------------------------------------------------------ Panggung
def klien(tmp_path, dipanggil):
    return TestClient(server.create_app(root=tmp_path, events_file=tmp_path / "data" / "logs" / "events.jsonl", otomatis=True,
                                        host_boleh=("testserver",), pekerja=lambda r: dipanggil.append("video"),
                                        pekerja_cepat=lambda r: dipanggil.append("cepat")))


def test_tombol_buat_gambar(tmp_path):
    siapkan(tmp_path)
    dipanggil = []
    c = klien(tmp_path, dipanggil)
    awal = c.get("/api/tugas").json()["tugas"][0]
    assert awal["siap_gambar"] is True and awal["siap_video"] is False and awal["gambar"] == []
    r = c.post("/api/kerja", json={"jenis": "gambar", "id": TID}, headers=JUDUL)
    assert r.status_code == 200 and dipanggil == ["video"]
    t = c.get("/api/tugas").json()["tugas"][0]
    assert (t["revisi"]["mode"], t["revisi"]["status"], t["siap_gambar"]) == ("gambar", "antre", False)


def test_gambar_tampil_di_panggung(tmp_path):
    siapkan(tmp_path)
    assert buat(tmp_path, Tiruan(tmp_path, [tulis_desain()]))["status"] == "selesai"
    c = klien(tmp_path, [])
    t = c.get("/api/tugas").json()["tugas"][0]
    assert len(t["gambar"]) == 1 and t["gambar"][0].startswith(f"/media/{TID}/gambar/1.jpg?v=") and t["siap_gambar"] is False
    tahap = {s["kunci"]: s["state"] for s in t["tahap"]}
    assert (tahap["render"], tahap["qa"], tahap["tinjau"], t["qa_tahap"]) == ("done", "done", "now", "render")
    assert c.get(t["gambar"][0]).status_code == 200
    r = c.get(f"/media/{TID}/thumb.jpg")                                             # cuplikan di jalur Panggung dan kartu setuju
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-cache"          # ID dipakai ulang sesudah arsip: peramban tidak boleh menyimpan yang lama
    for salah in (f"/media/{TID}/gambar/2.jpg", f"/media/{TID}/gambar/0.jpg", "/media/..%2Fx/gambar/1.jpg"):
        assert c.get(salah).status_code in (404, 422)


def test_bot_menyebut_gambar_bukan_revisi_video(tmp_path):
    from dalang import keputusan, perintah

    siapkan(tmp_path)
    buat(tmp_path, Tiruan(tmp_path, [lambda f: "TIDAK BISA: bahan kurang"]))
    ((_, teks),) = keputusan.kegagalan(tmp_path)
    assert teks.startswith(f"GAGAL gambar {TID}")
    assert "gambar: gagal" in perintah.jalankan(tmp_path, "status", {}).teks
    jawab = perintah.jalankan(tmp_path, f"ulang {TID}", {})
    assert "Panggung" in jawab.teks and not jawab.tombol
