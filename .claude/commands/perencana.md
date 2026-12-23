---
description: Agen Perencana (langkah 3): brief tren → kalender 7 hari data/plans/<minggu>.json → papan tugas (Direncanakan)
argument-hint: <minggu ISO, mis. 2026-W49>
---

Jalankan agen **Perencana** Dalang.

**Minggu target: $ARGUMENTS** (bila kosong, jalankan `python main.py dalang minggu-ini --depan` dan pakai hasilnya; jangan menghitung sendiri).

1. Baca `prompts/perencana.md` dan ikuti semua aturannya. Pastikan `data/briefs/<minggu>.md` ada; jika tidak, berhenti dan
   minta operator menjalankan `/riset <minggu>`.
2. Baca masukan sesuai daftar di prompt. Hitung tanggal Senin–Minggu minggu itu dengan Python (`date.fromisocalendar`), jangan menebak.
   Untuk tiap slot (video dan gambar), lakukan ideasi dulu menurut `prompts/ideasi.md` (4 kandidat, 1 terpilih, 1 cadangan).
3. Tulis `data/plans/<minggu>.json`, lalu `python main.py dalang plan-cek <minggu>` (maks 3 putaran perbaikan).
4. Lolos → `python main.py dalang plan-ke-papan <minggu> --dry-run`, lalu `python main.py dalang plan-ke-papan <minggu>`.
5. Laporan ke operator **≤ 6 baris** sesuai prompt. Langkah berikutnya: persetujuan admin (di Panggung, atau
   lewat bot Telegram/Discord). Sesudah disetujui, naskah ditulis otomatis (atau `python main.py dalang kreatif <ID>`).

Jangan mengubah brief, `config/`, atau memposting apa pun.
