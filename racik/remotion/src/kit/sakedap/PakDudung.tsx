// Pak Dudung: HANYA bayangan dan sandal. Komponen ini sengaja tanpa ekspresi karena wajahnya tidak pernah terlihat.
import React from 'react';
import {useDetik} from '../data';
import {goyang, lerp} from '../gerak';
import {AksiDudung, K, Lengan, Sandal, Titik, Urut, Wadah, campurTitik, diUrut, garis, langkah, lentur, tangan, tekuk, useMulut} from './rangka';

const GELAP = '#1B1030';
export const tanganDudung = (k: AksiDudung, t: number, fase: number): [Titik, Titik] => {
  if (k === 'sandal') return [[300, 1340], [838 + goyang(t, 8, 1.1, fase), 730 + goyang(t, 16, 1.6, fase)]];
  if (k === 'buku') return [[430, 1120], [690, 1130 + goyang(t, 5, 1)]];
  const [l, r] = tangan(k, t, fase, 0);
  return [[l[0] + 10, l[1]], [r[0] - 10, r[1]]];
};

export const PakDudung: React.FC<{x: number; y: number; ukuran?: number; aksi?: Urut<AksiDudung>; bicara?: [number, number][]; arah?: 1 | -1; fase?: number}> = ({x, y, ukuran = 1000, aksi = 'diam', bicara, arah = 1, fase = 0.7}) => {
  const t = useDetik();
  const suara = useMulut(t, 'dudung', bicara);
  const a = diUrut(aksi, t, 0.22);
  const [l0, r0] = tanganDudung(a.dari, t, fase), [l1, r1] = tanganDudung(a.ke, t, fase);
  const kiri = campurTitik(l0, l1, a.p), kanan = campurTitik(r0, r1, a.p);
  const jalan = lerp(a.dari === 'jalan' ? 1 : 0, a.ke === 'jalan' ? 1 : 0, a.p);
  const [kl, kr] = langkah(jalan, t, fase);
  const pegang = a.p > 0.5 ? a.ke : a.dari;
  return (
    <Wadah x={x} y={y} ukuran={ukuran} tinggi={1800} arah={arah} tegak={lentur(t, a.sejak)} naik={jalan * Math.abs(goyang(t, 10, 1.6, fase))}>
      {pegang === 'sandal' ? null : <Sandal x={640} y={1690 - kr} tali="#12B76A" putar={7} skala={0.72} />}
      <Sandal x={440} y={1690 - kl} tali="#12B76A" putar={-7} skala={0.72} />
      {pegang === 'sandal' ? <ellipse cx={640} cy={1690} rx={60} ry={70} fill={GELAP} /> : null}
      <path d="M298 1230 H782 L768 1640 Q540 1680 312 1640 Z" fill={GELAP} />
      <path d="M306 1430 Q540 1462 774 1430 M310 1540 Q540 1574 770 1540" fill="none" stroke="#6A4BC4" strokeWidth={12} strokeLinecap="round" opacity={0.8} />
      <g transform={`translate(0 ${goyang(t, 4, 0.3, fase)})`}>
        <path d="M300 1290 C270 1010 290 860 440 822 Q470 812 472 780 H608 Q610 812 640 822 C790 860 810 1010 780 1290 Z" fill={GELAP} />
        <g transform={`rotate(${goyang(t, 0.8, 0.3, fase) + suara * 4} 540 790)`}>
          <path d="M472 800 C430 740 405 690 398 630 C355 625 355 530 396 530 L388 340 Q385 305 420 296 Q540 268 660 296 Q695 305 692 340 L684 530 C725 530 725 625 682 630 C675 690 650 740 608 800 Z" fill={GELAP} />
          <path d="M396 482 Q540 515 684 482" fill="none" stroke="#6A4BC4" strokeWidth={14} strokeLinecap="round" />
        </g>
        {pegang === 'sandal' ? <Sandal x={kanan[0] + 8} y={kanan[1] - 120} tali="#12B76A" putar={14 + goyang(t, 5, 1.6, fase)} skala={1.1} /> : null}
        {pegang === 'buku' ? (
          <g transform={`translate(560 1040) rotate(${-4 + goyang(t, 1.5, 0.6)})`}>
            <rect x={-130} y={-100} width={260} height={190} rx={14} fill="#fff" {...garis(24)} />
            <path d="M-90 -50 H90 M-90 -5 H90 M-90 40 H30" stroke={K} strokeWidth={14} strokeLinecap="round" />
            <circle cx={72} cy={40} r={26} fill="none" stroke="#FF4D3D" strokeWidth={14} />
          </g>
        ) : null}
        <Lengan bahu={[360, 920]} tangan={kiri} sisi={1} lengan={GELAP} kulit={GELAP} siluet={GELAP} />
        <Lengan bahu={[720, 920]} tangan={kanan} sisi={-tekuk(a)} lengan={GELAP} kulit={GELAP} siluet={GELAP} />
      </g>
    </Wadah>
  );
};
