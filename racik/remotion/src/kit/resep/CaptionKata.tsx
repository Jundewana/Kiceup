// Resep pop-podcast: caption kata demi kata, tiap kelompok ≤ N kata, kata yang sedang diucapkan berwarna sorot.
// Waktu kata dari data.kata (detik absolut). Tampil di posisi y tetap (bisa berubah per detik lewat `posisi`).
import React from 'react';
import {useCurrentFrame, useVideoConfig, interpolate} from 'remotion';
import {FONT_JUDUL, WARNA} from '../tema';
import type {Kata} from '../data';
import {LEBAR_ZONA, ZONA} from './zona';

export const kelompokKata = (kata: Kata[], maks = 3, maksHuruf = 17): Kata[][] => {
  const grup: Kata[][] = [];
  let cur: Kata[] = [];
  for (const k of kata) {
    const t = k.text.trim();
    if (!t) continue;
    const huruf = cur.reduce((a, c) => a + c.text.trim().length, 0) + t.length;
    if (cur.length && (k.start - cur[cur.length - 1].end > 0.35 || cur.length >= maks || huruf > maksHuruf || /[.?!,]$/.test(cur[cur.length - 1].text.trim()))) {
      grup.push(cur);
      cur = [];
    }
    cur.push(k);
  }
  if (cur.length) grup.push(cur);
  return grup;
};

export const CaptionKata: React.FC<{
  kata: Kata[];
  /** y piksel pusat caption; fungsi (detik) → y untuk berpindah menurut bidikan */
  posisi?: number | ((t: number) => number);
  maksKata?: number;
  ukuran?: number;
  warnaSorot?: string;
}> = ({kata, posisi = 1150, maksKata = 3, ukuran = 88, warnaSorot = '#FFD23F'}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const grup = React.useMemo(() => kelompokKata(kata, maksKata), [kata, maksKata]);
  const g = grup.find((x) => t >= x[0].start - 0.02 && t <= x[x.length - 1].end + 0.08);
  if (!g) return null;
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
        <span key={i} style={{display: 'inline-block', color: t >= k.start && t < k.end ? warnaSorot : WARNA.putih}}>
          {k.text.trim()}{' '}
        </span>
      ))}
    </div>
  );
};
