<p align="center">
  <img src="docs/gambar/sampul.jpg" alt="Gang Sakedap: Ujang, Euis, dan Mang Galon kaget melihat Pak Dudung datang menagih kos" width="100%">
</p>

<h1 align="center">Dalang</h1>

<p align="center">
  Tim agen AI yang menjalankan akun video pendekmu, dari cari ide sampai tayang.<br>
  <b>Kamu cukup menyetujui dua kali: rencananya dan video jadinya.</b>
</p>

<p align="center">
  <a href="#hasilnya">Hasilnya</a> &nbsp;|&nbsp;
  <a href="#cara-kerjanya">Cara kerja</a> &nbsp;|&nbsp;
  <a href="#memasang">Memasang</a> &nbsp;|&nbsp;
  <a href="#membuat-versimu-sendiri">Buat versimu</a> &nbsp;|&nbsp;
  <a href="#mengunggah">Mengunggah</a> &nbsp;|&nbsp;
  <a href="#untuk-pengembang">Pengembang</a>
</p>

## Hasilnya

<p align="center">
  <img src="docs/gambar/cuplikan.webp" alt="Tiga cuplikan video Gang Sakedap: papan SEBENTAR copot, Mang Galon menebak kepanjangan josjis, dan Pak Dudung datang menagih" width="820">
</p>

Naskah, animasi 3D, suara tiap tokoh, teks, dan musiknya dikerjakan Dalang. Akun contohnya **Gang Sakedap**, sebuah gang kecil yang
penghuninya selalu bilang "sakedap" (sebentar) dan tidak pernah sebentar. Tokoh, suara, dan gayanya bisa kamu ganti dengan milikmu.

<table>
  <tr>
    <td align="center" width="25%"><img src="docs/gambar/tokoh-ujang.png" alt="Ujang Yakin mengacungkan jempol"><br><b>Ujang Yakin</b><br>Pede total, selalu salah.<br><i>"Tenang, saya yakin."</i></td>
    <td align="center" width="25%"><img src="docs/gambar/tokoh-euis.png" alt="Euis Cape memegang mug kopi besar"><br><b>Euis Cape</b><br>Paling waras, capek hati.<br><i>"Cape, ih."</i></td>
    <td align="center" width="25%"><img src="docs/gambar/tokoh-galon.png" alt="Mang Galon, galon air berkumis"><br><b>Mang Galon</b><br>Galon hidup yang sok bijak.<br><i>"Hidup mah isi ulang."</i></td>
    <td align="center" width="25%"><img src="docs/gambar/tokoh-dudung.png" alt="Pak Dudung, hanya terlihat bayangannya"><br><b>Pak Dudung</b><br>Penagih kos, wajahnya tidak pernah terlihat.<br><i>"Tanggal berapa ini?"</i></td>
  </tr>
</table>

## Cara kerjanya

<p align="center">
  <img src="docs/gambar/alur.svg" alt="Anoman mencari tren, Kresna menyusun jadwal, kamu menyetujui rencana, Cepot menulis naskah, Nakula membuat video dan Yudistira memeriksa, kamu menyetujui video, Gatotkaca mengunggah, Sadewa membaca angkanya" width="100%">
</p>

Kotak kuning adalah giliranmu. Tidak ada yang tayang tanpa persetujuanmu, dan **Dalang** yang mengatur urutan semuanya.

Semua itu terlihat di **Panggung**, dasbor di komputermu sendiri: siapa sedang mengerjakan apa, apa yang menunggu keputusanmu, dan
sudah terunggah ke mana saja.

<p align="center">
  <img src="docs/gambar/panggung.png" alt="Dasbor Panggung: jalur kerja para agen sampai Facebook, TikTok, YouTube, dan Instagram" width="100%">
</p>

<details>
<summary><b>Tugas tiap agen dan apa yang menjalankannya</b></summary>
<br>

| Agen | Tugas | Dijalankan oleh |
|---|---|---|
| **Dalang** | Mengatur urutan, antrean, dan persetujuan; menerima perintah dari Panggung, Telegram, atau Discord | Program Python, Gemini untuk memahami chat |
| **Anoman** | Mencari tren dan momen, menulis brief mingguan | Claude Code |
| **Kresna** | Menyusun kalender sekitar 10 konten | Claude Code |
| **Cepot** | Menulis naskah dan caption | Gemini |
| **Nakula** | Membuat video animasi atau gambar | Claude Code dan Remotion |
| **Yudistira** | Menolak fakta tanpa sumber, cerita yang putus, dan video rusak | Groq dan pemeriksaan program |
| **Gatotkaca** | Mengunggah ke akun yang kamu daftarkan | API Meta, YouTube, dan Buffer |
| **Sadewa** | Membaca angka Instagram, TikTok, YouTube, dan Facebook untuk riset berikutnya | API resmi yang sama |

</details>

## Memasang

**Yang dibutuhkan:** Windows 10 atau 11, dan akun Claude berbayar (paket Pro cukup).

1. **Unduh.** Tekan tombol **Code** di halaman ini, pilih **Download ZIP**, lalu ekstrak ke folder biasa.
2. **Buka `Panggung Dalang.exe`.** Kali pertama, program yang belum ada dipasangkan otomatis dan pintasannya dibuat di layar utama.
3. **Sambungkan akunmu.** Di halaman **Mulai**, tekan **Masuk ke Claude**, tempel kunci Buffer, lalu pilih akun tujuan unggah.
4. **Buat video pertama.** Tekan **Permintaan baru** untuk satu video, atau **Susun jadwal seminggu** untuk satu minggu penuh.

Bingung di tengah jalan? Halaman **Panduan** di aplikasi menuntun langkahnya sampai video pertama tayang.

> [!TIP]
> Jendela Panggung boleh ditutup. Selama logo Mang Galon ada di dekat jam Windows dan komputernya menyala, unggahan terjadwal tetap
> terkirim. Untuk mematikannya, klik kanan logo itu lalu pilih **Keluar**.

<details>
<summary><b>Windows menampilkan "Windows protected your PC"?</b></summary>
<br>

Itu muncul karena exe ini belum ditandatangani. Kodenya terbuka di [`peluncur/Panggung.cs`](peluncur/Panggung.cs), dan bisa kamu bangun
sendiri dengan `peluncur/bangun.ps1`. Tanpa exe pun bisa: jalankan `Pasang.bat`, lalu `Buka Panggung.bat`.

</details>

<details>
<summary><b>Tambahan supaya hasilnya lebih bagus (boleh dilewati)</b></summary>
<br>

| Tambahan | Gunanya | Bila tidak ada |
|---|---|---|
| Kunci gratis Gemini | Suara tokoh dan naskah | Suara memakai Edge TTS, naskah ditulis Claude |
| Kunci gratis Groq | Gerak mulut yang pas | Gerak mulut diperkirakan |
| Font Clash Display dan Satoshi di `racik/assets/fonts/` | Dua gaya visual | Memakai Plus Jakarta Sans |
| Musik di `racik/assets/music/` | Musik latar | Video tanpa musik |
| Model `.onnx` di `racik/assets/models/` | Video dari rekaman asli | Hanya video animasi |

Kunci diisi di halaman **Mulai**. Font dan musik tidak disertakan karena lisensi atau ukurannya.

</details>

<details>
<summary><b>Soal login dan lisensi</b></summary>
<br>

Login Claude memakai jendela resmi Claude Code. Dalang hanya memeriksa sudah masuk atau belum, dan tidak menyimpan kata sandi atau token
Claude. Remotion, mesin videonya, gratis untuk perorangan dan perusahaan kecil; perusahaan yang lebih besar perlu
[lisensi](https://www.remotion.dev/license).

</details>

## Membuat versimu sendiri

Buka halaman **Atur**, lalu tulis maumu dengan bahasa biasa, misalnya:

> buat tokoh baru, ibu kantin yang hafal utang semua orang

Claude mengusulkan perubahannya, kamu melihat bedanya, lalu menekan **Terapkan** atau **Buang**. Perubahan terakhir bisa diurungkan. Tokoh
baru digambar lewat tombol **Buat gambarnya**, dan baru dipakai sesudah gambarnya kamu setujui.
Untuk sementara, tokoh tambahan baru punya versi 2D.

<details>
<summary><b>Menyunting berkasnya langsung</b></summary>
<br>

| Yang diganti | Berkas |
|---|---|
| Nama akun, dunia cerita, warna, gaya bahasa, penutup video | `config/akun.yaml` |
| Tokoh: nama, sifat, kalimat khas, siapa yang boleh muncul | `config/tokoh.yaml` |
| Gambar tokoh dan latar | `racik/remotion/src/kit3d/sakedap/` (3D), `racik/remotion/src/kit/sakedap/` (2D) |
| Suara tokoh: suara dasar, nada, tempo, arahan akting | `config/suara.yaml` |
| Isi seri, porsi, tagar, dan rubrik Selingan | `config/pillars.yaml` |
| 3D, 2D, atau bergantian (`jenis_animasi`) | `config/produksi.yaml` |
| Gaya edit: ritme, transisi, teks, mood musik | `racik/resep/*.yaml` |
| Daftar musik latar dan volumenya | `config/musik.yaml` |
| Gaya visual: palet, garis, huruf | `racik/remotion/src/kit/gaya.json` |
| Cara agen bercerita dan melucu | `prompts/kreatif.md`, `prompts/ideasi.md` |
| Cara agen menganimasikan | `prompts/buat_video.md` |

**Menambah tokoh**

1. Tulis barisnya di `config/tokoh.yaml` dengan `status: aktif` dan nama `komponen`.
2. Buat komponen React dengan nama itu di `racik/remotion/src/kit/sakedap/`, lalu ekspor dari `index.ts` di folder yang sama. Contoh
   terlengkap: `Ujang.tsx`.
3. Tambahkan resep suaranya di `config/suara.yaml` dengan `id` yang sama.

Di naskah, tulis `Ujang: …` atau `Euis (panik): …`. Tiap baris disuarakan tokohnya dan mulutnya bergerak sendiri.

**Menambah rubrik Selingan:** tambah satu entri di `selingan.rubrik`. `aktif: true` berarti boleh dijadwalkan.

**Menambah seri:** masih perlu mengubah kode. Mulai dari `Pilar` di `dalang/schemas.py`, lalu cari nama seri yang ada, misalnya `lore`.

</details>

### Seri bawaan

| Seri | Porsi | Isi |
|---|---|---|
| **Skit receh** | 40% | Konflik kecil anak kos yang makin parah |
| **Selingan** | 25% | Pengetahuan, teknologi, mitos, uang, bahasa, dan tebakan, dalam sembilan rubrik |
| **Fakta aneh** | 20% | Hal aneh yang nyata, dan Ujang selalu salah paham |
| **Lore** | 15% | Misteri Kosan Pak Dudung yang tidak pernah langsung dijawab |

Video biasanya 12–25 detik. Fakta dan Selingan boleh sampai 3 menit bila penjelasannya perlu diperagakan.

## Mengunggah

Konten yang kamu setujui terbit sendiri saat jam tayangnya tiba, selama Panggung menyala. Yang terlewat paling lama sehari langsung
menyusul begitu Panggung dinyalakan; lebih dari itu tidak dikirim.

| | Mudah (bawaan) | Ahli |
|---|---|---|
| **Lewat** | [Buffer](https://buffer.com) | Langsung ke tiap platform |
| **Yang disiapkan** | Satu kunci API Buffer | Kunci API tiap platform |
| **Platform** | Instagram, TikTok, Facebook, YouTube | Instagram, Facebook, YouTube; TikTok tetap lewat Buffer |
| **Angka penonton** | Dibaca sekali sehari | Dibaca tiap 6 jam; di Facebook hanya untuk video |
| **Batasnya** | Jumlah akun dan permintaan paket gratis Buffer | Menyiapkannya lebih lama |

Instagram harus akun Kreator atau Bisnis. Unggahan hanya dikirim ke akun yang kamu pilih di halaman **Mulai**; akun lain selalu ditolak,
walau kuncinya berlaku.

<details>
<summary><b>Menyiapkan jalur langsung</b></summary>
<br>

| Platform | Yang disiapkan |
|---|---|
| Instagram | ID akun dan token API Meta di `.env`; `cloudflared` hanya untuk konten gambar |
| Facebook | `FB_APP_ID`, `FB_APP_SECRET`, dan `FB_USER_TOKEN` di `.env`, lalu `python main.py dalang tukar_token_fb` |
| YouTube | Klien OAuth di `.env`, lalu masuk lewat halaman **Sambungan** |

Pilihan akun disimpan di `config/akun_saya.yaml`, yang tidak ikut git. Konten yang sudah dikirim lewat satu jalur tidak dikirim ulang saat
jalurnya diganti.

</details>

## Yang selalu dijaga

- **Manusia yang memutuskan.** Tidak ada yang tayang tanpa persetujuan.
- **Fakta harus bersumber.** Angka di seri Fakta dan Selingan harus tercatat di `config/fakta.yaml` beserta sumbernya.
- **Karya orang lain dihormati.** Video orang lain dipelajari polanya, tidak disalin atau diunggah ulang.
  Tren hanya dipinjam kata atau bentuknya untuk cerita tokoh sendiri.
- **Rahasia tetap di komputermu.** Kunci hanya disimpan di `.env`, yang tidak ikut git.

## Untuk pengembang

```
python main.py --contoh      # Panggung dengan data contoh, tanpa menyentuh data asli
python main.py periksa       # cek program, kunci, dan berkas yang dibutuhkan
python main.py tes           # semua tes
python main.py bangun-web    # sesudah mengubah dalang/panggung/frontend
python main.py dalang --help # perintah agen
python main.py racik --help  # perintah editor video
```

| Folder | Isi |
|---|---|
| `dalang/` | Agen dan Panggung |
| `racik/` | Mesin video |
| `config/` | Akun, tokoh, seri, fakta, suara, musik |
| `prompts/` | Arahan tiap agen |
| `evals/`, `tests/` | Kasus uji agen dan tes program |
| `logo/`, `docs/` | Logo, banner, gambar README, dan rancangan |

Aturan kerja untuk agen ada di [CLAUDE.md](CLAUDE.md). Rancangan dunia dan ceritanya ada di
[docs/superpowers/specs](docs/superpowers/specs/2026-12-23-gang-sakedap-design.md).
