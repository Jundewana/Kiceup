// Benda 3D khusus T53-06: papan SAKEDAP = SEBENTAR yang copot, bendera pemandu, dudukan Mang Galon berkeran, gelas kosong.
import React from 'react';
import * as THREE from 'three';
import {TINTA, WARNA, goyang, lerp, masuk, useDetik} from '../../kit';
import {Gembul, KunciKamera, PapanTeks, Tabung, V3, Vinil} from '../../kit3d';

// ---------------------------------------------------------------- kamera
/** Satuan dunia per piksel layar pada jarak 1 (fov 34, tinggi 1920). */
const PER_PX = (2 * Math.tan((17 * Math.PI) / 180)) / 1920;

type Bidik = {
  /** Tinggi titik acuan di dunia, dan letaknya di layar (px dari atas). */
  y: number; px: number; jarak: number;
  x?: number; z?: number;
  /** Kamera bergeser mengelilingi titik pandang (radian): ke kanan, ke atas. */
  putar?: number; dongak?: number;
};

const bidik = (t: number, {y, px, jarak, x = 0, z = 0, putar = 0, dongak = 0}: Bidik): KunciKamera => {
  const cy = y - (960 - px) * jarak * PER_PX;
  return {
    t, fov: 34, lihat: [x, cy, z],
    pos: [x + Math.sin(putar) * Math.cos(dongak) * jarak, cy + Math.sin(dongak) * jarak, z + Math.cos(putar) * Math.cos(dongak) * jarak],
  };
};

/** Kamera bergerak pelan dari bidikan `a` ke `b`; tanpa `b`, maju sedikit. */
export const pelan = (dari: number, sampai: number, a: Bidik, b: Partial<Bidik> = {jarak: a.jarak * 0.94}): KunciKamera[] => [bidik(dari, a), bidik(sampai, {...a, ...b})];

// ---------------------------------------------------------------- papan
const LEBAR = 0.83;

/** Papan di tiang. `jatuh` = detik paku kanan SEBENTAR lepas: papannya berayun di satu paku, lalu jatuh dan bersandar di tiang. */
export const Papan3D: React.FC<{posisi: V3; jatuh?: number}> = ({posisi, jatuh = Infinity}) => {
  const d = Math.max(0, useDetik() - jatuh);
  const ayun = d > 0 ? 1.35 * (1 - Math.exp(-5 * d) * Math.cos(9 * d)) : 0;
  const turun = Math.min(0.36, 4.9 * Math.max(0, d - 0.75) ** 2);
  return (
    <group position={posisi}>
      <Tabung titik={[[0, 0, 0], [0, 1.84, 0]]} jari={[0.035]} warna={WARNA.unguMuda} ruas={6} />
      <group position={[0, 1.62, 0.05]} scale={0.25}><PapanTeks teks="SAKEDAP" lebar={3.2} tinggi={0.95} latar={WARNA.kuning} warna={TINTA} ukuranHuruf={0.8} /></group>
      <group position={[0, 1.41, 0.05]} scale={0.25}><PapanTeks teks="=" lebar={0.6} tinggi={0.44} latar={WARNA.putih} warna={TINTA} ukuranHuruf={1.5} /></group>
      <group position={[-LEBAR / 2 + 0.03, 1.2 - turun, 0.07]} rotation={[0, 0, -ayun]}>
        <group position={[LEBAR / 2 - 0.03, 0, 0]} scale={0.25}><PapanTeks teks="SEBENTAR" lebar={3.2} tinggi={0.95} latar={WARNA.putih} warna={TINTA} ukuranHuruf={0.8} /></group>
      </group>
    </group>
  );
};

/** Bendera pemandu di kepalan kanan layar Ujang (`aksi="jempol"`, `hadap` 0); ditaruh di posisi Ujang. */
export const Bendera3D: React.FC<{posisi: V3}> = ({posisi}) => {
  const t = useDetik();
  return (
    <group position={posisi}>
      <group position={[0.39, 0.805 - goyang(t, 0.01, 1.2), 0.36]} rotation={[0, 0, goyang(t, 0.05, 0.8)]}>
        <Tabung titik={[[0, -0.14, 0], [0, 0.88, 0]]} jari={[0.013]} warna={TINTA} ruas={6} />
        {Array.from({length: 8}, (_, i) => (
          <mesh key={i} position={[0.03 + i * 0.034, 0.75 + goyang(t, 0.003 * i, 1.3, -i * 0.09), goyang(t, 0.004 * i, 1.3, -i * 0.09)]} castShadow>
            <boxGeometry args={[0.036, 0.22 - i * 0.012, 0.012]} />
            <Vinil warna={WARNA.merah} bahan="kain" />
          </mesh>
        ))}
      </group>
    </group>
  );
};

// ---------------------------------------------------------------- gelas dan keran
/** Gelas bening kosong; (0, 0, 0) = alasnya, tinggi 0,2. */
export const Gelas3D: React.FC<{posisi?: V3; rotasi?: V3}> = ({posisi, rotasi}) => (
  <group position={posisi} rotation={rotasi}>
    <mesh position={[0, 0.1, 0]} renderOrder={4}>
      <cylinderGeometry args={[0.08, 0.062, 0.2, 48, 1, true]} />
      <meshPhysicalMaterial color={WARNA.langit} roughness={0.05} clearcoat={1} transparent opacity={0.42} depthWrite={false} side={THREE.DoubleSide} />
    </mesh>
    <mesh position={[0, 0.008, 0]}><cylinderGeometry args={[0.062, 0.062, 0.016, 48]} /><Vinil warna={WARNA.langit} bahan="keramik" /></mesh>
    {([[0.2, 0.08], [0.004, 0.062]] as const).map(([y, r]) => (
      <mesh key={y} position={[0, y, 0]} rotation={[Math.PI / 2, 0, 0]}><torusGeometry args={[r, 0.0045, 10, 56]} /><Vinil warna={TINTA} /></mesh>
    ))}
  </group>
);

const KERAN: V3 = [0, 0.48, 0.34];

/** Sarang laba-laba dari mulut keran ke bibir gelas. */
const Sarang3D: React.FC = () => {
  const ujung = [-1.3, -0.65, 0, 0.65, 1.3].map((a): V3 => [Math.sin(a) * 0.08, 0.4, 0.34 + Math.cos(a) * 0.08]);
  const di = (i: number, p: number): V3 => [lerp(KERAN[0], ujung[i][0], p), lerp(KERAN[1], ujung[i][1], p), lerp(KERAN[2], ujung[i][2], p)];
  return (
    <group>
      {ujung.map((u, i) => <Tabung key={i} titik={[KERAN, di(i, 0.5), u]} jari={[0.0016]} warna={WARNA.abu} ruas={4} bayangan={false} />)}
      {[0.4, 0.62, 0.84].map((p) => <Tabung key={p} titik={ujung.map((_, i) => di(i, p))} jari={[0.0014]} warna={WARNA.abu} ruas={16} bayangan={false} />)}
    </group>
  );
};

/** Dudukan Mang Galon: bangku, keran, peti kecil. Taruh `MangGalon3D` di dalamnya dengan `posisi={[0, DUDUK, 0]}` dan `skala={0.55}`. */
export const DUDUK = 0.46;
export const Dudukan3D: React.FC<{posisi: V3; /** Detik keran diputar: yang keluar hanya debu. */ debu?: number; tanpaGelas?: boolean; children: React.ReactNode}> = ({posisi, debu = Infinity, tanpaGelas, children}) => {
  const t = useDetik();
  const putar = Number.isFinite(debu) ? masuk(t, debu - 0.15, 0.35) : 0;       // interpolate menolak rentang tak hingga
  return (
    <group position={posisi}>
      <Gembul r={[0.26, 0.025, 0.24]} n={8} warna={WARNA.krem} posisi={[0, DUDUK - 0.025, 0]} />
      {[-1, 1].map((a) => [-1, 1].map((b) => <Tabung key={`${a}${b}`} titik={[[a * 0.2, DUDUK - 0.04, b * 0.18], [a * 0.23, 0.02, b * 0.2]]} jari={[0.022]} warna={WARNA.unguMuda} ruas={6} />))}
      {children}
      <Tabung titik={[[0, 0.56, 0.2], [0, 0.56, 0.3], [0, 0.545, 0.335], [0, 0.49, 0.34]]} jari={[0.024, 0.022, 0.022, 0.02]} warna={WARNA.putih} ruas={24} />
      <group position={[0, 0.59, 0.3]} rotation={[0, putar * Math.PI * 0.5, 0]}><Gembul r={[0.055, 0.014, 0.018]} n={4} warna={WARNA.merah} /></group>
      <Gembul r={[0.13, 0.1, 0.095]} n={10} warna={WARNA.hijauMuda} posisi={[0, 0.1, 0.345]} />
      {tanpaGelas ? null : <><Gelas3D posisi={[0, 0.2, 0.34]} /><Sarang3D /></>}
      {Array.from({length: 16}, (_, i) => {
        const d = t - debu - i * 0.045;
        if (d < 0) return null;
        const y = Math.max(0.222 + (i % 3) * 0.006, 0.475 - 0.9 * d * d - 0.05 * d);
        const r = 0.006 + (i % 4) * 0.002;
        return <mesh key={i} position={[Math.sin(i * 2.4) * Math.min(0.045, 0.1 * d), y, 0.34 + Math.cos(i * 2.4) * Math.min(0.045, 0.1 * d)]} scale={r}><sphereGeometry args={[1, 12, 8]} /><Vinil warna={WARNA.abu} bahan="kain" /></mesh>;
      })}
    </group>
  );
};
