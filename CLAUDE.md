# CLAUDE.md: Gang Sakedap

Sistem multi-agen yang membuat video pendek untuk akun hiburan **Gang Sakedap**: riset → rencana → naskah → video → QA → persetujuan →
unggah → baca angka. Tidak terikat merek dan tidak menjual apa pun. Ukurannya follower dan view.

Rancangan, dunia, tokoh, dan tahap kerja: `docs/superpowers/specs/2026-12-23-gang-sakedap-design.md`. Baca sebelum menambah fitur.

## Agen

| Peran | Tokoh | Prompt | Hasil |
|---|---|---|---|
| Orkestrator | Dalang | `prompts/dalang_chat.md` | papan tugas |
| Riset | Anoman | `prompts/riset.md` | `data/briefs/<minggu>.md` |
| Perencana | Kresna | `prompts/perencana.md` | `data/plans/<minggu>.json` |
| Kreatif | Cepot | `prompts/kreatif.md` | `data/tasks/<ID>/kreatif.json` |
| Video dan gambar | Nakula | `prompts/buat_video.md`, `prompts/buat_gambar.md` | `racik/output/<ID>/` |
| QA | Yudistira | `prompts/qa.md` | `data/tasks/<ID>/qa.json` |
| Pengunggah | Gatotkaca | (program: Meta, YouTube, Buffer) | unggahan |
| Analis | Sadewa | (program) | `data/insights/` |

Nama agen (wayang) berbeda dari nama tokoh cerita (Ujang, Euis, Mang Galon, Pak Dudung). Jangan dicampur.

## Aturan yang tidak boleh dilanggar

1. Tidak ada yang tayang tanpa persetujuan manusia: sekali di rencana, sekali di hasil akhir.
2. Unggah hanya ke akun di `akun_unggah` (`config/akun_saya.yaml`, tidak ikut git, menimpa `config/akun.yaml` yang sengaja kosong). Kosong
   berarti semua ditolak. Jangan melonggarkannya; hanya halaman Mulai (`dalang/pendaftaran.py`) yang menulisnya.
3. Status konten hanya ditulis lewat `dalang/board.py`.
4. Kanon tokoh hanya di `config/tokoh.yaml`. Agen tidak mengubahnya: di halaman Atur Claude hanya mengusulkan (`dalang/atur.py`), program menulis
   sesudah admin menekan Terapkan. Hanya tokoh `aktif` yang boleh muncul.
5. Seri `fakta` dan `selingan`: angka hanya dari `config/fakta.yaml` beserta sumbernya. Skit dan lore adalah fiksi.
6. Rahasia hanya di `.env`. Login Claude hanya lewat `claude auth login` resmi; aplikasi tidak menyimpannya. Jangan menulisnya ke berkas lain, log, atau obrolan.
7. Halaman publik boleh dibaca program untuk riset (`dalang/jaring.py`): tanpa login, tanpa menembus captcha, berjeda dan berjatah. Video orang lain hanya
   dipelajari polanya, tidak disalin atau diunggah ulang.
8. Biaya Rp0: kuota Claude Pro, dan API gratis Gemini serta Groq.
9. Semua teks untuk manusia memakai Bahasa Indonesia.

## Perintah

```
python main.py                    # Panggung (dasbor web); bot ikut menyala bila tokennya ada
python main.py web --tanpa-bot    # dasbor saja
python main.py periksa            # cek perlengkapan dan kunci
python main.py tes                # semua tes
python main.py bangun-web         # sesudah mengubah dalang/panggung/frontend
python main.py dalang --help      # perintah agen
python main.py racik --help       # perintah editor video
```

Alur mingguan: `/senin`, lalu `/edit <ID>`. Status dan perpindahannya ada di `TRANSITIONS` di `dalang/board.py`.

## Seri dan durasi

- Empat seri: `skit`, `fakta`, `lore`, `selingan`. Porsi dan sembilan rubrik Selingan ada di `config/pillars.yaml`; rubrik dirotasi lewat
  `aktif` (`dalang/rubrik.py`).
- Target 10 konten seminggu (`konten_seminggu` di `config/produksi.yaml`): satu tiap hari, plus video `pendek` (naskah maks 20 detik) di slot kedua.
- Batas durasi 90 detik; `fakta` dan `selingan` sampai 180 detik (`maks_detik` di `dalang/schemas.py`).
- Penjelasan digambar bergerak: `racik/remotion/src/kit/jelas/` dan resep `jelas-bergambar`.

## Tren dan 3D

- Tren masuk lewat kartu (`dalang/tren.py`): arti dari 2 situs, contoh nyata, risiko, lalu 3 ide yang menjembataninya ke cerita tokoh
  (`cara`: kata, kemiripan, situasi, format). Separuh sampai 60% konten seminggu memakainya (`tren.minimal`, `tren.maksimal`; `plan.cek_tren`).
  Disegarkan sekali sehari di `data/tren/harian.json` (`dalang/tren_harian.py`, `TREN_OTOMATIS`), tampil di halaman Tren.
- Contoh bertayangan besar (`dalang/contoh.py`): dicari tiap `pantau`, diringkas temanya, satu dibedah sehari (`bunyi_contoh.py` mengukur bunyinya); pelajarannya
  masuk halaman Tren dan masukan Cepot. Bank pola: `data/referensi.md`.
- Tokoh fiksi film atau gim boleh disebut sebagai pembanding, tidak digambar ulang. Orang nyata dan merek tetap dilarang.
- Semua video baru 3D (`jenis_animasi` di `config/produksi.yaml`, `dalang/dimensi.py`); 2D hanya bila diminta. Kit 3D: `racik/remotion/src/kit3d/sakedap/`,
  cara pakai di skill racik-animasi. Resep `aturan-gang` ("Di gang ini, …") meminjam bentuk yang sedang ramai; `gim-simulasi`
  (maket kamar, balon, batang keadaan) memakai `kit/simulasi.tsx` dan `kit3d/sakedap/Maket3D.tsx`.

## Folder

- `config/` akun, tokoh, seri, fakta, tema, suara
- `prompts/` prompt agen; naikkan `versi` dan catat di `prompts/CHANGELOG.md`
- `evals/` kasus uji agen; `dalang/` agen dan Panggung; `racik/` mesin video Remotion
- `tests/` tes Python; tes Panggung di `dalang/panggung/frontend`

Beberapa nama kunci lama dipertahankan karena dibaca kode, misalnya `company_name` di `config/akun.yaml`. Isinya nama akun.

## Keadaan sekarang

- Prompt versi baru **belum dieval** dengan model sungguhan.
- Tokoh tetap dan kamar kos ada di `racik/remotion/src/kit3d/sakedap/` (3D) dan `kit/sakedap/` (2D); tokoh buatan admin baru punya versi 2D. Video yang menggambarnya sendiri ditolak (`revisi.cek_tokoh`).
- Musik latar (`config/musik.yaml`, `dalang/musik_latar.py`) dipasang otomatis sebelum render menurut mood resep; admin menggantinya di kartu
  konten. Lagu CC BY wajib dikreditkan: `gatotkaca.teks_caption` menambahkannya, jangan dilepas. Lagu tren berhak cipta tidak masuk pustaka.
- Suara: Gemini, lalu Edge, lalu Kokoro luring (`racik/racik/tts_kokoro.py`, logatnya asing). Skill `racik-cerita-aturan` untuk resep `aturan-gang`.
- Dialog di `narasi.txt` (`Ujang: …`, `Euis (panik): …`) disuarakan per tokoh (`dalang/dialog.py`, `racik/racik/dialog.py`); resepnya di
  `config/suara.yaml`, rekaman kalimat khas di `racik/assets/suara_tokoh/`.
- Unggahan dikirim penjaga Panggung saat jam tayangnya; yang terlewat paling lama 24 jam menyusul (`dalang/kiriman.py`). Tiap platform satu jalur
  (`gatotkaca.jalur`): `buffer` (bawaan, `dalang/buffer.py`) atau `langsung` (`gatotkaca.py`, `facebook.py`, `youtube.py`). Akun operator sendiri
  langsung, kecuali TikTok. X tidak dipakai. Terbit sungguhan sejak 29 Des 2026.
- Sadewa membaca angka keempat platform: `sadewa.py` (Instagram, ringkasan), `youtube.py`, `angka.py` (Facebook, dan TikTok lewat Buffer sekali sehari).
- Banner kanal: `logo/banner/`, sumbernya `racik/remotion/src/merek/`.
- Buffer gratis: 1.000 permintaan per kanal per 30 hari. Jangan menambah pengecekan berkala tanpa menghitungnya.
- Untuk orang awam: `Panggung Dalang.exe` (`peluncur/Panggung.cs`, bangun ulang dengan `peluncur/bangun.ps1`; di belakangnya `Pasang.bat` dan
  `pasang.ps1`), `Buka Panggung.bat` sebagai cadangan, halaman Panduan, Mulai, dan Atur; menu halaman di `Kepala.jsx`; gambar tokoh baru `dalang/gambar_tokoh.py`.
- Font Clash Display dan Satoshi, model `.onnx`, dan musik tidak ikut git. Tanpa font itu dipakai Plus Jakarta Sans (`racik/racik/prepare.py`).
