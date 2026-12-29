---
name: racik-footage
description: ATURAN TEKNIS (bukan gaya) untuk video Remotion dari footage asli satu tugas Dalang: jalur berkas, kontrak data.json dan komponen Klip, zona aman, ukuran huruf, caption.json, perintah cek. Ritme potong, zoom, peralihan, teks, dan hook datang dari RESEP (`racik/resep/*.yaml`).
---

# Racik Footage: aturan teknis

Hanya kontrak teknis. Cara memotong dan menyusun ditetapkan resep untuk konten ini dan contoh dari skill yang ditunjuknya.
Jangan menambahkan arahan gaya ke berkas ini.

## Aturan mutlak
- Footage asli apa adanya (potong, kecepatan, crop 9:16); jangan menggambar ulang adegan. Adegan `layak: false` tidak dipakai.
- Footage hanya yang tercatat di `footage/LICENSES.csv` atau `footage/masuk/<ID>/` (unggahan operator). Audio klip mati (`volume` 0)
  kecuali resep berbasis podcast/bicara yang memakai suara klip; suara lain dibuat program.
- Tokoh dan fakta hanya dari `config/tokoh.yaml`, `config/akun.yaml`, `kreatif.json`, brief; tanpa harga di sumber, jangan tampilkan angka; `[HARGA]`
  tidak boleh lolos. Footage stok bukan dokumentasi Gang Sakedap: jangan menyebutnya kejadian nyata.
- Jangan melabeli klip sebagai tempat/unit/orang yang tidak tampak.
- Tidak menulis status papan tugas. `src/kit/` hanya diubah dengan persetujuan operator.

## Berkas
- Kode: `racik/remotion/src/videos/<ID>/Video.tsx` (ekspor `Video`; pendaftaran oleh program).
- Bahan: `racik/remotion/public/<ID>/data.json` (`durasi`, `klip[]`, `adegan[]` dengan `crop`, `kata[]`, `frasa[]`, `preset`, `brand`,
  `audio.narasi`), `racik/work/<ID>/lembar_kontak_*.jpg` dan `adegan.txt`, `kreatif.json`, `config/akun.yaml`.
- Komponen kit: `Klip` (`file`, `mulai` detik di klip SUMBER, `speed`, `mode` `cover`|`blur_pad`, `cx`, `zoom`, `durasi`; sumber
  terpakai = durasi × speed), `TeksFootage`, `KartuIkuti`, `AMAN`, `FONT_JUDUL`, `WARNA`, komponen resep di `src/kit/resep/`.
- Wajib: `data/tasks/<ID>/caption.json` = `{"caption": "…", "hashtags": ["#…"]}`, hook di baris pertama, penutup.
- Musik dan efek: `racik/work/<ID>/musik.json`, contoh `{"lagu": "auto", "hening": [[17.2, 17.8]], "sfx": [{"t": 2.1, "jenis": "whoosh"}]}`;
  `lagu` = `auto` atau satu id dari `config/musik.yaml`.

## Kontrak tampilan (diperiksa program/QA)
- Hook di detik 0, selesai ≤ 3 dtk; CTA (`KartuIkuti`) ≥ 2 dtk terakhir; durasi total ±10% dari yang ditetapkan.
- Tiap klip sesuai isi yang diucapkan; tidak ada frame hitam; subjek tidak terpotong.
- Zona aman: teks utama x=108–900, y=269–1248, minimal 72 px (teks lain yang wajib terbaca minimal 48 px); maksimal 2 baris.
- Font Anton + Plus Jakarta Sans; warna token tema.
- Impor terbatas seperti di prompt tugas; video footage lewat `Klip`, bukan `<Video>` langsung.

## Cek
- Tipe: `python main.py racik typecheck`. Frame: `stills` → `lembar_stills.jpg` (≤ 480 px); maksimal 2 putaran.
- Render, QA, dan serah terima dikerjakan program. Jawaban akhir 1–3 kalimat: resep yang diikuti, klip yang dipakai, hal yang perlu ditinjau.
