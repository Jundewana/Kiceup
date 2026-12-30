// Balon dialog T53-08: guntingan kertas tanpa garis tepi, satu balon per kalimat, ekornya menunjuk pembicara.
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

/** Cap stempel yang jatuh menghantam gambar tepat di detik `kena`; getaran kamera di detik yang sama berasal darinya. */
export const Cap: React.FC<{teks: string; kena: number; atas: number}> = ({teks, kena, atas}) => {
  const d = useDetik() - (kena - 0.14);
  if (d < 0) return null;
  const p = Math.min(1, d / 0.14) ** 2;
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: atas, display: 'flex', justifyContent: 'center', opacity: Math.min(1, d / 0.06), transform: `scale(${2.6 - 1.6 * p}) rotate(-6deg)`}}>
      <div style={{background: WARNA.putih, border: `12px solid ${WARNA.merah}`, outline: `6px solid ${WARNA.putih}`, padding: '10px 34px 14px', fontFamily: FONT_JUDUL, fontSize: 118, lineHeight: 1.1, color: WARNA.merah, whiteSpace: 'nowrap', boxShadow: p < 1 ? 'none' : bayang(16)}}>{teks}</div>
    </div>
  );
};
