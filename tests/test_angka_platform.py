"""Angka Facebook dan TikTok (lewat Buffer), dan penyatuannya dengan Instagram dan YouTube. Tanpa jaringan sungguhan."""

import json
from datetime import datetime

import httpx
import pytest

from dalang import angka, buffer, facebook, sadewa

KINI = datetime(2026, 12, 29, 20, 0).timestamp()
ENV = {"BUFFER_API_KEY": "kunci-rahasia", "AccessToken_FP_FB": "token-rahasia"}


def tulis(root, tid, nama, isi):
    p = root / "data" / "tasks" / tid / f"{nama}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(isi), encoding="utf-8")


def terbit(root, tid="T53-01", post="buf-post-1", dikirim="2026-12-29T11:00:00", **x):
    tulis(root, tid, "tiktok", {"status": "sent", "post_id": post, "lewat_buffer": True, "dikirim": dikirim, "url": "https://tiktok.com/x", **x})


class Buffer:
    def __init__(self, hilang=()):
        self.hilang, self.minta = hilang, []

    def __call__(self, r):
        assert r.url.host == "api.buffer.com"
        q = json.loads(r.content)["query"]
        assert q.startswith("query{") and "mutation" not in q
        self.minta.append(q)
        for bagian in q.split("} p"):
            for h in self.hilang:
                if h in bagian:
                    alias = "p" + bagian.replace("query{p", "").split(":")[0]
                    return httpx.Response(200, json={"errors": [{"message": "Post not found", "path": [alias], "extensions": {"code": "NOT_FOUND"}}], "data": None})
        n = q.count("post(input")
        isi = {"metricsUpdatedAt": "2026-12-29T10:00:00Z", "metrics": [{"type": "views", "value": 250.0}, {"type": "reactions", "value": 9}, {"type": "averageTimeWatched", "value": 12.5},
                                                                        {"type": "engagementRate", "value": 3.1}]}
        return httpx.Response(200, json={"data": {f"p{i}": isi for i in range(n)}})

    def http(self):
        return httpx.Client(transport=httpx.MockTransport(self))


def test_tiktok_dibaca_sekali_minta_dan_dijeda_menurut_umur(tmp_path):
    terbit(tmp_path), terbit(tmp_path, "T53-06", "buf-post-2")
    b = Buffer()
    baca = lambda kini, **x: angka.baca(tmp_path, env=ENV, http=b.http(), kini=kini, durasi=lambda *_: 25.0, **x)
    hasil = baca(KINI)
    assert [(h["id"], h["platform"], h["tayangan"], h["suka"], h["persen_ditonton"]) for h in hasil] == [("T53-01", "TikTok", 250, 9, 50), ("T53-06", "TikTok", 250, 9, 50)]
    assert len(b.minta) == 1                                             # dua posting, satu permintaan dari kuota
    assert baca(KINI + 2 * 3600) == [] and len(b.minta) == 1             # posting baru: belum 3 jam
    assert len(baca(KINI + 3 * 3600)) == 2 and len(b.minta) == 2
    assert len(baca(KINI + 4 * 86400)) == 2                              # sudah lewat 3 hari
    assert baca(KINI + 4 * 86400 + 6 * 3600) == []                       # posting lama: sekali sehari
    assert len(baca(KINI + 4 * 86400 + 6 * 3600, hanya="T53-01")) == 1   # diminta sendiri: tetap dibaca
    assert len(baca(KINI + 40 * 86400)) == 0                             # sudah lewat 30 hari


def test_posting_yang_dihapus_di_buffer_tidak_menggagalkan_yang_lain(tmp_path):
    terbit(tmp_path), terbit(tmp_path, "T53-06", "buf-hilang")
    b = Buffer(hilang=["buf-hilang"])
    hasil = {h["id"]: h for h in angka.baca(tmp_path, env=ENV, http=b.http(), kini=KINI, durasi=lambda *_: None)}
    assert hasil["T53-01"]["tayangan"] == 250 and "galat" in hasil["T53-06"] and len(b.minta) == 2


def test_belum_terbit_atau_lewat_jalur_lain_tidak_dibaca(tmp_path):
    terbit(tmp_path, status="sending")
    terbit(tmp_path, "T53-02", lewat_buffer=False)
    assert angka.kiriman_terbit(tmp_path, kini=KINI) == []


@pytest.fixture
def halaman(monkeypatch):
    monkeypatch.setattr(facebook, "halaman", lambda env, http: [])
    monkeypatch.setattr(facebook, "pilih", lambda daftar, root: {"access_token": "token-rahasia"})


def meta(insights=200):
    def jawab(r):
        assert r.method == "GET" and "token-rahasia" not in str(r.url)
        if r.url.path.endswith("/video_insights"):
            return httpx.Response(insights, json={"error": {"message": "x", "code": 10}} if insights != 200 else {"data": [
                {"name": "post_video_avg_time_watched", "values": [{"value": 15600}]}, {"name": "post_video_followers", "values": [{"value": 3}]},
                {"name": "post_video_social_actions", "values": [{"value": {"SHARE": 2}}]}]})
        assert r.url.path.endswith("/1848")
        return httpx.Response(200, json={"views": 40, "length": 31.2, "likes": {"summary": {"total_count": 5}}, "comments": {"summary": {"total_count": 1}}})
    return httpx.Client(transport=httpx.MockTransport(jawab))


@pytest.mark.parametrize("insights, lebih", [(200, {"dibagikan": 2, "pengikut": 3, "persen_ditonton": 50}), (400, {"dibagikan": None, "persen_ditonton": None})])
def test_facebook_video(tmp_path, halaman, insights, lebih):
    tulis(tmp_path, "T53-01", "facebook", {"status": "sent", "post_id": "9", "dikirim": "2026-12-29T11:00:00", "url": "https://www.facebook.com/reel/1848/"})
    angka.baca(tmp_path, env=ENV, http=meta(insights), kini=KINI)
    g = angka.gabungan(tmp_path, "T53-01")["Facebook"]
    assert (g["tayangan"], g["suka"], g["komentar"]) == (40, 5, 1) and {k: g[k] for k in lebih} == lebih


def test_facebook_gambar_disebut_tidak_bisa_dibaca(tmp_path, halaman):
    tulis(tmp_path, "T53-01", "facebook", {"status": "sent", "post_id": "9", "dikirim": "2026-12-29T11:00:00", "url": "https://www.facebook.com/111_9"})
    [h] = angka.baca(tmp_path, env=ENV, http=meta(), kini=KINI)
    assert "pages_read_user_content" in h["galat"] and angka.gabungan(tmp_path, "T53-01") == {}


def test_ringkasan_menyatukan_empat_platform(tmp_path):
    tulis(tmp_path, "T53-01", "insights", {"cuplikan": [{"diambil": "2026-12-29T18:00:00", "umur_jam": 7, "pilar": "selingan", "metrik": {"views": 10, "reach": 8, "likes": 1}, "persen_ditonton": 60}]})
    tulis(tmp_path, "T53-01", "youtube", {"video_id": "v", "cuplikan": [{"diambil": "2026-12-29T18:00:00", "views": 100, "likes": 0}]})
    tulis(tmp_path, "T53-01", "angka", {"Facebook": [{"tayangan": 4, "diambil": "x"}], "TikTok": [{"tayangan": 1}, {"tayangan": 20, "diambil": "x"}]})
    g = angka.gabungan(tmp_path, "T53-01")
    assert list(g) == ["Instagram", "TikTok", "YouTube", "Facebook"] and g["TikTok"]["tayangan"] == 20 and g["YouTube"]["jangkauan"] is None
    md = sadewa.tulis_ringkasan(tmp_path, kini=KINI).read_text(encoding="utf-8")
    assert "134 tayangan (Instagram 10, TikTok 20, YouTube 100, Facebook 4)" in md
    assert "| Instagram | 10 | 8 | 1 | - | - | - | - | 60 |" in md and "petunjuk, bukan kesimpulan" in md


def test_kunci_buffer_tidak_bocor(tmp_path):
    http = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(401, json={"errors": [{"message": "bad kunci-rahasia"}]})))
    with pytest.raises(buffer.BufferGagal) as e:
        buffer.metrik(["abcdef"], env=ENV, http=http)
    assert "kunci-rahasia" not in str(e.value)
