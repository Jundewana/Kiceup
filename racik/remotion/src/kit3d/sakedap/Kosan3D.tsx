// Kamar Kosan Pak Dudung versi 3D dan panggungnya. Lantai y=0; dinding belakang z=-1,3; ruang gerak tokoh x -1,1..1,1 dan z -0,8..1.
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import React, {useLayoutEffect, useMemo} from 'react';
import {AbsoluteFill, useVideoConfig} from 'remotion';
import * as THREE from 'three';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import {DataCtx, useData, useDetik} from '../../kit/data';
import {goyang, lerp} from '../../kit/gerak';
import {Gembul, Isi, Tabung, Vinil, geoGembul, useGeo} from './alat';

const SUASANA = {
  siang: {langit: '#7FD3F7', utama: '#fff1d6', kuat: 2.1, isi: 0.34, dasar: '#ffe9c9', arah: [2.2, 4.2, 3.6] as const},
  senja: {langit: '#FF9E6B', utama: '#ffb070', kuat: 2.1, isi: 0.28, dasar: '#ffb98a', arah: [-3, 2.6, 3.2] as const},
  malam: {langit: '#232A66', utama: '#ffd9a0', kuat: 1.35, isi: 0.18, dasar: '#7b7fd0', arah: [0.4, 3.6, 2.4] as const},
};
export type SuasanaKosan = keyof typeof SUASANA;

/** Pantulan studio untuk semua bahan mengilap. */
const Pantulan: React.FC<{kuat: number}> = ({kuat}) => {
  const {gl, scene} = useThree();
  const peta = useMemo(() => {
    const p = new THREE.PMREMGenerator(gl);
    const t = p.fromScene(new RoomEnvironment(), 0.04).texture;
    p.dispose();
    return t;
  }, [gl]);
  useLayoutEffect(() => {
    scene.environment = peta;
    scene.environmentIntensity = kuat;
  }, [scene, peta, kuat]);
  return null;
};

/**
 * Panggung tokoh 3D: kanvas, cahaya studio, pantulan, bayangan lembut. Isi: `Kosan3D` (atau latar sendiri), tokoh, dan `Kamera3D`.
 * Satu panggung per `Adegan`; teks 2D, balon, dan caption di luar kanvas.
 */
export const PanggungSakedap: React.FC<{suasana?: SuasanaKosan; latar?: string; children: React.ReactNode}> = ({suasana = 'siang', latar, children}) => {
  const data = useData();
  const {width, height} = useVideoConfig();
  const s = SUASANA[suasana];
  return (
    <AbsoluteFill style={{background: latar ?? s.langit}}>
      <ThreeCanvas width={width} height={height} shadows={{type: THREE.PCFShadowMap}} gl={{antialias: true, toneMapping: THREE.NeutralToneMapping, toneMappingExposure: 0.98}} camera={{fov: 34, near: 0.05, far: 60, position: [0, 1.25, 4.6]}}>
        <DataCtx.Provider value={data}>
          <color attach="background" args={[latar ?? s.langit]} />
          <Pantulan kuat={s.isi} />
          <hemisphereLight args={[s.dasar, '#c98a5e', suasana === 'malam' ? 0.42 : 0.5]} />
          <directionalLight position={[...s.arah]} intensity={s.kuat} color={s.utama} castShadow shadow-mapSize={[2048, 2048]} shadow-radius={7} shadow-camera-left={-2.6} shadow-camera-right={2.6}
            shadow-camera-top={2.8} shadow-camera-bottom={-1.6} shadow-camera-near={0.5} shadow-camera-far={12} shadow-bias={-0.0004} shadow-normalBias={0.02} />
          <directionalLight position={[-3.2, 2.2, 1.4]} intensity={suasana === 'malam' ? 0.5 : 0.55} color={suasana === 'malam' ? '#8f7bff' : '#bfe3ff'} />
          {children}
        </DataCtx.Provider>
      </ThreeCanvas>
    </AbsoluteFill>
  );
};

/** Lubang pintu. Tokoh di ambang pintu: posisi [PINTU3D.x, 0, PINTU3D.z]. */
export const PINTU3D = {x: 0.72, kiri: 0.32, kanan: 1.12, atas: 1.95, z: -1.62};
const BELAKANG = -1.3, SAMPING = 1.75, TINGGI = 2.9;

const Kotak: React.FC<{u: [number, number, number]; p: [number, number, number]; r?: [number, number, number]; warna: string; bahan?: 'kain' | 'plastik' | 'keramik'; n?: number}> = ({u: [a, b, c], p, r, warna, bahan = 'plastik', n = 9}) => {
  const geo = useGeo(() => geoGembul(a / 2, b / 2, c / 2, n), [a, b, c, n]);
  return <Isi geo={geo} warna={warna} bahan={bahan} posisi={p} rotasi={r} />;
};

export const Kosan3D: React.FC<{
  /** 0 = tertutup, 1 = terbuka penuh. */
  pintu?: number;
  malam?: boolean;
  /** Tokoh di ambang pintu, mis. <PakDudung3D posisi={[PINTU3D.x, 0, PINTU3D.z]} />. */
  diPintu?: React.ReactNode;
  /** false = tanpa kasur, meja, dan kipas (ruang kosong untuk adegan sendiri). */
  perabot?: boolean;
}> = ({pintu = 0, malam = false, diPintu, perabot = true}) => {
  const t = useDetik();
  const p = Math.min(1, Math.max(0, pintu));
  const dinding = useMemo(() => {
    const s = new THREE.Shape([new THREE.Vector2(-SAMPING, 0), new THREE.Vector2(SAMPING, 0), new THREE.Vector2(SAMPING, TINGGI), new THREE.Vector2(-SAMPING, TINGGI)]);
    const lubang = (x0: number, y0: number, x1: number, y1: number) => s.holes.push(new THREE.Path([new THREE.Vector2(x0, y0), new THREE.Vector2(x0, y1), new THREE.Vector2(x1, y1), new THREE.Vector2(x1, y0)]));
    lubang(PINTU3D.kiri, 0.001, PINTU3D.kanan, PINTU3D.atas);
    lubang(-1.25, 1.12, -0.4, 1.98);
    return new THREE.ExtrudeGeometry(s, {depth: 0.1, bevelEnabled: false});
  }, []);
  const ubin = useMemo(() => {
    const c = document.createElement('canvas');
    c.width = c.height = 512;
    const g = c.getContext('2d')!;
    for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) { g.fillStyle = (i + j) % 2 ? '#E79A68' : '#DB8856'; g.fillRect(i * 256, j * 256, 256, 256); }
    g.strokeStyle = '#B96F42'; g.lineWidth = 7;
    for (const x of [0, 256, 512]) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, 512); g.moveTo(0, x); g.lineTo(512, x); g.stroke(); }
    const tx = new THREE.CanvasTexture(c);
    tx.colorSpace = THREE.SRGBColorSpace; tx.wrapS = tx.wrapT = THREE.RepeatWrapping; tx.repeat.set(4.5, 6); tx.anisotropy = 8;
    return tx;
  }, []);
  const tirai = (arah: 1 | -1) => {
    const x0 = arah === 1 ? -1.36 : -0.29;
    return Array.from({length: 4}, (_, i) => (
      <Tabung key={`${arah}${i}`} titik={[[x0 + arah * i * 0.055, 2.05, BELAKANG + 0.17], [x0 + arah * (i * 0.05 + goyang(t, 0.008, 0.3, i * 0.12)), 1.6, BELAKANG + 0.18], [x0 + arah * (i * 0.038 + goyang(t, 0.016, 0.3, i * 0.12)), 1.02, BELAKANG + 0.17]]} jari={[0.034, 0.038, 0.042]} warna="#FF8FB1" bahan="kain" />
    ));
  };
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0.6]} receiveShadow><planeGeometry args={[SAMPING * 2, 6]} /><meshPhysicalMaterial map={ubin} roughness={0.42} clearcoat={0.35} clearcoatRoughness={0.35} /></mesh>
      <mesh geometry={dinding} position={[0, 0, BELAKANG - 0.1]} receiveShadow><meshStandardMaterial color="#FFDDA6" roughness={0.95} /></mesh>
      {[-1, 1].map((s) => <mesh key={s} position={[s * SAMPING, TINGGI / 2, 0.7]} rotation={[0, -s * Math.PI / 2, 0]} receiveShadow><planeGeometry args={[4.2, TINGGI]} /><meshStandardMaterial color="#F9D092" roughness={0.95} /></mesh>)}
      {/* lis hijau bawah dinding, terputus di pintu */}
      <Kotak u={[PINTU3D.kiri + SAMPING - 0.05, 0.78, 0.05]} p={[(-SAMPING + PINTU3D.kiri - 0.05) / 2, 0.39, BELAKANG + 0.01]} warna="#8FD3AD" n={24} />
      <Kotak u={[SAMPING - PINTU3D.kanan - 0.05, 0.78, 0.05]} p={[(SAMPING + PINTU3D.kanan + 0.05) / 2, 0.39, BELAKANG + 0.01]} warna="#8FD3AD" n={24} />
      {[-1, 1].map((s) => <Kotak key={s} u={[0.05, 0.78, 4]} p={[s * (SAMPING - 0.01), 0.39, 0.7]} warna="#8FD3AD" n={24} />)}
      {/* jendela */}
      <mesh position={[-0.82, 1.55, BELAKANG - 0.6]}><planeGeometry args={[2.4, 2]} /><meshBasicMaterial color={malam ? '#232A66' : '#8EDBFA'} toneMapped={false} /></mesh>
      {malam ? <mesh position={[-0.62, 1.78, BELAKANG - 0.5]}><sphereGeometry args={[0.09, 24, 16]} /><meshBasicMaterial color="#FFE98A" toneMapped={false} /></mesh>
        : [[-1.02, 1.42, 0.1], [-0.9, 1.47, 0.13], [-0.76, 1.42, 0.1]].map(([x, y, r]) => <mesh key={x} position={[x, y, BELAKANG - 0.5]}><sphereGeometry args={[r, 24, 16]} /><meshBasicMaterial color="#ffffff" toneMapped={false} /></mesh>)}
      <Kotak u={[0.95, 0.06, 0.16]} p={[-0.825, 1.1, BELAKANG]} warna="#ffffff" n={14} /><Kotak u={[0.95, 0.06, 0.12]} p={[-0.825, 2, BELAKANG]} warna="#ffffff" n={14} />
      {[-1.26, -0.825, -0.39].map((x) => <Kotak key={x} u={[0.05, 0.92, 0.1]} p={[x, 1.55, BELAKANG]} warna="#ffffff" n={14} />)}
      <Tabung titik={[[-1.46, 2.08, BELAKANG + 0.17], [-0.19, 2.08, BELAKANG + 0.17]]} jari={[0.018]} warna="#A35A35" />
      {tirai(1)}{tirai(-1)}
      {/* kalender, tanggal bayar kos dilingkari */}
      <group position={[0, 1.6, BELAKANG + 0.02]} rotation={[0, 0, goyang(t, 0.02, 0.25)]}>
        <Kotak u={[0.27, 0.34, 0.02]} p={[0, -0.02, 0]} warna="#ffffff" bahan="kain" n={16} /><Kotak u={[0.27, 0.085, 0.03]} p={[0, 0.13, 0.002]} warna="#FF4530" n={16} />
        {Array.from({length: 12}, (_, i) => <mesh key={i} position={[-0.09 + (i % 4) * 0.06, 0.045 - Math.floor(i / 4) * 0.065, 0.013]}><boxGeometry args={[0.026, 0.02, 0.003]} /><meshStandardMaterial color="#3a2f55" /></mesh>)}
        <mesh position={[0.03, -0.02, 0.016]}><torusGeometry args={[0.032, 0.007, 8, 28]} /><meshStandardMaterial color="#FF4530" /></mesh>
      </group>
      {/* luar pintu: lorong terang */}
      <mesh position={[PINTU3D.x, 1.2, -3]}><planeGeometry args={[4, 4]} /><meshBasicMaterial color={malam ? '#FFB93A' : '#FFD84A'} toneMapped={false} /></mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[PINTU3D.x, 0, -2.2]} receiveShadow><planeGeometry args={[3, 1.7]} /><meshStandardMaterial color="#E9B257" roughness={0.8} /></mesh>
      {p > 0.02 ? <><pointLight position={[PINTU3D.x, 1.3, -1.9]} intensity={p * (malam ? 7 : 3)} color="#FFD27A" distance={5} />{diPintu}</> : null}
      {([[PINTU3D.kiri - 0.035, 0.07, PINTU3D.atas / 2, PINTU3D.atas], [PINTU3D.kanan + 0.035, 0.07, PINTU3D.atas / 2, PINTU3D.atas]] as const).map(([x, l, y, h]) => <Kotak key={x} u={[l, h + 0.06, 0.18]} p={[x, y, BELAKANG]} warna="#7A3F24" n={18} />)}
      <Kotak u={[PINTU3D.kanan - PINTU3D.kiri + 0.16, 0.08, 0.18]} p={[PINTU3D.x, PINTU3D.atas + 0.035, BELAKANG]} warna="#7A3F24" n={18} />
      <group position={[PINTU3D.kiri, 0, BELAKANG + 0.02]} rotation={[0, -p * 1.75, 0]}>
        <Kotak u={[0.8, 1.93, 0.055]} p={[0.4, 0.97, 0]} warna="#B06238" n={26} />
        {[1.42, 0.55].map((y) => <Kotak key={y} u={[0.52, y > 1 ? 0.62 : 0.7, 0.07]} p={[0.4, y, 0]} warna="#C67748" n={18} />)}
        <mesh position={[0.71, 0.97, 0.055]} castShadow><sphereGeometry args={[0.036, 24, 16]} /><Vinil warna="#FFC91F" bahan="keramik" /></mesh>
      </group>
      {/* bohlam */}
      <Tabung titik={[[0.05, TINGGI, 0], [0.05 + goyang(t, 0.004, 0.3), 2.5, 0]]} jari={[0.008]} warna="#3a2f55" ruas={6} />
      <mesh position={[0.05, 2.42, 0]}><sphereGeometry args={[0.07, 24, 18]} /><meshBasicMaterial color={malam ? '#FFE9A8' : '#FFFBEA'} toneMapped={false} /></mesh>
      {malam ? <pointLight position={[0.05, 2.3, 0.2]} intensity={5} color="#FFCF87" distance={5} /> : null}
      {perabot ? (
        <group>
          {/* kasur di lantai */}
          <group position={[-1.12, 0, -0.62]}>
            <Kotak u={[1.12, 0.2, 1.2]} p={[0, 0.1, 0]} warna="#6FB7F0" bahan="kain" n={6} />
            <Kotak u={[0.7, 0.16, 0.34]} p={[-0.05, 0.27, -0.38]} warna="#ffffff" bahan="kain" n={3.2} />
            <Kotak u={[1.16, 0.12, 0.62]} p={[0, 0.21, 0.3]} r={[0, 0.03, 0]} warna="#FFC91F" bahan="kain" n={4} />
          </group>
          {/* kipas angin */}
          <group position={[1.42, 0, -0.85]} rotation={[0, -0.55 + goyang(t, 0.35, 0.12), 0]}>
            <Gembul r={[0.15, 0.03, 0.15]} n={3} warna="#ffffff" posisi={[0, 0.03, 0]} /><Tabung titik={[[0, 0.04, 0], [0, 0.72, 0]]} jari={[0.018]} warna="#ffffff" ruas={6} />
            <group position={[0, 0.8, 0.06]}>
              <mesh castShadow><torusGeometry args={[0.2, 0.012, 10, 48]} /><Vinil warna="#5B2EFF" /></mesh>
              <group rotation={[0, 0, t * 17]}>{[0, 1, 2].map((i) => <Gembul key={i} r={[0.05, 0.085, 0.012]} n={2.2} warna="#A98BFF" posisi={[Math.sin(i * 2.094) * 0.09, Math.cos(i * 2.094) * 0.09, 0]} rotasi={[0, 0.4, -i * 2.094]} />)}</group>
              <Gembul r={[0.04, 0.04, 0.04]} n={2} warna="#5B2EFF" posisi={[0, 0, 0.01]} />
            </group>
          </group>
        </group>
      ) : null}
      <pointLight position={[0, 1.6, 2.6]} intensity={lerp(0.6, 0.3, malam ? 1 : 0)} color="#ffffff" distance={5} />
    </group>
  );
};
