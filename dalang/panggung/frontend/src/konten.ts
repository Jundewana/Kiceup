// Halaman Semua konten: pengelompokan status, saringan, dan urutan per minggu. Murni (tanpa DOM).
export interface Butir { id: string; status: string; minggu: string; format: string; pilar: string; tanggal: string; jam: string }
export interface Saringan { kelompok: string; format: string; pilar: string }

// Urut menurut giliran: yang menunggu manusia lebih dulu. `semua` = apa saja kecuali yang dibatalkan.
export const KELOMPOK: { kunci: string; label: string; status: string[] }[] = [
  { kunci: 'semua', label: 'Semua', status: [] },
  { kunci: 'anda', label: 'Menunggu Anda', status: ['Direncanakan', 'Siap disetujui'] },
  { kunci: 'proses', label: 'Belum selesai', status: ['Revisi rencana', 'Disetujui', 'Menunggu rekaman', 'Diganti format', 'Siap diedit', 'Dianalisis', 'Dirender', 'Revisi edit'] },
  { kunci: 'jadwal', label: 'Terjadwal', status: ['Terjadwal'] },
  { kunci: 'tayang', label: 'Tayang', status: ['Tayang', 'Dievaluasi'] },
  { kunci: 'batal', label: 'Dibatalkan', status: ['Dibatalkan'] },
]

export const kelompok = (status: string): string => KELOMPOK.find((g) => g.status.includes(status))?.kunci ?? 'proses'
/** Kelompok satu konten: menunggu pembuka dipilih = giliran Anda walau statusnya masih Disetujui. */
export const kelompokKonten = (t: { status: string; permintaan?: any }): string => (menungguPembuka(t) ? 'anda' : kelompok(t.status))
const masuk = (t: Butir, kunci: string) => (kunci === 'semua' ? kelompok(t.status) !== 'batal' : kelompokKonten(t) === kunci)
const sesuai = (t: Butir, s: Saringan) => (!s.format || t.format === s.format) && (!s.pilar || t.pilar === s.pilar)

export const saring = <T extends Butir>(tugas: T[], s: Saringan): T[] => tugas.filter((t) => sesuai(t, s) && masuk(t, s.kelompok))

/** Angka di tiap tombol: berapa yang akan tampil bila kelompok itu dipilih dengan saringan format dan pilar sekarang. */
export function jumlahKelompok(tugas: Butir[], s: Saringan): Record<string, number> {
  const cocok = tugas.filter((t) => sesuai(t, s))
  return Object.fromEntries(KELOMPOK.map((g) => [g.kunci, cocok.filter((t) => masuk(t, g.kunci)).length]))
}

export function perMinggu<T extends Butir>(tugas: T[]): { minggu: string; tugas: T[] }[] {
  const urut = [...tugas].sort((a, b) => b.minggu.localeCompare(a.minggu) || `${a.tanggal} ${a.jam} ${a.id}`.localeCompare(`${b.tanggal} ${b.jam} ${b.id}`))
  const out: { minggu: string; tugas: T[] }[] = []
  for (const t of urut) {
    if (out[out.length - 1]?.minggu !== t.minggu) out.push({ minggu: t.minggu, tugas: [] })
    out[out.length - 1].tugas.push(t)
  }
  return out
}

/** Cuplikan video. Penanda versi wajib: ID dipakai ulang sesudah arsip, tanpa itu peramban menampilkan gambar konten lama. */
export const thumbUrl = (t: { id: string; sampul?: number | string | null; reel?: { url: string } | null }): string =>
  `/media/${t.id}/thumb.jpg?v=${t.sampul || t.reel?.url.split('v=')[1] || ''}`

const BULAN = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']
function seninMinggu(minggu: string): number | null {
  const m = minggu.match(/^(\d{4})-W(\d{2})$/)
  if (!m) return null
  const empat = Date.UTC(+m[1], 0, 4)                                  // 4 Januari selalu berada di minggu ke-1
  return empat - ((new Date(empat).getUTCDay() + 6) % 7) * 864e5 + (+m[2] - 1) * 7 * 864e5
}

/** "2026-W52" → ["2026-12-21", "2026-12-27"]: batas isian tanggal supaya jadwal tidak keluar dari minggunya. */
export function hariMinggu(minggu: string): [string, string] | null {
  const senin = seninMinggu(minggu)
  if (senin === null) return null
  const iso = (t: number) => new Date(t).toISOString().slice(0, 10)
  return [iso(senin), iso(senin + 6 * 864e5)]
}

/** "2026-W49" → "30 Nov sampai 6 Des 2026" (Senin sampai Minggu, kalender ISO). */
export function rentangMinggu(minggu: string): string {
  const senin = seninMinggu(minggu)
  if (senin === null) return ''
  const [a, b] = [new Date(senin), new Date(senin + 6 * 864e5)]
  const teks = (d: Date) => `${d.getUTCDate()} ${BULAN[d.getUTCMonth()]}`
  const tahunAwal = a.getUTCFullYear() !== b.getUTCFullYear() ? ` ${a.getUTCFullYear()}` : ''
  const awal = a.getUTCMonth() === b.getUTCMonth() ? `${a.getUTCDate()}` : `${teks(a)}${tahunAwal}`
  return `${awal} sampai ${teks(b)} ${b.getUTCFullYear()}`
}

/** Permintaan baru: yang menunggu pilihan pembuka dulu, lalu yang terbaru (ID memecah seri di hari yang sama). */
export const menungguPembuka = (t: any): boolean => !!t.permintaan?.hook_opsi && !t.permintaan.hook_dipilih && t.status === 'Disetujui'

export function urutPermintaan(tugas: any[]): any[] {
  return tugas.filter((t) => t.permintaan && t.status !== 'Dibatalkan').sort((a, b) => Number(menungguPembuka(b)) - Number(menungguPembuka(a))
    || String(b.permintaan.dibuat).localeCompare(String(a.permintaan.dibuat)) || b.id.localeCompare(a.id))
}
