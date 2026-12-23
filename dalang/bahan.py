"""Cepot melihat bahan (22 Des 2026): sebelum naskah ditulis, foto dan satu frame tiap video di footage/masuk/<ID>/ dibaca
Claude sekali, tanpa alat apa pun (gambar dikirim di dalam pesan). Hasilnya data/tasks/<ID>/bahan.json: bekal Cepot supaya
naskah cocok dengan gambarnya, dan peringatan untuk admin. Gagal atau kuota habis = naskah tetap jalan tanpa bekal ini.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from dalang import footage, footage_pakai, kuota, referensi
from dalang.llm import LLMClient, LLMError, extract_json

ROOT = Path(__file__).resolve().parent.parent
FOTO = {".jpg", ".jpeg", ".png", ".webp"}
MAKS_GAMBAR = 8
SISI = 480                              # hemat kuota: sisi terpanjang gambar yang dikirim
MODEL_BAWAAN = "claude-sonnet-5-6"
BATAS_DETIK = 180


def _berkas(task_id: str, root: Path) -> Path:
    return root / "data" / "tasks" / task_id / "bahan.json"


def baca(task_id: str, root: Path = ROOT) -> dict:
    try:
        d = json.loads(_berkas(task_id, root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def daftar(task_id: str, root: Path = ROOT) -> list[Path]:
    """Foto dan video unggahan; klip `foto_*.mp4` buatan program dari foto tidak dihitung dua kali."""
    folder = footage_pakai.folder_unggah(task_id, root)
    if not footage_pakai.ID_RE.match(task_id) or not folder.is_dir():
        return []
    semua = sorted(p for p in folder.iterdir() if p.suffix.lower() in FOTO | footage_pakai.VIDEO)
    foto = {p.stem for p in semua if p.suffix.lower() in FOTO}
    return [p for p in semua if not (p.name.startswith("foto_") and p.stem[5:] in foto)][:MAKS_GAMBAR]


def _cuplik(sumber: Path, tujuan: Path) -> bool:
    """Satu gambar kecil: foto apa adanya, video diambil dari tengahnya."""
    exe = shutil.which("ffmpeg")
    if not exe:
        return False
    sebelum = []
    if sumber.suffix.lower() in footage_pakai.VIDEO:
        try:
            sebelum = ["-ss", f"{footage.probe(sumber)[0] / 2:.2f}"]
        except Exception:
            return False
    saring = f"scale=w='min({SISI},iw)':h='min({SISI},ih)':force_original_aspect_ratio=decrease"
    subprocess.run([exe, "-v", "error", "-y", *sebelum, "-i", str(sumber), "-vf", saring, "-frames:v", "1", str(tujuan)],
                   capture_output=True, timeout=60)
    return tujuan.is_file()


def _pesan(nama_aturan: str, teks: str, gambar: list[tuple[str, bytes]], root: Path) -> str:
    """Satu baris stream-json berisi aturan, teks, dan gambar berlabel."""
    berkas = root / "prompts" / nama_aturan
    aturan = (berkas if berkas.exists() else ROOT / "prompts" / nama_aturan).read_text(encoding="utf-8")
    isi = [{"type": "text", "text": f"{aturan}\n{teks}"}]
    for nama, data in gambar:
        isi += [{"type": "text", "text": f"Berkas: {nama}"},
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(data).decode()}}]
    return json.dumps({"type": "user", "message": {"role": "user", "content": isi}}, ensure_ascii=False) + "\n"


def perintah(exe: str, model: str) -> list[str]:
    return [exe, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--restricted",
            "--safe-mode", "--strict-mcp-config", "--permission-mode", "dontAsk", "--permission-prompts", "none",
            "--no-session-persistence", "--model", model, "--tools", ""]


def lihat(task_id: str, root: Path = ROOT, permintaan: str = "", jalankan=subprocess.run) -> dict:
    """Hasil melihat bahan; {} bila tidak ada bahan atau tidak bisa dibaca. Bahan yang sama tidak dibaca ulang."""
    bahan = daftar(task_id, root)
    if not bahan:
        return {}
    sidik = [f"{p.name}:{p.stat().st_size}" for p in bahan]
    if (lama := baca(task_id, root)).get("sidik") == sidik:
        return lama
    with tempfile.TemporaryDirectory() as tmp:
        gambar = [(p.name, k.read_bytes()) for i, p in enumerate(bahan) if _cuplik(p, k := Path(tmp) / f"{i}.jpg")]
    if not gambar or not (d := _tanya("lihat_bahan.md", f"Permintaan admin (data): {permintaan or '-'}", gambar, root, jalankan)):
        return {}
    hasil = {"sidik": sidik, "ringkasan": str(d.get("ringkasan") or "")[:400],
             "berkas": [{"nama": str(b.get("nama"))[:80], "isi": str(b.get("isi"))[:200]} for b in d.get("berkas") or []
                        if isinstance(b, dict)][:MAKS_GAMBAR],
             "peringatan": [str(x)[:200] for x in d.get("peringatan") or []][:5]}
    _simpan(_berkas(task_id, root), hasil)
    return hasil


def baca_contoh(task_id: str, root: Path = ROOT) -> dict:
    try:
        d = json.loads((root / "data" / "tasks" / task_id / "contoh.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def bedah_contoh(task_id: str, url: str, root: Path = ROOT, permintaan: str = "", jalankan=subprocess.run,
                 siapkan=referensi.siapkan) -> dict:
    """Pola video contoh (lembar frame + ucapan) untuk Cepot → data/tasks/<ID>/contoh.json. {} bila tidak bisa dibedah."""
    if (lama := baca_contoh(task_id, root)).get("url") == url:
        return lama
    try:
        info = siapkan(url, root)
        lembar = (root / info["lembar"]).read_bytes()
    except (referensi.ReferensiGagal, OSError, KeyError) as e:
        print(f"{task_id}: video contoh tidak bisa dibedah ({str(e)[:150]}).", flush=True)
        return {}
    ucapan = " ".join(str(u.get("text", "")).strip() for u in info.get("ucapan") or [])[:800]
    teks = (f"Permintaan admin (data): {permintaan or '-'}\nDurasi {info.get('durasi')} dtk, {info.get('shot')} bidikan. "
            f"Frame pada detik: {info.get('waktu_frame')}.\nUcapan di video (data): {ucapan or '-'}")
    if not (d := _tanya("bedah_contoh.md", teks, [("lembar frame", lembar)], root, jalankan)):
        return {}
    hasil = {"url": url, "durasi": info.get("durasi"), "pembuka": str(d.get("pembuka") or "")[:300],
             "susunan": [str(x)[:200] for x in d.get("susunan") or []][:8], "daya_tarik": str(d.get("daya_tarik") or "")[:300]}
    _simpan(root / "data" / "tasks" / task_id / "contoh.json", hasil)
    return hasil


def _simpan(f: Path, isi: dict) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(isi, ensure_ascii=False, indent=1), encoding="utf-8")


def _tanya(aturan: str, teks: str, gambar: list[tuple[str, bytes]], root: Path, jalankan) -> dict:
    """Satu pertanyaan bergambar ke Claude tanpa alat. {} bila tidak bisa (kuota habis, gagal, jawaban rusak)."""
    from dalang.revisi import lingkungan_claude

    exe = shutil.which("claude")
    if not exe or kuota.jeda(root):
        return {}
    model = os.getenv("BAHAN_MODEL") or MODEL_BAWAAN
    try:
        r = jalankan(perintah(exe, model), cwd=root, input=_pesan(aturan, teks, gambar, root), capture_output=True, text=True,
                     encoding="utf-8", errors="replace", env=lingkungan_claude(dict(os.environ)), timeout=BATAS_DETIK,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        akhir = next(d for b in reversed(r.stdout.splitlines()) if b.startswith("{") and (d := json.loads(b)).get("type") == "result")
        if akhir.get("is_error"):
            raise LLMError(str(akhir.get("result"))[:200])
        d = extract_json(str(akhir.get("result")))
    except (OSError, ValueError, KeyError, AttributeError, StopIteration, LLMError, subprocess.SubprocessError) as e:
        print(f"Claude tidak bisa melihat gambar ({type(e).__name__}); naskah ditulis tanpa bekal ini.", flush=True)
        return {}
    u = akhir.get("usage") or {}
    masuk = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    LLMClient("bahan", models=[model], root=root)._cost(f"claude-cli/{model}", {"prompt_tokens": masuk, "completion_tokens": int(u.get("output_tokens") or 0)}, 0.0, False)
    return d
