// Caption per kelompok ≤ N kata. Dengan `ucapan`, warnanya menandai siapa yang bicara; tanpa itu, kata yang sedang diucapkan disorot.
// Waktu kata dari data.kata (detik absolut). Tampil di posisi y tetap (bisa berubah per detik lewat `posisi`).
import React from 'react';
import {useCurrentFrame, useVideoConfig, interpolate} from 'remotion';
import {FONT_JUDUL, WARNA} from '../tema';
import type {Kata, Ucapan} from '../data';
import {LEBAR_ZONA, ZONA} from './zona';

/** Warna caption tiap pembicara; narator putih. */
export const WARNA_BICARA: Record<string, string> = {ujang: '#FFD23F', euis: '#FF9CC0', galon: '#6FD3FF', dudung: '#C3A6FF'};

const pembicara = (k: Kata, ucapan: Ucapan[]) => ucapan.findIndex((u) => (k.start + k.end) / 2 < u.end + 0.05);

/**
 * Kelompok caption. Dipotong di tanda baca, jeda, dan pergantian pembicara (`ucapan`), lalu dibagi rata, jadi tidak ada satu kata
 * yang tertinggal sendirian ("Pemilik kosnya / Pak Dudung.", bukan "Pemilik kosnya Pak / Dudung.").
 */
export const kelompokKata = (kata: Kata[], maks = 3, maksHuruf = 17, ucapan: Ucapan[] = []): Kata[][] => {
  const frasa: Kata[][] = [];
  let lalu: Kata | null = null;
  for (const k of kata) {
    if (!k.text.trim()) continue;
    if (!lalu || k.start - lalu.end > 0.35 || /[.?!,]$/.test(lalu.text.trim()) || pembicara(k, ucapan) !== pembicara(lalu, ucapan)) frasa.push([]);
    frasa[frasa.length - 1].push(k);
    lalu = k;
  }
  const panjang = (g: Kata[]) => g.map((k) => k.text.trim()).join(' ').length;
  return frasa.flatMap((f) => {
    for (let n = Math.ceil(f.length / maks); ; n++) {
      const bagi = Array.from({length: n}, (_, i) => f.slice(Math.ceil((i * f.length) / n), Math.ceil(((i + 1) * f.length) / n)));
      if (n >= f.length || bagi.every((g) => panjang(g) <= maksHuruf)) return bagi;
    }
  });
};

export const CaptionKata: React.FC<{
  kata: Kata[];
  /** y piksel pusat caption; fungsi (detik) → y untuk berpindah menurut bidikan */
  posisi?: number | ((t: number) => number);
  maksKata?: number;
  ukuran?: number;
  warnaSorot?: string;
  /** `data.ucapan`: satu warna per pembicara, tanpa sorot per kata. Pakai untuk dialog. */
  ucapan?: Ucapan[];
}> = ({kata, posisi = 1150, maksKata = 3, ukuran = 88, warnaSorot = '#FFD23F', ucapan}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const grup = React.useMemo(() => kelompokKata(kata, maksKata, 17, ucapan), [kata, maksKata, ucapan]);
  // tampil sampai kelompok berikutnya mulai (paling lama 0,35 dtk; 0,1 bila pembicaranya berganti), jadi tidak ada kedip di antara kata
  const sisa = (i: number) => (grup[i + 1] && pembicara(grup[i + 1][0], ucapan ?? []) === pembicara(grup[i][0], ucapan ?? []) ? 0.35 : 0.1);
  const n = grup.findIndex((x, i) => t >= x[0].start - 0.02 && t < Math.min(x[x.length - 1].end + sisa(i), (grup[i + 1]?.[0].start ?? Infinity) - 0.02));
  if (n < 0) return null;
  const g = grup[n], aktif = g.reduce((a, k, i) => (t >= k.start ? i : a), 0);
  const siapa = ucapan?.length ? WARNA_BICARA[ucapan[pembicara(g[0], ucapan)]?.tokoh ?? ''] ?? WARNA.putih : null;
  const y = typeof posisi === 'function' ? posisi(t) : posisi;
  const p = interpolate(t, [g[0].start, g[0].start + 0.1], [0.82, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <div
      style={{
        position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: Math.min(Math.max(y, ZONA.atas), ZONA.bawah) - ukuran * 0.6,
        textAlign: 'center', fontFamily: FONT_JUDUL, fontSize: ukuran, lineHeight: 1.05, textTransform: 'uppercase', color: WARNA.putih,
        WebkitTextStroke: `${Math.round(ukuran / 9)}px ${WARNA.tinta}`, paintOrder: 'stroke fill', wordSpacing: ukuran * 0.3,
        textShadow: `0 7px 0 rgba(0,0,0,.55)`, transform: `scale(${p})`,
      }}
    >
      {g.map((k, i) => (
        <React.Fragment key={i}>{i ? ' ' : ''}<span style={{display: 'inline-block', color: siapa ?? (i === aktif ? warnaSorot : WARNA.putih)}}>
          {k.text.trim()}
        </span></React.Fragment>
      ))}
    </div>
  );
};
