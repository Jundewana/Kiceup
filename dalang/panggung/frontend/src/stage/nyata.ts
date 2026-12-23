// Status tokoh di mode live. Murni (tanpa DOM). Sumbernya papan tugas dan pekerja (dalang/antrean.py, dalang/revisi.py):
// "bekerja" hanya bila prosesnya hidup, "selesai" hanya bila hasilnya ada, selain itu menunggu, gagal, atau belum.
import { rapikanPesan } from '../pesan.ts'
import { menungguPembuka } from '../konten.ts'
export interface Pekerjaan { status: 'antre' | 'bekerja' | 'gagal'; simpul?: string; tahap?: string; pesan?: string; mulai?: number; jenis?: string; mode?: string; menunggu_kuota?: boolean }
export interface Konten {
  id: string; status: string; video: boolean; reel: unknown
  revisi?: Pekerjaan | null; pekerjaan?: Pekerjaan | null
  naskah_beres?: boolean; perlu_naskah?: boolean; siap_video?: boolean
  /** video dari footage asli: sumber yang siap (klip cukup), suara yang dipakai, dan apakah rencana menandainya footage */
  footage?: { folder: boolean; unggah: boolean; suara: 'manusia' | 'tts'; rekaman: boolean; ditandai: boolean } | null
  siap_gambar?: boolean; gambar?: string[]
  insights?: unknown                           // cuplikan Insights terakhir dari Sadewa; null/kosong = belum dibaca
  unggahan?: { platform: string; terunggah: boolean; dibaca?: boolean }[]
}
export interface Papan { minggu: string; tugas: Konten[]; pekerjaan_rencana?: Pekerjaan | null; pekerjaan_minggu?: Pekerjaan | null }
export interface Kirim { url: string; isi: Record<string, string> }
export interface Aksi { label: string; kirim: Kirim[] }
/** Kegagalan lain di tokoh yang sama: tetap terlihat walau ada pekerja hidup atau kegagalan lain yang lebih dulu ditampilkan. */
export interface Lain { judul: string; teks: string; aksi: Aksi | null }
export interface Kartu { simpul: string; judul: string; teks: string; mulai: number | null; jalan: boolean; aksi: Aksi | null; lainnya?: Lain[] }

/** Alasan gagal jadi poin terpisah ("a; b" atau baris baru), tanpa poin kosong atau kembar, maksimal 4, tiap poin dipotong rapi. */
export function alasanGagal(pesan: string, panjang = 200): string[] {
  const poin = (pesan || '').split(/;\s+|\n+/).map((s) => s.trim().replace(/^[-•]\s*/, '')).filter(Boolean)
  const unik = poin.filter((s, i) => poin.findIndex((x) => x.toLowerCase() === s.toLowerCase()) === i)
  return unik.slice(0, 4).map((s) => (s.length > panjang ? `${s.slice(0, panjang - 1).trimEnd()}…` : s))
}

const SEBELUM_SETUJU = ['Direncanakan', 'Revisi rencana']
const LOLOS_AKHIR = ['Siap disetujui', 'Terjadwal', 'Tayang', 'Dievaluasi']
const SUDAH_TAYANG = ['Tayang', 'Dievaluasi']

/** Agen menolak permintaannya: mengulang yang sama pasti ditolak lagi, jadi permintaannya yang harus diubah. */
export const ditolakAgen = (p?: Pekerjaan | null) => p?.status === 'gagal' && p.mode === 'revisi' && !!p.pesan?.startsWith('TIDAK BISA')

const kerja = (jenis: string, id: string, tambahan: Record<string, string> = {}): Kirim => ({ url: '/api/kerja', isi: { jenis, id, ...tambahan } })

/** Video baru bisa dibuat sekarang: animasi, atau dari footage asli (folder atau unggahan yang klipnya cukup). */
const bisaVideo = (t: Konten) => !!t.siap_video || aksiFootage(t).length > 0

/** Tombol video dari footage asli: sumber klip (folder atau unggahan) dan suaranya (rekaman Anda bila ada audio di footage/masuk/<ID>/). */
export function aksiFootage(t: Konten): { label: string; kirim: Kirim }[] {
  const f = t.footage
  if (!f || !f.ditandai) return []                 // konten animasi: tombol footage tidak ditawarkan (keputusan operator 17 Des 2026)
  const suara = f.rekaman ? ', suara Anda' : ''
  return [
    ...(f.folder ? [{ label: `Footage dari folder${f.rekaman ? ', suara Anda' : ''}`, kirim: kerja('video', t.id, { sumber: 'folder' }) }] : []),
    ...(f.unggah ? [{ label: `Footage unggahan${suara}`, kirim: kerja('video', t.id, { sumber: 'unggah' }) }] : []),
  ]
}
const revisiUlang = (id: string): Kirim => ({ url: '/api/revisi', isi: { id } })
const jalan = (p?: Pekerjaan | null) => p?.status === 'bekerja' || p?.status === 'antre'

/** Pekerjaan per konten yang tercatat (jalur naskah dan jalur video). */
function daftarKerja(tugas: Konten[]) {
  return tugas.flatMap((t) => [t.pekerjaan, t.revisi].filter((p): p is Pekerjaan => !!p).map((p) => ({ ...p, simpul: p.simpul || 'Racik', t })))
}

/** Cara mengulang pekerjaan yang gagal. */
function ulang(p: Pekerjaan, t: Konten): Kirim {
  if (p.jenis === 'naskah') return kerja('naskah', t.id)
  if (p.mode === 'gambar') return kerja('gambar', t.id)
  // Video yang gagal karena QA menolaknya berstatus Revisi edit: membuat ulang ditolak, dan naskah yang sama ditolak lagi. Jalur revisi
  // memakai alasan penolakan QA sebagai catatan.
  if (p.mode === 'buat' && t.status === 'Revisi edit') return revisiUlang(t.id)
  return p.mode === 'buat' ? kerja('video', t.id) : revisiUlang(t.id)
}

/** Tombol per konten untuk satu tokoh (panel rincian dan jendela pratinjau). */
export function aksiTersedia(papan: Papan, simpul: string): (Aksi & { id: string })[] {
  const satu = (id: string, label: string, kirim: Kirim) => ({ id, label: `${label} ${id}`.trim(), kirim: [kirim] })
  if (simpul === 'Perencana') {
    const perlu = papan.tugas.some((t) => t.status === 'Revisi rencana') && !jalan(papan.pekerjaan_rencana)
    return perlu ? [{ id: '', label: papan.pekerjaan_rencana ? 'Coba lagi tulis ulang rencana' : 'Tulis ulang rencana',
      kirim: [{ url: '/api/kerja', isi: { jenis: 'rencana', minggu: papan.minggu } }] }] : []
  }
  return papan.tugas.flatMap((t) => {
    if (simpul === 'Kreatif') {
      return t.perlu_naskah && !jalan(t.pekerjaan) ? [satu(t.id, t.pekerjaan ? 'Coba lagi' : 'Tulis naskah', kerja('naskah', t.id))] : []
    }
    if (simpul !== 'Racik' || jalan(t.revisi)) return []
    const footage = aksiFootage(t).map((a) => ({ id: t.id, label: `${a.label} ${t.id}`, kirim: [a.kirim] }))
    if (t.siap_video || footage.length) {
      return [...(t.siap_video ? [satu(t.id, t.revisi ? 'Coba lagi' : 'Buat video', kerja('video', t.id))] : []), ...footage]
    }
    if (t.siap_gambar) {
      return [satu(t.id, t.revisi ? 'Coba lagi' : t.gambar?.length ? 'Buat ulang gambar' : 'Buat gambar', kerja('gambar', t.id))]
    }
    const perluRevisi = t.revisi?.status === 'gagal' ? !['buat', 'gambar'].includes(t.revisi.mode || '') && !ditolakAgen(t.revisi)
      : t.status === 'Revisi edit' && !t.revisi
    return perluRevisi ? [satu(t.id, t.revisi ? 'Coba lagi' : 'Kerjakan revisi', revisiUlang(t.id))] : []
  })
}

export function sedangBekerja(papan: Papan): number {
  const n = papan.tugas.filter((t) => t.pekerjaan?.status === 'bekerja' || t.revisi?.status === 'bekerja').length
  return n + (papan.pekerjaan_rencana?.status === 'bekerja' ? 1 : 0)
}

export function keadaanNyata(papan: Papan, dasar: Record<string, string>) {
  const tokoh: Record<string, string> = { ...dasar }
  const ket: Record<string, string> = {}
  const kartu: Kartu[] = []
  let aktif: { simpul: string; dari: null; tugas: string } | null = null
  const tugas = papan.tugas
  if (!tugas.length) {
    // minggu yang sedang disusun belum punya konten: hanya Dalang dan Anoman/Kresna yang punya keadaan
    const m = papan.pekerjaan_minggu
    if (!m) return { tokoh, ket, kartu, aktif }
    const simpul = m.simpul === 'Perencana' ? 'Perencana' : 'Riset'
    for (const k of Object.keys(tokoh)) tokoh[k] = 'belum'
    tokoh.Dalang = 'selesai'
    tokoh.Riset = simpul === 'Perencana' ? 'selesai' : 'belum'
    tokoh[simpul] = m.status === 'bekerja' ? 'bekerja' : m.status === 'gagal' ? 'gagal' : 'menunggu'
    const teks = m.status === 'gagal' ? m.pesan || 'Lihat log' : m.menunggu_kuota && m.pesan ? m.pesan
      : m.status === 'antre' ? 'Menunggu giliran' : m.tahap || 'Dikerjakan'
    kartu.push({ simpul, judul: `Jadwal ${papan.minggu}`, teks, mulai: m.mulai ?? null, jalan: m.status === 'bekerja', aksi: null })
    return { tokoh, ket, kartu, aktif: m.status === 'bekerja' ? { simpul, dari: null, tugas: '' } : null }
  }

  const ada = (...s: string[]) => tugas.some((t) => s.includes(t.status))
  const disetujui = tugas.filter((t) => !SEBELUM_SETUJU.includes(t.status))
  const semua = daftarKerja(tugas)

  const gagalDi: Record<string, number> = {}
  /** Pekerja yang hidup mendahului kegagalan, kegagalan mendahului antrean dan pekerjaan yang belum diminta.
   *  Kegagalan yang tidak jadi kartu utama tetap ikut di kartu itu (`lainnya`) dan dihitung di keterangan tokoh. */
  const nilai = (simpul: string, tertunda: number, selesai: boolean) => {
    const hidup = semua.find((p) => p.status === 'bekerja' && p.simpul === simpul)
    const semuaGagal = semua.filter((p) => p.status === 'gagal' && p.simpul === simpul)
    const gagal = semuaGagal[0]
    const antre = semua.find((p) => p.status === 'antre' && p.simpul === simpul)
    gagalDi[simpul] = semuaGagal.length
    const lainDari = (daftar: typeof semuaGagal): Lain[] => daftar.map((g) => ({
      judul: `${g.t.id} gagal`, teks: rapikanPesan(g.pesan) || 'Lihat log',
      aksi: ditolakAgen(g) ? null : { label: 'Coba lagi', kirim: [ulang(g, g.t)] } }))
    if (hidup) {
      tokoh[simpul] = 'bekerja'
      aktif = aktif || { simpul, dari: null, tugas: hidup.t.id }
      kartu.push({ simpul, judul: hidup.t.id, teks: hidup.tahap || 'Dikerjakan', mulai: hidup.mulai ?? null, jalan: true, aksi: null,
        ...(semuaGagal.length ? { lainnya: lainDari(semuaGagal) } : {}) })
    } else if (gagal) {
      tokoh[simpul] = 'gagal'
      const tolak = ditolakAgen(gagal)
      kartu.push({ simpul, judul: `${gagal.t.id} gagal`, mulai: null, jalan: false,
        teks: tolak ? `${rapikanPesan(gagal.pesan).slice(0, 70)}… Ubah permintaannya lewat Jadwal tayang.` : rapikanPesan(gagal.pesan) || 'Lihat log',
        aksi: tolak ? null : { label: 'Coba lagi', kirim: [ulang(gagal, gagal.t)] },
        ...(semuaGagal.length > 1 ? { lainnya: lainDari(semuaGagal.slice(1)) } : {}) })
    } else if (antre) {
      tokoh[simpul] = 'menunggu'
      kartu.push({ simpul, judul: antre.t.id, teks: antre.menunggu_kuota && antre.pesan ? antre.pesan : 'Menunggu giliran', mulai: null, jalan: false, aksi: null })
    } else tokoh[simpul] = tertunda ? 'menunggu' : selesai ? 'selesai' : 'belum'
  }

  tokoh.Dalang = 'selesai'
  tokoh.Riset = dasar.Riset === 'bekerja' ? 'bekerja' : 'selesai'

  const revisiRencana = tugas.filter((t) => t.status === 'Revisi rencana')
  const r = papan.pekerjaan_rencana
  if (r?.status === 'bekerja') {
    tokoh.Perencana = 'bekerja'
    aktif = { simpul: 'Perencana', dari: null, tugas: revisiRencana[0]?.id || '' }
    kartu.push({ simpul: 'Perencana', judul: `Rencana ${papan.minggu}`, teks: r.tahap || 'Dikerjakan', mulai: r.mulai ?? null, jalan: true, aksi: null })
  } else if (revisiRencana.length) {
    tokoh.Perencana = r?.status === 'gagal' ? 'gagal' : 'menunggu'
    const nama = revisiRencana.length === 1 ? revisiRencana[0].id : `${revisiRencana.length} konten`
    const aksi = aksiTersedia(papan, 'Perencana')[0]
    kartu.push({ simpul: 'Perencana', judul: r?.status === 'gagal' ? 'Revisi rencana gagal' : `${nama} perlu ditulis ulang`,
      teks: r?.pesan || (r ? 'Menunggu giliran' : 'Belum dikerjakan'), mulai: null, jalan: false,
      aksi: aksi ? { label: r ? 'Coba lagi' : 'Tulis ulang', kirim: aksi.kirim } : null })
  } else tokoh.Perencana = dasar.Perencana === 'bekerja' ? 'bekerja' : 'selesai'

  const naskah = aksiTersedia(papan, 'Kreatif')
  const belumDitulis = disetujui.filter((t) => t.perlu_naskah && t.pekerjaan?.status !== 'bekerja')   // yang sedang diproses tidak dihitung
  const antreNaskah = belumDitulis.filter((t) => t.pekerjaan?.status === 'antre').length
  nilai('Kreatif', belumDitulis.length, disetujui.length > 0 && disetujui.every((t) => !t.perlu_naskah))
  if (tokoh.Kreatif === 'menunggu') {
    ket.Kreatif = antreNaskah ? `${antreNaskah} menunggu giliran` : `${belumDitulis.length} belum ditulis`
    if (naskah.length && !kartu.some((k) => k.simpul === 'Kreatif')) {
      kartu.push({ simpul: 'Kreatif', judul: `${naskah.length} konten belum ada naskah`, teks: 'Belum dikerjakan', mulai: null, jalan: false,
        aksi: { label: 'Tulis naskah', kirim: naskah.flatMap((a) => a.kirim) } })
    }
  }

  const pilihPembuka = tugas.filter(menungguPembuka)          // naskah jadi, video ditahan sampai admin memilih
  if (pilihPembuka.length && tokoh.Kreatif !== 'bekerja') {
    tokoh.Kreatif = 'menunggu'
    ket.Kreatif = 'Menunggu Anda memilih pembuka'
    kartu.push({ simpul: 'Kreatif', judul: `${pilihPembuka[0].id}: pilih pembuka`, teks: 'Pilih di halaman Permintaan baru atau di bot',
      mulai: null, jalan: false, aksi: null })
  }

  const hasilNakula = disetujui.filter((t) => t.video || t.gambar !== undefined)
  // gambar yang sudah jadi masih bisa dibuat ulang, tetapi tidak dihitung menunggu
  const siap = tugas.filter((t) => bisaVideo(t) || (t.siap_gambar && !t.gambar?.length))
  const revisiEdit = tugas.filter((t) => t.status === 'Revisi edit' && !t.revisi && !bisaVideo(t))
  nilai('Racik', siap.length + revisiEdit.length,
    hasilNakula.length > 0 && hasilNakula.every((t) => (t.video ? t.reel : t.gambar?.length) && !t.perlu_naskah))
  if (tokoh.Racik === 'menunggu') {
    ket.Racik = revisiEdit.length ? `${revisiEdit.length} menunggu revisi` : siap.length ? `${siap.length} siap dibuat` : 'Menunggu giliran'
    const aksi = aksiTersedia(papan, 'Racik').find((a) => [...siap, ...revisiEdit].some((t) => t.id === a.id))
      || aksiTersedia(papan, 'Racik').find((a) => !a.label.startsWith('Buat ulang'))
    if (aksi && !kartu.some((k) => k.simpul === 'Racik')) {
      kartu.push({ simpul: 'Racik', judul: ket.Racik, teks: 'Belum dikerjakan', mulai: null, jalan: false, aksi: { label: aksi.label, kirim: aksi.kirim } })
    }
  }

  nilai('QA', tugas.filter((t) => t.status === 'Dirender').length, disetujui.length > 0 && disetujui.every((t) => LOLOS_AKHIR.includes(t.status)))
  const bernaskah = disetujui.filter((t) => t.naskah_beres)
  if (tokoh.QA === 'belum' && bernaskah.length) ket.QA = bernaskah.every((t) => !t.video) ? 'Menunggu gambar' : 'Menunggu video'

  // Gerbang bercentang hanya bila SEMUA konten sudah melewatinya; sebagian = disebut jumlahnya.
  const lolosTayang = tugas.filter((t) => ['Terjadwal', ...SUDAH_TAYANG].includes(t.status)).length
  for (const [gerbang, antre, lolos] of [
    ['SetujuRencana', ada('Direncanakan'), disetujui.length],
    ['SetujuTayang', ada('Siap disetujui'), lolosTayang],
  ] as const) {
    tokoh[gerbang] = antre ? 'bekerja' : lolos === tugas.length ? 'selesai' : 'belum'
    if (antre) ket[gerbang] = 'Menunggu Anda'
    else if (lolos && lolos < tugas.length) ket[gerbang] = `${lolos} dari ${tugas.length} disetujui`
  }
  tokoh.Unggah = tokoh.Instagram = ada(...SUDAH_TAYANG) ? 'selesai' : 'belum'
  const tayang = tugas.filter((t) => SUDAH_TAYANG.includes(t.status)).length
  ket.Instagram = tayang ? `${tayang} dari ${tugas.length} tayang` : 'Belum ada yang tayang'
  // Sadewa membaca konten tayang di Instagram dan video yang terunggah di kanal lain (walau masih privat)
  const diKanal = (t: (typeof tugas)[number]) => (t.unggahan || []).filter((u) => u.platform !== 'Instagram' && u.terunggah)
  const tayangan = tugas.filter((t) => SUDAH_TAYANG.includes(t.status) || diKanal(t).length)
  const terbaca = tayangan.filter((t) => t.insights || diKanal(t).some((u) => u.dibaca)).length
  const kata = tayangan.some((t) => diKanal(t).length) ? 'terunggah' : 'tayang'
  tokoh.Analis = terbaca ? 'selesai' : tayangan.length ? 'menunggu' : 'belum'
  if (terbaca) ket.Analis = `${terbaca} dari ${tayangan.length} ${kata} sudah dibaca`
  else if (tayangan.length) ket.Analis = `${tayangan.length} ${kata} belum dibaca`
  // Kegagalan tidak boleh hilang dari tokoh: sebut jumlahnya walau yang tampil di tokoh itu pekerja hidup atau antrean.
  for (const [simpul, n] of Object.entries(gagalDi)) {
    if (n && (n > 1 || tokoh[simpul] !== 'gagal')) ket[simpul] = [ket[simpul], `${n} gagal`].filter(Boolean).join(' · ')
  }
  return { tokoh, ket, kartu, aktif: aktif as { simpul: string; dari: null; tugas: string } | null }
}

/** Teks di bawah Instagram: masalah sambungan didahulukan; akun yang tersambung disebut walau belum ada yang tayang. */
export function keteranganInstagram(ig: { tersambung: boolean; siap: boolean; akun: string }, ket?: string): string {
  if (!ig.tersambung) return 'Belum tersambung'
  if (!ig.siap) return 'Belum siap mengunggah'
  return ket && ket !== 'Belum ada yang tayang' ? ket : 'Tersambung, belum ada yang tayang'
}
