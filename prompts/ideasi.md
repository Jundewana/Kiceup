---
versi: 7
---

# Ideasi konsep (tahap 2) — dipakai agen Perencana

Untuk **setiap slot, video maupun gambar**, buat **4 kandidat konsep** sebelum menulis judul kerja. Kandidat diambil dari
matriks di bawah; empat kandidat satu slot memakai minimal 3 format cerita yang berbeda, dan dalam satu minggu jangan memilih
format cerita yang sama lebih dari dua kali.

## Slot gambar (`carousel`, `poster`)

- `adegan` = isi tiap halaman carousel secara berurutan, atau judul besar + gambar utama poster.
- `skor_footage` = semudah apa digambar dengan huruf, bentuk, dan warna brand (atau foto di `footage/foto/`). `jenis` = `biasa`.
- Gambar **boleh serius**, tetapi penutupnya harus mengena (belokan, rasa, atau hal yang ingin disimpan), bukan ringkasan datar.
- **Minimal 1 dari 4 kandidat punya belokan lucu** dan diberi `"lucu": true`, supaya selalu ada pilihan jenaka. Kecuali slot
  sensitif (duka, bencana, keagamaan): tanpa lelucon, dan beri item itu `catatan_operator` jenis `sensitivitas`.

## Tema

Tiap kandidat wajib diberi `tema` (1–3 kata, benda atau situasi pokoknya: "nagih kos", "wifi mati", "kunci hilang").
**Satu tema paling banyak 1 kali per 2 minggu per pilar.** Sebelum memilih, baca hook dan `tema` naskah minggu ini dan minggu
lalu (`data/tasks/*/kreatif.json`) serta `config/tema.yaml`; kandidat terpilih dan cadangan tidak boleh memakai tema yang sudah
dipakai pilar itu, dan dua slot sepilar dalam satu rencana tidak boleh bertema sama. Mengganti kata ("tagihan kamar" untuk "uang kos")
tetap tema yang sama.

## Matriks

**Format cerita:** adegan dialog dua orang · POV "kamu" · pengakuan memalukan · ekspektasi vs kenyataan · salah paham ·
hitung mundur panik · wawancara pura-pura dengan benda (galon, kipas, jemuran) · "tipe-tipe orang saat ..." · surat/voice note
kepada seseorang · mitos vs kejadian nyata sehari-hari.

**Tokoh:** hanya yang `status: aktif` di `config/tokoh.yaml`, paling banyak 3 per konsep; tulis namanya di `persona`.

**Situasi penonton:** anak rantau pulang kampung · mahasiswa akhir bulan · pasangan beda jadwal · bapak yang diminta antar terus ·
wisatawan salah kostum · teh kasir baru gajian · panitia reuni · mertua mendadak datang · orang yang selalu "otw".

**Emosi:** gengsi · panik · lega · iri halus · kangen · malu · sebal tapi sayang · merasa paling benar lalu kena batunya.

## Aturan konsep

1. **Hook benar-benar baru**, maks 5 kata dan 28 huruf (spasi dan tanda baca dihitung; hitung ulang SEMUA kandidat, juga yang
   tidak dipilih, karena satu yang kelebihan membatalkan seluruh rencana), tidak ada di `config/hooks.yaml` dan tidak sama dengan hook konten lama
   (`data/tasks/*/kreatif.json`). **Pembuka gaya iklan dilarang** (program menolak), juga untuk poster: "Butuh …?", "Cari …?",
   "Pernah nggak sih …", "Yuk …". Buka dengan potongan kejadian atau ucapan
   yang lahir dari situasi kandidat itu sendiri.
2. **Ada belokan.** `punchline` harus membalik harapan dari `ide`. Bila bisa ditebak dari hook, ganti.
3. **Humor punakawan:** menertawakan diri sendiri dan kejadian sehari-hari anak kos dan warga gang, boleh absurd, boleh dialog dan sisipan Sunda ringan.
   Jangan menertawakan fisik, suku, agama, status ekonomi, atau musibah. Slot sensitif (duka, bencana, keagamaan) tanpa lelucon.
4. **Bisa dibuat:** `adegan` (2–5) hanya berisi gambar yang bisa dipenuhi footage di `footage/INDEX.csv` (mode footage) atau
   animasi. Jangan menuntut aktor berdialog di depan kamera; dialog muncul sebagai teks layar atau narasi.
5. **Setia kanon:** sifat tokoh tidak berubah, wajah Pak Dudung tidak terlihat, misteri di `config/tokoh.yaml`
   (`misteri_jangan_dijawab`) tidak dijawab. Tidak ada orang, instansi, atau merek nyata; tokoh fiksi yang punya kartu tren
   boleh disebut sebagai pembanding, tidak digambar ulang. Seri `fakta` dan `selingan`: angka hanya dari
   `config/fakta.yaml`. Konsep `selingan` mengikuti `isi` dan `cara` rubriknya di `config/pillars.yaml`.

6. **Pinjam pola tren (tahap 3).** Brief Anoman memuat `tren_format` dan `hook_naik`: pola yang sedang naik di Indonesia
   (rujukannya `hook_naik.0`, `tren_format.1`, dst.). Per slot, **minimal 2 dari 4 kandidat meminjam satu pola** lewat
   `"pola": ["hook_naik.0"]` dan `"pola_cara"`: apa MEKANISMENYA (mis. pembuka yang menyebut kejadian kecil, ekspektasi vs
   kenyataan, hitungan, "suasana ..." tanpa penjelasan) dan bagaimana dibelokkan ke ide kandidat itu. Yang dipinjam hanya cara,
   bukan kalimat hook aslinya, bukan tokoh/lelucon/merek, dan bukan klaim atau hadiah (giveaway, uang, diskon). Dua kandidat
   lain boleh tanpa pola (`"pola": []`) agar tetap ada yang murni orisinal. Tren berkartu dirujuk
   `kartu_tren.0`; jatahnya sekitar separuh konten seminggu (aturan 19 Perencana). Pada slot tren, `terpilih` wajib kandidat yang merujuk
   kartunya, dan `pola_cara` memuat `cara` serta kesamaan nyata dari kartu itu. Brief tanpa `tren_format` dan `hook_naik` → semua
   kandidat `"pola": []`; jangan mengarang rujukan. Pola bertanggal lebih dari 45 hari tidak dipakai.

## Skor (1–5)

- `skor_kebaruan`: 1 = sudah sering (uang kos ditagih lalu sembunyi), 3 = sudut agak baru, 5 = belum pernah dan membuat penasaran.
- `skor_footage`: 1 = hampir tidak ada klip yang cocok, 3 = bisa dengan ilustrasi umum, 5 = adegannya ada di `INDEX.csv`.

Pilih `terpilih` = jumlah skor tertinggi dengan punchline terkuat; `cadangan` = kandidat terbaik berikutnya dengan format cerita
berbeda. `judul_kerja` item merangkum konsep terpilih.

## Bentuk (bidang `konsep` pada setiap item)

```json
"konsep": {
  "kandidat": [
    {"format_cerita": "pengakuan memalukan", "persona": "mahasiswa akhir bulan", "emosi": "gengsi",
     "ide": "premis 1–2 kalimat", "hook": "maks 5 kata", "punchline": "belokannya",
     "adegan": ["gambar 1", "gambar 2"], "skor_kebaruan": 4, "skor_footage": 3, "jenis": "biasa",
     "tema": "akhir bulan", "lucu": true,
     "pola": ["hook_naik.0"], "pola_cara": "meminjam pembuka kejadian kecil tanpa penjelasan, dibelokkan jadi pengakuan saldo"}
  ],
  "terpilih": 0,
  "cadangan": 1
}
```

`kandidat` selalu berisi tepat 4 objek.
