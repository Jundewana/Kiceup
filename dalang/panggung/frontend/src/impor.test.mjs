// Vite tidak menolak komponen yang dipakai tanpa di-import: build lolos, lalu seluruh halaman kosong saat dirender.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const src = fileURLToPath(new URL('.', import.meta.url))

test('setiap komponen JSX yang dipakai sudah di-import atau didefinisikan di berkasnya', () => {
  const kurang = []
  for (const berkas of readdirSync(src, { recursive: true }).filter((b) => b.endsWith('.jsx'))) {
    const isi = readFileSync(src + berkas, 'utf8')
    const ada = new Set()
    for (const [, daftar] of isi.matchAll(/^import\s+([^'"]+?)\s+from\s/gm)) daftar.match(/\w+/g).forEach((n) => ada.add(n))
    for (const [, nama] of isi.matchAll(/\b(?:function|const|class)\s+([A-Z]\w*)/g)) ada.add(nama)
    for (const [, nama] of isi.matchAll(/<([A-Z]\w*)/g)) if (!ada.has(nama)) kurang.push(`${berkas}: ${nama}`)
  }
  assert.deepEqual([...new Set(kurang)], [])
})
