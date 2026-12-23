import React, { useState } from 'react'
import { kirimPutusan } from './Keputusan.jsx'

// Meminta pekerja menjalankan (ulang) sesuatu: naskah, revisi rencana, video baru, atau revisi video.
export default function TombolKerja({ label, kirim, selesai }) {
  const [sibuk, setSibuk] = useState(false)
  const [galat, setGalat] = useState('')

  const jalankan = async () => {
    setSibuk(true); setGalat('')
    let pesan = ''
    for (const { url, isi } of kirim) pesan = (await kirimPutusan(isi, url)) || pesan
    if (pesan) setGalat(pesan)
    selesai?.()
    setSibuk(false)
  }

  return (
    <div className="tombol-revisi">
      <button type="button" disabled={sibuk} onClick={jalankan}>{label}</button>
      {galat && <p role="alert">{galat}</p>}
    </div>
  )
}
