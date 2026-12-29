// Buat dan ubah konten. Aturannya di server (dalang/konten.py); di sini hanya formulir dan konfirmasi akibatnya.
import React, { useState } from 'react'
import { minta } from './Arsip.jsx'
import { hariMinggu } from './konten.ts'

const PILAR = ['skit', 'fakta', 'lore', 'selingan']
const FORMAT = ['reels_broll', 'story', 'reels_bicara', 'before_after', 'carousel', 'poster']
const FORMAT_FOOTAGE = ['reels_broll', 'story']
const NAMA = { judul: 'Judul', pilar: 'Pilar', format: 'Format', tanggal: 'Tanggal', jam: 'Jam', caption: 'Caption', hashtag: 'Hashtag' }

function Isian({ awalan, kunci, nilai, ubah, nonaktif, minggu }) {
  const id = `${awalan}-${kunci}`
  const sifat = { id, value: nilai, disabled: nonaktif, onChange: (e) => ubah(kunci, e.target.value) }
  const pilihan = kunci === 'pilar' ? PILAR : kunci === 'format' ? FORMAT : null
  return (
    <label className={`isian isian-${kunci}`} htmlFor={id}>
      <span>{NAMA[kunci]}</span>
      {pilihan ? <select {...sifat}>{pilihan.map((p) => <option key={p} value={p}>{p}</option>)}</select>
        : ['caption', 'hashtag'].includes(kunci) ? <textarea {...sifat} rows={kunci === 'caption' ? 6 : 2} maxLength={2200} />
          : kunci === 'tanggal' ? <input {...sifat} type="date" min={hariMinggu(minggu || '')?.[0]} max={hariMinggu(minggu || '')?.[1]} required />
            : <input {...sifat} type={kunci === 'jam' ? 'time' : 'text'} maxLength={200} required />}
    </label>
  )
}

export function TambahKonten({ minggu, selesai }) {
  const kosong = { pilar: 'skit', format: 'reels_broll', tanggal: '', jam: '12:00', judul: '', cara: 'animasi' }
  const [isi, setIsi] = useState(kosong)
  const [galat, setGalat] = useState('')
  const [pesan, setPesan] = useState('')
  const [sibuk, setSibuk] = useState(false)
  // footage asli hanya untuk format tertentu; format gambar tidak punya cara video
  const ubah = (k, v) => setIsi((x) => {
    const baru = { ...x, [k]: v }
    if (baru.cara === 'footage' && !FORMAT_FOOTAGE.includes(baru.format)) {
      if (k === 'cara') baru.format = 'reels_broll'
      else baru.cara = 'animasi'
    }
    return baru
  })
  const gambar = ['carousel', 'poster'].includes(isi.format)

  const kirim = async (e) => {
    e.preventDefault()
    setSibuk(true); setGalat(''); setPesan('')
    const { data, galat: g } = await minta('/api/konten-baru', { minggu, ...isi })
    setSibuk(false)
    if (g) { setGalat(g); return }
    setIsi(kosong); setPesan(`${data.id} ditambahkan. Setujui di rencana supaya naskahnya ditulis.`)
    selesai?.()
  }

  return (
    <details className="formulir-konten tambah">
      <summary>Tambah konten di {minggu}</summary>
      <form onSubmit={kirim}>
        {['judul', 'pilar', 'format', 'tanggal', 'jam'].map((k) => <Isian key={k} awalan="baru" kunci={k} nilai={isi[k]} ubah={ubah} minggu={minggu} />)}
        <label className="isian" htmlFor="baru-cara">
          <span>Cara video</span>
          <select id="baru-cara" value={gambar ? '' : isi.cara} disabled={gambar} onChange={(e) => ubah('cara', e.target.value)}>
            {gambar ? <option value="">desain gambar</option> : <><option value="animasi">Animasi</option><option value="footage">Footage asli (klip sungguhan)</option></>}
          </select>
        </label>
        <button type="submit" className="tombol" disabled={sibuk}>Tambah konten</button>
        {isi.cara === 'footage' && !gambar && <p className="meta">Sesudah naskah jadi, pilih tombol “Footage dari folder” atau “Footage unggahan”. Hanya untuk reels_broll dan story.</p>}
      </form>
      {pesan && <p role="status">{pesan}</p>}
      {galat && <p className="galat" role="alert">{galat}</p>}
    </details>
  )
}

// `tulisan`: hanya caption dan hashtag, dipasang tepat di bawah captionnya.
export function UbahKonten({ t, selesai, tulisan = false }) {
  const awal = { judul: t.judul, pilar: t.pilar, format: t.format, tanggal: t.tanggal, jam: t.jam, caption: t.caption || '', hashtag: (t.hashtag || []).join(' ') }
  const [isi, setIsi] = useState(awal)
  const [rencana, setRencana] = useState(null)
  const [galat, setGalat] = useState('')
  const [sibuk, setSibuk] = useState(false)
  const ubah = (k, v) => { setIsi((x) => ({ ...x, [k]: v })); setRencana(null) }
  const beda = Object.fromEntries(Object.entries(isi).filter(([k, v]) => v !== awal[k]))
  const konsepTerkunci = !['Direncanakan', 'Revisi rencana', 'Disetujui'].includes(t.status) || !!t.reel || !!t.gambar?.length

  const jalankan = async (yakin) => {
    setSibuk(true); setGalat('')
    const { data, galat: g } = await minta('/api/konten-ubah', { id: t.id, perubahan: beda, yakin })
    setSibuk(false)
    if (g) { setGalat(g); return }
    if (!yakin) { setRencana(data); return }
    setRencana(null)
    selesai?.()
  }

  return (
    <details className="formulir-konten">
      <summary>{tulisan ? 'Ubah caption dan hashtag' : `Ubah ${t.id}`}</summary>
      <form onSubmit={(e) => { e.preventDefault(); jalankan(false) }}>
        {tulisan && ['caption', 'hashtag'].map((k) => <Isian key={k} awalan={t.id} kunci={k} nilai={isi[k]} ubah={ubah} />)}
        {tulisan && <p className="meta">Hashtag dipisah spasi; tanda # boleh tidak ditulis.</p>}
        {!tulisan && ['judul', 'pilar', 'format'].map((k) => <Isian key={k} awalan={t.id} kunci={k} nilai={isi[k]} ubah={ubah} nonaktif={konsepTerkunci} />)}
        {!tulisan && konsepTerkunci && <p className="meta">Judul, pilar, dan format terkunci karena sudah dibuat. Untuk menggantinya, hapus lalu tambah konten baru.</p>}
        {!tulisan && ['tanggal', 'jam'].map((k) => <Isian key={k} awalan={t.id} kunci={k} nilai={isi[k]} ubah={ubah} minggu={t.minggu} />)}
        {!rencana && <button type="submit" className="tombol" disabled={sibuk || !Object.keys(beda).length}>Periksa perubahan</button>}
      </form>
      {rencana && (
        <div className="konfirmasi-arsip konfirmasi-ubah" role="group" aria-label={`Konfirmasi ubah ${t.id}`}>
          <p>Mengubah {Object.keys(rencana.perubahan).map((k) => NAMA[k].toLowerCase()).join(', ')}. Status {rencana.status_lama} → {rencana.status_baru}.</p>
          <ul>{rencana.akibat.map((a) => <li key={a}>{a}</li>)}</ul>
          <div className="pilihan">
            <button type="button" className="tombol" disabled={sibuk} onClick={() => jalankan(true)}>Ya, simpan</button>
            <button type="button" className="tombol" onClick={() => setRencana(null)}>Batal</button>
          </div>
        </div>
      )}
      {galat && <p className="galat" role="alert">{galat}</p>}
    </details>
  )
}
