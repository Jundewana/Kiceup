import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { KELOMPOK, jumlahKelompok, kelompok, kelompokKonten,perMinggu, rentangMinggu, saring, thumbUrl, urutPermintaan } from './konten.ts'

test('alamat cuplikan berganti saat videonya berganti (ID dipakai ulang sesudah arsip)', () => {
  const lama = { id: 'T52-01', reel: { url: '/media/T52-01/reel.mp4?v=111' } }
  const baru = { id: 'T52-01', reel: { url: '/media/T52-01/reel.mp4?v=222' } }
  assert.equal(thumbUrl(baru), '/media/T52-01/thumb.jpg?v=222')
  assert.notEqual(thumbUrl(lama), thumbUrl(baru))
  assert.equal(thumbUrl({ id: 'T52-02', sampul: 333 }), '/media/T52-02/thumb.jpg?v=333')
})

const k = (id, status, lain = {}) => ({ id, status, minggu: `2026-W${id.slice(1, 3)}`, format: 'reels_broll', pilar: 'skit',
  tanggal: '2026-12-01', jam: '19:00', ...lain })
const SEMUA = { kelompok: 'semua', format: '', pilar: '' }

const daftar = [
  k('T49-01', 'Terjadwal'), k('T49-03', 'Siap disetujui', { format: 'carousel' }),
  k('T49-04', 'Dirender', { format: 'poster', pilar: 'lore' }), k('T50-04', 'Dibatalkan', { pilar: 'lore' }),
  k('T50-01', 'Direncanakan', { tanggal: '2026-12-07' }), k('T50-02', 'Tayang', { tanggal: '2026-12-08', pilar: 'fakta' }),
]

test('tiap status papan punya kelompok: tidak ada konten yang hilang dari saringan', () => {
  const skema = readFileSync(new URL('../../../schemas.py', import.meta.url), 'utf-8')
  const blok = skema.slice(skema.indexOf('class Status('), skema.indexOf('class Pic('))
  const status = [...blok.matchAll(/= "([^"]+)"/g)].map((m) => m[1])
  assert.ok(status.length >= 14)
  for (const s of status) assert.ok(KELOMPOK.some((g) => g.kunci === kelompok(s) && g.status.includes(s)), s)
})

test('kelompok mengikuti giliran: menunggu Anda, belum selesai, terjadwal, tayang, dibatalkan', () => {
  assert.deepEqual(['Siap disetujui', 'Direncanakan', 'Revisi edit', 'Dirender', 'Terjadwal', 'Dievaluasi', 'Dibatalkan'].map(kelompok),
    ['anda', 'anda', 'proses', 'proses', 'jadwal', 'tayang', 'batal'])
})

test('saringan: "semua" tidak memuat yang dibatalkan; status, format, dan pilar digabung', () => {
  assert.equal(saring(daftar, SEMUA).length, 5)
  assert.deepEqual(saring(daftar, { ...SEMUA, kelompok: 'batal' }).map((t) => t.id), ['T50-04'])
  assert.deepEqual(saring(daftar, { ...SEMUA, format: 'poster' }).map((t) => t.id), ['T49-04'])
  assert.deepEqual(saring(daftar, { ...SEMUA, pilar: 'lore' }).map((t) => t.id), ['T49-04'])
  assert.deepEqual(saring(daftar, { kelompok: 'anda', format: 'carousel', pilar: 'skit' }).map((t) => t.id), ['T49-03'])
  assert.deepEqual(saring(daftar, { kelompok: 'tayang', format: 'poster', pilar: '' }), [])
})

test('angka tiap kelompok mengikuti saringan format dan pilar, bukan kelompok yang sedang dipilih', () => {
  assert.deepEqual(jumlahKelompok(daftar, { ...SEMUA, kelompok: 'anda' }), { semua: 5, anda: 2, proses: 1, jadwal: 1, tayang: 1, batal: 1 })
  assert.deepEqual(jumlahKelompok(daftar, { ...SEMUA, pilar: 'lore' }), { semua: 1, anda: 0, proses: 1, jadwal: 0, tayang: 0, batal: 1 })
})

test('per minggu: minggu terbaru di atas, isi urut tanggal dan jam', () => {
  const campur = [k('T49-02', 'Terjadwal', { tanggal: '2026-12-02' }), k('T49-01', 'Terjadwal', { tanggal: '2026-12-01', jam: '19:00' }),
    k('T49-05', 'Terjadwal', { tanggal: '2026-12-01', jam: '12:00' }), k('T50-01', 'Terjadwal', { tanggal: '2026-12-07' })]
  assert.deepEqual(perMinggu(campur).map((m) => [m.minggu, m.tugas.map((t) => t.id)]),
    [['2026-W50', ['T50-01']], ['2026-W49', ['T49-05', 'T49-01', 'T49-02']]])
})

test('rentang tanggal minggu ISO, termasuk yang melewati pergantian tahun', () => {
  assert.equal(rentangMinggu('2026-W49'), '30 Nov sampai 6 Des 2026')
  assert.equal(rentangMinggu('2026-W53'), '28 Des 2026 sampai 3 Jan 2027')
  assert.equal(rentangMinggu('2027-W01'), '4 sampai 10 Jan 2027')                    // bulan sama: ditulis sekali
  assert.equal(rentangMinggu(''), '')
})


test('batas tanggal isian mengikuti minggu konten (Senin sampai Minggu ISO)', async () => {
  const { hariMinggu } = await import('./konten.ts')
  assert.deepEqual(hariMinggu('2026-W52'), ['2026-12-21', '2026-12-27'])
  assert.deepEqual(hariMinggu('2026-W53'), ['2026-12-28', '2027-01-03'])
  assert.equal(hariMinggu('ngawur'), null)
})

test('permintaan: yang menunggu pembuka di atas, lalu yang terbaru walau dibuat di hari yang sama', () => {
  const p = (id, lain = {}, status = 'Terjadwal') => ({ id, status, permintaan: { dibuat: '2026-12-22', ...lain } })
  const hasil = urutPermintaan([p('T52-12'), p('T52-13'), p('T52-17'), p('T52-09', { hook_opsi: ['a'] }, 'Disetujui'), { id: 'T01-01', status: 'Tayang' }])
  assert.deepEqual(hasil.map((t) => t.id), ['T52-09', 'T52-17', 'T52-13', 'T52-12'])
})

test('menunggu pembuka dihitung giliran Anda', () => {
  const t = { status: 'Disetujui', permintaan: { hook_opsi: ['a', 'b'] } }
  assert.equal(kelompokKonten(t), 'anda')
  assert.equal(kelompokKonten({ status: 'Disetujui', permintaan: { hook_opsi: ['a'], hook_dipilih: 'a' } }), 'proses')
})
