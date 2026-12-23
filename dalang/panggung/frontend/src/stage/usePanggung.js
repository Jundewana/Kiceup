// Penggerak panggung: menyuapkan ketukan ke mesin (engine.ts) untuk mode Live atau Putar ulang, dan mengatur umur efek.
import { useCallback, useEffect, useRef, useState } from 'react'
import { awal, gabung, istirahat, jadwal, langkah, pada, sudahLewat } from './engine.ts'

const JEDA_LIVE = 1300       // jeda antar ketukan live yang datang beruntun
const DIAM_LIVE = 7000       // setelah sepi selama ini: zoom keluar, tidak ada yang "bekerja"

const kosong = { kartu: null, momen: null, revisi: [], nyala: [], persetujuan: null }

export default function usePanggung({ mode, minggu, kecepatan, otomatis, lapis, daftarkan }) {
  const [keadaan, setKeadaan] = useState(awal)
  const [efek, setEfek] = useState(kosong)
  const [ulang, setUlang] = useState({ pos: 0, total: 0, jalan: false, n: 0, jumlah: 0 })
  const r = useRef({ keadaan: awal(), ketukan: [], jadwal: null, pos: 0, n: 0, jalan: false, antre: [], tampung: [], sibuk: false })
  const jam = useRef({})
  const laju = useRef(kecepatan)
  laju.current = kecepatan

  const atur = (kunci, fn, ms) => { clearTimeout(jam.current[kunci]); jam.current[kunci] = setTimeout(fn, ms) }
  const simpan = (k) => { r.current.keadaan = k; setKeadaan(k) }
  const bersih = () => {
    Object.values(jam.current).forEach(clearTimeout); jam.current = {}
    setEfek(kosong); lapis.current?.bersihkan()
  }

  // Jalankan efek satu ketukan. `ringkas` = putar ulang cepat: umur kartu dipendekkan.
  const jalankan = useCallback((daftar, ringkas) => {
    const f = ringkas ? 0.55 : 1
    for (const x of daftar) {
      if (x.jenis === 'partikel') lapis.current?.partikel(x.garis, daftar.some((y) => y.jenis === 'revisi' && y.garis === x.garis))
      else if (x.jenis === 'terbang') lapis.current?.terbang(x.garis, x.tugas)
      else if (x.jenis === 'revisi') {
        setEfek((e) => ({ ...e, revisi: [...e.revisi.filter((g) => g !== x.garis), x.garis] }))
        atur(`rev-${x.garis}`, () => setEfek((e) => ({ ...e, revisi: e.revisi.filter((g) => g !== x.garis) })), 3000)
      } else if (x.jenis === 'nyala') {
        setEfek((e) => ({ ...e, nyala: [x.simpul] }))
        atur('nyala', () => setEfek((e) => ({ ...e, nyala: [] })), 1600)
      } else if (x.jenis === 'kartu') {
        setEfek((e) => ({ ...e, kartu: { ...x, kunci: `${x.simpul}-${x.judul}-${x.teks}` } }))
        atur('kartu', () => setEfek((e) => ({ ...e, kartu: null })), 9000 * f)
      } else if (x.jenis === 'momen') {
        setEfek((e) => ({ ...e, momen: { ...x, kunci: `${x.simpul}-${x.label}-${x.teks}` } }))
        atur('momen', () => setEfek((e) => ({ ...e, momen: null })), 4200 * f)
      } else if (x.jenis === 'persetujuan') {
        atur('buka-setuju', () => {
          setEfek((e) => ({ ...e, momen: null, persetujuan: { gerbang: 'SetujuTayang', tugas: x.tugas } }))
          if (ringkas) atur('setuju', () => setEfek((e) => ({ ...e, persetujuan: null })), 2600)
        }, ringkas ? 350 : 1500)
      }
    }
  }, [lapis])

  // ---------- Live ----------
  const berikut = useCallback(() => {
    const s = r.current
    const k = s.antre.shift()
    if (!k) {
      s.sibuk = false
      atur('diam', () => { simpan(istirahat(r.current.keadaan)); setEfek((e) => ({ ...e, kartu: null, momen: null })) }, DIAM_LIVE)
      return
    }
    s.sibuk = true
    clearTimeout(jam.current.diam)
    const h = langkah(s.keadaan, k)
    simpan(h.keadaan); jalankan(h.efek, false)
    atur('antre', berikut, JEDA_LIVE)
  }, [jalankan])

  useEffect(() => {
    if (mode !== 'live' || !minggu) return undefined
    const s = r.current
    let batal = false
    bersih(); Object.assign(s, { antre: [], tampung: [], sibuk: false }); simpan(awal())
    setUlang({ pos: 0, total: 0, jalan: false, n: 0, jumlah: 0 })
    fetch(`/api/kejadian?minggu=${minggu}`).then((x) => x.json()).then((ev) => {
      if (batal) return
      const k = gabung(ev)
      simpan(istirahat(pada(k, k.length)))
    }).catch(() => {})
    daftarkan((e) => {
      s.tampung.push(e)
      atur('tampung', () => {
        s.antre.push(...gabung(s.tampung.splice(0)))
        if (!s.sibuk) berikut()
      }, 600)
    })
    return () => { batal = true; daftarkan(null); bersih() }
  }, [mode, minggu])  // eslint-disable-line react-hooks/exhaustive-deps

  // ---------- Putar ulang ----------
  const gambarUlang = () => {
    const s = r.current
    setUlang({ pos: s.pos, total: s.jadwal?.total || 0, jalan: s.jalan, n: s.n, jumlah: s.ketukan.length })
  }
  const setJalan = useCallback((jalan) => {
    const s = r.current
    if (!s.jadwal) return
    if (jalan && s.pos >= s.jadwal.total) { s.pos = 0; s.n = 0; bersih(); simpan(awal()) }
    s.jalan = jalan
    gambarUlang()
  }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  const geser = useCallback((pos) => {
    const s = r.current
    if (!s.jadwal) return
    s.pos = pos
    s.n = pos <= 0 ? 0 : sudahLewat(s.jadwal, pos)
    bersih()
    if (s.n) {
      const h = langkah(pada(s.ketukan, s.n - 1), s.ketukan[s.n - 1])
      simpan(h.keadaan); jalankan(h.efek, laju.current > 4)
    } else simpan(awal())
    gambarUlang()
  }, [jalankan])  // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (mode !== 'ulang' || !minggu) return undefined
    const s = r.current
    let batal = false, bingkai = 0, lalu = 0, tampil = 0
    bersih(); Object.assign(s, { ketukan: [], jadwal: null, pos: 0, n: 0, jalan: false }); simpan(awal()); gambarUlang()
    fetch(`/api/kejadian?minggu=${minggu}`).then((x) => x.json()).then((ev) => {
      if (batal) return
      s.ketukan = gabung(ev); s.jadwal = jadwal(s.ketukan); gambarUlang()
      if (otomatis) atur('mulai', () => setJalan(true), 900)
    }).catch(() => {})
    const putar = (t) => {
      const dt = lalu ? Math.min(0.25, (t - lalu) / 1000) : 0
      lalu = t
      if (s.jalan && s.jadwal) {
        s.pos = Math.min(s.jadwal.total, s.pos + dt * laju.current)
        const n = sudahLewat(s.jadwal, s.pos)
        while (s.n < n) {
          const h = langkah(s.keadaan, s.ketukan[s.n])
          s.n += 1
          s.keadaan = h.keadaan
          if (s.n === n) { setKeadaan(h.keadaan); jalankan(h.efek, laju.current > 4) }
        }
        if (s.pos >= s.jadwal.total) {
          s.jalan = false
          atur('tamat', () => { simpan(istirahat(r.current.keadaan)); setEfek(kosong) }, 2600)
        }
        if (t - tampil > 120 || !s.jalan) { tampil = t; gambarUlang() }
      }
      bingkai = requestAnimationFrame(putar)
    }
    bingkai = requestAnimationFrame(putar)
    return () => { batal = true; cancelAnimationFrame(bingkai); bersih() }
  }, [mode, minggu])  // eslint-disable-line react-hooks/exhaustive-deps

  const tutupPersetujuan = useCallback(() => setEfek((e) => ({ ...e, persetujuan: null })), [])
  const bukaPersetujuan = useCallback((gerbang, tugas) => setEfek((e) => ({ ...e, momen: null, persetujuan: { gerbang, tugas } })), [])

  return { keadaan, efek, ulang, setJalan, geser, tutupPersetujuan, bukaPersetujuan }
}
