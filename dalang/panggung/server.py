"""Server Panggung Dalang (FastAPI). Hanya mendengarkan 127.0.0.1.

Permintaan yang mengubah sesuatu: POST /api/putusan (keputusan admin di gerbang persetujuan, lewat dalang/persetujuan.py →
board.py, sama seperti Telegram), POST /api/revisi (jalankan ulang revisi video), dan POST /api/kerja (naskah, revisi
rencana, atau video baru). Bila `otomatis`, keputusan juga membagi pekerjaan: revisi tayang → pekerja video; rencana
disetujui → naskah (Cepot, Yudistira); rencana direvisi → Kresna. Semuanya ditolak di mode replay, dari Host/Origin selain
localhost, dan tanpa header X-Panggung (mencegah situs lain di browser memicunya).
"""

from __future__ import annotations

import asyncio
import base64
import json
import re
import subprocess
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from dalang import (antrean, arsip, asal, audio_tren, buffer, events, facebook, footage_pakai, gambar, gatotkaca, kiriman, kuota, lagu_luar, musik_latar,
                    laporan, naskah_suara, pelajaran, permintaan, persetujuan, referensi, revisi, sadewa, sampul, tren_harian,
                    youtube)
from dalang import keputusan as keputusan_mod
from dalang import konten as konten_mod
from dalang import unggah_sekarang
from dalang.board import Board, BoardError
from dalang.panggung import atur_web, buffer_web, langkah, meta_web, mulai_web, tentang, youtube_web
from dalang.panggung import tugas as tugas_mod
from dalang.schemas import Status

ROOT = Path(__file__).resolve().parent.parent.parent
DIST = Path(__file__).resolve().parent / "frontend" / "dist"       # frontend (npm run build)
MAKS_TUNGGU = 6.0       # replay: jeda antar kejadian dibatasi (detik layar) agar tetap enak ditonton


def parse_kecepatan(s: str) -> float:
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*x?\s*", s or "")
    if not m or float(m.group(1)) <= 0:
        raise ValueError(f"kecepatan '{s}' tidak valid (contoh: 60x)")
    return float(m.group(1))


def jadwal_replay(evs: list[dict], kecepatan: float, maks_tunggu: float = MAKS_TUNGGU) -> list[tuple[float, dict]]:
    """[(jeda detik layar sebelum kejadian, kejadian)] berdasar selisih waktu asli / kecepatan, dibatasi maks_tunggu."""
    from datetime import datetime

    evs = sorted(evs, key=lambda e: e["ts"])
    out, prev = [], None
    for e in evs:
        t = datetime.fromisoformat(e["ts"])
        gap = 0.0 if prev is None else max((t - prev).total_seconds(), 0.0) / kecepatan
        out.append((min(gap, maks_tunggu), e))
        prev = t
    return out


# ID konten dipakai ulang sesudah diarsipkan, jadi peramban harus selalu menanyakan ulang gambar per ID
SELALU_CEK = {"Cache-Control": "no-cache"}
JEDA_PENJAGA = 30.0    # detik antar pemeriksaan "kuota Claude sudah pulih?"
HOST_LOKAL = ("localhost", "127.0.0.1")
# Aliran /events tidak pernah selesai; tanpa batas ini Ctrl+C menggantung selama browser masih tersambung.
SETELAN_UVICORN: dict = {"log_level": "warning", "timeout_graceful_shutdown": 2}


def buat_thumb(reel: Path, out: Path) -> bool:
    """Satu frame 270 px dari reel (di-cache; dibuat ulang bila reel lebih baru)."""
    if out.is_file() and out.stat().st_mtime >= reel.stat().st_mtime:
        return True
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", str(reel), "-frames:v", "1", "-vf", "scale=270:-2",
                        str(out)], check=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return out.is_file()


def create_app(*, root: Path = ROOT, events_file: Path | None = None, replay: list[dict] | None = None,
               kecepatan: float = 60.0, mode_label: str = "live", dist: Path | None = None,
               host_boleh: tuple[str, ...] = HOST_LOKAL, otomatis: bool = False, pekerja=None, pekerja_cepat=None) -> FastAPI:
    """`otomatis`: keputusan dan tombol langsung menjalankan pekerja di latar belakang (dalang/revisi.py untuk video,
    dalang/antrean.py untuk rencana dan naskah)."""
    dist = DIST if dist is None else dist
    pekerja = pekerja or revisi.mulai_pekerja
    pekerja_cepat = pekerja_cepat or antrean.mulai_pekerja
    otomatis = otomatis and replay is None

    def lanjutkan_antrean() -> None:
        """Kuota Claude pulih: nyalakan pekerja yang punya antrean (sekali saja per jeda)."""
        kuota.lanjutkan(root, lambda r: revisi._antre_tertua(r) and pekerja(r), lambda r: antrean._tertua(r) and pekerja_cepat(r))

    def env_proyek() -> dict:
        return kiriman.env_segar(root)

    def sadewa_berkala() -> None:
        """Sadewa membaca Insights sendiri bila sudah waktunya (dalang/sadewa.py)."""
        sadewa.otomatis(root, env=env_proyek())

    def gatotkaca_berkala() -> None:
        """Gatotkaca mengunggah konten Terjadwal yang jamnya tiba atau terlewat paling lama sehari (dalang/gatotkaca.py)."""
        gatotkaca.otomatis(root, env=env_proyek())

    def buffer_berkala() -> None:
        """Platform yang lewat Buffer: status kanal, kiriman yang tadi masih diproses, lalu konten yang jamnya tiba (dalang/buffer.py)."""
        env = env_proyek()
        buffer.segarkan(root, env=env)
        buffer.susul(root, env=env)
        buffer.otomatis(root, env=env)

    def facebook_berkala() -> None:
        """Facebook jalur langsung lewat Meta (dalang/facebook.py)."""
        if gatotkaca.jalur(root, "facebook") != "langsung":
            return
        env = env_proyek()
        facebook.segarkan(root, env=env)
        facebook.otomatis(root, env=env)

    def youtube_berkala() -> None:
        """Video yang jam tayangnya tiba atau terlewat paling lama sehari diunggah ke YouTube (dalang/youtube.py)."""
        youtube.otomatis(root, env=env_proyek())

    def instagram_berkala() -> None:
        """Status akun Instagram untuk Panggung (hanya membaca)."""
        if gatotkaca.jalur(root, "instagram") == "langsung":
            meta_web.segarkan_instagram(root, env_proyek())

    def tren_berkala() -> None:
        """Anoman menyegarkan tren dan sound sekali sehari (dalang/tren_harian.py)."""
        if tren_harian.otomatis(root, env=env_proyek()):
            pekerja_cepat(root)

    async def penjaga() -> None:
        while True:
            await asyncio.sleep(JEDA_PENJAGA)
            for tugas_berkala in (lanjutkan_antrean, gatotkaca_berkala, youtube_berkala, facebook_berkala, buffer_berkala,
                                  instagram_berkala, sadewa_berkala, tren_berkala):
                try:
                    await asyncio.to_thread(tugas_berkala)
                except Exception:  # noqa: BLE001  penjaga tidak boleh mati karena satu galat
                    pass

    @asynccontextmanager
    async def umur(_app):
        tugas_penjaga = asyncio.create_task(penjaga()) if otomatis else None
        try:
            yield
        finally:
            if tugas_penjaga:
                tugas_penjaga.cancel()

    app = FastAPI(title="Panggung Dalang", docs_url=None, redoc_url=None, lifespan=umur)
    ev_path = Path(events_file or events.events_path(root))

    @app.get("/", response_class=HTMLResponse)
    def index():
        dist_index = dist / "index.html"
        if dist_index.exists():
            return dist_index.read_text(encoding="utf-8")
        return ("<h3>Panggung Dalang belum dibangun</h3><p>Jalankan di folder <code>dalang/panggung/frontend</code>: "
                "<code>npm install</code> lalu <code>npm run build</code>, kemudian muat ulang halaman ini.</p>")

    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    FONT = {"PlusJakartaSans.ttf": "Plus_Jakarta_Sans/PlusJakartaSans-VariableFont_wght.ttf", "BebasNeue.ttf": "Bebas_Neue/BebasNeue-Regular.ttf"}

    @app.get("/fonts/{nama}")
    def font(nama: str):
        if nama not in FONT:
            raise HTTPException(404)
        for basis in (root / "racik" / "assets" / "fonts", root / "racik" / "assets" / "fonts"):
            if (basis / FONT[nama]).is_file():
                return FileResponse(basis / FONT[nama], media_type="font/ttf")
        raise HTTPException(404)

    @app.get("/media/{task_id}/reel.mp4")
    def media_reel(task_id: str):
        p = tugas_mod.reel_path(task_id, root)
        if p is None:
            raise HTTPException(404)
        return FileResponse(p, media_type="video/mp4")

    @app.get("/media/{task_id}/tanpa-musik.mp4")
    def media_tanpa_musik(task_id: str):
        if tugas_mod.reel_path(task_id, root) is None or not audio_tren.dipakai(task_id, root):
            raise HTTPException(404)
        try:
            p = audio_tren.buat_tanpa_musik(task_id, root)         # dibuat ulang bila videonya baru direvisi
        except audio_tren.AudioGagal as e:
            raise HTTPException(409, str(e))
        return FileResponse(p, media_type="video/mp4", filename=f"{task_id}_tanpa_musik.mp4")

    @app.get("/media/{task_id}/thumb.jpg")
    def media_thumb(task_id: str):
        reel = tugas_mod.reel_path(task_id, root)
        out = root / "racik" / "work" / task_id / "thumb.jpg"
        if reel is not None and (s := sampul.berkas(task_id, root)).is_file():     # sampul identitas = yang tampil di grid
            return FileResponse(s, media_type="image/jpeg", headers=SELALU_CEK)
        if reel is None and (daftar := gambar.hasil(task_id, root)):           # poster dan carousel: halaman pertama
            return FileResponse(daftar[0], media_type="image/jpeg", headers=SELALU_CEK)
        if reel is None or not buat_thumb(reel, out):
            raise HTTPException(404)
        return FileResponse(out, media_type="image/jpeg", headers=SELALU_CEK)

    @app.get("/media/{task_id}/gambar/{nomor}.jpg")
    def media_gambar(task_id: str, nomor: int):
        daftar = gambar.hasil(task_id, root)
        if not 1 <= nomor <= len(daftar):
            raise HTTPException(404)
        return FileResponse(daftar[nomor - 1], media_type="image/jpeg")

    @app.get("/media/{task_id}/suara.wav")
    def media_suara(task_id: str):
        """Rekaman voice over milik admin, untuk didengar ulang sebelum dipakai."""
        berkas = footage_pakai.rekaman_suara(task_id, root)         # sekaligus menolak ID yang bukan konten
        if berkas is None:
            raise HTTPException(404)
        return FileResponse(berkas)

    def tandai(evs: list[dict]) -> list[dict]:
        """Log tidak mencatat format; tanpa tanda `gambar` Panggung menyebut poster dan carousel sebagai video."""
        try:
            papan = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").list()
        except (BoardError, OSError, ValueError):
            return evs                                      # papan tak terbaca: kejadian tetap dikirim
        ids = {t.id for t in papan if t.format.value in gambar.FORMAT_GAMBAR}
        return [{**e, "gambar": True} if e.get("id_tugas") in ids else e for e in evs]

    @app.get("/api/kejadian")
    def api_kejadian(minggu: str):
        if not re.fullmatch(r"\d{4}-W\d{2}", minggu):
            raise HTTPException(422, "minggu tidak valid")
        src = replay if replay is not None else events.tanpa_yang_diarsipkan(
            events.read_events(ev_path, minggu), root / "data" / "logs" / "board.log", minggu)
        return JSONResponse(tandai(sorted(src, key=lambda e: e["ts"])))

    def jaga_tulis(request: Request, jenis: str = "application/json") -> None:
        """Permintaan yang mengubah sesuatu hanya dari halaman Panggung di komputer ini."""
        asal = request.headers.get("origin")
        host = urlsplit(f"//{request.headers.get('host', '')}").hostname
        if host not in host_boleh or (asal and urlsplit(asal).hostname not in host_boleh):
            raise HTTPException(403, "Hanya dari Panggung lokal.")
        if request.headers.get("x-panggung") != "1":
            raise HTTPException(403, "Header X-Panggung wajib.")
        if not request.headers.get("content-type", "").startswith(jenis):
            raise HTTPException(415, f"Kirim {jenis}.")
        if replay is not None:
            raise HTTPException(409, "Mode putar ulang: keputusan dinonaktifkan.")

    def mulai_revisi(task_id: str, catatan: str) -> str:
        job = revisi.antrekan(task_id, root, catatan)
        pekerja(root)
        return job["status"]

    @app.post("/api/kerja")
    async def api_kerja(request: Request):
        jaga_tulis(request)
        if not otomatis:
            raise HTTPException(409, "Kerja otomatis dimatikan. Jalankan perintahnya dari terminal atau Claude Code.")
        try:
            b = await request.json()
            jenis = b["jenis"]
            if jenis not in ("naskah", "rencana", "minggu", "video", "gambar"):
                raise ValueError
            sasaran = str(b["minggu"] if jenis in ("rencana", "minggu") else b["id"])
            if jenis == "minggu":                            # "ini" atau "depan": dihitung di sini supaya sama dengan papan
                y, w, _ = (date.today() + timedelta(days={"ini": 0, "depan": 7}[sasaran])).isocalendar()
                sasaran = f"{y}-W{w:02d}"
        except (ValueError, KeyError, TypeError):
            raise HTTPException(422, "Isi: jenis (naskah|video|gambar dengan id, rencana dengan minggu, atau minggu dengan ini|depan).")
        try:
            # diminta dari web: hasilnya kembali dikirim ke semua bot
            asal.hapus(root, *([sasaran] if jenis not in ("rencana", "minggu") else
                               [t.id for t in Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").list()
                                if t.minggu == sasaran]))
            if jenis == "video":
                sumber = b.get("sumber") or None             # None = animasi; folder | unggah = dari footage asli
                suara = b.get("suara") or None               # None = manusia bila ada audio di footage/masuk/<ID>/, selain itu tts
                job = revisi.antrekan_buat(sasaran, root, sumber, suara)
                pekerja(root)
            elif jenis == "gambar":
                job = gambar.antrekan(sasaran, root)
                pekerja(root)
            else:
                job = antrean.antrekan(jenis, sasaran, root)
                pekerja_cepat(root)
        except (revisi.RevisiGagal, antrean.AntreanGagal, OSError) as e:
            raise HTTPException(409, str(e))
        return {"sasaran": sasaran, "status": job["status"]}

    @app.post("/api/revisi")
    async def api_revisi(request: Request):
        jaga_tulis(request)
        if not otomatis:
            raise HTTPException(409, "Revisi otomatis dimatikan. Jalankan /edit <ID> di Claude Code.")
        try:
            b = await request.json()
            task_id = str(b["id"])
            catatan = " ".join(str(b.get("catatan") or "").split())[:persetujuan.MAKS_CATATAN]
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "Isi: id (catatan opsional: permintaan yang diubah).")
        try:
            asal.hapus(root, task_id)
            if catatan:
                catat_permintaan(task_id, catatan)
            return {"id": task_id, "revisi": mulai_revisi(task_id, catatan)}
        except (revisi.RevisiGagal, BoardError, OSError) as e:
            raise HTTPException(409, str(e))

    def catat_permintaan(task_id: str, catatan: str) -> None:
        """Permintaan revisi yang diubah admin dicatat di papan (jejak keputusan), hanya bila belum sedang dikerjakan."""
        board = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
        if board.get(task_id).status != Status.revisi_edit:
            raise revisi.RevisiGagal(f"{task_id} berstatus {board.get(task_id).status.value}, bukan Revisi edit.")
        lama = revisi.keadaan(task_id, root)
        if lama and lama["status"] in ("antre", "bekerja"):
            raise revisi.RevisiGagal(f"{task_id} sedang dikerjakan; tunggu selesai sebelum mengubah permintaan.")
        board.set_status(task_id, Status.revisi_edit, note=f"revisi admin: {catatan}", actor="admin(panggung)")

    @app.get("/api/pelajaran")
    def api_pelajaran():
        return {"pelajaran": [p for p in pelajaran.baca(root) if p.get("status") != "dihapus"], "agen": list(pelajaran.AGEN),
                "dipakai": sorted(pelajaran.DIPAKAI), "maks": pelajaran.MAKS_TEKS}

    @app.get("/api/laporan")
    def api_laporan():
        return laporan.susun(root)

    @app.get("/api/tren")
    def api_tren():
        return tren_harian.untuk_web(root, env=env_proyek())

    @app.get("/api/tren/nyangkut")
    def api_tren_nyangkut():
        return tren_harian.nyangkut(root)

    @app.post("/api/tren")
    async def api_tren_perbarui(request: Request):
        """Perbarui sekarang (selain sekali sehari yang otomatis)."""
        jaga_tulis(request)
        if not otomatis:
            raise HTTPException(409, "Kerja otomatis dimatikan. Jalankan python main.py dalang tren perbarui.")
        try:
            job = antrean.antrekan("tren", "harian", root)
        except antrean.AntreanGagal as e:
            raise HTTPException(409, str(e))
        pekerja_cepat(root)
        return {"status": job["status"]}

    @app.get("/api/ide")
    def api_ide():
        return permintaan.ide(root)

    @app.post("/api/permintaan")
    async def api_permintaan(request: Request):
        """Permintaan baru: buat kontennya (belum dikerjakan); bahan diunggah sesudah ini, lalu `/mulai`."""
        jaga_tulis(request)
        if not otomatis:
            raise HTTPException(409, "Kerja otomatis dimatikan; Permintaan baru butuh pekerja otomatis.")
        try:
            b = await request.json()
            isian = str(b["teks"]), str(b["pilar"]), str(b["bentuk"]), b.get("ada_video") is True
            jumlah = int(b.get("jumlah") or 0)                  # banyaknya foto (bentuk "foto": satu = poster, lebih = carousel)
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "Isi: teks, pilar, bentuk.")
        # video contoh diambil sebelum konten dicatat: tautan yang gagal tidak meninggalkan baris setengah jadi di jadwal
        contoh = str(b.get("contoh") or "").strip() if isian[2] == "video" else ""
        if contoh and referensi.tautan_dalam(contoh) == contoh:
            try:
                await run_in_threadpool(referensi.siapkan, contoh, root)
            except referensi.ReferensiGagal as e:
                raise HTTPException(409, "Video contoh tidak bisa diambil. Coba tautan lain (Instagram sering minta login). "
                                         f"Rincian: {str(e)[-160:]}")
        try:
            t = permintaan.buat(*isian, root, contoh=contoh, tanggal=str(b.get("tanggal") or ""), jam=str(b.get("jam") or ""), jumlah=jumlah,
                                pilih_hook=b.get("pilih_hook") is True)
        except (permintaan.PermintaanGagal, BoardError, OSError) as e:
            raise HTTPException(409, str(e))
        return {"id": t.id, "minggu": t.minggu, "tanggal": t.tanggal_tayang, "jam": t.jam_tayang, "judul": t.judul_kerja}

    @app.post("/api/permintaan/{task_id}/hook")
    async def api_hook(task_id: str, request: Request):
        jaga_tulis(request)
        try:
            nomor = int((await request.json())["nomor"])
        except (ValueError, KeyError, TypeError):
            raise HTTPException(422, "Isi: nomor.")
        try:
            return {"hook": permintaan.pilih_hook(task_id, nomor, root)}
        except (permintaan.PermintaanGagal, BoardError, OSError, ValueError) as e:
            raise HTTPException(409, str(e))

    @app.put("/api/permintaan/{task_id}/bahan")
    async def api_bahan(task_id: str, request: Request):
        """Satu berkas mentah (badan permintaan = isi berkas), ditulis mengalir supaya video besar tidak menumpuk di memori."""
        jaga_tulis(request, "application/octet-stream")
        try:
            tujuan = permintaan.tujuan_bahan(task_id, request.query_params.get("nama", ""), root)
        except (permintaan.PermintaanGagal, OSError) as e:
            raise HTTPException(409, str(e))
        sementara, byte = tujuan.with_name(tujuan.name + ".part"), 0
        try:
            with open(sementara, "wb") as f:
                async for potongan in request.stream():
                    byte += len(potongan)
                    if byte > permintaan.MAKS_BYTE:
                        raise HTTPException(413, f"Berkas lebih dari {permintaan.MAKS_BYTE // (1024 * 1024)} MB.")
                    await run_in_threadpool(f.write, potongan)
            if not byte:
                raise HTTPException(422, "Berkas kosong.")
            sementara.replace(tujuan)
        finally:
            sementara.unlink(missing_ok=True)
        return {"nama": tujuan.name, "byte": byte}

    @app.post("/api/permintaan/{task_id}/mulai")
    async def api_permintaan_mulai(task_id: str, request: Request):
        jaga_tulis(request)
        if not otomatis:
            raise HTTPException(409, "Kerja otomatis dimatikan; Permintaan baru butuh pekerja otomatis.")
        try:
            job = await run_in_threadpool(permintaan.mulai, task_id, root)
        except (permintaan.PermintaanGagal, BoardError, OSError) as e:
            raise HTTPException(409, str(e))
        pekerja_cepat(root)
        return {"id": task_id, "status": job["status"]}

    @app.post("/api/pelajaran")
    async def api_pelajaran_ubah(request: Request):
        """aksi: tambah (agen, teks) · ubah (id, teks, agen) · status (id, status) · usul (rangkum keputusan Anda, Groq)."""
        jaga_tulis(request)
        try:
            b = await request.json()
            aksi = b["aksi"]
            if aksi == "tambah":
                return pelajaran.tambah(str(b["agen"]), str(b["teks"]), root)
            if aksi == "ubah":
                return pelajaran.ubah(str(b["id"]), root, teks=str(b["teks"]), agen=str(b["agen"]))
            if aksi == "status":
                return pelajaran.putuskan(str(b["id"]), str(b["status"]), root)
            if aksi == "usul":
                return {"baru": len(await run_in_threadpool(pelajaran.usulkan, None, root))}
        except pelajaran.PelajaranGagal as e:
            raise HTTPException(409, str(e))
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "Isian pelajaran tidak lengkap.")
        raise HTTPException(422, "Aksi pelajaran tidak dikenal.")

    @app.post("/api/konten-baru")
    async def api_konten_baru(request: Request):
        jaga_tulis(request)
        try:
            b = await request.json()
            isian = [str(b[k]) for k in ("minggu", "pilar", "format", "tanggal", "jam", "judul")]
            cara = str(b.get("cara") or "animasi")
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "Isi: minggu, pilar, format, tanggal, jam, judul.")
        try:
            t = konten_mod.tambah(*isian, "admin(panggung)", root, cara=cara)
        except (konten_mod.KontenGagal, BoardError, OSError) as e:
            raise HTTPException(409, str(e))
        return {"id": t.id}

    @app.post("/api/konten-ubah")
    async def api_konten_ubah(request: Request):
        """Tanpa `yakin: true` hanya memperlihatkan akibatnya."""
        jaga_tulis(request)
        try:
            b = await request.json()
            task_id, isi, yakin = str(b["id"]), dict(b["perubahan"]), b.get("yakin") is True
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "Isi: id, perubahan, yakin.")
        try:
            if not yakin:
                return konten_mod.periksa_ubah(task_id, isi, root)
            asal.hapus(root, task_id)
            return konten_mod.ubah(task_id, isi, "admin(panggung)", root)
        except (konten_mod.KontenGagal, BoardError, OSError) as e:
            raise HTTPException(409, str(e))

    @app.post("/api/unggah-sekarang")
    async def api_unggah_sekarang(request: Request):
        """Terbitkan satu konten tanpa menunggu jamnya. Tanpa `yakin: true` hanya memperlihatkan akun tujuannya."""
        jaga_tulis(request)
        if not otomatis:
            raise HTTPException(409, "Unggah otomatis dimatikan di Panggung ini, jadi tidak ada yang akan mengirimnya.")
        try:
            b = await request.json()
            task_id, yakin = str(b["id"]), b.get("yakin") is True
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "Isi: id, yakin.")
        try:
            if not yakin:
                return unggah_sekarang.periksa(task_id, root, env=env_proyek())
            asal.hapus(root, task_id)
            return unggah_sekarang.jalankan(task_id, "Panggung", root, env=env_proyek())
        except (konten_mod.KontenGagal, BoardError, OSError) as e:
            raise HTTPException(409, str(e))

    @app.post("/api/hapus")
    async def api_hapus(request: Request):
        """Hapus = pindah ke arsip. Tanpa `yakin: true` hanya memperlihatkan apa yang akan dipindah."""
        jaga_tulis(request)
        try:
            b = await request.json()
            sasaran, yakin = str(b["sasaran"]), b.get("yakin") is True
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "Isi: sasaran (ID konten atau minggu), yakin (true untuk menjalankan).")
        try:
            if not yakin:
                return arsip.periksa(sasaran, root)
            return arsip.hapus(sasaran, "admin(panggung)", root)
        except (arsip.ArsipGagal, BoardError, OSError) as e:
            raise HTTPException(409, str(e))

    @app.get("/api/suara/{task_id}")
    def api_suara(task_id: str):
        try:
            return naskah_suara.info(task_id, root)
        except naskah_suara.NaskahGagal as e:
            raise HTTPException(409, str(e))

    @app.post("/api/suara")
    async def api_suara_ubah(request: Request):
        """Voice over sebelum video dibuat. aksi: periksa (teks) · simpan (teks) · saran · pilih (suara) · rekaman (data base64)."""
        jaga_tulis(request)
        try:
            b = await request.json()
            aksi, task_id = b["aksi"], str(b["id"])
            if aksi == "periksa":
                return naskah_suara.periksa(str(b["teks"]), root, task_id)
            if aksi == "simpan":
                return naskah_suara.simpan(task_id, str(b["teks"]), root)
            if aksi == "saran":
                return naskah_suara.pakai_saran(task_id, root)
            if aksi == "pilih":
                return naskah_suara.pilih_suara(task_id, str(b["suara"]), root)
            if aksi == "rekaman":
                data = base64.b64decode(str(b["data"]), validate=True)
                return await run_in_threadpool(naskah_suara.simpan_rekaman, task_id, data, root)
        except naskah_suara.NaskahGagal as e:
            raise HTTPException(409, str(e))
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            raise HTTPException(422, "Isian voice over tidak lengkap atau tidak terbaca.")
        raise HTTPException(422, "Aksi voice over tidak dikenal.")

    @app.post("/api/sound-tren")
    async def api_sound_tren(request: Request):
        """Konten ini diunggah admin sendiri dengan sound tren (aktif) atau kembali ke unggah otomatis."""
        jaga_tulis(request)
        try:
            b = await request.json()
            task_id, aktif = str(b["id"]), b.get("aktif") is True
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "Isi: id dan aktif.")
        if tugas_mod.reel_path(task_id, root) is None:             # sekaligus menolak ID yang bukan konten
            raise HTTPException(404, "Konten itu belum punya video.")
        try:
            await run_in_threadpool(audio_tren.pakai, task_id, aktif, root)
        except (audio_tren.AudioGagal, OSError) as e:
            raise HTTPException(409, str(e))
        return {"dipakai": aktif}

    def _ada_di_papan(task_id: str) -> bool:
        try:
            Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log").get(task_id)
            return True
        except Exception:                                      # papan tidak ada atau ID tidak dikenal
            return False

    @app.post("/api/lagu")
    async def api_lagu(request: Request):
        """Pasang lagu dari tautan YouTube ke video (aksi pasang), atau kembalikan video aslinya (aksi lepas)."""
        jaga_tulis(request)
        try:
            b = await request.json()
            task_id, aksi = str(b["id"]), str(b["aksi"])
            url = str(b["url"]).strip() if b.get("url") else None
            mulai = float(b["mulai"]) if b.get("mulai") not in (None, "") else None
            utama = bool(b["utama"]) if b.get("utama") is not None else None       # lagu jadi suara utama (tanpa narasi)
            volume = float(b["volume"]) if b.get("volume") not in (None, "") else None
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "Isi: id, aksi (pasang atau lepas), dan url lagu.")
        if aksi == "batal":                                  # hentikan unduhan lagu yang sedang berjalan
            return {"dibatalkan": lagu_luar.batal(task_id)}
        if tugas_mod.reel_path(task_id, root) is None and not _ada_di_papan(task_id):      # sebelum video jadi, lagu boleh dicatat
            raise HTTPException(404, "Konten itu tidak ada.")
        if aksi not in ("pasang", "lepas"):
            raise HTTPException(422, "Aksi harus pasang, lepas, atau batal.")
        try:
            if aksi == "lepas":
                await run_in_threadpool(lagu_luar.lepas, task_id, root)
                return {"lagu": None}
            return {"lagu": await run_in_threadpool(lambda: lagu_luar.pasang(task_id, url, mulai=mulai, utama=utama, volume=volume, root=root))}
        except (lagu_luar.LaguGagal, OSError) as e:
            raise HTTPException(409, str(e))

    @app.post("/api/musik-latar")
    async def api_musik_latar(request: Request):
        """Musik latar satu video: otomatis, tanpa, atau lagu dari config/musik.yaml. Video yang sudah jadi langsung diganti audionya."""
        jaga_tulis(request)
        try:
            b = await request.json()
            task_id, lagu, volume = str(b["id"]), str(b["lagu"]), str(b.get("volume") or "sedang")
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "Isi: id, lagu, dan volume.")
        if tugas_mod.reel_path(task_id, root) is None and not _ada_di_papan(task_id):
            raise HTTPException(404, "Konten itu tidak ada.")
        try:
            return {"latar": await run_in_threadpool(musik_latar.atur, task_id, lagu, volume, root)}
        except (musik_latar.MusikLatarGagal, OSError) as e:
            raise HTTPException(409, str(e))

    @app.get("/api/lagu-latar/{id_lagu}")
    def api_dengar_latar(id_lagu: str):
        """Lagu pustaka untuk didengarkan admin; diunduh dulu bila belum ada."""
        try:
            return FileResponse(musik_latar.ambil(id_lagu, root))
        except musik_latar.MusikLatarGagal as e:
            raise HTTPException(404, str(e))

    @app.get("/api/arsip")
    def api_arsip():
        return {"arsip": arsip.daftar(root)}

    @app.post("/api/musnahkan")
    async def api_musnahkan(request: Request):
        """Hapus selamanya satu arsip; `ketik` harus sama dengan sasarannya. Hanya dari Panggung lokal (tidak ada di bot)."""
        jaga_tulis(request)
        try:
            b = await request.json()
            nama, ketik = str(b["nama"]), str(b["ketik"])
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "Isi: nama arsip dan ketik (sasarannya).")
        try:
            return arsip.musnahkan(nama, ketik, "admin(panggung)", root)
        except (arsip.ArsipGagal, OSError) as e:
            raise HTTPException(409, str(e))

    @app.post("/api/pulihkan")
    async def api_pulihkan(request: Request):
        jaga_tulis(request)
        try:
            nama = str((await request.json())["nama"])
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "Isi: nama arsip.")
        try:
            return arsip.pulihkan(nama, "admin(panggung)", root)
        except (arsip.ArsipGagal, BoardError, OSError) as e:
            raise HTTPException(409, str(e))

    @app.post("/api/loloskan")
    async def api_loloskan(request: Request):
        """Pengecualian admin: loloskan satu konten yang ditolak QA (tetap perlu disetujui tayang)."""
        jaga_tulis(request)
        try:
            sasaran = str((await request.json())["id"])
        except (ValueError, KeyError, TypeError):
            raise HTTPException(422, "Isi: id konten.")
        board = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
        try:
            t = persetujuan.loloskan_qa(board, sasaran, "Panggung", root)
        except (persetujuan.PutusanGagal, BoardError) as e:
            raise HTTPException(409, str(e))
        return {"diubah": [{"id": t.id, "status": t.status.value}]}

    @app.post("/api/putusan")
    async def api_putusan(request: Request):
        jaga_tulis(request)
        try:
            b = await request.json()
            jenis = b["jenis"]
            if jenis == "tayang":
                putusan, sasaran = b["putusan"], str(b["id"])
                if putusan not in ("setuju", "revisi"):
                    raise ValueError
            elif jenis == "rencana":
                putusan, sasaran, keputusan = None, str(b["minggu"]), b["keputusan"]
                if not isinstance(keputusan, list) or not all(isinstance(k, dict) for k in keputusan):
                    raise ValueError
            else:
                raise ValueError
        except (ValueError, KeyError, TypeError):
            raise HTTPException(422, "Isi: jenis tayang (id, putusan setuju|revisi) atau jenis rencana (minggu, keputusan[]). "
                                     "Bila Panggung baru dibangun ulang, nyalakan ulang servernya.")
        board = Board(root / "data" / "board.csv", root / "data" / "logs" / "board.log")
        try:
            if jenis == "tayang":
                hasil = [persetujuan.putuskan_tayang(board, sasaran, putusan == "setuju", "Panggung", str(b.get("catatan") or ""))]
            else:
                hasil = persetujuan.putuskan_rencana(board, sasaran, keputusan, "Panggung")
        except (persetujuan.PutusanGagal, BoardError) as e:
            raise HTTPException(409, str(e))
        if not hasil:
            raise HTTPException(409, "Tidak ada konten yang menunggu keputusan.")
        asal.hapus(root, *[t.id for t in hasil])
        balasan = {"diubah": [{"id": t.id, "status": t.status.value} for t in hasil]}
        if otomatis and jenis == "rencana":
            balasan.update(keputusan_mod.bagi_kerja(root, sasaran, hasil, pekerja_cepat))
        if otomatis and jenis == "tayang" and putusan == "revisi":
            try:                                    # keputusan sudah tercatat; gagal menyalakan pekerja tidak membatalkannya
                balasan["revisi"] = mulai_revisi(sasaran, str(b.get("catatan") or ""))
            except (revisi.RevisiGagal, OSError) as e:
                balasan["revisi_galat"] = str(e)
        return balasan

    @app.get("/api/tugas")
    def api_tugas(minggu: str | None = None):
        return tugas_mod.hitung(root, minggu, ev_path=ev_path)

    @app.get("/api/konten")
    def api_konten():
        return tugas_mod.semua(root, ev_path=ev_path)

    youtube_web.pasang(app, root, jaga_tulis, host_boleh, lambda: httpx.Client(timeout=30))
    buffer_web.pasang(app, root, lambda: httpx.Client(timeout=30))
    mulai_web.pasang(app, root, jaga_tulis, lambda: httpx.Client(timeout=30))
    atur_web.pasang(app, root, jaga_tulis)
    meta_web.pasang(app, root, lambda: httpx.Client(timeout=30))

    @app.get("/api/tentang")
    def api_tentang():
        return tentang.ringkas(root)

    @app.get("/api/info")
    def info():
        return {"mode": mode_label, "kecepatan": kecepatan, "agen": events.AGEN, "tokoh": events.TOKOH, "otomatis": otomatis}

    @app.get("/api/terakhir")
    def terakhir(n: int = 10):
        src = replay if replay is not None else events.read_events(ev_path)
        return JSONResponse(tandai(sorted(src, key=lambda e: e["ts"])[-max(1, min(n, 500)):]))

    @app.get("/api/langkah")
    def api_langkah(minggu: str | None = None):
        return langkah.hitung(root, minggu)

    @app.get("/api/timeline")
    def api_timeline(minggu: str):
        return events.export_timeline(minggu, ev_path)

    async def stream_live():
        pos = ev_path.stat().st_size if ev_path.exists() else 0     # hanya kejadian BARU
        idle = 0
        while True:
            await asyncio.sleep(0.5)
            if ev_path.exists() and ev_path.stat().st_size > pos:
                with open(ev_path, "rb") as f:
                    f.seek(pos)
                    chunk = f.read()
                    pos = f.tell()
                baru = []
                for line in chunk.decode("utf-8", "replace").splitlines():
                    try:
                        baru.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
                for e in tandai([x for x in baru if isinstance(x, dict)]):
                    yield f"data: {json.dumps(e, ensure_ascii=False)}\n\n"
                idle = 0
            else:
                idle += 1
                if idle % 30 == 0:
                    yield ": ping\n\n"

    async def stream_replay():
        for jeda, e in jadwal_replay(tandai(replay or []), kecepatan):
            await asyncio.sleep(jeda)
            yield f"data: {json.dumps(e, ensure_ascii=False)}\n\n"
        yield "event: selesai\ndata: {}\n\n"

    @app.get("/events")
    def sse():
        gen = stream_replay() if replay is not None else stream_live()
        return StreamingResponse(gen, media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    return app
