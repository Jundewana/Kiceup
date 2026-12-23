import test from 'node:test'
import assert from 'node:assert/strict'
import { tebakBentuk, tebakPilar } from './tebak.ts'

test('tentang mengikuti isi teks; seri atau tanpa petunjuk dibiarkan', () => {
  assert.equal(tebakPilar('Skit Ujang ditagih uang kos'), 'skit')
  assert.equal(tebakPilar('Ternyata hewan ini aneh'), 'fakta')
  assert.equal(tebakPilar('Misteri kamar pojok'), 'lore')
  assert.equal(tebakPilar('Kenapa menguap menular'), 'selingan')
  assert.equal(tebakPilar('Ucapan selamat tahun baru'), '')
  assert.equal(tebakPilar('fakta lore'), '')
})

test('bentuk mengikuti teks; "tanpa diedit" menang', () => {
  assert.equal(tebakBentuk('bikin carousel cek motor'), 'carousel')
  assert.equal(tebakBentuk('poster perkenalan'), 'poster')
  assert.equal(tebakBentuk('saya mau video promosi'), 'video')
  assert.equal(tebakBentuk('videonya apa adanya saja'), 'video')
  assert.equal(tebakBentuk('posting foto motor skit ini apa adanya'), 'foto')
  assert.equal(tebakBentuk('fotonya jangan diedit'), 'foto')
  assert.equal(tebakBentuk('gak usah di edit, langsung posting'), 'foto')
})
