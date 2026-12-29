// Gang Sakedap di luar kosan: jalan paving, rumah dua sisi, warung, tiang listrik, jemuran, bendera. Jalan memanjang ke z negatif.
// Ruang gerak tokoh: x -1..1, z -6..2. Kosan Pak Dudung = rumah ungu di kanan depan.
import React, {useMemo} from 'react';
import * as THREE from 'three';
import {useDetik} from '../../kit/data';
import {goyang} from '../../kit/gerak';
import {PapanTeks, V3} from '../dasar';
import {Gembul, Tabung, Vinil} from './alat';
import type {SuasanaKosan} from './Kosan3D';

const LANGIT: Record<SuasanaKosan, {bukit: string; awan: string}> = {siang: {bukit: '#6CC46E', awan: '#ffffff'}, senja: {bukit: '#8A6BA8', awan: '#FFD9C2'}, malam: {bukit: '#1E2A5C', awan: '#4A4F96'}};

const Rumah: React.FC<{posisi: V3; hadap: number; dinding: string; atap: string; pintu: string; nyala?: boolean; papan?: string}> = ({posisi, hadap, dinding, atap, pintu, nyala, papan}) => {
  const geo = useMemo(() => {
    const s = new THREE.Shape([new THREE.Vector2(-1.25, 0), new THREE.Vector2(1.25, 0), new THREE.Vector2(0, 0.85)]);
    return new THREE.ExtrudeGeometry(s, {depth: 2.2, bevelEnabled: true, bevelSize: 0.07, bevelThickness: 0.07, bevelSegments: 4});
  }, []);
  return (
    <group position={posisi} rotation={[0, hadap, 0]}>
      <Gembul r={[1.05, 0.95, 0.95]} n={14} warna={dinding} bahan="kain" posisi={[0, 0.95, -1]} />
      <mesh geometry={geo} position={[0, 1.88, -2.1]} castShadow receiveShadow><Vinil warna={atap} /></mesh>
      <Gembul r={[0.27, 0.62, 0.05]} n={10} warna={pintu} posisi={[-0.42, 0.62, -0.04]} />
      <mesh position={[-0.24, 0.62, 0.03]}><sphereGeometry args={[0.03, 16, 12]} /><Vinil warna="#FFC91F" /></mesh>
      <Gembul r={[0.32, 0.3, 0.05]} n={10} warna="#ffffff" posisi={[0.45, 1.0, -0.05]} />
      <mesh position={[0.45, 1.0, 0.004]}><planeGeometry args={[0.5, 0.46]} />{nyala ? <meshBasicMaterial color="#FFD66B" toneMapped={false} /> : <meshPhysicalMaterial color="#8FD6F5" roughness={0.08} clearcoat={1} />}</mesh>
      <mesh position={[0.45, 1.0, 0.012]}><boxGeometry args={[0.03, 0.48, 0.02]} /><Vinil warna="#ffffff" /></mesh>
      <Gembul r={[0.4, 0.04, 0.1]} n={5} warna={atap} posisi={[0.45, 0.66, 0.03]} />
      {[-0.2, 0, 0.2].map((x, i) => <Gembul key={x} r={[0.09, 0.1, 0.08]} n={2} warna={['#FF8FB1', '#FFC91F', '#FF4530'][i]} posisi={[0.45 + x, 0.76, 0.06]} />)}
      {papan ? <PapanTeks teks={papan} lebar={1.5} tinggi={0.32} posisi={[0, 1.6, 0.06]} latar="#FFC91F" warna="#2A1B3D" /> : null}
    </group>
  );
};

const Pohon: React.FC<{posisi: V3; s?: number; fase?: number}> = ({posisi, s = 1, fase = 0}) => {
  const t = useDetik();
  return (
    <group position={posisi} scale={s} rotation={[0, 0, goyang(t, 0.015, 0.25, fase)]}>
      <Tabung titik={[[0, 0, 0], [0.03, 0.5, 0], [0, 0.9, 0]]} jari={[0.08, 0.06, 0.06]} warna="#8A5A3A" ruas={8} />
      <Gembul r={[0.42, 0.38, 0.42]} n={2.3} warna="#3FAE5A" bahan="kain" posisi={[0, 1.15, 0]} /><Gembul r={[0.28, 0.26, 0.28]} n={2.2} warna="#5CC873" bahan="kain" posisi={[0.2, 1.42, 0.12]} />
    </group>
  );
};

export const Gang3D: React.FC<{suasana?: SuasanaKosan; /** Bendera kertas melintang di atas gang. */ bendera?: boolean; /** Tulisan papan kosan di kanan depan. */ papanKosan?: string; /** Lampu jalan dan jendela menyala; bawaan hanya malam. `lampu={t < padam}` = padam di depan penonton. */ lampu?: boolean}> = ({suasana = 'siang', bendera = true, papanKosan = 'Kosan Pak Dudung', lampu = suasana === 'malam'}) => {
  const t = useDetik();
  const l = LANGIT[suasana], malam = suasana === 'malam';
  const paving = useMemo(() => {
    const c = document.createElement('canvas');
    c.width = c.height = 512;
    const g = c.getContext('2d')!;
    g.fillStyle = '#9A8FA6'; g.fillRect(0, 0, 512, 512);
    for (let j = 0; j < 8; j++) for (let i = -1; i < 5; i++) {
      g.fillStyle = ['#C9BDCB', '#BFB2C4', '#D3C8D2'][(i * 7 + j * 5 + 21) % 3];
      g.beginPath(); g.roundRect(i * 128 + (j % 2) * 64 + 4, j * 64 + 4, 120, 56, 9); g.fill();
    }
    const tx = new THREE.CanvasTexture(c);
    tx.colorSpace = THREE.SRGBColorSpace; tx.wrapS = tx.wrapT = THREE.RepeatWrapping; tx.repeat.set(2, 13); tx.anisotropy = 8;
    return tx;
  }, []);
  const rumah: [number, number, string, string, string, string?][] = [
    [-1, 0.1, '#FFB3C7', '#E8503A', '#5B2EFF', 'Warung Sakedap'], [1, 0.1, '#A98BFF', '#5B2EFF', '#FF4530', papanKosan], [-1, -2.7, '#9BE0C0', '#C7663C', '#A35A35'], [1, -2.7, '#FFD98A', '#E8503A', '#2B4C9E'],
    [-1, -5.5, '#A9D8FF', '#8A4B32', '#FF8FB1'], [1, -5.5, '#FFB59A', '#5B2EFF', '#12B76A'], [-1, -8.3, '#FFE29A', '#E8503A', '#5B2EFF'], [1, -8.3, '#B7E8C9', '#C7663C', '#A35A35']];
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, -4]} receiveShadow><planeGeometry args={[2.9, 19]} /><meshStandardMaterial map={paving} roughness={0.85} /></mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, -8]}><planeGeometry args={[60, 40]} /><meshStandardMaterial color={malam ? '#2b4a4a' : '#7CC765'} roughness={1} /></mesh>
      {[-1, 1].map((s) => <Gembul key={s} r={[0.09, 0.07, 9.5]} n={8} warna="#EFE6DA" posisi={[s * 1.5, 0.05, -4]} />)}
      {rumah.map(([s, z, dinding, atap, pintu, papan], i) => <Rumah key={i} posisi={[s * 1.75, 0, z]} hadap={-s * Math.PI / 2 + s * 0.12} dinding={dinding} atap={atap} pintu={pintu} papan={papan} nyala={lampu} />)}
      <Pohon posisi={[-1.7, 0, 1.75]} s={0.8} /><Pohon posisi={[1.75, 0, -1.25]} s={0.75} fase={0.3} /><Pohon posisi={[-1.7, 0, -4.1]} s={0.85} fase={0.6} />
      {/* ujung gang: bukit dan awan */}
      {[[-7, -20, 7], [2, -23, 9], [10, -20, 6]].map(([x, z, r]) => <mesh key={x} position={[x, -r * 0.45, z]}><sphereGeometry args={[r, 40, 24]} /><meshStandardMaterial color={l.bukit} roughness={1} /></mesh>)}
      {[[-2.6, 5.6, -13, 1], [2.4, 6.6, -15, 1.3], [0.2, 4.7, -17, 0.9], [-4.4, 7.6, -16, 1.2]].map(([x, y, z, s], i) => (
        <group key={i} position={[x + goyang(t, 0.3, 0.04, i * 0.2), y, z]} scale={s}>{[[-0.6, 0, 0.42], [0, 0.16, 0.6], [0.62, 0, 0.45]].map(([a, b, r]) => <mesh key={a} position={[a, b, 0]}><sphereGeometry args={[r, 28, 18]} /><meshStandardMaterial color={l.awan} emissive={l.awan} emissiveIntensity={0.45} roughness={1} /></mesh>)}</group>
      ))}
      {malam ? <><mesh position={[1.4, 6.6, -14]}><sphereGeometry args={[0.6, 32, 24]} /><meshBasicMaterial color="#FFF1B8" toneMapped={false} /></mesh>
        {Array.from({length: 40}, (_, i) => <mesh key={i} position={[((i * 37) % 100) / 6 - 8, 4 + ((i * 53) % 70) / 12, -18]}><sphereGeometry args={[0.03 + (i % 3) * 0.012, 8, 6]} /><meshBasicMaterial color="#ffffff" toneMapped={false} /></mesh>)}</> : null}
      {/* tiang listrik dan kabel semrawut */}
      {[-1.3, -6.8].map((z, i) => (
        <group key={z} position={[-1.42, 0, z]}>
          <Tabung titik={[[0, 0, 0], [0, 3.1, 0]]} jari={[0.05]} warna="#5E5470" ruas={6} /><Gembul r={[0.4, 0.035, 0.035]} n={6} warna="#5E5470" posisi={[0, 2.9, 0]} />
          <Tabung titik={[[0, 2.4, 0], [0.3, 2.55, 0], [0.5, 2.45, 0]]} jari={[0.022]} warna="#5E5470" ruas={12} />
          <mesh position={[0.52, 2.38, 0]}><sphereGeometry args={[0.09, 20, 14]} /><meshBasicMaterial color={lampu ? '#FFE08A' : malam ? '#3A3557' : '#FFF8E0'} toneMapped={false} /></mesh>
          {lampu ? <pointLight position={[0.55, 2.2, 0]} intensity={i ? 5 : 9} color="#FFC46B" distance={6} /> : null}
        </group>
      ))}
      {[0, 1, 2, 3].map((i) => <Tabung key={i} titik={[[-1.7 + i * 0.2, 2.94, -1.3], [-1.6 + i * 0.16, 2.6 - i * 0.05, -4], [-1.7 + i * 0.2, 2.94, -6.8]]} jari={[0.009]} warna="#2A1B3D" bayangan={false} />)}
      {bendera ? [-0.6, -3.4, -6.2].map((z, b) => (
        <group key={z}>
          <Tabung titik={[[-1.6, 2.75, z], [0, 2.42, z], [1.6, 2.75, z]]} jari={[0.007]} warna="#ffffff" bayangan={false} />
          {Array.from({length: 9}, (_, i) => { const x = -1.4 + i * 0.35; return <mesh key={i} position={[x, 2.42 + 0.33 * (x / 1.6) ** 2 - 0.1, z]} rotation={[goyang(t, 0.35, 0.5, i * 0.13 + b), 0, Math.PI]}><coneGeometry args={[0.1, 0.19, 3]} /><Vinil warna={['#FF4530', '#FFC91F', '#5B2EFF', '#12B76A', '#FF8FB1'][(i + b) % 5]} bahan="kain" /></mesh>; })}
        </group>
      )) : null}
    </group>
  );
};

/** Kertas pesta jatuh. `mulai` = detik mulai turun. */
export const Konfeti3D: React.FC<{mulai?: number; jumlah?: number; lebar?: number}> = ({mulai = 0, jumlah = 90, lebar = 3}) => {
  const t = useDetik() - mulai;
  if (t < 0) return null;
  return <group>{Array.from({length: jumlah}, (_, i) => {
    const a = (i * 0.61803) % 1, b = (i * 0.75488) % 1, c = (i * 0.56984) % 1, y = 3.2 - ((t * (0.7 + a * 0.6) + b * 3.2) % 3.3);
    return <mesh key={i} position={[(a - 0.5) * lebar + goyang(t, 0.08, 0.7, b), y, (c - 0.5) * 2.6]} rotation={[t * (3 + a * 4) + a * 6, t * 2 + b * 6, c * 6]}><planeGeometry args={[0.05, 0.03]} /><meshStandardMaterial color={['#FF4530', '#FFC91F', '#5B2EFF', '#12B76A', '#FF8FB1', '#36AEEB'][i % 6]} side={THREE.DoubleSide} /></mesh>;
  })}</group>;
};
