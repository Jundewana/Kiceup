// Lagu untuk satu video: tempel tautan YouTube (dipasang ke video, boleh sejak sebelum video dibuat), atau pakai sound tren di aplikasi Instagram saat mengunggah.
import React, { useState } from 'react'
import { minta } from './Arsip.jsx'
import MusikLatar from './MusikLatar.jsx'

export default function SoundTren({ t, nonaktif, selesai }) {
  const [sibuk, setSibuk] = useState(false)
  const [galat, setGalat] = useState('')
  const [pilihan, setPilihan] = useState(null)            // jawaban tombol, sebelum data berikutnya datang
  const [tautan, setTautan] = useState('')
  const [mulai, setMulai] = useState('')
  const [utamaPilih, setUtamaPilih] = useState(null)      // kotak centang; kosong = ikut yang tersimpan
  const [volumePilih, setVolumePilih] = useState(null)    // geseran dB; kosong = ikut yang tersimpan
  const s = t.sound
  if (!s) return null
  const dipakai = pilihan ?? s.dipakai
  const lagu = s.lagu
  const utama = utamaPilih ?? Boolean(lagu?.utama)
  const volume = volumePilih ?? lagu?.volume ?? 0
  const awal = Boolean(s.awal)                         // video belum dibuat: hanya bagian lagu

  const ubah = async () => {
    setSibuk(true); setGalat('')
    const { galat: g } = await minta('/api/sound-tren', { id: t.id, aktif: !dipakai })
    setSibuk(false)
    if (g) { setGalat(g); return }
    setPilihan(!dipakai); selesai?.()
  }

  const batal = async () => { await minta('/api/lagu', { id: t.id, aksi: 'batal' }) }    // unduhan dihentikan; permintaan pasang lalu kembali dengan pesan dibatalkan

  const kerjakan = async (aksi) => {
    setSibuk(true); setGalat('')
    const { galat: g } = await minta('/api/lagu', { id: t.id, aksi, url: tautan || undefined, mulai: mulai || undefined, utama: aksi === 'pasang' ? utama : undefined, volume: aksi === 'pasang' ? volume : undefined })
    setSibuk(false)
    if (g) { setGalat(g); return }
    setTautan(''); setPilihan(false); setUtamaPilih(null); setVolumePilih(null); selesai?.()
  }

  return (
    <section className="sound-tren">
      {s.latar && !lagu?.dipasang && <MusikLatar key={t.id} id={t.id} latar={s.latar} nonaktif={nonaktif} selesai={selesai} />}
      <h4>Lagu dari YouTube</h4>
      {lagu?.dipasang ? (
        <p>Terpasang di video: <strong>{lagu.judul}</strong>{lagu.mulai ? `, mulai detik ${lagu.mulai}` : ''}. Video ini diunggah dengan lagu itu.</p>
      ) : lagu?.menunggu_video ? (
        <p className="meta">Lagu ditetapkan: <strong>{lagu.judul || lagu.url}</strong>. Dipasang otomatis saat video selesai dirender, masuk dan keluar perlahan.</p>
      ) : lagu ? (
        <p className="meta">Video baru direvisi, jadi lagu <strong>{lagu.judul}</strong> perlu dipasang ulang.</p>
      ) : null}
      {lagu?.galat && !lagu.dipasang && <p className="catatan-kecil galat" role="alert">Lagu gagal dipasang otomatis: {lagu.galat}</p>}
      <div className="lagu-isian">
        <label>Tautan YouTube
          <input type="url" value={tautan} onChange={(e) => setTautan(e.target.value)} placeholder="https://youtu.be/…" disabled={sibuk || nonaktif} />
        </label>
        <label>Mulai detik
          <input type="number" min="0" max="86400" step="0.5" value={mulai} onChange={(e) => setMulai(e.target.value)} placeholder="0" disabled={sibuk || nonaktif} />
        </label>
      </div>
      <label className="lagu-utama">
        <input type="checkbox" checked={utama} onChange={(e) => setUtamaPilih(e.target.checked)} disabled={sibuk || nonaktif} />
        Lagu jadi suara utama (narasi tidak terdengar; gambar mengikuti ketukan)
      </label>
      <label className="lagu-volume">Volume lagu
        <input type="range" min="-12" max="12" step="1" value={volume} onChange={(e) => setVolumePilih(Number(e.target.value))} disabled={sibuk || nonaktif} />
        <span className="meta">{volume > 0 ? `+${volume}` : volume} dB{volume === 0 ? ' (bawaan)' : ''}</span>
      </label>
      <div className="sound-aksi">
        <button type="button" className="tombol" disabled={sibuk || nonaktif || (!tautan && !lagu)} onClick={() => kerjakan('pasang')}>
          {sibuk ? 'Memasang lagu' : awal ? (lagu ? 'Simpan pilihan lagu' : 'Tetapkan lagu') : lagu && !tautan ? 'Pasang ulang lagu' : 'Pasang lagu'}
        </button>
        {sibuk && <button type="button" className="tombol" onClick={batal}>Batal</button>}
        {lagu && <button type="button" className="tombol" disabled={sibuk || nonaktif} onClick={() => kerjakan('lepas')}>Lepas lagu</button>}
      </div>
      <p className="meta">Lagu diunduh dari tautan itu dan menggantikan musik video; narasi tetap terdengar kecuali kotak di atas dicentang. Hak cipta lagunya tanggung jawab Anda.</p>
      {galat && awal && <p className="catatan-kecil galat" role="alert">{galat}</p>}
      {!awal && <>
      <h4>Sound tren{s.mood ? `, mood ${s.mood}` : ''}</h4>
      {s.cocok.length > 0 ? (
        <ul>{s.cocok.map((a) => (
          <li key={a.judul} title={a.suasana}>
            <span>{a.judul}</span>
            <span className="meta">{a.asal === 'indonesia' ? 'Indonesia' : 'Global'}, {a.platform === 'instagram' ? 'Instagram' : 'TikTok'}, {a.mood}</span>
            <a href={`https://www.youtube.com/results?search_query=${encodeURIComponent(a.judul)}`} target="_blank" rel="noreferrer">Dengarkan</a>
            <a className="meta" href={a.sumber} target="_blank" rel="noreferrer">Sumber daftar</a>
          </li>
        ))}</ul>
      ) : <p className="meta">Belum ada saran sound tren. Cari sendiri di tab Trending aplikasi Instagram.</p>}
      <p className="meta">Daftar ini dari artikel tren, bukan dari aplikasi Instagram. Dengarkan dulu, lalu cari judulnya di Instagram saat mengunggah.</p>
      {dipakai
        ? <p className="meta">Unggah sendiri di aplikasi dan pasang sound-nya di sana. Sound tidak bisa diganti sesudah tayang.</p>
        : <p className="meta">Pilih sebelum jam tayang: konten yang ditandai tidak diunggah otomatis.</p>}
      <div className="sound-aksi">
        {dipakai && <a className="tombol" href={`/media/${t.id}/tanpa-musik.mp4`} download>Unduh tanpa musik</a>}
        <button type="button" className="tombol" disabled={sibuk || nonaktif} onClick={ubah}>
          {sibuk ? 'Menyiapkan' : dipakai ? 'Kembali ke unggah otomatis' : 'Pakai sound tren di aplikasi'}
        </button>
      </div>
      {galat && <p className="catatan-kecil galat" role="alert">{galat}</p>}
      </>}
    </section>
  )
}
