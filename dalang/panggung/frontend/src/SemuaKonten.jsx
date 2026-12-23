// Halaman Semua konten: setiap konten dari setiap minggu, disaring menurut status, format, dan pilar. Klik ubin = rincian.
import React from 'react'
import { Ubin, namaFormat } from './Jadwal.jsx'
import { KELOMPOK, jumlahKelompok, perMinggu, rentangMinggu, saring } from './konten.ts'

export const SARINGAN_AWAL = { kelompok: 'semua', format: '', pilar: '' }
const judul = (s) => s[0].toUpperCase() + s.slice(1)

function Pilihan({ label, semua, nilai, daftar, nama, ubah }) {
  return (
    <label>{label}
      <select value={nilai} onChange={(e) => ubah(e.target.value)}>
        <option value="">{semua}</option>
        {daftar.map((x) => <option key={x} value={x}>{nama(x)}</option>)}
      </select>
    </label>
  )
}

export default function SemuaKonten({ data, galat, saringan, setSaringan, kilat, buka, kerja }) {
  if (!data) return <main className="semua container"><p className="meta" role="status">{galat || 'Memuat konten'}</p></main>

  const jumlah = jumlahKelompok(data.tugas, saringan)
  const minggu = perMinggu(saring(data.tugas, saringan))
  const ada = (kunci) => [...new Set(data.tugas.map((t) => t[kunci]))].sort()
  const atur = (kunci) => (nilai) => setSaringan((s) => ({ ...s, [kunci]: nilai }))

  return (
    <main className="semua container" aria-labelledby="j-semua">
      <h2 id="j-semua" className="visually-hidden">Semua konten</h2>
      {galat && <p className="catatan-kecil galat" role="alert">{galat}</p>}

      <div className="saringan">
        <div className="pilih" role="group" aria-label="Saring menurut status">
          {KELOMPOK.map((g) => (
            <button key={g.kunci} type="button" data-kelompok={g.kunci} className={jumlah[g.kunci] ? 'berisi' : ''}
              aria-pressed={saringan.kelompok === g.kunci} onClick={() => atur('kelompok')(g.kunci)}>
              {g.label} <span className="angka">{jumlah[g.kunci]}</span>
            </button>
          ))}
        </div>
        <Pilihan label="Format" semua="Semua format" nilai={saringan.format} daftar={ada('format')} nama={namaFormat} ubah={atur('format')} />
        <Pilihan label="Pilar" semua="Semua pilar" nilai={saringan.pilar} daftar={ada('pilar')} nama={judul} ubah={atur('pilar')} />
      </div>

      {minggu.map((m) => (
        <section key={m.minggu} className="sepekan" aria-labelledby={`m-${m.minggu}`}>
          <div className="judul-bagian">
            <h3 id={`m-${m.minggu}`}>{rentangMinggu(m.minggu)}</h3>
            <p className="meta">Minggu {m.minggu}, {m.tugas.length} konten</p>
          </div>
          <ol className="deret-ubin">
            {m.tugas.map((t) => <Ubin key={t.id} t={t} kerja={kerja(t)} kilat={kilat[t.id]} buka={buka} denganFormat />)}
          </ol>
        </section>
      ))}

      {!minggu.length && (data.tugas.length ? (
        <div className="kosong">
          <p>Tidak ada konten yang cocok dengan saringan ini.</p>
          <button type="button" className="tombol" onClick={() => setSaringan(SARINGAN_AWAL)}>Hapus saringan</button>
        </div>
      ) : <p className="meta">Belum ada konten. Minta lewat bot, misalnya “susun jadwal minggu depan”.</p>)}
    </main>
  )
}
