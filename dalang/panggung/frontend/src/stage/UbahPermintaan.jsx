import React, { useState } from 'react'
import { kirimPutusan } from './Keputusan.jsx'

// Revisi video yang gagal: permintaannya bisa diubah sebelum dikirim ulang ke Nakula (POST /api/revisi).
export default function UbahPermintaan({ id, lama, selesai }) {
  const [catatan, setCatatan] = useState(lama || '')
  const [sibuk, setSibuk] = useState(false)
  const [galat, setGalat] = useState('')

  const kirim = async (e) => {
    e.preventDefault()
    setSibuk(true); setGalat('')
    const pesan = await kirimPutusan({ id, catatan }, '/api/revisi')
    if (pesan) setGalat(pesan)
    selesai?.()
    setSibuk(false)
  }

  return (
    <form className="keputusan" onSubmit={kirim}>
      <label>Ubah permintaan
        <textarea value={catatan} onChange={(e) => setCatatan(e.target.value)} rows={3} maxLength={300} />
      </label>
      <button type="submit" className="setujui" disabled={sibuk || !catatan.trim()}>Kirim ulang ke Nakula</button>
      {galat && <p className="catatan-kecil galat" role="alert">{galat}</p>}
    </form>
  )
}
