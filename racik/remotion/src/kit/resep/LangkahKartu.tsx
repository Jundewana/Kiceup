// Resep tutorial-bersih: kartu langkah bernomor yang masuk satu per satu (urutan memang berurutan: boleh bernomor).
import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT_ISI, FONT_JUDUL, WARNA} from '../tema';
import {LEBAR_ZONA, ZONA} from './zona';

export type Langkah = {teks: string; mulai: number};

export const LangkahKartu: React.FC<{
  langkah: Langkah[];
  /** y piksel kartu pertama; tiap kartu setinggi `tinggi` + jarak */
  atas?: number;
  tinggi?: number;
  sampai: number;
}> = ({langkah, atas = ZONA.atas + 40, tinggi = 230, sampai}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  return (
    <>
      {langkah.map((l, i) => {
        const masuk = interpolate(t, [l.mulai, l.mulai + 0.35], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
        const keluar = interpolate(t, [sampai - 0.25, sampai], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
        const aktif = t >= l.mulai && (i === langkah.length - 1 || t < langkah[i + 1].mulai);
        if (t < l.mulai) return null;
        return (
          <div key={i} style={{
            position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: atas + i * (tinggi + 24), height: tinggi, display: 'flex', alignItems: 'center', gap: 28,
            padding: '0 32px', boxSizing: 'border-box', borderRadius: 28, background: aktif ? WARNA.putih : 'rgba(255,255,255,.72)', border: `6px solid ${WARNA.tinta}`,
            boxShadow: `0 10px 0 ${WARNA.tinta}`, opacity: masuk * keluar, transform: `translateX(${(1 - masuk) * -120}px)`,
          }}>
            <div style={{flex: '0 0 104px', height: 104, borderRadius: 52, background: aktif ? WARNA.hijau : WARNA.abu, color: WARNA.putih, fontFamily: FONT_JUDUL, fontSize: 64, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
              {i + 1}
            </div>
            <div style={{fontFamily: FONT_ISI, fontWeight: 800, fontSize: 72, lineHeight: 1.1, color: WARNA.tinta}}>{l.teks}</div>
          </div>
        );
      })}
    </>
  );
};
