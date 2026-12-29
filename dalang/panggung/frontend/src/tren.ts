// Kalimat pendek untuk halaman Tren.
export const sisaTren = (k: { tolak: string; sisa: number; status: string }): string => {
  if (k.tolak) return k.tolak
  if (k.sisa <= 0) return 'Hari terakhir'
  const arah = k.status === 'turun' ? 'Mulai turun, ' : ''
  const kata = `${arah}sisa ${k.sisa} hari`
  return kata[0].toUpperCase() + kata.slice(1)
}

export const saranFormat = (s: string): string =>
  ({ video: 'lebih baik video', carousel: 'lebih baik carousel', imbang: 'imbang' } as Record<string, string>)[s] || 'data belum cukup'

export const jadwalTren = (selang: number): string =>
  `Dinilai ulang ${selang > 1 ? `tiap ${selang} hari` : 'sekali sehari'} selama Panggung menyala; tanggal basi dicek terus.`

// Berapa kali tren baru benar-benar ditemukan; sesudah cukup data, sarankan dijarangkan bila kebanyakan kosong.
export const catatanSelang = (riwayat: { baru: number }[], uji: number, selang: number): string => {
  if (!riwayat.length) return ''
  const isi = riwayat.filter((r) => r.baru > 0).length
  const hitungan = `Tren baru yang layak ditemukan di ${isi} dari ${riwayat.length} pembaruan terakhir.`
  return riwayat.length >= uji && isi * 2 < riwayat.length && selang < 2 ? `${hitungan} Kebanyakan kosong, jadi penilaiannya bisa dijarangkan jadi tiap 2 atau 3 hari.` : hitungan
}
