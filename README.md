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
| Anoman | mencari tren dan momen, menulis brief mingguan | Claude Code |
| Kresna | menyusun kalender 5–7 konten | Claude Code |
| Cepot | menulis naskah dan caption | Gemini |
| Nakula | membuat video animasi atau gambar | Claude Code dan Remotion |
| Yudistira | menolak fakta tanpa sumber, cerita yang putus, dan video rusak | Groq dan pemeriksaan program |
| Gatotkaca | mengunggah ke akun yang kamu daftarkan | API Meta, YouTube, dan Buffer |
| Sadewa | membaca angka Instagram dan YouTube untuk riset berikutnya | API resmi |

Semuanya terlihat di **Panggung**, dasbor web yang memperlihatkan siapa sedang mengerjakan apa dan apa yang menunggu keputusanmu.

## Memasang

Perlu Python 3.12, Node.js, FFmpeg, dan Claude Code (paket Pro cukup). Perintah di bawah untuk Windows.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cd racik/remotion && npm install
cd ../../dalang/panggung/frontend && npm install && cd ../../..
```

1. Salin `.env.example` menjadi `.env`, lalu isi kunci Gemini dan Groq. Keduanya punya paket gratis.
2. Siapkan aset yang tidak ikut repo karena lisensi atau ukurannya:
   - font Clash Display dan Satoshi di `racik/assets/fonts/` (wajib untuk render)
   - model `.onnx` di `racik/assets/models/` (lihat README di sana)
   - musik di `racik/assets/music/` (daftar di `LICENSES.csv`)
3. Periksa dengan `python main.py periksa`, lalu jalankan `python main.py`. Panggung terbuka di http://localhost:8766.

Buka **Permintaan baru** di Panggung untuk membuat satu video, atau tulis `/senin` di Claude Code untuk menyusun jadwal seminggu.

## Membuat versimu sendiri

Sebagian besar cukup mengubah berkas konfigurasi.

| Yang diganti | Berkas |
|---|---|
| Nama akun, dunia cerita, warna, gaya bahasa, penutup video | `config/akun.yaml` |
| Tokoh: nama, sifat, kalimat khas, siapa yang boleh muncul | `config/tokoh.yaml` |
| Gambar tokoh dan latar | `racik/remotion/src/kit/sakedap/` |
| Suara tokoh: suara dasar, nada, tempo, arahan akting | `config/suara.yaml` |
| Isi seri, porsi, tagar, dan rubrik Selingan | `config/pillars.yaml` |
| Gaya edit: ritme, transisi, teks, musik | `racik/resep/*.yaml` |
| Gaya visual: palet, garis, huruf | `racik/remotion/src/kit/gaya.json` |
| Cara agen bercerita dan melucu | `prompts/kreatif.md`, `prompts/ideasi.md` |
| Cara agen menganimasikan | `prompts/buat_video.md` |

**Menambah tokoh**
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

Unggahan tertutup sampai kamu menulis nama akunnya di `akun_unggah` di `config/akun.yaml`. Akun lain selalu ditolak, walau kuncinya
berlaku.

| Tujuan | Yang disiapkan |
|---|---|
| Instagram | ID akun dan token API Meta di `.env`, serta `cloudflared` |
| Facebook | ID Halaman di `akun_unggah`, lalu `FB_APP_ID`, `FB_APP_SECRET`, dan `FB_USER_TOKEN` di `.env` ditukar dengan `python main.py dalang tukar_token_fb` |
| YouTube | klien OAuth di `.env`, lalu masuk lewat halaman Sambungan di Panggung |
| TikTok | akunnya disambungkan di [Buffer](https://buffer.com), lalu kunci API-nya diisi di `TIKTOK_BUFFER` |

Selama Panggung menyala, konten yang kamu setujui terbit di semua tujuan itu saat jam tayangnya tiba. Yang terlewat
paling lama sehari langsung menyusul begitu Panggung dinyalakan; lebih dari itu tidak dikirim. Status tiap akun ada di halaman Sambungan.

## Yang dijaga

- Tidak ada yang tayang tanpa persetujuan manusia.
- Angka di seri Fakta dan Selingan harus ada di `config/fakta.yaml` beserta sumbernya.
- Rahasia hanya di `.env`, yang tidak ikut git.
- Video orang lain dipelajari polanya, tidak disalin atau diunggah ulang.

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
