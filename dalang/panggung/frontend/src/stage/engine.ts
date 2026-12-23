// Mesin panggung: event log → keadaan tokoh/garis → daftar efek (animasi). Murni (tanpa DOM); komponen hanya membaca hasilnya.
import { ISI, NODES, alurKejadian, revisiKejadian, simpul, simpulKejadian } from './topologi.ts'
import type { Kejadian, Titik } from './topologi.ts'

export type StatusTokoh = 'belum' | 'bekerja' | 'selesai'
export interface Ketukan { ts: string; dari: string; ke: string; isi: Kejadian[]; ids: string[] }
export interface Keadaan {
  tokoh: Record<string, StatusTokoh>
  jejak: Record<string, string[]>          // id garis → konten yang pernah lewat
  slot: Record<string, 'terjadwal' | 'tayang'>
  menunggu: string[]                       // konten menunggu di Setuju tayang
  rencana: string[]                        // konten menunggu di Setuju rencana
  fokus: { simpul: string; dari: string | null; tugas: string } | null
  ts: string | null
}
export type Efek =
  | { jenis: 'partikel'; garis: string; tugas: string }
  | { jenis: 'revisi'; garis: string }
  | { jenis: 'nyala'; simpul: string }
  | { jenis: 'kartu'; simpul: string; judul: string; teks: string; progres: boolean }
  | { jenis: 'momen'; simpul: string; slot?: string; label: string; teks: string }
  | { jenis: 'terbang'; garis: string; tugas: string }
  | { jenis: 'persetujuan'; tugas: string }

export const awal = (): Keadaan => ({
  tokoh: Object.fromEntries(NODES.map((n) => [n.id, 'belum' as StatusTokoh])),
  jejak: {}, slot: {}, menunggu: [], rencana: [], fokus: null, ts: null,
})

export const jam = (ts: string): string => ts.slice(11, 16).replace(':', '.')

const ALASAN: [RegExp, string][] = [
  [/durasi/i, 'durasi video tidak sesuai rencana'], [/klaim/i, 'ada klaim tanpa dasar'], [/baris_pertama/i, 'baris pertama caption terlalu panjang'],
  [/hook_3_detik/i, 'pembuka lebih dari 3 detik'], [/fakta/i, 'ada fakta di luar data brand'],
]
const alasan = (teks: string): string => ALASAN.find(([r]) => r.test(teks))?.[1] ?? 'perlu diperbaiki'
const KALIMAT: [RegExp, string | ((m: RegExpMatchArray) => string)][] = [
  [/revisi: gagal/, 'Revisi otomatis gagal'],
  [/video: gagal/, 'Pembuatan video gagal'],
  [/gambar: gagal/, 'Pembuatan gambar gagal'],
  [/pekerjaan gagal/, 'Pekerjaan gagal'],
  [/ (?:revisi|video|gambar): (.*)/, (m) => m[1]],
  [/memotret desain/, 'Memotret desain'],
  [/insights YouTube dibaca/, 'Angka YouTube dibaca'],
  [/insights dibaca/, 'Insights dibaca'],
  [/^rencana \S+: (.*)/, (m) => m[1]],
  [/masuk papan/, 'Rencana masuk papan tugas'],
  [/dikirim ke Telegram/, 'Rencana dikirim untuk disetujui'],
  [/dalang kreatif .* dimulai/, 'Menulis naskah & caption'],
  [/dalang qa .* dimulai/, 'Memeriksa fakta dan aturan brand'],
  [/naskah & caption siap/, 'Naskah & caption selesai ditulis'],
  [/membuat suara/, 'Merekam suara narasi'],
  [/suara narasi gagal/, 'Suara narasi gagal dibuat'],
  [/suara narasi siap/, 'Suara narasi siap'],
  [/merender/, 'Merender video'],
  [/render selesai/, 'Video selesai dirender'],
  [/lolos QA render \(skor (\d)\)/, (m) => `Video lolos pemeriksaan, skor ${m[1]}`],
  [/lolos QA naskah \(skor (\d)\)/, (m) => `Naskah lolos pemeriksaan, skor ${m[1]}`],
  [/ditolak QA (naskah|render): (.*)/, (m) => `${m[1] === 'render' ? 'Video' : 'Naskah'} dikembalikan: ${alasan(m[2])}`],
  [/→ Direncanakan/, 'Rencana menunggu persetujuan'],
  [/→ Disetujui/, 'Rencana disetujui, siap ditulis'],
  [/→ Revisi rencana/, 'Rencana diminta diubah'],
  [/→ Siap diedit/, 'Bahan siap diedit'],
  [/→ Dianalisis/, 'Menyiapkan suara dan data video'],
  [/→ Dirender/, 'Video jadi, dikirim untuk diperiksa'],
  [/→ Siap disetujui/, 'Menunggu keputusan Anda'],
  [/→ Revisi edit/, 'Dikembalikan untuk diperbaiki'],
  [/→ Terjadwal/, 'Dijadwalkan tayang'],
  [/→ Tayang/, 'Sudah tayang'],
  [/→ Dievaluasi/, 'Hasil tayang sudah dinilai'],
  [/→ Dibatalkan/, 'Konten dibatalkan'],
]
// Papan dan log memakai status yang sama untuk video dan gambar; untuk poster/carousel baris ini didahulukan.
const KALIMAT_GAMBAR: typeof KALIMAT = [
  [/lolos QA render \(skor (\d)\)/, (m) => `Gambar lolos pemeriksaan, skor ${m[1]}`],
  [/ditolak QA render: (.*)/, (m) => `Gambar dikembalikan: ${alasan(m[1])}`],
  [/→ Siap diedit/, 'Bahan siap digambar'],
  [/→ Dianalisis/, 'Menyiapkan bahan gambar'],
  [/→ Dirender/, 'Gambar jadi, dikirim untuk diperiksa'],
]
/** Satu baris log → kalimat manusia. `gambar`: kejadian milik poster atau carousel (ditandai server). */
export function kalimat(aksi: string, gambar = false): string {
  for (const [re, k] of gambar ? [...KALIMAT_GAMBAR, ...KALIMAT] : KALIMAT) {
    const m = aksi.match(re)
    if (m) return typeof k === 'string' ? k : k(m)
  }
  // catatan lama menyebut nama mesin; admin membaca nama tokoh
  return aksi.replace(/^T\d\d-\d\d:?\s*/, '').replace(/kuota Claude/g, 'kuota').replace(/\bClaude\b/g, 'Nakula')
}

// Baris yang paling bermakna dalam satu ketukan (menentukan kalimat di callout).
const BOBOT: RegExp[] = [/→ Tayang/, /ditolak/, /lolos QA render/, /→ Siap disetujui/, /→ Terjadwal/, /Revisi/, /merender/, /→ Dirender/, /lolos/, /naskah & caption siap/]
export const utama = (k: Ketukan): Kejadian => {
  for (const re of BOBOT) {
    const e = k.isi.find((x) => re.test(x.aksi))
    if (e) return e
  }
  return k.isi[0]
}

/** Gabungkan baris log berdekatan (≤ 2 dtk, pengirim & penerima sama) menjadi satu ketukan. Hanya kunci tokoh yang dikenal. */
export function gabung(kejadian: Kejadian[]): Ketukan[] {
  const dikenal = new Set(NODES.map((n) => n.id).concat('Admin'))
  const out: Ketukan[] = []
  // log sebelum 1 Des 2026 menulis naskah selesai sebagai Cepot → Nakula, padahal naskah diperiksa Yudistira dulu
  const betulkan = (e: Kejadian) => (e.dari === 'Kreatif' && e.ke === 'Racik' && /naskah & caption siap/.test(e.aksi) ? { ...e, ke: 'QA' } : e)
  for (const e of kejadian.map(betulkan).filter((x) => dikenal.has(x.dari) && dikenal.has(x.ke)).sort((a, b) => a.ts.localeCompare(b.ts))) {
    const p = out[out.length - 1]
    if (p && p.dari === e.dari && p.ke === e.ke && Date.parse(e.ts) - Date.parse(p.isi[p.isi.length - 1].ts) <= 2000) {
      p.isi.push(e)
      if (e.id_tugas && !p.ids.includes(e.id_tugas)) p.ids.push(e.id_tugas)
    } else out.push({ ts: e.ts, dari: e.dari, ke: e.ke, isi: [e], ids: e.id_tugas ? [e.id_tugas] : [] })
  }
  return out
}

const tambah = (a: string[], b: string[]) => [...a, ...b.filter((x) => !a.includes(x))]
const buang = (a: string[], b: string[]) => a.filter((x) => !b.includes(x))
const cocok = (k: Ketukan, re: RegExp) => k.isi.filter((e) => re.test(e.aksi)).map((e) => e.id_tugas ?? '').filter(Boolean)

/** Satu langkah: keadaan baru + efek yang harus dianimasikan. */
export function langkah(lama: Keadaan, k: Ketukan): { keadaan: Keadaan; efek: Efek[] } {
  const e = utama(k)
  const tugas = e.id_tugas ?? k.ids[0] ?? ''
  let [a, b] = simpulKejadian(e)
  const naskahSaja = e.dari === 'QA' && e.ke === 'Admin' && /QA naskah/.test(e.aksi)   // belum sampai gerbang tayang
  if (naskahSaja) b = a
  const revisi = naskahSaja ? null : revisiKejadian(e)
  const garis = naskahSaja ? null : revisi ?? alurKejadian(e)

  const s: Keadaan = {
    ...lama, ts: k.ts, tokoh: { ...lama.tokoh }, jejak: { ...lama.jejak }, slot: { ...lama.slot },
    menunggu: tambah(buang(lama.menunggu, cocok(k, /→ (Terjadwal|Revisi edit|Tayang|Dibatalkan)/)), cocok(k, /→ Siap disetujui/)),
    rencana: tambah(buang(lama.rencana, cocok(k, /→ (Disetujui|Revisi rencana|Dibatalkan)/)), cocok(k, /masuk papan.*|→ Direncanakan/)),
  }
  for (const id of cocok(k, /→ (Revisi edit|Dibatalkan)/)) delete s.slot[id]
  for (const id of cocok(k, /→ Terjadwal/)) s.slot[id] = 'terjadwal'
  for (const id of cocok(k, /→ Tayang/)) s.slot[id] = 'tayang'

  for (const id of Object.keys(s.tokoh)) if (s.tokoh[id] === 'bekerja') s.tokoh[id] = 'selesai'
  if (a !== b) {
    s.tokoh[a] = 'selesai'
    s.tokoh[b] = 'bekerja'
    if (s.tokoh.Dalang === 'belum') s.tokoh.Dalang = 'selesai'
  } else s.tokoh[a] = naskahSaja ? 'selesai' : 'bekerja'
  // gerbang: menyala selama masih ada yang menunggu, selesai bila sudah diputuskan
  for (const [gerbang, antre] of [['SetujuRencana', s.rencana], ['SetujuTayang', s.menunggu]] as const) {
    if (antre.length) s.tokoh[gerbang] = 'bekerja'
    else if (s.tokoh[gerbang] === 'bekerja' && b !== gerbang) s.tokoh[gerbang] = 'selesai'
  }
  if (garis) for (const id of k.ids.length ? k.ids : ['']) s.jejak[garis.id] = tambah(s.jejak[garis.id] ?? [], [id])
  s.fokus = { simpul: b, dari: a !== b && garis ? a : null, tugas }

  const efek: Efek[] = []
  if (a === 'Dalang' && b !== 'Dalang') efek.push({ jenis: 'nyala', simpul: 'Dalang' })
  if (garis) {
    if (revisi) efek.push({ jenis: 'revisi', garis: garis.id })
    efek.push({ jenis: 'partikel', garis: garis.id, tugas })
  }
  const judul = `${k.ids.length > 1 ? `${k.ids.length} konten` : tugas || simpul(b).nama} · ${jam(e.ts)}`
  efek.push({ jenis: 'kartu', simpul: b, judul, teks: kalimat(e.aksi, e.gambar), progres: /merender|membuat suara|dimulai/.test(e.aksi) })
  const ada = (re: RegExp) => k.isi.some((x) => re.test(x.aksi))
  if (ada(/masuk papan/)) efek.push({ jenis: 'momen', simpul: 'SetujuRencana', label: 'KRESNA', teks: 'Rencana minggu ini siap' })
  if (ada(/lolos QA render/)) efek.push({ jenis: 'momen', simpul: 'QA', label: `${tugas} · YUDISTIRA`, teks: 'Lolos QA' })
  for (const id of cocok(k, /→ Tayang/)) efek.push({ jenis: 'momen', simpul: 'Unggah', slot: id, label: `${id} · ${jam(e.ts)}`, teks: 'Tayang' })
  for (const id of cocok(k, /→ Dirender/)) efek.push({ jenis: 'terbang', garis: 'Racik>QA', tugas: id })
  for (const id of cocok(k, /→ Siap disetujui/)) efek.push({ jenis: 'persetujuan', tugas: id })
  return { keadaan: s, efek }
}

/** Keadaan setelah n ketukan pertama, tanpa animasi (untuk memuat riwayat dan menggeser slider). */
export const pada = (ketukan: Ketukan[], n: number): Keadaan => ketukan.slice(0, n).reduce((k, x) => langkah(k, x).keadaan, awal())

/** Mode live saat diam: tidak ada yang "bekerja" selain gerbang yang masih menunggu keputusan. */
export function istirahat(k: Keadaan): Keadaan {
  const tokoh = { ...k.tokoh }
  for (const id of Object.keys(tokoh)) if (tokoh[id] === 'bekerja') tokoh[id] = 'selesai'
  if (k.rencana.length) tokoh.SetujuRencana = 'bekerja'
  if (k.menunggu.length) tokoh.SetujuTayang = 'bekerja'
  return { ...k, tokoh, fokus: null }
}

// ---------------------------------------------------------------- putar ulang
export const DETIK_16X = 60                       // satu minggu kerja ≈ 60 detik layar pada 16×
export const TOTAL_1X = DETIK_16X * 16
export interface Jadwal { mulai: number[]; total: number }

const bobot = (k: Ketukan) => (k.isi.some((e) => /lolos QA render|masuk papan|→ Tayang/.test(e.aksi)) ? 2.4
  : k.isi.some((e) => /→ Siap disetujui|ditolak|→ Dirender/.test(e.aksi)) ? 1.8 : 1)

/** Waktu layar (detik pada 1×) tiap ketukan; jeda asli antar kejadian dipadatkan, momen penting diberi porsi lebih. */
export function jadwal(ketukan: Ketukan[], total = TOTAL_1X): Jadwal {
  const w = ketukan.map(bobot), jumlah = w.reduce((a, b) => a + b, 0) || 1
  const mulai: number[] = []
  let t = 0
  for (const x of w) { mulai.push(t); t += (x / jumlah) * total }
  return { mulai, total: ketukan.length ? total : 0 }
}
/** Jumlah ketukan yang sudah dimulai pada posisi `pos` (detik pada 1×). */
export const sudahLewat = (j: Jadwal, pos: number): number => {
  let n = 0
  while (n < j.mulai.length && j.mulai[n] <= pos + 1e-9) n++
  return n
}

// ---------------------------------------------------------------- kamera
export interface Pandang { x: number; y: number; w: number; h: number }
export const ZOOM_IKUTI = 1.35         // 1,6× memotong label tokoh dan Instagram di layar lebar (operator, 2 Des 2026)

// ruang di sekeliling isi: atas untuk jam, bawah untuk bilah pemutar
const RUANG = { atas: 112, bawah: 100, samping: 60 }

// Panggung tidak diperbesar lebih dari ini (px layar per satuan dunia, pandangan penuh; "Ikuti" = 1,6× nya), supaya pada
// layar sangat lebar atau browser yang di-zoom keluar tokoh tetap seimbang dengan teks, jam, dan kartu.
export const SKALA_MAKS = 1.15

/** `lebar` = lebar panggung di layar (px); 0 = tanpa batas skala. */
export function seluruh(rasio: number, lebar = 0): Pandang {
  let w = ISI.w + RUANG.samping * 2, h = ISI.h + RUANG.atas + RUANG.bawah
  if (w / h < rasio) w = h * rasio
  else h = w / rasio
  if (lebar / w > SKALA_MAKS) { w = lebar / SKALA_MAKS; h = w / rasio }
  return { x: ISI.x + ISI.w / 2 - w / 2, y: ISI.y + (ISI.h + RUANG.bawah - RUANG.atas) / 2 - h / 2, w, h }
}

/** Pandangan mengikuti fokus (zoom 1,6× dari pandangan penuh), dijaga tetap di sekitar isi panggung.
 * `pusat` (mis. kartu persetujuan atau slot yang tayang) mengalahkan fokus. */
export function ikuti(fokus: Keadaan['fokus'], rasio: number, pusat?: Titik, lebar = 0): Pandang {
  const penuh = seluruh(rasio, lebar)
  if (!fokus && !pusat) return penuh
  const w = penuh.w / ZOOM_IKUTI, h = penuh.h / ZOOM_IKUTI
  let cx: number, cy: number
  if (pusat) [cx, cy] = pusat
  else {
    const t = simpul(fokus!.simpul), d = fokus!.dari ? simpul(fokus!.dari) : t
    cx = t.x * 0.65 + d.x * 0.35
    cy = t.y * 0.65 + d.y * 0.35 + 34              // label di bawah tokoh tidak tertutup bilah pemutar
  }
  const jepit = (v: number, min: number, max: number) => (min > max ? (min + max) / 2 : Math.min(max, Math.max(min, v)))
  const x = jepit(cx - w / 2, penuh.x - 60, penuh.x + penuh.w - w + 60)
  const y = jepit(cy - h / 2, penuh.y - 60, penuh.y + penuh.h - h + 60)
  return { x, y, w, h }
}
