import React, { useEffect, useState } from 'react'

export const SERVER_LAMA = 'Server Panggung masih versi lama. Matikan dengan Ctrl+C, lalu jalankan python main.py lagi.'

/** Kirim keputusan atau permintaan admin; mengembalikan pesan galat, atau '' bila tercatat. */
export async function kirimPutusan(isi, url = '/api/putusan') {
  try {
    const r = await fetch(url, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Panggung': '1' }, body: JSON.stringify(isi),
    })
    const j = await r.json().catch(() => ({}))
    if (r.status === 404) return SERVER_LAMA
    return r.ok ? '' : j.detail || `Gagal (${r.status}).`
  } catch { return 'Server tidak tersambung. Jalankan python main.py lalu coba lagi.' }
}

// Tombol keputusan di gerbang tayang (per konten). Menulis lewat POST /api/putusan → dalang/persetujuan.py → board.py (sama
// seperti Telegram). Gerbang rencana memakai PanelRencana.jsx.
export default function Keputusan({ jenis, id, nonaktif, selesai, onMenulis }) {
  const [revisi, setRevisi] = useState(false)
  // beri tahu pemanggil selama formulir revisi terbuka, supaya kartunya tidak diganti konten lain yang baru jadi
  useEffect(() => { if (!revisi) return undefined; onMenulis?.(true); return () => onMenulis?.(false) }, [revisi])  // eslint-disable-line react-hooks/exhaustive-deps
  const [catatan, setCatatan] = useState('')
  const [sibuk, setSibuk] = useState(false)
  const [galat, setGalat] = useState('')

  const kirim = async (putusan) => {
    setSibuk(true); setGalat('')
    const pesan = await kirimPutusan({ jenis, putusan, id, catatan })
    if (pesan) setGalat(pesan)
    else selesai?.(putusan)
    setSibuk(false)
  }

  return (
    <div className="keputusan">
      {revisi ? (
        <form onSubmit={(e) => { e.preventDefault(); kirim('revisi') }}>
          <label>Apa yang perlu diubah?
            <textarea value={catatan} onChange={(e) => setCatatan(e.target.value)} rows={3} maxLength={300} autoFocus />
          </label>
          <div className="dua">
            <button type="submit" className="setujui revisi" disabled={sibuk || !catatan.trim()}>Kirim revisi</button>
            <button type="button" className="batal" onClick={() => setRevisi(false)}>Batal</button>
          </div>
        </form>
      ) : (
        <div className="dua">
          <button className="setujui" disabled={nonaktif || sibuk} onClick={() => kirim('setuju')}>Setujui</button>
          <button className="batal" disabled={nonaktif || sibuk} onClick={() => setRevisi(true)}>Revisi</button>
        </div>
      )}
      {nonaktif && <p className="catatan-kecil">Tombol nonaktif saat putar ulang.</p>}
      {galat && <p className="catatan-kecil galat" role="alert">{galat}</p>}
    </div>
  )
}
