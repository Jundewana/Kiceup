// Memotret desain gambar sebuah tugas dengan Chrome: racik/desain/tugas/<ID>/halaman_NN.html → racik/output/<ID>/gambar_NN.jpg
// (1080×1350), lembar kecil untuk ditinjau, dan laporan cacat tata letak (dinilai dalang/gambar.py).
// Pakai: node racik/desain/foto.mjs <ID> [akar-proyek]
//
// Halaman ditulis model AI, jadi dibuka lewat alamat semu yang hanya melayani folder desain, aset brand, dan foto berlisensi;
// permintaan lain (berkas lain maupun jaringan) diblokir dan dilaporkan.
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..')
const { chromium } = createRequire(path.join(REPO, 'dalang', 'panggung', 'frontend', 'package.json'))('playwright')

const LEBAR = 1080, TINGGI = 1350
const ASAL = 'http://desain.lokal/'
const BOLEH = ['racik/desain/', 'racik/assets/', 'footage/foto/']
const JENIS = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.json': 'application/json',
  '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.svg': 'image/svg+xml',
  '.ttf': 'font/ttf', '.otf': 'font/otf' }

const [, , id, akarArg] = process.argv
if (!/^T\d{2}-\d{2}$/.test(id || '')) { console.error('ID tugas tidak valid'); process.exit(2) }
const akar = path.resolve(akarArg || REPO)
const folder = path.join(akar, 'racik', 'desain', 'tugas', id)
const keluaran = path.join(akar, 'racik', 'output', id)
const kerja = path.join(akar, 'racik', 'work', id)
const halaman = existsSync(folder) ? readdirSync(folder).filter((f) => /^halaman_\d{2}\.html$/.test(f)).sort() : []
if (!halaman.length) { console.error(`Belum ada halaman_NN.html di ${folder}`); process.exit(1) }

mkdirSync(keluaran, { recursive: true })
mkdirSync(kerja, { recursive: true })
for (const f of readdirSync(keluaran)) if (/^gambar_\d{2}\.jpg$/.test(f)) rmSync(path.join(keluaran, f))

const browser = await chromium.launch({ channel: 'chrome' }).catch(() => chromium.launch())
const konteks = await browser.newContext({ viewport: { width: LEBAR, height: TINGGI }, deviceScaleFactor: 1, serviceWorkers: 'block' })
let catatan = { diblokir: [], rusak: [] }
await konteks.route('**/*', (rute) => {
  const url = rute.request().url()
  if (url.startsWith('data:')) return rute.continue()
  const rel = url.startsWith(ASAL) ? decodeURIComponent(url.slice(ASAL.length).split(/[?#]/)[0]) : null
  const berkas = rel === null ? null : path.resolve(akar, rel)
  const bersih = berkas && path.relative(akar, berkas).split(path.sep).join('/')
  if (!bersih || !BOLEH.some((p) => bersih.startsWith(p))) {
    catatan.diblokir.push(rel ?? url)
    return rute.abort()
  }
  if (!existsSync(berkas)) {
    catatan.rusak.push(bersih)
    return rute.fulfill({ status: 404, body: '' })
  }
  return rute.fulfill({ status: 200, contentType: JENIS[path.extname(berkas).toLowerCase()] || 'application/octet-stream', body: readFileSync(berkas) })
})

const laporan = []
const hasil = []
try {
  for (const [i, nama] of halaman.entries()) {
    catatan = { diblokir: [], rusak: [] }
    const page = await konteks.newPage()
    const galat = []
    page.on('pageerror', (e) => galat.push(e.message))
    await page.goto(`${ASAL}racik/desain/tugas/${id}/${nama}`, { waitUntil: 'networkidle', timeout: 30000 })
    await page.evaluate(() => document.fonts.ready)
    if (await page.locator('script[src$="dasar.js"]').count()) {
      await page.waitForFunction(() => document.body.dataset.siap === '1', null, { timeout: 15000 })
        .catch(() => galat.push('dasar.js tidak selesai (periksa elemen data-pas)'))
    }
    // Pita logo ditempel PROGRAM (dalang/identitas.py), bukan oleh model: posisi dan ukurannya selalu sama. Ditempel sebelum
    // pemeriksaan, jadi teks desain yang menabraknya terlaporkan bertumpuk.
    if (existsSync(path.join(kerja, 'pita.html'))) {
      await page.evaluate((h) => document.body.insertAdjacentHTML('beforeend', h), readFileSync(path.join(kerja, 'pita.html'), 'utf-8'))
      await page.evaluate(() => Promise.all([...document.images].map((g) => g.decode().catch(() => {}))))
      await page.evaluate(() => document.fonts.ready)
    }
    await page.waitForTimeout(300)
    const cek = await page.evaluate(([lebar, tinggi]) => {
      const rapi = (s) => (s || '').replace(/\s+/g, ' ').trim()
      const berteks = [...document.body.querySelectorAll('*')].filter((e) => !e.closest('script,style,defs,title,desc')
        && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()))
      const teks = [], luar = [], terpotong = []
      // Teks SVG (sering miring): tiap huruf diperiksa dari garis dasar sampai tinggi kapital. Kotak tegak teks miring jauh
      // lebih besar daripada hurufnya, begitu pula ruang atas dan bawah barisnya.
      const svgKeluar = (e) => {
        const t = e.closest('text') || e
        const m = t.getScreenCTM()
        for (let i = 0; i < t.getNumberOfChars(); i++) {
          const kapital = parseFloat(getComputedStyle(e).fontSize) * 0.72
          for (const q of [t.getStartPositionOfChar(i), t.getEndPositionOfChar(i)]) {
            for (const y of [q.y, q.y - kapital]) {
              const p = new DOMPoint(q.x, y).matrixTransform(m)
              if (p.x < -3 || p.y < -3 || p.x > lebar + 3 || p.y > tinggi + 3) return true
            }
          }
        }
        return false
      }
      // Kotak tinta teks HTML: lebar dari isi teks (teks nowrap yang melimpah tetap terukur), tinggi dari bentuk hurufnya
      // (kotak font jauh lebih tinggi daripada huruf, apalagi pada judul besar dengan baris rapat).
      const kanvas = document.createElement('canvas').getContext('2d')
      const kotakTinta = (e) => {
        const jangkauan = document.createRange()
        jangkauan.selectNodeContents(e)
        const r = jangkauan.getBoundingClientRect(), g = getComputedStyle(e)
        kanvas.font = `${g.fontStyle} ${g.fontWeight} ${g.fontSize} ${g.fontFamily}`
        const m = kanvas.measureText(e.innerText || e.textContent)
        const skala = e.offsetHeight ? e.getBoundingClientRect().height / e.offsetHeight : 1     // huruf yang diregangkan
        return { left: r.left, right: r.right, width: r.width, height: r.height,
          top: r.top + Math.max(0, m.fontBoundingBoxAscent - m.actualBoundingBoxAscent) * skala,
          bottom: r.bottom - Math.max(0, m.fontBoundingBoxDescent - m.actualBoundingBoxDescent) * skala }
      }
      // Teks yang miring atau diputar (transform) dilewati pada pemeriksaan bertumpuk: kotak tegaknya jauh lebih besar daripada hurufnya.
      const miring = (e) => { for (let a = e; a && a !== document.documentElement; a = a.parentElement) if (getComputedStyle(a).transform !== 'none') return true; return false }
      const kotak = []
      for (const e of berteks) {
        const isi = rapi(e instanceof HTMLElement ? e.innerText : e.textContent)
        if (!isi) continue
        teks.push(isi)
        const r = e instanceof SVGElement ? e.getBoundingClientRect() : kotakTinta(e)
        if (!r.width || !r.height) continue
        if (!(e instanceof SVGElement) && !miring(e)) kotak.push({ isi: isi.slice(0, 40), e, r })
        const keluar = e instanceof SVGElement ? svgKeluar(e)
          : r.left < -3 || r.top < -3 || r.right > lebar + 3 || r.bottom > tinggi + 3
        if (keluar) luar.push(isi.slice(0, 60))
        for (let a = e instanceof SVGElement ? null : e; a && a !== document.body; a = a.parentElement) {
          if (!/hidden|clip/.test(getComputedStyle(a).overflow)) continue
          const k = a.getBoundingClientRect()
          if (r.left < k.left - 4 || r.right > k.right + 4 || r.top < k.top - 6 || r.bottom > k.bottom + 6) {
            terpotong.push(isi.slice(0, 60))
            break
          }
        }
      }
      // Teks yang menabrak teks lain, atau menimpa logo/gambar kecil (cap air, logo, akun): hurufnya jadi tidak terbaca.
      const tindih = (a, b) => { const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top); return w > 0 && h > 0 ? w * h : 0 }
      const luas = (k) => Math.max(1, (k.right - k.left) * (k.bottom - k.top))
      const bertumpuk = []
      for (let i = 0; i < kotak.length; i++) {
        for (let j = i + 1; j < kotak.length; j++) {
          if (kotak[i].e.contains(kotak[j].e) || kotak[j].e.contains(kotak[i].e)) continue
          if (tindih(kotak[i].r, kotak[j].r) > 0.2 * Math.min(luas(kotak[i].r), luas(kotak[j].r))) bertumpuk.push(`${kotak[i].isi} × ${kotak[j].isi}`)
        }
        for (const g of document.images) {
          const k = g.getBoundingClientRect()
          if (!k.width || k.width * k.height > 0.25 * lebar * tinggi || miring(g)) continue          // foto besar boleh ditimpa teks
          if (tindih(kotak[i].r, k) > 0.1 * luas(k)) bertumpuk.push(`${kotak[i].isi} × logo/gambar`)
        }
      }
      return { teks, luar, terpotong, bertumpuk: [...new Set(bertumpuk)].slice(0, 6),
        font_gagal: [...document.fonts].filter((f) => f.status === 'error').map((f) => f.family),
        rusak: [...document.images].filter((g) => !g.naturalWidth).map((g) => g.getAttribute('src') || '(img)') }
    }, [LEBAR, TINGGI])
    const gambar = `gambar_${String(i + 1).padStart(2, '0')}.jpg`
    const foto = await page.screenshot({ type: 'jpeg', quality: 95 })     // JPEG: satu-satunya format unggahan gambar Instagram
    writeFileSync(path.join(keluaran, gambar), foto)
    hasil.push(foto)
    laporan.push({ berkas: nama, gambar, teks: cek.teks, luar: cek.luar, terpotong: cek.terpotong, bertumpuk: cek.bertumpuk,
      rusak: [...new Set([...cek.rusak, ...catatan.rusak])], diblokir: [...new Set(catatan.diblokir)], font_gagal: cek.font_gagal, galat })
    await page.close()
  }

  // lembar tinjau: halaman berurutan, 384×480 px, empat per baris
  const lembar = await browser.newPage({ viewport: { width: Math.min(hasil.length, 4) * 396 + 12, height: 100 } })
  await lembar.setContent(`<body style="margin:0;padding:12px 0 0 12px;background:#808080;display:flex;flex-wrap:wrap;gap:12px">${
    hasil.map((f) => `<img width="384" height="480" src="data:image/jpeg;base64,${f.toString('base64')}">`).join('')}</body>`)
  writeFileSync(path.join(kerja, 'lembar_gambar.jpg'), await lembar.screenshot({ type: 'jpeg', quality: 85, fullPage: true }))
  writeFileSync(path.join(kerja, 'laporan_gambar.json'), JSON.stringify({ halaman: laporan }, null, 1))
  console.log(`${hasil.length} gambar di ${keluaran}\nLembar gambar: ${path.join(kerja, 'lembar_gambar.jpg')}`)
} finally {
  await browser.close()
}
