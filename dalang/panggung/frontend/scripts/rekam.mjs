// Verifikasi Panggung: putar ulang minggu W49 pada 16×, rekam video, screenshot tiap 3 detik ke docs/ui-ref/hasil/.
// Pakai: jalankan `dalang panggung --port 8766`, lalu `npm run rekam -- http://localhost:8766 [label]`. Memakai Chrome terpasang.
import { mkdirSync, readdirSync, renameSync, rmSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const dasar = process.argv[2] || 'http://localhost:8766'
const label = process.argv[3] || ''
const akar = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../..')
const keluar = path.join(akar, 'docs', 'ui-ref', 'hasil', label)
mkdirSync(keluar, { recursive: true })
for (const f of readdirSync(keluar)) if (/^(ulang_|live_|video)/.test(f)) rmSync(path.join(keluar, f), { force: true })

const browser = await chromium.launch({ channel: 'chrome' })
const ukuran = { width: 1280, height: 720 }
const konteks = await browser.newContext({ viewport: ukuran, recordVideo: { dir: keluar, size: ukuran } })
const page = await konteks.newPage()
const galat = []
page.on('pageerror', (e) => galat.push(e.message))
page.on('console', (m) => m.type() === 'error' && galat.push(m.text()))

await page.goto(`${dasar}/?tampil=panggung&mode=ulang&kecepatan=16&otomatis=1&minggu=2026-W49`)
await page.waitForSelector('.panggung[data-jalan="1"]', { timeout: 30000 })
const mulai = Date.now()
const catatan = []
for (let i = 0; ; i++) {
  const sisa = mulai + i * 3000 - Date.now()
  if (sisa > 0) await page.waitForTimeout(sisa)
  const k = await page.evaluate(() => {
    const p = document.querySelector('.panggung')
    return {
      ketukan: +p.dataset.ketukan, jumlah: +p.dataset.jumlah, jalan: p.dataset.jalan === '1',
      aktif: [...p.querySelectorAll('.simpul.aktif')].map((x) => x.dataset.simpul),
      jejak: p.querySelectorAll('[data-jejak]').length, partikel: p.querySelectorAll('.partikel').length,
      thumb: p.querySelectorAll('.thumb-terbang').length, kartu: p.querySelector('.kartu-teks')?.textContent || '',
      momen: p.querySelector('.momen-teks')?.textContent || '', setuju: !!p.querySelector('.persetujuan'),
      viewBox: p.querySelector('svg.dunia').getAttribute('viewBox').split(' ').map((v) => Math.round(+v)).join(' '),
    }
  })
  const nama = `ulang_${String(i).padStart(2, '0')}.png`
  await page.screenshot({ path: path.join(keluar, nama) })
  catatan.push({ detik: Math.round((Date.now() - mulai) / 100) / 10, nama, ...k })
  if (!k.jalan && k.ketukan === k.jumlah) break
  if (i > 40) break
}
const lamaPutar = (Date.now() - mulai) / 1000
await page.waitForTimeout(4500)
await page.screenshot({ path: path.join(keluar, 'ulang_akhir.png') })
const video = page.video()
await konteks.close()
renameSync(await video.path(), path.join(keluar, 'video_16x.webm'))
await browser.close()

for (const c of catatan) console.log(JSON.stringify(c))
console.log(`putar ulang selesai dalam ${lamaPutar.toFixed(1)} dtk; ${catatan.length} screenshot di ${keluar}`)
console.log('galat browser:', galat.length ? galat.slice(0, 5).join(' | ') : 'tidak ada')
