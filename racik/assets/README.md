# assets/

- `logo/` — logo akun (belum ada; PNG transparan).
- `fonts/<Keluarga>/` — satu folder per keluarga font (Montserrat, Anton, Bebas_Neue, ...). Zip asli di `fonts/_arsip_zip/` (tidak di-commit).
- `music/<mood>/` — musik **bebas royalti**, per mood. Panduan lengkap: [music/README.md](music/README.md).
  Musik trending ditambahkan manual di aplikasi Instagram saat unggah.
- `music/pustaka/` — musik latar animasi dari `config/musik.yaml`; diunduh sendiri saat pertama dipakai (`python main.py racik musik-siapkan` untuk semuanya).
- `sfx/` — efek suara transisi (`whoosh`, `thump`, `pop`) **disintesis sendiri** oleh `autoreels/render/sfx.py` (bebas royalti); dibuat ulang otomatis bila dihapus.
