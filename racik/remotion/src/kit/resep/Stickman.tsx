// Resep stickman: orang lidi (garis tebal satu lebar, kepala bolong) dengan pose, wajah sederhana, dan kendaraan garis.
// Koordinat: (x, y) = titik pijak (kaki atau roda); `ukuran` = tinggi orang berdiri dalam piksel.
import React from 'react';
import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {TINTA, WARNA, warna} from '../tema';

export type PoseStick = 'diam' | 'jalan' | 'lari' | 'lambai' | 'tunjuk' | 'kaget' | 'bingung' | 'senang' | 'lemas';
export type KendaraanStick = 'mobil' | 'motor';

const H = 400; // tinggi gambar dasar (viewBox)

type Sendi = {lengan: [string, string]; kaki: [string, string]; badan: number; wajah: 'senang' | 'datar' | 'kaget' | 'lelah'};

// Lengan dari bahu (100,150), kaki dari pinggul (100,260). Kurva tunggal per anggota badan.
const POSE: Record<PoseStick, Sendi> = {
  diam: {lengan: ['Q70 200 62 252', 'Q130 200 138 252'], kaki: ['Q86 320 70 390', 'Q114 320 130 390'], badan: 0, wajah: 'datar'},
  jalan: {lengan: ['Q70 190 48 232', 'Q128 200 156 230'], kaki: ['Q70 310 38 390', 'Q122 320 150 390'], badan: 3, wajah: 'senang'},
  lari: {lengan: ['Q58 180 62 128', 'Q150 190 168 236'], kaki: ['Q52 300 16 356', 'Q150 290 160 390'], badan: 12, wajah: 'kaget'},
  lambai: {lengan: ['Q70 200 62 252', 'Q152 140 160 72'], kaki: ['Q86 320 70 390', 'Q114 320 130 390'], badan: -2, wajah: 'senang'},
  tunjuk: {lengan: ['Q70 200 62 252', 'Q140 160 196 146'], kaki: ['Q86 320 70 390', 'Q114 320 130 390'], badan: 0, wajah: 'senang'},
  kaget: {lengan: ['Q40 150 30 76', 'Q160 150 170 76'], kaki: ['Q66 320 46 390', 'Q134 320 154 390'], badan: -4, wajah: 'kaget'},
  bingung: {lengan: ['Q70 200 62 252', 'Q168 170 126 84'], kaki: ['Q86 320 70 390', 'Q114 320 130 390'], badan: 4, wajah: 'datar'},
  senang: {lengan: ['Q46 130 28 68', 'Q154 130 172 68'], kaki: ['Q82 320 56 390', 'Q118 320 144 390'], badan: 0, wajah: 'senang'},
  lemas: {lengan: ['Q82 210 86 278', 'Q118 210 114 278'], kaki: ['Q92 320 80 390', 'Q108 320 120 390'], badan: 14, wajah: 'lelah'},
};

const Wajah: React.FC<{jenis: Sendi['wajah']; kedip: boolean; bicara: boolean; t: number}> = ({jenis, kedip, bicara, t}) => (
  <g stroke={TINTA} strokeWidth={6} fill="none" strokeLinecap="round">
    {kedip || jenis === 'lelah' ? (
      <path d="M80 62 h12 M108 62 h12" />
    ) : (
      <>
        <circle cx={86} cy={62} r={jenis === 'kaget' ? 7 : 4} fill={TINTA} />
        <circle cx={114} cy={62} r={jenis === 'kaget' ? 7 : 4} fill={TINTA} />
      </>
    )}
    {bicara ? (
      <ellipse cx={100} cy={90} rx={11} ry={4 + 9 * Math.abs(Math.sin(t * 14))} fill={TINTA} />
    ) : jenis === 'senang' ? (
      <path d="M82 82 Q100 104 118 82" />
    ) : jenis === 'kaget' ? (
      <ellipse cx={100} cy={92} rx={9} ry={12} />
    ) : jenis === 'lelah' ? (
      <path d="M84 94 Q100 82 116 94" />
    ) : (
      <path d="M86 90 h28" />
    )}
  </g>
);

const Helm: React.FC<{isi: string}> = ({isi}) => (
  <path d="M48 62 C46 8 154 8 152 62 L132 56 C112 40 88 40 68 56 Z" fill={isi} stroke={TINTA} strokeWidth={8} strokeLinejoin="round" />
);

export const Stickman: React.FC<{
  x: number;
  y: number;
  ukuran?: number;
  pose?: PoseStick;
  /** 'mobil' = duduk di balik jendela mobil; 'motor' = naik motor, selalu berhelm. */
  kendaraan?: KendaraanStick;
  /** warna kendaraan dan helm (token tema atau kode) */
  warnaAksen?: string;
  /** rentang detik tokoh berbicara */
  bicara?: [number, number][];
  /** detik muncul (pop dengan lentingan) */
  mulai?: number;
  /** detik hilang */
  sampai?: number;
  arah?: 1 | -1;
  fase?: number;
}> = ({x, y, ukuran = 480, pose = 'diam', kendaraan, warnaAksen = WARNA.merah, bicara = [], mulai = 0, sampai = 1e6, arah = 1, fase = 0}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  if (t < mulai || t > sampai) return null;
  const p = interpolate(t, [mulai, mulai + 0.3], [0, 1], {extrapolateRight: 'clamp'});
  const lenting = p + Math.sin(p * Math.PI) * 0.12;
  const napas = Math.sin((t + fase) * Math.PI * 1.1) * 3;
  const langkah = pose === 'jalan' || pose === 'lari' ? Math.sin((t + fase) * Math.PI * (pose === 'lari' ? 5 : 3)) * 6 : 0;
  const kedip = (t + fase) % 3.1 < 0.12;
  const sedangBicara = bicara.some(([a, b]) => t >= a && t <= b);
  const s = POSE[pose];
  const aksen = warna(warnaAksen);
  const garis = {stroke: TINTA, strokeWidth: 14, fill: 'none', strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const};
  const roda = (cx: number, cy: number, r: number) => (
    <g>
      <circle cx={cx} cy={cy} r={r} fill={WARNA.putih} stroke={TINTA} strokeWidth={14} />
      <path d={`M${cx - r + 14} ${cy} h${2 * r - 28}`} stroke={TINTA} strokeWidth={6} transform={`rotate(${(t * 220) % 360} ${cx} ${cy})`} />
    </g>
  );
  const kepala = (helm: boolean) => (
    <g transform={`translate(0 ${napas * 0.5})`}>
      <circle cx={100} cy={70} r={48} fill={WARNA.putih} stroke={TINTA} strokeWidth={12} />
      <Wajah jenis={s.wajah} kedip={kedip} bicara={sedangBicara} t={t} />
      {helm ? <Helm isi={aksen} /> : null}
    </g>
  );

  let isi: React.ReactNode;
  if (kendaraan === 'mobil') {
    isi = (
      <g>
        <path d="M-70 250 L-30 150 H190 L250 250 H320 Q340 250 340 275 V330 H-100 V268 Q-100 250 -70 250 Z" fill={aksen} stroke={TINTA} strokeWidth={14} strokeLinejoin="round" />
        <path d="M-40 250 L-10 170 H175 L225 250 Z" fill={WARNA.putih} stroke={TINTA} strokeWidth={10} />
        <g transform="translate(25 130) scale(0.75)">
          {kepala(false)}
          <path d="M100 118 V160" {...garis} />
        </g>
        <path d="M150 250 q20 -44 44 -6" {...garis} strokeWidth={10} />
        {roda(-30, 345, 45)}
        {roda(250, 345, 45)}
      </g>
    );
  } else if (kendaraan === 'motor') {
    isi = (
      <g>
        <path d="M5 330 L55 275 H150 L185 210 M150 275 L190 330 M175 205 L215 200" {...garis} />
        <path d="M45 268 Q95 245 150 262 L140 292 H60 Z" fill={aksen} stroke={TINTA} strokeWidth={10} strokeLinejoin="round" />
        <g transform="translate(-12 8)">
          <path d="M100 118 Q92 180 96 248" {...garis} />
          <path d="M98 150 Q140 190 195 200" {...garis} />
          <path d="M96 248 Q150 252 158 318" {...garis} />
          {kepala(true)}
        </g>
        {roda(5, 340, 50)}
        {roda(190, 340, 50)}
      </g>
    );
  } else {
    isi = (
      <g transform={`rotate(${s.badan} 100 260)`}>
        <path d={`M100 260 ${s.kaki[0]}`} {...garis} transform={`rotate(${langkah} 100 260)`} />
        <path d={`M100 260 ${s.kaki[1]}`} {...garis} transform={`rotate(${-langkah} 100 260)`} />
        <path d="M100 118 V260" {...garis} />
        <path d={`M100 150 ${s.lengan[0]}`} {...garis} transform={`rotate(${-langkah} 100 150)`} />
        <path d={`M100 150 ${s.lengan[1]}`} {...garis} transform={`rotate(${langkah} 100 150)`} />
        {kepala(false)}
      </g>
    );
  }
  const skala = ukuran / H;
  return (
    <svg
      width={200 * skala}
      height={H * skala}
      viewBox={`0 0 200 ${H}`}
      style={{position: 'absolute', left: x - 100 * skala, top: y - 390 * skala, overflow: 'visible', transform: `scale(${arah * lenting}, ${lenting})`, transformOrigin: '50% 100%'}}
    >
      {isi}
    </svg>
  );
};
