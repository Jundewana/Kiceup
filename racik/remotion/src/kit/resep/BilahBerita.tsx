// Resep berita-lokal: bilah judul berita di bagian bawah zona aman + label "LIPUTAN" dan teks berjalan dari naskah.
import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT_ISI, FONT_JUDUL, WARNA} from '../tema';
import {LEBAR_ZONA, ZONA} from './zona';

export const BilahBerita: React.FC<{
  judul: string;
  /** teks berjalan di bilah bawah; hanya dari naskah/brand */
  berjalan?: string;
  label?: string;
  mulai: number;
  sampai: number;
}> = ({judul, berjalan = '', label = 'LIPUTAN', mulai, sampai}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  if (t < mulai || t > sampai) return null;
  const masuk = interpolate(t, [mulai, mulai + 0.4], [0, 1], {extrapolateRight: 'clamp'});
  const keluar = interpolate(t, [sampai - 0.3, sampai], [1, 0], {extrapolateLeft: 'clamp'});
  const geser = -((t - mulai) * 140) % (berjalan.length * 34 + 400);
  const y = ZONA.bawah - 230;
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: y, opacity: Math.min(masuk, keluar), transform: `translateY(${(1 - masuk) * 60}px)`}}>
      <div style={{display: 'inline-block', background: WARNA.merah, color: WARNA.putih, fontFamily: FONT_JUDUL, fontSize: 48, padding: '6px 22px 2px', letterSpacing: 2}}>{label}</div>
      <div style={{background: WARNA.putih, color: WARNA.tinta, fontFamily: FONT_JUDUL, fontSize: 76, lineHeight: 1.05, padding: '16px 24px 8px', textTransform: 'uppercase', borderLeft: `14px solid ${WARNA.merah}`}}>{judul}</div>
      {berjalan ? (
        <div style={{background: WARNA.tinta, overflow: 'hidden', whiteSpace: 'nowrap', height: 64}}>
          <div style={{fontFamily: FONT_ISI, fontWeight: 700, fontSize: 48, lineHeight: '64px', color: WARNA.putih, transform: `translateX(${geser}px)`, display: 'inline-block'}}>
            {`${berjalan}      ${berjalan}      ${berjalan}`}
          </div>
        </div>
      ) : null}
    </div>
  );
};
