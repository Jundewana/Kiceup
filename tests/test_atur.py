"""Halaman Atur dan gambar tokoh: usulan Claude (tiruan) diperiksa, disetujui, diurungkan. Tidak ada Claude atau render sungguhan."""

import json
import shutil
import time

import pytest
import yaml

from dalang import atur, gambar_tokoh, revisi
from dalang.board import ROOT


@pytest.fixture
def root(tmp_path):
    (tmp_path / "config").mkdir()
    for n in atur.BERKAS:
        shutil.copy(ROOT / "config" / n, tmp_path / "config" / n)
    kit = "racik/remotion/src/kit/sakedap"
    shutil.copytree(ROOT / kit, tmp_path / kit)
    shutil.copytree(ROOT / "racik/assets/suara_tokoh", tmp_path / "racik/assets/suara_tokoh")
    return tmp_path


def jawab(*ubah, balasan="Saya usulkan ini."):
    return json.dumps({"balasan": balasan, "ubah": [dict(zip(("berkas", "cari", "ganti"), u)) for u in ubah]})


def baca(root, nama):
    return yaml.safe_load((root / "config" / nama).read_text(encoding="utf-8"))


GANTI_KHAS = ("tokoh.yaml", 'kalimat_khas: "Cape, ih."', 'kalimat_khas: "Capek, sumpah."')


def test_berubah_hanya_sesudah_disetujui_dan_bisa_diurungkan(root):
    asli = (root / "config" / "tokoh.yaml").read_bytes()
    d = atur.minta("ganti kalimat khas Euis", root, lambda p: jawab(GANTI_KHAS))
    assert (root / "config" / "tokoh.yaml").read_bytes() == asli
    berkas, = d["usulan"]["berkas"]
    assert [b["jenis"] for b in berkas["beda"] if b["jenis"] in ("tambah", "hapus")] == ["hapus", "tambah"]
    d = atur.putuskan(d["usulan"]["id"], True, root)
    assert "Capek, sumpah." in (root / "config" / "tokoh.yaml").read_text(encoding="utf-8") and d["usulan"] is None and d["bisa_diurungkan"]
    assert atur.urungkan(root)["bisa_diurungkan"] is None and (root / "config" / "tokoh.yaml").read_bytes() == asli


def test_dibuang_atau_basi_tidak_mengubah_apa_pun(root):
    asli = (root / "config" / "tokoh.yaml").read_bytes()
    d = atur.minta("x", root, lambda p: jawab(GANTI_KHAS))
    with pytest.raises(atur.AturGagal, match="tidak berlaku"):
        atur.putuskan("id-lain", True, root)
    assert atur.putuskan(d["usulan"]["id"], False, root)["usulan"] is None
    d = atur.minta("x", root, lambda p: jawab(GANTI_KHAS))
    (root / "config" / "tokoh.yaml").write_bytes(asli + b"# disunting sendiri\n")
    with pytest.raises(atur.AturGagal, match="tidak berlaku"):
        atur.putuskan(d["usulan"]["id"], True, root)


def test_permintaan_lanjutan_menumpuk(root):
    atur.minta("satu", root, lambda p: jawab(GANTI_KHAS))
    d = atur.minta("dua", root, lambda p: jawab(("hooks.yaml", "Kok bisa begini?", "Lho, kok bisa?")))
    assert {b["nama"] for b in d["usulan"]["berkas"]} == {"tokoh.yaml", "hooks.yaml"} and len(d["obrolan"]) == 2
    assert atur.minta("tanya", root, lambda p: jawab(balasan="Bisa."))["usulan"]             # pertanyaan tidak membuang usulan


@pytest.mark.parametrize("ubah,pesan", [
    (("akun.yaml", 'tiktok: ""', 'tiktok: "akunlain"'), "tidak diubah dari sini"),
    (("akun.yaml", "youtube: buffer", "youtube: langsung"), "tidak diubah dari sini"),
    (("akun.yaml", '"Anton/Anton-Regular.ttf"', '"../../.env"'), "tidak diubah dari sini"),
    (("../.env", "A", "B"), "tidak boleh diubah"),
    (("fakta.yaml", "A", "B"), "tidak boleh diubah"),
    (("tokoh.yaml", "tidak pernah ada", "B"), "0 kali"),
    (("tokoh.yaml", "status: nanti", "status: aktif"), "kali"),
    (("tokoh.yaml", 'nama: "Bi Kasbon", tempat: warung, status: nanti', 'nama: "Bi Kasbon", tempat: warung, status: aktif'), "belum punya gambar"),
    (("tokoh.yaml", "{id: kasbon,", "{id: ujang,"), "id tokoh yang sama"),
    (("tokoh.yaml", "maks_bicara_per_video: 3", "maks_bicara_per_video: [3"), "penulisannya rusak"),
    (("pillars.yaml", "porsi_target: 0.4", "porsi_target: 0.9"), "harus 1"),
    (("pillars.yaml", "\nlore:\n", "\nhoror:\n"), "keempat seri"),
    (("hooks.yaml", "Kok bisa begini?", "Kenapa sih semua ini bisa terjadi begini?"), "5 kata"),
    (("suara.yaml", "racik/assets/suara_tokoh/ujang-tenang.flac", ".env"), "rekaman"),
])
def test_usulan_berbahaya_ditolak(root, ubah, pesan):
    asli = {p.name: p.read_bytes() for p in (root / "config").iterdir()}
    with pytest.raises(atur.AturGagal, match=pesan):
        atur.minta("x", root, lambda p: jawab(ubah))
    assert atur.keadaan(root)["usulan"] is None and asli == {p.name: p.read_bytes() for p in (root / "config").iterdir()}


def test_claude_diberi_satu_kesempatan_memperbaiki(root):
    kirim = []
    balas = iter(["maaf, bukan json", jawab(GANTI_KHAS)])
    d = atur.minta("x", root, lambda p: kirim.append(p) or next(balas))
    assert d["usulan"] and "DITOLAK PROGRAM" in kirim[1] and "DITOLAK PROGRAM" not in kirim[0]


# ---------------------------------------------------------------- gambar tokoh
KODE = """import React from 'react';
import {useDetik} from '../data';
import {AksiSakedap, PropsTokoh, Urut} from './rangka';

export const BiKasbon: React.FC<PropsTokoh & {aksi?: Urut<AksiSakedap>}> = ({x}) => <g>{x + useDetik()}</g>;
"""
SUARA = {"suara": "Kore", "semitone": 0, "tempo": 1.1, "bahasa": "id", "arahan": "Bi Kasbon", "edge": {"suara": "id-ID-GadisNeural", "rate": "+0%", "pitch": "+0Hz"}}
BALASAN = f"```tsx\n{KODE}```\n```json\n{json.dumps(SUARA)}\n```"


def gambar(root, tanya=lambda p: BALASAN, render=lambda kode, k, r: "", catatan=""):
    gambar_tokoh.mulai("kasbon", catatan, root, tanya, render)
    batas = time.time() + 10
    while gambar_tokoh.keadaan(root)["tahap"] == "bekerja" and time.time() < batas:
        time.sleep(0.02)
    return gambar_tokoh.keadaan(root)


def test_gambar_dipasang_hanya_sesudah_dipakai(root):
    kit = root / gambar_tokoh.KIT / "sakedap"
    assert gambar(root)["tahap"] == "siap" and not (kit / "BiKasbon.tsx").exists()
    gambar_tokoh.putuskan(True, root)
    t = next(t for t in baca(root, "tokoh.yaml")["tokoh"] if t["id"] == "kasbon")
    assert (t["status"], t["komponen"]) == ("aktif", "BiKasbon") and baca(root, "suara.yaml")["tokoh"]["kasbon"] == SUARA
    assert "export * from './BiKasbon';" in (kit / "index.ts").read_text(encoding="utf-8")
    assert "# mulai video ke-11" in (root / "config" / "tokoh.yaml").read_text(encoding="utf-8")          # komentar tetap ada
    assert "BiKasbon" in revisi.info_tokoh_tambahan(root) and gambar_tokoh.keadaan(root) is None
    with pytest.raises(gambar_tokoh.GambarGagal, match="sudah punya gambar"):
        gambar_tokoh.mulai("kasbon", "", root, None, None)
    atur.urungkan(root)
    assert "BiKasbon" not in atur.isi_sekarang(root)["tokoh.yaml"] and gambar(root)["tahap"] == "siap"     # boleh digambar lagi


def test_gambar_dibuang(root):
    asli = {p: p.read_bytes() for p in root.rglob("*.*") if p.is_file()}
    gambar(root)
    gambar_tokoh.putuskan(False, root)
    assert gambar_tokoh.keadaan(root) is None and all(p.read_bytes() == b for p, b in asli.items())


@pytest.mark.parametrize("lama,baru", [
    ("import React from 'react';", "import React from 'react';\nimport fs from 'fs';"), ("{x + useDetik()}", "{fetch('/a')}"),
    ("{x + useDetik()}", "{window.location.host}"), ("<g>{x", "<image href=\"https://jahat.example/a.png\" /><g>{x"),
    ("export const BiKasbon", "export const Ujang"), ("export const BiKasbon", "export const Lain = 1;\nexport const BiKasbon")])
def test_kode_berbahaya_tidak_pernah_dirender(root, lama, baru):
    dirender = []
    d = gambar(root, lambda p: BALASAN.replace(lama, baru), lambda *a: dirender.append(1) or "")
    assert d["tahap"] == "gagal" and not dirender


def test_galat_render_dikembalikan_ke_claude(root):
    kirim, hasil = [], iter(["error TS2304", ""])
    assert gambar(root, lambda p: kirim.append(p) or BALASAN, lambda *a: next(hasil))["tahap"] == "siap"
    assert "TS2304" in kirim[1]


def test_nama_komponen_dan_penyuntingan_yaml():
    assert [gambar_tokoh.nama_komponen(n) for n in ("Kang Cilok Terakhir", "Ujang 2045", "Dadang")] == ["KangCilok", "Ujang2045", "Dadang"]
    bertingkat = "tokoh:\n  - id: a\n    nama: A\n    status: nanti\n  - id: ab\n    status: nanti\n"
    d = yaml.safe_load(gambar_tokoh.aktifkan_teks(bertingkat, "a", "A"))["tokoh"]
    assert d[0] == {"id": "a", "nama": "A", "status": "aktif", "komponen": "A"} and d[1]["status"] == "nanti"


def test_status_tidak_pernah_terbaca_kosong_saat_sedang_ditulis(tmp_path):
    import json
    import threading

    p, selesai, galat = tmp_path / "s.json", threading.Event(), []
    atur.tulis_teks(p, json.dumps({"n": 0}))

    def tulis():
        try:
            for n in range(300):
                atur.tulis_teks(p, json.dumps({"n": n}))
        except OSError as e:
            galat.append(e)
        selesai.set()

    threading.Thread(target=tulis, daemon=True).start()
    while not selesai.is_set():
        assert "n" in atur._json(p, {})
    assert not galat
