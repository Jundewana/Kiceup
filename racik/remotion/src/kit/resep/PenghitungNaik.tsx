// Angka yang terus naik di satu tempat sepanjang cerita, mis. uang kos yang bertambah tiap kali kata terlarang diucapkan.
import React from 'react';
import {interpolate} from 'remotion';
import {useDetik} from '../data';
import {getar, pop} from '../gerak';
import {FONT_JUDUL, WARNA} from '../tema';
import {ZONA} from './zona';

const rupa = (n: number) => Math.round(n).toLocaleString('id-ID');

/** `kunci` = [[detik, nilai], …] urut waktu; angkanya berputar 0,45 detik di tiap kunci dan selisihnya melompat ("+1.000"). */
export const PenghitungNaik: React.FC<{label: string; kunci: [number, number][]; awalan?: string; warna?: string; /** y piksel tepi atas. */ y?: number}> = ({label, kunci, awalan = 'Rp', warna = '#FF4530', y = ZONA.atas}) => {
  const t = useDetik();
  let i = 0;
  while (i < kunci.length - 1 && t >= kunci[i + 1][0]) i++;
  const [mulai, nilai] = kunci[i], lama = i ? kunci[i - 1][1] : nilai, naik = i > 0 && t - mulai < 1.1;
  const angka = interpolate(t, [mulai, mulai + 0.45], [lama, nilai], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const besar = i ? 1 + 0.14 * interpolate(t, [mulai, mulai + 0.1, mulai + 0.5], [0, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}) : 1;
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, top: y, transformOrigin: 'left top', transform: `translateX(${i ? getar(t, mulai, 10, 0.3) : 0}px) rotate(-2deg) scale(${besar})`, fontFamily: FONT_JUDUL, color: WARNA.tinta}}>
      <div style={{background: '#ffffff', border: `7px solid ${WARNA.tinta}`, borderRadius: 20, padding: '10px 26px 12px', boxShadow: `0 9px 0 ${WARNA.tinta}`}}>
        <div style={{fontSize: 34, lineHeight: 1.15}}>{label}</div>
        <div style={{fontSize: 68, lineHeight: 1.05, whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums', color: naik ? warna : WARNA.tinta}}>{awalan} {rupa(angka)}</div>
      </div>
      {naik && nilai !== lama ? <div style={{position: 'absolute', left: '100%', top: 18, marginLeft: 18, fontSize: 60, whiteSpace: 'nowrap', color: warna, WebkitTextStroke: `9px #ffffff`, paintOrder: 'stroke fill', transform: `scale(${pop(t, mulai)}) translateY(${-(t - mulai) * 26}px)`}}>+{rupa(nilai - lama)}</div> : null}
    </div>
  );
};
