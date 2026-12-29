// Euis Cape versi 3D: mata panda, cepol berantakan, mug raksasa yang tidak pernah lepas.
import React from 'react';
import * as THREE from 'three';
import {useDetik} from '../../kit/data';
import {goyang, lerp} from '../../kit/gerak';
import {WAJAH_EUIS, mugDi} from '../../kit/sakedap/Euis';
import {AksiSakedap, Titik, Urut, campurTitik, campurWajah, diUrut, langkah, lentur, tangan, tekuk, useMulut} from '../../kit/sakedap/rangka';
import type {V3} from '../dasar';
import {Gembul, Isi, Kaki3D, Lengan3D, Letak3D, Proporsi, PropsTokoh3D, Tabung, Vinil, Wadah3D, Wajah3D, majuTangan, mukaGembul, u, ukurProporsi, useGeo, v} from './alat';

const KULIT = '#F7C39C', BAJU = '#8E6FD8', CELANA = '#4B4F78', RAMBUT = '#5A3046', MUG = '#FF4530';
const MUKA = mukaGembul(0.246, 0.268, 0.232);
const LETAK: Letak3D = {mata: [0.112, 0.02], rx: 0.084, ry: 0.076, kelopak: '#D99A82', alis: 0.128, panjangAlis: 0.13, tebalAlis: 0.026, warnaAlis: RAMBUT, mulut: [0, -0.15]};

const Mug: React.FC<{posisi: V3; miring: number; t: number; fase: number}> = ({posisi, miring, t, fase}) => {
  const badan = useGeo(() => new THREE.LatheGeometry([[0, -0.13], [0.12, -0.13], [0.15, -0.115], [0.156, -0.08], [0.156, 0.12], [0.15, 0.13], [0.142, 0.122], [0.14, 0.08]].map(([x, y]) => new THREE.Vector2(x, y)), 56), []);
  return (
    <group position={posisi} rotation={[miring * 1.6, 0, miring]}>
      <Isi geo={badan} warna={MUG} bahan="keramik" duaSisi />
      <mesh position={[0, 0.098, 0]} rotation={[-Math.PI / 2, 0, 0]}><circleGeometry args={[0.141, 48]} /><meshPhysicalMaterial color="#4a2415" roughness={0.12} clearcoat={1} /></mesh>
      <mesh position={[0.17, 0, 0]} castShadow><torusGeometry args={[0.07, 0.02, 18, 40]} /><Vinil warna={MUG} bahan="keramik" /></mesh>
      {[-0.05, 0.04].map((x, i) => {
        const n = (t * 0.45 + i * 0.5 + fase) % 1;
        const g = (k: number) => Math.sin((n * 1.4 + k) * Math.PI * 2) * 0.022;
        return (
          <mesh key={x} geometry={undefined} position={[x, 0.15 + n * 0.09, 0]}>
            <tubeGeometry args={[new THREE.CatmullRomCurve3([new THREE.Vector3(g(0), 0, 0), new THREE.Vector3(g(0.25), 0.04, 0), new THREE.Vector3(g(0.5), 0.08, 0), new THREE.Vector3(g(0.75), 0.12, 0)]), 16, 0.009, 8, false]} />
            <meshBasicMaterial color="#ffffff" transparent opacity={0.4 * Math.sin(n * Math.PI) * (1 - Math.min(1, Math.abs(miring) / 0.28))} depthWrite={false} />
          </mesh>
        );
      })}
    </group>
  );
};

export const Euis3D: React.FC<PropsTokoh3D & {aksi?: Urut<AksiSakedap>; proporsi?: Proporsi}> = ({posisi, hadap, skala, ekspresi = 'biasa', aksi = 'diam', bicara, lirik = [0, 0.1], fase = 0.4, proporsi = 'gembul'}) => {
  const ukur = ukurProporsi(proporsi, 1.165, 0.268);
  const t = useDetik();
  const suara = useMulut(t, 'euis', bicara);
  const e = diUrut(ekspresi, t), a = diUrut(aksi, t, 0.24);
  const w = campurWajah(WAJAH_EUIS[e.dari], WAJAH_EUIS[e.ke], e.p);
  // tangan kanan layar sibuk dengan mug, jadi semua isyarat dikerjakan tangan kiri layar (dicerminkan)
  const cermin = (k: AksiSakedap) => k === 'lambai' || k === 'tunjuk' || k === 'jempol' || (k === 'diam' && suara > 0);
  const kiri = (k: AksiSakedap): Titik => { const [l, r] = tangan(k, t, fase, suara); return cermin(k) ? [1080 - r[0], r[1]] : k === 'minum' ? [410, 960] : l; };
  const maju = (k: AksiSakedap) => (k === 'minum' ? 0.36 : majuTangan(k, t, fase, suara)[cermin(k) ? 1 : 0]);
  const jalan = lerp(a.dari === 'jalan' ? 1 : 0, a.ke === 'jalan' ? 1 : 0, a.p);
  const [kl, kr] = langkah(jalan, t, fase);
  const ayun = goyang(t, 0.12, 1.6, fase + 0.25) * jalan;
  const lemas = lerp(e.dari === 'capek' ? 1 : 0, e.ke === 'capek' ? 1 : 0, e.p);
  const napas = -goyang(t, 0.006, 0.3, fase) - lemas * 0.024;
  const mug = campurTitik(mugDi(a.dari, t, fase), mugDi(a.ke, t, fase), a.p);
  const minum = lerp(a.dari === 'minum' ? 1 : 0, a.ke === 'minum' ? 1 : 0, a.p);
  const zMug = lerp(0.3, 0.4, minum);
  return (
    <Wadah3D posisi={posisi} hadap={hadap} skala={skala} tegak={lentur(t, e.sejak)} naik={jalan * Math.abs(goyang(t, 0.012, 1.6, fase))}>
      <Kaki3D x={-0.095} dari={0.42 + ukur.naik} celana={{warna: CELANA, sampai: 0.13, jari: 0.078}} kulit={KULIT} sandal={{alas: '#FF8FB1', tali: '#ffffff'}} ayun={-ayun} angkat={kl / 1000} />
      <Kaki3D x={0.095} dari={0.42 + ukur.naik} celana={{warna: CELANA, sampai: 0.13, jari: 0.078}} kulit={KULIT} sandal={{alas: '#FF8FB1', tali: '#ffffff'}} ayun={ayun} angkat={kr / 1000} />
      <group position={[0, napas + ukur.naik, 0]}>
        <Gembul r={[0.225, 0.29, 0.165]} n={2.8} warna={BAJU} bahan="kain" posisi={[0, 0.6, 0]} />
        {/* tudung jaket di tengkuk dan talinya */}
        <Tabung titik={[[-0.13, 0.86, 0.09], [-0.17, 0.89, -0.06], [0, 0.9, -0.15], [0.17, 0.89, -0.06], [0.13, 0.86, 0.09]]} jari={[0.045, 0.06, 0.07, 0.06, 0.045]} warna="#7A5CC6" bahan="kain" ruas={40} />
        {[-1, 1].map((s) => <Tabung key={s} titik={[[s * 0.05, 0.84, 0.13], [s * 0.056, 0.77, 0.165], [s * 0.05 + goyang(t, 0.005, 0.6, fase), 0.7, 0.178]]} jari={[0.008]} warna="#ffffff" bahan="kain" />)}
        <group position={[0, ukur.y - lemas * 0.012, 0.01]} scale={ukur.kepala} rotation={[lemas * 0.14, 0, -(goyang(t, 0.02, 0.35, fase) + suara * 0.035 + lemas * 0.07)]}>
          <Gembul r={[0.3, 0.41, 0.15]} n={2.5} warna={RAMBUT} bahan="rambut" posisi={[0, -0.1, -0.13]} />
          <Gembul r={[0.246, 0.268, 0.232]} warna={KULIT} bahan="kulit" />
          <Gembul r={[0.27, 0.29, 0.262]} sudut={1.42} warna={RAMBUT} bahan="rambut" posisi={[0, 0.03, -0.022]} rotasi={[-0.34, 0, 0]} duaSisi />
          {/* poni belah samping dan juntaian di kedua pipi */}
          <Tabung titik={[[0.1, 0.27, 0.13], [-0.05, 0.215, 0.215], [-0.19, 0.13, 0.17], [-0.245, 0.03, 0.09]]} jari={[0.045, 0.06, 0.05, 0.02]} warna={RAMBUT} bahan="rambut" />
          <Tabung titik={[[0.08, 0.27, 0.13], [0.16, 0.2, 0.18], [0.23, 0.11, 0.13], [0.25, 0.02, 0.09]]} jari={[0.04, 0.052, 0.042, 0.018]} warna={RAMBUT} bahan="rambut" />
          {[-1, 1].map((s) => <Tabung key={s} titik={[[s * 0.245, 0.09, 0.05], [s * 0.272, -0.1, 0.06], [s * 0.262, -0.29, 0.07], [s * 0.235, -0.41, 0.09]]} jari={[0.045, 0.055, 0.048, 0.012]} warna={RAMBUT} bahan="rambut" />)}
          <group position={[0.015, 0.29, -0.03]} rotation={[0, 0, -goyang(t, 0.05 + suara * 0.06, 0.7, fase)]}>
            <Gembul r={[0.108, 0.1, 0.102]} n={2.1} warna={RAMBUT} bahan="rambut" posisi={[0, 0.095, 0]} />
            <Tabung titik={[[-0.105, 0.09, 0.02], [-0.04, 0.135, 0.088], [0.05, 0.12, 0.088], [0.105, 0.07, 0.02]]} jari={[0.018, 0.026, 0.026, 0.018]} warna="#74435A" bahan="rambut" />
            <mesh position={[0, 0.01, 0]} rotation={[Math.PI / 2, 0, 0]}><torusGeometry args={[0.068, 0.018, 12, 32]} /><Vinil warna="#FFC91F" /></mesh>
            <Tabung titik={[[-0.08, 0.14, 0], [-0.16, 0.2, 0.01], [-0.16, 0.275, 0.02]]} jari={[0.01, 0.007, 0.003]} warna={RAMBUT} bahan="rambut" />
            <Tabung titik={[[0.085, 0.13, 0], [0.17, 0.17, 0.01], [0.2, 0.25, 0.02]]} jari={[0.01, 0.007, 0.003]} warna={RAMBUT} bahan="rambut" />
          </group>
          {[-1, 1].map((s) => <Gembul key={s} r={[0.09, 0.062, 0.05]} n={2} warna="#A67CB8" bahan="kulit" bayangan={false} posisi={[s * 0.112, -0.045, MUKA(0.112, -0.045) - 0.034]} />)}
          <Gembul r={[0.022, 0.02, 0.025]} n={2.1} warna="#EDA981" bahan="kulit" posisi={[0, -0.055, 0.236]} />
          <Wajah3D l={LETAK} w={w} muka={MUKA} t={t} fase={fase} suara={suara} lirik={lirik} />
        </group>
        <Lengan3D bahu={[720, 1000]} tangan={[mug[0] + 165, mug[1] + 15]} maju={zMug + 0.02} sisi={-1} lengan={BAJU} kulit={KULIT} panjang />
        <Mug posisi={[u(mug[0]), v(mug[1]), zMug]} miring={minum * 0.28} t={t} fase={fase} />
        <Lengan3D bahu={[360, 1000]} tangan={campurTitik(kiri(a.dari), kiri(a.ke), a.p)} maju={lerp(maju(a.dari), maju(a.ke), a.p)} telapak={lerp(a.dari === 'tepok' ? 1 : 0, a.ke === 'tepok' ? 1 : 0, a.p)} sisi={tekuk(a)} lengan={BAJU} kulit={KULIT} panjang jempol={a.ke === 'jempol' && a.p > 0.6} telunjuk={a.ke === 'tunjuk' && a.p > 0.5} />
      </group>
    </Wadah3D>
  );
};
