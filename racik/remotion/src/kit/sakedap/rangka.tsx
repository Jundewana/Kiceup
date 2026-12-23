// Rangka bersama tokoh Gang Sakedap: urutan ekspresi/aksi menurut detik, wajah yang bentuknya berupa angka (sehingga
// pergantian ekspresi bisa dihaluskan), dan lengan dua ruas yang mengikuti posisi tangan.
import React, {useId} from 'react';
import {bicara, useData} from '../data';
import {goyang, lerp} from '../gerak';
import {bukaMulut} from '../Tokoh';

export const K = '#0B0B0C';
export const garis = (w = 28) => ({stroke: K, strokeWidth: w, strokeLinejoin: 'round' as const, strokeLinecap: 'round' as const});

export type EkspresiSakedap = 'biasa' | 'senang' | 'kaget' | 'marah' | 'capek';
export type AksiSakedap = 'diam' | 'gestur' | 'lambai' | 'tunjuk' | 'jempol' | 'pinggang' | 'angkat' | 'jalan' | 'tepok' | 'minum';
export type AksiDudung = 'diam' | 'sandal' | 'tunjuk' | 'buku' | 'jalan';

/** Satu nilai tetap, atau urutan `[[detik, nilai], …]` (detik absolut, menaik). */
export type Urut<T> = T | [number, T][];

/** Nilai sebelum dan sesudah pergantian terakhir pada detik t, dan kemajuan pergantiannya (0..1). */
export function diUrut<T>(u: Urut<T>, t: number, durasi = 0.18): {dari: T; ke: T; p: number; sejak: number} {
  if (!Array.isArray(u)) return {dari: u, ke: u, p: 1, sejak: -99};
  const daftar = u as [number, T][];
  if (!daftar.length) throw new Error('Urutan ekspresi/aksi kosong.');
  let i = 0;
  while (i + 1 < daftar.length && daftar[i + 1][0] <= t) i++;
  if (i === 0) return {dari: daftar[0][1], ke: daftar[0][1], p: 1, sejak: -99};
  const x = Math.min(1, Math.max(0, (t - daftar[i][0]) / durasi));
  return {dari: daftar[i - 1][1], ke: daftar[i][1], p: 1 - (1 - x) ** 3, sejak: daftar[i][0]};
}

/** Lentur pendek saat ekspresi berganti: skala tegak (1 = normal). */
export const lentur = (t: number, sejak: number): number => {
  const d = t - sejak;
  return d < 0 || d > 0.6 ? 1 : 1 + Math.sin(d * 26) * 0.07 * Math.exp(-d * 7);
};

/** Bukaan mulut 0..1 pada detik t, mengikuti kata narasi di rentang `rentang`; tanpa itu, di semua ucapan tokoh `id`. */
export const useMulut = (t: number, id: string, rentang?: [number, number][]): number => {
  const data = useData();
  // Helaan napas atau "Eh..." sebelum kata pertama tidak ada di naskah, tetapi terdengar: mulut setengah terbuka.
  const napas = (a: number, b: number) => {
    const awal = data.kata.find((k) => k.start >= a - 0.01 && k.start < b)?.start ?? a;
    return awal - a > 0.3 && t > a && t < awal - 0.08 ? 0.4 * Math.sin((Math.PI * (t - a)) / (awal - 0.08 - a)) : 0;
  };
  return Math.max(0, ...(rentang ?? bicara(data, id)).map(([a, b]) => Math.max(bukaMulut(data.kata, t, a, b), rentang ? 0 : napas(a, b))));
};

// ---------------------------------------------------------------- wajah
/** Kelopak: porsi mata yang tertutup di sisi [kiri, kanan] layar. Alis: [geser y, putar derajat]. Mulut dalam px. */
export type Wajah = {
  kelopakL: [number, number]; kelopakR: [number, number]; bawah: number; mata: number; pupil: number;
  alisL: [number, number]; alisR: [number, number];
  lebar: number; lengkung: number; buka: number; bulat: number; gigi: number;
};
const campurAngka = (a: number | [number, number], b: number | [number, number], p: number) =>
  Array.isArray(a) && Array.isArray(b) ? [lerp(a[0], b[0], p), lerp(a[1], b[1], p)] : lerp(a as number, b as number, p);
export const campurWajah = (a: Wajah, b: Wajah, p: number): Wajah =>
  Object.fromEntries((Object.keys(a) as (keyof Wajah)[]).map((k) => [k, campurAngka(a[k], b[k], p)])) as unknown as Wajah;

export type Letak = {
  mataL: [number, number]; mataR: [number, number]; rx: number; ry: number; kelopak: string;
  alisL: [number, number]; alisR: [number, number]; panjangAlis: number; tebalAlis: number;
  mulut: [number, number];
};

const Mata: React.FC<{c: [number, number]; l: Letak; w: Wajah; tutup: [number, number]; kedip: boolean; lirik: [number, number]}> = ({c, l, w, tutup, kedip, lirik}) => {
  const id = `m${useId().replace(/[^a-zA-Z0-9]/g, '')}`;
  const [cx, cy] = c;
  const rx = l.rx * w.mata, ry = l.ry * w.mata, r = 37 * w.pupil;
  const px = cx + lirik[0] * rx * 0.5, py = cy + 8 + lirik[1] * ry * 0.45;
  const garisTutup = (p: number) => cy - ry + 2 * ry * (kedip ? 0.93 : p);
  return (
    <g>
      <clipPath id={id}><ellipse cx={cx} cy={cy} rx={rx} ry={ry} /></clipPath>
      <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="#fff" />
      <g clipPath={`url(#${id})`}>
        <circle cx={px} cy={py} r={r} fill={K} />
        <circle cx={px - r * 0.32} cy={py - r * 0.35} r={r * 0.28} fill="#fff" />
        {kedip || Math.max(...tutup) > 0.03 ? (
          <path d={`M${cx - rx - 20} ${cy - ry - 40} H${cx + rx + 20} V${garisTutup(tutup[1])} L${cx - rx - 20} ${garisTutup(tutup[0])} Z`} fill={l.kelopak} {...garis(20)} />
        ) : null}
        {w.bawah > 0.03 && !kedip ? (
          <path d={`M${cx - rx - 20} ${cy + ry + 40} H${cx + rx + 20} V${cy + ry - 2 * ry * w.bawah} H${cx - rx - 20} Z`} fill={l.kelopak} {...garis(20)} />
        ) : null}
      </g>
      <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="none" {...garis(20)} />
    </g>
  );
};

/** Mulut: garis saat tertutup; saat terbuka berisi gigi dan lidah. `suara` 0..1 = sedang mengucap. */
export const Mulut: React.FC<{c: [number, number]; w: Wajah; suara: number}> = ({c, w, suara}) => {
  const id = `u${useId().replace(/[^a-zA-Z0-9]/g, '')}`;
  const bicara = suara > 0;
  const o = bicara ? 14 + 62 * suara : w.buka;
  const lebar = bicara ? lerp(w.lebar, 88, 0.55) : w.lebar;
  const bulat = bicara ? 0.5 : w.bulat;
  const gigi = bicara ? 0.3 : w.gigi;
  const atas = w.lengkung * 0.6 - bulat * o;
  const bawah = w.lengkung * 0.6 + o * 1.7;
  const ujung = -w.lengkung * 0.6;
  const d = `M${-lebar} ${ujung} C${-lebar * 0.75} ${atas} ${lebar * 0.75} ${atas} ${lebar} ${ujung} C${lebar * 0.95} ${bawah} ${-lebar * 0.95} ${bawah} ${-lebar} ${ujung} Z`;
  const y0 = Math.min(ujung, atas), y1 = bawah;
  return (
    <g transform={`translate(${c[0]} ${c[1]})`}>
      <clipPath id={id}><path d={d} /></clipPath>
      {o > 3 ? (
        <g clipPath={`url(#${id})`}>
          <rect x={-300} y={-300} width={600} height={700} fill="#7A1530" />
          <ellipse cx={0} cy={y1 * 0.78 + 14} rx={lebar * 0.55} ry={Math.max(8, o * 0.42)} fill="#FF4D3D" />
          <rect x={-300} y={y0 - 20} width={600} height={20 + (y1 - y0) * gigi} fill="#fff" />
          {gigi > 0.9 ? <path d={`M${-lebar} ${ujung + o * 0.55} Q0 ${w.lengkung * 0.6 + o * 1.0} ${lebar} ${ujung + o * 0.55} M${-lebar * 0.38} ${y0} V${y1} M${lebar * 0.38} ${y0} V${y1}`} fill="none" {...garis(9)} opacity={0.7} /> : null}
        </g>
      ) : null}
      <path d={d} fill="none" {...garis(24)} />
    </g>
  );
};

export const Muka: React.FC<{l: Letak; w: Wajah; t: number; fase: number; suara: number; lirik?: [number, number]; tanpaMulut?: boolean}> = ({l, w, t, fase, suara, lirik = [0, 0], tanpaMulut}) => {
  const kedip = (t + fase * 1.7 + 0.9) % 3.3 < 0.12;
  const alis = ([x, y]: [number, number], [dy, putar]: [number, number]) => {
    const n = l.panjangAlis / 2;
    return <path transform={`translate(${x} ${y + dy - suara * 8}) rotate(${putar})`} d={`M${-n} 12 Q0 -26 ${n} 12`} fill="none" {...garis(l.tebalAlis)} />;
  };
  return (
    <g>
      <Mata c={l.mataL} l={l} w={w} tutup={w.kelopakL} kedip={kedip} lirik={lirik} />
      <Mata c={l.mataR} l={l} w={w} tutup={w.kelopakR} kedip={kedip} lirik={lirik} />
      {alis(l.alisL, w.alisL)}
      {alis(l.alisR, w.alisR)}
      {tanpaMulut ? null : <Mulut c={l.mulut} w={w} suara={suara} />}
    </g>
  );
};

// ---------------------------------------------------------------- lengan
export type Titik = [number, number];
/** Siku dari bahu dan tangan (dua ruas). Tangan yang terlalu jauh membuat lengan memanjang, seperti kartun. */
export const siku = (b: Titik, tangan: Titik, sisi: number, a = 185, c = 175): Titik => {
  const dx = tangan[0] - b[0], dy = tangan[1] - b[1];
  const d = Math.max(1, Math.hypot(dx, dy));
  const s = Math.max(1, (d + 2) / (a + c));
  const A = a * s, C = c * s;
  const u = Math.max(-A, Math.min(A, (A * A - C * C + d * d) / (2 * d)));
  const h = Math.sqrt(Math.max(0, A * A - u * u)) * sisi;
  return [b[0] + (dx * u - dy * h) / d, b[1] + (dy * u + dx * h) / d];
};

export const Lengan: React.FC<{bahu: Titik; tangan: Titik; sisi: number; lengan: string; kulit: string; tebal?: number; jempol?: boolean; siluet?: string}> = ({bahu, tangan, sisi, lengan, kulit, tebal = 62, jempol, siluet}) => {
  const s = siku(bahu, tangan, sisi);
  const g = `M${bahu[0]} ${bahu[1]} L${s[0]} ${s[1]}`, h = `M${s[0]} ${s[1]} L${tangan[0]} ${tangan[1]}`;
  const l = {fill: 'none', strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const};
  if (siluet) return <g><path d={`${g} L${tangan[0]} ${tangan[1]}`} {...l} stroke={siluet} strokeWidth={tebal + 40} /><circle cx={tangan[0]} cy={tangan[1]} r={56} fill={siluet} /></g>;
  return (
    <g>
      <path d={h} {...l} stroke={K} strokeWidth={tebal + 40} />
      {jempol ? <path d={`M${tangan[0]} ${tangan[1]} V${tangan[1] - 92}`} {...l} stroke={K} strokeWidth={66} /> : null}
      <circle cx={tangan[0]} cy={tangan[1]} r={46} fill={kulit} {...garis(22)} />
      {jempol ? <path d={`M${tangan[0]} ${tangan[1]} V${tangan[1] - 92}`} {...l} stroke={kulit} strokeWidth={30} /> : null}
      <path d={h} {...l} stroke={kulit} strokeWidth={tebal - 4} />
      <path d={g} {...l} stroke={K} strokeWidth={tebal + 48} />
      <path d={g} {...l} stroke={lengan} strokeWidth={tebal + 4} />
    </g>
  );
};

/** Arah tekukan siku: -1 untuk aksi yang sikunya harus turun/keluar saat tangan terangkat. Nilai antara = peralihan halus. */
export const tekuk = (a: {dari: string; ke: string; p: number}): number => {
  const s = (k: string) => (k === 'jempol' || k === 'tepok' || k === 'sandal' ? -1 : 1);
  return lerp(s(a.dari), s(a.ke), a.p);
};

/** Posisi tangan [kiri layar, kanan layar] untuk tiap aksi; kanvas tokoh 1080×1800, telapak kaki di y=1790. */
export const tangan = (aksi: AksiSakedap | AksiDudung, t: number, fase: number, suara: number): [Titik, Titik] => {
  const g = (amp: number, cepat: number, f = 0) => goyang(t, amp, cepat, fase + f);
  const kiri: Titik = [275, 1325 + g(5, 0.4)], kanan: Titik = [805, 1325 + g(5, 0.4)];
  switch (aksi) {
    case 'gestur': return [[215 + g(26, 0.8), 1160 + g(30, 1.1, 0.3)], [880 + g(30, 0.9), 1090 + g(40, 1.2)]];
    case 'lambai': return [kiri, [985 + g(55, 2), 735]];
    case 'tunjuk': return [kiri, [1060 + g(8, 1.4), 965]];
    case 'jempol': return [kiri, [930, 985 + g(10, 1.2)]];
    case 'pinggang': return [[325, 1255], [755, 1255]];
    case 'angkat': return [[120 + g(22, 3.4), 720 + g(26, 2.9, 0.2)], [960 + g(22, 3.1, 0.5), 720 + g(26, 3.3)]];
    case 'jalan': return [[285 + g(60, 1.6), 1300], [795 + g(60, 1.6), 1300]];
    case 'tepok': return [[455, 452 + g(6, 1)], kanan];
    default: return suara > 0 ? [kiri, [860 + g(20, 1), 1180 + g(28, 1.3)]] : [kiri, kanan];
  }
};
export const campurTitik = (a: Titik, b: Titik, p: number): Titik => [lerp(a[0], b[0], p), lerp(a[1], b[1], p)];

/** Sandal jepit dari depan-atas; warna talinya boleh beda sebelah. */
export const Sandal: React.FC<{x: number; y: number; tali: string; alas?: string; putar?: number; skala?: number}> = ({x, y, tali, alas = '#fff', putar = 0, skala = 1}) => (
  <g transform={`translate(${x} ${y}) rotate(${putar}) scale(${skala})`}>
    <path d="M-78 -105 C-70 -165 70 -165 78 -105 C88 -40 58 10 62 75 C62 135 -62 135 -62 75 C-58 10 -88 -40 -78 -105 Z" fill={alas} {...garis()} />
    <path d="M-64 0 Q-40 -65 0 -92 Q40 -65 64 0" fill="none" {...garis(50)} />
    <path d="M-64 0 Q-40 -65 0 -92 Q40 -65 64 0" fill="none" stroke={tali} strokeWidth={24} strokeLinecap="round" />
  </g>
);

/** Kaki depan: kulit, sol, dan tali sandal. */
export const Kaki: React.FC<{x: number; y: number; kulit: string; tali: string; sol: string}> = ({x, y, kulit, tali, sol}) => (
  <g transform={`translate(${x} ${y})`}>
    <rect x={-88} y={-26} width={176} height={42} rx={20} fill={sol} {...garis(22)} />
    <path d="M-66 -28 C-66 -96 66 -96 66 -28 Z" fill={kulit} {...garis(22)} />
    <path d="M-60 -34 Q-24 -56 0 -80 Q24 -56 60 -34" fill="none" {...garis(38)} />
    <path d="M-60 -34 Q-24 -56 0 -80 Q24 -56 60 -34" fill="none" stroke={tali} strokeWidth={18} strokeLinecap="round" strokeLinejoin="round" />
  </g>
);

/** Angkat kaki bergantian saat berjalan: [kiri, kanan] dalam px. */
export const langkah = (jalan: number, t: number, fase: number): Titik => {
  const s = goyang(t, 1, 1.6, fase) * jalan;
  return [Math.max(0, s) * 70, Math.max(0, -s) * 70];
};

/** Bingkai tokoh: x tengah, y telapak kaki, `ukuran` tinggi px. */
export const Wadah: React.FC<{x: number; y: number; ukuran: number; tinggi: number; arah: 1 | -1; bayangan?: number; tegak?: number; miring?: number; naik?: number; children: React.ReactNode}> = ({x, y, ukuran, tinggi, arah, bayangan = 300, tegak = 1, miring = 0, naik = 0, children}) => {
  const s = ukuran / tinggi;
  return (
    <svg width={1080 * s} height={tinggi * s} viewBox={`0 0 1080 ${tinggi}`} style={{position: 'absolute', left: x - 540 * s, top: y - tinggi * s, overflow: 'visible'}}>
      <ellipse cx={540} cy={tinggi - 6} rx={bayangan * (1 - Math.min(0.5, naik / 400))} ry={24} fill={K} opacity={0.2} />
      <g transform={`translate(540 ${tinggi - 10 - naik}) scale(${arah * (2 - tegak)} ${tegak}) rotate(${miring}) translate(-540 ${10 - tinggi})`}>{children}</g>
    </svg>
  );
};

export type PropsTokoh = {
  x: number;
  /** Telapak kaki. */
  y: number;
  /** Tinggi tokoh (px). */
  ukuran?: number;
  ekspresi?: Urut<EkspresiSakedap>;
  /** Rentang detik tokoh ini bicara. Bawaan: otomatis dari dialog di narasi.txt; [] = mulut diam. */
  bicara?: [number, number][];
  arah?: 1 | -1;
  /** Arah pandang [-1..1, -1..1]. */
  lirik?: [number, number];
  fase?: number;
};
