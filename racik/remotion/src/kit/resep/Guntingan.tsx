// Resep kolase-kertas: membungkus benda atau tokoh menjadi guntingan kertas yang bergerak patah-patah (stop-motion 8 fps),
// sedikit miring, bertepi putih, dan berbayang seperti ditempel di atas kertas. Masuk dengan "ditaruh tangan" (jatuh + miring).
import React from 'react';
import {useCurrentFrame, useVideoConfig} from 'remotion';

/** Angka semu-acak yang stabil per langkah (tanpa Math.random: render harus sama tiap kali). */
const goyang = (n: number, benih: number) => Math.sin(n * 12.9898 + benih * 78.233) * 0.5;

export const Guntingan: React.FC<{
  /** detik guntingan ditaruh */
  mulai: number;
  /** detik guntingan diangkat (opsional) */
  sampai?: number;
  x: number;
  y: number;
  /** kemiringan dasar (derajat) */
  miring?: number;
  benih?: number;
  /** langkah stop-motion per detik */
  langkah?: number;
  children: React.ReactNode;
}> = ({mulai, sampai, x, y, miring = -3, benih = 1, langkah = 8, children}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  if (t < mulai || (sampai !== undefined && t > sampai)) return null;
  const n = Math.floor(t * langkah);                     // waktu dipatah-patah: rasa stop-motion
  const d = n / langkah - mulai;
  const jatuh = d < 0.25 ? (1 - d / 0.25) * -90 : 0;      // ditaruh dari atas dalam 2 langkah
  const sudut = miring + goyang(n, benih) * 2.2 + (d < 0.25 ? 8 : 0);
  const geser = goyang(n + 7, benih) * 5;
  return (
    <div style={{
      position: 'absolute', left: x, top: y, transform: `translate(${geser}px, ${jatuh}px) rotate(${sudut}deg)`,
      filter: 'drop-shadow(10px 14px 0 rgba(0,0,0,.28)) drop-shadow(0 0 0 #fff)',
    }}>
      <div style={{padding: 14, background: '#fff', borderRadius: 6}}>{children}</div>
    </div>
  );
};
