// Halaman Sambungan: akun tempat konten diunggah, menurut jalurnya (Buffer atau langsung). Yang lewat Buffer hanya status. YouTube langsung bisa
// login dari sini; kanal ditampilkan dulu, baru disimpan.
import React, { useCallback, useEffect, useState } from 'react'
import { minta } from './Arsip.jsx'

const PRIVASI = { public: 'Publik', unlisted: 'Tidak terdaftar', private: 'Privat' }

// Buffer bisa memegang beberapa akun sejenis: yang ditampilkan hanya yang dipilih, bila sudah ada.
const dipakai = (p) => { const a = p.akun.filter((x) => x.dipakai); return a.length ? a : p.akun }
// Status baca-saja satu platform. `lewat` = jalurnya, mis. "lewat Buffer".
function Kanal({ p, lewat, galat }) {
  const j = `j-${p.id}`
  return (
    <section aria-labelledby={j}>
      <h3 id={j}>{p.nama}</h3>
      {!p.periksa ? <p className="meta" role="status">{galat || 'Memeriksa sambungan…'}</p> : <>
        <p className={`lampu ${p.tersambung ? 'nyala' : ''}`} role="status">{p.tersambung ? `Tersambung ${lewat} ke ${dipakai(p).map((a) => a.nama).join(', ')}` : 'Belum tersambung'}</p>
        {p.tersambung && (
          <dl>
            <dt>Akun</dt><dd>{dipakai(p).map((a) => (/^https:\/\//.test(a.url) ? <a key={a.url} href={a.url} target="_blank" rel="noreferrer">{a.nama}</a> : <span key={a.nama}>{a.nama}</span>))}</dd>
            <dt>Siap mengunggah</dt><dd>{p.siap ? 'Ya, akunnya terdaftar' : 'Belum'}</dd>
            <dt>Unggah otomatis</dt><dd>{!p.siap ? 'Mati sampai masalah di bawah beres' : p.otomatis ? OTOMATIS : 'Mati'}</dd>
          </dl>
        )}
        {p.masalah && <p className="meta">{p.masalah}</p>}
        {p.galat && <p className="galat" role="alert">{p.galat}</p>}
      </>}
    </section>
  )
}

const OTOMATIS = 'Menyala: terbit saat jam tayangnya. Yang terlewat paling lama sehari langsung menyusul.'

function Status({ alamat, bawaan, lewat }) {
  const [b, setB] = useState(null)
  const [galat, setGalat] = useState('')
  useEffect(() => { minta(alamat).then((r) => (r.galat ? setGalat(r.galat) : setB(r.data))) }, [alamat])
  return (b ? b.platform.map((p) => ({ ...p, periksa: true })) : bawaan).map((p) => <Kanal key={p.id} p={p} lewat={lewat} galat={galat} />)
}
const META = [{ id: 'instagram', nama: 'Instagram' }]
const BUFFER = [{ id: 'tiktok', nama: 'TikTok' }]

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
  const youtubeLangsung = s?.jalur === 'langsung'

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
      <p className="meta">Status akun tujuan. Menambah atau mengganti akun: halaman <a href="#mulai">Mulai</a>.</p>
      <Status alamat="/api/meta" bawaan={META} lewat="langsung lewat Meta" />
      <Status alamat="/api/buffer" bawaan={BUFFER} lewat="lewat Buffer" />
      {(!s || youtubeLangsung) && <section aria-labelledby="j-youtube">
        <h3 id="j-youtube">YouTube</h3>
        {!s ? <p className="meta" role="status">{galat || 'Memeriksa sambungan…'}</p> : <>
          <p className={`lampu ${s.tersambung ? 'nyala' : ''}`} role="status">{s.tersambung ? `Tersambung ke ${s.nama}` : 'Belum tersambung'}</p>
          {s.tersambung && (
            <dl>
              <dt>Kanal</dt><dd><a href={`https://www.youtube.com/channel/${s.kanal}`} target="_blank" rel="noreferrer">{s.handle || s.nama}</a></dd>
              <dt>Unggahan baru</dt><dd>{PRIVASI[s.privasi] || s.privasi}</dd>
              <dt>Unggah otomatis</dt><dd>{s.otomatis ? OTOMATIS : 'Mati'}</dd>
            </dl>
          )}
          {s.masalah && <p className="galat">{s.masalah.replace(/; jalankan .*/, '. Login ulang di bawah.')}</p>}
          {s.galat && <p className="galat" role="alert">{s.galat}</p>}
          {s.calon ? (
            <div className="calon">
              <p>Anda masuk sebagai kanal <b>{s.calon.nama}</b> {s.calon.handle}. Pakai kanal ini?</p>
              <div className="pilihan">
                <button type="button" className="tombol utama" disabled={sibuk} onClick={() => putuskan(true)}>Ya, pakai kanal ini</button>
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
      </section>}
    </main>
  )
}
