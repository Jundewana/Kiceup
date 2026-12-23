// Kamar Kosan Pak Dudung: latar tetap 1080×1920. Lantai mulai y=1330; tokoh berdiri di sekitar y=1470–1535 (di bawahnya tertutup tombol Reels).
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {useDetik} from '../data';
import {goyang} from '../gerak';
import {K, garis} from './rangka';

/** Lubang pintu. Tokoh di ambang pintu: x = PINTU.x, y = PINTU.lantai, ukuran ±780. */
export const PINTU = {x: 800, kiri: 610, kanan: 990, atas: 520, lantai: 1400};

export const Kosan: React.FC<{
  /** 0 = tertutup, 1 = terbuka penuh. */
  pintu?: number;
  malam?: boolean;
  /** Tokoh di ambang pintu (di belakang daun pintu). */
  diPintu?: React.ReactNode;
}> = ({pintu = 0, malam = false, diPintu}) => {
  const t = useDetik();
  const p = Math.min(1, Math.max(0, pintu));
  const {kiri, kanan, atas, lantai} = PINTU;
  const lebar = kanan - kiri;
  const ujung = kiri + lebar * (1 - p * 0.82); // engsel di kiri
  const miring = p * 70;
  const langit = malam ? '#28306B' : '#8ED8F8';
  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{position: 'absolute'}}>
        <rect width={1080} height={1400} fill={malam ? '#C9A77E' : '#FFE0AE'} />
        <path d="M0 1130 H1080 V1340 H0 Z" fill={malam ? '#7FA08D' : '#A9DDBF'} />
        <path d="M0 1130 H1080" {...garis(14)} />
        <rect y={1330} width={1080} height={590} fill={malam ? '#A5623F' : '#DF8B5A'} />
        <path d="M0 1330 H1080" {...garis(16)} />
        <path d="M0 1500 H1080 M0 1710 H1080 M250 1330 L60 1920 M540 1330 V1920 M830 1330 L1020 1920" {...garis(8)} opacity={0.22} />
        {/* jendela */}
        <rect x={80} y={560} width={340} height={350} rx={10} fill={langit} {...garis(18)} />
        {malam ? <><circle cx={320} cy={655} r={38} fill="#FFE98A" /><path d="M150 640 h1 M210 720 h1 M170 800 h1 M260 600 h1" stroke="#fff" strokeWidth={12} strokeLinecap="round" /></> : <path d="M150 790 q10 -50 60 -40 q30 -50 80 -10 q50 -5 45 50 Z" fill="#fff" />}
        <path d="M250 560 V910" {...garis(14)} />
        <path d={`M62 540 H175 Q${150 + goyang(t, 8, 0.3)} 740 ${115 + goyang(t, 12, 0.3)} 935 H62 Z M438 540 H325 Q${350 + goyang(t, 8, 0.3, 0.2)} 740 ${385 + goyang(t, 12, 0.3, 0.2)} 935 H438 Z`} fill="#FF8FB1" {...garis(14)} />
        <path d="M45 540 H455" {...garis(22)} />
        {/* kalender dengan tanggal bayar kos dilingkari */}
        <g transform={`rotate(${goyang(t, 1.2, 0.25)} 520 600)`}>
          <rect x={465} y={610} width={110} height={140} rx={8} fill="#fff" {...garis(12)} />
          <path d="M465 610 H575 V642 H465 Z" fill="#FF4D3D" {...garis(12)} />
          <path d="M486 670 h1 M508 670 h1 M530 670 h1 M552 670 h1 M486 696 h1 M508 696 h1 M552 696 h1 M486 722 h1 M508 722 h1" {...garis(11)} />
          <circle cx={530} cy={697} r={14} fill="none" stroke="#FF4D3D" strokeWidth={8} />
        </g>
        {/* ambang pintu: terang di luar */}
        <rect x={kiri} y={atas} width={lebar} height={lantai - atas} fill="#FFD84A" />
        {p > 0.05 ? <path d={`M${kiri + 20} ${lantai} H${kanan} L${kanan + 60} 1640 H${kiri - 130} Z`} fill="#FFD84A" opacity={0.55 * p} /> : <path d={`M${kiri} ${lantai - 4} H${kanan}`} stroke="#FFD84A" strokeWidth={12} />}
      </svg>
      {p > 0.02 ? <div style={{position: 'absolute', inset: 0, clipPath: `polygon(${kiri - 300}px ${lantai - 60}px, ${kiri}px ${lantai - 60}px, ${kiri}px ${atas}px, ${kanan}px ${atas}px, ${kanan}px ${lantai - 60}px, 1080px ${lantai - 60}px, 1080px 1920px, 0px 1920px)`}}>{diPintu}</div> : null}
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{position: 'absolute'}}>
        <path d={`M${kiri} ${lantai} V${atas} H${kanan} V${lantai}`} fill="none" {...garis(30)} />
        <path d={`M${kiri} ${atas + 6} L${ujung} ${atas + 6 + miring * 0.6} V${lantai + miring * 0.6} L${kiri} ${lantai} Z`} fill={malam ? '#6B3A22' : '#A35A35'} {...garis(16)} />
        <circle cx={kiri + (ujung - kiri) * 0.84} cy={(atas + lantai) / 2 + 30} r={16} fill="#FFD84A" {...garis(9)} />
        {malam ? <rect width={1080} height={1920} fill={K} opacity={0.12} /> : null}
      </svg>
    </AbsoluteFill>
  );
};
