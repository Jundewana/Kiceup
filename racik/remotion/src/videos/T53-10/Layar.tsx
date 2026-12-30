// Lapisan layar T53-10: balon dialog, menu pilihan "Jujur / Gengsi" dengan kursor, tiga batang keadaan, dan pemberitahuan keahlian.
import React from 'react';
import {AbsoluteFill} from 'remotion';
import {FONT_ISI, FONT_JUDUL, LEBAR_ZONA, TINTA, WARNA, ZONA, bayang, lerp, masuk, pop, sudut, useDetik} from '../../kit';

export const Balon: React.FC<{teks: string; siapa: 'ujang' | 'euis'; mulai: number; sampai: number; /** 0..1 letak ekor; null = suara dari luar bingkai. */ ekor?: number | null}> = ({teks, siapa, mulai, sampai, ekor = null}) => {
  const t = useDetik();
  if (t < mulai || t >= sampai) return null;
  const p = mulai <= 0 ? 1 : 0.6 + 0.4 * pop(t, mulai - 0.04, 260, 12);
  const kertas = siapa === 'euis' ? WARNA.kuning : WARNA.putih;
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: ZONA.atas + 16, display: 'flex', justifyContent: 'center', transform: `scale(${p})`}}>
      <div style={{position: 'relative', maxWidth: LEBAR_ZONA, boxSizing: 'border-box', background: kertas, borderRadius: sudut(48), boxShadow: bayang(16), padding: '18px 30px 24px', fontFamily: FONT_ISI, fontWeight: 800,
        fontSize: 72, lineHeight: 1.12, color: TINTA, textAlign: 'center', textWrap: 'balance'}}>
        {teks}
        {ekor === null ? null : <div style={{position: 'absolute', left: `calc(${12 + ekor * 76}% - 30px)`, bottom: -44, width: 60, height: 48, background: kertas, clipPath: `polygon(0 0, 100% 0, ${ekor * 100}% 100%)`}} />}
      </div>
    </div>
  );
};

const TINGGI = 104, JARAK = 18;
export type Pilihan = {mulai: number; klik: number; atas: [string, string]; bawah: [string, string]};
/** Dua pilihan jawaban. Kursor mendatangi yang atas, ragu, lalu selalu menekan yang bawah. */
export const Menu: React.FC<Pilihan> = ({mulai, klik, atas, bawah}) => {
  const t = useDetik();
  if (t < mulai || t > klik + 0.42) return null;
  const keluar = Math.max(0, (t - klik - 0.26) / 0.16), tekan = t >= klik ? Math.max(0, 1 - (t - klik) / 0.14) : 0;
  const datang = masuk(t, mulai + 0.16, 0.26), turun = masuk(t, klik - 0.32, 0.24);
  const top = ZONA.bawah - 2 * TINGGI - JARAK;
  const y = lerp(lerp(top + 330, top + 62, datang), top + TINGGI + JARAK + 62, turun), x = lerp(820, 780, datang) + 14 * turun;
  const dipilih = t >= klik - 0.1;
  return (
    <>
      {[atas, bawah].map(([label, isi], i) => {
        const p = pop(t, mulai + i * 0.07, 240, 15), gengsi = i === 1, terang = gengsi ? dipilih : !dipilih && datang > 0.9;
        return (
          <div key={i} style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, height: TINGGI, top: top + i * (TINGGI + JARAK), display: 'flex', alignItems: 'center', gap: 24, boxSizing: 'border-box', overflow: 'hidden',
            background: terang && gengsi ? WARNA.kuning : WARNA.putih, borderRadius: sudut(30), boxShadow: bayang(12), opacity: Math.min(1, p) * (1 - keluar), transform: `translateX(${(1 - p) * -160}px) scale(${gengsi ? 1 - 0.05 * tekan : 1})`}}>
            <div style={{flex: 'none', width: isi ? 224 : '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', background: gengsi ? WARNA.merah : '#0B8F52', color: '#ffffff', fontFamily: FONT_JUDUL, fontSize: 60, lineHeight: 1}}>{label}</div>
            {isi ? <div style={{fontFamily: FONT_ISI, fontWeight: 800, fontSize: 54, lineHeight: 1, color: TINTA, whiteSpace: 'nowrap'}}>{isi}</div> : null}
          </div>
        );
      })}
      <svg width={96} height={116} viewBox="0 0 48 58" style={{position: 'absolute', left: x, top: y, opacity: datang * (1 - keluar), transform: `scale(${1 - 0.16 * tekan})`, transformOrigin: '0 0', filter: 'drop-shadow(0 6px 5px rgba(40,20,60,.4))'}}>
        <path d="M3 3 L3 43 L13 34 L20 51 L29 47 L22 31 L36 30 Z" fill={TINTA} stroke="#ffffff" strokeWidth={4} strokeLinejoin="round" />
      </svg>
    </>
  );
};

/** Batang keadaan. `gengsi` dan `dompet` 0..1, `barang` = sisa barang di kamar. */
export const Batang: React.FC<{gengsi: number; dompet: number; barang: number; maks: number}> = ({gengsi, dompet, barang, maks}) => (
  <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: ZONA.bawah + 34, display: 'flex', gap: 22}}>
    {([['Gengsi', gengsi, WARNA.merah], ['Dompet', dompet, '#0B8F52'], ['Barang', barang / maks, WARNA.ungu]] as const).map(([nama, isi, warna]) => (
      <div key={nama} style={{flex: 1, minWidth: 0, background: WARNA.putih, borderRadius: sudut(26), boxShadow: bayang(10), padding: '10px 18px 18px', fontFamily: FONT_ISI, fontWeight: 800, fontSize: 48, lineHeight: 1.15, color: TINTA}}>
        {nama}
        <div style={{height: 24, marginTop: 6, borderRadius: 12, background: '#E6DFEF', overflow: 'hidden'}}><div style={{width: `${Math.max(0, Math.min(1, isi)) * 100}%`, height: '100%', borderRadius: 12, background: warna}} /></div>
      </div>
    ))}
  </div>
);

export const NaikTingkat: React.FC<{mulai: number; sampai: number}> = ({mulai, sampai}) => {
  const t = useDetik();
  if (t < mulai || t >= sampai) return null;
  const p = pop(t, mulai, 230, 13);
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: 330, display: 'flex', justifyContent: 'center', transform: `scale(${p})`}}>
      <div style={{background: WARNA.kuning, borderRadius: sudut(40), boxShadow: bayang(16), padding: '26px 46px 34px', textAlign: 'center', color: TINTA}}>
        <div style={{fontFamily: FONT_ISI, fontWeight: 800, fontSize: 58, lineHeight: 1.2}}>Keahlian naik!</div>
        <div style={{fontFamily: FONT_JUDUL, fontSize: 112, lineHeight: 1.1, color: '#D3261A', whiteSpace: 'nowrap'}}>GENGSI LEVEL 99</div>
      </div>
    </div>
  );
};

/** Langit di belakang maket. */
export const Langit: React.FC = () => <AbsoluteFill style={{background: 'linear-gradient(#6CC9F2, #BDEBFA 62%, #E9F8F4)'}} />;
