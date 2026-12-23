// Resep skit-kartun: balon ucapan bergaya komik dengan ekor mengarah ke pembicara; muncul per baris dialog.
import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT_ISI, WARNA} from '../tema';
import {LEBAR_ZONA, ZONA} from './zona';

export const BalonDialog: React.FC<{
  teks: string;
  mulai: number;
  sampai: number;
  /** y piksel puncak balon */
  y?: number;
  /** ekor di kiri atau kanan bawah balon (arah pembicara) */
  ekor?: 'kiri' | 'kanan';
  warna?: string;
}> = ({teks, mulai, sampai, y = ZONA.atas + 40, ekor = 'kiri', warna = WARNA.putih}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  if (t < mulai || t > sampai) return null;
  const p = interpolate(t, [mulai, mulai + 0.25], [0, 1], {extrapolateRight: 'clamp'});
  const lenting = 1 + Math.sin(Math.min(1, p) * Math.PI) * 0.06;
  const sisi = ekor === 'kiri' ? 'left' : 'right';
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: y, transform: `scale(${p * lenting})`, transformOrigin: ekor === 'kiri' ? '20% 100%' : '80% 100%'}}>
      <div style={{background: warna, border: `7px solid ${WARNA.tinta}`, borderRadius: 40, padding: '28px 36px', fontFamily: FONT_ISI, fontWeight: 800, fontSize: 72, lineHeight: 1.15, color: WARNA.tinta, textAlign: 'center', boxShadow: `0 10px 0 ${WARNA.tinta}`}}>
        {teks}
      </div>
      <div style={{position: 'absolute', bottom: -44, [sisi]: 90, width: 0, height: 0, borderLeft: '30px solid transparent', borderRight: '30px solid transparent', borderTop: `52px solid ${WARNA.tinta}`}} />
      <div style={{position: 'absolute', bottom: -33, [sisi]: 97, width: 0, height: 0, borderLeft: '23px solid transparent', borderRight: '23px solid transparent', borderTop: `42px solid ${warna}`}} />
    </div>
  );
};
