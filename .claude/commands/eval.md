---
description: Eval agen (saat ini: perencana): jalankan agen pada tiap kasus, nilai, catat skor
argument-hint: perencana <label, mis. v2-2026-11-27>
---

Jalankan eval agen **$ARGUMENTS** (format: `<agen> <label>`).

**Perencana dan Riset:** jangan menjawab kasusnya sendiri (sesi ini bisa melihat `harapan`). Agennya dijalankan terpisah di
sandbox tiap kasus (kuota Claude Pro, ±1 menit per kasus).

1. `python main.py dalang eval <agen> --jalankan --label <label>` (tambah `--hanya 01,02` untuk sebagian kasus). Perintah
   ini lama: jalankan di latar belakang.
2. Skor per kasus dan rata-rata tercetak dan dicatat ke `evals/<agen>/skor.csv` dan `hasil/`. Menilai ulang keluaran yang
   sudah ada: perintah yang sama tanpa `--jalankan`.
3. Laporkan skor rata-rata, kasus yang gagal beserta cek yang gagal, dan usulan perubahan prompt (jangan menerapkannya
   otomatis; versi prompt baru dicatat di `prompts/CHANGELOG.md` bersama skor sebelum/sesudah).

**Kreatif dan QA:** `python main.py dalang eval <agen> --label <label>` (API gratis, cache aktif).
