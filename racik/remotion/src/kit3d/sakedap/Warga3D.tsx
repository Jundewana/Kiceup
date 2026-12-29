// Warga gang: figuran untuk keramaian ("semua orang di gang ini …"). Bukan tokoh: tanpa nama, tidak bicara, tidak menggantikan tokoh tetap.
import React from 'react';
import {useDetik} from '../../kit/data';
import {goyang, lerp} from '../../kit/gerak';
import {WAJAH_UJANG} from '../../kit/sakedap/Ujang';
import {AksiSakedap, Urut, campurTitik, campurWajah, diUrut, langkah, lentur, tangan, tekuk} from '../../kit/sakedap/rangka';
import {Gembul, Kaki3D, Lengan3D, Letak3D, PropsTokoh3D, Tabung, Wadah3D, Wajah3D, majuTangan, mukaGembul} from './alat';

/** Enam rupa warga; `rupa` boleh angka berapa pun (diulang). */
const RUPA = [
  {kulit: '#E8A878', baju: '#12B76A', celana: '#4B4F78', rambut: '#2A2030', gaya: 'cepak', tinggi: 0.98},
  {kulit: '#F5C8A2', baju: '#FFC91F', celana: '#A35A35', rambut: '#E9E4EC', gaya: 'sanggul', tinggi: 0.88},
  {kulit: '#C98A5C', baju: '#36AEEB', celana: '#2A1B3D', rambut: '#5B2EFF', gaya: 'topi', tinggi: 1.04},
  {kulit: '#F2B98C', baju: '#FF8FB1', celana: '#ffffff', rambut: '#3C8F6B', gaya: 'kerudung', tinggi: 0.95},
  {kulit: '#D99A6C', baju: '#ffffff', celana: '#2B4C9E', rambut: '#1B1226', gaya: 'peci', tinggi: 0.97},
  {kulit: '#F0B080', baju: '#A98BFF', celana: '#E8503A', rambut: '#6A3B22', gaya: 'kuncir', tinggi: 0.72},
] as const;
const MUKA = mukaGembul(0.25, 0.262, 0.235);

export const Warga3D: React.FC<Omit<PropsTokoh3D, 'bicara'> & {rupa?: number; aksi?: Urut<AksiSakedap>}> = ({rupa = 0, posisi, hadap, skala = 1, ekspresi = 'senang', aksi = 'diam', lirik = [0, 0], fase}) => {
  const t = useDetik();
  const r = RUPA[((rupa % RUPA.length) + RUPA.length) % RUPA.length];
  const f = fase ?? (rupa * 0.37) % 1;
  const e = diUrut(ekspresi, t), a = diUrut(aksi, t, 0.24);
  const w = campurWajah(WAJAH_UJANG[e.dari], WAJAH_UJANG[e.ke], e.p);
  const [l0, r0] = tangan(a.dari, t, f, 0), [l1, r1] = tangan(a.ke, t, f, 0), [m0, n0] = majuTangan(a.dari, t, f, 0), [m1, n1] = majuTangan(a.ke, t, f, 0);
  const jalan = lerp(a.dari === 'jalan' ? 1 : 0, a.ke === 'jalan' ? 1 : 0, a.p), [kl, kr] = langkah(jalan, t, f), ayun = goyang(t, 0.13, 1.6, f + 0.25) * jalan;
  const l: Letak3D = {mata: [0.108, 0.01], rx: 0.07, ry: 0.07, kelopak: r.kulit, alis: 0.115, panjangAlis: 0.12, tebalAlis: 0.026, warnaAlis: '#2A2030', mulut: [0, -0.125]};
  const sandal = {alas: r.celana, tali: r.baju};
  return (
    <Wadah3D posisi={posisi} hadap={hadap} skala={skala * r.tinggi} tegak={lentur(t, e.sejak)} naik={jalan * Math.abs(goyang(t, 0.016, 1.6, f))}>
      <Kaki3D x={-0.1} dari={0.42} celana={{warna: r.celana, sampai: 0.14, jari: 0.085}} kulit={r.kulit} sandal={sandal} ayun={-ayun} angkat={kl / 1000} />
      <Kaki3D x={0.1} dari={0.42} celana={{warna: r.celana, sampai: 0.14, jari: 0.085}} kulit={r.kulit} sandal={sandal} ayun={ayun} angkat={kr / 1000} />
      <Gembul r={[0.215, 0.27, 0.158]} n={2.8} warna={r.baju} bahan="kain" posisi={[0, 0.62, 0]} />
      <group position={[0, 1.12, 0.01]} rotation={[0, 0, goyang(t, 0.03, 0.5, f)]}>
        <Gembul r={[0.25, 0.262, 0.235]} warna={r.kulit} bahan="kulit" />
        {r.gaya === 'kerudung' ? <><Gembul r={[0.29, 0.31, 0.27]} sudut={1.75} warna={r.rambut} bahan="kain" posisi={[0, 0.02, -0.03]} rotasi={[-0.62, 0, 0]} duaSisi /><Gembul r={[0.27, 0.2, 0.22]} n={2.4} warna={r.rambut} bahan="kain" posisi={[0, -0.26, 0]} /></>
          : r.gaya === 'topi' ? <><Gembul r={[0.27, 0.27, 0.262]} sudut={1.35} warna={r.rambut} bahan="kain" posisi={[0, 0.05, 0]} rotasi={[-0.12, 0, 0]} duaSisi /><Gembul r={[0.19, 0.02, 0.15]} n={2.6} warna={r.rambut} bahan="kain" posisi={[0, 0.125, 0.3]} /></>
          : <Gembul r={[0.268, 0.28, 0.258]} sudut={1.42} warna={r.gaya === 'peci' ? '#2A2030' : r.rambut} bahan="rambut" posisi={[0, 0.03, -0.025]} rotasi={[-0.4, 0, 0]} duaSisi />}
        {r.gaya === 'peci' ? <mesh position={[0, 0.25, -0.01]} castShadow><cylinderGeometry args={[0.2, 0.225, 0.17, 40]} /><meshStandardMaterial color="#1B1226" roughness={0.9} /></mesh> : null}
        {r.gaya === 'sanggul' ? <><Gembul r={[0.12, 0.1, 0.11]} n={2.1} warna={r.rambut} bahan="rambut" posisi={[0, 0.33, -0.08]} />{[-1, 1].map((s) => <mesh key={s} position={[s * 0.108, 0.01, MUKA(0.108, 0.01) + 0.055]}><torusGeometry args={[0.075, 0.009, 10, 32]} /><meshStandardMaterial color="#3a2f55" /></mesh>)}</> : null}
        {r.gaya === 'kuncir' ? [-1, 1].map((s) => <Tabung key={s} titik={[[s * 0.22, 0.16, -0.05], [s * 0.36, 0.17, -0.05], [s * 0.4, 0.02, -0.04]]} jari={[0.045, 0.07, 0.015]} warna={r.rambut} bahan="rambut" />) : null}
        <Gembul r={[0.026, 0.024, 0.028]} n={2.1} warna={r.kulit} bahan="kulit" posisi={[0, -0.05, 0.24]} />
        <Wajah3D l={l} w={w} muka={MUKA} t={t} fase={f} suara={0} lirik={lirik} />
      </group>
      <Lengan3D bahu={[362, 1010]} tangan={campurTitik(l0, l1, a.p)} maju={lerp(m0, m1, a.p)} telapak={lerp(a.dari === 'tepok' ? 1 : 0, a.ke === 'tepok' ? 1 : 0, a.p)} sisi={1} lengan={r.baju} kulit={r.kulit} />
      <Lengan3D bahu={[718, 1010]} tangan={campurTitik(r0, r1, a.p)} maju={lerp(n0, n1, a.p)} sisi={-tekuk(a)} lengan={r.baju} kulit={r.kulit} jempol={a.ke === 'jempol' && a.p > 0.6} />
    </Wadah3D>
  );
};
