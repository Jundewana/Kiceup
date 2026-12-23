// Jadwal tayang minggu ini: satu ubin per konten (bingkai video asli), urut tanggal dan jam. Klik = rincian.
import React from 'react'
import { hariJadwal, nadaKonten } from './stage/inspektur.ts'
import { GradienInstagram, Logo } from './stage/logo.jsx'
import { menungguPembuka, thumbUrl } from './konten.ts'
import { rapikanPesan } from './pesan.ts'

export const namaFormat = (f) => ({ reels_broll: 'Reels', reels_bicara: 'Reels bicara', before_after: 'Before-after', story: 'Story', carousel: 'Carousel', poster: 'Poster' }[f] || f)
export const kalimatRevisi = (r) => {
  const kata = r.mode === 'buat' ? 'Video' : r.mode === 'gambar' ? 'Gambar' : 'Revisi'
  return r.status === 'bekerja' ? `${kata}: ${r.tahap}`
    : r.status === 'antre' ? (r.menunggu_kuota && r.pesan ? r.pesan : `${kata} menunggu giliran`) : `${kata} gagal: ${rapikanPesan(r.pesan)}`
}
const KEADAAN = { done: 'selesai', now: 'berikutnya', todo: 'belum', fail: 'gagal', na: 'tidak perlu' }

// Dipotong per kata di sini (bukan dengan CSS): tidak ada baris tersembunyi yang menimpa teks di bawahnya.
// 60 huruf muat dalam 3 baris pada ubin tersempit; judul lengkap ada di tooltip.
const ringkas = (s, maks = 60) => (s.length <= maks ? s : `${s.slice(0, s.lastIndexOf(' ', maks) > 30 ? s.lastIndexOf(' ', maks) : maks)}…`)

export const keadaanUnggah = (u) => (!u.terunggah ? 'belum' : u.privat ? 'privat' : 'tayang')
const ARTI_UNGGAH = { belum: 'belum diunggah', privat: 'terunggah, masih privat', tayang: 'terunggah' }

// Logo satu warna di luar panggung; warnanya mengikuti teks di sekitarnya.
export const IkonUnggah = ({ platform }) => (
  <svg className="ikon-unggah" viewBox="-10 -10 20 20" aria-hidden="true"><Logo id={platform} s={15} polos /></svg>
)

// Sudah terunggah di mana: satu cap per platform. Garis penuh = tayang, putus-putus = privat, tanpa bingkai = belum.
const Unggahan = ({ daftar }) => (
  <span className="ubin-unggah">
    {daftar.map((u) => {
      const k = keadaanUnggah(u), arti = `${u.platform}: ${ARTI_UNGGAH[k]}`
      return <span key={u.platform} className={k} title={arti} role="img" aria-label={arti}><IkonUnggah platform={u.platform} />{k}</span>
    })}
  </span>
)

// Satu konten sebagai ubin; dipakai Jadwal tayang dan halaman Semua konten. `denganFormat`: sebut formatnya.
export function Ubin({ t, kerja, kilat, buka, denganFormat }) {
  const status = t.revisi ? kalimatRevisi(t.revisi) : kerja || (menungguPembuka(t) ? 'Pilih pembuka' : t.status)
  const waktu = (t.jam || '').replace(':', '.')
  return (
    <li>
      <button type="button" className={`ubin nada-${kerja ? 'jalan' : nadaKonten(t)} ${kilat ? 'kilat' : ''} ${t.status === 'Dibatalkan' ? 'batal' : ''}`}
        onClick={() => buka(t.id)}>
        <span className="bingkai-video">
          {t.reel ? <img src={thumbUrl(t)} alt="" width="270" height="480" loading="lazy" />
            : t.gambar?.length ? <img src={t.gambar[0]} alt="" width="270" height="338" loading="lazy" />
            : <span>{namaFormat(t.format)}, belum ada gambar</span>}
        </span>
        <span className="ubin-waktu"><span>{hariJadwal(t.tanggal)}</span><span className="angka">{waktu}</span></span>
        <span className="ubin-judul" title={t.judul}>{ringkas(t.judul)}</span>
        <span className="ubin-id"><span className="angka">{t.id}</span>, {denganFormat ? `${namaFormat(t.format)}, ` : ''}{t.pilar}</span>
        <span className="ubin-status" title={status}>{status}</span>
        {t.unggahan && <Unggahan daftar={t.unggahan} />}
        <span className="garis-tahap" role="img" aria-label={t.tahap.map((s) => `${s.label} ${KEADAAN[s.state] || s.state}`).join(', ')}>
          {t.tahap.map((s) => <i key={s.kunci} className={`${s.state} ${s.kunci}`} title={`${s.label}: ${KEADAAN[s.state] || s.state}${s.info ? ` (${s.info})` : ''}`} />)}
        </span>
      </button>
    </li>
  )
}

const teksSusun = (s) => (s.status === 'gagal' ? 'Penyusunan jadwal gagal. Tekan Susun jadwal di bawah untuk mencoba lagi.'
  : 'Jadwal sedang disusun. Kontennya muncul di sini sesudah rencananya jadi.')

export default function Jadwal({ minggu, tugas, kerja, kilat, buka, muat, susun }) {
  const urut = [...tugas].sort((a, b) => `${a.tanggal} ${a.jam}`.localeCompare(`${b.tanggal} ${b.jam}`))
  return (
    <section className="jadwal" aria-labelledby="j-jadwal">
      <div className="judul-bagian">
        <h2 id="j-jadwal">Jadwal tayang</h2>
        {minggu && <p className="meta">Minggu {minggu}, {tugas.length} konten</p>}
      </div>
      {urut.length ? <ol className="deret-ubin">{urut.map((t) => <Ubin key={t.id} t={t} kerja={kerja(t)} kilat={kilat[t.id]} buka={buka} />)}</ol>
        : <p className="meta">{muat ? 'Memuat jadwal' : susun ? teksSusun(susun) :'Belum ada konten. Tekan Susun jadwal di bawah, atau tambah konten sendiri.'}</p>}
    </section>
  )
}
