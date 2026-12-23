// Halaman Laporan: angka kerja nyata untuk eval akhir. Hanya membaca /api/laporan; "Simpan PDF" lewat cetak peramban.
import React, { useEffect, useState } from 'react'
import { tanggalPendek } from './stage/inspektur.ts'

const FORMAT = { reels_broll: 'Reels', reels_bicara: 'Reels orang bicara', before_after: 'Sebelum dan sesudah', story: 'Story', carousel: 'Carousel', poster: 'Poster' }
const persen = (a, b) => (b ? `${Math.round((a / b) * 100)}%` : '-')
const ribuan = (n) => n.toLocaleString('id-ID')

export default function Laporan() {
  const [d, setD] = useState(null)
  const [galat, setGalat] = useState('')
  useEffect(() => {
    fetch('/api/laporan').then((r) => (r.ok ? r.json() : Promise.reject(r.status))).then(setD)
      .catch(() => setGalat('Laporan tidak bisa dimuat. Pastikan server Panggung versi terbaru sudah dinyalakan ulang.'))
  }, [])
  return (
    <main id="isi-utama" tabIndex={-1} className="laporan container">
      <header>
        <h2>Laporan kerja</h2>
        {d && <p className="meta">Dihitung dari riwayat papan sejak {tanggalPendek(d.sejak || '')}, termasuk konten uji dan yang sudah diarsipkan.</p>}
        <button type="button" className="tombol" onClick={() => window.print()}>Simpan PDF</button>
      </header>
      {galat && <p className="galat" role="alert">{galat}</p>}
      {d && <>
        <dl className="angka-laporan">
          <div><dt>Konten sampai jadi</dt><dd>{d.jadi}<span className="meta"> dari {d.dibuat} yang dibuat</span></dd></div>
          <div><dt>Lolos tanpa revisi</dt><dd>{persen(d.lolos_langsung, d.jadi)}<span className="meta"> ({d.lolos_langsung} konten)</span></dd></div>
          <div><dt>Disetujui admin</dt><dd>{d.disetujui}</dd></div>
          <div><dt>Disetujui sampai siap ditinjau</dt><dd>{d.menit_median ?? '-'}<span className="meta"> menit (nilai tengah, termasuk waktu menunggu)</span></dd></div>
          <div><dt>Biaya berbayar tercatat</dt><dd>US${d.biaya_usd.toFixed(2)}<span className="meta"> (perkiraan; kuota Claude Pro tidak termasuk)</span></dd></div>
        </dl>
        <h3>Jenis konten yang jadi</h3>
        <p>{Object.entries(d.format).map(([k, v]) => `${FORMAT[k] || k}: ${v}`).join(', ') || 'Belum ada.'}</p>
        <h3>Pemeriksaan</h3>
        <p>Yudistira menolak {d.ditolak.qa} kali sebelum sampai ke admin; admin meminta revisi {d.ditolak.admin} kali.</p>
        {d.catatan_admin.length > 0 && <div className="layar-saja">          {/* catatan mentah admin, bahasanya santai: tidak ikut PDF */}
          <h3>Permintaan revisi terakhir (tidak ikut PDF)</h3>
          <ul>{d.catatan_admin.map((c, i) => <li key={i}><span className="meta angka">{c.id}, {tanggalPendek(c.waktu)}</span> {c.isi}</li>)}</ul>
        </div>}
        <h3>Pemakaian model</h3>
        <table>
          <thead><tr><th scope="col">Model</th><th scope="col">Panggilan</th><th scope="col">Token</th></tr></thead>
          <tbody>{d.model.map((m) => <tr key={m.model}><td>{m.model}</td><td className="angka">{ribuan(m.panggilan)}</td><td className="angka">{ribuan(m.token)}</td></tr>)}</tbody>
        </table>
        <p>Pembuatan video dan gambar (Nakula): {d.claude.panggilan} panggilan, {d.claude.menit} menit kerja untuk {d.claude.konten} konten.</p>
        <p className="meta">Skor uji tiap agen ada di halaman <a href="#tentang">Tentang</a>.</p>
      </>}
    </main>
  )
}
