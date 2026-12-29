// Teks 2D khusus T53-06: kartu ucapan, papan nama tokoh, dan jam menunggu yang makin keterlaluan.
import React from 'react';
import {LEBAR_ZONA, TINTA, WARNA, ZONA, gayaHuruf, keluar, masuk, pelatJudul, sudut, tepi, useDetik} from '../../kit';

const polos = (kata: string) => kata.toLowerCase().replace(/[^a-z]/g, '');

/** Kartu ucapan satu kalimat. `atas` = y tepi atas; tanpa itu kartu duduk di dasar zona aman. `sorot` = kata berwarna aksen. */
export const Ucap: React.FC<{teks: string; mulai: number; sampai: number; sorot?: string; atas?: number}> = ({teks, mulai, sampai, sorot, atas}) => {
  const t = useDetik();
  if (t < mulai || t >= sampai) return null;
  const p = masuk(t, mulai, 0.3);
  const pelat = pelatJudul(false);
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, display: 'flex', justifyContent: 'center', ...(atas === undefined ? {bottom: 1920 - ZONA.bawah} : {top: atas})}}>
      <div style={{
        ...gayaHuruf(72, pelat?.fg ?? TINTA), lineHeight: 1.16, textAlign: 'center', textWrap: 'balance', boxSizing: 'border-box', maxWidth: LEBAR_ZONA,
        background: pelat?.bg ?? WARNA.putih, border: tepi(9), borderRadius: sudut(22), padding: '6px 14px 12px',
        opacity: p, transform: `translateY(${(1 - p) * 22}px)`,
      }}>
        {teks.split(' ').map((k, i) => (
          <React.Fragment key={i}>{i ? ' ' : ''}<span style={{color: sorot && polos(k) === sorot ? WARNA.merah : undefined}}>{k}</span></React.Fragment>
        ))}
      </div>
    </div>
  );
};

/** Nama tokoh, besar, di dasar zona aman. */
export const NamaTokoh: React.FC<{judul: string; label?: string; mulai: number; sampai: number}> = ({judul, label, mulai, sampai}) => {
  const t = useDetik();
  if (t < mulai || t >= sampai) return null;
  const p = masuk(t, mulai, 0.45), hilang = keluar(t, sampai - 0.18, 0.18);
  const pelat = pelatJudul(true);
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, bottom: 1920 - ZONA.bawah, display: 'flex', justifyContent: 'center', opacity: hilang}}>
      <div style={{background: pelat?.bg ?? WARNA.kuning, border: tepi(9), borderRadius: sudut(26), padding: '4px 40px 12px', textAlign: 'center', whiteSpace: 'nowrap', clipPath: `inset(0 ${(1 - p) * 100}% 0 0)`}}>
        <div style={{...gayaHuruf(116, pelat?.fg ?? TINTA), lineHeight: 1.1}}>{judul}</div>
        {label ? <div style={{...gayaHuruf(58, pelat?.fg ?? TINTA), lineHeight: 1.1}}>{label}</div> : null}
      </div>
    </div>
  );
};

export type KunciTunggu = {t: number; teks: string};

/** Jam menunggu: jarumnya berputar makin kencang, nilainya bergulir naik di tiap kunci. */
export const Hitungan: React.FC<{label: string; kunci: KunciTunggu[]; y?: number; skala?: number}> = ({label, kunci, y = ZONA.atas + 16, skala = 1}) => {
  const t = useDetik();
  if (t < kunci[0].t) return null;
  const i = kunci.filter((k) => t >= k.t).length - 1;
  const p = masuk(t, kunci[i].t, 0.5), datang = masuk(t, kunci[0].t, 0.35);
  // sudut jarum = jumlah putaran tiap kunci, jadi tidak melompat saat lajunya berganti
  const putar = kunci.slice(0, i + 1).reduce((a, k, n) => a + ((n < i ? kunci[n + 1].t : t) - k.t) * (300 + n * 240), 0);
  const huruf: React.CSSProperties = {...gayaHuruf(56, WARNA.merah), lineHeight: '74px', whiteSpace: 'nowrap'};
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, top: y, transformOrigin: 'left top', transform: `scale(${skala * (1 + 0.05 * (1 - p))})`, opacity: datang,
      display: 'flex', alignItems: 'center', gap: 18, background: WARNA.putih, border: tepi(9), borderRadius: sudut(26), padding: '8px 26px 10px 14px'}}>
      <svg width={74} height={74} viewBox="-37 -37 74 74">
        <circle r={32} fill={WARNA.krem} stroke={TINTA} strokeWidth={4} />
        {[0, 90, 180, 270].map((a) => <path key={a} d="M0 -27 V-22" stroke={TINTA} strokeWidth={4} strokeLinecap="round" transform={`rotate(${a})`} />)}
        <path d="M0 0 V-14" stroke={TINTA} strokeWidth={5} strokeLinecap="round" transform={`rotate(${putar / 12})`} />
        <path d="M0 0 V-23" stroke={WARNA.merah} strokeWidth={4} strokeLinecap="round" transform={`rotate(${putar})`} />
      </svg>
      <div style={{...gayaHuruf(48, TINTA), lineHeight: '74px', whiteSpace: 'nowrap'}}>{label}</div>
      <div style={{position: 'relative', height: 74, overflow: 'hidden'}}>
        <div style={{...huruf, transform: `translateY(${(1 - p) * 74}px)`}}>{kunci[i].teks}</div>
        {i > 0 && p < 1 ? <div style={{...huruf, position: 'absolute', left: 0, top: 0, transform: `translateY(${-p * 74}px)`}}>{kunci[i - 1].teks}</div> : null}
      </div>
    </div>
  );
};
