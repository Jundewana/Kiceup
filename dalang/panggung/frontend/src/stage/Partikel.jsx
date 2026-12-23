import React, { forwardRef, useEffect, useImperativeHandle, useRef } from 'react'
import { EDGES, titikKubik } from './topologi.ts'

const SVG = 'http://www.w3.org/2000/svg'
const LAMA = 1200            // ms satu perjalanan partikel
const LAMA_TERBANG = 1500    // ms thumbnail dari Nakula ke Yudistira
const halus = (t) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2)

const buat = (induk, tag, atribut) => {
  const el = document.createElementNS(SVG, tag)
  for (const [k, v] of Object.entries(atribut)) el.setAttribute(k, v)
  induk.appendChild(el)
  return el
}

// Lapisan animasi imperatif (requestAnimationFrame): 5 titik bercahaya berekor (di bawah tokoh), dan thumbnail video
// yang melayang di lapisan `atas`.
const Partikel = forwardRef(function Partikel({ diam, atas }, ref) {
  const induk = useRef(null)
  const terbang = useRef([])
  const bingkai = useRef(0)
  const kurang = useRef(diam)
  kurang.current = diam

  const putar = (kini) => {
    terbang.current = terbang.current.filter((f) => {
      const t = Math.max(0, (kini - f.mulai) / f.lama)
      if (t >= 1.25) { f.g.remove(); return false }
      f.gerak(t)
      return true
    })
    bingkai.current = terbang.current.length ? requestAnimationFrame(putar) : 0
  }
  const tambah = (f) => {
    terbang.current.push(f)
    if (!bingkai.current) bingkai.current = requestAnimationFrame(putar)
  }

  useImperativeHandle(ref, () => ({
    partikel(idGaris, merah) {
      const e = EDGES.find((x) => x.id === idGaris)
      if (!e || !induk.current || kurang.current) return       // gerak dikurangi: cukup garisnya memudar masuk
      const g = buat(induk.current, 'g', { class: `partikel ${merah ? 'merah' : ''}` })
      const ekor = Array.from({ length: 10 }, (_, i) => buat(g, 'path', { class: 'ekor', 'stroke-width': 4.5 - i * 0.36, 'stroke-opacity': 0.75 * (1 - i / 10) }))
      const titik = Array.from({ length: 5 }, (_, i) => buat(g, 'circle', { r: 5.2 - i * 0.8 }))
      tambah({
        g, mulai: performance.now(), lama: LAMA,
        gerak(t) {
          const kepala = halus(Math.min(1, t))
          const pudar = t > 1 ? Math.max(0, 1 - (t - 1) * 4) : 1
          titik.forEach((c, i) => {
            const [x, y] = titikKubik(e.p, Math.max(0, kepala - i * 0.055))
            c.setAttribute('cx', x); c.setAttribute('cy', y); c.setAttribute('opacity', (1 - i * 0.18) * pudar)
          })
          ekor.forEach((s, i) => {
            const a = titikKubik(e.p, Math.max(0, kepala - i * 0.028)), b = titikKubik(e.p, Math.max(0, kepala - (i + 1) * 0.028))
            s.setAttribute('d', `M${a[0]} ${a[1]}L${b[0]} ${b[1]}`); s.setAttribute('opacity', pudar)
          })
        },
      })
    },
    terbang(idGaris, tugas) {
      const e = EDGES.find((x) => x.id === idGaris)
      if (!e || !atas.current) return
      const g = buat(atas.current, 'g', { class: 'thumb-terbang' })
      buat(g, 'rect', { x: -33, y: -58, width: 66, height: 116, rx: 9, class: 'bingkai' })
      buat(g, 'image', { x: -30, y: -55, width: 60, height: 110, href: `/media/${tugas}/thumb.jpg`, preserveAspectRatio: 'xMidYMid slice' })
      tambah({
        g, mulai: performance.now(), lama: LAMA_TERBANG,
        gerak(t) {
          const p = kurang.current ? 1 : halus(Math.min(1, t))
          const [x, y] = titikKubik(e.p, p)
          // melengkung ke kiri-atas garis supaya tidak menimpa kartu di atas penerima
          const kiri = 96 * Math.sin((p * Math.PI) / 2)
          const naik = 34 + 62 * Math.sin(Math.PI * p * 0.8)
          const skala = 0.5 + 0.95 * Math.sin(Math.PI * Math.min(0.82, p * 0.9 + 0.04))
          g.setAttribute('transform', `translate(${x - kiri} ${y - naik}) scale(${skala})`)
          g.setAttribute('opacity', t > 1 ? Math.max(0, 1 - (t - 1) * 4) : Math.min(1, t * 6))
        },
      })
    },
    bersihkan() {
      terbang.current.forEach((f) => f.g.remove())
      terbang.current = []
    },
  }), [atas])

  useEffect(() => () => cancelAnimationFrame(bingkai.current), [])
  return <g ref={induk} className="lapis-partikel" aria-hidden="true" />
})
export default Partikel
