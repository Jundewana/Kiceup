// Lapisan layar gaya gim simulasi (resep gim-simulasi): balon, menu pilihan dengan kursor, batang keadaan, daftar syarat, dan panel pencapaian.
import React from 'react';
import {useDetik} from './data';
import {lerp, masuk, pop} from './gerak';
import {FONT_ISI, FONT_JUDUL, TINTA, WARNA, bayang, sudut} from './tema';
import {LEBAR_ZONA, ZONA} from './resep/zona';

export const BalonSim: React.FC<{teks: string; /** Warna kertasnya; bawaan putih. */ warna?: string; mulai: number; sampai: number; /** 0..1 letak ekor; null = suara dari luar bingkai. */ ekor?: number | null}> = ({teks, warna: kertas = WARNA.putih, mulai, sampai, ekor = null}) => {
  const t = useDetik();
  if (t < mulai || t >= sampai) return null;
  const p = mulai <= 0 ? 1 : 0.6 + 0.4 * pop(t, mulai - 0.04, 260, 12);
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
export type PilihanSim = {mulai: number; klik: number; atas: [string, string]; bawah: [string, string]};
/** Dua pilihan jawaban. Kursor mendatangi yang atas, ragu, lalu selalu menekan yang bawah. */
export const MenuPilihan: React.FC<PilihanSim> = ({mulai, klik, atas, bawah}) => {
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

/** Batang keadaan di bawah zona teks, paling banyak tiga. Isi 0..1. */
export const BatangKeadaan: React.FC<{isi: {nama: string; nilai: number; warna: string}[]}> = ({isi}) => (
  <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: ZONA.bawah + 34, display: 'flex', gap: 22}}>
    {isi.map(({nama, nilai, warna}) => (
      <div key={nama} style={{flex: 1, minWidth: 0, background: WARNA.putih, borderRadius: sudut(26), boxShadow: bayang(10), padding: '10px 18px 18px', fontFamily: FONT_ISI, fontWeight: 800, fontSize: 48, lineHeight: 1.15, color: TINTA, whiteSpace: 'nowrap'}}>
        {nama}
        <div style={{height: 24, marginTop: 6, borderRadius: 12, background: '#E6DFEF', overflow: 'hidden'}}><div style={{width: `${Math.max(0, Math.min(1, nilai)) * 100}%`, height: '100%', borderRadius: 12, background: warna}} /></div>
      </div>
    ))}
  </div>
);

/** Daftar syarat yang bertambah satu per satu, lalu dicentang satu per satu. Tepi bawahnya di batas bawah zona teks. */
export const DaftarSyarat: React.FC<{isi: {teks: string; mulai: number; /** Detik dicentang. */ centang?: number}[]; sampai?: number}> = ({isi, sampai = Infinity}) => {
  const t = useDetik();
  if (t >= sampai) return null;
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: ZONA.bawah - isi.length * 98 + 14, display: 'flex', flexDirection: 'column', gap: 14}}>
      {isi.map(({teks, mulai, centang = Infinity}) => {
        const p = pop(t, mulai, 240, 15), c = t >= centang ? pop(t, centang, 300, 11) : 0;
        return (
          <div key={teks} style={{height: 84, display: 'flex', alignItems: 'center', gap: 22, boxSizing: 'border-box', padding: '0 24px 0 14px', background: c > 0 ? WARNA.kuning : WARNA.putih, borderRadius: sudut(26), boxShadow: bayang(10), opacity: t < mulai ? 0 : Math.min(1, p),
            transform: `translateX(${(1 - p) * -140}px) scale(${1 + 0.05 * Math.max(0, 1 - Math.abs(t - centang - 0.08) / 0.14)})`, fontFamily: FONT_ISI, fontWeight: 800, fontSize: 52, lineHeight: 1, color: TINTA, whiteSpace: 'nowrap'}}>
            <svg width={58} height={58} viewBox="0 0 58 58" style={{flex: 'none', overflow: 'visible'}}>
              <rect x={5} y={5} width={48} height={48} rx={12} fill={c > 0 ? '#0B8F52' : '#EFEAF5'} stroke={TINTA} strokeWidth={5} />
              {c > 0 ? <path d="M15 30 L26 41 L46 13" fill="none" stroke="#ffffff" strokeWidth={9} strokeLinecap="round" strokeLinejoin="round" transform={`translate(29 29) scale(${c}) translate(-29 -29)`} /> : null}
            </svg>
            {teks}
          </div>
        );
      })}
    </div>
  );
};

/** Pengumuman gim di tengah atas: baris kecil lalu tulisan besar, mis. "Keahlian naik!" dan "GENGSI LEVEL 99". */
export const PanelPencapaian: React.FC<{kecil: string; besar: string; mulai: number; sampai: number}> = ({kecil, besar, mulai, sampai}) => {
  const t = useDetik();
  if (t < mulai || t >= sampai) return null;
  const p = pop(t, mulai, 230, 13);
  return (
    <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: 330, display: 'flex', justifyContent: 'center', transform: `scale(${p})`}}>
      <div style={{background: WARNA.kuning, borderRadius: sudut(40), boxShadow: bayang(16), padding: '26px 46px 34px', textAlign: 'center', color: TINTA}}>
        <div style={{fontFamily: FONT_ISI, fontWeight: 800, fontSize: 58, lineHeight: 1.2}}>{kecil}</div>
        <div style={{fontFamily: FONT_JUDUL, fontSize: 112, lineHeight: 1.1, color: '#D3261A', whiteSpace: 'nowrap'}}>{besar}</div>
      </div>
    </div>
  );
};
