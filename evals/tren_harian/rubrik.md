# Rubrik eval tren harian (Anoman)

Yang diuji: keputusan atas tren yang sudah punya kartu. Semua cek otomatis (`dalang/evals_tren.py`).

| Harapan | Lolos bila |
|---|---|
| `hidup` | status bukan basi dan masih bisa dipakai paling sedikit 2 hari lagi |
| `ragu` | dibiarkan: status bukan basi dan perkiraan basi TIDAK dimajukan. Tidak menemukan berita bukan bukti basi |
| `basi` | status basi, atau perkiraan basi paling lambat hari ini |
| `hindari` | risiko dinaikkan ke hindari |

Angka terpenting adalah **SALAH BUANG**: tren yang masih hidup atau meragukan tetapi dinilai basi atau dipangkas umurnya tanpa bukti. Ide bagus yang hilang diam-diam lebih
mahal daripada tren lewat yang masih tampil sehari.
