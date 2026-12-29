// Mang Galon: galon hidup berkumis. Tidak punya tangan dan kaki; ia melompat, miring, dan airnya mengikuti emosi.
import React, {useId} from 'react';
import {useDetik} from '../data';
import {goyang, lerp} from '../gerak';
import {EkspresiSakedap, K, Letak, Mulut, Muka, PropsTokoh, Urut, Wadah, Wajah, campurWajah, diUrut, garis, lentur, useMulut} from './rangka';

export type AksiGalon = 'diam' | 'lompat' | 'condong' | 'geleng';
const BADAN = 'M425 190 H655 V232 C800 250 948 300 952 440 L952 590 Q918 625 952 660 L952 900 Q918 935 952 970 L952 1210 Q952 1290 870 1290 H210 Q128 1290 128 1210 L128 970 Q162 935 128 900 L128 660 Q162 625 128 590 L128 440 C132 300 280 250 425 232 Z';
const KUMIS = 'M540 700 C500 640 400 640 350 700 C325 730 285 735 262 712 C262 790 330 832 410 822 C470 815 515 790 540 760 C565 790 610 815 670 822 C750 832 818 790 818 712 C795 735 755 730 730 700 C680 640 580 640 540 700 Z';
const LETAK: Letak = {
  mataL: [408, 560], mataR: [672, 560], rx: 98, ry: 88, kelopak: '#5CC3F2',
  alisL: [400, 418], alisR: [680, 396], panjangAlis: 182, tebalAlis: 40, mulut: [552, 868],
};
export const WAJAH_GALON: Record<EkspresiSakedap, Wajah> = {
  biasa: {kelopakL: [0.5, 0.5], kelopakR: [0.5, 0.5], bawah: 0, mata: 1, pupil: 1.08, alisL: [0, 2], alisR: [0, -2], lebar: 74, lengkung: 28, buka: 0, bulat: 0, gigi: 0},
  senang: {kelopakL: [0.16, 0.12], kelopakR: [0.12, 0.16], bawah: 0.2, mata: 1, pupil: 1.12, alisL: [-14, -5], alisR: [-4, 5], lebar: 92, lengkung: 34, buka: 40, bulat: 0, gigi: 0.3},
  kaget: {kelopakL: [0, 0], kelopakR: [0, 0], bawah: 0, mata: 1.2, pupil: 0.6, alisL: [-28, -6], alisR: [-10, 6], lebar: 62, lengkung: 0, buka: 58, bulat: 0.6, gigi: 0},
  marah: {kelopakL: [0.15, 0.46], kelopakR: [0.46, 0.15], bawah: 0.1, mata: 1, pupil: 0.9, alisL: [32, 18], alisR: [50, -18], lebar: 82, lengkung: -26, buka: 24, bulat: 0.4, gigi: 1},
  capek: {kelopakL: [0.72, 0.64], kelopakR: [0.64, 0.72], bawah: 0.08, mata: 1, pupil: 1, alisL: [14, -12], alisR: [30, 12], lebar: 58, lengkung: -20, buka: 0, bulat: 0, gigi: 0},
};
/** Tinggi air bawaan (0 = kosong, 1 = penuh). */
export const AIR_GALON: Record<EkspresiSakedap, number> = {biasa: 0.6, senang: 0.72, kaget: 0.88, marah: 0.8, capek: 0.2};

export const MangGalon: React.FC<PropsTokoh & {aksi?: Urut<AksiGalon>; /** Paksa tinggi air 0..1 (bawaan ikut ekspresi). */ air?: number}> = ({x, y, ukuran = 620, ekspresi = 'biasa', aksi = 'diam', bicara, arah = 1, lirik = [0.12, 0.15], fase = 0.2, air}) => {
  const id = `g${useId().replace(/[^a-zA-Z0-9]/g, '')}`;
  const t = useDetik();
  const suara = useMulut(t, 'galon', bicara);
  const e = diUrut(ekspresi, t), a = diUrut(aksi, t, 0.2);
  const pelan = diUrut(ekspresi, t, 0.7); // air menyusul wajah
  const w = campurWajah(WAJAH_GALON[e.dari], WAJAH_GALON[e.ke], e.p);
  const isi = air ?? lerp(AIR_GALON[pelan.dari], AIR_GALON[pelan.ke], pelan.p);
  const ada = (k: AksiGalon) => lerp(a.dari === k ? 1 : 0, a.ke === k ? 1 : 0, a.p);
  const marah = lerp(e.dari === 'marah' ? 1 : 0, e.ke === 'marah' ? 1 : 0, e.p);
  const kaget = lerp(e.dari === 'kaget' ? 1 : 0, e.ke === 'kaget' ? 1 : 0, e.p);
  const loncat = Math.abs(goyang(t, 1, 0.9, fase)) * ada('lompat');
  const miring = goyang(t, 1.2 + suara * 2, 0.5, fase) + ada('condong') * 9 + ada('geleng') * goyang(t, 8, 1.5, fase) + marah * goyang(t, 1.2, 9);
  const tegak = lentur(t, e.sejak) * (1 + (loncat - 0.35) * 0.08 * ada('lompat')) * (1 + goyang(t, 0.008, 0.4, fase));
  const riak = 14 + kaget * 26 + marah * 12 + suara * 10 + ada('lompat') * 20;
  const permukaan = lerp(1270, 300, isi);
  const f = t * 1.1 + fase;
  const titik = Array.from({length: 19}, (_, i) => `${90 + i * 50} ${permukaan - miring * (i - 9) * 1.4 + Math.sin((i / 6 + f) * Math.PI * 2 * 0.8) * riak}`);
  const garisAir = `M${titik.join(' L')}`;
  const lepas = kaget * 74 + marah * Math.abs(goyang(t, 16, 5));
  return (
    <Wadah x={x} y={y} ukuran={ukuran} tinggi={1310} arah={arah} bayangan={430} tegak={tegak} miring={miring} naik={loncat * 110}>
      <clipPath id={id}><path d={BADAN} /></clipPath>
      <path d={BADAN} fill="#BDEBFF" />
      <g clipPath={`url(#${id})`}>
        <path d={`${garisAir} V1330 H90 Z`} fill="#36AEEB" />
        <path d={garisAir} fill="none" stroke="#fff" strokeWidth={16} strokeLinejoin="round" />
        {[210, 330, 560, 760, 880].map((bx, i) => {
          const n = (t * (0.25 + marah * 1.3) + i * 0.23) % 1;
          return <circle key={bx} cx={bx + goyang(t, 12, 0.6, i * 0.3)} cy={lerp(1260, permukaan + 30, n)} r={10 + (i % 3) * 5 + marah * 8} fill="none" stroke="#fff" strokeWidth={7} opacity={0.65 * Math.sin(n * Math.PI)} />;
        })}
        <path d="M880 250 H980 V1300 H880 Z" fill={K} opacity={0.1} />
      </g>
      <path d="M184 540 V450 Q190 370 280 330" fill="none" stroke="#fff" strokeWidth={26} strokeLinecap="round" />
      <path d={BADAN} fill="none" {...garis()} />
      <g transform={`translate(${kaget * 14} ${-lepas}) rotate(${kaget * 10 + marah * goyang(t, 3, 5)} 540 140)`}>
        <rect x={392} y={78} width={296} height={122} rx={28} fill="#5B2EFF" {...garis()} />
        <path d="M466 112 V166 M540 112 V166 M614 112 V166" {...garis(16)} opacity={0.55} />
      </g>
      {kaget > 0.05 ? [[300, 170, -30], [790, 175, 35], [190, 262, -45]].map(([tx, ty, r], i) => (
        <path key={tx} transform={`translate(${tx} ${ty - 30 * kaget - goyang(t, 8, 1.3, i * 0.3)}) rotate(${r}) scale(${kaget * (i === 2 ? 0.5 : 0.8)})`} d="M0 -60 C30 -15 42 5 42 28 A42 42 0 0 1 -42 28 C-42 5 -30 -15 0 -60Z" fill="#36AEEB" {...garis(24)} />
      )) : null}
      <g transform="translate(540 640) scale(1.1) translate(-540 -662)">
        <Muka l={LETAK} w={w} t={t} fase={fase} suara={suara} lirik={lirik} tanpaMulut />
        <Mulut c={[LETAK.mulut[0], LETAK.mulut[1] + kaget * 22]} w={w} suara={suara} />
        <g transform={`translate(0 ${kaget * 26 - suara * 14}) rotate(${goyang(t, 1.5 + suara * 3, 1.1, fase)} 540 740)`}>
          <path d={KUMIS} fill={K} />
          <path d="M345 745 Q400 700 470 722 M735 745 Q680 700 610 722" fill="none" stroke="#fff" strokeWidth={12} strokeLinecap="round" opacity={0.35} />
        </g>
      </g>
    </Wadah>
  );
};
