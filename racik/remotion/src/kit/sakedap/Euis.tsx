// Euis Cape: mata panda, cepol berantakan, mug raksasa yang tidak pernah lepas. Paling waras di gang.
import React from 'react';
import {useDetik} from '../data';
import {goyang, lerp} from '../gerak';
import {AksiSakedap, EkspresiSakedap, Kaki, Lengan, Letak, Muka, PropsTokoh, Titik, Urut, Wadah, Wajah, campurTitik, campurWajah, diUrut, garis, langkah, lentur, tangan, tekuk, useMulut} from './rangka';

const KULIT = '#FAD0AE', BAJU = '#8E6FD8', CELANA = '#4B4F78', RAMBUT = '#4A2A3A', MUG = '#FF4D3D';
const LETAK: Letak = {
  mataL: [422, 585], mataR: [658, 585], rx: 88, ry: 76, kelopak: '#E3AE94',
  alisL: [410, 488], alisR: [670, 488], panjangAlis: 142, tebalAlis: 30, mulut: [540, 775],
};
// Datar secara bawaan; senangnya pun setengah.
export const WAJAH_EUIS: Record<EkspresiSakedap, Wajah> = {
  biasa: {kelopakL: [0.52, 0.57], kelopakR: [0.57, 0.52], bawah: 0, mata: 1, pupil: 0.92, alisL: [0, 2], alisR: [0, -2], lebar: 62, lengkung: -14, buka: 0, bulat: 0, gigi: 0},
  senang: {kelopakL: [0.38, 0.36], kelopakR: [0.36, 0.38], bawah: 0.2, mata: 1, pupil: 1, alisL: [-10, -5], alisR: [-10, 5], lebar: 80, lengkung: 30, buka: 0, bulat: 0, gigi: 0},
  kaget: {kelopakL: [0.02, 0.02], kelopakR: [0.02, 0.02], bawah: 0, mata: 1.12, pupil: 0.5, alisL: [-24, -6], alisR: [-24, 6], lebar: 52, lengkung: 0, buka: 44, bulat: 0.9, gigi: 0},
  marah: {kelopakL: [0.3, 0.52], kelopakR: [0.52, 0.3], bawah: 0.12, mata: 1, pupil: 0.85, alisL: [22, 20], alisR: [22, -20], lebar: 80, lengkung: -26, buka: 28, bulat: 0.4, gigi: 1},
  capek: {kelopakL: [0.72, 0.68], kelopakR: [0.68, 0.72], bawah: 0.1, mata: 1, pupil: 0.92, alisL: [10, -12], alisR: [10, 12], lebar: 54, lengkung: -24, buka: 0, bulat: 0, gigi: 0},
};

/** Tengah mug; tangan kanan layar selalu memegangnya. */
export const mugDi = (aksi: AksiSakedap, t: number, fase: number): Titik => (aksi === 'minum' ? [545, 905] : aksi === 'angkat' ? [810, 1010 + goyang(t, 14, 3, fase)] : [640, 1185 + goyang(t, 5, 0.4, fase + 0.1)]);

export const Euis: React.FC<PropsTokoh & {aksi?: Urut<AksiSakedap>}> = ({x, y, ukuran = 860, ekspresi = 'biasa', aksi = 'diam', bicara, arah = 1, lirik = [0, 0.1], fase = 0.4}) => {
  const t = useDetik();
  const suara = useMulut(t, 'euis', bicara);
  const e = diUrut(ekspresi, t), a = diUrut(aksi, t, 0.24);
  const w = campurWajah(WAJAH_EUIS[e.dari], WAJAH_EUIS[e.ke], e.p);
  // tangan kanan sibuk dengan mug, jadi semua isyarat dikerjakan tangan kiri layar (dicerminkan)
  const kiri = (k: AksiSakedap): Titik => {
    const [l, r] = tangan(k, t, fase, suara);
    return k === 'lambai' || k === 'tunjuk' || k === 'jempol' || (k === 'diam' && suara > 0) ? [1080 - r[0], r[1]] : k === 'minum' ? [410, 960] : l;
  };
  const jalan = lerp(a.dari === 'jalan' ? 1 : 0, a.ke === 'jalan' ? 1 : 0, a.p);
  const [kl, kr] = langkah(jalan, t, fase);
  const lemas = lerp(e.dari === 'capek' ? 1 : 0, e.ke === 'capek' ? 1 : 0, e.p);
  const napas = goyang(t, 6, 0.3, fase) + lemas * 24;
  const mug = campurTitik(mugDi(a.dari, t, fase), mugDi(a.ke, t, fase), a.p);
  const miringMug = lerp(a.dari === 'minum' ? -16 : 0, a.ke === 'minum' ? -16 : 0, a.p);
  return (
    <Wadah x={x} y={y} ukuran={ukuran} tinggi={1800} arah={arah} tegak={lentur(t, e.sejak)} naik={jalan * Math.abs(goyang(t, 12, 1.6, fase))}>
      <g transform={`translate(0 ${napas})`}><path d="M235 1130 C215 800 170 270 540 262 C910 270 865 800 845 1130 Q540 1210 235 1130 Z" fill={RAMBUT} {...garis()} /></g>
      <g transform={`translate(0 ${-kl})`}><Kaki x={440} y={1770} kulit={KULIT} tali="#FF8FB1" sol="#FF8FB1" /><path d="M370 1400 H525 L515 1700 H375 Z" fill={CELANA} {...garis()} /></g>
      <g transform={`translate(0 ${-kr})`}><Kaki x={640} y={1770} kulit={KULIT} tali="#FF8FB1" sol="#FF8FB1" /><path d="M555 1400 H710 L705 1700 H565 Z" fill={CELANA} {...garis()} /></g>
      <g transform={`translate(0 ${napas})`}>
        <path d="M400 905 Q540 885 680 905 Q770 930 780 1050 L775 1470 Q540 1510 305 1470 L300 1050 Q310 930 400 905 Z" fill={BAJU} {...garis()} />
        <path d="M455 850 V905 Q540 965 625 905 V850 Z" fill="#EDB58F" {...garis()} />
        <g transform={`rotate(${goyang(t, 1.2, 0.35, fase) + suara * 2 + lemas * 4} 540 880) translate(0 ${lemas * 12})`}>
          <g transform={`rotate(${goyang(t, 3 + suara * 4, 0.7, fase)} 560 280)`}>
            <path d="M440 175 Q370 120 400 60 M680 190 Q760 160 770 95" fill="none" {...garis(20)} />
            <circle cx={560} cy={185} r={112} fill={RAMBUT} {...garis()} />
            <path d="M500 170 Q560 110 625 170 M510 220 Q570 170 625 225" fill="none" stroke="#8A5A70" strokeWidth={18} strokeLinecap="round" />
          </g>
          <path d="M300 540 C300 400 400 350 540 350 C680 350 780 400 780 540 L775 660 C765 800 660 880 540 880 C420 880 315 800 305 660 Z" fill={KULIT} {...garis()} />
          <path d="M290 580 C270 380 400 285 560 282 C720 285 810 390 790 580 C750 540 720 480 700 430 C600 480 440 470 385 425 C360 480 330 540 290 580 Z" fill={RAMBUT} {...garis()} />
          <path d="M318 600 Q330 725 425 728 Q515 725 522 610 Z M558 610 Q565 725 655 728 Q750 725 762 600 Z" fill="#9C7BB5" />
          <Muka l={LETAK} w={w} t={t} fase={fase} suara={suara} lirik={lirik} />
        </g>
        <Lengan bahu={[728, 1000]} tangan={[mug[0] + 175, mug[1] + 20]} sisi={-1} lengan={BAJU} kulit={KULIT} />
        <g transform={`translate(${mug[0]} ${mug[1]}) rotate(${miringMug})`}>
          <path d="M140 -70 C250 -100 250 80 140 70" fill="none" {...garis(74)} /><path d="M140 -70 C250 -100 250 80 140 70" fill="none" stroke={MUG} strokeWidth={24} />
          <path d="M-155 -125 H155 V95 Q155 130 115 130 H-115 Q-155 130 -155 95 Z" fill={MUG} {...garis()} />
          <ellipse cx={0} cy={-125} rx={155} ry={30} fill="#5A3020" {...garis()} />
          <path d="M-105 -55 V60" stroke="#fff" strokeWidth={22} strokeLinecap="round" opacity={0.7} />
          {[-60, 20].map((sx, i) => {
            const n = (t * 0.5 + i * 0.5 + fase) % 1;
            return <path key={sx} d={`M${sx} ${-175 - n * 60} q26 -28 0 -56 q-26 -28 0 -56`} fill="none" stroke="#fff" strokeWidth={14} strokeLinecap="round" opacity={0.75 * Math.sin(n * Math.PI) * (1 - Math.abs(miringMug) / 16)} />;
          })}
          <circle cx={175} cy={20} r={44} fill={KULIT} {...garis(22)} />
        </g>
        <Lengan bahu={[352, 1000]} tangan={campurTitik(kiri(a.dari), kiri(a.ke), a.p)} sisi={tekuk(a)} lengan={BAJU} kulit={KULIT} jempol={a.ke === 'jempol' && a.p > 0.6} />
      </g>
    </Wadah>
  );
};
