"""Pemotret desain (racik/desain/foto.mjs) sungguhan dengan Chrome: ukuran, laporan cacat, dan akses yang diblokir."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKRIP = ROOT / "racik" / "desain" / "foto.mjs"
CHROME = [Path(p) for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe", "/usr/bin/google-chrome")]
pytestmark = pytest.mark.skipif(
    not (shutil.which("node") and (ROOT / "dalang" / "panggung" / "frontend" / "node_modules" / "playwright").is_dir()
         and any(p.exists() for p in CHROME)), reason="butuh Node, Playwright, dan Chrome")
TID = "T50-01"


def proyek_mini(tmp_path) -> Path:
    """Salinan bagian proyek yang dilayani pemotret: dasar desain dan font."""
    desain = tmp_path / "racik" / "desain"
    (desain / "tugas" / TID).mkdir(parents=True)
    for nama in ("dasar.css", "dasar.js"):
        shutil.copy(ROOT / "racik" / "desain" / nama, desain / nama)
    for sub in ("fonts/Anton", "fonts/Inter", "fonts/Barlow_Condensed"):
        shutil.copytree(ROOT / "racik" / "assets" / sub, tmp_path / "racik" / "assets" / sub, ignore=shutil.ignore_patterns("static"))
    jakarta = "racik/assets/fonts/Plus_Jakarta_Sans/static"
    (tmp_path / jakarta).mkdir(parents=True)
    for nama in ("PlusJakartaSans-Bold.ttf", "PlusJakartaSans-SemiBold.ttf"):
        shutil.copy(ROOT / jakarta / nama, tmp_path / jakarta / nama)
    return desain


def jalankan(tmp_path) -> dict:
    r = subprocess.run(["node", str(SKRIP), TID, str(tmp_path)], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads((tmp_path / "racik" / "work" / TID / "laporan_gambar.json").read_text(encoding="utf-8"))


def potret(tmp_path, *halaman):
    desain = proyek_mini(tmp_path)
    for n, isi in enumerate(halaman, 1):
        (desain / "tugas" / TID / f"halaman_{n:02d}.html").write_text(
            "<!doctype html><html><head><meta charset='utf-8'><link rel='stylesheet' href='../../dasar.css'></head>"
            f"<body>{isi}<script src='../../dasar.js'></script></body></html>", encoding="utf-8")
    return jalankan(tmp_path)["halaman"]


def test_pita_brand_ditempel_program_dan_teks_yang_menabraknya_dilaporkan(tmp_path):
    from dalang import identitas

    desain = proyek_mini(tmp_path)
    ident = identitas.muat("skit", ROOT)
    (tmp_path / "racik" / "work" / TID).mkdir(parents=True)
    (tmp_path / "racik" / "work" / TID / "pita.html").write_text(
        identitas.pita_html(ident, f"/{ident['logo']}" if ident["logo"] else "", 1350 - identitas.tinggi_pita(ident)), encoding="utf-8")
    (desain / "tugas" / TID / "halaman_01.html").write_text(
        "<!doctype html><html><head><meta charset='utf-8'><link rel='stylesheet' href='../../dasar.css'></head><body>"
        "<p style='position:absolute;left:200px;top:1250px;font:700 40px Jakarta'>Teks menabrak pita</p>"
        "<script src='../../dasar.js'></script></body></html>", encoding="utf-8")
    h = jalankan(tmp_path)["halaman"][0]
    assert ident["nama"] in h["teks"] and not h["rusak"] and not h["diblokir"] and not h["font_gagal"]
    assert any("Teks menabrak pita" in x for x in h["bertumpuk"])                     # akun belum punya logo: pita tetap utuh


def ukuran_jpeg(p: Path) -> tuple[int, int]:
    data = p.read_bytes()
    i = 2
    while i < len(data):
        penanda, panjang = data[i + 1], int.from_bytes(data[i + 2:i + 4], "big")
        if penanda in (0xC0, 0xC2):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + panjang
    raise AssertionError("bukan JPEG")


def test_foto_berukuran_tepat_dan_cacat_dilaporkan(tmp_path):
    rahasia = tmp_path / ".env"
    rahasia.write_text("KUNCI=x", encoding="utf-8")
    bersih, cacat = potret(
        tmp_path,
        "<h1 style='font-family:Anton;font-size:90px'><span data-pas='900'>MANG<br>GALON</span></h1><svg width='400' height='100'>"
        "<text x='10' y='60'>kata Euis: cape</text></svg>",
        "<p style='position:absolute;left:1000px;top:10px;white-space:nowrap'>KELUAR BIDANG</p>"
        "<div style='position:absolute;left:0;top:200px;width:120px;height:40px;overflow:hidden'><p style='white-space:nowrap'>"
        "TEKS TERPOTONG PANJANG</p></div><img src='../../../../.env'><img src='https://contoh.id/a.jpg'>")
    assert all(not bersih[k] for k in ("luar", "terpotong", "rusak", "diblokir", "font_gagal", "galat")), bersih
    assert "MANG GALON" in bersih["teks"] and "kata Euis: cape" in bersih["teks"]
    assert any("KELUAR" in x for x in cacat["luar"]) and any("TERPOTONG" in x for x in cacat["terpotong"])
    assert any(".env" in x for x in cacat["diblokir"]) and any("contoh.id" in x for x in cacat["diblokir"])
    keluaran = tmp_path / "racik" / "output" / TID
    assert [p.name for p in sorted(keluaran.glob("*.jpg"))] == ["gambar_01.jpg", "gambar_02.jpg"]
    assert ukuran_jpeg(keluaran / "gambar_01.jpg") == (1080, 1350)
    assert (tmp_path / "racik" / "work" / TID / "lembar_gambar.jpg").stat().st_size > 1000


@pytest.mark.parametrize("nama", ["bauhaus-modular", "constructivist-impact"])
def test_contoh_acuan_lolos_pemeriksaan(tmp_path, nama):
    """Dua contoh yang disukai operator dipakai sebagai acuan; keduanya harus lolos pemeriksaan program."""
    desain = proyek_mini(tmp_path)
    isi = (ROOT / "racik" / "desain" / "contoh" / f"{nama}.html").read_text(encoding="utf-8")
    isi = isi.replace("../../assets/", "../../../assets/").replace("../dasar.", "../../dasar.")
    (desain / "tugas" / TID / "halaman_01.html").write_text(isi, encoding="utf-8")
    from dalang import gambar

    assert gambar.cek_desain(desain / "tugas" / TID, ["halaman_01.html"]) == ""
    assert gambar.periksa_laporan(jalankan(tmp_path), ROOT) == ""


def test_angka_yang_terpotong_di_atas_tertangkap(tmp_path):
    (hal,) = potret(tmp_path, "<div style='position:absolute;left:60px;top:300px;width:500px;height:200px;overflow:hidden;display:flex;"
                              "flex-direction:column;justify-content:flex-end;font-family:Anton'>"
                              "<span style='font-size:330px;line-height:.8'>2</span></div>")
    assert any("2" in x for x in hal["terpotong"])


def test_teks_miring_yang_benar_benar_keluar_tetap_tertangkap(tmp_path):
    (hal,) = potret(tmp_path, "<svg width='1080' height='1350'><g transform='translate(1000 600) rotate(-35)'>"
                              "<text font-family='Anton' font-size='160'>LEWAT TEPI</text></g></svg>")
    assert any("LEWAT TEPI" in x for x in hal["luar"])
