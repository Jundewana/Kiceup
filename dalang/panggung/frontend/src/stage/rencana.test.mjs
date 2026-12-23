// Logika panel rencana (rencana.ts): node --test.
import test from 'node:test'
import assert from 'node:assert/strict'
import { ringkasKeputusan } from './rencana.ts'

const daftar = ['T50-01', 'T50-02', 'T50-03'].map((id) => ({ id }))

test('bawaan semua setuju, dan setiap konten disebut', () => {
  const r = ringkasKeputusan(daftar, {}, {})
  assert.deepEqual(r.keputusan.map((k) => [k.id, k.putusan]), [['T50-01', 'setuju'], ['T50-02', 'setuju'], ['T50-03', 'setuju']])
  assert.equal(r.label, 'Setujui 3 konten')
  assert.equal(r.siap, true)
})

test('revisi menahan tombol sampai catatannya diisi', () => {
  const pilihan = { 'T50-02': 'revisi' }
  assert.equal(ringkasKeputusan(daftar, pilihan, { 'T50-02': '   ' }).siap, false)
  const r = ringkasKeputusan(daftar, pilihan, { 'T50-02': ' ganti topik ' })
  assert.equal(r.siap, true)
  assert.equal(r.label, 'Kirim: 2 setuju, 1 revisi')
  assert.deepEqual(r.keputusan[1], { id: 'T50-02', putusan: 'revisi', catatan: 'ganti topik' })
})

test('catatan hanya ikut untuk revisi', () => {
  const r = ringkasKeputusan(daftar, { 'T50-01': 'batal' }, { 'T50-01': 'sisa ketikan', 'T50-02': 'sisa juga' })
  assert.ok(r.keputusan.every((k) => k.catatan === ''))
  assert.equal(r.label, 'Kirim: 2 setuju, 1 batal')
})

test('pilihan untuk konten yang sudah tidak menunggu diabaikan', () => {
  const r = ringkasKeputusan(daftar.slice(0, 1), { 'T50-02': 'revisi' }, {})
  assert.equal(r.keputusan.length, 1)
  assert.equal(r.siap, true)
})

test('tanpa konten tidak bisa dikirim', () => {
  assert.equal(ringkasKeputusan([], {}, {}).siap, false)
})
