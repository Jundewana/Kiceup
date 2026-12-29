import assert from 'node:assert/strict'
import { test } from 'node:test'
import { daftarMinggu, milikMinggu, mingguIso, pilihMinggu, tetangga } from './minggu.ts'

const k = (id, status, minggu) => ({ id, status, minggu })
const tugas = [
  k('T49-01', 'Tayang', '2026-W49'), k('T49-02', 'Siap disetujui', '2026-W49'), k('T49-03', 'Dibatalkan', '2026-W49'),
  k('T50-01', 'Direncanakan', '2026-W50'), k('T50-02', 'Terjadwal', '2026-W50'),
]
const daftar = daftarMinggu(tugas)

test('daftar minggu: terbaru di atas, yang dibatalkan tidak dihitung, jumlah yang menunggu Anda per minggu', () => {
  assert.deepEqual(daftar.map((m) => [m.minggu, m.jumlah, m.menunggu, m.terbaru]), [['2026-W50', 2, 1, true], ['2026-W49', 2, 1, false]])
  assert.equal(daftar[1].rentang, '30 Nov sampai 6 Des 2026')
  assert.deepEqual(daftarMinggu([]), [])
})

test('yang menunggu pilihan pembuka ikut dihitung menunggu Anda', () => {
  const t = { ...k('T50-03', 'Disetujui', '2026-W50'), permintaan: { hook_opsi: ['a', 'b'] } }
  assert.equal(daftarMinggu([t])[0].menunggu, 1)
})

test('pilihan minggu yang tidak dikenal jatuh ke minggu terbaru', () => {
  assert.equal(pilihMinggu(daftar, '2026-W49'), '2026-W49')
  for (const salah of ['ngawur', '', null, undefined, '2026-W01']) assert.equal(pilihMinggu(daftar, salah), '2026-W50')
  assert.equal(pilihMinggu([], '2026-W49'), '')
})

test('minggu sebelumnya dan berikutnya berhenti di ujung daftar', () => {
  assert.equal(tetangga(daftar, '2026-W50', -1), '2026-W49')
  assert.equal(tetangga(daftar, '2026-W49', -1), null)
  assert.equal(tetangga(daftar, '2026-W49', 1), '2026-W50')
  assert.equal(tetangga(daftar, '2026-W50', 1), null)
  assert.equal(tetangga(daftar, 'ngawur', -1), null)
})

test('kejadian milik minggu: dari kolom minggu, bila kosong dari awalan ID, bila tak ada keduanya hanya di minggu terbaru', () => {
  assert.ok(milikMinggu({ minggu: '2026-W49', id_tugas: 'T49-01' }, '2026-W49'))
  assert.ok(!milikMinggu({ minggu: '2026-W50', id_tugas: 'T50-01' }, '2026-W49'))
  assert.ok(milikMinggu({ minggu: '', id_tugas: 'T49-03' }, '2026-W49'))                 // log pembuat gambar tanpa minggu
  assert.ok(!milikMinggu({ minggu: '', id_tugas: 'T49-03' }, '2026-W50'))
  assert.ok(milikMinggu({ aksi: 'x' }, '2026-W50', true) && !milikMinggu({ aksi: 'x' }, '2026-W49', false))
  assert.ok(milikMinggu({ minggu: '2026-W50' }, ''))                                      // minggu belum diketahui: terima semua
})

test('minggu ISO dari tanggal, juga di pergantian tahun', () => {
  assert.equal(mingguIso(0, new Date(2026, 11, 29)), '2026-W53')
  assert.equal(mingguIso(7, new Date(2026, 11, 29)), '2027-W01')
  assert.equal(mingguIso(0, new Date(2027, 0, 3)), '2026-W53')                             // Minggu, 3 Januari masih minggu lama
  assert.equal(mingguIso(0, new Date(2026, 0, 5)), '2026-W02')
})
