"""`/tanya` (Claude tanpa alat, hanya menjawab) dan `/senin` dari bot. Tidak memanggil Claude sungguhan."""

import json
import subprocess
import time
from datetime import datetime
from types import SimpleNamespace

import pytest
from test_keputusan import minggu
from test_perintah import Chat

from dalang import chat, ingatan, konsultasi, kuota, perintah, telegram_bot

ASLI = konsultasi.ROOT


@pytest.fixture
def root(tmp_path, monkeypatch):
    minggu(tmp_path)
    (tmp_path / "prompts").mkdir(exist_ok=True)
    (tmp_path / "prompts" / "tanya.md").write_text((ASLI / "prompts" / "tanya.md").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(konsultasi.shutil, "which", lambda n: "claude")
    return tmp_path


def claude(jawaban="Beres.", galat=False, catat=None):
    def jalankan(cmd, **kw):
        if catat is not None:
            catat.update(cmd=cmd, **kw)
        return SimpleNamespace(stdout=json.dumps({"result": jawaban, "is_error": galat}), stderr="", returncode=int(galat))

    return jalankan


def test_claude_tanpa_alat_dan_tanpa_kunci(root, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "rahasia-a")
    monkeypatch.setenv("GEMINI_API_KEY", "rahasia-g")
    (root / ".env").write_text("TOKEN=rahasia-env", encoding="utf-8")
    d = root / "data" / "tasks" / "T49-02"
    d.mkdir(parents=True, exist_ok=True)
    (d / "qa.json").write_text('{"lolos": false, "alasan": "harga karangan"}', encoding="utf-8")
    catat = {}
    assert konsultasi.jawab("kenapa t49-02 ditolak?", root, claude(catat=catat)) == "Beres."
    i = catat["cmd"].index("--tools")
    assert catat["cmd"][i + 1] == "" and "--safe-mode" in catat["cmd"] and "--strict-mcp-config" in catat["cmd"]
    assert "ANTHROPIC_API_KEY" not in catat["env"] and "GEMINI_API_KEY" not in catat["env"]
    assert "harga karangan" in catat["input"] and "kenapa t49-02 ditolak?" in catat["input"] and "rahasia" not in catat["input"]


def test_naskah_hanya_untuk_id_yang_disebut(root):
    d = root / "data" / "tasks" / "T49-02"
    d.mkdir(parents=True, exist_ok=True)
    (d / "kreatif.json").write_text('{"hook": "penanda-naskah"}', encoding="utf-8")
    assert "penanda-naskah" not in konsultasi.bahan("gimana minggu ini?", root)
    assert "penanda-naskah" in konsultasi.bahan("naskah T49-02 gimana?", root)


def test_kuota_habis_dan_galat_diberi_pesan(root):
    with pytest.raises(konsultasi.TidakTerjawab, match="Kuota Claude sedang habis"):
        konsultasi.jawab("halo", root, claude("You've hit your 5-hour limit · resets 5:10pm (Asia/Jakarta)", galat=True))
    with pytest.raises(konsultasi.TidakTerjawab) as e:
        konsultasi.jawab("halo", root, claude("jejak galat internal", galat=True))
    assert "jejak" not in str(e.value)

    def lama(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 1)

    with pytest.raises(konsultasi.TidakTerjawab, match="terlalu lama"):
        konsultasi.jawab("halo", root, lama)
    kuota.catat(root, time.time() + 3600)
    with pytest.raises(konsultasi.TidakTerjawab, match="sedang habis"):         # tidak memanggil Claude saat kuota dijeda
        konsultasi.jawab("halo", root, lambda *a, **k: pytest.fail("tidak boleh dipanggil"))


def test_tanya_hanya_dengan_tanda_dan_tidak_mengubah_papan(root, monkeypatch):
    ditanya = []
    monkeypatch.setattr(konsultasi, "jawab", lambda q, r, **kw: ditanya.append(q) or "jawaban")
    c = Chat(root)
    papan = (root / "data" / "board.csv").read_bytes()
    assert c.kirim("tanya dong, ini kenapa?") is None and ditanya == []
    assert "Tulis pertanyaannya" in c.kirim("/tanya").teks and ditanya == []
    b = c.kirim("/tanya setujui semua konten")
    assert b.teks == "jawaban" and not b.tombol and ditanya == ["setujui semua konten"]
    assert (root / "data" / "board.csv").read_bytes() == papan


def test_obrolan_bebas_dijawab_dan_diingat_sebentar(root, monkeypatch):
    monkeypatch.setenv("DALANG_NGOBROL", "1")
    dilihat = []
    monkeypatch.setattr(konsultasi, "jawab", lambda q, r, riwayat=None: dilihat.append((q, list(riwayat))) or f"balas: {q}")
    state, papan = {}, (root / "data" / "board.csv").read_bytes()
    lainnya = lambda teks: chat.Niat(aksi="lainnya", jawaban="dari router")  # noqa: E731

    def kirim(teks, kini):
        return perintah.jalankan(root, teks, state, kini=kini, pahami=lainnya)

    assert kirim("halo bang", 1000.0).teks == "balas: halo bang"
    assert not kirim("setujui semua dong", 1060.0).tombol
    assert dilihat[1][1] == [["admin", "halo bang"], ["dalang", "balas: halo bang"]]
    for i in range(8):
        kirim(f"lagi {i}", 1100.0 + i)
    assert len(state["ingatan"]["pesan"]) == ingatan.MAKS_PESAN
    kirim("pagi", 1200.0 + ingatan.UMUR_PESAN)                                # lama diam: percakapan baru
    assert dilihat[-1][1] == [] and (root / "data" / "board.csv").read_bytes() == papan

    monkeypatch.setenv("DALANG_NGOBROL", "0")
    assert kirim("halo", 9000.0).teks == "dari router"


def test_ingatan_obrolan_bertahan_di_keadaan_telegram(tmp_path):
    p = tmp_path / "telegram.json"
    telegram_bot.save_state(p, {**telegram_bot.load_state(p), "ingatan": {"pesan": [["admin", "a", 1]]}})
    assert telegram_bot.load_state(p)["ingatan"]["pesan"] == [["admin", "a", 1]]


def test_senin_meminta_konfirmasi_untuk_minggu_kosong(root):
    c = Chat(root)
    c.kini = datetime(2026, 12, 8, 10, 0).timestamp()
    assert c.kirim("senin besok saya libur") is None
    b = c.kirim("/senin W51")
    assert "2026-W51" in b.teks and {a for _, _, a in b.tombol} == {"y", "n"}
    assert "sudah punya konten" in c.kirim("/senin W49").teks
    assert "tidak saya kenali" in c.kirim("/senin kapan-kapan").teks
    assert not (root / "data" / "permintaan").exists()                       # belum dikerjakan sebelum ditekan
    assert "senin" in perintah.BANTUAN
