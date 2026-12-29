// Pak Dudung versi 3D: HANYA bayangan dan sandal. Sengaja tanpa ekspresi karena wajahnya tidak pernah terlihat.
import React from 'react';
import * as THREE from 'three';
import {useDetik} from '../../kit/data';
import {goyang, lerp} from '../../kit/gerak';
import {tanganDudung} from '../../kit/sakedap/PakDudung';
import {AksiDudung, Titik, Urut, campurTitik, diUrut, langkah, lentur, siku, tekuk, useMulut} from '../../kit/sakedap/rangka';
import type {V3} from '../dasar';
import {PropsTokoh3D, Sandal3D, Wadah3D, geoGembul, geoTabung, majuTangan, u, useGeo, v} from './alat';

/** Bahan bayangan: hitam keunguan dengan cahaya tipis di tepinya, supaya bentuknya terbaca tanpa memperlihatkan isinya. */
const Gelap: React.FC<{duaSisi?: boolean}> = ({duaSisi}) => (
  <meshPhysicalMaterial color="#120a24" roughness={0.95} envMapIntensity={0.15} sheen={1} sheenRoughness={0.32} sheenColor="#7a55ff" side={duaSisi ? THREE.DoubleSide : THREE.FrontSide} />
);
const G: React.FC<{r: V3; n?: number; posisi?: V3; rotasi?: V3}> = ({r, n = 2.5, posisi, rotasi}) => {
  const geo = useGeo(() => geoGembul(r[0], r[1], r[2], n), [r[0], r[1], r[2], n]);
  return <mesh geometry={geo} position={posisi} rotation={rotasi} castShadow><Gelap /></mesh>;
};
const T: React.FC<{titik: V3[]; jari: number[]}> = ({titik, jari}) => {
  const geo = useGeo(() => geoTabung(titik, jari), [JSON.stringify(titik), JSON.stringify(jari)]);
  return <mesh geometry={geo} castShadow><Gelap /></mesh>;
};
const Lengan: React.FC<{bahu: Titik; tangan: Titik; maju: number; sisi: number}> = ({bahu, tangan, maju, sisi}) => {
  const s = siku(bahu, tangan, sisi);
  const A: V3 = [u(tangan[0]), v(tangan[1]), maju];
  return <group><T titik={[[u(bahu[0]), v(bahu[1]), 0], [u(s[0]), v(s[1]), maju * 0.35], A]} jari={[0.07, 0.052, 0.042]} /><G r={[0.056, 0.06, 0.05]} posisi={A} /></group>;
};

export const PakDudung3D: React.FC<Omit<PropsTokoh3D, 'ekspresi' | 'lirik'> & {aksi?: Urut<AksiDudung>}> = ({posisi, hadap, skala = 1.08, aksi = 'diam', bicara, fase = 0.7}) => {
  const t = useDetik();
  const suara = useMulut(t, 'dudung', bicara);
  const a = diUrut(aksi, t, 0.22);
  const [l0, r0] = tanganDudung(a.dari, t, fase), [l1, r1] = tanganDudung(a.ke, t, fase);
  const [ml0, mr0] = majuTangan(a.dari, t, fase, 0), [ml1, mr1] = majuTangan(a.ke, t, fase, 0);
  const kiri = campurTitik(l0, l1, a.p), kanan = campurTitik(r0, r1, a.p), zKanan = lerp(mr0, mr1, a.p);
  const jalan = lerp(a.dari === 'jalan' ? 1 : 0, a.ke === 'jalan' ? 1 : 0, a.p);
  const [kl, kr] = langkah(jalan, t, fase);
  const ayun = goyang(t, 0.1, 1.6, fase + 0.25) * jalan;
  const pegang = a.p > 0.5 ? a.ke : a.dari;
  const sarung = useGeo(() => new THREE.LatheGeometry([[0.2, 0.1], [0.215, 0.12], [0.225, 0.3], [0.235, 0.5], [0.22, 0.6], [0, 0.62]].map(([r, y]) => new THREE.Vector2(r, y)), 48), []);
  const peci = useGeo(() => new THREE.LatheGeometry([[0.15, 0], [0.156, 0.01], [0.15, 0.17], [0.14, 0.19], [0, 0.2]].map(([r, y]) => new THREE.Vector2(r, y)), 48), []);
  return (
    <Wadah3D posisi={posisi} hadap={hadap} skala={skala} tegak={lentur(t, a.sejak)} naik={jalan * Math.abs(goyang(t, 0.01, 1.6, fase))}>
      <group position={[-0.1, kl / 1000, -ayun]}><G r={[0.056, 0.05, 0.095]} posisi={[0, 0.07, 0.04]} /><Sandal3D tali="#12B76A" posisi={[0, 0, 0.03]} /></group>
      <group position={[0.1, kr / 1000, ayun]}><G r={[0.056, 0.05, 0.095]} posisi={[0, 0.07, 0.04]} />{pegang === 'sandal' ? null : <Sandal3D tali="#12B76A" posisi={[0, 0, 0.03]} />}</group>
      <mesh geometry={sarung} scale={[1, 1, 0.72]} castShadow><Gelap duaSisi /></mesh>
      {[0.24, 0.36, 0.48].map((y) => <mesh key={y} position={[0, y, 0]} rotation={[Math.PI / 2, 0, 0]} scale={[1, 0.72, 1]}><torusGeometry args={[0.228 + (y - 0.24) * 0.03, 0.004, 8, 60]} /><meshStandardMaterial color="#6A4BC4" emissive="#4b2fa8" emissiveIntensity={0.5} /></mesh>)}
      <group position={[0, -goyang(t, 0.004, 0.3, fase), 0]}>
        <G r={[0.225, 0.24, 0.15]} n={2.7} posisi={[0, 0.76, 0]} />
        <T titik={[[0, 0.94, 0], [0, 1.04, 0]]} jari={[0.075, 0.07]} />
        <group position={[0, 1.14, 0]} rotation={[suara * 0.05, 0, -(goyang(t, 0.014, 0.3, fase) + suara * 0.07)]}>
          <G r={[0.15, 0.175, 0.145]} n={2.2} />
          <G r={[0.026, 0.045, 0.035]} n={2} posisi={[-0.152, 0, 0]} /><G r={[0.026, 0.045, 0.035]} n={2} posisi={[0.152, 0, 0]} />
          <mesh geometry={peci} position={[0, 0.09, 0]} rotation={[-0.06, 0, 0]} castShadow><Gelap duaSisi /></mesh>
          <mesh position={[0, 0.102, 0]} rotation={[Math.PI / 2 - 0.06, 0, 0]}><torusGeometry args={[0.154, 0.005, 8, 60]} /><meshStandardMaterial color="#7f5df0" emissive="#5a3bd0" emissiveIntensity={0.7} /></mesh>
        </group>
        {pegang === 'sandal' ? <Sandal3D tali="#12B76A" posisi={[u(kanan[0]) + 0.01, v(kanan[1]) + 0.1, zKanan + 0.03]} rotasi={[-Math.PI / 2 + 0.25, 0, 0.2 - goyang(t, 0.09, 1.6, fase)]} skala={1.35} /> : null}
        {pegang === 'buku' ? (
          <group position={[0.02, 0.75, 0.3]} rotation={[-0.35, 0, 0.06 + goyang(t, 0.025, 0.6)]}>
            <mesh castShadow><boxGeometry args={[0.27, 0.2, 0.03]} /><meshPhysicalMaterial color="#ffffff" roughness={0.6} /></mesh>
            {[0.05, 0.005, -0.04].map((y, i) => <mesh key={y} position={[i === 2 ? -0.04 : 0, y, 0.017]}><boxGeometry args={[i === 2 ? 0.12 : 0.2, 0.012, 0.004]} /><meshStandardMaterial color="#1b1030" /></mesh>)}
            <mesh position={[0.075, -0.04, 0.018]}><torusGeometry args={[0.026, 0.006, 8, 28]} /><meshStandardMaterial color="#FF4D3D" /></mesh>
          </group>
        ) : null}
        <Lengan bahu={[355, 920]} tangan={kiri} maju={lerp(ml0, ml1, a.p)} sisi={1} />
        <Lengan bahu={[725, 920]} tangan={kanan} maju={zKanan} sisi={-tekuk(a)} />
      </group>
    </Wadah3D>
  );
};
