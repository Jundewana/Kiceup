import test from 'node:test'
import assert from 'node:assert/strict'
import { rapikanPesan } from './pesan.ts'

test('pesan teknis dirapikan untuk pegawai', () => {
  const s = rapikanPesan('TIDAK BISA: kedua penolakan berasal dari naskah admin di `narasi.txt`, **tidak** diubah.')
  assert.equal(s, 'Nakula belum bisa mengerjakannya: kedua penolakan berasal dari naskah admin di naskah suara, tidak diubah.')
  assert.equal(rapikanPesan('Belum ada Video.tsx: revisi otomatis.'), 'Belum ada video: revisi otomatis.')
  assert.equal(rapikanPesan(undefined), '')
})

test('hasil pemeriksaan QA tanpa nama cek dan nama berkas', () => {
  assert.equal(rapikanPesan('bahan_akhir: caption.json tidak ada atau kosong'), 'Bahan video belum lengkap: caption tidak ada atau kosong')
  assert.equal(rapikanPesan('render_durasi: 48.7 dtk, rencana 11.5 dtk'), 'Panjang video tidak sesuai rencana: 48.7 dtk, rencana 11.5 dtk')
  assert.equal(rapikanPesan('Tulis di data/tasks/T52-09/foo.json lalu racik/work/x'), 'Tulis di berkas lalu berkas')
})
