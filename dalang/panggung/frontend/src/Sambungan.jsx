// Halaman Sambungan: akun tempat konten diunggah. TikTok dan Facebook lewat Buffer (hanya status). YouTube bisa login dari sini; kanal ditampilkan dulu, baru disimpan.
import React, { useCallback, useEffect, useState } from 'react'
import { minta } from './Arsip.jsx'

const PRIVASI = { public: 'Publik', unlisted: 'Tidak terdaftar', private: 'Privat' }

function Buffer() {
  const [b, setB] = useState(null)
  const [galat, setGalat] = useState('')
  useEffect(() => { minta('/api/buffer').then((r) => (r.galat ? setGalat(r.galat) : setB(r.data))) }, [])
  const daftar = b?.platform || [{ id: 'tiktok', nama: 'TikTok' }, { id: 'facebook', nama: 'Facebook' }]
  return daftar.map((p) => (
    <section key={p.id} aria-labelledby={`j-${p.id}`}>
      <h3 id={`j-${p.id}`}>{p.nama}</h3>
      {!b ? <p className="meta" role="status">{galat || 'Memeriksa sambungan…'}</p> : <>
        <p className={`lampu ${p.tersambung ? 'nyala' : ''}`} role="status">{p.tersambung ? `Tersambung lewat Buffer ke ${p.akun.map((a) => a.nama).join(', ')}` : 'Belum tersambung'}</p>
        {p.tersambung && (
          <dl>
            <dt>Akun</dt><dd>{p.akun.map((a) => (/^https:\/\//.test(a.url) ? <a key={a.nama} href={a.url} target="_blank" rel="noreferrer">{a.nama}</a> : <span key={a.nama}>{a.nama}</span>))}</dd>
            <dt>Izin unggah</dt><dd>{p.siap ? `Terdaftar: @${p.terdaftar}` : 'Belum didaftarkan'}</dd>
            <dt>Unggah otomatis</dt><dd>{!p.siap ? 'Mati sampai akunnya didaftarkan' : b.otomatis ? 'Menyala: konten yang Anda setujui terbit saat jam tayangnya' : 'Mati'}</dd>
          </dl>
        )}
        {b.kunci && p.masalah && <p className="meta">{p.masalah}</p>}
        {!b.kunci && <p className="meta">Isi dulu TIKTOK_BUFFER di berkas .env (kunci API dari Buffer).</p>}
        {b.galat && <p className="galat" role="alert">{b.galat}</p>}
      </>}
    </section>
  ))
}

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
      <Buffer />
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
