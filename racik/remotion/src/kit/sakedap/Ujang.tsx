// Ujang Yakin: jambul menjulang, sandal beda sebelah, selalu yakin dan selalu salah.
import React from 'react';
import {useDetik} from '../data';
import {goyang, lerp} from '../gerak';
import {AksiSakedap, EkspresiSakedap, Kaki, Lengan, Letak, Muka, PropsTokoh, Urut, Wadah, Wajah, campurTitik, campurWajah, diUrut, garis, langkah, lentur, tangan, tekuk, useMulut} from './rangka';

const KULIT = '#F4B887', KAUS = '#FF4D3D', CELANA = '#2B4C9E', RAMBUT = '#2A1B3D';
const LETAK: Letak = {
  mataL: [420, 610], mataR: [660, 610], rx: 82, ry: 78, kelopak: KULIT,
  alisL: [412, 498], alisR: [672, 498], panjangAlis: 162, tebalAlis: 38, mulut: [552, 795],
};
export const WAJAH_UJANG: Record<EkspresiSakedap, Wajah> = {
  biasa: {kelopakL: [0.28, 0.34], kelopakR: [0.18, 0.08], bawah: 0, mata: 1, pupil: 1, alisL: [4, 0], alisR: [-14, -6], lebar: 150, lengkung: 42, buka: 46, bulat: 0, gigi: 1},
  senang: {kelopakL: [0.12, 0.08], kelopakR: [0.08, 0.12], bawah: 0.16, mata: 1, pupil: 1.05, alisL: [-14, -5], alisR: [-14, 5], lebar: 158, lengkung: 50, buka: 74, bulat: 0, gigi: 0.45},
  kaget: {kelopakL: [0, 0], kelopakR: [0, 0], bawah: 0, mata: 1.18, pupil: 0.55, alisL: [-34, -6], alisR: [-34, 6], lebar: 68, lengkung: 0, buka: 62, bulat: 0.9, gigi: 0},
  marah: {kelopakL: [0.12, 0.42], kelopakR: [0.42, 0.12], bawah: 0.1, mata: 1, pupil: 0.85, alisL: [22, 20], alisR: [22, -20], lebar: 118, lengkung: -30, buka: 34, bulat: 0.4, gigi: 1},
  capek: {kelopakL: [0.58, 0.5], kelopakR: [0.5, 0.58], bawah: 0.1, mata: 1, pupil: 0.95, alisL: [12, -14], alisR: [12, 14], lebar: 72, lengkung: -16, buka: 0, bulat: 0, gigi: 0},
};

export const Ujang: React.FC<PropsTokoh & {aksi?: Urut<AksiSakedap>}> = ({x, y, ukuran = 900, ekspresi = 'biasa', aksi = 'diam', bicara, arah = 1, lirik = [0.2, 0], fase = 0}) => {
  const t = useDetik();
  const suara = useMulut(t, 'ujang', bicara);
  const e = diUrut(ekspresi, t), a = diUrut(aksi, t, 0.24);
  const w = campurWajah(WAJAH_UJANG[e.dari], WAJAH_UJANG[e.ke], e.p);
  const [l0, r0] = tangan(a.dari, t, fase, suara), [l1, r1] = tangan(a.ke, t, fase, suara);
  const jalan = lerp(a.dari === 'jalan' ? 1 : 0, a.ke === 'jalan' ? 1 : 0, a.p);
  const [kl, kr] = langkah(jalan, t, fase);
  const lemas = lerp(e.dari === 'capek' ? 1 : 0, e.ke === 'capek' ? 1 : 0, e.p);
  const napas = goyang(t, 5, 0.4, fase) + lemas * 26;
  const jambul = goyang(t, 1.6 + suara * 3, 0.9, fase) + lemas * 9 + (e.ke === 'kaget' ? -5 * e.p : 0);
  return (
    <Wadah x={x} y={y} ukuran={ukuran} tinggi={1800} arah={arah} tegak={lentur(t, e.sejak)} naik={jalan * Math.abs(goyang(t, 16, 1.6, fase))}>
      <g transform={`translate(0 ${-kl})`}><path d="M452 1520 V1720" {...garis(112)} /><path d="M452 1520 V1720" stroke={KULIT} strokeWidth={66} strokeLinecap="round" /><Kaki x={440} y={1770} kulit={KULIT} tali="#12B76A" sol="#fff" /></g>
      <g transform={`translate(0 ${-kr})`}><path d="M628 1520 V1720" {...garis(112)} /><path d="M628 1520 V1720" stroke={KULIT} strokeWidth={66} strokeLinecap="round" /><Kaki x={640} y={1770} kulit={KULIT} tali="#5B2EFF" sol="#FFC91F" /></g>
      <path d="M345 1330 H735 L748 1570 H562 L540 1470 L518 1570 H332 Z" fill={CELANA} {...garis()} />
      <g transform={`translate(0 ${napas})`}>
        <path d="M400 925 Q540 900 680 925 Q765 945 772 1050 L748 1390 H332 L308 1050 Q315 945 400 925 Z" fill={KAUS} {...garis()} />
        <path d="M430 860 V925 Q540 1015 650 925 V860 Z" fill="#DE9A66" {...garis()} />
        <g transform={`rotate(${goyang(t, 1.4, 0.45, fase) + suara * 2.5} 540 900) translate(0 ${lemas * 14})`}>
          <path d="M290 590 C210 550 190 690 295 715 Z M790 590 C870 550 890 690 785 715 Z" fill={KULIT} {...garis()} />
          <path d="M285 470 C285 380 380 350 540 350 C700 350 795 380 795 470 L790 700 C780 850 660 930 540 930 C420 930 300 850 290 700 Z" fill={KULIT} {...garis()} />
          <g transform={`rotate(${jambul} 540 440)`}>
            <path d="M272 580 C240 420 262 330 330 290 C300 170 420 60 600 62 C740 62 850 130 838 215 C832 262 780 268 752 240 C800 310 836 420 808 580 C780 540 775 490 760 455 C650 432 440 432 330 425 C305 490 300 540 272 580 Z" fill={RAMBUT} {...garis()} />
            <path d="M385 285 C380 200 470 130 600 132 M480 330 C480 255 560 205 690 205" fill="none" stroke="#7B5CB8" strokeWidth={22} strokeLinecap="round" />
          </g>
          <Muka l={LETAK} w={w} t={t} fase={fase} suara={suara} lirik={lirik} />
          <path d="M540 645 Q585 695 530 706" fill="none" {...garis(22)} />
        </g>
        <Lengan bahu={[352, 1010]} tangan={campurTitik(l0, l1, a.p)} sisi={1} lengan={KAUS} kulit={KULIT} />
        <Lengan bahu={[728, 1010]} tangan={campurTitik(r0, r1, a.p)} sisi={-tekuk(a)} lengan={KAUS} kulit={KULIT} jempol={a.ke === 'jempol' && a.p > 0.6} />
      </g>
    </Wadah>
  );
};
