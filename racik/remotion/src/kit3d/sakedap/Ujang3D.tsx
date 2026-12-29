// Ujang Yakin versi 3D: jambul menjulang, sandal beda sebelah. Warna, ekspresi, dan geraknya sama dengan kit/sakedap/Ujang.
import React from 'react';
import {useDetik} from '../../kit/data';
import {goyang, lerp} from '../../kit/gerak';
import {WAJAH_UJANG} from '../../kit/sakedap/Ujang';
import {AksiSakedap, Urut, campurTitik, campurWajah, diUrut, langkah, lentur, tangan, tekuk, useMulut} from '../../kit/sakedap/rangka';
import {Gembul, Kaki3D, Lengan3D, Letak3D, Proporsi, PropsTokoh3D, Tabung, Wadah3D, Wajah3D, majuTangan, mukaGembul, ukurProporsi} from './alat';

const KULIT = '#F2AE7A', KAUS = '#FF4530', CELANA = '#2B4C9E', RAMBUT = '#33204E';
const MUKA = mukaGembul(0.262, 0.292, 0.245);
const LETAK: Letak3D = {mata: [0.118, 0.035], rx: 0.084, ry: 0.082, kelopak: '#E89C66', alis: 0.158, panjangAlis: 0.15, tebalAlis: 0.036, warnaAlis: RAMBUT, mulut: [0.008, -0.135]};

/** Jambul terbelah dua. `buka` 0 = utuh, 1 = saling menjauh. `kiri` dan `kanan` (dilihat penonton): miring tiap belah dalam radian,
 *  positif = menjauh dari pasangannya, negatif = mendekat. */
export type JambulPisah = {buka: number; kiri?: number; kanan?: number; /** Hanya satu belahan yang ada, disisir ke depan. */ hanya?: 'kiri' | 'kanan';
  /** Hanya saat utuh (`buka` 0): miring seluruh jambul (radian, positif = ke kanan layar) dan besarnya (1 = biasa). */ condong?: number; besar?: number};
/** Kostum untuk satu adegan (mis. foto studio). Tanpa ini Ujang memakai baju tetapnya. */
export type BusanaUjang = {kaus: string; celana: string; rompi?: string};

const Belah: React.FC<{s: -1 | 1; buka: number; miring: number}> = ({s, buka, miring}) => (
  <group position={[s * (0.02 + 0.045 * buka), 0, 0]} rotation={[0, 0, -s * (0.16 * buka + miring)]}>
    <Tabung titik={[[s * 0.02, 0.07, 0.17], [s * 0.1, 0.07, 0.165], [s * 0.19, 0.02, 0.12]]} jari={[0.06, 0.078, 0.05]} warna={RAMBUT} bahan="rambut" />
    <Tabung titik={[[s * 0.08, 0.02, 0.02], [s * 0.06, 0.19, 0.05], [s * 0.1, 0.33, 0.06], [s * 0.2, 0.35, 0.06], [s * 0.27, 0.27, 0.06], [s * 0.24, 0.21, 0.07]]} jari={[0.13, 0.115, 0.1, 0.085, 0.06, 0.03]} warna={RAMBUT} bahan="rambut" ruas={44} />
    <Tabung titik={[[s * 0.05, 0.13, 0.172], [s * 0.05, 0.25, 0.162], [s * 0.12, 0.35, 0.155]]} jari={[0.007, 0.012, 0.007]} warna="#8E63D6" bahan="rambut" />
  </group>
);

export const Ujang3D: React.FC<PropsTokoh3D & {aksi?: Urut<AksiSakedap>; jambulPisah?: JambulPisah; busana?: BusanaUjang; /** Kepala menunduk (positif) atau mendongak (negatif), radian. */ tunduk?: number; proporsi?: Proporsi}> = ({posisi, hadap, skala, ekspresi = 'biasa', aksi = 'diam', bicara, lirik = [0.2, 0], fase = 0, jambulPisah, busana, tunduk = 0, proporsi = 'gembul'}) => {
  const ukur = ukurProporsi(proporsi, 1.15, 0.292);
  const utuh = jambulPisah && !jambulPisah.hanya && jambulPisah.buka <= 0 ? jambulPisah : undefined;
  const t = useDetik();
  const kaus = busana?.kaus ?? KAUS, celana = busana?.celana ?? CELANA;
  const suara = useMulut(t, 'ujang', bicara);
  const e = diUrut(ekspresi, t), a = diUrut(aksi, t, 0.24);
  const w = campurWajah(WAJAH_UJANG[e.dari], WAJAH_UJANG[e.ke], e.p);
  const [l0, r0] = tangan(a.dari, t, fase, suara), [l1, r1] = tangan(a.ke, t, fase, suara);
  const [ml0, mr0] = majuTangan(a.dari, t, fase, suara), [ml1, mr1] = majuTangan(a.ke, t, fase, suara);
  const jalan = lerp(a.dari === 'jalan' ? 1 : 0, a.ke === 'jalan' ? 1 : 0, a.p);
  const [kl, kr] = langkah(jalan, t, fase);
  const ayun = goyang(t, 0.13, 1.6, fase + 0.25) * jalan;
  const lemas = lerp(e.dari === 'capek' ? 1 : 0, e.ke === 'capek' ? 1 : 0, e.p);
  const napas = -goyang(t, 0.005, 0.4, fase) - lemas * 0.026;
  const jambul = -(goyang(t, 0.03 + suara * 0.05, 0.9, fase) + lemas * 0.16 - (e.ke === 'kaget' ? 0.09 * e.p : 0));
  return (
    <Wadah3D posisi={posisi} hadap={hadap} skala={skala} tegak={lentur(t, e.sejak)} naik={jalan * Math.abs(goyang(t, 0.016, 1.6, fase))}>
      <Kaki3D x={-0.1} dari={0.42 + ukur.naik} celana={{warna: celana, sampai: 0.25 + ukur.naik * 0.5, jari: 0.092}} kulit={KULIT} sandal={{alas: '#ffffff', tali: '#12B76A'}} ayun={-ayun} angkat={kl / 1000} />
      <Kaki3D x={0.1} dari={0.42 + ukur.naik} celana={{warna: celana, sampai: 0.25 + ukur.naik * 0.5, jari: 0.092}} kulit={KULIT} sandal={{alas: '#FFC91F', tali: '#5B2EFF'}} ayun={ayun} angkat={kr / 1000} />
      <Gembul r={[0.19, 0.1, 0.135]} n={3} warna={celana} bahan="kain" posisi={[0, 0.42 + ukur.naik, 0]} />
      <group position={[0, napas + ukur.naik, 0]}>
        <Gembul r={[0.212, 0.245, 0.152]} n={2.9} warna={kaus} bahan="kain" posisi={[0, 0.645, 0]} />
        {busana?.rompi ? (
          <>
            <Gembul r={[0.219, 0.232, 0.162]} n={3.2} warna={busana.rompi} bahan="kain" posisi={[0, 0.625, 0]} />
            {[0.72, 0.62, 0.52].map((y) => <Gembul key={y} r={[0.014, 0.014, 0.008]} n={2.1} warna="#E8E3D4" posisi={[0.03, y, 0.162]} />)}
          </>
        ) : null}
        <Tabung titik={[[0, 0.82, 0], [0, 0.92, 0]]} jari={[0.082, 0.078]} warna="#DE9560" bahan="kulit" ruas={6} />
        <group position={[0, ukur.y - lemas * 0.014, 0.01]} scale={ukur.kepala} rotation={[lemas * 0.16 + suara * 0.03 + tunduk, 0, -(goyang(t, 0.024, 0.45, fase) + suara * 0.04)]}>
          <Gembul r={[0.262, 0.292, 0.245]} warna={KULIT} bahan="kulit" />
          {[-1, 1].map((s) => (
            <group key={s} position={[s * 0.262, -0.005, -0.01]} rotation={[0, s * 0.5, 0]}>
              <Gembul r={[0.036, 0.066, 0.05]} n={2.2} warna={KULIT} bahan="kulit" />
              <Gembul r={[0.02, 0.04, 0.03]} n={2.2} warna="#D9864F" bahan="kulit" posisi={[s * 0.016, 0, 0.02]} />
            </group>
          ))}
          {/* rambut: tempurung miring ke belakang, cambang, lalu jambul dua gulungan */}
          <Gembul r={[0.283, 0.3, 0.272]} sudut={1.5} warna={RAMBUT} bahan="rambut" posisi={[0, 0.045, -0.03]} rotasi={[-0.42, 0, 0]} duaSisi />
          {[-1, 1].map((s) => <Tabung key={s} titik={[[s * 0.238, 0.19, 0.08], [s * 0.262, 0.09, 0.07], [s * 0.262, 0.02, 0.06]]} jari={[0.04, 0.03, 0.012]} warna={RAMBUT} bahan="rambut" />)}
          <group position={[0, 0.2, 0]} rotation={[0, 0, jambul - (utuh?.condong ?? 0)]} scale={utuh?.besar ?? 1}>
            {jambulPisah?.hanya ? (
              <group position={[0, 0, -0.03]} rotation={[0, jambulPisah.hanya === 'kiri' ? 1.25 : -1.25, 0]}>
                <Belah s={jambulPisah.hanya === 'kiri' ? -1 : 1} buka={0} miring={(jambulPisah.hanya === 'kiri' ? jambulPisah.kiri : jambulPisah.kanan) ?? 0} />
              </group>
            ) : jambulPisah && jambulPisah.buka > 0 ? (
              <>
                <Belah s={-1} buka={jambulPisah.buka} miring={jambulPisah.kiri ?? 0} />
                <Belah s={1} buka={jambulPisah.buka} miring={jambulPisah.kanan ?? 0} />
              </>
            ) : (
              <>
                <Tabung titik={[[-0.2, 0.03, 0.12], [-0.1, 0.075, 0.17], [0.05, 0.08, 0.175], [0.2, 0.03, 0.12]]} jari={[0.06, 0.085, 0.085, 0.055]} warna={RAMBUT} bahan="rambut" />
                <Tabung titik={[[-0.15, 0.06, 0.02], [-0.16, 0.2, 0.05], [-0.04, 0.31, 0.07], [0.12, 0.31, 0.07], [0.24, 0.24, 0.06], [0.245, 0.17, 0.06]]} jari={[0.14, 0.14, 0.125, 0.11, 0.075, 0.03]} warna={RAMBUT} bahan="rambut" ruas={44} />
                <Tabung titik={[[0.12, 0.05, 0], [0.1, 0.17, 0.02], [0, 0.22, 0.05]]} jari={[0.15, 0.14, 0.1]} warna={RAMBUT} bahan="rambut" />
                <Tabung titik={[[-0.262, 0.17, 0.13], [-0.2, 0.31, 0.15], [-0.04, 0.4, 0.14]]} jari={[0.008, 0.013, 0.007]} warna="#8E63D6" bahan="rambut" />
                <Tabung titik={[[-0.13, 0.12, 0.19], [-0.08, 0.22, 0.19], [0.1, 0.29, 0.175]]} jari={[0.008, 0.013, 0.007]} warna="#8E63D6" bahan="rambut" />
              </>
            )}
          </group>
          <Gembul r={[0.034, 0.03, 0.036]} n={2.1} warna="#EA9A62" bahan="kulit" posisi={[0, -0.045, 0.252]} />
          <Wajah3D l={LETAK} w={w} muka={MUKA} t={t} fase={fase} suara={suara} lirik={lirik} />
        </group>
        <Lengan3D bahu={[358, 1010]} tangan={campurTitik(l0, l1, a.p)} maju={lerp(ml0, ml1, a.p)} telapak={lerp(a.dari === 'tepok' ? 1 : 0, a.ke === 'tepok' ? 1 : 0, a.p)} sisi={1} lengan={kaus} kulit={KULIT} />
        <Lengan3D bahu={[722, 1010]} tangan={campurTitik(r0, r1, a.p)} maju={lerp(mr0, mr1, a.p)} sisi={-tekuk(a)} lengan={kaus} kulit={KULIT} jempol={a.ke === 'jempol' && a.p > 0.6} telunjuk={a.ke === 'tunjuk' && a.p > 0.5} />
      </group>
    </Wadah3D>
  );
};
