// Perkakas khusus T53-01: frasa yang menghentak, menara kepanjangan (akrostik), deret kotak huruf, dan tali jemuran.
import React from 'react';
import {AbsoluteFill, Easing, interpolate} from 'remotion';
import {FONT_JUDUL, LEBAR_ZONA, TINTA, WARNA, ZONA, bayang, garisSvg, gayaHuruf, goyang, masuk, pop, sudut, tepi, useDetik, warna} from '../../kit';

/** Ukuran huruf Anton terbesar yang masih muat selebar zona aman (lebar huruf kapital ±0,49 em termasuk garis tinta). */
const muat = (teks: string, maks: number, lebar = LEBAR_ZONA): number => Math.min(maks, lebar / (teks.length * 0.49));

/** Hentakan resep: 1,35 → 0,94 → 1. */
const hentak = (d: number): number =>
  interpolate(d, [0, 0.09, 0.2], [1.35, 0.94, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.quad)});

/** Paling banyak dua baris, rata kiri; tiap baris menghentak di detiknya. `sorot` = nomor baris yang 1,25× dan berwarna. */
export const Frasa: React.FC<{baris: string[]; mulai: number[]; sorot?: number; warnaSorot?: string; warnaDasar?: string; atas?: number; maks?: number}> = ({
  baris, mulai, sorot = -1, warnaSorot = 'kuning', warnaDasar = 'putih', atas = ZONA.atas + 16, maks = 150,
}) => {
  const t = useDetik();
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: atas}}>
      {baris.map((b, i) => (
        <div
          key={i}
          style={{
            ...gayaHuruf(muat(b, i === sorot ? maks * 1.25 : maks), warna(i === sorot ? warnaSorot : warnaDasar)),
            whiteSpace: 'nowrap',
            marginTop: i ? 14 : 0,
            transformOrigin: 'left center',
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

/** Satu kotak huruf gaya stiker. */
export const Kotak: React.FC<{huruf: string; ukuran: number; isi?: string; style?: React.CSSProperties}> = ({huruf, ukuran, isi = 'putih', style}) => (
  <div
    style={{
      width: ukuran, height: ukuran, flexShrink: 0, boxSizing: 'border-box', display: 'flex', alignItems: 'center', justifyContent: 'center',
      background: warna(isi), border: tepi(7), borderRadius: sudut(ukuran * 0.2), boxShadow: bayang(8),
      fontFamily: FONT_JUDUL, fontSize: ukuran * 0.72, lineHeight: 1, color: TINTA, ...style,
    }}
  >
    {huruf}
  </div>
);

const HURUF = ['J', 'O', 'S', 'J', 'I', 'S'];

/**
 * Menara kepanjangan: kolom J-O-S-J-I-S. Kata terbuka dari hurufnya di detik `buka`; sebelum itu hanya bilah kosong.
 * `coret` = detik mulai baris-barisnya dicoret.
 */
export const Menara: React.FC<{mulai: number; baris?: string[]; buka?: number[]; coret?: number; atas?: number; langkah?: number; denyut?: number}> = ({
  mulai, baris, buka, coret, atas = ZONA.atas + 20, langkah = 100, denyut,
}) => {
  const t = useDetik();
  const uk = langkah - 14;
  const aktif = buka ? buka.filter((b) => t >= b).length - 1 : -1;
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, top: atas}}>
      {HURUF.map((h, i) => {
        const terbuka = buka !== undefined && t >= buka[i];
        const p = Math.min(1.15, pop(t, mulai + i * 0.05));
        const loncat = denyut === undefined ? 0 : Math.sin(Math.PI * Math.min(1, Math.max(0, (t - denyut - i * 0.09) / 0.26))) * 22;
        const garis = coret === undefined ? 0 : masuk(t, coret + i * 0.1, 0.16);
        const kata = baris?.[i] ?? '';
        return (
          <div key={i} style={{position: 'relative', height: langkah, display: 'flex', alignItems: 'center', gap: 14, width: 'max-content'}}>
            <Kotak huruf={h} ukuran={uk} isi={terbuka ? 'kuning' : 'putih'} style={{transform: `translateX(${loncat}px) scale(${p})`}} />
            {terbuka ? (
              <div
                style={{
                  ...gayaHuruf(uk, warna(i === aktif && coret === undefined ? 'kuning' : 'putih')),
                  whiteSpace: 'nowrap', transformOrigin: 'left center', transform: `scale(${hentak(t - (buka?.[i] ?? 0))})`,
                }}
              >
                {kata.slice(1)}
              </div>
            ) : (
              <div
                style={{
                  width: [300, 380, 260, 340, 220, 420][i], height: uk * 0.4, boxSizing: 'border-box', background: warna('putih'), border: tepi(6),
                  borderRadius: sudut(16), transformOrigin: 'left center', transform: `scaleX(${masuk(t, mulai + 0.12 + i * 0.07, 0.3) * (1 + goyang(t, 0.05, 1.1, i * 0.17))})`,
                }}
              />
            )}
            {garis > 0 ? (
              <div style={{position: 'absolute', left: -14, right: -14, top: langkah / 2 - 11, height: 22, boxSizing: 'border-box', background: WARNA.merah, border: tepi(5), borderRadius: sudut(11), transformOrigin: 'left center', transform: `rotate(-2deg) scaleX(${garis})`}} />
            ) : null}
          </div>
        );
      })}
    </div>
  );
};

/** Enam kotak huruf sebaris; yang sudah terbuka kuning, yang sedang diucapkan membesar. */
export const DeretHuruf: React.FC<{buka: number[]; atas?: number}> = ({buka, atas = ZONA.atas + 6}) => {
  const t = useDetik();
  const aktif = buka.filter((b) => t >= b).length - 1;
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, top: atas, display: 'flex', gap: 18}}>
      {HURUF.map((h, i) => (
        <Kotak key={i} huruf={h} ukuran={104} isi={i <= aktif ? 'kuning' : 'putih'} style={{transform: i === aktif ? `translateY(-6px) scale(${1.14 * (0.9 + 0.1 * hentak(t - buka[i]))})` : undefined}} />
      ))}
    </div>
  );
};

/** JOS memanjang menjadi JOSJIS: tiga kotak kedua meluncur keluar dari balik tiga kotak pertama. */
export const JosMemanjang: React.FC<{mulai: number; panjang: number; atas: number}> = ({mulai, panjang, atas}) => {
  const t = useDetik();
  const p = Math.min(1.06, pop(t, panjang, 150, 13));
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, top: atas}}>
      {[3, 4, 5, 0, 1, 2].map((i) => {
        const ekor = i > 2;
        const kolom = ekor ? i - 3 + 3 * p : i;
        return (
          <Kotak key={i} huruf={HURUF[i]} ukuran={118} isi={ekor ? 'putih' : 'kuning'}
            style={{position: 'absolute', left: kolom * 132, top: 0, opacity: ekor && t < panjang ? 0 : 1, transform: `scale(${ekor ? 1 : pop(t, mulai + i * 0.07)})`}} />
        );
      })}
    </div>
  );
};

/** Bilah kepanjangan yang menggantung di bawah tiap huruf copot lalu jatuh: hurufnya tidak punya kepanjangan. */
export const BilahJatuh: React.FC<{mulai: number; atas: number}> = ({mulai, atas}) => {
  const t = useDetik();
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, top: atas}}>
      {HURUF.map((h, i) => {
        const d = Math.max(0, t - mulai - 0.35 - i * 0.07);
        return (
          <React.Fragment key={i}>
            <div style={{position: 'absolute', left: i * 132 + 34, top: 96, width: 50, height: 250, boxSizing: 'border-box', background: warna('putih'), border: tepi(6), borderRadius: sudut(14), transform: `translateY(${d * d * 2600}px) rotate(${(i % 2 ? 1 : -1) * d * 70}deg)`}} />
            <Kotak huruf={h} ukuran={118} isi="kuning" style={{position: 'absolute', left: i * 132, top: 0, transform: `rotate(${goyang(t, 3, 1.3, i * 0.2)}deg)`}} />
          </React.Fragment>
        );
      })}
    </div>
  );
};

// ---------------------------------------------------------------- jemuran
export type Jemuran = 'kosong' | 'papan' | 'kaos' | 'celana' | 'handuk';
const SLOT = [190, 420, 650, 880];

/** Satu cucian; (0,0) = titik yang dijepit. */
export const Cucian: React.FC<{jenis: Jemuran}> = ({jenis}) => {
  switch (jenis) {
    case 'kaos':
      return (
        <>
          <path d="M-45 0 Q0 30 45 0 L98 34 L74 84 L52 68 V186 H-52 V68 L-74 84 L-98 34 Z" fill={WARNA.putih} {...garisSvg(8)} />
          <path d="M-52 104 H52 M-52 136 H52" fill="none" {...garisSvg(8)} stroke={WARNA.unguMuda} />
        </>
      );
    case 'celana':
      return <path d="M-52 0 H52 L64 190 H14 L0 76 L-14 190 H-64 Z" fill={WARNA.unguMuda} {...garisSvg(8)} />;
    case 'handuk':
      return (
        <>
          <path d="M-66 0 H66 V176 H-66 Z" fill={WARNA.krem} {...garisSvg(8)} />
          <path d="M-66 132 H66" fill="none" {...garisSvg(14)} stroke={WARNA.merah} />
        </>
      );
    default:
      return null;
  }
};

const Jepit: React.FC = () => (
  <>
    <path d="M-15 -34 H-3 V38 H-13 Z M15 -34 H3 V38 H13 Z" fill={WARNA.kuning} {...garisSvg(6)} />
    <path d="M-15 -4 H15" fill="none" {...garisSvg(6)} />
  </>
);

/** Jepitan lepas (dipegang Euis di penutup). */
export const JepitBebas: React.FC<{x: number; y: number; ukuran: number}> = ({x, y, ukuran}) => {
  const t = useDetik();
  return (
    <svg viewBox="-50 -50 100 100" style={{position: 'absolute', left: x - ukuran / 2, top: y - ukuran / 2, width: ukuran, height: ukuran, overflow: 'visible', transform: `rotate(${goyang(t, 16, 2.4)}deg)`}}>
      <Jepit />
    </svg>
  );
};

/** Tali jemuran selebar layar dengan empat jepitan. Papan nama pemiliknya bergantung di talinya. */
export const Tali: React.FC<{isi: Jemuran[]; y: number; lendut?: number; ayun?: number; papanBesar?: number; bidik?: number}> = ({
  isi, y, lendut = 46, ayun = 4, papanBesar = 1, bidik,
}) => {
  const t = useDetik();
  const di = (x: number) => y + lendut * 4 * (x / 1080) * (1 - x / 1080);
  const target = bidik === undefined ? 0 : masuk(t, bidik, 0.22);
  return (
    <AbsoluteFill>
      <svg viewBox="0 0 1080 1920" width={1080} height={1920} style={{position: 'absolute', overflow: 'visible'}}>
        <path d={`M-40 ${y - 8} Q540 ${y + lendut * 2} 1120 ${y - 8}`} fill="none" {...garisSvg(12)} />
        {SLOT.map((x, i) => (
          <g key={x} transform={`translate(${x} ${di(x)}) rotate(${goyang(t, ayun, 0.7, i * 0.23)})`}>
            {isi[i] === 'papan' ? (
              <g transform={`scale(${papanBesar})`}>
                <path d="M-50 0 V34 M50 0 V34" fill="none" {...garisSvg(7)} />
                <rect x={-86} y={30} width={172} height={92} rx={14} fill={WARNA.kuning} {...garisSvg(8)} />
                <text x={0} y={102} textAnchor="middle" fontFamily={FONT_JUDUL} fontSize={72} fill={TINTA}>EUIS</text>
              </g>
            ) : (
              <>
                <Cucian jenis={isi[i] ?? 'kosong'} />
                <Jepit />
              </>
            )}
          </g>
        ))}
        {target > 0 ? (
          <g transform={`translate(${SLOT[3]} ${di(SLOT[3]) + 92}) scale(${2.2 - 1.2 * target}) rotate(${(1 - target) * 90})`} opacity={target}>
            <circle r={118} fill="none" {...garisSvg(30)} />
            <circle r={118} fill="none" {...garisSvg(14)} stroke={WARNA.merah} />
            <path d="M-150 0 H-70 M150 0 H70 M0 -150 V-70 M0 150 V70" fill="none" {...garisSvg(30)} />
            <path d="M-150 0 H-70 M150 0 H70 M0 -150 V-70 M0 150 V70" fill="none" {...garisSvg(14)} stroke={WARNA.merah} />
          </g>
        ) : null}
      </svg>
    </AbsoluteFill>
  );
};

/** Ember terbalik untuk panggung Ujang; `y` = lantai, alasnya setinggi 170 px. */
export const Ember: React.FC<{x: number; y: number}> = ({x, y}) => (
  <svg viewBox="-200 -170 400 180" width={400} height={180} style={{position: 'absolute', left: x - 200, top: y - 170, overflow: 'visible'}}>
    <path d="M-130 -160 H130 L172 -22 H-172 Z" fill={WARNA.hijau} {...garisSvg(10)} />
    <rect x={-188} y={-30} width={376} height={32} rx={14} fill={WARNA.hijau} {...garisSvg(10)} />
    <path d="M-96 -128 L-118 -56" fill="none" {...garisSvg(14)} stroke={WARNA.putih} />
  </svg>
);
