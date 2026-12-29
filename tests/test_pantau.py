"""Data tren nyata (dalang/pantau.py) dan aturan kebaruan brief."""

import json
from datetime import date, timedelta

import httpx
import pytest
import yaml

from dalang import brief, pantau

HARI = date(2027, 1, 14)
RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:ht="https://trends.google.com/trending/rss" version="2.0"><channel>
<item><title>hujan bandung</title><pubDate>Wed, 13 Jan 2027 00:00:00 -0800</pubDate><ht:approx_traffic>200+</ht:approx_traffic>
<ht:news_item><ht:news_item_title>Bandung diguyur hujan</ht:news_item_title><ht:news_item_url>https://berita.id/a</ht:news_item_url></ht:news_item></item>
<item><title>idx</title><pubDate>Wed, 13 Jan 2027 00:00:00 -0800</pubDate></item>
<item><title>stol bandara</title><pubDate>Wed, 13 Jan 2027 00:00:00 -0800</pubDate></item>
</channel></rss>"""
IG = "https://www.instagram.com/reel/uji/"      # pola dari postingan nyata: tidak butuh kartu tren
ENV = {"IG_TARGET": "test", "IG_TEST_USER_ID": "1", "IG_TEST_ACCESS_TOKEN": "rahasia"}


def media(n, suka, hari_lalu, caption="Suasana pagi #bandung", jenis="REELS"):
    return {"permalink": f"https://www.instagram.com/reel/p{n}/", "timestamp": f"{HARI - timedelta(days=hari_lalu)}T08:00:00+0000",
            "like_count": suka, "comments_count": 0, "media_type": "VIDEO", "media_product_type": jenis, "caption": caption}


def klien(akun_gagal=("tidakada",)):
    def tangani(req: httpx.Request) -> httpx.Response:
        if "trends.google.com" in req.url.host:
            return httpx.Response(200, content=RSS)
        bidang = req.url.params["fields"]
        nama = bidang.split("username(")[1].split(")")[0]
        if nama in akun_gagal:
            return httpx.Response(400, json={"error": {"message": "Invalid user id", "code": 110}})
        daftar = [media(i, 100, 5 + i) for i in range(6)] + [media(9, 900, 3, "Kok belum ke Bandung? #bandung @orang 081234567890")]
        return httpx.Response(200, json={"business_discovery": {"followers_count": 10, "media": {"data": daftar}}})
    return httpx.Client(transport=httpx.MockTransport(tangani))


def siapkan_akun(root, isi):
    (root / "data" / "pantau").mkdir(parents=True, exist_ok=True)
    (root / "data" / "pantau" / "akun.yaml").write_text(yaml.safe_dump(isi), encoding="utf-8")


def test_daftar_akun_lewati_isi_dan_duplikat(tmp_path):
    siapkan_akun(tmp_path, {"skit": [{"akun": "a.b"}, {"akun": "@A.B"}, {"akun": "[ISI]"}, {"akun": "https://instagram.com/c_d/"}]})
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "competitors.yaml").write_text("fakta:\n  - {akun: efg}\npengamatan_manual: []\n", encoding="utf-8")
    assert [(a["akun"], a["peran"]) for a in pantau.daftar_akun(tmp_path)] == [("a.b", "acuan"), ("c_d", "acuan"), ("efg", "pesaing")]


def test_hook_tanpa_identitas():
    assert pantau.hook_dari_caption("#tag\nHalo @budi, hubungi 0812-3456-7890 ya") == "Halo @…, hubungi [nomor] ya"


def test_jalankan_menonjol_dan_akun_gagal_tidak_menghentikan(tmp_path):
    siapkan_akun(tmp_path, {"skit": [{"akun": "satu", "peran": "pesaing"}, {"akun": "tidakada"}]})
    d = pantau.jalankan("2027-W03", tmp_path, env=ENV, http=klien(), hari=HARI)
    assert d["sumber"]["instagram"].startswith("ok: 1/2") and "@tidakada" in d["sumber"]["instagram"]
    (top,) = d["instagram"]["menonjol"]
    assert top["akun"] == "satu" and top["rasio"] == 9.0 and "081234567890" not in top["hook"]
    assert d["sumber"]["youtube"].startswith("dilewati")
    gtr = {x["kata"]: x["relevan"] for x in d["google_trends"]}
    assert gtr == {"hujan bandung": True, "idx": False, "stol bandara": False}          # "tol" tidak cocok di tengah kata
    teks = pantau.berkas("2027-W03", tmp_path, "md").read_text(encoding="utf-8")
    assert "rahasia" not in teks and "https://www.instagram.com/reel/p9/" in teks
    indeks = pantau.indeks_tanggal(tmp_path)
    assert indeks["instagram.com/reel/p9"] == HARI - timedelta(days=3) and indeks["berita.id/a"] == date(2027, 1, 13)


def test_tanpa_token_tetap_menulis(tmp_path):
    siapkan_akun(tmp_path, {"skit": [{"akun": "satu"}]})
    d = pantau.jalankan("2027-W03", tmp_path, env={}, http=klien(), hari=HARI)
    assert d["sumber"]["instagram"].startswith("dilewati") and d["sumber"]["google_trends"] == "ok"


# ---------------------------------------------------------------- kebaruan brief
def cek(tmp_path, tren, momen=None, minggu="2027-W03"):
    data = {"minggu": minggu, "tanggal_riset": str(HARI), "tren_format": tren, "momen_musiman": momen or [],
            "rekomendasi": [{"ide": "Ide uji", "pilar": "skit", "format": "reels_broll", "hook_contoh": "Halo?", "alasan": "alasan uji",
                             "rujukan": ["tren_format.0"]}]}
    p = tmp_path / "data" / "briefs" / f"{minggu}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("---\n" + yaml.safe_dump(data, allow_unicode=True) + "---\n", encoding="utf-8")
    return brief.parse(p, tmp_path)


def tren(teks="Reels suasana hujan sedang menonjol", url="https://berita.id/x", **kw):
    return {"teks": teks, "sumber": [url], **kw}


@pytest.mark.parametrize("butir,pesan", [
    (tren(), "tanpa tanggal"),
    (tren(tanggal_sumber="2026-10-01"), "basi"),
    (tren("2-3 detik pertama Reels menentukan", tanggal_sumber="2027-01-10"), "tips umum"),
])
def test_tren_tanpa_tanggal_basi_atau_tips_ditolak(tmp_path, butir, pesan):
    with pytest.raises(brief.BriefError, match=pesan):
        cek(tmp_path, [butir])


def test_tanggal_dari_data_pantau_dan_tidak_cocok(tmp_path):
    (tmp_path / "data" / "pantau").mkdir(parents=True)
    (tmp_path / "data" / "pantau" / "2027-W03.json").write_text(
        json.dumps({"posting": [{"permalink": "https://www.instagram.com/reel/abc/", "tanggal": "2027-01-10"}]}), encoding="utf-8")
    url = "https://instagram.com/reel/abc"
    cek(tmp_path, [tren(url=url)])
    with pytest.raises(brief.BriefError, match="tidak cocok dengan data"):
        cek(tmp_path, [tren(url=url, tanggal_sumber="2027-01-01")])


def test_sumber_lama_bukan_temuan_baru(tmp_path):
    cek(tmp_path, [tren(url=IG, tanggal_sumber="2027-01-10")], minggu="2027-W02")
    with pytest.raises(brief.BriefError, match="sudah dipakai di brief 2027-W02"):
        cek(tmp_path, [tren(url=IG, tanggal_sumber="2027-01-10")])
    cek(tmp_path, [tren(url=IG, tanggal_sumber="2027-01-10", status="masih_berlaku")])


def test_momen_lewat_butuh_preseden(tmp_path):
    t = [tren(url=IG, tanggal_sumber="2027-01-10")]
    momen = {"teks": "Nataru lalu ramai", "tanggal": "2026-12-24/2027-01-04", "sumber": ["https://berita.id/n"]}
    with pytest.raises(brief.BriefError, match="sudah lewat"):
        cek(tmp_path, t, [momen])
    cek(tmp_path, t, [{**momen, "preseden": True}])
