# Dalang

Dalang adalah orkestrator agen AI yang menjalankan akun video pendek dari ide sampai tayang: meriset tren, menyusun jadwal,
menulis naskah, membuat animasinya, memeriksa hasilnya, lalu mengunggahnya. Kamu cukup menyetujui dua kali: rencananya dan
hasil akhirnya.

Yang dibangun di repo ini terutama **gaya dan cerita animasinya**. Contoh bawaannya **Gang Sakedap**, sebuah gang kecil yang
penghuninya selalu bilang "sakedap" (sebentar) dan tidak pernah sebentar. Tokoh, suara, rubrik, dan gayanya bisa kamu ganti dengan
milikmu; Dalang tetap sama.

## Cara kerjanya

```
Anoman → Kresna → [kamu setuju] → Cepot → Nakula → Yudistira → [kamu setuju] → Gatotkaca → Sadewa
riset    jadwal                   naskah  video    periksa                     unggah      angka
```

| Agen | Tugas | Dijalankan oleh |
|---|---|---|
| **Dalang** | mengatur urutan kerja, antrean, dan persetujuan; menerima perintah dari dasbor, Telegram, atau Discord | program Python, Gemini untuk memahami chat |
| Anoman | mencari tren dan momen, menulis brief mingguan, menyegarkan halaman Tren tiap hari | Claude Code |
| Kresna | menyusun kalender 5–7 konten | Claude Code |
| Cepot | menulis naskah dan caption | Gemini |
| Nakula | membuat video animasi atau gambar | Claude Code dan Remotion |
| Yudistira | menolak fakta tanpa sumber, cerita yang putus, dan video rusak | Groq dan pemeriksaan program |
| Gatotkaca | mengunggah ke akun yang kamu daftarkan | API Meta, YouTube, dan Buffer |
| Sadewa | membaca angka Instagram dan YouTube untuk riset berikutnya | API resmi |

Semuanya terlihat di **Panggung**, dasbor web yang memperlihatkan siapa sedang mengerjakan apa dan apa yang menunggu keputusanmu.

## Memasang

Untuk Windows 10 atau 11. Perlu akun Claude berbayar (paket Pro cukup).

1. Unduh repo ini (tombol Code, lalu Download ZIP), ekstrak ke folder biasa, lalu klik dua kali **`Panggung Dalang.exe`**. Kali pertama ia memasang yang belum ada
   lewat winget (Python, Node.js, FFmpeg, Git, Claude Code), paket-paketnya, dan pintasan di layar utama.
2. Panggung terbuka di jendelanya sendiri; berikutnya cukup dari pintasan **Panggung Dalang** di layar utama. Jendelanya boleh ditutup. Selama
   logo Mang Galon ada di dekat jam, unggahan terjadwal tetap terkirim. Mematikannya: klik kanan logo itu, lalu **Keluar**.
3. Di halaman **Mulai**, tekan **Masuk ke Claude**, tempel kunci Buffer, lalu pilih akunnya.

Halaman **Panduan** di aplikasi menuntun tujuh langkahnya sampai video pertama tayang, dan mencentang yang sudah selesai. **Mulai**, **Atur**,
**Pelajaran**, dan **Sambungan** ada di menu **Setelan**.

Exe ini belum ditandatangani, jadi Windows bisa menampilkan "Windows protected your PC" pada unduhan pertama. Kodenya terbuka di
[`peluncur/Panggung.cs`](peluncur/Panggung.cs); bangun sendiri dengan `peluncur/bangun.ps1` bila ragu. Tanpa exe pun bisa: `Pasang.bat`, lalu
`Buka Panggung.bat`.

Setelah itu buka **Susun jadwal seminggu** di halaman Panggung, atau **Permintaan baru** untuk satu video.

Boleh dilewati, tetapi hasilnya lebih baik bila ada:
- kunci gratis Gemini (suara tokoh) dan Groq (gerak mulut), diisi di halaman Mulai. Tanpa keduanya, suara memakai Edge TTS dan naskah
  ditulis Claude;
- font Clash Display dan Satoshi di `racik/assets/fonts/`. Lisensinya melarang font ini dibagikan di sini, jadi tanpa itu dua gaya visual memakai
  Plus Jakarta Sans;
- musik di `racik/assets/music/` dan model `.onnx` di `racik/assets/models/` (untuk video dari rekaman asli).

Login Claude memakai jendela resmi Claude Code; Dalang hanya membaca sudah masuk atau belum, dan tidak menyimpan kata sandi atau token.
Remotion, mesin videonya, gratis untuk perorangan dan perusahaan kecil; perusahaan yang lebih besar perlu
[lisensi](https://www.remotion.dev/license).

## Membuat versimu sendiri

Cara termudah: buka halaman **Atur**, lalu tulis maumu, misalnya "buat tokoh baru, ibu kantin yang hafal utang semua orang". Claude
mengusulkan perubahannya, kamu melihat bedanya, lalu menekan **Terapkan** atau **Buang**. Perubahan terakhir bisa diurungkan. Tokoh baru
digambar lewat tombol **Buat gambarnya**, dan baru aktif sesudah gambarnya kamu setujui.

Yang ingin menyunting sendiri, ini berkasnya.

| Yang diganti | Berkas |
|---|---|
| Nama akun, dunia cerita, warna, gaya bahasa, penutup video | `config/akun.yaml` |
| Tokoh: nama, sifat, kalimat khas, siapa yang boleh muncul | `config/tokoh.yaml` |
| Gambar tokoh dan latar | `racik/remotion/src/kit/sakedap/` |
| Suara tokoh: suara dasar, nada, tempo, arahan akting | `config/suara.yaml` |
| Isi seri, porsi, tagar, dan rubrik Selingan | `config/pillars.yaml` |
| Gaya edit: ritme, transisi, teks, mood musik | `racik/resep/*.yaml` |
| Daftar musik latar dan volumenya | `config/musik.yaml` |
| Gaya visual: palet, garis, huruf | `racik/remotion/src/kit/gaya.json` |
| Cara agen bercerita dan melucu | `prompts/kreatif.md`, `prompts/ideasi.md` |
| Cara agen menganimasikan | `prompts/buat_video.md` |

**Menambah tokoh sendiri tanpa halaman Atur**
1. Tulis barisnya di `config/tokoh.yaml` dengan `status: aktif` dan nama `komponen`.
2. Buat komponen React dengan nama itu di `racik/remotion/src/kit/sakedap/`, lalu ekspor dari `index.ts` di folder yang sama.
   `Ujang.tsx` contoh yang paling lengkap.
3. Tambahkan resep suaranya di `config/suara.yaml` memakai `id` yang sama.

Di naskah, tulis `Ujang: …` atau `Euis (panik): …`. Tiap baris disuarakan tokohnya dan mulutnya bergerak sendiri.

**Menambah rubrik Selingan** cukup menambah satu entri di `selingan.rubrik`. `aktif: true` berarti boleh dijadwalkan.

**Menambah seri baru** masih perlu mengubah kode: mulai dari `Pilar` di `dalang/schemas.py`, lalu cari nama seri yang ada, mis. `lore`.

## Seri bawaan

| Seri | Porsi | Isi |
|---|---|---|
| Skit receh | 40% | konflik kecil anak kos yang makin parah |
| Selingan | 25% | pengetahuan, teknologi, mitos, sejarah, uang, bahasa, tubuh, dan tebakan dalam sembilan rubrik |
| Fakta aneh | 20% | hal aneh yang nyata, dan Ujang selalu salah paham |
| Lore | 15% | misteri Kosan Pak Dudung yang tidak pernah langsung dijawab |

Video biasanya 12–25 detik. Fakta dan Selingan yang ilmunya banyak boleh sampai 3 menit, dengan gambar yang memperagakan
penjelasannya: isi benda yang dibesarkan, alur sebab-akibat, perbandingan, atau garis waktu.

## Mengunggah

Unggahan tertutup sampai kamu memilih akunnya di halaman **Mulai**. Akun lain selalu ditolak, walau kuncinya berlaku. Pilihannya disimpan di
`config/akun_saya.yaml`, yang tidak ikut git. Tiap platform memakai satu dari dua jalur:

- **Mudah (bawaan): [Buffer](https://buffer.com).** Sambungkan Instagram, TikTok, Facebook, dan YouTube di Buffer, lalu tempel satu kunci API-nya.
  Instagram harus akun Kreator atau Bisnis. Paket gratis Buffer membatasi jumlah akun dan permintaan. Angka penonton tidak dibaca lewat jalur ini.
- **Ahli: langsung ke platformnya**, tanpa Buffer dan lengkap dengan angka penonton Instagram dan YouTube. TikTok tetap lewat Buffer.

| Jalur langsung | Yang disiapkan |
|---|---|
| Instagram | ID akun dan token API Meta di `.env`, serta `cloudflared` |
| Facebook | `FB_APP_ID`, `FB_APP_SECRET`, dan `FB_USER_TOKEN` di `.env`, lalu `python main.py dalang tukar_token_fb` |
| YouTube | klien OAuth di `.env`, lalu masuk lewat halaman Sambungan |

Konten yang sudah dikirim lewat satu jalur tidak dikirim ulang saat jalurnya diganti.

Selama Panggung menyala, konten yang kamu setujui terbit di semua tujuan itu saat jam tayangnya tiba. Yang terlewat
paling lama sehari langsung menyusul begitu Panggung dinyalakan; lebih dari itu tidak dikirim. Status tiap akun ada di halaman Sambungan.

## Yang dijaga

- Tidak ada yang tayang tanpa persetujuan manusia.
- Angka di seri Fakta dan Selingan harus ada di `config/fakta.yaml` beserta sumbernya.
- Rahasia hanya di `.env`, yang tidak ikut git.
- Video orang lain dipelajari polanya, tidak disalin atau diunggah ulang.
- Tren dijembatani ke cerita: katanya diucapkan, sosoknya disebut sebagai pembanding, atau bentuknya dipinjam.
- Video baru dibuat 3D. Ganti `jenis_animasi` di `config/produksi.yaml` untuk 2D atau bergantian.

## Untuk pengembang

```
python main.py tes           # semua tes
python main.py bangun-web    # sesudah mengubah dalang/panggung/frontend
python main.py dalang --help
python main.py racik --help
```

`dalang/` berisi agen dan Panggung, `racik/` mesin videonya, `prompts/` arahan tiap agen, dan `evals/` kasus ujinya. Aturan kerja untuk
agen ada di [CLAUDE.md](CLAUDE.md), rancangan ceritanya di
[docs/superpowers/specs](docs/superpowers/specs/2026-12-23-gang-sakedap-design.md).
