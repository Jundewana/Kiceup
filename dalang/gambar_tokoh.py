"""Gambar tokoh baru: Claude menulis satu komponen React, program memeriksa dan merendernya, admin melihat lalu menyetujui.

Claude tanpa alat; ia hanya membalas kode. Kodenya disaring (impor kit saja, tanpa jaringan), lolos TypeScript, lalu dirender di folder
pratinjau yang terpisah dari kit. Kit, tokoh.yaml, dan suara.yaml baru berubah sesudah admin menekan Pakai. Tokoh yang sudah punya gambar
tidak digambar ulang, supaya wajahnya sama di semua video.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable

import yaml

from dalang import atur, claude_teks, dialog, revisi

ROOT = Path(__file__).resolve().parent.parent
KIT = Path("racik/remotion/src/kit")
PRATINJAU = Path("racik/remotion/src/_pratinjau")
IMPOR_SAH = {"react", "./rangka", "../data", "../gerak"}
MAKS_COBA, MAKS_KODE, BATAS_RENDER = 3, 40_000, 300
CONTOH = ("rangka.tsx", "Euis.tsx", "MangGalon.tsx")
_kerja: dict[str, threading.Thread] = {}
_gembok = threading.Lock()


class GambarGagal(Exception):
    """Pesannya untuk admin."""


def _status(root: Path) -> Path:
    return root / "data" / "atur" / "gambar.json"


def berkas_gambar(root: Path) -> Path:
    return root / "data" / "atur" / "gambar.png"


def _baca(root: Path) -> dict:
    return atur._json(_status(root), {})


def keadaan(root: Path = ROOT) -> dict | None:
    """{id, nama, tahap: bekerja|siap|gagal, pesan, versi}; kodenya tidak dikirim. Pekerjaan yang mati bersama server = gagal."""
    d = _baca(root)
    if not d:
        return None
    if d.get("tahap") == "bekerja" and not (_kerja.get(str(root)) and _kerja[str(root)].is_alive()):
        d = {**d, "tahap": "gagal", "pesan": "Terhenti karena Panggung ditutup. Coba lagi."}
    return {k: d.get(k, "") for k in ("id", "nama", "tahap", "pesan", "versi")}


def nama_komponen(nama: str) -> str:
    """"Kang Cilok Terakhir" → KangCilok, "Dadang Konspirasi" → Dadang, "Ujang 2045" → Ujang2045."""
    kata = nama.split()
    ambil = kata[:2] if len(kata) > 1 and (kata[0].lower() in dialog.SAPAAN or kata[1].isdigit()) else kata[:1]
    hasil = "".join(re.sub(r"[^A-Za-z0-9]", "", k).capitalize() for k in ambil)
    if not re.fullmatch(r"[A-Z][A-Za-z0-9]{1,30}", hasil):
        raise GambarGagal(f"Nama {nama} tidak bisa dijadikan nama gambar; awali dengan huruf.")
    return hasil


def _dipakai_kit(root: Path) -> set[str]:
    return {m for p in (root / KIT).rglob("*.ts*") for m in re.findall(r"export (?:const|function|class|type) (\w+)", p.read_text(encoding="utf-8"))}


def _tokoh(id_: str, root: Path) -> dict:
    daftar = (yaml.safe_load(atur.isi_sekarang(root)["tokoh.yaml"]) or {}).get("tokoh") or []
    t = next((t for t in daftar if t.get("id") == id_), None)
    if t is None:
        raise GambarGagal("Tokohnya tidak ada.")
    if t.get("komponen"):
        raise GambarGagal(f"{t['nama']} sudah punya gambar. Gambar yang sudah dipakai tidak diganti supaya wajahnya sama di semua video.")
    return t


# ---------------------------------------------------------------- jawaban Claude
def urai(jawab: str, komponen: str) -> tuple[str, dict | None]:
    """(kode, resep suara atau None) dari jawaban; galat berisi alasan yang bisa diperbaiki Claude."""
    kode = re.findall(r"```tsx\s*\n(.*?)```", jawab, re.S)
    if len(kode) != 1:
        raise ValueError("jawaban harus berisi tepat satu blok ```tsx")
    kode = kode[0].strip() + "\n"
    if galat := periksa_kode(kode, komponen):
        raise ValueError("; ".join(galat))
    suara = re.findall(r"```json\s*\n(.*?)```", jawab, re.S)
    if not suara:
        return kode, None
    resep = json.loads(suara[0])
    if not isinstance(resep, dict):
        raise ValueError("resep suara harus objek JSON")
    return kode, resep


def periksa_kode(kode: str, komponen: str) -> list[str]:
    galat = []
    if len(kode) > MAKS_KODE:
        galat.append("kodenya terlalu panjang")
    galat += [f"impor '{m}' tidak diizinkan" for m in revisi.IMPOR_RE.findall(kode) if m not in IMPOR_SAH]
    galat += [f"'{m.group(0)}' tidak diizinkan" for m in revisi.TERLARANG_RE.finditer(kode)]
    if m := re.search(r"dangerouslySetInnerHTML|<(?:script|iframe|foreignObject|image|img)\b|\b(?:window|document|globalThis|Function|navigator|localStorage|staticFile)\b|"
                      r"\bimport\s*\(|xlink|\bhref\b|url\((?!#)", kode):
        galat.append(f"'{m.group(0)}' tidak diizinkan")
    if re.findall(r"^export\b.*", kode, re.M) != [x for x in re.findall(r"^export\b.*", kode, re.M) if x.startswith(f"export const {komponen}:")] \
            or not re.search(rf"^export const {komponen}: React\.FC<PropsTokoh", kode, re.M):
        galat.append(f"satu-satunya ekspor harus `export const {komponen}: React.FC<PropsTokoh & {{aksi?: Urut<AksiSakedap>}}>`")
    return galat


# ---------------------------------------------------------------- pratinjau
LEMBAR = """// Dibuat program (dalang/gambar_tokoh.py); aman dihapus.
import React from 'react';
import {{Composition, registerRoot}} from 'remotion';
import {{DataCtx, VideoData}} from '../kit/data';
import {{{k}}} from './{k}';

const data = {{fps: 30, durasi: 4, kata: [], frasa: [], ucapan: []}} as unknown as VideoData;
const POSE = [['biasa', 'diam'], ['senang', 'lambai'], ['kaget', 'angkat'], ['marah', 'tunjuk']] as const;
const Lembar: React.FC = () => (
  <DataCtx.Provider value={{data}}>
    <div style={{{{position: 'absolute', inset: 0, background: '#FFF3DC'}}}}>
      {{POSE.map(([ekspresi, aksi], i) => <{k} key={{ekspresi}} x={{280 + (i % 2) * 520}} y={{900 + Math.floor(i / 2) * 900}} ukuran={{780}} ekspresi={{ekspresi}} aksi={{aksi}} bicara={{[]}} />)}}
    </div>
  </DataCtx.Provider>
);
registerRoot(() => <Composition id="pratinjau" component={{Lembar}} width={{1080}} height={{1920}} fps={{30}} durationInFrames={{90}} />);
"""


def render(kode: str, komponen: str, root: Path, jalankan=subprocess.run) -> str:
    """Periksa dengan TypeScript lalu render lembar empat ekspresi. "" = berhasil; selain itu galatnya untuk Claude."""
    remotion, d = root / "racik" / "remotion", root / PRATINJAU
    node = shutil.which("node")
    if not node or not (remotion / "node_modules" / "remotion").is_dir():
        raise GambarGagal("Mesin video belum terpasang. Jalankan Pasang.bat.")
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    try:
        tulis = kode.replace("'./rangka'", "'../kit/sakedap/rangka'").replace('"./rangka"', "'../kit/sakedap/rangka'")
        tulis = re.sub(r"""['"]\.\./(data|gerak)['"]""", r"'../kit/\1'", tulis)
        (d / f"{komponen}.tsx").write_text(tulis, encoding="utf-8")
        (d / "index.tsx").write_text(LEMBAR.format(k=komponen), encoding="utf-8")
        (d / "tsconfig.json").write_text('{"extends": "../../tsconfig.json", "include": ["./**/*"], "exclude": []}\n', encoding="utf-8")
        keluar = berkas_gambar(root)
        keluar.parent.mkdir(parents=True, exist_ok=True)
        baru = keluar.with_name("gambar_baru.png")
        for perintah in ([node, "node_modules/typescript/bin/tsc", "--noEmit", "-p", str(d / "tsconfig.json")],
                         [node, "node_modules/@remotion/cli/remotion-cli.js", "still", "src/_pratinjau/index.tsx", "pratinjau", str(baru),
                          "--frame=20", "--scale=0.5", "--log=error"]):
            r = jalankan(perintah, cwd=remotion, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=BATAS_RENDER,
                         env=revisi.lingkungan_claude(dict(os.environ)), creationflags=claude_teks.TANPA_JENDELA)
            if r.returncode != 0:
                return (r.stdout + r.stderr).strip()[-2500:] or "gagal tanpa keterangan"
        baru.replace(keluar)
        return ""
    except subprocess.TimeoutExpired:
        return "render terlalu lama"
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------- alur
def _prompt(root: Path, t: dict, komponen: str, perlu_suara: bool, catatan: str, kode_lama: str) -> str:
    p = root / "prompts" / "gambar_tokoh.md"
    aturan = re.sub(r"\A---\n.*?\n---\n", "", atur._teks(p if p.exists() else ROOT / "prompts" / "gambar_tokoh.md"), flags=re.S).strip()
    kit = root / KIT / "sakedap"
    bagian = [aturan.replace("{komponen}", komponen).replace("{id}", str(t["id"])),
              "# TOKOH\n" + "\n".join(f"{k}: {t.get(k) or '-'}" for k in ("nama", "sifat", "visual", "suara", "tempat")),
              "Resep suara: " + ("WAJIB disertakan" if perlu_suara else "jangan disertakan, sudah ada"),
              "# KODE CONTOH\n" + "\n\n".join(f"## {n}\n```tsx\n{atur._teks(kit / n)}\n```" for n in CONTOH)]
    if kode_lama:
        bagian.append(f"# GAMBARMU SEBELUMNYA\n```tsx\n{kode_lama}\n```\n\n# PERMINTAAN ADMIN\n{catatan or 'Buat versi lain yang lebih khas.'}")
    elif catatan:
        bagian.append(f"# PERMINTAAN ADMIN\n{catatan}")
    return "\n\n".join(bagian)


def _kerjakan(root: Path, t: dict, komponen: str, catatan: str, kode_lama: str, tanya: Callable[[str], str], gambar: Callable[..., str]) -> None:
    dasar = {"id": t["id"], "nama": t["nama"], "komponen": komponen, "versi": int(time.time())}
    try:
        perlu = t["id"] not in ((yaml.safe_load(atur.isi_sekarang(root).get("suara.yaml", "")) or {}).get("tokoh") or {})
        prompt, galat = _prompt(root, t, komponen, perlu, catatan, kode_lama), ""
        for _ in range(MAKS_COBA):
            jawab = tanya(prompt + (f"\n\n# KODEMU TADI DITOLAK\n{galat}\nPerbaiki dan kirim ulang semuanya." if galat else ""))
            try:
                kode, resep = urai(jawab, komponen)
                if perlu and (salah := atur.periksa_suara(t["id"], resep, root)):
                    raise ValueError("; ".join(salah))
            except ValueError as e:
                galat = str(e)[:1500]
                continue
            if not (galat := gambar(kode, komponen, root)):
                revisi.tulis_atomik(_status(root), {**dasar, "tahap": "siap", "pesan": "", "kode": kode, "resep": resep if perlu else None})
                return
            galat = f"{galat}\n\nKodemu:\n```tsx\n{kode}\n```"
        pesan = f"Claude belum berhasil menggambar {t['nama']} sesudah {MAKS_COBA} percobaan. Coba lagi, atau sederhanakan tampilannya."
    except (claude_teks.ClaudeGagal, GambarGagal) as e:
        pesan = str(e)
    except Exception as e:  # noqa: BLE001  utas latar: galat apa pun harus sampai ke halaman
        pesan = f"Gagal menggambar ({type(e).__name__})."
    revisi.tulis_atomik(_status(root), {**dasar, "tahap": "gagal", "pesan": pesan, "kode": kode_lama})


def mulai(id_: str, catatan: str = "", root: Path = ROOT, tanya: Callable[[str], str] | None = None, gambar: Callable[..., str] | None = None) -> dict:
    """Mulai menggambar di latar belakang. `catatan` = permintaan admin; bila gambar tokoh ini sedang menunggu, gambarnya diperbaiki."""
    with _gembok:
        if (keadaan(root) or {}).get("tahap") == "bekerja":
            raise GambarGagal("Masih menggambar tokoh lain. Tunggu sampai selesai.")
        t = _tokoh(id_, root)
        komponen = nama_komponen(str(t["nama"]))
        if komponen in _dipakai_kit(root) - _milik_sendiri(root, komponen):
            raise GambarGagal(f"Nama gambar {komponen} sudah dipakai. Ganti nama panggilan tokohnya di Atur.")
        lama = _baca(root)
        kode_lama = lama.get("kode", "") if lama.get("id") == id_ else ""
        catatan = " ".join(catatan.split())[:atur.MAKS_PESAN]
        tanya = tanya or (lambda p: claude_teks.tanya(p, root, os.getenv("GAMBAR_TOKOH_MODEL") or "opus", batas=900))
        revisi.tulis_atomik(_status(root), {"id": id_, "nama": t["nama"], "tahap": "bekerja", "pesan": "", "versi": 0, "kode": kode_lama})
        utas = threading.Thread(target=_kerjakan, args=(root, t, komponen, catatan, kode_lama, tanya, gambar or render), daemon=True)
        _kerja[str(root)] = utas
        utas.start()
    return keadaan(root)


def _milik_sendiri(root: Path, komponen: str) -> set[str]:
    """Gambar yang pernah dipasang lalu diurungkan boleh ditimpa; gambar milik tokoh lain tidak."""
    p = root / KIT / "sakedap" / f"{komponen}.tsx"
    dipakai = {t.get("komponen") for t in (yaml.safe_load(atur.isi_sekarang(root)["tokoh.yaml"]) or {}).get("tokoh") or []}
    return {komponen} if p.is_file() and komponen not in dipakai else set()


def aktifkan_teks(teks: str, id_: str, komponen: str) -> str:
    """tokoh.yaml dengan `komponen` dan `status: aktif` untuk satu tokoh; komentar dan penulisan lain tidak berubah."""
    lama = yaml.safe_load(teks)
    m = re.search(rf"\bid:\s*[\"']?{re.escape(id_)}[\"']?(?=\s*[,\n}}])", teks)
    if not m:
        raise GambarGagal("Baris tokohnya tidak ditemukan di tokoh.yaml.")
    akhir = re.compile(r"\bid:\s").search(teks, m.end())
    potong = teks[m.end():akhir.start() if akhir else len(teks)]
    potong = re.sub(r"\bstatus:\s*[\"']?\w+[\"']?", "status: aktif", potong, count=1)
    if potong.startswith(","):
        potong = f", komponen: {komponen}" + potong
    else:                                                    # gaya bertingkat: satu kunci per baris
        indentasi = m.start() - (teks.rfind("\n", 0, m.start()) + 1)
        potong = f"\n{' ' * indentasi}komponen: {komponen}" + potong
    baru = teks[:m.end()] + potong + (teks[akhir.start():] if akhir else "")
    harap = {**lama, "tokoh": [{**t, "komponen": komponen, "status": "aktif"} if t.get("id") == id_ else t for t in lama["tokoh"]]}
    try:
        cocok = yaml.safe_load(baru) == harap
    except yaml.YAMLError:
        cocok = False
    if not cocok:
        raise GambarGagal("tokoh.yaml tidak bisa diubah otomatis; rapikan baris tokoh ini dulu lewat Atur.")
    return baru


def tambah_suara(teks: str, id_: str, resep: dict) -> str:
    """suara.yaml dengan resep baru di akhir bagian `tokoh:`."""
    lama = yaml.safe_load(teks)
    blok = yaml.safe_dump({id_: resep}, allow_unicode=True, sort_keys=False, width=1000)
    blok = "".join(f"  {b}\n" for b in blok.splitlines())
    m = re.search(r"^tokoh:[^\n]*\n(?:(?:[ \t#][^\n]*)?\n)*", teks if teks.endswith("\n") else teks + "\n", re.M)
    if not m:
        raise GambarGagal("Bagian tokoh di suara.yaml tidak ditemukan.")
    isi = teks if teks.endswith("\n") else teks + "\n"
    baru = isi[:m.end()].rstrip("\n") + "\n" + blok + isi[m.end():]
    if yaml.safe_load(baru) != {**lama, "tokoh": {**lama["tokoh"], id_: resep}}:
        raise GambarGagal("suara.yaml tidak bisa diubah otomatis.")
    return baru


def putuskan(pakai: bool, root: Path = ROOT) -> dict:
    """Admin memakai atau membuang gambar yang sedang menunggu."""
    with _gembok, atur._kunci:
        d = _baca(root)
        if d.get("tahap") == "bekerja" and (keadaan(root) or {}).get("tahap") == "bekerja":
            raise GambarGagal("Gambarnya belum selesai.")
        if pakai:
            if d.get("tahap") != "siap":
                raise GambarGagal("Belum ada gambar yang siap dipakai.")
            t, k = _tokoh(d["id"], root), d["komponen"]
            if galat := periksa_kode(d["kode"], k):
                raise GambarGagal("Gambar ditolak: " + "; ".join(galat))
            lama = atur.isi_sekarang(root)
            baru = {"tokoh.yaml": aktifkan_teks(lama["tokoh.yaml"], t["id"], k)}
            if d.get("resep"):
                baru["suara.yaml"] = tambah_suara(lama["suara.yaml"], t["id"], d["resep"])
            kit = root / KIT / "sakedap"
            f, indeks = kit / f"{k}.tsx", atur._teks(kit / "index.ts")
            sebelum = f.read_bytes() if f.exists() else None
            atur._tulis(f, d["kode"])
            baris = f"export * from './{k}';"
            if baris not in indeks:
                atur._tulis(kit / "index.ts", indeks.rstrip("\n") + "\n" + baris + "\n")
            if galat := atur.periksa(lama, {**lama, **baru}, root):
                atur._tulis(kit / "index.ts", indeks)
                f.write_bytes(sebelum) if sebelum is not None else f.unlink(missing_ok=True)
                raise GambarGagal("Tidak dipasang: " + "; ".join(galat[:3]))
            atur.pasang(root, baru, f"Gambar {t['nama']} dipasang dan tokohnya aktif")
        _status(root).unlink(missing_ok=True)
        berkas_gambar(root).unlink(missing_ok=True)
    return atur.keadaan(root)
