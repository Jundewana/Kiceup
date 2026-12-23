// Pesan galat dan hasil pemeriksaan ditulis untuk operator (nama berkas, nama cek, tanda kode). Untuk pegawai biasa: bahasa sehari-hari.
const NAMA: [RegExp, string][] = [
  [/narasi\.txt/gi, 'naskah suara'], [/Video\.tsx/gi, 'video'], [/qa\.json/gi, 'hasil pemeriksaan'],
  [/caption\.json/gi, 'caption'], [/kreatif\.json/gi, 'naskah Cepot'], [/reel\.mp4/gi, 'video jadi'],
  [/brand\.yaml/gi, 'data merek'], [/data\.json/gi, 'data video'], [/musik\.json/gi, 'pengaturan musik'],
  [/\bindex\.ts\b/gi, 'daftar video'], [/\bKerangka\b/g, 'kerangka'],
]

// Nama cek otomatis QA ("bahan_akhir: ...") menjadi kalimat biasa.
const CEK: Record<string, string> = {
  bahan_akhir: 'Bahan video belum lengkap', fakta: 'Ada fakta yang tidak cocok dengan data resmi', nomor_kontak: 'Nomor kontak tidak sesuai',
  hook_3_detik: 'Pembuka kurang kuat', cta_ada: 'Ajakan di akhir belum ada', caption_baris_pertama: 'Baris pertama caption lemah',
  hashtag_pilar: 'Hashtag belum sesuai', lisensi_footage: 'Lisensi klip belum jelas', render_resolusi: 'Ukuran video tidak sesuai',
  render_fps: 'Kecepatan frame video tidak sesuai', render_durasi: 'Panjang video tidak sesuai rencana',
}

export function rapikanPesan(teks?: string | null): string {
  let s = (teks || '').trim()
  if (!s) return ''
  s = s.replace(/^TIDAK BISA:\s*/i, 'Nakula belum bisa mengerjakannya: ')
  s = s.replace(/^([a-z0-9]+(?:_[a-z0-9]+)+|fakta):\s*/, (_, k) => (CEK[k] ? `${CEK[k]}: ` : ''))
  for (const [re, ganti] of NAMA) s = s.replace(re, ganti)
  s = s.replace(/\b[\w-]+\.(?:json|tsx?|ya?ml|csv|py|md|jsonl)\b/gi, 'berkas')        // nama berkas lain yang belum dikenal
  s = s.replace(/\b(?:data|racik)\/[\w./-]+/g, 'berkas')                                    // alamat folder
  s = s.replace(/^Caption kosong\s*[–-]\s*/i, 'Caption kosong: ')
  return s.replace(/`/g, '').replace(/\*\*/g, '').replace(/\s+/g, ' ')
}
