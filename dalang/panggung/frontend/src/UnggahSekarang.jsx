// Unggah satu konten tanpa menunggu jam tayangnya. Dua langkah: lihat dulu akan terbit di akun mana, baru konfirmasi.
// Aturannya di server (dalang/unggah_sekarang.py); pengirimannya tetap oleh penjaga Panggung.
import React, { useState } from 'react'
import { minta } from './Arsip.jsx'

export default function UnggahSekarang({ t, selesai }) {
  const [rencana, setRencana] = useState(null)
  const [galat, setGalat] = useState('')
  const [pesan, setPesan] = useState('')
  const [sibuk, setSibuk] = useState(false)

  const jalankan = async (yakin) => {
    setSibuk(true); setGalat(''); setPesan('')
    const { data, galat: g } = await minta('/api/unggah-sekarang', { id: t.id, yakin })
    setSibuk(false)
    if (g) { setGalat(g); setRencana(null); return }
    if (!yakin) { setRencana(data); return }
    setRencana(null)
    setPesan('Masuk giliran unggah. Biarkan Panggung menyala; pengiriman mulai dalam satu menit dan hasilnya tampil di “Terunggah di”.')
    selesai?.()
  }

  return (
    <div className="unggah-sekarang">
      {!rencana && <button type="button" className="tombol" disabled={sibuk} onClick={() => jalankan(false)}>Unggah sekarang</button>}
      {rencana && (
        <div className="konfirmasi-arsip konfirmasi-ubah" role="group" aria-label={`Konfirmasi unggah ${t.id}`}>
          <p><b>{t.id} langsung terbit untuk umum di:</b></p>
          <ul>{rencana.tujuan.map((x) => <li key={x.platform}>{x.platform}, akun {x.akun}</li>)}</ul>
          {rencana.dilewati.length > 0 && <ul className="meta">{rencana.dilewati.map((x) => <li key={x}>{x}</li>)}</ul>}
          <p>{rencana.sekaligus_setuju ? 'Ini sekaligus menyetujui hasilnya. ' : ''}Jadwal semula ({rencana.jadwal_lama}) diganti.</p>
          <div className="pilihan">
            <button type="button" className="tombol utama" disabled={sibuk} onClick={() => jalankan(true)}>Ya, unggah sekarang</button>
            <button type="button" className="tombol" onClick={() => setRencana(null)}>Batal</button>
          </div>
        </div>
      )}
      {pesan && <p role="status">{pesan}</p>}
      {galat && <p className="galat" role="alert">{galat}</p>}
    </div>
  )
}
