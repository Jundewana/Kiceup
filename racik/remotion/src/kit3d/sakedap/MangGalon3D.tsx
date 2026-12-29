// Mang Galon versi 3D: galon bening berkumis. Airnya sungguhan bergelombang, tingginya mengikuti emosi.
import React from 'react';
import * as THREE from 'three';
import {useDetik} from '../../kit/data';
import {goyang, lerp} from '../../kit/gerak';
import {AIR_GALON, AksiGalon, WAJAH_GALON} from '../../kit/sakedap/MangGalon';
import {Urut, campurWajah, diUrut, lentur, useMulut} from '../../kit/sakedap/rangka';
import {Gembul, Letak3D, Mulut3D, PropsTokoh3D, Tabung, Vinil, Wadah3D, Wajah3D, useGeo} from './alat';

/** Jari-jari galon pada tiap tinggi: [jari, tinggi]; dihaluskan supaya bahunya tidak bersudut. */
const PROFIL: [number, number][] = [
  [0, 0], [0.33, 0], ...new THREE.SplineCurve(([[0.33, 0], [0.392, 0.022], [0.412, 0.08], [0.413, 0.29], [0.404, 0.33], [0.386, 0.355], [0.404, 0.38], [0.413, 0.42], [0.413, 0.6], [0.404, 0.64],
    [0.386, 0.665], [0.404, 0.69], [0.413, 0.73], [0.404, 0.83], [0.36, 0.93], [0.275, 1.0], [0.18, 1.035], [0.125, 1.06], [0.115, 1.09], [0.115, 1.13]] as const).map(([r, y]) => new THREE.Vector2(r, y)))
    .getPoints(110).slice(1).map((p): [number, number] => [p.x, p.y]),
];
const jariDi = (y: number): number => {
  for (let i = 1; i < PROFIL.length; i++) if (y <= PROFIL[i][1]) { const [a, b] = [PROFIL[i - 1], PROFIL[i]]; return b[1] === a[1] ? b[0] : lerp(a[0], b[0], (y - a[1]) / (b[1] - a[1])); }
  return 0.115;
};
const Y0 = 0.62;                                                      // pusat wajah di badan galon
const MUKA = (x: number) => Math.sqrt(Math.max(0.01, 0.412 ** 2 - x * x));
const LETAK: Letak3D = {mata: [0.135, 0.105], rx: 0.098, ry: 0.09, kelopak: '#49B4EA', alis: 0.245, panjangAlis: 0.17, tebalAlis: 0.042, warnaAlis: '#17101F', mulut: [0.01, -0.2]};

/** Badan air: dinding mengikuti galon, permukaan bergelombang dan ikut miring. */
const geoAir = (tinggi: (x: number, z: number) => number): THREE.BufferGeometry => {
  const S = 56, L = 26, R = 10, pos: number[] = [], idx: number[] = [];
  for (let i = 0; i <= L; i++) for (let j = 0; j < S; j++) {
    const a = (j / S) * Math.PI * 2, h = Math.max(0.05, tinggi(Math.cos(a) * 0.39, Math.sin(a) * 0.39));
    const y = 0.012 + (h - 0.012) * (i / L), r = Math.max(0, jariDi(y) - 0.014);
    pos.push(Math.cos(a) * r, y, Math.sin(a) * r);
  }
  for (let i = 0; i < L; i++) for (let j = 0; j < S; j++) { const a = i * S + j, b = i * S + ((j + 1) % S); idx.push(a, a + S, b, b, a + S, b + S); }
  const awal = pos.length / 3;
  for (let k = 0; k <= R; k++) for (let j = 0; j < S; j++) {
    const a = (j / S) * Math.PI * 2, tepi = Math.max(0.05, tinggi(Math.cos(a) * 0.39, Math.sin(a) * 0.39)), r = Math.max(0, jariDi(tepi) - 0.014) * (1 - k / R);
    const x = Math.cos(a) * r, z = Math.sin(a) * r;
    pos.push(x, k === 0 ? tepi : Math.max(0.05, tinggi(x, z)), z);
  }
  for (let k = 0; k < R; k++) for (let j = 0; j < S; j++) { const a = awal + k * S + j, b = awal + k * S + ((j + 1) % S); idx.push(a, a + S, b, b, a + S, b + S); }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
};

export const MangGalon3D: React.FC<PropsTokoh3D & {aksi?: Urut<AksiGalon>; /** Paksa tinggi air 0..1 (bawaan ikut ekspresi). */ air?: number}> = ({posisi, hadap, skala = 1, ekspresi = 'biasa', aksi = 'diam', bicara, lirik = [0.12, 0.15], fase = 0.2, air}) => {
  const t = useDetik();
  const suara = useMulut(t, 'galon', bicara);
  const e = diUrut(ekspresi, t), a = diUrut(aksi, t, 0.2), pelan = diUrut(ekspresi, t, 0.7);         // air menyusul wajah
  const w = campurWajah(WAJAH_GALON[e.dari], WAJAH_GALON[e.ke], e.p);
  const isi = air ?? lerp(AIR_GALON[pelan.dari], AIR_GALON[pelan.ke], pelan.p);
  const ada = (k: AksiGalon) => lerp(a.dari === k ? 1 : 0, a.ke === k ? 1 : 0, a.p);
  const marah = lerp(e.dari === 'marah' ? 1 : 0, e.ke === 'marah' ? 1 : 0, e.p), kaget = lerp(e.dari === 'kaget' ? 1 : 0, e.ke === 'kaget' ? 1 : 0, e.p);
  const loncat = Math.abs(goyang(t, 1, 0.9, fase)) * ada('lompat');
  const miring = -((goyang(t, 1.2 + suara * 2, 0.5, fase) + ada('condong') * 9 + marah * goyang(t, 1.2, 9)) * Math.PI) / 180;
  const geleng = ada('geleng') * goyang(t, 0.35, 1.5, fase);
  const riak = 0.008 + kaget * 0.026 + marah * 0.012 + suara * 0.01 + ada('lompat') * 0.02;
  const datar = lerp(0.03, 0.98, isi);
  const permukaan = (x: number, z: number) => datar - Math.tan(miring) * x + Math.sin(x * 9 + t * 6) * riak + Math.cos(z * 8 - t * 4.6) * riak * 0.7;
  const geo = useGeo(() => geoAir(permukaan), [t, isi, riak, miring]);
  const badan = useGeo(() => new THREE.LatheGeometry(PROFIL.map(([r, y]) => new THREE.Vector2(r, y)), 72), []);
  const lepas = kaget * 0.075 + marah * Math.abs(goyang(t, 0.016, 5));
  return (
    <Wadah3D posisi={posisi} hadap={(hadap ?? 0) + geleng} skala={skala} miring={miring} naik={loncat * 0.13} tegak={lentur(t, e.sejak) * (1 + (loncat - 0.35) * 0.08 * ada('lompat')) * (1 + goyang(t, 0.008, 0.4, fase))}>
      <mesh geometry={geo} renderOrder={1} castShadow><meshPhysicalMaterial color="#1E9BE6" emissive="#0a5fa8" emissiveIntensity={0.25} roughness={0.1} clearcoat={0.6} transparent opacity={0.9} side={THREE.DoubleSide} /></mesh>
      {[[-0.24, 0.1], [-0.1, 0.24], [0.06, 0.26], [0.2, 0.14], [0.27, 0.05], [-0.3, 0.02]].map(([x, z], i) => {
        const n = (t * (0.25 + marah * 1.3) + i * 0.23) % 1;
        return <mesh key={i} position={[x + goyang(t, 0.012, 0.6, i * 0.3), lerp(0.04, Math.max(0.06, datar - 0.03), n), z + 0.1]} scale={(0.011 + (i % 3) * 0.006 + marah * 0.008) * Math.sin(n * Math.PI)} renderOrder={2}><sphereGeometry args={[1, 14, 10]} /><meshBasicMaterial color="#d8f4ff" transparent opacity={0.8} /></mesh>;
      })}
      <mesh geometry={badan} renderOrder={3} castShadow><meshPhysicalMaterial color="#cdf1ff" roughness={0.04} clearcoat={1} clearcoatRoughness={0.03} transparent opacity={0.26} depthWrite={false} envMapIntensity={1.8} side={THREE.DoubleSide} /></mesh>
      <group position={[kaget * 0.014, 1.15 + lepas, 0]} rotation={[0, 0, -kaget * 0.17 - marah * goyang(t, 0.05, 5)]}>
        <mesh castShadow><cylinderGeometry args={[0.14, 0.15, 0.11, 48]} /><Vinil warna="#5B2EFF" /></mesh>
        <mesh position={[0, 0.055, 0]} castShadow><cylinderGeometry args={[0.125, 0.14, 0.02, 48]} /><Vinil warna="#6C45FF" /></mesh>
        {Array.from({length: 20}, (_, i) => { const s = (i / 20) * Math.PI * 2; return <mesh key={i} position={[Math.sin(s) * 0.146, -0.005, Math.cos(s) * 0.146]} rotation={[0, s, 0]}><boxGeometry args={[0.013, 0.085, 0.012]} /><Vinil warna="#4A20E0" /></mesh>; })}
      </group>
      {kaget > 0.05 ? [[-0.24, 1.13, 0.5], [0.25, 1.12, -0.5], [-0.34, 1.02, 0.8]].map(([x, y, r], i) => (
        <group key={i} position={[x, y + 0.03 * kaget + goyang(t, 0.008, 1.3, i * 0.3), 0.1]} rotation={[0, 0, r]} scale={kaget * (i === 2 ? 0.6 : 1)}>
          <Tabung titik={[[0, 0, 0], [0, 0.03, 0], [0, 0.085, 0]]} jari={[0.032, 0.026, 0.002]} warna="#2FA9F0" bahan="keramik" ruas={12} />
        </group>
      )) : null}
      <group position={[0, Y0, 0]}>
        <Wajah3D l={LETAK} w={w} muka={MUKA} t={t} fase={fase} suara={suara} lirik={lirik} tanpaMulut />
        <Mulut3D c={[LETAK.mulut[0], LETAK.mulut[1] - kaget * 0.02]} w={w} suara={suara} muka={MUKA} bibir="#12324f" />
        <group position={[0, -kaget * 0.026 + suara * 0.014, 0]} rotation={[0, 0, goyang(t, 0.026 + suara * 0.05, 1.1, fase)]}>
          {[-1, 1].map((s) => (
            <Tabung key={s} titik={[[s * 0.01, -0.075, 0.44], [s * 0.09, -0.062, 0.438], [s * 0.17, -0.095, 0.41], [s * 0.245, -0.082, 0.37], [s * 0.29, -0.015, 0.34]]} jari={[0.042, 0.062, 0.052, 0.03, 0.004]} warna="#1B1226" bahan="rambut" ruas={36} />
          ))}
          <Gembul r={[0.03, 0.028, 0.03]} n={2} warna="#8FDBFF" bahan="plastik" posisi={[0, -0.018, 0.425]} />
        </group>
      </group>
    </Wadah3D>
  );
};
