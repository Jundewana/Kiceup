import React, { useCallback, useEffect, useRef, useState } from 'react'
import Panggung from './stage/Panggung.jsx'
import Keputusan, { SERVER_LAMA } from './stage/Keputusan.jsx'
import PanelRencana from './stage/PanelRencana.jsx'
import TombolKerja from './stage/TombolKerja.jsx'
import UbahPermintaan from './stage/UbahPermintaan.jsx'
import Jadwal, { IkonUnggah, kalimatRevisi, keadaanUnggah, namaFormat } from './Jadwal.jsx'
import SemuaKonten, { SARINGAN_AWAL } from './SemuaKonten.jsx'
import Kepala, { HALAMAN } from './Kepala.jsx'
import Panduan from './Panduan.jsx'
import { DaftarArsip, Hapus, minta } from './Arsip.jsx'
import { TambahKonten, UbahKonten } from './KelolaKonten.jsx'
import UnggahSekarang from './UnggahSekarang.jsx'
import Pelajaran from './Pelajaran.jsx'
import Permintaan from './Permintaan.jsx'
import Sambungan from './Sambungan.jsx'
import Mulai from './Mulai.jsx'
import SusunMinggu from './SusunMinggu.jsx'
import Atur from './Atur.jsx'
import Tentang from './Tentang.jsx'
import Tren from './Tren.jsx'
import Laporan from './Laporan.jsx'
import SoundTren from './SoundTren.jsx'
import SuaraNaskah from './SuaraNaskah.jsx'
import { kelompokKonten, menungguPembuka, thumbUrl } from './konten.ts'
import { daftarMinggu, milikMinggu, pilihMinggu } from './minggu.ts'
import { angkaKonten, nadaKonten, tanggalPendek } from './stage/inspektur.ts'
import { aksiTersedia, sedangBekerja } from './stage/nyata.ts'
import { kalimat } from './stage/engine.ts'
import { revisiKejadian, simpulKejadian, NODES } from './stage/topologi.ts'
import { rapikanPesan } from './pesan.ts'

const KEADAAN_TAHAP = { done: 'selesai', now: 'sedang berjalan', todo: 'belum', fail: 'gagal', na: 'tidak perlu' }
const lalu = (ts, now) => {
  const s = Math.max(0, Math.round((now - new Date(ts).getTime()) / 1000))
  return s < 10 ? 'baru saja' : s < 60 ? `${s} dtk lalu` : s < 3600 ? `${Math.floor(s / 60)} mnt lalu` : ts.slice(11, 16).replace(':', '.')
}
const namaSimpul = (id) => NODES.find((n) => n.id === id)?.nama || id
const judulKejadian = (e) => {
  const [a, b] = simpulKejadian(e)
  return a === b ? namaSimpul(a) : `${namaSimpul(a)} ke ${namaSimpul(b)}`
}
// ?tampil=panggung&mode=ulang&kecepatan=16&otomatis=1&minggu=2026-W49 (dipakai juga oleh scripts/rekam.mjs)
const PARAM = (() => {
  const q = new URLSearchParams(window.location.search)
  return { penuh: q.get('tampil') === 'panggung', mode: q.get('mode') === 'ulang' ? 'ulang' : null, kecepatan: Number(q.get('kecepatan')) || null,
    otomatis: q.get('otomatis') === '1', minggu: q.get('minggu'), tanpaKartu: q.get('kartu') === '0' }
})()

const halamanDariAlamat = () => (HALAMAN.includes(window.location.hash.slice(1)) ? window.location.hash.slice(1) : 'panggung')
// Minggu yang dipilih ikut tersimpan di alamat (?minggu=2026-W49), jadi muat ulang tidak membuangnya. Kosong = minggu terbaru.
const simpanMinggu = (m) => {
  const u = new URL(window.location.href)
  if (m) u.searchParams.set('minggu', m)
  else u.searchParams.delete('minggu')
  window.history.replaceState(null, '', u)
}
const tahapJalan = (t) => (t.pekerjaan?.status === 'bekerja' ? t.pekerjaan.tahap : '')   // pekerjaan video sudah tampil lewat t.revisi

// Angka yang dibaca Sadewa, satu baris per platform. Yang tidak diberikan platform ditulis "-", bukan nol.
const angkaTabel = (n, akhir = '') => (n === null || n === undefined ? '-' : `${Math.round(n).toLocaleString('id-ID')}${akhir}`)
function AngkaKonten({ unggahan }) {
  const { baris, total, dibaca } = angkaKonten(unggahan)
  if (!baris.length) return null
  return (
    <section aria-labelledby="h-insights">
      <h4 id="h-insights">Angka: {angkaTabel(total)} tayangan</h4>
      <table className="angka-platform">
        <thead><tr><th scope="col">Platform</th><th scope="col">Tayangan</th><th scope="col">Suka</th><th scope="col">Komentar</th><th scope="col">Dibagikan</th><th scope="col">Ditonton</th></tr></thead>
        <tbody>
          {baris.map((b) => (
            <tr key={b.platform}><th scope="row">{b.platform}</th><td>{angkaTabel(b.tayangan)}</td><td>{angkaTabel(b.suka)}</td><td>{angkaTabel(b.komentar)}</td><td>{angkaTabel(b.dibagikan)}</td><td>{angkaTabel(b.persen_ditonton, '%')}</td></tr>
          ))}
        </tbody>
      </table>
      <p className="meta">Dibaca {dibaca}. Angka bisa terlambat sampai 48 jam; TikTok diperbarui sekitar sekali sehari.</p>
    </section>
  )
}

// Satu baris di atas graf: apa yang menunggu admin, atau satu langkah berikutnya. Tombolnya hanya ID (sudah memuat minggunya);
// judul muncul saat disorot dan di kartu yang dibukanya. Perintah terminal hanya di "Detail teknis".
// Pengecualian admin: penolakan QA yang soal penilaian boleh diloloskan untuk satu konten; tetap harus disetujui tayang sesudahnya.
function LoloskanQA({ id, selesai }) {
  const [sibuk, setSibuk] = useState(false)
  const [galat, setGalat] = useState('')
  const kirim = async () => {
    if (!window.confirm(`Loloskan ${id} walau Yudistira menolaknya?\n\nKonten tetap menunggu persetujuan tayang Anda. Alasan penolakannya tetap tercatat.`)) return
    setSibuk(true); setGalat('')
    try {
      const r = await fetch('/api/loloskan', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id }) })
      if (!r.ok) throw new Error((await r.json()).detail || 'Gagal meloloskan.')
      selesai && selesai()
    } catch (e) { setGalat(e.message) } finally { setSibuk(false) }
  }
  return (
    <div className="loloskan">
      <button type="button" className="tombol" onClick={kirim} disabled={sibuk}>{sibuk ? 'Meloloskan…' : 'Loloskan walau QA menolak'}</button>
      <span className="meta">Anda yang memutuskan; konten tetap menunggu persetujuan tayang.</span>
      {galat && <p role="alert" className="galat">{galat}</p>}
    </div>
  )
}

// Konten yang belum tayang tetapi trennya sudah lewat: diberi tahu di tempat keputusannya, bukan hanya di halaman Tren.
function TrenBasi({ id }) {
  const [pesan, setPesan] = useState('')
  useEffect(() => { fetch('/api/tren/nyangkut').then((r) => (r.ok ? r.json() : {})).then((j) => setPesan(j[id] || '')).catch(() => {}) }, [id])
  return pesan ? <p className="galat" role="status">{pesan} Majukan jadwalnya, ubah, atau hapus.</p> : null
}

function GiliranAnda({ menunggu, lain, sekarang, semua, buka, kosong, susunJadwal }) {
  const antre = [...menunggu, ...lain]
  const ada = antre.length > 0
  return (
    <section className={`giliran ${ada ? 'ada' : ''}`} aria-labelledby="j-giliran">
      <div className="giliran-utama">
        <h2 id="j-giliran">Giliran Anda</h2>
        {ada ? (
          <>
            <p>{antre.length} menunggu keputusan</p>
            <ul>
              {antre.map((t) => (
                <li key={t.id}>
                  <button type="button" className="angka" onClick={() => buka(t.id)} title={t.judul} aria-label={`${t.id}: ${t.judul}`}>{t.id}</button>
                </li>
              ))}
            </ul>
          </>
        ) : kosong ? (
          <>
            <p><b>Belum ada konten.</b> Claude bisa menyusunkan jadwal seminggu untuk Anda setujui.</p>
            <button type="button" className="tombol utama" onClick={susunJadwal}>Susun jadwal</button>
          </>
        ) : sekarang ? <p title={`${sekarang.judul}. ${sekarang.arahan}`}><b>{sekarang.judul}.</b> {sekarang.arahan}</p> : <p className="meta">Tidak ada yang menunggu Anda di minggu ini.</p>}
      </div>
      <details>
        <summary>Semua langkah ({semua.filter((s) => s.status === 'selesai').length} dari {semua.length} selesai)</summary>
        <div className="langkah-panel">
        <ol className="langkah">
          {semua.map((s) => (
            <li key={s.no} className={`${s.status} ${s.pelaku}`}>
              <b>{s.judul}</b>
              <span>{s.pelaku === 'belum_dibuat' ? 'Belum dibuat' : s.detail}</span>
            </li>
          ))}
        </ol>
        {sekarang && <details className="teknis"><summary>Detail teknis</summary><code>{sekarang.perintah}</code></details>}
        </div>
      </details>
    </section>
  )
}

function Pratinjau({ t,papan, catatanRencana, tutup, nonaktif, sesudah }) {
  const ref = useRef(null)
  const revisiGagal = !nonaktif && t.revisi?.status === 'gagal' && t.revisi.mode === 'revisi'
  const aksi = nonaktif || revisiGagal ? [] : ['Kreatif', 'Racik'].flatMap((s) => aksiTersedia(papan, s)).filter((a) => a.id === t.id)
  useEffect(() => { ref.current && !ref.current.open && ref.current.showModal() }, [])
  return (
    <dialog ref={ref} className="pratinjau" onClose={(e) => e.target === ref.current && tutup()}onClick={(e) => e.target === ref.current && ref.current.close()}>
      <div className="isi-pratinjau">
        <div className="layar">
          {t.reel ? <video src={t.reel.url} poster={thumbUrl(t)} controls playsInline preload="metadata" />
            : t.gambar?.length ? (
              <ol className="deret-gambar" tabIndex={0} aria-label={`${t.gambar.length} gambar ${t.id}`}>
                {t.gambar.map((url, i) => (
                  <li key={url}><a href={url} target="_blank" rel="noreferrer"><img src={url} alt={`${t.id}, halaman ${i + 1}`} width="1080" height="1350" /></a></li>
                ))}
              </ol>
            ) : <p className="meta">Belum ada hasil render untuk {t.id}.</p>}
        </div>
        <div className="rincian">
          <header>
            <div>
              <h3>{t.id}: {t.judul}</h3>
              <p className="meta">{namaFormat(t.format)}, pilar {t.pilar}, tayang {tanggalPendek(t.tanggal)} pukul {t.jam}. Status {t.status.toLowerCase()}{t.reel ? `, ${t.reel.mb} MB` : ''}.</p>
            </div>
            <button type="button" className="tombol" onClick={() => ref.current.close()}>Tutup</button>
          </header>
          {!['Tayang', 'Dievaluasi', 'Dibatalkan'].includes(t.status) && <TrenBasi id={t.id} />}
          <section>
            <h4>Tahap</h4>
            <ol className={`tahap-rinci nada-${nadaKonten(t)}`}>
              {t.tahap.map((s) => (
                <li key={s.kunci} className={`${s.state} ${s.kunci}`}><b>{s.label}</b><span>{rapikanPesan(s.info) || KEADAAN_TAHAP[s.state]}</span></li>
              ))}
            </ol>
          </section>
          {t.skor != null && (
            <div className={`hasil-qa ${t.lolos ? 'ok' : 'gagal'}`}>
              <b>Yudistira memberi {t.qa_tahap === 'naskah' ? 'skor naskah' : 'skor'} {t.skor} dari 5: {t.lolos ? 'lolos' : 'ditolak'}</b>
              {t.masalah.length > 0 && <ul>{t.masalah.map((m, i) => <li key={i}>{rapikanPesan(m)}</li>)}</ul>}
              {t.bisa_diloloskan && !nonaktif && <LoloskanQA id={t.id} selesai={sesudah} />}
            </div>
          )}
          {menungguPembuka(t) && (
            <p><b>Videonya menunggu Anda memilih pembuka.</b> <a href="#permintaan" onClick={tutup}>Pilih di Permintaan baru</a></p>
          )}
          {t.voice && <SuaraNaskah key={`suara-${t.id}`} t={t} nonaktif={nonaktif} selesai={sesudah} />}
          <SoundTren key={`sound-${t.id}`} t={t} nonaktif={nonaktif} selesai={sesudah} />
          {t.unggahan && (
            <section>
              <h4>Terunggah di</h4>
              <ul className="unggah-rinci">
                {t.unggahan.map((u) => (
                  <li key={u.platform} className={keadaanUnggah(u)}>
                    <IkonUnggah platform={u.platform} />
                    <b>{u.platform}</b>
                    <span>{keadaanUnggah(u)}</span>
                    {u.url && <a href={u.url} target="_blank" rel="noreferrer">Buka di {u.platform}</a>}
                  </li>
                ))}
              </ul>
            </section>
          )}
          <AngkaKonten unggahan={t.unggahan} />
          {t.caption && <section><h4>Caption</h4><p className="caption">{t.caption}</p><p className="meta">{(t.hashtag || []).join(' ')}</p>
            {!nonaktif && !['Dibatalkan', 'Tayang', 'Dievaluasi'].includes(t.status) && <UbahKonten key={`tulisan-${t.id}-${t.caption}-${(t.hashtag || []).join()}`} t={t} selesai={sesudah} tulisan />}</section>}
          {(t.revisi || t.pekerjaan || aksi.length > 0) && (
            <section>
              <h4>Pekerjaan</h4>
              {t.revisi?.catatan && <p>Permintaan: {t.revisi.catatan}</p>}
              <p className="meta" aria-live="polite">{t.revisi ? kalimatRevisi(t.revisi) : t.pekerjaan ? t.pekerjaan.pesan || t.pekerjaan.tahap : t.status === 'Dirender' && t.gambar?.length ? 'Gambar sudah jadi tetapi belum diperiksa QA.' : 'Belum dikerjakan.'}</p>
              {aksi.map((a) => <TombolKerja key={a.label} label={a.label} kirim={a.kirim} selesai={sesudah} />)}
              {revisiGagal && <UbahPermintaan id={t.id} lama={t.revisi.catatan} selesai={sesudah} />}
            </section>
          )}
          {t.status === 'Direncanakan' && (
            <footer>
              <h4>Putuskan rencana ini</h4>
              <PanelRencana daftar={[t]} minggu={t.minggu} catatanRencana={catatanRencana} nonaktif={nonaktif} selesai={sesudah} />
            </footer>
          )}
          {t.status === 'Siap disetujui' && (
            <footer>
              <h4>Putuskan hasil ini</h4>
              <Keputusan jenis="tayang" id={t.id} nonaktif={nonaktif} selesai={sesudah} />
            </footer>
          )}
          {!nonaktif && !['Tayang', 'Dievaluasi'].includes(t.status) && (
            <section>
              {['Siap disetujui', 'Terjadwal'].includes(t.status) && <UnggahSekarang t={t} selesai={sesudah} />}
              {t.status !== 'Dibatalkan' && <UbahKonten key={`${t.id}-${t.judul}-${t.tanggal}-${t.jam}-${t.status}`} t={t} selesai={sesudah} />}
              <Hapus sasaran={t.id} label={`Hapus ${t.id}`} selesai={() => { ref.current?.close(); sesudah?.() }} />
            </section>
          )}
        </div>
      </div>
    </dialog>
  )
}

export default function App() {
  const [kejadian, setKejadian] = useState([])
  const [langkah, setLangkah] = useState(null)
  const [diagramBuka, setDiagramBuka] = useState(false)      // hanya berarti di layar sempit: diagram tokoh disembunyikan dulu
  const [papan, setPapan] = useState({ awal: true, minggu: '', tugas: [], perlu_anda: [] })
  const [info, setInfo] = useState({ mode: 'live', kecepatan: 1 })
  const [now, setNow] = useState(Date.now())
  const [terputus, setTerputus] = useState(false)
  const [kilat, setKilat] = useState({})
  const [bukaSusun, setBukaSusun] = useState(0)                                // naik = buka formulir Susun jadwal dan gulir ke sana
  const [pilih, setPilih] = useState(null)
  const [halaman, setHalaman] = useState(halamanDariAlamat)
  const [konten, setKonten] = useState(null)
  const [ideTitipan, setIdeTitipan] = useState(null)         // ide dari halaman Tren yang akan diisikan ke Permintaan baru
  const [galatKonten, setGalatKonten] = useState('')
  const [saringan, setSaringan] = useState(SARINGAN_AWAL)
  const [mingguPilih, setMingguPilih] = useState(PARAM.minggu || '')          // '' = selalu minggu terbaru
  const debounce = useRef(null), panggung = useRef(null), tampil = useRef({ minggu: '', terbaru: true, replay: false }), pilihan = useRef(mingguPilih)
  pilihan.current = mingguPilih
  const daftarkan = useCallback((fn) => { panggung.current = fn }, [])

  useEffect(() => {
    const pindah = () => { setHalaman(halamanDariAlamat()); setPilih(null); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', pindah)
    return () => window.removeEventListener('hashchange', pindah)
  }, [])

  const muat = useCallback(async () => {
    const muatMinggu = async () => {
      try {
        const q = pilihan.current ? `?minggu=${encodeURIComponent(pilihan.current)}` : ''
        const [l, p] = await Promise.all([fetch(`/api/langkah${q}`).then((r) => r.json()), fetch(`/api/tugas${q}`).then((r) => r.json())])
        if (q && pilihan.current !== new URLSearchParams(q).get('minggu')) return      // pilihan berganti selama menunggu: jawaban ini basi
        setLangkah(l); setPapan(p)
      } catch { /* server sedang mati: indikator terputus datang dari aliran /events */ }
    }
    const muatKonten = async () => {             // terpisah: server lama belum punya /api/konten, Panggung tetap jalan
      if (PARAM.penuh) return
      try {
        const r = await fetch('/api/konten')
        if (r.ok) { setKonten(await r.json()); setGalatKonten('') }
        else setGalatKonten(r.status === 404 ? SERVER_LAMA : `Daftar konten gagal dimuat (${r.status}).`)
      } catch { setGalatKonten('Server tidak tersambung. Jalankan python main.py') }
    }
    await Promise.all([muatMinggu(), muatKonten()])          // berbarengan: halaman Semua konten tidak menunggu data minggu dulu
  }, [])
  const segarkan = useCallback(() => {          // gabungkan lonjakan kejadian jadi satu pemuatan
    clearTimeout(debounce.current)
    debounce.current = setTimeout(muat, 350)
  }, [muat])

  useEffect(() => {
    let es, batal = false
    const tick = setInterval(() => setNow(Date.now()), 1000)
    ;(async () => {
      try {
        const inf = await (await fetch('/api/info')).json()
        if (batal) return
        setInfo(inf)
        tampil.current.replay = inf.mode !== 'live'
      } catch { setTerputus(true) }
      if (batal) return
      muat()
      es = new EventSource('/events')
      es.onopen = () => setTerputus(false)
      es.onerror = () => setTerputus(true)
      es.onmessage = (m) => {
        const e = JSON.parse(m.data)
        // hanya kejadian minggu yang sedang ditampilkan yang menggerakkan panggung dan masuk aktivitas (putar ulang server: semua)
        if (tampil.current.replay || milikMinggu(e, tampil.current.minggu, tampil.current.terbaru)) {
          setKejadian((k) => [...k, e].slice(-200))
          panggung.current?.(e)
        }
        segarkan()
        if (e.id_tugas) {
          setKilat((k) => ({ ...k, [e.id_tugas]: true }))
          setTimeout(() => setKilat((k) => ({ ...k, [e.id_tugas]: false })), 1600)
        }
      }
      es.addEventListener('selesai', () => es.close())
    })()
    const poll = setInterval(() => { if (!document.hidden) muat() }, 5000)
    return () => { batal = true; es && es.close(); clearInterval(tick); clearInterval(poll) }
  }, [muat, segarkan])

  const replayServer = info.mode !== 'live'
  useEffect(() => {                                                                  // komputer baru: langsung ke halaman Mulai
    if (info.mode !== 'live' || PARAM.penuh || window.location.hash) return
    minta('/api/mulai').then(({ data }) => {
      if (data && !window.location.hash && (!data.claude.masuk || !data.platform.some((p) => p.akun))) window.location.hash = '#mulai'
    })
  }, [info.mode])
  const semua = langkah?.langkah || []
  const sekarang = semua.find((s) => s.status === 'sekarang')
  const menunggu = papan.tugas.filter((t) => papan.perlu_anda.includes(t.id) || menungguPembuka(t))
  const diKonten = halaman === 'konten' && !PARAM.penuh
  const diPelajaran = halaman === 'pelajaran' && !PARAM.penuh
  const diTentang = halaman === 'tentang' && !PARAM.penuh
  const diPermintaan = halaman === 'permintaan' && !PARAM.penuh
  const diSambungan = halaman === 'sambungan' && !PARAM.penuh
  const diMulai = halaman === 'mulai' && !PARAM.penuh
  const diAtur = halaman === 'atur' && !PARAM.penuh
  const diLaporan = halaman === 'laporan' && !PARAM.penuh
  const diPanduan = halaman === 'panduan' && !PARAM.penuh
  const diLain = diKonten || diPelajaran || diTentang || diPermintaan || diSambungan || diLaporan || diMulai || diAtur || diPanduan || (halaman === 'tren' && !PARAM.penuh)              // bukan halaman Panggung
  const semuaTugas = konten?.tugas || papan.tugas
  const daftar = konten ? daftarMinggu(konten.tugas, konten.disusun) : []
  const aktif = pilihMinggu(daftar, mingguPilih || konten?.bawaan)
  const menungguLain = semuaTugas.filter((t) => kelompokKonten(t) === 'anda' && t.minggu !== papan.minggu)   // minggu lain menunggu Anda
  // kotak rincian bisa dibuka dari minggu mana pun (mis. konten minggu lain yang menunggu keputusan)
  const sumber = diKonten ? { minggu: '', tugas: semuaTugas } : { ...papan, tugas: [...papan.tugas, ...semuaTugas.filter((t) => !papan.tugas.some((p) => p.id === t.id))] }
  const ditinjau = sumber.tugas.find((t) => t.id === pilih)
  const menungguSemua = semuaTugas.filter((t) => kelompokKonten(t) === 'anda').length          // semua minggu
  const bekerja = sedangBekerja({ ...papan, tugas: semuaTugas })                                  // pekerjaan di minggu lama ikut dihitung
  const menyusun = ['antre', 'bekerja'].includes(papan.pekerjaan_minggu?.status)
  const keadaan = terputus ?'Server tidak tersambung. Jalankan python main.py'
    : replayServer ? 'Server putar ulang' : bekerja ? `${bekerja} dikerjakan`
      : menyusun ? `${papan.minggu.slice(5)} disusun` : 'Tersambung'
  tampil.current = { minggu: papan.minggu, terbaru: !daftar.length || papan.minggu === daftar[0].minggu, replay: replayServer }

  const susunJadwal = () => { window.location.hash = '#panggung'; setBukaSusun((n) => n + 1) }
  const gantiMinggu = (m) => {
    const baru = m === (konten?.bawaan || daftar[0]?.minggu) ? '' : m               // minggu bawaan = ikuti terus, tanpa menyimpan nama
    setMingguPilih(baru); simpanMinggu(baru); setPilih(null); pilihan.current = baru; muat()
  }
  useEffect(() => {                                                                  // pilihan di alamat yang sudah tidak ada: kembali ke terbaru
    if (daftar.length && mingguPilih && !daftar.some((m) => m.minggu === mingguPilih)) { setMingguPilih(''); simpanMinggu('') }
  }, [daftar.length, mingguPilih])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {                                                                  // riwayat kejadian minggu yang ditampilkan
    if (replayServer || !papan.minggu) return undefined
    let batal = false
    fetch(`/api/kejadian?minggu=${encodeURIComponent(papan.minggu)}`).then((r) => r.json()).then((e) => !batal && setKejadian(e.slice(-200))).catch(() => {})
    return () => { batal = true }
  }, [papan.minggu, replayServer])

  const paramPanggung = { ...PARAM, minggu: papan.minggu || PARAM.minggu }
  const panggungEl = <Panggung key={papan.minggu} papan={papan} param={paramPanggung} daftarkan={daftarkan} sesudahPutusan={segarkan} replayServer={replayServer} penuh={PARAM.penuh} buka={setPilih} />
  const catatanRencana = konten?.catatan_rencana?.[ditinjau?.minggu] ?? (ditinjau?.minggu === papan.minggu ? papan.catatan_rencana : undefined)
  const pratinjau = ditinjau && <Pratinjau key={ditinjau.id} t={ditinjau} papan={sumber} catatanRencana={catatanRencana} tutup={() => setPilih(null)} nonaktif={replayServer} sesudah={segarkan} />
  if (PARAM.penuh) return <>{panggungEl}{pratinjau}</>

  return (
    <div className="app">
      <a className="lewati" href="#isi-utama">Lewati ke isi halaman</a>
      <Kepala halaman={halaman} menunggu={menungguSemua} keadaan={keadaan} nada={terputus ? 'putus' : replayServer || bekerja || menyusun ? 'jalan' : ''}
        minggu={!diLain && { daftar: daftar.length ? daftar : papan.minggu ? [{ minggu: papan.minggu, rentang: '', jumlah: 0, menunggu: 0, terbaru: true }] : [], aktif: aktif || papan.minggu, pilih: gantiMinggu }} />

      {halaman === 'tren' && !PARAM.penuh ? <Tren nonaktif={replayServer} buka={setPilih} buat={(i) => { setIdeTitipan(i); window.location.hash = 'permintaan' }} /> : diLaporan ? <Laporan /> : diPanduan ? <Panduan tugas={konten?.tugas} susunJadwal={susunJadwal} /> : diMulai ? <Mulai nonaktif={replayServer} /> : diAtur ? <Atur nonaktif={replayServer} /> : diSambungan ? <Sambungan nonaktif={replayServer} /> :diPermintaan ? <Permintaan nonaktif={replayServer} tugas={konten?.tugas} sesudah={segarkan} buka={setPilih} ideAwal={ideTitipan} terimaIde={() => setIdeTitipan(null)} /> : diTentang ? <Tentang /> : diPelajaran ? <Pelajaran nonaktif={replayServer} /> : diKonten ? <>
        <SemuaKonten data={konten} galat={galatKonten} saringan={saringan} setSaringan={setSaringan} kilat={kilat} buka={setPilih} kerja={tahapJalan} />
        {!replayServer && <div className="container"><DaftarArsip selesai={segarkan} /></div>}
      </> : <>
      <GiliranAnda menunggu={menunggu} lain={menungguLain} sekarang={sekarang} semua={semua} buka={setPilih} kosong={!papan.awal && !replayServer && !papan.tugas.length && !menyusun} susunJadwal={susunJadwal} />
      <button type="button" className="tombol-diagram" aria-expanded={diagramBuka} onClick={() => setDiagramBuka(!diagramBuka)}>
        {diagramBuka ? 'Sembunyikan diagram tokoh' : 'Lihat diagram tokoh (siapa mengerjakan apa)'}
      </button>
      {diagramBuka && <p className="saran-putar" role="note">Diagram ini lebih terbaca bila ponsel diputar mendatar (landscape).</p>}
      <div className={`panggung-gulir ${diagramBuka ? 'buka' : ''}`}>{panggungEl}</div>

      <main id="isi-utama" tabIndex={-1} className="bawah container">
        <Jadwal minggu={papan.minggu} tugas={papan.tugas} muat={papan.awal && !terputus} susun={papan.pekerjaan_minggu} kilat={kilat} buka={setPilih} kerja={tahapJalan} />
        {!replayServer && <SusunMinggu selesai={segarkan} buka={bukaSusun} />}
        {!replayServer && papan.minggu && (
          <TambahKonten key={`tambah-${papan.minggu}`} minggu={papan.minggu} selesai={segarkan} />
        )}

        <div className="satu-panel">
          <section aria-labelledby="j-aktivitas">
            <h2 id="j-aktivitas">Aktivitas minggu {papan.minggu.slice(5) || 'ini'}</h2>
            <ul className="jejak-aktivitas" aria-live="polite" tabIndex={0} aria-label="Sepuluh kejadian terakhir di minggu ini">
              {kejadian.slice(-10).reverse().map((e, i) => (
                <li key={`${e.ts}-${e.aksi}-${i}`} className={revisiKejadian(e) ? 'revisi' : e.dari === 'Admin' ? 'manusia' : ''}>
                  <b>{judulKejadian(e)}</b>
                  <time dateTime={e.ts}>{lalu(e.ts, now)}</time>
                  <span>{e.id_tugas ? `${e.id_tugas}: ` : ''}{kalimat(e.aksi, e.gambar)}</span>
                </li>
              ))}
            </ul>
            {kejadian.length === 0 && <p className="meta">Belum ada kejadian di minggu ini. Setiap pekerjaan para tokoh tercatat di sini.</p>}
          </section>
        </div>

        {/* Hapus dan Arsip sengaja di ujung halaman, jauh dari "Tambah konten" */}
        {!replayServer && papan.minggu && (
          <section className="kelola-minggu" aria-labelledby="j-kelola">
            <h2 id="j-kelola">Kelola minggu</h2>
            <div>
              <DaftarArsip selesai={segarkan} />
              <Hapus key={papan.minggu} sasaran={papan.minggu} label={`Hapus minggu ${papan.minggu}`} selesai={segarkan} />
            </div>
          </section>
        )}
      </main>
      </>}

      {pratinjau}
    </div>
  )
}
