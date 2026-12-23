// Panggung: komponen visual. Keadaan datang dari engine.ts lewat usePanggung; di sini hanya digambar dan diberi gerak.
import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { AnimatePresence, animate, motion, useReducedMotion } from 'motion/react'
import { ZOOM_IKUTI, ikuti, seluruh } from './engine.ts'
import TombolKerja from './TombolKerja.jsx'
import { alasanGagal, keadaanNyata, keteranganInstagram } from './nyata.ts'
import Inspektur from './Inspektur.jsx'
import { rapikanLabel, tanggalPendek as tglPendek } from './inspektur.ts'
import { EDGES, GERBANG, ISI, NODES, R, SALURAN, SLOT, TUJUAN, TUMPUK, berkasInstagram, garisInstagram, garisJadwal, garisKe, garisSadewa, garisSlot, pathD, simpul, slotPusat, tataSaluran } from './topologi.ts'
import { GradienInstagram, Logo } from './logo.jsx'
import Keputusan from './Keputusan.jsx'
import PanelRencana from './PanelRencana.jsx'
import Partikel from './Partikel.jsx'
import SoundTren from '../SoundTren.jsx'
import { menungguPembuka, thumbUrl } from '../konten.ts'
import usePanggung from './usePanggung.js'
import { rapikanPesan } from '../pesan.ts'
import './panggung.css'

const STATUS = { belum: 'Belum mulai', bekerja: 'Bekerja', selesai: 'Selesai', menunggu: 'Menunggu dikerjakan', gagal: 'Gagal' }
const KARTU_DI_BAWAH = ['Perencana', 'Racik']   // tokoh rendah: kartu di atasnya menutupi tetangga
const lama = (detik) => (detik < 60 ? `${detik} dtk` : `${Math.floor(detik / 60)} mnt ${detik % 60} dtk`)
const LEBAR_KARTU = 340                       // lebar kartu persetujuan (panggung.css)
const LEBAR_RENCANA = 460                     // lebar panel rencana per konten (panggung.css)
const LEBAR_RINCIAN = 400                     // lebar panel rincian + jaraknya (panggung.css)
const Bagian = ({ teks }) => rapikanLabel(teks).map((b, i) => <span key={i}>{b}</span>)
const tekan = (aksi) => (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); aksi() } }
const pendek = (s, n) => (s.length > n ? `${s.slice(0, n - 1).trimEnd()}…` : s)
const pad = (v) => String(v).padStart(2, '0')

// ---------------------------------------------------------------- kamera
function useKamera(wadah, svg, lapis, hitung, kunci, diam, jeda) {
  const [ukuran, setUkuran] = useState({ w: 1280, h: 720 })
  const pandang = useRef(null)
  const gerak = useRef(null)
  const terakhir = useRef(0)
  const lebar = useRef(ukuran.w)
  lebar.current = ukuran.w

  const terapkan = useCallback((v) => {
    pandang.current = v
    svg.current?.setAttribute('viewBox', `${v.x} ${v.y} ${v.w} ${v.h}`)
    const s = lebar.current / v.w
    svg.current?.style.setProperty('--s', s)           // dipakai ketebalan garis jejak (panggung.css)
    if (lapis.current) {
      lapis.current.style.transform = `translate(${-v.x * s}px, ${-v.y * s}px)`
      lapis.current.style.setProperty('--s', s)
    }
  }, [svg, lapis])

  useLayoutEffect(() => {
    const el = wadah.current
    const ukur = () => setUkuran({ w: el.clientWidth || 1280, h: el.clientHeight || 720 })
    ukur()
    const ro = new ResizeObserver(ukur)
    ro.observe(el)
    return () => ro.disconnect()
  }, [wadah])

  const rasio = ukuran.w / ukuran.h
  // Gerak yang tertunda harus memakai ukuran TERBARU: dengan ukuran lama, viewBox tidak sebanding dengan layar dan
  // lapisan kartu bergeser dari tokohnya.
  const terbaru = useRef(null)
  terbaru.current = () => hitung(rasio)
  useLayoutEffect(() => { gerak.current?.stop(); terapkan(hitung(rasio)) }, [rasio, ukuran.w])  // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    // paling sering satu perpindahan tiap `jeda` ms supaya tidak gelisah saat kejadian beruntun
    const tunggu = Math.max(0, jeda - (performance.now() - terakhir.current))
    const t = setTimeout(() => {
      const dari = pandang.current, ke = terbaru.current()
      if (!dari || ['x', 'y', 'w'].every((k) => Math.abs(dari[k] - ke[k]) < 8)) return
      terakhir.current = performance.now()
      gerak.current?.stop()
      if (diam) { terapkan(ke); return }
      gerak.current = animate(0, 1, {
        duration: 0.75, ease: [0.45, 0, 0.2, 1],
        onUpdate: (p) => terapkan(Object.fromEntries(['x', 'y', 'w', 'h'].map((k) => [k, dari[k] + (ke[k] - dari[k]) * p]))),
      })
    }, tunggu)
    return () => clearTimeout(t)
  }, [kunci])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => gerak.current?.stop(), [])
}

// ---------------------------------------------------------------- gambar dunia
function Tokoh({ n, status, keterangan, nyala, jumlah, anda, putus, dipilih, buka, sorot }) {
  const gerbang = n.bentuk === 'gerbang'
  const aktif = status === 'bekerja' || nyala
  const bawah = gerbang ? GERBANG.h / 2 : R
  const teksStatus = keterangan || STATUS[status]
  const label = gerbang && jumlah ? `${n.nama}: ${jumlah} menunggu keputusan` : `${n.nama}, ${n.peran}, ${teksStatus}. Buka rincian`
  return (
    <g data-simpul={n.id} data-status={status} transform={`translate(${n.x} ${n.y})`}
      className={`simpul ${n.bentuk} ${status} ${aktif ? 'aktif' : ''} ${anda ? 'anda' : ''} ${putus ? 'putus' : ''} ${dipilih ? 'dipilih' : ''}`}
      role="button" tabIndex={0} aria-label={label} onClick={buka} onKeyDown={tekan(buka)}
      onPointerEnter={() => sorot(n.id)} onPointerLeave={() => sorot(null)} onFocus={() => sorot(n.id)} onBlur={() => sorot(null)}>
      {gerbang
        ? <rect className="alas" x={-GERBANG.w / 2} y={-GERBANG.h / 2} width={GERBANG.w} height={GERBANG.h} rx="12" />
        : <circle className="alas" r={R + 7} />}
      <g className="badan">
        {gerbang ? (
          <>
            <rect className="muka" x={-GERBANG.w / 2} y={-GERBANG.h / 2} width={GERBANG.w} height={GERBANG.h} rx="12" />
            <path className="ikon" d="M-10 1 L-3 8 L11 -7" />
          </>
        ) : (
          <>
            <circle className="lingkar" r={R + 5} />
            <circle className="muka" r={R} />
            {n.id === 'Instagram' || SALURAN.some((t) => t.id === n.id) ? <Logo id={n.id} s={30} /> : <text className="inisial" y="6" aria-hidden="true">{n.inisial}</text>}
          </>
        )}
        <text className="nama" y={bawah + 27}>{n.nama}</text>
        <text className="peran" y={bawah + 44}>{gerbang && jumlah ? `${jumlah} menunggu Anda` : n.peran}</text>
        <text className="status" y={bawah + 61}>{teksStatus}</text>
      </g>
      {!gerbang && status === 'bekerja' && (
        <g className="orbit">
          <circle className="busur" r={R + 3} pathLength="100" />
          <circle className="satelit" cx={R + 3} r="5" />
        </g>
      )}
      {status === 'selesai' && (
        <g className="centang" transform={`translate(${gerbang ? GERBANG.w / 2 - 2 : R - 6} ${gerbang ? -GERBANG.h / 2 + 2 : -R + 6})`}>
          <circle r="9" />
          <path d="M-4 0 L-1 3 L4.5 -3" />
        </g>
      )}
    </g>
  )
}

const terunggah = (t, platform) => t.unggahan?.find((u) => u.platform === platform && u.terunggah)

function Garis({ keadaan, tugas, sambung, tampilRevisi, diam, sorot }) {
  const kena = (e) => (sorot && (e.dari === sorot || e.ke === sorot) ? 'sorot' : '')
  // Ke Instagram: satu berkas bersama untuk seluruh kolom jadwal; garis hijau per konten hanya untuk yang sudah tayang.
  const berkas = berkasInstagram(tugas.length)
  const keIg = tugas.map((t, i) => ({ t, i })).filter(({ t }) => keadaan.slot[t.id] === 'tayang')
  const sorotIg = sorot === 'Instagram' ? 'sorot' : ''
  return (
    <g className="jalur">
      {garisJadwal(tugas.length).map((g, i) => <path key={`s${i}`} className={`dasar ${sorot === 'Unggah' ? 'sorot' : ''}`} d={pathD(g)} />)}
      {berkas && (
        <>
          <path data-berkas="kurung" className={`dasar berkas ${sorotIg}`} d={berkas.kurung} />
          <path data-berkas="batang" className={`dasar berkas batang ${sorotIg}`} d={pathD(berkas.batang)} />
        </>
      )}
      {keIg.map(({ t, i }) => <path key={`ig-${t.id}`} data-ig-konten={t.id} className={`dasar ig tayang ${sorotIg}`} d={pathD(garisInstagram(i))} />)}
      {sambung.flatMap((n) => tugas.map((t, i) => {
        const u = terunggah(t, n.id)
        return u && <path key={`${n.id}-${t.id}`} data-unggah={`${n.id}-${t.id}`} d={pathD(garisKe(n, i))}
          className={`dasar ig tayang ${u.privat ? 'privat' : ''} ${sorot === n.id ? 'sorot' : ''}`} />
      }))}
      {EDGES.filter((e) => e.jenis !== 'revisi').map((e) => <path key={e.id} data-edge={e.id} className={`dasar ${e.jenis} ${kena(e)}`} d={pathD(e.p)} />)}
      {/* kanal tersambung juga dibaca Sadewa: garisnya biru begitu ada angka yang terbaca. Digambar sesudah garis dasar,
          supaya bagian yang sejalur dengan Instagram tidak tertimpa abu */}
      {sambung.filter((n) => n.id === 'YouTube').map((n) => <path key={`sadewa-${n.id}`} data-sadewa={n.id} d={garisSadewa(n).d}
        className={tugas.some((t) => terunggah(t, n.id)?.dibaca) ? 'jejak' : `dasar ${sorot === n.id || sorot === 'Analis' ? 'sorot' : ''}`} />)}
      {EDGES.filter((e) => e.jenis !== 'revisi' && keadaan.jejak[e.id]).map((e) => {
        const milikFokus = !keadaan.fokus?.tugas || keadaan.jejak[e.id].includes(keadaan.fokus.tugas)
        const pudarSaja = diam || e.jenis === 'umpan'       // animasi gambar bertahap akan menghapus pola titik garis umpan
        return (
          <motion.path key={`j-${e.id}`} data-jejak={e.id} className={`jejak ${e.jenis}`} d={pathD(e.p)}
            initial={pudarSaja ? { opacity: 0 } : { pathLength: 0, opacity: 1 }}
            animate={pudarSaja ? { opacity: milikFokus ? 0.95 : 0.4 } : { pathLength: 1, opacity: milikFokus ? 0.95 : 0.4 }}
            transition={{ pathLength: { duration: 1.2, ease: 'easeInOut' }, opacity: { duration: 0.5 } }} />
        )
      })}
      <AnimatePresence>
        {EDGES.filter((e) => e.jenis === 'revisi' && tampilRevisi.includes(e.id)).map((e) => (
          <motion.path key={e.id} data-revisi={e.id} className="revisi" d={pathD(e.p)}
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0, transition: { duration: 0.8 } }} />
        ))}
      </AnimatePresence>
    </g>
  )
}

function KartuSlot({ keadaan, tugas, lebihAwal = 0, buka }) {
  return (
    <g className="slot-kolom">
      {tugas.map((t, i) => {
        const [cx, cy] = slotPusat(i), x = cx - SLOT.w / 2, y = cy - SLOT.h / 2
        const keadaanSlot = keadaan.slot[t.id] || (keadaan.menunggu.includes(t.id) ? 'menunggu' : 'kosong')
        return (
          <g key={t.id} className={`slot ${keadaanSlot}`}>
            {/* garis penghubung di luar tombol, supaya area klik dan bingkai fokus hanya kotaknya */}
            {keadaanSlot !== 'kosong' && keadaanSlot !== 'menunggu' && <path className={`sambung ${keadaanSlot}`} d={pathD(garisSlot(i))} />}
            {/* nama aksesibel dimulai dari teks yang terlihat ("01 19.00"), lalu rinciannya (WCAG 2.5.3) */}
            <g data-jadwal={t.id} className="tombol-slot" role="button" tabIndex={0} aria-label={`${t.id.split('-')[1]} ${(t.jam || '').replace(':', '.')}, ${t.id}, tayang ${tglPendek(t.tanggal)}: ${t.judul}`}
              onClick={() => buka(t.id)} onKeyDown={tekan(() => buka(t.id))}>
              <rect className="muka" x={x} y={y} width={SLOT.w} height={SLOT.h} rx="6" />
              <text x={x + 10} y={y + 21}>{t.id.split('-')[1]}</text>
              <text className="jam" x={x + SLOT.w - 10} y={y + 21}>{(t.jam || '').replace(':', '.')}</text>
              {keadaanSlot === 'tayang' && (
                <g className="centang" transform={`translate(${x + SLOT.w} ${y})`}><circle r="8" /><path d="M-3.5 0 L-1 2.5 L4 -2.5" /></g>
              )}
              <title>{t.id}, {tglPendek(t.tanggal)}: {t.judul}</title>
            </g>
          </g>
        )
      })}
      {lebihAwal > 0 && <text className="slot-lebih" x={slotPusat(0)[0]} y={slotPusat(0)[1] - SLOT.h / 2 - 8} textAnchor="middle">+{lebihAwal} lebih awal di Jadwal tayang</text>}
    </g>
  )
}

// Tujuan yang pengunggahnya belum dibuat: redup bergaris putus = belum tersambung. Bertumpuk sebagai ikon; menyebar jadi
// kotak bernama saat disorot, difokus keyboard, atau diketuk (layar sentuh: ketukan pertama hanya menyebarkan).
function KolomTujuan({ daftar, dipilih, buka, sorot }) {
  const [didekati, setDidekati] = useState(false)
  const tertutupSaatDitekan = useRef(false)
  const terbuka = didekati || daftar.some((t) => t.id === dipilih)
  if (!daftar.length) return null
  const kiri = TUJUAN[0].x - SLOT.w / 2, atas = TUJUAN[0].y - SLOT.h / 2 - 26
  const lebar = TUJUAN.at(-1).x + SLOT.w / 2 - kiri, tinggi = TUJUAN.at(-1).y + SLOT.h / 2 - atas
  return (
    <g className={`tujuan-kolom ${terbuka ? 'terbuka' : ''}`} onPointerEnter={() => setDidekati(true)} onPointerLeave={() => setDidekati(false)}
      onPointerDownCapture={() => { tertutupSaatDitekan.current = !terbuka }} onFocus={() => setDidekati(true)}
      onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setDidekati(false) }}>
      {/* alas tembus pandang: kursor yang berpindah antar-kotak tidak menutup sebaran */}
      <rect className="alas" x={kiri - 8} y={atas - 4} width={lebar + 16} height={tinggi + 12} />
      <text className="judul-tujuan" x={TUMPUK.x} y={atas + 12}>Belum dibuat</text>
      {daftar.map((t, i) => {
        const [x, y] = terbuka ? [t.x, t.y] : TUMPUK.pusat(i)
        return (
          <g key={t.id} data-tujuan={t.id} style={{ transform: `translate(${x}px, ${y}px)` }} className={`tujuan ${dipilih === t.id ? 'dipilih' : ''}`}
            role="button" tabIndex={0} aria-label={`${t.nama}, tujuan unggah, belum dibuat. Buka rincian`}
            onClick={(e) => { if (e.nativeEvent.pointerType !== 'touch' || !tertutupSaatDitekan.current) buka(t.id) }} onKeyDown={tekan(() => buka(t.id))}
            onPointerEnter={() => sorot(t.id)} onPointerLeave={() => sorot(null)} onFocus={() => sorot(t.id)} onBlur={() => sorot(null)}>
            <rect className="muka" x={-SLOT.w / 2} y={-SLOT.h / 2} width={SLOT.w} height={SLOT.h} rx="6" />
            <g className="ikon"><Logo id={t.id} s={16} /></g>
            <text x={-SLOT.w / 2 + 36} y="5">{t.nama}</text>
            <title>{t.nama}: belum dibuat</title>
          </g>
        )
      })}
    </g>
  )
}

// Arti warna dan gaya garis, sesuai aturan di panggung.css. [kelas contoh, keterangan]
const LEGENDA = [
  ['belum', 'Belum dilewati'],
  ['lewat', 'Sudah dilewati'],
  ['jadwal', 'Terjadwal'],
  ['tayang', 'Sudah tayang'],
  ['berkas', 'Jalur ke Instagram'],
  ['privat', 'Terunggah, masih privat'],
  ['umpan', 'Insights kembali'],
  ['balik', 'Dikembalikan untuk revisi'],
]

function Legenda({ adaSambungan }) {
  return (
    <ul className="legenda" aria-label="Arti garis">
      {LEGENDA.filter(([kelas]) => adaSambungan || kelas !== 'privat').map(([kelas, teks]) => (
        <li key={kelas}><svg viewBox="0 0 24 8" aria-hidden="true"><line className={kelas} x1="1" y1="4" x2="23" y2="4" /></svg>{teks}</li>
      ))}
    </ul>
  )
}

// ---------------------------------------------------------------- lapisan kartu (HTML, ukuran tetap di layar)
const di = (x, y) => ({ left: `calc(var(--s) * ${x}px)`, top: `calc(var(--s) * ${y}px)` })
const MASUK = { initial: { opacity: 0, y: 8, scale: 0.94 }, animate: { opacity: 1, y: 0, scale: 1 }, exit: { opacity: 0, transition: { duration: 0.1 } }, transition: { duration: 0.28, ease: [0.2, 0.9, 0.3, 1.2] } }

function Kartu({ k }) {
  const n = simpul(k.simpul)
  return (
    <div className="jangkar" style={di(n.x, n.y)}>
      <motion.div className="kartu" {...MASUK}>
        <p className="kartu-kepala"><Bagian teks={k.judul} /></p>
        <p className="kartu-teks">{k.teks}</p>
        {k.progres && <span className="progres"><span /></span>}
      </motion.div>
    </div>
  )
}

// Kartu yang menetap selama ada pekerjaan: tahap + lama bekerja, atau alasan berhenti + tombol.
function KartuKerja({ k, kini, selesai }) {
  const n = simpul(k.simpul)
  return (
    <div className="jangkar" style={di(n.x, n.y)}>
      <motion.div className={`kartu ${k.jalan ? '' : 'henti'} ${KARTU_DI_BAWAH.includes(k.simpul) ? 'di-bawah' : ''}`} data-kerja={k.simpul} {...MASUK}>
        <p className="kartu-kepala"><span className="angka">{k.judul}</span>{k.jalan && k.mulai ? <span className="angka">{lama(Math.max(0, Math.round(kini / 1000 - k.mulai)))}</span> : null}</p>
        {k.jalan || k.teks.length <= 70
          ? <p className="kartu-teks" aria-live="polite">{pendek(k.teks, 120)}</p>
          : <ul className="kartu-alasan" aria-live="polite">{alasanGagal(k.teks).map((a) => <li key={a}>{a}</li>)}</ul>}
        {k.jalan && <span className="progres terus"><span /></span>}
        {k.aksi && <TombolKerja label={k.aksi.label} kirim={k.aksi.kirim} selesai={selesai} />}
        {k.lainnya?.length ? (
          <div className="kartu-lain">
            {k.lainnya.map((l) => (
              <div key={l.judul} className="lain">
                <p className="kartu-kepala"><span className="angka">{l.judul}</span></p>
                <ul className="kartu-alasan">{alasanGagal(l.teks, 120).slice(0, 2).map((a) => <li key={a}>{a}</li>)}</ul>
                {l.aksi && <TombolKerja label={l.aksi.label} kirim={l.aksi.kirim} selesai={selesai} />}
              </div>
            ))}
          </div>
        ) : null}
      </motion.div>
    </div>
  )
}

function Momen({ m, tugas }) {
  const i = m.slot ? tugas.findIndex((t) => t.id === m.slot) : -1
  const [x, y] = i >= 0 ? [slotPusat(i)[0] - SLOT.w / 2, slotPusat(i)[1]] : [simpul(m.simpul).x, simpul(m.simpul).y]
  const kiri = i >= 0 || x > ISI.x + ISI.w * 0.55
  const bawah = i >= 0 ? -1 : y > ISI.y + ISI.h * 0.62 ? -1 : 1
  const tepi = i >= 0 ? 0 : R + 6
  return (
    <div className={`jangkar momen-jangkar ${kiri ? 'kiri' : ''}`} style={{ ...di(x, y), '--tepi': tepi, '--arah': bawah }}>
      <motion.div className="momen-isi" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
        <svg className="siku" aria-hidden="true">
          <line className="miring" x1="0" y1="0" x2="44" y2="62" />
          <line x1="44" y1="62" x2="66" y2="62" />
          <circle r="5" />
        </svg>
        <motion.div className="momen" {...MASUK}>
          <p className="momen-label"><Bagian teks={m.label} /></p>
          <p className="momen-teks">{m.teks}</p>
        </motion.div>
      </motion.div>
    </div>
  )
}

function Persetujuan({ gerbang, mulai, daftar, minggu, catatanRencana, nonaktif, tutup, sudah, buka, onMenulis }) {
  // Konten ditunjuk lewat ID, bukan nomor urut: konten baru yang menyelip di depan tidak menggeser isi kartu (dan ketikan revisi).
  const [idPilih, setIdPilih] = useState(mulai || daftar[0]?.id)
  useEffect(() => { if (daftar.some((t) => t.id === mulai)) setIdPilih(mulai) }, [mulai])  // eslint-disable-line react-hooks/exhaustive-deps
  const i = Math.max(0, daftar.findIndex((t) => t.id === idPilih))
  const t = daftar[i]
  if (!t) return null
  const geser = (arah) => setIdPilih(daftar[(i + arah + daftar.length) % daftar.length].id)
  const rencana = gerbang === 'SetujuRencana'
  return (
    <div className={`panel-samping ${rencana ? 'tinggi' : ''}`}>
      <motion.section className={`persetujuan ${rencana ? 'lebar' : ''}`} aria-label="Menunggu keputusan Anda" {...MASUK}>
        <header>
          <p className="momen-label">Menunggu keputusan Anda</p>
          <button className="tutup-kartu" onClick={tutup} aria-label="Tutup kartu persetujuan">×</button>
        </header>
        {rencana ? (
          <PanelRencana key={minggu} daftar={daftar} minggu={minggu} catatanRencana={catatanRencana} nonaktif={nonaktif} selesai={sudah} onMenulis={onMenulis} />
        ) : (
          <>
            <div className="setuju-isi">
              {t.reel ? <img src={thumbUrl(t)} alt={`Cuplikan video ${t.id}`} />
                : t.gambar?.length ? <img className="empat-lima" src={t.gambar[0]} alt={`Halaman pertama ${t.id}`} />
                : <span className="tanpa-gambar">9:16</span>}
              <div>
                <p className="setuju-judul">{pendek(t.judul, 74)}</p>
                <p className="setuju-meta">{t.id}, tayang {tglPendek(t.tanggal)} {(t.jam || '').replace(':', '.')}</p>
                {t.skor != null && <p className="setuju-meta">QA {t.skor} dari 5</p>}
                {t.reel && <a href={t.reel.url} target="_blank" rel="noreferrer">Tonton video</a>}
                {!t.reel && t.gambar?.length > 0 && <button type="button" className="buka-gambar" onClick={() => buka(t.id)}>Lihat {t.gambar.length} gambar</button>}
              </div>
            </div>
            {t.catatan_qa?.length > 0 && (
              <div className="setuju-catatan">
                <p>Catatan QA (tidak menolak, Anda yang memutuskan)</p>
                <ul>{t.catatan_qa.map((c) => <li key={c}>{pendek(rapikanPesan(c), 170)}</li>)}</ul>
              </div>
            )}
            <SoundTren key={`sound-${t.id}`} t={t} nonaktif={nonaktif} />
            {t.skill_terpakai && (
              <details className="teknis">
                <summary>Resep dan skill yang dipakai Nakula</summary>
                <p className="meta">Resep: {t.skill_terpakai.resep || 'belum dipilih'}</p>
                {Object.keys(t.skill_terpakai.skill || {}).length > 0
                  ? <ul>{Object.entries(t.skill_terpakai.skill).map(([k, v]) => <li key={k} title={v.join(', ')}>{k}: {v.length} berkas dibuka</li>)}</ul>
                  : <p className="meta">Belum ada skill yang dibuka.</p>}
                {t.skill_terpakai.contoh_belum?.length > 0 && (
                  <p className="meta">Contoh resep yang belum dibuka: {t.skill_terpakai.contoh_belum.map((c) => c.split('/').slice(-2).join('/')).join(', ')}</p>
                )}
              </details>
            )}
            {daftar.length > 1 && (
              <div className="geser-konten">
                <button type="button" onClick={() => geser(-1)} aria-label="Konten sebelumnya">Sebelumnya</button>
                <span>{i + 1} dari {daftar.length}</span>
                <button type="button" onClick={() => geser(1)} aria-label="Konten berikutnya">Berikutnya</button>
              </div>
            )}
          </>
        )}
        {!rencana && <Keputusan key={t.id} jenis="tayang" id={t.id} nonaktif={nonaktif} selesai={sudah} onMenulis={onMenulis} />}
      </motion.section>
    </div>
  )
}

// ---------------------------------------------------------------- panggung
export default function Panggung({ papan, param, daftarkan, sesudahPutusan, replayServer, penuh, buka }) {
  const [mode, setMode] = useState(param.mode || 'live')
  const [dipilih, setDipilih] = useState(null)         // tokoh yang rinciannya terbuka
  const [sorot, setSorot] = useState(null)             // tokoh di bawah kursor / fokus
  const tutupRincian = useCallback(() => setDipilih(null), [])
  const [mengikuti, setMengikuti] = useState(true)
  const [kecepatan, setKecepatan] = useState(param.kecepatan || 4)
  const [kini, setKini] = useState(() => new Date())
  const diam = useReducedMotion()
  const wadah = useRef(null), svg = useRef(null), lapis = useRef(null), partikel = useRef(null), lapisAtas = useRef(null)
  const minggu = param.minggu || papan.minggu

  useEffect(() => { if (replayServer) setMode('ulang') }, [replayServer])
  useEffect(() => { const t = setInterval(() => setKini(new Date()), 1000); return () => clearInterval(t) }, [])

  const { keadaan: mesin, efek, ulang, setJalan, geser, tutupPersetujuan, bukaPersetujuan } =
    usePanggung({ mode, minggu, kecepatan, otomatis: param.otomatis, lapis: partikel, daftarkan })

  // Live: papan tugas dan pekerja adalah sumber kebenaran (status tokoh, antrean keputusan, slot tayang). Log kejadian
  // hanya menggerakkan animasi aliran dan kamera.
  const idStatus = (s) => papan.tugas.filter((t) => t.status === s).map((t) => t.id)
  let keadaan = mesin
  const nyata = mode === 'live' ? keadaanNyata(papan, mesin.tokoh) : null
  if (nyata) {
    const menunggu = idStatus('Siap disetujui'), rencana = idStatus('Direncanakan')
    const slot = Object.fromEntries([...idStatus('Terjadwal').map((i) => [i, 'terjadwal']), ...idStatus('Tayang').map((i) => [i, 'tayang']), ...idStatus('Dievaluasi').map((i) => [i, 'tayang'])])
    keadaan = { ...mesin, menunggu, rencana, slot, tokoh: nyata.tokoh, fokus: nyata.aktif || mesin.fokus }   // kamera tetap di yang bekerja
  }
  const kartuKerja = nyata?.kartu || []
  const { sambung, belum } = tataSaluran(papan.tersambung)
  const tanpaIzin = papan.belum_didaftarkan || []
  // Kolom jadwal hanya memuat SLOT.jumlah kartu: yang terbaru ditampilkan, sisanya ada di halaman Jadwal tayang.
  const slotTampil = useMemo(() => (papan.tugas.length > SLOT.jumlah ? papan.tugas.slice(-SLOT.jumlah) : papan.tugas), [papan.tugas])
  const jumlahUnggah = (platform) => papan.tugas.filter((t) => terunggah(t, platform)).length
  const ketNode = (id) => (id === 'Instagram' && papan.instagram ? keteranganInstagram(papan.instagram, nyata?.ket.Instagram) : nyata?.ket[id])
  const ketSambung = (platform) => (tanpaIzin.includes(platform) ? 'Belum siap mengunggah' : jumlahUnggah(platform) ? `${jumlahUnggah(platform)} video terunggah` : 'Belum ada unggahan')

  // Live: begitu halaman dibuka dengan konten yang menunggu, kartu persetujuan langsung tampil sekali.
  const pernah = useRef(false)
  useEffect(() => {
    if (mode !== 'live') { pernah.current = false; return undefined }
    if (pernah.current || !keadaan.menunggu.length || param.tanpaKartu) return undefined
    pernah.current = true
    const t = setTimeout(() => bukaPersetujuan('SetujuTayang', keadaan.menunggu[0]), 1200)
    return () => clearTimeout(t)
  }, [mode, keadaan.menunggu.length])  // eslint-disable-line react-hooks/exhaustive-deps

  // Selama admin menulis revisi (atau memilih keputusan rencana), kartu DITAHAN: konten lain yang jadi tidak boleh menimpanya.
  const [tahan, setTahan] = useState(null)
  const terbaru = useRef(null)
  terbaru.current = efek.persetujuan
  const onMenulis = useCallback((menulis) => setTahan((lama) => (menulis ? lama || terbaru.current : null)), [])
  const persetujuan = tahan || efek.persetujuan
  const gerbang = persetujuan?.gerbang
  const antre = gerbang === 'SetujuRencana' ? keadaan.rencana : keadaan.menunggu
  const daftarSetuju = gerbang ? antre.map((id) => papan.tugas.find((t) => t.id === id)).filter(Boolean) : []
  const kartuTampil = daftarSetuju.length > 0 && !dipilih       // rincian yang diminta pengguna didahulukan

  // klik tokoh: gerbang dengan antrean membuka kartu keputusan, selain itu panel rinciannya
  const pilihTokoh = (id) => {
    const antrean = id === 'SetujuTayang' ? keadaan.menunggu : id === 'SetujuRencana' ? keadaan.rencana : []
    if (antrean.length) { setDipilih(null); setMengikuti(true); bukaPersetujuan(id, antrean[0]) }
    else setDipilih((lama) => (lama === id ? null : id))
  }

  // sasaran kamera
  const slotMomen = efek.momen?.slot ? papan.tugas.findIndex((t) => t.id === efek.momen.slot) : -1
  let pusat
  if (slotMomen >= 0) pusat = [slotPusat(slotMomen)[0] - 150, slotPusat(slotMomen)[1]]
  const diamLiveKartu = mode === 'live' && !keadaan.fokus      // saat diam kartu tidak memaksa zoom
  const sasaran = (rasio) => {
    const lebar = wadah.current?.clientWidth || 1280
    if (dipilih && lebar > 900) {                  // panel rincian di kanan: seluruh panggung muat di sisa lebar, tak ada tokoh tertutup
      const sisa = lebar - LEBAR_RINCIAN
      const v = seluruh((rasio * sisa) / lebar, sisa)
      return { ...v, w: (v.w * lebar) / sisa }
    }
    if (!mengikuti || diamLiveKartu) return seluruh(rasio, lebar)
    if (!kartuTampil) return ikuti(keadaan.fokus, rasio, pusat, lebar)
    // kartu persetujuan menempati sisi kanan layar: geser kamera supaya gerbang berada tepat di kirinya
    const g = simpul(gerbang)
    const skala = lebar / (seluruh(rasio, lebar).w / ZOOM_IKUTI)
    const lebarKartu = gerbang === 'SetujuRencana' ? LEBAR_RENCANA : LEBAR_KARTU
    const geserX = lebar > 700 ? (lebar - lebarKartu - 100 - lebar / 2) / skala : 0
    return ikuti(keadaan.fokus, rasio, [g.x - geserX, g.y + (lebar > 700 ? 0 : 110)], lebar)
  }
  const kunciKamera = [mengikuti, keadaan.fokus?.simpul, keadaan.fokus?.dari, pusat?.join(), kartuTampil && gerbang, diamLiveKartu, !!dipilih].join('|')
  useKamera(wadah, svg, lapis, sasaran, kunciKamera, diam, mode === 'ulang' ? 700 : 1100)

  const ts = mode === 'ulang' ? keadaan.ts : null
  const jamTeks = mode === 'ulang' ? (ts ? ts.slice(11, 16).replace(':', '.') : '--.--') : `${pad(kini.getHours())}.${pad(kini.getMinutes())}`
  const tanggal = mode === 'ulang' ? (ts ? tglPendek(ts.slice(0, 10)) : '') : tglPendek(`${kini.getFullYear()}-${pad(kini.getMonth() + 1)}-${pad(kini.getDate())}`)

  return (
    <section className={`panggung mode-${mode} ${penuh ? 'penuh' : ''} ${kartuTampil ? 'redup' : ''}`} ref={wadah} aria-label="Panggung alur kerja"
      data-ketukan={ulang.n} data-jumlah={ulang.jumlah} data-jalan={ulang.jalan ? 1 : 0}>
      <svg ref={svg} className={`dunia ${sorot ? 'menyorot' : ''}`} role="group" aria-label="Tokoh agen Dalang dan aliran hasil kerja di antara mereka">
        <defs>
          <GradienInstagram />
        </defs>
        <Garis keadaan={keadaan} tugas={slotTampil} sambung={sambung} tampilRevisi={efek.revisi} diam={diam} sorot={sorot} />
        <Partikel ref={partikel} diam={diam} atas={lapisAtas} />
        <KartuSlot keadaan={keadaan} tugas={slotTampil} lebihAwal={papan.tugas.length - slotTampil.length} buka={buka} />
        <KolomTujuan daftar={TUJUAN} dipilih={dipilih} buka={pilihTokoh} sorot={setSorot} />
        {belum.map((n) => (
          <Tokoh key={n.id} n={n} status="belum" keterangan="Belum tersambung" putus nyala={false} dipilih={dipilih === n.id} sorot={setSorot} jumlah={0} buka={() => pilihTokoh(n.id)} />
        ))}
        {sambung.map((n) => (
          <Tokoh key={n.id} n={n} status={jumlahUnggah(n.id) ? 'selesai' : 'belum'} keterangan={ketSambung(n.id)} nyala={false}
            dipilih={dipilih === n.id} sorot={setSorot} jumlah={0} buka={() => pilihTokoh(n.id)} />
        ))}
        {NODES.map((n) => (
          <Tokoh key={n.id} n={n} status={keadaan.tokoh[n.id]} keterangan={ketNode(n.id)} nyala={efek.nyala.includes(n.id)} dipilih={dipilih === n.id} sorot={setSorot}
            jumlah={n.id === 'SetujuTayang' ? keadaan.menunggu.length : n.id === 'SetujuRencana' ? keadaan.rencana.length : 0}
            anda={n.id === 'Kreatif' && keadaan.tokoh.Kreatif === 'menunggu' && Boolean(nyata) && papan.tugas.some(menungguPembuka)}
            buka={() => pilihTokoh(n.id)} />
        ))}
        <g ref={lapisAtas} aria-hidden="true" />
      </svg>

      <div className="lapis" ref={lapis}>
        <AnimatePresence>
          {efek.kartu && !(kartuTampil && efek.kartu.simpul === gerbang) && !kartuKerja.some((k) => k.simpul === efek.kartu.simpul) && <Kartu key={efek.kartu.kunci} k={efek.kartu} />}
          {/* Saat kartu persetujuan terbuka (konten lain lolos QA), kartu pekerja yang sedang jalan disembunyikan, tetapi kartu GAGAL
              tidak: kegagalan konten lain tidak boleh hilang tertutup nilai konten yang berhasil. */}
          {!dipilih && kartuKerja.filter((k) => !kartuTampil || !k.jalan).map((k) => <KartuKerja key={`kerja-${k.simpul}`} k={k} kini={kini.getTime()} selesai={sesudahPutusan} />)}
          {efek.momen && !kartuTampil && <Momen key={efek.momen.kunci} m={efek.momen} tugas={slotTampil} />}
        </AnimatePresence>
      </div>

      <AnimatePresence>
        {kartuTampil && (
          <Persetujuan key="setuju" gerbang={gerbang} mulai={persetujuan.tugas} daftar={daftarSetuju} minggu={minggu} onMenulis={onMenulis}
            catatanRencana={papan.catatan_rencana} nonaktif={mode === 'ulang'} tutup={tutupPersetujuan} sudah={() => sesudahPutusan()} buka={buka} />
        )}
        {dipilih && (
          <Inspektur key="rincian" id={dipilih} papan={papan} tugas={papan.tugas} minggu={minggu} sampai={mode === 'ulang' ? keadaan.ts || '0' : null}
            status={sambung.some((t) => t.id === dipilih) ? ketSambung(dipilih) : belum.some((t) => t.id === dipilih) ? 'Belum tersambung' : TUJUAN.some((t) => t.id === dipilih) ? 'Belum dibuat' : ketNode(dipilih) || STATUS[keadaan.tokoh[dipilih]]} tutup={tutupRincian} buka={buka} sesudah={sesudahPutusan} muncul={MASUK} />
        )}
      </AnimatePresence>

      <Legenda adaSambungan={sambung.length > 0} />

      <div className="jam-panggung" aria-live="off">
        <p className="angka">{jamTeks}</p>
        <p className="tanggal">{tanggal ? `${tanggal}, WIB` : 'WIB'}</p>
      </div>

      <div className="kendali">
        <div className="pilih" role="group" aria-label="Mode">
          <button aria-pressed={mode === 'live'} disabled={replayServer} onClick={() => setMode('live')}>Live</button>
          <button aria-pressed={mode === 'ulang'} onClick={() => setMode('ulang')}>Putar ulang</button>
        </div>
        <div className="pilih" role="group" aria-label="Kamera">
          <button aria-pressed={mengikuti} onClick={() => setMengikuti(true)}>Ikuti</button>
          <button aria-pressed={!mengikuti} onClick={() => setMengikuti(false)}>Lihat semua</button>
        </div>
        <p className="ajakan">Klik tokoh untuk melihat rinciannya</p>
      </div>

      {mode === 'ulang' && (
        <div className="pemutar">
          <button className="putar-jeda" onClick={() => setJalan(!ulang.jalan)} disabled={!ulang.jumlah} aria-label={ulang.jalan ? 'Jeda' : 'Putar'}>
            <svg viewBox="0 0 16 16" aria-hidden="true">{ulang.jalan ? <path d="M3 2h3.5v12H3zM9.5 2H13v12H9.5z" /> : <path d="M3.5 1.8 14 8 3.5 14.2z" />}</svg>
          </button>
          <div className="pilih" role="group" aria-label="Kecepatan">
            {[1, 4, 16].map((k) => <button key={k} aria-pressed={kecepatan === k} onClick={() => setKecepatan(k)}>{k}×</button>)}
          </div>
          <input type="range" min="0" max={ulang.total || 1} step="0.5" value={ulang.pos} onChange={(e) => geser(+e.target.value)} aria-label="Waktu putar ulang" />
          <span className="posisi">{ulang.jumlah ? `${ulang.n} dari ${ulang.jumlah}` : `Memuat kejadian ${minggu || ''}`}</span>
        </div>
      )}
    </section>
  )
}
