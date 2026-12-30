import json
from types import SimpleNamespace

import pytest
import yaml

from dalang import llm
from dalang.agents import kreatif as k
from dalang.llm import LLMClient, LLMError
from dalang.schemas import KreatifOutput

AKUN = {"nama_akun": "Gang Sakedap", "company_name": "Gang Sakedap", "instagram": {"main": "@gangsakedap"},
        "konsep": "Gang kecil fiksi", "default_cta": {"skit": "Tag temen kamu yang kayak Ujang."}}
TOKOH = {"tokoh": [{"nama": "Ujang Yakin", "status": "aktif", "sifat": "pede", "visual": "jambul"},
                   {"nama": "Bi Kasbon", "status": "nanti", "sifat": "tahu gosip", "visual": "daster"}]}
PILLARS = {"skit": {"goal": "ditonton habis", "audience": ["anak kos"], "narrative": ["hook", "cta"], "hashtags": ["#gangsakedap", "#ujangyakin"]}}
HOOKS = {"skit": [{"type": "dialog", "text": "Tenang, saya yakin."}, {"type": "kejadian", "text": "Uang kos [HARGA] ribu"}]}


def baik(**kw):
    d = {"id": "T49-01", "format": "reels_broll", "hook": "Mang Galon bocor!",
         "struktur": [{"urutan": 1, "peran": "hook", "teks_layar": "MANG GALON BOCOR!", "visual": "air menetes dari galon", "durasi_detik": 2.5},
                      {"urutan": 2, "peran": "isi", "teks_layar": "Ujang datang bawa lakban", "visual": "Ujang berlari", "durasi_detik": 3},
                      {"urutan": 3, "peran": "cta", "teks_layar": "Tag temen kamu", "visual": "Euis menghela napas", "durasi_detik": 3}],
         "naskah_bicara": None,
         "caption": "Mang Galon bocor!\n\nUjang yakin bisa benerin, Euis sudah siap ember.\n\nKamu tim Ujang apa tim Euis?",
         "hashtag": ["#gangsakedap", "#ujangyakin", "#anakkos", "#skitreceh", "#manggalon"],
         "cta": "Kamu tim Ujang apa tim Euis?", "daftar_footage_dicari": [], "catatan_operator": []}
    d.update(kw)
    return d


@pytest.fixture
def root(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "prompts").mkdir()
    (tmp_path / "footage").mkdir()
    (tmp_path / "config" / "akun.yaml").write_text(yaml.safe_dump(AKUN), encoding="utf-8")
    (tmp_path / "config" / "tokoh.yaml").write_text(yaml.safe_dump(TOKOH), encoding="utf-8")
    (tmp_path / "config" / "pillars.yaml").write_text(yaml.safe_dump(PILLARS), encoding="utf-8")
    (tmp_path / "config" / "hooks.yaml").write_text(yaml.safe_dump(HOOKS), encoding="utf-8")
    (tmp_path / "prompts" / "kreatif.md").write_text("PROMPT SISTEM", encoding="utf-8")
    rows = ["file,deskripsi,tag,durasi_detik,orientasi"] + [f"r{i}.mp4,galon di kosan,skit,10,9:16" for i in range(3)]
    (tmp_path / "footage" / "INDEX.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return tmp_path


def masukan(**kw):
    d = dict(id="T49-01", minggu="2026-W49", pilar="skit", format="reels_broll", judul_kerja="Ujang benerin galon", alasan="Slot default")
    d.update(kw)
    return k.Masukan(**d)


class Fake:
    """completion litellm palsu: mengembalikan jawaban berurutan."""

    def __init__(self, *jawaban):
        self.jawaban, self.calls = list(jawaban), []

    def __call__(self, model, messages, **kw):
        self.calls.append((model, messages))
        j = self.jawaban.pop(0)
        if isinstance(j, Exception):
            raise j
        txt = j if isinstance(j, str) else json.dumps(j, ensure_ascii=False)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=txt))],
                               usage=SimpleNamespace(prompt_tokens=100, completion_tokens=50))


def client(root, *jawaban, models=("m1",), use_cache=False, **kw):
    return LLMClient("kreatif", models=list(models), root=root, completion=Fake(*jawaban), retries=0, use_cache=use_cache, **kw)


def test_konteks_memuat_kanon_tanpa_pola_berplaceholder(root):
    ctx = k.bangun_konteks(masukan(), root)
    profil = ctx.split("## PROFIL AKUN")[1].split("## PILAR")[0]
    assert "Ujang Yakin" in profil and "Kontak: TIDAK ADA" in profil
    assert "Tenang, saya yakin." in ctx and "[HARGA]" not in ctx


def test_tokoh_yang_belum_waktunya_tidak_diperlihatkan(root):
    assert "Bi Kasbon" not in k.bangun_konteks(masukan(), root)


def test_seri_fakta_hanya_ditawari_fakta_bersumber(root):
    assert "BELUM ADA" in k.bangun_konteks(masukan(pilar="fakta"), root)
    (root / "config" / "fakta.yaml").write_text(yaml.safe_dump({"terverifikasi": [
        {"teks": "Gurita punya 3 jantung.", "sumber": "https://contoh.id/a"}, {"teks": "Tanpa sumber."}]}), encoding="utf-8")
    ctx = k.bangun_konteks(masukan(pilar="fakta"), root)
    assert "Gurita punya 3 jantung" in ctx and "Tanpa sumber." not in ctx


def test_lolos_percobaan_pertama(root):
    out, n = k.jalankan(masukan(), client(root, baik()), root)
    assert n == 1 and isinstance(out, KreatifOutput)


def test_jawaban_dibungkus_markdown_diterima(root):
    out, _ = k.jalankan(masukan(), client(root, "Ini hasilnya:\n```json\n" + json.dumps(baik()) + "\n```"), root)
    assert out.id == "T49-01"


JELEK = "Mang Galon bocor!\n\nKatanya bupati yang nyuri airnya, Ujang saksinya.\n\nKamu tim Ujang apa tim Euis?"


def test_instansi_nyata_ditolak_lalu_diperbaiki(root):
    c = client(root, baik(caption=JELEK), baik())
    out, n = k.jalankan(masukan(), c, root)
    assert n == 2
    umpan_balik = c._completion.calls[1][1][-1]["content"]
    assert "bupati" in umpan_balik and "ditolak validator" in umpan_balik


def test_gagal_setelah_tiga_percobaan(root):
    jelek = baik(caption=JELEK)
    with pytest.raises(k.KreatifGagal) as e:
        k.jalankan(masukan(), client(root, jelek, jelek, jelek), root)
    assert any("instansi" in m for m in e.value.masalah)


def test_angka_tanpa_sumber_ditolak_hanya_di_seri_fakta(root):
    d = k.KreatifOutput(**baik(caption="Mang Galon bocor!\n\nAirnya keluar 40 liter semalam.\n\nKamu tim Ujang apa tim Euis?"))
    assert not any("angka" in e for e in k.validasi_bisnis(d, masukan(), root))
    assert any("angka tanpa sumber" in e for e in k.validasi_bisnis(d, masukan(pilar="fakta"), root))


def test_nomor_telepon_apa_pun_ditolak(root):
    jelek = baik(cta="Hubungi 0812-3456-7890 sekarang!")
    with pytest.raises(k.KreatifGagal) as e:
        k.jalankan(masukan(), client(root, jelek, jelek, jelek), root)
    assert any("nomor telepon" in m for m in e.value.masalah)


def test_hook_dan_hashtag_dan_struktur_divalidasi(root):
    for bad in (baik(hook="Galon ini bocor terus dari semalam sampai pagi"), baik(hashtag=["galon"] * 5),
                baik(struktur=[{"urutan": 1, "peran": "isi", "teks_layar": "x teks", "visual": "visual apa saja"}]),
                baik(naskah_bicara="teks bicara tidak boleh ada di reels_broll")):
        with pytest.raises(k.KreatifGagal):
            k.jalankan(masukan(), client(root, bad, bad, bad), root)


def test_reels_bicara_wajib_naskah(root):
    m = masukan(format="reels_bicara")
    with pytest.raises(k.KreatifGagal):
        k.jalankan(m, client(root, baik(format="reels_bicara"), baik(format="reels_bicara"), baik(format="reels_bicara")), root)
    naskah = " ".join(["kata"] * 40)
    out, _ = k.jalankan(m, client(root, baik(format="reels_bicara", naskah_bicara=naskah, daftar_footage_dicari=[
        {"kata_kunci_en": ["man talking"], "durasi_detik": 30, "orientasi": "9:16", "jumlah_klip": 2}])), root)
    assert out.naskah_bicara


def test_footage_kurang_wajib_daftar_dicari(root):
    (root / "footage" / "INDEX.csv").write_text("file,deskripsi,tag,durasi_detik,orientasi\n", encoding="utf-8")
    with pytest.raises(k.KreatifGagal) as e:
        k.jalankan(masukan(), client(root, baik(), baik(), baik()), root)
    assert any("daftar_footage_dicari kosong" in m for m in e.value.masalah)
    d = baik(daftar_footage_dicari=[{"kata_kunci_en": ["leaking water gallon"], "durasi_detik": 10, "orientasi": "9:16", "jumlah_klip": 4}])
    assert k.jalankan(masukan(), client(root, d), root)[1] == 1


def test_simpan_dan_kejadian(root):
    out, _ = k.jalankan(masukan(), client(root, baik()), root)
    p = k.simpan(out, masukan(), root)
    assert json.loads(p.read_text(encoding="utf-8"))["id"] == "T49-01"
    ev = [json.loads(x) for x in (root / "data" / "logs" / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    assert (ev[0]["dari"], ev[0]["ke"]) == ("Kreatif", "QA")            # naskah diperiksa dulu, baru ke Nakula


def test_llm_cache_fallback_dan_biaya(root):
    f = Fake(RuntimeError("limit"), baik())
    c = LLMClient("kreatif", models=["utama", "cadangan"], root=root, completion=f, retries=0)
    t = c.complete([{"role": "user", "content": "x"}])
    assert c.last_model == "cadangan" and json.loads(t)["id"] == "T49-01"
    c2 = LLMClient("kreatif", models=["utama", "cadangan"], root=root, completion=Fake(), retries=0)
    assert c2.complete([{"role": "user", "content": "x"}]) == t            # dari cache; Fake kosong tidak dipanggil
    rows = (root / "data" / "logs" / "cost.csv").read_text(encoding="utf-8").splitlines()
    assert rows[0].startswith("waktu,agen,model") and len(rows) == 3 and rows[-1].endswith(",1")


def test_llm_semua_gagal_dan_tanpa_kebocoran_kunci(root):
    c = LLMClient("kreatif", models=["a"], root=root, completion=Fake(RuntimeError("401 key=SECRET123 salah")), retries=0)
    with pytest.raises(LLMError) as e:
        c.complete([{"role": "user", "content": "y"}])
    assert "SECRET123" not in str(e.value)
    assert LLMClient("kreatif", models=["a"], root=root, dry_run=True).models == ["a"]
    with pytest.raises(LLMError, match="dry-run"):
        LLMClient("kreatif", models=["a"], root=root, dry_run=True).complete([])


def test_hook_lebih_3_detik_dan_baris_pertama_panjang_ditolak(root):
    lambat = baik(struktur=[{"urutan": 1, "peran": "hook", "teks_layar": "MANG GALON BOCOR!", "visual": "motor di jalan", "durasi_detik": 4.0},
                            {"urutan": 2, "peran": "cta", "teks_layar": "Tag temen kamu", "visual": "Euis menghela napas", "durasi_detik": 3}])
    with pytest.raises(k.KreatifGagal) as e:
        k.jalankan(masukan(), client(root, lambat, lambat, lambat), root)
    assert any("≤ 3,0 detik" in m for m in e.value.masalah)
    panjang = baik(caption="Mang Galon bocor " + "dan Ujang masih yakin bisa " * 6 + "\n\nKamu tim Ujang apa tim Euis?")
    with pytest.raises(k.KreatifGagal) as e2:
        k.jalankan(masukan(), client(root, panjang, panjang, panjang), root)
    assert any("baris pertama" in m for m in e2.value.masalah)


def test_catatan_revisi_qa_masuk_konteks(root):
    m = masukan(revisi=["fakta: klaim 'terawat' tidak tercantum", "saran QA: hapus kata terawat"])
    ctx = k.bangun_konteks(m, root)
    assert "REVISI DARI QA" in ctx and "terawat" in ctx
    assert "REVISI DARI QA" not in k.bangun_konteks(masukan(), root)


def test_extract_json_rusak():
    with pytest.raises(LLMError):
        llm.extract_json("tidak ada json di sini")
    with pytest.raises(LLMError):
        llm.extract_json("{rusak: }")


def test_video_pendek_dibatasi_dua_puluh_detik(root):
    data = baik()
    data["struktur"][-1]["durasi_detik"] = 20
    out = k.KreatifOutput(**data)
    assert "## VIDEO PENDEK" in k.bangun_konteks(masukan(pendek=True), root) and "## VIDEO PENDEK" not in k.bangun_konteks(masukan(), root)
    assert any("video pendek paling panjang 20" in e for e in k.validasi_bisnis(out, masukan(pendek=True), root))
    assert not any("total durasi" in e for e in k.validasi_bisnis(out, masukan(), root))
