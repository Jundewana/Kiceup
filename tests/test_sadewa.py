"""Sadewa: membaca Insights konten yang sudah tayang di akun Instagram tes (hanya GET) dan menyimpannya. Meta dipalsukan."""

import json
import urllib.parse
from datetime import datetime, timezone

import httpx
import pytest
from test_gatotkaca import ENV, TOKEN, UID, siapkan
from typer.testing import CliRunner

from dalang import events, gatotkaca, sadewa
from dalang.board import Board
from dalang.cli import app
from dalang.schemas import Format, Status

MEDIA = "18120419369025602"
POSTING = datetime(2026, 12, 2, 2, 45, tzinfo=timezone.utc)              # 09.45 WIB


def sesudah(jam: float) -> float:
    return POSTING.timestamp() + jam * 3600


class Meta:
    """Meta palsu untuk Insights: mencatat permintaan; metrik tertentu bisa dibuat tidak didukung atau kosong."""

    def __init__(self, tidak_ada=(), kosong=(), username="akun_decoy", nilai=None, izin_kurang=False):
        self.log, self.tidak_ada, self.kosong, self.username, self.izin_kurang = [], set(tidak_ada), set(kosong), username, izin_kurang
        self.nilai = nilai or {}
        self.http = httpx.Client(transport=httpx.MockTransport(self.handler))

    def handler(self, req):
        jalur = req.url.path.split("/", 2)[2]
        param = dict(req.url.params)
        self.log.append((req.method, jalur, param))
        if req.method != "GET":
            return httpx.Response(500, json={"error": {"message": "Sadewa tidak boleh menulis"}})
        if jalur == UID:
            return httpx.Response(200, json={"username": self.username, "id": UID})
        if jalur == MEDIA:
            return httpx.Response(200, json={"like_count": 3, "comments_count": 1, "media_type": "VIDEO", "media_product_type": "REELS",
                                             "timestamp": "2026-12-02T02:45:00+0000", "permalink": "https://www.instagram.com/reel/abc/"})
        if jalur == f"{MEDIA}/insights":
            m = param["metric"]
            if self.izin_kurang:
                return httpx.Response(400, json={"error": {"message": "(#10) Application does not have permission for this action", "code": 10}})
            if m in self.tidak_ada:
                return httpx.Response(400, json={"error": {"message": f"(#100) metric {m} is not supported for this media", "code": 100}})
            if m in self.kosong:
                return httpx.Response(200, json={"data": []})
            return httpx.Response(200, json={"data": [{"name": m, "period": "lifetime", "values": [{"value": self.nilai.get(m, 7)}]}]})
        return httpx.Response(404, json={"error": {"message": f"tidak dikenal: {jalur}"}})

    def metrik_diminta(self):
        return [p["metric"] for _, j, p in self.log if j.endswith("/insights")]


def tayang(tmp_path, format=Format.reels_broll, n_gambar=0):
    b = siapkan(tmp_path, format, n_gambar)
    b.set_status("T49-01", Status.tayang, note="uji", ig_media_id=MEDIA)
    return b


def baca(tmp_path, meta, jam=10, **kw):
    t = Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log").get("T49-01")
    return sadewa.baca(t, tmp_path, env=ENV, http=meta.http, kini=sesudah(jam), **kw)


def papan(tmp_path):
    return Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log").get("T49-01")


# ------------------------------------------------------------ metrik per jenis konten
@pytest.mark.parametrize("format,n,ada,tak_ada", [
    (Format.reels_broll, 0, {"reach", "views", "likes", "saved", "shares", "ig_reels_avg_watch_time"}, {"replies", "profile_visits"}),
    (Format.story, 0, {"reach", "views", "replies", "shares"}, {"likes", "saved", "ig_reels_avg_watch_time"}),
    (Format.poster, 1, {"reach", "views", "likes", "saved", "profile_visits"}, {"replies", "ig_reels_avg_watch_time"}),
    (Format.carousel, 3, {"reach", "views", "likes", "saved"}, {"replies", "ig_reels_avg_watch_time"}),
])
def test_metrik_yang_diminta_menurut_jenis_konten(tmp_path, format, n, ada, tak_ada):
    tayang(tmp_path, format, n)
    meta = Meta()
    baca(tmp_path, meta)
    diminta = set(meta.metrik_diminta())
    assert ada <= diminta and not (tak_ada & diminta) and "impressions" not in diminta     # impressions sudah dihentikan Meta


def test_tiap_metrik_diminta_sendiri_agar_satu_yang_tak_didukung_tidak_menggagalkan_semua(tmp_path):
    tayang(tmp_path)
    meta = Meta(tidak_ada={"saved"}, kosong={"shares"}, nilai={"reach": 120, "views": 300, "likes": 9})
    s = baca(tmp_path, meta)
    assert s["metrik"]["reach"] == 120 and s["metrik"]["views"] == 300 and "saved" not in s["metrik"] and "shares" not in s["metrik"]
    assert "not supported" in s["tidak_tersedia"]["saved"] and "belum ada data" in s["tidak_tersedia"]["shares"].lower()
    assert all(len(p["metric"].split(",")) == 1 for _, j, p in meta.log if j.endswith("/insights"))


def test_data_dasar_media_ikut_dicatat(tmp_path):
    tayang(tmp_path)
    s = baca(tmp_path, Meta())
    assert (s["like_count"], s["comments_count"], s["jenis"]) == (3, 1, "reels") and s["permalink"].endswith("/abc/")
    assert s["umur_jam"] == 10.0 and s["diambil"]


def test_izin_kurang_dijelaskan_bukan_nol(tmp_path):
    tayang(tmp_path)
    with pytest.raises(sadewa.SadewaGagal) as e:
        baca(tmp_path, Meta(izin_kurang=True))
    assert "instagram_manage_insights" in str(e.value) and "permission" in str(e.value) and TOKEN not in str(e.value)
    assert not (tmp_path / "data" / "tasks" / "T49-01" / "insights.json").exists()          # tidak menyimpan hasil kosong


# ------------------------------------------------------------ hanya membaca, hanya akun tes
def test_hanya_permintaan_baca_dan_akun_di_luar_daftar_ditolak(tmp_path):
    tayang(tmp_path)
    meta = Meta()
    baca(tmp_path, meta)
    assert {m for m, _, _ in meta.log} == {"GET"}
    sepi = Meta(username="gangsakedap")
    with pytest.raises(gatotkaca.UnggahGagal, match="bukan akun terdaftar"):
        baca(tmp_path, sepi)
    assert not [j for _, j, _ in sepi.log if "insights" in j]


@pytest.mark.parametrize("status", [Status.terjadwal, Status.siap_disetujui])
def test_hanya_konten_yang_sudah_tayang(tmp_path, status):
    siapkan(tmp_path, status=status)
    with pytest.raises(sadewa.SadewaGagal, match="Tayang"):
        baca(tmp_path, Meta())


def test_tanpa_id_media_ditolak(tmp_path):
    b = siapkan(tmp_path)
    b.set_status("T49-01", Status.tayang)                                     # tayang tanpa ig_media_id (mis. diubah manual)
    with pytest.raises(sadewa.SadewaGagal, match="ig_media_id"):
        baca(tmp_path, Meta())


# ------------------------------------------------------------ penyimpanan
def test_cuplikan_ditambah_bukan_ditimpa_dan_token_tidak_tersimpan(tmp_path):
    tayang(tmp_path)
    baca(tmp_path, Meta(), jam=5)
    baca(tmp_path, Meta(nilai={"reach": 50}), jam=9)
    isi = json.loads((tmp_path / "data" / "tasks" / "T49-01" / "insights.json").read_text("utf-8"))
    assert [s["umur_jam"] for s in isi["cuplikan"]] == [5.0, 9.0] and isi["cuplikan"][1]["metrik"]["reach"] == 50
    for p in tmp_path.rglob("*"):
        if p.is_file() and p.suffix in {".json", ".csv", ".log", ".jsonl", ".md"}:
            assert TOKEN not in p.read_text(encoding="utf-8", errors="ignore"), p


def test_kolom_papan_hanya_diisi_sesudah_umurnya_cukup(tmp_path):
    tayang(tmp_path)
    baca(tmp_path, Meta(), jam=10)
    t = papan(tmp_path)
    assert (t.insights_h1, t.insights_h7, t.status) == ("", "", Status.tayang)          # terlalu muda: hanya cuplikan

    baca(tmp_path, Meta(nilai={"reach": 11}), jam=25)
    t = papan(tmp_path)
    h1 = json.loads(t.insights_h1)
    assert h1["metrik"]["reach"] == 11 and h1["umur_jam"] == 25.0 and t.insights_h7 == "" and t.status == Status.tayang

    baca(tmp_path, Meta(nilai={"reach": 99}), jam=30)
    assert json.loads(papan(tmp_path).insights_h1)["metrik"]["reach"] == 11            # H+1 tidak ditimpa

    baca(tmp_path, Meta(nilai={"reach": 500}), jam=24 * 8)
    t = papan(tmp_path)
    assert json.loads(t.insights_h7)["metrik"]["reach"] == 500 and t.status == Status.dievaluasi


def test_membaca_insights_dicatat_sebagai_kejadian_instagram_ke_sadewa(tmp_path):
    tayang(tmp_path)
    baca(tmp_path, Meta())
    e = events.read_events(tmp_path / "data" / "logs" / "events.jsonl")[-1]
    assert (e["dari"], e["ke"], e["id_tugas"]) == ("Instagram", "Analis", "T49-01") and "insights" in e["aksi"]


# ------------------------------------------------------------ ringkasan untuk Riset dan Perencana
def test_ringkasan_jujur_soal_sampel_kecil(tmp_path):
    tayang(tmp_path)
    baca(tmp_path, Meta(nilai={"reach": 120, "views": 300}), jam=10)
    sadewa.tulis_ringkasan(tmp_path, kini=sesudah(10))
    md = (tmp_path / "data" / "insights" / "ringkasan.md").read_text("utf-8")
    assert "petunjuk, bukan kesimpulan" in md and "jangan" in md.lower() and "T49-01" in md and "120" in md and "300" in md
    assert "belum cukup sampel" in md.lower()                                           # n=1: tanpa rata-rata
    assert "kurang dari 48 jam" in md and "belum tentu nol" in md                       # nol pada konten muda bukan hasil sungguhan


def test_rata_rata_hanya_dari_lima_konten_atau_lebih(tmp_path):
    for i in range(1, 6):
        p = tmp_path / "data" / "tasks" / f"T49-0{i}"
        p.mkdir(parents=True)
        (p / "insights.json").write_text(json.dumps({"cuplikan": [{"diambil": "2026-12-02T12:00:00", "umur_jam": 30.0, "jenis": "reels", "pilar": "skit",
            "metrik": {"reach": 100 * i, "views": 200 * i}, "like_count": i, "comments_count": 0}]}), "utf-8")
    sadewa.tulis_ringkasan(tmp_path, kini=sesudah(30))
    md = (tmp_path / "data" / "insights" / "ringkasan.md").read_text("utf-8")
    assert "rata-rata" in md.lower() and "300" in md                                    # (100+...+500)/5 = 300 jangkauan


# ------------------------------------------------------------ perintah
def test_perintah_insights_dry_run_tidak_menyentuh_jaringan(tmp_path, monkeypatch):
    tayang(tmp_path)
    monkeypatch.setattr(sadewa, "ROOT", tmp_path)
    monkeypatch.setattr(gatotkaca, "ROOT", tmp_path)
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    r = CliRunner().invoke(app, ["insights", "--dry-run"])
    assert r.exit_code == 0, r.output
    assert "T49-01" in r.output and "dry-run" in r.output.lower() and TOKEN not in r.output
    assert not (tmp_path / "data" / "tasks" / "T49-01" / "insights.json").exists()


def test_otomatis_membaca_berkala_hanya_bila_ada_yang_bisa_dibaca(tmp_path):
    jalan = []
    panggil = lambda env, kini: sadewa.otomatis(tmp_path, env=env, kini=kini, jalankan=lambda *a: jalan.append(a[2:]))
    env = {"YOUTUBE_REFRESH_TOKEN": "r"}
    assert not panggil(env, 1_000_000)                                  # belum ada video dan belum ada yang tayang
    d = tmp_path / "data" / "tasks" / "T01-01"
    d.mkdir(parents=True)
    (d / "youtube.json").write_text('{"video_id": "vid123"}', encoding="utf-8")
    assert not panggil({}, 1_000_000)                                   # belum login
    assert not panggil({**env, "SADEWA_OTOMATIS": "0"}, 1_000_000)
    assert panggil(env, 1_000_000)
    assert not panggil(env, 1_000_000 + 3600)                           # belum 6 jam
    assert panggil(env, 1_000_000 + sadewa.SELANG_JAM * 3600)
    assert jalan == [("insights",), ("insights",)]
