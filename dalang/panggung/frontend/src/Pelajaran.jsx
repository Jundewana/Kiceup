// Halaman Pelajaran: aturan pendek yang dibaca agen. Hanya yang aktif dipakai; usulan menunggu keputusan Anda.
import React, { useCallback, useEffect, useState } from 'react'
import { minta } from './Arsip.jsx'

const TOKOH = { kreatif: 'Cepot (naskah)', racik: 'Nakula (video dan gambar)', perencana: 'Kresna (rencana)', riset: 'Anoman (riset)' }
const KELOMPOK = [['usulan', 'Usulan, belum dipakai'], ['aktif', 'Aktif, dibaca agen'], ['ditolak', 'Ditolak']]

function Butir({ p, data, aksi, sibuk }) {
  const [edit, setEdit] = useState(null)
  const [yakin, setYakin] = useState(false)
  const status = (s) => aksi({ aksi: 'status', id: p.id, status: s })
  return (
    <li className="butir-pelajaran">
      {edit ? (
        <form onSubmit={async (e) => { e.preventDefault(); if (await aksi({ aksi: 'ubah', id: p.id, ...edit })) setEdit(null) }}>
          <label><span>Untuk</span><select value={edit.agen} onChange={(e) => setEdit({ ...edit, agen: e.target.value })}>{data.agen.map((a) => <option key={a} value={a}>{TOKOH[a] || a}</option>)}</select></label>
          <label className="lebar"><span>Kalimat pelajaran</span><textarea rows={2} maxLength={data.maks} value={edit.teks} onChange={(e) => setEdit({ ...edit, teks: e.target.value })} required /></label>
          <div className="pilihan"><button type="submit" className="tombol" disabled={sibuk}>Simpan</button><button type="button" className="tombol" onClick={() => setEdit(null)}>Batal</button></div>
        </form>
      ) : (
        <>
          <p>{p.teks}</p>
          <p className="meta">{TOKOH[p.agen] || p.agen}{data.dipakai.includes(p.agen) ? '' : ', belum disambungkan ke agennya'} <span className="angka">{p.id}</span></p>
          {p.bukti?.length > 0 && <details><summary className="meta">Asalnya</summary><ul>{p.bukti.map((b) => <li key={b} className="meta">{b}</li>)}</ul></details>}
          <div className="pilihan">
            {p.status !== 'aktif' && <button type="button" className="tombol" disabled={sibuk} onClick={() => status('aktif')}>{p.status === 'usulan' ? 'Setujui' : 'Aktifkan'}</button>}
            {p.status === 'aktif' && <button type="button" className="tombol" disabled={sibuk} onClick={() => status('usulan')}>Matikan</button>}
            {p.status === 'usulan' && <button type="button" className="tombol" disabled={sibuk} onClick={() => status('ditolak')}>Tolak</button>}
            <button type="button" className="tombol" onClick={() => setEdit({ agen: p.agen, teks: p.teks })}>Ubah</button>
            {yakin
              ? <><button type="button" className="tombol bahaya" disabled={sibuk} onClick={() => status('dihapus')}>Ya, hapus</button><button type="button" className="tombol" onClick={() => setYakin(false)}>Batal</button></>
              : <button type="button" className="tombol bahaya" onClick={() => setYakin(true)}>Hapus</button>}
          </div>
        </>
      )}
    </li>
  )
}

export default function Pelajaran({ nonaktif }) {
  const [data, setData] = useState(null)
  const [baru, setBaru] = useState({ agen: 'racik', teks: '' })
  const [pesan, setPesan] = useState('')
  const [galat, setGalat] = useState('')
  const [sibuk, setSibuk] = useState(false)

  const muat = useCallback(async () => {
    const { data: d, galat: g } = await minta('/api/pelajaran')
    if (g) setGalat(g)
    else setData(d)
  }, [])
  useEffect(() => { muat() }, [muat])

  const aksi = async (isi) => {
    setSibuk(true); setGalat(''); setPesan('')
    const { data: d, galat: g } = await minta('/api/pelajaran', isi)
    setSibuk(false)
    if (g) { setGalat(g); return false }
    if (isi.aksi === 'usul') setPesan(d.baru ? `${d.baru} usulan baru.` : 'Tidak ada usulan baru.')
    muat()
    return true
  }

  return (
    <main className="container pelajaran" aria-labelledby="j-pelajaran">
      <h2 id="j-pelajaran">Pelajaran agen</h2>
      <p className="meta">Satu kalimat yang harus diingat agen di konten berikutnya. Hanya yang aktif dipakai.</p>
      {galat && <p className="galat" role="alert">{galat}</p>}
      {data && !nonaktif && (
        <>
          <form className="pelajaran-baru" onSubmit={async (e) => { e.preventDefault(); if (await aksi({ aksi: 'tambah', ...baru })) setBaru({ ...baru, teks: '' }) }}>
            <label><span>Untuk</span><select value={baru.agen} onChange={(e) => setBaru({ ...baru, agen: e.target.value })}>{data.agen.map((a) => <option key={a} value={a}>{TOKOH[a] || a}</option>)}</select></label>
            <label className="lebar"><span>Kalimat pelajaran ({baru.teks.length}/{data.maks})</span><input value={baru.teks} maxLength={data.maks} onChange={(e) => setBaru({ ...baru, teks: e.target.value })} required /></label>
            <button type="submit" className="tombol" disabled={sibuk}>Tambah pelajaran</button>
          </form>
          <p><button type="button" className="tombol" disabled={sibuk} onClick={() => aksi({ aksi: 'usul' })}>{sibuk ? 'Sedang bekerja' : 'Usulkan dari revisi saya'}</button> <span role="status">{pesan}</span></p>
        </>
      )}
      {data && KELOMPOK.map(([status, judul]) => {
        const isi = data.pelajaran.filter((p) => p.status === status)
        if (!isi.length && status === 'ditolak') return null
        return (
          <section key={status}>
            <h3>{judul} ({isi.length})</h3>
            {isi.length === 0 && <p className="meta">Belum ada.</p>}
            <ul>{isi.map((p) => <Butir key={`${p.id}-${p.teks}-${p.status}`} p={p} data={data} aksi={aksi} sibuk={sibuk} />)}</ul>
          </section>
        )
      })}
    </main>
  )
}
