import json
import shutil
import subprocess
import time
from datetime import date

import pytest
import yaml

from dalang import audio_tren, gatotkaca
from dalang.board import Board

HARI = date(2026, 12, 15)


def brief_dengan(root, minggu, *audio):
    p = root / "data" / "briefs" / f"{minggu}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("---\n" + yaml.safe_dump({"audio_global": list(audio)}) + "---\n", encoding="utf-8")


def audio(judul, mood="santai", tanggal="2026-12-10"):
    return {"judul": judul, "platform": "instagram", "sumber": "https://contoh.id/a", "tanggal_sumber": tanggal,
            "mood": mood, "suasana": "tenang di jalan"}


def resep(root, nama="kolase", mood="santai"):
    f = root / "racik" / "resep" / f"{nama}.yaml"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(yaml.safe_dump({"nama": nama, "musik": {"mood": mood}}), encoding="utf-8")


def test_saran_hanya_yang_moodnya_cocok_dan_belum_basi(tmp_path):
    resep(tmp_path)
    brief_dengan(tmp_path, "2026-W50", audio("Lama", tanggal="2026-10-01"), audio("Cocok"), audio("Ramai", mood="upbeat"))
    s = audio_tren.info("T01-01", "[resep: kolase]", tmp_path, HARI)
    assert (s["mood"], [a["judul"] for a in s["cocok"]], s["dipakai"]) == ("santai", ["Cocok"], False)
    assert "Cocok" in "\n".join(audio_tren.baris_pesan(s))


def test_audio_indonesia_didahulukan_walau_lebih_lama(tmp_path):
    resep(tmp_path)
    brief_dengan(tmp_path, "2026-W50", {**audio("Asing Baru", tanggal="2026-12-14"), "asal": "global"},
                 {**audio("Lokal Agak Lama", tanggal="2026-12-01"), "asal": "indonesia"})
    s = audio_tren.info("T01-01", "[resep: kolase]", tmp_path, HARI)
    assert [a["judul"] for a in s["cocok"]] == ["Lokal Agak Lama", "Asing Baru"] and s["cocok"][0]["asal"] == "indonesia"


def test_tanpa_audio_tidak_ada_yang_ditampilkan(tmp_path):
    assert audio_tren.info("T01-01", "", tmp_path, HARI) is None
    assert audio_tren.baris_pesan(None) == []


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg tidak ada")
def test_versi_tanpa_musik_dan_tidak_diunggah_otomatis(tmp_path):
    publik = tmp_path / "racik" / "remotion" / "public" / "T01-01"
    keluar = tmp_path / "racik" / "output" / "T01-01"
    publik.mkdir(parents=True)
    keluar.mkdir(parents=True)
    ff = ["ffmpeg", "-v", "error", "-y"]
    subprocess.run([*ff, "-f", "lavfi", "-i", "color=s=64x112:d=2", "-f", "lavfi", "-i", "sine=d=2", "-shortest", str(keluar / "reel.mp4")], check=True)
    subprocess.run([*ff, "-f", "lavfi", "-i", "sine=f=300:d=1", str(publik / "narasi.wav")], check=True)
    (publik / "data.json").write_text(json.dumps({"durasi": 2.0, "audio": {"narasi": "T01-01/narasi.wav", "musik": "T01-01/musik.wav", "sfx": None}}),
                                      encoding="utf-8")

    audio_tren.pakai("T01-01", True, tmp_path)

    hasil = audio_tren.berkas("T01-01", tmp_path)
    assert hasil.is_file() and hasil.stat().st_size > 0 and audio_tren.dipakai("T01-01", tmp_path)

    board = Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")
    t = type("T", (), {"id": "T01-01", "status": gatotkaca.Status.terjadwal, "ig_media_id": "",
                       "tanggal_tayang": time.strftime("%Y-%m-%d"), "jam_tayang": "00:00"})()
    board.list = lambda: [t]
    assert gatotkaca.jatuh_tempo(tmp_path, board, time.time()) == []
    audio_tren.pakai("T01-01", False, tmp_path)
    assert [x.id for x in gatotkaca.jatuh_tempo(tmp_path, board, time.time())] == ["T01-01"]


@pytest.mark.parametrize("isi", ["<Klip volume={0} />", "<Klip volume={ 0 } />", "<Klip volume={0}/>", "<Klip volume=\"0\" />"])
def test_klip_dibisukan_bukan_suara_tambahan(tmp_path, isi):
    kode = tmp_path / "racik" / "remotion" / "src" / "videos" / "T01-01"
    kode.mkdir(parents=True)
    (kode / "Video.tsx").write_text(isi, encoding="utf-8")
    pub = tmp_path / "racik" / "remotion" / "public" / "T01-01"
    pub.mkdir(parents=True)
    (pub / "narasi.wav").write_bytes(b"x")
    (pub / "data.json").write_text('{"durasi": 5, "audio": {"narasi": "T01-01/narasi.wav"}}', encoding="utf-8")
    trek, durasi = audio_tren.suara_dasar("T01-01", tmp_path)
    assert durasi == 5.0 and len(trek) == 1


def test_video_dengan_suara_tambahan_ditolak_dan_tidak_ditandai(tmp_path):
    (tmp_path / "racik" / "output" / "T01-01").mkdir(parents=True)
    (tmp_path / "racik" / "output" / "T01-01" / "reel.mp4").write_bytes(b"x")
    kode = tmp_path / "racik" / "remotion" / "src" / "videos" / "T01-01"
    kode.mkdir(parents=True)
    (kode / "Video.tsx").write_text("<Klip volume={0.6} />", encoding="utf-8")
    with pytest.raises(audio_tren.AudioGagal, match="suara tambahan"):
        audio_tren.pakai("T01-01", True, tmp_path)
    assert not audio_tren.dipakai("T01-01", tmp_path)
