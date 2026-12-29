import React, { useEffect, useState } from 'react'
import { kirimPutusan } from './Keputusan.jsx'
import { hariJadwal } from './inspektur.ts'
import { ringkasKeputusan } from './rencana.ts'

const PILIHAN = [['setuju', 'Setuju'], ['revisi', 'Revisi'], ['batal', 'Batalkan']]

// Isi gerbang rencana: setiap konten dinilai sendiri, dikirim sekali. Menulis lewat POST /api/putusan → dalang/persetujuan.py.
export default function PanelRencana({ daftar, minggu, catatanRencana = [], nonaktif, selesai, onMenulis }) {
  const [pilihan, setPilihan] = useState({})
  const mulaiMemilih = Object.keys(pilihan).length > 0
  // sekali admin mulai memilih, kartu ditahan: konten lain yang jadi tidak boleh mengganti panel ini dan menghapus ketikannya
  useEffect(() => { if (!mulaiMemilih) return undefined; onMenulis?.(true); return () => onMenulis?.(false) }, [mulaiMemilih])  // eslint-disable-line react-hooks/exhaustive-deps
  const [catatan, setCatatan] = useState({})
  const [sibuk, setSibuk] = useState(false)
  const [galat, setGalat] = useState('')
  const { keputusan, label, siap } = ringkasKeputusan(daftar, pilihan, catatan)
  const adaRevisi = keputusan.some((k) => k.putusan === 'revisi')

  const kirim = async (e) => {
    e.preventDefault()
    setSibuk(true); setGalat('')
    const pesan = await kirimPutusan({ jenis: 'rencana', minggu, keputusan })
    if (pesan) setGalat(pesan)
    else selesai?.()
    setSibuk(false)
  }

  return (
    <form className="rencana" onSubmit={kirim}>
      <p className="setuju-judul">Rencana minggu {minggu}: {daftar.length} konten</p>
      {catatanRencana.map((c) => <p key={c} className="setuju-meta">{c}</p>)}
      <ol>
        {daftar.map((t) => {
          const putusan = pilihan[t.id] || 'setuju'
          return (
            <li key={t.id} data-konten={t.id} data-putusan={putusan}>
              <p className="rencana-meta"><span className="angka">{t.id}</span><span>{hariJadwal(t.tanggal)} {(t.jam || '').replace(':', '.')}</span><span>{t.pilar}</span></p>
              <p className="rencana-judul">{t.judul}</p>
              {t.tren && <p className="rencana-tren"><b>Tren: {t.tren.nama}.</b> {t.tren.jembatan}</p>}
              {(t.peringatan || []).map((p) => <p key={p} className="rencana-peringatan">{p}</p>)}
              {t.alasan && <details><summary>Alasan Kresna</summary><p>{t.alasan}</p></details>}
              <div className="pilih" role="group" aria-label={`Keputusan ${t.id}`}>
                {PILIHAN.map(([nilai, nama]) => (
                  <button key={nilai} type="button" data-nilai={nilai} aria-pressed={putusan === nilai} disabled={nonaktif || sibuk}
                    onClick={() => setPilihan((p) => ({ ...p, [t.id]: nilai }))}>{nama}</button>
                ))}
              </div>
              {putusan === 'revisi' && (
                <label>Yang perlu diubah
                  <textarea value={catatan[t.id] || ''} onChange={(e) => setCatatan((c) => ({ ...c, [t.id]: e.target.value }))} rows={2} maxLength={300} autoFocus />
                </label>
              )}
              {putusan === 'batal' && <p className="catatan-kecil">Dibatalkan tidak bisa dikembalikan.</p>}
            </li>
          )
        })}
      </ol>
      <div className="rencana-kirim keputusan">
        {adaRevisi && <p className="catatan-kecil">Sesudah dikirim, Kresna menulis ulang yang direvisi, lalu memintanya lagi ke Anda.</p>}
        {galat && <p className="catatan-kecil galat" role="alert">{galat}</p>}
        {nonaktif && <p className="catatan-kecil">Tombol nonaktif saat putar ulang.</p>}
        <button type="submit" className="setujui" disabled={nonaktif || sibuk || !siap}>{label}</button>
      </div>
    </form>
  )
}
