"""Kemiripan naskah (tahap 0 anti-pengulangan): hanya mengukur; ambang tolak belum dipakai."""

import json
from types import SimpleNamespace

from dalang import kemiripan
from dalang.llm import LLMClient


def tulis(root, tid, hook, caption, pilar="skit"):
    d = root / "data" / "tasks" / tid
    d.mkdir(parents=True)
    (d / "kreatif.json").write_text(json.dumps({"id": tid, "hook": hook, "struktur": [{"teks_layar": hook.upper()}],
                                                 "caption": caption, "naskah_bicara": None}), encoding="utf-8")


def test_teks_naskah_membuang_baris_nomor_whatsapp_yang_selalu_sama():
    teks = kemiripan.teks_naskah({"hook": "Bengong di peron?", "struktur": [{"teks_layar": "BENGONG?"}],
                                  "caption": "Bengong di peron?\n\nMotor siap.\n\nKamu tim Ujang apa tim Euis?"})
    assert "Bengong di peron?" in teks and "Motor siap." in teks


def test_embed_disimpan_di_cache_dan_biaya_dicatat(tmp_path):
    panggilan = []

    def palsu(model, input, **kw):
        panggilan.append(list(input))
        return SimpleNamespace(data=[{"embedding": [float(len(x)), 1.0]} for x in input], usage=SimpleNamespace(prompt_tokens=3))

    c = LLMClient("kemiripan", models=["gemini/uji-embedding"], root=tmp_path, completion=palsu, retries=0)
    a = c.embed(["satu", "dua kata"])
    b = c.embed(["satu", "tiga"])
    assert a[0] == b[0] == [4.0, 1.0] and panggilan == [["satu", "dua kata"], ["tiga"]]
    assert "gemini/uji-embedding" in (tmp_path / "data" / "logs" / "cost.csv").read_text(encoding="utf-8")


def test_urutan_naskah_mengikuti_minggu_di_papan_bukan_nama_id(tmp_path):
    """Minggu 1 tahun berikutnya ber-ID T01-.., yang secara abjad mendahului T52-..; urutannya harus tetap menurut minggu."""
    from dalang.board import Board
    from dalang.schemas import Format, Pilar, Plan, PlanItem

    b = Board(tmp_path / "data" / "board.csv", tmp_path / "data" / "logs" / "board.log")
    for minggu, tanggal in (("2026-W52", "2026-12-21"), ("2027-W01", "2027-01-04")):
        (tmp_path / "data" / "logs").mkdir(parents=True, exist_ok=True)
        t = b.add_plan(Plan(minggu=minggu, items=[PlanItem(pilar=Pilar.skit, format=Format.reels_broll, judul_kerja="konten uji",
                                                         tanggal_tayang=tanggal, jam_tayang="19:00", alasan="Slot default uji")]))[0]
        tulis(tmp_path, t.id, minggu, minggu)
    assert [tid for tid, _ in kemiripan.naskah(tmp_path)] == ["T52-01", "T01-01"]


def test_ukur_membandingkan_tiap_naskah_dengan_yang_sebelumnya(tmp_path):
    tulis(tmp_path, "T49-01", "satu", "satu")
    tulis(tmp_path, "T50-01", "dua", "dua")
    tulis(tmp_path, "T51-01", "satu", "satu")
    vektor = {"satu": [1.0, 0.0], "dua": [0.0, 1.0]}
    h = kemiripan.ukur(tmp_path, lambda daftar: [vektor["dua" if "dua" in t else "satu"] for t in daftar])
    assert [(x["id"], x["paling_mirip"], x["skor"]) for x in h] == [("T50-01", "T49-01", 0.0), ("T51-01", "T49-01", 1.0)]
