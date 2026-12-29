"""Musik latar: pustaka, pilihan otomatis dan admin, pemasangan sebelum render, kredit di caption."""
import json
import shutil
import subprocess
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

from dalang import gatotkaca, musik_latar as latar
from racik import musik, paths

ID = "T01-01"
butuh_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg tidak ada")


def nada(tujuan, detik, hz=440):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine={hz}:d={detik}:r=48000", str(tujuan)], check=True)


@pytest.fixture
def root(tmp_path, monkeypatch):
    lagu = [{"id": "a", "judul": "Lagu A", "berkas": "Lagu A.mp3", "mood": ["jenaka"]}, {"id": "b", "judul": "Lagu B", "berkas": "B.mp3", "mood": ["jenaka"]},
            {"id": "c", "judul": "Lagu C", "berkas": "C.mp3", "mood": ["santai"]}, {"id": "fonk-gang", "judul": "Fonk", "sumber": "buatan", "mood": ["upbeat"]}]
    for d in ("config", "racik/resep", f"data/tasks/{ID}", f"racik/remotion/public/{ID}", f"racik/work/{ID}", f"racik/output/{ID}"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / "config" / "musik.yaml").write_text(yaml.safe_dump({"aktif": True, "lagu": lagu}), encoding="utf-8")
    for nama, m in (("lucu", "jenaka"), ("pelan", "santai"), ("podcast", "none")):
        (tmp_path / "racik" / "resep" / f"{nama}.yaml").write_text(yaml.safe_dump({"nama": nama, "musik": {"mood": m}}), encoding="utf-8")
    (tmp_path / "racik" / "remotion" / "public" / ID / "data.json").write_text(json.dumps({"durasi": 4.0, "audio": {"narasi": None, "musik": None, "sfx": None}}))
    monkeypatch.setattr(paths, "ROOT", tmp_path)
    monkeypatch.setattr(paths, "PUBLIC", tmp_path / "racik" / "remotion" / "public")
    monkeypatch.setattr(paths, "WORK", tmp_path / "racik" / "work")
    return tmp_path


def resep(root, nama):
    (root / "data" / "tasks" / ID / "resep.txt").write_text(nama, encoding="utf-8")


def pasang_lagu(root, *ids):
    for n, i in enumerate(ids):
        p = latar.berkas(i, root)
        p.parent.mkdir(parents=True, exist_ok=True)
        nada(p, 25, 300 + 100 * n)


def test_pustaka_repo_sah():
    semua = latar.daftar()
    assert {m for x in semua.values() for m in x["mood"]} == {"jenaka", "upbeat", "santai", "tenang", "tegas"}
    assert all(x["judul"] and (x.get("sumber") == "buatan" or x["berkas"].endswith(".mp3")) for x in semua.values())


def test_otomatis_mengikuti_mood_resep_dan_tetap_saat_revisi(root):
    resep(root, "pelan")
    assert latar.pilih(ID, "auto", root) == "c"
    resep(root, "lucu")
    pertama = latar.pilih(ID, None, root)
    latar.catat(ID, pertama, root)
    assert pertama in ("a", "b") and latar.pilih(ID, None, root) == pertama


def test_lagu_video_terakhir_dihindari(root):
    pertama = latar.pilih(ID, None, root)
    latar.catat("T01-02", pertama, root)
    assert latar.pilih(ID, None, root) == ({"a", "b"} - {pertama}).pop()


def test_usul_nakula_ditolak_bila_baru_dipakai_video_lain(root):
    assert latar.pilih(ID, "a", root) == "a"
    latar.catat("T01-02", "a", root)
    assert latar.pilih(ID, "a", root) == "b"                    # yang senada, bukan lagu yang sama lagi
    latar.catat(ID, "a", root)
    assert latar.pilih(ID, "a", root) == "a"                    # revisi video yang sama tidak mengganti lagunya


def test_podcast_tanpa_musik_dan_admin_menang(root):
    resep(root, "podcast")
    assert latar.pilih(ID, None, root) is None
    latar.atur(ID, "c", "pelan", root)
    assert latar.pilih(ID, "a", root) == "c" and latar.pilihan(ID, root)["volume"] == "pelan"
    latar.atur(ID, "tanpa", "sedang", root)
    assert latar.pilih(ID, "a", root) is None


def test_pilihan_di_luar_daftar_ditolak(root):
    for lagu, volume in (("../x", "sedang"), ("a", "menggelegar")):
        with pytest.raises(latar.MusikLatarGagal):
            latar.atur(ID, lagu, volume, root)


@butuh_ffmpeg
def test_dipasang_sebelum_render_dengan_hening_dan_efek(root):
    pasang_lagu(root, "a")
    (root / "racik" / "work" / ID / "musik.json").write_text(json.dumps({"lagu": "a", "hening": [[2, 2.5]], "sfx": [{"t": 1, "jenis": "pop"}]}))
    assert musik.gubah(ID, log=lambda *_: None)
    from autoreels.render.sfx import SR, _read

    d = json.loads((root / "racik" / "remotion" / "public" / ID / "data.json").read_text(encoding="utf-8"))["audio"]
    y = _read(root / "racik" / "remotion" / "public" / d["musik"])
    keras = lambda a, b: float(np.abs(y[int(a * SR):int(b * SR)]).max())
    assert abs(len(y) / SR - 4) < 0.05 and keras(2.05, 2.45) == 0 and keras(1, 1.5) > 0.05
    assert d["musik_db"] == latar.VOLUME["sedang"] and d["sfx"] and latar.terpasang(ID, root)["id"] == "a"


@butuh_ffmpeg
def test_unduhan_gagal_memakai_lagu_lain_dan_tidak_menggagalkan_video(root, monkeypatch):
    pasang_lagu(root, "b")
    monkeypatch.setattr(latar, "ambil", lambda i, r=root, u=None, asli=latar.ambil: asli(i, r, _putus))
    (root / "racik" / "work" / ID / "musik.json").write_text(json.dumps({"lagu": "a"}))
    assert musik.gubah(ID, log=lambda *_: None) and latar.terpasang(ID, root)["id"] == "b"
    assert not list(latar.berkas("a", root).parent.glob("tmp*"))


def _putus(url, tujuan):
    raise OSError("putus")


def test_isi_musik_json_yang_salah_dikembalikan(root):
    for isi in ({"sfx": [{"t": 1, "jenis": "terompet"}]}, {"hening": [[3, 2]]}, {"mulai": "nanti"}):
        (root / "racik" / "work" / ID / "musik.json").write_text(json.dumps(isi))
        with pytest.raises(musik.MusikGagal):
            musik.gubah(ID, log=lambda *_: None)


def test_kredit_masuk_caption_kecuali_lagu_buatan_sendiri(root):
    (root / "data" / "tasks" / ID / "caption.json").write_text(json.dumps({"caption": "Halo", "hashtags": ["#kos"]}))
    t = SimpleNamespace(id=ID)
    assert gatotkaca.teks_caption(t, root) == "Halo\n\n#kos"
    latar.catat(ID, "a", root)
    teks = gatotkaca.teks_caption(t, root)
    assert "Lagu A, Kevin MacLeod" in teks and teks.index("#kos") < teks.index("Lagu A")                  # kredit paling bawah
    assert teks.endswith("creativecommons.org/licenses/by/4.0")
    latar.catat(ID, "fonk-gang", root)
    assert gatotkaca.teks_caption(t, root) == "Halo\n\n#kos"


@butuh_ffmpeg
def test_ganti_musik_sesudah_video_jadi(root):
    pasang_lagu(root, "a", "b")
    publik, reel = root / "racik" / "remotion" / "public" / ID, root / "racik" / "output" / ID / "reel.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=200:d=4:r=48000", "-ac", "1", str(publik / "narasi.wav")], check=True)
    (publik / "data.json").write_text(json.dumps({"durasi": 4.0, "audio": {"narasi": f"{ID}/narasi.wav", "musik": None, "sfx": None}}))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=90x160:d=4", str(reel)], check=True)
    sebelum = reel.read_bytes()
    d = latar.atur(ID, "b", "keras", root)
    assert d["terpasang"] == "Lagu B" and "Lagu B" in d["kredit"] and reel.read_bytes() != sebelum
    latar.atur(ID, "tanpa", "sedang", root)
    assert latar.terpasang(ID, root) == {}


@butuh_ffmpeg
def test_ganti_musik_menjaga_potongan_lagu_adegan(root):
    pasang_lagu(root, "a", "b")                                 # b = nada 400 Hz
    publik, reel = root / "racik" / "remotion" / "public" / ID, root / "racik" / "output" / ID / "reel.mp4"
    nada(root / "racik" / "work" / ID / "potongan.wav", 3, 1000)
    (root / "racik" / "work" / ID / "musik.json").write_text(json.dumps({"lagu": "a", "sisipan": [{"berkas": "potongan.wav", "t": 1, "lama": 1.5}]}))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", "3", str(publik / "narasi.wav")], check=True)
    (publik / "data.json").write_text(json.dumps({"durasi": 4.0, "audio": {"narasi": f"{ID}/narasi.wav", "musik": None, "sfx": None}}))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=90x160:d=4", str(reel)], check=True)

    def puncak(dari):
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(dari), "-t", "0.5", "-i", str(reel), "-ac", "1", "-ar", "48000", "-f", "f32le", "-"],
                           capture_output=True, check=True)
        x = np.frombuffer(r.stdout, dtype=np.float32)
        return round(float(np.abs(np.fft.rfft(x)).argmax() * 48000 / len(x)), -1), float(np.abs(x).max())

    latar.atur(ID, "b", "sedang", root)
    assert puncak(3.1)[1] > 0.02                                # narasi habis di detik 3, musiknya tidak ikut terpotong
    assert [puncak(t)[0] for t in (0.4, 1.5, 3)] == [400, 1000, 400]
    latar.atur(ID, "tanpa", "sedang", root)
    assert puncak(1.5)[0] == 1000 and puncak(3.2)[1] < 0.01


def test_fonk_buatan_terdengar_di_speaker_kecil():
    from autoreels import fonk_sintesis
    from autoreels.render.sfx import SR

    for nama in fonk_sintesis.LAGU:
        y = fonk_sintesis.gubah(nama)
        s, f = np.abs(np.fft.rfft(y[:, 0])) ** 2, np.fft.rfftfreq(len(y), 1 / SR)
        assert len(y) / SR > 30 and np.abs(y).max() <= 1 and s[f > 400].sum() / s.sum() > 0.25


def test_endpoint_panggung(root):
    from fastapi.testclient import TestClient

    from dalang.panggung import server

    (root / "racik" / "output" / ID / "reel.mp4").write_bytes(b"x")
    (root / "data" / "logs").mkdir(parents=True, exist_ok=True)
    c = TestClient(server.create_app(root=root, events_file=root / "data" / "logs" / "events.jsonl", otomatis=True, host_boleh=("testserver",)))
    judul, isi = {"X-Panggung": "1"}, {"id": ID, "lagu": "tidak-ada", "volume": "sedang"}
    assert c.post("/api/musik-latar", json=isi).status_code == 403
    assert c.post("/api/musik-latar", headers=judul, json=isi).status_code == 409
    assert c.post("/api/musik-latar", headers=judul, json={**isi, "id": "T09-09"}).status_code == 404
    assert c.get("/api/lagu-latar/tidak-ada").status_code == 404
    latar.berkas("a", root).parent.mkdir(parents=True, exist_ok=True)
    latar.berkas("a", root).write_bytes(b"lagu")
    assert c.get("/api/lagu-latar/a").content == b"lagu"
