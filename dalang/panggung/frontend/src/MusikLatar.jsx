// Musik latar satu video: dipilih otomatis sebelum video dibuat, atau dipilih admin dari pustaka lagu yang boleh dipakai.
import React, { useState } from 'react'
import { minta } from './Arsip.jsx'

const MOOD = { jenaka: 'Lucu', upbeat: 'Ramai dan cepat', santai: 'Santai', tenang: 'Misteri', tegas: 'Tegang' }

export default function MusikLatar({ id, latar: awal, nonaktif, selesai }) {
  const [latar, setLatar] = useState(awal)
  const [lagu, setLagu] = useState(awal.lagu)
  const [volume, setVolume] = useState(awal.volume)
  const [sibuk, setSibuk] = useState(false)
  const [galat, setGalat] = useState('')
  const kelompok = Object.keys(MOOD).map((m) => [m, latar.daftar.filter((x) => x.mood === m)]).filter(([, isi]) => isi.length)
  const dipilih = latar.daftar.find((x) => x.id === lagu)
  const berubah = lagu !== latar.lagu || volume !== latar.volume

  const simpan = async () => {
    setSibuk(true); setGalat('')
    const { galat: g, data } = await minta('/api/musik-latar', { id, lagu, volume })
    setSibuk(false)
    if (g) { setGalat(g); return }
    if (data?.latar) setLatar(data.latar)
    selesai?.()
  }

  return (
    <div className="musik-latar">
      <h4>Musik latar</h4>
      {latar.terpasang && <p>Terpasang di video: <strong>{latar.terpasang}</strong></p>}
      <div className="musik-isian">
        <label>Lagu
          <select value={lagu} onChange={(e) => setLagu(e.target.value)} disabled={sibuk || nonaktif}>
            <option value="otomatis">Pilihkan otomatis</option>
            <option value="tanpa">Tanpa musik</option>
            {kelompok.map(([m, isi]) => (
              <optgroup key={m} label={MOOD[m]}>
                {isi.map((x) => <option key={x.id} value={x.id}>{x.judul}</option>)}
              </optgroup>
            ))}
          </select>
        </label>
        <label>Volume
          <select value={volume} onChange={(e) => setVolume(e.target.value)} disabled={sibuk || nonaktif || lagu === 'tanpa'}>
            <option value="pelan">Pelan</option>
            <option value="sedang">Sedang</option>
            <option value="keras">Keras</option>
          </select>
        </label>
      </div>
      {dipilih && <>
        <p className="meta">Cocok untuk {dipilih.cocok}.</p>
        <audio controls preload="none" src={`/api/lagu-latar/${dipilih.id}`} aria-label={`Dengarkan ${dipilih.judul}`} />
      </>}
      <div className="sound-aksi">
        <button type="button" className="tombol" disabled={sibuk || nonaktif || !berubah} onClick={simpan}>{sibuk ? 'Menyimpan musik' : 'Simpan musik'}</button>
      </div>
      <p className="meta">{latar.kredit ? 'Kredit pencipta lagu ditambahkan sendiri ke caption saat diunggah.' : 'Dipasang sebelum video dibuat, dan merendah saat ada yang bicara.'}</p>
      {galat && <p className="catatan-kecil galat" role="alert">{galat}</p>}
    </div>
  )
}
