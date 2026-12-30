// Halaman Tren: kartu tren yang sudah dipahami Anoman, idenya, sound yang naik, dan kapan video atau carousel. Disegarkan sekali sehari.
import React, { useCallback, useEffect, useState } from 'react'
import { minta } from './Arsip.jsx'
import { namaFormat } from './Jadwal.jsx'
import { rapikanPesan } from './pesan.ts'
import { tanggalPendek } from './stage/inspektur.ts'
import { catatanSelang, jadwalTren, saranFormat, sisaTren } from './tren.ts'

const RISIKO = { aman: 'Aman', 'hati-hati': 'Hati-hati', hindari: 'Hindari' }
const PILAR = { skit: 'Skit', fakta: 'Fakta', lore: 'Lore', selingan: 'Selingan' }
const ribuan = (n) => n >= 1e6 ? `${(n / 1e6).toFixed(1).replace('.', ',')} juta` : `${Math.round(n / 1e3)} ribu`
const situs = (url) => { try { return new URL(url).hostname.replace(/^www\./, '') } catch { return url } }

function Ide({ i, buat }) {
  return (
    <li>
      <p className="kalimat-ide">{i.kalimat}</p>
      <p className="meta">{PILAR[i.pilar] || i.pilar}, {namaFormat(i.format).toLowerCase()}. {i.kenapa}</p>
      {buat && <button type="button" className="tombol" onClick={() => buat(i)}>Buat ini</button>}
    </li>
  )
}

function Kartu({ k, buat }) {
  return (
    <article className="kartu-tren">
      <header>
        <h3>{k.nama}</h3>
        <p className={k.cepat ? 'sisa segera' : 'sisa'}>{sisaTren(k)}</p>
      </header>
      <p>{k.arti}</p>
      <p className="meta"><b>{RISIKO[k.risiko]}.</b> {k.alasan_risiko}</p>
      {!k.tolak && k.dugaan_basi && <p className="dugaan"><b>{k.diduga_lewat ? 'Anoman menduga sudah lewat.' : `Anoman menduga hanya sampai ${tanggalPendek(k.dugaan_basi)}.`}</b> {k.dugaan_alasan}</p>}
      {k.ide.length > 0
        ? <ol className="ide-tren">{k.ide.map((i) => <Ide key={i.kalimat} i={i} buat={!k.tolak && buat} />)}</ol>
        : <p className="meta">Tanpa ide: {k.alasan_lewati || k.tolak}</p>}
      <details>
        <summary>Asal, contoh pakai, dan sumber</summary>
        {k.asal_usul && <p>{k.asal_usul}</p>}
        {k.contoh.length > 0 && <><h4>Dipakai orang seperti ini</h4><ul>{k.contoh.map((c) => <li key={c.teks}>{c.teks}</li>)}</ul></>}
        {k.contoh_salah.teks && <><h4>Salah pakai</h4><p>{k.contoh_salah.teks} <span className="meta">{k.contoh_salah.kenapa}</span></p></>}
        {k.pro && <><h4>Yang disukai</h4><p>{k.pro}</p></>}
        {k.kontra && <><h4>Yang diprotes</h4><p>{k.kontra}</p></>}
        <h4>Sumber</h4>
        <ul>{k.sumber.map((s) => <li key={s.url}><a href={s.url} target="_blank" rel="noreferrer">{situs(s.url)}</a>, {tanggalPendek(s.tanggal)}</li>)}</ul>
      </details>
    </article>
  )
}

export default function Tren({ nonaktif, buat, buka }) {
  const [d, setD] = useState(null)
  const [galat, setGalat] = useState('')
  const jalan = ['antre', 'bekerja'].includes(d?.pekerjaan?.status)

  const muat = useCallback(async () => {
    const { data, galat: g } = await minta('/api/tren')
    setGalat(g || '')
    if (data) setD(data)
  }, [])
  useEffect(() => { muat() }, [muat])
  useEffect(() => {                                  // selama Anoman bekerja, halaman ikut berganti sendiri
    const t = setInterval(muat, jalan ? 5000 : 60000)
    return () => clearInterval(t)
  }, [muat, jalan])

  const perbarui = async () => {
    const { galat: g } = await minta('/api/tren', { aksi: 'perbarui' })
    if (g) setGalat(g)
    else muat()
  }
  const hidup = d?.kartu.filter((k) => !k.tolak) || [], lewat = d?.kartu.filter((k) => k.tolak) || []

  return (
    <main id="isi-utama" tabIndex={-1} className="tren container">
      <header className="kepala-tren">
        <div>
          <h2>Tren</h2>
          {d && <p className="meta" role="status">
            {jalan ? `Anoman sedang bekerja: ${(d.pekerjaan.pesan || d.pekerjaan.tahap || '').toLowerCase()}`
              : d.diperbarui ? `Diperbarui ${d.diperbarui === d.hari_ini ? 'hari ini' : tanggalPendek(d.diperbarui)}${d.pukul ? ` pukul ${d.pukul}` : ''}. ${jadwalTren(d.selang)}` : 'Belum pernah diperbarui.'}
          </p>}
          {d && <p className="meta">{catatanSelang(d.riwayat, d.uji_selang, d.selang)}</p>}
        </div>
        {d && !nonaktif && <button type="button" className="tombol" disabled={jalan} onClick={perbarui}>{jalan ? 'Sedang diperbarui' : 'Perbarui sekarang'}</button>}
      </header>
      {galat && <p className="galat" role="alert">{galat}</p>}
      {!jalan && d?.pekerjaan?.status === 'gagal' && <p className="galat" role="alert">Pembaruan terakhir gagal: {rapikanPesan(d.pekerjaan.pesan)}</p>}

      {d?.nyangkut.length > 0 && (
        <section className="nyangkut" aria-labelledby="j-nyangkut">
          <h3 id="j-nyangkut">Trennya keburu basi</h3>
          <ul>{d.nyangkut.map((n) => <li key={n.id}><button type="button" className="tombol" onClick={() => buka(n.id)}>{n.id}</button> {n.pesan}</li>)}</ul>
          <p className="meta">Buka kontennya untuk memajukan jadwal, mengubah, atau menghapusnya.</p>
        </section>
      )}

      {d && (
        <div className="kolom-tren">
          <section aria-label="Tren yang bisa dipakai">
            {hidup.length === 0 && <p>Belum ada tren yang layak dipakai hari ini.</p>}
            {hidup.map((k) => <Kartu key={k.nama} k={k} buat={nonaktif ? null : buat} />)}
            {d.kandidat?.length > 0 && (
              <details className="tren-lewat">
                <summary>Juga ramai, belum dibuatkan ide ({d.kandidat.length})</summary>
                <ul>{d.kandidat.map((k) => <li key={k.nama}><a href={k.sumber} target="_blank" rel="noreferrer">{k.nama}</a>: {k.keputusan}</li>)}</ul>
              </details>
            )}
            {lewat.length > 0 && (
              <details className="tren-lewat">
                <summary>Tidak dipakai lagi ({lewat.length})</summary>
                <ul>{lewat.map((k) => <li key={k.nama}><b>{k.nama}</b>: {k.tolak}</li>)}</ul>
              </details>
            )}
          </section>
          <aside>
            {d.contoh?.video > 0 && (
              <section aria-labelledby="j-contoh">
                <h3 id="j-contoh">Video animasi yang ramai</h3>
                <p className="meta">{d.contoh.video} video dalam 30 hari, biasanya {ribuan(d.contoh.median_tayangan)} tayangan dan {d.contoh.median_durasi} detik. {d.contoh.kanal_kecil} di antaranya dari kanal kecil.</p>
                <h4>Tentang apa</h4>
                <ul>{d.contoh.tema.map((t) => <li key={t.nama}><a href={t.contoh} target="_blank" rel="noreferrer">{t.nama}</a> <span className="meta">{t.video} video, {ribuan(t.median_tayangan)} tayangan</span></li>)}</ul>
                <details>
                  <summary>Contoh teratas</summary>
                  <ul>{d.contoh.teratas.map((v) => <li key={v.url}><a href={v.url} target="_blank" rel="noreferrer">{v.judul}</a> <span className="meta">{v.platform}, {ribuan(v.tayangan)} tayangan, {v.durasi} detik</span></li>)}</ul>
                </details>
                {d.contoh.pelajaran.length > 0 && (
                  <details>
                    <summary>Pelajaran dari yang sudah dibedah ({d.contoh.pelajaran.length})</summary>
                    <ul>{d.contoh.pelajaran.map((p) => <li key={p.url}><a href={p.url} target="_blank" rel="noreferrer">{p.judul}</a>: {p.pelajaran} <span className="meta">Bunyi: {p.bunyi}</span></li>)}</ul>
                  </details>
                )}
              </section>
            )}
            <section aria-labelledby="j-sound">
              <h3 id="j-sound">Sound yang sedang naik</h3>
              {d.audio.length === 0 && <p className="meta">Belum ada.</p>}
              <ul className="daftar-sound">{d.audio.map((a) => (
                <li key={a.judul}><a href={a.sumber} target="_blank" rel="noreferrer">{a.judul}</a><span className="meta">{a.platform === 'tiktok' ? 'TikTok' : 'Instagram'}, {a.mood}</span></li>
              ))}</ul>
              <p className="meta">Judul saja. Cek dulu di aplikasinya, lalu pasang sendiri saat mengunggah.</p>
            </section>
            <section aria-labelledby="j-format">
              <h3 id="j-format">Video atau carousel?</h3>
              {[['Akun sejenis', d.pantau.banding.kita], ['Merek besar', d.pantau.banding.lintas]].map(([judul, b]) => b.length > 0 && (
                <dl key={judul}>
                  <dt>{judul}</dt>
                  {b.map((x) => <dd key={x.isi}><span>{x.isi}</span> {saranFormat(x.saran)}</dd>)}
                </dl>
              ))}
              <p className="meta">Dari suka dan komentar 60 hari terakhir, bukan jangkauan.{d.pantau.diambil && ` Data ${tanggalPendek(d.pantau.diambil)}.`}</p>
            </section>
            {d.pantau.pola.length > 0 && (
              <section aria-labelledby="j-pola">
                <h3 id="j-pola">Pembuka yang berhasil</h3>
                <ul>{d.pantau.pola.map((p) => <li key={p.pola}>{p.pola} <span className="meta">{String(p.median_rasio).replace('.', ',')} kali biasanya, {p.n} postingan</span></li>)}</ul>
              </section>
            )}
            {d.pantau.menonjol.length > 0 && (
              <details>
                <summary>Postingan merek besar yang menonjol</summary>
                <ul>{d.pantau.menonjol.map((p) => <li key={p.permalink}><a href={p.permalink} target="_blank" rel="noreferrer">@{p.akun}</a>, {p.jenis}: {p.hook}</li>)}</ul>
              </details>
            )}
          </aside>
        </div>
      )}
    </main>
  )
}
