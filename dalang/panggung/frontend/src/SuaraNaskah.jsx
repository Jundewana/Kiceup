// Voice over sebelum video dibuat: naskah (saran Cepot, diubah, atau dari nol) dan suaranya (AI atau rekaman sendiri).
import React, { useEffect, useRef, useState } from 'react'
import { minta } from './Arsip.jsx'

const jam = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`

export const JEDA_SIMPAN = 1500
const jumlahKata = (s) => s.trim().split(/\s+/).filter(Boolean).length
// sama dengan batas naskah_suara.MIN_KATA/MAKS_KATA; di luar itu server menolak, jadi tidak disimpan sendiri
export const bolehSimpan = (s) => { const n = jumlahKata(s); return n >= 3 && n <= 360 }

const keBase64 =(blob) => new Promise((ok, gagal) => {
  const r = new FileReader()
  r.onload = () => ok(String(r.result).split(',')[1] || '')
  r.onerror = () => gagal(r.error)
  r.readAsDataURL(blob)
})

export default function SuaraNaskah({ t, nonaktif, selesai }) {
  const [d, setD] = useState(null)                // keadaan tersimpan di server
  const [teks, setTeks] = useState('')
  const [cek, setCek] = useState({ peringatan: [], detik: 0 })
  const [galat, setGalat] = useState('')
  const [sibuk, setSibuk] = useState('')          // tulisan tombol yang sedang bekerja
  const [lama, setLama] = useState(null)          // detik berjalan saat merekam; null = tidak merekam
  const [versi, setVersi] = useState(0)           // rekaman baru: pemutar memuat ulang
  const perekam = useRef(null), kotak = useRef(null)

  const terapkan = (data) => { setD(data); setTeks(data.teks); setCek(data) }

  useEffect(() => {
    let batal = false
    minta(`/api/suara/${t.id}`).then(({ data, galat: g }) => { if (!batal) g ? setGalat(g) : terapkan(data) })
    return () => {
      batal = true
      const p = perekam.current                    // dialog ditutup saat merekam: mikrofon dimatikan, tidak diunggah
      if (p) { p.onstop = null; p.stream.getTracks().forEach((x) => x.stop()) }
    }
  }, [t.id])

  const diubah = d && teks.trim() !== d.teks
  const teksKini = useRef(teks), belum = useRef(false)
  teksKini.current = teks
  belum.current = Boolean(diubah) && bolehSimpan(teks)

  const simpanDiam = async (isi) => {              // tersimpan sendiri: dulu naskah ketikan hilang bila tombol Simpan terlewat (T52-08)
    const { data, galat: g } = await minta('/api/suara', { id: t.id, aksi: 'simpan', teks: isi })
    if (g) { setGalat(g); return }
    setGalat(''); setD(data)
    if (teksKini.current.trim() === data.teks) setCek(data)
    selesai?.()
  }

  useEffect(() => {                                // peringatan muncul saat mengetik, lalu naskah disimpan sendiri saat jeda mengetik
    if (!diubah) { if (d) setCek(d); return undefined }
    const jeda = setTimeout(async () => {
      const { data } = await minta('/api/suara', { id: t.id, aksi: 'periksa', teks })
      if (data) setCek(data)
    }, 500)
    const simpan = bolehSimpan(teks) && !nonaktif ? setTimeout(() => simpanDiam(teks), JEDA_SIMPAN) : null
    return () => { clearTimeout(jeda); if (simpan) clearTimeout(simpan) }
  }, [teks, d])  // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => () => {                          // dialog ditutup sebelum jeda habis: tetap disimpan
    if (belum.current) minta('/api/suara', { id: t.id, aksi: 'simpan', teks: teksKini.current })
  }, [t.id])

  useEffect(() => {
    if (lama === null) return undefined
    const tik = setTimeout(() => setLama((s) => (s === null ? null : s + 1)), 1000)
    return () => clearTimeout(tik)
  }, [lama])

  const kirim = async (isi, label) => {
    setSibuk(label); setGalat('')
    const { data, galat: g } = await minta('/api/suara', { id: t.id, ...isi })
    setSibuk('')
    if (g) { setGalat(g); return false }
    terapkan(data); selesai?.()
    return true
  }

  const unggah = async (blob) => {
    if (await kirim({ aksi: 'rekaman', data: await keBase64(blob) }, 'Menyimpan rekaman')) setVersi((v) => v + 1)
  }

  const mulaiRekam = async () => {
    setGalat('')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const p = new MediaRecorder(stream), potongan = []
      p.ondataavailable = (e) => potongan.push(e.data)
      p.onstop = () => {
        stream.getTracks().forEach((x) => x.stop())
        perekam.current = null
        setLama(null)
        unggah(new Blob(potongan, { type: p.mimeType }))
      }
      perekam.current = p
      p.start()
      setLama(0)
    } catch { setGalat('Mikrofon tidak bisa dipakai. Izinkan mikrofon di peramban, atau unggah berkas audio.') }
  }

  if (!d) return galat ? <p className="catatan-kecil galat" role="alert">{galat}</p> : null
  const mati = nonaktif || Boolean(sibuk) || lama !== null

  return (
    <section className="suara-naskah" aria-labelledby={`h-suara-${t.id}`}>
      <h4 id={`h-suara-${t.id}`}>Naskah dan suara</h4>
      <textarea ref={kotak} rows={5} value={teks} disabled={nonaktif} aria-label={`Naskah voice over ${t.id}`}
        placeholder="Tulis kalimat yang akan diucapkan di video" onChange={(e) => setTeks(e.target.value)} />
      <p className="meta" aria-live="polite">
        Kira-kira {cek.detik} detik. {diubah
          ? (bolehSimpan(teks) ? 'Menyimpan sendiri sesudah Anda berhenti mengetik.' : 'Belum disimpan: naskah harus 3 sampai 360 kata.')
          : d.diubah ? 'Tersimpan. Naskah Anda, tidak akan diubah Nakula.' : 'Saran Cepot.'}
      </p>
      {cek.peringatan.length > 0 && (
        <ul className="suara-peringatan">{cek.peringatan.map((p) => <li key={p}>{p}</li>)}</ul>
      )}
      <div className="suara-aksi">
        {diubah && <button type="button" className="tombol" disabled={mati} onClick={() => kirim({ aksi: 'simpan', teks }, 'Menyimpan naskah')}>Simpan naskah</button>}
        {(d.diubah || diubah) && <button type="button" className="tombol" disabled={mati} onClick={() => kirim({ aksi: 'saran' }, 'Mengembalikan saran')}>Pakai saran Cepot</button>}
        {teks && <button type="button" className="tombol" disabled={mati} onClick={() => { setTeks(''); kotak.current?.focus() }}>Tulis dari nol</button>}
      </div>

      <fieldset disabled={mati}>
        <legend>Suara</legend>
        <label><input type="radio" name={`suara-${t.id}`} checked={d.suara === 'tts'} onChange={() => kirim({ aksi: 'pilih', suara: 'tts' }, 'Menyimpan pilihan')} /> Suara AI</label>
        <label><input type="radio" name={`suara-${t.id}`} checked={d.suara === 'manusia'} disabled={!d.rekaman} onChange={() => kirim({ aksi: 'pilih', suara: 'manusia' }, 'Menyimpan pilihan')} /> Suara saya{d.rekaman ? '' : ' (rekam dulu)'}</label>
      </fieldset>
      {d.rekaman && <audio key={versi} controls preload="metadata" src={`/media/${t.id}/suara.wav?v=${versi}`} />}
      <div className="suara-aksi">
        {lama === null
          ? <button type="button" className="tombol" disabled={mati} onClick={mulaiRekam}>{d.rekaman ? 'Rekam ulang' : 'Rekam suara saya'}</button>
          : <button type="button" className="tombol merekam" onClick={() => perekam.current?.stop()}>Selesai merekam <span className="angka">{jam(lama)}</span></button>}
        <label className="tombol">
          Unggah audio
          <input type="file" className="visually-hidden" accept="audio/*" disabled={mati} onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) unggah(f) }} />
        </label>
      </div>
      {d.suara === 'manusia' && <p className="meta">Baca naskah di atas saat merekam. Bila ucapannya jauh berbeda, teks video mengikuti ucapan Anda.</p>}
      {sibuk && <p className="meta" role="status">{sibuk}</p>}
      {galat && <p className="catatan-kecil galat" role="alert">{galat}</p>}
    </section>
  )
}
