import assert from 'node:assert/strict'
import { test } from 'node:test'
import { nadaKonten, rincianSimpul, rapikanLabel, hariJadwal, angkaKonten } from './inspektur.ts'
import { NODES, SALURAN } from './topologi.ts'

const tahap = (o = {}) => ['rencana', 'naskah', 'suara', 'render', 'qa', 'tinjau']
  .map((kunci) => ({ kunci, label: kunci, state: 'todo', info: '', ...(o[kunci] || {}) }))
const konten = (id, status, o = {}) => ({ id, status, format: 'reels_broll', video: true, tanggal: '2026-12-01', jam: '19:00', tahap: tahap(o.tahap), masalah: [], skor: null, revisi: null, ...o, ...(o.tahap ? { tahap: tahap(o.tahap) } : {}) })
const ev = (dari, ke, aksi, id = 'T49-01', ts = '2026-11-30T10:00:00') => ({ ts, dari, ke, aksi, id_tugas: id })

test('nada konten: giliran Anda, mesin jalan, gagal, beres, diam', () => {
  assert.equal(nadaKonten(konten('a', 'Siap disetujui')), 'anda')
  assert.equal(nadaKonten(konten('a', 'Revisi edit', { revisi: { status: 'bekerja' } })), 'jalan')
  assert.equal(nadaKonten(konten('a', 'Revisi edit', { revisi: { status: 'gagal' } })), 'gagal')
  assert.equal(nadaKonten(konten('a', 'Revisi edit')), 'gagal')
  assert.equal(nadaKonten(konten('a', 'Terjadwal')), 'beres')
  assert.equal(nadaKonten(konten('a', 'Disetujui')), 'diam')
})

test('setiap tokoh dan tujuan unggah punya penjelasan, walau belum ada data', () => {
  for (const n of [...NODES, ...SALURAN]) {
    const r = rincianSimpul(n.id, [], [])
    assert.equal(r.nama, n.nama)
    assert.ok(r.tentang.length > 20, n.id)
    assert.ok(r.kosong.length > 5, n.id)
    assert.deepEqual([r.butir, r.aktivitas], [[], []])
  }
})

test('YouTube tersambung: penjelasannya berganti dan video terunggah terdaftar', () => {
  const t = konten('T52-06', 'Terjadwal', { unggahan: [{ platform: 'YouTube', terunggah: true, privat: true, url: 'x' }] })
  assert.match(rincianSimpul('YouTube', [t], []).tentang, /Belum tersambung/)
  const r = rincianSimpul('YouTube', [t, konten('T52-05', 'Terjadwal')], [], ['YouTube'])
  assert.match(r.tentang, /saat jam tayangnya/)
  assert.deepEqual(r.butir.map((b) => [b.id, b.teks]), [['T52-06', 'Terunggah, masih privat']])
})

test('TikTok lewat Buffer: hanya yang benar-benar terbit yang terdaftar', () => {
  const t = konten('T52-06', 'Terjadwal', { unggahan: [{ platform: 'TikTok', terunggah: true, privat: false, url: 'x' }, { platform: 'Facebook', terunggah: false, url: '' }] })
  assert.deepEqual(rincianSimpul('TikTok', [t], [], ['TikTok']).butir.map((b) => b.teks), ['Tayang'])
  assert.deepEqual(rincianSimpul('Facebook', [t], [], []).butir, [])
})

test('Nakula: revisi didahulukan, lalu hasil render; konten gambar disebut gambar', () => {
  const r = rincianSimpul('Racik', [
    konten('T49-01', 'Terjadwal', { tahap: { render: { state: 'done', info: '26 dtk' } } }),
    konten('T49-03', 'Disetujui', { video: false, format: 'carousel' }),
    konten('T49-04', 'Dirender', { video: false, format: 'carousel', tahap: { render: { state: 'done', info: '6 gambar' } } }),
    konten('T49-05', 'Disetujui', { video: false, format: 'poster', revisi: { mode: 'gambar', status: 'gagal', pesan: 'font hilang' } }),
    konten('T49-06', 'Revisi edit', { revisi: { status: 'gagal', pesan: 'kuota habis' } }),
  ], [])
  assert.deepEqual(r.butir.map((b) => [b.id, b.nada]),
    [['T49-01', 'beres'], ['T49-03', 'diam'], ['T49-04', 'beres'], ['T49-05', 'gagal'], ['T49-06', 'gagal']])
  assert.match(r.butir[0].teks, /26 dtk/)
  assert.equal(r.butir[1].teks, 'Belum digambar')
  assert.equal(r.butir[2].teks, '6 gambar')
  assert.match(r.butir[3].teks, /^Gambar gagal: font hilang/)
  assert.match(r.butir[4].teks, /kuota habis/)
})

test('Yudistira menyebut skor atau masalah pertama', () => {
  const r = rincianSimpul('QA', [
    konten('T49-01', 'Siap disetujui', { skor: 5, tahap: { qa: { state: 'done', info: 'skor 5' } } }),
    konten('T49-02', 'Revisi edit', { skor: 2, masalah: ['fakta: klaim karangan'], tahap: { qa: { state: 'fail', info: 'skor 2' } } }),
  ], [])
  assert.deepEqual(r.butir.map((b) => b.nada), ['beres', 'gagal'])
  assert.match(r.butir[0].teks, /skor 5/)
  assert.match(r.butir[1].teks, /klaim karangan/)
})

test('gerbang hanya memuat yang menunggu keputusan; pengunggah memuat jadwal', () => {
  const tugas = [konten('T49-01', 'Siap disetujui'), konten('T49-02', 'Terjadwal', { tanggal: '2026-12-02', jam: '12:00' }), konten('T49-03', 'Direncanakan')]
  assert.deepEqual(rincianSimpul('SetujuTayang', tugas, []).butir.map((b) => [b.id, b.nada]), [['T49-01', 'anda']])
  assert.deepEqual(rincianSimpul('SetujuRencana', tugas, []).butir.map((b) => b.id), ['T49-03'])
  const unggah = rincianSimpul('Unggah', tugas, [])
  assert.deepEqual(unggah.butir.map((b) => b.id), ['T49-02'])
  assert.match(unggah.butir[0].teks, /2 Des 12\.00/)
  assert.match(unggah.tentang, /belum dibuat/)
})

test('aktivitas: lima terbaru yang menyangkut tokoh itu, Admin dipilah per gerbang', () => {
  const kejadian = Array.from({ length: 7 }, (_, i) => ev('Racik', 'QA', 'T49-01 → Dirender', 'T49-01', `2026-11-30T10:0${i}:00`))
  kejadian.push(ev('QA', 'Admin', 'T49-01 → Siap disetujui', 'T49-01', '2026-11-30T11:00:00'), ev('Perencana', 'Admin', 'T49-01 masuk papan (x)', 'T49-01', '2026-11-30T09:00:00'))
  const r = rincianSimpul('Racik', [], kejadian)
  assert.equal(r.aktivitas.length, 5)
  assert.equal(r.aktivitas[0].waktu, '10.06')
  assert.deepEqual(rincianSimpul('SetujuTayang', [], kejadian).aktivitas.map((a) => a.teks), ['Menunggu keputusan Anda'])
  assert.equal(rincianSimpul('SetujuRencana', [], kejadian).aktivitas.length, 1)
})

test('aktivitas konten gambar tidak menyebut video', () => {
  const kejadian = [{ ...ev('Racik', 'QA', 'T49-03 → Dirender', 'T49-03'), gambar: true }]
  assert.deepEqual(rincianSimpul('Racik', [], kejadian).aktivitas.map((a) => a.teks), ['Gambar jadi, dikirim untuk diperiksa'])
})

test('Nakula: pekerjaan yang menunggu kuota Claude menyebut jam lanjutnya', () => {
  const pesan = 'Kuota Claude habis. Dilanjutkan otomatis sekitar 17.10.'
  const r = rincianSimpul('Racik', [
    konten('T49-01', 'Revisi edit', { revisi: { status: 'antre', mode: 'revisi', menunggu_kuota: true, pesan } }),
    konten('T49-02', 'Revisi edit', { revisi: { status: 'antre', mode: 'revisi' } }),
  ], [])
  assert.deepEqual(r.butir.map((b) => b.teks), [pesan, 'Revisi menunggu giliran'])
})

const angka = (x) => ({ tayangan: null, suka: null, komentar: null, dibagikan: null, persen_ditonton: null, diambil: '2026-12-29T11:18:00', ...x })
const DI_MANA = [
  { platform: 'Instagram', terunggah: true, angka: angka({ tayangan: 1, suka: 0 }) },
  { platform: 'YouTube', terunggah: true, angka: angka({ tayangan: 100, diambil: '2026-12-29T17:20:00' }) },
  { platform: 'TikTok', terunggah: true, angka: null },
  { platform: 'Facebook', terunggah: true, angka: angka({ tayangan: 4 }) },
]

test('Sadewa: butir per konten menjumlahkan tayangan semua platform yang sudah dibaca', () => {
  const r = rincianSimpul('Analis', [konten('T49-01', 'Tayang', { unggahan: DI_MANA }), konten('T49-03', 'Tayang')], [])
  assert.deepEqual(r.butir.map((b) => [b.id, b.teks, b.nada]), [['T49-01', '105 tayangan: Instagram 1, YouTube 100, Facebook 4', 'beres']])
  assert.match(r.tentang, /TikTok/)
})

test('angka semua platform: yang belum dibaca tidak muncul, waktunya bacaan paling akhir', () => {
  const a = angkaKonten(DI_MANA)
  assert.deepEqual([a.baris.map((x) => x.platform), a.total, a.dibaca], [['Instagram', 'YouTube', 'Facebook'], 105, '29 Des 17.20'])
  assert.deepEqual(angkaKonten().baris, [])
})

test('label tanpa titik tengah dan tanpa huruf kapital semua', () => {
  assert.deepEqual(rapikanLabel('T49-06 · YUDISTIRA'), ['T49-06', 'Yudistira'])
  assert.deepEqual(rapikanLabel('7 konten · 10.00'), ['7 konten', '10.00'])
  assert.deepEqual(rapikanLabel('KRESNA'), ['Kresna'])
})

test('hari jadwal', () => {
  assert.equal(hariJadwal('2026-12-01'), 'Sel 1 Des')
  assert.equal(hariJadwal(''), '')
})
