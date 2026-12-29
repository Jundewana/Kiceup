"""Tokoh tetap Gang Sakedap: komponen gambarnya ada, dan video animasi wajib memakainya."""

import json
import re

import pytest
import yaml

from dalang import revisi
from dalang.board import ROOT

SAKEDAP = ROOT / "racik" / "remotion" / "src" / "kit" / "sakedap"
SAKEDAP3D = ROOT / "racik" / "remotion" / "src" / "kit3d" / "sakedap"


def test_tiap_tokoh_aktif_punya_komponen_yang_diekspor():
    aktif = [t for t in yaml.safe_load((ROOT / "config" / "tokoh.yaml").read_text(encoding="utf-8"))["tokoh"] if t["status"] == "aktif"]
    indeks = (SAKEDAP / "index.ts").read_text(encoding="utf-8")
    for t in aktif:
        assert f"export const {t['komponen']}:" in (SAKEDAP / f"{t['komponen']}.tsx").read_text(encoding="utf-8")
        assert f"'./{t['komponen']}'" in indeks


def test_tiap_tokoh_aktif_punya_versi_3d():
    aktif = [t for t in yaml.safe_load((ROOT / "config" / "tokoh.yaml").read_text(encoding="utf-8"))["tokoh"] if t["status"] == "aktif"]
    for t in aktif:
        assert revisi.punya_3d(t["komponen"]) and f"'./{t['komponen']}3D'" in (SAKEDAP3D / "index.ts").read_text(encoding="utf-8")
        assert f"export const {t['komponen']}3D:" in (SAKEDAP3D / f"{t['komponen']}3D.tsx").read_text(encoding="utf-8")


@pytest.mark.parametrize("berkas", [SAKEDAP / "PakDudung.tsx", SAKEDAP3D / "PakDudung3D.tsx"])
def test_pak_dudung_tidak_punya_wajah(berkas):
    assert not re.search(r"<(Muka|Mulut|Mata|Wajah)(3D)?\b|ekspresi\s*[?=:]", berkas.read_text(encoding="utf-8"))


@pytest.fixture
def tugas(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "tokoh.yaml").write_text((ROOT / "config" / "tokoh.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    d = tmp_path / "data" / "tasks" / "T52-01"
    d.mkdir(parents=True)
    (d / "kreatif.json").write_text(json.dumps({"struktur": [
        {"visual": "Ujang mengintip, Mang Galon bengong"}, {"visual": "terdengar sandal Pak Dudung"}]}), encoding="utf-8")
    folder = revisi._folder_video("T52-01", tmp_path)
    folder.mkdir(parents=True)

    def cek(kode: str) -> str:
        (folder / "Video.tsx").write_text(kode, encoding="utf-8")
        return revisi.cek_tokoh("T52-01", tmp_path)
    return cek


def test_video_dengan_komponen_tetap_diterima(tugas):
    assert tugas("import {Ujang, MangGalon} from '../../kit';\n<><Ujang x={1} y={2} /><MangGalon x={1} y={2} /></>") == ""


def test_tokoh_di_naskah_tanpa_komponen_ditolak(tugas):
    galat = tugas("<Tokoh x={1} y={2} /><MangGalon x={1} y={2} />")
    assert "Ujang Yakin" in galat and "Mang Galon" not in galat and "Dudung" not in galat


def test_tokoh_digambar_ulang_ditolak(tugas):
    assert "digambar ulang" in tugas("const Ujang = () => <circle />;\n<><Ujang /><MangGalon /></>")


def test_video_3d_wajib_memakai_tokoh_3d(tugas):
    impor = "import {Ujang3D, MangGalon3D} from '../../kit3d';\n"
    assert tugas(impor + "<><Ujang3D /><MangGalon3D /></>") == ""
    galat = tugas(impor + "<><Ujang x={1} y={2} /><MangGalon3D /></>")
    assert "<Ujang3D" in galat and "kit3d" in galat and "Mang Galon" not in galat
    assert "digambar ulang" in tugas(impor + "const Ujang3D = () => <mesh />;\n<><Ujang3D /><MangGalon3D /></>")


def test_tokoh_buatan_admin_tanpa_versi_3d_memakai_gambar_2d(tugas, tmp_path):
    f = tmp_path / "config" / "tokoh.yaml"
    f.write_text("tokoh:\n- {id: mogok, komponen: UjangBaru, nama: Ujang Baru, status: aktif}\n", encoding="utf-8")
    (tmp_path / "data" / "tasks" / "T52-01" / "kreatif.json").write_text(json.dumps({"struktur": [{"visual": "Ujang Baru lewat"}]}), encoding="utf-8")
    impor = "import {PanggungSakedap} from '../../kit3d';\n"
    assert tugas(impor + "<UjangBaru x={1} y={2} />") == "" and "`<UjangBaru …/>`" in tugas(impor)


def test_naskah_belum_ada_tidak_menggagalkan(tmp_path):
    assert revisi.cek_tokoh("T52-01", tmp_path) == ""


def test_ekor_balon_memakai_sisi_css():
    kode = (SAKEDAP.parent / "resep" / "BalonDialog.tsx").read_text(encoding="utf-8")
    assert "[ekor]" not in kode and "'left' : 'right'" in kode
