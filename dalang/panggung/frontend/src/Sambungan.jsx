// Halaman Sambungan: akun tempat video diunggah. YouTube bisa login dari sini; kanal ditampilkan dulu, baru disimpan.
import React, { useCallback, useEffect, useState } from 'react'
import { minta } from './Arsip.jsx'

const PRIVASI = { public: 'Publik', unlisted: 'Tidak terdaftar', private: 'Privat' }

export default function Sambungan({ nonaktif }) {
  const [s, setS] = useState(null)
  const [galat, setGalat] = useState('')
  const [sibuk, setSibuk] = useState(false)

  const muat = useCallback(async () => {
    const r = await minta('/api/youtube')
    if (r.galat) setGalat(r.galat)
    else setS(r.data)
  }, [])
  useEffect(() => { muat() }, [muat])

  const masuk = async () => {
    setSibuk(true); setGalat('')
    const r = await minta('/api/youtube/masuk', {})
    if (r.galat) { setGalat(r.galat); setSibuk(false); return }
    window.location.assign(r.data.alamat)          // halaman izin Google; Google mengembalikan ke halaman ini
  }
  const putuskan = async (pakai) => {
    setSibuk(true); setGalat('')
    const r = await minta('/api/youtube/simpan', { pakai })
    setSibuk(false)
    if (r.galat) setGalat(r.galat)
    muat()
  }

  return (
    <main id="isi-utama" tabIndex={-1} className="sambungan container">
      <h2>Sambungan</h2>
      <section aria-labelledby="j-youtube">
        <h3 id="j-youtube">YouTube</h3>
        {!s ? <p className="meta" role="status">{galat || 'Memeriksa sambungan…'}</p> : <>
          <p className={`lampu ${s.tersambung ? 'nyala' : ''}`} role="status">{s.tersambung ? `Tersambung ke ${s.nama}` : 'Belum tersambung'}</p>
          {s.tersambung && (
            <dl>
              <dt>Kanal</dt><dd><a href={`https://www.youtube.com/channel/${s.kanal}`} target="_blank" rel="noreferrer">{s.handle || s.nama}</a></dd>
              <dt>Unggahan baru</dt><dd>{PRIVASI[s.privasi] || s.privasi}</dd>
              <dt>Unggah otomatis</dt><dd>{s.otomatis ? 'Menyala: video yang Anda setujui diunggah' : 'Mati'}</dd>
            </dl>
          )}
          {s.masalah && <p className="galat">{s.masalah.replace(/; jalankan .*/, '. Login ulang di bawah.')}</p>}
          {s.galat && <p className="galat" role="alert">{s.galat}</p>}
          {s.calon ? (
            <div className="calon">
              <p>Anda masuk sebagai kanal <b>{s.calon.nama}</b> {s.calon.handle}. Pakai kanal ini? Pastikan ini kanal tes, bukan kanal resmi.</p>
              <div className="pilihan">
                <button type="button" className="tombol utama" disabled={sibuk} onClick={() => putuskan(true)}>Ya, ini kanal tes</button>
                <button type="button" className="tombol" disabled={sibuk} onClick={() => putuskan(false)}>Batal</button>
              </div>
            </div>
          ) : s.siap ? (
            <div className="pilihan">
              <button type="button" className={`tombol ${s.tersambung ? '' : 'utama'}`} disabled={sibuk || nonaktif} onClick={masuk}>{s.tersambung ? 'Ganti akun' : 'Masuk dengan Google'}</button>
            </div>
          ) : <p className="meta">Isi dulu client_id_yt dan client_secret_yt di berkas .env (dari Google Cloud Console).</p>}
          {galat && <p className="galat" role="alert">{galat}</p>}
        </>}
      </section>
      <section aria-labelledby="j-ig">
        <h3 id="j-ig">Instagram</h3>
        <p className="meta">Masih diatur lewat berkas .env, hanya untuk akun tes.</p>
      </section>
    </main>
  )
}
