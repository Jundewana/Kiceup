"""Pesan teknis (nama berkas, nama cek QA, alamat folder) menjadi bahasa sehari-hari untuk pegawai. Cermin dari
dalang/panggung/frontend/src/pesan.ts: ubah keduanya bersamaan."""
from __future__ import annotations

import re

NAMA = [
    (r"narasi\.txt", "naskah suara"), (r"Video\.tsx", "video"), (r"qa\.json", "hasil pemeriksaan"),
    (r"caption\.json", "caption"), (r"kreatif\.json", "naskah Cepot"), (r"reel\.mp4", "video jadi"),
    (r"brand\.yaml", "data merek"), (r"data\.json", "data video"), (r"musik\.json", "pengaturan musik"),
    (r"\bindex\.ts\b", "daftar video"),
]

CEK = {
    "bahan_akhir": "Bahan video belum lengkap", "fakta": "Ada fakta yang tidak cocok dengan data resmi", "nomor_kontak": "Nomor kontak tidak sesuai",
    "hook_3_detik": "Pembuka kurang kuat", "cta_ada": "Ajakan di akhir belum ada", "caption_baris_pertama": "Baris pertama caption lemah",
    "hashtag_pilar": "Hashtag belum sesuai", "lisensi_footage": "Lisensi klip belum jelas", "render_resolusi": "Ukuran video tidak sesuai",
    "render_fps": "Kecepatan frame video tidak sesuai", "render_durasi": "Panjang video tidak sesuai rencana",
}


def rapikan(teks: str | None) -> str:
    s = (teks or "").strip()
    if not s:
        return ""
    s = re.sub(r"^TIDAK BISA:\s*", "Nakula belum bisa mengerjakannya: ", s, flags=re.I)
    s = re.sub(r"^([a-z0-9]+(?:_[a-z0-9]+)+|fakta):\s*", lambda m: f"{CEK[m.group(1)]}: " if m.group(1) in CEK else "", s)
    for pola, ganti in NAMA:
        s = re.sub(pola, ganti, s, flags=re.I)
    s = re.sub(r"\b[\w-]+\.(?:json|tsx?|ya?ml|csv|py|md|jsonl)\b", "berkas", s, flags=re.I)
    s = re.sub(r"\b(?:data|racik)/[\w./-]+", "berkas", s)
    s = re.sub(r"^Caption kosong\s*[–-]\s*", "Caption kosong: ", s, flags=re.I)
    return re.sub(r"\s+", " ", s.replace("`", "").replace("**", ""))
