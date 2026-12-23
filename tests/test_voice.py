"""Voice over manusia: rekaman → kata/kalimat berwaktu (transkripsi dipalsukan; ffmpeg sungguhan memeriksa berkas)."""

import json
import subprocess

import pytest

from racik import animasi, paths, voice


def kata(teks, mulai=0.0, langkah=0.4):
    out = []
    for i, t in enumerate(teks.split()):
        out.append({"start": mulai + i * langkah, "end": mulai + i * langkah + 0.3, "text": t, "filler": t.lower() in {"eee", "emm"}})
    return out


def test_kalimat_dipisah_tanda_baca_jeda_dan_koma_panjang():
    k = [{"start": s["start"], "end": s["end"], "text": s["text"]} for s in kata("Liburan ke Bandung? Sewa motor aja, tinggal gas bebas atur waktu, harga jelas")]
    f = voice.susun_frasa(k)
    assert len(f) >= 3
    assert f[0]["text"] == "Liburan ke Bandung?" and f[0]["start"] == 0.0 and f[-1]["text"].endswith("harga jelas")
    pendek = [{"start": 0, "end": 0.3, "text": "Halo,"}, {"start": 0.4, "end": 0.7, "text": "Bandung"}]
    assert len(voice.susun_frasa(pendek)) == 1                                        # koma di kalimat pendek tidak memecah
    jeda = [{"start": 0, "end": 0.3, "text": "Halo"}, {"start": 2.0, "end": 2.3, "text": "Bandung"}]
    assert [x["text"] for x in voice.susun_frasa(jeda)] == ["Halo", "Bandung"]


def wav_hening(p, detik=2):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"anullsrc=r=22050:cl=mono", "-t", str(detik), str(p)], check=True)


def test_rekaman_diubah_ke_wav_dan_filler_dibuang(tmp_path, monkeypatch):
    rek = tmp_path / "suara.wav"
    wav_hening(rek)
    monkeypatch.setattr(voice, "_transkrip", lambda wav, log: kata("eee Liburan ke Bandung emm sewa motor aja"))
    n = voice.dari_rekaman(rek, tmp_path / "keluar" / "narasi.wav", log=lambda *_: None)
    assert (tmp_path / "keluar" / "narasi.wav").is_file() and n["suara"] == "manusia" and n["durasi"] == pytest.approx(2.0, abs=0.2)
    assert [k["text"] for k in n["kata"]] == ["Liburan", "ke", "Bandung", "sewa", "motor", "aja"]            # kata pengisi tidak masuk teks
    assert "eee" not in n["teks"] and "Liburan" in n["teks"]


def test_suara_terlalu_pendek_atau_berkas_rusak(tmp_path, monkeypatch):
    rek = tmp_path / "suara.wav"
    wav_hening(rek)
    monkeypatch.setattr(voice, "_transkrip", lambda wav, log: kata("eee ya"))
    with pytest.raises(voice.VoiceGagal, match="kurang dari 3 kata"):
        voice.dari_rekaman(rek, tmp_path / "n.wav", log=lambda *_: None)
    rusak = tmp_path / "rusak.m4a"
    rusak.write_bytes(b"bukan audio")
    with pytest.raises(voice.VoiceGagal, match="tidak bisa dibaca"):
        voice.dari_rekaman(rusak, tmp_path / "n2.wav", log=lambda *_: None)
    with pytest.raises(voice.VoiceGagal, match="tidak ada"):
        voice.dari_rekaman(tmp_path / "hilang.m4a", tmp_path / "n3.wav", log=lambda *_: None)


def test_cari_rekaman_memilih_audio_saja(tmp_path):
    assert voice.cari_rekaman(tmp_path / "tidak-ada") is None
    (tmp_path / "klip.mp4.txt").write_text("x")
    (tmp_path / "b.m4a").write_bytes(b"x")
    (tmp_path / "a.mp3").write_bytes(b"x")
    (tmp_path / "catatan.txt").write_text("x")
    assert voice.cari_rekaman(tmp_path).name == "a.mp3"


def test_narasi_footage_dengan_rekaman_menulis_narasi_txt_dan_data(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "PUBLIC", tmp_path / "public")
    monkeypatch.setattr(paths, "WORK", tmp_path / "work")
    monkeypatch.setattr(paths, "TASKS", tmp_path / "tasks")
    d = tmp_path / "public" / "T51-01"
    d.mkdir(parents=True)
    (d / "data.json").write_text(json.dumps({"mode": "footage", "durasi": 20.0, "klip": [{"nama": "a"}], "audio": {"musik": None}}), encoding="utf-8")
    rek = tmp_path / "v.wav"
    wav_hening(rek)
    monkeypatch.setattr(voice, "_transkrip", lambda wav, log: kata("Liburan ke Bandung sewa motor"))
    animasi.tambah_narasi_footage(task_id="T51-01", rekaman=rek, log=lambda *_: None)
    data = json.loads((d / "data.json").read_text(encoding="utf-8"))
    assert data["suara"] == "manusia" and data["alur"] == "narasi" and data["klip"] and data["audio"]["narasi"] == "T51-01/narasi.wav"
    assert (tmp_path / "tasks" / "T51-01" / "narasi.txt").read_text(encoding="utf-8").strip() == "Liburan ke Bandung sewa motor"
