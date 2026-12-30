"""Contoh bertayangan besar (dalang/contoh.py), pembaca TikTok (dalang/jaring.py), dan pengukur bunyinya."""
import json
from datetime import date

import httpx
import numpy as np
import pytest

from dalang import bunyi_contoh, contoh, jaring, pantau, tren, tren_harian

HARI = date(2026, 12, 30)


def v(judul, tayangan, pelanggan=1000, **k):
    return {"judul": judul, "kanal": judul[:12], "platform": "YouTube", "tayangan": tayangan, "suka": 1, "pelanggan": pelanggan, "durasi": 60,
            "tanggal": "2026-12-20", "url": f"https://www.youtube.com/shorts/{abs(hash(judul))}", **k}


def test_saring_membuang_tontonan_balita_dan_yang_ramai_karena_kanalnya():
    hasil = contoh.saring([v("Lagu Anak Indonesia", 9_000_000), v("Bus besar", 5_000_000, anak=True), v("Di kota ini tiap bohong mati lampu", 30_000, 100),
                           v("Kanal besar biasa saja", 30_000, 900_000), v("Terlalu panjang", 900_000, durasi=900), v("Sudah lama", 900_000, tanggal="2026-10-01"),
                           v("Ibu kos dan rendang", 200_000)], HARI)
    assert [x["judul"] for x in hasil] == ["Ibu kos dan rendang", "Di kota ini tiap bohong mati lampu"]
    assert hasil[1]["lipat"] == 300 and hasil[1]["tema"] == ["dunia dengan satu aturan aneh"] and hasil[0]["tema"] == ["hidup di kos", "keluarga dan makanan rumah"]


def test_satu_kanal_tidak_menentukan_rata_rata():
    hasil = contoh.saring([v(f"Eps {i}", 1_000_000 + i, kanal="sama") for i in range(8)] + [v("Warung", 100_000)], HARI)
    assert len(hasil) == contoh.MAKS_PER_KANAL + 1
    r = contoh.rangkum(hasil)
    assert r["video"] == 4 and r["tema"][-1]["nama"] == "lainnya"             # yang tak bertema selalu paling bawah


def test_bedah_hanya_satu_dan_tidak_mengulang(tmp_path):
    diminta = []

    def siapkan(url, root):
        diminta.append(url)
        d = tmp_path / "referensi" / f"r{len(diminta)}"
        d.mkdir(parents=True)
        (d / "sumber.json").write_text(json.dumps({"url": url}), encoding="utf-8")
        (d / "video.mp4").write_bytes(b"x")
        return {"lembar": f"referensi/{d.name}/lembar.jpg", "durasi": 60, "shot": 10, "rata_shot": 6, "ucapan": [{"text": "halo", "start": 0, "end": 1}]}
    video = [v("Satu", 900_000), v("Dua", 800_000)]
    ukur = lambda berkas, ucapan: {"hening": 0.2, "kata_per_menit": 1, "diulang": []}  # noqa: E731
    assert [contoh.bedah(video, tmp_path, siapkan=siapkan, ukur=ukur) and diminta[-1] for _ in range(2)] == [x["url"] for x in video]
    assert contoh.bedah(video, tmp_path, siapkan=siapkan, ukur=ukur) is None


def test_galat_youtube_tidak_membocorkan_kunci():
    http = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(403, text=f"ditolak {r.url}")))
    with pytest.raises(contoh.ContohGagal) as e:
        contoh.cari("KUNCI-RAHASIA", http, HARI)
    assert "RAHASIA" not in str(e.value)


def test_tiktok_iklan_dibuang_dan_dibatasi_menghentikan(tmp_path):
    (tmp_path / "data" / "pantau").mkdir(parents=True)
    (tmp_path / "data" / "pantau" / "akun.yaml").write_text("tiktok: [satu, '@Dua', 'bukan akun!', tiga]\n", encoding="utf-8")
    assert jaring.daftar_tiktok(tmp_path) == ["satu", "dua", "tiga"]
    dibuka = []

    def baca(url, n):
        dibuka.append(url)
        if url.endswith("dua"):
            raise jaring.Dibatasi("dibatasi")
        return {"entries": [{"id": "1", "timestamp": 1_798_000_000, "view_count": 50_000, "like_count": 5_000, "description": "a"},
                            {"id": "2", "timestamp": 1_798_000_000, "view_count": 50_000, "like_count": 100, "description": "iklan"}]}
    hasil, status = jaring.baca_semua(tmp_path, baca)
    assert [x["url"] for x in hasil] == ["https://www.tiktok.com/@satu/video/1"] and "dibatasi" in status and len(dibuka) == 2


def test_jatah_harian_tiktok(tmp_path):
    for _ in range(jaring.BATAS_HARIAN):
        jaring._pakai_jatah(tmp_path)
    with pytest.raises(jaring.Dibatasi):
        jaring._pakai_jatah(tmp_path)


def test_bunyi_khas_yang_diulang_ketemu():
    sr, y = bunyi_contoh.SR, np.random.default_rng(1).normal(0, 1e-4, bunyi_contoh.SR * 20).astype(np.float32)
    t = np.arange(int(sr * .5)) / sr
    khas = (np.sin(2 * np.pi * (400 + 900 * t) * t) * .5).astype(np.float32)
    for d in (3, 9, 15):
        y[d * sr:d * sr + len(khas)] = khas
    y[6 * sr:6 * sr + len(t)] = np.random.default_rng(2).normal(0, .3, len(t))              # bunyi lain, sekali saja
    u = bunyi_contoh.ukur(y, [])
    assert len(u["diulang"]) == 1 and [round(x) for x in u["diulang"][0]] == [3, 9, 15] and u["hening"] > .8


def test_pelajaran_disimpan_hanya_untuk_video_yang_benar_benar_dibaca(tmp_path):
    url = "https://www.youtube.com/shorts/ada"
    pantau.tulis({"minggu": "2026-W53", "diambil": HARI.isoformat(), "jendela_hari": 30, "sumber": {},
                  "contoh": {"video": contoh.saring([v("Tiap bohong mati lampu", 200_000, url=url)], HARI), "ringkas": {}, "bedah": None}}, tmp_path)
    isi = {"cerita": "Aturan disebut lalu langsung kena ke tokohnya.", "bunyi": "satu bunyi diulang", "pelajaran": "Pakai satu bunyi khas untuk satu aturan."}
    j = tren_harian.Jawaban(contoh=[{"url": url, **isi}, {"url": "https://www.youtube.com/shorts/karangan", **isi}])
    tren_harian.simpan(j, HARI, tmp_path)
    tren_harian.simpan(tren_harian.Jawaban(), HARI, tmp_path)                                 # hari tanpa bedahan tidak menghapus yang lama
    (p,) = tren.harian(tmp_path)["contoh"]
    assert p["url"] == url and p["judul"] == "Tiap bohong mati lampu"
    assert "satu bunyi khas" in contoh.untuk_naskah(tmp_path)
