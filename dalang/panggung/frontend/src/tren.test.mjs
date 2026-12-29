import { test } from 'node:test'
import assert from 'node:assert/strict'
import { catatanSelang, jadwalTren, saranFormat, sisaTren } from './tren.ts'

test('sisa umur tren', () => {
  assert.equal(sisaTren({ tolak: '', sisa: 3, status: 'puncak' }), 'Sisa 3 hari')
  assert.equal(sisaTren({ tolak: '', sisa: 2, status: 'turun' }), 'Mulai turun, sisa 2 hari')
  assert.equal(sisaTren({ tolak: '', sisa: 0, status: 'naik' }), 'Hari terakhir')
  assert.equal(sisaTren({ tolak: 'sudah basi', sisa: -2, status: 'naik' }), 'sudah basi')
})
test('data yang belum cukup tidak menyarankan format', () => {
  assert.equal(saranFormat(''), 'data belum cukup')
  assert.equal(saranFormat('carousel'), 'lebih baik carousel')
})
test('saran menjarangkan hanya sesudah cukup data dan kebanyakan kosong', () => {
  const r = (...n) => n.map((baru) => ({ baru }))
  assert.equal(catatanSelang([], 7, 1), '')
  assert.doesNotMatch(catatanSelang(r(0, 0, 0), 7, 1), /dijarangkan/)
  assert.match(catatanSelang(r(0, 0, 1, 0, 0, 0, 0), 7, 1), /1 dari 7.*dijarangkan/)
  assert.doesNotMatch(catatanSelang(r(1, 1, 1, 1, 0, 0, 0), 7, 1), /dijarangkan/)
  assert.doesNotMatch(catatanSelang(r(0, 0, 0, 0, 0, 0, 0), 7, 3), /dijarangkan/)
  assert.match(jadwalTren(3), /tiap 3 hari/)
})
