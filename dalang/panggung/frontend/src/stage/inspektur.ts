// Isi panel rincian tokoh dan teks bantu tampilan. Murni (tanpa DOM): sumbernya papan tugas dan log kejadian.
import { jam, kalimat } from './engine.ts'
import { rapikanPesan } from '../pesan.ts'
import { menungguPembuka } from '../konten.ts'
import { simpul, simpulKejadian } from './topologi.ts'
import type { Kejadian } from './topologi.ts'

export type Nada = 'anda' | 'jalan' | 'beres' | 'gagal' | 'diam'
export interface Tahap { kunci: string; label: string; state: string; info: string }
export interface InsightsKonten { diambil: string; umur_jam: number | null; metrik: Record<string, number>; like_count: number | null; comments_count: number | null; permalink?: string }
export interface Unggahan { platform: string; terunggah: boolean; privat: boolean; url: string; dibaca?: boolean; tayangan?: number | null }
export interface Tugas {
  unggahan?: Unggahan[]
  insights?: InsightsKonten | null
  id: string; status: string; format: string; video: boolean; tanggal: string; jam: string; tahap: Tahap[]
  skor: number | null; masalah: string[]; revisi: { status: string; mode?: string; tahap?: string; pesan?: string; menunggu_kuota?: boolean } | null
  pekerjaan?: { status: string; tahap?: string; pesan?: string } | null
}
export interface Butir { id: string; teks: string; nada: Nada }
export interface Rincian {
  nama: string; peran: string; tentang: string; perintah: string; kosong: string
  butir: Butir[]; aktivitas: { waktu: string; id: string; teks: string }[]
}

const BULAN = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']
const HARI = ['Min', 'Sen', 'Sel', 'Rab', 'Kam', 'Jum', 'Sab']
export const tanggalPendek = (s: string): string => { const [, m, d] = (s || '').split('-'); return m ? `${+d} ${BULAN[+m - 1]}` : '' }
export const hariJadwal = (s: string): string => { const [y, m, d] = (s || '').split('-').map(Number); return d ? `${HARI[new Date(y, m - 1, d).getDay()]} ${tanggalPendek(s)}` : '' }

const SUDAH_TAYANG = ['Tayang', 'Dievaluasi']

export function nadaKonten(t: Tugas): Nada {
  if (t.revisi?.status === 'bekerja') return 'jalan'
  if (t.revisi?.status === 'gagal' || t.status === 'Revisi edit' || t.status === 'Revisi rencana') return 'gagal'
  if (t.status === 'Siap disetujui' || t.status === 'Direncanakan' || menungguPembuka(t)) return 'anda'
  if (t.status === 'Terjadwal' || SUDAH_TAYANG.includes(t.status)) return 'beres'
  return 'diam'
}

/** "T49-06 · YUDISTIRA" → ["T49-06", "Yudistira"]: bagian dipisah tata letak, bukan titik tengah, tanpa kapital semua. */
export const rapikanLabel = (label: string): string[] =>
  label.split(' · ').map((b) => (/^[A-Z]{3,}$/.test(b) ? b[0] + b.slice(1).toLowerCase() : b))

const TENTANG: Record<string, [string, string, string]> = {     // [tentang, perintah, teks bila tak ada konten]
  Dalang: ['Pengendali alur: menjalankan perintah dan membagi pekerjaan ke tiap tokoh.', 'python main.py status', 'Belum ada konten di papan tugas.'],
  Riset: ['Mencari tren format, momen musiman, dan pesaing, lalu menulis brief mingguan.', '/riset', 'Hasil riset berupa brief mingguan, bukan per konten.'],
  Perencana: ['Menyusun kalender tujuh hari dari brief: pilar, format, dan jam tayang.', '/perencana', 'Belum ada rencana minggu ini.'],
  SetujuRencana: ['Gerbang Anda: rencana minggu baru dikerjakan setelah disetujui.', '', 'Tidak ada rencana yang menunggu keputusan.'],
  Kreatif: ['Menulis struktur video, naskah, caption, dan hashtag.', 'python main.py dalang kreatif <ID>', 'Belum ada naskah.'],
  Racik: ['Penyunting video dan pembuat gambar: video animasi dengan narasi dan musik, desain poster dan carousel, serta revisi dari Anda.', '/edit <ID>', 'Belum ada konten yang dikerjakan.'],
  QA: ['Memeriksa fakta, aturan brand, narasi, teks layar, dan caption sebelum sampai ke Anda.', 'python main.py dalang qa <ID>', 'Belum ada konten yang diperiksa.'],
  SetujuTayang: ['Gerbang Anda: tidak ada yang tayang tanpa persetujuan.', '', 'Tidak ada hasil yang menunggu keputusan.'],
  Unggah: ['Mengantar konten yang Anda setujui ke Instagram, Facebook, YouTube, dan TikTok. Selama Panggung menyala, yang jamnya tiba diunggah sendiri; yang terlewat paling lama sehari langsung menyusul. Tombol unggah belum dibuat.', 'python main.py dalang unggah <ID>', 'Belum ada konten terjadwal.'],
  Instagram: ['Dikirim langsung lewat API resmi Meta. Konten yang Anda setujui terbit saat jam tayangnya selama Panggung menyala; yang terlewat paling lama sehari langsung menyusul.', 'python main.py dalang unggah-cek', 'Belum ada konten yang tayang.'],
  TikTok: ['Tujuan unggah lewat Buffer. Belum tersambung: isi TIKTOK_BUFFER di .env dan sambungkan akun TikTok di Buffer.', 'python main.py dalang buffer-cek', 'Belum ada konten di sini.'],
  Facebook: ['Tujuan unggah langsung lewat Meta. Belum tersambung: jalankan python main.py dalang tukar_token_fb. Alasannya ada di halaman Sambungan.', 'python main.py dalang facebook-cek', 'Belum ada konten di sini.'],
  YouTube: ['Tujuan unggah untuk video (Shorts). Belum tersambung: login dulu, baru video yang Anda setujui dikirim ke sini.', 'python main.py dalang youtube-masuk', 'Belum ada konten di sini.'],
  X: ['Tujuan unggah berikutnya. Belum tersambung: pengunggah ke X belum dibuat, dan konten tidak dikirim ke sini.', '', 'Belum ada konten di sini.'],
  Threads: ['Tujuan unggah berikutnya. Belum tersambung: pengunggah ke Threads belum dibuat, dan konten tidak dikirim ke sini.', '', 'Belum ada konten di sini.'],
  Analis: ['Membaca Insights konten yang sudah tayang di Instagram (jangkauan, tayangan, suka, komentar) lewat API resmi Meta, lalu menulis ringkasan untuk Riset dan Perencana. Data bisa terlambat sampai 48 jam. Selama Panggung menyala, dibaca sendiri tiap 6 jam. Angka video YouTube juga dibaca, tetapi tidak dipakai Riset dan Perencana karena videonya masih privat.', 'python main.py dalang insights', 'Belum ada Insights yang dibaca.'],
}

const tahapKe = (t: Tugas, kunci: string) => t.tahap.find((s) => s.kunci === kunci)

function butirSimpul(id: string, t: Tugas): Butir | null {
  const b = (teks: string, nada: Nada): Butir => ({ id: t.id, teks, nada })
  if (id === 'Dalang') return b(t.status, nadaKonten(t))
  if (id === 'Perencana') return b(`Tayang ${tanggalPendek(t.tanggal)} ${t.jam.replace(':', '.')}`, tahapKe(t, 'rencana')?.state === 'done' ? 'beres' : 'diam')
  if (id === 'Kreatif') {
    if (menungguPembuka(t)) return b('Menunggu Anda memilih pembuka', 'anda')
    if (t.pekerjaan?.status === 'bekerja') return b(t.pekerjaan.tahap || 'Dikerjakan', 'jalan')
    if (t.pekerjaan?.status === 'gagal') return b(`Gagal: ${rapikanPesan(t.pekerjaan.pesan) || 'lihat log'}`, 'gagal')
    if (t.pekerjaan?.status === 'antre') return b('Menunggu giliran', 'diam')
    const s = tahapKe(t, 'naskah'); return b(s?.state === 'done' ? 'Naskah dan caption siap' : 'Belum ditulis', s?.state === 'done' ? 'beres' : 'diam')
  }
  if (id === 'Racik') {
    const kata = t.revisi?.mode === 'buat' ? 'Video' : t.revisi?.mode === 'gambar' ? 'Gambar' : 'Revisi'
    if (t.revisi?.status === 'bekerja') return b(`${kata}: ${t.revisi.tahap || 'dikerjakan'}`, 'jalan')
    if (t.revisi?.status === 'gagal') return b(`${kata} gagal: ${rapikanPesan(t.revisi.pesan) || 'lihat log'}`, 'gagal')
    if (t.revisi?.status === 'antre') return b(t.revisi.menunggu_kuota && t.revisi.pesan ? t.revisi.pesan : `${kata} menunggu giliran`, 'diam')
    if (t.status === 'Revisi edit') return b('Revisi belum dikerjakan', 'gagal')
    const s = tahapKe(t, 'render')
    if (!t.video) return s?.state === 'done' ? b(s.info, 'beres') : b('Belum digambar', 'diam')
    return s?.state === 'done' ? b(`Video ${s.info}`.trim(), 'beres') : b('Belum dirender', 'diam')
  }
  if (id === 'QA') {
    const s = tahapKe(t, 'qa')
    if (s?.state === 'fail') return b(rapikanPesan(t.masalah[0]) || 'Ditolak', 'gagal')
    return s?.state === 'done' ? b(`Lolos, skor ${t.skor}`, 'beres') : null
  }
  if (id === 'SetujuRencana') return t.status === 'Direncanakan' ? b('Menunggu keputusan Anda', 'anda') : null
  if (id === 'SetujuTayang') return t.status === 'Siap disetujui' ? b('Menunggu keputusan Anda', 'anda') : null
  if (id === 'Unggah') return t.status === 'Terjadwal' ? b(`Tayang ${tanggalPendek(t.tanggal)} ${t.jam.replace(':', '.')}`, 'beres') : null
  if (id === 'Instagram') return SUDAH_TAYANG.includes(t.status) ? b(t.status, 'beres') : null
  if (id === 'YouTube' || id === 'TikTok' || id === 'Facebook') {
    const u = t.unggahan?.find((x) => x.platform === id && x.terunggah)
    return u ? b(u.privat ? 'Terunggah, masih privat' : 'Tayang', 'beres') : null
  }
  if (id === 'Analis') {
    const m = t.insights?.metrik
    if (m) return b(`Jangkauan ${m.reach ?? '-'}, tayangan ${m.views ?? '-'}`, 'beres')
    const u = t.unggahan?.find((x) => x.dibaca)
    return u ? b(`${u.platform}: tayangan ${u.tayangan ?? '-'}`, 'beres') : null
  }
  return null
}

/** Insights satu konten untuk jendela rincian: angka berlabel Indonesia (yang tidak ada dilewati) dan keterangan waktunya. */
export function insightsRingkas(i: InsightsKonten): { angka: [string, number][]; keterangan: string } {
  const sumber: [string, number | null | undefined][] = [
    ['Jangkauan', i.metrik.reach], ['Tayangan', i.metrik.views], ['Suka', i.metrik.likes ?? i.like_count], ['Komentar', i.metrik.comments ?? i.comments_count],
    ['Disimpan', i.metrik.saved], ['Dibagikan', i.metrik.shares],
  ]
  const angka = sumber.filter((x): x is [string, number] => x[1] !== null && x[1] !== undefined)
  const umur = i.umur_jam === null || i.umur_jam === undefined ? '' : `, ${Math.round(i.umur_jam)} jam sesudah tayang`
  return { angka, keterangan: `Dibaca ${tanggalPendek(i.diambil.slice(0, 10))} ${i.diambil.slice(11, 16).replace(':', '.')}${umur}. Meta bisa menunda data sampai 48 jam.` }
}

const TERSAMBUNG: Record<string, [string, string, string]> = {
  YouTube: ['Video yang Anda setujui terbit saat jam tayangnya selama Panggung menyala; yang terlewat paling lama sehari langsung menyusul. Carousel dan poster tidak ikut.', 'python main.py dalang insights', 'Belum ada video yang terunggah.'],
  TikTok: ['Tersambung lewat Buffer. Konten yang Anda setujui terbit saat jam tayangnya selama Panggung menyala; yang terlewat paling lama sehari langsung menyusul, asal akunnya terdaftar di akun_unggah.', 'python main.py dalang buffer-cek', 'Belum ada konten yang terbit di TikTok.'],
  Facebook: ['Tersambung langsung lewat Meta. Konten yang Anda setujui terbit saat jam tayangnya selama Panggung menyala; yang terlewat paling lama sehari langsung menyusul, asal Halamannya terdaftar di akun_unggah.', 'python main.py dalang facebook-cek', 'Belum ada konten yang terbit di Facebook.'],
}

export function rincianSimpul(id: string, tugas: Tugas[], kejadian: Kejadian[], tersambung: string[] = []): Rincian {
  const n = simpul(id), [tentang, perintah, kosong] = (tersambung.includes(id) && TERSAMBUNG[id]) || TENTANG[id]
  const aktivitas = kejadian
    .filter((e) => simpulKejadian(e).includes(id))
    .sort((a, b) => b.ts.localeCompare(a.ts))
    .slice(0, 5)
    .map((e) => ({ waktu: jam(e.ts), id: e.id_tugas || '', teks: kalimat(e.aksi, e.gambar) }))
  return { nama: n.nama, peran: n.peran, tentang, perintah, kosong, aktivitas, butir: tugas.map((t) => butirSimpul(id, t)).filter((x): x is Butir => !!x) }
}
