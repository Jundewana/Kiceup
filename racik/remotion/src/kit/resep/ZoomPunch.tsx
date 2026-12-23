// Resep meme-cepat: dorongan zoom singkat (punch-in) pada detik-detik penting, lalu kembali pelan. Membungkus klip.
import React from 'react';
import {useCurrentFrame, useVideoConfig} from 'remotion';

export const ZoomPunch: React.FC<{
  /** detik absolut tiap hentakan (kata kunci, punchline, beat) */
  titik: number[];
  kuat?: number;
  /** lama naik dan kembali (detik) */
  durasi?: number;
  children: React.ReactNode;
}> = ({titik, kuat = 1.14, durasi = 0.22, children}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  let s = 1;
  for (const x of titik) {
    const d = t - x;
    if (d < 0 || d > durasi * 3) continue;
    const naik = Math.min(1, d / (durasi * 0.35));              // naik cepat
    const turun = d <= durasi * 0.35 ? 0 : Math.min(1, (d - durasi * 0.35) / (durasi * 2.65)); // kembali pelan
    s = Math.max(s, 1 + (kuat - 1) * (naik * (1 - turun)));
  }
  return <div style={{position: 'absolute', inset: 0, transform: `scale(${s})`, transformOrigin: '50% 45%'}}>{children}</div>;
};
