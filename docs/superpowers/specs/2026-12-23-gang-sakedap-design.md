# Rancangan: Gang Sakedap

Tanggal: 23 Desember 2026. Status: **disetujui Arjun**. Tahap 1 (wajah tokoh dan kosan) dan tahap 2 (suara tokoh) sudah dibangun; tahap lain di bagian 8 belum.

Tanda **[usulan]** berarti keputusan itu saya yang isi, belum pernah kamu putuskan. Coret kalau tidak cocok.

## 1. Tujuan

Akun hiburan pendek berbahasa gaul yang berdiri sendiri, tanpa merek dan tanpa jualan. Ukurannya follower dan view.

Orang mungkin menonton satu video karena lucu, tetapi mereka follow karena ingin ketemu tokohnya lagi. Karena itu semua konten
memakai dunia dan tokoh yang sama, dan setiap video harus tetap bisa dinikmati orang yang belum pernah menonton yang lain.

**Yang dikejar**
- Tokoh dikenali dalam satu detik, dari bentuk dan suaranya.
- Tiga seri yang berselang-seling tetapi terasa satu akun.
- Produksi rutin dengan satu operator yang menyetujui rencana dan hasil akhir.
- Porsi seri digeser oleh data, bukan perasaan.

**Yang tidak dikerjakan**
- Endorse, jualan, merchandise, dan monetisasi. Boleh dibahas nanti, tetapi tidak memengaruhi rancangan ini.
- Mengambil ulang video, tokoh, atau dialog brainrot milik orang lain.
- Banyak akun sekaligus.

**Tanda gagal, walaupun sistemnya jalan**
- Videonya terasa dibuat massal: premis sama, hanya katanya yang diganti.
- Slang ditumpuk tanpa cerita, sehingga basi dalam sebulan.
- Penonton seri fakta pulang membawa informasi yang salah.
- Tokoh berubah wajah atau sifat antar-video.

## 2. Pilihan yang dipertimbangkan

| Pilihan | Untung | Rugi |
|---|---|---|
| A. Satu jenis konten saja | paling mudah dibuat dan dikenali | cepat jenuh, dan tidak ada pembanding saat angkanya turun |
| B. Tiga akun terpisah | algoritma dan penonton tiap akun jelas | kerja tiga kali lipat, follower terpecah |
| **C. Tiga seri berselang-seling, satu dunia dan satu kelompok tokoh** | variasi tinggi, tokoh jadi alasan follow, seri bisa dibandingkan | butuh kanon yang dijaga ketat |

**Dipilih: C**, atas permintaanmu supaya ketiganya diselang-seling. Dunia yang sama membuat selang-seling itu tidak terasa acak.

## 3. Dunia

**Gang Sakedap**: gang kecil fiksi. Penghuninya selalu bilang "sakedap" (sebentar) dan tidak pernah sebentar.
Latar: Kosan Pak Dudung (utama), warung Bi Kasbon, pos ronda, dan tempat khusus lore.

### Tokoh inti (sudah disetujui)

| Tokoh | Sifat | Ciri yang harus langsung terlihat | Kalimat khas |
|---|---|---|---|
| **Ujang Yakin** | pede total, selalu salah | jambul tinggi, sandal beda sebelah | "Tenang, saya yakin." |
| **Euis Cape** | paling waras, capek hati | mata panda, mug kopi raksasa | "Cape, ih." |
| **Mang Galon** | galon hidup sok bijak, nasihatnya menyesatkan | kumis, air naik-turun mengikuti emosi | "Hidup mah isi ulang." |
| **Pak Dudung** | penagih kos yang muncul di saat terburuk | hanya bayangan dan suara sandal | "Tanggal berapa ini?" |

### Tokoh berikutnya

| Kapan | Tokoh |
|---|---|
| video ke-5 | Asep Wi-Fi (hanya nama hotspot yang berubah sesuai suasana hati) |
| video ke-11 | Bi Kasbon, Juragan Oyen |
| video ke-21 dan seterusnya, satu tiap 3–5 video | Kang Cilok Terakhir, Hansip Merem, Pak RT Rapat, Dadang Konspirasi, Kunti Magang, Si Mogok, Ujang 2045 |

Rincian lengkapnya di `config/tokoh.yaml`. Naskah hanya melihat tokoh berstatus `aktif`. Kamu yang mengubah statusnya; kolom
`mulai_video` baru catatan dan belum dibaca program.

### Aturan kanon

- **Tetap selamanya:** nama, sifat inti, tampilan, suara. Ujang tidak pernah benar, Euis tidak pernah bodoh, wajah Pak Dudung tidak
  pernah terlihat.
- **Boleh berkembang:** hubungan antartokoh, kalimat khas, tempat baru, dan rahasia kecil yang terbuka.
- Dua misteri besar tidak dijawab: siapa Asep Wi-Fi, dan kenapa Mang Galon tidak pernah habis. Paling jauh satu petunjuk.
- Paling banyak 3 tokoh bicara per video; 2 lebih baik.
- Agen boleh mengusulkan perkembangan. Yang mengesahkan hanya kamu.
- Tokoh baru lolos bila namanya langsung menjelaskan sifatnya, bentuknya terbaca sebagai siluet, dan ia punya konflik dengan
  minimal satu tokoh inti. **[usulan]**

## 4. Tiga seri

| Seri | Porsi awal | Bentuk | Alasan orang membagikan |
|---|---|---|---|
| **Skit receh** | 50% | kejadian di detik 0 → makin parah → belokan → menyambung ke awal | "ini kamu banget" |
| **Fakta aneh** | 30% | klaim aneh yang nyata → penjelasan → Ujang salah paham → yang benar | "eh ternyata bener" |
| **Lore absurd** | 20% | satu kejanggalan → petunjuk → petunjuk bertentangan → berhenti | berteori di komentar |

- Panjang 12–25 detik. Hook maksimal 5 kata. Cerita harus terbaca tanpa suara.
- Bahasa Indonesia gaul, bumbu Sunda paling banyak 4 kata per naskah dan tetap dipahami penonton luar Jawa Barat.
- Porsi 50/30/20 adalah tebakan awal. Digeser sesudah 20–30 video.
- Target 5 video per minggu sampai alurnya stabil: 3 skit, 1 fakta, 1 lore. Naik ke 7 bila kuota dan waktumu cukup. **[usulan]**

### Sepuluh video pertama [usulan]

Fakta dan lore menyusul sesudah penonton kenal tokohnya, jadi porsi 50/30/20 baru berlaku mulai video ke-11.

| # | Seri | Premis | Belokan |
|---|---|---|---|
| 1 | skit | Pak Dudung datang; Ujang yakin kalau diam mereka tidak terlihat | pintunya dari tadi terbuka |
| 2 | skit | Ujang minta nasihat hemat ke Mang Galon | nasihatnya: "berhenti minum." Airnya turun sendiri |
| 3 | skit | Mie Euis hilang, Ujang membuka penyelidikan | semua bukti mengarah ke Ujang, dan ia yakin itu jebakan |
| 4 | fakta | hal aneh tentang hewan yang sudah ada sumbernya | Ujang menyimpulkan sebaliknya |
| 5 | lore | muncul hotspot "Asep Lagi Sedih" di kamar yang kosong | sinyalnya penuh padahal listrik mati |
| 6 | skit | Ujang memperbaiki keran lima menit | tiga hari kemudian kos punya kolam |
| 7 | skit | Euis mau tidur sebentar | setiap tokoh datang membawa "satu pertanyaan doang" |
| 8 | fakta | hal aneh tentang tubuh manusia yang sudah ada sumbernya | Mang Galon tersinggung |
| 9 | skit | Ujang menyiapkan alasan terbaik untuk telat bayar kos | Pak Dudung sudah menyebut alasannya lebih dulu |
| 10 | lore | Mang Galon sudah dipakai seharian, airnya tetap penuh | nama hotspot berubah: "Jangan Ditanya" |

### Tambahan 23 Desember 2026: seri Selingan (disetujui)

Seri keempat untuk pengetahuan, teknologi, dan hal lain. Porsinya menjadi skit 40%, fakta 20%, lore 15%, selingan 25%, dan ini menggantikan
porsi di atas. Sembilan rubrik: Kenapa Sih?, Ujang Gaptek, Mitos Kosan, Kalau Tiba-tiba, Dulu Tuh, Dompet Tipis, Bahasa Apa Itu, Badan Kita,
dan Tebakan Mang Galon. Mulai dari tiga (Kenapa Sih?, Ujang Gaptek, Tebakan Mang Galon), sisanya dirotasi lewat `config/pillars.yaml`.
Aturan faktanya sama dengan seri fakta, kecuali Tebakan Mang Galon yang jawabannya lelucon.

Penjelasan digambarkan dengan gerak. Fakta dan selingan yang ilmunya banyak boleh lebih dari satu menit, paling panjang tiga menit.

## 5. Fakta dan keamanan konten

- Skit dan lore adalah fiksi, jadi klaimnya bebas.
- Di seri fakta dan selingan, setiap angka harus ada di `config/fakta.yaml` bersama sumbernya; selain itu program menolak naskahnya. Berkas itu
  masih kosong, jadi perlu diisi sebelum video ke-4. Kesimpulan yang benar harus jelas di akhir.
- Di semua seri dilarang: nomor telepon, lembaga atau pejabat nyata, SARA, politik, musibah nyata, pelecehan, konten seksual, hinaan
  fisik, dan ajakan berbahaya. Program menolak sebagian lewat kata kunci; sisanya dinilai agen QA dan kamu.
- Tren hanya dipinjam polanya. Tokoh, dialog, dan suara orang lain tidak disalin.

## 6. Cara kerja sistem

```
Anoman (riset) → Kresna (rencana) → KAMU SETUJU → Cepot (naskah) → Nakula (video) → Yudistira (QA) → KAMU SETUJU
      ↑                                                                                                    ↓
      └────────────────────────────── Sadewa (angka) ←──────────────────────────────────── unggah (Gatotkaca/manual)
```

Dua persetujuan manusia tidak boleh dilewati. Papan tugas `data/board.csv` satu-satunya sumber status.

**Sudah berubah di salinan ini**
- Pilar bisnis diganti `skit`, `fakta`, `lore`; semua data, prompt, contoh, dan warna perusahaan diganti.
- Naskah dan QA memakai kanon tokoh serta aturan bagian 5.
- Unggahan ditolak kecuali akunnya tertulis di `akun_unggah` di `config/akun.yaml`. Sekarang kosong, jadi semua ditolak.

**Yang masih kurang**
- Tidak ada catatan lore yang bertambah dari video ke video.
- Prompt baru belum pernah diuji dengan model sungguhan.
- Gatotkaca mengunggah langsung ke Instagram, Facebook (`dalang/facebook.py`), dan YouTube; TikTok lewat Buffer (23 Desember 2026).
- Untuk pemakai lain (23 Desember 2026): semua platform lewat Buffer secara bawaan, jalur langsung menjadi pilihan ahli. Pemasangnya `Pasang.bat`;
  login Claude, kunci, dan akun diatur di halaman Mulai; tokoh dan gaya diubah di halaman Atur (Claude mengusulkan, orangnya menyetujui).

## 7. Batasan

- Biaya Rp0: kuota Claude Pro untuk agen dan video, Gemini dan Groq gratis untuk naskah, QA, dan suara. Kuota itulah pembatas jumlah
  video per minggu.
- **Unggah lewat API akan terkunci privat di awal.** Google mengunci semua video dari proyek API yang belum diaudit (berlaku untuk
  proyek yang dibuat sesudah 28 Juli 2020), dan TikTok melakukan hal yang sama. Sumber:
  [YouTube videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert),
  [TikTok Content Posting API](https://developers.tiktok.com/docs/en/content-posting-api-get-started).
- YouTube tidak memberi monetisasi untuk konten generik atau berulang, dengan atau tanpa AI
  ([Tubefilter, Juli 2026](https://www.tubefilter.com/2026-07-13/youtube-inauthentic-content-monetization-policy-update/)). Bukan
  tujuan sekarang, tetapi cerita yang berbeda tiap video menjaga pilihan itu tetap terbuka.

## 8. Tahap pembangunan

Tiap tahap selesai bila hasilnya bisa kamu tonton atau coba.

**Tahap 0: akun dan izin (kamu).** Buat akun, token baru, isi handle dan `akun_unggah`. Pastikan boleh memakai kode kantor untuk
proyek pribadi.

**Tahap 1: wajah tokoh.** Empat tokoh inti menjadi komponen Remotion tetap, masing-masing dengan ekspresi senang, kaget, marah, capek,
dan pose bicara. Kosan menjadi satu latar tetap. Nakula wajib memakai komponen itu dan tidak boleh menggambar tokoh sendiri.
*Selesai bila:* satu lembar gambar menampilkan semua tokoh dan ekspresi, dan kamu menyetujuinya.

**Tahap 2: suara tokoh.** Naskah menandai siapa yang bicara. Tiap baris disintesis dengan suara tokohnya lalu disambung, sehingga gerak
mulut dan teks tetap sinkron. Gemini TTS untuk suara utama, Edge TTS dengan nada berbeda sebagai cadangan.
*Selesai bila:* kamu bisa menebak tokoh dari suaranya dengan mata tertutup.

**Tahap 3: skit pertama.** Jalankan uji prompt, perbaiki, lalu buat video 1–3 dari awal sampai akhir. Unggah manual.
*Selesai bila:* tiga video lolos QA dan persetujuanmu tanpa kode yang diperbaiki tangan.

**Tahap 4: fakta.** Anoman mengusulkan fakta beserta sumber; kamu menyetujui sebelum masuk `config/fakta.yaml`.
*Selesai bila:* satu video fakta tayang dan semua klaimnya bisa ditelusuri.

**Tahap 5: lore.** Buku lore `data/lore.yaml` mencatat petunjuk yang sudah tayang dan yang masih terbuka. Naskah lore membacanya, QA
menolak yang bertentangan, dan tambahan baru menunggu persetujuanmu. Program juga mengingatkan saat tokoh `nanti` sudah waktunya aktif.
*Selesai bila:* dua video lore berurutan nyambung tanpa kamu jelaskan ulang.

**Tahap 6: angka dan unggah otomatis.** Sadewa membandingkan seri dan tokoh, lalu Kresna mengusulkan porsi baru. Unggah otomatis akun
utama Instagram dibuka, YouTube dan TikTok menyusul setelah audit. TikTok sudah
punya pengunggah lewat Buffer, Facebook langsung lewat Meta; Facebook tinggal menunggu token Halaman (`dalang tukar_token_fb`).
*Selesai bila:* usulan porsi menyebut angka dan jumlah videonya.

Tiap tahap membawa tesnya sendiri, dan seluruh tes lama harus tetap lulus.

## 9. Cara menilai hasil

- Yang dilihat per video, berurutan: ditonton sampai habis, share, follower baru, komentar, baru view.
- Porsi seri tidak digeser sebelum ada 20 video, dan tidak dari satu video yang kebetulan viral.
- Pergeseran maksimal 10 poin persen sekali ubah, dan tiap seri minimal 10%. **[usulan]**
- Tokoh yang sering disebut di komentar mendapat porsi lebih. Tokoh yang sepi diistirahatkan, tidak dihapus dari kanon. **[usulan]**

## 10. Risiko

| Risiko | Penanganan |
|---|---|
| Kode ini berasal dari proyek kantor | minta izin sebelum repo dibuka ke publik atau akunnya menghasilkan uang |
| `.env` sama persis dengan proyek kantor | ganti dengan token baru; jangan jalankan bot dua proyek bersamaan |
| Video API terkunci privat | unggah manual dulu, ajukan audit belakangan |
| Kuota habis di tengah minggu | mulai dari 5 video, siapkan stok 3 video jadi |
| Lagu dan klip milik orang lain | hanya musik berlisensi yang tercatat; lagu tren dipasang lewat aplikasinya |
| Leluconnya tidak lucu | uji 3 video dulu ke beberapa teman sebelum membangun tahap 4–6 |
| Handle sudah dipakai orang | cek semua aplikasi sebelum membuat satu pun akun |
| Lisensi Remotion | gratis untuk perorangan; cek ulang syaratnya bila nanti dikelola perusahaan |

## 11. Diserahkan ke pembuat

Bentuk persis komponen tokoh, format penanda pembicara, struktur `data/lore.yaml`, pilihan suara Gemini per tokoh (kamu menyetujui
contohnya), dan cara penyambungan audio. Aturan yang mengikat: bagian 3 sampai 5, dua persetujuan manusia, dan unggahan yang tertutup
secara bawaan.

## 12. Nama akun

Rekomendasi: **Gang Sakedap** (`@gangsakedap.id`). Handle ini sudah dipasang sementara di `config/akun.yaml`. Alternatif: Kiceup, Kosan
Sakedap, Mang Galon, Warga Sakedap. Ketersediaan handle belum dicek di aplikasinya.
