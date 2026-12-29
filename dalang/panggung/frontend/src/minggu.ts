// Pemilih minggu Panggung: daftar minggu dari papan, pilihan yang aman, dan penyaring kejadian. Murni (tanpa DOM).
import { kelompok, kelompokKonten, rentangMinggu } from './konten.ts'

export interface RingkasMinggu { minggu: string; rentang: string; jumlah: number; menunggu: number; terbaru: boolean; disusun: boolean }

/** Satu entri per minggu, terbaru di atas. Yang dibatalkan tidak dihitung; `menunggu` = yang menunggu keputusan Anda.
 *  `disusun` = minggu yang sedang disusun: ikut terdaftar walau belum punya konten di papan. */
export function daftarMinggu(tugas: { minggu: string; status: string; permintaan?: any }[],disusun: string[] = []): RingkasMinggu[] {
  const per = new Map<string, { jumlah: number; menunggu: number }>(disusun.map((m) => [m, { jumlah: 0, menunggu: 0 }]))
  for (const t of tugas) {
    const m = per.get(t.minggu) ?? { jumlah: 0, menunggu: 0 }
    if (kelompok(t.status) !== 'batal') m.jumlah += 1
    if (kelompokKonten(t) === 'anda') m.menunggu += 1
    per.set(t.minggu, m)
  }
  return [...per.keys()].sort().reverse().map((minggu, i) => ({
    minggu, rentang: rentangMinggu(minggu), ...per.get(minggu)!, terbaru: i === 0, disusun: disusun.includes(minggu) && !per.get(minggu)!.jumlah,
  }))
}

/** Minggu yang valid: pilihan bila ada di daftar, selain itu yang terbaru ('' bila belum ada minggu sama sekali). */
export const pilihMinggu = (daftar: RingkasMinggu[], diminta?: string | null): string =>
  daftar.find((m) => m.minggu === diminta)?.minggu ?? daftar[0]?.minggu ?? ''

/** Minggu di sebelah `minggu` (−1 = lebih lama, 1 = lebih baru), atau null di ujung daftar. */
export function tetangga(daftar: RingkasMinggu[], minggu: string, arah: -1 | 1): string | null {
  const i = daftar.findIndex((m) => m.minggu === minggu)
  return i < 0 ? null : daftar[i - arah]?.minggu ?? null          // daftar terbaru-dulu: lebih lama = indeks lebih besar
}

/** Kejadian milik minggu itu: kolom minggu; bila kosong awalan ID (T49-…); tanpa keduanya hanya dianggap milik minggu terbaru. */
export function milikMinggu(e: { minggu?: string; id_tugas?: string }, minggu: string, terbaru = false): boolean {
  if (!minggu) return true
  if (e.minggu) return e.minggu === minggu
  const nomor = minggu.match(/-W(\d{2})$/)?.[1]
  if (e.id_tugas) return !!nomor && e.id_tugas.startsWith(`T${nomor}-`)
  return terbaru
}

/** Minggu ISO (Senin sampai Minggu) dari tanggal lokal, digeser `geser` hari: "2026-W53". */
export function mingguIso(geser = 0, kini = new Date()): string {
  const d = new Date(Date.UTC(kini.getFullYear(), kini.getMonth(), kini.getDate() + geser))
  d.setUTCDate(d.getUTCDate() + 4 - (d.getUTCDay() || 7))                // Kamis minggu itu menentukan tahunnya
  const awal = Date.UTC(d.getUTCFullYear(), 0, 1)
  return `${d.getUTCFullYear()}-W${String(Math.ceil(((d.getTime() - awal) / 864e5 + 1) / 7)).padStart(2, '0')}`
}
