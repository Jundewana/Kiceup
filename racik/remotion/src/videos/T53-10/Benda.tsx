// Benda 3D khusus T53-10: kamar kos berbentuk maket yang bisa hilang satu per satu, asap, penanda galon di atas kepala, dan sudut kamera maket.
import React, {useMemo} from 'react';
import * as THREE from 'three';
import {WARNA, goyang, lerp, useDetik} from '../../kit';
import {Euis3D, Gembul, KunciKamera, Tabung, Ujang3D, V3, Vinil} from '../../kit3d';

// ---------------------------------------------------------------- kamera
const PER_PX = (2 * Math.tan((17 * Math.PI) / 180)) / 1920;
/** `pusat` tampil di tengah lebar layar, `px` piksel dari atas. `putar` mengitari kamar, `dongak` = seberapa dari atas. */
export type Bidik = {pusat: V3; px: number; jarak: number; putar: number; dongak: number};
const kunci = (t: number, {pusat: [x, y, z], px, jarak, putar, dongak}: Bidik): KunciKamera => {
  const s = (960 - px) * jarak * PER_PX, [sa, ca, se, ce] = [Math.sin(putar), Math.cos(putar), Math.sin(dongak), Math.cos(dongak)];
  const l: V3 = [x + sa * se * s, y - ce * s, z + ca * se * s];
  return {t, fov: 34, lihat: l, pos: [l[0] + sa * ce * jarak, l[1] + se * jarak, l[2] + ca * ce * jarak]};
};
export const bidik = (dari: number, sampai: number, a: Bidik, b: Partial<Bidik> = {}): KunciKamera[] => [kunci(dari, a), kunci(Math.max(sampai, dari + 0.1), {...a, jarak: a.jarak * 0.95, ...b})];

export const Ujang: React.FC<React.ComponentProps<typeof Ujang3D>> = (p) => <Ujang3D {...p} proporsi="ramping" />;
export const Euis: React.FC<React.ComponentProps<typeof Euis3D>> = (p) => <Euis3D {...p} proporsi="ramping" />;

// ---------------------------------------------------------------- hilang
/** Kepulan asap yang tertinggal di tempat benda yang baru hilang. */
export const Asap: React.FC<{mulai: number; posisi: V3; besar?: number}> = ({mulai, posisi, besar = 0.5}) => {
  const d = useDetik() - mulai;
  if (d < 0 || d > 0.75) return null;
  const p = d / 0.75, sebar = 1 - (1 - p) ** 3;
  return (
    <group position={posisi}>
      {Array.from({length: 11}, (_, i) => {
        const a = i * 2.4, tinggi = ((i + 0.5) / 11) * 2 - 1, r = Math.sqrt(1 - tinggi * tinggi);
        const k = besar * (0.34 + 0.16 * ((i * 0.37) % 1)) * Math.min(1, d / 0.05) * (1 - p) ** 0.7;
        return <Gembul key={i} r={[1, 1, 1]} n={2} skala={Math.max(0.001, k)} warna={i % 3 ? '#ffffff' : '#FFE9A8'} bahan="kain" bayangan={false}
          posisi={[Math.cos(a) * r * besar * (0.35 + 0.75 * sebar), tinggi * besar * (0.35 + 0.6 * sebar) + 0.15 * p, Math.sin(a) * r * besar * (0.35 + 0.75 * sebar)]} />;
      })}
    </group>
  );
};
/** Isi yang mengembang sekejap lalu lenyap di detik `hilang`. */
export const Lenyap: React.FC<{hilang: number; poros: V3; children: React.ReactNode}> = ({hilang, poros, children}) => {
  const t = useDetik();
  if (t >= hilang) return null;
  const k = 1 + 0.14 * Math.max(0, 1 - (hilang - t) / 0.1);
  return <group position={poros} scale={k}><group position={[-poros[0], -poros[1], -poros[2]]}>{children}</group></group>;
};

// ---------------------------------------------------------------- kamar
const Kotak: React.FC<{u: V3; p: V3; warna: string; r?: V3; bahan?: 'kain' | 'plastik' | 'keramik'; n?: number}> = ({u: [a, b, c], p, r, warna, bahan = 'plastik', n = 14}) => (
  <Gembul r={[a / 2, b / 2, c / 2]} n={n} warna={warna} bahan={bahan} posisi={p} rotasi={r} />
);
const Balok: React.FC<{u: V3; p: V3; warna: string}> = ({u, p, warna}) => <mesh position={p} castShadow receiveShadow><boxGeometry args={u} /><meshStandardMaterial color={warna} roughness={0.9} /></mesh>;

const ubin = (a: string, b: string, garis: string, ulang: [number, number]) => {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d')!;
  for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) { g.fillStyle = (i + j) % 2 ? a : b; g.fillRect(i * 128, j * 128, 128, 128); }
  g.strokeStyle = garis; g.lineWidth = 5; g.strokeRect(0, 0, 256, 256); g.beginPath(); g.moveTo(128, 0); g.lineTo(128, 256); g.moveTo(0, 128); g.lineTo(256, 128); g.stroke();
  const tx = new THREE.CanvasTexture(c);
  tx.colorSpace = THREE.SRGBColorSpace; tx.wrapS = tx.wrapT = THREE.RepeatWrapping; tx.repeat.set(...ulang); tx.anisotropy = 8;
  return tx;
};
const Lantai: React.FC<{x: number; lebar: number; warna: [string, string, string]}> = ({x, lebar, warna}) => {
  const tx = useMemo(() => ubin(...warna, [lebar / 0.85, 3.2 / 0.85]), [lebar, warna]);
  return (
    <group>
      <Balok u={[lebar, 0.22, 3.2]} p={[x, -0.115, 0]} warna="#8A4B2D" />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[x, 0, 0]} receiveShadow><planeGeometry args={[lebar, 3.2]} /><meshPhysicalMaterial map={tx} roughness={0.45} clearcoat={0.3} clearcoatRoughness={0.4} /></mesh>
    </group>
  );
};

/** Detik tiap barang lenyap. */
export type Jadwal = {tv: number; kipas: number; lemari: number; kasur: number; tembok: number; lantai: number};
export const KASUR = {x: -0.92, atas: 0.44, kepala: -1.18};
export const TEMBOK_X = 1.78;
const UBIN_UJANG: [string, string, string] = ['#F0A66F', '#E4935C', '#B96F42'], UBIN_EUIS: [string, string, string] = ['#B9A5F2', '#A890EA', '#7F67C4'];

export const Kamar: React.FC<{j: Jadwal}> = ({j}) => {
  const t = useDetik();
  return (
    <group>
      <Lenyap hilang={j.lantai} poros={[0, 0.8, 0]}>
        <Lantai x={0.04} lebar={3.6} warna={UBIN_UJANG} />
        {/* dinding belakang, jendela, dan poster */}
        <Balok u={[3.6, 2.3, 0.12]} p={[0.04, 1.15, -1.54]} warna="#FFDDA6" />
        <Kotak u={[3.5, 0.5, 0.05]} p={[0, 0.25, -1.47]} warna="#8FD3AD" n={24} />
        <Kotak u={[0.98, 0.86, 0.06]} p={[-0.92, 1.55, -1.47]} warna="#ffffff" />
        <mesh position={[-0.92, 1.55, -1.435]}><planeGeometry args={[0.84, 0.72]} /><meshBasicMaterial color="#8EDBFA" toneMapped={false} /></mesh>
        <Kotak u={[0.05, 0.74, 0.05]} p={[-0.92, 1.55, -1.43]} warna="#ffffff" />
        {[-1, 1].map((s) => <Tabung key={s} titik={[[-0.92 + s * 0.5, 2.04, -1.4], [-0.92 + s * (0.52 + goyang(t, 0.01, 0.3)), 1.6, -1.38], [-0.92 + s * 0.47, 1.08, -1.4]]} jari={[0.07, 0.085, 0.09]} warna="#FF8FB1" bahan="kain" />)}
        {/* karpet */}
        <Gembul r={[0.72, 0.012, 0.5]} n={2.2} warna="#5BC8C0" bahan="kain" posisi={[0.72, 0.012, 0.62]} />
        <Gembul r={[0.52, 0.014, 0.34]} n={2.2} warna="#FFF1C9" bahan="kain" posisi={[0.72, 0.018, 0.62]} />
      </Lenyap>
      <Lenyap hilang={j.tembok} poros={[TEMBOK_X, 1.1, 0]}>
        <Balok u={[0.12, 2.3, 3.2]} p={[TEMBOK_X, 1.15, 0]} warna="#F7CB8A" />
        <Kotak u={[0.05, 0.5, 3.1]} p={[TEMBOK_X - 0.07, 0.25, 0.02]} warna="#8FD3AD" n={24} />
        <Kotak u={[0.03, 0.62, 0.46]} p={[TEMBOK_X - 0.075, 1.55, -0.55]} warna="#5B2EFF" bahan="kain" />
        <Gembul r={[0.02, 0.15, 0.15]} n={2} warna="#FFC91F" posisi={[TEMBOK_X - 0.09, 1.6, -0.55]} />
      </Lenyap>
      <Lenyap hilang={j.kasur} poros={[KASUR.x, 0.3, -0.2]}>
        <Kotak u={[1.24, 0.22, 2.36]} p={[KASUR.x, 0.14, -0.2]} warna="#A35A35" />
        <Kotak u={[1.24, 0.72, 0.1]} p={[KASUR.x, 0.4, -1.4]} warna="#8A4526" />
        <Kotak u={[1.16, 0.22, 2.26]} p={[KASUR.x, 0.33, -0.2]} warna="#6FB7F0" bahan="kain" n={7} />
        <Kotak u={[0.8, 0.13, 0.42]} p={[KASUR.x, 0.45, KASUR.kepala + 0.06]} warna="#ffffff" bahan="kain" n={3.4} />
      </Lenyap>
      <Lenyap hilang={j.lemari} poros={[1.12, 0.9, -1.18]}>
        <Kotak u={[0.92, 1.78, 0.46]} p={[1.12, 0.9, -1.2]} warna="#12B7A6" n={18} />
        {[-1, 1].map((s) => <React.Fragment key={s}><Kotak u={[0.4, 1.6, 0.05]} p={[1.12 + s * 0.215, 0.92, -0.97]} warna="#3FD6C4" n={18} /><Gembul r={[0.026, 0.09, 0.026]} n={2.4} warna="#FFC91F" posisi={[1.12 + s * 0.06, 0.95, -0.93]} /></React.Fragment>)}
      </Lenyap>
      <Lenyap hilang={j.kipas} poros={[0.12, 0.6, -1.05]}>
        <group position={[0.12, 0, -1.05]} rotation={[0, -0.3 + goyang(t, 0.3, 0.14), 0]}>
          <Gembul r={[0.2, 0.035, 0.2]} n={3} warna="#ffffff" posisi={[0, 0.035, 0]} /><Tabung titik={[[0, 0.04, 0], [0, 0.95, 0]]} jari={[0.026]} warna="#ffffff" ruas={6} />
          <group position={[0, 1.05, 0.08]}>
            <mesh castShadow><torusGeometry args={[0.28, 0.018, 10, 48]} /><Vinil warna="#5B2EFF" /></mesh>
            <group rotation={[0, 0, t * 17]}>{[0, 1, 2].map((i) => <Gembul key={i} r={[0.07, 0.12, 0.016]} n={2.2} warna="#A98BFF" posisi={[Math.sin(i * 2.094) * 0.13, Math.cos(i * 2.094) * 0.13, 0]} rotasi={[0, 0.4, -i * 2.094]} />)}</group>
            <Gembul r={[0.055, 0.055, 0.055]} n={2} warna="#5B2EFF" posisi={[0, 0, 0.01]} />
          </group>
        </group>
      </Lenyap>
      <Lenyap hilang={j.tv} poros={[1.42, 0.5, -0.1]}>
        <Kotak u={[0.42, 0.34, 0.9]} p={[1.44, 0.17, -0.1]} warna="#C67748" />
        <group position={[1.42, 0.68, -0.1]} rotation={[0, -Math.PI / 2, 0]}>
          <Kotak u={[0.78, 0.6, 0.36]} p={[0, 0, 0]} warna="#FF7A3D" n={7} />
          <mesh position={[-0.07, 0.01, 0.186]}><planeGeometry args={[0.5, 0.42]} /><meshBasicMaterial color={Math.floor(t * 3) % 2 ? '#9BE7FF' : '#C9F2FF'} toneMapped={false} /></mesh>
          {[0.1, -0.05].map((y) => <Gembul key={y} r={[0.035, 0.035, 0.02]} n={2} warna="#ffffff" posisi={[0.28, y, 0.18]} />)}
          {[-1, 1].map((s) => <Tabung key={s} titik={[[0, 0.3, 0], [s * 0.2, 0.55, 0]]} jari={[0.01]} warna="#33204E" ruas={6} />)}
        </group>
      </Lenyap>
      <Asap mulai={j.tv} posisi={[1.4, 0.5, -0.1]} besar={0.5} />
      <Asap mulai={j.kipas} posisi={[0.12, 0.7, -1.05]} besar={0.52} />
      <Asap mulai={j.lemari} posisi={[1.12, 0.9, -1.1]} besar={0.75} />
      <Asap mulai={j.kasur} posisi={[KASUR.x, 0.25, 0.55]} besar={0.55} /><Asap mulai={j.kasur} posisi={[KASUR.x, 0.25, -0.9]} besar={0.5} />
      {[[0.45, 1.1], [0.45, 0], [0.45, -1.1], [1.6, 0.6], [1.6, -0.6]].map(([y, z]) => <Asap key={`${y}${z}`} mulai={j.tembok} posisi={[TEMBOK_X, y, z]} besar={0.62} />)}
      {[[-1.3, 1], [0, 1.1], [1.2, 0.9], [-1.2, -0.9], [0.1, -0.9], [1.2, -0.9]].map(([x, z]) => <Asap key={`${x}${z}`} mulai={j.lantai} posisi={[x, 0, z]} besar={0.62} />)}
    </group>
  );
};

/** Kamar Euis di balik tembok: baru terlihat sesudah temboknya hilang. */
export const KamarEuis: React.FC = () => (
  <group>
    <Lantai x={3.1} lebar={2.5} warna={UBIN_EUIS} />
    <Balok u={[2.5, 2.3, 0.12]} p={[3.1, 1.15, -1.54]} warna="#FBD5E6" />
    <Kotak u={[1.2, 0.06, 0.28]} p={[3.3, 1.35, -1.36]} warna="#A35A35" />
    {[[2.9, 0.3, '#FF4530'], [3.05, 0.36, '#FFC91F'], [3.19, 0.28, '#12B7A6'], [3.33, 0.34, '#5B2EFF']].map(([x, h, w]) => <Kotak key={x as number} u={[0.11, h as number, 0.2]} p={[x as number, 1.38 + (h as number) / 2, -1.36]} warna={w as string} />)}
    <Kotak u={[1, 0.08, 0.5]} p={[3.55, 0.74, -1.1]} warna="#C67748" />
    {[3.12, 3.98].map((x) => <Kotak key={x} u={[0.07, 0.72, 0.42]} p={[x, 0.36, -1.1]} warna="#A35A35" />)}
    <Gembul r={[0.16, 0.012, 0.09]} n={5} warna={WARNA.tinta} posisi={[3.45, 0.79, -1]} />
    <Gembul r={[0.6, 0.012, 0.45]} n={2.2} warna="#FFE3EC" bahan="kain" posisi={[2.95, 0.012, 0.35]} />
  </group>
);

// ---------------------------------------------------------------- penanda dan ponsel
/** Penanda pemain: galon mungil yang berputar di atas kepala. `gengsi` 0..1 mengubahnya dari biru ke merah. */
export const Penanda: React.FC<{posisi: V3; gengsi: number; besar?: number}> = ({posisi: [x, y, z], gengsi, besar = 1}) => {
  const t = useDetik();
  const w = `#${new THREE.Color('#3FA9F5').lerp(new THREE.Color('#FF4530'), gengsi).getHexString()}`;
  return (
    <group position={[x, y + goyang(t, 0.035, 0.7), z]} rotation={[0, t * 2.2, 0]} scale={besar}>
      <Gembul r={[0.12, 0.14, 0.12]} n={3.4} warna={w} posisi={[0, 0.02, 0]} />
      {[-0.03, 0.05].map((dy) => <mesh key={dy} position={[0, dy, 0]} rotation={[Math.PI / 2, 0, 0]}><torusGeometry args={[0.121, 0.009, 8, 32]} /><meshStandardMaterial color="#ffffff" /></mesh>)}
      <Gembul r={[0.05, 0.05, 0.05]} n={3} warna={w} posisi={[0, -0.15, 0]} /><Gembul r={[0.058, 0.026, 0.058]} n={4} warna="#ffffff" posisi={[0, -0.205, 0]} />
    </group>
  );
};

/** Ponsel di tangan kanan layar saat `aksi="angkat"` (Ujang ramping di titik nol); jari menutup di depannya. */
export const PonselDigenggam: React.FC = () => {
  const t = useDetik();
  return (
    <group position={[0.42 + goyang(t, 0.022, 3.1, 0.5), 1.185 - goyang(t, 0.026, 3.3), 0.08]} rotation={[0, -0.35, -0.1]}>
      <Kotak u={[0.15, 0.29, 0.024]} p={[0, 0.09, 0.02]} warna="#33204E" n={8} />
      <mesh position={[0, 0.095, 0.034]}><planeGeometry args={[0.122, 0.235]} /><meshBasicMaterial color="#A8F0C6" toneMapped={false} /></mesh>
      <mesh position={[0, 0.13, 0.036]}><circleGeometry args={[0.036, 28]} /><meshBasicMaterial color="#8E6FD8" toneMapped={false} /></mesh>
      <Gembul r={[0.062, 0.058, 0.045]} n={2.3} warna="#F2AE7A" bahan="kulit" posisi={[0, -0.035, -0.005]} />
      {[0.012, -0.02, -0.052].map((y) => <Tabung key={y} titik={[[0.078, y, 0.014], [0.05, y, 0.05], [0.016, y, 0.046]]} jari={[0.018, 0.018, 0.014]} warna="#F2AE7A" bahan="kulit" ruas={8} />)}
    </group>
  );
};

/** Ujang rebahan, kepala ke arah dinding belakang. `alas` = tinggi permukaan tempat ia berbaring. */
export const Rebahan: React.FC<{alas: number; z?: number; children: React.ReactNode}> = ({alas, z = 0.88, children}) => (
  <group position={[KASUR.x, alas + 0.2, z]} rotation={[-Math.PI / 2, 0, 0]}>{children}</group>
);

/** Awan tempat Ujang mendarat, dan awan kecil penghias langit. */
export const Awan: React.FC<{posisi: V3; besar?: number}> = ({posisi, besar = 1}) => (
  <group position={posisi} scale={besar}>
    {([[0, 0, 0, 0.62], [-0.62, -0.05, 0.05, 0.44], [0.62, -0.04, 0, 0.46], [-0.25, 0.12, -0.3, 0.45], [0.3, 0.1, -0.28, 0.42], [1, -0.12, 0.05, 0.26], [-1.02, -0.12, 0, 0.26]] as const).map(([x, y, z, r]) => (
      <Gembul key={x} r={[r, r * 0.62, r * 0.8]} n={2} warna="#ffffff" bahan="kain" posisi={[x, y, z]} />
    ))}
  </group>
);
export const lerp3 = (a: V3, b: V3, p: number): V3 => [lerp(a[0], b[0], p), lerp(a[1], b[1], p), lerp(a[2], b[2], p)];
