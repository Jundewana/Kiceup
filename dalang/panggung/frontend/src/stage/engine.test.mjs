import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import { test } from 'node:test'
import { DETIK_16X, TOTAL_1X, ZOOM_IKUTI, awal, gabung, ikuti, istirahat, jadwal, kalimat, langkah, pada, seluruh, sudahLewat } from './engine.ts'
import { EDGES, GESER, ISI, JARAK_LABEL, NODES, R, SALURAN, SLOT, alurKejadian, cabangKonten, kotakLabel, garisJadwal, garisPlatform, garisSadewa, garisSlot, revisiKejadian, tiangJadwal, tataSaluran, simpul, simpulKejadian, slotPusat, titikKubik } from './topologi.ts'

// dua ruas garis berpotongan?
const potong = ([a, b], [c, d]) => {
  const s = (p, q, r) => Math.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]))
  return s(a, b, c) * s(a, b, d) < 0 && s(c, d, a) * s(c, d, b) < 0
}
const PLATFORM = [...SALURAN, simpul('Instagram')]
const kurva = (p, N = 120) => Array.from({ length: N + 1 }, (_, i) => titikKubik(p, i / N))

const ev =(dari, ke, aksi, id = 'T49-01', ts = '2026-11-30T10:00:00') => ({ ts, dari, ke, aksi, id_tugas: id, minggu: '2026-W49' })
const satu = (k, e) => langkah(k, gabung([e])[0])

test('topologi EDGES tidak berubah', () => {
  const dari = (jenis) => EDGES.filter((e) => e.jenis === jenis).map((e) => e.id)
  const rantai = ['Dalang', 'Riset', 'Perencana', 'SetujuRencana', 'Kreatif', 'Racik', 'QA', 'SetujuTayang', 'Unggah']
  // Gatotkaca → Instagram tidak punya garis sendiri: lewat kolom jadwal (garisSlot lalu garisPlatform)
  assert.deepEqual(dari('alur'), [...rantai.slice(1).map((ke, i) => `${rantai[i]}>${ke}`), 'Instagram>Analis'])
  assert.deepEqual(dari('umpan'), ['Analis>Riset'])
  assert.deepEqual(dari('periksa'), ['Kreatif>QA'])                      // naskah diperiksa sebelum ada video
  assert.deepEqual(dari('revisi').sort(), ['QA>Kreatif', 'QA>Racik', 'SetujuRencana>Perencana', 'SetujuTayang>Racik'])
  assert.deepEqual(EDGES.filter((e) => e.dari === 'Dalang' || e.ke === 'Dalang').map((e) => e.id), ['Dalang>Riset'])
})

test('garis lengkung tidak bersilangan dan tidak menembus tokoh lain', () => {
  const N = 120
  const garis = EDGES.map((e) => kurva(e.p, N))
  for (let i = 0; i < EDGES.length; i++)
    for (let j = i + 1; j < EDGES.length; j++) {
      const ujung = [EDGES[i].dari, EDGES[i].ke].filter((x) => x === EDGES[j].dari || x === EDGES[j].ke).map((id) => NODES.find((n) => n.id === id))
      for (let a = 0; a < N; a++)
        for (let b = 0; b < N; b++) {
          const s = [garis[i][a], garis[i][a + 1]], t = [garis[j][b], garis[j][b + 1]]
          if (!potong(s, t)) continue
          assert.ok(ujung.some((n) => Math.hypot(s[0][0] - n.x, s[0][1] - n.y) < R * 2.2), `${EDGES[i].id} bersilangan dengan ${EDGES[j].id}`)
        }
    }
  EDGES.forEach((e, i) => {
    for (const n of NODES) if (n.id !== e.dari && n.id !== e.ke)
      assert.ok(garis[i].every(([x, y]) => Math.hypot(x - n.x, y - n.y) > R + 4), `${e.id} menembus ${n.id}`)
  })
})

test('tidak ada garis yang melewati atau menempel label tokoh', () => {
  const jarak = ([x, y], k) => Math.hypot(Math.max(k.x0 - x, 0, x - k.x1), Math.max(k.y0 - y, 0, y - k.y1))
  const semua = [
    ...EDGES.map((e) => [e.id, e.p]),
    ...Array.from({ length: SLOT.jumlah }, (_, i) => [`garis jadwal ${i}`, garisSlot(i)]),
    ...PLATFORM.flatMap((n) => [1, 5, 7].map((k) => [`garis ${n.id} (${k} konten)`, garisPlatform(n, k)])),
    ['garis YouTube ke Sadewa', garisSadewa(simpul('YouTube')).muara],
  ]
  for (const [nama, p] of semua) {
    const titik = kurva(p, 240)
    for (const n of [...NODES, ...SALURAN]) {
      const dekat = Math.min(...titik.map((q) => jarak(q, kotakLabel(n))))
      assert.ok(dekat >= JARAK_LABEL - 0.5, `${nama} hanya ${dekat.toFixed(1)} dari label ${n.id}`)
    }
    assert.ok(titik.every(([x, y]) => x >= ISI.x && x <= ISI.x + ISI.w && y >= ISI.y && y <= ISI.y + ISI.h), `${nama} keluar dari isi panggung`)
  }
})

test('kolom jadwal: satu tiang untuk semua kartu berisi, dan cabang tiap konten berhenti di titik bagi platform', () => {
  assert.equal(tiangJadwal(0), '')
  assert.equal(tiangJadwal(5).match(/H/g).length, 5)                              // satu gigi per kartu berisi
  assert.equal(tiangJadwal(12), tiangJadwal(SLOT.jumlah))
  const [x, y] = garisPlatform(simpul('Instagram'), 5)[0]
  assert.deepEqual([x, y], [slotPusat(0)[0] + SLOT.w / 2 + 14, slotPusat(2)[1]])
  for (let i = 0; i < 5; i++) assert.ok(cabangKonten(i, 5).endsWith(`H${x}V${y}`))
})

test('garis ke jadwal hanya untuk slot yang berisi konten', () => {
  assert.equal(garisJadwal(5).length, 5)
  assert.deepEqual(garisJadwal(0), [])
  assert.equal(garisJadwal(12).length, SLOT.jumlah)
  assert.deepEqual(garisJadwal(2)[1], garisSlot(1))
})

test('platform berjajar satu kolom di kanan jadwal, tersambung atau belum', () => {
  assert.deepEqual(PLATFORM.map((n) => n.id), ['Facebook', 'TikTok', 'YouTube', 'Instagram'])
  assert.equal(new Set(PLATFORM.map((n) => n.x)).size, 1)
  assert.equal(tataSaluran().belum.length, 3)
  const { sambung, belum } = tataSaluran(['TikTok'])
  assert.deepEqual([sambung.map((n) => n.id), belum.map((n) => n.id)], [['TikTok'], ['Facebook', 'YouTube']])
  PLATFORM.forEach((n, i) => {
    const k = kotakLabel(n), bawahnya = PLATFORM[i + 1]
    assert.ok(n.y - R - 7 >= ISI.y - 1 && k.y1 <= ISI.y + ISI.h && k.x1 <= ISI.x + ISI.w, `${n.id} di luar isi panggung`)
    if (bawahnya) assert.ok(bawahnya.y - R - 7 > k.y1, `label ${n.id} menimpa bulatan ${bawahnya.id}`)
  })
})

test('satu garis per platform: berpangkal sama, tidak bersilangan, tidak menembus platform lain', () => {
  for (const jumlah of [1, 2, 6, 7]) {
    const garis = PLATFORM.map((n) => kurva(garisPlatform(n, jumlah)))
    garis.forEach((g, i) => {
      assert.deepEqual(g[0], garis[0][0])
      assert.deepEqual(g.at(-1), [PLATFORM[i].x - R - 9, PLATFORM[i].y])
      for (const m of PLATFORM) if (m !== PLATFORM[i]) assert.ok(g.every(([x, y]) => Math.hypot(x - m.x, y - m.y) > R + 5), `garis ${PLATFORM[i].id} menembus ${m.id}`)
      for (let j = i + 1; j < garis.length; j++)
        for (let a = 1; a < g.length - 1; a++)
          for (let b = 1; b < garis[j].length - 1; b++)
            assert.ok(!potong([g[a], g[a + 1]], [garis[j][b], garis[j][b + 1]]), `garis ${PLATFORM[i].id} bersilangan dengan ${PLATFORM[j].id}`)
    })
  }
})

test('kanal tersambung bermuara ke garis Sadewa tanpa menimpa label', () => {
  const induk = kurva(EDGES.find((e) => e.id === 'Instagram>Analis').p, 2000)
  for (const n of SALURAN) {
    const { muara, d } = garisSadewa(n), g = kurva(muara)
    assert.deepEqual(muara[0], [n.x, n.y])
    assert.ok(induk.some(([x, y]) => Math.hypot(x - muara[3][0], y - muara[3][1]) < 2), 'bertemu di garis Instagram → Sadewa')
    assert.ok(d.endsWith(`${simpul('Analis').x} ${simpul('Analis').y}`), 'berakhir di Sadewa')
    for (const m of PLATFORM) {
      const k = kotakLabel(m)
      assert.ok(!g.some(([x, y]) => x > k.x0 && x < k.x1 && y > k.y0 && y < k.y1), `${n.id} menimpa label ${m.id}`)
      if (m !== n) assert.ok(g.every(([x, y]) => Math.hypot(x - m.x, y - m.y) > R + 8), `${n.id} menembus ${m.id}`)
    }
    assert.ok(g.every(([x]) => x <= ISI.x + ISI.w), 'masih di dalam isi panggung')
  }
})

test('tokoh tidak berdesakan (bulatan + label punya ruang)', () => {
  for (let i = 0; i < NODES.length; i++)
    for (let j = i + 1; j < NODES.length; j++) {
      const a = NODES[i], b = NODES[j]
      assert.ok(Math.abs(a.x - b.x) >= 110 || Math.abs(a.y - b.y) >= 120, `${a.id} terlalu dekat ${b.id}`)
    }
})

test('pemetaan kunci log', () => {
  assert.deepEqual(simpulKejadian({ dari: 'Perencana', ke: 'Admin' }), ['Perencana', 'SetujuRencana'])
  assert.deepEqual(simpulKejadian({ dari: 'QA', ke: 'Admin' }), ['QA', 'SetujuTayang'])
  assert.equal(revisiKejadian({ dari: 'Admin', ke: 'Racik' }).id, 'SetujuTayang>Racik')
  assert.equal(revisiKejadian({ dari: 'Racik', ke: 'QA' }), null)
  assert.equal(alurKejadian({ dari: 'Dalang', ke: 'Kreatif' }), null)
})

test('serah terima: pengirim selesai, penerima bekerja, jejak tersimpan per konten', () => {
  const r = satu(awal(), ev('Kreatif', 'QA', 'T49-01 naskah & caption siap'))
  assert.equal(r.keadaan.tokoh.Kreatif, 'selesai')
  assert.equal(r.keadaan.tokoh.QA, 'bekerja')
  assert.deepEqual(r.keadaan.jejak['Kreatif>QA'], ['T49-01'])
  assert.deepEqual(r.efek.map((e) => e.jenis), ['partikel', 'kartu'])
  assert.equal(r.efek[1].teks, 'Naskah & caption selesai ditulis')
  assert.equal(r.efek[1].judul, 'T49-01 · 10.00')
})

test('log lama menulis naskah langsung ke Nakula: dibaca sebagai ke pemeriksaan naskah', () => {
  const r = satu(awal(), ev('Kreatif', 'Racik', 'T49-01 naskah & caption siap'))
  assert.deepEqual(Object.keys(r.keadaan.jejak), ['Kreatif>QA'])
})

test('naskah ditolak kembali ke Cepot lewat garis merah; naskah diterima Nakula saat video dibuat', () => {
  const tolak = satu(awal(), ev('QA', 'Kreatif', 'T49-01 ditolak QA naskah: klaim karangan'))
  assert.ok(tolak.efek.some((e) => e.jenis === 'revisi' && e.garis === 'QA>Kreatif'))
  const terima = satu(awal(), ev('Kreatif', 'Racik', 'T49-01 video: naskah diterima'))
  assert.deepEqual(terima.keadaan.jejak['Kreatif>Racik'], ['T49-01'])
  assert.equal(terima.efek.find((e) => e.jenis === 'kartu').teks, 'naskah diterima')
})

test('perintah Dalang menyalakan simpul tanpa garis', () => {
  const r = satu(awal(), ev('Dalang', 'Kreatif', 'dalang kreatif T49-01 dimulai'))
  assert.deepEqual(r.efek.map((e) => e.jenis), ['nyala', 'kartu'])
  assert.deepEqual(r.keadaan.jejak, {})
  assert.equal(r.keadaan.tokoh.Kreatif, 'bekerja')
})

test('render selesai: thumbnail terbang; lolos QA: momen + kartu persetujuan', () => {
  assert.ok(satu(awal(), ev('Racik', 'QA', 'T49-01 → Dirender')).efek.some((e) => e.jenis === 'terbang' && e.tugas === 'T49-01'))
  const k = gabung([ev('QA', 'Admin', 'T49-01 → Siap disetujui'), ev('QA', 'Admin', 'T49-01 lolos QA render (skor 5)')])
  assert.equal(k.length, 1)
  const r = langkah(awal(), k[0])
  assert.deepEqual(r.efek.filter((e) => e.jenis === 'momen').map((e) => e.teks), ['Lolos QA'])
  assert.ok(r.efek.some((e) => e.jenis === 'persetujuan'))
  assert.deepEqual(r.keadaan.menunggu, ['T49-01'])
  assert.equal(r.keadaan.tokoh.SetujuTayang, 'bekerja')
})

test('lolos QA naskah tidak dikirim ke gerbang tayang', () => {
  const r = satu(awal(), ev('QA', 'Admin', 'T49-01 lolos QA naskah (skor 5)'))
  assert.equal(r.keadaan.tokoh.SetujuTayang, 'belum')
  assert.ok(!r.efek.some((e) => e.jenis === 'partikel'))
})

test('revisi, persetujuan tayang, dan slot', () => {
  let k = satu(awal(), ev('QA', 'Admin', 'T49-01 → Siap disetujui')).keadaan
  const rev = satu(k, ev('Admin', 'Racik', 'T49-01 → Revisi edit'))
  assert.ok(rev.efek.some((e) => e.jenis === 'revisi' && e.garis === 'SetujuTayang>Racik'))
  assert.deepEqual(rev.keadaan.menunggu, [])
  k = satu(k, ev('Admin', 'Unggah', 'T49-01 → Terjadwal')).keadaan
  assert.equal(k.slot['T49-01'], 'terjadwal')
  const tayang = satu(k, ev('Unggah', 'Instagram', 'T49-01 → Tayang'))
  assert.equal(tayang.keadaan.slot['T49-01'], 'tayang')
  assert.ok(tayang.efek.some((e) => e.jenis === 'momen' && e.teks === 'Tayang' && e.slot === 'T49-01'))
})

test('kalimat untuk kejadian pekerja otomatis', () => {
  assert.equal(kalimat('T49-06 revisi: Merender video'), 'Merender video')
  assert.equal(kalimat('T49-06 revisi: gagal'), 'Revisi otomatis gagal')
  assert.equal(kalimat('T50-02 video: Claude menulis video'), 'Claude menulis video')
  assert.equal(kalimat('T50-02 video: gagal'), 'Pembuatan video gagal')
  assert.equal(kalimat('rencana 2026-W50: Menulis ulang rencana'), 'Menulis ulang rencana')
  assert.equal(kalimat('T50-02: pekerjaan gagal'), 'Pekerjaan gagal')
})

test('ditarik dari jadwal: slot tayang dilepas', () => {
  const k = satu(awal(), ev('Admin', 'Unggah', 'T49-01 → Terjadwal')).keadaan
  assert.deepEqual(satu(k, ev('Admin', 'Racik', 'T49-01 → Revisi edit')).keadaan.slot, {})
  assert.deepEqual(satu(k, ev('Admin', 'Admin', 'T49-01 → Dibatalkan')).keadaan.slot, {})
})

test('rencana: tujuh konten satu detik jadi satu ketukan', () => {
  const k = gabung(Array.from({ length: 7 }, (_, i) => ev('Perencana', 'Admin', `T49-0${i + 1} masuk papan (x)`, `T49-0${i + 1}`)))
  assert.equal(k.length, 1)
  const r = langkah(awal(), k[0])
  assert.equal(r.keadaan.rencana.length, 7)
  assert.equal(r.efek.find((e) => e.jenis === 'kartu').judul, '7 konten · 10.00')
  assert.equal(r.efek.find((e) => e.jenis === 'momen').teks, 'Rencana minggu ini siap')
  assert.deepEqual(istirahat(r.keadaan).tokoh.SetujuRencana, 'bekerja')
})

test('kalimat manusia untuk baris log nyata', () => {
  assert.equal(kalimat('T49-02 ditolak QA render: klaim tak terverifikasi: motor yang prima'), 'Video dikembalikan: ada klaim tanpa dasar')
  assert.equal(kalimat('dalang qa T49-06 dimulai'), 'Memeriksa fakta dan aturan brand')
  assert.equal(kalimat('T49-03: merender video 20 dtk (Remotion)'), 'Merender video')
})

test('Sadewa membaca Insights: kalimat dan jalur Instagram → Sadewa', () => {
  assert.equal(kalimat('T49-01 insights dibaca'), 'Insights dibaca')
  const r = satu(awal(), ev('Instagram', 'Analis', 'T49-01 insights dibaca'))
  assert.ok(r.efek.some((e) => e.jenis === 'partikel' && e.garis === 'Instagram>Analis'))
  assert.equal(r.keadaan.tokoh.Analis, 'bekerja')
})

test('konten gambar tidak disebut video', () => {
  assert.equal(kalimat('T49-03 lolos QA render (skor 5)', true), 'Gambar lolos pemeriksaan, skor 5')
  assert.equal(kalimat('T49-03 ditolak QA render: klaim tak terverifikasi', true), 'Gambar dikembalikan: ada klaim tanpa dasar')
  assert.equal(kalimat('T49-03 → Siap diedit', true), 'Bahan siap digambar')
  assert.equal(kalimat('T49-03 → Dianalisis', true), 'Menyiapkan bahan gambar')
  assert.equal(kalimat('T49-03 → Dirender', true), 'Gambar jadi, dikirim untuk diperiksa')
  assert.equal(kalimat('T49-03 lolos QA naskah (skor 5)', true), 'Naskah lolos pemeriksaan, skor 5')
  assert.equal(kalimat('T49-03 → Siap disetujui', true), 'Menunggu keputusan Anda')
  assert.equal(kalimat('T49-03 gambar: Claude mendesain', true), 'Claude mendesain')
  assert.equal(kalimat('T49-03 gambar: gagal', true), 'Pembuatan gambar gagal')
  assert.equal(kalimat('T49-03: memotret desain gambar', true), 'Memotret desain')
  const kartu = satu(awal(), { ...ev('QA', 'Admin', 'T49-01 lolos QA render (skor 5)'), gambar: true }).efek.find((e) => e.jenis === 'kartu')
  assert.equal(kartu.teks, 'Gambar lolos pemeriksaan, skor 5')
})

test('putar ulang log nyata: ±60 detik pada 16× dan tiap baris punya kalimat', (t) => {
  const f = new URL('../../../../../data/logs/events.jsonl', import.meta.url)
  if (!existsSync(f)) return t.skip('log tidak ada')
  const semuaMinggu = readFileSync(f, 'utf-8').split('\n').filter(Boolean).map((x) => JSON.parse(x))
  const minggu = semuaMinggu.map((e) => e.minggu).filter(Boolean).sort().at(-1)
  if (!minggu) return t.skip('log belum memuat satu minggu pun')
  const semua = semuaMinggu.filter((e) => e.minggu === minggu || e.id_tugas?.startsWith(`T${minggu.slice(-2)}-`))
  const k = gabung(semua), j = jadwal(k)
  assert.equal(j.total, TOTAL_1X)
  assert.equal(j.total / 16, DETIK_16X)
  assert.equal(sudahLewat(j, 0), 1)
  assert.equal(sudahLewat(j, j.total), k.length)
  const akhir = pada(k, k.length)
  assert.equal(akhir.menunggu.length > 0, akhir.tokoh.SetujuTayang === 'bekerja')
  for (const e of semua) assert.doesNotMatch(kalimat(e.aksi), /^dalang |→/, e.aksi)
})

test('kamera: layar sangat lebar (zoom browser 25%) tidak memperbesar panggung melebihi batas', () => {
  for (const [lebar, tinggi] of [[7668, 960], [7668, 3951], [3840, 2100]]) {
    const penuh = seluruh(lebar / tinggi, lebar), dekat = ikuti({ simpul: 'Racik', dari: null, tugas: '' }, lebar / tinggi, undefined, lebar)
    assert.ok(lebar / penuh.w <= 1.15 + 1e-9, `penuh ${lebar}x${tinggi}`)
    assert.ok(lebar / dekat.w <= 1.15 * ZOOM_IKUTI + 1e-9, `ikuti ${lebar}x${tinggi}`)
  }
  assert.deepEqual(seluruh(1280 / 720, 1280), seluruh(1280 / 720))     // ukuran biasa tidak terpengaruh
})

test('kamera: penuh saat diam, zoom 1,6× saat mengikuti', () => {
  const penuh = seluruh(16 / 9)
  assert.deepEqual(ikuti(null, 16 / 9), penuh)
  const dekat = ikuti({ simpul: 'Racik', dari: null, tugas: '' }, 16 / 9)
  assert.ok(Math.abs(penuh.w / dekat.w - ZOOM_IKUTI) < 1e-9)
  assert.ok(Math.abs(dekat.w / dekat.h - 16 / 9) < 1e-9)
})
