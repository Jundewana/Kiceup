"""Anti-pengulangan (tahap 1): hook dan struktur yang terlalu sering dipakai dikunci."""

import json

import pytest
from test_kreatif import baik, client, masukan, root  # noqa: F401  (root = fixture)

from dalang import riwayat
from dalang.agents import kreatif as k
from dalang.board import Board
from dalang.schemas import Format, KreatifOutput, Pilar, Plan, PlanItem


def isi(hook="Bengong di peron?", caption="Bengong di peron?\n\nSantai saja.", peran=("hook", "isi", "cta"), layar="BENGONG?"):
    return {"hook": hook, "caption": caption, "struktur": [{"peran": p, "teks_layar": layar} for p in peran], "cta": "Chat dulu"}


def papan(root, minggu, isian):
    """Tulis papan + kreatif.json: isian = daftar dict kreatif untuk satu minggu."""
    (root / "data" / "logs").mkdir(parents=True, exist_ok=True)
    b = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
    tugas = b.add_plan(Plan(minggu=minggu, items=[PlanItem(pilar=Pilar.skit, format=Format.reels_broll, judul_kerja=f"konten {i}",
                                                           tanggal_tayang="2026-12-07", jam_tayang="19:00", alasan="Slot default uji")
                                                  for i in range(len(isian))]))
    for t, d in zip(tugas, isian):
        (root / "data" / "tasks" / t.id).mkdir(parents=True)
        (root / "data" / "tasks" / t.id / "kreatif.json").write_text(json.dumps(d), encoding="utf-8")
    return b, [t.id for t in tugas]


def test_terkunci_bila_muncul_lebih_dari_dua_kali_dalam_tiga_minggu(root):
    papan(root, "2026-W50", [isi(), isi(), isi(hook="Lain")])
    papan(root, "2026-W52", [isi(), isi(hook="Baru")])
    k_ = riwayat.terkunci(riwayat.baca(root, "2026-W52"))
    assert k_["hook"] == {"bengong di peron"} and k_["struktur"] == {"hook-isi-cta"}
    assert riwayat.terkunci(riwayat.baca(root, "2027-W10"))["hook"] == set()                       # di luar jendela


def test_konten_dibatalkan_tidak_dihitung(root):
    from dalang.schemas import Status

    b, ids = papan(root, "2026-W50", [isi(), isi(), isi()])
    assert riwayat.terkunci(riwayat.baca(root, "2026-W50"))["hook"] == {"bengong di peron"}
    b.set_status(ids[0], Status.dibatalkan)
    assert riwayat.terkunci(riwayat.baca(root, "2026-W50"))["hook"] == set()


def test_hook_dan_struktur_terkunci_ditolak_dan_tampil_di_konteks(root):
    papan(root, "2026-W49", [baik(), baik(), baik()])
    m = masukan(id="T49-09")
    err = " | ".join(k.validasi_bisnis(KreatifOutput(**baik(id="T49-09")), m, root))
    assert "terkunci" in err and "hook" in err and "struktur" in err
    ctx = k.bangun_konteks(m, root)
    assert "## RIWAYAT 3 MINGGU" in ctx and "TERKUNCI" in ctx and "mang galon bocor" in ctx.lower()


def test_permintaan_yang_tidak_boleh_ditulis_ditandai_konfirmasi_oleh_program(root):
    m = masukan(judul_kerja="Skit bupati nyuri galon")
    out, _ = k.jalankan(m, client(root, baik()), root)
    catatan = [c for c in out.catatan_operator if c.jenis == "konfirmasi"]
    assert catatan and "bupati" in catatan[0].teks
    bersih, _ = k.jalankan(masukan(judul_kerja="Ujang benerin galon"), client(root, baik()), root)
    assert not [c for c in bersih.catatan_operator if c.jenis == "konfirmasi"]


def test_naskah_atau_hook_yang_terlalu_mirip_ditolak_lalu_ditulis_ulang(root):
    papan(root, "2026-W49", [isi(hook="Bengong di peron?")])
    lain = baik(id="T49-09", hook="Kunci motor mana?",
                caption="Kunci motor mana?\n\nPagi-pagi sudah ribut sama adik.\n\nKamu tim Ujang apa tim Euis?")
    lain["struktur"][0]["teks_layar"] = "KUNCI MOTOR MANA?"
    lain["struktur"][1]["teks_layar"] = "Ribut dulu, baru jalan"
    vektor = lambda daftar: [[1.0, 0.0] if ("Bengong" in t or "galon bocor" in t.lower()) else [0.0, 1.0] for t in daftar]
    c = client(root, baik(id="T49-09"), lain)
    out, percobaan = k.jalankan(masukan(id="T49-09"), c, root, embed=vektor)
    assert percobaan == 2 and out.hook == "Kunci motor mana?"
    assert "terlalu mirip" in c._completion.calls[1][1][-1]["content"]


def test_embedding_gagal_tidak_menghentikan_cepot_tetapi_dicatat(root):
    papan(root, "2026-W49", [isi()])

    def rusak(daftar):
        raise k.LLMError("kuota habis")

    out, _ = k.jalankan(masukan(id="T49-09"), client(root, baik(id="T49-09")), root, embed=rusak)
    assert any("kemiripan" in c.teks for c in out.catatan_operator)


def test_semua_klip_pilar_terlihat_oleh_cepot(root):
    baris = ["file,deskripsi,tag,durasi_detik,orientasi"] + [f"r{i}.mp4,klip nomor {i},skit,10,9:16" for i in range(20)]
    baris += ["x.mp4,anak tanpa helm,dikecualikan,10,9:16", "k.mp4,tukang las,fakta,10,9:16"]
    (root / "footage" / "INDEX.csv").write_text("\n".join(baris) + "\n", encoding="utf-8")
    ctx = k.bangun_konteks(masukan(), root)
    assert "klip nomor 19" in ctx and "anak tanpa helm" not in ctx and "tukang las" not in ctx
