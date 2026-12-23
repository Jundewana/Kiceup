// Halaman Atur: minta perubahan dengan kalimat biasa, lihat bedanya, lalu terapkan. Claude hanya mengusulkan.
import React, { useCallback, useEffect, useState } from 'react'
import { minta } from './Arsip.jsx'

const CONTOH = ['Buat tokoh baru: ibu kantin yang hafal utang semua orang', 'Perbanyak skit, kurangi fakta aneh', 'Gaya bahasanya jangan ada Sunda sama sekali']
const STATUS = { aktif: 'Aktif', nanti: 'Belum dipakai', pensiun: 'Pensiun' }

function Usulan({ u, sibuk, putuskan }) {
  return (
    <section className="calon" aria-labelledby="a-usulan">
      <h3 id="a-usulan">Usulan perubahan</h3>
      <p className="meta">Belum ada yang berubah. Yang dicoret akan hilang, yang ditebalkan akan masuk. Berlaku untuk rencana dan konten berikutnya.</p>
      {u.berkas.map((b) => (
        <details key={b.nama} open>
          <summary>{b.isi}</summary>
          <div className="beda" tabIndex={0} role="group" aria-label={`Perubahan ${b.isi}`}>
            {b.beda.map((x, i) => x.jenis === 'tambah' ? <ins key={i}>{x.teks || ' '}</ins> : x.jenis === 'hapus' ? <del key={i}>{x.teks || ' '}</del> : <span key={i}>{x.jenis === 'sela' ? '…' : x.teks || ' '}</span>)}
          </div>
        </details>
      ))}
      <div className="pilihan">
        <button type="button" className="tombol utama" disabled={sibuk} onClick={() => putuskan(true)}>Terapkan</button>
        <button type="button" className="tombol" disabled={sibuk} onClick={() => putuskan(false)}>Buang</button>
      </div>
    </section>
  )
}

function Gambar({ g, sibuk, putuskan, ulang }) {
  const [catatan, setCatatan] = useState('')
  if (g.tahap === 'bekerja') return <p className="lampu" role="status">Claude sedang menggambar {g.nama}. Biasanya beberapa menit; halaman ini boleh ditinggal.</p>
  return (
    <section className="calon" aria-labelledby="a-gambar">
      <h3 id="a-gambar">Gambar {g.nama}</h3>
      {g.tahap === 'gagal' ? <p className="galat" role="alert">{g.pesan}</p>
        : <img src={`/api/atur/gambar.png?v=${g.versi}`} alt={`${g.nama} dalam empat ekspresi: biasa, senang, kaget, dan marah`} width="540" height="960" />}
      <form className="isi-kunci" onSubmit={(e) => { e.preventDefault(); ulang(catatan); setCatatan('') }}>
        <label><span>Yang perlu diubah</span><input value={catatan} maxLength={500} placeholder="mis. rambutnya lebih tinggi, bajunya hijau" onChange={(e) => setCatatan(e.target.value)} /></label>
        <button type="submit" className="tombol" disabled={sibuk}>Gambar ulang</button>
      </form>
      <div className="pilihan">
        {g.tahap === 'siap' && <button type="button" className="tombol utama" disabled={sibuk} onClick={() => putuskan(true)}>Pakai dan aktifkan tokohnya</button>}
        <button type="button" className="tombol" disabled={sibuk} onClick={() => putuskan(false)}>Buang</button>
      </div>
      {g.tahap === 'siap' && <p className="meta">Sesudah dipakai, gambarnya tetap supaya wajahnya sama di semua video.</p>}
    </section>
  )
}

export default function Atur({ nonaktif }) {
  const [d, setD] = useState(null)
  const [pesan, setPesan] = useState('')
  const [galat, setGalat] = useState('')
  const [sibuk, setSibuk] = useState('')

  const muat = useCallback(async () => {
    const r = await minta('/api/atur')
    if (r.galat) setGalat(r.galat)
    else setD(r.data)
  }, [])
  useEffect(() => { muat() }, [muat])
  const bekerja = d?.bekerja || d?.gambar?.tahap === 'bekerja'
  useEffect(() => {
    if (!bekerja) return undefined
    const j = setInterval(muat, 4000)
    return () => clearInterval(j)
  }, [bekerja, muat])

  const kirim = async (alamat, isi, kata) => {
    setSibuk(kata); setGalat('')
    const r = await minta(`/api/atur/${alamat}`, isi)
    setSibuk('')
    if (r.galat) { setGalat(r.galat); return false }
    setD(r.data)
    return true
  }
  const tanya = async (e) => {
    e.preventDefault()
    if (await kirim('minta', { pesan }, 'minta')) setPesan('')
  }
  const mati = !!sibuk || nonaktif || !!d?.bekerja

  return (
    <main id="isi-utama" tabIndex={-1} className="sambungan atur container">
      <div>
        <h2>Atur</h2>
        <p className="meta">Ceritakan mau diubah jadi apa. Claude menyiapkan usulannya; pengaturan baru berubah sesudah Anda tekan Terapkan.</p>
      </div>
      {d?.obrolan.length > 0 && <ol className="obrolan" aria-label="Percakapan">{d.obrolan.map((o, i) => <li key={i}><p><b>Anda</b> {o.pesan}</p><p><b>Claude</b> {o.balasan}</p></li>)}</ol>}
      <form className="minta" onSubmit={tanya}>
        <label htmlFor="a-pesan">Permintaan Anda</label>
        <textarea id="a-pesan" rows={3} maxLength={1500} value={pesan} onChange={(e) => setPesan(e.target.value)} required />
        {!d?.obrolan.length && <div className="pilihan">{CONTOH.map((c) => <button key={c} type="button" className="tombol" onClick={() => setPesan(c)}>{c}</button>)}</div>}
        <button type="submit" className="tombol utama" disabled={mati}>{sibuk === 'minta' || d?.bekerja ? 'Claude sedang menyusun usulan…' : 'Minta usulan'}</button>
      </form>
      {galat && <p className="galat" role="alert">{galat}</p>}
      {d?.usulan && <Usulan u={d.usulan} sibuk={mati} putuskan={(terapkan) => kirim('putuskan', { id: d.usulan.id, terapkan }, 'putus')} />}
      {d?.bisa_diurungkan && <p className="meta">Perubahan terakhir: {d.bisa_diurungkan.pesan} <button type="button" className="tombol" disabled={mati} onClick={() => kirim('urungkan', {}, 'urung')}>Urungkan</button></p>}

      <section aria-labelledby="a-tokoh">
        <h3 id="a-tokoh">Tokoh</h3>
        {d?.gambar && <Gambar g={d.gambar} sibuk={mati} putuskan={(pakai) => kirim('gambar/putuskan', { pakai }, 'putus')} ulang={(catatan) => kirim('gambar', { id: d.gambar.id, catatan }, 'gambar')} />}
        <ul className="daftar-akun">
          {d?.tokoh.map((t) => (
            <li key={t.id}>
              <h4>{t.nama} <small className="meta">{STATUS[t.status] || t.status}</small></h4>
              <p>{t.sifat}. <span className="meta">{t.visual}</span></p>
              {!t.bergambar && t.status !== 'pensiun' && t.id !== d.gambar?.id && <button type="button" className="tombol" disabled={mati || d.gambar?.tahap === 'bekerja'} onClick={() => kirim('gambar', { id: t.id }, 'gambar')}>Buat gambarnya</button>}
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
