// Resep kinetik-tebal: tiap frasa narasi menghentak masuk memenuhi zona aman, latar berganti warna per frasa (potong tegas).
// Satu frasa satu layar; kata sorot membesar dan berwarna aksen. Benda (piktogram kit) ditaruh Nakula di bawah frasa.
import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT_JUDUL, WARNA, warna} from '../tema';
import {LEBAR_ZONA, ZONA} from './zona';

export type Frasa = {
  teks: string;
  /** detik mulai (dari waktu kata narasi) */
  mulai: number;
  /** kata yang dibesarkan dan diberi aksen */
  sorot?: string[];
  /** nama warna tema untuk latar frasa ini; bawaan bergilir */
  latar?: string;
};

const GILIR = ['ungu', 'hijau', 'tinta', 'merah'];

export const KataHentak: React.FC<{
  frasa: Frasa[];
  /** detik frasa terakhir selesai */
  sampai: number;
  /** y piksel tengah blok teks; bawaan sepertiga atas zona aman */
  tengah?: number;
  ukuran?: number;
}> = ({frasa, sampai, tengah = ZONA.atas + 300, ukuran = 150}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const i = frasa.findIndex((f, k) => t >= f.mulai && (k === frasa.length - 1 || t < frasa[k + 1].mulai));
  if (i < 0 || t > sampai) return null;
  const f = frasa[i];
  const d = t - f.mulai;
  const s = interpolate(d, [0, 0.09, 0.2], [1.35, 0.94, 1], {extrapolateRight: 'clamp'});
  const latar = warna(f.latar ?? GILIR[i % GILIR.length]);
  const teksWarna = latar === WARNA.putih || latar === WARNA.kuning ? WARNA.tinta : WARNA.putih;
  const sorot = new Set((f.sorot ?? []).map((x) => x.toLowerCase()));
  return (
    <>
      <div style={{position: 'absolute', inset: 0, background: latar}} />
      <div style={{
        position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: tengah, transform: `translateY(-50%) scale(${s})`,
        transformOrigin: '50% 50%', fontFamily: FONT_JUDUL, fontSize: ukuran, lineHeight: 0.98, color: teksWarna,
        textTransform: 'uppercase', textAlign: 'left', overflowWrap: 'break-word',
      }}>
        {f.teks.split(/\s+/).map((k, j) => {
          const aksen = sorot.has(k.toLowerCase().replace(/[^\p{L}\p{N}]/gu, ''));
          return (
            <span key={j} style={{color: aksen ? WARNA.kuning : teksWarna, fontSize: aksen ? ukuran * 1.25 : ukuran}}>
              {k}{' '}
            </span>
          );
        })}
      </div>
    </>
  );
};
