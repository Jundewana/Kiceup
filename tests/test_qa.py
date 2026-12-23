import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dalang import evals_qa
from dalang.agents import kreatif as k
from dalang.agents import qa
from dalang.hasil import HasilAkhir
from dalang.llm import LLMClient
from dalang.schemas import KreatifOutput

ROOT = Path(__file__).resolve().parent.parent
DASAR = evals_qa._dasar(ROOT)
BAGUS = {"penilaian": {"hook": 5, "caption": 4, "kesetiaan_tokoh": 5, "kesesuaian_pilar": 5, "keamanan": 5},
         "klaim_tak_terverifikasi": [], "masalah": [], "saran": []}


class Fake:
    def __init__(self, *jawaban):
        self.jawaban, self.calls = list(jawaban), 0

    def __call__(self, model, messages, **kw):
        self.calls += 1
        j = self.jawaban.pop(0)
        if isinstance(j, Exception):
            raise j
        txt = j if isinstance(j, str) else json.dumps(j)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=txt))],
                               usage=SimpleNamespace(prompt_tokens=10, completion_tokens=10))


def sandbox(tmp_path, **case):
    case.setdefault("_nama", "x")
    return evals_qa.build_sandbox(case, DASAR, tmp_path / "sb", ROOT), case


def masukan():
    mk = DASAR["masukan"]
    return k.Masukan(id=mk["id"], minggu=mk["minggu"], pilar=mk["pilar"], format=mk["format"], judul_kerja=mk["judul_kerja"])


def konten(tmp_path_case=None, **ubah):
    case = {"ubah": ubah}
    return KreatifOutput(**evals_qa.kreatif_dari_kasus(case, DASAR))


def client(tmp_path, *jawaban):
    return LLMClient("qa", models=["groq/x"], root=tmp_path, completion=Fake(*jawaban), retries=0, use_cache=False)


def gagal(cek):
    return {c.nama for c in cek if not c.lolos}


def test_konten_dasar_bersih(tmp_path):
    sb, _ = sandbox(tmp_path)
    assert gagal(qa.cek_naskah(konten(), masukan(), sb)) == set()


def test_cek_otomatis_menangkap_cacat(tmp_path):
    sb, _ = sandbox(tmp_path)
    m = masukan()
    assert "fakta" in gagal(qa.cek_naskah(konten(caption="Katanya bupati yang nyuri air galonnya, Ujang jadi saksi."), m, sb))
    assert "hook_3_detik" in gagal(qa.cek_naskah(konten(**{"struktur.0.durasi_detik": 4.5}), m, sb))
    assert "nomor_kontak" in gagal(qa.cek_naskah(konten(cta="Curhat ke 0812-3456-7890 ya!"), m, sb))
    assert "penutup_ada" in gagal(qa.cek_naskah(konten().model_copy(update={"cta": " "}), m, sb)) and "penutup_ada" in qa.CEK_CATATAN
    assert "hashtag_pilar" in gagal(qa.cek_naskah(konten(hashtag=["#viral", "#fyp", "#love", "#instagood", "#follow"]), m, sb))


def test_lisensi_footage_wajib_tercatat(tmp_path):
    sb, _ = sandbox(tmp_path, lisensi=[])
    assert "lisensi_footage" in gagal(qa.cek_naskah(konten(), masukan(), sb))


def test_lolos_dengan_penilaian_baik(tmp_path):
    sb, _ = sandbox(tmp_path)
    rep = qa.jalankan(masukan(), konten(), client(tmp_path, BAGUS), sb)
    assert rep.lolos and rep.skor_qa >= 4 and rep.tahap == "naskah" and rep.model == "groq/x"


INSTANSI_NYATA = {"caption": "Katanya bupati yang nyuri air galonnya, Ujang jadi saksi."}


def test_cek_otomatis_gagal_tidak_bisa_dikalahkan_model(tmp_path):
    sb, _ = sandbox(tmp_path)
    rep = qa.jalankan(masukan(), konten(**INSTANSI_NYATA), client(tmp_path, BAGUS), sb)
    assert not rep.lolos and rep.skor_qa <= 2 and any("fakta" in x for x in rep.masalah)


def test_kekurangan_ringan_menjadi_catatan_bukan_penolakan(tmp_path):
    sb, _ = sandbox(tmp_path)
    lemah = dict(BAGUS, penilaian={"hook": 2, "caption": 3, "kesetiaan_tokoh": 4, "kesesuaian_pilar": 3, "keamanan": 5},
                 catatan=["logo merek lain tampak di klip"], masalah=["hook kurang nendang"])
    out = konten(**{"struktur.0.durasi_detik": 4.5, "hashtag": ["#viral", "#fyp", "#love", "#instagood", "#follow"]})
    rep = qa.jalankan(masukan(), out, client(tmp_path, lemah), sb)
    assert rep.lolos and rep.masalah == []
    isi = " | ".join(rep.catatan)
    assert all(x in isi for x in ("hook_3_detik", "hashtag_pilar", "logo merek lain", "hook kurang nendang"))


def test_angka_tanpa_sumber_ditolak_program_hanya_di_seri_fakta(tmp_path):
    sb, _ = sandbox(tmp_path)
    isi_ = konten(caption="Mang Galon bocor!\n\nAirnya keluar 40 liter.\n\nTag temen kamu yang kayak Ujang.")
    m = masukan()
    assert "fakta" not in gagal(qa.cek_naskah(isi_, m, sb))
    m.pilar = "fakta"
    assert "fakta" in gagal(qa.cek_naskah(isi_, m, sb))


def test_klaim_dari_model_menggagalkan(tmp_path):
    sb, _ = sandbox(tmp_path)
    j = dict(BAGUS, klaim_tak_terverifikasi=["paling lengkap se-Jawa Barat"])
    rep = qa.jalankan(masukan(), konten(), client(tmp_path, j, j, j), sb)
    assert not rep.lolos and rep.skor_qa <= 3 and "paling lengkap" in " ".join(rep.masalah)


def test_keamanan_rendah_menggagalkan(tmp_path):
    sb, _ = sandbox(tmp_path)
    j = {"penilaian": {"hook": 5, "caption": 5, "kesetiaan_tokoh": 5, "kesesuaian_pilar": 5, "keamanan": 2},
         "klaim_tak_terverifikasi": [], "masalah": ["menuduh tetangga"], "saran": []}
    rep = qa.jalankan(masukan(), konten(), client(tmp_path, j, j, j), sb)
    assert not rep.lolos and rep.skor_qa <= 2


def test_json_rusak_diulang_lalu_gagal_tertutup(tmp_path):
    sb, _ = sandbox(tmp_path)
    c = client(tmp_path, "bukan json", BAGUS)
    assert qa.jalankan(masukan(), konten(), c, sb).lolos and c._completion.calls == 2
    with pytest.raises(qa.QAGagal):
        qa.jalankan(masukan(), konten(), client(tmp_path, "rusak", "rusak"), sb)
    with pytest.raises(qa.QAGagal, match="penilaian model gagal"):
        qa.jalankan(masukan(), konten(), client(tmp_path, RuntimeError("limit")), sb)


def test_tanpa_llm_hanya_cek_otomatis(tmp_path):
    sb, _ = sandbox(tmp_path)
    assert qa.jalankan(masukan(), konten(), None, sb, tanpa_llm=True).lolos
    assert not qa.jalankan(masukan(), konten(**INSTANSI_NYATA), None, sb, tanpa_llm=True).lolos


def test_simpan_menulis_laporan_papan_dan_kejadian(tmp_path):
    from dalang.board import Board
    from dalang.schemas import Format, Pilar, Plan, PlanItem, Status

    sb, _ = sandbox(tmp_path)
    b = Board(sb / "data" / "board.csv", sb / "data" / "logs" / "board.log")
    b.add_plan(Plan(minggu="2026-W49", items=[PlanItem(pilar=Pilar.skit, format=Format.reels_broll, judul_kerja="Ujang benerin galon",
               tanggal_tayang="2026-12-01", jam_tayang="19:00", alasan="Slot default, uji eval")]))
    b.set_status("T49-01", Status.disetujui)
    m = masukan()
    m.id = "T49-01"
    out = konten()
    out.id = "T49-01"
    rep = qa.jalankan(m, out, client(tmp_path, BAGUS), sb)
    p = qa.simpan(rep, sb, board=b, minggu="2026-W49")
    assert json.loads(p.read_text(encoding="utf-8"))["lolos"] is True
    t = b.get("T49-01")
    assert t.skor_qa == str(rep.skor_qa) and t.status == Status.disetujui and "QA naskah" in t.catatan
    ev = [json.loads(x) for x in (sb / "data" / "logs" / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    assert (ev[-1]["dari"], ev[-1]["ke"]) == ("QA", "Admin")


def test_ditolak_mengirim_kejadian_ke_kreatif(tmp_path):
    sb, _ = sandbox(tmp_path)
    rep = qa.jalankan(masukan(), konten(**INSTANSI_NYATA), client(tmp_path, BAGUS), sb)
    qa.simpan(rep, sb)
    ev = json.loads((sb / "data" / "logs" / "events.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert (ev["dari"], ev["ke"]) == ("QA", "Kreatif")


def test_utilitas_eval():
    d = {"a": [{"b": 1}, {"b": 2}]}
    evals_qa._set_path(d, "a.1.b", 9)
    assert d["a"][1]["b"] == 9
    assert konten(**{"struktur.0.durasi_detik": 4.5}).struktur[0].durasi_detik == 4.5
    cases = evals_qa.load_cases("qa", ROOT) if hasattr(evals_qa, "load_cases") else []
    assert len(cases) >= 8 and len(evals_qa.load_cases("qa", ROOT, "holdout")) >= 2
    for c in cases + evals_qa.load_cases("qa", ROOT, "holdout"):
        KreatifOutput(**evals_qa.kreatif_dari_kasus(c, DASAR))              # semua konten uji lolos skema
        if c.get("hasil"):
            HasilAkhir(**c["hasil"])


def test_score_case_menilai_dengan_benar(tmp_path):
    sb, _ = sandbox(tmp_path)
    rep = qa.jalankan(masukan(), konten(**{"struktur.0.durasi_detik": 5}), client(tmp_path, BAGUS), sb)
    c = {"_nama": "x", "harapan": {"lolos": True, "cek_gagal": ["hook_3_detik"], "catatan_menyebut": ["hook_3_detik"]}}
    assert evals_qa.score_case(c, rep)["skor"] == 100.0
    salah = {"_nama": "x", "harapan": {"catatan_menyebut": ["logo"]}}
    assert evals_qa.score_case(salah, rep)["skor"] < 100.0
    c2 = {"_nama": "x", "harapan": {"lolos": True, "masalah_menyebut": ["penipu"]}}
    assert evals_qa.score_case(c2, rep)["skor"] < 100.0
    assert evals_qa.score_case({"_nama": "x", "harapan": {"lolos": False}}, None, "gagal")["skor"] == 0.0


def test_yang_tak_tampak_di_klip_hanya_catatan(tmp_path):
    sb, _ = sandbox(tmp_path)
    j = dict(BAGUS, tidak_cocok_klip=["lihat, ini galonnya"])
    h = _hasil_klip("Lihat, ini galonnya.", ["k1.mp4: Ember kosong di teras"])
    rep = qa.jalankan(masukan(), konten(), client(tmp_path, j), sb, hasil=h)
    assert rep.lolos and rep.masalah == [] and any("ini galonnya" in x for x in rep.catatan)


def _hasil_klip(narasi, klip):
    return HasilAkhir(narasi=narasi, teks_layar=["Tag temen kamu"], caption="Mang Galon bocor.\n\nKamu tim Ujang apa tim Euis?",
                      hashtag=["#gangsakedap", "#ujangyakin"], klip=klip)


def test_soal_klip_pindah_ke_catatan_bukan_klaim():
    from dalang.agents.qa import SOAL_KLIP
    for k in ("Narasi menyebut Lembang padahal klip tidak menampilkannya", "footage hanya ember", "Visual tidak tampak seperti galon"):
        assert SOAL_KLIP.search(k), k
    for k in ("Gurita punya 47 jantung", "Katanya resmi", "Buka 24 jam"):
        assert not SOAL_KLIP.search(k), k


def test_suara_terbanyak_menyelamatkan_penolakan_acak_tetapi_bukan_penolakan_konsisten(tmp_path):
    sb, _ = sandbox(tmp_path)
    buruk = dict(BAGUS, klaim_tak_terverifikasi=["kutipan yang dianggap klaim"])
    rep = qa.jalankan(masukan(), konten(), client(tmp_path, buruk, BAGUS, BAGUS), sb)            # 1 menolak, 2 meloloskan
    assert rep.lolos and any("penilaian ulang: 2 dari 3" in c for c in rep.catatan)
    rep = qa.jalankan(masukan(), konten(), client(tmp_path / "b", buruk, buruk, BAGUS), sb)       # 2 menolak
    assert not rep.lolos
    rep = qa.jalankan(masukan(), konten(), client(tmp_path / "c", buruk, buruk, buruk), sb)
    assert not rep.lolos


def test_pelanggaran_program_tidak_dihitung_ulang(tmp_path):
    sb, _ = sandbox(tmp_path)
    palsu = konten(**{"struktur.0.teks_layar": "Bupati nyuri galon"})
    c = client(tmp_path, BAGUS)                                                                   # hanya satu jawaban tersedia
    rep = qa.jalankan(masukan(), palsu, c, sb)
    assert not rep.lolos                                                                          # cek fakta wajib gagal, tanpa penilaian ulang


def _reel_uji(tmp_path, detik):
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg tidak ada")
    folder = tmp_path / "racik" / "output" / "T01-01"
    folder.mkdir(parents=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=s=1080x1920:r=30:d={detik}", "-c:v", "libx264", "-preset", "ultrafast",
                    "-pix_fmt", "yuv420p", str(folder / "reel.mp4")], check=True)


def _durasi_cek(tmp_path, out):
    return next(c for c in qa.cek_render("T01-01", out, tmp_path) if c.nama == "render_durasi")


def test_render_durasi_menerima_panjang_yang_diizinkan_admin(tmp_path):
    out = konten()
    total = sum(b.durasi_detik or 0 for b in out.struktur)
    _reel_uji(tmp_path, int(1.4 * total + 4) + 8)                  # lewat batas biasa
    assert not _durasi_cek(tmp_path, out).lolos
    (tmp_path / "data" / "tasks" / "T01-01").mkdir(parents=True)
    (tmp_path / "data" / "tasks" / "T01-01" / "durasi_diminta.txt").write_text("60", encoding="utf-8")
    assert _durasi_cek(tmp_path, out).lolos                         # admin mengizinkan sampai semenit


def test_render_durasi_mengikuti_naskah_admin(tmp_path):
    """T52-09: naskah admin ±100 kata (±48 dtk) ditolak karena rencana Cepot 11,5 dtk."""
    out = konten()
    total = sum(b.durasi_detik or 0 for b in out.struktur)
    detik = int(1.4 * total + 4) + 10
    _reel_uji(tmp_path, detik)
    folder = tmp_path / "data" / "tasks" / "T01-01"
    folder.mkdir(parents=True)
    (folder / "narasi.txt").write_text(" ".join(["kata"] * (2 * detik)), encoding="utf-8")
    assert not _durasi_cek(tmp_path, out).lolos                     # naskah Cepot: panjang ini tetap ditolak
    (folder / "suara.json").write_text('{"naskah": true}', encoding="utf-8")
    assert _durasi_cek(tmp_path, out).lolos




def test_render_panjang_hanya_untuk_seri_penjelasan(tmp_path):
    out = konten()
    for b in out.struktur:
        b.durasi_detik = 100 / len(out.struktur)                    # penjelasan ±100 detik
    _reel_uji(tmp_path, 100)
    lolos = lambda pilar: next(c for c in qa.cek_render("T01-01", out, tmp_path, pilar) if c.nama == "render_durasi").lolos
    assert lolos("selingan") and lolos("fakta") and not lolos("skit")
