// Panel rincian satu tokoh: siapa, apa yang sedang dipegangnya (bisa diklik), dan lima kejadian terakhirnya.
import React, { useEffect, useRef, useState } from 'react'
import { motion } from 'motion/react'
import { rincianSimpul } from './inspektur.ts'
import TombolKerja from './TombolKerja.jsx'
import { aksiTersedia } from './nyata.ts'

export default function Inspektur({ id, papan, tugas, minggu, sampai, status, tutup, buka, sesudah, muncul }) {
  const [muat, setMuat] = useState({ keadaan: 'memuat', kejadian: [] })
  const judul = useRef(null)

  useEffect(() => {
    let batal = false
    setMuat((m) => ({ ...m, keadaan: 'memuat' }))
    fetch(`/api/kejadian?minggu=${minggu}`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(r.status))))
      .then((kejadian) => !batal && setMuat({ keadaan: 'siap', kejadian }))
      .catch(() => !batal && setMuat({ keadaan: 'galat', kejadian: [] }))
    return () => { batal = true }
  }, [id, minggu, tugas])

  useEffect(() => { judul.current?.focus() }, [id])
  useEffect(() => {
    const esc = (e) => e.key === 'Escape' && !document.querySelector('dialog[open]') && tutup()
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [tutup])

  // saat putar ulang, riwayat hanya sampai waktu yang sedang diputar
  const r = rincianSimpul(id, tugas, sampai ? muat.kejadian.filter((e) => e.ts <= sampai) : muat.kejadian, papan.tersambung)
  const aksi = sampai ? [] : aksiTersedia(papan, id)                     // putar ulang: tanpa tombol

  return (
    <div className="panel-samping">
      <motion.section className="inspektur" aria-label={`Rincian ${r.nama}`} {...muncul}>
        <header>
          <div>
            <h3 ref={judul} tabIndex={-1}>{r.nama}</h3>
            <p className="peran-tokoh">{r.peran}, {status.toLowerCase()}</p>
          </div>
          <button type="button" className="tutup-kartu" onClick={tutup} aria-label="Tutup rincian">×</button>
        </header>
        <p className="tentang">{r.tentang}</p>

        <h4>Yang dipegang</h4>
        {r.butir.length ? (
          <ul className="butir">
            {r.butir.map((b) => (
              <li key={b.id} className={`nada-${b.nada}`}>
                <button type="button" onClick={() => buka(b.id)} aria-label={`Buka ${b.id}: ${b.teks}`}><span className="angka">{b.id}</span><span>{b.teks}</span></button>
                {aksi.filter((a) => a.id === b.id).map((a) => <TombolKerja key={a.label} label={a.label.replace(` ${a.id}`, '')} kirim={a.kirim} selesai={sesudah} />)}
              </li>
            ))}
          </ul>
        ) : <p className="tentang">{r.kosong}</p>}
        {aksi.filter((a) => !r.butir.some((b) => b.id === a.id)).map((a) => <TombolKerja key={a.label} label={a.label} kirim={a.kirim} selesai={sesudah} />)}

        <h4>Kejadian terakhir</h4>
        {muat.keadaan === 'galat' ? <p className="tentang" role="alert">Riwayat tidak bisa dimuat. Pastikan server Panggung masih jalan.</p>
          : r.aktivitas.length ? (
            <ul className="riwayat">
              {r.aktivitas.map((a, i) => <li key={`${a.waktu}-${i}`}><time className="angka">{a.waktu}</time><span>{a.id ? `${a.id}: ` : ''}{a.teks}</span></li>)}
            </ul>
          ) : <p className="tentang">{muat.keadaan === 'memuat' ? 'Memuat riwayat' : 'Belum ada kejadian minggu ini.'}</p>}

        {r.perintah && <details className="teknis"><summary>Detail teknis</summary><code>{r.perintah}</code></details>}
      </motion.section>
    </div>
  )
}
