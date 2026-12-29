// Halaman Permintaan baru: kiri = satu kalimat kebutuhan dan bahannya; kanan = jalur pengerjaan permintaan itu sampai videonya jadi.
import React, { useEffect, useState } from 'react'
import { minta } from './Arsip.jsx'
import { menungguPembuka, thumbUrl, urutPermintaan } from './konten.ts'
import { tanggalPendek } from './stage/inspektur.ts'
import { tebakBentuk, tebakPilar } from './tebak.ts'

const PILAR = { skit: 'Skit receh', fakta: 'Fakta aneh', lore: 'Lore', selingan: 'Selingan' }
const BENTUK = { video: 'Video tegak', carousel: 'Carousel', poster: 'Poster', foto: 'Foto apa adanya' }
const BAHAN = {
  video: { jenis: 'image/*,video/*,audio/*', judul: 'Pilih foto, video, atau suara Anda', ket: 'Bisa diseret ke sini. Video minimal 12 detik (satu foto dihitung 4 detik); tanpa berkas, hasilnya animasi.' },
  foto: { jenis: 'image/*', judul: 'Pilih foto Anda', ket: 'Ditayangkan tanpa desain; lebih dari satu foto jadi carousel (maksimal 10).' },
}

// Foto dibuat tegak, maksimal 1920 px, JPEG, tanpa EXIF (lokasi GPS ikut terbuang) sebelum meninggalkan perangkat
async function rapikan(f) {
  const gambar = await createImageBitmap(f, { imageOrientation: 'from-image' })
  const skala = Math.min(1, 1920 / Math.max(gambar.width, gambar.height))
  const kanvas = document.createElement('canvas')
  kanvas.width = Math.round(gambar.width * skala); kanvas.height = Math.round(gambar.height * skala)
  const k = kanvas.getContext('2d')
  k.fillStyle = 'white'; k.fillRect(0, 0, kanvas.width, kanvas.height)
  k.drawImage(gambar, 0, 0, kanvas.width, kanvas.height)
  const isi = await new Promise((jadi) => kanvas.toBlob(jadi, 'image/jpeg', 0.92))
  return new File([isi], f.name.replace(/\.[^.]+$/, '') + '.jpg', { type: 'image/jpeg', lastModified: f.lastModified })
}
const fotoKah = (f) => /^image\//.test(f.type) || /\.(jpe?g|png|webp|gif|bmp|heic|heif|avif)$/i.test(f.name)
// contoh siap pakai untuk yang belum tahu mau membuat apa
const CONTOH = [
  { judul: 'Sembunyi dari Pak Dudung', pilar: 'skit', bentuk: 'video', teks: 'Skit Ujang sembunyi dari Pak Dudung di balik Mang Galon' },
  { judul: 'Mie Euis hilang', pilar: 'skit', bentuk: 'video', teks: 'Skit mie Euis hilang di kosan, Ujang yakin pelakunya angin' },
  { judul: 'Hewan yang tidurnya aneh', pilar: 'fakta', bentuk: 'video', teks: 'Fakta aneh soal cara hewan tidur, Ujang salah paham' },
  { judul: 'Kenapa menguap menular', pilar: 'selingan', bentuk: 'video', teks: 'Selingan Kenapa Sih: kenapa menguap menular, Ujang yakin itu sinyal Wi-Fi' },
  { judul: 'Kamar pojok', pilar: 'lore', bentuk: 'video', teks: 'Lore misteri kamar pojok: nama hotspotnya berubah lagi' },
]
// Dipakai sebelum ada permintaan: urutan yang akan dilalui, dengan tokoh yang sama seperti di halaman Tentang
const ALUR = [
  ['Naskah', 'Cepot menulis naskah dan caption'], ['Video atau gambar', 'Nakula menyunting bahan Anda'],
  ['Pemeriksaan', 'Yudistira memastikan tidak ada karangan'], ['Giliran Anda', 'Tidak ada yang tayang tanpa persetujuan Anda'],
]
const NAMA_TAHAP = { rencana: 'Permintaan diterima', naskah: 'Naskah', suara: 'Suara', render: 'Video', qa: 'Pemeriksaan', tinjau: 'Giliran Anda' }

async function unggah(id, berkas) {
  try {
    const r = await fetch(`/api/permintaan/${id}/bahan?nama=${encodeURIComponent(berkas.name)}`,
      { method: 'PUT', headers: { 'Content-Type': 'application/octet-stream', 'X-Panggung': '1' }, body: berkas })
    const j = await r.json().catch(() => ({}))
    return r.ok ? {} : { galat: j.detail || `Gagal mengunggah (${r.status}).` }
  } catch { return { galat: 'Unggahan terputus. Periksa server lalu coba lagi.' } }
}

function Pilih({ label, daftar, nilai, ubah, mati }) {
  return (
    <fieldset disabled={mati}>
      <legend>{label}</legend>
      <div className="pilih">
        {Object.entries(daftar).map(([k, v]) => <button key={k} type="button" aria-pressed={nilai === k} onClick={() => ubah(k)}>{v}</button>)}
      </div>
    </fieldset>
  )
}

function Terkini({ t, buka, sesudah }) {
  const [galat, setGalat] = useState('')
  const jalan = [t.pekerjaan, t.revisi].find((k) => ['antre', 'bekerja'].includes(k?.status))
  const masalah = jalan ? '' : t.revisi?.status === 'gagal' ? t.revisi.pesan : t.pekerjaan?.status === 'gagal' ? t.pekerjaan.pesan : ''
  const bisaUlang = masalah && !t.revisi && t.status === 'Disetujui'          // berhenti di naskah
  const ulangNaskah = async () => {
    const r = await minta('/api/kerja', { jenis: 'naskah', id: t.id })
    setGalat(r.galat || ''); sesudah()
  }
  const pilihHook = async (nomor) => {
    const r = await minta(`/api/permintaan/${t.id}/hook`, { nomor })
    setGalat(r.galat || ''); sesudah()
  }
  const tahap = t.tahap.filter((s) => s.state !== 'na' && !(s.kunci === 'suara' && !t.video))          // gambar tidak bersuara
  const nama = (s) => (s.kunci === 'render' && !t.video ? 'Gambar' : NAMA_TAHAP[s.kunci] || s.label)
  // pesan penolakan dari pemeriksa memakai nama berkas; di halaman ini dibahasakan untuk pemakai
  const pesan = masalah.replace(/klaim tak terverifikasi:/g, 'belum ada sumbernya:')
  return (
    <article className="terkini">
      <h3>{t.permintaan.teks}</h3>
      <p className="meta">{BENTUK[t.permintaan.bentuk] || BENTUK.video}, {PILAR[t.pilar] || t.pilar}, tayang {tanggalPendek(t.tanggal)} pukul {t.jam}</p>
      {t.reel && <video src={t.reel.url} poster={thumbUrl(t)} controls playsInline preload="metadata" />}
      {t.gambar?.length > 0 && <img src={thumbUrl(t)} alt={`Cuplikan ${t.id}`} />}
      <ol className="alur-kerja">
        {tahap.map((s) => {
          const state = masalah && s.state === 'now' ? 'fail' : s.state          // pekerjaan berhenti: jangan berdenyut seolah jalan
          return (
            <li key={s.kunci} className={`${state} ${s.kunci === 'tinjau' ? 'anda' : ''}`} aria-current={state === 'now' ? 'step' : undefined}>
              <b>{nama(s)}</b>
              <span className="meta">{state === 'done' ? 'selesai' : state === 'now' ? (s.kunci === 'tinjau' ? 'menunggu keputusan' : jalan?.tahap || 'sedang dikerjakan') : state === 'fail' ? 'berhenti di sini' : ''}</span>
            </li>
          )
        })}
      </ol>
      {t.peringatan_bahan?.length > 0 && (
        <div className="saran">
          <b>Catatan dari Cepot tentang bahan Anda</b>
          <ul>{t.peringatan_bahan.map((p) => <li key={p}>{p}</li>)}</ul>
        </div>
      )}
      {menungguPembuka(t) && (
        <div className="saran" role="group" aria-label="Pilih pembuka video">
          <b>Pilih pembuka, lalu videonya dibuat</b>
          {t.permintaan.hook_opsi.map((h, i) => <button key={h} type="button" className="tombol" onClick={() => pilihHook(i)}>{h}</button>)}
        </div>
      )}
      {masalah && <p className="galat" role="alert">{pesan}</p>}
      {bisaUlang && <button type="button" className="tombol utama" onClick={ulangNaskah}>Coba tulis ulang</button>}
      {galat && <p className="galat" role="alert">{galat}</p>}
      <button type="button" className={`tombol ${t.status === 'Siap disetujui' ? 'utama' : ''}`} onClick={() => buka(t.id)}>
        {t.status === 'Siap disetujui' ? 'Tinjau dan putuskan' : 'Lihat rincian'}
      </button>
    </article>
  )
}

export default function Permintaan({ nonaktif, tugas, sesudah, buka, ideAwal, terimaIde }) {
  const [titipan] = useState(ideAwal)               // ide yang dipilih di halaman Tren; hanya mengisi formulir
  const [teks, setTeks] = useState(titipan?.teks || '')
  const [pilihanPilar, setPilar] = useState(titipan?.pilar || '')     // kosong = mengikuti isi teks
  const [pilihanBentuk, setBentuk] = useState(titipan?.bentuk || '')
  const saranPilar = tebakPilar(teks), saranBentuk = tebakBentuk(teks)
  const pilar = pilihanPilar || saranPilar || 'skit'
  const bentuk = pilihanBentuk || saranBentuk || 'video'
  const [menyiapkan, setMenyiapkan] = useState(false)
  const [berkas, setBerkas] = useState([])
  const [seret, setSeret] = useState(false)
  const [mauPilihHook, setMauPilihHook] = useState(false)
  const [contoh, setContoh] = useState('')          // tautan video yang polanya ditiru (hanya video)
  const [konten, setKonten] = useState(null)        // sudah tercatat di jadwal; dipakai ulang bila unggahan gagal
  const [terkirim, setTerkirim] = useState(0)
  const [kemajuan, setKemajuan] = useState('')
  const [galat, setGalat] = useState('')
  const [selesai, setSelesai] = useState(null)
  const [dipilih, setDipilih] = useState(null)      // permintaan yang jalurnya ditampilkan; kosong = yang terbaru
  const [tanggal, setTanggal] = useState(titipan?.tanggal || '')        // kosong = slot kosong terdekat
  const [jam, setJam] = useState('')
  const sibuk = !!kemajuan
  const hariIni = new Date().toLocaleDateString('sv')   // YYYY-MM-DD waktu setempat
  const kunci = sibuk || !!konten
  const bahanBentuk = BAHAN[bentuk]
  const pakaiBerkas = !!bahanBentuk
  const tidakCocok = bentuk === 'foto' && berkas.some((f) => !fotoKah(f))

  const riwayat = urutPermintaan(tugas || []).slice(0, 4)
  const terkini = riwayat.find((t) => t.id === dipilih) || riwayat[0]

  const [riset, setRiset] = useState({ tanggal: '', ide: [] })
  useEffect(() => { fetch('/api/ide').then((r) => r.ok && r.json()).then((j) => j && setRiset(j)).catch(() => {}) }, [])
  useEffect(() => { if (titipan) terimaIde?.() }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  const daftarIde = riset.ide.length ? riset.ide : CONTOH
  const ideDipakai = [...riset.ide, ...(titipan ? [titipan] : [])].find((c) => c.teks === teks)
  const pendek = (s) => (s.length > 44 ? `${s.slice(0, 44).replace(/\s+\S*$/, '')}…` : s)

  const pakai = (c) => { setTeks(c.teks); setPilar(c.pilar); setBentuk(c.bentuk); setTanggal(c.tanggal || '') }
  const tambah = async (daftar) => {
    const semua = [...daftar]                        // disalin dulu: isian berkas dikosongkan sesudah ini
    setGalat(''); setMenyiapkan(true)
    const baru = [], ditolak = []
    for (const f of semua) {
      if (fotoKah(f)) {
        try { baru.push(await rapikan(f)) } catch { ditolak.push(f.name) }
      } else if (bentuk !== 'foto' && (/^(video|audio)\//.test(f.type) || /\.(mp4|mov|mkv|webm|avi|m4v|mp3|wav|m4a|ogg|aac)$/i.test(f.name))) baru.push(f)
      else ditolak.push(f.name)
    }
    setMenyiapkan(false)
    if (ditolak.length) setGalat(`Tidak bisa dipakai: ${ditolak.join(', ')}. ${bentuk === 'foto' ? 'Pilih foto JPG atau PNG.' : 'Pakai foto JPG/PNG, video, atau rekaman suara.'}`)
    setBerkas((lama) => [...lama, ...baru.filter((f) => !lama.some((l) => l.name === f.name && l.size === f.size))])
  }

  const kirim = async (e) => {
    e.preventDefault()
    setGalat(''); setSelesai(null)
    const bahan = pakaiBerkas ? berkas : []
    let k = konten
    if (!k && bentuk === 'foto' && (!bahan.length || bahan.length > 10 || tidakCocok)) { setGalat('Pilih 1 sampai 10 foto (hanya foto).'); return }
    // bahan foto saja: tiap foto 4 detik; kurang dari 12 detik ditolak di sini, sebelum tercatat dan terunggah
    const hanyaFoto = bahan.length > 0 && bahan.every((f) => fotoKah(f) || /^audio\//.test(f.type))
    if (!k && bentuk === 'video' && hanyaFoto && bahan.filter(fotoKah).length < 3) { setGalat('Video dari foto butuh minimal 3 foto (12 detik). Tambah foto, atau pilih Foto apa adanya.'); return }
    if (!k) {
      setKemajuan(bentuk === 'video' && contoh ? 'Mengambil video contoh…' : 'Mencatat permintaan…')
      const r = await minta('/api/permintaan', { teks, pilar, bentuk, ada_video: bahan.some((f) => !/^audio\//.test(f.type)), jumlah: bahan.length, tanggal, jam, pilih_hook: mauPilihHook, contoh: contoh.trim() })
      if (r.galat) { setKemajuan(''); setGalat(r.galat); return }
      k = r.data; setKonten(k)
    }
    for (let i = terkirim; i < bahan.length; i += 1) {
      setKemajuan(`Mengunggah ${i + 1} dari ${bahan.length}: ${bahan[i].name}`)
      const r = await unggah(k.id, bahan[i])
      if (r.galat) { setKemajuan(''); setGalat(r.galat); sesudah(); return }
      setTerkirim(i + 1)
    }
    setKemajuan('Memulai…')
    const r = await minta(`/api/permintaan/${k.id}/mulai`, {})
    setKemajuan(''); sesudah()
    if (r.galat) { setGalat(r.galat); return }
    setSelesai(k); setDipilih(k.id); setKonten(null); setTerkirim(0); setTeks(''); setBerkas([]); setTanggal(''); setJam(''); setPilar(''); setBentuk(''); setContoh('')
  }

  // permintaan yang tercatat tapi belum dimulai tetap ada di jadwal; "Mulai dari awal" hanya mengosongkan formulir ini
  const ulang = () => { setKonten(null); setTerkirim(0); setBerkas([]); setGalat('') }

  return (
    <main id="isi-utama" tabIndex={-1} className="permintaan container">
      <section aria-labelledby="j-permintaan">
        <h2 id="j-permintaan">Mau dibuatkan apa?</h2>
        <p className="meta">Tulis seperti memberi tahu teman. Jadwal, naskah, dan pengerjaannya diurus Dalang.</p>
        {nonaktif && <p className="galat" role="alert">Server sedang memutar ulang, permintaan tidak bisa dikirim.</p>}
        <form onSubmit={kirim}>
          <textarea aria-label="Kebutuhan Anda" rows={4} maxLength={1000} required value={teks} disabled={kunci} placeholder="Skit Ujang sembunyi dari Pak Dudung, endingnya ketahuan gara-gara hotspot" onChange={(e) => setTeks(e.target.value)} />
          <div className="contoh" role="group" aria-label="Contoh permintaan">
            <span className="meta">{riset.ide.length ? `Belum ada ide? Dari riset ${tanggalPendek(riset.tanggal)}:` : 'Belum ada ide?'}</span>
            {daftarIde.map((c) => <button key={c.judul} type="button" disabled={kunci} title={c.judul} aria-pressed={teks === c.teks} onClick={() => pakai(c)}>{pendek(c.judul)}</button>)}
          </div>
          {ideDipakai && <p className="saran">Kenapa ide ini: {ideDipakai.alasan}{ideDipakai.butuh_bahan ? ' Ide ini perlu foto atau video asli dari Anda.' : ''}</p>}
          <div className="dua">
            <Pilih label="Tentang" daftar={PILAR} nilai={pilar} ubah={setPilar} mati={kunci} />
            <Pilih label="Bentuk" daftar={BENTUK} nilai={bentuk} ubah={setBentuk} mati={kunci} />
            <fieldset disabled={kunci}>
              <legend>Tayang (kosongkan untuk otomatis)</legend>
              <div className="jadwal-isian">
                <input type="date" aria-label="Tanggal tayang" min={hariIni} value={tanggal} onChange={(e) => setTanggal(e.target.value)} />
                <input type="time" aria-label="Jam tayang" value={jam} onChange={(e) => setJam(e.target.value)} />
              </div>
            </fieldset>
          </div>
          {!kunci && saranPilar && saranPilar !== pilar && (
            <p className="saran" role="status">Teksnya terdengar tentang {PILAR[saranPilar].toLowerCase()}. <button type="button" className="tombol" onClick={() => setPilar(saranPilar)}>Pindah ke {PILAR[saranPilar]}</button></p>
          )}
          {!kunci && saranBentuk && saranBentuk !== bentuk && (
            <p className="saran" role="status">Teksnya menyebut {BENTUK[saranBentuk].toLowerCase()}. <button type="button" className="tombol" onClick={() => setBentuk(saranBentuk)}>Pindah ke {BENTUK[saranBentuk]}</button></p>
          )}
          {!pakaiBerkas && berkas.length > 0 && <p className="saran" role="status">{BENTUK[bentuk]} didesain tanpa berkas Anda. Untuk memakainya, pilih Video tegak atau Foto apa adanya.</p>}
          {pakaiBerkas && (
            <div>
              <label className={`jatuhkan ${seret ? 'aktif' : ''}`}
                onDragOver={(e) => { e.preventDefault(); setSeret(true) }} onDragLeave={() => setSeret(false)}
                onDrop={(e) => { e.preventDefault(); setSeret(false); if (!sibuk) tambah(e.dataTransfer.files) }}>
                <input type="file" className="visually-hidden" multiple accept={bahanBentuk.jenis} disabled={sibuk} onChange={(e) => { tambah(e.target.files); e.target.value = '' }} />
                <b>{menyiapkan ? 'Menyiapkan foto…' : bahanBentuk.judul}</b>
                <span className="meta">{bahanBentuk.ket}</span>
              </label>
              {berkas.length > 0 && (
                <ul className="daftar-berkas">
                  {berkas.map((f, i) => (
                    <li key={`${f.name}-${f.size}`}>
                      <span>{f.name}</span>
                      <span className="meta angka">{(f.size / 1048576).toFixed(1)} MB</span>
                      {i < terkirim ? <span className="meta">terkirim</span> : <button type="button" className="tombol" disabled={sibuk} onClick={() => setBerkas(berkas.filter((x) => x !== f))}>Buang</button>}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
          {bentuk === 'video' && (
            <label className="contoh-video">
              <span>Video contoh (boleh kosong)</span>
              <input type="url" value={contoh} disabled={kunci} placeholder="Tautan YouTube, TikTok, Instagram, atau Facebook" onChange={(e) => setContoh(e.target.value)} />
              <span className="meta">Yang ditiru hanya polanya: pembuka, susunan adegan, dan ritmenya. Teks, gambar, dan lagunya tidak disalin.</span>
            </label>
          )}
          {bentuk === 'video' && (
            <label className="centang"><input type="checkbox" checked={mauPilihHook} disabled={kunci} onChange={(e) => setMauPilihHook(e.target.checked)} /> Saya mau memilih pembukanya dulu sebelum video dibuat</label>
          )}
          <div className="kirim">
            <button type="submit" className="tombol utama" disabled={nonaktif || sibuk || menyiapkan || !teks.trim()}>{konten && !sibuk ? 'Coba lagi' : 'Buat'}</button>
            {konten && !sibuk && <button type="button" className="tombol" onClick={ulang}>Mulai dari awal</button>}
            <p className="meta">Menekan Buat berarti menyetujui permintaan ini dikerjakan, memakai kuota Claude.</p>
          </div>
          {kemajuan && <p className="kemajuan" role="status">{kemajuan}</p>}
          {galat && <p className="galat" role="alert">{galat}</p>}
          {konten && !sibuk && <p className="meta">Sudah tercatat sebagai <span className="angka">{konten.id}</span> di Semua konten, tetapi belum dimulai.</p>}
        </form>
      </section>

      <aside aria-label="Pengerjaan">
        {selesai && <p className="berhasil" role="status">Diterima sebagai <span className="angka">{selesai.id}</span>. Halaman ini boleh ditinggal; kemajuannya tetap tercatat.</p>}
        {terkini ? <>
          <Terkini key={terkini.id} t={terkini} buka={buka} sesudah={sesudah} />
          {riwayat.length > 1 && (
            <div className="riwayat-permintaan">
              <h4>Permintaan terakhir</h4>
              <ul>
                {riwayat.map((t) => (
                  <li key={t.id}>
                    <button type="button" aria-pressed={t.id === terkini.id} onClick={() => setDipilih(t.id)}>
                      <span>{t.permintaan.teks}</span>
                      <span className="meta"><span className="angka">{t.id}</span>, {t.status.toLowerCase()}</span>
                    </button>
                  </li>
                ))}
              </ul>
              <p className="meta">Empat terbaru. Selebihnya ada di <a href="#konten">Semua konten</a>.</p>
            </div>
          )}
        </> : <>
          <h3>Yang terjadi sesudah Anda menekan Buat</h3>
          <ol className="alur-kerja">{ALUR.map(([nama, isi], i) => <li key={nama} className={i === ALUR.length - 1 ? 'anda now' : 'todo'}><b>{nama}</b><span className="meta">{isi}</span></li>)}</ol>
        </>}
      </aside>
    </main>
  )
}
