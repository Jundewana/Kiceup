// Tombol menyusun jadwal seminggu: riset tren, lalu rencana yang menunggu persetujuan.
import React, { useEffect, useRef, useState } from 'react'
import { minta } from './Arsip.jsx'

export default function SusunMinggu({ selesai, buka }) {
  const ref = useRef(null)
  useEffect(() => {                                   // diminta dari Giliran Anda atau Panduan
    if (!buka || !ref.current) return
    ref.current.open = true
    ref.current.scrollIntoView({ block: 'center' })
    ref.current.querySelector('select')?.focus({ preventScroll: true })
  }, [buka])
  const [kapan, setKapan] = useState('depan')
  const [galat, setGalat] = useState('')
  const [pesan, setPesan] = useState('')
  const [sibuk, setSibuk] = useState(false)
  const kirim = async (e) => {
    e.preventDefault()
    setSibuk(true); setGalat(''); setPesan('')
    const r = await minta('/api/kerja', { jenis: 'minggu', minggu: kapan })
    setSibuk(false)
    if (r.galat) { setGalat(r.galat); return }
    setPesan(`Minggu ${r.data.sasaran} sedang disusun. Rencananya muncul di sini untuk Anda setujui.`)
    selesai?.()
  }
  return (
    <details className="kelola" ref={ref}>
      <summary>Susun jadwal seminggu</summary>
      <form className="susun-minggu" onSubmit={kirim}>
        <label>Untuk <select value={kapan} onChange={(e) => setKapan(e.target.value)}><option value="depan">minggu depan</option><option value="ini">minggu ini</option></select></label>
        <button type="submit" className="tombol" disabled={sibuk}>Susun jadwal</button>
        <p className="meta">Claude meriset tren lalu mengusulkan 5 sampai 7 konten. Memakai kuota Claude Anda dan bisa makan waktu lama. Tidak ada yang dibuat sebelum Anda setujui.</p>
        {pesan && <p role="status">{pesan}</p>}
        {galat && <p className="galat" role="alert">{galat}</p>}
      </form>
    </details>
  )
}
