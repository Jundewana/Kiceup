"""Hasil akhir video yang diperiksa QA: teks layar dari kode, narasi dari data.json, caption dari caption.json."""

import json
import os
import shutil
import time

import pytest

from dalang import evals_qa, fakta, hasil
from dalang.agents import qa
from dalang.hasil import HasilAkhir
from tests.test_qa import BAGUS, DASAR, client, gagal, konten, masukan, sandbox

TANPA_NODE = not shutil.which("node") or not (hasil.ROOT / "racik" / "remotion" / "node_modules" / "typescript").exists()

KODE = """
import React from 'react';
const tahap = [{teks: 'Lahan kosong', warna: 'putih'}];
const Papan: React.FC<{papan?: string}> = ({papan = 'STASIUN BANDUNG'}) => <text fill="#fff">{papan}</text>;
export const Video = () => (
  <div style={{fontFamily: 'KiceupJudul'}} className="adegan">
    <Judul baris={['Liburan', {teks: 'ke Bandung?', warna: 'kuning'}]} />
    <Label teks="Galon nomor satu" warna="merah" />
    <Cap teks={'Gratis antar'} />
    <span>Booking sekarang</span>
    <KartuIkuti judul={`Chat ${nomor} ya`} />
    <Pin3D nama="Kantor Bandung" mulai={1} />
    <Ikon nama="helm" />
    {tahap.map((s) => <Label key={s.teks} teks={s.teks} />)}
    <Papan />
  </div>
);
"""


@pytest.mark.skipif(TANPA_NODE, reason="Node/typescript tidak ada")
def test_teks_layar_dari_kode(tmp_path):
    (tmp_path / "Video.tsx").write_text(KODE, encoding="utf-8")
    t = hasil.teks_layar(tmp_path)
    assert {"Liburan", "ke Bandung?", "Galon nomor satu", "Gratis antar", "Booking sekarang", "Chat ya", "Lahan kosong", "STASIUN BANDUNG"} <= set(t)
    assert "Kantor Bandung" in t                                   # papan nama 3D (kit3d) tampil di layar
    assert not {"kuning", "merah", "putih", "KiceupJudul", "adegan", "#fff", "helm"} & set(t)


def video(tmp_path, *, caption=True, kode=True):
    sb, _ = sandbox(tmp_path)
    pub = sb / "racik" / "remotion" / "public" / "T99-01"
    src = sb / "racik" / "remotion" / "src" / "videos" / "T99-01"
    out = sb / "racik" / "output" / "T99-01"
    for d in (pub, src, out, sb / "data" / "tasks" / "T99-01"):
        d.mkdir(parents=True)
    (pub / "data.json").write_text(json.dumps({"alur": "animasi", "frasa": [{"text": "Liburan ke Bandung?"}, {"text": "Katanya bupati nyuri galon."}]}),
                                   encoding="utf-8")
    if kode:
        (src / "Video.tsx").write_text("export const Video = () => <Label teks=\"Liburan ke Bandung?\" />;", encoding="utf-8")
    if caption:
        (sb / "data" / "tasks" / "T99-01" / "caption.json").write_text(json.dumps({
            "caption": "Liburan ke Bandung?\n\nKamu tim Ujang apa tim Euis?", "hashtags": ["#gangsakedap", "#bandung"]}), encoding="utf-8")
    (out / "reel.mp4").write_bytes(b"x")
    return sb


@pytest.mark.skipif(TANPA_NODE, reason="Node/typescript tidak ada")
def test_klaim_di_narasi_video_menggagalkan_walau_naskah_bersih(tmp_path):
    sb = video(tmp_path)
    h, kurang = hasil.kumpulkan("T99-01", sb)
    assert not kurang and h.narasi == "Liburan ke Bandung? Katanya bupati nyuri galon." and h.teks_layar == ["Liburan ke Bandung?"]
    cek = qa.cek_naskah(konten(), masukan(), sb, h)
    assert "fakta" in gagal(cek) and "narasi" in next(c.detail for c in cek if c.nama == "fakta")


def test_belum_dirender_tidak_ada_hasil(tmp_path):
    sb, _ = sandbox(tmp_path)
    assert hasil.kumpulkan("T99-01", sb) == (None, [])


def test_bahan_kurang_atau_basi_gagal_tertutup(tmp_path):
    sb = video(tmp_path, caption=False, kode=False)
    _, kurang = hasil.kumpulkan("T99-01", sb)
    assert any("caption.json" in k for k in kurang) and any("kode video" in k for k in kurang)
    data = sb / "racik" / "remotion" / "public" / "T99-01" / "data.json"
    os.utime(data, (time.time() + 60, time.time() + 60))
    assert any("render ulang" in k for k in hasil.kumpulkan("T99-01", sb)[1])
    rep = qa.jalankan(masukan(), konten(), client(tmp_path, BAGUS), sb)
    assert not rep.lolos and rep.tahap == "render" and any("bahan_akhir" in x for x in rep.masalah)


def test_konteks_memakai_hasil_akhir_bukan_draf(tmp_path):
    sb, _ = sandbox(tmp_path)
    h = HasilAkhir(narasi="Narasi akhir di video.", teks_layar=["Teks layar akhir"], caption="Caption akhir",
                   hashtag=["#gangsakedap", "#bandung"])
    k = qa.bangun_konteks(konten(), masukan(), [], sb, h)
    assert "Narasi akhir di video." in k and "Teks layar akhir" in k and "Caption akhir" in k and "jalan-jalan sesuka hati" not in k
    assert len(k) < 8000                                           # batas token Groq gratis
    rep = qa.jalankan(masukan(), konten(), client(tmp_path, BAGUS), sb, hasil=h)
    assert rep.tahap == "render" and rep.diperiksa == ["narasi", "teks layar", "caption akhir"]
