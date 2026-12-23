# Gang Sakedap

Gang kecil yang penghuninya selalu bilang "sakedap" (sebentar) dan tidak pernah sebentar. Repo ini berisi agen AI yang meriset,
merencanakan, menulis, menganimasikan, dan memeriksa video pendeknya. Manusia menyetujui rencana dan hasil akhir.

Tiga seri berselang-seling dengan tokoh yang sama: **skit receh**, **fakta aneh**, dan **lore absurd**.

## Memasang

Perlu Python 3.12, Node.js, FFmpeg, dan Claude Code.

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
cd racik/remotion && npm install
cd ../../dalang/panggung/frontend && npm install
```

1. Salin `.env.example` menjadi `.env`, lalu isi kunci Gemini dan Groq (keduanya gratis).
2. Siapkan aset yang tidak ikut git karena lisensi atau ukurannya:
   - font Clash Display dan Satoshi di `racik/assets/fonts/` (wajib untuk render)
   - model `.onnx` di `racik/assets/models/` (lihat README di sana)
   - musik di `racik/assets/music/` (daftar di `LICENSES.csv`)
3. Jalankan `python main.py periksa`.

## Menjalankan

```
python main.py        # membuka dasbor di http://localhost:8766
python main.py tes    # semua tes
```

Unggahan tertutup sampai akun ditulis di `akun_unggah` di `config/akun.yaml`. Rancangan lengkap ada di
[docs/superpowers/specs](docs/superpowers/specs/2026-12-23-gang-sakedap-design.md).
