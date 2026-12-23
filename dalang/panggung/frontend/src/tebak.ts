// Menebak "Tentang" dan "Bentuk" dari kalimat permintaan. Hanya saran: yang dipilih admin sendiri tidak pernah ditimpa.
const PILAR: Record<string, RegExp> = {
  skit: /\b(skit|lucu|receh|kos|kosan|ujang|euis|dudung|mie|kasbon|nongkrong)\b/g,
  fakta: /\b(fakta|aneh|ternyata|hewan|rekor)\b/g,
  lore: /\b(lore|misteri|asep|hantu|kunti|teori|kamar pojok)\b/g,
  selingan: /\b(selingan|kenapa|mitos|sejarah|asal-usul|asal kata|sains|teknologi|ai|otp|aplikasi|kalau tiba-tiba|dompet|hemat|badan|tidur|tebakan|teka-teki)\b/g,
}

// urutan = prioritas: "tanpa diedit" menang atas "video"/"poster" yang ikut disebut
const BENTUK: [string, RegExp][] = [
  ['foto', /\b(foto|gambar)\w*\b[^.!?\n]{0,40}\bapa adanya|(tanpa|jangan|gak|ga|nggak|tidak|ngga)( usah)?( di)?[ -]?edit/],
  ['carousel', /\b(carousel|carrousel|karosel)/],
  ['poster', /\bposter/],
  ['video', /\b(video|vid\b|reels?\b)/],
]

/** Pilar dengan kata kunci terbanyak; '' bila tidak ada atau seri (dibiarkan seperti semula). */
export function tebakPilar(teks: string): string {
  const s = teks.toLowerCase()
  const skor = Object.entries(PILAR).map(([k, pola]) => [k, new Set(s.match(pola) || []).size] as const).sort((a, b) => b[1] - a[1])
  return skor[0][1] > skor[1][1] ? skor[0][0] : ''
}

export function tebakBentuk(teks: string): string {
  const s = teks.toLowerCase()
  return BENTUK.find(([, pola]) => pola.test(s))?.[0] || ''
}
