// Hapus = pindah ke arsip (bisa dipulihkan). Selalu dua langkah: lihat dulu apa yang akan dipindah, baru konfirmasi.
import React, { useCallback, useEffect, useRef, useState } from 'react'
import { SERVER_LAMA } from './stage/Keputusan.jsx'

export async function minta(url, isi) {
  try {
    const r = await fetch(url, isi
      ? { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Panggung': '1' }, body: JSON.stringify(isi) }
      : undefined)
    const j = await r.json().catch(() => ({}))
    if (r.status === 404) return { galat: SERVER_LAMA }
    return r.ok ? { data: j } : { galat: j.detail || `Gagal (${r.status}).` }
  } catch { return { galat: 'Server tidak tersambung. Jalankan python main.py lalu coba lagi.' } }
}

export function Hapus({ sasaran, label, selesai }) {
  const [rencana, setRencana] = useState(null)
  const [galat, setGalat] = useState('')
  const [sibuk, setSibuk] = useState(false)

  const jalankan = async (yakin) => {
    setSibuk(true); setGalat('')
    const { data, galat: g } = await minta('/api/hapus', { sasaran, yakin })
    setSibuk(false)
    if (g) { setGalat(g); return }
    if (!yakin) { setRencana(data); return }
    setRencana(null)
    selesai?.()
  }

  return (
    <div className="arsip">
      <button type="button" className="tombol bahaya" disabled={sibuk} onClick={() => jalankan(false)}>{label}</button>
      {rencana && <DialogHapus rencana={rencana} galat={galat} sibuk={sibuk} ya={() => jalankan(true)} batal={() => { setRencana(null); setGalat('') }} />}
      {galat && !rencana && <p className="galat" role="alert">{galat}</p>}
    </div>
  )
}

// Dialog di tengah layar: menyebut isi yang akan dipindah; fokus awal di Batal supaya Enter tidak menghapus.
function DialogHapus({ rencana, galat, sibuk, ya, batal }) {
  const ref = useRef(null), batalRef = useRef(null)
  // autoFocus React berjalan sebelum showModal, jadi fokus dipindah sesudah dialog terbuka
  useEffect(() => { ref.current && !ref.current.open && ref.current.showModal(); batalRef.current?.focus() }, [])
  const ditolak = rencana.tolak.length > 0
  const n = rencana.konten.length
  const h = rencana.hasil || {}
  const adaRencana = rencana.berkas.some((b) => b.startsWith('data/plans/') || b.startsWith('data/briefs/'))
  const apa = rencana.jenis === 'minggu' ? `minggu ${rencana.sasaran}` : rencana.sasaran
  return (
    <dialog ref={ref} className="dialog-hapus" aria-labelledby="j-hapus" onClose={(e) => { e.stopPropagation(); batal() }}>
      <h3 id="j-hapus">{ditolak ? `${apa} tidak bisa dihapus` : `Hapus ${apa}?`}</h3>
      {ditolak ? <ul>{rencana.tolak.map((x) => <li key={x}>{x}</li>)}</ul> : (
        <>
          <dl className="isi-hapus">
            <div><dt>Konten</dt><dd className="angka">{n}</dd></div>
            <div><dt>Video jadi</dt><dd className="angka">{h.video ?? 0}</dd></div>
            <div><dt>Gambar jadi</dt><dd className="angka">{h.gambar ?? 0}</dd></div>
            <div><dt>Naskah</dt><dd className="angka">{h.naskah ?? 0}</dd></div>
          </dl>
          <ul className="daftar-hapus">{rencana.konten.map((k) => <li key={k.id} title={k.judul}><b className="angka">{k.id}</b> {k.status}: {k.judul}</li>)}</ul>
          <p>{adaRencana ? `Rencana dan brief ${rencana.minggu} ikut dipindah. ` : ''}Semuanya masuk Arsip dan bisa dipulihkan.</p>
        </>
      )}
      {galat && <p className="galat" role="alert">{galat}</p>}
      <div className="pilihan">
        <button type="button" className="tombol" ref={batalRef} onClick={batal}>{ditolak ? 'Tutup' : 'Batal'}</button>
        {!ditolak && <button type="button" className="tombol bahaya" disabled={sibuk} onClick={ya}>Hapus {n} konten ke Arsip</button>}
      </div>
    </dialog>
  )
}

export function DaftarArsip({ selesai }) {
  const [daftar, setDaftar] = useState([])
  const [yakin, setYakin] = useState('')
  const [musnah, setMusnah] = useState('')          // arsip yang sedang diminta dihapus selamanya
  const [ketik, setKetik] = useState('')
  const [galat, setGalat] = useState('')

  const musnahkan = async (nama) => {
    setGalat('')
    const { galat: g } = await minta('/api/musnahkan', { nama, ketik })
    if (g) { setGalat(g); return }
    setMusnah(''); setKetik('')
    muat()
  }

  const muat = useCallback(async () => {
    const { data } = await minta('/api/arsip')
    setDaftar(data?.arsip || [])
  }, [])
  useEffect(() => { muat() }, [muat])

  const pulihkan = async (nama) => {
    setGalat('')
    const { galat: g } = await minta('/api/pulihkan', { nama })
    setYakin('')
    if (g) setGalat(g)
    else selesai?.()
    muat()
  }

  return (
    <details className="daftar-arsip" onToggle={(e) => e.currentTarget.open && muat()}>
      <summary>Arsip ({daftar.length})</summary>
      {daftar.length === 0 && <p className="meta">Belum ada yang dihapus.</p>}
      <ul>
        {daftar.map((a) => (
          <li key={a.nama}>
            <span><b className="angka">{a.sasaran}</b> {a.konten.join(', ') || 'rencana saja'} <small className="meta">dihapus {a.waktu?.slice(0, 16)}</small></span>
            {yakin === a.nama
              ? <span className="pilihan"><button type="button" className="tombol" onClick={() => pulihkan(a.nama)}>Ya, pulihkan</button><button type="button" className="tombol" onClick={() => setYakin('')}>Batal</button></span>
              : musnah !== a.nama && (
                <span className="pilihan">
                  <button type="button" className="tombol" onClick={() => { setYakin(a.nama); setMusnah('') }}>Pulihkan</button>
                  <button type="button" className="tombol bahaya" onClick={() => { setMusnah(a.nama); setKetik(''); setGalat('') }}>Hapus selamanya</button>
                </span>
              )}
            {musnah === a.nama && (
              <form className="konfirmasi-arsip" onSubmit={(e) => { e.preventDefault(); musnahkan(a.nama) }}>
                <label htmlFor={`ketik-${a.nama}`}>Tidak bisa dipulihkan lagi, termasuk video dan suaranya. Ketik <b className="angka">{a.sasaran}</b> untuk melanjutkan.</label>
                <input id={`ketik-${a.nama}`} value={ketik} onChange={(e) => setKetik(e.target.value)} autoComplete="off" />
                <span className="pilihan">
                  <button type="submit" className="tombol bahaya" disabled={ketik.trim().toUpperCase() !== String(a.sasaran).toUpperCase()}>Hapus selamanya</button>
                  <button type="button" className="tombol" onClick={() => setMusnah('')}>Batal</button>
                </span>
              </form>
            )}
          </li>
        ))}
      </ul>
      {galat && <p className="galat" role="alert">{galat}</p>}
    </details>
  )
}
