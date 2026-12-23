// Panduan untuk pemakai baru: tujuh langkah dari komputer baru sampai video tayang. Yang sudah dikerjakan dicentang dari keadaan aslinya.
import React, { useEffect, useState } from 'react'
import { minta } from './Arsip.jsx'

const RENCANA = ['Direncanakan', 'Revisi rencana', 'Dibatalkan']
const DISETUJUI = ['Terjadwal', 'Tayang', 'Dievaluasi']

function susun(d, tugas, susunJadwal) {
  const ada = (cek) => tugas.some((t) => cek(t.status))
  return [
    { judul: 'Masuk ke Claude', selesai: !!d?.claude.masuk, ke: '#mulai', tombol: 'Buka Mulai',
      isi: 'Claude yang meriset dan membuat videonya, memakai langganan Anda sendiri (Pro cukup). Tekan Masuk ke Claude, lalu selesaikan di jendela yang terbuka.' },
    { judul: 'Pilih akun tujuan', selesai: !!d?.platform.some((p) => p.akun), ke: '#mulai', tombol: 'Buka Mulai',
      isi: 'Sambungkan Instagram, TikTok, Facebook, atau YouTube di Buffer, tempel satu kuncinya, lalu pilih akunnya. Akun yang tidak dipilih tidak akan pernah diunggahi.' },
    { judul: 'Bentuk tokoh dan gayanya', pilihan: true, ke: '#atur', tombol: 'Buka Atur',
      isi: 'Tulis maunya dengan kalimat biasa, misalnya “buat tokoh ibu kantin yang hafal utang semua orang”. Claude mengusulkan, Anda yang menerapkan. Tokoh bawaannya juga sudah siap dipakai.' },
    { judul: 'Susun jadwal seminggu', selesai: tugas.length > 0, aksi: susunJadwal, tombol: 'Susun jadwal',
      isi: 'Claude meriset tren, lalu mengusulkan 5 sampai 7 konten. Hanya perlu satu video? Pakai Permintaan baru.' },
    { judul: 'Setujui rencananya', selesai: ada((s) => !RENCANA.includes(s)), ke: '#panggung', tombol: 'Buka Panggung',
      isi: 'Konten yang menunggu Anda disebut di baris Giliran Anda. Pilih Setuju, Revisi, atau Batalkan. Naskah baru ditulis sesudah Anda setuju.' },
    { judul: 'Buat videonya, lalu tonton', selesai: ada((s) => DISETUJUI.includes(s)), ke: '#konten', tombol: 'Buka Semua konten',
      isi: 'Buka kontennya, tekan Buat video, dan tunggu sampai jadi. Tonton sampai habis sebelum menyetujui. Kalau ada yang kurang, tulis catatannya dan videonya diperbaiki.' },
    { judul: 'Biarkan Panggung menyala', selesai: ada((s) => ['Tayang', 'Dievaluasi'].includes(s)), ke: '#sambungan', tombol: 'Lihat status akun',
      isi: 'Video terbit pada jam tayangnya selama logo Mang Galon ada di dekat jam komputer; jendelanya sendiri boleh ditutup. Yang terlewat paling lama sehari menyusul saat Panggung dibuka lagi.' },
  ]
}

const MACET = [
  ['Pengerjaannya berhenti atau gagal', 'Buka kontennya, baca pesannya, lalu tekan Coba lagi.'],
  ['Ada tulisan menunggu kuota Claude', 'Jatah pemakaian Claude Anda sedang habis. Biarkan Panggung menyala; pekerjaannya lanjut sendiri sesudah kuotanya pulih.'],
  ['Videonya tidak terbit', 'Pastikan kontennya sudah Anda setujui, Panggung menyala saat jam tayang, dan akunnya siap di halaman Sambungan.'],
  ['Halamannya tidak bisa dibuka', 'Klik dua kali Panggung Dalang di layar utama, lalu tunggu beberapa detik.'],
  ['Terlanjur mengubah tokoh atau gaya', 'Di halaman Atur, perubahan terakhir bisa diurungkan.'],
]

export default function Panduan({ tugas, susunJadwal }) {
  const [d, setD] = useState(null)
  const [galat, setGalat] = useState('')
  useEffect(() => { minta('/api/mulai').then((r) => (r.galat ? setGalat(r.galat) : setD(r.data))) }, [])
  const siap = (d || galat) && tugas
  const langkah = susun(d, tugas || [], susunJadwal)
  const kini = siap && !galat ? langkah.findIndex((l) => !l.selesai && !l.pilihan) : -1
  return (
    <main id="isi-utama" tabIndex={-1} className="panduan container">
      <header>
        <h2>Dari komputer baru sampai video tayang</h2>
        <p>Tujuh langkah. Anda memutuskan dua kali: saat rencananya jadi dan saat videonya jadi.</p>
      </header>
      {galat && <p className="galat" role="alert">{galat}</p>}
      <ol className="panduan-langkah" aria-busy={!siap}>
        {langkah.map((l, i) => (
          <li key={l.judul} className={siap && l.selesai ? 'selesai' : i === kini ? 'kini' : ''} aria-current={i === kini ? 'step' : undefined}>
            <span className="nomor angka" aria-hidden="true">{siap && l.selesai ? <svg viewBox="0 0 16 16" width="16" height="16"><path d="M3 8.5 6.5 12 13 4.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg> : i + 1}</span>
            <div>
              <h3>{l.judul}{l.pilihan && <span className="meta"> boleh dilewati</span>}{siap && l.selesai && <span className="visually-hidden"> (sudah)</span>}</h3>
              <p>{l.isi}</p>
            </div>
            {l.aksi ? <button type="button" className={`tombol ${i === kini ? 'utama' : ''}`} onClick={l.aksi}>{l.tombol}</button>
              : <a className={`tombol ${i === kini ? 'utama' : ''}`} href={l.ke}>{l.tombol}</a>}
          </li>
        ))}
      </ol>
      <section aria-labelledby="p-macet">
        <h2 id="p-macet">Kalau macet</h2>
        <dl className="tentang-aman">{MACET.map(([judul, isi]) => <div key={judul}><dt>{judul}</dt><dd>{isi}</dd></div>)}</dl>
      </section>
    </main>
  )
}
