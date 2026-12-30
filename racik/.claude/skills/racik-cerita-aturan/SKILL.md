---
name: racik-cerita-aturan
description: Cara menyusun video "Di gang ini, …" (resep aturan-gang) dari hasil ukur video viral sejenis - bentuk cerita, panjang bidikan, sebaran bidikan, seruan berulang, wajah, stiker, dan kesalahan yang membuat videonya terasa murah. Baca sesudah racik-animasi.
---

# Cerita aturan: "Di gang ini, …"

Diringkas dan disesuaikan dari skill roblox-reels dan roblox-in-this-town (MIT, lihat ATRIBUSI.md). Angkanya diukur penulis skill itu dari
video "In this town" yang viral; sampelnya kecil, jadi anggap patokan. Yang dipinjam tata bahasanya, bukan cerita, tokoh, atau
narasinya. Dunia, tokoh, dan kit kita tetap: `Gang3D`, `Kosan3D`, Ujang, Euis, Mang Galon, Pak Dudung.

## Bentuk cerita
1. Aturan mustahil diucapkan seperti hal biasa di kalimat pertama, dan akibatnya langsung terlihat pada satu tokoh di gambar pertama.
2. Satu contoh kecil dengan angka, lalu satu contoh yang kelewatan.
3. "… kecuali Ujang" (atau tokoh lain): satu orang yang tidak ikut aturan.
4. Dua atau tiga cara mengakali yang gagal, makin parah.
5. Belokan yang menjelaskan detail kecil yang sudah terlihat di awal. Tidak ada kejutan tanpa tanaman.
6. Baris terakhir memancing komentar yang pas dengan aturannya, lalu gambar pembuka terulang.
Jangan menambah cerita yang tidak ada di naskah. Cara menampilkannya bebas: ambil kalimatnya apa adanya, lalu besarkan sampai kelewatan.

## Bidikan
- Satu bidikan per frasa (2 sampai 5 kata), rata-rata ±1 detik. Tidak ada yang lebih dari 2 detik kecuali pembuka (sampai 3 detik) dan
  satu tarikan napas sebelum puncak. Potong tepat di kata pertama frasa berikutnya: `waktuKata`.
- Cepatnya dari potongan, bukan dari kamera yang ngebut. Kamera boleh diam asal ada yang bergerak di gambar. Dorong masuk disimpan untuk
  dua atau tiga momen kunci; sisanya selang-seling kamera diam, sudut rendah, dan sapuan cepat dari satu wajah ke wajah lain.
- Sedikit tempat, sering dikunjungi: paling sedikit separuh potongan tetap di tempat yang sama, dari sudut baru.
- Sebaran: ±50% lebar dan seluruh badan dengan orang lain di gambar, ±35% setengah badan, 10 sampai 15% wajah dekat, sisanya benda.
  Wajah dekat hanya untuk punchline dan reaksi kunci, tidak dua kali berturut.
- Daftar orang ("tukang bakso … bocil … Pak RT"): satu potongan per orang, masing-masing sedang menjalankan aturannya (`Warga3D`).
- Pembalikan ("sejak itu gang jadi sepi") dipotong ke bidikan lebar yang kosong.

## Tiga detik pertama
Satu tokoh besar dan terbaca paling lambat detik 1,5, lebih baik sejak frame 0. Hindari tempat kosong, gambar gelap, orang kecil-kecil, atau
benda di depan wajah. Aturannya harus terbaca tanpa suara.

## Tempo, puncak, dan akhir (dari ulasan ahli atas demo pertama, 29 Des 2026)
- Panjang yang dituju 28 sampai 32 detik. Lebih dari itu, buang barisnya, bukan percepat suaranya.
- Tidak ada bidikan yang ditahan tanpa kejadian baru. Jeda diisi reaksi benda dan orang: sandal jatuh, lampu padam, mata yang melirik.
- Tokoh misterius dibuka bertahap: catatan di tangannya, sandalnya, baru sosok utuhnya di tengah video. Siluet utuh paling banyak
  seperempat durasi, dan tidak dua bidikan berturut dengan sudut yang sama.
- Siapa dia dan apa kuasanya disebut dalam satu kalimat saat pertama muncul ("Pemilik kosnya Pak Dudung"), bukan sesudahnya.
- Puncak: hening 0,5 sampai 0,8 detik, satu bidikan paling ekstrem yang belum pernah dipakai (±1 detik), lalu langsung wajah yang panik.
- Akibat aturannya selalu terlihat di layar sejak bidikan kedua. Tanpa itu ceritanya terasa tidak nyambung; di demo kedua, penghitung uang
  kos yang membuat operator langsung paham. Yang bertambah punya angka: `PenghitungNaik`. Naiknya makin besar, dan angka terakhir paling keterlaluan.
- Waktu hanya maju. Terang ke gelap terjadi sekali, di depan penonton: `suasana={t < padam ? 'senja' : 'malam'}` di panggung dan gangnya,
  `lampu={t < padam}` di `Gang3D`. Jangan siang, malam, lalu siang lagi antarpotongan.
- Penutup: seseorang keceplosan melanggar aturannya lagi, semua menoleh, lalu bidikan pembuka terulang dengan letak kamera yang sama.

## Seruan berulang
Satu kata pendek milik tokohnya (mis. "Yakin!") boleh jadi tanda: baris sendiri di `narasi.txt`, satu potongan per ketukan, tokoh dari sudut
rendah. Muncul di awal, di puncak, dan sebagai penutup. Kata ini satu-satunya caption yang memakai HURUF BESAR.

## Wajah, stiker, suara
- Wajah tenang di sebagian besar waktu; ekspresi besar hanya di titik balik. Reaksi mulai 6 sampai 8 frame sesudah kejadian.
- Satu stiker per momen, 0,5 sampai 2 detik, jatuh tepat di katanya, tidak menutupi wajah: "???", "ZZZ", "+1", "1 JAM KEMUDIAN".
- Warga di latar melakukan sesuatu, tidak serempak, dan tidak bergerak di depan punchline.
- Efek suara hanya di kejadian yang terlihat. Bunyi hiasan yang sama paling banyak dua kali berturut; bunyi khas aturannya justru selalu sama.

## Diperankan atau dinarasikan (diukur dari lima video 0,98 sampai 8,5 juta tayangan, 30 Des 2026; rinciannya di `data/referensi.md`)
Tentukan satu di awal, karena bunyi dan potongannya berlawanan:
- **Dinarasikan** (satu suara bercerita): ±130 kata per menit, bidikan 1,9 sampai 2,9 detik, tidak ada hening. Aturan potongan di atas berlaku.
- **Diperankan** (tokoh berdialog): ±36 kata per menit, bidikan 3 sampai 5 detik boleh, wajah diam boleh lama asal penonton sedang menunggu akibatnya.
  - Pilih SATU bunyi khas untuk akibat aturannya (mis. `hilang`), ulangi tepat di detik akibatnya, 5 kali atau lebih, tanpa bunyi lain di detik itu.
  - Hening 1 sampai 2 detik sesudah pertanyaan yang menjebak dan sebelum akibat terbesar: beri `(jeda 1.5)` di naskah dan `hening` di musik.json.
  - Musik kecil (`geser_db` -6) dan berhenti sama sekali di puncak. Bunyi khasnya paling keras di puncak, lebih kecil di awal.
- Celah aturannya dipakai tokoh berkali-kali untuk kebiasaan yang dikenal semua orang, lalu berbalik. Kata tren paling pas menjadi celah itu.

## Yang membuatnya terasa murah
Kamera di dalam dinding atau kepala, bahu yang memenuhi gambar, tokoh meluncur tanpa melangkah, semua tokoh tersenyum sama, wajah kaget
sepanjang video, tempat baru di hampir tiap potongan, bidikan diam lebih dari 3 detik, kata yang terpotong tepi layar, dan teks di atas mulut
atau mata.
