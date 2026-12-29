// Kepala semua halaman: tujuh menu. Halaman yang jarang dibuka dikelompokkan di Setelan dan Panduan, tampil sebagai tab di baris kedua.
import React from 'react'
import PilihMinggu from './PilihMinggu.jsx'
import galon from './assets/galon.svg'

const SETELAN = [['mulai', 'Mulai'], ['atur', 'Atur'], ['pelajaran', 'Pelajaran'], ['sambungan', 'Sambungan']]
const PANDUAN = [['panduan', 'Cara memakai'], ['tentang', 'Tentang']]
const MENU = [
  { ke: 'panggung', nama: 'Panggung' }, { ke: 'permintaan', nama: 'Permintaan baru' }, { ke: 'tren', nama: 'Tren' }, { ke: 'konten', nama: 'Semua konten' },
  { ke: 'laporan', nama: 'Laporan' }, { ke: 'mulai', nama: 'Setelan', tab: SETELAN }, { ke: 'panduan', nama: 'Panduan', tab: PANDUAN },
]
export const HALAMAN = [...new Set(MENU.flatMap((m) => [m.ke, ...(m.tab || []).map(([ke]) => ke)]))]

export default function Kepala({ halaman, menunggu, keadaan, nada, minggu }) {
  const di = (m) => m.ke === halaman || !!m.tab?.some(([ke]) => ke === halaman)
  const tab = MENU.find(di)?.tab
  return (
    <>
      <header className="kepala">
        <h1><img src={galon} alt="" width="28" height="28" />Panggung Dalang</h1>
        <nav className="halaman" aria-label="Halaman">
          {MENU.map((m) => (
            <a key={m.ke} href={`#${m.ke}`} aria-current={di(m) ? (m.tab ? 'true' : 'page') : undefined}>
              {m.nama}
              {m.ke === 'konten' && menunggu > 0 && <span className="lencana angka" title={`${menunggu} menunggu keputusan Anda`}>{menunggu}<span className="visually-hidden"> menunggu keputusan Anda</span></span>}
            </a>
          ))}
        </nav>
        {/* keadaan biasa tidak perlu diumumkan; yang tampil hanya pekerjaan yang jalan atau sambungan yang putus */}
        <p className={`keadaan ${nada}`} role="status">{nada ? keadaan : <span className="visually-hidden">{keadaan}</span>}</p>
        {minggu && <PilihMinggu {...minggu} />}
      </header>
      {tab && (
        <nav className="subhalaman" aria-label={MENU.find(di).nama}>
          {tab.map(([ke, nama]) => <a key={ke} href={`#${ke}`} aria-current={ke === halaman ? 'page' : undefined}>{nama}</a>)}
        </nav>
      )}
    </>
  )
}
