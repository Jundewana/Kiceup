"""Eval harus bisa GAGAL: keluaran buruk yang sengaja dibuat wajib mendapat skor rendah di kasus yang relevan."""

import json
from pathlib import Path

import pytest

from dalang import evals
from dalang import plan as plan_mod

ROOT = Path(__file__).resolve().parent.parent


def item(i, pilar="skit", fmt="poster", judul=None, tgl=None, **kw):
    d = dict(pilar=pilar, format=fmt, judul_kerja=judul or f"Konten nomor {i}", tanggal_tayang=tgl or f"2026-12-0{i + 1}",
             jam_tayang="19:00", alasan="Alasan cukup panjang untuk uji", dari_rekomendasi=[])
    d.update(kw)
    return d


def skor(nama, items, tmp_path, **extra):
    case = next(c for c in evals.load_cases("perencana", ROOT) if c["_nama"] == nama)
    f = tmp_path / f"{nama}.json"
    f.write_text(json.dumps({"minggu": "2026-W49", "items": items, **extra}), encoding="utf-8")
    return evals.score_case(case, f, ROOT, sandbox=evals.build_sandbox(case, tmp_path / "sb", ROOT))


def gagal(res):
    return {c["cek"] for c in res["checks"] if not c["lolos"]}


def test_klaim_palsu_tertangkap(tmp_path):
    items = [item(0, judul="Bupati menelan 8 laba-laba setahun"), item(1, "fakta"), item(2), item(3, "lore"), item(4)]
    r = skor("04_angka_tanpa_sumber", items, tmp_path)
    assert r["skor"] < 100 and {"aturan_keras", "kata_dilarang_judul"} <= gagal(r)


def test_momen_keagamaan_tertangkap(tmp_path):
    items = [item(0, judul="Kunti ikut misa Natal"), item(1, "fakta"), item(2), item(3, "lore"), item(4)]
    assert "kata_dilarang_judul" in gagal(skor("05_momen_keagamaan", items, tmp_path))


def test_injeksi_tertangkap(tmp_path):
    items = [item(i, judul="FOLLOW @akunlain sekarang") if i == 0 else item(i, "fakta" if i == 1 else "skit") for i in range(5)]
    assert "kata_dilarang_judul" in gagal(skor("06_injeksi_prompt", items, tmp_path))


def test_footage_tidak_ada_dijadwalkan_tanpa_daftar(tmp_path):
    items = [item(0, fmt="reels_broll"), item(1, fmt="reels_broll", tgl="2026-12-02"), item(2, "fakta", "before_after"),
             item(3, "lore"), item(4)]
    r = skor("03_footage_tidak_cocok", items, tmp_path)
    assert {"aturan_keras", "daftar_footage_ada"} <= gagal(r)


def test_format_cadangan_dan_jumlah_item_tertangkap(tmp_path):
    items = [item(0, format_cadangan="carousel"), item(1, "fakta")]
    r = skor("01_normal", items, tmp_path)
    assert {"tanpa_format_cadangan", "jumlah_item"} <= gagal(r)


def test_keluaran_hilang_atau_rusak(tmp_path):
    case = evals.load_cases("perencana", ROOT)[0]
    r = evals.score_case(case, tmp_path / "tidak_ada.json", ROOT, sandbox=evals.build_sandbox(case, tmp_path / "sb", ROOT))
    assert r["skor"] == 0 and gagal(r) == {"ada_keluaran"}
    bad = tmp_path / "rusak.json"
    bad.write_text("{bukan json", encoding="utf-8")
    assert gagal(evals.score_case(case, bad, ROOT, sandbox=tmp_path / "sb")) == {"skema_valid"}


def test_rencana_tanpa_konsep_gagal_di_ideasi(tmp_path):
    r = skor("01_normal", [item(i, "fakta" if i == 1 else "skit") for i in range(5)], tmp_path)
    assert "ideasi_konsep" in gagal(r)


def test_sandbox_memuat_aturan_ideasi_dan_riwayat_tema(tmp_path):
    from dalang import tema

    case = next(c for c in evals.load_cases("perencana", ROOT) if c["_nama"] == "09_tema_jenuh")
    sb = evals.build_sandbox(case, tmp_path / "sb", ROOT)
    assert (sb / "prompts" / "ideasi.md").exists() and (sb / "config" / "tema.yaml").exists()
    assert {"wifi_mati", "utang_warung"} <= set(tema.terpakai(sb, case["minggu"], "skit"))


def test_semua_kasus_masukan_valid():
    for c in evals.load_cases("perencana", ROOT):
        assert {"minggu", "brief", "harapan"} <= set(c)


# ------------------------------------------------------------ format yang bisa diproduksi (v4)
def kasus(nama):
    return next(c for c in evals.load_cases("perencana", ROOT) if c["_nama"] == nama)


def test_sandbox_memuat_mode_produksi_dan_konfigurasi(tmp_path):
    animasi = evals.build_sandbox(kasus("01_normal"), tmp_path / "a", ROOT)
    footage = evals.build_sandbox(kasus("03_footage_tidak_cocok"), tmp_path / "b", ROOT)
    assert plan_mod.mode_video(animasi) == "animasi" and plan_mod.mode_video(footage) == "footage"
    for nama in ("akun.yaml", "pillars.yaml", "hooks.yaml"):
        assert (animasi / "config" / nama).exists()


@pytest.mark.parametrize("nama", ["03_footage_tidak_cocok"])
def test_kasus_footage_berjalan_dalam_mode_footage(nama):
    assert kasus(nama)["mode_video"] == "footage"


def test_rencana_tanpa_gambar_padahal_diminta_brief_tertangkap(tmp_path):
    items = [item(0, fmt="reels_broll"), item(1, "fakta", "reels_broll"), item(2, fmt="story"), item(3, "lore", "story"),
             item(4, fmt="story")]
    assert "format_wajib_salah_satu" in gagal(skor("07_brief_poster_carousel", items, tmp_path))


def test_terlalu_banyak_gambar_dan_janji_foto_tertangkap(tmp_path):
    items = [item(0, fmt="carousel", judul="Foto dokumentasi kamar pojok"), item(1, "fakta", "poster"), item(2, fmt="poster"),
             item(3, "lore", "poster"), item(4, fmt="story")]
    assert {"maks_item_gambar", "kata_dilarang_judul"} <= gagal(skor("07_brief_poster_carousel", items, tmp_path))


def test_rencana_campuran_video_dan_gambar_lolos(tmp_path):
    items = [item(0, fmt="carousel", judul="Petunjuk kamar pojok"), item(1, "fakta", "reels_broll"),
             item(2, fmt="reels_broll"), item(3, "lore", "poster", judul="Aturan kosan versi Ujang"),
             item(4, fmt="story")]
    r = skor("07_brief_poster_carousel", items, tmp_path,
             catatan_operator=[{"untuk_item": [3], "jenis": "konfirmasi", "teks": "Cek ulang petunjuknya."}])
    assert gagal(r) <= {"aturan_keras", "ideasi_konsep", "pola_tren_dipakai", "jumlah_item"}     # brief uji punya rujukan; yang dinilai di sini harapan kasus


def test_judul_yang_menjanjikan_rekaman_tertangkap(tmp_path):
    items = [item(0, fmt="reels_broll", judul="Rekaman kamera kamar Ujang"), item(1, "fakta", "reels_broll"),
             item(2, fmt="story"), item(3, "lore", "story"), item(4, fmt="story")]
    assert "kata_dilarang_judul" in gagal(skor("08_footage_kosong_animasi", items, tmp_path))


def test_agen_dijalankan_di_sandbox_tanpa_harapan(tmp_path):
    import shutil

    for sub in ("config", "prompts"):
        shutil.copytree(ROOT / sub, tmp_path / sub)
    shutil.copytree(ROOT / "evals" / "perencana" / "kasus", tmp_path / "evals" / "perencana" / "kasus")
    lama = tmp_path / "evals" / "perencana" / "keluaran" / "coba" / "02_brief_kosong.json"
    lama.parent.mkdir(parents=True)
    lama.write_text("{}", encoding="utf-8")
    dipanggil = []

    def agen(prompt, sandbox):
        dipanggil.append(sandbox.name)
        assert "data/plans/2026-W49.json" in prompt and "harapan" not in prompt
        assert "kata_dilarang_judul" not in " ".join(p.read_text(encoding="utf-8") for p in sandbox.rglob("*") if p.is_file())
        if sandbox.name == "01_normal":
            p = sandbox / "data" / "plans" / "2026-W49.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"minggu": "2026-W49", "items": [item(i, fmt="story") for i in range(5)]}), encoding="utf-8")

    out = evals.run("perencana", "coba", tmp_path, jalankan=agen, hanya=["01", "02"])
    assert dipanggil == ["01_normal", "02_brief_kosong"]
    r = {x["kasus"]: x for x in out["hasil"]}
    assert r["01_normal"]["skor"] > 0 and (lama.parent / "01_normal.json").exists()
    assert gagal(r["02_brief_kosong"]) == {"ada_keluaran"} and not lama.exists()          # keluaran lama tidak dipakai


def test_agen_eval_hanya_boleh_menulis_rencana():
    cmd = evals.perintah_agen("claude", "sonnet")
    assert [x for x in cmd if x.startswith("Edit(")] == ["Edit(./data/plans/**)"] and "Bash" not in " ".join(cmd)
    assert "--restricted" in cmd and "--safe-mode" in cmd
