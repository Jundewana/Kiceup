// Teks 2D khusus T53-01: frasa yang menghentak di atas kanvas 3D.
import React from 'react';
import {Easing, interpolate} from 'remotion';
import {LEBAR_ZONA, ZONA, gayaHuruf, useDetik, warna} from '../../kit';

/** Ukuran huruf Anton terbesar yang masih muat selebar zona aman (lebar huruf kapital ±0,49 em termasuk garis tinta). */
const muat = (teks: string, maks: number, lebar = LEBAR_ZONA): number => Math.min(maks, lebar / (teks.length * 0.49));

/** Hentakan resep: 1,35 → 0,94 → 1. */
const hentak = (d: number): number =>
  interpolate(d, [0, 0.09, 0.2], [1.35, 0.94, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.quad)});

/** Paling banyak dua baris, rata tengah selebar zona aman dan membesar dari tengah; tiap baris menghentak di detiknya. `sorot` = nomor baris yang 1,25× dan berwarna. */
export const Frasa: React.FC<{baris: string[]; mulai: number[]; sorot?: number; warnaSorot?: string; warnaDasar?: string; atas?: number; maks?: number}> = ({
  baris, mulai, sorot = -1, warnaSorot = 'kuning', warnaDasar = 'putih', atas = ZONA.atas + 16, maks = 150,
}) => {
  const t = useDetik();
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: atas, textAlign: 'center'}}>
      {baris.map((b, i) => (
        <div
          key={i}
          style={{
            ...gayaHuruf(muat(b, i === sorot ? maks * 1.25 : maks), warna(i === sorot ? warnaSorot : warnaDasar)),
            whiteSpace: 'nowrap',
            marginTop: i ? 14 : 0,
            transformOrigin: 'center',
            transform: `scale(${hentak(t - mulai[i])})`,
            opacity: t >= mulai[i] ? 1 : 0,
          }}
        >
          {b}
        </div>
      ))}
    </div>
  );
};
