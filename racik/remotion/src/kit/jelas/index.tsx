// Gambar penjelas: memperlihatkan cara kerja, sebab-akibat, perbandingan, dan urutan waktu. Semua waktu detik absolut, jadi
// tiap bagian bisa dipicu `waktuKata` tepat saat disebut. Isi `gambar` digambar di pusat (0,0), kira-kira 200 × 200.
import React, {useId} from 'react';
import {useDetik} from '../data';
import {lerp, masuk, pop} from '../gerak';
import {LEBAR_ZONA, ZONA} from '../resep/zona';
import {FONT_ISI, FONT_JUDUL, NamaWarna, WARNA, garisSvg, warna} from '../tema';

type Warna = NamaWarna | string;
const kelihatan = (t: number, mulai: number, sampai: number) => t >= mulai && t < sampai;
const pudar = (t: number, sampai: number) => 1 - masuk(t, sampai - 0.25, 0.25);
const TENGAH = ZONA.kiri + LEBAR_ZONA / 2;
const Kanvas: React.FC<{opasitas?: number; children: React.ReactNode}> = ({opasitas = 1, children}) => (
  <svg viewBox="0 0 1080 1920" style={{position: 'absolute', inset: 0, opacity: opasitas, overflow: 'visible'}}>{children}</svg>
);
const isiTeks = (ukuran: number): React.CSSProperties => ({fontFamily: FONT_ISI, fontWeight: 800, fontSize: ukuran, lineHeight: 1.08, color: WARNA.tinta});

/** Kaca pembesar: membuka bagian dalam benda atau tubuh. `dari` = titik di benda yang dibesarkan. Isi memakai koordinat −100..100. */
export const Belah: React.FC<{
  mulai: number; sampai: number; dari: [number, number]; x?: number; y?: number; r?: number; label?: string; latar?: Warna; children: React.ReactNode;
}> = ({mulai, sampai, dari, x = TENGAH, y = 700, r = 330, label, latar = 'krem', children}) => {
  const t = useDetik();
  const id = useId();
  if (!kelihatan(t, mulai, sampai)) return null;
  const p = pop(t, mulai, 120, 14), cx = lerp(dari[0], x, Math.min(1, p)), cy = lerp(dari[1], y, Math.min(1, p)), jari = Math.max(1, r * p);
  // dua garis singgung dari titik asal ke lingkaran: jelas bagian mana yang sedang dibesarkan
  const arah = Math.atan2(cy - dari[1], cx - dari[0]) + Math.PI / 2;
  const tepi = [1, -1].map((s) => [cx + Math.cos(arah) * jari * s, cy + Math.sin(arah) * jari * s]);
  return (
    <>
      <Kanvas opasitas={pudar(t, sampai)}>
        <clipPath id={id}><circle r={jari} /></clipPath>
        <path d={`M${tepi[0]} L${dari} L${tepi[1]}`} fill={WARNA.putih} fillOpacity={0.3} {...garisSvg(6)} />
        <circle cx={dari[0]} cy={dari[1]} r={22 + Math.sin(t * 6) * 4} fill="none" {...garisSvg(8)} />
        <g transform={`translate(${cx} ${cy})`}>
          <circle r={jari} fill={warna(latar)} />
          <g clipPath={`url(#${id})`}><g transform={`scale(${jari / 100})`}>{children}</g></g>
          <circle r={jari} fill="none" {...garisSvg(14)} />
        </g>
      </Kanvas>
      {label ? (
        <div style={{position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: y + r + 28, textAlign: 'center', opacity: masuk(t, mulai + 0.3) * pudar(t, sampai)}}>
          <span style={{...isiTeks(68), background: WARNA.putih, border: `6px solid ${WARNA.tinta}`, borderRadius: 24, padding: '8px 28px', display: 'inline-block'}}>{label}</span>
        </div>
      ) : null}
    </>
  );
};

export type LangkahAlur = {teks: string; mulai: number; gambar?: React.ReactNode; warna?: Warna};
/** Sebab ke akibat: kotak menurun, panah tumbuh menuju kotak berikutnya saat gilirannya. Paling banyak 4 kotak. */
export const Alur: React.FC<{langkah: LangkahAlur[]; sampai: number; atas?: number; tinggi?: number}> = ({langkah, sampai, atas = ZONA.atas + 20, tinggi = 190}) => {
  const t = useDetik();
  const jarak = 76;
  return (
    <>
      <Kanvas opasitas={pudar(t, sampai)}>
        {t < sampai && langkah.slice(1).map((l, i) => {
          const y = atas + (i + 1) * tinggi + i * jarak, p = masuk(t, l.mulai - 0.3, 0.3);
          if (p <= 0) return null;
          const ujung = y + 8 + (jarak - 18) * p;
          return <path key={i} d={`M${TENGAH} ${y + 8} V${ujung} M${TENGAH - 24} ${ujung - 24} L${TENGAH} ${ujung} L${TENGAH + 24} ${ujung - 24}`} fill="none" {...garisSvg(14)} />;
        })}
      </Kanvas>
      {langkah.map((l, i) => {
        if (!kelihatan(t, l.mulai, sampai)) return null;
        const p = pop(t, l.mulai), aktif = i === langkah.length - 1 || t < langkah[i + 1].mulai;
        return (
          <div key={i} style={{
            position: 'absolute', left: ZONA.kiri, width: LEBAR_ZONA, top: atas + i * (tinggi + jarak), height: tinggi, boxSizing: 'border-box', display: 'flex',
            alignItems: 'center', gap: 24, padding: '0 28px', borderRadius: 30, border: `7px solid ${WARNA.tinta}`, background: aktif ? warna(l.warna ?? 'kuning') : WARNA.putih,
            opacity: Math.min(1, p) * pudar(t, sampai), transform: `scale(${0.7 + 0.3 * p})`,
          }}>
            {l.gambar ? <svg viewBox="-100 -100 200 200" style={{flex: `0 0 ${tinggi - 40}px`, height: tinggi - 40, overflow: 'visible'}}>{l.gambar}</svg> : null}
            <div style={isiTeks(66)}>{l.teks}</div>
          </div>
        );
      })}
    </>
  );
};

export type SisiBanding = {label: string; nilai: number; warna?: Warna; gambar?: React.ReactNode; teks?: string};
/** Dua sisi yang ukurannya tumbuh dari nol. `nilai` hanya perbandingan tinggi; angka tampil hanya bila `teks` diisi dari naskah. */
export const Banding: React.FC<{kiri: SisiBanding; kanan: SisiBanding; mulai: number; mulaiKanan?: number; sampai: number; dasar?: number; tinggi?: number}> =
  ({kiri, kanan, mulai, mulaiKanan = mulai + 0.6, sampai, dasar = 1130, tinggi = 560}) => {
    const t = useDetik();
    if (!kelihatan(t, mulai, sampai)) return null;
    const besar = Math.max(kiri.nilai, kanan.nilai, 1e-6), lebar = 270;
    return (
      <div style={{position: 'absolute', inset: 0, opacity: pudar(t, sampai)}}>
        <Kanvas>
          <path d={`M${ZONA.kiri} ${dasar} H${ZONA.kanan}`} {...garisSvg(12)} />
          {[kiri, kanan].map((s, i) => {
            const cx = i ? ZONA.kanan - 190 : ZONA.kiri + 190, h = Math.max(0, (tinggi * s.nilai / besar) * pop(t, i ? mulaiKanan : mulai, 90, 14));
            return (
              <g key={i}>
                <rect x={cx - lebar / 2} y={dasar - h} width={lebar} height={h} rx={Math.min(24, h / 2)} fill={warna(s.warna ?? (i ? 'merah' : 'hijau'))} {...garisSvg(9)} />
                {s.gambar && t >= (i ? mulaiKanan : mulai) ? <g transform={`translate(${cx} ${dasar - h - 112})`}>{s.gambar}</g> : null}
              </g>
            );
          })}
        </Kanvas>
        {[kiri, kanan].map((s, i) => {
          const p = masuk(t, i ? mulaiKanan : mulai);
          return (
            <div key={i} style={{position: 'absolute', left: (i ? ZONA.kanan - 380 : ZONA.kiri), width: 380, top: dasar + 18, textAlign: 'center', opacity: p, ...isiTeks(60)}}>
              {s.teks ? <div style={{fontFamily: FONT_JUDUL, fontWeight: 400, fontSize: 84}}>{s.teks}</div> : null}
              {s.label}
            </div>
          );
        })}
      </div>
    );
  };

export type TitikWaktu = {label: string; teks: string; mulai: number; gambar?: React.ReactNode};
/** Garis waktu menurun: penunjuk berjalan ke titik berikutnya saat disebut. `label` = zaman atau tahun dari naskah. */
export const GarisWaktu: React.FC<{titik: TitikWaktu[]; sampai: number; atas?: number; jarak?: number}> = ({titik, sampai, atas = ZONA.atas + 90, jarak = 240}) => {
  const t = useDetik();
  if (!titik.length || !kelihatan(t, titik[0].mulai, sampai)) return null;
  const x = ZONA.kiri + 50;
  const maju = titik.slice(1).reduce((a, k) => a + masuk(t, k.mulai - 0.45, 0.45), 0), y = atas + maju * jarak;
  return (
    <div style={{position: 'absolute', inset: 0, opacity: pudar(t, sampai)}}>
      <Kanvas>
        <path d={`M${x} ${atas} V${y}`} {...garisSvg(16)} />
        {titik.map((k, i) => <circle key={i} cx={x} cy={atas + i * jarak} r={26 * Math.min(1.2, pop(t, k.mulai))} fill={WARNA.kuning} {...garisSvg(9)} />)}
        <circle cx={x} cy={y} r={15 + Math.sin(t * 7) * 3} fill={WARNA.merah} />
      </Kanvas>
      {titik.map((k, i) => {
        const p = masuk(t, k.mulai);
        return p <= 0 ? null : (
          <div key={i} style={{position: 'absolute', left: x + 62, width: ZONA.kanan - x - 62, top: atas + i * jarak - 60, display: 'flex', alignItems: 'center', gap: 20, opacity: p, transform: `translateX(${(1 - p) * 70}px)`}}>
            <div style={{flex: 1}}>
              <div style={{fontFamily: FONT_JUDUL, fontSize: 72, lineHeight: 1.05, color: WARNA.tinta}}>{k.label}</div>
              <div style={isiTeks(56)}>{k.teks}</div>
            </div>
            {k.gambar ? <svg viewBox="-100 -100 200 200" style={{flex: '0 0 170px', height: 170, overflow: 'visible'}}>{k.gambar}</svg> : null}
          </div>
        );
      })}
    </div>
  );
};
