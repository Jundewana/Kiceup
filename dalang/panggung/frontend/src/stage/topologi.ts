// Topologi + tata letak panggung (koordinat dunia SVG). Topologi EDGES tidak diubah: garis hanya untuk aliran barang.
// Acuan tampilan: docs/ui-ref/demo_*.png — tokoh disusun bergelombang, garis bezier halus di belakang tokoh.

export type Titik = [number, number]
export type Bentuk = 'tokoh' | 'gerbang' | 'tujuan'
export interface Simpul { id: string; bentuk: Bentuk; x: number; y: number; nama: string; peran: string; inisial: string }
export interface Garis { id: string; dari: string; ke: string; jenis: 'alur' | 'periksa' | 'umpan' | 'revisi'; p: [Titik, Titik, Titik, Titik] }

export const DUNIA = { w: 2400, h: 1400 }
export const GESER: Titik = [380, 330]          // letak isi di tengah kanvas dunia
export const R = 28                              // tokoh Ø56
export const GERBANG = { w: 72, h: 44 }
// Penanda jadwal: satu per konten, ringkas (nomor dan jam); rincian ada di jadwal bawah dan jendela pratinjau.
export const SLOT = { w: 96, h: 32, x: 1330, atas: 111, jarak: 48, jumlah: 7 }
// Ujung kanan: Instagram. Tujuan unggah lain (kotak 2×2) di pojok kanan bawah, di luar alur kerja.
export const KANAN = { x: 1590, instagram: 300 }

const s = (id: string, bentuk: Bentuk, x: number, y: number, nama: string, peran: string, inisial: string): Simpul =>
  ({ id, bentuk, x: x + GESER[0], y: y + GESER[1], nama, peran, inisial })

export const NODES: Simpul[] = [
  s('Dalang', 'tokoh', 200, 170, 'Dalang', 'Orkestrator', 'D'),
  s('Riset', 'tokoh', 212, 352, 'Anoman', 'Peneliti tren', 'A'),
  s('Perencana', 'tokoh', 378, 450, 'Kresna', 'Penyusun strategi', 'K'),
  s('SetujuRencana', 'gerbang', 520, 318, 'Setuju rencana', 'Admin (Anda)', '✓'),
  s('Kreatif', 'tokoh', 664, 192, 'Cepot', 'Penulis naskah', 'C'),
  s('Racik', 'tokoh', 812, 322, 'Nakula', 'Pembuat video & gambar', 'N'),
  s('QA', 'tokoh', 962, 196, 'Yudistira', 'Penjaga kejujuran', 'Y'),
  s('SetujuTayang', 'gerbang', 1076, 380, 'Setuju tayang', 'Admin (Anda)', '✓'),
  s('Unggah', 'tokoh', 1196, 230, 'Gatotkaca', 'Pengunggah', 'G'),
  s('Instagram', 'tokoh', KANAN.x, KANAN.instagram, 'Instagram', 'Akun tes', 'IG'),
  s('Analis', 'tokoh', 690, 600, 'Sadewa', 'Pembaca Insights', 'S'),
]

// Tujuan unggah selain Instagram: kotak seukuran kartu jadwal, dua kolom di pojok kanan bawah (kolom kanan segaris Instagram).
// Belum tersambung ke pengunggah mana pun, jadi bukan bagian alur kerja agen (tidak ada di NODES/EDGES; tidak menerima kejadian).
export const TUJUAN: Simpul[] = ['TikTok', 'YouTube', 'X', 'Threads'].map((nama, i) => ({
  id: nama, bentuk: 'tujuan' as const, x: KANAN.x + GESER[0] - (1 - (i % 2)) * (SLOT.w + 10), y: 626 + GESER[1] + Math.floor(i / 2) * 42,
  nama, peran: 'Tujuan unggah', inisial: nama[0],
}))
// Saat tidak disorot, keempatnya bertumpuk di tengah petak itu; TUJUAN adalah letak sesudah menyebar.
export const TUMPUK = {
  x: (TUJUAN[0].x + TUJUAN[3].x) / 2, y: (TUJUAN[0].y + TUJUAN[3].y) / 2, geser: 20,
  pusat: (i: number): Titik => [TUMPUK.x + (i - 1.5) * TUMPUK.geser, TUMPUK.y],
}

// Tujuan yang sudah tersambung lewat API keluar dari tumpukan redup dan menjadi bulatan di dekat Instagram: tempat pertama
// tepat di atasnya, kedua di kanan atasnya.
const TEMPAT_SAMBUNG: Titik[] = [[KANAN.x, 130], [KANAN.x + 110, 215]]
export const tataTujuan = (tersambung: string[] = []): { sambung: Simpul[]; redup: Simpul[] } => {
  const sambung = TUJUAN.filter((t) => tersambung.includes(t.id)).slice(0, TEMPAT_SAMBUNG.length)
    .map((t, i) => s(t.id, 'tokoh', TEMPAT_SAMBUNG[i][0], TEMPAT_SAMBUNG[i][1], t.nama, 'Kanal tes', t.inisial))
  // yang tersisa merapat lagi, supaya tidak ada lubang bekas yang sudah pindah
  const redup = TUJUAN.filter((t) => !sambung.some((x) => x.id === t.id)).map((t, i) => ({ ...t, x: TUJUAN[i].x, y: TUJUAN[i].y }))
  return { sambung, redup }
}
/** Jalur kartu jadwal ke-i → tujuan tersambung `n` (hanya digambar untuk yang sudah terunggah). */
export const garisKe = (n: Simpul, i: number): [Titik, Titik, Titik, Titik] => {
  const [cx, cy] = slotPusat(i), x = cx + SLOT.w / 2, a = ((-40 + (80 * i) / (SLOT.jumlah - 1)) * Math.PI) / 180
  const qx = n.x - (R + 9) * Math.cos(a), qy = n.y + (R + 9) * Math.sin(a), mx = (x + qx) / 2
  return [[x, cy], [mx, cy], [mx, qy], [qx, qy]]
}

export const simpul = (id: string): Simpul => {
  const n = NODES.find((x) => x.id === id) ?? TUJUAN.find((x) => x.id === id)
  if (!n) throw new Error(`simpul tidak dikenal: ${id}`)
  return n
}

// Kotak teks (nama, peran, status) di bawah tiap tokoh, dari status terpanjang yang wajar. Garis menjaga jarak JARAK_LABEL
// darinya (12 px di layar 1440 pada "Lihat semua", skala ±0,8), termasuk garis milik tokoh itu sendiri.
export const JARAK_LABEL = 15
const LEBAR_LABEL: Record<string, number> = { Dalang: 36, Unggah: 40, Racik: 90, Instagram: 72, Analis: 90 }
export const kotakLabel = (n: Simpul) => {
  const w = LEBAR_LABEL[n.id] ?? 64, gerbang = n.bentuk === 'gerbang'
  return { x0: n.x - w, x1: n.x + w, y0: n.y + (gerbang ? 34 : 40), y1: n.y + (gerbang ? 87 : 93) }
}

// S-lengkung dengan singgung mendatar (seperti gelombang di demo), dari pusat ke pusat; simpul menutupi ujungnya.
const gelombang = (a: string, b: string): [Titik, Titik, Titik, Titik] => {
  const p = simpul(a), q = simpul(b), mx = (p.x + q.x) / 2
  return [[p.x, p.y], [mx, p.y], [mx, q.y], [q.x, q.y]]
}
// Kendali ditulis dalam koordinat isi (sebelum GESER).
const lengkung = (a: string, b: string, c1: Titik, c2: Titik): [Titik, Titik, Titik, Titik] => {
  const p = simpul(a), q = simpul(b)
  return [[p.x, p.y], [c1[0] + GESER[0], c1[1] + GESER[1]], [c2[0] + GESER[0], c2[1] + GESER[1]], [q.x, q.y]]
}
const g = (dari: string, ke: string, jenis: Garis['jenis'], p: [Titik, Titik, Titik, Titik]): Garis => ({ id: `${dari}>${ke}`, dari, ke, jenis, p })

// Satu-satunya daftar garis. Titik kendali dipilih supaya tidak ada garis yang melewati label tokoh (kotakLabel): garis
// meninggalkan dan mendatangi tokoh dari samping atau atas, bukan dari bawah. Dijaga tes di engine.test.mjs.
export const EDGES: Garis[] = [
  g('Dalang', 'Riset', 'alur', lengkung('Dalang', 'Riset', [338, 220], [216, 280])),
  g('Riset', 'Perencana', 'alur', lengkung('Riset', 'Perencana', [306, 324], [300, 452])),
  g('Perencana', 'SetujuRencana', 'alur', lengkung('Perencana', 'SetujuRencana', [449, 450], [389, 298])),
  g('SetujuRencana', 'Kreatif', 'alur', lengkung('SetujuRencana', 'Kreatif', [592, 318], [552, 152])),
  g('Kreatif', 'Racik', 'alur', lengkung('Kreatif', 'Racik', [778, 172], [738, 322])),
  g('Racik', 'QA', 'alur', lengkung('Racik', 'QA', [887, 322], [847, 176])),
  g('QA', 'SetujuTayang', 'alur', lengkung('QA', 'SetujuTayang', [1099, 156], [1019, 380])),
  g('SetujuTayang', 'Unggah', 'alur', lengkung('SetujuTayang', 'Unggah', [1136, 380], [1056, 210])),
  // Gatotkaca → Instagram tidak punya garis sendiri: lewat kolom jadwal (garisSlot), lalu berkas bersama atau garis konten yang tayang.
  // Memutar lewat kanan: sisi kiri Instagram milik garis konten, bawahnya label.
  g('Instagram', 'Analis', 'alur', lengkung('Instagram', 'Analis', [1860, 320], [1620, 640])),
  g('Analis', 'Riset', 'umpan', lengkung('Analis', 'Riset', [320, 730], [-50, 380])),
  // Yudistira memeriksa dua kali: naskah (lengkung atas, sebelum ada video) dan hasil video (lewat Nakula).
  g('Kreatif', 'QA', 'periksa', lengkung('Kreatif', 'QA', [724, 84], [902, 84])),
  g('QA', 'Kreatif', 'revisi', lengkung('QA', 'Kreatif', [890, 140], [736, 140])),
  g('SetujuRencana', 'Perencana', 'revisi', lengkung('SetujuRencana', 'Perencana', [400, 290], [352, 350])),
  g('QA', 'Racik', 'revisi', lengkung('QA', 'Racik', [775, 200], [880, 345])),
  g('SetujuTayang', 'Racik', 'revisi', lengkung('SetujuTayang', 'Racik', [990, 440], [925, 320])),
]

export const slotPusat = (i: number): Titik => [SLOT.x + GESER[0] + SLOT.w / 2, SLOT.atas + GESER[1] + i * SLOT.jarak]
/** Garis tipis Gatotkaca → kartu slot ke-i (sambungan tampilan, bukan bagian topologi alur). */
export const garisSlot = (i: number): [Titik, Titik, Titik, Titik] => {
  // Berangkat mendatar cukup jauh sebelum turun, supaya garis ke kartu bawah tidak lewat di label Gatotkaca.
  const p = simpul('Unggah'), [cx, cy] = slotPusat(i), x = cx - SLOT.w / 2, d = x - p.x
  return [[p.x, p.y], [p.x + d * 0.75, p.y], [p.x + d * 0.5, cy], [x, cy]]
}

/** Titik tiba garis konten ke-i di kiri bulatan Instagram: tersebar dari −75° ke +9° (kiri atas), supaya tiap konten punya
 *  ujung sendiri dan sisi kiri bawah tetap bebas untuk garis ke Sadewa. */
export const titikInstagram = (i: number): Titik => {
  const n = simpul('Instagram'), a = ((-75 + (84 * i) / (SLOT.jumlah - 1)) * Math.PI) / 180
  return [n.x - (R + 9) * Math.cos(a), n.y + (R + 9) * Math.sin(a)]
}
/** Jalur kartu jadwal ke-i → Instagram (hijau bila konten sudah tayang). Sambungan tampilan, bukan bagian topologi alur. */
export const garisInstagram = (i: number): [Titik, Titik, Titik, Titik] => {
  const [cx, cy] = slotPusat(i), x = cx + SLOT.w / 2, [qx, qy] = titikInstagram(i), mx = (x + qx) / 2
  return [[x, cy], [mx, cy], [mx, qy], [qx, qy]]
}

/** Berkas bersama kolom jadwal → Instagram: satu kurung di kanan kartu-kartu berisi, lalu SATU garis ke Instagram.
 *  Garis per konten (garisInstagram) hanya digambar untuk yang sudah tayang. */
export const berkasInstagram = (jumlah: number): { kurung: string; batang: [Titik, Titik, Titik, Titik] } | null => {
  const n = Math.min(jumlah, SLOT.jumlah)
  if (!n) return null
  const atas = slotPusat(0)[1], bawah = slotPusat(n - 1)[1], tepi = slotPusat(0)[0] + SLOT.w / 2, x = tepi + 14, y = (atas + bawah) / 2
  const ig = simpul('Instagram'), qx = ig.x - R - 9, mx = (x + qx) / 2
  const gigi = Array.from({ length: n }, (_, i) => `M${tepi + 3} ${slotPusat(i)[1]}H${x}`).join('')
  return { kurung: `${gigi}M${x} ${atas}V${bawah}`, batang: [[x, y], [mx, y], [mx, ig.y], [qx, ig.y]] }
}

/** Garis hanya untuk slot yang berisi konten: minggu dengan lima konten tidak boleh menunjuk dua slot kosong. */
export const garisJadwal = (jumlah: number) => Array.from({ length: Math.min(jumlah, SLOT.jumlah) }, (_, i) => garisSlot(i))

export const pathD =([a, b, c, d]: [Titik, Titik, Titik, Titik]): string => `M${a[0]} ${a[1]} C${b[0]} ${b[1]} ${c[0]} ${c[1]} ${d[0]} ${d[1]}`

/** Tujuan tersambung `n` → Sadewa. Tidak punya jalan sendiri (selalu menabrak label): ia bermuara ke garis Instagram → Sadewa
 *  di kanan bawah Instagram, lalu sejalan sampai Sadewa. `muara` = kurva sampai titik temu; `d` = seluruh jalurnya. */
export const garisSadewa = (n: Simpul): { muara: [Titik, Titik, Titik, Titik]; d: string } => {
  const p = EDGES.find((e) => e.id === 'Instagram>Analis')!.p, t = 0.26
  const campur = (a: Titik, b: Titik): Titik => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]
  const a = campur(p[0], p[1]), b = campur(p[1], p[2]), c = campur(p[2], p[3]), e = campur(b, c), q = campur(campur(a, b), e)
  const muara: [Titik, Titik, Titik, Titik] = [[n.x, n.y], [n.x + 140, n.y], [q[0] - (e[0] - q[0]) * 0.6, q[1] - (e[1] - q[1]) * 0.6], q]
  return { muara, d: `${pathD(muara)} C${e.join(' ')} ${c.join(' ')} ${p[3].join(' ')}` }
}

export const titikKubik =([a, b, c, d]: [Titik, Titik, Titik, Titik], t: number): Titik => {
  const u = 1 - t
  const f = (i: 0 | 1) => u * u * u * a[i] + 3 * u * u * t * b[i] + 3 * u * t * t * c[i] + t * t * t * d[i]
  return [f(0), f(1)]
}

// Kotak isi (untuk "Lihat semua"), mencakup label di bawah simpul dan kolom slot.
export const ISI = { x: GESER[0] + 100, y: GESER[1] + 40, w: KANAN.x + SLOT.w / 2 + 64 - 100, h: 660 }

const SISI_RENCANA = new Set(['Dalang', 'Riset', 'Perencana', 'Kreatif', 'Admin'])
export interface Kejadian { ts: string; dari: string; ke: string; aksi: string; id_tugas?: string; minggu?: string; gambar?: boolean }

/** Kunci log (dari, ke) → id simpul. "Admin" dipilah menurut lawan bicaranya. */
export function simpulKejadian(e: Pick<Kejadian, 'dari' | 'ke'>): [string, string] {
  const pilah = (kunci: string, lawan: string) => (kunci !== 'Admin' ? kunci : SISI_RENCANA.has(lawan) ? 'SetujuRencana' : 'SetujuTayang')
  return [pilah(e.dari, e.ke), pilah(e.ke, e.dari)]
}
export function revisiKejadian(e: Pick<Kejadian, 'dari' | 'ke'>): Garis | null {
  const [a, b] = simpulKejadian(e)
  return EDGES.find((x) => x.jenis === 'revisi' && x.dari === a && x.ke === b) ?? null
}
/** Garis alur yang dilewati barang, atau null. Perintah Dalang tidak punya garis (kecuali Dalang → Anoman). */
export function alurKejadian(e: Pick<Kejadian, 'dari' | 'ke'>): Garis | null {
  if (e.dari === 'Dalang' && e.ke !== 'Riset') return null
  const [a, b] = simpulKejadian(e)
  return EDGES.find((x) => x.jenis !== 'revisi' && x.dari === a && x.ke === b) ?? null
}
