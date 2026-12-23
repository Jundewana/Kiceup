// Halaman Tentang: profil tokoh, alur kerja, pengaman, dan angka nyata. Untuk orang yang baru melihat Panggung.
// Tulis hanya yang benar-benar sudah ada; yang belum dibangun disebut di bagiannya sendiri. Angka datang dari /api/tentang.
import React, { useEffect, useState } from 'react'
import { minta } from './Arsip.jsx'

// Urutan = jalur kerja yang digambar Panggung. `gerbang` = giliran manusia.
const ALUR = [
  { nama: 'Dalang', peran: 'Orkestrator', tugas: 'Mengatur urutan kerja: kapan tiap tokoh tampil dan kapan harus menunggu Anda.',
    asal: 'Pengendali wayang yang menggerakkan semua tokoh.', teknis: 'Program Python; pesan bebas di chat dipahami Gemini.' },
  { nama: 'Anoman', peran: 'Peneliti tren', tugas: 'Mengumpulkan kabar dari web publik: tren, momen, gaya pembuka, dan pengamatan pesaing.',
    asal: 'Duta dan pengintai yang membawa kabar dari luar.', teknis: 'Claude Code (kuota Pro).' },
  { nama: 'Kresna', peran: 'Penyusun strategi', tugas: 'Menyusun kalender tujuh hari. Tiap konten diberi empat ide, lalu satu dipilih.',
    asal: 'Penasihat dan ahli strategi.', teknis: 'Claude Code (kuota Pro).' },
  { gerbang: true, nama: 'Persetujuan rencana', peran: 'Admin', tugas: 'Setuju, minta revisi, atau batalkan tiap konten. Tanpa ini tidak ada naskah yang ditulis.' },
  { nama: 'Cepot', peran: 'Penulis naskah', tugas: 'Menulis cerita, teks layar, keterangan, dan tagar dari ide yang dipilih.',
    asal: 'Punakawan Sunda yang jenaka dan pandai bicara.', teknis: 'Gemini 3.1 Flash Lite (tingkat gratis).' },
  { nama: 'Nakula', peran: 'Pembuat video dan gambar', tugas: 'Membuat video animasi atau dari footage dengan narasi, juga poster dan carousel.',
    asal: 'Ksatria rupawan yang mengurus keindahan.', teknis: 'Claude Code (kuota Pro), Remotion, suara Gemini atau Edge.' },
  { nama: 'Yudistira', peran: 'Penjaga kejujuran', tugas: 'Menolak fakta karangan, kontak salah, dan cerita yang putus; memberi catatan untuk hal ringan.',
    asal: 'Yang paling jujur di antara Pandawa.', teknis: 'Pemeriksaan program, Groq gpt-oss-120b; keutuhan cerita dinilai Claude Code.' },
  { gerbang: true, nama: 'Persetujuan tayang', peran: 'Admin', tugas: 'Melihat hasil jadi, lalu menyetujui atau meminta revisi. Tidak ada yang tayang tanpa langkah ini.' },
  { nama: 'Gatotkaca', peran: 'Pengunggah', tugas: 'Mengantar konten yang disetujui ke Instagram, TikTok, Facebook, dan YouTube, hanya ke akun yang didaftarkan.',
    asal: 'Bisa terbang, jadi ia yang mengantar.', teknis: 'API resmi Meta, Buffer, dan YouTube; tanpa model.' },
  { nama: 'Sadewa', peran: 'Pembaca Insights', tugas: 'Membaca angka konten yang sudah tayang dan meringkasnya untuk riset berikutnya.',
    asal: 'Berilmu dan pandai membaca tanda.', teknis: 'API resmi Meta, hanya membaca; tanpa model.' },
]

const PENGAMAN = [
  ['Fakta tidak dikarang', 'Angka di seri fakta dan selingan hanya boleh bila ada sumbernya. Skit dan lore memang fiksi.'],
  ['Manusia yang memutuskan', 'Dua persetujuan wajib: sebelum naskah ditulis dan sebelum konten tayang. Bila pemeriksa kualitas menolak karena penilaian (bukan soal hukum atau berkas rusak), admin boleh meloloskan satu konten, dan alasan penolakannya tetap tercatat.'],
  ['Cerita harus utuh', 'Pertanyaan tanpa jawaban, penutup yang tidak nyambung, dan ajakan yang lepas ditolak.'],
  ['Tidak itu-itu saja', 'Pembuka bergaya iklan ditolak; satu tema paling banyak sekali per dua minggu di tiap pilar.'],
  ['Hak cipta dijaga', 'Footage dan musik harus tercatat lisensinya.'],
]

const BELUM = [
  'Mengunggah sesuai jadwal saat Panggung mati (yang terlewat paling lama sehari menyusul saat dinyalakan)',
  'Tim lapangan dan rekaman sendiri',
  'Mengunggah ke X dan Threads',
  'Membaca angka TikTok dan Facebook; Sadewa baru membaca Instagram dan YouTube',
  'YouTube untuk umum: video yang disetujui baru terunggah ke kanal tes, bukan kanal resmi',
  'Bukti bahwa konten ini menaikkan jangkauan atau pesanan; datanya belum cukup',
]

const tanggal = (t) => (t ? new Date(`${t}T00:00:00`).toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' }) : '')

export default function Tentang() {
  const [data, setData] = useState(null)
  const [galat, setGalat] = useState('')
  useEffect(() => {
    minta('/api/tentang').then(({ data: d, galat: g }) => (g ? setGalat(g) : setData(d)))
  }, [])

  return (
    <main className="tentang container">
      <header>
        <h2>Satu dalang, banyak tokoh</h2>
        <p>Sekumpulan agen AI yang meriset, menulis, membuat, dan memeriksa konten Gang Sakedap: skit receh, fakta aneh, lore, dan selingan pengetahuan.</p>
      </header>

      <section aria-labelledby="t-alur">
        <h3 id="t-alur">Siapa mengerjakan apa</h3>
        <ol className="tentang-alur">
          {ALUR.map((a) => (
            <li key={a.nama} className={a.gerbang ? 'gerbang' : undefined}>
              <p className="siapa"><b>{a.nama}</b> <span>{a.peran}</span></p>
              <p>{a.tugas}</p>
              {a.asal && <p className="meta">{a.asal}</p>}
              {a.teknis && <details><summary className="meta">Detail teknis</summary><p className="meta">{a.teknis}</p></details>}
            </li>
          ))}
        </ol>
        <p className="meta">Sesudah Sadewa, alurnya kembali ke Anoman untuk minggu berikutnya.</p>
      </section>

      <section aria-labelledby="t-aman">
        <h3 id="t-aman">Pengaman</h3>
        <dl className="tentang-aman">
          {PENGAMAN.map(([judul, isi]) => <div key={judul}><dt>{judul}</dt><dd>{isi}</dd></div>)}
        </dl>
      </section>

      <section aria-labelledby="t-ajar">
        <h3 id="t-ajar">Belajar dari keputusan Anda</h3>
        <p>Catatan revisi Anda dirangkum menjadi usulan pelajaran pendek. Hanya yang Anda setujui yang dibaca agen pada pekerjaan
          berikutnya, dan bisa diubah atau dicabut di halaman <a href="#pelajaran">Pelajaran</a>.</p>
        {data && (
          <p><b className="angka">{data.pelajaran.aktif}</b> pelajaran dipakai dan <b className="angka">{data.pelajaran.usulan}</b> usulan
            menunggu keputusan.</p>
        )}
        <p className="meta">Saat ini baru Cepot dan Nakula yang membacanya. Modelnya tidak dilatih ulang; pelajaran hanya ditambahkan ke
          arahan kerja, dan pengaruhnya pada hasil belum terukur.</p>
      </section>

      <section aria-labelledby="t-angka">
        <h3 id="t-angka">Angka saat ini</h3>
        {galat && <p className="meta">{galat}</p>}
        {data && (
          <>
            <p><b className="angka">{data.konten}</b> konten dari <b className="angka">{data.minggu}</b> minggu uji;{' '}
              <b className="angka">{data.terjadwal}</b> menunggu jadwal dan <b className="angka">{data.tayang}</b> sudah diunggah ke akun tes.</p>
            <table className="tentang-eval">
              <caption>Hasil uji tiap agen, dari uji penuh terakhir</caption>
              <thead><tr><th scope="col">Tokoh</th><th scope="col">Skor</th><th scope="col">Kasus</th><th scope="col">Tanggal</th></tr></thead>
              <tbody>
                {data.eval.map((e) => (
                  <tr key={e.agen}>
                    <th scope="row">{e.tokoh}</th>
                    <td className="angka">{e.skor === null ? 'belum diuji penuh' : e.skor.toLocaleString('id-ID')}</td>
                    <td className="angka">{e.skor === null ? e.kasus : e.diukur}</td>
                    <td>{tanggal(e.tanggal)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="meta">Skor 0 sampai 100 dari pemeriksaan otomatis atas kasus uji buatan sendiri. Skor ini tidak mengukur lucu atau
              menariknya konten, dan skor lama belum memuat aturan yang ditambahkan sesudah tanggalnya.</p>
          </>
        )}
        <p className="meta">Tidak ada biaya tambahan selama prototipe: layanan AI tingkat gratis dan langganan Claude yang sudah ada.</p>
      </section>

      <section aria-labelledby="t-belum">
        <h3 id="t-belum">Belum dibangun atau belum terbukti</h3>
        <ul className="tentang-belum">{BELUM.map((b) => <li key={b}>{b}</li>)}</ul>
      </section>
    </main>
  )
}
