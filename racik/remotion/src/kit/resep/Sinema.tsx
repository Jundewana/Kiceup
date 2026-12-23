// Resep sinematik-tenang: pita sinema (letterbox) + gerak kamera sangat pelan (dorong atau geser) di atas klip.
import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';

export const Sinema: React.FC<{
  /** rasio layar sinema; pita atas dan bawah setinggi sisa dari 1080×1920 */
  rasio?: number;  // lebar:tinggi jendela, mis. 1.35 (lega) sampai 1.85
  gerak?: 'dorong' | 'geser' | 'diam';
  /** durasi gerak (detik) */
  durasi: number;
  /** pita menutup mulai detik ini (efek tirai pembuka) */
  bukaDari?: number;
  children: React.ReactNode;
}> = ({rasio = 1.35, gerak = 'dorong', durasi, bukaDari = 0, children}) => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const t = frame / fps;
  const p = interpolate(t, [0, durasi], [0, 1], {extrapolateRight: 'clamp'});
  const tinggiLayar = width / rasio;                                     // jendela sinema di tengah kanvas vertikal
  const pita = Math.max(0, (height - tinggiLayar) / 2);
  const buka = interpolate(t, [bukaDari, bukaDari + 1.2], [pita + 160, pita], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const skala = gerak === 'dorong' ? 1 + 0.06 * p : 1.04;
  const geser = gerak === 'geser' ? (p - 0.5) * 36 : 0;
  return (
    <div style={{position: 'absolute', inset: 0, overflow: 'hidden', background: '#000'}}>
      <div style={{position: 'absolute', inset: 0, transform: `translateX(${geser}px) scale(${skala})`}}>{children}</div>
      <div style={{position: 'absolute', left: 0, right: 0, top: 0, height: buka, background: '#000'}} />
      <div style={{position: 'absolute', left: 0, right: 0, bottom: 0, height: buka, background: '#000'}} />
    </div>
  );
};
