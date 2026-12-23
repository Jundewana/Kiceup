---
description: Edit video untuk satu tugas (langkah 9–10): video animasi Remotion + narasi Edge TTS (default prototipe), atau --footage
argument-hint: <ID tugas, mis. T49-01> [--footage]
---

Kerjakan langkah 9–10 alur Dalang untuk tugas **$ARGUMENTS** lewat Racik. Default prototipe = **video animasi + narasi Edge TTS**
(footage stok masih sulit). Baca skill `racik/.claude/skills/racik-animasi/SKILL.md` lebih dulu (mode
`--footage`: skill `racik-footage`), lalu ikuti persis. Baca juga `prompts/resep_nakula.md` dan resep untuk konten ini
(`racik/resep/<nama>.yaml`, dari catatan `[resep: …]` di papan atau dipilihkan `python -c "from dalang import resep"`); buka semua berkas
contohnya sebelum menulis kode.

1. **Narasi & bahan** (lewati bila status papan sudah `Dianalisis`, `data/tasks/<ID>/narasi.txt` sudah final, dan
   `racik/remotion/public/<ID>/data.json` ada): jalankan `python main.py dalang edit-siapkan <ID>` → membuat draf `narasi.txt` bila
   belum ada. TULIS ULANG narasi sesuai skill, jalankan lagi `edit-siapkan` (Edge TTS → `data.json`, status → Dianalisis).
   Mode footage: `python main.py dalang edit-siapkan <ID> --footage` (klip dari `footage/INDEX.csv`). Bila gagal (format/footage/internet), laporkan.
2. **Baca bahan** sesuai skill: `data.json`, `racik/work/<ID>/naskah.txt`, `data/tasks/<ID>/kreatif.json`, `config/akun.yaml`.
3. **Rencana adegan** singkat di jawaban, lalu tulis `racik/remotion/src/videos/<ID>/Video.tsx` dan daftarkan di
   `src/videos/index.ts`. Buat daftar langkah dengan TodoWrite.
4. `python main.py racik typecheck` → `python main.py racik stills <ID>` → Read `racik/work/<ID>/lembar_stills.jpg` dan perbaiki (maks 2 putaran).
5. Tulis `data/tasks/<ID>/caption.json`, lalu `python main.py racik render <ID>` dan `python main.py dalang edit-selesai <ID>` (status → Dirender).
6. Laporkan 3–5 baris: hook, jumlah adegan, durasi, hal yang perlu ditinjau. Langkah berikutnya: `python main.py dalang qa <ID>`
   (QA tahap render memindahkan status ke Siap disetujui atau Revisi edit).

Aturan: jangan mengubah sifat tokoh di config/tokoh.yaml; jangan memposting apa pun; jangan mengubah `src/kit/` tanpa bertanya;
frame ≤ 480 px; status papan tugas hanya lewat perintah `dalang`, jangan tulis CSV sendiri. `main.py` mencari sendiri Python proyek.
