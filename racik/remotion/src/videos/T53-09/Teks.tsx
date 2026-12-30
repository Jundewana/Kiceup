// Balon dialog dan label T53-09: guntingan kertas tanpa garis tepi, satu balon per kalimat, ekornya menunjuk pembicara.
import React from 'react';
import {FONT_ISI, FONT_JUDUL, LEBAR_ZONA, TINTA, WARNA, ZONA, bayang, goyang, pop, sudut, useDetik} from '../../kit';

export type Pembicara = 'ujang' | 'euis' | 'galon';

export const Balon: React.FC<{
  teks: string;
  siapa: Pembicara;
  mulai: number;
  sampai: number;
  /** Letak ekor, 0 = tepi kiri zona teks, 1 = tepi kanan; null = tanpa ekor (pembicaranya di luar bingkai). */
  ekor?: number | null;
  /** y piksel tepi atas. */
  atas?: number;
}> = ({teks, siapa, mulai, sampai, ekor = 0.5, atas = ZONA.atas + 16}) => {
  const t = useDetik();
  if (t < mulai || t >= sampai) return null;
  // balon pertama sudah terbaca di frame 0
  const p = mulai <= 0 ? 1 : 0.55 + 0.45 * pop(t, mulai - 0.04, 260, 10);
  const kertas = {ujang: WARNA.putih, euis: WARNA.kuning, galon: WARNA.langit}[siapa];
  const miring = (siapa === 'euis' ? 1.1 : -1.1) + goyang(t, 0.35, 0.5);
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: atas, display: 'flex', justifyContent: 'center', transform: `scale(${p}) rotate(${miring}deg)`, transformOrigin: 'center'}}>
      <div style={{position: 'relative', maxWidth: LEBAR_ZONA, boxSizing: 'border-box', background: kertas, borderRadius: sudut(60), boxShadow: bayang(16), padding: '18px 22px 24px',
        fontFamily: FONT_ISI, fontWeight: 800, fontSize: 72, lineHeight: 1.12, color: TINTA, textAlign: 'center', textWrap: 'balance'}}>
        {teks}
        {ekor === null ? null : <div style={{position: 'absolute', left: `calc(${12 + ekor * 76}% - 34px)`, bottom: -50, width: 68, height: 54, background: kertas, clipPath: `polygon(0 0, 100% 0, ${ekor * 100}% 100%)`}} />}
      </div>
    </div>
  );
};

/** Label pendek pada gambar penjelas, rata tengah. */
export const Tanda: React.FC<{teks: string; mulai: number; sampai: number; atas: number; warna?: string; tinta?: string; ukuran?: number}> = ({teks, mulai, sampai, atas, warna = WARNA.putih, tinta = TINTA, ukuran = 84}) => {
  const t = useDetik();
  if (t < mulai || t >= sampai) return null;
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: atas, display: 'flex', justifyContent: 'center', transform: `scale(${pop(t, mulai, 240, 12)})`}}>
      <div style={{background: warna, color: tinta, borderRadius: sudut(40), boxShadow: bayang(14), padding: '8px 34px 14px', fontFamily: FONT_JUDUL, fontSize: ukuran, lineHeight: 1.15, whiteSpace: 'nowrap'}}>{teks}</div>
    </div>
  );
};
