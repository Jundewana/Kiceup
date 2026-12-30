// Benda 3D khusus T53-03: lorong kos utuh, karcis parkir, kalender, jejak ban yang merambat, dan jejak kaki yang keluar.
import React, {useMemo} from 'react';
import * as THREE from 'three';
import {FONT_ISI, FONT_JUDUL, TINTA, WARNA, goyang, lerp, masuk, useDetik} from '../../kit';
import {Gembul, KotakMaket, Sandal3D, Tabung, V3} from '../../kit3d';

export const L = 1.2, UJUNG = -6;
const DEPAN = 7, TINGGI = 2.75, TENGAH = (DEPAN + UJUNG) / 2, PANJANG = DEPAN - UJUNG;
const jepit = (x: number) => Math.min(1, Math.max(0, x));
export const halus = (x: number) => { const p = jepit(x); return p * p * p * (p * (p * 6 - 15) + 10); };

const kanvas = (w: number, h: number, gambar: (g: CanvasRenderingContext2D) => void) => {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  gambar(c.getContext('2d')!);
  const x = new THREE.CanvasTexture(c);
  x.colorSpace = THREE.SRGBColorSpace; x.anisotropy = 16;
  return x;
};
const Papan: React.FC<{isi: string; u: [number, number]; p: V3; r?: V3; latar?: string; huruf?: string}> = ({isi, u, p, r, latar = '#FFC91F', huruf = TINTA}) => {
  const tx = useMemo(() => kanvas(Math.round(256 * (u[0] / u[1])), 256, (g) => {
    const w = Math.round(256 * (u[0] / u[1]));
    g.fillStyle = latar; g.fillRect(0, 0, w, 256); g.strokeStyle = huruf; g.lineWidth = 10; g.strokeRect(14, 14, w - 28, 228);
    g.fillStyle = huruf; g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = `150px ${FONT_JUDUL}`; g.fillText(isi, w / 2, 138);
  }), [isi, latar, huruf, u[0], u[1]]);
  return <mesh position={p} rotation={r}><planeGeometry args={u} /><meshStandardMaterial map={tx} roughness={0.6} /></mesh>;
};

/** Pintu kamar di dinding samping (`sisi` -1 kiri, 1 kanan). */
const PintuKamar: React.FC<{sisi: -1 | 1; z: number; nomor: string; warna: string; keset: string}> = ({sisi, z, nomor, warna, keset}) => (
  <group position={[sisi * L, 0, z]} rotation={[0, -sisi * Math.PI / 2, 0]}>
    <KotakMaket u={[1.02, 2.12, 0.06]} p={[0, 1.06, 0.01]} warna="#FFF1DC" n={24} /><KotakMaket u={[0.84, 2, 0.07]} p={[0, 1, 0.03]} warna={warna} n={24} />
    {[1.45, 0.55].map((y) => <KotakMaket key={y} u={[0.58, y > 1 ? 0.62 : 0.72, 0.03]} p={[0, y, 0.066]} warna={warna} n={14} />)}
    <Gembul r={[0.036, 0.036, 0.036]} n={2} warna="#FFC91F" bahan="keramik" posisi={[0.33, 1, 0.1]} /><Papan isi={nomor} u={[0.2, 0.2]} p={[0, 1.86, 0.075]} />
    <KotakMaket u={[0.66, 0.025, 0.36]} p={[0, 0.014, 0.27]} warna={keset} bahan="kain" n={8} />
  </group>
);

/** `lampu` = nyala tiap bohlam dari yang terdekat ke kamera sampai yang di depan pintu pojok (0..1). */
export const Lorong: React.FC<{lampu: [number, number, number]}> = ({lampu}) => {
  const t = useDetik();
  const ubin = useMemo(() => {
    const x = kanvas(256, 256, (g) => {
      g.fillStyle = '#A9623A'; g.fillRect(0, 0, 256, 256);
      ['#E4935C', '#DC8A54', '#D9864F', '#E79A64'].forEach((w, i) => { g.fillStyle = w; g.fillRect((i % 2) * 128 + 2, Math.floor(i / 2) * 128 + 2, 124, 124); });
    });
    x.wrapS = x.wrapT = THREE.RepeatWrapping; x.repeat.set(3, 16);
    return x;
  }, []);
  const sinar = useMemo(() => kanvas(256, 256, (g) => { const r = g.createRadialGradient(128, 0, 0, 128, 0, 200); r.addColorStop(0, 'rgba(169,139,255,0.85)'); r.addColorStop(1, 'rgba(169,139,255,0)'); g.fillStyle = r; g.fillRect(0, 0, 256, 256); }), []);
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, TENGAH]} receiveShadow><planeGeometry args={[2 * L, PANJANG]} /><meshStandardMaterial map={ubin} roughness={0.55} /></mesh>
      <mesh rotation={[Math.PI / 2, 0, 0]} position={[0, TINGGI, TENGAH]}><planeGeometry args={[2 * L, PANJANG]} /><meshStandardMaterial color="#F3E0C4" roughness={0.95} /></mesh>
      {[-1, 1].map((s) => (
        <group key={s} position={[s * L, 0, TENGAH]} rotation={[0, -s * Math.PI / 2, 0]}>
          <mesh position={[0, TINGGI / 2, 0]} receiveShadow><planeGeometry args={[PANJANG, TINGGI]} /><meshStandardMaterial color="#F9D092" roughness={0.95} /></mesh>
          <mesh position={[0, 0.42, 0.012]} receiveShadow><planeGeometry args={[PANJANG, 0.84]} /><meshStandardMaterial color="#7CC79E" roughness={0.7} /></mesh>
          <mesh position={[0, 0.86, 0.02]}><boxGeometry args={[PANJANG, 0.045, 0.03]} /><meshStandardMaterial color="#FFF1DC" /></mesh>
        </group>
      ))}
      <mesh position={[0, TINGGI / 2, UJUNG]}><planeGeometry args={[2 * L, TINGGI]} /><meshStandardMaterial color="#C99B78" roughness={0.95} /></mesh>
      {/* pintu kamar pojok: tua, gelap, cahaya ungu tipis di celah bawahnya */}
      <group position={[0, 0, UJUNG]}>
        <KotakMaket u={[1.14, 2.2, 0.08]} p={[0, 1.1, 0.02]} warna="#3A2347" n={24} /><KotakMaket u={[0.94, 2.06, 0.08]} p={[0, 1.05, 0.05]} warna="#241333" n={24} />
        {[1.5, 0.58].map((y) => <KotakMaket key={y} u={[0.66, y > 1 ? 0.6 : 0.74, 0.03]} p={[0, y, 0.095]} warna="#2F1A42" n={14} />)}
        <Papan isi="POJOK" u={[0.5, 0.19]} p={[0, 1.92, 0.1]} latar="#D8C6A4" huruf="#3A2347" /><Gembul r={[0.04, 0.04, 0.04]} n={2} warna="#A08A52" bahan="keramik" posisi={[0.37, 1, 0.13]} />
        <mesh position={[0, 0.018, 0.1]}><planeGeometry args={[0.9, 0.03]} /><meshBasicMaterial color="#A98BFF" toneMapped={false} transparent opacity={0.65 + goyang(t, 0.3, 0.7)} /></mesh>
        {[[-0.57, 2.72, 0.35], [-0.57, 2.45, 0.2], [-0.32, 2.72, 0.28]].map(([x, y, r], i) => <Tabung key={i} titik={[[-1.18, y, 0.03], [x - r * 0.4, 2.62 - i * 0.05, 0.05], [x, 2.74, 0.03]]} jari={[0.003]} warna="#ffffff" bayangan={false} />)}
        <mesh position={[0, 0.004, 0.55]} rotation={[-Math.PI / 2, 0, 0]}><planeGeometry args={[1.5, 1]} /><meshBasicMaterial map={sinar} transparent opacity={0.6 + goyang(t, 0.25, 0.7)} depthWrite={false} toneMapped={false} /></mesh>
      </group>
      <PintuKamar sisi={-1} z={1.75} nomor="1" warna="#FF6B4A" keset="#5B2EFF" /><PintuKamar sisi={1} z={0.7} nomor="2" warna="#A98BFF" keset="#FFC91F" />
      <PintuKamar sisi={-1} z={-2.35} nomor="3" warna="#3FA9F5" keset="#FF6B9A" /><PintuKamar sisi={1} z={-2.95} nomor="4" warna="#12B7A6" keset="#FF5A43" />
      {/* lampu gantung dan kabelnya */}
      <Tabung titik={[[0, TINGGI - 0.02, DEPAN], [0.02, TINGGI - 0.03, 0], [0, TINGGI - 0.02, UJUNG]]} jari={[0.012]} warna="#33204E" bayangan={false} />
      {[2.4, -0.9, -4.3].map((z, i) => (
        <group key={z} position={[0, TINGGI, z]} rotation={[0, 0, goyang(t, 0.03, 0.3, i * 0.3)]}>
          <Tabung titik={[[0, 0, 0], [0, -0.3, 0]]} jari={[0.01]} warna="#33204E" bayangan={false} /><mesh position={[0, -0.33, 0]}><coneGeometry args={[0.17, 0.12, 32, 1, true]} /><meshStandardMaterial color="#12B7A6" side={THREE.DoubleSide} /></mesh>
          <mesh position={[0, -0.39, 0]}><sphereGeometry args={[0.06, 20, 20]} /><meshBasicMaterial color={lampu[i] > 0.3 ? '#FFF3C4' : '#5A5068'} toneMapped={false} /></mesh>
          <pointLight position={[0, -0.6, 0]} intensity={3.6 * lampu[i]} color="#FFD08A" distance={5.5} />
        </group>
      ))}
      {/* jemuran melintang */}
      <Tabung titik={[[-L, 2.36, -1.7], [0, 2.28, -1.72], [L, 2.36, -1.7]]} jari={[0.007]} warna="#ffffff" bayangan={false} />
      {([[-0.92, '#FF5A43'], [-0.55, '#ffffff'], [0.55, '#5B2EFF'], [0.92, '#FFC91F']] as const).map(([x, w], i) => (
        <group key={x} position={[x, 2.31, -1.7]} rotation={[goyang(t, 0.05, 0.25, i * 0.2), 0, 0]}><Gembul r={[0.13, 0.17, 0.025]} n={3} warna={w} bahan="kain" posisi={[0, -0.17, 0]} />{[-1, 1].map((s) => <Tabung key={s} titik={[[s * 0.1, -0.06, 0], [s * 0.17, -0.17, 0]]} jari={[0.04, 0.045]} warna={w} bahan="kain" />)}</group>
      ))}
      {/* kiri: rak sepatu, kardus, jemuran handuk */}
      <group position={[-L + 0.17, 0, -0.95]}>
        {[0.08, 0.36, 0.64].map((y) => <KotakMaket key={y} u={[0.28, 0.035, 0.9]} p={[0, y, 0]} warna="#A35A35" n={18} />)}{[-0.44, 0.44].map((z) => <KotakMaket key={z} u={[0.28, 0.72, 0.035]} p={[0, 0.36, z]} warna="#8A4526" n={18} />)}
        {([[0.1, -0.22, '#FF6B9A'], [0.1, 0.2, '#3FA9F5'], [0.38, -0.2, '#FF7A3D'], [0.38, 0.2, '#ffffff'], [0.66, 0, '#5B2EFF']] as const).map(([y, z, w], i) => [-1, 1].map((s) => <Sandal3D key={`${i}${s}`} tali={w} alas={i % 2 ? '#FFE08A' : '#D9CFEA'} posisi={[0.02, y, z + s * 0.075]} rotasi={[0, Math.PI / 2, 0]} skala={0.95} />))}
      </group>
      <KotakMaket u={[0.36, 0.34, 0.42]} p={[-L + 0.2, 0.17, 0.55]} warna="#D79A5B" /><KotakMaket u={[0.3, 0.26, 0.32]} p={[-L + 0.19, 0.47, 0.56]} warna="#C98547" r={[0, 0.15, 0]} />
      <group position={[-L + 0.2, 0, -4]}>
        {[-0.3, 0.3].map((z) => <Tabung key={z} titik={[[0.1, 0, z], [0, 0.85, z], [-0.1, 0, z]]} jari={[0.016]} warna="#ffffff" />)}<Tabung titik={[[0, 0.85, -0.32], [0, 0.85, 0.32]]} jari={[0.016]} warna="#ffffff" />
        <KotakMaket u={[0.05, 0.5, 0.42]} p={[0.02, 0.62, 0]} warna="#FF8FB1" bahan="kain" n={6} />
      </group>
      {/* kanan: ember dan sapu, pot, meteran, galon kosong */}
      <mesh position={[L - 0.2, 0.15, 1.75]} castShadow><cylinderGeometry args={[0.16, 0.12, 0.3, 32]} /><meshStandardMaterial color="#3FA9F5" roughness={0.4} /></mesh><Tabung titik={[[L - 0.22, 0.2, 1.75], [L - 0.05, 1.35, 1.7]]} jari={[0.016]} warna="#FFC91F" />
      {[-0.75, -1.55].map((z, i) => <group key={z} position={[L - 0.19, 0, z]}><mesh position={[0, 0.13, 0]} castShadow><cylinderGeometry args={[0.15, 0.11, 0.26, 28]} /><meshStandardMaterial color={i ? '#5B2EFF' : '#FF7A3D'} roughness={0.6} /></mesh>
        {[-0.8, -0.3, 0.2, 0.7].map((a, k) => <Tabung key={a} titik={[[0, 0.24, 0], [-0.04 + (k % 2) * 0.05, 0.5, a * 0.12], [-0.08, 0.66 + (k % 2) * 0.16, a * 0.34]]} jari={[0.018, 0.05, 0.008]} warna={k % 2 ? '#2F9E55' : '#12B76A'} />)}</group>)}
      <group position={[L - 0.05, 1.68, -0.95]}><KotakMaket u={[0.1, 0.42, 0.32]} p={[0, 0, 0]} warna="#D9D3E6" n={14} /><KotakMaket u={[0.03, 0.13, 0.22]} p={[-0.06, 0.07, 0]} warna="#33204E" n={12} /><mesh position={[-0.08, -0.1, 0]}><sphereGeometry args={[0.018, 12, 12]} /><meshBasicMaterial color={Math.floor(t * 2) % 2 ? '#FF4530' : '#6b2a2a'} /></mesh></group>
      {[-4.0, -5.35].map((z) => <group key={z} position={[L - 0.22, 0, z]}><Gembul r={[0.17, 0.24, 0.17]} n={3.2} warna="#9BD8F7" bahan="keramik" posisi={[0, 0.24, 0]} /><Tabung titik={[[0, 0.45, 0], [0, 0.56, 0]]} jari={[0.07, 0.06]} warna="#ffffff" /></group>)}
      {/* sekeliling kalender: lampu hias, rak kecil berisi pot dan kunci, foto, sakelar */}
      <group position={[-L + 0.01, 0, -0.15]} rotation={[0, Math.PI / 2, 0]}>
        <Tabung titik={[[-0.7, 2.12, 0.02], [-0.35, 2, 0.02], [0, 2.1, 0.02], [0.35, 2, 0.02], [0.7, 2.12, 0.02]]} jari={[0.006]} warna="#33204E" bayangan={false} />
        {[-0.52, -0.3, -0.1, 0.12, 0.32, 0.54].map((x, i) => <mesh key={x} position={[x, 2 + Math.abs(Math.cos(x * 4.5)) * 0.06, 0.03]}><sphereGeometry args={[0.024, 14, 14]} /><meshBasicMaterial color={['#FFD75A', '#FF8FB1', '#7CF0CF'][i % 3]} toneMapped={false} /></mesh>)}
        <KotakMaket u={[0.62, 0.035, 0.13]} p={[0, 1.2, 0.07]} warna="#A35A35" n={18} />
        <mesh position={[-0.2, 1.27, 0.07]}><cylinderGeometry args={[0.045, 0.035, 0.1, 24]} /><meshStandardMaterial color="#FF7A3D" /></mesh>{[-0.5, 0, 0.5].map((a) => <Tabung key={a} titik={[[-0.2, 1.31, 0.07], [-0.2 + a * 0.12, 1.4, 0.08]]} jari={[0.012, 0.004]} warna="#12B76A" />)}
        <KotakMaket u={[0.1, 0.12, 0.08]} p={[0.02, 1.28, 0.07]} warna="#A98BFF" n={12} /><Gembul r={[0.04, 0.05, 0.04]} n={2.4} warna="#FFC91F" posisi={[0.18, 1.265, 0.07]} />
        {[-0.18, 0, 0.18].map((x, i) => <React.Fragment key={x}><Tabung titik={[[x, 1.17, 0.09], [x, 1.1, 0.09]]} jari={[0.006]} warna="#D9D3E6" /><Gembul r={[0.024, 0.032, 0.01]} n={2.4} warna={['#FFC91F', '#D9D3E6', '#FF6B9A'][i]} posisi={[x, 1.07, 0.09]} /></React.Fragment>)}
        {([[-0.42, 1.7, '#3FA9F5', -0.06], [-0.43, 1.46, '#FF8FB1', 0.05], [0.42, 1.72, '#12B7A6', 0.05]] as const).map(([x, y, w, r]) => <group key={y} position={[x, y, 0.012]} rotation={[0, 0, r]}><mesh><planeGeometry args={[0.17, 0.2]} /><meshStandardMaterial color="#ffffff" /></mesh><mesh position={[0, 0.015, 0.003]}><planeGeometry args={[0.14, 0.13]} /><meshStandardMaterial color={w} /></mesh><mesh position={[0, 0, 0.006]}><circleGeometry args={[0.035, 24]} /><meshStandardMaterial color="#FFE08A" /></mesh></group>)}
        <KotakMaket u={[0.1, 0.13, 0.02]} p={[0.42, 1.44, 0.01]} warna="#ffffff" n={12} /><KotakMaket u={[0.045, 0.07, 0.02]} p={[0.42, 1.44, 0.022]} warna="#E9E2F2" n={12} />
      </group>
      {/* pengumuman di dinding */}
      <mesh position={[-L + 0.012, 1.62, -1.15]} rotation={[0, Math.PI / 2, 0]}><planeGeometry args={[0.4, 0.52]} /><meshStandardMaterial color="#FFF1E6" /></mesh>
      {[0.14, 0.05, -0.04, -0.13].map((y, i) => <mesh key={y} position={[-L + 0.016, 1.62 + y, -1.15 + (i === 3 ? 0.05 : 0)]} rotation={[0, Math.PI / 2, 0]}><planeGeometry args={[i === 3 ? 0.18 : 0.28, 0.03]} /><meshStandardMaterial color={i ? '#8A7F9C' : WARNA.merah} /></mesh>)}
      <mesh position={[L - 0.012, 1.65, -4.35]} rotation={[0, -Math.PI / 2, 0]}><planeGeometry args={[0.5, 0.36]} /><meshStandardMaterial color="#5B2EFF" /></mesh><mesh position={[L - 0.016, 1.65, -4.35]} rotation={[0, -Math.PI / 2, 0]}><circleGeometry args={[0.11, 32]} /><meshStandardMaterial color="#FFC91F" /></mesh>
    </group>
  );
};

/** Karcis di tangan kanan layar Ujang (`aksi="angkat"`, Ujang ramping di titik nol). Cap jatuh di detik `cap`. */
export const Karcis: React.FC<{cap: number}> = ({cap}) => {
  const t = useDetik();
  const [kertas, stempel] = useMemo(() => [
    kanvas(704, 1024, (g) => {
      g.fillStyle = '#FFF9EA'; g.fillRect(0, 0, 704, 1024); g.fillStyle = WARNA.merah; g.fillRect(0, 0, 704, 168);
      g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = '#ffffff'; g.font = `100px ${FONT_JUDUL}`; g.fillText('KARCIS PARKIR', 352, 90);
      const baris = (y: number, label: string, isi: string, besar: number, warna = TINTA) => { g.fillStyle = '#7A6E8C'; g.font = `800 42px ${FONT_ISI}`; g.fillText(label, 352, y); g.fillStyle = warna; g.font = `${besar}px ${FONT_JUDUL}`; g.fillText(isi, 352, y + 34 + besar * 0.56); };
      baris(216, 'NAMA', 'UJANG', 100); baris(392, 'MASUK', '2 JAN', 200, '#D3261A'); baris(682, 'ALAMAT', 'KAMAR POJOK', 100);
      g.strokeStyle = '#B9AEC9'; g.lineWidth = 6; g.setLineDash([20, 16]); g.beginPath(); g.moveTo(30, 860); g.lineTo(674, 860); g.stroke();
    }),
    kanvas(1024, 420, (g) => {
      g.fillStyle = '#C81E12'; g.fillRect(14, 14, 996, 392); g.strokeStyle = '#ffffff'; g.lineWidth = 12; g.strokeRect(44, 44, 936, 332); g.fillStyle = '#ffffff';
      g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = `196px ${FONT_JUDUL}`; g.fillText('SUDAH KELUAR', 512, 222, 850);
    }),
  ], []);
  const d = t - cap, turun = jepit((d + 0.1) / 0.1), tekan = d > 0 ? Math.exp(-d * 9) * Math.sin(d * 40) * 0.03 : 0;
  return (
    <group position={[0.42 + goyang(t, 0.022, 3.1, 0.5), 1.185 - goyang(t, 0.026, 3.3), 0.08]} rotation={[tekan * 2, -0.12, -0.05]}>
      <mesh position={[0, 0.27, 0.022]} castShadow><boxGeometry args={[0.44, 0.64, 0.008]} /><meshStandardMaterial color="#FFF9EA" /></mesh>
      <mesh position={[0, 0.27, 0.027]}><planeGeometry args={[0.44, 0.64]} /><meshStandardMaterial map={kertas} roughness={0.8} /></mesh>
      {d > -0.1 ? <mesh position={[0, 0.27, 0.031 + (1 - turun) * 0.5]} rotation={[0, 0, 0.26]} scale={lerp(1.8, 1, turun)}><planeGeometry args={[0.5, 0.205]} /><meshBasicMaterial map={stempel} transparent opacity={0.95} toneMapped={false} /></mesh> : null}
      <Gembul r={[0.062, 0.055, 0.04]} n={2.3} warna="#F2AE7A" bahan="kulit" posisi={[0, -0.045, -0.01]} />
      {[0.0, -0.032, -0.062].map((y) => <Tabung key={y} titik={[[0.072, y, 0.006], [0.05, y, 0.046], [-0.01, y, 0.046]]} jari={[0.018, 0.018, 0.014]} warna="#F2AE7A" bahan="kulit" ruas={8} />)}
    </group>
  );
};

const lembar = (angka: string, merah: boolean) => kanvas(320, 380, (g) => {
  g.fillStyle = '#ffffff'; g.fillRect(0, 0, 320, 380); g.fillStyle = WARNA.merah; g.fillRect(0, 0, 320, 104); g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillStyle = '#ffffff'; g.font = `74px ${FONT_JUDUL}`; g.fillText('JAN', 160, 56); g.fillStyle = merah ? '#D3261A' : TINTA; g.font = `220px ${FONT_JUDUL}`; g.fillText(angka, 160, 250);
});
export const KALENDER: V3 = [-L + 0.03, 1.62, -0.15];
/** Kalender sobek di dinding kiri: 1 Januari jatuh di detik `sobek`, di baliknya 2 Januari. */
export const Kalender: React.FC<{sobek: number}> = ({sobek}) => {
  const d = Math.max(0, useDetik() - sobek);
  const [satu, dua] = useMemo(() => [lembar('1', true), lembar('2', false)], []);
  return (
    <group position={KALENDER} rotation={[0, Math.PI / 2, 0]}>
      <KotakMaket u={[0.42, 0.5, 0.03]} p={[0, 0, 0]} warna="#5B2EFF" n={16} />
      <mesh position={[0, -0.01, 0.018]}><planeGeometry args={[0.36, 0.4275]} /><meshStandardMaterial map={dua} /></mesh>
      {d < 1.2 ? <mesh position={[d * 0.25, -0.01 - 2.6 * Math.max(0, d - 0.12) ** 2, 0.022 + Math.min(0.35, d * 0.6)]} rotation={[-d * 1.6, 0, -d * 1.1]}><planeGeometry args={[0.36, 0.4275]} /><meshStandardMaterial map={satu} side={THREE.DoubleSide} /></mesh> : null}
    </group>
  );
};

const jalur = (z: number) => 0.16 * Math.sin(z * 0.9 + 0.5) * jepit((z - UJUNG) / 2);
export const Z_AWAL = 4.4, Z_AKHIR = UJUNG + 0.12;
/** Jejak ban basah di lantai dari depan sampai pintu pojok; `maju` 0..1. */
export const JejakBan: React.FC<{maju: number}> = ({maju}) => {
  const n = 104;
  return (
    <group>
      {Array.from({length: Math.floor(n * maju)}, (_, i) => {
        const z = lerp(Z_AWAL, Z_AKHIR, i / n), x = jalur(z);
        return [-1, 1].map((s) => <mesh key={`${i}${s}`} position={[x + s * 0.034, 0.006, z]} rotation={[-Math.PI / 2, 0, s * 0.6]}><planeGeometry args={[0.082, 0.036]} /><meshPhysicalMaterial color="#3B1D12" roughness={0.12} clearcoat={1} transparent opacity={0.88} /></mesh>);
      })}
    </group>
  );
};

/** Jejak kaki basah dari pintu pojok ke arah kamera; satu langkah tiap `jeda` detik sejak `mulai`. */
export const JejakKaki: React.FC<{mulai: number; jeda: number; banyak: number}> = ({mulai, jeda, banyak}) => {
  const t = useDetik();
  return (
    <group>
      {Array.from({length: banyak}, (_, i) => {
        const p = masuk(t, mulai + i * jeda, 0.12), s = i % 2 ? 1 : -1;
        if (t < mulai + i * jeda) return null;
        return (
          <group key={i} position={[0.12 + s * 0.13, 0.009, UJUNG + 0.55 + i * 0.86]} rotation={[-Math.PI / 2, 0, 0]} scale={[s * 1.6 * p, 1.6 * p, 1]}>
            {([[0, 0.09, 0.055, 0.06], [0.012, 0, 0.034, 0.08], [0.004, -0.1, 0.062, 0.058], [-0.045, -0.178, 0.022, 0.026], [-0.008, -0.186, 0.016, 0.02], [0.022, -0.18, 0.014, 0.018], [0.046, -0.168, 0.013, 0.016], [0.066, -0.15, 0.011, 0.014]] as const).map(([x, y, a, b], k) => (
              <mesh key={k} position={[x, y, 0]} scale={[a, b, 1]}><circleGeometry args={[1, 24]} /><meshPhysicalMaterial color="#8FD8FF" emissive="#4FA8E8" emissiveIntensity={0.55} roughness={0.1} clearcoat={1} side={THREE.DoubleSide} /></mesh>
            ))}
          </group>
        );
      })}
    </group>
  );
};
