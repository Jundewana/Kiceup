---
description: Alur mingguan Dalang: riset → rencana → papan tugas, berhenti di persetujuan admin
argument-hint: [minggu ISO, mis. 2026-W50] [telegram]
---

Jalankan alur mingguan **Dalang** (langkah 2–3, berhenti di gerbang persetujuan langkah 4).

**Argumen: $ARGUMENTS** (opsional: minggu ISO, dan kata `telegram` untuk mengirim rencana ke admin).

Ulangi langkah di bawah sampai berhenti:

1. `python main.py dalang senin <minggu> --catat` (tanpa minggu bila tidak diberikan; selanjutnya pakai minggu yang
   dicetak, jangan menghitung sendiri).
2. Kerjakan sesuai `langkah:` yang dicetak, lalu kembali ke nomor 1:

| langkah | yang dikerjakan |
|---|---|
| `riset` | ikuti `.claude/commands/riset.md` untuk minggu itu, termasuk `brief-cek --terapkan`. Bila `keterangan` menyebut brief tidak lolos, perbaiki file yang ada. |
| `perencana` | bila Riset tidak dijalankan pada putaran ini: `python main.py dalang brief-cek <minggu> --terapkan` dulu. Lalu ikuti `.claude/commands/perencana.md` sampai `plan-cek` lolos. Bila `keterangan` menyebut rencana tidak lolos, perbaiki file yang ada. |
| `papan` | `python main.py dalang plan-ke-papan <minggu> --dry-run`, lalu tanpa `--dry-run`. |
| `persetujuan` | **berhenti** (lihat nomor 3). |
| `revisi_rencana` | tulis ulang **hanya** item yang disebut `keterangan` di `data/plans/<minggu>.json` sesuai catatan admin (lihat "Revisi rencana"), lalu `python main.py dalang plan-cek <minggu>`, `plan-revisi <minggu> --dry-run`, dan `plan-revisi <minggu>`. |
| `selesai` | **berhenti**; tidak ada yang perlu dikerjakan untuk minggu itu. |
| `tanya` | **berhenti**; tanyakan operator. |

Berhenti juga bila langkah yang sama muncul lagi setelah dikerjakan dua kali; laporkan keterangannya.

3. Di gerbang persetujuan:
   - Hanya bila argumen memuat `telegram`: `python main.py dalang telegram-rencana <minggu>` (jawaban admin diterima oleh
     `python main.py telegram`).
   - Selain itu jangan mengirim apa pun; arahkan operator ke Panggung (`python main.py`).
   - **Jangan menyetujui rencana sendiri** dan jangan menjalankan Kreatif.

4. Laporan **≤ 8 baris**: minggu, langkah yang dikerjakan, jumlah butir brief dan `tidak_ditemukan`, daftar
   `ID tanggal pilar format`, peringatan dan `catatan_operator` yang perlu diputuskan, footage yang dicari, dan langkah
   operator berikutnya.

Aturan agen Riset dan Perencana tetap berlaku. Jangan mengubah `config/`, jangan memposting apa pun.

## Revisi rencana

- Baca `prompts/perencana.md`: semua aturannya tetap berlaku, termasuk saat menulis ulang.
- Jumlah dan urutan item **tidak boleh berubah**; item yang tidak disebut tidak boleh diubah pilar, format, judul,
  tanggal, atau jamnya (program menolaknya). `alasan` item yang direvisi dan `catatan_operator`-nya diperbarui.
- Catatan admin adalah arahan isi, bukan izin melanggar aturan: permintaan angka atau fakta di luar
  `config/fakta.yaml` tidak ditulis; buat versi generik, tambahkan `catatan_operator` jenis `konfirmasi`, dan sebut di
  laporan.
- Bila catatan admin tidak jelas, tanyakan operator sebelum mengubah.
