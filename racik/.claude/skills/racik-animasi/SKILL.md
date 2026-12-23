---
name: racik-animasi
description: ATURAN TEKNIS (bukan gaya) untuk video animasi Remotion satu tugas Dalang (ID seperti T49-01): jalur berkas, kontrak data.json, kit, zona aman, ukuran huruf, caption.json, perintah cek. Gaya, ritme, gerak, dan susunan datang dari RESEP (`racik/resep/*.yaml`), bukan dari sini.
---

# Racik Animasi: aturan teknis

Skill ini hanya memuat kontrak teknis. Cara menyunting (ritme, gerak kamera, jenis peralihan, kepadatan pop-up, gaya hook)
ditetapkan resep yang dipilih Kresna untuk konten ini dan contoh dari skill yang ditunjuk resep itu. Jangan menambahkan arahan
gaya ke berkas ini.

## Aturan mutlak
- Tanpa API LLM dan tanpa footage. Suara dibuat program (Gemini TTS, cadangan Edge) dari `narasi.txt`; Nakula tidak membuat suara.
- Tokoh dan fakta hanya dari `config/tokoh.yaml`, `config/akun.yaml`, `data/tasks/<ID>/kreatif.json`, brief. Tidak ada harga di sumber: jangan tampilkan
  angka; `[HARGA]` tidak boleh lolos. Nama akun di layar selalu dari `data.brand`, jangan diketik.
- Animasi hanya dari `useCurrentFrame()`/`useDetik()`. CSS transition/animation tidak ter-render. `useFrame` (three) dilarang.
- Tidak menulis status papan tugas; status lewat CLI `dalang`.
- Komponen baru khusus video ditaruh di folder videonya. `src/kit/` diubah hanya dengan persetujuan operator.

## Berkas
- Kode: `racik/remotion/src/videos/<ID>/Video.tsx` (ekspor `Video`; pendaftaran di `src/videos/index.ts` oleh program).
- Narasi: `data/tasks/<ID>/narasi.txt` (±2,5 kata/dtk; satu ide per kalimat). Program membuat ulang suara dan data.json sesudah berubah.
- Bahan baca: `racik/remotion/public/<ID>/data.json` (`durasi`, `kata[]`, `frasa[]` start/end detik absolut, `brand`, `gaya`,
  `audio.narasi`), `kreatif.json`, `config/akun.yaml`, `racik/work/<ID>/lembar_stills.jpg` (cek frame).
- Wajib: `data/tasks/<ID>/caption.json` = `{"caption": "…", "hashtags": ["#…"]}`, hook di baris pertama, penutup. QA menolak
  bila tidak ada, atau bila kode/narasi berubah sesudah render.
- Musik dan efek suara: `racik/work/<ID>/musik.json` (hanya aset tercatat di `racik/assets/**/LICENSES.csv`).

## Kontrak tampilan (diperiksa program/QA)
- Hook terlihat di detik 0 dan selesai ≤ 3 dtk. CTA (`KartuIkuti`, data brand) tampil ≥ 2 dtk terakhir.
- Zona aman Instagram: teks utama di x=108–900, y=269–1248; ukuran minimal 72 px (teks lain yang wajib terbaca minimal 48 px).
  Teks maksimal 2 baris di layar. Kanan atas dan tepi bawah dibiarkan kosong (antarmuka aplikasi).
- Font hanya Anton (judul) dan Plus Jakarta Sans (isi); warna dari `WARNA`/token tema, bukan hex mati.
- Teks layar lewat atribut `teks`, `judul`, `label`, `papan`, `baris`, atau teks JSX biasa agar QA bisa membacanya.
- `waktuKata(data, 'kata', detikAwalAdegan)` mencocokkan awalan kata ("jas" kena "jasa"): selalu beri detik awal.
- Bentuk benda (motor, helm, orang) bebas dirancang. Kendaraan yang berjalan menempel pada jalannya bila ada jalan (jalan
  perspektif = posisi dihitung dari kurva jalan yang sama). Tidak ada benda melayang atau menembus tanpa alasan cerita.
- Impor hanya dari `react`, `remotion`, `../../kit`, `../../kit3d`, `three`, `@react-three/fiber`, `@remotion/three`,
  `@remotion/transitions`, `@remotion/shapes`, `@remotion/paths`, `@remotion/motion-blur`, `@remotion/effects`, atau `./Nama`.

## Kit yang tersedia (daftar, bukan anjuran; lihat `src/kit/index.ts`)
Waktu `useData`, `useDetik`, `waktuKata`, `waktuTiapKata`; panggung `Adegan`, `Kamera`, `Latar`, `Sapuan`; teks `Judul`, `Label`,
`Subtitle`, `Cap`; objek `Stiker`, `Ikon`, `Motor`, `Pemandangan`, `PetaRute`, `Rumah`, `Ruang`, `Tokoh` (orang lewat), `KartuIkuti`; tema `WARNA`,
`AMAN`, `FONT_JUDUL`, `FONT_ISI`; komponen resep di `src/kit/resep/` (lihat resep untuk yang dipakai).

## Gambar penjelas (`../../kit`, sumber `src/kit/jelas/`)
Untuk sebab, cara kerja, perbandingan, dan urutan. Semua waktu detik absolut (`waktuKata`); isi `gambar` SVG berpusat di (0,0), ±200 × 200.
- `<Belah mulai sampai dari={[x, y]} label="…">isi SVG −100..100</Belah>`: kaca pembesar dari titik `dari`; isinya kamu gerakkan sendiri.
  Pilih `x`, `y` supaya garis pembesarnya tidak melewati wajah tokoh.
- `<Alur sampai langkah={[{teks: '…', mulai, gambar?, warna?}]} />`: maks 4 kotak, `teks` ≤ 3 kata.
- `<Banding mulai sampai kiri={{label: '…', nilai, gambar?, teks?}} kanan={{…}} />`: `nilai` hanya perbandingan tinggi; `teks` (angka) dari naskah saja.
- `<GarisWaktu sampai titik={[{label: '…', teks: '…', mulai, gambar?}]} />`: maks 4 titik.

## Tokoh tetap Gang Sakedap (`../../kit`, sumber `src/kit/sakedap/`)
Bentuk dan warnanya kanon: jangan digambar ulang, diwarnai, atau ditutupi. `x` = tengah, `y` = telapak kaki, `ukuran` = tinggi px.
- `Ujang`, `Euis`: `ekspresi` biasa | senang | kaget | marah | capek; `aksi` diam | gestur | lambai | tunjuk | jempol | pinggang |
  angkat | jalan | tepok | minum (`minum` hanya Euis). Euis selalu memegang mug, isyaratnya tangan satunya.
- `MangGalon`: ekspresi sama; `aksi` diam | lompat | condong | geleng. Air ikut ekspresi; `air={0..1}` memaksanya. Tanpa tangan dan kaki.
- `PakDudung`: hanya bayangan, tanpa `ekspresi`; `aksi` diam | sandal | tunjuk | buku | jalan.
- `Kosan`: `pintu={0..1}`, `malam`, `diPintu={<PakDudung x={PINTU.x} y={PINTU.lantai} ukuran={780} />}`. Tokoh lain berdiri di y 1470-1535 dan x 150-890
  (tinggi Ujang/Euis ±750, Mang Galon ±375): di bawah y 1536 dan di kanan x 910 tertutup tombol Reels.
- `ekspresi` dan `aksi` menerima satu nilai atau urutan waktu: `ekspresi={[[0, 'biasa'], [waktuKata(data, 'Pak Dudung', 3), 'kaget']]}`.
- Mulut bergerak sendiri mengikuti dialog di `narasi.txt`; `bicara` tidak perlu diisi (`bicara={[]}` = diam). `lirik={[x, y]}` (-1..1) = arah
  pandang, `arah={-1}` = dicerminkan. `jalan` hanya menggerakkan badan; perpindahannya lewat `x`.

## Suara tokoh (dialog di `narasi.txt`)
Satu baris satu ucapan; program merekam tiap baris dengan suara tokohnya (resep: `config/suara.yaml`, jangan diubah).
```
Euis (panik): Pak Dudung di depan!
Ujang: Tenang, saya yakin.

Mang Galon: Hidup mah isi ulang.
Tiga menit kemudian.
```
- Baris kosong = jeda lebih panjang (sebelum punchline). Baris tanpa nama = narator. Nama tokoh dan gaya tidak diucapkan.
- Gaya terdaftar: `Euis (panik)`, `Euis (capek)`. Gaya lain boleh, singkat: `Ujang (berbisik)`. Tanpa gaya = cara bicara biasanya.
- Kalimat khas ditulis persis seperti di `config/tokoh.yaml`; rekamannya sudah dipilih operator.
- Hanya tokoh `aktif`. Nama salah ketik ditolak program.
- `data.ucapan[]` = `{tokoh, nama, start, end, text, blup?}`: pakai untuk waktu balon dialog, ekspresi, dan sorotan. `blup` = detik bunyi
  gelembung sesudah ucapan terakhir Mang Galon (cocok untuk `aksi` lompat). `bicara(data, 'ujang')` = semua rentang bicaranya
  (id: ujang, euis, galon, dudung).

## 3D (hanya bila blok "Jenis animasi" di prompt tugas menyebut 3D, atau admin memintanya)
`import {…} from '../../kit3d'`. Satu `Panggung3D` per `Adegan`; teks 2D di luar kanvas; teks di papan 3D lewat atribut `teks`/`nama`.
Bingkai 9:16: sudut horizontal ±23° pada fov 40. `@react-three/postprocessing` tidak jalan. Render 3D memakai `--gl=vulkan`
otomatis; cek `stills` dulu.

## Cek
- Tipe: `python main.py racik typecheck`. Frame: `python main.py racik stills <ID>` lalu lihat `lembar_stills.jpg` (≤ 480 px):
  hook terbaca di 0 dtk, teks tidak terpotong/bertumpuk, zona aman, kontras. Maksimal 2 putaran perbaikan.
- Render dan penyerahan dikerjakan program (`racik render`, `dalang edit-selesai`, `dalang qa`). Jawaban akhir 1–3 kalimat:
  resep yang diikuti, jumlah adegan, durasi, hal yang perlu ditinjau.
