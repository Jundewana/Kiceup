"""Ideasi gambar, keutuhan cerita (contoh gagal: T01-04), dan anti-pengulangan tema."""

import json
import shutil
from types import SimpleNamespace

import pytest
import test_qa
from test_ideasi import kon, rencana, slot
from test_kreatif import baik, client, masukan, root  # noqa: F401  (root = fixture)
from test_plan import siapkan, tujuh
from test_riwayat import isi, papan

from dalang import keutuhan, penilai_claude, riwayat, tema
from dalang import plan as plan_mod
from dalang.agents import kreatif as k
from dalang.agents import qa
from dalang.evals import ROOT
from dalang.schemas import CatatanOperator

T01_04 = [("hook", "Demi outfit, katanya."), ("isi", "Nolak bawa jas hujan,\nkatanya ngerusak gaya."), ("isi", "Eh, malah hujan deras di jalan."),
          ("bukti", "Nunggu hujan reda di warung,\nmalah jadi kayak gembel."), ("isi", "Pewawancara: Jadi, gimana fotonya?"),
          ("isi", "Pewawancara: Temanmu posting apa?"), ("cta", "Jangan nunggu basah kuyup.\nSedia jas hujan selalu ya!"),
          ("cta", "Tag temen kamu\nyang kayak Ujang")]


def struktur(baris):
    return [{"peran": p, "teks_layar": t} for p, t in baris]


def kamus(root_):
    (root_ / "config").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "config" / "tema.yaml", root_ / "config" / "tema.yaml")


def test_dialog_t01_04_dua_pertanyaan_tanpa_jawaban():
    err = keutuhan.dialog_tak_terjawab(struktur(T01_04))
    assert len(err) == 2 and "bagian 5" in err[0] and "bagian 6" in err[1]


@pytest.mark.parametrize("baris", [
    [("hook", "Pewawancara: Gimana fotonya?"), ("isi", "Narasumber: Blur semua."), ("cta", "Tag temen kamu")],
    [("hook", "Anak: Itu apa, Bu?"), ("isi", "Kamera langsung menyorot dapur."), ("cta", "Follow kami")],
    [("hook", "Liburan jadi drama?"), ("cta", "Tag temen kamu")],              # pertanyaan tanpa label bukan dialog
])
def test_dialog_yang_dijawab_atau_bukan_dialog_lolos(baris):
    assert keutuhan.dialog_tak_terjawab(struktur(baris)) == []


def test_pertanyaan_sebagai_punchline_sah():
    baris = [("hook", 'Anak: "Kontraktor itu apa, Bu?"'), ("isi", 'Ibu: "Yang ngontrakin rumah?"\nAnak: "Bukan, Bu."'),
             ("bukti", 'Anak: "Itu jasa bangunan."\nIbu: "Oh! Jadi bisa benerin dapur?"'), ("cta", "Follow @gangsakedap")]
    assert keutuhan.dialog_tak_terjawab(struktur(baris)) == []


def test_bentuk_keluaran_yang_melenceng_dirapikan():
    d = {"format": "reels_broll", "struktur": [{"durasi_detik": 0}], "catatan_operator": [{"jenis": "lainnya", "text": "tanpa promo"}]}
    r = k.rapikan(d, masukan(format="poster"))
    assert r["format"] == "poster" and r["struktur"][0]["durasi_detik"] is None and r["catatan_operator"][0]["teks"] == "tanpa promo"
    assert k.rapikan({"struktur": [{"durasi_detik": 0}]}, masukan())["struktur"][0]["durasi_detik"] == 0     # video tetap diperiksa
    poster = k.rapikan({"struktur": [{"jenis_halaman": "isi"}]}, masukan(format="poster"))       # holdout K04 v10
    assert "jenis_halaman" not in poster["struktur"][0]


def test_pembuka_iklan():
    assert keutuhan.pembuka_iklan("Turun di Stasiun Bandung?") and keutuhan.pembuka_iklan("Butuh motor di Bandung?")
    assert not keutuhan.pembuka_iklan("Bapak bilang otw, helmnya masih di rak.")
    assert not keutuhan.pembuka_iklan("Mau diubah, tapi gimana?")                 # ucapan tokoh, bukan sapaan iklan


def test_slot_gambar_wajib_satu_kandidat_lucu_dan_tema(tmp_path):
    serius = slot("Dompet")
    for x in serius["kandidat"]:
        x["lucu"] = False
    tanpa_tema = slot("Dompet")
    tanpa_tema["kandidat"][2]["tema"] = ""
    iklan = slot("Dompet")
    iklan["kandidat"][3] = kon("Butuh motor di Bandung?", "pengakuan")
    for nama, isi_, kata in (("a", serius, "belokan lucu"), ("b", tanpa_tema, "isi `tema`"), ("c", iklan, "bergaya iklan")):
        items = tujuh()
        for it, awalan in zip(items, ["Kunci", "Dompet", "Sandal", "Payung", "Charger", "Sarung", "Termos"]):
            it["konsep"] = slot(awalan)
        items[0] |= {"format": "poster", "konsep": isi_}
        err = plan_mod.check(siapkan(tmp_path / nama, items), tmp_path / nama, wajib_konsep=True)[0]
        assert any(kata in e for e in err), (nama, err)


def test_slot_gambar_sensitif_boleh_tanpa_lelucon(tmp_path):
    items = tujuh()
    for it, awalan in zip(items, ["Kunci", "Dompet", "Sandal", "Payung", "Charger", "Sarung", "Termos"]):
        it["konsep"] = slot(awalan)
    items[0]["format"] = "poster"
    for x in items[0]["konsep"]["kandidat"]:
        x["lucu"] = False
    p = siapkan(tmp_path, items)
    p.catatan_operator = [CatatanOperator(untuk_item=[0], jenis="sensitivitas", teks="bencana: tanpa lelucon")]
    assert not any("belokan lucu" in e for e in plan_mod.check(p, tmp_path, wajib_konsep=True)[0])


def naskah_galon():
    return isi(hook="Airnya ke mana?", layar="Galon kosong lagi")


def test_tema_dua_minggu_per_pilar(root):
    kamus(root)
    papan(root, "2026-W49", [naskah_galon()])
    assert "galon_kosong" in tema.terpakai(root, "2026-W49", "skit") and "galon_kosong" in tema.terpakai(root, "2026-W50", "skit")
    assert tema.terpakai(root, "2026-W51", "skit") == {} and tema.terpakai(root, "2026-W49", "fakta") == {}
    assert any("galon_kosong" in r["tema"] for r in riwayat.baca(root, "2026-W49"))


def test_tema_terkunci_ditolak_di_rencana(tmp_path):
    p = rencana(tmp_path, _0=slot("Payung", kandidat=slot("Payung")["kandidat"][1:] + [kon("Galon kosong, Mang?")], terpilih=3, cadangan=0))
    kamus(tmp_path)
    papan(tmp_path, p.minggu, [naskah_galon()])                                      # item 0 = skit
    err = plan_mod.check(p, tmp_path, wajib_konsep=True)[0]
    assert any("tema 'galon_kosong' sudah dipakai" in e for e in err), err


def test_cepot_diberi_tahu_dan_ditolak_bila_menyelipkan_tema_terkunci(root):
    kamus(root)
    papan(root, "2026-W49", [naskah_galon()])
    m = masukan(id="T49-09")
    assert "## TEMA TERKUNCI" in k.bangun_konteks(m, root)
    d = baik(id="T49-09")
    d["struktur"][1]["teks_layar"] = "Galon ini kosong terus"
    assert any("tema 'galon kosong'" in e for e in k.validasi_bisnis(k.KreatifOutput(**d), m, root))


def test_tema_yang_diminta_tugas_tidak_ditolak_tetapi_dicatat(root):
    kamus(root)
    papan(root, "2026-W49", [naskah_galon()])
    m = masukan(id="T49-09", judul_kerja="Cerita galon kosong di kosan")
    d = baik(id="T49-09")
    d["struktur"][1]["teks_layar"] = "Galon ini kosong terus"
    out = k.KreatifOutput(**d)
    assert not any("tema" in e for e in k.validasi_bisnis(out, m, root))
    k.catat_tema(out, m, root)
    assert "galon_kosong" in out.tema and any("sudah dipakai" in c.teks for c in out.catatan_operator)


def test_qa_menolak_cerita_tidak_utuh(tmp_path):
    sb, _ = test_qa.sandbox(tmp_path)
    c = test_qa.client(tmp_path, test_qa.BAGUS, test_qa.BAGUS, test_qa.BAGUS)
    c_utuh = test_qa.client(tmp_path, *[{"masalah": ["punchline tidak nyambung dengan awal cerita"]}] * 3)
    rep = qa.jalankan(test_qa.masukan(), test_qa.konten(), c, sb, client_utuh=c_utuh)
    assert not rep.lolos and any("cerita tidak utuh" in x for x in rep.masalah)


def claude_palsu(jawab, panggilan, kode=0):
    def jalankan(cmd, **kw):
        panggilan.append((cmd, kw))
        return SimpleNamespace(stdout=json.dumps({"result": jawab, "is_error": kode != 0}), stderr="", returncode=kode)

    return jalankan


def test_penilai_claude_tanpa_alat_tanpa_kunci_dan_sekali_per_konten(tmp_path, monkeypatch):
    monkeypatch.setattr(penilai_claude.shutil, "which", lambda _: "claude")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "rahasia")
    panggilan = []
    p = penilai_claude.PenilaiClaude(None, tmp_path, claude_palsu('{"masalah": ["CTA lepas"]}', panggilan))
    msgs = [{"role": "system", "content": "nilai"}, {"role": "user", "content": "konten"}]
    assert p.complete(msgs) == p.complete(msgs) and len(panggilan) == 1             # kedua kali dari cache
    cmd, kw = panggilan[0]
    assert cmd[cmd.index("--tools") + 1] == "" and "--allowedTools" not in cmd
    assert "ANTHROPIC_API_KEY" not in kw["env"] and "konten" in kw["input"]


@pytest.mark.parametrize("jawab, kode", [("You've hit your 5-hour limit · resets 5:10pm", 1), ("maaf, tidak bisa", 0)])
def test_penilai_claude_gagal_memakai_cadangan(tmp_path, monkeypatch, jawab, kode):
    monkeypatch.setattr(penilai_claude.shutil, "which", lambda _: "claude")
    cadangan = SimpleNamespace(complete=lambda m: '{"masalah": []}')
    p = penilai_claude.PenilaiClaude(cadangan, tmp_path, claude_palsu(jawab, [], kode))
    assert p.complete([{"role": "user", "content": "x"}]) == '{"masalah": []}'
    assert not (tmp_path / "data" / "cache").exists()                               # vonis cadangan tidak dibekukan


def test_penilai_bisa_dimatikan(monkeypatch):
    c = object()
    assert penilai_claude.penilai(c) is c and penilai_claude.penilai(None) is None
    monkeypatch.setenv("QA_UTUH", "claude")
    assert isinstance(penilai_claude.penilai(c), penilai_claude.PenilaiClaude)


def test_qa_program_menolak_dialog_putus(tmp_path):
    sb, _ = test_qa.sandbox(tmp_path)
    out = test_qa.konten(**{"struktur.3.teks_layar": "Pewawancara: Temanmu posting apa?"})
    assert "dialog_utuh" in test_qa.gagal(qa.cek_naskah(out, test_qa.masukan(), sb))


def test_naskah_setia_konsep_tanpa_pewawancara_tambahan():
    """Kasus T53-05: konsep chat dua sahabat menjadi wawancara."""
    konsep = {"format_cerita": "adegan dialog dua orang", "ide": "dua sahabat membandingkan resolusi lewat chat",
              "punchline": "yang satu masih di kasur, yang lain sudah di atas motor",
              "adegan": ["tokoh kedua melambai dari atas motor dengan helm terpasang"]}
    d = {"hook": "Resolusiku cuma satu baris", "caption": "c", "cta": "Tag temen kamu", "struktur": [
        {"urutan": 1, "peran": "isi", "teks_layar": "Pewawancara: Resolusi tahun baru apa?"},
        {"urutan": 2, "peran": "bukti", "teks_layar": "Bonus 2 helm untukmu"}]}
    err = " | ".join(keutuhan.setia_konsep(d, konsep))
    assert "pewawancara" in err
    d["struktur"] = [{"urutan": 1, "peran": "isi", "teks_layar": "Teman: Daftarku panjang."},
                     {"urutan": 2, "peran": "bukti", "teks_layar": "Dia masih di kasur, aku sudah di motor"}]
    assert keutuhan.setia_konsep(d, konsep) == []
    assert keutuhan.setia_konsep(d, None) == []                                     # tanpa konsep: tidak diperiksa
