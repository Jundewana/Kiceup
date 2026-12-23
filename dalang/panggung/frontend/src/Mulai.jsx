// Halaman Mulai: masuk Claude, sambungkan akun (jalur mudah lewat Buffer), lalu pilihan untuk yang paham (jalur langsung).
import React, { useCallback, useEffect, useState } from 'react'
import { minta } from './Arsip.jsx'

const Tautan = ({ ke, children }) => <a href={ke} target="_blank" rel="noreferrer">{children}</a>

// Kotak tempel kunci. Isinya dikirim sekali lalu dikosongkan; server tidak pernah mengirimnya balik.
function IsiKunci({ nama, label, ada, nonaktif, sesudah }) {
  const [nilai, setNilai] = useState('')
  const [buka, setBuka] = useState(false)
  const [galat, setGalat] = useState('')
  const [sibuk, setSibuk] = useState(false)
  const simpan = async (e) => {
    e.preventDefault()
    setSibuk(true); setGalat('')
    const r = await minta('/api/mulai/kunci', { nama, nilai })
    setSibuk(false)
    if (r.galat) { setGalat(r.galat); return }
    setNilai(''); setBuka(false); sesudah()
  }
  if (ada && !buka) return <p className="lampu nyala">{label} terpasang <button type="button" className="tombol" disabled={nonaktif} onClick={() => setBuka(true)}>Ganti</button></p>
  return (
    <form className="isi-kunci" onSubmit={simpan}>
      <label><span>{label}</span><input type="password" autoComplete="off" spellCheck="false" value={nilai} onChange={(e) => setNilai(e.target.value)} required /></label>
      <button type="submit" className="tombol utama" disabled={sibuk || nonaktif}>{sibuk ? 'Memeriksa…' : 'Simpan'}</button>
      {galat && <p className="galat" role="alert">{galat}</p>}
    </form>
  )
}

const AHLI = {
  instagram: { isi: 'Handle Instagram', contoh: 'gangsakedap.id', langkah: ['Ubah akun ke Bisnis atau Kreator, lalu hubungkan ke Halaman Facebook.',
    'Buat aplikasi di Meta for Developers. Ambil token dengan izin instagram_basic, instagram_content_publish, dan instagram_manage_insights.',
    'Isi IG_USER_ID dan IG_ACCESS_TOKEN di berkas .env, lalu pasang cloudflared (winget install Cloudflare.cloudflared).'], url: 'https://developers.facebook.com/apps' },
  facebook: { isi: 'ID Halaman (angka)', contoh: '1234567890', langkah: ['Buat aplikasi di Meta for Developers, lalu ambil token pengguna di Graph API Explorer dengan izin pages_show_list, pages_read_engagement, dan pages_manage_posts.',
    'Isi FB_APP_ID, FB_APP_SECRET, dan FB_USER_TOKEN di berkas .env, dan daftarkan ID Halamannya di bawah.',
    'Jalankan: python main.py dalang tukar_token_fb'], url: 'https://developers.facebook.com/tools/explorer' },
  youtube: { isi: 'Handle kanal', contoh: 'gangsakedap', langkah: ['Di Google Cloud, aktifkan YouTube Data API v3 dan YouTube Analytics API, lalu buat klien OAuth jenis Aplikasi desktop.',
    'Isi client_id_yt dan client_secret_yt di berkas .env, dan daftarkan handle kanalnya di bawah.', 'Buka halaman Sambungan, tekan Masuk dengan Google.'], url: 'https://console.cloud.google.com/apis/credentials' },
}

function Akun({ p, kanal, adaBuffer, nonaktif, sesudah }) {
  const [akun, setAkun] = useState('')
  const [galat, setGalat] = useState('')
  const [sibuk, setSibuk] = useState(false)
  const simpan = async (isi) => {
    setSibuk(true); setGalat('')
    const r = await minta('/api/mulai/akun', { platform: p.id, ...isi })
    setSibuk(false)
    if (r.galat) setGalat(r.galat)
    else { setAkun(''); sesudah() }
  }
  const milik = (kanal || []).filter((k) => k.platform === p.id)
  const lewat = p.jalur === 'langsung' ? 'jalur langsung' : 'lewat Buffer'
  const ahli = AHLI[p.id]
  return (
    <li>
      <h4>{p.nama}</h4>
      <p className={`lampu ${p.akun ? 'nyala' : ''}`}>{p.akun ? <><span>Mengunggah ke {p.akun}, {lewat}</span> <button type="button" className="tombol" disabled={sibuk || nonaktif} onClick={() => simpan({ akun: '', jalur: p.jalur })}>Lepas</button></> : 'Belum dipilih, jadi tidak ada yang dikirim ke sini'}</p>
      {p.jalur === 'buffer' && adaBuffer && (milik.length ? (
        <div className="pilihan">
          {milik.filter((k) => k.handle.toLowerCase() !== p.akun).map((k) => (
            <button key={k.handle} type="button" className="tombol utama" disabled={sibuk || nonaktif || k.putus} onClick={() => simpan({ akun: k.handle, jalur: 'buffer' })}>Pakai {k.nama}{k.putus ? ' (terputus di Buffer)' : ''}</button>
          ))}
        </div>
      ) : kanal && <p className="meta">Belum ada akun {p.nama} di Buffer.</p>)}
      {ahli && (
        <details>
          <summary>{p.jalur === 'langsung' ? 'Jalur langsung (ahli) dipakai' : 'Untuk yang paham: jalur langsung tanpa Buffer'}</summary>
          <ol>{ahli.langkah.map((l) => <li key={l}>{l}</li>)}</ol>
          <p><Tautan ke={ahli.url}>Buka halaman pengembangnya</Tautan></p>
          <form className="isi-kunci" onSubmit={(e) => { e.preventDefault(); simpan({ akun, jalur: 'langsung' }) }}>
            <label><span>{ahli.isi}</span><input value={akun} placeholder={ahli.contoh} onChange={(e) => setAkun(e.target.value)} required /></label>
            <button type="submit" className="tombol" disabled={sibuk || nonaktif}>Pakai jalur langsung</button>
          </form>
          {p.jalur === 'langsung' && <button type="button" className="tombol" disabled={sibuk || nonaktif} onClick={() => simpan({ akun: '', jalur: 'buffer' })}>Kembali ke Buffer</button>}
        </details>
      )}
      {galat && <p className="galat" role="alert">{galat}</p>}
    </li>
  )
}

export default function Mulai({ nonaktif }) {
  const [d, setD] = useState(null)
  const [kanal, setKanal] = useState(null)
  const [galat, setGalat] = useState('')
  const [galatKanal, setGalatKanal] = useState('')
  const [menunggu, setMenunggu] = useState(false)

  const muat = useCallback(async () => {
    const r = await minta('/api/mulai')
    if (r.galat) setGalat(r.galat)
    else { setGalat(''); setD(r.data) }
  }, [])
  const muatKanal = useCallback(async () => {
    setGalatKanal('')
    const r = await minta('/api/mulai/kanal')
    if (r.galat) setGalatKanal(r.galat)
    else setKanal(r.data.kanal)
  }, [])
  useEffect(() => { muat() }, [muat])
  const adaBuffer = !!d?.kunci.BUFFER_API_KEY
  useEffect(() => { if (adaBuffer) muatKanal() }, [adaBuffer, muatKanal])
  const masuk = !!d?.claude.masuk
  useEffect(() => {                                   // selama jendela masuk terbuka, statusnya ditanyakan tiap 4 detik
    if (!menunggu || masuk) return undefined
    const j = setInterval(muat, 4000)
    return () => clearInterval(j)
  }, [menunggu, masuk, muat])

  const bukaMasuk = async () => {
    const r = await minta('/api/mulai/claude', {})
    if (r.galat) setGalat(r.galat)
    else setMenunggu(true)
  }
  if (!d) return <main id="isi-utama" tabIndex={-1} className="sambungan mulai container"><h2>Mulai</h2><p className="meta" role="status">{galat || 'Memeriksa komputer ini…'}</p></main>

  const kurang = d.program.filter((p) => !p.ada).map((p) => p.nama)
  const adaAkun = d.platform.some((p) => p.akun)
  return (
    <main id="isi-utama" tabIndex={-1} className="sambungan mulai container">
      <div>
        <h2>Mulai</h2>
        <p className="meta">Dua hal saja yang wajib: masuk ke Claude, lalu pilih akun tempat mengunggah. Tidak ada yang tayang sebelum Anda setujui.</p>
      </div>
      {kurang.length > 0 && <p className="galat" role="alert">Belum terpasang: {kurang.join(', ')}. Tutup Panggung, jalankan Pasang.bat, lalu buka lagi.</p>}
      {galat && <p className="galat" role="alert">{galat}</p>}

      <section aria-labelledby="m-claude">
        <h3 id="m-claude">1. Masuk ke Claude</h3>
        <p className={`lampu ${masuk ? 'nyala' : ''}`} role="status">{masuk ? `Sudah masuk${d.claude.paket ? `, paket ${d.claude.paket}` : ''}` : d.claude.ada ? 'Belum masuk' : 'Claude Code belum terpasang. Jalankan Pasang.bat.'}</p>
        {!masuk && d.claude.ada && <>
          <p>Claude yang menulis naskah dan membuat videonya, memakai langganan Claude Anda sendiri (Pro atau lebih). Tombol ini membuka jendela masuk resmi Claude Code; aplikasi ini tidak melihat kata sandi Anda.</p>
          <button type="button" className="tombol utama" disabled={nonaktif} onClick={bukaMasuk}>Masuk ke Claude</button>
          {menunggu && <p className="meta" role="status">Selesaikan di jendela yang baru terbuka. Halaman ini berubah sendiri sesudah berhasil.</p>}
        </>}
      </section>

      <section aria-labelledby="m-buffer">
        <h3 id="m-buffer">2. Sambungkan akun lewat Buffer</h3>
        {!adaBuffer && <ol>
          <li>Buat akun gratis di <Tautan ke="https://buffer.com">buffer.com</Tautan>, lalu sambungkan Instagram, TikTok, Facebook, atau YouTube Anda di sana. Instagram harus akun Kreator atau Bisnis.</li>
          <li>Buka <Tautan ke="https://publish.buffer.com/settings/api">Settings lalu API</Tautan>, buat kunci dengan izin membaca, menerbitkan, dan mengunggah berkas.</li>
          <li>Tempel kuncinya di sini.</li>
        </ol>}
        <IsiKunci nama="BUFFER_API_KEY" label="Kunci Buffer" ada={adaBuffer} nonaktif={nonaktif} sesudah={() => { muat(); muatKanal() }} />
      </section>

      <section aria-labelledby="m-akun">
        <h3 id="m-akun">3. Pilih akun tujuan</h3>
        <p className="meta">Hanya akun yang Anda pilih di sini yang bisa diunggahi. Konten yang Anda setujui terbit pada jam tayangnya selama Panggung menyala; yang terlewat paling lama sehari menyusul.</p>
        {galatKanal && <p className="galat" role="alert">{galatKanal}</p>}
        <ul className="daftar-akun">{d.platform.map((p) => <Akun key={p.id} p={p} kanal={kanal} adaBuffer={adaBuffer} nonaktif={nonaktif} sesudah={muat} />)}</ul>
        {adaBuffer && <button type="button" className="tombol" onClick={muatKanal}>Baca ulang akun dari Buffer</button>}
      </section>

      <section aria-labelledby="m-tambahan">
        <h3 id="m-tambahan">4. Tambahan gratis (boleh dilewati)</h3>
        <p>Gemini membuat suara tokohnya lebih hidup dan menghemat kuota Claude. Groq mencocokkan mulut dengan suaranya dan ikut memeriksa naskah. Tanpa keduanya, suara memakai Edge TTS dan naskah ditulis Claude.</p>
        <p className="meta">Ambil kuncinya di <Tautan ke="https://aistudio.google.com/apikey">Google AI Studio</Tautan> dan <Tautan ke="https://console.groq.com/keys">Groq Console</Tautan>.</p>
        <IsiKunci nama="GEMINI_API_KEY" label="Kunci Gemini" ada={d.kunci.GEMINI_API_KEY} nonaktif={nonaktif} sesudah={muat} />
        <IsiKunci nama="GROQ_API_KEY" label="Kunci Groq" ada={d.kunci.GROQ_API_KEY} nonaktif={nonaktif} sesudah={muat} />
      </section>

      {masuk && adaAkun && <section aria-labelledby="m-siap"><h3 id="m-siap">Siap dipakai</h3><p>Lanjut ke <a href="#atur">Atur</a> untuk membentuk tokoh dan gayanya, atau langsung buat <a href="#permintaan">Permintaan baru</a>.</p></section>}
    </main>
  )
}
