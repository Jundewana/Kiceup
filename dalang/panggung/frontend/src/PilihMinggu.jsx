// Pemilih minggu di kepala halaman Panggung: ‹ sebelumnya, daftar semua minggu di papan, berikutnya ›.
import React from 'react'
import { tetangga } from './minggu.ts'

const Panah = ({ arah }) => (
  <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
    <path d={arah < 0 ? 'M10 3 L5 8 L10 13' : 'M6 3 L11 8 L6 13'} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)

// Satu baris per minggu; yang menunggu Anda disebut supaya tidak terlewat di minggu lain.
const label = (m) => `${m.minggu} · ${m.rentang.replace(/ \d{4}$/, '').replace(' sampai ', '–')}${m.disusun ? ' · belum jadi' : m.terbaru ? ' · terbaru' : ''}${m.menunggu ? ` · ${m.menunggu} menunggu Anda` : ''}`

export default function PilihMinggu({ daftar, aktif, pilih }) {
  if (daftar.length < 2) return daftar.length ? <p className="waktu-kepala">Minggu {daftar[0].minggu}</p> : null     // satu minggu saja: tak ada yang dipilih
  const lama = tetangga(daftar, aktif, -1), baru = tetangga(daftar, aktif, 1)
  return (
    <div className="pilih-minggu" role="group" aria-label="Minggu yang ditampilkan">
      <button type="button" className="panah" disabled={!lama} onClick={() => pilih(lama)} aria-label="Minggu sebelumnya"><Panah arah={-1} /></button>
      <label>
        <span className="visually-hidden">Minggu</span>
        <select value={aktif} onChange={(e) => pilih(e.target.value)}>
          {daftar.map((m) => <option key={m.minggu} value={m.minggu}>{label(m)}</option>)}
        </select>
      </label>
      <button type="button" className="panah" disabled={!baru} onClick={() => pilih(baru)} aria-label="Minggu berikutnya"><Panah arah={1} /></button>
    </div>
  )
}
