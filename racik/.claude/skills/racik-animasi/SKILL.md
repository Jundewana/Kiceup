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
- **Gerakan besar harus berbunyi, getaran harus bersebab.** Benda yang meluncur, jatuh, terulur, atau menghantam diberi efek di detik geraknya; gerakan
  lebih dari ±0,5 detik memakai bunyi sepanjang itu (`{"t": 10.8, "jenis": "nyerosot", "lama": 1.4}`), bukan satu `whoosh` pendek. `hentak` kamera hanya
  dipakai saat ada hantaman yang terlihat di layar pada detik yang sama, beserta `thump`. Layar yang bergetar sendiri terasa seperti galat.
- Musik dan efek suara: `racik/work/<ID>/musik.json`, contoh `{"lagu": "auto", "hening": [[17.2, 17.8]], "sfx": [{"t": 2.1, "jenis": "whoosh"}]}`.
  `lagu`: `auto` (dipilih program menurut mood resep), atau satu id dari `config/musik.yaml` bila `cocok`-nya pas dengan cerita. `hening`:
  detik musik berhenti, untuk jeda sebelum punchline. `pudar: [masuk, keluar]` = detik musik membesar dan mengecil pelan, `geser_db` (-12..0) = musik lebih kecil. Jangan memasang lagu lain atau `<Audio>` sendiri.
- Potongan lagu untuk satu adegan (hanya bila admin memberi lagunya): `(jeda 9)` di baris sendiri di `narasi.txt` membuat hening 9 detik (paling lama 12),
  lalu `"sisipan": [{"berkas": "potongan.wav", "t": 10.2, "lama": 9}]` di `musik.json`; berkasnya di `racik/work/<ID>/`.
- Resep `aturan-gang`: baca `racik/.claude/skills/racik-cerita-aturan/SKILL.md` sebelum menyusun bidikan.
- Resep `gim-simulasi`: ruangnya `RuangMaket` dan perabot `*Maket`, kameranya `bidikMaket(dari, sampai, {pusat, px, jarak, putar, dongak}, {…akhir})` dari `../../kit3d`;
  lapisan layarnya `BalonSim`, `MenuPilihan`, `BatangKeadaan`, `DaftarSyarat`, `PanelPencapaian` dari `../../kit`. Tokoh berbaring dibungkus `Rebah3D`; benda lenyap
  memakai `Lenyap3D` dan `Asap3D`. Menu atau daftar menempati y 1000–1248, jadi di bidikan wajah pilih `px` ±665 supaya dagu tetap di atasnya.

## Kontrak tampilan (diperiksa program/QA)
- Hook terlihat di detik 0 dan selesai ≤ 3 dtk. CTA (`KartuIkuti`, data brand) tampil ≥ 2 dtk terakhir.
- Zona aman Instagram: teks utama di x=108–900, y=269–1248; ukuran minimal 72 px (teks lain yang wajib terbaca minimal 48 px).
- Caption, frasa besar, dan judul RATA TENGAH: `left: ZONA.kiri, width: LEBAR_ZONA, textAlign: 'center'`, membesar dari tengah (`transformOrigin:
  'center'`), satu sumbu dengan tokoh yang bicara, dan tidak menutupi wajah atau rambutnya. Rata kiri hanya untuk daftar, penghitung, dan tulisan pada
  benda (papan, karcis, layar HP).
  Teks maksimal 2 baris di layar. Kanan atas dan tepi bawah dibiarkan kosong (antarmuka aplikasi).
- Font hanya Anton (judul) dan Plus Jakarta Sans (isi); warna dari `WARNA`/token tema, bukan hex mati.
- Teks layar lewat atribut `teks`, `judul`, `label`, `papan`, `baris`, atau teks JSX biasa agar QA bisa membacanya.
- `waktuKata(data, 'kata', detikAwalAdegan)` mencocokkan awalan kata ("jas" kena "jasa"): selalu beri detik awal.
- Bentuk benda (motor, helm, orang) bebas dirancang. Kendaraan yang berjalan menempel pada jalannya bila ada jalan (jalan
  perspektif = posisi dihitung dari kurva jalan yang sama). Tidak ada benda melayang atau menembus tanpa alasan cerita.
- **Ruangan harus utuh dan penuh.** Adegan di dalam ruangan memakai lantai sampai ke depan kamera, dinding di belakang dan kedua sisi, plafon, dan ukuran kos
  sungguhan (lebar ±4). Isi dindingnya (rak, jam, baju gantung, poster), bagian belakangnya (lemari, kardus, galon), dan lantai depannya (kasur, meja lipat,
  barang berserakan). Jangan mengambang di langit, jangan luas tapi kosong. Contoh: `KamarPenuh`, `PerabotKamar`, dan `IsiKamar` di
  `racik/remotion/src/videos/T53-02/Benda.tsx`. Barang di depan tidak boleh menutup mulut, kaki, atau benda yang sedang dibahas.
- **Sentuhan harus napak.** Benda yang dipegang menempel di telapak dengan jari melingkar di depannya, dan ikut gerak tangan itu; benda di
  lantai punya bayangan sentuh. Benda berlapis (tali sandal dan jari kaki, gelang, tas) lewat di celah atau di atas kulit, tidak menembusnya.
  Kaki bersandal memakai `Kaki3D` (lima jari, tali di sela jempol); jangan menggambar sendiri. Bagian yang di-close-up wajib dilihat
  sebesar layar penuh pada detik itu, bukan hanya di lembar frame kecil: di situ jari yang tembus tidak kelihatan.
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

## 3D (bawaan semua video baru; ikuti blok "Jenis animasi" di prompt tugas)
`import {…} from '../../kit3d'` (sumber `src/kit3d/sakedap/`). Satu `PanggungSakedap` per `Adegan`; teks 2D di luar kanvas. Satuan: 1 = tinggi
±tokoh sampai dada; lantai y 0, x kanan, z mendekati kamera. Bentuk dan warna tokoh kanon, sama seperti versi 2D.
```tsx
<Adegan dari={0} sampai={2.4}>
  <PanggungSakedap suasana="siang">
    <Kamera3D kunci={[{t: 0, pos: [0, 1.25, 2.2], lihat: [0, 1.1, 0], fov: 34}, {t: 2.4, pos: [0, 1.2, 1.6], lihat: [0, 1.15, 0], fov: 34}]} />
    <Gang3D suasana="siang" />
    <Ujang3D posisi={[0, 0, 0]} hadap={0.15} ekspresi={[[0, 'senang'], [1.4, 'kaget']]} aksi="tunjuk" />
    <Kata3D teks="YAKIN" posisi={[0, 1.95, 0.2]} mulai={1.4} />
  </PanggungSakedap>
</Adegan>
```
- `PanggungSakedap`: `suasana` siang | senja | malam (cahaya), `latar` = warna polos pengganti langit. Isi `suasana` yang sama di tempatnya.
- Jambul Ujang bisa terbelah dua: `jambulPisah={{buka, kiri, kanan}}`; `buka` 0 utuh sampai 1 berjauhan, `kiri`/`kanan` miring tiap belah (radian; positif menjauh, negatif mendekat). Isi dari `useDetik` supaya bergerak, jangan menggambar jambul sendiri.
  `hanya: 'kiri' | 'kanan'` menyisakan satu belahan. `busana={{kaus, celana, rompi}}` kostum untuk satu adegan, `tunduk` kepala menunduk (+) atau mendongak (-).
  Saat utuh (`buka: 0`): `condong` memiringkan seluruh jambul, `besar` skalanya.
- `proporsi="ramping"` di `Ujang3D` dan `Euis3D`: kepala lebih kecil, kaki dan badan lebih tinggi (±3 kepala), tinggi tubuh tetap. Pakai sama untuk semua tokoh
  dalam satu video. Jangan melebarkan badan tokoh atau mengubah `skala` di tengah cerita.
- `Ujang3D`, `Euis3D`, `MangGalon3D`, `PakDudung3D`: `ekspresi`, `aksi`, `bicara`, `lirik` persis versi 2D (Pak Dudung tanpa `ekspresi`);
  letaknya `posisi={[x, y, z]}`, `hadap` radian (positif = menoleh ke kanan layar), `skala`. Tinggi: Ujang, Euis, dan Pak Dudung ±1,4;
  Mang Galon ±1 (di samping mereka pakai `skala={0.55}`). Mulut mengikuti dialog sendiri.
- `Kosan3D`: `pintu={0..1}`, `malam`, `perabot`, `diPintu={<PakDudung3D posisi={[PINTU3D.x, 0, PINTU3D.z]} />}`. Tokoh berdiri di z -0,4 sampai 1.
- `Gang3D`: `suasana`, `bendera`, `papanKosan`, `lampu` (jalan dan jendela; `lampu={t < padam}` = padam di depan penonton). `Warga3D rupa={0..5}`: orang lewat, tidak pernah diberi nama atau dialog. `Konfeti3D mulai={…}`.
- `Kata3D`: satu kata (huruf besar otomatis) yang jatuh memantul di ruang; `mulai`, `sampai`, `ukuran`, `warna`. Untuk kata tren atau puncak
  lelucon, bukan pengganti caption. Program menjaganya tetap utuh di layar saat kamera maju; letakkan supaya tidak menutupi wajah.
- `CaptionKata` untuk dialog: `ucapan={data.ucapan}` (satu warna per pembicara), 2 sampai 3 kata. `PenghitungNaik label="Uang kos"
  kunci={[[0, 500000], [detik, 501000]]}` = angka yang naik di kiri atas; sembunyikan di bidikan yang matanya tertutup olehnya.
- Benda lain dibuat dari `Gembul` (balok gembul), `Tabung` (pipa lentur), dan `Vinil` (bahan mengilap), supaya bahannya sama dengan tokohnya.
- `aksi="tepok"` menempelkan telapak terbuka di dahi; sikunya keluar ke samping, jadi pakai jarak kamera ±2,3.
- Caption paling bawah y 1248, jadi di bidikan wajah dekat turunkan `pos` dan `lihat` ±0,17 supaya mulut di atas y 1100, tidak tertutup.
- Bidikan: wajah dekat kamera z ±1,5 dan tinggi ±1,2; setengah badan z ±2,6; lebar z ±4,8. Fov 34; di 9:16 lebar yang terlihat ±0,35 × jaraknya.
- `useFrame` dilarang (pakai `useDetik`), `@react-three/postprocessing` tidak jalan. Render memakai `--gl=vulkan` otomatis; cek `stills` dulu.

## Cek
- Tipe: `python main.py racik typecheck`. Frame: `python main.py racik stills <ID>` lalu lihat `lembar_stills.jpg` (≤ 480 px):
  hook terbaca di 0 dtk, teks tidak terpotong/bertumpuk, zona aman, rata tengah, kontras. Maksimal 2 putaran perbaikan.
- Render dan penyerahan dikerjakan program (`racik render`, `dalang edit-selesai`, `dalang qa`). Jawaban akhir 1–3 kalimat:
  resep yang diikuti, jumlah adegan, durasi, hal yang perlu ditinjau.
