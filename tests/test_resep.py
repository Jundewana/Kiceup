"""Resep edit: struktur resep, pemilihan, larangan berturut-turut di rencana, pencatat skill terpakai, metrik keragaman."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from dalang import keragaman, plan as plan_mod, resep, skill_terpakai
from dalang.schemas import Format, Pilar, Plan, PlanItem

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ["buat_video", "buat_video_footage", "revisi", "revisi_footage"]


def test_resep_repo_lolos_pemeriksaan():
    assert resep.periksa(ROOT) == []


def test_resep_beragam_basisnya():
    rs = resep.semua(ROOT)
    assert len(rs) >= 5
    dasar = [r["basis"] for r in rs.values()]
    assert dasar.count("footage") >= 2 and dasar.count("podcast") >= 1 and "animasi" in dasar
    # keputusan operator 15 Des 2026: tidak ada komponen yang diwajibkan; hanya saran
    assert all("komponen_wajib" not in r and "komponen_unik" not in r for r in rs.values())


def test_contoh_resep_adalah_berkas_nyata_dari_skill():
    for n, r in resep.semua(ROOT).items():
        for c in r["contoh"]:
            assert (ROOT / c["berkas"]).is_file(), (n, c["berkas"])
            assert ".agents/skills/" in c["berkas"] or "racik/" in c["berkas"]


def test_cocok_dan_pilih():
    assert resep.cocok("meme-cepat", "reels_broll", "animasi", ROOT)           # footage tidak untuk cara animasi
    assert resep.cocok("meme-cepat", "reels_broll", "footage", ROOT) == ""
    assert resep.cocok("tutorial-bersih", "carousel", "animasi", ROOT)         # bukan format video
    a = resep.pilih("reels_broll", "animasi", [], ROOT)
    assert resep.pilih("reels_broll", "animasi", [a], ROOT) != a               # tidak sama dengan yang sebelumnya
    assert resep.basis_untuk(None) == {"animasi"}


def test_meme_hanya_untuk_konsep_lucu_dan_klip_cukup():
    assert "lucu" in resep.cocok("meme-cepat", "reels_broll", "footage", ROOT, lucu=False)
    assert "klip" in resep.cocok("meme-cepat", "reels_broll", "footage", ROOT, lucu=True, klip=5)
    assert resep.cocok("meme-cepat", "reels_broll", "footage", ROOT, lucu=True, klip=8) == ""
    assert resep.cocok("berita-lokal", "reels_broll", "footage", ROOT, lucu=False, klip=5) == ""   # resep lain tanpa syarat ini
    assert resep.pilih("reels_broll", "footage", [], ROOT, lucu=False, klip=5) != "meme-cepat"


def test_untuk_mengganti_meme_pada_penawaran_biasa(tmp_path):
    import shutil

    shutil.copytree(ROOT / "racik" / "resep", tmp_path / "racik" / "resep")
    catatan = "[produksi: footage] [resep: meme-cepat]"
    assert resep.untuk("T99-02", tmp_path, catatan, "reels_broll", "footage", [], lucu=True, klip=10) == "meme-cepat"
    n = resep.untuk("T99-02", tmp_path, catatan, "reels_broll", "footage", [], lucu=False, klip=5)   # kasus T03-01
    assert n != "meme-cepat" and not resep.cocok(n, "reels_broll", "footage", tmp_path, lucu=False, klip=5)


def test_tandai_dan_baca_catatan():
    c = resep.tandai("alasan [produksi: footage]", "meme-cepat")
    assert resep.dari_catatan(c) == "meme-cepat" and "[produksi: footage]" in c
    assert resep.dari_catatan(resep.tandai(c, "berita-lokal")) == "berita-lokal"
    assert resep.dari_catatan("tanpa tanda") is None


def test_untuk_memilihkan_dan_menyimpan_untuk_konten_lama(tmp_path):
    (tmp_path / "racik").mkdir()
    import shutil

    shutil.copytree(ROOT / "racik" / "resep", tmp_path / "racik" / "resep")
    n = resep.untuk("T99-01", tmp_path, "tanpa tanda", "reels_broll", "animasi", [], )
    assert (tmp_path / "data" / "tasks" / "T99-01" / "resep.txt").read_text(encoding="utf-8").strip() == n
    assert resep.untuk("T99-01", tmp_path, "tanpa tanda", "reels_broll", "animasi", ["tutorial-bersih"]) == n      # stabil


def test_info_prompt_menyarankan_komponen_tanpa_mewajibkan():
    t = resep.info_prompt("pop-podcast", ROOT)
    assert "CaptionKata" in t and "racik/remotion/.claude/skills/remotion-captions/SKILL.md" in t
    assert "WAJIB" not in t and "SARAN, tidak wajib" in t and "tidak harus memakai komponen kit atau manusia" in t


def test_resep_tanpa_saran_komponen_tetap_valid(tmp_path):
    import shutil

    for bagian in ("resep", "remotion/src/kit", "remotion/src/kit3d", "remotion/src/videos/T53-10", "remotion/.claude"):
        shutil.copytree(ROOT / "racik" / bagian, tmp_path / "racik" / bagian)
    f =tmp_path / "racik" / "resep" / "skit-kartun.yaml"
    f.write_text("\n".join(l for l in f.read_text(encoding="utf-8").splitlines() if not l.startswith("komponen_saran")), encoding="utf-8")
    assert resep.periksa(tmp_path) == [] and "tidak harus" in resep.info_prompt("skit-kartun", tmp_path)


@pytest.mark.parametrize("nama", PROMPTS)
def test_prompt_nakula_memakai_resep(nama):
    t = (ROOT / "prompts" / f"{nama}.md").read_text(encoding="utf-8")
    assert "{resep_info}" in t and "resep_nakula.md" in t and "skill_editing" not in t


@pytest.mark.parametrize("teks", ["Animasi stickman ekspektasi vs kenyataan", "pakai stick man dong", "gaya orang lidi"])
def test_gaya_yang_diminta_dengan_nama_mengalahkan_tag_dan_giliran(tmp_path, teks):
    assert resep.diminta_teks(teks) == "stickman"
    assert resep.untuk("T05-01", ROOT, "[resep: kinetik-tebal]", "reels_broll", "animasi", [], teks=teks) == "stickman"


def test_judul_biasa_tidak_memaksa_resep():
    assert resep.diminta_teks("Kondektur angkot menjelaskan rute") is None


def test_penanda_resep_terakhir_yang_berlaku():
    assert resep.dari_catatan("[resep: kinetik-tebal] direvisi [resep: stickman]") == "stickman"


def _item(fmt, tgl, jam, nama, cara=None):
    return PlanItem(pilar=Pilar.skit, format=fmt, judul_kerja="Judul kerja uji", tanggal_tayang=tgl, jam_tayang=jam,
                    alasan="alasan panjang untuk uji", resep=nama, cara_produksi=cara)


def _rencana(items):
    return Plan.model_construct(minggu="2026-W50", items=items)


@pytest.fixture
def tanpa_footage(monkeypatch):
    monkeypatch.setattr(plan_mod, "footage_tersedia", lambda root=ROOT: {})


def test_footage_cukup_wajib_satu_video_footage(monkeypatch):
    monkeypatch.setattr(plan_mod, "footage_tersedia", lambda root=ROOT: {"skit": 12})
    semua_animasi = _rencana([_item(Format.reels_broll, "2026-12-07", "19:00", "tutorial-bersih"), _item(Format.reels_broll, "2026-12-08", "19:00", "skit-kartun")])
    assert any("wajib `cara_produksi: footage`" in e for e in plan_mod.cek_resep(semua_animasi, ROOT))
    satu_footage = _rencana([_item(Format.reels_broll, "2026-12-07", "19:00", "tutorial-bersih"), _item(Format.reels_broll, "2026-12-08", "19:00", "meme-cepat", "footage")])
    assert plan_mod.cek_resep(satu_footage, ROOT) == []
    dipaksa = _rencana([_item(Format.reels_broll, "2026-12-07", "19:00", "tutorial-bersih", "animasi")])        # admin memaksa animasi
    assert plan_mod.cek_resep(dipaksa, ROOT) == []
    monkeypatch.setattr(plan_mod, "footage_tersedia", lambda root=ROOT: {"skit": 3})
    assert plan_mod.cek_resep(semua_animasi, ROOT) == []                                      # footage kurang: animasi boleh


def test_rencana_menolak_resep_sama_berturut_dan_yang_hilang(tanpa_footage):
    ok = _rencana([_item(Format.reels_broll, "2026-12-07", "19:00", "tutorial-bersih"), _item(Format.reels_broll, "2026-12-08", "19:00", "skit-kartun")])
    assert plan_mod.cek_resep(ok, ROOT) == []
    sama = _rencana([_item(Format.reels_broll, "2026-12-07", "19:00", "skit-kartun"), _item(Format.story, "2026-12-08", "19:00", "skit-kartun")])
    assert any("berturut-turut" in e for e in plan_mod.cek_resep(sama, ROOT))
    assert any("berturut-turut" in e for e in plan_mod.cek_resep(ok, ROOT, sebelum="tutorial-bersih"))      # lintas minggu
    hilang = _rencana([_item(Format.reels_broll, "2026-12-07", "19:00", None)])
    assert any("wajib punya `resep`" in e for e in plan_mod.cek_resep(hilang, ROOT))
    salah = _rencana([_item(Format.reels_broll, "2026-12-07", "19:00", "meme-cepat")])      # footage, cara bawaan animasi
    assert any("tidak cocok" in e for e in plan_mod.cek_resep(salah, ROOT))
    assert plan_mod.cek_resep(_rencana([_item(Format.reels_broll, "2026-12-07", "19:00", "berita-lokal", "footage")]), ROOT) == []
    tanpa_klip = plan_mod.cek_resep(_rencana([_item(Format.reels_broll, "2026-12-07", "19:00", "meme-cepat", "footage")]), ROOT)
    assert any("minimal 8 klip" in e for e in tanpa_klip)          # potongan cepat dari 0 klip = klip berulang


def test_tutorial_bersih_hanya_untuk_konten_serius_dan_animasi_punya_empat_resep():
    assert "lucu" in resep.cocok("tutorial-bersih", "story", "animasi", ROOT, lucu=True)     # kasus T53-04 dan T53-06
    assert resep.cocok("tutorial-bersih", "story", "animasi", ROOT, lucu=False) == ""
    animasi = [n for n, r in resep.semua(ROOT).items() if r["basis"] == "animasi"]
    assert {"kinetik-tebal", "kolase-kertas", "skit-kartun", "tutorial-bersih"} <= set(animasi)
    assert resep.pilih("story", "animasi", [], ROOT, lucu=True) != "tutorial-bersih"


def test_rencana_menolak_resep_lebih_dari_dua_kali_seminggu(tanpa_footage):
    tiga = _rencana([_item(Format.reels_broll, "2026-12-07", "19:00", "skit-kartun"),
                     _item(Format.reels_broll, "2026-12-08", "19:00", "kinetik-tebal"),
                     _item(Format.reels_broll, "2026-12-09", "19:00", "skit-kartun"),
                     _item(Format.reels_broll, "2026-12-10", "19:00", "kolase-kertas"),
                     _item(Format.reels_broll, "2026-12-11", "19:00", "skit-kartun")])
    assert any("dipakai 3 kali minggu ini" in e for e in plan_mod.cek_resep(tiga, ROOT))


def test_poster_tidak_butuh_resep(tanpa_footage):
    assert plan_mod.cek_resep(_rencana([_item(Format.poster, "2026-12-07", "19:00", None)]), ROOT) == []


def _jsonl(dasar: Path, sesi: str, baca: list[str]) -> Path:
    f = dasar / f"{sesi}.jsonl"
    f.write_text("\n".join(json.dumps({"message": {"content": [{"type": "tool_use", "name": "Read", "input": {"file_path": p}}]}}) for p in baca)
                 + "\n" + json.dumps({"message": {"content": "teks biasa"}}) + "\n", encoding="utf-8")
    return f


def test_skill_terpakai_mencatat_skill_dan_contoh_yang_belum_dibuka(tmp_path):
    root, rumah = tmp_path / "proyek", tmp_path / "rumah"
    root.mkdir()
    sesi_dir = rumah / ".claude" / "projects" / skill_terpakai.re.sub(r"[^A-Za-z0-9]", "-", str(root.resolve()))
    sesi_dir.mkdir(parents=True)
    r = str(root.resolve())
    _jsonl(sesi_dir, "s1", [f"{r}\\.agents\\skills\\edit-video\\references\\captions.md", f"{r}\\prompts\\resep_nakula.md",
                            f"{r}\\racik\\resep\\pop-podcast.yaml", f"{r}\\racik\\remotion\\src\\kit\\tema.ts"])
    wajib = [".agents/skills/edit-video/references/captions.md", ".agents/skills/motion-effects/references/effects.md"]
    h = skill_terpakai.catat("T01-01", root, "s1", "pop-podcast", wajib, rumah=rumah)
    assert h["skill"] == {"edit-video": ["references/captions.md"]} and h["resep_nakula"] and h["resep_dibaca"] == ["pop-podcast"]
    assert h["contoh_belum"] == [".agents/skills/motion-effects/references/effects.md"]
    _jsonl(sesi_dir, "s2", [f"{r}/.agents/skills/motion-effects/references/effects.md"])
    h2 = skill_terpakai.catat("T01-01", root, "s2", "pop-podcast", wajib, rumah=rumah)
    assert h2["contoh_belum"] == [] and h2["sesi"] == ["s1", "s2"] and set(h2["skill"]) == {"edit-video", "motion-effects"}
    assert skill_terpakai.baca("T01-01", root)["resep"] == "pop-podcast"
    hilang = skill_terpakai.catat("T02-02", root, "tidak-ada", "x", wajib, rumah=rumah)     # transkrip tidak ada: tidak error
    assert hilang["status"] == "tidak terlacak" and hilang["contoh_belum"] is None
    assert skill_terpakai.catat("T02-03", root, None, "x", wajib, rumah=rumah)["terlacak"] is False


def test_contoh_belum_dibuka_ditolak_kecuali_tidak_terlacak():
    from dalang import revisi

    assert "Contoh resep belum dibuka" in revisi.galat_contoh({"terlacak": True, "contoh_belum": ["a/b.md"]})
    assert revisi.galat_contoh({"terlacak": True, "contoh_belum": []}) == ""
    assert revisi.galat_contoh({"terlacak": False, "contoh_belum": None}) == ""
    assert revisi.galat_contoh(None) == ""


def _video(root: Path, tid: str, kode: str) -> None:
    f = root / "racik" / "remotion" / "src" / "videos" / tid
    f.mkdir(parents=True)
    (f / "Video.tsx").write_text(kode, encoding="utf-8")


def test_keragaman_menilai_video_seragam_lebih_rendah(tmp_path):
    sama = "import {Adegan, Kamera, Latar, Sapuan, KartuIkuti} from '../../kit';\nexport const Video = () => <Adegan><Kamera><Latar/><Sapuan/><KartuIkuti/></Kamera></Adegan>;"
    beda = ["import {Klip, ZoomPunch, TeksFootage} from '../../kit';\nexport const Video = () => <ZoomPunch><Klip/><TeksFootage/></ZoomPunch>;",
            "import {Sinema, Klip, KartuIkuti} from '../../kit';\nexport const Video = () => <Sinema><Klip/><KartuIkuti/></Sinema>;",
            "import {BalonDialog, Tokoh, Latar} from '../../kit';\nexport const Video = () => <Latar><Tokoh/><BalonDialog/></Latar>;"]
    for i in range(3):
        _video(tmp_path, f"A0{i}", sama)
        _video(tmp_path, f"B0{i}", beda[i])
    seragam = keragaman.ukur(["A00", "A01", "A02"], tmp_path)
    ragam = keragaman.ukur(["B00", "B01", "B02"], tmp_path, ["meme-cepat", "sinematik-tenang", "skit-kartun"])
    assert ragam["skor_keragaman"] > seragam["skor_keragaman"] + 30
    assert seragam["komponen_di_mayoritas_video"] and not ragam["komponen_di_mayoritas_video"]
    ulang = keragaman.ukur(["B00", "B01", "B02"], tmp_path, ["meme-cepat", "meme-cepat", "skit-kartun"])
    assert ulang["resep_berurutan_sama"] == 1 and ulang["skor_keragaman"] < ragam["skor_keragaman"]
