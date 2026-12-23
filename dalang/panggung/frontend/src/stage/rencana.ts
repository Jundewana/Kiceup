// Gerbang rencana per konten. Murni (tanpa DOM): apa yang akan dikirim, label tombol, dan pengingat revisi.
export type Putusan = 'setuju' | 'revisi' | 'batal'
export interface Keputusan { id: string; putusan: Putusan; catatan: string }

/** Konten yang tidak disentuh dianggap setuju. Revisi tanpa catatan menahan pengiriman. */
export function ringkasKeputusan(daftar: { id: string }[], pilihan: Record<string, Putusan>, catatan: Record<string, string>) {
  const keputusan: Keputusan[] = daftar.map(({ id }) => {
    const putusan = pilihan[id] || 'setuju'
    return { id, putusan, catatan: putusan === 'revisi' ? (catatan[id] || '').trim() : '' }
  })
  const n = (p: Putusan) => keputusan.filter((k) => k.putusan === p).length
  const rinci = (['setuju', 'revisi', 'batal'] as const).filter((p) => n(p)).map((p) => `${n(p)} ${p}`)
  return {
    keputusan,
    label: n('setuju') === keputusan.length ? `Setujui ${keputusan.length} konten` : `Kirim: ${rinci.join(', ')}`,
    siap: keputusan.length > 0 && keputusan.every((k) => k.putusan !== 'revisi' || k.catatan !== ''),
  }
}
