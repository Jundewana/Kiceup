"""Tahap 2: 4 kandidat konsep per slot video (Kresna), dan Cepot menulis hanya dari konsep terpilih."""

import pytest
from test_kreatif import baik, client, masukan, root  # noqa: F401  (root = fixture)
from test_plan import siapkan, tujuh
from test_riwayat import isi, papan

from dalang import plan as plan_mod
from dalang.agents import kreatif as k
from dalang.schemas import IdeSlot, PlanItem


def kon(hook, cerita="drama", **kw):
    d = {"format_cerita": cerita, "persona": "mahasiswa perantau", "emosi": "malu-malu", "ide": f"Cerita tentang {hook} yang berujung kocak",
         "hook": hook, "punchline": "Ternyata kuncinya di saku sendiri", "adegan": ["motor terparkir", "orang memakai helm"],
         "skor_kebaruan": 4, "skor_footage": 4, "tema": hook.rstrip("?"), "lucu": True}
    d.update(kw)
    return d


def slot(awalan="Kunci", **kw):
    d = {"kandidat": [kon(f"{awalan} motor mana?"), kon(f"{awalan} ditinggal teman?", "dialog"), kon(f"{awalan} salah jemput?", "pov"),
                      kon(f"{awalan} jaket basah?", "pengakuan")], "terpilih": 0, "cadangan": 1}
    d.update(kw)
    return d


@pytest.mark.parametrize("ubah", [dict(kandidat=[kon("Satu saja?")]), dict(cadangan=0), dict(terpilih=4)])
def test_slot_harus_empat_kandidat_dengan_pilihan_dan_cadangan_berbeda(ubah):
    IdeSlot(**slot())
    with pytest.raises(ValueError):
        IdeSlot(**slot(**ubah))


def rencana(tmp_path, konsep_per_video=True, **ubah):
    items = tujuh()
    items[6]["pendek"] = True                      # hari kedua video: slot siangnya pendek
    if konsep_per_video:
        for it, awalan in zip(items, ["Kunci", "Dompet", "Sandal", "Payung", "Charger", "Sarung", "Termos"]):
            it["konsep"] = slot(awalan)
    for i, k_ in ubah.items():
        items[int(i[1:])]["konsep"] = k_
    return siapkan(tmp_path, items)


def test_plan_cek_menuntut_konsep_untuk_semua_slot_hanya_bila_diminta(tmp_path):
    p = rencana(tmp_path, konsep_per_video=False)
    assert plan_mod.check(p, tmp_path)[0] == []
    assert any("konsep" in e for e in plan_mod.check(p, tmp_path, wajib_konsep=True)[0])
    assert plan_mod.check(rencana(tmp_path / "b"), tmp_path / "b", wajib_konsep=True)[0] == []


def test_konsep_dengan_hook_lama_kembar_atau_klaim_ditolak(tmp_path):
    lama = slot()
    lama["kandidat"][0] = kon("Tenang, saya yakin.")                                     # ada di bank pola hook
    kembar = slot("Dompet")
    kembar["kandidat"] = [kon("Dompet motor mana?"), kon("Dompet motor mana?"), kon("A?"), kon("B?")]
    klaim = slot("Sandal")
    klaim["kandidat"][0] = kon("Bupati numpang mandi?")
    satu_jenis = slot("Payung")
    for x in satu_jenis["kandidat"]:
        x["format_cerita"] = "drama"
    for nama, isi_, kata in (("a", lama, "sudah pernah"), ("b", kembar, "kembar"), ("c", klaim, "Bupati"), ("d", satu_jenis, "format cerita")):
        root_ = tmp_path / nama
        p = rencana(root_, _0=isi_)
        (root_ / "config").mkdir(exist_ok=True)
        (root_ / "config" / "hooks.yaml").write_text("skit:\n  - {type: pertanyaan, text: 'Tenang, saya yakin.'}\n", encoding="utf-8")
        assert any(kata in e for e in plan_mod.check(p, root_, wajib_konsep=True)[0]), nama


def test_cepot_menulis_dari_konsep_tanpa_bank_pola_hook(root):
    m = masukan(konsep=kon("Kunci motor mana?"))
    ctx = k.bangun_konteks(m, root)
    assert "## KONSEP TERPILIH" in ctx and "Ternyata kuncinya di saku sendiri" in ctx and "## POLA HOOK" not in ctx


def test_dengan_konsep_hook_lama_ditolak(root):
    papan(root, "2026-W49", [isi(hook="Bengong di peron?")])
    m = masukan(id="T49-09", konsep=kon("Bengong di peron?"))
    err = " | ".join(k.validasi_bisnis(k.KreatifOutput(**baik(id="T49-09", hook="Bengong di peron?")), m, root))
    assert "hook baru" in err


def test_konsep_cadangan_dipakai_bila_konsep_terpilih_gagal(root):
    buruk = baik(hook="Kunci motor mana?", cta="Chat 0812-0000-1111 sekarang!")
    bagus = baik(hook="Salah jemput orang?", caption="Salah jemput orang?\n\nMalunya sampai rumah.\n\nKamu tim Ujang apa tim Euis?")
    bagus["struktur"][1]["teks_layar"] = "Malu sampai ubun-ubun"
    m = masukan(konsep=kon("Kunci motor mana?"), konsep_cadangan=kon("Salah jemput orang?", "pov"))
    c = client(root, buruk, buruk, buruk, bagus)
    out, percobaan = k.jalankan(m, c, root)
    assert out.hook == "Salah jemput orang?" and percobaan == 4
    assert "Salah jemput orang?" in c._completion.calls[3][1][1]["content"]
    assert any("cadangan" in x.teks for x in out.catatan_operator)


def _err(root, **kw):
    return " | ".join(k.validasi_bisnis(k.KreatifOutput(**baik(**kw)), masukan(), root))


def test_logat_sunda_sebatas_bumbu(root):
    lima = "Mang Galon bocor!\n\nAduh euy, kumaha atuh, galonna mah bocor pisan.\n\nKamu tim Ujang apa tim Euis?"
    empat = "Mang Galon bocor!\n\nAduh euy, kumaha atuh, galonna mah bocor.\n\nKamu tim Ujang apa tim Euis?"
    assert "Sunda" in _err(root, caption=lima) and "Sunda" not in _err(root, caption=empat)


def test_baris_layar_yang_mengulang_baris_lain_ditolak(root):
    d = baik()
    d["struktur"][0]["teks_layar"] = "Padahal bapak baru nyari kunci motor"
    d["struktur"][1]["teks_layar"] = "Otw bapak artinya baru nyari kunci motor"
    assert "mengulang" in " | ".join(k.validasi_bisnis(k.KreatifOutput(**d), masukan(), root))
    assert "mengulang" not in _err(root)


def test_eval_diulang_melaporkan_rata_rata_dan_rentang_tanpa_cache(monkeypatch):
    from dalang import evals_kreatif

    skor, panggilan = iter([70.0, 80.0, 75.0]), []

    def palsu(label, **kw):
        panggilan.append((label, kw["tanpa_cache"]))
        return {"skor_rata": next(skor), "hasil": []}

    monkeypatch.setattr(evals_kreatif, "run", palsu)
    h = evals_kreatif.run_ulang("v6", 3, holdout=True)
    assert (h["rata"], h["terendah"], h["tertinggi"]) == (75.0, 70.0, 80.0)
    assert panggilan == [("v6-u1", True), ("v6-u2", True), ("v6-u3", True)]


def test_konsep_terbaca_dari_rencana_lewat_papan():
    it = PlanItem(pilar="skit", format="reels_broll", judul_kerja="Drama kunci", tanggal_tayang="2026-12-07", jam_tayang="19:00",
                  alasan="Slot default uji", konsep=slot())
    assert it.konsep.kandidat[it.konsep.terpilih].hook == "Kunci motor mana?"


# ---------------------------------------------------------------- tahap 3: pinjam pola tren brief
def _slot_pola(awalan, n_pola, rujukan="hook_naik.0"):
    s = slot(awalan)
    for kand in s["kandidat"][:n_pola]:
        kand["pola"] = [rujukan]
        kand["pola_cara"] = "meminjam pembuka kejadian kecil tanpa penjelasan lalu dibelokkan"
    return s


def test_pola_tidak_wajib_bila_rencana_tidak_memakainya(tmp_path, monkeypatch):
    monkeypatch.setattr(plan_mod, "pola_tersedia", lambda minggu, root=None: ["hook_naik.0"])
    assert plan_mod.cek_pola(rencana(tmp_path), tmp_path) == []


def test_pola_dipakai_maka_tiap_slot_butuh_dua_kandidat(tmp_path, monkeypatch):
    monkeypatch.setattr(plan_mod, "pola_tersedia", lambda minggu, root=None: ["hook_naik.0"])
    p = rencana(tmp_path, _0=_slot_pola("Kunci", 2), _1=_slot_pola("Dompet", 1))
    galat = plan_mod.cek_pola(p, tmp_path)
    assert any("item 1" in e and "minimal 2" in e for e in galat) and not any("item 0" in e for e in galat)
    assert any("item 2" in e for e in galat)                       # slot tanpa pola sama sekali ikut ditagih


def test_rujukan_pola_harus_ada_di_brief_dan_bercara(tmp_path, monkeypatch):
    monkeypatch.setattr(plan_mod, "pola_tersedia", lambda minggu, root=None: ["hook_naik.0"])
    palsu = _slot_pola("Kunci", 2, rujukan="hook_naik.7")
    tanpa_cara = _slot_pola("Dompet", 2)
    for kand in tanpa_cara["kandidat"][:2]:
        kand["pola_cara"] = "pendek"
    galat = plan_mod.cek_pola(rencana(tmp_path, _0=palsu, _1=tanpa_cara), tmp_path)
    assert any("hook_naik.7" in e and "tidak ada di brief" in e for e in galat)
    assert any("pola_cara" in e for e in galat)


def test_brief_tanpa_pola_tidak_menagih_apa_pun(tmp_path, monkeypatch):
    monkeypatch.setattr(plan_mod, "pola_tersedia", lambda minggu, root=None: [])
    p = rencana(tmp_path, _0=_slot_pola("Kunci", 2))
    assert not any("minimal" in e for e in plan_mod.cek_pola(p, tmp_path))
