// Banner kanal: tembok gang dua warna, judulnya dicat di tembok. Ujang, Euis, dan Mang Galon membeku melihat ke kanan; yang datang
// (Pak Dudung) berdiri di luar zona aman, jadi di HP hanya ketakutannya yang terlihat dan di layar lebar orangnya muncul.
// Render: lihat src/merek/index.tsx.
import {loadFont} from '@remotion/fonts';
import React, {useEffect, useMemo, useState} from 'react';
import {cancelRender, continueRender, delayRender, staticFile, useVideoConfig} from 'remotion';
import * as THREE from 'three';
import {DataCtx, VideoData} from '../kit/data';
import {Euis3D, Gembul, Kamera3D, MangGalon3D, PakDudung3D, PanggungSakedap, Sandal3D, Tabung, Ujang3D, Vinil} from '../kit3d';

export type BannerProps = {/** Piksel per satuan dunia; tokoh setinggi ±1,75 satuan. */ skala: number; /** Titik dunia di tengah gambar. */ tengah: [number, number]; /** Tulisan larangan parkir di kiri; mati bila bingkainya memotong tulisan itu. */ larangan?: boolean; /** Bingkai zona aman, hanya untuk memeriksa. */ zona?: [number, number][]};

const DATA = {nama: 'banner', fps: 30, durasi: 1, kata: [], frasa: [], ucapan: []} as unknown as VideoData;
const KUNING = '#FFC91F', UNGU = '#5B2EFF', TINTA = '#23163A';
const JARAK = 10, Z_TEMBOK = -0.62;
/** Letak x krat Mang Galon. */
const KRAT = 1.37;
const TEMBOK = {lebar: 8, tinggi: 2.42, garis: 0.6};

/** Acak yang selalu sama, supaya tembok tidak berubah tiap render. */
const acak = (n: number) => { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); };

const useTembok = (larangan: boolean) => useMemo(() => {
  const P = 620, c = document.createElement('canvas');
  c.width = TEMBOK.lebar * P; c.height = TEMBOK.tinggi * P;
  const g = c.getContext('2d')!;
  const X = (x: number) => (x + TEMBOK.lebar / 2) * P, Y = (y: number) => (TEMBOK.tinggi - y) * P;
  g.fillStyle = KUNING; g.fillRect(0, 0, c.width, c.height);
  // sapuan kuas lebar yang tidak rata
  for (let i = 0; i < 260; i++) {
    g.fillStyle = i % 2 ? 'rgba(255,255,255,.045)' : 'rgba(190,95,0,.045)';
    g.fillRect(acak(i) * c.width, acak(i + 500) * c.height, 60 + acak(i + 900) * 90, 200 + acak(i + 70) * 700);
  }
  // teduh di bawah genteng
  const teduh = g.createLinearGradient(0, Y(2.42), 0, Y(2.05));
  teduh.addColorStop(0, 'rgba(120,60,0,.5)'); teduh.addColorStop(0.55, 'rgba(120,60,0,.28)'); teduh.addColorStop(1, 'rgba(120,60,0,0)');
  g.fillStyle = teduh; g.fillRect(0, 0, c.width, Y(2.05));
  // cat bawah: tepinya ditarik tangan, tidak lurus benar
  g.fillStyle = UNGU; g.beginPath(); g.moveTo(0, c.height);
  for (let x = 0; x <= c.width; x += 40) g.lineTo(x, Y(TEMBOK.garis) + (acak(Math.floor(x / 160)) - 0.5) * 9);
  g.lineTo(c.width, c.height); g.fill();

  const tulis = (teks: string, x: number, y: number, tinggi: number, font: string, warna: string, miring = 0) => {
    g.save(); g.translate(X(x), Y(y)); g.rotate(miring);
    g.font = font.replace('#', String(Math.round(tinggi * P))); g.fillStyle = warna; g.textBaseline = 'alphabetic';
    g.fillText(teks, 0, 0); const w = g.measureText(teks).width / P; g.restore(); return w;
  };
  const A = '#px BannerJudul', T = 'italic 800 #px BannerIsi';
  // tinggi huruf kapital Anton = ±0,82 × ukuran huruf
  const kanan = -1.72 + tulis('GANG', -1.72, 1.21, 0.425, A, TINTA) + 0.07;
  tulis('SAKEDAP', -1.72, 0.81, 0.425, A, TINTA);
  tulis('katanya', kanan, 1.415, 0.112, T, '#D8301C', -0.05);
  tulis('sebentar', kanan, 1.275, 0.112, T, '#D8301C', -0.05);
  // cat menetes dari beberapa kaki huruf
  g.fillStyle = TINTA;
  [[-1.655, 0.81, 0.07], [-1.28, 0.81, 0.12], [-0.8, 0.81, 0.055]].forEach(([x, y, p]) => { g.beginPath(); g.roundRect(X(x), Y(y) - 6, 9, p * P, 5); g.fill(); g.beginPath(); g.arc(X(x) + 4.5, Y(y) - 8 + p * P, 7.5, 0, 7); g.fill(); });
  // larangan khas gang, lalu tambahan orang lain dengan cat berbeda
  if (larangan) {
    tulis('DILARANG PARKIR', -2.82, 1.3, 0.155, A, '#D8301C', 0.012);
    tulis('sebentar juga jangan', -2.81, 1.155, 0.083, T, '#1F7A46', -0.02);
  }
  // plester mengelupas: bata mengintip
  const kelupas = (x: number, y: number, r: number, benih: number) => {
    g.save(); g.beginPath();
    for (let i = 0; i <= 14; i++) { const a = (i / 14) * Math.PI * 2, d = r * (0.6 + acak(benih + (i % 14)) * 0.6); g.lineTo(X(x + Math.cos(a) * d * 1.5), Y(y + Math.sin(a) * d)); }
    g.closePath(); g.lineWidth = 14; g.strokeStyle = '#EFE0C4'; g.stroke(); g.clip();
    g.fillStyle = '#D9C6A8'; g.fillRect(0, 0, c.width, c.height);
    for (let j = -8; j < 8; j++) for (let i = -8; i < 8; i++) { g.fillStyle = ['#C9573A', '#B94A30', '#D4694A'][Math.abs(i * 5 + j * 3) % 3]; g.fillRect(X(x) + i * 88 + (j % 2) * 44, Y(y) + j * 36, 80, 29); }
    g.restore();
  };
  kelupas(-3.0, 2.02, 0.2, 3); kelupas(0.55, 2.08, 0.15, 40); kelupas(2.75, 0.95, 0.17, 80); kelupas(-2.1, 0.4, 0.1, 120);
  const tx = new THREE.CanvasTexture(c);
  tx.colorSpace = THREE.SRGBColorSpace; tx.anisotropy = 16;
  return tx;
}, [larangan]);

const useLantai = () => useMemo(() => {
  const c = document.createElement('canvas'); c.width = c.height = 512;
  const g = c.getContext('2d')!;
  g.fillStyle = '#9A8FA6'; g.fillRect(0, 0, 512, 512);
  for (let j = 0; j < 8; j++) for (let i = -1; i < 5; i++) { g.fillStyle = ['#C9BDCB', '#BFB2C4', '#D3C8D2'][(i * 7 + j * 5 + 21) % 3]; g.beginPath(); g.roundRect(i * 128 + (j % 2) * 64 + 4, j * 64 + 4, 120, 56, 9); g.fill(); }
  const tx = new THREE.CanvasTexture(c);
  tx.colorSpace = THREE.SRGBColorSpace; tx.wrapS = tx.wrapT = THREE.RepeatWrapping; tx.repeat.set(7, 4); tx.anisotropy = 16;
  return tx;
}, []);

const Gang: React.FC<{larangan: boolean}> = ({larangan}) => {
  const tembok = useTembok(larangan), lantai = useLantai();
  const WARNA = ['#FF4530', '#ffffff', '#5B2EFF', '#12B76A', '#FF8FB1'];
  return (
    <group>
      <mesh position={[0, TEMBOK.tinggi / 2, Z_TEMBOK]} receiveShadow><planeGeometry args={[TEMBOK.lebar, TEMBOK.tinggi]} /><meshStandardMaterial map={tembok} roughness={0.95} envMapIntensity={0.35} emissive="#ffffff" emissiveMap={tembok} emissiveIntensity={0.16} /></mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 1]} receiveShadow><planeGeometry args={[9, 3.4]} /><meshStandardMaterial map={lantai} roughness={0.9} /></mesh>
      {/* genteng di atas tembok */}
      {Array.from({length: 44}, (_, i) => <Tabung key={i} titik={[[-4 + i * 0.187, 2.56, Z_TEMBOK - 0.1], [-4 + i * 0.187, 2.4, Z_TEMBOK + 0.17]]} jari={[0.092]} warna={['#E8503A', '#D9452F', '#F05F45'][(i * 7) % 3]} ruas={4} bahan="kain" bayangan={false} />)}
      {/* bendera kertas sisa tujuh belasan */}
      <Tabung titik={[[-3.4, 2.5, 0], [-1.6, 2.12, 0], [0, 2.36, 0], [1.6, 2.1, 0], [3.4, 2.5, 0]]} jari={[0.007]} warna="#ffffff" ruas={90} />
      {Array.from({length: 24}, (_, i) => {
        const x = -2.9 + i * 0.252;
        const kurva = new THREE.CatmullRomCurve3([[-3.4, 2.5], [-1.6, 2.12], [0, 2.36], [1.6, 2.1], [3.4, 2.5]].map(([a, b]) => new THREE.Vector3(a, b, 0)), false, 'catmullrom', 0.5);
        const y = kurva.getPoints(300).reduce((a, b) => (Math.abs(b.x - x) < Math.abs(a.x - x) ? b : a)).y;
        return <mesh key={i} position={[x, y - 0.09, 0]} rotation={[0.1 + acak(i) * 0.5, acak(i + 9) * 0.5, Math.PI + (acak(i + 3) - 0.5) * 0.25]} castShadow><coneGeometry args={[0.095, 0.18, 3]} /><Vinil warna={WARNA[i % 5]} bahan="kain" /></mesh>;
      })}
      {/* krat botol: panggung kecil Mang Galon */}
      {[0.14, 0.42].map((y, i) => (
        <group key={y} position={[KRAT + i * 0.02, y, 0.02]} rotation={[0, i ? 0.1 : -0.06, 0]}>
          <mesh castShadow receiveShadow><boxGeometry args={[0.6, 0.26, 0.44]} /><Vinil warna={i ? '#FF4530' : '#12B76A'} bahan="kain" /></mesh>
          {[-0.2, 0, 0.2].map((x) => <mesh key={x} position={[x, 0, 0.221]}><boxGeometry args={[0.15, 0.13, 0.012]} /><meshStandardMaterial color={i ? '#A82415' : '#0B7A46'} roughness={0.9} /></mesh>)}
        </group>
      ))}
      {/* pot kaleng dan sandal yang ditinggal lari */}
      {[[-2.45, '#36AEEB'], [-2.12, '#FF8FB1']].map(([x, w], i) => (
        <group key={i} position={[x as number, 0, -0.35]}>
          <mesh position={[0, 0.15, 0]} castShadow receiveShadow><cylinderGeometry args={[0.13, 0.11, 0.3, 40]} /><Vinil warna={w as string} /></mesh>
          {[-0.5, -0.2, 0.12, 0.42, 0.7].map((a, j) => <Gembul key={j} r={[0.045, 0.2 + acak(j + i * 5) * 0.09, 0.02]} n={2} warna={j % 2 ? '#3FAE5A' : '#2F9450'} posisi={[a * 0.24, 0.46, (j % 2) * 0.05]} rotasi={[0, 0, -a * 0.75]} />)}
        </group>
      ))}
    </group>
  );
};

export const Banner: React.FC<BannerProps> = ({skala, tengah: [cx, cy], larangan = true, zona}) => {
  const {width, height} = useVideoConfig();
  const [tunda] = useState(() => delayRender('Memuat huruf banner'));
  const [siap, setSiap] = useState(false);
  useEffect(() => {
    Promise.all([
      loadFont({family: 'BannerJudul', url: staticFile('_brand/fonts/Anton/Anton-Regular.ttf')}),
      loadFont({family: 'BannerIsi', url: staticFile('_brand/PlusJakartaSans-Bold.ttf'), weight: '800'}),
    ]).then(() => { setSiap(true); continueRender(tunda); }).catch(cancelRender);
  }, [tunda]);
  if (!siap) return null;
  const fov = (2 * Math.atan(height / skala / 2 / JARAK) * 180) / Math.PI;
  return (
    <DataCtx.Provider value={DATA}>
      <PanggungSakedap suasana="siang">
        <Kamera3D kunci={[{t: 0, fov, pos: [cx, cy, JARAK], lihat: [cx, cy, 0]}]} />
        <Gang larangan={larangan} />
        <Ujang3D posisi={[0.12, 0, 0.12]} hadap={0.3} ekspresi="kaget" aksi="jempol" bicara={[]} lirik={[0.95, 0]} />
        <Euis3D posisi={[0.79, 0, 0]} hadap={0.12} ekspresi="capek" bicara={[]} lirik={[0.9, 0.05]} fase={0.3} />
        <MangGalon3D posisi={[KRAT, 0.55, 0.04]} skala={0.68} hadap={0.25} ekspresi="kaget" bicara={[]} lirik={[0.95, -0.2]} />
        <PakDudung3D posisi={[2.2, 0, 0.1]} hadap={-0.4} skala={1.25} aksi="buku" bicara={[]} />
        <Sandal3D tali="#12B76A" posisi={[-0.35, 0, 0.75]} rotasi={[0, 0.7, 0]} skala={1.2} />
      </PanggungSakedap>
      {zona?.map(([w, h]) => <div key={w} style={{position: 'absolute', left: (width - w) / 2, top: (height - h) / 2, width: w, height: h, outline: '4px dashed #fff'}} />)}
    </DataCtx.Provider>
  );
};
