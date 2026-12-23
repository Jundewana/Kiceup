// Status tokoh di mode live (nyata.ts): dari pekerja yang hidup dan hasil yang ada, bukan dari tebakan log. node --test.
import test from 'node:test'
import assert from 'node:assert/strict'
import { aksiTersedia, alasanGagal, keadaanNyata, sedangBekerja, keteranganInstagram } from './nyata.ts'

const t = (id, status, lain = {}) => ({
  id, status, video: true, reel: null, tahap: [], revisi: null, pekerjaan: null, naskah_beres: false, perlu_naskah: status === 'Disetujui',
  siap_video: false, ...lain,
})
const beres = { naskah_beres: true, perlu_naskah: false }
const nyata = (tugas, rencana = null, dasar = {}) => keadaanNyata({ minggu: '2026-W50', tugas, pekerjaan_rencana: rencana }, dasar)
const kartu = (h, simpul) => h.kartu.find((k) => k.simpul === simpul)

test('disetujui tapi tak ada yang mengerjakan: menunggu, bukan selesai, dan ada tombolnya', () => {
  const h = nyata([t('T50-02', 'Disetujui'), t('T50-03', 'Disetujui')], null, { Kreatif: 'selesai' })
  assert.equal(h.tokoh.Kreatif, 'menunggu')
  assert.equal(h.ket.Kreatif, '2 belum ditulis')
  assert.deepEqual(kartu(h, 'Kreatif').aksi.kirim, [
    { url: '/api/kerja', isi: { jenis: 'naskah', id: 'T50-02' } }, { url: '/api/kerja', isi: { jenis: 'naskah', id: 'T50-03' } }])
  assert.deepEqual([h.tokoh.Racik, h.tokoh.QA], ['belum', 'belum'])
})

test('berputar hanya pada tokoh yang pekerjanya hidup, dengan tahap dan waktu mulai', () => {
  const h = nyata([
    t('T50-02', 'Disetujui', { pekerjaan: { jenis: 'naskah', status: 'bekerja', simpul: 'Kreatif', tahap: 'Menulis naskah dan caption', mulai: 100 } }),
    t('T50-03', 'Disetujui', { pekerjaan: { jenis: 'naskah', status: 'antre', simpul: 'Kreatif', tahap: 'Menunggu giliran' } }),
  ])
  assert.equal(h.tokoh.Kreatif, 'bekerja')
  assert.deepEqual(kartu(h, 'Kreatif'), { simpul: 'Kreatif', judul: 'T50-02', teks: 'Menulis naskah dan caption', mulai: 100, jalan: true, aksi: null })
  assert.equal(h.aktif.simpul, 'Kreatif')
})

test('yang sedang diperiksa tidak dihitung belum ditulis; sisanya menunggu giliran', () => {
  const h = nyata([
    t('T50-02', 'Disetujui', { pekerjaan: { jenis: 'naskah', status: 'bekerja', simpul: 'QA', tahap: 'Memeriksa naskah', mulai: 1 } }),
    t('T50-03', 'Disetujui', { pekerjaan: { jenis: 'naskah', status: 'antre', simpul: 'Kreatif' } }),
    t('T50-05', 'Disetujui', { pekerjaan: { jenis: 'naskah', status: 'antre', simpul: 'Kreatif' } }),
  ])
  assert.deepEqual([h.tokoh.QA, h.tokoh.Kreatif, h.ket.Kreatif], ['bekerja', 'menunggu', '2 menunggu giliran'])
})

test('antre tanpa yang berjalan: menunggu giliran, tanpa tombol ganda', () => {
  const h = nyata([t('T50-02', 'Disetujui', { pekerjaan: { jenis: 'naskah', status: 'antre', simpul: 'Kreatif' } })])
  assert.equal(h.tokoh.Kreatif, 'menunggu')
  assert.equal(kartu(h, 'Kreatif').aksi, null)
})

test('gagal tampil di tokoh tempat berhentinya, dengan alasan dan coba lagi', () => {
  const h = nyata([t('T50-02', 'Disetujui', { pekerjaan: { jenis: 'naskah', status: 'gagal', simpul: 'QA', pesan: 'klaim karangan' } })])
  assert.equal(h.tokoh.QA, 'gagal')
  assert.match(kartu(h, 'QA').teks, /klaim karangan/)
  assert.deepEqual(kartu(h, 'QA').aksi.kirim, [{ url: '/api/kerja', isi: { jenis: 'naskah', id: 'T50-02' } }])
})

test('centang hanya bila hasilnya ada untuk semua konten', () => {
  const sebagian = nyata([t('T50-02', 'Disetujui', beres), t('T50-03', 'Disetujui')])
  assert.equal(sebagian.tokoh.Kreatif, 'menunggu')
  const semua = nyata([t('T50-02', 'Disetujui', { ...beres, siap_video: true }), t('T50-03', 'Disetujui', { ...beres, siap_video: true })])
  assert.equal(semua.tokoh.Kreatif, 'selesai')
  assert.deepEqual([semua.tokoh.Racik, semua.ket.Racik], ['menunggu', '2 siap dibuat'])
  assert.deepEqual([semua.tokoh.QA, semua.ket.QA], ['belum', 'Menunggu video'])
  assert.deepEqual(kartu(semua, 'Racik').aksi, { label: 'Buat video T50-02', kirim: [{ url: '/api/kerja', isi: { jenis: 'video', id: 'T50-02' } }] })
})

test('video dibuat lalu diperiksa: Nakula lalu Yudistira berputar', () => {
  const job = (simpul) => ({ mode: 'buat', status: 'bekerja', simpul, tahap: 'x', mulai: 5 })
  assert.equal(nyata([t('T50-02', 'Dianalisis', { ...beres, revisi: job('Racik') })]).tokoh.Racik, 'bekerja')
  const q = nyata([t('T50-02', 'Dirender', { ...beres, revisi: job('QA') })])
  assert.deepEqual([q.tokoh.QA, q.tokoh.Racik === 'bekerja'], ['bekerja', false])
})

test('pekerjaan video gagal: coba lagi sesuai modenya', () => {
  const buat = nyata([t('T50-02', 'Dianalisis', { ...beres, siap_video: true, revisi: { mode: 'buat', status: 'gagal', simpul: 'Racik', pesan: 'kuota' } })])
  assert.equal(buat.tokoh.Racik, 'gagal')
  assert.deepEqual(kartu(buat, 'Racik').aksi.kirim, [{ url: '/api/kerja', isi: { jenis: 'video', id: 'T50-02' } }])
  const revisi = nyata([t('T50-02', 'Revisi edit', { ...beres, revisi: { mode: 'revisi', status: 'gagal', simpul: 'Racik', pesan: 'x' } })])
  assert.deepEqual(kartu(revisi, 'Racik').aksi.kirim, [{ url: '/api/revisi', isi: { id: 'T50-02' } }])
})

const gambarSiap = (id, lain = {}) => t(id, 'Disetujui', { ...beres, video: false, siap_gambar: true, gambar: [], ...lain })

test('konten gambar yang siap: Nakula menunggu dengan tombol Buat gambar', () => {
  const h = nyata([gambarSiap('T50-04')])
  assert.deepEqual([h.tokoh.Racik, h.ket.Racik], ['menunggu', '1 siap dibuat'])
  assert.deepEqual(kartu(h, 'Racik').aksi, { label: 'Buat gambar T50-04', kirim: [{ url: '/api/kerja', isi: { jenis: 'gambar', id: 'T50-04' } }] })
})

test('gambar yang sudah jadi: boleh dibuat ulang dari rincian, tetapi tidak dihitung menunggu', () => {
  const jadi = gambarSiap('T50-04', { status: 'Dirender', gambar: ['/media/T50-04/gambar/1.jpg'] })
  const h = nyata([jadi])
  assert.notEqual(h.tokoh.Racik, 'menunggu')
  assert.equal(kartu(h, 'Racik'), undefined)
  assert.equal(h.tokoh.QA, 'menunggu')
  assert.equal(h.ket.QA, undefined)
  const papan = { minggu: '2026-W50', tugas: [jadi], pekerjaan_rencana: null }
  assert.deepEqual(aksiTersedia(papan, 'Racik').map((a) => a.label), ['Buat ulang gambar T50-04'])
})

test('pembuatan gambar gagal: coba lagi memakai pembuat gambar', () => {
  const h = nyata([gambarSiap('T50-04', { revisi: { mode: 'gambar', status: 'gagal', simpul: 'Racik', pesan: 'kuota' } })])
  assert.deepEqual(kartu(h, 'Racik').aksi.kirim, [{ url: '/api/kerja', isi: { jenis: 'gambar', id: 'T50-04' } }])
})

test('naskah gambar siap tetapi belum digambar: Yudistira menunggu gambar, bukan video', () => {
  const h = nyata([gambarSiap('T50-04')])
  assert.deepEqual([h.tokoh.QA, h.ket.QA], ['belum', 'Menunggu gambar'])
})

test('revisi gambar yang gagal diulang lewat revisi, dan Nakula disebut sedang memperbaiki gambar', () => {
  const h = nyata([gambarSiap('T50-04', { status: 'Revisi edit', gambar: ['x'], siap_gambar: false,
    revisi: { mode: 'revisi', status: 'gagal', simpul: 'Racik', pesan: 'kuota' } })])
  assert.deepEqual(kartu(h, 'Racik').aksi.kirim, [{ url: '/api/revisi', isi: { id: 'T50-04' } }])
})

test('permintaan yang ditolak tidak ditawari coba lagi: harus diubah dulu', () => {
  const tolak = t('T50-03', 'Revisi edit', { ...beres, revisi: { mode: 'revisi', status: 'gagal', simpul: 'Racik', pesan: 'TIDAK BISA: jumlah belum terkonfirmasi' } })
  const h = nyata([tolak])
  assert.equal(kartu(h, 'Racik').aksi, null)
  assert.match(kartu(h, 'Racik').teks, /belum bisa mengerjakannya.*Ubah permintaannya lewat Jadwal tayang/)
  assert.deepEqual(aksiTersedia({ minggu: '2026-W50', tugas: [tolak] }, 'Racik'), [])
})

test('revisi edit tanpa pekerja: menunggu dengan tombol kerjakan', () => {
  const h = nyata([t('T49-06', 'Revisi edit', beres)])
  assert.equal(h.tokoh.Racik, 'menunggu')
  assert.equal(kartu(h, 'Racik').aksi.label, 'Kerjakan revisi T49-06')
})

test('revisi rencana: menunggu, bekerja, atau gagal mengikuti pekerjanya', () => {
  const tugas = [t('T50-01', 'Revisi rencana'), t('T50-02', 'Disetujui', beres)]
  const diam = nyata(tugas, null, { Perencana: 'bekerja' })
  assert.equal(diam.tokoh.Perencana, 'menunggu')
  assert.deepEqual(kartu(diam, 'Perencana').aksi.kirim, [{ url: '/api/kerja', isi: { jenis: 'rencana', minggu: '2026-W50' } }])
  const jalan = nyata(tugas, { jenis: 'rencana', status: 'bekerja', simpul: 'Perencana', tahap: 'Menulis ulang rencana', mulai: 9 })
  assert.deepEqual([jalan.tokoh.Perencana, kartu(jalan, 'Perencana').jalan], ['bekerja', true])
  const gagal = nyata(tugas, { jenis: 'rencana', status: 'gagal', simpul: 'Perencana', pesan: 'tidak jelas' })
  assert.equal(gagal.tokoh.Perencana, 'gagal')
})

test('gerbang menyala selama menunggu Anda', () => {
  const h = nyata([t('T50-01', 'Direncanakan'), t('T50-02', 'Siap disetujui', beres)])
  assert.deepEqual([h.tokoh.SetujuRencana, h.ket.SetujuRencana, h.tokoh.SetujuTayang], ['bekerja', 'Menunggu Anda', 'bekerja'])
  assert.deepEqual([h.tokoh.Unggah, h.tokoh.Instagram, h.tokoh.Analis], ['belum', 'belum', 'belum'])
})

test('antre karena kuota Claude habis: kartu menyebut jam lanjutnya, bukan sekadar "menunggu giliran"', () => {
  const pesan = 'Kuota Claude habis. Dilanjutkan otomatis sekitar 17.10.'
  const h = nyata([t('T50-02', 'Revisi edit', { revisi: { status: 'antre', mode: 'revisi', simpul: 'Racik', menunggu_kuota: true, pesan } })])
  assert.equal(h.tokoh.Racik, 'menunggu')
  assert.deepEqual(h.kartu.filter((k) => k.simpul === 'Racik').map((k) => [k.judul, k.teks]), [['T50-02', pesan]])
  const biasa = nyata([t('T50-02', 'Revisi edit', { revisi: { status: 'antre', mode: 'revisi', simpul: 'Racik' } })])
  assert.equal(kartu(biasa, 'Racik').teks, 'Menunggu giliran')
})

test('Sadewa: menunggu bila ada yang tayang tetapi belum dibaca, selesai bila sudah ada Insights', () => {
  const insights = { metrik: { reach: 5 }, umur_jam: 10, like_count: 1, comments_count: 0 }
  assert.equal(nyata([t('T50-01', 'Terjadwal', beres)]).ket.Analis, undefined)
  const belum = nyata([t('T50-01', 'Tayang', beres), t('T50-02', 'Tayang', { ...beres, insights })])
  assert.deepEqual([belum.tokoh.Analis, belum.ket.Analis], ['selesai', '1 dari 2 tayang sudah dibaca'])
  const nol = nyata([t('T50-01', 'Tayang', beres)])
  assert.deepEqual([nol.tokoh.Analis, nol.ket.Analis], ['menunggu', '1 tayang belum dibaca'])
  assert.equal(nyata([t('T50-01', 'Dievaluasi', { ...beres, insights })]).tokoh.Analis, 'selesai')
})

test('Instagram menyebut berapa konten yang sudah tayang, bukan sekadar "belum mulai"', () => {
  assert.equal(nyata([t('T50-01', 'Terjadwal', beres), t('T50-02', 'Terjadwal', beres)]).ket.Instagram, 'Belum ada yang tayang')
  const h = nyata([t('T50-01', 'Tayang', beres), t('T50-02', 'Dievaluasi', beres), t('T50-03', 'Terjadwal', beres), t('T50-04', 'Siap disetujui', beres)])
  assert.equal(h.ket.Instagram, '2 dari 4 tayang')
  assert.equal(h.tokoh.Instagram, 'selesai')
  assert.equal(nyata([]).ket.Instagram, undefined)                      // papan kosong: tidak ada keterangan
})

test('gerbang bercentang hanya bila semua konten sudah diputuskan', () => {
  const sebagian = nyata([t('T50-01', 'Terjadwal', beres), t('T50-03', 'Revisi edit', beres)])
  assert.deepEqual([sebagian.tokoh.SetujuTayang, sebagian.ket.SetujuTayang], ['belum', '1 dari 2 disetujui'])
  const rencana = nyata([t('T50-01', 'Revisi rencana'), t('T50-02', 'Disetujui', beres)])
  assert.deepEqual([rencana.tokoh.SetujuRencana, rencana.ket.SetujuRencana], ['belum', '1 dari 2 disetujui'])
  const kosong = nyata([t('T50-02', 'Disetujui', beres)])
  assert.deepEqual([kosong.tokoh.SetujuTayang, kosong.ket.SetujuTayang], ['belum', undefined])
})

test('semua lolos pemeriksaan akhir: Yudistira dan Nakula selesai', () => {
  const h = nyata([t('T50-02', 'Terjadwal', { ...beres, reel: { url: 'x' } })])
  assert.deepEqual([h.tokoh.Kreatif, h.tokoh.Racik, h.tokoh.QA, h.tokoh.SetujuTayang], ['selesai', 'selesai', 'selesai', 'selesai'])
  assert.equal(h.kartu.length, 0)
})

test('riset yang sedang jalan di Claude Code tidak ditimpa; papan kosong dibiarkan', () => {
  assert.equal(nyata([t('T50-01', 'Disetujui')], null, { Riset: 'bekerja' }).tokoh.Riset, 'bekerja')
  assert.deepEqual(nyata([], null, { Riset: 'bekerja' }), { tokoh: { Riset: 'bekerja' }, ket: {}, kartu: [], aktif: null })
})

test('video dari footage asli: tombol per sumber yang siap, dengan penanda suara Anda', () => {
  const footage = (lain) => ({ folder: true, unggah: true, suara: 'tts', rekaman: false, ditandai: true, ...lain })
  const papan = (f, lain = {}) => ({ minggu: '2026-W50', pekerjaan_rencana: null, tugas: [t('T50-03', 'Disetujui', { ...beres, footage: f, ...lain })] })
  const label = (p) => aksiTersedia(p, 'Racik').map((a) => a.label)
  assert.deepEqual(label(papan(footage())), ['Footage dari folder T50-03', 'Footage unggahan T50-03'])
  assert.deepEqual(label(papan(footage({ folder: false }))), ['Footage unggahan T50-03'])
  assert.deepEqual(label(papan(footage({ rekaman: true, suara: 'manusia' }))), ['Footage dari folder, suara Anda T50-03', 'Footage unggahan, suara Anda T50-03'])
  assert.deepEqual(label(papan(footage(), { siap_video: true })), ['Buat video T50-03', 'Footage dari folder T50-03', 'Footage unggahan T50-03'])
  // konten animasi (tidak ditandai footage): hanya Buat video, tombol footage tidak ditawarkan
  assert.deepEqual(label(papan(footage({ ditandai: false }), { siap_video: true })), ['Buat video T50-03'])
  assert.deepEqual(label(papan(null)), [])
  const kirim = aksiTersedia(papan(footage()), 'Racik').map((a) => a.kirim[0])
  assert.deepEqual(kirim, [{ url: '/api/kerja', isi: { jenis: 'video', id: 'T50-03', sumber: 'folder' } },
    { url: '/api/kerja', isi: { jenis: 'video', id: 'T50-03', sumber: 'unggah' } }])
  const h = nyata(papan(footage()).tugas)
  assert.notEqual(h.tokoh.Racik, 'belum')                         // item footage yang siap dihitung sebagai giliran Nakula
})

test('tombol per konten dan hitungan yang sedang dikerjakan', () => {
  const tugas = [t('T50-02', 'Disetujui'), t('T50-03', 'Disetujui', { ...beres, siap_video: true })]
  const papan = { minggu: '2026-W50', tugas, pekerjaan_rencana: null }
  assert.deepEqual(aksiTersedia(papan, 'Kreatif').map((a) => a.label), ['Tulis naskah T50-02'])
  assert.deepEqual(aksiTersedia(papan, 'Racik').map((a) => a.label), ['Buat video T50-03'])
  assert.deepEqual(aksiTersedia(papan, 'QA'), [])
  assert.equal(sedangBekerja(papan), 0)
  tugas[0].pekerjaan = { status: 'bekerja', simpul: 'Kreatif' }
  assert.equal(sedangBekerja(papan), 1)
  assert.deepEqual(aksiTersedia(papan, 'Kreatif'), [])
})

test('kegagalan konten lain tidak tertimpa pekerja yang hidup di tokoh yang sama, dan dihitung di keterangan', () => {
  const h = nyata([
    t('T02-06', 'Dirender', { pekerjaan: { jenis: 'naskah', status: 'gagal', simpul: 'QA', pesan: 'klaim A; klaim B' } }),
    t('T02-05', 'Dirender', { pekerjaan: { jenis: 'naskah', status: 'bekerja', simpul: 'QA', tahap: 'Memeriksa', mulai: 1 } }),
  ])
  const k = h.kartu.find((x) => x.simpul === 'QA')
  assert.equal(h.tokoh.QA, 'bekerja')                          // yang hidup tetap jadi kartu utama
  assert.equal(k.lainnya.length, 1)
  assert.equal(k.lainnya[0].judul, 'T02-06 gagal')             // ...tetapi kegagalan tidak hilang
  assert.match(h.ket.QA, /1 gagal/)
})

test('dua kegagalan di satu tokoh: yang pertama jadi kartu utama, sisanya di lainnya', () => {
  const g = (id) => t(id, 'Disetujui', { pekerjaan: { jenis: 'naskah', status: 'gagal', simpul: 'QA', pesan: `alasan ${id}` } })
  const h = nyata([g('T02-04'), g('T02-06')])
  const k = h.kartu.find((x) => x.simpul === 'QA')
  assert.equal(h.tokoh.QA, 'gagal')
  assert.equal(k.judul, 'T02-04 gagal')
  assert.deepEqual(k.lainnya.map((l) => l.judul), ['T02-06 gagal'])
  assert.match(h.ket.QA, /2 gagal/)
})

test('alasan gagal dipecah per poin tanpa poin kembar atau kosong', () => {
  assert.deepEqual(alasanGagal("klaim A.; Kalimat 'B' salah; klaim A.; "), ['klaim A.', "Kalimat 'B' salah"])
  assert.equal(alasanGagal('x'.repeat(300))[0].length, 200)
  assert.deepEqual(alasanGagal(''), [])
})

test('video gagal karena QA menolak (Revisi edit): Coba lagi memakai jalur revisi, bukan membuat ulang', () => {
  const h = nyata([t('T02-06', 'Revisi edit', { ...beres, revisi: { mode: 'buat', status: 'gagal', simpul: 'QA', pesan: 'klaim tak terverifikasi' } })])
  assert.equal(h.tokoh.QA, 'gagal')
  assert.equal(h.kartu.find((k) => k.simpul === 'QA').aksi.kirim[0].url, '/api/revisi')
  const baru = nyata([t('T02-05', 'Dianalisis', { ...beres, revisi: { mode: 'buat', status: 'gagal', simpul: 'Racik', pesan: 'kuota' } })])
  assert.equal(baru.kartu.find((k) => k.simpul === 'Racik').aksi.kirim[0].url, '/api/kerja')     // gagal teknis: tetap membuat ulang
})

test('Sadewa ikut membaca video YouTube yang masih privat', () => {
  const yt = (dibaca) => ({ ...beres, unggahan: [{ platform: 'YouTube', terunggah: true, dibaca }] })
  const belum = nyata([t('T50-01', 'Terjadwal', yt(false))])
  assert.deepEqual([belum.tokoh.Analis, belum.ket.Analis], ['menunggu', '1 terunggah belum dibaca'])
  const sudah = nyata([t('T50-01', 'Terjadwal', yt(true))])
  assert.deepEqual([sudah.tokoh.Analis, sudah.ket.Analis], ['selesai', '1 dari 1 terunggah sudah dibaca'])
})

test('minggu yang sedang disusun: Anoman langsung bekerja walau belum ada konten', () => {
  const susun = (simpul, status = 'bekerja') => keadaanNyata({ minggu: '2026-W50', tugas: [], pekerjaan_minggu: { status, simpul, tahap: 'Mencari tren' } },
    { Dalang: 'selesai', Riset: 'belum', Perencana: 'belum', QA: 'selesai' })
  const riset = susun('Riset')
  assert.deepEqual([riset.tokoh.Riset, riset.tokoh.Perencana, riset.tokoh.QA], ['bekerja', 'belum', 'belum'])
  assert.deepEqual([riset.kartu[0].judul, riset.kartu[0].teks, riset.aktif.simpul], ['Jadwal 2026-W50', 'Mencari tren', 'Riset'])
  assert.deepEqual([susun('Perencana').tokoh.Riset, susun('Perencana').tokoh.Perencana], ['selesai', 'bekerja'])
  assert.equal(susun('Riset', 'gagal').tokoh.Riset, 'gagal')
})

test('Instagram yang tersambung disebut tersambung walau belum ada yang tayang', () => {
  const ig = { tersambung: true, siap: true, akun: '@x' }
  assert.equal(keteranganInstagram(ig), 'Tersambung, belum ada yang tayang')
  assert.equal(keteranganInstagram(ig, 'Belum ada yang tayang'), 'Tersambung, belum ada yang tayang')
  assert.equal(keteranganInstagram(ig, '2 dari 4 tayang'), '2 dari 4 tayang')
  assert.equal(keteranganInstagram({ ...ig, siap: false }), 'Belum siap mengunggah')
  assert.equal(keteranganInstagram({ ...ig, tersambung: false }, '2 dari 4 tayang'), 'Belum tersambung')
})
